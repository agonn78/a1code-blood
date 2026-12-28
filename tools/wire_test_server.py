#!/usr/bin/env python3
"""Serveur HTTP local minimal pour les tests Blood du client curl (wire).

Écoute sur 127.0.0.1 avec un port éphémère, imprime `PORT <n>` sur stdout puis
sert quelques routes déterministes sur /v1/*. Aucun accès réseau externe.
S'arrête seul après 20 s (garde-fou si le test échoue avant `abort`).
"""
import http.server
import signal
import socketserver
import sys
import threading
import time

HITS = {"drop": 0, "flaky": 0}


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *args):
        pass

    def _read_body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(n) if n > 0 else b""

    def _send(self, status, body, headers=None):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(status)
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        try:
            self.wfile.write(data)
            self.wfile.flush()
        except BrokenPipeError:
            pass

    def do_GET(self):
        if self.path == "/v1/hits":
            self._send(200, "drop=%d flaky=%d" % (HITS["drop"], HITS["flaky"]))
            return
        self._send(404, "absent")

    def do_POST(self):
        body = self._read_body()
        path = self.path.split("?", 1)[0]
        if path == "/v1/hits":
            self._send(200, "drop=%d flaky=%d" % (HITS["drop"], HITS["flaky"]))
            return
        if path == "/v1/echo":
            text = body.decode("utf-8", "replace")
            auth = self.headers.get("Authorization", "")
            ct = self.headers.get("Content-Type", "")
            self._send(200, "auth=%s|ct=%s|body=%s" % (auth, ct, text), {"X-Test": "oui"})
            return
        if path == "/v1/summary":
            self._send(
                200,
                "len=%d|start=%s|end=%s|accept=%s|ct=%s"
                % (
                    len(body),
                    body[:8].decode("ascii", "replace"),
                    body[-8:].decode("ascii", "replace"),
                    self.headers.get("Accept", ""),
                    self.headers.get("Content-Type", ""),
                ),
            )
            return
        if path == "/v1/stream":
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            try:
                self.wfile.write(b'data: {"choices":[{"delta":{"content":"ok"}}]}\n\n')
                self.wfile.flush()
                time.sleep(0.05)
                self.wfile.write(b'data: {"choices":[{"delta":{"content":"-fin"}}]}\n\ndata: [DONE]\n\n')
                self.wfile.flush()
            except BrokenPipeError:
                pass
            return
        if path == "/v1/429":
            self._send(429, '{"error":"rate"}', {"Retry-After": "2"})
            return
        if path == "/v1/flaky":
            HITS["flaky"] += 1
            if HITS["flaky"] == 1:
                self._send(429, '{"error":"rate"}', {"Retry-After": "0"})
            else:
                self._send(200, 'data: {"choices":[{"delta":{"content":"apres-429"}}]}\n\ndata: [DONE]\n\n', {"Content-Type": "text/event-stream"})
            return
        if path == "/v1/drop":
            HITS["drop"] += 1
            self.close_connection = True
            try:
                self.connection.shutdown(2)
            except OSError:
                pass
            return
        if path == "/v1/slow":
            time.sleep(1.5)
            self._send(200, "tard")
            return
        self._send(404, "absent")


class Server(socketserver.ThreadingTCPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address):
        pass


def main():
    signal.alarm(20)
    srv = Server(("127.0.0.1", 0), Handler)
    sys.stdout.write("PORT %d\n" % srv.server_address[1])
    sys.stdout.flush()
    try:
        srv.serve_forever(poll_interval=0.05)
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
