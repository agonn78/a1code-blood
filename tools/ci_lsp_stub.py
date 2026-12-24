#!/usr/bin/env python3
"""Stub LSP server (stdio, Content-Length) pour les tests a1code.

initialize -> capabilities ; textDocument/definition -> une location
(pointant le début du fichier demandé) ; hover -> texte fixe.
Aucune dépendance externe.
"""
import json
import sys


def read_message(stream):
    length = None
    while True:
        line = stream.readline()
        if not line:
            return None
        line = line.strip()
        if not line:
            break
        if line.lower().startswith(b"content-length:"):
            length = int(line.split(b":", 1)[1].strip())
    if length is None:
        return None
    chunks = []
    remaining = length
    while remaining > 0:
        chunk = stream.read(remaining)
        if not chunk:
            break
        chunks.append(chunk)
        remaining -= len(chunk)
    body = b"".join(chunks)
    if len(body) < length:
        return None
    return json.loads(body.decode("utf-8"))


def send(stream, payload):
    data = json.dumps(payload).encode("utf-8")
    stream.write(b"Content-Length: %d\r\n\r\n" % len(data) + data)
    stream.flush()


inp = sys.stdin.buffer
out = sys.stdout.buffer
while True:
    msg = read_message(inp)
    if msg is None:
        break
    method = msg.get("method", "")
    msg_id = msg.get("id")
    if method == "initialize":
        send(out, {"jsonrpc": "2.0", "id": msg_id,
                   "result": {"capabilities": {"definitionProvider": True}}})
    elif method == "textDocument/definition":
        uri = (msg.get("params") or {}).get("textDocument", {}).get("uri", "")
        send(out, {"jsonrpc": "2.0", "id": msg_id,
                   "result": [{"uri": uri,
                               "range": {"start": {"line": 0, "character": 0},
                                         "end": {"line": 0, "character": 1}}}]})
    elif method == "textDocument/hover":
        send(out, {"jsonrpc": "2.0", "id": msg_id,
                   "result": {"contents": {"kind": "plaintext",
                                            "value": "stub hover"}}})
    elif method == "shutdown":
        send(out, {"jsonrpc": "2.0", "id": msg_id, "result": None})
    elif method == "exit":
        break
