#!/usr/bin/env python3
# ================================================================
# @title: net_pipe_implicit_tls_server.py — 隐式 TLS 协议门禁的「对面」
# @layer: tests
# @category: test
# @description: 收 net_pipe 的 use_tls 一格：为 smtp/pop3/imap/ftp/mqtt 各开
#   两个口——一个只谈 TLS1.2 + AES256-GCM-SHA384 的隐式 TLS 口，一个明文口。
#   隐式 TLS 口连上即握手，随后按协议发问候（smtp 220 / pop3 +OK / imap * OK /
#   ftp 220；mqtt 不发问候，CONNECT 由上层另发）。明文口不发 TLS，直接发同一
#   问候。于是「use_tls=1 走 TLS 口、use_tls=0 走明文口」可被判据区分；把明文
#   字节灌进 TLS 口 wrap_socket 必失败。mqtt 明文口不发问候也无妨（其 connect
#   不读问候），但 TLS 口仍必须完成真握手才算连上。
# @related: tests/cases/net_pipe_implicit_tls.bs, L5-pipe/net_pipe.bs
# ================================================================
import socket
import ssl
import sys
import threading
import time

MODE = sys.argv[1]
TLS_PORT = int(sys.argv[2])
PLAIN_PORT = int(sys.argv[3])
CERT = sys.argv[4]
KEY = sys.argv[5]


def make_ctx():
    c = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    c.load_cert_chain(CERT, KEY)
    c.minimum_version = ssl.TLSVersion.TLSv1_2
    c.maximum_version = ssl.TLSVersion.TLSv1_2
    c.set_ciphers("AES256-GCM-SHA384")
    return c


def greeting():
    if MODE == "smtp":
        return b"220 smtp ready\r\n"
    if MODE == "pop3":
        return b"+OK pop3 ready\r\n"
    if MODE == "imap":
        return b"* OK imap ready\r\n"
    if MODE == "ftp":
        return b"220 ftp ready\r\n"
    return b""


def handle(conn, use_tls):
    try:
        # 2s：明文灌进 TLS 口时 wrap 快速失败并关闭，不拖累同批次的其它 fixture
        conn.settimeout(2)
        if use_tls:
            conn = make_ctx().wrap_socket(conn, server_side=True)
        g = greeting()
        if g:
            conn.sendall(g)
        # 保持连接直到对端关闭：隐式 TLS 的握手/问候要与「明文口丢弃」区分开。
        # mqtt：net_pipe 的 connect 现在消费 CONNACK（那是 connect 的一部分），
        # 所以这里要像一个真 broker 一样对 CONNECT 回 CONNACK。
        sent_connack = False
        while True:
            d = conn.recv(4096)
            if not d:
                break
            if MODE == "mqtt" and not sent_connack and d[0] == 0x10:
                sent_connack = True
                conn.sendall(b"\x20\x02\x00\x00")
    except Exception:
        pass
    try:
        conn.close()
    except Exception:
        pass


def serve(port, use_tls):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("127.0.0.1", port))
    s.listen(16)
    while True:
        try:
            conn, _ = s.accept()
        except Exception:
            return
        threading.Thread(target=handle, args=(conn, use_tls), daemon=True).start()


threading.Thread(target=serve, args=(TLS_PORT, True), daemon=True).start()
threading.Thread(target=serve, args=(PLAIN_PORT, False), daemon=True).start()
while True:
    time.sleep(1)