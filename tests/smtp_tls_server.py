#!/usr/bin/env python3
# ================================================================
# @title: smtp_tls_server — 门禁夹具：一条隐式 TLS 端口 + 一条明文/STARTTLS 端口
# @layer: tests
# @category: fixture
# @description: 给 tests/cases/smtp_tls.bs 当「对面」：两个监听口共用同一张测试证书。
#   - implicit 口：accept 即 wrap_socket（隐式 TLS，模拟 465/SMTPS）
#   - plain 口：先明文 220 问候；收到 STARTTLS 回 220 后就地把**同一个连接**包成 TLS
#   只谈 TLS1.2 + AES256-GCM-SHA384，与 tls_ossl / pki_jr_server 同一形状，
#   避免套件协商随 openssl 默认漂移带来的假红。
# @related: tests/cases/smtp_tls.bs, tests/pki_jr_server.py
# ================================================================
import socket
import ssl
import sys
import threading

IMPLICIT_PORT = int(sys.argv[1])
PLAIN_PORT = int(sys.argv[2])
CERT = sys.argv[3]
KEY = sys.argv[4]


def make_ctx():
    c = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    c.load_cert_chain(CERT, KEY)
    c.minimum_version = ssl.TLSVersion.TLSv1_2
    c.maximum_version = ssl.TLSVersion.TLSv1_2
    c.set_ciphers("AES256-GCM-SHA384")
    return c


def read_line(conn):
    buf = bytearray()
    while True:
        try:
            ch = conn.recv(1)
        except Exception:
            return None
        if not ch:
            return None
        if ch == b"\n":
            return bytes(buf)
        if ch != b"\r":
            buf += ch


def handle(conn, implicit):
    try:
        conn.settimeout(10)
        if implicit:
            conn = make_ctx().wrap_socket(conn, server_side=True)
        conn.sendall(b"220 test ESMTP ready\r\n")
        while True:
            line = read_line(conn)
            if line is None:
                break
            cmd = line.decode("latin1").strip().upper()
            if cmd.startswith("EHLO"):
                conn.sendall(b"250-test\r\n250 AUTH LOGIN PLAIN\r\n")
            elif cmd == "HELO":
                conn.sendall(b"250 test\r\n")
            elif cmd == "STARTTLS":
                conn.sendall(b"220 Ready to start TLS\r\n")
                conn = make_ctx().wrap_socket(conn, server_side=True)
            elif cmd == "QUIT":
                conn.sendall(b"221 Bye\r\n")
                break
            else:
                conn.sendall(b"250 OK\r\n")
    except Exception:
        pass
    try:
        conn.close()
    except Exception:
        pass


def serve(port, implicit):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("127.0.0.1", port))
    s.listen(8)
    while True:
        try:
            conn, _ = s.accept()
        except Exception:
            return
        handle(conn, implicit)


def main():
    t1 = threading.Thread(target=serve, args=(IMPLICIT_PORT, True), daemon=True)
    t2 = threading.Thread(target=serve, args=(PLAIN_PORT, False), daemon=True)
    t1.start()
    t2.start()
    t1.join()
    t2.join()


if __name__ == "__main__":
    main()