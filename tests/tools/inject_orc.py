#!/usr/bin/env python3
"""ORC 解码器反向注入：把 hub_orc.bs 的守卫逐条打歪，验证 orc 门禁精确红。

每条注入 = 对库文件 hub_orc.bs 的一处源码替换；替换后跑 =orc 门禁，
要求实测红集与登记的 expect_red **精确相等**（多红/少红/红错名都算不符）。
全部跑完还原基线，基线必须 0 红。

用法:
    python3 tests/tools/inject_orc.py            # 全跑
    python3 tests/tools/inject_orc.py --learn    # 只登记实测红集，不判红
    python3 tests/tools/inject_orc.py magic      # 只跑名字含 magic 的
"""
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TARGET = os.path.join(ROOT, "L4-domain", "codec", "data", "hub_orc.bs")
BASE = os.path.join(ROOT, "tests", "data", "orc_inject_base.bs")
CASE = os.path.join(ROOT, "tests", "cases", "orc.bs")

INJECTS = [
    dict(
        name="pslen-offset",
        expect_red=['orc.r1.decode', 'orc.r2.decode', 'orc.r3.decode', 'orc.r4.decode', 'orc.units'],
        old="let psl: I32 = ptr_read_u8(ptr_add(d, n - 1)) as I32",
        new="let psl: I32 = ptr_read_u8(ptr_add(d, n - 2)) as I32",
        why="**psLen 取错位**（最后字节 → 倒数第二字节）⇒ PostScript/footer 定位全错。"
            "本轮实测发现的第一个游标级缺陷（f_at 公式六连排障的镜像）。",
    ),
    dict(
        name="footer-at",
        expect_red=['orc.r1.decode', 'orc.r2.decode', 'orc.r3.decode', 'orc.r4.decode', 'orc.units'],
        old="let f_at: I32 = n - 1 - psl - flen",
        new="let f_at: I32 = n - 1 - flen",
        why="**footer 定位漏掉 psl** ⇒ footer 解压读错段（本轮 f_at 公式 bug 的原样复发）。",
    ),
    dict(
        name="magic-const",
        expect_red=['orc.r1.decode', 'orc.r2.decode', 'orc.r3.decode', 'orc.r4.decode', 'orc.units'],
        old='when f == 8000 && w == 2:',
        new='when f == 8001 && w == 2:',
        why="**PostScript field 8000 magic 字段号写错** ⇒ magic_ok 恒 false ⇒ 全拒。",
    ),
    dict(
        name="zlib-raw-deflate",
        expect_red=['orc.r3.decode', 'orc.units'],
        old="let got: I32 = hub_inflate(ptr_add(src, pos), clen, ptr_add(out, w), cap - w)",
        new="let got: I32 = hub_zlib_inflate(ptr_add(src, pos), clen, ptr_add(out, w), cap - w)",
        why="**ZLIB 块内当 zlib 包装流解**（带 RFC1950 头/Adler 尾）—— ORC 块内是"
            "raw deflate ⇒ 全部 ZLIB 夹具解压失败（本轮实测踩过：hub_zlib_inflate=-5）。",
    ),
    dict(
        name="bitwidth-linear",
        expect_red=['orc.r1.a0', 'orc.r1.a1', 'orc.r1.a2', 'orc.r2.n0', 'orc.r2.n1', 'orc.r2.n2', 'orc.r2.n4', 'orc.r2.s3'],
        old="when fbo <= 23: return fbo + 1",
        new="when fbo <= 23: return fbo",
        why="**FBSToBitWidthMap 线性段 off-by-one** ⇒ 位宽读错 ⇒ DIRECT 位包值全错。",
    ),
    dict(
        name="zigzag-removed",
        expect_red=['orc.r1.a0', 'orc.r1.a1', 'orc.r1.a2', 'orc.r2.n0', 'orc.r2.n1', 'orc.r2.n2', 'orc.r2.n4', 'orc.r3.a100', 'orc.r3.a199'],
        old="fn orc_unzigzag(v: I64) -> I64:\n    return (v >> 1) ^ (0 - (v & 1))",
        new="fn orc_unzigzag(v: I64) -> I64:\n    return v",
        why="**zigzag 摘除**（恒等返回）⇒ signed 整数流全错（负数/全列错值）。"
            "本轮 [2,4,6] vs [1,2,3] 谜题的正主。",
    ),
    dict(
        name="delta-runlen",
        expect_red=['orc.r3.a199', 'orc.r3.b199', 'orc.r4.s199', 'orc.r4.s99'],
        old="let rl2: I32 = ((first & 1) << 8 | b3) + 1",
        new="let rl2: I32 = ((first & 1) << 8 | b3)",
        why="**DELTA runLen 漏 +1**（off-by-one）⇒ run 边界错位 ⇒ 长流连锁红。",
    ),
    dict(
        name="stream-cursor-ri",
        expect_red=['orc.r1.decode', 'orc.r2.decode', 'orc.r3.decode', 'orc.r4.decode', 'orc.units'],
        old="                when k3 != 6:\n                    let g3: I32 = orc_inflate(ptr_add(data, so + sil + cur_cof), ln3, comp, tbuf, 65536)",
        new="                when 1:\n                    let g3: I32 = orc_inflate(ptr_add(data, so + sil + cur_cof), ln3, comp, tbuf, 65536)",
        why="**流游标把 ROW_INDEX(6) 也计入 data 段累计** ⇒ data_at 全体后移 ⇒ "
            "列值全错（RI 在 index 段，data 段游标必须跳过它）。",
    ),
    dict(
        name="enc-index",
        expect_red=['orc.r1.a0', 'orc.r1.a1', 'orc.r1.a2', 'orc.r2.n0', 'orc.r2.n1', 'orc.r2.n2', 'orc.r2.n4', 'orc.r3.decode', 'orc.units'],
        old="when enc_k == 2 || wver >= 6:",
        new="when enc_k == 2:",
        why="**ColumnEncoding 游标错位**（含 root 列）⇒ RLEv1/v2 分派错列 ⇒ "
            "ref1/ref2（DIRECT_V2）走 RLEv1、ref4 走 v2/v1 互换 ⇒ 编码全错。",
    ),
    dict(
        name="needed-stop",
        expect_red=['orc.r1.a0', 'orc.r1.a1', 'orc.r1.a2', 'orc.r1.b0', 'orc.r1.b2', 'orc.r2.n0', 'orc.r2.n1', 'orc.r2.n2', 'orc.r2.n4', 'orc.r2.s3', 'orc.r3.a100', 'orc.r3.a199', 'orc.r3.b0', 'orc.r3.b199', 'orc.r4.s199', 'orc.r4.s9', 'orc.r4.s99'],
        old="colseqs, wver, ptr_read_i32(ptr_add(stripes, si2 * 20 + 16 as I32)))",
        new="colseqs, wver, 0)",
        why="**摘掉按需停止**（needed 判线删掉）⇒ 块对齐余量字节被当下一 run "
            "解析 ⇒ -1/错值（本轮 ref3 实测踩过：流尾冗余字节导致 got=-1）。",
    ),
    dict(
        name="unc-map-off",
        expect_red=['orc.r1.decode', 'orc.r2.decode', 'orc.r3.decode', 'orc.r4.decode', 'orc.units'],
        old="ptr_write_i32(ptr_add(streams, si3 * 16 + 8 as I32), cur_u)",
        new="ptr_write_i32(ptr_add(streams, si3 * 16 + 8 as I32), cur_u + 1)",
        why="**压缩域→未压缩域映射偏 1** ⇒ ZLIB 夹具列数据全体错位。",
    ),
    dict(
        name="double-bitwidth",
        expect_red=['orc.r2.d0', 'orc.r2.d1', 'orc.r2.d4'],
        old="*(ptr_add(fnode, 40) as *I64) = raw",
        new="*(ptr_add(fnode, 32) as *I64) = raw",
        why="**double 位槽写错偏移**（40 → 32）⇒ ir_float_of 读到错位槽 ⇒ "
            "double 值全错（arrow_stream 范式的槽位约定被破坏）。",
    ),
    dict(
        name="tail-magic-drop",
        expect_red=['orc.bad_magic.reject'],
        old="    when ptr_read_u8(data) != 79 || ptr_read_u8(ptr_add(data, 1)) != 82\n        || ptr_read_u8(ptr_add(data, 2)) != 67:\n        return 0 as Ptr",
        new="    when 0:\n        return 0 as Ptr",
        why="**尾 magic 校验摘除** —— bad_magic 注入判线（orc.bad_magic.reject）"
            "应转红（守卫证明）。",
    ),
    dict(
        name="rle1-v2-misroute",
        expect_red=['orc.r1.a0', 'orc.r1.a1', 'orc.r1.a2', 'orc.r2.n0', 'orc.r2.n1', 'orc.r2.n2', 'orc.r2.n4', 'orc.r3.decode', 'orc.units'],
        old="when enc_k == 2 || wver >= 6:",
        new="when enc_k == 2 && wver >= 6:",
        why="**writerVersion>=6 强制 v2 的分派改与** ⇒ ref3/ref4（kind=0 但 "
            "writerVersion=6 走 RLEv2）被误路由 RLEv1 ⇒ ZLIB/NONE 案连锁红。",
    ),
]


def restore():
    shutil.copyfile(BASE, TARGET)


def parse_red(out):
    reds = set()
    for line in out.splitlines():
        m = re.match(r"^(orc\.[a-z0-9_.]+) rc=(-?\d+) want=(-?\d+) ok=(\d+)$", line.strip())
        if m and m.group(4) == "0":
            reds.add(m.group(1))
    return reds


def run_gate(timeout=150):
    p = subprocess.run([os.path.join(ROOT, "bin", "bshost"), CASE, "--run", "--quiet"],
                       cwd=ROOT, capture_output=True, text=True, timeout=timeout)
    return p.returncode, p.stdout + p.stderr


def main():
    args = [a for a in sys.argv[1:] if a != "--learn"]
    learn = "--learn" in sys.argv
    filt = args[0] if args else ""
    injs = [i for i in INJECTS if filt in i["name"]]
    if not injs:
        print("!! 没有匹配的注入：%s" % filt)
        return 2
    print("== orc 反向注入：%d 条%s ==" % (
        len(injs), "（learn：只登记实测，不判红）" if learn else ""))
    ok = 0
    bad = []
    for inj in injs:
        restore()
        src = open(TARGET, encoding="utf-8").read()
        n = src.count(inj["old"])
        if n != 1:
            print("[注入坏] %-28s 命中 %d 次（须恰好 1 次）" % (inj["name"], n))
            bad.append(inj["name"])
            continue
        # §421：写盘必须 newline=''（Windows 文本模式否则会把 \n 翻成 \r\n）
        open(TARGET, "w", encoding="utf-8", newline="").write(src.replace(inj["old"], inj["new"], 1))
        try:
            rc, out = run_gate()
        except subprocess.TimeoutExpired:
            print("[超时]   %-28s 门禁挂死" % inj["name"])
            bad.append(inj["name"])
            continue
        reds = parse_red(out)
        if learn:
            print("[实测]   %-28s rc=%s 红集=%s" % (inj["name"], rc, sorted(reds)))
            continue
        exp = inj.get("expect_red")
        if exp is None:
            print("[未登记] %-28s 实得=%s" % (inj["name"], sorted(reds)))
            bad.append(inj["name"])
        elif reds == set(exp):
            print("[OK]     %-28s 红集=%s" % (inj["name"], sorted(reds) or "∅"))
            ok += 1
        else:
            print("[不符]   %-28s 期望=%s 实得=%s" % (inj["name"], sorted(exp), sorted(reds)))
            print("          %s" % inj["why"])
            bad.append(inj["name"])
    restore()
    rc, out = run_gate()
    base_red = parse_red(out)
    if base_red:
        print("[基线坏] 还原后仍红：%s" % sorted(base_red))
        bad.append("<baseline>")
    else:
        print("[基线绿] 还原后 0 红")
    if learn:
        return 0
    print("== 通过 %d/%d ==" % (ok, len(injs)))
    if bad:
        print("!! 失败项：%s" % bad)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
