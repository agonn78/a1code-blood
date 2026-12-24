#!/usr/bin/env python3
"""Stub MCP server (stdio, JSON-RPC lignes) pour les tests a1code.

initialize -> result minimal ; tools/list -> echo_tool ;
tools/call -> écho de arguments.text. Aucune dépendance externe.
"""
import json
import sys

for raw in sys.stdin:
    line = raw.strip()
    if not line:
        continue
    msg = json.loads(line)
    method = msg.get("method", "")
    msg_id = msg.get("id")
    if method == "initialize":
        out = {"jsonrpc": "2.0", "id": msg_id,
               "result": {"protocolVersion": "2024-11-05", "capabilities": {}}}
    elif method == "tools/list":
        out = {"jsonrpc": "2.0", "id": msg_id,
               "result": {"tools": [{"name": "echo_tool",
                                     "description": "écho le texte reçu"}]}}
    elif method == "tools/call":
        params = msg.get("params", {})
        args = params.get("arguments", {}) or {}
        text = args.get("text", "")
        out = {"jsonrpc": "2.0", "id": msg_id,
               "result": {"content": [{"type": "text", "text": text}]}}
    else:
        continue
    print(json.dumps(out), flush=True)
