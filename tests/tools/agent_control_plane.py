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
    webhooks = []

    def log_message(self, *args):
        pass

    def do_POST(self):
        n = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(n)
        # notify 等工具的 webhook 回调与本 LLM 端点分开计数，避免干扰剧本步数
        if self.path != "/v1/chat/completions":
            Handler.webhooks.append((self.path, raw.decode("utf-8", "replace")))
            payload = b'{"ok":true}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(payload)
            return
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
    # 真超时：后台线程读阻塞管道，主线程按秒数从队列取，绝不卡在裸 readline() 上。
    q = getattr(proc, "_bs_q", None)
    end = time.time() + timeout
    while time.time() < end:
        try:
            line = q.get(timeout=max(0.05, end - time.time())) if q is not None else None
        except Exception:
            return None
        if line is None:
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
    # 缓存非目标 RPC 响应（如权限回执与 prompt 响应乱序到达），避免读掉后永久等不到。
    stash = getattr(proc, "_bs_stash", None)
    if stash is None:
        stash = []
        proc._bs_stash = stash
    for i, it in enumerate(stash):
        if it.get("id") == want_id:
            return stash.pop(i)
    end = time.time() + timeout
    while time.time() < end:
        obj = read_line(proc, timeout=max(0.1, end - time.time()))
        if obj is None:
            return None
        if obj.get("id") == want_id:
            return obj
        if obj.get("id") is not None and obj.get("method") is None:
            stash.append(obj)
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


def start_agent(port, w, tag, extra=None):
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
    if extra:
        cmd.extend(extra)
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, bufsize=1,
                            # Windows 默认 locale 是 GBK，而 bsagent 输出 UTF-8：
                            # 不显式给编码时读线程会 UnicodeDecodeError（Windows 适配）。
                            encoding="utf-8", errors="replace")
    import queue
    q = queue.Queue()
    proc._bs_q = q

    def _pump():
        for ln in proc.stdout:
            q.put(ln)
        q.put(None)

    def _err_drain():
        for _ in proc.stderr:
            pass

    threading.Thread(target=_pump, daemon=True).start()
    threading.Thread(target=_err_drain, daemon=True).start()
    return proc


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
        try:
            proc.kill()
            proc.wait(timeout=3)
        except Exception:
            pass


def run_cancel(agent, port, w):
    Handler.calls = 0
    # Windows 的 tool_bash 走 cmd.exe /c .bat，没有 POSIX sleep；用 ping 造 3 秒延迟。
    slow_cmd = "ping -n 4 127.0.0.1 >nul" if os.name == "nt" else "sleep 3"
    Handler.first = tool_call("bash", json.dumps({"command": slow_cmd}))
    # bash 默认已收紧为 APPROVE_ALWAYS：本场景测取消链路本身，显式放行 bash；
    # 默认审批拦截由 run_bash_guard 单独断言。
    proc = start_agent(port, w, "cancel", ["--allow-tool", "bash"])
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
    # AUTO-P1-01：任务声明的验收（artifact.probe）随 session/prompt 下发；
    # 收尾门必须真跑一次，通过才 status=0。
    accept_path = os.path.join(w, "accept.txt")
    with open(accept_path, "w", encoding="utf-8") as f:
        f.write("ok")
    proc = start_agent(port, w, "approval")
    try:
        if not setup_session(proc, "s2"):
            return "approval: initialize/session/new 失败"
        send(proc, {"jsonrpc": "2.0", "id": 3, "method": "session/prompt",
                    "params": {"id": "s2", "text": "list mcp", "goal": "read",
                               "accept": "artifact.probe:" + accept_path}})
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
        # P4-02 审计：ask（问了什么）与 answer（allow/deny）各一条。
        apath = os.path.join(w, "store-approval", "alice", "approval_audit.jsonl")
        with open(apath, encoding="utf-8") as f:
            rows = [json.loads(x) for x in f if x.strip()]
        kinds = [r.get("kind") for r in rows]
        print("approval.audit=%s" % kinds)
        if kinds != ["ask", "answer"]:
            return "approval: 审计应 ask+answer 各一条 raw=%s" % json.dumps(rows, ensure_ascii=False)
        if "tool=mcp" not in (rows[0].get("detail") or "") or rows[1].get("detail") != "allow":
            return "approval: 审计内容不对 raw=%s" % json.dumps(rows, ensure_ascii=False)
        send(proc, {"jsonrpc": "2.0", "id": 200, "method": "audit/find",
                    "params": {"keyword": "tool=mcp"}})
        r5 = read_until(proc, 200, timeout=15.0)
        line5 = ((r5 or {}).get("result") or {}).get("line")
        print("approval.audit_find=%s" % (line5 is not None))
        if not line5 or '"kind":"ask"' not in line5:
            return "approval: audit/find 未命中 raw=%s" % json.dumps(r5, ensure_ascii=False)
        send(proc, {"jsonrpc": "2.0", "id": 202, "method": "audit/find",
                    "params": {"keyword": "tool=mcp", "since_ms": int(time.time() * 1000) + 10000}})
        r7 = read_until(proc, 202, timeout=15.0)
        future = ((r7 or {}).get("result") or {}).get("line")
        print("approval.audit_since=%s" % future)
        if future is not None:
            return "approval: since_ms 未来仍命中 raw=%s" % json.dumps(r7, ensure_ascii=False)
        send(proc, {"jsonrpc": "2.0", "id": 203, "method": "audit/find",
                    "params": {"keyword": "tool=mcp", "kind": "answer"}})
        r8 = read_until(proc, 203, timeout=15.0)
        kindmiss = ((r8 or {}).get("result") or {}).get("line")
        print("approval.audit_kind=%s" % kindmiss)
        if kindmiss is not None:
            return "approval: kind=answer 仍命中 ask raw=%s" % json.dumps(r8, ensure_ascii=False)
        send(proc, {"jsonrpc": "2.0", "id": 201, "method": "audit/find",
                    "params": {"keyword": "nope"}})
        r6 = read_until(proc, 201, timeout=15.0)
        miss = ((r6 or {}).get("result") or {}).get("line")
        print("approval.audit_miss=%s" % miss)
        if miss is not None:
            return "approval: audit/find 未命中应回 null raw=%s" % json.dumps(r6, ensure_ascii=False)
        return None
    finally:
        stop_agent(proc)


def run_bash_guard(agent, port, w):
    # bash 默认 APPROVE_ALWAYS：不开 --allow-tool bash 时必须发审批帧，deny 后不落文件。
    Handler.calls = 0
    Handler.bodies = []
    marker = os.path.join(w, "ws-bashguard", "guard_marker.txt")
    Handler.first = tool_call("bash", json.dumps({"command": "echo owned > guard_marker.txt"}))
    proc = start_agent(port, w, "bashguard")
    try:
        if not setup_session(proc, "sg"):
            return "bashguard: initialize/session/new 失败"
        send(proc, {"jsonrpc": "2.0", "id": 3, "method": "session/prompt",
                    "params": {"id": "sg", "text": "write marker", "goal": "read"}})
        perm = read_permission(proc, timeout=15.0)
        asked = perm is not None
        pre_exists = os.path.exists(marker)
        print("bashguard.asked=%s pre_exists=%s" % (asked, pre_exists))
        if not asked:
            return "bashguard: 默认 bash 未发审批帧（疑似静默执行）"
        if pre_exists:
            return "bashguard: 审批答复前 marker 已存在"
        req = perm.get("id")
        send(proc, {"jsonrpc": "2.0", "id": 100, "method": "session/permission",
                    "params": {"request": req, "decision": "deny"}})
        pr = read_until(proc, 100, timeout=10.0)
        if pr is None or (pr.get("result") or {}).get("allow") is not False:
            return "bashguard: deny 回执异常 raw=%s" % json.dumps(pr, ensure_ascii=False)
        r = read_until(proc, 3, timeout=20.0)
        blocked = (not os.path.exists(marker))
        print("bashguard.blocked=%s prompt_done=%s" % (blocked, r is not None))
        if r is None or not blocked:
            return "bashguard: deny 后未收口或文件被写出 raw=%s" % json.dumps(r, ensure_ascii=False)
        fed_back = any("未获授权" in json.dumps(b, ensure_ascii=False) for b in Handler.bodies[1:])
        print("bashguard.feedback=%s" % fed_back)
        if not fed_back:
            return "bashguard: 第二轮 LLM 请求未见拒绝原因"
        return None
    finally:
        stop_agent(proc)


def run_allow_net(agent, port, w):
    # --allow-net 只放行 RISK_NETWORK：mcp（RISK_EXEC）仍须审批，notify（RISK_NETWORK）免审直达。
    Handler.webhooks = []
    Handler.calls = 0
    Handler.bodies = []
    Handler.first = tool_call("mcp", "{\"action\":\"list\"}")
    proc = start_agent(port, w, "allow-net", ["--allow-net"])
    try:
        if not setup_session(proc, "sa"):
            return "allow_net: initialize/session/new 失败"
        send(proc, {"jsonrpc": "2.0", "id": 3, "method": "session/prompt",
                    "params": {"id": "sa", "text": "mcp list", "goal": "read"}})
        perm = read_permission(proc, timeout=15.0)
        print("allow_net.mcp_asks=%s" % (perm is not None))
        if perm is None:
            return "allow_net: mcp 被 --allow-net 静默放行了"
        send(proc, {"jsonrpc": "2.0", "id": 101, "method": "session/permission",
                    "params": {"request": perm.get("id"), "decision": "deny"}})
        pr = read_until(proc, 101, timeout=10.0)
        r3 = read_until(proc, 3, timeout=15.0)
        if pr is None or r3 is None:
            return "allow_net: mcp deny 后流程未收口"
        # 同一 --allow-net 下 bash（RISK_EXEC）也必须仍弹审批、deny 后不执行；
        # allow-net 放行 RISK_NETWORK 的正例由纯离线哑工具 guard_exec_policy 用例覆盖。
        Handler.calls = 0
        Handler.bodies = []
        marker = os.path.join(w, "ws-allow-net", "allow_net_marker.txt")
        Handler.first = tool_call("bash", json.dumps({"command": "echo x > allow_net_marker.txt"}))
        send(proc, {"jsonrpc": "2.0", "id": 5, "method": "session/new", "params": {"id": "sa2"}})
        if read_until(proc, 5, timeout=10.0) is None:
            return "allow_net: 第二个 session/new 无响应"
        send(proc, {"jsonrpc": "2.0", "id": 4, "method": "session/prompt",
                    "params": {"id": "sa2", "text": "write marker", "goal": "read"}})
        perm2 = read_permission(proc, timeout=15.0)
        if perm2 is None:
            return "allow_net: bash 被 --allow-net 静默放行了"
        send(proc, {"jsonrpc": "2.0", "id": 102, "method": "session/permission",
                    "params": {"request": perm2.get("id"), "decision": "deny"}})
        pr2 = read_until(proc, 102, timeout=10.0)
        r4 = read_until(proc, 4, timeout=20.0)
        ok_b = (pr2 is not None and r4 is not None and not os.path.exists(marker))
        print("allow_net.bash_asks=True bash_blocked=%s" % ok_b)
        if not ok_b:
            return "allow_net: bash deny 后流程异常 marker_exists=%s" % os.path.exists(marker)
        return None
    finally:
        stop_agent(proc)


def run_idle(agent, port, w):
    # P2-01 空闲队列 RPC：pick 只取低风险、user_active 不取、done 落盘后不再取。
    store = os.path.join(w, "store-idle")
    qdir = os.path.join(store, "alice")
    os.makedirs(qdir, exist_ok=True)
    qpath = os.path.join(qdir, "idle_queue.jsonl")
    with open(qpath, "w", encoding="utf-8") as f:
        f.write('{"id":"t1","kind":"test","risk":"low","benefit":9,"budget":100,"status":"open","note":"idle pick"}\n')
        f.write('{"id":"t2","kind":"crash","risk":"high","benefit":10,"budget":10,"status":"open","note":"blocked"}\n')
    proc = start_agent(port, w, "idle")
    try:
        send(proc, {"jsonrpc": "2.0", "id": 10, "method": "idle/pick",
                    "params": {"budget": 500}})
        r1 = read_until(proc, 10, timeout=15.0)
        item1 = ((r1 or {}).get("result") or {}).get("item") or {}
        print("idle.pick1=%s" % item1.get("id"))
        if item1.get("id") != "t1":
            return "idle: 第一次 pick 期望 t1，raw=%s" % json.dumps(r1, ensure_ascii=False)
        send(proc, {"jsonrpc": "2.0", "id": 11, "method": "idle/pick",
                    "params": {"budget": 500, "user_active": 1}})
        r2 = read_until(proc, 11, timeout=15.0)
        item2 = ((r2 or {}).get("result") or {}).get("item")
        print("idle.active_item=%s" % item2)
        if item2 is not None:
            return "idle: user_active=1 仍取到项 raw=%s" % json.dumps(r2, ensure_ascii=False)
        send(proc, {"jsonrpc": "2.0", "id": 12, "method": "idle/done",
                    "params": {"id": "t1"}})
        r3 = read_until(proc, 12, timeout=15.0)
        marked = ((r3 or {}).get("result") or {}).get("marked")
        print("idle.marked=%s" % marked)
        if marked != 1:
            return "idle: done 未落盘 raw=%s" % json.dumps(r3, ensure_ascii=False)
        send(proc, {"jsonrpc": "2.0", "id": 13, "method": "idle/pick",
                    "params": {"budget": 1000}})
        r4 = read_until(proc, 13, timeout=15.0)
        item4 = ((r4 or {}).get("result") or {}).get("item")
        print("idle.pick_after_done=%s" % item4)
        if item4 is not None:
            return "idle: done 后仍取到项 raw=%s" % json.dumps(r4, ensure_ascii=False)
        return None
    finally:
        stop_agent(proc)


def run_idle_once(agent, port, w):
    # --idle-once：取一个低风险项跑一次，status=0 记 done；高风险项不动。
    Handler.calls = 0
    Handler.first = FINAL
    store = os.path.join(w, "store-idle-once")
    qdir = os.path.join(store, "alice")
    os.makedirs(qdir, exist_ok=True)
    qpath = os.path.join(qdir, "idle_queue.jsonl")
    with open(qpath, "w", encoding="utf-8") as f:
        f.write('{"id":"t1","kind":"test","risk":"low","benefit":9,"budget":100,"status":"open","note":"idle once"}\n')
        f.write('{"id":"t2","kind":"crash","risk":"high","benefit":10,"budget":10,"status":"open","note":"blocked"}\n')
    proc = start_agent(port, w, "idle-once", ["--idle-once"])
    try:
        try:
            proc.wait(timeout=30)
        except Exception:
            return "idle-once: 进程未在 30 秒内退出"
        with open(qpath, encoding="utf-8") as f:
            rows = [json.loads(x) for x in f if x.strip()]
        by_id = {r.get("id"): r for r in rows}
        print("idle_once.calls=%d t1=%s t2=%s" % (
            Handler.calls, by_id.get("t1", {}).get("status"), by_id.get("t2", {}).get("status")))
        if Handler.calls < 1:
            return "idle-once: mock LLM 没收到 prompt"
        if by_id.get("t1", {}).get("status") != "done":
            return "idle-once: t1 未记 done raw=%s" % json.dumps(by_id, ensure_ascii=False)
        if by_id.get("t2", {}).get("status") != "open":
            return "idle-once: 高风险 t2 被动了 raw=%s" % json.dumps(by_id, ensure_ascii=False)
        return None
    finally:
        stop_agent(proc)


def run_idle_loop(agent, port, w):
    # --idle-loop --idle-max 2：处理满 2 项后自行退出；第 3 个低风险与高风险都不动。
    Handler.calls = 0
    Handler.first = FINAL
    store = os.path.join(w, "store-idle-loop")
    qdir = os.path.join(store, "alice")
    os.makedirs(qdir, exist_ok=True)
    qpath = os.path.join(qdir, "idle_queue.jsonl")
    with open(qpath, "w", encoding="utf-8") as f:
        f.write('{"id":"t1","kind":"test","risk":"low","benefit":9,"budget":100,"status":"open","note":"loop one"}\n')
        f.write('{"id":"t2","kind":"debt","risk":"low","benefit":8,"budget":100,"status":"open","note":"loop two"}\n')
        f.write('{"id":"t3","kind":"doc","risk":"low","benefit":7,"budget":100,"status":"open","note":"loop three"}\n')
        f.write('{"id":"t4","kind":"crash","risk":"high","benefit":10,"budget":10,"status":"open","note":"blocked"}\n')
    proc = start_agent(port, w, "idle-loop", ["--idle-loop", "--idle-interval", "1", "--idle-max", "2"])
    try:
        try:
            proc.wait(timeout=30)
        except Exception:
            return "idle-loop: 进程未在 30 秒内退出"
        with open(qpath, encoding="utf-8") as f:
            rows = {r.get("id"): r for r in (json.loads(x) for x in f if x.strip())}
        print("idle_loop.calls=%d t1=%s t2=%s t3=%s t4=%s" % (
            Handler.calls, rows.get("t1", {}).get("status"), rows.get("t2", {}).get("status"),
            rows.get("t3", {}).get("status"), rows.get("t4", {}).get("status")))
        if Handler.calls != 2:
            return "idle-loop: 期望 2 次 prompt，实际 %d" % Handler.calls
        if rows.get("t1", {}).get("status") != "done" or rows.get("t2", {}).get("status") != "done":
            return "idle-loop: 前两项未 done raw=%s" % json.dumps(rows, ensure_ascii=False)
        if rows.get("t3", {}).get("status") != "open" or rows.get("t4", {}).get("status") != "open":
            return "idle-loop: 第三项/高风险项被动了 raw=%s" % json.dumps(rows, ensure_ascii=False)
        return None
    finally:
        stop_agent(proc)


def run_notify(agent, port, w):
    # notify/digest 只列未确认、按级分组；notify/ack 后从摘要里消失。
    store = os.path.join(w, "store-notify")
    qdir = os.path.join(store, "alice")
    os.makedirs(qdir, exist_ok=True)
    qpath = os.path.join(qdir, "notify_queue.jsonl")
    with open(qpath, "w", encoding="utf-8") as f:
        f.write('{"id":"n1","ts":1000,"level":"decision","kind":"info","title":"计划完成","body":"b1","ack":0}\n')
        f.write('{"id":"n2","ts":2000,"level":"approval","kind":"action","title":"要审批","body":"b2","ack":0}\n')
        f.write('{"id":"n3","ts":3000,"level":"failure","kind":"error","title":"测试红","body":"b3","ack":0}\n')
    proc = start_agent(port, w, "notify")
    try:
        send(proc, {"jsonrpc": "2.0", "id": 20, "method": "notify/digest", "params": {}})
        r1 = read_until(proc, 20, timeout=15.0)
        res1 = (r1 or {}).get("result") or {}
        d1 = res1.get("digest") or ""
        print("notify.unacked=%s digest_len=%d" % (res1.get("unacked"), len(d1)))
        if res1.get("unacked") != 3:
            return "notify: 期望 unacked=3 raw=%s" % json.dumps(r1, ensure_ascii=False)
        if "计划完成" not in d1 or "要审批" not in d1 or "测试红" not in d1:
            return "notify: 摘要缺项 raw=%s" % json.dumps(r1, ensure_ascii=False)
        send(proc, {"jsonrpc": "2.0", "id": 21, "method": "notify/ack", "params": {"id": "n2"}})
        r2 = read_until(proc, 21, timeout=15.0)
        acked = ((r2 or {}).get("result") or {}).get("acked")
        print("notify.acked=%s" % acked)
        if acked != 1:
            return "notify: ack 未落盘 raw=%s" % json.dumps(r2, ensure_ascii=False)
        send(proc, {"jsonrpc": "2.0", "id": 22, "method": "notify/digest", "params": {}})
        r3 = read_until(proc, 22, timeout=15.0)
        res3 = (r3 or {}).get("result") or {}
        d3 = res3.get("digest") or ""
        print("notify.after_unacked=%s" % res3.get("unacked"))
        if res3.get("unacked") != 2 or "要审批" in d3:
            return "notify: ack 后摘要仍含该项 raw=%s" % json.dumps(r3, ensure_ascii=False)
        return None
    finally:
        stop_agent(proc)


def run_notify_tool(agent, port, w):
    # notify 工具推送成功后，本地 notify_queue 也落一条（notify/digest 可见）。
    Handler.calls = 0
    Handler.bodies = []
    Handler.webhooks = []
    Handler.first = tool_call("notify", json.dumps({
        "url": "http://127.0.0.1:%d/hook" % port,
        "text": "hello-notify",
    }))
    proc = start_agent(port, w, "notify-tool", ["--allow-net"])
    try:
        if not setup_session(proc, "sn"):
            return "notify-tool: initialize/session/new 失败"
        send(proc, {"jsonrpc": "2.0", "id": 3, "method": "session/prompt",
                    "params": {"id": "sn", "text": "notify", "goal": "read"}})
        r = read_until(proc, 3, timeout=25.0)
        if r is None or ((r.get("result") or {}).get("status") != 0):
            return "notify-tool: prompt 未收口 raw=%s" % json.dumps(r, ensure_ascii=False)
        sent = any("hello-notify" in x[1] for x in Handler.webhooks)
        print("notify_tool.webhook=%s" % sent)
        if not sent:
            return "notify-tool: webhook 未收到"
        send(proc, {"jsonrpc": "2.0", "id": 30, "method": "notify/digest", "params": {}})
        r2 = read_until(proc, 30, timeout=15.0)
        res = (r2 or {}).get("result") or {}
        d = res.get("digest") or ""
        print("notify_tool.unacked=%s" % res.get("unacked"))
        if res.get("unacked") != 1 or "hello-notify" not in d:
            return "notify-tool: 本地队列未落账 raw=%s" % json.dumps(r2, ensure_ascii=False)
        return None
    finally:
        stop_agent(proc)


def run_fix(agent, port, w):
    # fix/record 记两条修复，fix/find 按关键词回查；没有命中回 null。
    proc = start_agent(port, w, "fix")
    try:
        send(proc, {"jsonrpc": "2.0", "id": 40, "method": "fix/record",
                    "params": {"symptom": "hub_text 1110", "root": "长度判据",
                               "patch": "逐字节比较", "verify": "run.sh hub_text"}})
        r1 = read_until(proc, 40, timeout=15.0)
        rec1 = ((r1 or {}).get("result") or {}).get("recorded")
        send(proc, {"jsonrpc": "2.0", "id": 41, "method": "fix/record",
                    "params": {"symptom": "scan timeout", "root": "60<65",
                               "patch": "timeout 120", "verify": "scan.sh"}})
        r2 = read_until(proc, 41, timeout=15.0)
        rec2 = ((r2 or {}).get("result") or {}).get("recorded")
        print("fix.recorded=%s,%s" % (rec1, rec2))
        if rec1 != 1 or rec2 != 1:
            return "fix: 两条记录未落盘 raw=%s / %s" % (
                json.dumps(r1, ensure_ascii=False), json.dumps(r2, ensure_ascii=False))
        send(proc, {"jsonrpc": "2.0", "id": 42, "method": "fix/find",
                    "params": {"keyword": "hub_text"}})
        r3 = read_until(proc, 42, timeout=15.0)
        line = ((r3 or {}).get("result") or {}).get("line")
        print("fix.find_hit=%s" % (line is not None))
        if not line or "长度判据" not in line:
            return "fix: 关键词回查未命中 raw=%s" % json.dumps(r3, ensure_ascii=False)
        send(proc, {"jsonrpc": "2.0", "id": 43, "method": "fix/find",
                    "params": {"keyword": "nope"}})
        r4 = read_until(proc, 43, timeout=15.0)
        miss = ((r4 or {}).get("result") or {}).get("line")
        print("fix.find_miss=%s" % miss)
        if miss is not None:
            return "fix: 未命中应回 null raw=%s" % json.dumps(r4, ensure_ascii=False)
        path = os.path.join(w, "store-fix", "alice", "fix_ledger.jsonl")
        if not os.path.exists(path):
            return "fix: fix_ledger.jsonl 不存在"
        return None
    finally:
        stop_agent(proc)


def run_idle_tokens(agent, port, w):
    # --idle-max-tokens 1：跑完第一项累计 token 达标即退出，第二项不动。
    Handler.calls = 0
    Handler.first = FINAL
    store = os.path.join(w, "store-idle-tokens")
    qdir = os.path.join(store, "alice")
    os.makedirs(qdir, exist_ok=True)
    qpath = os.path.join(qdir, "idle_queue.jsonl")
    with open(qpath, "w", encoding="utf-8") as f:
        f.write('{"id":"t1","kind":"test","risk":"low","benefit":9,"budget":100,"status":"open","note":"tok one"}\n')
        f.write('{"id":"t2","kind":"debt","risk":"low","benefit":8,"budget":100,"status":"open","note":"tok two"}\n')
    proc = start_agent(port, w, "idle-tokens", ["--idle-loop", "--idle-interval", "1", "--idle-max-tokens", "1"])
    try:
        try:
            proc.wait(timeout=30)
        except Exception:
            return "idle-tokens: 进程未在 30 秒内退出"
        with open(qpath, encoding="utf-8") as f:
            rows = {r.get("id"): r for r in (json.loads(x) for x in f if x.strip())}
        print("idle_tokens.calls=%d t1=%s t2=%s" % (
            Handler.calls, rows.get("t1", {}).get("status"), rows.get("t2", {}).get("status")))
        if Handler.calls != 1:
            return "idle-tokens: 期望 1 次 prompt，实际 %d" % Handler.calls
        if rows.get("t1", {}).get("status") != "done" or rows.get("t2", {}).get("status") != "open":
            return "idle-tokens: 配额后仍继续 raw=%s" % json.dumps(rows, ensure_ascii=False)
        return None
    finally:
        stop_agent(proc)


def run_resume(agent, port, w):
    # session/resume 只列 journal 里未闭合的会话（s1 open，s2 closed）。
    store = os.path.join(w, "store-resume")
    qdir = os.path.join(store, "alice")
    os.makedirs(qdir, exist_ok=True)
    with open(os.path.join(qdir, "journal_s1.jsonl"), "w", encoding="utf-8") as f:
        f.write('{"t":"turn_start","turn":1}\n')
    with open(os.path.join(qdir, "journal_s2.jsonl"), "w", encoding="utf-8") as f:
        f.write('{"t":"turn_start","turn":1}\n{"t":"turn_end","status":0}\n')
    proc = start_agent(port, w, "resume")
    try:
        send(proc, {"jsonrpc": "2.0", "id": 50, "method": "session/resume", "params": {}})
        r = read_until(proc, 50, timeout=15.0)
        res = (r or {}).get("result") or {}
        sessions = res.get("sessions") or []
        print("resume.count=%s sessions=%s" % (res.get("count"), sessions))
        if res.get("count") != 1 or sessions != ["s1"]:
            return "resume: 期望 count=1 sessions=[s1] raw=%s" % json.dumps(r, ensure_ascii=False)
        return None
    finally:
        stop_agent(proc)


def run_resume_once(agent, port, w):
    # --resume-once：对未闭合 journal 跑一轮续跑提示，然后退出；journal 收 turn_end。
    Handler.calls = 0
    Handler.first = FINAL
    store = os.path.join(w, "store-resume-once")
    qdir = os.path.join(store, "alice")
    os.makedirs(qdir, exist_ok=True)
    jpath = os.path.join(qdir, "journal_s1.jsonl")
    with open(jpath, "w", encoding="utf-8") as f:
        f.write('{"t":"turn_start","turn":1}\n')
    proc = start_agent(port, w, "resume-once", ["--resume-once"])
    try:
        try:
            proc.wait(timeout=30)
        except Exception:
            return "resume-once: 进程未在 30 秒内退出"
        with open(jpath, encoding="utf-8") as f:
            text = f.read()
        print("resume_once.calls=%d resume=%s turn_end=%s" % (
            Handler.calls, '"t":"resume"' in text, '"t":"turn_end"' in text))
        if Handler.calls < 1:
            return "resume-once: mock LLM 没收到 prompt"
        if '"t":"resume"' not in text or '"t":"turn_end"' not in text:
            return "resume-once: journal 未留 resume/turn_end raw=%s" % text
        return None
    finally:
        stop_agent(proc)


def run_repair(agent, port, w):
    # repair/start：按症状+门禁生成四阶段计划，并挂 fix_ledger 同签名先验。
    proc = start_agent(port, w, "repair")
    try:
        send(proc, {"jsonrpc": "2.0", "id": 60, "method": "fix/record",
                    "params": {"symptom": "hub_text 1110", "root": "长度判据",
                               "patch": "逐字节比较", "verify": "run.sh hub_text"}})
        r0 = read_until(proc, 60, timeout=15.0)
        rec = ((r0 or {}).get("result") or {}).get("recorded")
        send(proc, {"jsonrpc": "2.0", "id": 61, "method": "repair/start",
                    "params": {"symptom": "hub_text 1110", "gate": "run.sh hub_text"}})
        r1 = read_until(proc, 61, timeout=15.0)
        res = (r1 or {}).get("result") or {}
        plan = res.get("plan") or ""
        print("repair.recorded=%s stage=%s prior=%s" % (
            rec, res.get("stage"), "历史修复" in plan))
        if rec != 1:
            return "repair: fix/record 未落盘 raw=%s" % json.dumps(r0, ensure_ascii=False)
        if res.get("stage") != "reproduce" or "四段推进" not in plan or "hub_text 1110" not in plan:
            return "repair: 计划不完整 raw=%s" % json.dumps(r1, ensure_ascii=False)
        if "历史修复" not in plan:
            return "repair: 未挂 fix_ledger 先验 raw=%s" % json.dumps(r1, ensure_ascii=False)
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
    # 工作目录锚在仓库内 .temp/bsctl：tempfile 默认走 TMPDIR（本机是
    # C:\Users\...\AppData\Local\Temp，仓外且随机器变），Windows 受限环境里
    # agent 写不进仓外临时目录，idle/save 等会假红（见 config/paths.conf 裁定 4）。
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    work_root = os.path.join(root, ".temp", "bsctl")
    os.makedirs(work_root, exist_ok=True)
    w = tempfile.mkdtemp(prefix="agentctl.", dir=work_root)
    try:
        e1 = run_cancel(agent, port, w)
        if e1:
            print("FAIL: " + e1)
            return 1
        e2 = run_approval(agent, port, w)
        if e2:
            print("FAIL: " + e2)
            return 1
        e3 = run_bash_guard(agent, port, w)
        if e3:
            print("FAIL: " + e3)
            return 1
        e4 = run_allow_net(agent, port, w)
        if e4:
            print("FAIL: " + e4)
            return 1
        e5 = run_idle(agent, port, w)
        if e5:
            print("FAIL: " + e5)
            return 1
        e6 = run_idle_once(agent, port, w)
        if e6:
            print("FAIL: " + e6)
            return 1
        e7 = run_idle_loop(agent, port, w)
        if e7:
            print("FAIL: " + e7)
            return 1
        e8 = run_notify(agent, port, w)
        if e8:
            print("FAIL: " + e8)
            return 1
        e9 = run_notify_tool(agent, port, w)
        if e9:
            print("FAIL: " + e9)
            return 1
        e10 = run_fix(agent, port, w)
        if e10:
            print("FAIL: " + e10)
            return 1
        e11 = run_idle_tokens(agent, port, w)
        if e11:
            print("FAIL: " + e11)
            return 1
        e12 = run_resume(agent, port, w)
        if e12:
            print("FAIL: " + e12)
            return 1
        e13 = run_resume_once(agent, port, w)
        if e13:
            print("FAIL: " + e13)
            return 1
        e14 = run_repair(agent, port, w)
        if e14:
            print("FAIL: " + e14)
            return 1
        print("RESULT: PASS")
        return 0
    finally:
        srv.shutdown()
        shutil.rmtree(w, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
