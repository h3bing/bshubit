#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
net_pipe send/recv 对拍用的最小 RESP 服务（T-NET-11 探测的「对面」）。

**刻意只实现 PING/SET/GET/ECHO/LLEN 五条**：对拍要验的是管道能收发，
不需要一个完整 redis。它起在给定端口，收到 RESP 数组命令回对应回复。

用法: python3 tests/tools/redis_pipe_probe_server.py <port>
"""
import socket, sys, threading
P=int(sys.argv[1])
def readline(f):
    l=f.readline()
    return l.rstrip(b'\r\n')
def readcmd(f):
    line=readline(f)
    if not line or not line.startswith(b'*'): return None
    n=int(line[1:])
    args=[]
    for _ in range(n):
        hdr=readline(f)          # $<len>
        if hdr.startswith(b'$'): data=f.read(int(hdr[1:])+2)[:-2]
        else: data=hdr
        args.append(data)
    return args
def handle(c):
    try:
        c.settimeout(10); f=c.makefile('rb')
        while True:
            args=readcmd(f)
            if args is None: break
            name=args[0].upper() if args else b''
            if name==b'PING': c.sendall(b'+PONG\r\n')
            elif name==b'SET': c.sendall(b'+OK\r\n')
            elif name==b'GET': c.sendall(b'$5\r\nhello\r\n')
            elif name==b'ECHO': c.sendall(b'$'+str(len(args[1])).encode()+b'\r\n'+args[1]+b'\r\n')
            elif name==b'LLEN': c.sendall(b':2\r\n')
            else: c.sendall(b'-ERR unknown\r\n')
    except Exception: pass
    finally: c.close()
s=socket.socket(); s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1); s.bind(('127.0.0.1',P)); s.listen(8)
while True:
    c,_=s.accept(); threading.Thread(target=handle,args=(c,),daemon=True).start()
