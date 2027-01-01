#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bshubit MCP 十服务冒烟：直接打 bin/<server>.exe（--no-arena 交付件）。

为什么要有这个脚本：仓库的 tests/cases/<server>.bs 是在**宿主进程内**跑
（`bshost --run`，arena 分配器，`_bsa_free` 是空操作），所以
「分配小了越界写」「重复释放」这一类 bug 在门禁里**看不见**；而 bin/ 下的
交付件是 `--no-arena`（真实 malloc/free），一崩就是 `0xC0000374`（堆损坏）。
2027-01-01 的 videomcp 字体格子（8 字节装 HubTtf）就是这么漏过去的。

用法：
    python3 tests/tools/mcp_smoke.py                # 十个服务全跑
    python3 tests/tools/mcp_smoke.py cadmcp docmcp  # 只跑指定服务
    MCP_SUFFIX=.new python3 tests/tools/mcp_smoke.py  # 先验还没替换的二进制

判据（每个服务）：initialize 合法且 serverInfo.name 与目录名一致；instructions
非空；tools/list 合法且每个工具都有 description 与 inputSchema；help 可调用；
一条代表性功能调用返回 ok；未知工具按 JSON-RPC 报错且进程仍存活。
退出码 0 = 全绿。
"""
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SUFFIX = os.environ.get("MCP_SUFFIX", "")
ASSET = ROOT + "/tests/data/png/adam7_16x16.png"

# 每个服务一条「代表性调用」：真的走一遍主流程，而不是只问 help
PROBES = {
    "sdfmcp": ("build", {"ops": [{"op": "sphere", "r": 8, "id": "s"},
                                 {"op": "model", "root": "s", "name": "ball"}]}),
    "imagemcp": ("build", {"ops": [{"op": "canvas", "w": 64, "h": 64},
                                   {"op": "layer_add", "name": "l"},
                                   {"op": "rect", "layer": "l", "x": 8, "y": 8,
                                    "w": 48, "h": 48, "fill": "#33aaff"}]}),
    "audiomcp": ("build", {"ops": [{"op": "tone", "id": "t1", "freq": 440, "dur": 0.2}]}),
    "videomcp": ("assets", {"action": "probe", "path": ASSET}),
    "guimcp": ("validate", {"frame": {"page": "smoke.main", "rev": 1,
                                      "tree": {"t": "pages", "i": "root",
                                               "k": [{"t": "label", "i": "t1", "v": "hi"}]}}}),
    "gismcp": ("calc", {"ops": [{"op": "point", "id": "a", "lon": 116.397, "lat": 39.909},
                                {"op": "point", "id": "b", "lon": 121.473, "lat": 31.230},
                                {"op": "distance", "a": "a", "b": "b"}]}),
    "binmcp": ("info", {"path": ROOT + "/bin/bshost.exe"}),
    "docmcp": ("formats", {}),
    "cadmcp": ("build", {"tree": {"name": "S", "parts": [{"name": "p", "body": {"name": "b",
                 "features": [{"type": "extrude", "profile": {"type": "circle", "r": 5},
                               "dz": 4}]}}]}}),
    "stepmcp": ("inspect", {"path": ROOT + "/tests/data/step/cube_ap203.step"}),
}


class Client(object):
    def __init__(self, exe):
        self.p = subprocess.Popen([exe], cwd=ROOT, stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  text=True, encoding="utf-8", errors="replace", bufsize=1)
        self.rid = 1

    def send(self, obj):
        self.p.stdin.write(json.dumps(obj, ensure_ascii=False) + "\n")
        self.p.stdin.flush()

    def recv(self, timeout=180):
        start = time.time()
        while time.time() - start < timeout:
            line = self.p.stdout.readline()
            if line:
                return line.strip()
        return ""

    def call(self, tool, args, timeout=180):
        self.rid += 1
        self.send({"jsonrpc": "2.0", "id": self.rid, "method": "tools/call",
                   "params": {"name": tool, "arguments": args}})
        line = self.recv(timeout)
        try:
            r = json.loads(line)
        except Exception:
            return "BAD", line[:160]
        c = r.get("result") or {}
        txt = "".join(b.get("text", "") for b in c.get("content", []))
        return ("ERR" if c.get("isError") else "OK"), txt

    def kill(self):
        try:
            self.p.kill()
        except Exception:
            pass


def check(name, results):
    exe = os.path.join(ROOT, "bin", name + SUFFIX + ".exe")
    if not os.path.exists(exe):
        results.append((name, "MISSING", "bin/%s%s.exe not found" % (name, SUFFIX)))
        return
    c = Client(exe)
    try:
        c.send({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2024-11-05", "capabilities": {},
            "clientInfo": {"name": "smoke", "version": "1"}}})
        raw = c.recv(30)
        try:
            info = json.loads(raw)["result"]
        except Exception:
            results.append((name, "FAIL", "initialize not JSON: %r" % raw[:100]))
            return
        si = info.get("serverInfo") or {}
        instr = info.get("instructions") or ""
        problems = []
        if si.get("name") != name:
            problems.append("serverInfo.name=%r" % si.get("name"))
        if not instr:
            problems.append("empty instructions")
        if "h3bing@163.com" not in instr:
            problems.append("instructions缺少联系邮箱")

        c.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        c.send({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        raw = c.recv(30)
        try:
            tools = json.loads(raw)["result"]["tools"]
        except Exception:
            results.append((name, "FAIL", "tools/list not JSON: %r" % raw[:100]))
            return
        names = [t.get("name") for t in tools]
        bad = [t.get("name") for t in tools
               if not t.get("description") or not t.get("inputSchema")]
        if bad:
            problems.append("tools缺 description/inputSchema: %s" % ",".join(bad))

        if "help" in names:
            st, txt = c.call("help", {}, 60)
            if st != "OK":
                problems.append("help failed")
            elif "h3bing@163.com" not in txt:
                problems.append("help缺少联系邮箱")

        # resources / prompts：手册、工具清单、示例、提示词四件套都要能取到
        c.rid += 1
        c.send({"jsonrpc": "2.0", "id": c.rid, "method": "resources/list"})
        raw = c.recv(30)
        try:
            uris = [x["uri"] for x in json.loads(raw)["result"]["resources"]]
        except Exception:
            uris = []
            problems.append("resources/list 不是合法 JSON")
        if "bshubit://%s/manual" % name not in uris:
            problems.append("resources 缺少 bshubit://%s/manual" % name)
        c.rid += 1
        c.send({"jsonrpc": "2.0", "id": c.rid, "method": "resources/read",
                "params": {"uri": "bshubit://%s/manual" % name}})
        raw = c.recv(30)
        try:
            body = json.loads(raw)["result"]["contents"][0]["text"]
        except Exception:
            body = ""
            problems.append("resources/read manual 不是合法 JSON")
        if len(body) < 200:
            problems.append("manual 资源正文过短(%d)" % len(body))

        c.rid += 1
        c.send({"jsonrpc": "2.0", "id": c.rid, "method": "prompts/list"})
        raw = c.recv(30)
        try:
            prompts = [x["name"] for x in json.loads(raw)["result"]["prompts"]]
        except Exception:
            prompts = []
            problems.append("prompts/list 不是合法 JSON")
        if not prompts:
            problems.append("prompts 为空")
        else:
            c.rid += 1
            c.send({"jsonrpc": "2.0", "id": c.rid, "method": "prompts/get",
                    "params": {"name": prompts[0], "arguments": {"task": "smoke"}}})
            raw = c.recv(30)
            try:
                text = json.loads(raw)["result"]["messages"][0]["content"]["text"]
            except Exception:
                text = ""
                problems.append("prompts/get 不是合法 JSON")
            if "smoke" not in text:
                problems.append("prompts/get 未带上 task 参数")

        tool, args = PROBES.get(name, ("help", {}))
        st, txt = c.call(tool, args)
        if st != "OK":
            problems.append("%s failed: %s" % (tool, txt[:120]))

        # 未知工具必须按 JSON-RPC 报错，且进程继续服务
        c.rid += 1
        c.send({"jsonrpc": "2.0", "id": c.rid, "method": "tools/call",
                "params": {"name": "no_such_tool", "arguments": {}}})
        raw = c.recv(30)
        if "-32602" not in raw:
            problems.append("unknown tool 未按 -32602 报错")
        st2, _ = c.call("help", {}, 60) if "help" in names else ("OK", "")
        if c.p.poll() is not None:
            problems.append("进程在错误输入后退出 rc=%s" % c.p.poll())

        if problems:
            results.append((name, "FAIL", "; ".join(problems)))
        else:
            results.append((name, "PASS", "%d tools, instr=%d" % (len(tools), len(instr))))
    finally:
        c.kill()


def main():
    want = sys.argv[1:]
    names = want or list(PROBES.keys())
    results = []
    for n in names:
        check(n, results)
        sys.stdout.write(".")
        sys.stdout.flush()
    print()
    bad = 0
    for name, status, detail in results:
        print("  %-9s %-6s %s" % (name, status, detail))
        if status != "PASS":
            bad += 1
    print("%d/%d passed" % (len(results) - bad, len(results)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
