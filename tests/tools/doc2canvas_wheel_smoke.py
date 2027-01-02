#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Doc2Canvas wheel / console-script 冒烟（stdio MCP）。

在任意目录拉起 ``bshubit-doc2canvas``（或解压后的 console script），验证：
  1. initialize 返回 serverInfo.name=doc2canvas、非空 instructions、协议版本；
  2. 支持 protocolVersion 协商（请求 2025-03-26 时原样返回）；
  3. tools/list 含 render 且带 preset 参数；
  4. render {preset:xhs} 返回 image/png image content（base64 以 PNG 魔数开头）；
  5. formats 列出 presets 与 image_formats。

用法:
    python3 tests/tools/doc2canvas_wheel_smoke.py --cmd "bshubit-doc2canvas"
    python3 tests/tools/doc2canvas_wheel_smoke.py --cmd ".temp/wheel_prefix/Scripts/bshubit-doc2canvas.exe"
"""
import argparse
import base64
import json
import os
import shlex
import subprocess
import sys

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def fail(msg):
    print("FAIL:", msg)
    return 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cmd", required=True, help="启动命令（会被 shlex 切分）")
    ap.add_argument("--cwd", default=None, help="工作目录（默认系统临时目录，验证不依赖仓库 cwd）")
    a = ap.parse_args()
    argv = shlex.split(a.cmd) if os.name != "nt" else a.cmd.split()
    env = dict(os.environ)
    cwd = a.cwd or os.environ.get("TEMP") or "/tmp"
    try:
        p = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, cwd=cwd, env=env,
                             text=True, encoding="utf-8", errors="replace", bufsize=1)
    except OSError as e:
        return fail("cannot start %r: %s" % (a.cmd, e))

    def rpc(obj):
        p.stdin.write(json.dumps(obj, ensure_ascii=False) + "\n")
        p.stdin.flush()
        line = p.stdout.readline()
        if not line:
            raise RuntimeError("server closed stdout; stderr=%r" % p.stderr.read()[:400])
        return json.loads(line)

    try:
        init = rpc({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-03-26", "capabilities": {},
            "clientInfo": {"name": "doc2canvas-wheel-smoke", "version": "1.0"}}})
        r = init.get("result") or {}
        si = r.get("serverInfo") or {}
        if si.get("name") != "doc2canvas":
            return fail("serverInfo.name=%r" % si.get("name"))
        if r.get("protocolVersion") != "2025-03-26":
            return fail("protocolVersion negotiation got %r" % r.get("protocolVersion"))
        if not r.get("instructions"):
            return fail("empty instructions")
        p.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
        p.stdin.flush()

        tl = rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        tools = {t["name"]: t for t in tl["result"]["tools"]}
        if "render" not in tools:
            return fail("render tool missing")
        if "preset" not in tools["render"]["inputSchema"].get("properties", {}):
            return fail("render.preset missing")

        fm = rpc({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                  "params": {"name": "formats", "arguments": {}}})
        fj = json.loads(fm["result"]["content"][0]["text"])
        if fj.get("count") != 58 or "xhs" not in (fj.get("presets") or []):
            return fail("formats payload unexpected: count=%r presets=%r" % (fj.get("count"), fj.get("presets")))
        if "png" not in (fj.get("image_formats") or []):
            return fail("formats.image_formats missing png")

        resp = rpc({"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {
            "name": "render", "arguments": {
                "from": "markdown", "preset": "xhs", "h": 480,
                "content": "# Doc2Canvas\n\n- wheel bundled engine + font\n- runs from any cwd"}}})
        res = resp.get("result") or {}
        if res.get("isError"):
            return fail("render isError: %s" % res.get("content", [{}])[0].get("text", "")[:160])
        imgs = [c for c in res.get("content", []) if c.get("type") == "image"]
        if not imgs or imgs[0].get("mimeType") != "image/png":
            return fail("no image/png content")
        raw = base64.b64decode(imgs[0].get("data", ""))
        if not raw.startswith(PNG_MAGIC) or len(raw) < 500:
            return fail("image payload is not a valid PNG (%d bytes)" % len(raw))
        print("PASS doc2canvas wheel smoke: png=%d bytes, tools=%s" % (len(raw), ",".join(sorted(tools))))
    except Exception as e:
        return fail(str(e))
    finally:
        try:
            p.stdin.close()
            p.wait(timeout=5)
        except Exception:
            p.kill()
    return 0


if __name__ == "__main__":
    sys.exit(main())
