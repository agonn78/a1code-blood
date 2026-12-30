#!/usr/bin/env python3
"""Smoke TUI automatisé via pty (Linux/WSL2, sans réseau externe).

Couvre les régressions de la review qui n'étaient testées qu'à la main :
  - `/copy` (séquence OSC 52) et `/help` ;
  - `!<commande>` : sortie affichée, non journalisée, approbation oui/non,
    `!sleep 37` interrompu par Échap puis /exit rapide ;
  - Échap pendant l'attente des en-têtes avec BLOOD_THREADS=1 ;
  - crédits lents : la sonde périodique ne bloque ni le tour suivant ni /exit
    (mode BLOOD_THREADS=1, le plus contraint) ;
  - /effort : menu `supported_efforts`, `reasoning.effort`, refus de `none` ;
  - images : `/image` (chemin avec espace, deux PNG de 4 Mio chacun), collage
    `Alt+V` et `/paste-image`, POST multipart Base64 exact, journal sans
    Base64, image jamais rejouée, collage asynchrone hors boucle UI, Entrée
    pendant la capture bloquée, file d'attente qui conserve le brouillon en
    cours, refus sans POST sur modèle texte et brouillon conservé ;
  - file/capture : drainage d'un message déjà en file quand le tour se termine
    pendant une capture, commandes locales (`/title`, `!cmd`) qui ne prennent
    pas les images du brouillon, collage via Ctrl+P qui préserve le texte,
    presse-papiers indépendant d'un GET `/credits` bloqué avec
    `BLOOD_THREADS=1`, file rattachée à sa session (reprise d'une autre session
    avec un modèle vision sans envoi du message bloqué), deux bases exposant le
    même modèle avec des capacités image différentes.

Les attentes sont pilotées par des événements (réponse du serveur, marqueur
du faux presse-papiers, journal, écran) avec des échéances en garde-fou ;
aucune durée fixe de scénario n'est nécessaire.

Usage : python3 tools/tui_smoke.py [chemin/binaire]  (défaut : ./a1code)
Prérequis : python3, curl.
"""
import base64
import http.server
import json
import os
import pty
import select
import signal
import socketserver
import struct
import subprocess
import sys
import tempfile
import termios
import threading
import time
import unicodedata
import fcntl

BIN = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "./a1code")
STATE = {
    "mode": "ok",
    "hits": 0,
    "stop": None,
    "credits_hits": 0,
    "credits_gate": None,
    "last_body": None,
    "last_path": "",
    "models_hits": 0,
    "bodies": [],
    "gated_hits": (),
    "turn_started": None,
    "turn_gate": None,
    "parent_hits": 0,
}
MODELS_BODY = b'{"data":[{"id":"google/gemini-3.5-flash","name":"Gemini 3.5 Flash","context_length":1000000,"architecture":{"input_modalities":["text","image"],"output_modalities":["text"]},"supported_parameters":["tools"],"reasoning":{"supported_efforts":["high","medium","low","minimal"],"default_effort":"medium","default_enabled":true,"mandatory":true}},{"id":"meta/texte-seul","name":"Texte seul","context_length":128000,"architecture":{"input_modalities":["text"],"output_modalities":["text"]},"supported_parameters":["tools"]}]}'
MEME_VISION_BODY = b'{"data":[{"id":"meta/meme","name":"Meme","context_length":128000,"architecture":{"input_modalities":["text","image"],"output_modalities":["text"]},"supported_parameters":["tools"]}]}'
MEME_TEXTE_BODY = b'{"data":[{"id":"meta/meme","name":"Meme","context_length":128000,"architecture":{"input_modalities":["text"],"output_modalities":["text"]},"supported_parameters":["tools"]}]}'
SYNTAX_TEXT = """# Titre principal
### Sous-titre
**gras `code`**
voir https://ex.fr/a_b_ et ![img](https://ex.fr/i.png)
---
```diff
@@ -1,2 +1,2 @@
+ ajout
- retire
```
```blood
pub fn f() { /* début
suite */ let x = 1 }
```
| Nom | 言語 |
|---|---|
| Alice | 日本語 |

fin"""
PNG_BYTES = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")
PNG_B64 = base64.b64encode(PNG_BYTES).decode("ascii")
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
MAX_IMAGE_BYTES = 4_194_304
def _char_width(ch):
    if unicodedata.combining(ch):
        return 0
    if unicodedata.category(ch) in ("Mn", "Me", "Cf"):
        return 0
    if unicodedata.east_asian_width(ch) in ("W", "F"):
        return 2
    return 1


class Screen:
    """Émulateur minimal du terminal de la TUI (grille de cellules).

    Le rendu de la TUI est différentiel : après un changement, seuls les
    caractères modifiés sont réémis entre des mouvements de curseur ANSI
    (par exemple un simple `2` quand `en file (1)` devient `en file (2)`).
    `strip_ansi` ne suffit donc pas à vérifier une notice complète ; cette
    grille reconstruit le texte réellement affiché.
    """

    def __init__(self, rows=45, cols=140):
        self.rows = rows
        self.cols = cols
        self.grid = [[" "] * cols for _ in range(rows)]
        self.row = 0
        self.col = 0
        self.saved = (0, 0)
        self.state = "text"
        self.csi = bytearray()
        self.osc_esc = False
        self.pending = bytearray()
        self.scroll_top = 0
        self.scroll_bottom = rows - 1

    def feed(self, data):
        for b in data:
            self._byte(b)

    def text(self):
        return "\n".join("".join(row).rstrip() for row in self.grid)

    def _byte(self, b):
        st = self.state
        if st == "text":
            if b == 0x1B:
                self.pending.clear()
                self.state = "esc"
            elif b == 0x0D:
                self.pending.clear()
                self.col = 0
            elif b == 0x0A:
                self.pending.clear()
                self.row = min(self.row + 1, self.rows - 1)
            elif b == 0x08:
                self.pending.clear()
                self.col = max(0, self.col - 1)
            elif b == 0x09:
                self.pending.clear()
                self.col = min(self.cols - 1, (self.col // 8 + 1) * 8)
            elif b >= 0x20 and b != 0x7F:
                self.pending.append(b)
                self._flush_utf8()
        elif st == "esc":
            if b == ord("["):
                self.csi.clear()
                self.state = "csi"
            elif b in (ord("]"), ord("P"), ord("_"), ord("^")):
                self.osc_esc = False
                self.state = "osc"
            elif b == ord("7"):
                self.saved = (self.row, self.col)
                self.state = "text"
            elif b == ord("8"):
                self.row, self.col = self.saved
                self.state = "text"
            elif b in (ord("("), ord(")")):
                self.state = "charset"
            else:
                self.state = "text"
        elif st == "charset":
            self.state = "text"
        elif st == "csi":
            if 0x40 <= b <= 0x7E:
                self._csi(self.csi.decode("ascii", "ignore"), chr(b))
                self.csi.clear()
                self.state = "text"
            else:
                self.csi.append(b)
                if len(self.csi) > 64:
                    self.csi.clear()
                    self.state = "text"
        elif st == "osc":
            if b == 0x07:
                self.state = "text"
            elif self.osc_esc and b == ord("\\"):
                self.state = "text"
            else:
                self.osc_esc = b == 0x1B

    def _flush_utf8(self):
        while self.pending:
            b0 = self.pending[0]
            if b0 < 0x80:
                n = 1
            elif 0xC2 <= b0 <= 0xDF:
                n = 2
            elif 0xE0 <= b0 <= 0xEF:
                n = 3
            elif 0xF0 <= b0 <= 0xF4:
                n = 4
            else:
                del self.pending[0]
                self._put("\ufffd")
                continue
            if len(self.pending) < n:
                return
            raw = bytes(self.pending[:n])
            del self.pending[:n]
            try:
                ch = raw.decode("utf-8")
            except UnicodeDecodeError:
                ch = "\ufffd"
            self._put(ch)

    def _put(self, ch):
        width = _char_width(ch)
        if width == 0:
            if self.col > 0:
                self.grid[self.row][self.col - 1] += ch
            return
        if self.col >= self.cols:
            return
        self.grid[self.row][self.col] = ch
        if width == 2 and self.col + 1 < self.cols:
            self.grid[self.row][self.col + 1] = ""
        self.col = min(self.cols, self.col + width)

    def _erase(self, row, start, end):
        for c in range(max(0, start), min(self.cols, end)):
            self.grid[row][c] = " "

    def _csi(self, raw, final):
        private = raw.startswith(("?", ">", "=", "<"))
        body = raw.lstrip("?>=" + "<")
        nums = []
        for part in body.split(";"):
            try:
                nums.append(int(part) if part else 0)
            except ValueError:
                nums.append(0)
        def arg(i=0, default=1):
            v = nums[i] if i < len(nums) else 0
            return v if v > 0 else default
        if final in ("h", "l") and private:
            return
        if final == "A":
            self.row = max(0, self.row - arg())
        elif final == "B":
            self.row = min(self.rows - 1, self.row + arg())
        elif final == "C":
            self.col = min(self.cols - 1, self.col + arg())
        elif final == "D":
            self.col = max(0, self.col - arg())
        elif final == "E":
            self.row = min(self.rows - 1, self.row + arg())
            self.col = 0
        elif final == "F":
            self.row = max(0, self.row - arg())
            self.col = 0
        elif final == "G":
            self.col = max(0, min(self.cols - 1, arg() - 1))
        elif final == "d":
            self.row = max(0, min(self.rows - 1, arg() - 1))
        elif final in ("H", "f"):
            self.row = max(0, min(self.rows - 1, arg(0) - 1))
            self.col = max(0, min(self.cols - 1, arg(1) - 1))
        elif final == "K":
            mode = nums[0] if nums else 0
            if mode == 0:
                self._erase(self.row, self.col, self.cols)
            elif mode == 1:
                self._erase(self.row, 0, self.col + 1)
            elif mode == 2:
                self._erase(self.row, 0, self.cols)
        elif final == "J":
            mode = nums[0] if nums else 0
            if mode in (2, 3):
                for r in range(self.rows):
                    self._erase(r, 0, self.cols)
            elif mode == 0:
                self._erase(self.row, self.col, self.cols)
                for r in range(self.row + 1, self.rows):
                    self._erase(r, 0, self.cols)
        elif final == "X":
            self._erase(self.row, self.col, self.col + arg())
        elif final == "P":
            n = arg()
            for c in range(self.col, self.cols - n):
                self.grid[self.row][c] = self.grid[self.row][c + n]
            self._erase(self.row, self.cols - n, self.cols)
        elif final == "@":
            n = arg()
            for c in range(self.cols - 1, self.col + n - 1, -1):
                self.grid[self.row][c] = self.grid[self.row][c - n]
            self._erase(self.row, self.col, self.col + n)
        elif final == "s":
            self.saved = (self.row, self.col)
        elif final == "u":
            self.row, self.col = self.saved
        elif final == "r" and not private:
            if not nums or nums[0] == 0:
                self.scroll_top = 0
                self.scroll_bottom = self.rows - 1
            else:
                top = max(0, min(self.rows - 1, nums[0] - 1))
                bottom = self.rows - 1
                if len(nums) > 1 and nums[1] > 0:
                    bottom = max(0, min(self.rows - 1, nums[1] - 1))
                if bottom < top:
                    top, bottom = bottom, top
                self.scroll_top = top
                self.scroll_bottom = bottom
        elif final in ("S", "T"):
            n = min(arg(), self.scroll_bottom - self.scroll_top + 1)
            if final == "S":
                for r in range(self.scroll_top, self.scroll_bottom + 1):
                    src = r + n
                    if src <= self.scroll_bottom:
                        self.grid[r] = self.grid[src]
                    else:
                        self.grid[r] = [" "] * self.cols
            else:
                for r in range(self.scroll_bottom, self.scroll_top - 1, -1):
                    src = r - n
                    if src >= self.scroll_top:
                        self.grid[r] = self.grid[src]
                    else:
                        self.grid[r] = [" "] * self.cols


def reset_backend(mode="ok", gated_hits=(), turn_gate=None, turn_started=None, credits_gate=None):
    STATE.update(
        mode=mode,
        hits=0,
        stop=threading.Event(),
        credits_hits=0,
        credits_gate=credits_gate,
        last_body=None,
        last_path="",
        models_hits=0,
        bodies=[],
        gated_hits=tuple(gated_hits),
        turn_started=turn_started,
        turn_gate=turn_gate,
        parent_hits=0,
    )


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *args):
        pass

    def do_GET(self):
        body = None
        if self.path.startswith("/meme-vision/v1/models"):
            body = MEME_VISION_BODY
        elif self.path.startswith("/meme-texte/v1/models"):
            body = MEME_TEXTE_BODY
        elif self.path.startswith("/v1/models"):
            body = MODELS_BODY
        if body is not None:
            STATE["models_hits"] += 1
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            self.wfile.flush()
            return
        if self.path.endswith("/credits"):
            STATE["credits_hits"] += 1
            gate = STATE.get("credits_gate")
            if gate is not None:
                gate.wait(25.0)
            body = b'{"error":"smoke"}'
            try:
                self.send_response(500)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                self.wfile.flush()
            except OSError:
                pass
            return
        self.send_error(404)

    @staticmethod
    def _sse_chunk(model, delta, finish_reason=None):
        payload = {
            "id": "chatcmpl-smoke",
            "object": "chat.completion.chunk",
            "model": model,
            "choices": [{"index": 0, "delta": delta, "finish_reason": finish_reason}],
        }
        return "data: %s\n\n" % json.dumps(payload, ensure_ascii=False)

    def _subagents_sse(self, req):
        model = req.get("model") or "test-model"
        if model == "meta/texte-seul":
            events = [
                self._sse_chunk(model, {"role": "assistant", "content": "sous-agent ok"}),
                self._sse_chunk(model, {"content": ""}, "stop"),
                "data: [DONE]\n\n",
            ]
            return "".join(events).encode("utf-8")
        STATE["parent_hits"] += 1
        parent_hit = STATE["parent_hits"]
        if parent_hit == 1:
            args = json.dumps({"limit": 20})
            delta = {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {
                        "index": 0,
                        "id": "call_list_models_1",
                        "type": "function",
                        "function": {"name": "list_models", "arguments": args},
                    }
                ],
            }
            events = [
                self._sse_chunk(model, delta),
                self._sse_chunk(model, {"content": ""}, "tool_calls"),
                "data: [DONE]\n\n",
            ]
        elif parent_hit == 2:
            args = json.dumps(
                {
                    "prompt": "réponds ok",
                    "description": "audit sous-agent",
                    "agent": "general",
                    "model": "meta/texte-seul",
                },
                ensure_ascii=False,
            )
            delta = {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {
                        "index": 0,
                        "id": "call_task_1",
                        "type": "function",
                        "function": {"name": "task", "arguments": args},
                    }
                ],
            }
            events = [
                self._sse_chunk(model, delta),
                self._sse_chunk(model, {"content": ""}, "tool_calls"),
                "data: [DONE]\n\n",
            ]
        else:
            events = [
                self._sse_chunk(model, {"role": "assistant", "content": "sous-agent termine"}),
                self._sse_chunk(model, {"content": ""}, "stop"),
                "data: [DONE]\n\n",
            ]
        return "".join(events).encode("utf-8")

    def _live_tool_sse(self, req):
        model = req.get("model") or "test-model"
        STATE["parent_hits"] += 1
        parent_hit = STATE["parent_hits"]
        if parent_hit == 1:
            args = json.dumps({"limit": 5})
            delta = {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {
                        "index": 0,
                        "id": "call_live_models_1",
                        "type": "function",
                        "function": {"name": "list_models", "arguments": args},
                    }
                ],
            }
            events = [
                self._sse_chunk(model, delta),
                self._sse_chunk(model, {"content": ""}, "tool_calls"),
                "data: [DONE]\n\n",
            ]
        else:
            events = [
                self._sse_chunk(model, {"role": "assistant", "content": "réponse finale"}),
                self._sse_chunk(model, {"content": ""}, "stop"),
                "data: [DONE]\n\n",
            ]
        return "".join(events).encode("utf-8")

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n)
        STATE["hits"] += 1
        hit = STATE["hits"]
        try:
            req = json.loads(raw.decode("utf-8")) if raw else {}
        except Exception:
            req = {}
        STATE["last_body"] = req
        STATE["last_path"] = self.path
        STATE["bodies"].append(req)
        if STATE["mode"] == "hang":
            stop = STATE.get("stop")
            if stop is not None:
                stop.wait(25.0)
            return
        if hit in STATE.get("gated_hits", ()):
            started = STATE.get("turn_started")
            if started is not None:
                started.set()
            gate = STATE.get("turn_gate")
            if gate is not None:
                gate.wait(15.0)
        if STATE["mode"] == "subagents":
            body = self._subagents_sse(req)
        elif STATE["mode"] == "live_tool":
            body = self._live_tool_sse(req)
        elif STATE["mode"] == "syntax":
            model = req.get("model") or "test-model"
            body = "".join(
                [
                    self._sse_chunk(model, {"role": "assistant", "content": SYNTAX_TEXT}),
                    self._sse_chunk(model, {"content": ""}, "stop"),
                    "data: [DONE]\n\n",
                ]
            ).encode("utf-8")
        else:
            body = b'data: {"choices":[{"delta":{"content":"texte-a-copier"}}]}\n\ndata: [DONE]\n\n'
        try:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            self.wfile.write(body)
            self.wfile.flush()
        except OSError:
            pass


class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address):
        pass


BASE = ""
ROOT = ""


def base_env(work_dir, extra=None):
    env = {k: v for k, v in os.environ.items() if "proxy" not in k.lower()}
    env.update(
        A1CODE_MODEL="test-model",
        A1CODE_API_KEY="dummy",
        A1CODE_API_BASE=BASE,
        A1CODE_CONFIG=os.path.join(work_dir, "cfg.toml"),
        XDG_CONFIG_HOME=os.path.join(work_dir, "xdg"),
        XDG_CACHE_HOME=os.path.join(work_dir, "cache"),
        PWD=work_dir,
        TERM="xterm-256color",
    )
    if extra:
        env.update(extra)
    return env


class Tui:
    def __init__(self, work_dir, extra=None):
        self.work = work_dir
        self.master, slave = pty.openpty()
        rows, cols = 45, 140
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
        self.screen = Screen(rows, cols)
        self.proc = subprocess.Popen(
            [BIN, "tui"],
            cwd=work_dir,
            env=base_env(work_dir, extra),
            stdin=slave,
            stdout=slave,
            stderr=slave,
            close_fds=True,
            start_new_session=True,
        )
        os.close(slave)
        self.buf = b""
        if not self.wait_for(lambda b: b"/help pour les commandes" in b or b"a1code" in b, 5.0):
            tail = self.buf[-600:]
            self.close()
            raise AssertionError("TUI: écran initial non rendu (%r)" % (tail,))

    def read(self, timeout=0.05):
        if timeout <= 0:
            return
        try:
            ready, _, _ = select.select([self.master], [], [], timeout)
            if ready:
                chunk = os.read(self.master, 65536)
                if chunk:
                    self.buf += chunk
                    self.screen.feed(chunk)
        except OSError:
            pass

    def screen_text(self):
        return self.screen.text()

    def send(self, data):
        if isinstance(data, str):
            data = data.encode()
        os.write(self.master, data)

    def wait_for(self, pred, timeout):
        deadline = time.monotonic() + timeout
        while True:
            if pred(self.buf):
                return True
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return pred(self.buf)
            self.read(min(0.05, remaining))

    def wait_exit(self, timeout=2.5):
        try:
            self.proc.wait(timeout=timeout)
            return True
        except subprocess.TimeoutExpired:
            return False

    def close(self):
        try:
            os.killpg(self.proc.pid, signal.SIGKILL)
        except OSError:
            pass
        try:
            self.proc.wait(timeout=2)
        except Exception:
            pass
        try:
            os.close(self.master)
        except OSError:
            pass


def run_ask(work_dir):
    p = subprocess.run(
        [BIN, "ask", "--new", "--approve", "salut"],
        cwd=work_dir,
        env=base_env(work_dir),
        capture_output=True,
        text=True,
        timeout=20,
    )
    if p.returncode != 0 or p.stdout.strip() != "texte-a-copier":
        raise AssertionError("ask setup: rc=%d out=%r err=%r" % (p.returncode, p.stdout, p.stderr))


def read_journal(work_dir):
    path = os.path.join(work_dir, ".a1code", "session.jsonl")
    if not os.path.exists(path):
        return ""
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


def wait_until(pred, timeout, reader=None):
    deadline = time.monotonic() + timeout
    while True:
        if pred():
            return True
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return pred()
        if reader is not None:
            reader.read(min(0.02, remaining))
        else:
            time.sleep(min(0.01, remaining))


def wait_posts(count, timeout=4.0, reader=None):
    return wait_until(lambda: len(STATE["bodies"]) >= count and STATE["hits"] >= count, timeout, reader)


def wait_turns(work_dir, count, timeout=3.0, reader=None):
    return wait_until(lambda: read_journal(work_dir).count('"TurnFinished"') >= count, timeout, reader)


def wait_placeholder(t, timeout=2.0):
    return t.wait_for(lambda b: b"/help pour les commandes" in b, timeout)


def wait_home(t, timeout=2.0):
    # Après fermeture d'un écran plein (aide/menu), le rendu différentiel peut
    # ne pas réémettre la placeholder : le footer avec crédits est son marqueur.
    return t.wait_for(lambda b: b"/help pour les commandes" in b or "crédits ".encode() in b, timeout)


def state_has_model_cache(work):
    return os.path.exists(os.path.join(work, "models_cache.json"))


def model_cache_has_base(work, base):
    path = os.path.join(work, "models_cache.json")
    try:
        with open(path, "r", encoding="utf-8") as f:
            rows = json.load(f)
    except (OSError, ValueError):
        return False
    if not isinstance(rows, list) or not rows:
        return False
    return all(isinstance(row, dict) and row.get("catalog_base") == base for row in rows)


def select_models_refresh(t):
    t.buf = b""
    t.send("/models refresh\r")
    if not wait_until(lambda: STATE["models_hits"] >= 1, 2.0, t):
        raise AssertionError("models refresh: GET /models non reçu")
    if not wait_until(lambda: state_has_model_cache(t.work), 2.0, t):
        raise AssertionError("models refresh: cache modèles non écrit")
    t.buf = b""
    t.send("\x1b")
    if not wait_home(t, 2.0):
        raise AssertionError("models refresh: retour accueil absent")


def slow_credits_scenario(work_dir, extra=None):
    """GET /credits bloqué : la sonde périodique doit être annulée en fin de
    tour (2e prompt traité vite) et le worker de crédits à /exit."""
    os.makedirs(work_dir)
    gate = threading.Event()
    credits_gate = threading.Event()
    started = threading.Event()
    reset_backend(mode="gated", gated_hits=(1,), turn_gate=gate, turn_started=started, credits_gate=credits_gate)
    t = Tui(work_dir, extra)
    try:
        t.send("salut\r")
        if not wait_until(started.is_set, 2.0, t):
            raise AssertionError("crédits lents: premier POST non reçu")
        # La sonde périodique attend 2 s (production) : on libère le tour dès
        # qu'elle a réellement émis son deuxième GET /credits bloqué.
        if not wait_until(lambda: STATE["credits_hits"] >= 2, 3.2, t):
            raise AssertionError("crédits lents: sonde périodique non lancée (hits=%d)" % STATE["credits_hits"])
        gate.set()
        if not wait_turns(work_dir, 1, 3.0, t):
            raise AssertionError("crédits lents: premier tour non terminé")
        t0 = time.monotonic()
        t.send("encore\r")
        if not wait_posts(2, 1.5, t):
            raise AssertionError("crédits lents: second tour retardé par la sonde (%s)" % (extra,))
        elapsed = time.monotonic() - t0
        if elapsed > 1.5:
            raise AssertionError("crédits lents: second prompt reçu après %.2fs" % elapsed)
        if not wait_turns(work_dir, 2, 2.0, t):
            raise AssertionError("crédits lents: second tour non terminé")
        # Le GET /credits initial du worker pend toujours : /exit doit l'annuler.
        t.send("/exit\r")
        if not t.wait_exit(2.0):
            raise AssertionError("crédits lents: /exit bloqué (%s)" % (extra,))
    finally:
        gate.set()
        credits_gate.set()
        t.close()


def effort_scenario(work_dir):
    """/effort : menu selon supported_efforts, reasoning.effort envoyé au POST
    seulement pour un choix explicite, none refusé si mandatory."""
    os.makedirs(work_dir)
    reset_backend()
    t = Tui(work_dir, {"A1CODE_MODEL": "google/gemini-3.5-flash"})
    try:
        select_models_refresh(t)
        t.buf = b""
        t.send("/effort\r")
        # Le rendu différentiel peut ne réémettre que le suffixe d'une ligne
        # inchangée : vérifier la grille d'écran, pas seulement les octets bruts.
        if not wait_until(lambda: "effort de raisonnement" in t.screen_text() and "minimal" in t.screen_text() and "défaut" in t.screen_text(), 2.0, t):
            raise AssertionError("/effort: menu des supported_efforts absent")
        # Le menu sélectionne « défaut » (dernier) : flèche haut -> minimal.
        t.send(b"\x1b[A")
        t.send("\r")
        if not wait_until(lambda: "effort : minimal" in t.screen_text(), 2.0, t):
            raise AssertionError("/effort: choix minimal non appliqué")
        t.buf = b""
        t.send("/effort none\r")
        if not wait_until(lambda: "non supporté" in t.screen_text(), 2.0, t):
            raise AssertionError("/effort: none accepté pour un modèle mandatory")
        STATE["last_body"] = None
        t.send("salut\r")
        if not wait_until(lambda: STATE["last_body"] is not None and STATE["last_body"].get("reasoning", {}).get("effort") == "minimal", 4.0, t):
            raise AssertionError("/effort: reasoning.effort minimal absent du POST (%r)" % (STATE["last_body"],))
        if not wait_turns(work_dir, 1, 3.0, t):
            raise AssertionError("/effort: premier tour non terminé")
        t.buf = b""
        t.send("/effort off\r")
        if not wait_until(lambda: "effort : défaut" in t.screen_text(), 2.0, t):
            raise AssertionError("/effort: retour au défaut absent")
        STATE["last_body"] = None
        t.send("encore\r")
        if not wait_until(lambda: STATE["last_body"] is not None, 4.0, t):
            raise AssertionError("/effort: second POST non reçu")
        if "reasoning" in STATE["last_body"]:
            raise AssertionError("/effort: reasoning présent alors que le défaut est sélectionné (%r)" % (STATE["last_body"],))
        t.send("/exit\r")
        if not t.wait_exit(2.0):
            raise AssertionError("/effort: /exit bloqué")
    finally:
        t.close()


def make_fake_powershell(root):
    """Faux powershell.exe pour le backend WSL : lit un fichier image (ou
    NO_IMAGE) ; si demandé, signale son démarrage puis attend un fichier de
    libération (pilotage par événements, sans délai fixe)."""
    bindir = os.path.join(root, "fake-clip-bin")
    os.makedirs(bindir, exist_ok=True)
    path = os.path.join(bindir, "powershell.exe")
    script = """#!/usr/bin/env python3
import base64, os, sys, time
log = os.environ.get("A1CODE_TEST_CLIP_LOG", "")
if log:
    with open(log, "a") as f:
        f.write("x")
pid_file = os.environ.get("A1CODE_TEST_CLIP_PID", "")
if pid_file:
    with open(pid_file, "w") as marker:
        marker.write(str(os.getpid()))
started = os.environ.get("A1CODE_TEST_CLIP_STARTED", "")
if started:
    with open(started, "w") as marker:
        marker.write("started")
delay = float(os.environ.get("A1CODE_TEST_CLIP_DELAY", "0"))
if delay > 0:
    time.sleep(delay)
release = os.environ.get("A1CODE_TEST_CLIP_RELEASE", "")
if release:
    deadline = time.monotonic() + 10.0
    while not os.path.exists(release):
        if time.monotonic() >= deadline:
            sys.exit(1)
        time.sleep(0.002)
p = os.environ.get("A1CODE_TEST_CLIP_FILE", "")
if not p:
    sys.stdout.write("NO_IMAGE")
    sys.exit(0)
with open(p, "rb") as f:
    raw = f.read()
if os.environ.get("A1CODE_TEST_CLIP_TOO_LARGE") == "1":
    sys.stdout.write("TOO_LARGE")
elif os.environ.get("A1CODE_TEST_CLIP_HUGE") == "1":
    sys.stdout.write("A" * 6000000)
else:
    sys.stdout.write(base64.b64encode(raw).decode("ascii"))
"""
    with open(path, "w", encoding="utf-8") as f:
        f.write(script)
    os.chmod(path, 0o755)
    return bindir


def image_env(work_dir, bindir, clip_file, clip_delay="0", clip_started=None, clip_release=None, clip_log=None, clip_pid=None):
    path = bindir + os.pathsep + os.environ.get("PATH", "")
    env = {
        "PATH": path,
        "WSL_DISTRO_NAME": "a1code-smoke",
        "A1CODE_MODEL": "google/gemini-3.5-flash",
        "A1CODE_TEST_CLIP_FILE": clip_file,
        "A1CODE_TEST_CLIP_DELAY": clip_delay,
    }
    if clip_started:
        env["A1CODE_TEST_CLIP_STARTED"] = clip_started
    if clip_release:
        env["A1CODE_TEST_CLIP_RELEASE"] = clip_release
    if clip_log:
        env["A1CODE_TEST_CLIP_LOG"] = clip_log
    if clip_pid:
        env["A1CODE_TEST_CLIP_PID"] = clip_pid
    return env


def user_messages(req):
    return [m for m in (req or {}).get("messages", []) if m.get("role") == "user"]


def assert_image_parts(req, text, expected_b64):
    users = user_messages(req)
    if not users:
        raise AssertionError("image: aucun message user dans le POST")
    content = users[-1].get("content")
    if not isinstance(content, list):
        raise AssertionError("image: content user n'est pas un tableau multipart (%r)" % (content,))
    if content[0] != {"type": "text", "text": text}:
        raise AssertionError("image: partie texte absente ou mal placée (%r)" % (content[0],))
    if len(content) != 2 or content[1].get("type") != "image_url":
        raise AssertionError("image: une seule partie image_url attendue (%r)" % (content,))
    url = content[1].get("image_url", {}).get("url", "")
    if url != "data:image/png;base64," + expected_b64:
        raise AssertionError("image: data URL Base64 différente des octets attendus")


def copy_scenario(work_dir):
    os.makedirs(work_dir)
    reset_backend()
    run_ask(work_dir)
    t = Tui(work_dir)
    try:
        t.send("/copy\r")
        osc = b"\x1b]52;c;" + base64.b64encode(b"texte-a-copier") + b"\x07"
        if not t.wait_for(lambda b: osc in b, 2.0):
            raise AssertionError("/copy: séquence OSC 52 absente")
        t.buf = b""
        t.send("/help\r")
        if not t.wait_for(lambda b: b"/copy" in b and b"!<commande>" in b, 2.0):
            raise AssertionError("/help: /copy ou !<commande> absent")
        t.buf = b""
        t.send("\x1b")
        if not wait_home(t, 2.0):
            raise AssertionError("/help: fermeture par Échap non rendue")
        # La fermeture restaure « /help » dans la saisie (aide ouverte par commande).
        t.send(b"\x15")
        t.send("/exit\r")
        if not t.wait_exit(2.0):
            raise AssertionError("/exit: la TUI ne quitte pas")
    finally:
        t.close()


def no_sleep37():
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        try:
            with open("/proc/%s/cmdline" % pid, "rb") as f:
                parts = f.read().split(b"\x00")
            if parts[:2] == [b"sleep", b"37"]:
                return False
        except OSError:
            pass
    return True


def bang_scenario(work_dir):
    os.makedirs(work_dir)
    reset_backend()
    t = Tui(work_dir)
    try:
        t.send("!echo bonjour-smoke\r")
        if not t.wait_for(lambda b: b"bonjour-smoke" in b, 3.0):
            raise AssertionError("!cmd: sortie absente de la TUI")
        if "bonjour-smoke" in read_journal(work_dir):
            raise AssertionError("!cmd: sortie journalisée")
        if not wait_placeholder(t, 2.0):
            raise AssertionError("!cmd: retour à la saisie absent après echo")
        marker = os.path.join(work_dir, "sentinel-smoke")
        t.buf = b""
        t.send("!touch sentinel-smoke\r")
        if not t.wait_for(lambda b: b"Oui (une fois)" in b, 2.0):
            raise AssertionError("!cmd: approbation absente")
        t.buf = b""
        t.send("n")
        if not wait_placeholder(t, 2.0):
            raise AssertionError("!cmd: refus non terminé")
        if os.path.exists(marker):
            raise AssertionError("!cmd: commande exécutée après refus")
        t.buf = b""
        t.send("!touch sentinel-smoke\r")
        if not t.wait_for(lambda b: b"Oui (une fois)" in b, 2.0):
            raise AssertionError("!cmd: seconde approbation absente")
        t.send("y")
        if not wait_until(lambda: os.path.exists(marker), 2.0, t):
            raise AssertionError("!cmd: commande non exécutée après approbation")
        if not wait_placeholder(t, 2.0):
            raise AssertionError("!cmd: retour à la saisie absent après touch")
        # !sleep 37 interrompu par Échap
        t.buf = b""
        t.send("!sleep 37\r")
        if not t.wait_for(lambda b: b"Oui (une fois)" in b, 2.0):
            raise AssertionError("!cmd: approbation sleep absente")
        t.send("y")
        if not wait_until(lambda: not no_sleep37(), 2.0, t):
            raise AssertionError("!cmd: sleep 37 jamais lancé")
        t.buf = b""
        t.send("\x1b")
        if not t.wait_for(lambda b: "commande annulée".encode() in b, 2.0):
            raise AssertionError("!cmd: sortie d'annulation absente")
        if not wait_placeholder(t, 2.0):
            raise AssertionError("!cmd: retour à la saisie absent après annulation")
        t.send("/exit\r")
        if not t.wait_exit(2.0):
            raise AssertionError("!cmd interrompu: /exit bloqué")
        if not no_sleep37():
            raise AssertionError("!cmd: processus sleep 37 encore vivant après Échap")
    finally:
        t.close()


def cancel_scenario(work_dir):
    """Échap pendant l'attente des en-têtes avec BLOOD_THREADS=1."""
    os.makedirs(work_dir)
    reset_backend(mode="hang")
    t = Tui(work_dir, {"BLOOD_THREADS": "1"})
    try:
        t.send("salut\r")
        if not wait_posts(1, 2.0, t):
            raise AssertionError("annulation: requête non reçue par le serveur")
        t.send("\x1b")
        if not wait_until(lambda: "annulé" in read_journal(work_dir), 3.0, t):
            raise AssertionError("annulation (BLOOD_THREADS=1): TurnFinished annulé absent")
        t.send("/exit\r")
        if not t.wait_exit(2.0):
            raise AssertionError("annulation (BLOOD_THREADS=1): /exit bloqué")
    finally:
        STATE["stop"].set()
        t.close()


def image_file_and_journal_scenario(root, bindir, clip_file):
    """Modèle vision, /image avec espace, POST multipart, journal sans Base64,
    tour suivant sans image, collage presse-papiers/retrait, puis deux images
    de 4 Mio (corps JSON > 10 Mio, un seul POST exact)."""
    os.makedirs(root)
    work = os.path.join(root, "work")
    os.makedirs(os.path.join(work, "captures"))
    pic = os.path.join(work, "captures", "bug shot.png")
    with open(pic, "wb") as f:
        f.write(PNG_BYTES)
    with open(clip_file, "wb") as f:
        f.write(PNG_BYTES)
    reset_backend()
    t = Tui(work, image_env(work, bindir, clip_file))
    try:
        t.send("/models refresh\r")
        if not wait_until(lambda: STATE["models_hits"] >= 1, 2.0, t):
            raise AssertionError("image: GET /models non reçu")
        if not wait_until(lambda: state_has_model_cache(work), 2.0, t):
            raise AssertionError("image: cache modèles non écrit")
        t.buf = b""
        t.send("\x1b")
        if not wait_home(t, 2.0):
            raise AssertionError("image: retour accueil absent après /models")
        t.buf = b""
        t.send('/image "captures/bug shot.png"\r')
        if not t.wait_for(lambda b: "[Image 1 · PNG ·".encode() in b and "image jointe".encode() in b, 2.0):
            raise AssertionError("image: /image n'affiche pas la pièce jointe")
        if STATE["hits"] != 0:
            raise AssertionError("image: /image a envoyé un POST prématuré")
        t.send("décris image fichier\r")
        if not wait_posts(1, 4.0, t):
            raise AssertionError("image: POST après /image non reçu")
        assert_image_parts(STATE["last_body"], "décris image fichier", PNG_B64)
        if not wait_turns(work, 1, 3.0, t):
            raise AssertionError("image: premier tour terminé absent")
        journal = read_journal(work)
        if '"image_note"' not in journal or "Image 1 · PNG" not in journal:
            raise AssertionError("image: libellé de pièce absent du journal")
        if PNG_B64 in journal:
            raise AssertionError("image: Base64 présent dans le journal (doit rester en mémoire)")
        # Tour suivant sans nouvelle pièce : l'image ne doit pas être rejouée.
        t.buf = b""
        t.send("encore texte\r")
        if not wait_posts(2, 4.0, t):
            raise AssertionError("image: POST du tour suivant non reçu")
        next_users = user_messages(STATE["last_body"])
        if not next_users or next_users[-1].get("content") != "encore texte":
            raise AssertionError("image: tour suivant doit envoyer un content texte simple (%r)" % (next_users[-1:],))
        if "image_url" in json.dumps(STATE["last_body"], ensure_ascii=False):
            raise AssertionError("image: image rejouée au tour suivant sans nouveau collage")
        if not wait_turns(work, 2, 3.0, t):
            raise AssertionError("image: deuxième tour terminé absent")
        # Collage Alt+V (backend PowerShell simulé) puis retrait et nouveau collage.
        t.buf = b""
        t.send(b"\x1bv")
        if not t.wait_for(lambda b: "[Image 1 · PNG ·".encode() in b and "image jointe".encode() in b, 3.0):
            raise AssertionError("image: Alt+V n'ajoute pas l'image du presse-papiers")
        if STATE["hits"] != 2:
            raise AssertionError("image: Alt+V ne doit déclencher aucun POST")
        t.buf = b""
        t.send("/image remove 1\r")
        if not t.wait_for(lambda b: "retirées".encode() in b, 2.0):
            raise AssertionError("image: /image remove 1 n'efface pas la pièce")
        t.buf = b""
        t.send("/paste-image\r")
        if not t.wait_for(lambda b: "[Image 1 · PNG ·".encode() in b and "image jointe".encode() in b, 3.0):
            raise AssertionError("image: /paste-image n'ajoute pas l'image")
        t.send("colle\r")
        if not wait_posts(3, 4.0, t):
            raise AssertionError("image: POST après collage non reçu")
        assert_image_parts(STATE["last_body"], "colle", PNG_B64)
        if not wait_turns(work, 3, 3.0, t):
            raise AssertionError("image: troisième tour terminé absent")
        # Deux images de 4 Mio : 8 Mio binaires -> Base64 > 10 Mio, le corps
        # JSON doit être fragmenté en directives curl sans perdre un octet.
        big1 = PNG_SIGNATURE + (b"A" * (MAX_IMAGE_BYTES - len(PNG_SIGNATURE)))
        big2 = PNG_SIGNATURE + (b"B" * (MAX_IMAGE_BYTES - len(PNG_SIGNATURE)))
        with open(os.path.join(work, "big1.png"), "wb") as f:
            f.write(big1)
        with open(os.path.join(work, "big2.png"), "wb") as f:
            f.write(big2)
        t.buf = b""
        t.send("/image big1.png\r")
        if not t.wait_for(lambda b: "[Image 1 · PNG · 4096 Kio]".encode() in b, 3.0):
            raise AssertionError("image: première image de 4 Mio non ajoutée")
        t.buf = b""
        t.send("/image big2.png\r")
        if not t.wait_for(lambda b: "[Image 2 · PNG · 4096 Kio]".encode() in b, 3.0):
            raise AssertionError("image: seconde image de 4 Mio non ajoutée")
        t.send("deux grosses\r")
        if not wait_posts(4, 10.0, t):
            raise AssertionError("image: POST avec deux images de 4 Mio non reçu")
        big_users = user_messages(STATE["bodies"][3])
        content = big_users[-1].get("content") if big_users else None
        if not isinstance(content, list) or len(content) != 3:
            raise AssertionError("image: deux parties image_url attendues (%r)" % (content,))
        if content[0] != {"type": "text", "text": "deux grosses"}:
            raise AssertionError("image: texte des deux images incorrect (%r)" % (content[0],))
        expected1 = "data:image/png;base64," + base64.b64encode(big1).decode("ascii")
        expected2 = "data:image/png;base64," + base64.b64encode(big2).decode("ascii")
        if content[1].get("type") != "image_url" or content[1].get("image_url", {}).get("url", "") != expected1:
            raise AssertionError("image: première image de 4 Mio altérée ou absente")
        if content[2].get("type") != "image_url" or content[2].get("image_url", {}).get("url", "") != expected2:
            raise AssertionError("image: seconde image de 4 Mio altérée ou absente")
        if not wait_turns(work, 4, 4.0, t):
            raise AssertionError("image: tour avec les deux images non terminé")
        journal = read_journal(work)
        marker64 = expected1[len("data:image/png;base64,"):][:64]
        if marker64 in journal:
            raise AssertionError("image: Base64 de 4 Mio présent dans le journal")
        t.send("/exit\r")
        if not t.wait_exit(2.0):
            raise AssertionError("image: /exit bloqué")
    finally:
        t.close()


def remove_image_keyboard_mouse_scenario(root, bindir, clip_file):
    """Deux images jointes : retrait au clavier (↓, →, Suppr), vérification que
    l'autre passe en `Image 1`, puis retrait de la restante par clic souris SGR
    sur son `×` (coordonnées lues sur l'écran capturé) ; aucun POST."""
    os.makedirs(root)
    for name in ("capture1.png", "capture2.png"):
        with open(os.path.join(root, name), "wb") as f:
            f.write(PNG_BYTES)
    with open(clip_file, "wb") as f:
        f.write(PNG_BYTES)
    reset_backend()
    t = Tui(root, image_env(root, bindir, clip_file))
    try:
        t.send("/models refresh\r")
        if not wait_until(lambda: STATE["models_hits"] >= 1, 2.0, t):
            raise AssertionError("retrait image: GET /models non reçu")
        if not wait_until(lambda: state_has_model_cache(root), 2.0, t):
            raise AssertionError("retrait image: cache modèles non écrit")
        t.buf = b""
        t.send("\x1b")
        if not wait_home(t, 2.0):
            raise AssertionError("retrait image: retour accueil absent")
        t.buf = b""
        t.send("/image capture1.png\r")
        if not t.wait_for(lambda b: "[Image 1 · PNG ·".encode() in b and "image jointe".encode() in b, 2.0):
            raise AssertionError("retrait image: première image non jointe")
        t.buf = b""
        t.send("/image capture2.png\r")
        if not wait_until(lambda: "[Image 2 · PNG ·" in t.screen_text(), 2.0, t):
            raise AssertionError("retrait image: seconde image non jointe")
        if STATE["hits"] != 0:
            raise AssertionError("retrait image: POST prématuré après /image")
        # Focus clavier : ↓ (dernière ligne), → vers l'image 2, Suppr.
        t.buf = b""
        t.send(b"\x1b[B")
        if not wait_until(lambda: "choisir" in t.screen_text(), 2.0, t):
            raise AssertionError("retrait image: ↓ n'ouvre pas la sélection")
        t.buf = b""
        t.send(b"\x1b[C\x1b[3~")
        if not wait_until(
            lambda: "[Image 2" not in t.screen_text()
            and "[Image 1 · PNG ·" in t.screen_text()
            and "image retirée" in t.screen_text(),
            2.0,
            t,
        ):
            raise AssertionError("retrait image: Suppr clavier n'a pas retiré l'image 2 (%r)" % (t.screen_text(),))
        if STATE["hits"] != 0:
            raise AssertionError("retrait image: POST après retrait clavier")
        # Coordonnées exactes du × de la chip restante sur l'écran capturé.
        row_idx = None
        x_col = None
        for r in range(t.screen.rows):
            line = "".join(t.screen.grid[r])
            pos = line.find("[Image 1 · PNG ·")
            if pos >= 0:
                xpos = line.find("×", pos)
                if xpos >= 0:
                    row_idx = r
                    x_col = xpos
                    break
        if row_idx is None or x_col is None:
            raise AssertionError("retrait image: × introuvable sur l'écran (%r)" % (t.screen_text(),))
        # SGR 1006 est 1-based (col+1, row+1) ; Blood le décode en 0-based.
        t.buf = b""
        t.send(("\x1b[<0;%d;%dM\x1b[<0;%d;%dm" % (x_col + 1, row_idx + 1, x_col + 1, row_idx + 1)).encode())
        if not wait_until(
            lambda: "[Image 1" not in t.screen_text()
            and "↓ choisir" not in t.screen_text()
            and "images retirées" in t.screen_text(),
            2.0,
            t,
        ):
            raise AssertionError("retrait image: clic souris × n'a pas retiré la dernière image (%r)" % (t.screen_text(),))
        if STATE["hits"] != 0:
            raise AssertionError("retrait image: un POST est parti après suppression des images")
        t.send("/exit\r")
        if not t.wait_exit(2.0):
            raise AssertionError("retrait image: /exit bloqué")
    finally:
        t.close()


def clipboard_async_queue_scenario(root, bindir, clip_file):
    """Collage pendant une réponse : UI réactive, Entrée pendant la capture
    sans POST, capture terminée hors boucle UI, puis message mis en file avec
    son image ; le brouillon tapé ensuite survit au drainage de la file."""
    os.makedirs(root)
    with open(clip_file, "wb") as f:
        f.write(PNG_BYTES)
    started_file = os.path.join(root, "clip-started")
    release_file = os.path.join(root, "clip-release")
    turn_started = threading.Event()
    turn_gate = threading.Event()
    reset_backend(mode="gated", gated_hits=(1,), turn_gate=turn_gate, turn_started=turn_started)
    t = Tui(root, image_env(root, bindir, clip_file, clip_started=started_file, clip_release=release_file))
    try:
        select_models_refresh(t)
        t.buf = b""
        t.send("premier\r")
        if not wait_until(turn_started.is_set, 3.0, t):
            raise AssertionError("collage async: premier POST non reçu")
        # Le serveur retient la réponse : la saisie et le collage restent réactifs.
        t.buf = b""
        t.send("brouillon")
        if not t.wait_for(lambda b: b"brouillon" in b, 1.0):
            raise AssertionError("collage async: saisie bloquée pendant la réponse")
        t.buf = b""
        t.send(b"\x1bv")
        if not wait_until(lambda: os.path.exists(started_file), 2.0, t):
            raise AssertionError("collage async: capture jamais démarrée")
        if not t.wait_for(lambda b: "lecture du presse-papiers".encode() in b, 1.0):
            raise AssertionError("collage async: la lecture n'est pas annoncée immédiatement")
        t.buf = b""
        t.send("-suite")
        if not t.wait_for(lambda b: b"-suite" in b, 1.0):
            raise AssertionError("collage async: la boucle UI est bloquée par la capture")
        if "image jointe".encode() in t.buf:
            raise AssertionError("collage async: capture terminée trop tôt pour le test")
        # Entrée pendant la capture : aucune mise en file ni envoi sans l'image.
        t.buf = b""
        t.send("\r")
        if not t.wait_for(lambda b: "lecture en cours".encode() in b, 1.0):
            raise AssertionError("collage async: Entrée pendant capture n'avertit pas")
        if STATE["hits"] != 1 or "en file" in t.buf.decode("utf-8", "replace"):
            raise AssertionError("collage async: Entrée pendant capture a envoyé/mis en file le texte seul")
        with open(release_file, "w") as f:
            f.write("go")
        if not t.wait_for(lambda b: "[Image 1 · PNG ·".encode() in b and "image jointe".encode() in b, 3.0):
            raise AssertionError("collage async: pièce jamais ajoutée après capture")
        t.buf = b""
        t.send("\r")
        if not t.wait_for(lambda b: "en file (1)".encode() in b, 2.0):
            raise AssertionError("collage async: message image non mis en file pendant la réponse")
        # Nouveau brouillon pendant que le premier tour est encore retenu.
        t.buf = b""
        t.send("brouillon-apres")
        if not t.wait_for(lambda b: b"brouillon-apres" in b, 1.0):
            raise AssertionError("collage async: second brouillon non affiché")
        turn_gate.set()
        if not wait_posts(2, 4.0, t):
            raise AssertionError("collage async: second POST absent après la réponse")
        assert_image_parts(STATE["bodies"][1], "brouillon-suite", PNG_B64)
        if not wait_turns(root, 2, 3.0, t):
            raise AssertionError("collage async: deux tours terminés attendus")
        # Le drainage de la file ne doit pas avoir écrasé « brouillon-apres ».
        t.buf = b""
        t.send("\r")
        if not wait_posts(3, 4.0, t):
            raise AssertionError("collage async: brouillon écrasé par le drainage de la file")
        third_users = user_messages(STATE["bodies"][2])
        if not third_users or third_users[-1].get("content") != "brouillon-apres":
            raise AssertionError("collage async: troisième POST ne contient pas le brouillon conservé (%r)" % (third_users[-1:],))
        if "image_url" in json.dumps(STATE["bodies"][2], ensure_ascii=False):
            raise AssertionError("collage async: image rejouée sur le brouillon suivant")
        if not wait_turns(root, 3, 3.0, t):
            raise AssertionError("collage async: troisième tour terminé absent")
        t.send("/exit\r")
        if not t.wait_exit(2.0):
            raise AssertionError("collage async: /exit bloqué")
    finally:
        turn_gate.set()
        with open(release_file, "w") as f:
            f.write("go")
        t.close()


def image_model_block_scenario(root, bindir, clip_file):
    """Modèle texte : /image puis Entrée ne produit aucun POST et conserve le
    brouillon ; après changement pour un modèle vision, l'image part."""
    os.makedirs(root)
    pic = os.path.join(root, "capture.png")
    with open(pic, "wb") as f:
        f.write(PNG_BYTES)
    with open(clip_file, "wb") as f:
        f.write(PNG_BYTES)
    reset_backend()
    env = image_env(root, bindir, clip_file)
    env["A1CODE_MODEL"] = "meta/texte-seul"
    t = Tui(root, env)
    try:
        t.send("/models refresh\r")
        if not wait_until(lambda: STATE["models_hits"] >= 1, 2.0, t):
            raise AssertionError("modèle texte: GET /models non reçu")
        t.buf = b""
        t.send("\x1b")
        if not wait_home(t, 2.0):
            raise AssertionError("modèle texte: retour accueil absent après /models")
        t.buf = b""
        t.send("/image capture.png\r")
        if not t.wait_for(lambda b: "[Image 1 · PNG ·".encode() in b, 2.0):
            raise AssertionError("modèle texte: /image n'ajoute pas la pièce")
        t.send("ne doit pas partir\r")
        if not t.wait_for(lambda b: "n'accepte pas les images".encode() in b, 2.0):
            raise AssertionError("modèle texte: refus de capacité absent")
        if STATE["hits"] != 0:
            raise AssertionError("modèle texte: un POST a été émis malgré le refus")
        journal = read_journal(root)
        if '"UserPrompt"' in journal:
            raise AssertionError("modèle texte: prompt journalisé malgré le refus")
        if b"ne doit pas partir" not in t.buf:
            raise AssertionError("modèle texte: brouillon perdu après refus")
        t.buf = b""
        # Le brouillon refusé reste dans le composer : on l'efface (ctrl+u)
        # pour taper la commande de changement de modèle, sans perdre la pièce.
        t.send(b"\x15")
        t.send("/model google/gemini-3.5-flash\r")
        if not t.wait_for(lambda b: "modèle : google/gemini-3.5-flash".encode() in b, 2.0):
            raise AssertionError("modèle texte: changement de modèle absent")
        t.send("avec image\r")
        if not wait_posts(1, 4.0, t):
            raise AssertionError("modèle vision: image conservée non envoyée")
        assert_image_parts(STATE["last_body"], "avec image", PNG_B64)
        if not wait_turns(root, 1, 3.0, t):
            raise AssertionError("modèle vision: tour non terminé")
        t.send("/exit\r")
        if not t.wait_exit(2.0):
            raise AssertionError("modèle texte: /exit bloqué")
    finally:
        t.close()


def drain_during_clipboard_scenario(root, bindir, clip_file):
    """A se termine alors que B est déjà en file et que la capture du
    brouillon C est toujours retenue : B doit partir sans attendre la capture,
    et C garder son brouillon intact jusqu'à la remise de l'image."""
    os.makedirs(root)
    with open(clip_file, "wb") as f:
        f.write(PNG_BYTES)
    started_file = os.path.join(root, "clip-started")
    release_file = os.path.join(root, "clip-release")
    turn_started = threading.Event()
    turn_gate = threading.Event()
    reset_backend(mode="gated", gated_hits=(1,), turn_gate=turn_gate, turn_started=turn_started)
    t = Tui(root, image_env(root, bindir, clip_file, clip_started=started_file, clip_release=release_file))
    try:
        select_models_refresh(t)
        t.buf = b""
        t.send("premier\r")
        if not wait_until(turn_started.is_set, 3.0, t):
            raise AssertionError("file/capture: premier POST non reçu")
        t.buf = b""
        t.send("deuxieme-en-file\r")
        if not t.wait_for(lambda b: b"en file (1)" in b, 2.0):
            raise AssertionError("file/capture: message B non mis en file")
        t.buf = b""
        t.send(b"\x1bv")
        if not wait_until(lambda: os.path.exists(started_file), 2.0, t):
            raise AssertionError("file/capture: capture jamais démarrée")
        if not t.wait_for(lambda b: "lecture du presse-papiers".encode() in b, 1.0):
            raise AssertionError("file/capture: lecture non annoncée")
        t.buf = b""
        t.send("brouillon-c")
        if not t.wait_for(lambda b: b"brouillon-c" in b, 1.0):
            raise AssertionError("file/capture: brouillon C non affiché pendant la capture")
        # Fin de A pendant que la capture de C n'est pas relâchée.
        turn_gate.set()
        if not wait_posts(2, 4.0, t):
            raise AssertionError("file/capture: B reste bloqué par la capture en cours")
        users_b = user_messages(STATE["bodies"][1])
        if not users_b or users_b[-1].get("content") != "deuxieme-en-file":
            raise AssertionError("file/capture: second POST incorrect (%r)" % (users_b[-1:],))
        if "image_url" in json.dumps(STATE["bodies"][1], ensure_ascii=False):
            raise AssertionError("file/capture: image de C envoyée avec B")
        if not wait_turns(root, 2, 3.0, t):
            raise AssertionError("file/capture: second tour non terminé")
        if not os.path.exists(started_file) or os.path.exists(release_file):
            raise AssertionError("file/capture: capture terminée trop tôt pour le test")
        # C reçoit enfin son image, puis part avec le brouillon conservé.
        with open(release_file, "w") as f:
            f.write("go")
        if not t.wait_for(lambda b: "[Image 1 · PNG ·".encode() in b and "image jointe".encode() in b, 3.0):
            raise AssertionError("file/capture: image de C jamais jointe")
        t.buf = b""
        t.send("\r")
        if not wait_posts(3, 4.0, t):
            raise AssertionError("file/capture: C non envoyé après la capture")
        assert_image_parts(STATE["bodies"][2], "brouillon-c", PNG_B64)
        if not wait_turns(root, 3, 3.0, t):
            raise AssertionError("file/capture: troisième tour non terminé")
        t.send("/exit\r")
        if not t.wait_exit(2.0):
            raise AssertionError("file/capture: /exit bloqué")
    finally:
        turn_gate.set()
        with open(release_file, "w") as f:
            f.write("go")
        t.close()


def local_commands_keep_images_scenario(root, bindir, clip_file):
    """Pendant un tour, /image ajoute une pièce puis /title est mis en file :
    cette commande locale ne prend pas l'image ; elle reste au brouillon et
    part avec le message suivant."""
    os.makedirs(root)
    with open(clip_file, "wb") as f:
        f.write(PNG_BYTES)
    pic = os.path.join(root, "capture.png")
    with open(pic, "wb") as f:
        f.write(PNG_BYTES)
    turn_started = threading.Event()
    turn_gate = threading.Event()
    reset_backend(mode="gated", gated_hits=(1,), turn_gate=turn_gate, turn_started=turn_started)
    t = Tui(root, image_env(root, bindir, clip_file))
    try:
        select_models_refresh(t)
        t.buf = b""
        t.send("premier\r")
        if not wait_until(turn_started.is_set, 3.0, t):
            raise AssertionError("commande locale: premier POST non reçu")
        t.buf = b""
        t.send("/image capture.png\r")
        if not t.wait_for(lambda b: "[Image 1 · PNG ·".encode() in b and "image jointe".encode() in b, 2.0):
            raise AssertionError("commande locale: /image n'ajoute pas la pièce")
        t.buf = b""
        t.send("/title Titre-file\r")
        if not t.wait_for(lambda b: b"en file (1)" in b, 2.0):
            raise AssertionError("commande locale: /title non mis en file")
        t.buf = b""
        turn_gate.set()
        if not t.wait_for(lambda b: "Titre-file".encode() in b, 4.0):
            raise AssertionError("commande locale: /title différé non exécuté")
        # L'image doit toujours être là : elle part avec le message suivant
        # (le rendu différentiel peut ne pas réémettre la ligne du badge).
        t.buf = b""
        t.send("avec-piece\r")
        if not wait_posts(2, 4.0, t):
            raise AssertionError("commande locale: message suivant avec image non envoyé")
        assert_image_parts(STATE["bodies"][1], "avec-piece", PNG_B64)
        if not wait_turns(root, 2, 3.0, t):
            raise AssertionError("commande locale: second tour non terminé")
        t.send("/exit\r")
        if not t.wait_exit(2.0):
            raise AssertionError("commande locale: /exit bloqué")
    finally:
        turn_gate.set()
        t.close()


def bang_keeps_images_scenario(root, bindir, clip_file):
    """Pendant un tour, une image est jointe puis `!echo` est mis en file :
    la commande shell locale ne consomme pas l'image du brouillon."""
    os.makedirs(root)
    with open(clip_file, "wb") as f:
        f.write(PNG_BYTES)
    pic = os.path.join(root, "capture.png")
    with open(pic, "wb") as f:
        f.write(PNG_BYTES)
    turn_started = threading.Event()
    turn_gate = threading.Event()
    reset_backend(mode="gated", gated_hits=(1,), turn_gate=turn_gate, turn_started=turn_started)
    t = Tui(root, image_env(root, bindir, clip_file))
    try:
        select_models_refresh(t)
        t.buf = b""
        t.send("premier\r")
        if not wait_until(turn_started.is_set, 3.0, t):
            raise AssertionError("!cmd différé: premier POST non reçu")
        t.buf = b""
        t.send("/image capture.png\r")
        if not t.wait_for(lambda b: "[Image 1 · PNG ·".encode() in b and "image jointe".encode() in b, 2.0):
            raise AssertionError("!cmd différé: /image n'ajoute pas la pièce")
        t.buf = b""
        t.send("!echo bang-file\r")
        if not t.wait_for(lambda b: b"en file (1)" in b, 2.0):
            raise AssertionError("!cmd différé: !echo non mis en file")
        t.buf = b""
        turn_gate.set()
        if not t.wait_for(lambda b: b"bang-file" in b, 4.0):
            raise AssertionError("!cmd différé: sortie echo absente")
        t.buf = b""
        t.send("avec-piece-bang\r")
        if not wait_posts(2, 4.0, t):
            raise AssertionError("!cmd différé: message suivant avec image non envoyé")
        assert_image_parts(STATE["bodies"][1], "avec-piece-bang", PNG_B64)
        if not wait_turns(root, 2, 3.0, t):
            raise AssertionError("!cmd différé: second tour non terminé")
        t.send("/exit\r")
        if not t.wait_exit(2.0):
            raise AssertionError("!cmd différé: /exit bloqué")
    finally:
        turn_gate.set()
        t.close()


def queue_unblock_on_model_change_scenario(root, bindir, clip_file):
    """File bloquée par un modèle texte : un nouveau message se place derrière
    sans dépasser, puis /model vision relance le drainage dans l'ordre."""
    os.makedirs(root)
    with open(clip_file, "wb") as f:
        f.write(PNG_BYTES)
    pic = os.path.join(root, "capture.png")
    with open(pic, "wb") as f:
        f.write(PNG_BYTES)
    turn_started = threading.Event()
    turn_gate = threading.Event()
    reset_backend(mode="gated", gated_hits=(1,), turn_gate=turn_gate, turn_started=turn_started)
    t = Tui(root, image_env(root, bindir, clip_file))
    try:
        select_models_refresh(t)
        t.buf = b""
        t.send("premier\r")
        if not wait_until(turn_started.is_set, 3.0, t):
            raise AssertionError("file/modèle: premier POST non reçu")
        t.buf = b""
        t.send("/image capture.png\r")
        if not t.wait_for(lambda b: "[Image 1 · PNG ·".encode() in b and "image jointe".encode() in b, 2.0):
            raise AssertionError("file/modèle: /image n'ajoute pas la pièce")
        t.buf = b""
        t.send("image-en-attente\r")
        if not t.wait_for(lambda b: b"en file (1)" in b, 2.0):
            raise AssertionError("file/modèle: message image non mis en file")
        # Changement de modèle pendant le tour via Ctrl+P -> /models -> filtre.
        t.buf = b""
        t.send(b"\x10")
        if not t.wait_for(lambda b: "commandes".encode() in b, 1.5):
            raise AssertionError("file/modèle: palette non ouverte")
        t.send("models")
        if not t.wait_for(lambda b: b"/models" in b, 1.5):
            raise AssertionError("file/modèle: entrée /models absente")
        t.send("\r")
        if not t.wait_for(lambda b: "modèles chat".encode() in b, 1.5):
            raise AssertionError("file/modèle: menu modèles non ouvert")
        t.buf = b""
        t.send("texte-seul")
        if not t.wait_for(lambda b: b"meta/texte-seul" in b, 1.5):
            raise AssertionError("file/modèle: modèle texte absent du menu")
        t.send("\r")
        if not t.wait_for(lambda b: "modèle : meta/texte-seul".encode() in b, 2.0):
            raise AssertionError("file/modèle: modèle texte non sélectionné")
        t.buf = b""
        turn_gate.set()
        if not t.wait_for(lambda b: "n'accepte pas les images".encode() in b, 4.0):
            raise AssertionError("file/modèle: tête image non refusée sous modèle texte")
        if len(STATE["bodies"]) != 1:
            raise AssertionError("file/modèle: la tête image a été envoyée malgré le modèle texte")
        # Un nouveau message pendant que la file est bloquée se place derrière,
        # puis /model vision exécute la tête et le suivant dans l'ordre.
        t.buf = b""
        t.send("ne double pas\r/model google/gemini-3.5-flash\r")
        if not wait_posts(3, 6.0, t):
            raise AssertionError("file/modèle: la file ne repart pas après /model vision")
        if not wait_turns(root, 3, 4.0, t):
            raise AssertionError("file/modèle: trois tours terminés attendus")
        assert_image_parts(STATE["bodies"][1], "image-en-attente", PNG_B64)
        second_users = user_messages(STATE["bodies"][2])
        if not second_users or second_users[-1].get("content") != "ne double pas":
            raise AssertionError("file/modèle: nouveau message passé devant la file (%r)" % (second_users[-1:],))
        if STATE["bodies"][2].get("model") != "google/gemini-3.5-flash":
            raise AssertionError("file/modèle: modèle vision non utilisé (%r)" % (STATE["bodies"][2].get("model"),))
        t.send("/exit\r")
        if not t.wait_exit(2.0):
            raise AssertionError("file/modèle: /exit bloqué")
    finally:
        turn_gate.set()
        t.close()


def queue_scoped_to_session_scenario(root, bindir, clip_file):
    """File bloquée par un modèle texte dans la session A, puis reprise d'une
    session B en modèle vision : le message image de A ne doit jamais partir
    dans B ni au retour ; B fonctionne normalement."""
    os.makedirs(root)
    with open(clip_file, "wb") as f:
        f.write(PNG_BYTES)
    pic = os.path.join(root, "capture.png")
    with open(pic, "wb") as f:
        f.write(PNG_BYTES)
    turn_started = threading.Event()
    turn_gate = threading.Event()
    reset_backend(mode="gated", gated_hits=(2,), turn_gate=turn_gate, turn_started=turn_started)
    t = Tui(root, image_env(root, bindir, clip_file))
    try:
        select_models_refresh(t)
        # Session B (vision) : un tour puis /new l'archive en session-0.jsonl.
        t.buf = b""
        t.send("session-b\r")
        if not wait_posts(1, 4.0, t):
            raise AssertionError("file/session: premier POST de B non reçu")
        if not wait_turns(root, 1, 3.0, t):
            raise AssertionError("file/session: tour de B non terminé")
        t.buf = b""
        t.send("/new\r")
        if not t.wait_for(lambda b: "nouvelle session".encode() in b, 2.0):
            raise AssertionError("file/session: /new non appliqué")
        if not wait_until(lambda: os.path.exists(os.path.join(root, ".a1code", "session-0.jsonl")), 2.0, t):
            raise AssertionError("file/session: session B non archivée")
        # Session A (vision puis texte) : tour retenu, image mise en file.
        t.buf = b""
        t.send("tour-a\r")
        if not wait_until(turn_started.is_set, 3.0, t):
            raise AssertionError("file/session: POST de A non reçu")
        t.buf = b""
        t.send("/image capture.png\r")
        if not t.wait_for(lambda b: "[Image 1 · PNG ·".encode() in b and "image jointe".encode() in b, 2.0):
            raise AssertionError("file/session: /image n'ajoute pas la pièce")
        t.buf = b""
        t.send("image-session-a\r")
        if not t.wait_for(lambda b: b"en file (1)" in b, 2.0):
            raise AssertionError("file/session: message image de A non mis en file")
        # Changement de modèle pendant le tour via la palette (comme le scénario
        # file/modèle) pour basculer sur un modèle texte avant la fin du tour.
        t.buf = b""
        t.send(b"\x10")
        if not t.wait_for(lambda b: "commandes".encode() in b, 1.5):
            raise AssertionError("file/session: palette non ouverte")
        t.send("models")
        if not t.wait_for(lambda b: b"/models" in b, 1.5):
            raise AssertionError("file/session: entrée /models absente")
        t.send("\r")
        if not t.wait_for(lambda b: "modèles chat".encode() in b, 1.5):
            raise AssertionError("file/session: menu modèles non ouvert")
        t.buf = b""
        t.send("texte-seul")
        if not t.wait_for(lambda b: b"meta/texte-seul" in b, 1.5):
            raise AssertionError("file/session: modèle texte absent du menu")
        t.send("\r")
        if not t.wait_for(lambda b: "modèle : meta/texte-seul".encode() in b, 2.0):
            raise AssertionError("file/session: modèle texte non sélectionné")
        t.buf = b""
        turn_gate.set()
        if not t.wait_for(lambda b: "n'accepte pas les images".encode() in b, 4.0):
            raise AssertionError("file/session: tête image de A non refusée sous modèle texte")
        if not wait_turns(root, 1, 3.0, t):
            raise AssertionError("file/session: tour de A non terminé")
        if len(STATE["bodies"]) != 2:
            raise AssertionError("file/session: POST inattendu avant reprise (%d)" % len(STATE["bodies"]))
        # Reprise de B (session archivée, modèle vision) : la file de A est retirée.
        t.buf = b""
        t.send("/sessions\r")
        if not t.wait_for(lambda b: b"session-b" in b, 2.0):
            raise AssertionError("file/session: session B absente du menu /sessions")
        t.send(b"\x1b[A")
        t.send("\r")
        if not t.wait_for(lambda b: "session reprise".encode() in b, 2.0):
            raise AssertionError("file/session: reprise de B non appliquée")
        if wait_until(lambda: len(STATE["bodies"]) >= 3, 0.6, t):
            raise AssertionError("file/session: image de A envoyée automatiquement dans B")
        if "image-session-a" in json.dumps(STATE["bodies"], ensure_ascii=False):
            raise AssertionError("file/session: message de A parti dans une autre session")
        t.buf = b""
        t.send("dans-b\r")
        if not wait_posts(3, 4.0, t):
            raise AssertionError("file/session: message de B non envoyé après reprise")
        users_b2 = user_messages(STATE["bodies"][2])
        if not users_b2 or users_b2[-1].get("content") != "dans-b":
            raise AssertionError("file/session: POST de B incorrect (%r)" % (users_b2[-1:],))
        if "image_url" in json.dumps(STATE["bodies"][2], ensure_ascii=False):
            raise AssertionError("file/session: image de A partie avec le message de B")
        if not wait_turns(root, 2, 3.0, t):
            raise AssertionError("file/session: tour de B après reprise non terminé")
        t.send("/exit\r")
        if not t.wait_exit(2.0):
            raise AssertionError("file/session: /exit bloqué")
    finally:
        turn_gate.set()
        t.close()


def queue_pop_recovers_head_scenario(root, bindir, clip_file):
    """File bloquée : `/queue pop` restaure la tête (texte + image) dans le
    brouillon, retire seulement cette entrée et laisse la suivante en file."""
    os.makedirs(root)
    with open(clip_file, "wb") as f:
        f.write(PNG_BYTES)
    pic = os.path.join(root, "capture.png")
    with open(pic, "wb") as f:
        f.write(PNG_BYTES)
    turn_started = threading.Event()
    turn_gate = threading.Event()
    reset_backend(mode="gated", gated_hits=(1,), turn_gate=turn_gate, turn_started=turn_started)
    t = Tui(root, image_env(root, bindir, clip_file))
    try:
        select_models_refresh(t)
        t.buf = b""
        t.send("premier\r")
        if not wait_until(turn_started.is_set, 3.0, t):
            raise AssertionError("queue pop: POST initial non reçu")
        t.buf = b""
        t.send("/image capture.png\r")
        if not t.wait_for(lambda b: "[Image 1 · PNG ·".encode() in b and "image jointe".encode() in b, 2.0):
            raise AssertionError("queue pop: /image n'ajoute pas la pièce")
        t.buf = b""
        t.send("tete-en-file\r")
        if not t.wait_for(lambda b: b"en file (1)" in b, 2.0):
            raise AssertionError("queue pop: tête non mise en file")
        t.send("suite-en-file\r")
        # Le rendu différentiel ne réémet que le chiffre du compteur : la
        # présence du second message est vérifiée plus loin par /queue.
        # Modèle texte via la palette pendant le tour : la tête image bloque la file.
        t.buf = b""
        t.send(b"\x10")
        if not t.wait_for(lambda b: "commandes".encode() in b, 1.5):
            raise AssertionError("queue pop: palette non ouverte")
        t.send("models")
        if not t.wait_for(lambda b: b"/models" in b, 1.5):
            raise AssertionError("queue pop: entrée /models absente")
        t.send("\r")
        if not t.wait_for(lambda b: "modèles chat".encode() in b, 1.5):
            raise AssertionError("queue pop: menu modèles non ouvert")
        t.buf = b""
        t.send("texte-seul")
        if not t.wait_for(lambda b: b"meta/texte-seul" in b, 1.5):
            raise AssertionError("queue pop: modèle texte absent du menu")
        t.send("\r")
        if not t.wait_for(lambda b: "modèle : meta/texte-seul".encode() in b, 2.0):
            raise AssertionError("queue pop: modèle texte non sélectionné")
        t.buf = b""
        turn_gate.set()
        if not t.wait_for(lambda b: "n'accepte pas les images".encode() in b, 4.0):
            raise AssertionError("queue pop: tête image non refusée sous modèle texte")
        if not wait_turns(root, 1, 3.0, t):
            raise AssertionError("queue pop: premier tour non terminé")
        # Récupération de la tête : texte et image reviennent au brouillon ;
        # le second message (autorisé sous le modèle texte) part normalement.
        t.buf = b""
        t.send("/queue pop\r")
        if not t.wait_for(lambda b: b"tete-en-file" in b and "[Image 1".encode() in b, 2.0):
            raise AssertionError("queue pop: tête texte+image non restaurée dans le brouillon (%r)" % (t.buf[-700:],))
        if not wait_posts(2, 4.0, t):
            raise AssertionError("queue pop: le second message de la file n'a pas été envoyé")
        users_q = user_messages(STATE["bodies"][1])
        if not users_q or users_q[-1].get("content") != "suite-en-file":
            raise AssertionError("queue pop: second message incorrect (%r)" % (users_q[-1:],))
        if "image_url" in json.dumps(STATE["bodies"][1], ensure_ascii=False):
            raise AssertionError("queue pop: image de la tête partie avec le second message")
        if not wait_turns(root, 2, 3.0, t):
            raise AssertionError("queue pop: second tour non terminé")
        # Le brouillon récupéré reste intact sous le modèle texte (refus sans POST).
        t.buf = b""
        t.send("\r")
        if not t.wait_for(lambda b: "n'accepte pas les images".encode() in b, 2.0):
            raise AssertionError("queue pop: tête récupérée non revalidée sous modèle texte")
        if len(STATE["bodies"]) != 2:
            raise AssertionError("queue pop: POST inattendu avec l'image récupérée")
        t.send(b"\x15")
        t.send("/exit\r")
        if not t.wait_exit(2.0):
            raise AssertionError("queue pop: /exit bloqué")
    finally:
        turn_gate.set()
        t.close()


def queued_connect_pauses_queue_scenario(root):
    """File [/connect , prompt] : la saisie de clé met le drainage en pause
    (aucun prompt ne part, pas de second /connect ni de commande exécutée) ;
    Échap quitte le mode clé et la file reprend normalement."""
    os.makedirs(root)
    started = threading.Event()
    gate = threading.Event()
    reset_backend(mode="gated", gated_hits=(1,), turn_gate=gate, turn_started=started)
    t = Tui(root)
    try:
        t.buf = b""
        t.send("premier\r")
        if not wait_until(started.is_set, 3.0, t):
            raise AssertionError("connect/file: premier POST non reçu")
        t.buf = b""
        t.send("/connect \r")
        if not t.wait_for(lambda _b: "en file (1)" in t.screen_text(), 2.0):
            raise AssertionError("connect/file: /connect non mis en file (%r)" % (t.buf[-300:],))
        t.buf = b""
        t.send("prompt-derriere\r")
        # Le compteur passe à « en file (2) » : attendre son rendu réel dans
        # la grille du terminal (le rendu différentiel ne réémet que le
        # chiffre modifié, entouré de séquences ANSI qui contiennent aussi
        # des « 2 » : une recherche sur le flux brut ne prouverait pas la
        # notice complète). Sans délai fixe.
        if not t.wait_for(lambda _b: "en file (2)" in t.screen_text(), 2.0):
            raise AssertionError("connect/file: prompt non mis en file (2) (%r)" % (t.buf[-300:],))
        t.buf = b""
        gate.set()
        if not t.wait_for(lambda _b: "entrée valider" in t.screen_text(), 3.0):
            raise AssertionError("connect/file: mode clé non ouvert après le tour (%r)" % (t.buf[-300:],))
        if wait_until(lambda: len(STATE["bodies"]) >= 2, 0.5, t):
            raise AssertionError("connect/file: le prompt de la file est parti pendant la saisie de clé")
        t.buf = b""
        t.send("\x1b")
        if not wait_posts(2, 4.0, t):
            raise AssertionError("connect/file: la file n'a pas repris après Échap")
        users_q = user_messages(STATE["bodies"][1])
        if not users_q or users_q[-1].get("content") != "prompt-derriere":
            raise AssertionError("connect/file: mauvais prompt repris (%r)" % (users_q[-1:],))
        if not wait_turns(root, 2, 3.0, t):
            raise AssertionError("connect/file: second tour non terminé")
        t.buf = b""
        t.send("/exit\r")
        if not t.wait_exit(2.0):
            raise AssertionError("connect/file: /exit bloqué")
    finally:
        gate.set()
        t.close()


def connect_failure_resumes_queue_scenario(root):
    """File [/connect , prompt] sans clé disponible : Entrée vide quitte le
    mode clé avec « erreur : clé API requise » et la file reprend quand même
    (option A, documentée dans AGENTS.md)."""
    os.makedirs(root)
    started = threading.Event()
    gate = threading.Event()
    reset_backend(mode="gated", gated_hits=(1,), turn_gate=gate, turn_started=started)
    t = Tui(root, {"A1CODE_API_KEY": ""})
    try:
        t.buf = b""
        t.send("premier\r")
        if not wait_until(started.is_set, 3.0, t):
            raise AssertionError("connect/echec: premier POST non reçu")
        t.buf = b""
        t.send("/connect \r")
        if not t.wait_for(lambda _b: "en file (1)" in t.screen_text(), 2.0):
            raise AssertionError("connect/echec: /connect non mis en file (%r)" % (t.buf[-400:],))
        t.buf = b""
        t.send("apres-echec\r")
        if not t.wait_for(lambda _b: "en file (2)" in t.screen_text(), 2.0):
            raise AssertionError("connect/echec: second prompt non mis en file (%r)" % (t.buf[-400:],))
        t.buf = b""
        gate.set()
        if not t.wait_for(lambda _b: "entrée valider" in t.screen_text(), 3.0):
            raise AssertionError("connect/echec: mode clé non ouvert après le tour (%r)" % (t.buf[-400:],))
        if wait_until(lambda: len(STATE["bodies"]) >= 2, 0.5, t):
            raise AssertionError("connect/echec: le prompt est parti pendant la saisie de clé")
        t.buf = b""
        t.send("\r")
        if not t.wait_for(lambda _b: "clé API requise" in t.screen_text(), 2.0):
            raise AssertionError("connect/echec: notice « clé API requise » absente (%r)" % (t.buf[-300:],))
        if not wait_posts(2, 4.0, t):
            raise AssertionError("connect/echec: la file n'a pas repris après échec de connexion")
        users_q = user_messages(STATE["bodies"][1])
        if not users_q or users_q[-1].get("content") != "apres-echec":
            raise AssertionError("connect/echec: mauvais prompt repris (%r)" % (users_q[-1:],))
        key_path = os.path.join(root, "xdg", "a1code", "openrouter.key")
        if os.path.exists(key_path):
            raise AssertionError("connect/echec: openrouter.key créé sans clé")
        if not wait_turns(root, 2, 3.0, t):
            raise AssertionError("connect/echec: second tour non terminé")
        t.buf = b""
        t.send("/exit\r")
        if not t.wait_exit(2.0):
            raise AssertionError("connect/echec: /exit bloqué")
    finally:
        gate.set()
        t.close()


def clipboard_stdout_cap_scenario(root, bindir, clip_file):
    """Sortie presse-papiers au-delà du plafond Base64 : la capture est
    interrompue sans dépasser la mémoire ni envoyer de POST."""
    os.makedirs(root)
    with open(clip_file, "wb") as f:
        f.write(PNG_BYTES)
    reset_backend()
    env = image_env(root, bindir, clip_file)
    env["A1CODE_TEST_CLIP_HUGE"] = "1"
    t = Tui(root, env)
    try:
        t.buf = b""
        t.send(b"\x1bv")
        if not t.wait_for(lambda b: "trop volumineuse".encode() in b, 3.0):
            raise AssertionError("presse-papiers/plafond: sortie 6 Mo non rejetée (%r)" % (t.buf[-400:],))
        if STATE["hits"] != 0:
            raise AssertionError("presse-papiers/plafond: collage a envoyé un POST")
        t.buf = b""
        t.send("/exit\r")
        if not t.wait_exit(2.0):
            raise AssertionError("presse-papiers/plafond: /exit bloqué")
    finally:
        t.close()


def web_command_scenario(root):
    """`/web` affiche l'état et refuse l'activation hors base OpenRouter globale."""
    os.makedirs(root)
    reset_backend()
    t = Tui(root)
    try:
        t.buf = b""
        t.send("/web \r")
        if not t.wait_for(lambda b: "outils web : désactivés".encode() in b, 2.0):
            raise AssertionError("web: état initial absent (%r)" % (t.buf[-400:],))
        t.buf = b""
        t.send("/web on\r")
        if not t.wait_for(lambda b: "base OpenRouter globale requise".encode() in b, 2.0):
            raise AssertionError("web: activation hors OpenRouter non refusée")
        t.buf = b""
        t.send("salut\r")
        if not wait_posts(1, 4.0, t):
            raise AssertionError("web: POST normal absent")
        if "openrouter:web_search" in (STATE["last_body"] or ""):
            raise AssertionError("web: server tools envoyés après refus")
        t.send("/exit\r")
        if not t.wait_exit(2.0):
            raise AssertionError("web: /exit bloqué")
    finally:
        t.close()


def deferred_connect_preserves_draft_scenario(root):
    """`/connect` mis en file puis brouillon saisi avant la fin du tour :
    Échap n'efface pas le brouillon et Entrée enregistre la clé tapée dans
    le mode clé, jamais le brouillon."""
    os.makedirs(root)
    started = threading.Event()
    gate = threading.Event()
    reset_backend(mode="gated", gated_hits=(1, 2), turn_gate=gate, turn_started=started)
    t = Tui(root)
    key_path = os.path.join(root, "openrouter.key")
    try:
        t.buf = b""
        t.send("premier\r")
        if not wait_until(started.is_set, 3.0, t):
            raise AssertionError("connect différé: premier POST non reçu")
        t.buf = b""
        t.send("/connect \r")
        if not t.wait_for(lambda b: b"en file (1)" in b, 2.0):
            raise AssertionError("connect différé: /connect non mis en file (%r)" % (t.buf[-700:],))
        t.buf = b""
        t.send("mon brouillon")
        if not t.wait_for(lambda b: b"mon brouillon" in b, 1.0):
            raise AssertionError("connect différé: brouillon non affiché")
        t.buf = b""
        gate.set()
        if not t.wait_for(lambda b: "entrée valider".encode() in b, 3.0):
            raise AssertionError("connect différé: mode clé non ouvert après le tour")
        # Échap quitte le mode clé sans consommer ni effacer le brouillon.
        t.send("\x1b")
        if not t.wait_for(lambda b: b"mon brouillon" in b, 2.0):
            raise AssertionError("connect différé: Échap a effacé le brouillon")
        if os.path.exists(key_path):
            raise AssertionError("connect différé: une clé a été enregistrée après Échap")
        # Deuxième tour : cette fois on valide une clé réellement tapée.
        started.clear()
        gate.clear()
        t.buf = b""
        t.send("mon brouillon\r")
        if not wait_until(started.is_set, 3.0, t):
            raise AssertionError("connect différé: second POST non reçu")
        t.buf = b""
        t.send("/connect \r")
        if not t.wait_for(lambda b: b"en file (1)" in b, 2.0):
            raise AssertionError("connect différé: second /connect non mis en file")
        t.buf = b""
        t.send("second brouillon")
        if not t.wait_for(lambda b: b"second brouillon" in b, 1.0):
            raise AssertionError("connect différé: second brouillon non affiché")
        t.buf = b""
        gate.set()
        if not t.wait_for(lambda b: "entrée valider".encode() in b, 3.0):
            raise AssertionError("connect différé: second mode clé non ouvert")
        t.buf = b""
        t.send("sk-smoke\r")
        if not wait_until(lambda: os.path.exists(key_path), 2.0, t):
            raise AssertionError("connect différé: clé tapée non enregistrée")
        try:
            with open(key_path, "r", encoding="utf-8") as f:
                saved = f.read()
        except OSError:
            raise AssertionError("connect différé: clé non lisible")
        if saved != "sk-smoke\n":
            raise AssertionError("connect différé: mauvaise clé enregistrée (%r)" % (saved,))
        if not t.wait_for(lambda b: b"second brouillon" in b, 2.0):
            raise AssertionError("connect différé: le brouillon n'a pas survécu à la validation")
        t.send(b"\x15")
        t.send("/exit\r")
        if not t.wait_exit(2.0):
            raise AssertionError("connect différé: /exit bloqué")
    finally:
        gate.set()
        t.close()


def clip_log_count(path):
    try:
        with open(path, "rb") as f:
            return len(f.read())
    except OSError:
        return 0


def clipboard_cancelled_requests_skip_scenario(root, bindir, clip_file):
    """Échap annule la capture et les requêtes remplacées en file ne sont plus
    exécutées : un seul sous-processus démarre, puis /exit n'attend pas de
    captures fantômes."""
    os.makedirs(root)
    with open(clip_file, "wb") as f:
        f.write(PNG_BYTES)
    started_file = os.path.join(root, "clip-started")
    log_file = os.path.join(root, "clip-log")
    reset_backend()
    env = image_env(root, bindir, clip_file, clip_delay="0.3", clip_started=started_file, clip_log=log_file)
    t = Tui(root, env)
    try:
        t.buf = b""
        t.send(b"\x1bv")
        if not wait_until(lambda: os.path.exists(started_file), 2.0, t):
            raise AssertionError("presse-papiers/annulation: capture non démarrée")
        # Annule puis remplace la capture plusieurs fois avant la fin du délai.
        for _ in range(2):
            t.buf = b""
            t.send("\x1b")
            if not t.wait_for(lambda b: "annulée".encode() in b, 1.0):
                raise AssertionError("presse-papiers/annulation: Échap non traité")
            t.buf = b""
            t.send(b"\x1bv")
            if not t.wait_for(lambda b: len(b) > 0, 1.0):
                raise AssertionError("presse-papiers/annulation: Alt+V non traité")
        t.buf = b""
        t.send("\x1b")
        if not t.wait_for(lambda b: "annulée".encode() in b, 1.0):
            raise AssertionError("presse-papiers/annulation: dernier Échap non traité")
        # Laisse la fenêtre de démarrage se refermer : aucune requête en file
        # ne doit être lancée après l'annulation.
        t.read(0.15)
        with open(log_file, "rb") as f:
            baseline = len(f.read())
        if wait_until(lambda: clip_log_count(log_file) != baseline, 0.6, t):
            raise AssertionError("presse-papiers/annulation: une requête annulée a été exécutée")
        t.buf = b""
        t.send("/exit\r")
        if not t.wait_exit(1.5):
            raise AssertionError("presse-papiers/annulation: /exit bloqué")
    finally:
        t.close()


def pid_gone(pid):
    """Vrai si le processus n'existe plus (ou n'est plus qu'un zombie)."""
    try:
        with open("/proc/%d/stat" % pid, "r", encoding="ascii", errors="replace") as f:
            stat = f.read()
    except OSError:
        return True
    # Le 3e champ est l'état : Z = zombie (déjà terminé, en attente de reprise).
    after = stat.rsplit(")", 1)[-1].strip().split()
    return not after or after[0] == "Z"


def clipboard_exit_cancels_inflight_scenario(root, bindir, clip_file):
    """Sortie pendant une capture encore retenue : le premier Ctrl+C arme la
    confirmation (couvert ici, seul test du message `appuyez encore`), le
    second interrompt le sous-processus et ne retarde pas la fermeture.

    Le seuil de 2,0 s distingue une annulation active d'un timeout de capture
    (`CLIPBOARD_TIMEOUT_NS = 4 s` dans `src/image_input.blood`) : sans
    interruption, le processus encore retenu par `clip_release` ferait
    dépasser ce délai."""
    os.makedirs(root)
    with open(clip_file, "wb") as f:
        f.write(PNG_BYTES)
    started_file = os.path.join(root, "clip-started")
    release_file = os.path.join(root, "clip-release")
    pid_file = os.path.join(root, "clip-pid")
    reset_backend()
    env = image_env(root, bindir, clip_file, clip_started=started_file, clip_release=release_file, clip_pid=pid_file)
    t = Tui(root, env)
    try:
        t.buf = b""
        t.send(b"\x1bv")
        if not wait_until(lambda: os.path.exists(started_file), 2.0, t):
            raise AssertionError("presse-papiers/sortie: capture non démarrée")
        if not t.wait_for(lambda _b: "lecture du presse-papiers" in t.screen_text(), 2.0):
            raise AssertionError("presse-papiers/sortie: notice de capture absente (%r)" % (t.buf[-300:],))
        t.buf = b""
        t.send(b"\x03")
        # Premier Ctrl+C pendant une capture (hors tour) : la sortie est armée
        # et le message de confirmation est rendu avant le second Ctrl+C.
        if not t.wait_for(lambda _b: "appuyez encore sur ctrl+c pour quitter" in t.screen_text(), 2.0):
            raise AssertionError("presse-papiers/sortie: premier Ctrl+C non armé (%r)" % (t.buf[-400:],))
        if t.proc.poll() is not None:
            raise AssertionError("presse-papiers/sortie: sortie au premier Ctrl+C (%r)" % (t.buf[-300:],))
        t.send(b"\x03")
        if not t.wait_exit(2.0):
            raise AssertionError("presse-papiers/sortie: capture en cours non interrompue à la sortie (%r)" % (t.buf[-300:],))
        if t.proc.returncode != 0:
            raise AssertionError("presse-papiers/sortie: code de sortie inattendu (%r) (%r)" % (t.proc.returncode, t.buf[-300:]))
        with open(pid_file, "r", encoding="ascii") as f:
            pid = int(f.read().strip())
        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline and not pid_gone(pid):
            time.sleep(0.02)
        if not pid_gone(pid):
            raise AssertionError("presse-papiers/sortie: faux powershell (pid %d) encore vivant" % pid)
    finally:
        with open(release_file, "w") as f:
            f.write("go")
        t.close()


def ctrl_p_paste_preserves_draft_scenario(root, bindir, clip_file):
    """Ctrl+P puis /paste-image dans la palette ne remplace pas le texte
    déjà saisi ; l'image s'ajoute et le brouillon part avec elle."""
    os.makedirs(root)
    with open(clip_file, "wb") as f:
        f.write(PNG_BYTES)
    reset_backend()
    t = Tui(root, image_env(root, bindir, clip_file))
    try:
        select_models_refresh(t)
        t.buf = b""
        t.send("brouillon palette")
        if not t.wait_for(lambda b: b"brouillon palette" in b, 1.0):
            raise AssertionError("palette collage: brouillon non affiché")
        t.buf = b""
        t.send(b"\x10")  # Ctrl+P
        if not t.wait_for(lambda b: "commandes".encode() in b, 1.5):
            raise AssertionError("palette collage: menu non ouvert")
        t.send("paste-image")
        if not t.wait_for(lambda b: b"/paste-image" in b, 1.5):
            raise AssertionError("palette collage: entrée /paste-image absente du filtre")
        t.send("\r")
        if not t.wait_for(lambda b: "[Image 1 · PNG ·".encode() in b and "image jointe".encode() in b, 3.0):
            raise AssertionError("palette collage: image non jointe")
        if STATE["hits"] != 0:
            raise AssertionError("palette collage: collage a envoyé un POST")
        # Le POST final doit porter le texte conservé ET l'image ; un texte
        # effacé par la palette ferait échouer assert_image_parts.
        t.buf = b""
        t.send("\r")
        if not wait_posts(1, 4.0, t):
            raise AssertionError("palette collage: brouillon+image non envoyé")
        assert_image_parts(STATE["last_body"], "brouillon palette", PNG_B64)
        if not wait_turns(root, 1, 3.0, t):
            raise AssertionError("palette collage: tour non terminé")
        t.send("/exit\r")
        if not t.wait_exit(2.0):
            raise AssertionError("palette collage: /exit bloqué")
    finally:
        t.close()


def clipboard_independent_credits_scenario(root, bindir, clip_file):
    """GET /credits retenu dès le démarrage avec BLOOD_THREADS=1 : le catalogue
    et un collage Alt+V restent réactifs, et l'image part."""
    os.makedirs(root)
    with open(clip_file, "wb") as f:
        f.write(PNG_BYTES)
    credits_gate = threading.Event()
    reset_backend(credits_gate=credits_gate)
    env = image_env(root, bindir, clip_file)
    env["BLOOD_THREADS"] = "1"
    t = Tui(root, env)
    try:
        if not wait_until(lambda: STATE["credits_hits"] >= 1, 2.0, t):
            raise AssertionError("crédits/presse-papiers: GET /credits initial non reçu")
        t.buf = b""
        t.send("/models refresh\r")
        if not wait_until(lambda: STATE["models_hits"] >= 1, 2.0, t):
            raise AssertionError("crédits/presse-papiers: GET /models bloqué par /credits")
        if not wait_until(lambda: state_has_model_cache(root), 2.0, t):
            raise AssertionError("crédits/presse-papiers: cache modèles non écrit")
        t.buf = b""
        t.send("\x1b")
        if not wait_home(t, 2.0):
            raise AssertionError("crédits/presse-papiers: retour accueil absent")
        t.buf = b""
        t.send(b"\x1bv")
        if not t.wait_for(lambda b: "[Image 1 · PNG ·".encode() in b and "image jointe".encode() in b, 3.0):
            raise AssertionError("crédits/presse-papiers: collage bloqué par un GET /credits lent")
        t.buf = b""
        t.send("image pendant credits\r")
        if not wait_posts(1, 4.0, t):
            raise AssertionError("crédits/presse-papiers: POST image non reçu")
        assert_image_parts(STATE["last_body"], "image pendant credits", PNG_B64)
        if not wait_turns(root, 1, 3.0, t):
            raise AssertionError("crédits/presse-papiers: tour non terminé")
        t.send("/exit\r")
        if not t.wait_exit(2.0):
            raise AssertionError("crédits/presse-papiers: /exit bloqué")
    finally:
        credits_gate.set()
        t.close()


def bases_same_model_capabilities_scenario(root, bindir, clip_file):
    """Deux bases exposent le même id `meta/meme` : vision sur l'une, texte
    sur l'autre. /base invalide la fiche, /models refresh recharge la
    capacité de la nouvelle base, et l'image ne part jamais vers la base
    texte."""
    os.makedirs(root)
    with open(clip_file, "wb") as f:
        f.write(PNG_BYTES)
    pic = os.path.join(root, "capture.png")
    with open(pic, "wb") as f:
        f.write(PNG_BYTES)
    vision_base = ROOT + "/meme-vision/v1"
    text_base = ROOT + "/meme-texte/v1"
    reset_backend()
    env = image_env(root, bindir, clip_file)
    env["A1CODE_MODEL"] = "meta/meme"
    env["A1CODE_API_BASE"] = vision_base
    t = Tui(root, env)
    try:
        t.buf = b""
        t.send("/models refresh\r")
        if not wait_until(lambda: STATE["models_hits"] >= 1, 2.0, t):
            raise AssertionError("bases: GET /models vision non reçu")
        if not wait_until(lambda: model_cache_has_base(root, vision_base), 2.0, t):
            raise AssertionError("bases: cache sans provenance de la base vision")
        t.buf = b""
        t.send("\x1b")
        if not wait_home(t, 2.0):
            raise AssertionError("bases: retour accueil absent")
        t.buf = b""
        t.send("/image capture.png\r")
        if not t.wait_for(lambda b: "[Image 1 · PNG ·".encode() in b, 2.0):
            raise AssertionError("bases: /image n'ajoute pas la pièce")
        t.buf = b""
        t.send("/base %s\r" % text_base)
        if not t.wait_for(lambda b: b"base API :" in b, 2.0):
            raise AssertionError("bases: /base texte non appliqué")
        # L'image doit survivre : le refus final enverra le brouillon avec elle.
        t.buf = b""
        t.send("ne doit pas partir\r")
        if not t.wait_for(lambda b: "capacité image inconnue".encode() in b, 2.0):
            raise AssertionError("bases: fiche de l'ancienne base encore utilisée après /base")
        if STATE["hits"] != 0:
            raise AssertionError("bases: POST émis après /base malgré capacité inconnue")
        if b"ne doit pas partir" not in t.buf:
            raise AssertionError("bases: brouillon perdu après refus de capacité inconnue")
        t.buf = b""
        t.send(b"\x15")
        t.send("/models refresh\r")
        if not wait_until(lambda: STATE["models_hits"] >= 2, 2.0, t):
            raise AssertionError("bases: GET /models texte non reçu")
        if not wait_until(lambda: model_cache_has_base(root, text_base), 2.0, t):
            raise AssertionError("bases: cache sans provenance de la base texte")
        t.buf = b""
        t.send("\x1b")
        if not wait_home(t, 2.0):
            raise AssertionError("bases: retour accueil absent après refresh texte")
        t.buf = b""
        t.send("ne doit pas partir\r")
        if not t.wait_for(lambda b: b"n'accepte pas les images" in b, 2.0):
            raise AssertionError("bases: modèle texte de la nouvelle base non refusé")
        if STATE["hits"] != 0:
            raise AssertionError("bases: POST émis vers la base texte malgré le refus")
        if b"ne doit pas partir" not in t.buf:
            raise AssertionError("bases: brouillon perdu après refus du modèle texte")
        t.buf = b""
        t.send(b"\x15")
        t.send("/base %s\r" % vision_base)
        if not t.wait_for(lambda b: b"base API :" in b, 2.0):
            raise AssertionError("bases: retour à la base vision non appliqué")
        t.buf = b""
        t.send("/models refresh\r")
        if not wait_until(lambda: STATE["models_hits"] >= 3, 2.0, t):
            raise AssertionError("bases: second GET /models vision non reçu")
        if not wait_until(lambda: model_cache_has_base(root, vision_base), 2.0, t):
            raise AssertionError("bases: cache sans provenance vision au retour")
        t.buf = b""
        t.send("\x1b")
        if not wait_home(t, 2.0):
            raise AssertionError("bases: retour accueil absent après refresh vision")
        t.buf = b""
        t.send("avec image meme\r")
        if not wait_posts(1, 4.0, t):
            raise AssertionError("bases: image non envoyée après retour sur la base vision")
        assert_image_parts(STATE["last_body"], "avec image meme", PNG_B64)
        if "/meme-vision/v1/chat/completions" not in STATE["last_path"]:
            raise AssertionError("bases: POST envoyé sur une mauvaise base (%s)" % STATE["last_path"])
        if not wait_turns(root, 1, 3.0, t):
            raise AssertionError("bases: tour non terminé")
        t.send("/exit\r")
        if not t.wait_exit(2.0):
            raise AssertionError("bases: /exit bloqué")
    finally:
        t.close()


def subagents_scenario(work_dir):
    """Sous-agent HTTP hors-ligne : list_models puis task (agent general,
    modèle distinct du parent), POST sous-agent avec le bon modèle, réponse
    finale et /subagents."""
    os.makedirs(work_dir)
    reset_backend(mode="subagents")
    t = Tui(work_dir)
    try:
        t.buf = b""
        t.send("audite le projet\r")
        if not wait_until(
            lambda: any(
                isinstance(b, dict) and b.get("model") == "meta/texte-seul"
                for b in STATE["bodies"]
            ),
            6.0,
            t,
        ):
            raise AssertionError(
                "subagents: POST du sous-agent (meta/texte-seul) non reçu"
            )
        if not wait_turns(work_dir, 1, 5.0, t):
            raise AssertionError("subagents: tour parent non terminé")
        sub_bodies = [
            b for b in STATE["bodies"] if isinstance(b, dict) and b.get("model") == "meta/texte-seul"
        ]
        if not sub_bodies:
            raise AssertionError("subagents: aucun POST sous-agent enregistré")
        if sub_bodies[0].get("model") != "meta/texte-seul":
            raise AssertionError(
                "subagents: mauvais modèle sur le POST sous-agent (%r)"
                % (sub_bodies[0].get("model"),)
            )
        parent_bodies = [
            b for b in STATE["bodies"] if isinstance(b, dict) and b.get("model") != "meta/texte-seul"
        ]
        if len(parent_bodies) < 3:
            raise AssertionError(
                "subagents: %d POST parent au lieu de 3 (list_models, task, réponse)"
                % len(parent_bodies)
            )
        ctx_second = json.dumps(parent_bodies[1].get("messages", []), ensure_ascii=False)
        if "meta/texte-seul" not in ctx_second:
            raise AssertionError(
                "subagents: résultat de list_models absent du contexte du POST task"
            )
        ctx_third = json.dumps(parent_bodies[2].get("messages", []), ensure_ascii=False)
        if "sous-agent ok" not in ctx_third:
            raise AssertionError(
                "subagents: digest du sous-agent absent du contexte parent final"
            )
        if not wait_until(lambda: "sous-agent termine" in t.screen_text(), 2.0, t):
            raise AssertionError("subagents: réponse finale absente de l'écran")
        journal = read_journal(work_dir)
        if "SubagentFinished" not in journal or "meta/texte-seul" not in journal:
            raise AssertionError("subagents: SubagentFinished absent du journal parent")
        t.buf = b""
        t.send("/subagents \r")
        if not wait_until(
            lambda: "sous-agents" in t.screen_text() and "sa-" in t.screen_text(),
            2.0,
            t,
        ):
            raise AssertionError("/subagents: menu des sous-agents absent")
        if not wait_until(lambda: "entrée ouvrir" in t.screen_text() and "c/suppr annuler" in t.screen_text(), 2.0, t):
            raise AssertionError("/subagents: hint du menu des sous-agents absent")
        # Entrée ouvre la vue session lecture seule (transcript persisté).
        t.buf = b""
        t.send("\r")
        if not wait_until(
            lambda: "sous-agent sa-" in t.screen_text()
            and "échap/q fermer" in t.screen_text()
            and "sous-agent ok" in t.screen_text(),
            2.0,
            t,
        ):
            raise AssertionError("/subagents: vue session du sous-agent non ouverte")
        t.buf = b""
        t.send("q")
        if not wait_until(lambda: "échap/q fermer" not in t.screen_text(), 2.0, t):
            raise AssertionError("/subagents: fermeture de la vue par q non rendue")
        t.buf = b""
        t.send("/exit\r")
        if not t.wait_exit(2.0):
            raise AssertionError("subagents: /exit bloqué")
    finally:
        t.close()


def live_tool_scenario(work_dir):
    """Événements live : un appel d'outil devient visible à l'écran pendant le
    tour, avant que le 2e POST (retenu par la gate) ne rende la réponse finale
    et n'écrive TurnFinished dans le journal ; la réponse finale n'apparaît
    qu'une fois après TurnDone."""
    os.makedirs(work_dir)
    gate = threading.Event()
    started = threading.Event()
    reset_backend(mode="live_tool", gated_hits=(2,), turn_started=started, turn_gate=gate)
    t = Tui(work_dir)
    try:
        t.buf = b""
        t.send("lis les modèles\r")
        if not wait_until(started.is_set, 5.0, t):
            raise AssertionError("live tool: second POST non reçu avant la gate")
        if not wait_until(
            lambda: "Utilisé 1 outil" in t.screen_text() and "ctrl+o" in t.screen_text(),
            3.0,
            t,
        ):
            raise AssertionError(
                "live tool: groupe d'outil absent avant TurnDone (%r)"
                % (t.screen_text()[-800:],)
            )
        if '"TurnFinished"' in read_journal(work_dir):
            raise AssertionError("live tool: TurnFinished déjà journalisé avant la gate")
        if "réponse finale" in t.screen_text():
            raise AssertionError("live tool: réponse finale visible avant libération de la gate")
        gate.set()
        if not wait_turns(work_dir, 1, 4.0, t):
            raise AssertionError("live tool: tour non terminé après libération")
        if not wait_until(
            lambda: "réponse finale" in t.screen_text() and "Utilisé 1 outil" in t.screen_text(),
            3.0,
            t,
        ):
            raise AssertionError(
                "live tool: rendu final incomplet (%r)" % (t.screen_text()[-800:],)
            )
        screen = t.screen_text()
        if screen.count("réponse finale") != 1:
            raise AssertionError(
                "live tool: réponse finale dupliquée (%d)" % screen.count("réponse finale")
            )
        if screen.count("Utilisé 1 outil") != 1:
            raise AssertionError(
                "live tool: groupe d'outil dupliqué (%d)" % screen.count("Utilisé 1 outil")
            )
        if '"TurnFinished"' not in read_journal(work_dir):
            raise AssertionError("live tool: TurnFinished absent du journal final")
        t.send("/exit\r")
        if not t.wait_exit(2.0):
            raise AssertionError("live tool: /exit bloqué")
    finally:
        gate.set()
        t.close()


def newline_scenario(work_dir):
    """Shift+Enter (Kitty CSI u), LF (0x0A) et Alt+Enter (ESC CR) insèrent un
    saut de ligne dans le composer sans soumettre ; \\r envoie le prompt
    multiligne tel quel."""
    os.makedirs(work_dir)
    reset_backend()
    t = Tui(work_dir)
    try:
        # Shift+Enter Kitty CSI u : deux lignes visibles dans le composer,
        # aucun POST avant la validation par \r.
        t.send("ligne1")
        t.send(b"\x1b[13;2u")
        t.send("ligne2")
        if not wait_until(
            lambda: "> ligne1" in t.screen_text()
            and "> ligne2" in t.screen_text()
            and t.screen_text().index("> ligne1") < t.screen_text().index("> ligne2")
            and len(STATE["bodies"]) == 0,
            2.0,
            t,
        ):
            raise AssertionError(
                "newline: composer multi-ligne absent après Shift+Enter (%r)"
                % (t.screen_text()[-500:],)
            )
        t.send("\r")
        if not wait_posts(1, 4.0, t):
            raise AssertionError("newline: POST après \\r absent")
        users = user_messages(STATE["bodies"][0])
        if not users or users[-1].get("content") != "ligne1\nligne2":
            raise AssertionError("newline: contenu POST incorrect (%r)" % (users[-1:],))
        if not wait_turns(work_dir, 1, 3.0, t):
            raise AssertionError("newline: tour Shift+Enter non terminé")
        # LF seul (0x0A, Ctrl+J ou certains terminaux) : repli saut de ligne.
        t.send("ligne3")
        t.send(b"\n")
        t.send("ligne4")
        if not wait_until(
            lambda: "> ligne3" in t.screen_text()
            and "> ligne4" in t.screen_text()
            and t.screen_text().index("> ligne3") < t.screen_text().index("> ligne4")
            and len(STATE["bodies"]) == 1,
            2.0,
            t,
        ):
            raise AssertionError(
                "newline: LF n'insère pas de saut de ligne (%r)"
                % (t.screen_text()[-500:],)
            )
        t.send("\r")
        if not wait_posts(2, 4.0, t):
            raise AssertionError("newline: POST après LF absent")
        users = user_messages(STATE["bodies"][1])
        if not users or users[-1].get("content") != "ligne3\nligne4":
            raise AssertionError("newline: contenu POST LF incorrect (%r)" % (users[-1:],))
        if not wait_turns(work_dir, 2, 3.0, t):
            raise AssertionError("newline: tour LF non terminé")
        # Alt+Enter (ESC CR) : repli saut de ligne.
        t.send("ligne5")
        t.send(b"\x1b\r")
        t.send("ligne6")
        if not wait_until(
            lambda: "> ligne5" in t.screen_text()
            and "> ligne6" in t.screen_text()
            and t.screen_text().index("> ligne5") < t.screen_text().index("> ligne6")
            and len(STATE["bodies"]) == 2,
            2.0,
            t,
        ):
            raise AssertionError(
                "newline: Alt+Enter n'insère pas de saut de ligne (%r)"
                % (t.screen_text()[-500:],)
            )
        t.send("\r")
        if not wait_posts(3, 4.0, t):
            raise AssertionError("newline: POST après Alt+Enter absent")
        users = user_messages(STATE["bodies"][2])
        if not users or users[-1].get("content") != "ligne5\nligne6":
            raise AssertionError("newline: contenu POST Alt+Enter incorrect (%r)" % (users[-1:],))
        if not wait_turns(work_dir, 3, 3.0, t):
            raise AssertionError("newline: tour Alt+Enter non terminé")
        t.send("/exit\r")
        if not t.wait_exit(2.0):
            raise AssertionError("newline: /exit bloqué")
    finally:
        t.close()


def syntax_scenario(work_dir):
    """Réponse Markdown éditoriale : titres H1/H3, `**gras `code`**`, URL avec
    `_`, fence `diff`, fence `blood` multi-ligne `/* ... */`, table CJK alignée,
    délimiteurs masqués, aucune ligne au-delà de la largeur du terminal."""
    os.makedirs(work_dir)
    reset_backend(mode="syntax")
    t = Tui(work_dir)
    try:
        t.buf = b""
        t.send("montre le rendu\r")
        if not wait_turns(work_dir, 1, 5.0, t):
            raise AssertionError("syntax: tour non terminé")
        if not wait_until(
            lambda: "Titre principal" in t.screen_text()
            and "Sous-titre" in t.screen_text()
            and "gras code" in t.screen_text()
            and "https://ex.fr/a_b_" in t.screen_text()
            and "│ + ajout" in t.screen_text()
            and "│ - retire" in t.screen_text()
            and "suite */ let x = 1" in t.screen_text()
            and "│ Alice │ 日本語 │" in t.screen_text(),
            3.0,
            t,
        ):
            raise AssertionError(
                "syntax: rendu Markdown incomplet (%r)" % (t.screen_text()[-1200:],)
            )
        rendered = t.screen_text()
        if "**" in rendered or "![" in rendered or "```" in rendered:
            raise AssertionError("syntax: délimiteur Markdown visible (%r)" % (rendered,))
        if "┌───────┬────────┐" not in rendered or "│ Nom   │" not in rendered:
            raise AssertionError("syntax: en-tête de table CJK mal aligné (%r)" % (rendered,))
        for line in rendered.splitlines():
            width = sum(_char_width(ch) for ch in line)
            if width > t.screen.cols:
                raise AssertionError("syntax: ligne > largeur (%d > %d): %r" % (width, t.screen.cols, line))
        t.send("/exit\r")
        if not t.wait_exit(2.0):
            raise AssertionError("syntax: /exit bloqué")
    finally:
        t.close()


def clickable_footer_scenario(root):
    """Zone cliquable du footer : clic SGR sur la pilule `?` ouvre l'aide,
    un clic dans l'aide la referme ; cache et crédits restent visibles."""
    os.makedirs(root)
    reset_backend()
    t = Tui(root)
    try:
        if not wait_until(lambda: "crédits" in t.screen_text() and "cache" in t.screen_text(), 2.0, t):
            raise AssertionError("footer cliquable: footer initial absent")
        # Les pilules du footer sont masquées sur l'accueil épuré : entrer en
        # mode conversation avant de chercher et cliquer la pilule `?`.
        t.send("salut\r")
        if not wait_until(lambda: "texte-a-copier" in t.screen_text() and "crédits" in t.screen_text() and "cache" in t.screen_text(), 3.0, t):
            raise AssertionError("footer cliquable: tour initial absent (%r)" % (t.screen_text(),))
        row_idx = None
        q_col = None
        for r in range(t.screen.rows):
            line = "".join(t.screen.grid[r])
            if "crédits" in line and "cache" in line:
                pos = line.rfind("?")
                if pos >= 0:
                    row_idx = r
                    q_col = pos
                    break
        if row_idx is None or q_col is None:
            raise AssertionError("footer cliquable: pilule ? introuvable (%r)" % (t.screen_text(),))
        t.buf = b""
        t.send(("\x1b[<0;%d;%dM\x1b[<0;%d;%dm" % (q_col + 1, row_idx + 1, q_col + 1, row_idx + 1)).encode())
        if not wait_until(lambda: "aide · échap fermer" in t.screen_text() and "/subagents" in t.screen_text(), 2.0, t):
            raise AssertionError("footer cliquable: clic sur ? n'ouvre pas l'aide (%r)" % (t.screen_text(),))
        t.buf = b""
        t.send(("\x1b[<0;%d;%dM\x1b[<0;%d;%dm" % (3, 3, 3, 3)).encode())
        if not wait_until(lambda: "crédits" in t.screen_text() and "cache" in t.screen_text(), 2.0, t):
            raise AssertionError("footer cliquable: clic dans l'aide ne la referme pas (%r)" % (t.screen_text(),))
        t.send("/exit\r")
        if not t.wait_exit(2.0):
            raise AssertionError("footer cliquable: /exit bloqué")
    finally:
        t.close()


def main():
    if not os.path.exists(BIN):
        sys.stderr.write("binaire introuvable : %s\n" % BIN)
        return 2
    global BASE, ROOT
    reset_backend()
    srv = Server(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    ROOT = "http://127.0.0.1:%d" % port
    BASE = ROOT + "/v1"
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory(prefix="a1code-tui-smoke-") as tmp_root:
            copy_scenario(os.path.join(tmp_root, "copy"))
            bang_scenario(os.path.join(tmp_root, "bang"))
            cancel_scenario(os.path.join(tmp_root, "cancel"))
            effort_scenario(os.path.join(tmp_root, "effort"))
            slow_credits_scenario(os.path.join(tmp_root, "credits-one-thread"), {"BLOOD_THREADS": "1"})
            bindir = make_fake_powershell(tmp_root)
            clip_file = os.path.join(tmp_root, "clipboard.png")
            image_file_and_journal_scenario(os.path.join(tmp_root, "images-file"), bindir, clip_file)
            remove_image_keyboard_mouse_scenario(os.path.join(tmp_root, "images-remove"), bindir, clip_file)
            clipboard_async_queue_scenario(os.path.join(tmp_root, "images-async"), bindir, clip_file)
            image_model_block_scenario(os.path.join(tmp_root, "images-block"), bindir, clip_file)
            drain_during_clipboard_scenario(os.path.join(tmp_root, "drain-capture"), bindir, clip_file)
            local_commands_keep_images_scenario(os.path.join(tmp_root, "local-images"), bindir, clip_file)
            bang_keeps_images_scenario(os.path.join(tmp_root, "bang-images"), bindir, clip_file)
            queue_unblock_on_model_change_scenario(os.path.join(tmp_root, "queue-model"), bindir, clip_file)
            queue_scoped_to_session_scenario(os.path.join(tmp_root, "queue-session"), bindir, clip_file)
            queue_pop_recovers_head_scenario(os.path.join(tmp_root, "queue-pop"), bindir, clip_file)
            queued_connect_pauses_queue_scenario(os.path.join(tmp_root, "connect-queue"))
            connect_failure_resumes_queue_scenario(os.path.join(tmp_root, "connect-failure"))
            deferred_connect_preserves_draft_scenario(os.path.join(tmp_root, "connect-draft"))
            web_command_scenario(os.path.join(tmp_root, "web-cmd"))
            clipboard_stdout_cap_scenario(os.path.join(tmp_root, "clip-cap"), bindir, clip_file)
            clipboard_cancelled_requests_skip_scenario(os.path.join(tmp_root, "clip-cancel"), bindir, clip_file)
            clipboard_exit_cancels_inflight_scenario(os.path.join(tmp_root, "clip-exit"), bindir, clip_file)
            ctrl_p_paste_preserves_draft_scenario(os.path.join(tmp_root, "palette-paste"), bindir, clip_file)
            clipboard_independent_credits_scenario(os.path.join(tmp_root, "clip-credits"), bindir, clip_file)
            bases_same_model_capabilities_scenario(os.path.join(tmp_root, "bases"), bindir, clip_file)
            subagents_scenario(os.path.join(tmp_root, "subagents"))
            live_tool_scenario(os.path.join(tmp_root, "live-tool"))
            newline_scenario(os.path.join(tmp_root, "newline"))
            syntax_scenario(os.path.join(tmp_root, "syntax"))
            clickable_footer_scenario(os.path.join(tmp_root, "clickable-footer"))
        print("ok: TUI (/copy, !cmd, approbation, interruption, BLOOD_THREADS=1, /effort, crédits lents, images/presse-papiers, retrait clavier/souris, 2x4 Mio, file/capture, commandes locales, file/session, /queue pop, /connect+file, /connect échec/file, /web, plafond capture, arrêt capture, palette, bases, sous-agents, événements live, shift+enter, syntaxe éditoriale, footer cliquable)")
        return 0
    finally:
        srv.shutdown()
        srv.server_close()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except AssertionError as exc:
        sys.stderr.write("échec smoke TUI: %s\n" % exc)
        sys.exit(1)
