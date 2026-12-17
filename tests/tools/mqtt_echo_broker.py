#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""最小 MQTT 3.1.1 回显 broker（无外部依赖）—— tests/cases/net_mqtt_pipe.bs 的对面。

只服务一个客户端：
  CONNECT   → CONNACK 0（接受）
  PUBLISH   → 原样回一条 QoS 0 PUBLISH（同 topic、同 payload）
  SUBSCRIBE → SUBACK（granted 1）
  PINGREQ   → PINGRESP
  DISCONNECT→ 退出
其余类型只读掉 body。固定头 + 变长 remaining length 按规范解析。

用法: python3 tests/tools/mqtt_echo_broker.py <port>
"""
import socket
import sys


def recv_exact(c, n):
    b = b""
    while len(b) < n:
        x = c.recv(n - len(b))
        if not x:
            return None
        b += x
    return b


def read_rlen(c):
    n = 0
    shift = 0
    while True:
        b = recv_exact(c, 1)
        if b is None:
            return None
        v = b[0]
        n |= (v & 127) << shift
        if not (v & 128):
            return n
        shift += 4


def enc_rlen(n):
    out = b""
    while True:
        d = n % 128
        n //= 128
        if n:
            out += bytes([d | 128])
        else:
            out += bytes([d])
            return out


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 1883
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("127.0.0.1", port))
    s.listen(1)
    c, _ = s.accept()
    while True:
        h = recv_exact(c, 1)
        if h is None:
            break
        ptype = h[0] & 0xF0
        rlen = read_rlen(c)
        if rlen is None:
            break
        body = recv_exact(c, rlen) if rlen else b""
        if body is None:
            break
        if ptype == 0x10:                 # CONNECT
            c.sendall(b"\x20\x02\x00\x00")
        elif ptype == 0x30:               # PUBLISH：原样回显成 QoS 0
            c.sendall(b"\x30" + enc_rlen(len(body)) + body)
        elif ptype == 0x80:               # SUBSCRIBE
            pid = body[0:2]
            c.sendall(b"\x90\x03" + pid + b"\x01")
        elif ptype == 0xC0:               # PINGREQ
            c.sendall(b"\xd0\x00")
        elif ptype == 0xE0:               # DISCONNECT
            break
    c.close()
    s.close()


if __name__ == "__main__":
    main()
