#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ssh_pipe_server.py — `net_pipe_sendrecv` 门禁 ssh 段的「对面」（T-NET-11）。

**它证明什么**：管道层 ssh 行的 send/recv 真把 SSH 二进制包送出/收进 ——
客户端 `net_conn_send` 发的字节经 `hub_ssh_tr_send` 封包到达这里，
本夹具解包后**原样回显**（同一 SSH 包格式回发），客户端
`net_conn_recv` 必须能解包还原出原文。命令拼错/封包坏 → 回显错 → 内容判线红。

**协议形状**：版本行交换（客户端先发本方版本行，夹具发 fixture 版本行）后，
进入「echo 循环」：每收一个二进制包（RFC 4253 §6，8 对齐未加密形），
剥出 payload 原样封包回发。不模拟 KEX —— KEX/加密层由 ssh_kex/ssh_cipher
门禁覆盖，本夹具专钉**管道层 send/recv 接线自身**。

用法: python3 tests/ssh_pipe_server.py <port> <marker_dir>
"""
# —— 路径唯一真相：config/paths.conf（tests/paths.sh 的 py 侧镜像，2026-12-27 裁定）——
def _bsh_temp():
    from pathlib import Path
    p = Path(__file__).resolve().parent
    while not (p / "config" / "paths.conf").is_file():
        if p.parent == p:
            raise FileNotFoundError("bshubit root: config/paths.conf not found")
        p = p.parent
    d = ".temp"
    for ln in (p / "config" / "paths.conf").read_text(encoding="utf-8").splitlines():
        ln = ln.strip()
        if ln and not ln.startswith("#") and "=" in ln:
            k, _, v = ln.partition("=")
            if k.strip() == "TEMP_DIR":
                d = v.strip()
    t = p / d
    t.mkdir(parents=True, exist_ok=True)
    return t
_TEMP = _bsh_temp()
import os
import socket
import struct
import sys

PORT = int(sys.argv[1])
MARKER_DIR = sys.argv[2] if len(sys.argv) > 2 else str(_TEMP / "bshu_ssh_pipe")

SERVER_VERSION = b"SSH-2.0-bshu_pipe_fixture\r\n"


def marker(name, text="1"):
    # 与 ssh_transport_server.py 同口径：先写临时文件再 os.replace 原子改名，
    # 避免「文件已现内容为空」的跨进程竞态（见那边的完整注释）。
    safe = "".join(ch if ch.isalnum() else "_" for ch in name)
    try:
        os.makedirs(MARKER_DIR, exist_ok=True)
        final = os.path.join(MARKER_DIR, safe)
        tmp = final + ".tmp"
        with open(tmp, "w") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, final)
    except Exception:
        pass


def read_exact(conn, n):
    buf = b""
    while len(buf) < n:
        ch = conn.recv(n - len(buf))
        if not ch:
            return None
        buf += ch
    return buf


def frame(payload, block=8):
    # SSH 二进制包封装（RFC 4253 §6，未加密阶段块大小 8）
    pad = block - ((4 + 1 + len(payload)) % block)
    if pad < 4:
        pad += block
    plen = 1 + len(payload) + pad
    return struct.pack(">IB", plen, pad) + payload + (b"\x00" * pad)


def unframe(raw):
    # raw 含 4 字节长度前缀；返回 payload
    plen = struct.unpack(">I", raw[:4])[0]
    pad = raw[4]
    return raw[5:4 + plen - pad]


def handle(conn):
    try:
        conn.settimeout(30)
        # 1. 版本行交换（与 hub_ssh_tr_negotiate_version 对齐：客户端先发，
        #    夹具先发自己的再读对方的也合法 —— negotiate_version 先读后发，
        #    TCP 全双工，顺序无关紧要；按「先发后读」走与 transport 门禁同形）
        conn.sendall(SERVER_VERSION)
        cl = b""
        while not cl.endswith(b"\n"):
            ch = conn.recv(1)
            if not ch:
                return
            cl += ch
        marker("CLIENT_VERSION", cl.rstrip(b"\r\n").decode("latin1"))
        # 2. echo 循环：收包 → 回显 payload
        for _ in range(8):
            hdr = read_exact(conn, 4)
            if hdr is None:
                return
            plen = struct.unpack(">I", hdr)[0]
            if plen < 5 or plen > 35000:
                return
            rest = read_exact(conn, plen)
            if rest is None:
                return
            payload = unframe(hdr + rest)
            marker("ECHO_SEEN", payload.decode("latin1"))
            conn.sendall(frame(payload))
    except Exception:
        pass
    finally:
        try:
            conn.close()
        except Exception:
            pass


def main():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("127.0.0.1", PORT))
    s.listen(4)
    marker("READY")
    for _ in range(4):
        conn, _ = s.accept()
        handle(conn)
    s.close()


if __name__ == "__main__":
    main()
