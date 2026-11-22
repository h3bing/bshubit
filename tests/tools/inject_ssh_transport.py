#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
`tests/cases/ssh_transport.bs` 的**反向注入**脚本（T-NET-07 方案 A）。

**做什么**：逐条把 `L4-domain/network/hub_ssh_transport.bs`（被验对象）改成「看起来仍能跑、
但语义已坏」的形状，然后要求 `ssh_transport` 门禁**精确红在指定判线上**。只有
「注入了且恰好红在预登记的判线集合」才算通过 —— 少红（判据不承重）、红在别处
（改到无关路径）都算失败。

**为什么要有精确红集**：注入后「门禁红了」只证明「门禁和这段代码有关」，不证明
「这一格判据在承重」。登记 `expect_red` 精确集合，才钉住「改坏这一格恰好只让这一格红」。

**覆盖边界探针**：有些注入在当前夹具集上**证明不了**，这类条目 `expect_red=∅`，
钉的是「门禁覆盖边界诚实」——证明本门禁**没有**在测那条路径，而不是假装测了。

用法:
    python3 tests/tools/inject_ssh_transport.py            # 全跑
    python3 tests/tools/inject_ssh_transport.py align      # 只跑名字含 align 的
"""
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TARGET = os.path.join(ROOT, "L4-domain", "network", "hub_ssh_transport.bs")
BASE = os.path.join(ROOT, "tests", "data", "hub_ssh_transport_inject_base.bs")
CASE = os.path.join(ROOT, "tests", "cases", "ssh_transport.bs")

INJECTS = [
    dict(
        name="pad-min-drop",
        old="    when pad_len < 4: pad_len = pad_len + blk",
        new="    when pad_len < 4: pad_len = pad_len + blk - 1",
        expect_red={"str.pad_rule", "str.roundtrip"},
        why="padding_length **下限 4** 被破坏 ⇒ 包不再 8 对齐。"
            "**实测两条一起红**，不是我最初以为的「只有规则判线红」："
            "接收侧那条 8 对齐检查会把这个坏包直接拒掉，所以往返判线也红。"
            "（第一版我按「往返仍自洽」登记，判窄了 —— 同 §145/§146 那条老纪律。）",
    ),
    dict(
        name="pad-block-8",
        old="    let blk: I32 = SSH_TR_BLOCK",
        new="    let blk: I32 = 8",
        expect_red={"str.pad_rule"},
        why="发送侧对齐档位从 16 降到 8。协议上 8 也合法（未加密阶段块大小就是 8），"
            "但本仓**刻意**按 16 对齐（16 覆盖 aes256-gcm 的块大小），"
            "门禁 `str.pad_rule` 正是钉这个设计决定 ⇒ 降档必红。",
    ),
    dict(
        name="build-plen-offby1",
        old="    let plen: I32 = 1 + payload_len + pad_len",
        new="    let plen: I32 = payload_len + pad_len",
        expect_red={"str.mk.rbody", "str.mk.rtype", "str.mk.rtype_seen", "str.pad_rule", "str.roundtrip"},
        why="packet_length 少算 padding_length 那 1 字节 ⇒ 包头声明长度与实际不符 ⇒ "
            "长度字段判线红；解析侧按错误长度切 payload ⇒ **往返判线同红**；"
            "再往后**流失同步**，夹具收不到客户端那两段回包 ⇒ 三条标记判线同红。"
            "（这三条在**门禁稳定之前**测是不准的 —— 那时它们受 §149 那个非原子写竞态影响、"
            "时而红时而绿。**红集必须在门禁稳定后重测。**）",
    ),
    dict(
        name="parse-no-align-check",
        old="    when (plen + 4) % SSH_TR_ALIGN_MIN != 0: return -1",
        new="    when 0 != 0: return -1",
        expect_red={"str.align_reject_17", "str.align_reject_20"},
        why="**把接收侧只卡 8 下界这条判据摘掉** ⇒ 两个非 8 对齐的坏包从「拒」变「放行」 ⇒ "
            "恰好这两条红。**这是本门禁最核心的一格**：证明接收侧不是来者不拒。",
    ),
    dict(
        name="parse-align-to-16",
        old="    when (plen + 4) % SSH_TR_ALIGN_MIN != 0: return -1",
        new="    when (plen + 4) % 16 != 0: return -1",
        expect_red={"str.align8_accept", "str.pad_at_max",
                    "str.recv_kexinit.len", "str.recv_kexinit.type"},
        why="**把下界 8 换成 16** ⇒ 夹具那种「8 对齐但非 16 对齐」的合法包被拒。"
            "实测两条纯函数判线 + **端到端连锁**一起红："
            "`str.pad_at_max` 那条我是**故意**构造成总长 24（8 对齐非 16 对齐）的，"
            "所以必然同红；夹具的 KEXINIT 被拒后流失同步，后续 recv 与标记判线一并红。"
            "这条与 `parse-no-align-check` 构成一对：夹具正是故意按 8 发包的。",
    ),
    dict(
        name="parse-pad-min-check",
        old="    when pad_len < 4: return -1",
        new="    when pad_len < 0: return -1",
        expect_red={"str.pad_lt4"},
        why="padding_length 下限从 4 放到 0 ⇒ padding=2 的坏包被放行 ⇒ 只有该判线红。",
    ),
    dict(
        name="parse-pad-overrun",
        old="    when pad_len > plen - 1: return -1",
        new="    when pad_len > plen + 9999: return -1",
        expect_red=set(),
        why="**期望本门禁不红** —— 把「padding 越过包尾」这条护栏整个摘掉后，"
            "pad=25/plen=20 那档仍被**下一条** `payload_len < 0` 兜住（算出 -6 后被拒）。"
            "两条护栏**语义冗余**，只有一条有判据钉着 —— 这是据实记账，不假装两条都在承重。",
    ),
    dict(
        name="parse-payload-neg",
        old="    when payload_len < 0 || payload_len > payload_cap: return -1",
        new="    when payload_len > payload_cap: return -1",
        expect_red=set(),
        why="**期望本门禁不红** —— 去掉 `payload_len < 0` 之后，"
            "「padding 越过包尾」那档**仍被另一条护栏 `pad_len > plen-1` 拒掉**。"
            "两条护栏语义冗余；而**每条注入只动一处**，所以无论动哪一条都看不出差别。"
            "据此据实记账：**`str.pad_overrun` 判线没有能分辨的注入** —— "
            "要分辨必须**同时**动两条护栏（那是另一个注入形状）。",
    ),
    dict(
        name="parse-cap-ignore",
        old="    when payload_len < 0 || payload_len > payload_cap: return -1",
        new="    when payload_len < 0: return -1",
        expect_red={"str.cap_exceeded"},
        why="忽略 payload_cap ⇒ 容量不足时**溢出写**而不是拒 ⇒ 只有该判线红。",
    ),
    dict(
        name="ver-empty-accept",
        old="    when vs_len <= 0:\n        ptr_free(buf)\n        return false",
        new="    when vs_len < 0:\n        ptr_free(buf)\n        return false",
        expect_red=set(),
        why="**期望本门禁不红** —— 对端不发版本行时本函数直接 break 出循环、vs_len=0，"
            "走不到这条分支；当前夹具总会发版本行。改它证明不了，属覆盖边界。",
    ),
    dict(
        name="kexinit-cookie-zero",
        old="    when hub_tls_rand(ptr_add(hdr, 1), 16) < 0:\n        ptr_free(hdr)\n        return -1",
        new="    let zi: I32 = 0\n    loop:\n        when zi >= 16: break\n        ptr_write_u8(ptr_add(hdr, 1 + zi), 0xAB as U8)\n        zi = zi + 1",
        expect_red={"str.kexinit.cookie_rand"},
        why="cookie 改为定值（不再过随机源）⇒ 两次组包的 cookie 相同 ⇒ "
            "**只有 cookie 随机性判线红**。（对照：旧写法用「非全零」判随机是坏代理，"
            "16 个随机字节含 0 的概率约 6%，那条判据会随机假红。）",
    ),
    dict(
        name="kexinit-nl-endian",
        old="    let n: I32 = 0\n    when s != 0 as Ptr:\n        n = hub_bytes(s)",
        new="    let n: I32 = 0\n    when s != 0 as Ptr:\n        n = hub_bytes(s) + 1",
        expect_red={"str.kexinit.nl1_be"},
        why="name-list 长度字段多算 1 ⇒ KEXINIT 第一个 name-list 的长度字段错 ⇒ "
            "只有「长度字段大端且等于串长」这条判线红。",
    ),
    dict(
        name="recv-ignore-got",
        old="    when got != plen:\n        # 读不满是断流/截断：包不完整即协议错误，不当短包放行",
        new="    when got < 0:\n        # 读不满是断流/截断：包不完整即协议错误，不当短包放行",
        expect_red=set(),
        why="**期望本门禁不红** —— 夹具发的包都是完整的，读不满这条分支在正常路径上"
            "走不到；截断由 `str.truncated` 那条纯函数判线钉。属覆盖边界。",
    ),
    dict(
        name="neg-guard-drop",
        old="    when sock <= 0: return false",
        new="    when sock < -1: return false",
        expect_red=set(),
        why="**期望本门禁不红** —— sock=0（stdin）在本门禁里不会被传进来，"
            "属覆盖边界。",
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
        m = re.match(r"^(str\.[a-z0-9_.]+) rc=(-?\d+) want=(-?\d+) ok=(\d+)$", line.strip())
        if m and m.group(4) == "0":
            reds.add(m.group(1))
    return reds


def run_gate(timeout=200):
    p = subprocess.run(['./bin/bshost', os.path.relpath(CASE, ROOT), "--run"],
                       cwd=ROOT, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout)
    return p.returncode, p.stdout + p.stderr


def main():
    filt = sys.argv[1] if len(sys.argv) > 1 else ""
    injs = [i for i in INJECTS if filt in i["name"]]
    if not injs:
        print("!! 没有匹配的注入：%s" % filt)
        return 2
    print("== ssh_transport 反向注入：%d 条 ==" % len(injs))
    ok = 0
    bad = []
    for inj in injs:
        restore()
        src = open(TARGET, encoding="utf-8").read()
        n = src.count(inj["old"])
        if n != 1:
            print("[注入坏] %-26s 命中 %d 次（须恰好 1 次）" % (inj["name"], n))
            bad.append(inj["name"])
            continue
        open(TARGET, "w", encoding="utf-8", newline='').write(src.replace(inj["old"], inj["new"], 1))
        try:
            rc, out = run_gate()
        except subprocess.TimeoutExpired:
            print("[超时]   %-26s 门禁挂死" % inj["name"])
            bad.append(inj["name"])
            continue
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