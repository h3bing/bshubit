#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""P1-06 控制面端到端门禁：真 bin/bsagent + 本地 mock LLM。

两条判据：
  ① cancel：prompt 跑到 bash sleep 3 时发 session/cancel；agent 必须回 -76。
  ② approval：prompt 调 mcp（APPROVE_ALWAYS）；agent 发 session/request_permission，
     客户端回 allow；工具执行、第二轮 LLM 收口，prompt 回 status=0。
以前 host_serve_stdio 单线程阻塞在 orch_run 里，这两条帧都读不到。
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

FINAL = {
    "choices": [{"message": {"role": "assistant", "content": "done"},
                 "finish_reason": "stop"}],
    "usage": {"prompt_tokens": 1, "completion_tokens": 1},
}


def tool_call(name, arguments):
    return {
        "choices": [{
            "message": {
                "role": "assistant",
                "content": "",
                "tool_calls": [{
                    "id": "call_1",
                    "type": "function",
                    "function": {"name": name, "arguments": arguments},
                }],
            },
            "finish_reason": "tool_calls",
        }],
        "usage": {"prompt_tokens": 1, "completion_tokens": 2},
    }


class Handler(BaseHTTPRequestHandler):
    calls = 0
    first = None
    bodies = []

    def log_message(self, *args):
        pass

    def do_POST(self):
        n = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(n)
        try:
            Handler.bodies.append(json.loads(raw.decode("utf-8", "replace")))
        except Exception:
            Handler.bodies.append({})
        Handler.calls += 1
        payload = json.dumps(Handler.first if Handler.calls == 1 else FINAL).encode()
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


def send(proc, obj):
    proc.stdin.write(json.dumps(obj, ensure_ascii=False) + "\n")
    proc.stdin.flush()


def read_line(proc, timeout=20.0):
    end = time.time() + timeout
    while time.time() < end:
        line = proc.stdout.readline()
        if not line:
            return None
        line = line.strip()
        if not line:
            continue
        try:
            return json.loads(line)
        except Exception:
            continue
    return None


def read_until(proc, want_id, timeout=20.0):
    end = time.time() + timeout
    while time.time() < end:
        obj = read_line(proc, timeout=max(0.1, end - time.time()))
        if obj is None:
            return None
        if obj.get("id") == want_id:
            return obj
    return None


def read_permission(proc, timeout=20.0):
    end = time.time() + timeout
    while time.time() < end:
        obj = read_line(proc, timeout=max(0.1, end - time.time()))
        if obj is None:
            return None
        if obj.get("method") == "session/request_permission":
            return obj
    return None


def start_agent(port, w, tag):
    store = os.path.join(w, "store-" + tag)
    ws = os.path.join(w, "ws-" + tag)
    os.makedirs(store, exist_ok=True)
    os.makedirs(ws, exist_ok=True)
    agent = os.environ.get("BSAGENT", "bin/bsagent")
    cmd = [
        agent,
        "--store", store,
        "--account", "alice",
        "--ws", ws,
        "--model", "mock",
        "--transport", "http",
        "--host", "127.0.0.1",
        "--port", str(port),
        "--path", "/v1/chat/completions",
    ]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, bufsize=1)


def setup_session(proc, sid):
    send(proc, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    if read_until(proc, 1) is None:
        return False
    send(proc, {"jsonrpc": "2.0", "id": 2, "method": "session/new",
                "params": {"id": sid}})
    return read_until(proc, 2) is not None


def stop_agent(proc):
    try:
        proc.terminate()
        proc.wait(timeout=3)
    except Exception:
        proc.kill()
    try:
        proc.stderr.read()
    except Exception:
        pass


def run_cancel(agent, port, w):
    Handler.calls = 0
    Handler.first = tool_call("bash", "{\"command\":\"sleep 3\"}")
    proc = start_agent(port, w, "cancel")
    try:
        if not setup_session(proc, "s1"):
            return "cancel: initialize/session/new 失败"
        send(proc, {"jsonrpc": "2.0", "id": 3, "method": "session/prompt",
                    "params": {"id": "s1", "text": "sleep", "goal": "read"}})
        time.sleep(0.5)
        send(proc, {"jsonrpc": "2.0", "method": "session/cancel",
                    "params": {"id": "s1"}})
        r = read_until(proc, 3, timeout=20.0)
        if r is None:
            return "cancel: prompt 无响应"
        res = r.get("result")
        if res is not None:
            status = res.get("status")
            cancelled = res.get("cancelled")
        else:
            data = (r.get("error") or {}).get("data") or {}
            status = data.get("code")
            cancelled = status == -76
        print("cancel.status=%s cancel.cancelled=%s" % (status, cancelled))
        if status != -76 or cancelled is not True:
            return "cancel: 期望 -76/true，raw=%s" % json.dumps(r, ensure_ascii=False)
        return None
    finally:
        stop_agent(proc)


def run_approval(agent, port, w):
    Handler.calls = 0
    Handler.bodies = []
    Handler.first = tool_call("mcp", "{\"action\":\"list\"}")
    proc = start_agent(port, w, "approval")
    try:
        if not setup_session(proc, "s2"):
            return "approval: initialize/session/new 失败"
        send(proc, {"jsonrpc": "2.0", "id": 3, "method": "session/prompt",
                    "params": {"id": "s2", "text": "list mcp", "goal": "read"}})
        perm = read_permission(proc, timeout=20.0)
        if perm is None:
            return "approval: 没收到 session/request_permission"
        req = perm.get("id")
        print("approval.request=%s" % req)
        send(proc, {"jsonrpc": "2.0", "id": 100, "method": "session/permission",
                    "params": {"request": req, "decision": "allow"}})
        pr = read_until(proc, 100, timeout=10.0)
        if pr is None:
            return "approval: session/permission 无响应"
        allow = (pr.get("result") or {}).get("allow")
        print("approval.allow=%s" % allow)
        if allow is not True:
            return "approval: 期望 allow=true，raw=%s" % json.dumps(pr, ensure_ascii=False)
        r = read_until(proc, 3, timeout=20.0)
        if r is None:
            return "approval: prompt 无响应"
        res = r.get("result") or {}
        status = res.get("status")
        print("approval.status=%s" % status)
        if status != 0:
            return "approval: 期望 status=0，raw=%s" % json.dumps(r, ensure_ascii=False)
        # 工具真的执行了：第二轮请求体里应有 mcp list 的 tool 结果
        hit = False
        for b in Handler.bodies[1:]:
            if "没有登记任何 MCP 服务器" in json.dumps(b, ensure_ascii=False):
                hit = True
        print("approval.tool_ran=%s" % hit)
        if not hit:
            return "approval: 第二轮请求里看不到 mcp 工具结果"
        return None
    finally:
        stop_agent(proc)


def main():
    agent = os.environ.get("BSAGENT", "bin/bsagent")
    if not os.path.isfile(agent) or not os.access(agent, os.X_OK):
        print("SKIP: %s 不存在" % agent)
        print("RESULT: SKIP")
        return 0
    port = free_port()
    srv = HTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    w = tempfile.mkdtemp(prefix="agentctl.")
    try:
        e1 = run_cancel(agent, port, w)
        if e1:
            print("FAIL: " + e1)
            return 1
        e2 = run_approval(agent, port, w)
        if e2:
            print("FAIL: " + e2)
            return 1
        print("RESULT: PASS")
        return 0
    finally:
        srv.shutdown()
        shutil.rmtree(w, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())