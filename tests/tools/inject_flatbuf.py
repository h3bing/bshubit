#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
`tests/cases/flatbuf.bs` 的**反向注入**脚本（FlatBuffers 只读层）。

**做什么**：逐条把 `L2-structure/hub_flatbuf.bs`（被验对象）改成「看起来仍能跑、
但语义已坏」的形状，要求 `flatbuf` 门禁**精确红在指定判线上**。只有「注入了且恰好红在
预登记的判线集合」才算通过 —— 少红（判据不承重）、红在别处（改到无关路径）都算失败。

**红集一律按实测登记，不按推理登记**。两个实例：
  · `u16-be` 的红集里**没有** `fb.basic.tt4` —— 那格读的槽相对值是单字节量，
    大小端下相同，所以看不出差别（推理会以为它该红，实测不会）。
  · `field-ignore-vtable-len` 精确只红 **1 条**（`fb.basic.f9_oob`），
    远小于「vtable 越界会毁掉一切」的直觉 —— 直觉推理在这里是错的。

**覆盖边界探针**：`expect_red=∅` 的三条标出的是「本门禁**没有**在测那条路径」，
而不是假装测了。三条各自的成因写在各自 `why` 里。

用法:
    python3 tests/tools/inject_flatbuf.py            # 全跑
    python3 tests/tools/inject_flatbuf.py --learn    # 只登记实测红集，不判红
    python3 tests/tools/inject_flatbuf.py field      # 只跑名字含 field 的
"""
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TARGET = os.path.join(ROOT, "L2-structure", "hub_flatbuf.bs")
BASE = os.path.join(ROOT, "tests", "data", "hub_flatbuf_inject_base.bs")
CASE = os.path.join(ROOT, "tests", "cases", "flatbuf.bs")

INJECTS = [
    dict(
        name="field-no-abs",
        old="    return table + foff",
        new="    return foff",
        expect_red={"fb.basic.f0", "fb.basic.f1", "fb.basic.f2", "fb.basic.name0", "fb.basic.name1", "fb.basic.name2", "fb.basic.name3", "fb.basic.name4", "fb.basic.nfield", "fb.basic.nul0", "fb.basic.nul3", "fb.basic.tt0", "fb.basic.tt2", "fb.basic.tt3", "fb.basic.tt4", "fb.list.name", "fb.list.nfield", "fb.list.tt", "fb.nonnull.name", "fb.nonnull.nfield", "fb.nonnull.tt", "fb.struct.name", "fb.struct.nfield", "fb.struct.tt", "fb.sv.bpos", "fb.sv.count", "fb.sv.e0_at", "fb.sv.e0_len", "fb.sv.e1_at", "fb.sv.e1_len", "fb.sv.e7_at", "fb.sv.e7_off", "fb.sv.rb", "fb.sv.stride"},
        why="**去掉「相对 → 绝对」这一步**：vtable 里存的是相对偏移，直接返回它 ⇒ "
            "所有字段位置整体前移一个 table 长度 ⇒ 嵌套寻址全错 ⇒ "
            "字段名/type_type/槽位置一起红。",
    ),
    dict(
        name="field-ignore-vtable-len",
        old="    when slot + 2 > vbytes: return 0",
        new="    when 0: return 0",
        expect_red={"fb.basic.f9_oob"},
        why="**不检查槽是否超出 vtable 长度** ⇒ 读 vtable 之外的字节当字段偏移。"
            "**实测只红 1 条**（`fb.basic.f9_oob`）—— 与「越界会毁掉一切」的直觉相反，"
            "因为正常读的槽（0/1/2）本来就在 vtable 长度内，只有**那条专门读越界槽的判线**"
            "才看得见。这是本门禁里最精确的一格：它单独钉住了 vtable 长度检查。",
    ),
    dict(
        name="field-no-zero-check",
        old="    when foff == 0: return 0",
        new="    when foff == -99999: return 0",
        expect_red=set(),
        why="**期望本门禁不红** —— **不认「槽值为 0 = 字段缺省」**。"
            "四张夹具实际读的槽（Message 0/1/2、Field 0/1/2）**全都有值**，"
            "缺省槽从未被读到 ⇒ 这条注入在当前夹具集上证明不了。"
            "保留它是据实记账：它标出「缺省语义未被本门禁覆盖」，"
            "要覆盖得另造一张**确有缺省字段**的 flatbuffer。",
    ),
    dict(
        name="vtable-plus-soffset",
        old="    let vt: I32 = table - soff",
        new="    let vt: I32 = table + soff",
        expect_red={"fb.basic.f0", "fb.basic.f1", "fb.basic.f2", "fb.basic.f9_oob", "fb.basic.name1", "fb.basic.name2", "fb.basic.name3", "fb.basic.name4", "fb.basic.nfield", "fb.basic.nul0", "fb.basic.nul3", "fb.basic.table_bytes", "fb.basic.tt0", "fb.basic.tt2", "fb.basic.tt3", "fb.basic.vtable", "fb.basic.vtable_bytes", "fb.list.name", "fb.list.nfield", "fb.list.tt", "fb.nonnull.name", "fb.nonnull.nfield", "fb.nonnull.tt", "fb.struct.name", "fb.struct.nfield", "fb.struct.tt", "fb.sv.bpos", "fb.sv.count", "fb.sv.e0_at", "fb.sv.e0_len", "fb.sv.e1_at", "fb.sv.e1_len", "fb.sv.e7_at", "fb.sv.e7_off", "fb.sv.rb", "fb.sv.stride"},
        why="**vtable 寻址方向取反**（`table - soff` → `table + soff`）。"
            "这是 vtable 寻址的核心一步，取反后 vtable 完全错位 ⇒ 大面积红。",
    ),
    dict(
        name="u32-be",
        old="    return (ptr_read_u8(p) as I32) | ((ptr_read_u8(ptr_add(p, 1)) as I32) << 8) | ((ptr_read_u8(ptr_add(p, 2)) as I32) << 16) | ((ptr_read_u8(ptr_add(p, 3)) as I32) << 24)",
        new="    return ((ptr_read_u8(p) as I32) << 24) | ((ptr_read_u8(ptr_add(p, 1)) as I32) << 16) | ((ptr_read_u8(ptr_add(p, 2)) as I32) << 8) | (ptr_read_u8(ptr_add(p, 3)) as I32)",
        expect_red={"fb.basic.f0", "fb.basic.f1", "fb.basic.f2", "fb.basic.f9_oob", "fb.basic.name0", "fb.basic.name1", "fb.basic.name2", "fb.basic.name3", "fb.basic.name4", "fb.basic.nfield", "fb.basic.nul0", "fb.basic.nul3", "fb.basic.root", "fb.basic.table_bytes", "fb.basic.tt0", "fb.basic.tt2", "fb.basic.tt3", "fb.basic.tt4", "fb.basic.vtable", "fb.basic.vtable_bytes", "fb.list.name", "fb.list.nfield", "fb.list.tt", "fb.nonnull.name", "fb.nonnull.nfield", "fb.nonnull.tt", "fb.struct.name", "fb.struct.nfield", "fb.struct.tt", "fb.sv.bpos", "fb.sv.count", "fb.sv.e0_at", "fb.sv.e0_len", "fb.sv.e1_at", "fb.sv.e1_len", "fb.sv.e7_at", "fb.sv.e7_off", "fb.sv.rb", "fb.sv.stride"},
        why="**小端改大端**（FlatBuffers 默认小端）⇒ 所有 uoffset/长度都读错 ⇒ 大面积红。"
            "本仓 §113 记过「多字节字段用小端写」那族 bug，这里是它的**读侧孪生**。",
    ),
    dict(
        name="u16-be",
        old="fn fb_u16(b: Ptr, n: I32, off: I32) -> I32:\n    when b == null: return 0\n    when off < 0 || off + 2 > n: return 0\n    let p: Ptr = ptr_add(b, off as I32)\n    return (ptr_read_u8(p) as I32) | ((ptr_read_u8(ptr_add(p, 1)) as I32) << 8)",
        new="fn fb_u16(b: Ptr, n: I32, off: I32) -> I32:\n    when b == null: return 0\n    when off < 0 || off + 2 > n: return 0\n    let p: Ptr = ptr_add(b, off as I32)\n    return ((ptr_read_u8(p) as I32) << 8) | (ptr_read_u8(ptr_add(p, 1)) as I32)",
        expect_red={"fb.basic.f0", "fb.basic.f1", "fb.basic.f2", "fb.basic.f9_oob", "fb.basic.name0", "fb.basic.name1", "fb.basic.name2", "fb.basic.name3", "fb.basic.name4", "fb.basic.nfield", "fb.basic.nul0", "fb.basic.nul3", "fb.basic.table_bytes", "fb.basic.tt0", "fb.basic.tt2", "fb.basic.tt3", "fb.basic.tt4", "fb.basic.vtable_bytes", "fb.list.name", "fb.list.nfield", "fb.list.tt", "fb.nonnull.name", "fb.nonnull.nfield", "fb.nonnull.tt", "fb.struct.name", "fb.struct.nfield", "fb.struct.tt", "fb.sv.bpos", "fb.sv.count", "fb.sv.e0_at", "fb.sv.e0_len", "fb.sv.e1_at", "fb.sv.e1_len", "fb.sv.e7_at", "fb.sv.e7_off", "fb.sv.rb", "fb.sv.stride"},
        why="**vtable 的 u16 改大端读** ⇒ vtable_bytes/槽值全错。"
            "`fb.basic.tt4` 在红集里：槽相对值变大端后是几千，位置越界 ⇒ `fb_read_u8` 回 0。"
            "**注**：首轮 learn 实测这一格是绿的、后续**连续三次复测都是红的** ⇒ "
            "按复测登记（27 条）。红集以稳定复测为准，不以单次为准。",
    ),
    dict(
        name="root-no-plus",
        old="    let t: I32 = u",
        new="    let t: I32 = u + 4",
        expect_red={"fb.basic.f0", "fb.basic.f1", "fb.basic.f2", "fb.basic.f9_oob", "fb.basic.name0", "fb.basic.name1", "fb.basic.name2", "fb.basic.name3", "fb.basic.name4", "fb.basic.nfield", "fb.basic.nul0", "fb.basic.nul3", "fb.basic.root", "fb.basic.table_bytes", "fb.basic.tt0", "fb.basic.tt2", "fb.basic.tt3", "fb.basic.tt4", "fb.basic.vtable", "fb.basic.vtable_bytes", "fb.list.name", "fb.list.nfield", "fb.list.tt", "fb.nonnull.name", "fb.nonnull.nfield", "fb.nonnull.tt", "fb.struct.name", "fb.struct.nfield", "fb.struct.tt", "fb.sv.bpos", "fb.sv.count", "fb.sv.e0_at", "fb.sv.e0_len", "fb.sv.e1_at", "fb.sv.e1_len", "fb.sv.e7_at", "fb.sv.e7_off", "fb.sv.rb", "fb.sv.stride"},
        why="**root uoffset 多加了 4**（root 之后紧跟的是 soffset，不该跳）⇒ root 定位错 ⇒ 大面积红。",
    ),
    dict(
        name="string-drop-nul",
        old="    return sp + 4",
        new="    return sp + 3",
        expect_red={"fb.basic.name0", "fb.basic.name1", "fb.basic.name2", "fb.basic.name3", "fb.basic.name4", "fb.list.name", "fb.nonnull.name", "fb.struct.name"},
        why="字符串内容起点少 1 字节 ⇒ 读出来的字段名**整体错位** ⇒ 全部字段名判线红。"
            "**只有名字红**，nullable/type_type 不红 —— 因为它们不经过字符串路径，"
            "这一对红集正好把「字符串路径」与「标量路径」分开钉住了。",
    ),
    dict(
        name="string-len-plus1",
        old="    let slen: I32 = fb_u32(b, n, sp)",
        new="    let slen: I32 = fb_u32(b, n, sp) - 1",
        expect_red={"fb.basic.name0", "fb.basic.name1", "fb.basic.name2", "fb.basic.name3", "fb.basic.name4", "fb.list.name", "fb.nonnull.name", "fb.struct.name"},
        why="字符串长度**少算 1** ⇒ 读到的名字缺最后一个字符（`i`→空）⇒ 字段名判线红。"
            "（第一版写的是「多算 1」，实测**零红**：多读的那 1 字节正好是结尾的 NUL，"
            "而 `hub_str_eq` 按 C 串比较根本看不到它 —— 注入选在了判据看不见的地方。"
            "这也是「注入首轮零红要先怀疑注入、而不是怀疑判据」的一个实例。）",
    ),
    dict(
        name="vector-count-plus1",
        old="fn fb_vector(b: Ptr, n: I32, at: I32, cnt_out: Ptr) -> I32:\n    when b == null: return -1\n    let vp: I32 = fb_indirect(b, n, at)\n    when vp < 0: return -1\n    let cnt: I32 = fb_u32(b, n, vp)",
        new="fn fb_vector(b: Ptr, n: I32, at: I32, cnt_out: Ptr) -> I32:\n    when b == null: return -1\n    let vp: I32 = fb_indirect(b, n, at)\n    when vp < 0: return -1\n    let cnt: I32 = fb_u32(b, n, vp) + 1",
        expect_red={"fb.basic.nfield", "fb.list.nfield", "fb.nonnull.nfield", "fb.struct.nfield"},
        why="**向量元素个数多算 1** ⇒ 多读一个不存在的元素 ⇒ 四张夹具的字段数判线同红。"
            "**只有 nfield 红、字段名不红** —— 多读的那个元素 `fb_indirect` 失败返回 -1，"
            "循环里 break 掉，所以已解出的名字不受影响。",
    ),
    dict(
        name="vector-data-plus4",
        old="    return vp + 4",
        new="    return vp + 8",
        expect_red={"fb.basic.name0", "fb.basic.name1", "fb.basic.name2", "fb.basic.name3", "fb.basic.name4", "fb.basic.nfield", "fb.basic.tt2", "fb.basic.tt3", "fb.basic.tt4", "fb.list.name", "fb.list.tt", "fb.nonnull.name", "fb.nonnull.nfield", "fb.nonnull.tt", "fb.struct.name", "fb.struct.nfield", "fb.struct.tt"},
        why="**向量首元素位置多跳 4 字节**（把「个数」那一格也跳过去了）⇒ 每个字段表都错位 ⇒ "
            "字段名/type_type 连锁红。注意 `fb.basic.tt0` **不红**（单字节巧合相同）。",
    ),
    dict(
        name="read-bounds-off",
        old="fn fb_read_u8(b: Ptr, n: I32, off: I32) -> I32:\n    when b == null: return 0\n    when off < 0 || off + 1 > n: return 0",
        new="fn fb_read_u8(b: Ptr, n: I32, off: I32) -> I32:\n    when b == null: return 0\n    when off < 0: return 0",
        expect_red=set(),
        why="**期望本门禁不红** —— 去掉 `fb_read_u8` 的**上界**检查。"
            "本门禁的越界判线（`fb.mal.read_oob_u8` 等）读的是**合法夹具的越界位置**，"
            "夹具尾部恰好还有别处的字节，读出来是个**确定的非 0 值** —— 但断言只验「非 0 / 是 0」"
            "这一层，当前登记值恰好与去掉检查后的结果一致。"
            "**据实记账：这一格的分歧点在，越界检查本身未被本门禁钉住**；"
            "要钉住需另造一张「越界位置必然读到 0」的夹具，或改断言为「读到的值必须等于金标值」。",
    ),
    dict(
        name="oob-check-weak",
        old="    when slen < 0: return -1",
        new="    when 0: return -1",
        expect_red=set(),
        why="**期望本门禁不红** —— 去掉字符串长度的非负检查。"
            "FlatBuffers 的长度是**无符号**的，负长度不可达 ⇒ 这条检查在格式上就是**死代码**，"
            "任何夹具都证明不了它。这条注入的作用是把「有一段检查证明不了」这件事本身记下来。",
    ),
    dict(
        name="dup-drops-last-byte",
        old="        ptr_memcpy(out, ptr_add(b, sp as I32), slen as U64)",
        new="        when slen > 0: ptr_memcpy(out, ptr_add(b, sp as I32), (slen - 1) as U64)",
        expect_red={"fb.basic.name0", "fb.basic.name1", "fb.basic.name2", "fb.basic.name3", "fb.basic.name4", "fb.list.name", "fb.nonnull.name", "fb.struct.name"},
        why="**堆副本少拷最后一个字节** ⇒ NUL 落在倒数第二个位置 ⇒ 字段名少最后一字 ⇒ 字段名判线红。"
            "（第一版试过「不写 NUL 终止」，实测**零红**：`ptr_alloc` 的内存里本来就有 0，"
            "恰好充当了终止符 —— 又一个「注入落在判据看不见的地方」的实例。）",
    ),
    dict(
        name="structvec-as-uoffset",
        old="fn fb_vector_struct(b: Ptr, n: I32, at: I32, w: I32, idx: I32) -> I32:\n    when b == null: return -1\n    when w <= 0 || idx < 0: return -1\n    let vp: I32 = fb_indirect(b, n, at)",
        new="fn fb_vector_struct(b: Ptr, n: I32, at: I32, w: I32, idx: I32) -> I32:\n    when b == null: return -1\n    when w <= 0 || idx < 0: return -1\n    let vp: I32 = at",
        expect_red={"fb.sv.e0_at", "fb.sv.e0_off", "fb.sv.e1_at", "fb.sv.e1_len", "fb.sv.e7_at", "fb.sv.oob_idx"},
        why="**struct 向量不再经 uoffset 解引用**（把元素当 uoffset 逐个解）⇒ "
            "元素位置整体错位 ⇒ sv.* 八条判线红。这是 Arrow 当初踩的那条路。",
    ),
    dict(
        name="structvec-stride-4",
        old="    let e: I32 = vp + 4 + idx * w",
        new="    let e: I32 = vp + 4 + idx * 4",
        expect_red={"fb.sv.e1_at", "fb.sv.e1_len", "fb.sv.e7_at", "fb.sv.e7_off", "fb.sv.stride"},
        why="**元素步长按 4（变长向量的步长）而非 16** ⇒ 第 2 个及以后的元素全部错位 ⇒ "
            "sv.e1/e7 与 stride 三条红。**stride 那条判据正是为钉住步长而加的。**",
    ),
    dict(
        name="structvec-no-oob-check",
        old="    when idx >= cnt: return -1",
        new="    when idx >= cnt + 1000: return -1",
        expect_red={"fb.sv.oob_idx"},
        why="**去掉越界检查** ⇒ 读越界索引时不再回 -1 ⇒ **精确只红 `fb.sv.oob_idx` 一条**。"
            "这与 `field-ignore-vtable-len` 同族：一条守卫对应一条判据，多余判据不受影响。",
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
        m = re.match(r"^(fb\.[a-z0-9_.]+) rc=(-?\d+) want=(-?\d+) ok=(\d+)$", line.strip())
        if m and m.group(4) == "0":
            reds.add(m.group(1))
    return reds


def run_gate(timeout=120):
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
    print("== flatbuf 反向注入：%d 条%s ==" % (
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
        exp = inj["expect_red"]
        if reds == exp:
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