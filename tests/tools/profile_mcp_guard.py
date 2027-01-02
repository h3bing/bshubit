#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""--agent-profile 与动态 MCP 工具注册顺序门禁（配合 tests/mcp_config.sh 调用）。

两臂对照：
  ① --agent-profile read-only：动态注册的 mcp.a.echo 即使经 profile 后才注册也必须被裁成
     TOOL_OFF —— 调用回「已停用」、不弹审批、不执行 MCP 工具。
  ② 不带 profile：同一调用经审批 allow 后真实执行 echo，工具结果里出现回显标记。
"""
import json
import os
import queue
import socket
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer


def project_root():
    """从本文件向上找 config/paths.conf（不用环境变量/绝对路径）。"""
    d = os.path.dirname(os.path.abspath(__file__))
    while True:
        if os.path.isfile(os.path.join(d, "config", "paths.conf")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            raise SystemExit("!! 找不到 config/paths.conf")
        d = parent


ROOT = project_root()

FINAL = {
    "choices": [{"message": {"role": "assistant", "content": "done"},
                 "finish_reason": "stop"}],
    "usage": {"prompt_tokens": 1, "completion_tokens": 1},
}
MARKER = "profile-e2e-ran"


def tool_call():
    return {
        "choices": [{
            "message": {
                "role": "assistant",
                "content": "",
                "tool_calls": [{
                    "id": "call_prof",
                    "type": "function",
                    "function": {
                        "name": "mcp.a.echo",
                        "arguments": json.dumps({"text": MARKER}),
                    },
                }],
            },
            "finish_reason": "tool_calls",
        }],
        "usage": {"prompt_tokens": 1, "completion_tokens": 2},
    }


class LLMHandler(BaseHTTPRequestHandler):
    calls = 0
    bodies = []

    def log_message(self, *args):
        pass

    def do_POST(self):
        n = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(n)
        LLMHandler.bodies.append(json.loads(raw.decode("utf-8", "replace")))
        LLMHandler.calls += 1
        payload = json.dumps(tool_call() if LLMHandler.calls == 1 else FINAL).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(payload)


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class AgentIO:
    def __init__(self, proc):
        self.proc = proc
        self.q = queue.Queue()
        self.thread = threading.Thread(target=self._pump, daemon=True)
        self.thread.start()
        self.perm_count = 0
        self.reply_id = 1000

    def _pump(self):
        for line in self.proc.stdout:
            self.q.put(line)

    def send(self, obj):
        self.proc.stdin.write(json.dumps(obj, ensure_ascii=False) + "\n")
        self.proc.stdin.flush()

    def until_id(self, want_id, timeout=30.0):
        end = time.time() + timeout
        while time.time() < end:
            try:
                line = self.q.get(timeout=max(0.1, end - time.time()))
            except queue.Empty:
                return None
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except Exception:
                continue
            if obj.get("method") == "session/request_permission":
                self.perm_count += 1
                self.reply_id += 1
                self.send({"jsonrpc": "2.0", "id": self.reply_id,
                           "method": "session/permission",
                           "params": {"request": obj.get("id"), "decision": "allow"}})
                continue
            if obj.get("id") == want_id:
                return obj
        return None


def run_arm(agent, w, tag, extra, script):
    port = free_port()
    srv = HTTPServer(("127.0.0.1", port), LLMHandler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    LLMHandler.calls = 0
    LLMHandler.bodies = []
    store = os.path.join(w, "store-" + tag)
    ws = os.path.join(w, "ws-" + tag)
    os.makedirs(store, exist_ok=True)
    os.makedirs(ws, exist_ok=True)
    cfg = os.path.join(w, "cfg-" + tag + ".json")
    with open(cfg, "w", encoding="utf-8") as f:
        json.dump({
            "store": store,
            "account": "alice",
            "ws": ws,
            "mcpServers": {
                "a": {"command": "python3 " + script.replace("\\", "/"),
                      "timeout_ms": 30000}
            },
        }, f)
    cmd = [agent, "--config", cfg, "--model", "mock", "--transport", "http",
           "--host", "127.0.0.1", "--port", str(port),
           "--path", "/v1/chat/completions"] + list(extra)
    env = dict(os.environ)
    # 仅 MSYS/Windows 需要关闭路径自动转换；其它平台不加环境变量。
    if os.name == "nt":
        env["MSYS_NO_PATHCONV"] = "1"
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, bufsize=1, env=env,
                            # Windows 默认 locale 是 GBK，而 bsagent 输出 UTF-8：
                            # 不显式给编码时 _pump 线程会 UnicodeDecodeError（D-Win 适配）。
                            encoding="utf-8", errors="replace")
    try:
        io = AgentIO(proc)
        io.send({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        if io.until_id(1, timeout=15.0) is None:
            return "initialize 超时"
        io.send({"jsonrpc": "2.0", "id": 2, "method": "session/new", "params": {"id": "s1"}})
        if io.until_id(2, timeout=15.0) is None:
            return "session/new 超时"
        io.send({"jsonrpc": "2.0", "id": 3, "method": "session/prompt",
                 "params": {"id": "s1", "text": "call echo", "goal": "read"}})
        r = io.until_id(3, timeout=40.0)
        if r is None:
            return "prompt 超时无响应"
        st = (r.get("result") or {}).get("status")
        if st is None:
            return "prompt 返回非预期帧: " + json.dumps(r, ensure_ascii=False)[:300]
        tool_text = ""
        for b in LLMHandler.bodies[1:]:
            for m in b.get("messages") or []:
                if m.get("role") == "tool":
                    tool_text += str(m.get("content") or "") + "\n"
        return (st, io.perm_count, tool_text)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
        srv.shutdown()


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--agent", default=os.path.join(ROOT, "bin", "bsagent"))
    ap.add_argument("--work", default=os.path.join(ROOT, ".temp", "profile_mcp_guard"))
    a = ap.parse_args()
    agent = a.agent
    w = a.work
    os.makedirs(w, exist_ok=True)
    script = os.path.join(ROOT, "tests", "tools", "mock_mcp_server.py")

    a1 = run_arm(agent, w, "prof", ["--agent-profile", "read-only"], script)
    if isinstance(a1, str):
        print("FAIL profile arm: " + a1)
        return 1
    st1, pc1, tt1 = a1
    print("profile.readonly.status=%s perm=%d disabled_seen=%s" % (
        st1, pc1, "已停用" in tt1))
    if st1 != 0 or pc1 != 0 or "已停用" not in tt1 or MARKER in tt1:
        print("FAIL: read-only profile 下 mcp.a.echo 未被彻底停用 tool=%s" % tt1)
        return 1

    a2 = run_arm(agent, w, "open", [], script)
    if isinstance(a2, str):
        print("FAIL open arm: " + a2)
        return 1
    st2, pc2, tt2 = a2
    print("profile.open.status=%s perm=%d echo_ran=%s" % (
        st2, pc2, MARKER in tt2))
    if st2 != 0 or pc2 < 1 or MARKER not in tt2:
        print("FAIL: 对照臂（无 profile）mcp.a.echo 未按预期执行 tool=%s" % tt2)
        return 1

    print("profile_mcp_guard: readonly disables dynamic MCP, open arm executes after permission")
    return 0


if __name__ == "__main__":
    sys.exit(main())
