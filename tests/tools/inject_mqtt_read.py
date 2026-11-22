#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
`tests/cases/mqtt_read.bs` 的**反向注入**脚本（T-NET-12 门禁承重证明）。

**做什么**：逐条把 `L4-domain/network/hub_mqtt.bs`（被验对象）改成「看起来仍能跑、
但语义已坏」的形状，然后要求 `mqtt_read` 门禁**精确红在指定判线上**。
只有「注入了且恰好红在预登记的判线集合」才算通过 —— 少红（判据不承重）、
红在别处（改到无关路径）都算失败。

**为什么要有精确红集**：注入后「门禁红了」只能证明「门禁和这段代码有关」，
不能证明「这一格判据在承重」。登记 `expect_red` 精确集合，才钉住「改坏这一格
恰好只让这一格红」。

**覆盖边界探针**：有些注入在当前夹具集上**证明不了**（例如夹具只发 1 字节变长
编码，改「超过 2 字节就拒」不会红）。这类条目 `expect_red=∅`，
钉的是「门禁覆盖边界诚实」—— 它证明本门禁**没有**在测那条路径，
而不是假装测了。

用法:
    python3 tests/tools/inject_mqtt_read.py            # 全跑
    python3 tests/tools/inject_mqtt_read.py suback     # 只跑名字里含 suback 的

@related: tests/cases/mqtt_read.bs, L4-domain/network/hub_mqtt.bs
"""
import os, re, shutil, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TARGET = os.path.join(ROOT, "L4-domain", "network", "hub_mqtt.bs")
BASE = os.path.join(ROOT, "tests", "data", "hub_mqtt_inject_base.bs")
CASE = os.path.join(ROOT, "tests", "cases", "mqtt_read.bs")

INJECTS = [
    dict(
        name="rlen-stop-bit",
        old="        when (b & 128) == 0:\n            break",
        new="        when (b & 128) != 0:\n            break",
        expect_red={"mr.connack", "mr.ping.write", "mr.pingresp", "mr.pub.nonnull",
                    "mr.pub.payload", "mr.pub.plen", "mr.pub.topic", "mr.pub.type",
                    "mr.puback.nonnull", "mr.puback.pid", "mr.puback.rlen",
                    "mr.puback.type", "mr.qos1.pub", "mr.qos1.pub2", "mr.recv_puback",
                    "mr.suback.granted", "mr.suback.nonnull", "mr.suback.pid",
                    "mr.suback.rlen", "mr.suback.type",
                    "mr.wr.pid", "mr.wr.pid.nonnull", "mr.wr.pid.seen"},
        why="变长解码的终止位判据取反 ⇒ rlen 算错 ⇒ **流永久失同步**："
            "从第一个包起每个包都读错字节数，后面所有读判线连锁红。"
            "实测 17 条（含 send 侧的 mr.ping.write / mr.qos1.pub —— "
            "那两条红是因为服务端已因收不到合法报文而关连接）。"
            "**登记必须含下游**：只登记 5 条会把「判据串了味」误判成「不承重」。",
    ),
    dict(
        name="rlen-mult",
        old="        val = val + (b & 127) * mult\n        mult = mult * 128\n        n = n + 1",
        new="        val = val + (b & 127) * mult\n        mult = mult * 127\n        n = n + 1",
        expect_red=set(),
        why="**期望本门禁不红** —— 夹具发的包全是 **1 字节变长编码**，"
            "乘数只在第 2 字节及以后才用得到，`*127` 与 `*128` 结果相同。"
            "这条与 `rlen-4byte-cap` 同族：钉的是「覆盖边界诚实」，"
            "不是假装测了多字节变长。",
    ),
    dict(
        name="rlen-4byte-cap",
        old="        when n >= 4:\n            return -1",
        new="        when n >= 2:\n            return -1",
        expect_red=set(),
        why="把变长编码上限从 4 字节压到 2 字节。**期望本门禁不红** —— "
            "夹具发的包全是 1 字节变长编码，这一档在当前夹具集上证明不了。"
            "这条钉的是「覆盖边界诚实」：不假装测了多字节变长。",
    ),
    dict(
        name="connack-rlen-guard",
        old="fn hub_mqtt_fill_connack(c: Ptr, p: Ptr, rlen: I32) -> Bool:\n    when rlen < 2:",
        new="fn hub_mqtt_fill_connack(c: Ptr, p: Ptr, rlen: I32) -> Bool:\n    when rlen < 3:",
        expect_red={"mr.connack", "mr.pingresp", "mr.pub.payload", "mr.pub.plen",
                    "mr.pub.topic", "mr.pub.type", "mr.puback.pid",
                    "mr.puback.rlen", "mr.puback.type", "mr.suback.granted",
                    "mr.suback.nonnull", "mr.suback.pid", "mr.suback.rlen",
                    "mr.suback.type"},
        why="CONNACK 被拒 ⇒ **流永久失同步** ⇒ 其后所有判线连锁红（实测 13 条）。"
            "注意 `mr.wr.pid.*` **不红**：失同步后服务端同样收不到合法 PUBLISH、"
            "不写标记，与基线的「文件没出现」行为一致 —— 这不是判据串味，"
            "是两条路径的失败模式恰好相同。",
    ),
    dict(
        name="connack-rc-plus1",
        old="    ptr_write_i32(ptr_add(p, 44), ptr_read_u8(ptr_add(body, 1)) as I32)\n    ptr_free(body)\n    return true",
        new="    ptr_write_i32(ptr_add(p, 44), ptr_read_u8(ptr_add(body, 1)) as I32 + 1)\n    ptr_free(body)\n    return true",
        expect_red={"mr.connack"},
        why="CONNACK 返回码 +1 ⇒ 0 变 1 ⇒ 判线红。钉住「rc 是真读出来的，不是恒 0」。",
    ),
    dict(
        name="publish-topic-le-byteswap",
        old="    let topic_len: I32 = (ptr_read_u8(body) as I32 << 8) | ptr_read_u8(ptr_add(body, 1)) as I32",
        new="    let topic_len: I32 = (ptr_read_u8(ptr_add(body, 1)) as I32 << 8) | ptr_read_u8(body) as I32",
        expect_red={"mr.pub.nonnull", "mr.pub.payload", "mr.pub.plen",
                    "mr.pub.topic", "mr.pub.type"},
        why="topic_len 的字节序从大端改成小端 ⇒ 8 变成 0x0800=2048 ⇒ "
            "`pos + topic_len > rlen` ⇒ 整包拒 ⇒ 五条 PUBLISH 判线同红。",
    ),
    dict(
        name="publish-payload-offby1",
        old="    let plen: I32 = rlen - pos\n    when plen > 0:",
        new="    let plen: I32 = rlen - pos - 1\n    when plen > 0:",
        expect_red={"mr.pub.payload", "mr.pub.plen"},
        why="payload 长度少 1 ⇒ 末字节被切 ⇒ 内容与长度判线同红。",
    ),
    dict(
        name="publish-qos-pid-skip",
        old="    when qos > 0:\n        when pos + 2 > rlen:",
        new="    when qos < 0:\n        when pos + 2 > rlen:",
        expect_red=set(),
        why="**期望本门禁不红** —— 这条注入改的是**入站** PUBLISH 的 QoS>0 分支，"
            "而夹具推的那条 PUBLISH 是 **QoS 0**（无 packet id），走不到这个分支。"
            "写侧 packet_id 由 `mr.wr.pid` 那组判线单独钉（夹具记下收到的 pid）。"
            "**覆盖边界诚实**：不假装测了入站 QoS>0 PUBLISH。",
    ),
    dict(
        name="suback-rlen-guard",
        old="fn hub_mqtt_fill_suback(c: Ptr, p: Ptr, rlen: I32) -> Bool:\n    when rlen < 3:",
        new="fn hub_mqtt_fill_suback(c: Ptr, p: Ptr, rlen: I32) -> Bool:\n    when rlen < 4:",
        expect_red={"mr.pingresp", "mr.pub.nonnull", "mr.pub.payload", "mr.pub.plen",
                    "mr.pub.topic", "mr.pub.type", "mr.puback.nonnull",
                    "mr.puback.pid", "mr.puback.rlen", "mr.puback.type",
                    "mr.recv_puback", "mr.suback.granted", "mr.suback.nonnull",
                    "mr.suback.pid", "mr.suback.rlen", "mr.suback.type"},
        why="SUBACK 被拒后**流失同步** ⇒ 其后所有判线连锁红（实测 16 条）。"
            "`mr.suback.granted` 也在红集里：夹具 granted=1，而 null 包时 "
            "`mr_i32(null,44)` 回 0 ≠ 1 ⇒ 红。"
            "**这一格原本会假绿**（夹具 granted=0 时 null 包回 0 恰好等于 want=0），"
            "是注入跑出来后才改成 granted=1 的 —— 见 bug.md §146。",
    ),
    dict(
        name="suback-granted-offset",
        old="    ptr_write_i32(ptr_add(p, 44), ptr_read_u8(ptr_add(body, 2)) as I32)",
        new="    ptr_write_i32(ptr_add(p, 44), ptr_read_u8(ptr_add(body, 1)) as I32)",
        expect_red={"mr.suback.granted"},
        why="granted qos 从 body[2] 改读 body[1]（packet id 低字节）。"
            "夹具固定 pid=2、granted=1，两值不同 ⇒ 改读 body[1] 得到 2 ≠ 1 ⇒ 判线红。"
            "**这一格原本证明不了**：夹具原先回显客户端 pid=1，与 granted=1 相等，"
            "两个偏移读出同一个值 —— 是注入跑出来后才把夹具 pid 固定成 2 的"
            "（见 bug.md §146）。",
    ),
    dict(
        name="puback-rlen-guard",
        old="fn hub_mqtt_fill_pid2(c: Ptr, p: Ptr, rlen: I32) -> Bool:\n    when rlen != 2:",
        new="fn hub_mqtt_fill_pid2(c: Ptr, p: Ptr, rlen: I32) -> Bool:\n    when rlen != 3:",
        expect_red={"mr.puback.nonnull", "mr.puback.type", "mr.puback.rlen",
                    "mr.puback.pid", "mr.recv_puback"},
        why="PUBACK 的 rlen 判据从 2 改成 3 ⇒ 合法的 PUBACK(rlen=2) 被拒 ⇒ 五条判线同红。",
    ),
    dict(
        name="pingresp-rlen",
        old="fn hub_mqtt_fill_pingresp(c: Ptr, p: Ptr, rlen: I32) -> Bool:\n    return rlen == 0",
        new="fn hub_mqtt_fill_pingresp(c: Ptr, p: Ptr, rlen: I32) -> Bool:\n    return rlen == 1",
        expect_red={"mr.pingresp"},
        why="PINGRESP 的 rlen 判据从 0 改成 1 ⇒ 空包被拒 ⇒ 判线红。",
    ),
    dict(
        name="dispatch-suback",
        old="                when ptype == MQTT_SUBACK:\n                    ok = hub_mqtt_fill_suback(c, p, rlen)",
        new="                when ptype == MQTT_PUBACK:\n                    ok = hub_mqtt_fill_suback(c, p, rlen)",
        expect_red={"mr.pingresp", "mr.pub.nonnull", "mr.pub.payload", "mr.pub.plen",
                    "mr.pub.topic", "mr.pub.type", "mr.puback.nonnull",
                    "mr.puback.pid", "mr.puback.rlen", "mr.puback.type",
                    "mr.recv_puback", "mr.suback.granted", "mr.suback.nonnull",
                    "mr.suback.pid", "mr.suback.rlen", "mr.suback.type"},
        why="SUBACK 被分派到 PUBACK 的填包函数 ⇒ rlen 3 != 2 ⇒ 拒 ⇒ "
            "流失同步 ⇒ 实测 15 条连锁红。",
    ),
    dict(
        name="ptype-mask",
        old="    let ptype: I32 = b0 & 0xF0",
        new="    let ptype: I32 = b0 & 0x0F",
        expect_red={"mr.connack", "mr.pingresp", "mr.pub.nonnull",
                    "mr.pub.payload", "mr.pub.plen", "mr.pub.topic", "mr.pub.type",
                    "mr.puback.nonnull", "mr.puback.pid", "mr.puback.rlen",
                    "mr.puback.type", "mr.recv_puback", "mr.suback.granted",
                    "mr.suback.nonnull", "mr.suback.pid", "mr.suback.rlen",
                    "mr.suback.type"},
        why="固定头类型掩码从高 4 位改成低 4 位 ⇒ 所有类型都不认识 ⇒ "
            "实测 17 条连锁红（含便捷层 recv_puback）。",
    ),
    dict(
        name="recv-pingresp-type",
        old="    let ok: Bool = ptr_read_i32(p) == MQTT_PINGRESP",
        new="    let ok: Bool = ptr_read_i32(p) == MQTT_PUBACK",
        expect_red={"mr.pingresp"},
        why="便捷层的类型判据从 PINGRESP 改成 PUBACK ⇒ 判线红。",
    ),
]

def restore():
    shutil.copyfile(BASE, TARGET)
    if open(TARGET, 'rb').read() != open(BASE, 'rb').read():
        print('!! 还原失败：%s 与基线件 %s 字节不一致，立刻停手' % (TARGET, BASE), flush=True)
        raise SystemExit(3)

def parse_red(out):
    reds = set()
    for line in out.splitlines():
        m = re.match(r"^(mr\.[a-z0-9_.]+) rc=(-?\d+) want=(-?\d+) ok=(\d+)$", line.strip())
        if m and m.group(4) == "0":
            reds.add(m.group(1))
    return reds

def run_gate(timeout=150):
    p = subprocess.run(['./bin/bshost', os.path.relpath(CASE, ROOT), "--run"],
                       cwd=ROOT, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout)
    return p.returncode, p.stdout + p.stderr

def main():
    filt = sys.argv[1] if len(sys.argv) > 1 else ""
    injs = [i for i in INJECTS if filt in i["name"]]
    if not injs:
        print("!! 没有匹配的注入：%s" % filt)
        return 2
    print("== mqtt_read 反向注入：%d 条 ==" % len(injs))
    ok = 0
    bad = []
    for inj in injs:
        restore()
        src = open(TARGET, encoding="utf-8").read()
        n = src.count(inj["old"])
        if n != 1:
            print("[注入坏] %-26s 命中 %d 次（须恰好 1 次）" % (inj["name"], n))
            bad.append(inj["name"]); continue
        open(TARGET, "w", encoding="utf-8", newline='').write(src.replace(inj["old"], inj["new"], 1))
        try:
            rc, out = run_gate()
        except subprocess.TimeoutExpired:
            print("[超时]   %-26s 门禁挂死" % inj["name"])
            bad.append(inj["name"]); continue
        reds = parse_red(out)
        if reds == inj["expect_red"]:
            print("[OK]     %-26s 红集=%s" % (inj["name"], sorted(reds) or "∅"))
            ok += 1
        else:
            print("[不符]   %-26s 期望=%s 实得=%s"
                  % (inj["name"], sorted(inj["expect_red"]), sorted(reds)))
            print("          %s" % inj["why"])
            for l in out.splitlines():
                if "ok=0" in l or "判线数" in l:
                    print("          | %s" % l.strip())
            bad.append(inj["name"])
    restore()
    rc, out = run_gate()
    base_red = parse_red(out)
    if base_red:
        print("[基线坏] 还原后仍红：%s" % sorted(base_red))
        bad.append("<baseline>")
    else:
        print("[基线绿] 还原后 0 红")
    print("== 通过 %d/%d ==" % (ok, len(injs)))
    if bad:
        print("!! 失败项：%s" % bad)
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())