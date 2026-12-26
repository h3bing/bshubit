#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""最小 MCP stdio 服务器（mock）—— tests/cases/mcp_client.bs 的对面。

逐行 JSON-RPC：initialize / tools/list / tools/call(echo)。没有外部依赖。
用法: python3 tests/tools/mock_mcp_server.py
"""
import json
import os
import sys
import time

STATE = 0

# stderr 是 MCP 服务器唯一的诊断出口。D-42 让宿主把每个服务器的 stderr 落到
# `<store>/<account>/mcp/<server>.log`。
# ★只在 MOCK_MCP_STDERR=1 时写：run.sh 把 stderr 一并捕进金标，无条件写会让
#   mcp_broker_tools / mcp_broker_lifecycle 这些案平白多两行而全红。
if os.environ.get("MOCK_MCP_STDERR") == "1":
    sys.stderr.write("mock_mcp_server: ready pid=%d\n" % os.getpid())
    sys.stderr.flush()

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
        res = {"tools": [
            {"name": "echo", "description": "回显 text 参数",
             "inputSchema": {"type": "object",
                             "properties": {"text": {"type": "string"}},
                             "required": ["text"]}},
            {"name": "fail", "description": "返回 isError:true",
             "inputSchema": {"type": "object", "properties": {}}},
            {"name": "image", "description": "返回 text + 1x1 PNG image content",
             "inputSchema": {"type": "object", "properties": {}}},
            {"name": "structured", "description": "返回 structuredContent",
             "inputSchema": {"type": "object", "properties": {}}},
            {"name": "nested", "description": "原样回显嵌套 arguments",
             "inputSchema": {"type": "object", "properties": {}}},
            {"name": "slow", "description": "睡 2 秒再回，验证超时/重启",
             "inputSchema": {"type": "object", "properties": {}}},
            {"name": "state", "description": "进程内自增计数，验证会话隔离",
             "inputSchema": {"type": "object", "properties": {}}},
            {"name": "quote\"name", "description": "名字里带引号，验证请求帧转义",
             "inputSchema": {"type": "object", "properties": {}}},
        ]}
    elif method == "tools/call":
        name = m.get("params", {}).get("name", "")
        args = m.get("params", {}).get("arguments", {}) or {}
        if name == "fail":
            res = {"content": [{"type": "text", "text": "boom"}], "isError": True}
        elif name == "image":
            res = {"content": [
                {"type": "text", "text": "preview"},
                {"type": "image",
                 "data": "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=",
                 "mimeType": "image/png"},
            ], "isError": False}
        elif name == "structured":
            res = {"content": [{"type": "text", "text": "structured-ok"}],
                   "structuredContent": {"ok": True, "n": 3}, "isError": False}
        elif name == "nested":
            res = {"content": [{"type": "text",
                                "text": json.dumps(args, separators=(",", ":"))}],
                   "isError": False}
        elif name == "slow":
            time.sleep(2)
            res = {"content": [{"type": "text", "text": "slow-ok"}], "isError": False}
        elif name == "state":
            STATE += 1
            res = {"content": [{"type": "text", "text": str(STATE)}], "isError": False}
        elif name == "quote\"name":
            res = {"content": [{"type": "text", "text": "quoted-ok"}], "isError": False}
        else:
            res = {"content": [{"type": "text", "text": args.get("text", "")}], "isError": False}
    else:
        res = {}
    try:
        sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": res}) + "\n")
        sys.stdout.flush()
    except BrokenPipeError:
        # 父进程超时后会关管道/杀进程组；把 fd 1 指向 /dev/null，
        # 避免解释器收尾时再抛 "Exception ignored" 污染测试输出。
        try:
            devnull = os.open(os.devnull, os.O_WRONLY)
            os.dup2(devnull, 1)
        except Exception:
            pass
        break
