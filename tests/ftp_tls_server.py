#!/usr/bin/env python3
# ================================================================
# @title: ftp_tls_server.py — FTPS 门禁的「对面」
# @layer: tests
# @category: test
# @description: 收 T-NET-03 的 ftp 一格。四个口：TLS 控制口（990 形状）+ TLS
#   数据口、明文控制口（21 形状）+ 明文数据口。控制处理线程 + 数据监听线程；
#   数据连接在 PASV 告知端口后由客户端发起，服务端 accept 后排进队列，控制
#   线程取走并按命令回填/读取/关闭，再回 226。若客户端较 TLS 分支降级、把
#   明文字节灌进 TLS 口，wrap_socket 必失败——标记不会出现。
# @related: tests/cases/ftp_tls.bs, L4-domain/network/hub_ftp.bs
# ================================================================
import queue
import socket
import ssl
import sys
import threading

TC = int(sys.argv[1]); TD = int(sys.argv[2])
PC = int(sys.argv[3]); PD = int(sys.argv[4])
CERT = sys.argv[5]; KEY = sys.argv[6]

VALID = {220, 331, 230, 257, 250, 200, 227, 150, 226, 221, 550}


def make_ctx():
    c = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    c.load_cert_chain(CERT, KEY)
    c.minimum_version = ssl.TLSVersion.TLSv1_2
    c.maximum_version = ssl.TLSVersion.TLSv1_2
    c.set_ciphers("AES256-GCM-SHA384")
    return c


def data_listener(port, is_tls, q):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("127.0.0.1", port)); s.listen(8)
    while True:
        try:
            conn, _ = s.accept()
        except Exception:
            return
        try:
            conn.settimeout(10)
            if is_tls:
                conn = make_ctx().wrap_socket(conn, server_side=True)
            q.put(conn)
        except Exception:
            try: conn.close()
            except Exception: pass


def read_line(conn):
    buf = b""
    while b"\n" not in buf:
        ch = conn.recv(1)
        if not ch:
            return None
        buf += ch
    return buf.split(b"\r\n", 1)[0]


def handle_control(conn, is_tls, data_q, data_port, is_impl):
    try:
        conn.settimeout(10)
        if is_tls:
            conn = make_ctx().wrap_socket(conn, server_side=True)
        conn.sendall(b"220 welcome\r\n")
        while True:
            line = read_line(conn)
            if line is None:
                return
            cmd = line.split(b" ", 1)[0].upper().decode("ascii", "ignore")
            if cmd == "USER":
                conn.sendall(b"331 Password required\r\n")
            elif cmd == "PASS":
                conn.sendall(b"230 Logged in\r\n")
            elif cmd == "PWD":
                conn.sendall(b'257 "/" is cwd\r\n')
            elif cmd == "CWD":
                conn.sendall(b"250 CWD ok\r\n")
            elif cmd == "TYPE":
                conn.sendall(b"200 TYPE ok\r\n")
            elif cmd == "PASV":
                p1 = data_port // 256; p2 = data_port % 256
                conn.sendall(("227 Entering Passive Mode (127,0,0,1,%d,%d)\r\n" % (p1, p2)).encode())
            elif cmd == "LIST":
                conn.sendall(b"150 Opening data\r\n")
                dc = data_q.get(timeout=10)
                dc.sendall(b"file1.txt\r\nfile2.txt\r\n")
                dc.close()
                conn.sendall(b"226 LIST done\r\n")
            elif cmd == "RETR":
                conn.sendall(b"150 Opening data\r\n")
                dc = data_q.get(timeout=10)
                dc.sendall(b"HELLO-FTPS\r\n")
                dc.close()
                conn.sendall(b"226 RETR done\r\n")
            elif cmd == "STOR":
                conn.sendall(b"150 Ready to receive\r\n")
                dc = data_q.get(timeout=10)
                try:
                    while True:
                        ch = dc.recv(4096)
                        if not ch:
                            break
                except Exception:
                    pass
                dc.close()
                conn.sendall(b"226 STOR done\r\n")
            elif cmd == "DELE":
                conn.sendall(b"250 DELE ok\r\n")
            elif cmd == "QUIT":
                conn.sendall(b"221 Bye\r\n")
                return
            else:
                conn.sendall(b"500 unknown\r\n")
    except Exception:
        pass
    try:
        conn.close()
    except Exception:
        pass


def control_listener(port, data_port, is_tls, q):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("127.0.0.1", port)); s.listen(8)
    while True:
        try:
            conn, _ = s.accept()
        except Exception:
            return
        threading.Thread(target=handle_control, args=(conn, is_tls, q, data_port, True), daemon=True).start()


def main():
    td_q = queue.Queue(); pd_q = queue.Queue()
    threading.Thread(target=data_listener, args=(TD, True, td_q), daemon=True).start()
    threading.Thread(target=data_listener, args=(PD, False, pd_q), daemon=True).start()
    threading.Thread(target=control_listener, args=(TC, TD, True, td_q), daemon=True).start()
    threading.Thread(target=control_listener, args=(PC, PD, False, pd_q), daemon=True).start()
    while True:
        import time
        time.sleep(1)


if __name__ == "__main__":
    main()