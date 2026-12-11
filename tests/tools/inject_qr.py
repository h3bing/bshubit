#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
反向注入：把二维码编码的**一处**语义改坏，验证 `tests/cases/qr.bs` 的判线确实承重。

五个源文件（一案多源，先例 inject_aiff.py）：
  · `L4-domain/codec/barcode/qr.bs` —— 点阵、放置、掩码、惩罚、交织；
  · `L4-domain/codec/barcode/qr_tables.bs` —— 表、GF、RS、BCH、容量、几何谓词；
  · `L4-domain/codec/barcode/barcode_err.bs` —— 负码段（改在**码本身**上，
    不是改在判断上：把 QR_ERR_VER 合成 QR_ERR_ARG 之后「拒了」这件事照旧成立，
    只有**拒的是哪一条**变了 —— §137 要的正是这一类）。
  · `L4-domain/codec/barcode/qr_render.bs` —— 出图腿（暗亮 / 静区 / 字宽 / 入参界）；
    ★它塌的红集**按出口分开**（栅格三格、ASCII 一格、容器与读回各一格），这份「不
    互相牵连」本身就是三条腿各自独立的证据 —— 与编码侧那十二条的**级联**红集对照着看。
  · `tests/cases/qr.bs` —— 门禁本体（GBASE）。

规矩与 inject_aiff.py 同一套：一条注入只破坏一处语义；模式必须**恰好一次**
命中；红集必须**恰好等于**登记集（族外新红算失败）；`expect == []` 是**声明式缺口**
—— 注入必须不红，红了要求复核。

★这一族的判据形状值得先看一眼：48 份夹具比的是**逐模块**与**逐码字**，
所以「总数对得上但落点错了」这一整类缺陷看得见（qr_place 的守卫若问错了坐标，
放置的比特数**一个不多一个不少**，只有逐格比对能拆开它）。而 `capA`/`gfA`/`bchA`
只回**一个聚合数**，它们的红是「有一格不合格」而不是「第几格」—— 定位靠注入，
不靠打印。

★★第一轮探针量出**门禁自己**两处不分辨，都已补在案体里（不是把注入改成承重）：
  · `mask_select_takes_first` 原先**全绿** —— 选择金标只有 ISO 那个例子
    （HELLO WORLD v1-M），它的 argmin 恰好是 0，于是「总是取 0 号」与「取 argmin」
    在那一张图上不可区分。现在 pen.bin 钉五份载荷（argmin = {0,7,6,1,2}，写盘前
    由生成器 die 保证互不相同且含非零、且无并列分数）⇒ 这一条红四格。
  · `err_ver_collapses_to_arg`（把 `const QR_ERR_VER` 改成 -94 = QR_ERR_ARG）原先
    也**全绿** —— 案体里拒档比的是**名字**，改了常量的**值**时 `rc` 与 `want`
    两侧同时变，逐格读数照样相等（整份 stdout 比对会红，但注入工具只看 ok=0 行）。
    现在补 `set_err` 一格：六个负码两两不同且都落在 -94..-99 ⇒「一条码一个意思」
    第一次有运行时判据，而不是只写在 barcode_err.bs 的注释里。
  · `block_pos_off_by_one` 登记为**等价变异**（expect=[]）：`qr_block_pos` 里
    `gi > b1` 换成 `gi >= b1` 时，`gi == b1` 那支加的是 `gi - b1 == 0`，
    两条分支算出**同一个偏移** ⇒ 全绿是正确答案，不是覆盖缺口。

★★★出图腿（⑲–㉓）量出**案体自己**少了一格：`render_dark_light_swapped` 把暗亮两个
常量对调，`.png` 那四格**纹丝不动** —— 案体的 PNG 格只读容器（签名 + IHDR 的大端
宽高），反相不改尺寸，容器照旧合格。像素证据原本只挂在**外部**那条腿上（Pillow
读回，agree=8），外部一缺席就变成没测。于是在 rd_leg 补 ④b：把 qr_render_png 的字节
**交回 png_decode** 逐字节比原平面（`.pngdec`）。补完的读数不是「四格都红」而是
`.png` 绿 / `.pngdec` 红 —— 两格红集**不同**恰恰是「容器 ↔ 读回」两条判据的凭据；
若合并成一格，这一类缺陷就又只有一个裁判了（§209/§232 的同一条教训：只动元数据
或只动像素的缺陷，各自只被一个裁判看见）。

@usage: python3 tests/tools/inject_qr.py --probe
@usage: python3 tests/tools/inject_qr.py
@related: tests/cases/qr.bs, L4-domain/codec/barcode/qr.bs, L4-domain/codec/barcode/qr_tables.bs, L4-domain/codec/barcode/barcode_err.bs, L4-domain/codec/barcode/qr_render.bs, tests/tools/make_qr_fixtures.py, tests/tools/qr_png_ref.py
"""
import atexit
import os
import signal
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'L4-domain/codec/barcode/qr.bs')
BASE = os.path.join(ROOT, 'tests/data/qr_inject_base.bs')
SRC2 = os.path.join(ROOT, 'L4-domain/codec/barcode/qr_tables.bs')
BASE2 = os.path.join(ROOT, 'tests/data/qr_tables_inject_base.bs')
SRC3 = os.path.join(ROOT, 'L4-domain/codec/barcode/barcode_err.bs')
BASE3 = os.path.join(ROOT, 'tests/data/barcode_err_inject_base.bs')
SRC4 = os.path.join(ROOT, 'L4-domain/codec/barcode/qr_render.bs')
BASE4 = os.path.join(ROOT, 'tests/data/qr_render_inject_base.bs')
GATE = os.path.join(ROOT, 'tests/cases/qr.bs')
GBASE = os.path.join(ROOT, 'tests/data/qr_gate_base.bs')

CRASH = '!crash'

# 出图腿的红是**级联**而不是族外新红：rd_leg 用 qr_encode_ex 现场编码再渲染，
# 所以编码侧任何一处落位/码字缺陷都会连带把灰度/ASCII/PGM/PNG 面比歪。
# 登记时只点名**受影响的夹具**（rdV01./rdP03./rdV07./rdV40. 四个前缀之一组），
# 精确到「哪一张图」而不细到「哪一格」—— 哪一格的精度留给 ⑲–㉑ 那三条出图注入，
# 它们量的是**腿与腿各自独立**（暗亮互换只塌栅格、字宽只塌 ASCII）。
# 每条的夹具集是 --probe 实测出来的，不是推的：例如 align_near_radius_1 只塌
# 三张（rdV01 那张的校正图形位置恰好在半径改动之外），写成四张就是**假精确**。
def RD(*fx):
    return ['%s.' % f for f in fx]



INJECTIONS = [
    # ① zigzag 的守卫问**没要写的那一格**（开发时实测的真缺陷：v1 差 46 个模块、
    #    v40 差 6612 个，而落点总数与余数位**分毫不动**）
    ('zigzag_guard_asks_vert',
     "                when qrt_function_at(ver, side, x, y) == QRT_F_DATA:",
     "                when qrt_function_at(ver, side, x, vert) == QRT_F_DATA:",
     ['penA', 'b_v', 'm_v', 'iso_', 'url_', 'k_mask', 'p_mask'] + RD('rdV01','rdP03','rdV07','rdV40'), None),

    # ② 规则 3 的图样多两个零位（1011101 → 1001100）：金标 pen.bin/syn.bin 的分数变了
    ('pen3_pattern_widened',
     "        when s == 1 || s == 5:\n            want = 0",
     "        when s == 1 || s == 2 || s == 5 || s == 6:\n            want = 0",
     ['penA', 'synA'], None),

    # ③ 掩码 3 的式子写成 x%3：只有掩码 3 被钉进夹具的那些格子受影响
    ('mask3_formula_wrong',
     "        return (x + y) % 3 == 0",
     "        return x % 3 == 0",
     ['penA', 'b_v01M', 'b_v40Q', 'url_byte', 'k_mask3', 'p_mask3'] + RD('rdP03'), None),

    # ④ 补位字节 0xEC/0x11 的交替反相：只在**需要补位**的载荷上露形
    ('pad_pair_swapped',
     "        when (pad - nb) % 2 == 0:\n            pv = QRT_PAD1",
     "        when (pad - nb) % 2 == 0:\n            pv = QRT_PAD2",
     ['penA', 'm_v', 'iso_', 'url_', 'k_mask', 'p_mask'] + RD('rdP03'), None),

    # ⑤ 分块起点：`gi > b1` 收成 `gi >= b1` ⇒ 长块少算一格偏移，交织从此错位
    ('block_pos_off_by_one',
     "    let pos: I32 = gi * d1\n    when gi > b1:",
     "    let pos: I32 = gi * d1\n    when gi >= b1:",
     [], None),

    # ⑥ 格式信息按位序反着写（15 位全反）：点阵的功能区整圈变花
    ('format_bits_reversed',
     "        when i >= 15:\n            break\n        let v: I32 = (bits >> i) & 1",
     "        when i >= 15:\n            break\n        let v: I32 = (bits >> (14 - i)) & 1",
     ['penA', 'b_v', 'm_v', 'iso_', 'url_', 'k_mask', 'p_mask'] + RD('rdV01','rdP03','rdV07','rdV40'), None),

    # ⑦ 版本信息在 v<7 也画：那 18×2 格在小版本上是**数据格**，画上去就覆盖码字
    ('version_drawn_below_7',
     "fn qr_draw_version(mat: Ptr, side: I32, ver: I32) -> I32:\n    when ver < 7:",
     "fn qr_draw_version(mat: Ptr, side: I32, ver: I32) -> I32:\n    when ver < 1:",
     ['penA', 'b_v01', 'm_v', 'iso_', 'url_', 'k_mask', 'p_mask'] + RD('rdV01','rdP03'), None),

    # ⑧ 字符集守卫撤掉：声明数字却含字母 ⇒ 不再拒，而是按数字表编出**另一个**载荷
    ('charset_guard_dropped',
     "    when !qr_charset_ok(data, len, mode):\n        return QR_ERR_MODE",
     "    when 1 == 0:\n        return QR_ERR_MODE",
     ['rejA'], None),

    # ⑨ 掩码**选择**退化成「永远取 0 号」：钉住掩码的夹具不受影响，只有 argmin 那格看得见
    ('mask_select_takes_first',
     "            when bestsc < 0 || sc < bestsc:\n                bestsc = sc\n                best = m",
     "            when bestsc < 0:\n                bestsc = sc\n                best = m",
     ['penA'], None),

    # ⑩ GF 乘法约简用 254：log 表照样互逆，只有乘法出来的积错 ⇒ RS 校验码字全错
    ('gf_reduce_mod_254',
     "    let s: I32 = qrt_gf_log(a) + qrt_gf_log(b)\n    when s >= 255:\n        s = s - 255",
     "    let s: I32 = qrt_gf_log(a) + qrt_gf_log(b)\n    when s >= 254:\n        s = s - 254",
     ['gfA', 'genA', 'penA', 'b_v', 'm_v', 'iso_', 'url_', 'k_mask', 'p_mask'] + RD('rdV01','rdP03','rdV07','rdV40'), SRC2),

    # ⑪ 格式信息不异或 0x5412：BCH 自检仍绿（掩码在 BCH 之外），点阵与金标不同
    ('fmt_xor_dropped',
     "    return qrt_bch_fmt_raw(data5) ^ QRT_FMT_XOR",
     "    return qrt_bch_fmt_raw(data5)",
     ['bchA', 'bchF', 'penA', 'b_v', 'm_v', 'iso_', 'url_', 'k_mask', 'p_mask'] + RD('rdV01','rdP03','rdV07','rdV40'), SRC2),

    # ⑫ 计数位宽的版本界从 9 挪到 10：v10 那一档的 cci 差 2 位 ⇒ 选版与容量同时错
    ('cci_boundary_at_10',
     "    when mode == QRT_MODE_NUMERIC:\n        when ver <= 9:\n            return 10",
     "    when mode == QRT_MODE_NUMERIC:\n        when ver <= 10:\n            return 10",
     ['selV'], SRC2),

    # ⑬ 纠错档位 L 与 M 互换：格式信息里的 2 位档符读成另一档
    ('ecl_bits_lm_swapped',
     "    when ecl == QRT_ECL_L:\n        return 1\n    when ecl == QRT_ECL_M:\n        return 0",
     "    when ecl == QRT_ECL_L:\n        return 0\n    when ecl == QRT_ECL_M:\n        return 1",
     ['bchA', 'bchF', 'penA', 'b_v', 'm_v', 'iso_', 'k_mask', 'p_mask', 'set_ecl'] + RD('rdV01','rdP03'), SRC2),

    # ⑭ 那个固定的暗模块挪一行（(8, side-8) → (8, side-7)）：几何谓词与画图同时改，
    #     所以**空闲模块数不变** —— 只有逐模块比对分得开
    ('dark_module_moved',
     "    when x == 8 && y == side - 8:\n        return QRT_F_ONE",
     "    when x == 8 && y == side - 7:\n        return QRT_F_ONE",
     ['capA', 'penA', 'geoA', 'b_v', 'm_v', 'iso_', 'url_', 'k_mask', 'p_mask'] + RD('rdV01','rdP03','rdV07','rdV40'), SRC2),

    # ⑮ 格式信息落点不再避开定时线 6 号位：两格被 INFO 占住 ⇒ 数据格少两格
    ('format_cell_overlaps_timing',
     "    when x == 8 && y <= 8 && y != 6:",
     "    when x == 8 && y <= 8:",
     ['penA', 'b_v', 'm_v', 'iso_', 'url_', 'k_mask', 'p_mask'] + RD('rdV01','rdP03','rdV07','rdV40'), SRC2),

    # ⑯ 校正图形的感应半径从 ±2 收到 ±1：5×5 变成 3×3
    ('align_near_radius_1',
     "        when v >= c - 2 && v <= c + 2:",
     "        when v >= c - 1 && v <= c + 1:",
     ['capA', 'penA', 'geoA', 'b_v', 'm_v', 'iso_', 'url_', 'k_mask', 'p_mask'] + RD('rdP03','rdV07','rdV40'), SRC2),

    # ⑰ 自动模式判别不认数字：所有纯数字载荷编成字节模式（图照样能扫，载荷字节数变了）
    ('mode_of_drops_numeric',
     "    when len > 0 && all_num:\n        return QRT_MODE_NUMERIC",
     "    when len > 0 && all_num:\n        return QRT_MODE_BYTE",
     ['penA2', 'm_v1num', 'm_v2num', 'm_v3num', 'iso_num'], SRC2),

    # ⑱ 越界版本与「参数残缺」合成同一个码（★改在**码**上而不是改在判断上）
    ('err_ver_collapses_to_arg',
     "const QR_ERR_VER = -95",
     "const QR_ERR_VER = -94",
     ['set_err'], SRC3),

    # ------------------------------------------------------------------
    # ⑲–㉑ 出图腿（`qr_render.bs`，SRC4）。三条**红集互不相同**不是巧合，而是
    #   三条腿各自独立的证据：改**像素值**只塌灰度/PGM/PNG（ASCII 用 35/32 两个
    #   字符，不碰这两个常量）；改**静区**只塌三条非零 quiet 的图（rdV07 的 quiet
    #   恰为 0 ⇒ 它**天然不红**，见下）；改**字宽**只塌 ASCII。
    # ------------------------------------------------------------------

    # ⑲ 暗亮互换（把两个常量对调）：8 条红 = 4 张 × (.gray + .pgm)，**PNG 那四格不红**。
    #     ★这不是漏网，是这一族**判据形状**的读数：案体的 PNG 格比的是**容器说了什么**
    #     （签名 + IHDR 的 13 字节与大端宽高/位深/色型），像素反相不改尺寸 ⇒ 容器照旧
    #     合格。「BS 写出去的 PNG 别人读得动、读回来像素对得上」归**外部裁判那条腿**
    #     （tests/probe/qr_png_dump.bs + tests/tools/qr_png_ref.py，Pillow 读回逐字节），
    #     它已在场：agree=8 silent=0 missing=0。而案体的 ④b（png_decode 读回）把这件事
    #     接了进来：`.png` 四格**照旧绿**（容器不判像素），`.pngdec` 四格**红** ——
    #     两格的红集不同正是「容器 ↔ 读回」是两条判据的读数。栅格与文本也是两段代码：
    #     ASCII 用 35/32 两个字符、不碰这两个常量 ⇒ 四张 ASCII **一格不红**。
    ('render_dark_light_swapped',
     "const QR_RENDER_DARK = 0\nconst QR_RENDER_LIGHT = 255",
     "const QR_RENDER_DARK = 255\nconst QR_RENDER_LIGHT = 0",
     ['rdV01.gray', 'rdV01.pgm', 'rdV01.pngdec',
      'rdP03.gray', 'rdP03.pgm', 'rdP03.pngdec',
      'rdV07.gray', 'rdV07.pgm', 'rdV07.pngdec',
      'rdV40.gray', 'rdV40.pgm', 'rdV40.pngdec'], SRC4),

    # ⑳ 静区不进边长：`(side + 2·quiet)·scale` 少加一项 ⇒ 图**变小**，
    #     于是灰度那格的「宽/高/行距 == n」与逐字节同时塌。
    #     ★rdV07 不红是**正确行为**不是漏网：它那张的 quiet 恰为 0，
    #       「加了 0」与「不加」算出同一个数 —— 夹具取值刻意留了一张同值档，
    #       与 aiff 那族 a24_mono 率恰为 44100 是同一类「同值巧合」的活样本。
    #       ★注意红的是 gray/pgm/png/pngdec **四格**：边长一变，IHDR 的大端宽高跟着变，
    #         所以容器那一格这次也红 —— 它与 ⑲ 的「容器绿、读回红」是两种形状。
    ('render_quiet_zone_dropped',
     "    return (side + 2 * quiet) * scale",
     "    return side * scale",
     ['rdV01.gray', 'rdV01.pgm', 'rdV01.png', 'rdV01.pngdec',
      'rdP03.gray', 'rdP03.pgm', 'rdP03.png', 'rdP03.pngdec',
      'rdV40.gray', 'rdV40.pgm', 'rdV40.png', 'rdV40.pngdec'], SRC4),

    # ㉑ ASCII 一模块一字符（终端字符宽高比≈2:1 这条**排版依据**被抹掉）：
    #     只有四张 ASCII 格红 —— 栅格与静区都不动。
    ('render_ascii_one_char_per_module',
     "    let wide: I32 = rows * 2",
     "    let wide: I32 = rows",
     ['rdV01.ascii', 'rdP03.ascii', 'rdV07.ascii', 'rdV40.ascii'], SRC4),

    # ㉒ scale 上界撤掉（只留 <1）：出图入参那一格钉的是「越界必须是空图/空串」，
    #     而 rrArg 里就有 `qr_render_pgm(c, 4097, 0)` 与 `MAX_SCALE + 1` 两次调用 ⇒
    #     这一条**承重**（对照 aiff 那族的 ext_rate_upper_clamp：那边夹具集没那片
    #     领土，所以是声明式缺口；这边领土是当场构造的，所以是红）。
    ('render_scale_upper_bound_absent',
     "    when scale < 1 || scale > QR_RENDER_MAX_SCALE:",
     "    when scale < 1:",
     ['rrArg'], SRC4),

    # ㉓ ASCII 总量上界撤掉（守卫恒不成立，不是恒成立 —— 写成恒成立会把「返回空串」
    #     变成新的破坏，量出来的就不是这条守卫的缺席了）。
    #     ★登记为**声明式缺口**（expect=[]）：夹具集里最大的一张是 177+2·4=185 行，
    #       rows·(wide+1) = 68,635，离 4,000,000 还差两个数量级 ⇒ 量不出来是
    #       **夹具集的领土**，不是判据缺席。与 aiff 那族的 ext_rate_upper_clamp 同族。
    ('render_ascii_cap_absent',
     "    when rows * (wide + 1) > QR_RENDER_ASCII_MAX_CHARS:\n        return qr_render_empty()",
     "    when rows * (wide + 1) < 0:\n        return qr_render_empty()",
     [], SRC4),
]

PAIRS = [(SRC, BASE), (SRC2, BASE2), (SRC3, BASE3), (SRC4, BASE4)]
BAKS = {}


def _restore():
    for path, data in BAKS.items():
        with open(path, 'wb') as f:
            f.write(data)
    BAKS.clear()


def _on_signal(signum, frame):
    _restore()
    sys.exit(130)


def run_gate(timeout=300):
    try:
        r = subprocess.run(['./bin/bshost', GATE, '--run'], cwd=ROOT,
                           capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 'crash', []
    out = (r.stdout + r.stderr).decode('utf-8', 'replace')
    if '编译错误' in out or '错误 (' in out:
        return 'compile', []
    red = [l.strip()[:90] for l in out.splitlines() if ' ok=0' in l]
    if r.returncode != 0 and not red:
        return 'crash', []
    return ('red', red) if red else ('ok', red)


def main():
    probe = '--probe' in sys.argv
    atexit.register(_restore)
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        try:
            signal.signal(sig, _on_signal)
        except (ValueError, OSError):
            pass
    for path, base in PAIRS:
        if not os.path.exists(base):
            print('!! 缺基线件 %s' % base)
            return 2
        if open(path, encoding='utf-8').read() != open(base, encoding='utf-8').read():
            print('!! 基线不一致（%s 被改过而基件未同步）' % os.path.basename(path))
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
    cur = {}
    for path, _ in PAIRS:
        cur[path] = open(path, encoding='utf-8').read()
        BAKS[path] = cur[path].encode('utf-8')
    cur[GATE] = open(GATE, encoding='utf-8').read()
    BAKS[GATE] = cur[GATE].encode('utf-8')
    try:
        for name, old, new, expect, target in INJECTIONS:
            path = target or SRC
            if cur[path].count(old) != 1:
                nomatch += 1
                print('  [模式未命中] %-28s 出现 %d 次' % (name, cur[path].count(old)))
                continue
            # §421：写盘必须 newline=''（Windows 文本模式否则会把 \n 翻成 \r\n）
            open(path, 'w', encoding='utf-8', newline='').write(cur[path].replace(old, new, 1))
            st, red = run_gate()
            open(path, 'w', encoding='utf-8', newline='').write(cur[path])
            if st == 'compile':
                nomatch += 1
                print('  [%s] %-28s 红=%d' % (st, name, len(red)))
                continue
            if st == 'crash':
                if CRASH in expect:
                    ok += 1
                    print('  [承重·崩溃] %-26s 进程**没活到打完判线**' % name)
                elif probe:
                    print('  [探测·崩溃] %-26s 进程死掉（期望集请填 %r）' % (name, CRASH))
                else:
                    bad += 1
                    print('  [崩溃未登记] %-24s' % name)
                continue
            if probe:
                print('  [探测] %-28s 总红 %d 条' % (name, len(red)))
                for r in red[:60]:
                    print('        %s' % r)
                continue
            if expect == []:
                if red:
                    bad += 1
                    print('  [声明缺口被打破] %-14s 红=%d %s' % (name, len(red), red[:3]))
                else:
                    ok += 1
                    print('  [声明缺口] %-28s 全绿（照实记名，不假装承重）' % name)
                continue
            hit = [r for r in red if any(e in r for e in expect)]
            extra = [r for r in red if not any(e in r for e in expect)]
            if not red:
                bad += 1
                print('  [未变红] %s  ★这一格不承重' % name)
            elif not hit:
                bad += 1
                print('  [红了但非期望格] %-18s %s' % (name, red[:3]))
            elif extra:
                bad += 1
                print('  [族外新红] %-18s %s' % (name, extra[:3]))
            else:
                ok += 1
                print('  [承重] %-28s 期望格红 %d 条（总红 %d）'
                      % (name, len(hit), len(red)))
    finally:
        _restore()
    if probe:
        return 0
    print('\n注入 %d 条：承重/缺口 %d，不承重 %d，未命中 %d'
          % (len(INJECTIONS), ok, bad, nomatch))
    return 0 if bad == 0 and nomatch == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
