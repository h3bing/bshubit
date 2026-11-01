#!/usr/bin/env python3
# ================================================================
# @title: mqtt_tls_server.py — MQTTS 门禁用例的「对面」
# @layer: tests
# @category: test
# @description: 收 T-NET-03 的 mqtt 一格。起两个口：隐式 TLS 口（8883 形状，连上
#   即握手）与明文口（1883 形状）。把从通道里**真实解出来的** MQTT 报文记录成
#   标记文件（CONNECT_<cid> / PUB_<topic> / SUB_<topic> / UNSUB_<topic> / DISC），
#   供 bshost 侧用 hub_file_exists 断言。若客户端把明文字节灌进 TLS 口（降级），
#   wrap_socket 会直接失败——标记文件不会出现。
# @related: tests/cases/mqtt_tls.bs, L4-domain/network/hub_mqtt.bs
# ================================================================
import os
import socket
import ssl
import sys
import threading

IMPLICIT_PORT = int(__import__("sys").argv[1])
PLAIN_PORT = int(__import__("sys").argv[2])
CERT = __import__("sys").argv[3]
KEY = __import__("sys").argv[4]
MARKER_DIR = __import__("sys").argv[5]

VALID = {0x10, 0x20, 0x30, 0x40, 0x80, 0x90, 0xA0, 0xC0, 0xE0}


def make_ctx():
    c = __import__("ssl").SSLContext(__import__("ssl").PROTOCOL_TLS_SERVER)
    c.load_cert_chain(CERT, KEY)
    c.minimum_version = __import__("ssl").TLSVersion.TLSv1_2
    c.maximum_version = __import__("ssl").TLSVersion.TLSv1_2
    c.set_ciphers("AES256-GCM-SHA384")
    return c


def marker(d, name):
    safe = "".join(ch if ch.isalnum() else "_" for ch in name)
    # **先写临时文件再 os.replace 原子改名**：直接 open(path,"w") 再 write，
    # 文件在 write 之前就以**空文件**出现；门禁「轮询存在 → 再读内容」会读到 0 字节
    # ⇒ 判线假红。ssh_transport 那边同样症状（无间隔连跑 8 次红 3 次、每次恰好一条）
    # 定位到的就是这一条。这是**跨进程标记门禁的通用陷阱**，不是单个夹具的问题。
    try:
        final = "%s/%s" % (d, safe)
        tmp = final + ".tmp"
        with open(tmp, "w", newline='') as f:
            f.write("1")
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


def read_varint(conn):
    mult = 1
    val = 0
    while True:
        b = conn.recv(1)
        if not b:
            return None
        bb = b[0]
        val += (bb & 127) * mult
        mult *= 128
        if not (bb & 128):
            break
    return val


def handle(conn, d, implicit):
    try:
        conn.settimeout(8)
        if implicit:
            conn = make_ctx().wrap_socket(conn, server_side=True)
        while True:
            h = read_exact(conn, 1)
            if not h:
                break
            ptype = h[0] & 0xF0
            if ptype not in (0x10, 0x30, 0x80, 0xA0, 0xE0):
                break
            rl = read_varint(conn)
            if rl is None:
                break
            body = read_exact(conn, rl) if rl > 0 else b""
            if body is None:
                break
            if ptype == 0x10:
                if body[0:2] != b"\x00\x04" or body[2:6] != b"MQTT":
                    break  # 结构不对（例如长度被 strlen 截断后错位）——不讲情面
                ln = int.from_bytes(body[11:13], "big")
                cid = body[13:13 + ln].decode("latin1")
                marker(d, "CONNECT_" + cid)
                conn.sendall(b"\x20\x02\x00\x00")  # CONNACK success
            elif ptype == 0x30:
                tl = int.from_bytes(body[0:2], "big")
                marker(d, "PUB_" + body[2:2 + tl].decode("latin1"))
            elif ptype == 0x80:
                tl = int.from_bytes(body[2:4], "big")
                marker(d, "SUB_" + body[4:4 + tl].decode("latin1"))
            elif ptype == 0xA0:
                tl = int.from_bytes(body[2:4], "big")
                marker(d, "UNSUB_" + body[4:4 + tl].decode("latin1"))
            elif ptype == 0xE0:
                marker(d, "DISC")
                break
    except Exception:
        pass
    try:
        conn.close()
    except Exception:
        pass


def serve(port, d, implicit):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("127.0.0.1", port))
    s.listen(8)
    while True:
        try:
            conn, _ = s.accept()
        except Exception:
            return
        handle(conn, d, implicit)


def main():
    d = sys.argv[5]
    t1 = __import__("threading").Thread(target=serve, args=(int(sys.argv[1]), d, True), daemon=True)
    t2 = __import__("threading").Thread(target=serve, args=(int(sys.argv[2]), d, False), daemon=True)
    t1.start()
    t2.start()
    t1.join()
    t2.join()


if __name__ == "__main__":
    main()