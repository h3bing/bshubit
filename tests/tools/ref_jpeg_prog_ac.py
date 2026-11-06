#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
JPEG 渐进 AC 精化扫描的**独立参考实现**（诊断用，不是判据）。

它**不复用本仓任何 .bs 代码**：自带 DHT 表构造、位读取器、之字序与 A.3.3 的
AC 精化循环。用途是在 bug.md §132.3 的「EOBn 游程」诊断里充当**第三方裁判** ——
判据是「BS 消费 22 字节 vs 本实现 124~129 字节 vs 真实熵 186 字节」，
本实现是三方读数里唯一独立于被验对象的那一方。

**它本身不是门禁**：它没有与金标逐字节比对的机制，只用于定位。
用法: python3 tests/tools/ref_jpeg_prog_ac.py [jpg路径] [扫描熵数据起始偏移]
默认样本 tests/data/jpeg/prog_ac.jpg（该文件是**诊断样本**，不在 run.sh 门禁内）。

只用本文件里的位读取器与 DHT 表，自带之字序与 A.3.3 的 AC 精化循环。
需要正确的块系数状态；本实现跑两种假设（全零 / 全非零）取消费字节数的上下界。
"""
import os, sys

# 默认样本路径按**本脚本自身位置**反推（tests/tools/ 上三级），不写死绝对路径。
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PATH = sys.argv[1] if len(sys.argv) > 1 else \
    os.path.join(ROOT, 'tests/data/jpeg/prog_ac.jpg')
START = int(sys.argv[2]) if len(sys.argv) > 2 else 1056

d = open(PATH, 'rb').read()

tables = {}
i = 2
while i < len(d) - 1:
    if d[i] != 0xFF:
        i += 1
        continue
    m = d[i + 1]
    if m == 0xD9:
        break
    if m == 0xC4:
        n = (d[i + 2] << 8) | d[i + 3]
        seg = d[i + 4:i + 2 + n]
        p = 0
        while p < len(seg):
            tc_th = seg[p]; p += 1
            counts = list(seg[p:p + 16]); p += 16
            total = sum(counts)
            syms = seg[p:p + total]; p += total
            code = 0; k = 0; lut = {}
            for l in range(1, 17):
                for _ in range(counts[l - 1]):
                    lut[(l, code)] = syms[k]; k += 1; code += 1
                code <<= 1
            tables[(tc_th >> 4, tc_th & 15)] = lut
    i += 2

ZIG = [0, 1, 8, 16, 9, 2, 3, 10, 17, 24, 32, 25, 18, 11, 4, 5,
       12, 19, 26, 33, 40, 48, 41, 34, 27, 20, 13, 6, 7, 14, 21, 28,
       35, 42, 49, 56, 57, 50, 43, 36, 29, 22, 15, 23, 30, 37, 44, 51,
       58, 59, 52, 45, 38, 31, 39, 46, 53, 60, 61, 54, 47, 55, 62, 63]


class BR:
    def __init__(s, data, pos):
        s.d = data; s.p = pos; s.b = 0; s.c = 0; s.eof = False

    def bit(s):
        if s.c == 0:
            if s.p >= len(s.d):
                s.eof = True; return 0
            b = s.d[s.p]; s.p += 1
            if b == 0xFF:
                nx = s.d[s.p] if s.p < len(s.d) else 0
                if nx == 0x00:
                    s.p += 1
                else:
                    s.eof = True; return 0
            s.b = b; s.c = 8
        s.c -= 1
        return (s.b >> s.c) & 1

    def bits(s, k):
        v = 0
        for _ in range(k):
            v = (v << 1) | s.bit()
        return v

    def hdec(s, lut):
        code = 0
        for l in range(1, 17):
            code = (code << 1) | s.bit()
            if (l, code) in lut:
                return lut[(l, code)]
        return -1

    def recv(s, sss):
        v = s.bits(sss)
        if v < (1 << (sss - 1)):
            v -= (1 << sss) - 1
        return v


def run(blk_init, label):
    br = BR(d, START)
    blk = list(blk_init)
    p1 = 1; m1 = -1; al = 1
    ss, se = 1, 63
    eob = 0
    lut = tables[(1, 0)]
    marks = []
    for bi in range(16):
        before = br.p - (br.c // 8 if br.c else 0)
        if eob > 0:
            for k in range(ss, se + 1):
                if blk[ZIG[k]] != 0:
                    br.bit()
            eob -= 1
            marks.append((bi, 'EOB', br.p - before))
            continue
        k = ss
        while k <= se:
            rs = br.hdec(lut)
            if rs < 0:
                marks.append((bi, 'ERR', br.p - before)); break
            r = rs >> 4; sz = rs & 15
            if sz == 0 and r != 15:
                eob = (1 << r) - 1
                marks.append((bi, 'EOBstart r=%d' % r, br.p - before)); break
            # 规范 A.3.3：走 r 个零；遇到非零吃校正位
            need = r
            tgt = None
            while True:
                if k > se:
                    break
                nat = ZIG[k]
                if blk[nat] != 0:
                    v = br.bit()
                    if v and (blk[nat] & p1) == 0:
                        blk[nat] += p1 if blk[nat] >= 0 else m1
                    k += 1
                    continue
                if need == 0:
                    tgt = k
                    break
                need -= 1
                k += 1
            if tgt is None:
                break
            nat2 = ZIG[tgt]
            if sz != 0:
                if br.bit():
                    blk[nat2] = br.recv(sz) << al
                else:
                    blk[nat2] = 0
            else:
                br.bit()
            k = tgt + 1
        marks.append((bi, 'N', br.p - before))
    print('=== %s ===' % label)
    print('最终消费 %d 字节（起始 %d）' % (br.p - START, START))
    for m in marks:
        print(m)
    return br.p - START


a = run([0] * 64, '全零块（AC 全空）')
b = run([1] * 64, '全非零块（每格都要校正位）')
print()
print('BS 实测消费: 22 字节')
print('界: %d ~ %d' % (min(a, b), max(a, b)))