#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
§222 反向注入：把 JPEG 的**编码侧 EXIF**（APP1 / IFD0 的 Orientation）与配套的读侧
各改坏一次，验证 `tests/cases/jpeg.bs` 的 ⑨之二 那批判线确实**承重**。规则与
inject_jpeg_restart / inject_csv / inject_xml 同套：基线必须绿，每条注入必须
**在期望的那一格**红。

为什么这批值得单列：元数据是**坏了也照样能解**的那一族 —— 段长写歪、签名字节缺一个、
字节序拼反，主图常常仍然解得出一张「对的」图。更糟的是**自洽判据正好抵消**：
写侧把 IFD0 偏移写成 0x00080000，读侧把它兜成「无 EXIF、不转」，于是
「BS 编 → BS 解 → 对原图」**全绿**，而外部 EXIF 解析器（Pillow `getexif()`）读出
`None`。注入 ② 就是 2026-10-16 落盘第一版**真的犯过**的那一条，它在门禁里只红
`exifrt.be6.otag` 一格（孪生那格 `exifrt.be6.twin` 依旧绿 —— 这就是「自洽看不见」的
实测形状）。

两个方向：编码端 6 条 + 解码端 3 条。
  编码端 ①段长字段少 1 ②大端字间序（本轮实测） ③签名少一个 NUL
        ④`j_enc_orient=0` 也写一段 ⑤SHORT 值落在值域高两字节 ⑥基线编码器不写
  解码端 ⑦不按 EXIF 转正 ⑧方向上界放到 9 ⑨SHORT 值读错半字节
（夹具那 11 张 `encx_*` 是**入库字节**，只有解码端注入才让它们红 —— 编码端注入
 靠的是「当场编一遍」的 `exifrt.*`，两半各自承重，缺一半就有一族坏法没人管。）

@usage: python3 tests/tools/inject_jpeg_exif.py
@related: tests/cases/jpeg.bs, L4-domain/codec/image/jpeg.bs,
          tests/tools/jpeg_enc_ref.py, tests/probe/jpeg_enc_dump.bs
"""
import os
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'L4-domain/codec/image/jpeg.bs')
BASE = os.path.join(ROOT, 'tests/data/jpeg_inject_base.bs')
GATE = os.path.join(ROOT, 'tests/cases/jpeg.bs')
GBASE = os.path.join(ROOT, 'tests/data/jpeg_gate_inject_base.bs')
GATE_TIMEOUT = 600

INJECTIONS = [
    # ① APP1 段长字段少 1 ⇒ 读侧按段长跳段时会错开一字节，整条段流失真
    ('enc_len_field_off_by_one',
     "    j_w16(out, 34)",
     "    j_w16(out, 33)",
     ['exifrt.']),

    # ② ★本轮**真的犯过**的那条：大端只排了「字内两字节」，字间恒先低字
    #   ⇒ IFD0 偏移 8 写成 0x00080000。只有 `.otag` 那格红，`twin`（自洽那半）照绿。
    ('enc_be_word_order',
     "fn j_w_exu32(out: HubSlice, v: I32, be: I32):\n"
     "    # ★高低**字**的先后也要跟字节序：只把「字内两字节」按序排、字间恒先低字，\n"
     "    #   大端下会把偏移 8 写成 0x00080000 = 524288（2026-10-16 落盘第一版就是这么坏的，\n"
     "    #   bug.md §222）。小端先低字是对的，大端必须先高字。\n"
     "    when be != 0:\n"
     "        j_w_exu16(out, (v >> 16) & 0xFFFF, be)\n"
     "        j_w_exu16(out, v & 0xFFFF, be)\n"
     "    else:\n"
     "        j_w_exu16(out, v & 0xFFFF, be)\n"
     "        j_w_exu16(out, (v >> 16) & 0xFFFF, be)\n"
     "    return",
     "fn j_w_exu32(out: HubSlice, v: I32, be: I32):\n"
     "    j_w_exu16(out, v & 0xFFFF, be)\n"
     "    j_w_exu16(out, (v >> 16) & 0xFFFF, be)\n"
     "    return",
     ['exifrt.be6']),

    # ③ `Exif\0\0` 签名少一个 NUL ⇒ 两个解析器都不再认这是 Exif
    ('enc_sig_missing_nul',
     "    slice_wbyte(out, 0x66)  # f\n    slice_wbyte(out, 0x00)\n    slice_wbyte(out, 0x00)\n",
     "    slice_wbyte(out, 0x66)  # f\n    slice_wbyte(out, 0x00)\n",
     ['exifrt.']),

    # ④ 开关判据放开 ⇒ `j_enc_orient=0` 也写一张值为 0 的 Orientation
    #   （位流仍合法、主图照解，只有「整段不写」那条反面证人能作证）
    ('enc_knob_allows_zero',
     "    when orient < 1 || orient > 8:",
     "    when orient < 0 || orient > 8:",
     ['exifrt.o0']),

    # ⑤ SHORT 单值必须落在 4 字节值域的**头两字节**；写到高两字节 ⇒ 按 SHORT 读回 0
    ('enc_value_in_high_bytes',
     "    j_w_exu16(out, orient, be)\n    j_w_exu16(out, 0, be)",
     "    j_w_exu16(out, 0, be)\n    j_w_exu16(out, orient, be)",
     ['exifrt.']),

    # ⑥ 退回到 §222 之前的基线编码器（一个 APP1 都不写）
    ('enc_baseline_no_write',
     "    #   放在最前对两端解析器都最省事）。\n    j_w_exif_orient(out, j_enc_orient, j_enc_exif_be)",
     "    #   放在最前对两端解析器都最省事）。\n    j_w_exif_orient(out, 0, j_enc_exif_be)",
     ['exifrt.']),

    # ⑦ 解码端**不按 EXIF 转正** ⇒ 夹具那 11 张（金标 = Pillow `exif_transpose`）
    #   与 §215 那 9 张同时红 —— 这一条是「入库字节」那半的证人。
    #   ★期望格从 `exif_o` 扩到 `exif_`：实测 `exif_le6.jpg.*` 五格同样红（小端那一支
    #   也是走同一条转正机器），列窄了会把「红了但非期望格」当成信号误读。
    # ★模式必须**唯一**（工具要求 count==1）：§234 的无损渲染器 `j_render_ll`
    #   复制了同一段「EXIF 方向归一」，于是「when j_dec_autorot == 0 ...」这一行
    #   在源里出现**两次** ⇒ 第一版注入因此被判「模式未命中」而**静默跳过**
    #   （账面上 9 条、实际只跑了 8 条）。这里把 DCT 渲染路径的**上一行注释**
    #   一起带上，使模式重新唯一；改的仍然是同一处语义（关掉自动转正）。
    ('dec_no_autorot',
     "    # \u4e0a\u8272\u4ecd\u5728**\u6e90**\u5750\u6807 (x2,y) \u4e0a\u505a\uff0c\u53ea\u6709\u843d\u7b14\u5750\u6807\u6539 \u2014\u2014 \u8f6c\u7f6e\u662f\u53cc\u5c04\uff0c\u9010\u683c\u5199\u6ee1\u4e0d\u91cd\u53e0\u3002\n"
     "    let o: I32 = j_xg(x, X_EXIF)\n"
     "    when j_dec_autorot == 0 || o < 2 || o > 8:\n        o = 1",
     "    # \u4e0a\u8272\u4ecd\u5728**\u6e90**\u5750\u6807 (x2,y) \u4e0a\u505a\uff0c\u53ea\u6709\u843d\u7b14\u5750\u6807\u6539 \u2014\u2014 \u8f6c\u7f6e\u662f\u53cc\u5c04\uff0c\u9010\u683c\u5199\u6ee1\u4e0d\u91cd\u53e0\u3002\n"
     "    let o: I32 = j_xg(x, X_EXIF)\n"
     "    when 1 != 0:\n        o = 1",
     ['exif_', 'encx_']),

    # ⑧ 方向上界放到 9 ⇒ 「非法方向当 0」那条边界判线红（几何侧仍不转，故只有 otag 红）
    ('dec_orient_bound_9',
     "    when v >= 1 && v <= 8:",
     "    when v >= 1 && v <= 9:",
     ['exif_bad']),

    # ⑨ SHORT 的值读错半字节（`e+8` → `e+10`）⇒ 两半同时读出 0 = 无 EXIF
    ('dec_short_wrong_half',
     "                return j_exu16(hub_ptr_add(data, e + 8), be)",
     "                return j_exu16(hub_ptr_add(data, e + 10), be)",
     ['exif_', 'encx_', 'exifrt.']),
]


def run_gate():
    try:
        r = subprocess.run(['./bin/bshost', os.path.relpath(GATE, ROOT), '--run'], cwd=ROOT,
                           capture_output=True, timeout=GATE_TIMEOUT)
    except subprocess.TimeoutExpired:
        return 'kill', []
    out = (r.stdout + r.stderr).decode('utf-8', 'replace')
    if '编译错误' in out or '错误 (' in out:
        return 'compile', []
    red = [l.strip()[:72] for l in out.splitlines() if ' ok=0' in l or l.startswith('!! ')]
    return ('red', red) if (red or r.returncode != 0) else ('ok', red)


def main():
    if open(SRC, encoding='utf-8').read() != open(BASE, encoding='utf-8').read():
        print('!! 基线不一致（源文件被改过而基件未同步）')
        return 2
    if open(GATE, encoding='utf-8').read() != open(GBASE, encoding='utf-8').read():
        print('!! 门禁基件不一致')
        return 2
    st, red = run_gate()
    print('基线自检：状态=%s 红=%d' % (st, len(red)))
    if st != 'ok':
        print('!! 基线不绿：%s' % red[:3])
        return 2

    ok = bad = nomatch = 0
    cur = open(SRC, encoding='utf-8').read()
    try:
        for name, old, new, expect in INJECTIONS:
            if cur.count(old) != 1:
                nomatch += 1
                print('  [模式未命中] %-28s 出现 %d 次' % (name, cur.count(old)))
                continue
            open(SRC, 'w', encoding='utf-8', newline='').write(cur.replace(old, new, 1))
            st, red = run_gate()
            open(SRC, 'w', encoding='utf-8', newline='').write(cur)
            if open(SRC, 'rb').read() != cur.encode('utf-8'):
                print('!! 还原失败：%s 与运行前内存原件字节不一致，立刻停手' % SRC, flush=True)
                raise SystemExit(3)
            if st in ('compile', 'kill'):
                nomatch += 1
                print('  [%s] %s 红=%d' % (st, name, len(red)))
                continue
            hit = [r for r in red if any(e in r for e in expect)]
            if not red:
                bad += 1
                print('  [未变红] %s  ★判据不承重' % name)
            elif not hit:
                bad += 1
                print('  [红了但非期望格] %-22s %s' % (name, red[:3]))
            else:
                ok += 1
                print('  [承重] %-28s 期望格红 %d 条（总红 %d）%s' % (
                    name, len(hit), len(red), red[0] if len(red) <= 3 else ''))
    finally:
        open(SRC, 'w', encoding='utf-8', newline='').write(cur)
        if open(SRC, 'rb').read() != cur.encode('utf-8'):
            print('!! 还原失败：%s 与运行前内存原件字节不一致，立刻停手' % SRC, flush=True)
            raise SystemExit(3)
    print('\n注入 %d 条：承重 %d，不承重 %d，未命中 %d'
          % (len(INJECTIONS), ok, bad, nomatch))
    return 0 if bad == 0 and nomatch == 0 else 1


if __name__ == '__main__':
    raise SystemExit(main())
