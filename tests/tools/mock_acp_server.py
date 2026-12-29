#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""最小 ACP stdio 服务器（mock）—— tests/cases/subagent.bs 的对面。

每个响应之前先发一条通知，用来验证客户端按 id 匹配、而不是读第一行。
用法: python3 tests/tools/mock_acp_server.py
"""
import json
import os
import sys
import time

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
        text = prm.get("text") or ""
        if "sleep" in text:
            time.sleep(2)
        if "approve" in text:
            # 反向审批：先发 session/request_permission，再等父侧回 session/permission
            # （父侧是**通知**，没有 id，所以这里按 method+request 号认，不按 id 认）
            # demand 形状与真 agent 的 tool_guard_demand 一致（actor/tool/target），
            # 这样 cli_gate 的 `bs ask --approve` 白名单判定跑的是同一句话。
            demand = "mock-ask"
            if "approve-run" in text:
                demand = "actor=mock tool=run target=/tmp/mock.bs"
            req = {"jsonrpc": "2.0", "id": 777, "method": "session/request_permission",
                   "params": {"session": prm.get("id", "s1"), "demand": demand}}
            sys.stdout.write(json.dumps(req, separators=(",", ":")) + "\n")
            sys.stdout.flush()
            decision = "deny"
            for l2 in sys.stdin:
                l2 = l2.strip()
                if not l2:
                    continue
                try:
                    m2 = json.loads(l2)
                except Exception:
                    continue
                p2 = m2.get("params") or {}
                if m2.get("method") == "session/permission" and p2.get("request") == 777:
                    decision = p2.get("decision") or "deny"
                    break
            res = {"session_id": prm.get("id", "s1"), "turns": 1, "calls": 1,
                   "status": 0, "text": "decision=" + decision}
        elif "artifact" in text:
            res = {"session_id": prm.get("id", "s1"), "turns": 1, "calls": 1,
                   "status": 0, "text": "产物已落盘",
                   "artifacts": ["/tmp/bsh_task_art/a.txt", "/tmp/bsh_task_art/b.svg"]}
        elif "fail" in text:
            res = {"session_id": prm.get("id", "s1"), "turns": 1, "calls": 0,
                   "status": 1, "text": "boom"}
        else:
            res = {"session_id": prm.get("id", "s1"), "turns": 1, "calls": 0,
                   "status": 0, "text": "42"}
    else:
        res = {}
    try:
        sys.stdout.write(json.dumps({"jsonrpc": "2.0", "method": "ui/show", "params": {"page": "mock"}}, separators=(",", ":")) + "\n")
        sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": res}, separators=(",", ":")) + "\n")
        sys.stdout.flush()
    except BrokenPipeError:
        # 父进程超时后会直接杀进程组；Python 在退出时刷 stdout 会报 BrokenPipe。
        # 把 fd 1 指向 /dev/null，避免解释器收尾时再抛一次 "Exception ignored"。
        try:
            devnull = os.open(os.devnull, os.O_WRONLY)
            os.dup2(devnull, 1)
        except Exception:
            pass
        break
