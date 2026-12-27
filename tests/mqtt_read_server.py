#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mqtt_read_server.py — MQTT 读侧门禁用例的「对面」（T-NET-12）。

**与 `mqtt_tls_server.py` 的分工**：那个夹具是**写侧**的对面 —— 它只关心
「客户端有没有把报文正确编码并送出去」，所以收完就记标记文件、**大多不回包**。
本夹具是**读侧**的对面 —— 它必须**真的回包**，否则客户端的读侧无从验起。

**刻意只实现五条**：CONNECT / SUBSCRIBE / PINGREQ / PUBLISH(QoS1) / DISCONNECT。
读侧要验的是「固定头 + 变长 remaining length + 按类型解包」，不需要一个完整 broker。

回复形状（全部按 **MQTT 3.1.1 wire 形状**，与本仓编码器一致）：
  CONNECT      → CONNACK  20 02 00 00            （rc=0 成功）
  SUBSCRIBE    → SUBACK   90 03 <pid_hi> <pid_lo> 00
                 然后**主动推一条 PUBLISH**（订阅成功后 broker 推消息是常态）：
                 30 <rlen> <tlen_hi> <tlen_lo> <topic> <payload>
  PINGREQ      → PINGRESP d0 00
  PUBLISH qos1 → PUBACK   40 02 <pid_hi> <pid_lo>
  DISCONNECT   → 直接关连接（规范里服务端不回包）

用法: python3 tests/mqtt_read_server.py <port>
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
import sys
import threading

PORT = int(sys.argv[1])
MARKER_DIR = sys.argv[2] if len(sys.argv) > 2 else str(_TEMP / "bshu_mqtt_read")

# 主动推的 PUBLISH 内容（固定，便于门禁断言）
PUB_TOPIC = b"bs/topic"
PUB_PAYLOAD = b"hello-mqtt-read"


def marker(name, text="1"):
    # topic 可能含 `/`（`bs/q`）—— 不清洗就会变成路径分隔符，open 直接失败
    safe = "".join(ch if ch.isalnum() else "_" for ch in name)
    # **先写临时文件再 os.replace 原子改名**。
    # 直接 `open(path,"w")` 再 write：文件在 write 之前就以**空文件**出现，
    # 门禁 `hub_file_exists` 立刻看到、随即读到 0 字节 ⇒ 判线假红。
    # 这条门禁先前是靠「把轮询从 6s 放宽到 12s」压住的 —— **那是掩盖不是修复**：
    # ssh 那边同样症状（无间隔连跑 8 次有 3 次红、每次恰好一条）定位到的就是这一条。
    # 任何「轮询文件存在 → 再读内容」的跨进程门禁都会中招。
    try:
        os.makedirs(MARKER_DIR, exist_ok=True)
        final = os.path.join(MARKER_DIR, safe)
        tmp = final + ".tmp"
        with open(tmp, "w", newline='') as f:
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
        if not (bb & 0x80):
            break
    return val


def handle(conn):
    try:
        conn.settimeout(10)
        while True:
            h = read_exact(conn, 1)
            if not h:
                break
            ptype = h[0] & 0xF0
            flags = h[0] & 0x0F
            rl = read_varint(conn)
            if rl is None:
                break
            body = read_exact(conn, rl) if rl > 0 else b""
            if body is None:
                break

            if ptype == 0x10:                       # CONNECT
                conn.sendall(b"\x20\x02\x00\x00")  # CONNACK rc=0
            elif ptype == 0x80:                     # SUBSCRIBE
                # packet id 用**固定 2** 而不是回显客户端的 1：
                # 若回显 1，则 pid 与 granted(1) 相等，`suback-granted-offset`
                # 那条注入（改读 body[1]）就会读到相同的值而**证明不了**。
                # 固定成 2 之后 body = [0x00, 0x02, granted]，两个偏移读出不同值。
                # granted qos 给 **1** 而不是 0：若给 0，判线 `mr.suback.granted`
                # 会在包为 null 时**假绿**（`mr_i32(null,44)` 回 0 恰好等于 want=0）。
                conn.sendall(b"\x90\x03\x00\x02\x01")
                # 订阅成功后推一条 PUBLISH（QoS 0，无 packet id）
                # body = topic_len(2) + topic + payload
                body = len(PUB_TOPIC).to_bytes(2, "big") + PUB_TOPIC + PUB_PAYLOAD
                conn.sendall(b"\x30" + bytes([len(body)]) + body)
            elif ptype == 0xC0:                     # PINGREQ
                conn.sendall(b"\xd0\x00")          # PINGRESP
            elif ptype == 0x30:                     # PUBLISH
                if (flags >> 1) & 0x03 == 1:       # QoS 1 → 回 PUBACK
                    tl = int.from_bytes(body[0:2], "big")
                    topic = body[2:2 + tl].decode("latin1")
                    pid = body[2 + tl:4 + tl]      # packet id 在 topic 之后
                    conn.sendall(b"\x40\x02" + pid)
                    # 记下**收到的** packet id：写侧若只分配不写这一格，
                    # 这里记下的就是堆垃圾 —— 门禁据此断言写侧真写了。
                    marker("PID_" + topic, str(int.from_bytes(pid, "big")))
            elif ptype == 0xE0:                     # DISCONNECT
                break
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
    s.listen(8)
    while True:
        try:
            conn, _ = s.accept()
        except Exception:
            return
        threading.Thread(target=handle, args=(conn,), daemon=True).start()


if __name__ == "__main__":
    main()