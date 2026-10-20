#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ================================================================
# @title: 算术编码（SOF9）夹具的**外部裁判**生成器（真 IJG 8-bit 构建）
# @layer: tools
# @category: tool
# @description: 用**真 IJG**（libjpeg-turbo 普通 8-bit 构建，`cjpeg -arithmetic` /
#   `djpeg`）为算术档造夹具与金标。
#
# ★**为什么算术这一族有裁判，而 §223 说没有**（bug.md §230）：
#   §223 的前提「Pillow/libjpeg 只产 SOF0/SOF2，造不出算术档」**查的是发行版
#   二进制**：Ubuntu 的 `libjpeg-turbo8` 是 8-bit 编译、`cjpeg` **没有**
#   `-arithmetic` 开关（`cjpeg.c:307-312` 那段在 `C_ARITH_CODING_SUPPORTED`
#   未定义时整个不编译）。
#   但 libjpeg-turbo 的**普通 8-bit 构建默认就带算术**：
#     · `CMakeLists.txt:189-192` —— `WITH_ARITH_DEC`/`WITH_ARITH_ENC` 默认 TRUE；
#       只有 `WITH_12BIT=1` 才把它们关掉（`:187`）；
#     · `cjpeg -arithmetic` ⇒ `cinfo->arith_code = TRUE` ⇒ 发 **SOF9**。
#   于���「真 IJG 产夹具 + 真 IJG 解金标」这条链对**算术是通的**。
#   （**无损 SOF3/7 与分层 SOF13-15 仍不通** —— libjpeg 压根没有无损编解码器，
#   那一族继续按 §223 记「未收」。）
#
# ★**为什么金标是「djpeg 解回的像素」而不是「原图」**：
#   有损编解码必然有误差，原图不是金标。djpeg 的输出才是「这条码流该解成什么」。
#
#   ---------------------------------------------------------------
#   **重建这把裁判**（普通 8-bit 构建，**不要**加 -DWITH_12BIT=1 —— 那会把
#   WITH_ARITH_ENC/DEC 关掉，CMakeLists.txt:187）：
#
#     $ cmake -S <libjpeg-turbo-src> -B b8 -DENABLE_SHARED=0 -DENABLE_STATIC=1 \
#           -DWITH_JAVA=0 -DCMAKE_BUILD_TYPE=Release
#     $ cmake --build b8 -j"$(nproc)" --target djpeg-static cjpeg-static
#     $ ARITH_BIN=<build-dir> python3 tests/tools/jpeg_arith_ref.py build
#
#   **门禁不依赖本工具**：tests/cases/jpeg.bs 吃的是**已入库**的 .jpg/.ref 字节。
#   本工具只在**重造夹具**时用；但「入库字节的来历必须可重演」是纪律
#   （同 §222「改编码器后必须重跑 dump→referee→金标整条链」）。
#
# @usage: python3 tests/tools/jpeg_arith_ref.py build
# @env:   ARITH_BIN（cjpeg/djpeg 所在目录，默认 /tmp/opencode/jt/b8）
# ================================================================
"""用真 IJG 8-bit cjpeg/djpeg 造算术（SOF9）夹具与金标。"""

import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..', '..')
D = os.path.join(ROOT, 'tests', 'data', 'jpeg')

BIN = os.environ.get('ARITH_BIN', '/tmp/opencode/jt/b8')
CJPEG = os.path.join(BIN, 'cjpeg-static')
DJPEG = os.path.join(BIN, 'djpeg-static')

# 图案：算术档的码流与哈夫曼档**完全不同**（QM-coder），所以图案要能
# 覆盖算术编码器的各种分支：AC 游程、EOB、幅值类别、符号。
def pat_grad(w, h):
    out = []
    for y in range(h):
        for x in range(w):
            out.append(((x * 255) // max(w - 1, 1),
                        (y * 255) // max(h - 1, 1),
                        ((x + y) * 255) // max(w + h - 2, 1)))
    return out


def pat_check(w, h):
    out = []
    for y in range(h):
        for x in range(w):
            v = 255 if ((x // 4 + y // 4) % 2) else 0
            out.append((v, (255 - v), (v // 2)))
    return out


def pat_noise(w, h):
    out = []
    s = 99991
    for _ in range(w * h):
        s = (1103515245 * s + 12345) & 0x7FFFFFFF
        out.append(((s >> 13) & 0xFF, (s >> 17) & 0xFF, (s >> 21) & 0xFF))
    return out


def pat_flat(w, h):
    # 纯常量：AC 全零、只有 DC 差分 —— 专钉「零系数游程 / EOB」那一族分支
    return [(90, 90, 90)] * (w * h)


def pat_gray(w, h):
    return [((x * 255) // max(w - 1, 1),) * 3 for y in range(h) for x in range(w)]


PATTERNS = [
    # ★灰度档：Nf=1，算术码流最简（无上采样、无色度）—— 专钉 DC/AC 条件化本身
    ('arith_gray', 16, 12, pat_gray),
    ('arith_grad', 32, 24, pat_grad),
    ('arith_check', 16, 16, pat_check),
    ('arith_noise', 16, 16, pat_noise),
    ('arith_flat', 16, 12, pat_flat),
]


# ── 渐进算术（SOF10）一族 ──
# 覆盖点与顺序算术那族**不同**：SOF10 有**多道扫描**（DC first / AC first /
# DC refine / AC refine 四种），且**每道扫描前带一个 DAC**（条件化表可以
# 在扫描之间改）。这三张分别钉：灰度单分量（少一道扫描，最简）、
# 4:2:0 彩色（**DC refine + AC refine 都要跑**，色度还要上采样）、
# 纯常量（AC 全零 ⇒ refine 扫描里的「上一道 EOBx 位置」那条分支）。
PROG_PATTERNS = [
    ('arithp_gray', 16, 12, pat_gray),
    ('arithp_grad', 32, 24, pat_grad),
    ('arithp_flat', 16, 12, pat_flat),
]

# ── 带 DRI（重启间隔）的算术档：专钉**算术自己的重启标记**路径 ──
# `cjpeg -arithmetic -restart N` 会写一个 DRI 段，熵数据里每 N 个 MCU 一个 RSTn。
# 算术档的重启与哈夫曼**完全不同**（要复位 QM 的 a/c/ct 与条件化状态），
# 而 §230 的实现里算术档**根本没有重启这一路**（`j_br_restart` 复位的是哈夫曼
# 位读器，对算术码流无效）。这张夹具专钉那一条路。
DRI_PATTERNS = [
    ('arith_rst', 32, 24, pat_grad, 1),
]


def run(cmd):
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError('%s failed rc=%d: %s' % (cmd, r.returncode, r.stderr.decode()[:400]))


def write_ppm(path, w, h, samples):
    with open(path, 'wb') as f:
        f.write(b'P6\n%d %d\n255\n' % (w, h))
        for px in samples:
            f.write(bytes(px))


def read_ppm(path):
    d = open(path, 'rb').read()
    assert d[:2] in (b'P5', b'P6'), d[:2]
    gray = d[:2] == b'P5'
    i = 2
    vals = []
    while len(vals) < 3:
        if d[i] in (10, 32, 9, 13):
            i += 1
            continue
        j = i
        while d[j] not in (10, 32, 9, 13):
            j += 1
        vals.append(int(d[i:j]))
        i = j
    i += 1
    w, h, maxval = vals
    assert maxval == 255, 'djpeg 出了 %d-bit PPM，期望 8-bit' % maxval
    n = w * h * (1 if gray else 3)
    body = d[i:i + n]
    assert len(body) == n, 'PPM 载荷长度不对'
    return w, h, body


def cjpeg_cmd(ppm, jpg, quality, gray, prog=False, restart=0):
    cmd = [CJPEG, '-arithmetic', '-quality', str(quality)]
    if gray:
        cmd.append('-grayscale')
    if prog:
        # ★`-arithmetic` 与 `-progressive` **可以同时给** ⇒ 产 **SOF10（0xCA）**
        # 渐进算术档。两开关在 cjpeg 里是独立的（`cjpeg.c:307-312`）。
        cmd.append('-progressive')
    if restart:
        # `-restart N` ⇒ 写 DRI 段 + 每 N 个 MCU 一个 RSTn（专钉算术的重启路径）
        cmd += ['-restart', str(restart)]
    cmd += ['-outfile', jpg, ppm]
    return cmd


def build_one(name, w, h, fn, quality=90, gray=False, prog=False, restart=0):
    ppm = os.path.join(D, '.%s.ppm' % name)
    jpg = os.path.join(D, '%s.jpg' % name)
    out = os.path.join(D, '.%s.out.ppm' % name)
    ref = os.path.join(D, '%s.ref' % name)

    src = fn(w, h)
    assert len(src) == w * h
    if gray:
        # 单分量 P5（maxval 255）⇒ cjpeg -grayscale 产出 Nf=1 的算术档
        with open(ppm, 'wb') as f:
            f.write(b'P5\n%d %d\n255\n' % (w, h))
            for px in src:
                f.write(bytes([px[0]]))
    else:
        write_ppm(ppm, w, h, src)
    # ★`-arithmetic` 才是算术档；**不加它就是普通哈夫曼档**（两者不可混）
    run(cjpeg_cmd(ppm, jpg, quality, gray, prog, restart))
    run([DJPEG, '-outfile', out, jpg])
    gw, gh, body = read_ppm(out)
    if (gw, gh) != (w, h):
        raise ValueError('IJG 尺寸 %dx%d != %dx%d' % (gw, gh, w, h))
    with open(ref, 'wb') as f:
        f.write(body)
    dev = 0
    nch = 1 if gray else 3
    for i, px in enumerate(src):
        for c in range(nch):
            dev = max(dev, abs(px[c] - body[i * nch + c]))
    os.remove(ppm)
    os.remove(out)
    return os.path.getsize(jpg), dev


def main_build():
    for p in (CJPEG, DJPEG):
        if not os.path.exists(p):
            print('!! 缺真 IJG 算术裁判：%s 不存在' % p)
            print('   构建：cmake -S <libjpeg-turbo-src> -B <build> -DENABLE_SHARED=0 '
                  '-DENABLE_STATIC=1 -DWITH_JAVA=0')
            print('   （**不要**加 -DWITH_12BIT=1 —— 那会把 WITH_ARITH_ENC/DEC 关掉，'
                  '见 CMakeLists.txt:187）')
            return 1
    total = 0
    for name, w, h, fn in PATTERNS:
        sz, dev = build_one(name, w, h, fn, gray=name.endswith('_gray'))
        total += 1
        print('%-14s %2dx%-2d  %4dB   IJG 解回 vs 原图 max|d|=%d' % (name + '.jpg', w, h, sz, dev))
    # ── 渐进算术（SOF10）一族 ──
    for name, w, h, fn in PROG_PATTERNS:
        sz, dev = build_one(name, w, h, fn, gray=name.endswith('_gray'), prog=True)
        total += 1
        print('%-14s %2dx%-2d  %4dB   IJG 解回 vs 原图 max|d|=%d（**渐进算术**）'
              % (name + '.jpg', w, h, sz, dev))
    # ── 带 DRI（重启间隔）的算术档 ──
    for name, w, h, fn, ri in DRI_PATTERNS:
        sz, dev = build_one(name, w, h, fn, restart=ri)
        total += 1
        print('%-14s %2dx%-2d  %4dB   IJG 解回 vs 原图 max|d|=%d（**带 DRI，重启间隔 %d**）'
              % (name + '.jpg', w, h, sz, dev, ri))
    print('\n共 %d 张算术夹具，金标 %d 份（.ref = djpeg 解回的裸 RGB 字节）' % (total, total))
    return 0


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'build'
    sys.exit(main_build() if cmd == 'build' else 1)
