#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""最小 ACP 对端（mock）—— tests/cases/acp_peer.bs 的对面。

线格式与 `L6-app/agent/acp_wire.bs` 一致：一行一个 JSON
`{"t":<type>,"c":<corr>,"a":"<agent>","b":"<body>"}`

行为（够测一轮生命周期）：
  CONNECT(1)    → CONNECT_ACK(2)，body 里带 peer 名
  REQUEST(3)    → 先发 EVENT(5, progress)，再发 RESPONSE(4)，body 原样回显
  CANCEL(6)     → EVENT(5, log)，body 为 "cancelled:<corr>"
  DISCONNECT(7) → 回 EVENT(5, log) "bye" 后退出
"""
import json
import sys

AGENT = "mock-peer"


def send(t, corr, body, agent=AGENT):
    sys.stdout.write(json.dumps({"t": t, "c": corr, "a": agent, "b": body},
                                ensure_ascii=False, separators=(",", ":")) + "\n")
    sys.stdout.flush()


for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    try:
        m = json.loads(line)
    except Exception:
        continue
    t = m.get("t")
    c = m.get("c") or 0
    b = m.get("b") or ""
    if t == 1:      # CONNECT
        send(2, c, "ack:" + AGENT)
    elif t == 3:    # REQUEST
        send(5, c, "progress:" + b)
        send(4, c, "echo:" + b)
    elif t == 6:    # CANCEL
        send(5, c, "cancelled:%d" % c)
    elif t == 7:    # DISCONNECT
        send(5, c, "bye")
        break
