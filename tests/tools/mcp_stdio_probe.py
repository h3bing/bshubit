#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""通用 MCP stdio 探针（模板）—— initialize → tools/list → 可选 tools/call。

为什么是 stdio 逐行 JSON-RPC：MCP 的 stdio 传输就是一行一条 JSON-RPC 消息，
不依赖任何 SDK；拿来试任何 MCP server 都同一套。

用法:
    python3 tests/tools/mcp_stdio_probe.py --cmd 'npx -y -p sculta-3d sculta-mcp'
    python3 tests/tools/mcp_stdio_probe.py --cmd 'npx -y -p sculta-3d sculta-mcp' \
        --tool eval --arg 'code=part = box(4, 2, 0.4) | cut(cyl(0.5, 1))'

退出码: 0 = 服务器起了、initialize 有 result；1 = 起不来/协议错。
"""
import argparse
import json
import shlex
import subprocess
import sys

ap = argparse.ArgumentParser()
ap.add_argument("--cmd", required=True, help="启动 MCP server 的命令行（会被 shlex 切分）")
ap.add_argument("--tool", default="", help="可选：tools/list 里的工具名，给了就调用一次")
ap.add_argument("--arg", action="append", default=[], help="工具参数 k=v，可重复")
ap.add_argument("--timeout", type=int, default=300)
a = ap.parse_args()

p = subprocess.Popen(shlex.split(a.cmd), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                     stderr=subprocess.PIPE, text=True, bufsize=1)


def send(o):
    p.stdin.write(json.dumps(o) + "\n")
    p.stdin.flush()


def recv():
    line = p.stdout.readline()
    if not line:
        return None
    try:
        return json.loads(line)
    except Exception:
        return {"raw": line[:300]}


send({"jsonrpc": "2.0", "id": 1, "method": "initialize",
      "params": {"protocolVersion": "2024-11-05", "capabilities": {},
                 "clientInfo": {"name": "bshubit-mcp-probe", "version": "0.1"}}})
ini = recv()
print("INIT:", json.dumps(ini)[:400])
ok = 0
if ini and ("result" in ini):
    ok = 1
if ok == 0:
    print("RESULT: FAIL（initialize 没有 result）")
    p.kill()
    sys.exit(1)
send({"jsonrpc": "2.0", "method": "notifications/initialized"})
send({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
tl = recv()
names = []
try:
    names = [t["name"] for t in tl["result"]["tools"]]
except Exception:
    pass
print("TOOLS:", names)
if a.tool:
    args = {}
    for kv in a.arg:
        k, _, v = kv.partition("=")
        args[k] = v
    send({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
          "params": {"name": a.tool, "arguments": args}})
    print("CALL:", json.dumps(recv())[:1500])
p.stdin.close()
try:
    p.wait(timeout=5)
except Exception:
    p.kill()
print("STDERR:", (p.stderr.read() or "")[:300])
print("RESULT: PASS")
