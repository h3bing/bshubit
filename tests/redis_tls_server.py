#!/usr/bin/env python3
# ================================================================
# @title: redis_tls_server.py — redis_tls 门禁用例的「对面」
# @layer: tests
# @category: test
# @description: 收 T-NET-06 的 redis 一格。起两个口：隐式 TLS 口（rediss 形状，
#   连上即握手）与明文口（6379 形状）。每个口都会把**真实收到的命令**记成标记
#   文件（TLS_<CMD> / PLAIN_<CMD>），供 bshost 侧用 hub_file_exists 断言 —— 若
#   客户端把明文字节灌进 TLS 口（降级），wrap_socket 会直接失败，标记不会出现。
#   命令面按 RESP 回放：PING/SET/GET/DEL/ECHO/MGET/FAIL，覆盖 simple / error /
#   integer / bulk / nil / array 六种回复。
# @related: tests/cases/redis_tls.bs, L4-domain/network/hub_redis.bs
# ================================================================
import os
import socket
import ssl
import sys
import threading

TLS_PORT = int(sys.argv[1])
PLAIN_PORT = int(sys.argv[2])
CERT = sys.argv[3]
KEY = sys.argv[4]
MARKER_DIR = sys.argv[5]

# 连接级读超时：把「对端灌了不是 RESP 的字节」压成 ~2s 的关闭，
# 否则客户端 TLS 握手对上明文口会一路撞到 30s 超时（§115 那条记账教训的形状）
CONN_TIMEOUT = 2.0

STORE = {}
STORE_LOCK = threading.Lock()


def marker(d, name):
    safe = "".join(ch if ch.isalnum() else "_" for ch in name)
    # **先写临时文件再 os.replace 原子改名**：直接 open(path,"w") 再 write，
    # 文件在 write 之前就以**空文件**出现；门禁「轮询存在 → 再读内容」会读到 0 字节
    # ⇒ 判线假红。ssh_transport 那边同样症状（无间隔连跑 8 次红 3 次、每次恰好一条）
    # 定位到的就是这一条。这是**跨进程标记门禁的通用陷阱**，不是单个夹具的问题。
    try:
        final = os.path.join(d, safe)
        tmp = final + ".tmp"
        with open(tmp, "w", newline='') as f:
            f.write("1")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, final)
    except Exception:
        pass


def make_ctx():
    c = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    c.load_cert_chain(CERT, KEY)
    c.minimum_version = ssl.TLSVersion.TLSv1_2
    c.maximum_version = ssl.TLSVersion.TLSv1_2
    c.set_ciphers("AES256-GCM-SHA384")
    return c


def read_line(f):
    buf = b""
    while True:
        ch = f.read(1)
        if not ch:
            return None
        if ch == b"\n":
            break
        buf += ch
    if buf.endswith(b"\r"):
        buf = buf[:-1]
    return buf


def read_exact(f, n):
    buf = b""
    while len(buf) < n:
        ch = f.read(n - len(buf))
        if not ch:
            return None
        buf += ch
    return buf


def read_command(f):
    line = read_line(f)
    if line is None or not line.startswith(b"*"):
        return None
    try:
        n = int(line[1:])
    except ValueError:
        return None
    args = []
    for _ in range(n):
        hdr = read_line(f)
        if hdr is None or not hdr.startswith(b"$"):
            return None
        try:
            ln = int(hdr[1:])
        except ValueError:
            return None
        body = read_exact(f, ln)
        if body is None:
            return None
        if read_exact(f, 2) != b"\r\n":
            return None
        args.append(body)
    return args


def bulk(v):
    if v is None:
        return b"$-1\r\n"
    return b"$" + str(len(v)).encode() + b"\r\n" + v + b"\r\n"


def handle(f, conn, tag):
    while True:
        try:
            args = read_command(f)
        except Exception:
            return
        if not args:
            return
        cmd = args[0].decode("utf-8", "replace").upper()
        marker(MARKER_DIR, "%s_%s" % (tag, cmd))
        try:
            if cmd == "PING":
                conn.sendall(b"+PONG\r\n")
            elif cmd == "SET" and len(args) >= 3:
                with STORE_LOCK:
                    STORE[args[1]] = args[2]
                conn.sendall(b"+OK\r\n")
            elif cmd == "GET" and len(args) >= 2:
                with STORE_LOCK:
                    v = STORE.get(args[1])
                conn.sendall(bulk(v))
            elif cmd == "MGET" and len(args) >= 2:
                with STORE_LOCK:
                    vals = [STORE.get(k) for k in args[1:]]
                out = b"*" + str(len(vals)).encode() + b"\r\n"
                for v in vals:
                    out += bulk(v)
                conn.sendall(out)
            elif cmd == "DEL" and len(args) >= 2:
                cnt = 0
                with STORE_LOCK:
                    if args[1] in STORE:
                        del STORE[args[1]]
                        cnt = 1
                conn.sendall(b":" + str(cnt).encode() + b"\r\n")
            elif cmd == "ECHO" and len(args) >= 2:
                conn.sendall(bulk(args[1]))
            elif cmd == "FAIL":
                conn.sendall(b"-ERR boom\r\n")
            else:
                conn.sendall(b"-ERR unknown command\r\n")
        except Exception:
            return


def plain_run(conn):
    try:
        conn.settimeout(CONN_TIMEOUT)
        f = conn.makefile("rb")
        handle(f, conn, "PLAIN")
    except Exception:
        pass
    finally:
        try:
            conn.close()
        except Exception:
            pass


def tls_run(conn, ctx):
    try:
        tls = ctx.wrap_socket(conn, server_side=True)
        tls.settimeout(CONN_TIMEOUT)
        f = tls.makefile("rb")
        handle(f, tls, "TLS")
    except Exception:
        pass
    finally:
        try:
            conn.close()
        except Exception:
            pass


def serve(plain, tls, ctx):
    if tls is not None:
        threading.Thread(target=_accept_loop, args=(tls, True, ctx), daemon=True).start()
    _accept_loop(plain, False, ctx)


def _accept_loop(s, is_tls, ctx):
    while True:
        try:
            conn, _ = s.accept()
        except OSError:
            return
        if is_tls:
            threading.Thread(target=tls_run, args=(conn, ctx), daemon=True).start()
        else:
            threading.Thread(target=plain_run, args=(conn,), daemon=True).start()


def listen(port):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("127.0.0.1", port))
    s.listen(16)
    return s


def main():
    ctx = make_ctx()
    ptls = listen(TLS_PORT)
    ppl = listen(PLAIN_PORT)
    serve(ppl, ptls, ctx)


if __name__ == "__main__":
    main()
