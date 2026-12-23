#!/usr/bin/env python3
"""Faux serveur SSE pour le smoke end-to-end CI du harness a1code.

Stdlib uniquement, écoute sur 127.0.0.1:11499 :

- ``GET /health`` -> 200 ``ok`` (sonde de démarrage de la CI).
- ``POST /v1/chat/completions`` avec ``"stream": true`` :
  - 1er appel : un outil ``bash`` (``echo bonjour-e2e``), présenté en deux
    fragments SSE (le nom est répété à l'identique dans le second fragment,
    les ``arguments`` sont coupés entre les deux) pour exercer
    l'assembleur de deltas du client, puis des chunks vides et ``[DONE]`` ;
  - appels suivants : le texte « annonce faite » en deux deltas, puis
    ``[DONE]``.
  ``Content-Type: text/event-stream``.
- Même logique en non-streaming (réponse Chat Completions classique), au cas
  où un appelant bufferisé passerait par le stub.

Chaque appel est journalisé sur stdout avec un compteur. Le serveur tourne
jusqu'à réception de SIGTERM (sortie propre) ou SIGINT.
"""

import json
import signal
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOST = "127.0.0.1"
PORT = 11499

TOOL_ARGS = '{"argv":["echo","bonjour-e2e"]}'
TOOL_ARGS_PART_1 = '{"argv":["echo",'
TOOL_ARGS_PART_2 = '"bonjour-e2e"]}'


class StubHandler(BaseHTTPRequestHandler):
    # Compteur d'appels /v1/chat/completions, partagé entre les threads.
    calls = 0

    def log_message(self, fmt, *args):  # journaliser sur stdout, pas stderr
        sys.stdout.write("[stub] %s - %s\n" % (self.address_string(), fmt % args))
        sys.stdout.flush()

    def _send_body(self, status, body, content_type):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
        self.wfile.flush()

    def do_GET(self):
        if self.path.split("?", 1)[0] == "/health":
            self._send_body(200, "ok", "text/plain; charset=utf-8")
        elif self.path.split("?", 1)[0] == "/":
            self._send_body(200, "ok", "text/plain; charset=utf-8")
        else:
            self._send_body(404, "not found", "text/plain; charset=utf-8")

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        if path != "/v1/chat/completions":
            self._send_body(404, "not found", "text/plain; charset=utf-8")
            return

        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length > 0 else b""
        try:
            request = json.loads(raw.decode("utf-8")) if raw else {}
        except (ValueError, UnicodeDecodeError):
            request = {}

        type(self).calls += 1
        call_no = type(self).calls
        stream = request.get("stream") is True
        sys.stdout.write(
            "[stub] POST /v1/chat/completions call=%d stream=%s\n" % (call_no, stream)
        )
        sys.stdout.flush()

        model = request.get("model") or "test-model"
        if stream:
            self._send_sse(call_no, model)
        else:
            self._send_json(call_no, model)

    # -- réponses -----------------------------------------------------------

    def _chunk(self, model, delta, finish_reason=None):
        payload = {
            "id": "chatcmpl-stub",
            "object": "chat.completion.chunk",
            "model": model,
            "choices": [
                {
                    "index": 0,
                    "delta": delta,
                    "finish_reason": finish_reason,
                }
            ],
        }
        return "data: %s\n\n" % json.dumps(payload, ensure_ascii=False)

    def _send_sse(self, call_no, model):
        if call_no == 1:
            events = [
                # Fragment 1 : id + nom + première moitié des arguments.
                self._chunk(
                    model,
                    {
                        "role": "assistant",
                        "content": "",
                        "tool_calls": [
                            {
                                "index": 0,
                                "id": "call_e2e",
                                "type": "function",
                                "function": {
                                    "name": "bash",
                                    "arguments": TOOL_ARGS_PART_1,
                                },
                            }
                        ],
                    },
                ),
                # Fragment 2 : nom répété à l'identique (l'assembleur
                # assigne `name`, il concatène `arguments`) + suite.
                self._chunk(
                    model,
                    {
                        "tool_calls": [
                            {
                                "index": 0,
                                "type": "function",
                                "function": {
                                    "name": "bash",
                                    "arguments": TOOL_ARGS_PART_2,
                                },
                            }
                        ],
                    },
                ),
                # Chunks vides avant la fin de flux.
                self._chunk(model, {"role": "assistant", "content": ""}),
                self._chunk(
                    model, {"content": ""}, finish_reason="tool_calls"
                ),
            ]
        else:
            events = [
                self._chunk(
                    model, {"role": "assistant", "content": "annonce "}
                ),
                self._chunk(model, {"content": "faite"}),
                self._chunk(model, {"content": ""}, finish_reason="stop"),
            ]
        events.append("data: [DONE]\n\n")
        body = "".join(events).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        self.wfile.flush()
        sys.stdout.write("[stub] call=%d SSE envoye (%d evenements)\n" % (call_no, len(events)))
        sys.stdout.flush()

    def _send_json(self, call_no, model):
        if call_no == 1:
            message = {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {
                        "id": "call_e2e",
                        "type": "function",
                        "function": {
                            "name": "bash",
                            "arguments": TOOL_ARGS,
                        },
                    }
                ],
            }
            finish_reason = "tool_calls"
        else:
            message = {"role": "assistant", "content": "annonce faite"}
            finish_reason = "stop"
        payload = {
            "id": "chatcmpl-stub",
            "object": "chat.completion",
            "model": model,
            "choices": [
                {
                    "index": 0,
                    "message": message,
                    "finish_reason": finish_reason,
                }
            ],
        }
        self._send_body(
            200,
            json.dumps(payload, ensure_ascii=False),
            "application/json",
        )


def main():
    server = ThreadingHTTPServer((HOST, PORT), StubHandler)
    server.daemon_threads = True

    def _stop(signum, _frame):
        sys.stdout.write("[stub] signal %d recu, arret propre\n" % signum)
        sys.stdout.flush()
        # shutdown() doit être appelé hors du thread qui sert : on le lance
        # dans un thread dédié, puis serve_forever ressort et ferme le socket.
        import threading

        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)

    sys.stdout.write("[stub] ecoute sur http://%s:%d\n" % (HOST, PORT))
    sys.stdout.flush()
    try:
        server.serve_forever(poll_interval=0.1)
    finally:
        server.server_close()
        sys.stdout.write("[stub] arrete\n")
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
