#!/usr/bin/env python3
"""Smoke proxy/TLS pour le transport curl de a1code (boucle locale uniquement).

Vérifie via le binaire `a1code chat` :
  - un POST HTTPS à travers un proxy CONNECT (200 + flux SSE) ;
  - un 401 du serveur TLS derrière le proxy remonte « HTTP 401 » (le
    `200 Connection established` du proxy n'est plus pris pour la réponse) ;
  - un refus du proxy (407) remonte le statut dans le détail d'erreur.

Usage : python3 tools/proxy_smoke.py [chemin/binaire]  (défaut : ./a1code)
Prérequis : python3, openssl, curl (déjà requis par a1code).
"""
import http.server
import os
import select
import shutil
import socket
import socketserver
import ssl
import subprocess
import sys
import tempfile
import threading

BIN = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "./a1code")

SSL_STATE = {"mode": "ok", "hits": 0}
PROXY_STATE = {"mode": "ok", "hits": 0}


class TlsHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        self.rfile.read(n)
        SSL_STATE["hits"] += 1
        path = self.path.split("?", 1)[0]
        if path != "/v1/chat/completions":
            self._send(404, "application/json", b'{"error":"not found"}')
            return
        if SSL_STATE["mode"] == "401":
            self._send(401, "application/json", b'{"error":"bad key"}')
            return
        body = b'data: {"choices":[{"delta":{"content":"ok-proxy"}}]}\n\ndata: [DONE]\n\n'
        self._send(200, "text/event-stream", body)

    def _send(self, status, ctype, data):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        try:
            self.wfile.write(data)
            self.wfile.flush()
        except OSError:
            pass


class ProxyHandler(socketserver.BaseRequestHandler):
    def handle(self):
        PROXY_STATE["hits"] += 1
        head = b""
        while b"\r\n\r\n" not in head:
            try:
                chunk = self.request.recv(4096)
            except OSError:
                return
            if not chunk:
                return
            head += chunk
            if len(head) > 65536:
                return
        if PROXY_STATE["mode"] == "refuse":
            try:
                self.request.sendall(
                    b"HTTP/1.1 407 Proxy Authentication Required\r\n"
                    b"Proxy-Authenticate: Basic realm=\"smoke\"\r\n"
                    b"Content-Length: 0\r\n\r\n"
                )
            except OSError:
                pass
            return
        first = head.split(b"\r\n", 1)[0].split()
        if len(first) < 2 or first[0] != b"CONNECT":
            return
        try:
            host, port_s = first[1].rsplit(b":", 1)
            port = int(port_s)
            if host not in (b"localhost", b"127.0.0.1"):
                return
            up = socket.create_connection(("127.0.0.1", port), timeout=5)
        except Exception:
            return
        try:
            self.request.sendall(b"HTTP/1.1 200 Connection established\r\n\r\n")
            socks = [self.request, up]
            while True:
                r, _, _ = select.select(socks, [], [], 10)
                if not r:
                    break
                for s in r:
                    try:
                        data = s.recv(65536)
                    except OSError:
                        data = b""
                    if not data:
                        return
                    (up if s is self.request else self.request).sendall(data)
        except OSError:
            pass
        finally:
            try:
                up.close()
            except OSError:
                pass


class TlsServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address):
        pass


class ProxyServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address):
        pass


def run_chat(base_url, cert_path, proxy_port, work_dir):
    env = {k: v for k, v in os.environ.items() if "proxy" not in k.lower()}
    env.update(
        A1CODE_MODEL="test-model",
        A1CODE_API_KEY="sk-smoke-proxy",
        A1CODE_API_BASE=base_url,
        A1CODE_CONFIG=os.path.join(work_dir, "cfg.toml"),
        XDG_CONFIG_HOME=os.path.join(work_dir, "xdg"),
        XDG_CACHE_HOME=os.path.join(work_dir, "cache"),
        CURL_CA_BUNDLE=cert_path,
        https_proxy="http://127.0.0.1:%d" % proxy_port,
    )
    p = subprocess.run([BIN, "chat", "salut"], cwd=work_dir, env=env, capture_output=True, text=True, timeout=30)
    return p.returncode, p.stdout.strip(), p.stderr.strip()


def main():
    if not os.path.exists(BIN):
        sys.stderr.write("binaire introuvable : %s\n" % BIN)
        return 2
    if shutil.which("openssl") is None:
        sys.stderr.write("openssl introuvable\n")
        return 2
    tmp = tempfile.mkdtemp(prefix="a1code-proxy-smoke-")
    ssl_srv = None
    proxy_srv = None
    try:
        cert = os.path.join(tmp, "cert.pem")
        key = os.path.join(tmp, "key.pem")
        subprocess.run(
            [
                "openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                "-keyout", key, "-out", cert, "-days", "1",
                "-subj", "/CN=localhost",
                "-addext", "subjectAltName=DNS:localhost,IP:127.0.0.1",
            ],
            check=True, capture_output=True, timeout=30,
        )
        ssl_srv = TlsServer(("127.0.0.1", 0), TlsHandler)
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(cert, key)
        ssl_srv.socket = ctx.wrap_socket(ssl_srv.socket, server_side=True)
        ssl_port = ssl_srv.server_address[1]
        threading.Thread(target=ssl_srv.serve_forever, daemon=True).start()

        proxy_srv = ProxyServer(("127.0.0.1", 0), ProxyHandler)
        proxy_port = proxy_srv.server_address[1]
        threading.Thread(target=proxy_srv.serve_forever, daemon=True).start()
        base = "https://localhost:%d/v1" % (ssl_port)

        # 1) 200 à travers le proxy CONNECT
        SSL_STATE["mode"] = "ok"
        PROXY_STATE["mode"] = "ok"
        rc, out, err = run_chat(base, cert, proxy_port, tmp)
        if rc != 0 or out != "ok-proxy":
            sys.stderr.write("proxy ok: attendu rc=0 out=ok-proxy, obtenu rc=%d out=%r err=%r\n" % (rc, out, err))
            return 1

        # 2) 401 réel derrière le proxy
        SSL_STATE["mode"] = "401"
        rc, out, err = run_chat(base, cert, proxy_port, tmp)
        if rc == 0 or "HTTP 401" not in err or "sans aucun delta" in err:
            sys.stderr.write("proxy 401: obtenu rc=%d out=%r err=%r\n" % (rc, out, err))
            return 1

        # 3) 407 du proxy : statut visible dans le détail
        SSL_STATE["mode"] = "ok"
        PROXY_STATE["mode"] = "refuse"
        rc, out, err = run_chat(base, cert, proxy_port, tmp)
        if rc == 0 or "407" not in err:
            sys.stderr.write("proxy 407: obtenu rc=%d out=%r err=%r\n" % (rc, out, err))
            return 1
        print("ok: proxy/TLS (200 via CONNECT, 401 remonté, 407 détaillé)")
        return 0
    finally:
        if ssl_srv is not None:
            ssl_srv.shutdown()
            ssl_srv.server_close()
        if proxy_srv is not None:
            proxy_srv.shutdown()
            proxy_srv.server_close()
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
