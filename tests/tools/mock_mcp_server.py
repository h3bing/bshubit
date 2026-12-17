#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""最小 MCP stdio 服务器（mock）—— tests/cases/mcp_client.bs 的对面。

逐行 JSON-RPC：initialize / tools/list / tools/call(echo)。没有外部依赖。
用法: python3 tests/tools/mock_mcp_server.py
"""
import json
import sys

for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    try:
        m = json.loads(line)
    except Exception:
        continue
    if "id" not in m:
        continue
    method = m.get("method")
    if method == "initialize":
        res = {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}},
               "serverInfo": {"name": "mock-mcp", "version": "0"}}
    elif method == "tools/list":
        res = {"tools": [{"name": "echo", "description": "回显 text 参数",
                          "inputSchema": {"type": "object",
                                          "properties": {"text": {"type": "string"}},
                                          "required": ["text"]}}]}
    elif method == "tools/call":
        args = m.get("params", {}).get("arguments", {}) or {}
        res = {"content": [{"type": "text", "text": args.get("text", "")}], "isError": False}
    else:
        res = {}
    sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": res}) + "\n")
    sys.stdout.flush()
