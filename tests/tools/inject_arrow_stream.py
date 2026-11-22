#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
`tests/cases/arrow_stream.bs` 的**反向注入**脚本（Arrow IPC Stream 解码）。

**做什么**：逐条把 `L4-domain/codec/data/arrow_stream.bs`（被验对象）改成「看起来仍能跑、
但语义已坏」的形状，要求门禁**精确红在指定判线上**。只有「注入了且恰好红在预登记的判线集合」
才算通过 —— 少红（判据不承重）、红在别处（改到无关路径）都算失败。

**红集一律按实测登记**，不按推理登记。本轮已有两处证明推理会错：
  · 「把 buffers 元素宽度当 8」直觉上只错 1 列，实际**整帧**错位；
  · 「零帧才拒」直觉上够了，实测**中途坏帧也会被当正常结束放行**。

用法:
    python3 tests/tools/inject_arrow_stream.py            # 全跑
    python3 tests/tools/inject_arrow_stream.py --learn    # 只登记实测红集，不判红
    python3 tests/tools/inject_arrow_stream.py buffer     # 只跑名字含 buffer 的
"""
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TARGET = os.path.join(ROOT, "L4-domain", "codec", "data", "arrow_stream.bs")
BASE = os.path.join(ROOT, "tests", "data", "arrow_stream_inject_base.bs")
CASE = os.path.join(ROOT, "tests", "cases", "arrow_stream.bs")

INJECTS = [
    dict(
        name="frame-continuation",
        old="    when ptr_read_i32(ptr_add(d, off)) != -1: return false",
        new="    when ptr_read_i32(ptr_add(d, off)) == 12345: return false",
        expect_red=set(),
        why="**期望本门禁不红** —— 摘掉 `arrow_frame_at` 里的 continuation 检查后，"
            "调用处**另有一层** `cont0 != -1 → stopped_bad` 兜住了同一个条件，"
            "所以行为不变、`as.bad_cont.reject` 仍绿。**这是冗余守卫，不是缺陷** —— "
            "但也意味着「单条守卫」在本门禁上**证明不了**。",
    ),
    dict(
        name="frame-eos-ignored",
        old="        when cont0 == -1 && mlen0 <= 0:",
        new="        when cont0 == -12345 && mlen0 <= 0:",
        expect_red={"as.2batch.decode", "as.empty.decode", "as.f64b3.decode", "as.f64x5.decode", "as.units"},
        why="**EOS 判定写错**（-1 改成别的值）⇒ 正常流的 EOS 帧不再被当结束，"
            "而是继续往下解析 ⇒ 所有读档判线连锁红。",
    ),
    dict(
        name="frame-bad-not-tracked",
        old="    when stopped_bad == true: bad = true",
        new="    when 0: bad = true",
        expect_red={"as.trunc.reject"},
        why="**中途坏帧不再整体明拒** ⇒ 截断件被当成「正常结束」放行。"
            "这正是本轮门禁抓出的第二个畸形缺陷（零帧已拒、中途未拒）。",
    ),
    dict(
        name="bodylength-slot-msg0",
        old="    let blp: I32 = fb_field(ptr_add(d, fb_at), mlen, root, 3)",
        new="    let blp: I32 = fb_field(ptr_add(d, fb_at), mlen, root, 0)",
        expect_red={"as.2batch.decode", "as.empty.decode", "as.f64b3.decode", "as.f64x5.decode", "as.units"},
        why="**bodyLength 改读 Message 槽0（那是 version）** ⇒ 帧长算错、下一帧错位 ⇒ 全红。"
            "本轮实现初稿就犯过「误读 Message 槽0」的错（把 version 当行数）。",
    ),
    dict(
        name="rowlen-i32",
        old="                when lp > 0: rows = fb_read_i64(ptr_add(data, fb_at), mlen, lp) as I32",
        new="                when lp > 0: rows = fb_read_i32(ptr_add(data, fb_at), mlen, lp)",
        expect_red=set(),
        why="**期望本门禁不红** —— length 是 i64，而 `fb_read_i32` 读的正是它的**低 4 字节**；"
            "本门禁夹具的行数都远小于 2^31、高 4 字节恒为 0 ⇒ 两种读法**恰好同值**。"
            "**据实记账：行数判据分辨不出 i32/i64。** "
            "**为什么不补夹具**：行数 ≥ 2^31 的表 impractical（要 2G 行），"
            "改判据为「与 pyarrow 产出的 length 字段逐字节比对」倒是可行，"
            "但那验的是**字节**不是**语义**——本轮已为 `rowlen-from-message` 留了一条"
            "能分辨字段位置的注入（实测红 4 条），位置这一面已有覆盖，位宽这一面据实留白。",
    ),
    dict(
        name="rowlen-from-message",
        old="            let rb: I32 = fb_field_table(ptr_add(data, fb_at), mlen, rm, 2)",
        new="            let rb: I32 = rm",
        expect_red={"as.2batch.decode", "as.f64b3.decode", "as.f64x5.decode", "as.units"},
        why="**length 不经 header table、直接从 Message 表取槽0** ⇒ 读到 version ⇒ 全红。",
    ),
    dict(
        name="buffers-width-8",
        old="        let e: I32 = vp + 4 + i * 16",
        new="        let e: I32 = vp + 4 + i * 8",
        expect_red={"as.f64b3.decode", "as.units"},
        why="**Buffer 元素宽度当 8（struct 内联 16 字节）** ⇒ offset/length 全部错位 ⇒ 全红。"
            "实测这一改会让**整帧**崩掉，不是只错一列。",
    ),
    dict(
        name="buffers-no-indirect",
        old="    let vp: I32 = fb_indirect(b, mlen, bp)",
        new="    let vp: I32 = bp",
        expect_red={"as.2batch.decode", "as.f64b3.decode", "as.f64x5.decode", "as.units"},
        why="**struct 向量不再经 uoffset 解引用** ⇒ 向量头位置错 ⇒ buffer 列表读出垃圾 ⇒ 全红。",
    ),
    dict(
        name="ignore-validity-len",
        old="        when vb_len > 0 && arrow_valid_at(d, n, vbm, ri2) == false:",
        new="        when 0:",
        expect_red={"as.f64b3.f.row1_null"},
        why="**忽略 validity 长度**（含 length=0 的占位缓冲）⇒ 无 null 的表把值区当 validity 读 ⇒ "
            "`as.f64b3.f.row1_null` 这类 null 判据红。这条钉的是「length=0 的 validity 也算缺省」。",
    ),
    dict(
        name="bool-bitmap-offset",
        old="                    when arrow_valid_at(d, n, vals, ri):",
        new="                    when arrow_valid_at(d, n, vals + 1, ri):",
        expect_red={"as.f64b3.b.row0_true"},
        why="**bool 的数据位图偏移 +1** ⇒ 真值读成邻位 ⇒ `as.f64b3.b.row0_true` / "
            "`row1_false` 红。",
    ),
    dict(
        name="schema-fields-slot2",
        old="    let fv_pos: I32 = fb_field(b, mlen, sc, 1)",
        new="    let fv_pos: I32 = fb_field(b, mlen, sc, 2)",
        expect_red={"as.2batch.decode", "as.empty.decode", "as.f64b3.decode", "as.f64x5.decode", "as.units"},
        why="**Schema.fields 改读槽2** ⇒ 列字段全部读不出 ⇒ 列名/type/取值判线全红。",
    ),
    dict(
        name="int-width-8",
        old="    when tt == ARROW_T_INT: return 0",
        new="    when tt == ARROW_T_INT: return 8",
        expect_red={"as.int32.reject"},
        why="**把整数列的「明拒」改成按 8 字节读** —— 即本轮头注释里明确记为错误的那条路。"
            "int32 会整体错位。但**本门禁的夹具里没有 int32 表**（`int32.stream` 断言的是"
            "「回 null」）⇒ 这一改会让 `as.int32.reject` 由 null 变成非 null ⇒ 该判线红。",
    ),
    dict(
        name="header-type-mask",
        old="        let ht: I32 = 0",
        new="        let ht: I32 = 99",
        expect_red=set(),
        why="**期望本门禁不红** —— `ht` 先置 99、随后 `when htp > 0` 时又被真值覆盖。"
            "BS 的 `when` 是**独立 if**（不是 else 链），所以这条注入**确实生效**，"
            "但夹具的 header_type 槽都存在 ⇒ 真值总是覆盖 99 ⇒ 行为不变。"
            "**为什么不补夹具让它变红**：`header_type=NONE(0)` 规范允许，但 **pyarrow 写出器"
            "从不用它**（schema 帧必为 Schema=1）⇒ 要造出「槽缺省」的件只能**手工构造**，"
            "而手工件违反本仓「金标须独立产出」那条纪律（我编的它认）。"
            "**取舍：据实承认本门禁证明不了这一格，而不是造一个只有自己能解的件。**",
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
        m = re.match(r"^(as\.[a-z0-9_.]+) rc=(-?\d+) want=(-?\d+) ok=(\d+)$", line.strip())
        if m and m.group(4) == "0":
            reds.add(m.group(1))
    return reds


def run_gate(timeout=150):
    p = subprocess.run(['./bin/bshost', os.path.relpath(CASE, ROOT), "--run"],
                       cwd=ROOT, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout)
    return p.returncode, p.stdout + p.stderr


def main():
    args = [a for a in sys.argv[1:] if a != "--learn"]
    learn = "--learn" in sys.argv
    filt = args[0] if args else ""
    injs = [i for i in INJECTS if filt in i["name"]]
    if not injs:
        print("!! 没有匹配的注入：%s" % filt)
        return 2
    print("== arrow_stream 反向注入：%d 条%s ==" % (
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
        open(TARGET, "w", encoding="utf-8", newline='').write(src.replace(inj["old"], inj["new"], 1))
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
        elif reds == exp:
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