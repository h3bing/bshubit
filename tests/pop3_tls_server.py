#!/usr/bin/env python3
# ================================================================
# @title: pop3_tls_server — 门禁夹具：一条隐式 TLS 端口 + 一条明文端口
# @layer: tests
# @category: fixture
# @description: 给 tests/cases/pop3_tls.bs 当「对面」：两个监听口共用同一张测试证书。
#   - implicit 口：accept 即 wrap_socket（隐式 TLS，模拟 995/POP3S）
#   - plain 口：先明文 +OK 问候（模拟 110）
#   命令面覆盖 USER/PASS/STAT/LIST/RETR/NOOP/DELE/QUIT；RETR 走点终止多行正文，
#   用来验证「TLS 记录边界 vs 行边界」的续用缓冲把点终止块完整吃掉。
#   只谈 TLS1.2 + AES256-GCM-SHA384，与 tls_ossl / pki_jr_server 同一形状。
# @related: tests/cases/pop3_tls.bs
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
        conn.sendall(b"+OK test POP3 ready\r\n")
        while True:
            line = read_line(conn)
            if line is None:
                break
            cmd = line.decode("latin1").strip().upper()
            if cmd.startswith("USER") or cmd.startswith("PASS"):
                conn.sendall(b"+OK\r\n")
            elif cmd == "STAT":
                # 故意拆两条 TLS 记录发：验客户端读行要能跨记录续用缓冲
                conn.sendall(b"+OK 2 ")
                time.sleep(0.1)
                conn.sendall(b"320\r\n")
            elif cmd.startswith("LIST"):
                conn.sendall(b"+OK 2 messages\r\n1 120\r\n2 200\r\n.\r\n")
            elif cmd.startswith("RETR"):
                # 状态行与正文（点终止）分开发，正文再跨记录续读
                conn.sendall(b"+OK 120 octets\r\n")
                time.sleep(0.1)
                conn.sendall(b"Subject: hi\r\n\r\nhello tls\r\n")
                time.sleep(0.1)
                conn.sendall(b".\r\n")
            elif cmd == "NOOP" or cmd.startswith("DELE") or cmd == "RSET":
                conn.sendall(b"+OK\r\n")
            elif cmd == "QUIT":
                conn.sendall(b"+OK Bye\r\n")
                break
            else:
                conn.sendall(b"-ERR unknown\r\n")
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