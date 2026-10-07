#!/usr/bin/env python3
# ================================================================
# @title: imap_tls_server — 门禁夹具：一条隐式 TLS 端口 + 一条明文端口
# @layer: tests
# @category: fixture
# @description: 给 tests/cases/imap_tls.bs 当「对面」：两个监听口共用同一张测试证书。
#   - implicit 口：accept 即 wrap_socket（隐式 TLS，模拟 993/IMAPS）
#   - plain 口：明文问候（模拟 143）
#   问候与 LOGIN 回应**故意拆成两条 TLS 记录**发，验客户端读行要跨记录续用缓冲。
#   命令面覆盖 LOGIN/LIST/SELECT/SEARCH/FETCH/NOOP/LOGOUT。
#   只谈 TLS1.2 + AES256-GCM-SHA384，与 tls_ossl / smtp_tls_server 同一形状。
# @related: tests/cases/imap_tls.bs
# ================================================================
import socket
import ssl
import sys
import threading
import time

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
        # 问候拆两条记录
        conn.sendall(b"* OK [CAPABILITY ")
        time.sleep(0.1)
        conn.sendall(b"IMAP4rev1] ready\r\n")
        while True:
            line = read_line(conn)
            if line is None:
                break
            text = line.decode("latin1").strip()
            parts = text.split(" ", 1)
            tag = parts[0] if parts else "*"
            rest = parts[1] if len(parts) > 1 else ""
            cmd = rest.split(" ", 1)[0].upper()
            if cmd == "LOGIN":
                # 标记行拆两条记录
                conn.sendall((tag + " OK LOG").encode())
                time.sleep(0.1)
                conn.sendall(b"IN completed\r\n")
            elif cmd == "SELECT" or cmd == "EXAMINE":
                conn.sendall((tag + " OK [READ-WRITE] " + cmd + " completed\r\n").encode())
            elif cmd == "SEARCH":
                conn.sendall(b"* SEARCH 1 2\r\n")
                conn.sendall((tag + " OK SEARCH completed\r\n").encode())
            elif cmd == "FETCH":
                conn.sendall(b"* 1 FETCH (BODY[TEXT] {5}\r\nhello)\r\n")
                conn.sendall((tag + " OK FETCH completed\r\n").encode())
            elif cmd == "NOOP":
                conn.sendall(b"* 3 EXISTS\r\n")
                conn.sendall((tag + " OK NOOP completed\r\n").encode())
            elif cmd == "LIST":
                conn.sendall(b'* LIST (\\HasNoChildren) "/" "INBOX"\r\n')
                conn.sendall((tag + " OK LIST completed\r\n").encode())
            elif cmd == "LOGOUT":
                conn.sendall(b"* BYE bye\r\n")
                conn.sendall((tag + " OK LOGOUT completed\r\n").encode())
                break
            else:
                conn.sendall((tag + " BAD unknown\r\n").encode())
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