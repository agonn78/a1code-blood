#!/usr/bin/env python3
"""Smoke TUI automatisé via pty (Linux/WSL2, sans réseau externe).

Couvre les régressions de la review qui n'étaient testées qu'à la main :
  - `/copy` (séquence OSC 52) et `/help` (mentionne /copy et !<commande>) ;
  - `!<commande>` : sortie affichée, non journalisée, approbation oui/non ;
  - `!sleep 37` interrompu par Échap, puis /exit quitte rapidement ;
  - Échap pendant l'attente des en-têtes avec BLOOD_THREADS=1 : le tour est
    annulé (TurnFinished annulé) et curl est tué.

Usage : python3 tools/tui_smoke.py [chemin/binaire]  (défaut : ./a1code)
Prérequis : python3, curl.
"""
import base64
import http.server
import json
import os
import pty
import select
import shutil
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
STATE = {"mode": "ok", "hits": 0, "stop": None}


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *args):
        pass

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n)
        STATE["hits"] += 1
        try:
            req = json.loads(raw.decode("utf-8")) if raw else {}
        except Exception:
            req = {}
        if STATE["mode"] == "hang":
            STATE["stop"].wait(25.0)
            return
        if req.get("stream") is True:
            body = b'data: {"choices":[{"delta":{"content":"texte-a-copier"}}]}\n\ndata: [DONE]\n\n'
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            try:
                self.wfile.write(body)
                self.wfile.flush()
            except OSError:
                pass
        else:
            body = b'{"choices":[{"message":{"role":"assistant","content":"texte-a-copier"}}]}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            try:
                self.wfile.write(body)
                self.wfile.flush()
            except OSError:
                pass


class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address):
        pass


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
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 40, 120, 0, 0))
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
        self.read(0.9)

    def read(self, duration):
        end = time.time() + duration
        while time.time() < end:
            if select.select([self.master], [], [], 0.05)[0]:
                try:
                    chunk = os.read(self.master, 65536)
                except OSError:
                    break
                if not chunk:
                    break
                self.buf += chunk

    def send(self, data, duration=0.3):
        if isinstance(data, str):
            data = data.encode()
        os.write(self.master, data)
        self.read(duration)

    def wait_for(self, pred, timeout):
        end = time.time() + timeout
        while time.time() < end:
            if pred(self.buf):
                return True
            self.read(0.05)
        return pred(self.buf)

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


def main():
    if not os.path.exists(BIN):
        sys.stderr.write("binaire introuvable : %s\n" % BIN)
        return 2
    STATE["stop"] = threading.Event()
    global BASE
    srv = Server(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    BASE = "http://127.0.0.1:%d/v1" % port
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    tmp_root = tempfile.mkdtemp(prefix="a1code-tui-smoke-")
    try:
        # 1) /copy + /help sur une session existante
        d1 = os.path.join(tmp_root, "copy")
        os.makedirs(d1)
        run_ask(d1)
        t = Tui(d1)
        try:
            t.send("/copy\r", 0.5)
            osc = b"\x1b]52;c;" + base64.b64encode(b"texte-a-copier") + b"\x07"
            if not t.wait_for(lambda b: osc in b, 2.0):
                raise AssertionError("/copy: séquence OSC 52 absente")
            t.buf = b""
            t.send("/help\r", 0.5)
            if not t.wait_for(lambda b: b"/copy" in b and b"!<commande>" in b, 2.0):
                raise AssertionError("/help: /copy ou !<commande> absent")
            t.send("\x1b", 0.2)
            t.send(b"\x15", 0.2)
            t.send("/exit\r", 0.2)
            if not t.wait_exit():
                raise AssertionError("/exit: la TUI ne quitte pas")
        finally:
            t.close()

        # 2) !cmd : sortie visible, non journalisée, approbation oui/non
        d2 = os.path.join(tmp_root, "bang")
        os.makedirs(d2)
        t = Tui(d2)
        try:
            t.send("!echo bonjour-smoke\r", 0.4)
            if not t.wait_for(lambda b: b"bonjour-smoke" in b, 2.0):
                raise AssertionError("!cmd: sortie absente de la TUI")
            if "bonjour-smoke" in read_journal(d2):
                raise AssertionError("!cmd: sortie journalisée")
            marker = os.path.join(d2, "sentinel-smoke")
            t.send("!touch sentinel-smoke\r", 0.6)
            t.send("n", 0.8)
            if os.path.exists(marker):
                raise AssertionError("!cmd: commande exécutée après refus")
            t.send("!touch sentinel-smoke\r", 0.6)
            t.send("y", 0.3)
            deadline = time.time() + 2.0
            while time.time() < deadline and not os.path.exists(marker):
                t.read(0.05)
            if not os.path.exists(marker):
                raise AssertionError("!cmd: commande non exécutée après approbation")
            # 3) !sleep 37 interrompu par Échap
            t.buf = b""
            t.send("!sleep 37\r", 0.6)
            t.send("y", 0.4)
            t.send("\x1b", 0.2)
            if not t.wait_for(lambda b: "commande annulée".encode() in b, 2.0):
                raise AssertionError("!cmd: sortie d'annulation absente")
            t.send("/exit\r", 0.2)
            if not t.wait_exit(2.0):
                raise AssertionError("!cmd interrompu: /exit bloqué")
            if not no_sleep37():
                raise AssertionError("!cmd: processus sleep 37 encore vivant après Échap")
        finally:
            t.close()

        # 4) Échap pendant l'attente des en-têtes avec BLOOD_THREADS=1
        STATE["mode"] = "hang"
        STATE["hits"] = 0
        d3 = os.path.join(tmp_root, "cancel")
        os.makedirs(d3)
        t = Tui(d3, {"BLOOD_THREADS": "1"})
        try:
            t.send("salut\r", 0.3)
            deadline = time.time() + 2.0
            while time.time() < deadline and STATE["hits"] == 0:
                t.read(0.05)
            if STATE["hits"] != 1:
                raise AssertionError("annulation: requête non reçue par le serveur")
            t.send("\x1b", 0.2)
            deadline = time.time() + 3.0
            while time.time() < deadline and "annulé" not in read_journal(d3):
                t.read(0.05)
            if "annulé" not in read_journal(d3):
                raise AssertionError("annulation (BLOOD_THREADS=1): TurnFinished annulé absent")
            t.send("/exit\r", 0.2)
            if not t.wait_exit(2.0):
                raise AssertionError("annulation (BLOOD_THREADS=1): /exit bloqué")
        finally:
            t.close()
        print("ok: TUI (/copy, !cmd, approbation, interruption, Échap BLOOD_THREADS=1)")
        return 0
    finally:
        STATE["stop"].set()
        srv.shutdown()
        srv.server_close()
        shutil.rmtree(tmp_root, ignore_errors=True)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except AssertionError as e:
        sys.stderr.write("échec smoke TUI: %s\n" % e)
        sys.exit(1)
