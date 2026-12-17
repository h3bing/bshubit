#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""最小 ACP stdio 服务器（mock）—— tests/cases/subagent.bs 的对面。

每个响应之前先发一条通知，用来验证客户端按 id 匹配、而不是读第一行。
用法: python3 tests/tools/mock_acp_server.py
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
    meth = m.get("method")
    prm = m.get("params") or {}
    if meth == "initialize":
        res = {"protocol": "acp-1", "account": "mock", "stream": False,
               "methods": "initialize,session/new,session/prompt,session/close"}
    elif meth == "session/new":
        res = {"session_id": prm.get("id", "s1")}
    elif meth == "session/prompt":
        res = {"session_id": prm.get("id", "s1"), "turns": 1, "calls": 0, "status": 0}
    else:
        res = {}
    sys.stdout.write(json.dumps({"jsonrpc": "2.0", "method": "ui/show", "params": {"page": "mock"}}, separators=(",", ":")) + "\n")
    sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": res}, separators=(",", ":")) + "\n")
    sys.stdout.flush()
