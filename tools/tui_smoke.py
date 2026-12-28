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
    cours, refus sans POST sur modèle texte et brouillon conservé.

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
import fcntl

BIN = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "./a1code")
STATE = {
    "mode": "ok",
    "hits": 0,
    "stop": None,
    "credits_hits": 0,
    "credits_gate": None,
    "last_body": None,
    "models_hits": 0,
    "bodies": [],
    "gated_hits": (),
    "turn_started": None,
    "turn_gate": None,
}
MODELS_BODY = b'{"data":[{"id":"google/gemini-3.5-flash","name":"Gemini 3.5 Flash","context_length":1000000,"architecture":{"input_modalities":["text","image"],"output_modalities":["text"]},"supported_parameters":["tools"],"reasoning":{"supported_efforts":["high","medium","low","minimal"],"default_effort":"medium","default_enabled":true,"mandatory":true}},{"id":"meta/texte-seul","name":"Texte seul","context_length":128000,"architecture":{"input_modalities":["text"],"output_modalities":["text"]},"supported_parameters":["tools"]}]}'
PNG_BYTES = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")
PNG_B64 = base64.b64encode(PNG_BYTES).decode("ascii")
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
MAX_IMAGE_BYTES = 4_194_304


def reset_backend(mode="ok", gated_hits=(), turn_gate=None, turn_started=None, credits_gate=None):
    STATE.update(
        mode=mode,
        hits=0,
        stop=threading.Event(),
        credits_hits=0,
        credits_gate=credits_gate,
        last_body=None,
        models_hits=0,
        bodies=[],
        gated_hits=tuple(gated_hits),
        turn_started=turn_started,
        turn_gate=turn_gate,
    )


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path.startswith("/v1/models"):
            STATE["models_hits"] += 1
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(MODELS_BODY)))
            self.end_headers()
            self.wfile.write(MODELS_BODY)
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


def base_env(work_dir, extra=None):
    env = {k: v for k, v in os.environ.items() if "proxy" not in k.lower()}
    env.update(
        A1CODE_MODEL="test-model",
        A1CODE_API_KEY="dummy",
        A1CODE_API_BASE=BASE,
        A1CODE_CONFIG=os.path.join(work_dir, "cfg.toml"),
        XDG_CONFIG_HOME=os.path.join(work_dir, "xdg"),
        XDG_CACHE_HOME=os.path.join(work_dir, "cache"),
        TERM="xterm-256color",
    )
    if extra:
        env.update(extra)
    return env


class Tui:
    def __init__(self, work_dir, extra=None):
        self.work = work_dir
        self.master, slave = pty.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 45, 140, 0, 0))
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
        except OSError:
            pass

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
        if not t.wait_for(lambda b: "effort de raisonnement".encode() in b and b"minimal" in b and "défaut".encode() in b, 2.0):
            raise AssertionError("/effort: menu des supported_efforts absent")
        # Le menu sélectionne « défaut » (dernier) : flèche haut -> minimal.
        t.send(b"\x1b[A")
        t.send("\r")
        if not t.wait_for(lambda b: "effort : minimal".encode() in b, 2.0):
            raise AssertionError("/effort: choix minimal non appliqué")
        t.buf = b""
        t.send("/effort none\r")
        if not t.wait_for(lambda b: "non supporté".encode() in b, 2.0):
            raise AssertionError("/effort: none accepté pour un modèle mandatory")
        STATE["last_body"] = None
        t.send("salut\r")
        if not wait_until(lambda: STATE["last_body"] is not None and STATE["last_body"].get("reasoning", {}).get("effort") == "minimal", 4.0, t):
            raise AssertionError("/effort: reasoning.effort minimal absent du POST (%r)" % (STATE["last_body"],))
        if not wait_turns(work_dir, 1, 3.0, t):
            raise AssertionError("/effort: premier tour non terminé")
        t.buf = b""
        t.send("/effort off\r")
        if not t.wait_for(lambda b: "effort : défaut".encode() in b, 2.0):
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
delay = float(os.environ.get("A1CODE_TEST_CLIP_DELAY", "0"))
if delay > 0:
    time.sleep(delay)
started = os.environ.get("A1CODE_TEST_CLIP_STARTED", "")
if started:
    with open(started, "w") as marker:
        marker.write("started")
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
else:
    sys.stdout.write(base64.b64encode(raw).decode("ascii"))
"""
    with open(path, "w", encoding="utf-8") as f:
        f.write(script)
    os.chmod(path, 0o755)
    return bindir


def image_env(work_dir, bindir, clip_file, clip_delay="0", clip_started=None, clip_release=None):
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


def main():
    if not os.path.exists(BIN):
        sys.stderr.write("binaire introuvable : %s\n" % BIN)
        return 2
    global BASE
    reset_backend()
    srv = Server(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    BASE = "http://127.0.0.1:%d/v1" % port
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    tmp_root = tempfile.mkdtemp(prefix="a1code-tui-smoke-")
    try:
        copy_scenario(os.path.join(tmp_root, "copy"))
        bang_scenario(os.path.join(tmp_root, "bang"))
        cancel_scenario(os.path.join(tmp_root, "cancel"))
        effort_scenario(os.path.join(tmp_root, "effort"))
        slow_credits_scenario(os.path.join(tmp_root, "credits-one-thread"), {"BLOOD_THREADS": "1"})
        bindir = make_fake_powershell(tmp_root)
        clip_file = os.path.join(tmp_root, "clipboard.png")
        image_file_and_journal_scenario(os.path.join(tmp_root, "images-file"), bindir, clip_file)
        clipboard_async_queue_scenario(os.path.join(tmp_root, "images-async"), bindir, clip_file)
        image_model_block_scenario(os.path.join(tmp_root, "images-block"), bindir, clip_file)
        print("ok: TUI (/copy, !cmd, approbation, interruption, Échap BLOOD_THREADS=1, /effort, crédits lents, images/presse-papiers, 2x4 Mio, file/brouillon)")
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
