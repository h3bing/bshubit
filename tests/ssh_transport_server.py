#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ssh_transport_server.py — `hub_ssh_transport` 门禁的「对面」（T-NET-07 / 方案 A）。

**为什么这个夹具要故意按 8 对齐发包**：RFC 4253 §6 要求整包长度是
「cipher block size 或 8，取大者」的整数倍。**加密生效前没有 cipher，块大小按 8 算** ——
这正是 SSH 版本交换与 KEXINIT 阶段的真实形状。若夹具按 16 对齐发，门禁就永远碰不到
「接收侧只能卡 8 这个下界」这条判据（按 16 卡会把合法包拒掉）。
本夹具一律用 8，客户端必须能收。

**它证明什么**：定帧边界是真的 —— 版本行交换、二进制包收/发、KEXINIT 首包。
**它不证明什么**：KEX / 加密 / userauth（那要 X25519，不在本轮范围，见 _unimplemented）。

用法: python3 tests/ssh_transport_server.py <port> <marker_dir>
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
import threading

PORT = int(sys.argv[1])
MARKER_DIR = sys.argv[2] if len(sys.argv) > 2 else str(_TEMP / "bshu_ssh_tr")

SERVER_VERSION = b"SSH-2.0-bshu_fixture\r\n"

SSH_MSG_KEXINIT = 20
SSH_MSG_SERVICE_REQUEST = 5

KEX_ALGOS = b"curve25519-sha256,ext-info-c,kex-strict-s-v00@openssh.com,kex-strict-c-v00@openssh.com"
HOSTKEY_ALGOS = b"ssh-ed25519"
CIPHER = b"aes256-gcm@openssh.com"
MAC = b"hmac-sha2-256"
COMP = b"none"


def marker(name, text="1"):
    """**先写临时文件再 os.replace 原子改名**。

    直接 `open(path,"w")` 再 `f.write(text)` 的话，文件在 write 之前就已经**以空文件出现**；
    门禁那边 `hub_file_exists` 立刻看到它、随即 `hub_file_read_all` 读到 0 字节 → null
    ⇒ `str.mk.rtype` 红。实测门禁无间隔连跑 8 次有 3 次红，**每次恰好这一条**，
    且与端口无关（改成每次现选端口后仍复现）。

    这是一条**通用陷阱**：任何「轮询文件存在 → 再读内容」的跨进程门禁都会中招。
    原子改名让文件**只在内容写完之后才出现**。
    """
    safe = "".join(ch if ch.isalnum() else "_" for ch in name)
    try:
        os.makedirs(MARKER_DIR, exist_ok=True)
        final = os.path.join(MARKER_DIR, safe)
        tmp = final + ".tmp"
        with open(tmp, "w", newline='') as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, final)          # 原子：内容齐了才可见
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
    """按 SSH 二进制包封装（RFC 4253 §6）。block=8 = 未加密阶段的真实对齐。"""
    pad = block - ((4 + 1 + len(payload)) % block)
    if pad < 4:
        pad += block
    plen = 1 + len(payload) + pad
    return struct.pack(">IB", plen, pad) + payload + (b"\x00" * pad)


def unframe(raw):
    """拆一个不含 MAC 的完整包（含那 4 字节前缀），返回 payload。"""
    plen = struct.unpack(">I", raw[:4])[0]
    pad = raw[4]
    return raw[5:4 + plen - pad]


def name_list(s):
    return struct.pack(">I", len(s)) + s


def build_kexinit():
    p = bytes([SSH_MSG_KEXINIT]) + bytes(range(16))          # type + cookie
    for alg in (KEX_ALGOS, HOSTKEY_ALGOS, CIPHER, CIPHER, MAC, MAC, COMP, COMP):
        p += name_list(alg)
    p += name_list(b"") + name_list(b"")                      # langs（空）
    p += b"\x00"                                              # first_kex_packet_follows
    p += b"\x00\x00\x00\x00"                                  # reserved
    return p


def handle(conn):
    try:
        # 超时必须**显著大于门禁侧最坏等待**（门禁有 5 个 wait_file × 6s + 连接重试 6s ≈ 40s）。
        # 原先 15s < 40s，于是注入改坏定帧后，夹具有时活到写标记、有时先死 ——
        # 「标记文件有没有出现」变成与墙钟赛跑，红集在两次运行间飘（mk.rtype 时红时绿）。
        # 抬到 120s 后：夹具在整个门禁期间恒存活，标记存不存在就**只**取决于
        # 交换推进到哪一步 ⇒ 红集确定。
        conn.settimeout(120)
        # 1. 先发本方版本行
        conn.sendall(SERVER_VERSION)
        # 2. 读客户端版本行（客户端先发，但可能在我们发完之后才到）
        cl = b""
        while not cl.endswith(b"\n"):
            ch = conn.recv(1)
            if not ch:
                return
            cl += ch
        marker("CLIENT_VERSION", cl.rstrip(b"\r\n").decode("latin1"))

        # 3. 发 KEXINIT（8 对齐）
        conn.sendall(frame(build_kexinit()))

        # 4. 收客户端第一个包（应是 KEXINIT），记下类型
        hdr = read_exact(conn, 4)
        if not hdr:
            return
        plen = struct.unpack(">I", hdr)[0]
        rest = read_exact(conn, plen)
        if not rest:
            return
        pay = unframe(hdr + rest)
        marker("CLIENT_PKT_TYPE", str(pay[0]) if pay else "empty")
        marker("CLIENT_PKT_LEN", str(len(pay)))

        # 5. 发一条 SERVICE_REQUEST，等客户端回一个包 —— 这一轮钉「双向都能定帧」
        conn.sendall(frame(bytes([SSH_MSG_SERVICE_REQUEST]) + name_list(b"ssh-userauth")))
        hdr = read_exact(conn, 4)
        if not hdr:
            return
        plen = struct.unpack(">I", hdr)[0]
        rest = read_exact(conn, plen)
        if not rest:
            return
        pay2 = unframe(hdr + rest)
        marker("CLIENT_REPLY_TYPE", str(pay2[0]) if pay2 else "empty")
        marker("CLIENT_REPLY_BODY", pay2[1:].decode("latin1") if len(pay2) > 1 else "")
    except Exception:
        marker("EXC", "1")
    finally:
        # 终态标记：保证「文件存在」这一格恒绿，判别交给内容
        marker("CLOSED", "1")
        try:
            conn.close()
        except Exception:
            pass


def main():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("127.0.0.1", PORT))
    s.listen(8)
    while True:
        try:
            conn, _ = s.accept()
        except Exception:
            return
        threading.Thread(target=handle, args=(conn,), daemon=True).start()


if __name__ == "__main__":
    main()