#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""最小 WebSocket 回显服务（无外部依赖）—— tests/cases/net_ws_pipe.bs 的对面。

只做三件事：RFC 6455 握手、按帧长度字段（7/16/64 位）读一帧、用同一 opcode 原样回显。
回显帧**不加掩码**（服务端方向），客户端 hub_ws_recv 必须能读它。
读满一帧即退出循环；close 帧回一条空 close 后退出。

用法: python3 tests/tools/ws_echo_server.py <port>
"""
import base64
import hashlib
import socket
import sys

GUID = b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


def recv_exact(c, n):
    b = b""
    while len(b) < n:
        x = c.recv(n - len(b))
        if not x:
            return None
        b += x
    return b


def encode_frame(op, data):
    n = len(data)
    if n < 126:
        head = bytes([0x80 | op, n])
    elif n < 65536:
        head = bytes([0x80 | op, 126]) + n.to_bytes(2, "big")
    else:
        head = bytes([0x80 | op, 127]) + n.to_bytes(8, "big")
    return head + data


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 9001
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("127.0.0.1", port))
    s.listen(1)
    c, _ = s.accept()
    req = b""
    while b"\r\n\r\n" not in req:
        x = c.recv(4096)
        if not x:
            return
        req += x
    key = b""
    for line in req.split(b"\r\n"):
        if line.lower().startswith(b"sec-websocket-key:"):
            key = line.split(b":", 1)[1].strip()
    acc = base64.b64encode(hashlib.sha1(key + GUID).digest())
    c.sendall(b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\n"
              b"Connection: Upgrade\r\nSec-WebSocket-Accept: " + acc + b"\r\n\r\n")
    while True:
        h = recv_exact(c, 2)
        if h is None:
            break
        op = h[0] & 0x0F
        masked = h[1] & 0x80
        ln = h[1] & 0x7F
        if ln == 126:
            ln = int.from_bytes(recv_exact(c, 2), "big")
        elif ln == 127:
            ln = int.from_bytes(recv_exact(c, 8), "big")
        mk = recv_exact(c, 4) if masked else b"\0\0\0\0"
        data = recv_exact(c, ln) if ln else b""
        if data is None:
            break
        if masked:
            data = bytes(b ^ mk[i % 4] for i, b in enumerate(data))
        if op == 8:
            c.sendall(bytes([0x88, 0]))
            break
        c.sendall(encode_frame(op, data))
    c.close()
    s.close()


if __name__ == "__main__":
    main()
