#!/usr/bin/env python3
# ================================================================
# 下混期望位型的**自建参照实现**（bug.md §263）
#
# 为什么自己写：本机没有能读「BS.775 下混结果」的第三方库（无 ffmpeg / sox / scipy），
#   而这一族的判据要的是**逐样本位型相等**，容差版证明不了任何事。参照实现按
#   python 的 IEEE 语义逐步算：每次乘法与加法之后都落回 f32（`struct.pack('f')`），
#   与 `hub_audio_downmix_stereo` 里每步都 `as F32` 的写法同一条算术路径。
# ★同时打印「全程 double、只在存回时舍入」的另一种算术路径的位型。两串**不同**就说明
#   「每步舍入 / 末尾舍入」是一件可观测的事，实现必须选一条并写死；两串相同则说明这批
#   取值分辨不出它 —— 那就要换值，而不是假装这条口径无所谓（同值巧合，§261 同族）。
#
# 用法：python3 tests/tools/audio_dmx_ref.py
# ================================================================
import math
import struct


def f32(x: float) -> float:
    return struct.unpack('<f', struct.pack('<f', x))[0]


def bits(x: float) -> int:
    return struct.unpack('<I', struct.pack('<f', x))[0]


# 与 HUB_DMX_MINUS3DB 同一个数：45/64 = 0.703125。**不是** 1/sqrt(2) 的最近 f32 ——
# 本编译器把浮点字面量按 `%f`（六位小数）重新吐出（bootcompiler/compiler.c 的 gen_literal），
# 0.7071067811865475244 会被写成 0.707107，比最近的 f32 偏 +4 ULP（bug.md §263 /
# gap_todo T-COMP-LIT6DIG）。取一个六位小数以内**且二进制有限**的系数，两侧才说同一个数。
C = f32(45.0 / 64.0)
K1 = f32(1.0)                          # 前置左右：增益 1
assert C == 0.703125, "参照实现的系数必须与本仓字面量同位型"


def downmix(cols, stepwise: bool = True):
    """cols: [(位号, 样本值)]，按列序（= 掩码位号升序）累加，与 BS 侧同序。
    stepwise=True：每次加法后落回 f32（`hub_audio_downmix_stereo` 的写法）；
    stepwise=False：累加量留在 double，只在存回时舍入一次（另一种算术路径，用来对照）。"""
    l = 0.0
    r = 0.0
    for bit, v in cols:
        gl, gr = gain(bit)
        if gl != 0.0:
            l = f32(l + f32(v * gl)) if stepwise else (l + v * gl)
        if gr != 0.0:
            r = f32(r + f32(v * gr)) if stepwise else (r + v * gr)
    return (l, r) if stepwise else (f32(l), f32(r))


def gain(bit: int):
    """与 hub_audio_dmx_gain_l / _r 一一对应的系数表（本文件是**参照**，不是被测代码）。"""
    k3 = C
    table = {
        0: (K1, 0.0),      # FL
        1: (0.0, K1),      # FR
        2: (k3, k3),       # FC
        3: (0.0, 0.0),     # LFE 丢弃
        4: (k3, 0.0),      # BL
        5: (0.0, k3),      # BR
        6: (k3, 0.0),      # FLC
        7: (0.0, k3),      # BRC
        8: (k3, 0.0),      # SL
        9: (0.0, k3),      # SR
        10: (k3, 0.0),     # TFL
        11: (k3, k3),      # TFC
        12: (k3, 0.0),     # TBL
        13: (k3, k3),      # TBC
        14: (0.0, k3),     # TBR
    }
    return table.get(bit, (0.0, 0.0))


def h(name, cols, stepwise=True):
    l, r = downmix(cols, stepwise)
    print("%-18s %-9s L=%10d R=%10d   (L==R: %s)" % (
        name, "stepwise" if stepwise else "double", bits(l), bits(r), bits(l) == bits(r)))


if __name__ == "__main__":
    half = f32(0.5)
    print("# C（= HUB_DMX_MINUS3DB = 45/64）= %.17g  bits=%d" % (C, bits(C)))
    # ① 对称 5.1：六列全 0.5（LFE 也 0.5）
    for sw in (True, False):
        h("dmx.s51", [(0, half), (1, half), (2, half), (3, half), (4, half), (5, half)], sw)
    # ② LFE 改成 1.0：应与 ① 一字不差
    for sw in (True, False):
        h("dmx.lfe1", [(0, half), (1, half), (2, half), (3, f32(1.0)), (4, half), (5, half)], sw)
    # ③ 中置单贡献：FC|LFE，只有 FC = 0.5
    for sw in (True, False):
        h("dmx.center", [(2, half), (3, half)], sw)
    # ④ 7.1 的 FLC 单贡献（列序：col6 → 掩码里的第 6 个置位 = 位号 6）
    for sw in (True, False):
        h("dmx.flc", [(6, half)], sw)
    # ⑤ 越过满幅：FL 1.0 + FC 1.0
    for sw in (True, False):
        h("dmx.over", [(0, f32(1.0)), (2, f32(1.0))], sw)
    # ⑥ ★**分辨两条算术路径**的那一组：非二进制有限的三项累加。
    #    ①②③④⑤ 里 45/64 与 2 的幂相乘全程精确 ⇒ 两条路给同一个位型，**分辨不出**；
    #    换成 0.06 / 1.0 / 1.7 之后两条路差 1 ULP，门禁里的 dmx.path.* 才立得住。
    for sw in (True, False):
        h("dmx.path", [(0, f32(0.06)), (2, f32(1.0)), (4, f32(1.7))], sw)
    print("# dmx.mono：单声道 0.25 两口各 0.25  bits=%d" % bits(f32(0.25)))
    print("# 实测结论：本仓门禁 dmx.path.l 交出**stepwise** 那一串 ⇒ 编译器每个 as F32")
    print("#   都真把值落回 f32（不是全程 double 末尾舍入）。参照实现按同一条路算。")
