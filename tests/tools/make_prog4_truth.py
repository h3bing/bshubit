#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""四扫描渐进灰度夹具（T-IMG-04 遗留收口）。
扫描脚本：DC 首扫 Al=1 → AC 首扫 Al=1 → DC 精化 Ah=1 Al=0 → AC 精化 Ah=1 Al=0。
DC 精化 = 每块发 1 个原始校正位（不经哈夫曼），照 jcphuff.c 转写。
真值系数已知（.coef 零容差），Pillow 两道闸复用 save_checked。
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_prog_truth import (seg, BitWriter, huff_min, category, mag_bits,
                             ZIG, save_checked, _save_coef, _pt_first,
                             encode_ac_refine)

def make_prog4_gray(coefs, W, H, al_first=1, al_ref=0):
    bw, bh = (W + 7) // 8, (H + 7) // 8
    nb = bw * bh
    dc1_need = {0}
    prev = 0
    for i in range(nb):
        hi = coefs[i][0] >> al_first
        dc1_need.add(category(hi - prev))
        prev = hi
    dcb, dcv, dcc = huff_min(dc1_need)
    ac1_need = {0x00, 0xF0}
    for i in range(nb):
        run = 0
        for z in range(1, 64):
            got = _pt_first(coefs[i][ZIG[z]], al_first)
            if got is None:
                run += 1
                continue
            while run >= 16:
                ac1_need.add(0xF0)
                run -= 16
            ac1_need.add((run << 4) | got[0])
            run = 0
        if run > 0:
            ac1_need.add(0x00)
    ac1b, ac1v, ac1c = huff_min(ac1_need)
    seen = []
    def _collect(sym):
        seen.append(sym)
        return (0, 0)
    encode_ac_refine([list(c) for c in coefs], 1, 63, al_ref, _collect)
    ac2_need = set(seen)
    ac2_need.add(0xF0)
    ac2b, ac2v, ac2c = huff_min(ac2_need)
    out = bytearray(b"\xff\xd8")
    out += seg(0xDB, bytes([0x00]) + bytes([1] * 64))
    out += seg(0xC4, bytes([0x00]) + bytes(dcb) + bytes(dcv))
    out += seg(0xC4, bytes([0x10]) + bytes(ac1b) + bytes(ac1v))
    out += seg(0xC4, bytes([0x11]) + bytes(ac2b) + bytes(ac2v))
    out += seg(0xC2, bytes([8]) + H.to_bytes(2, "big") + W.to_bytes(2, "big") +
               bytes([1, 1, 0x11, 0]))
    out += seg(0xDA, bytes([1, 1, 0x00, 0, 0, al_first & 0x0F]))
    w = BitWriter()
    prev = 0
    for i in range(nb):
        hi = coefs[i][0] >> al_first
        diff = hi - prev
        prev = hi
        c = category(diff)
        code, ln = dcc[c]
        w.put(code, ln)
        if c:
            w.put(mag_bits(diff, c), c)
    out += w.flush()
    out += seg(0xDA, bytes([1, 1, 0x00, 1, 63, al_first & 0x0F]))
    w = BitWriter()
    for i in range(nb):
        run = 0
        for z in range(1, 64):
            got = _pt_first(coefs[i][ZIG[z]], al_first)
            if got is None:
                run += 1
                continue
            while run >= 16:
                code, ln = ac1c[0xF0]
                w.put(code, ln)
                run -= 16
            nbits, emitv = got
            code, ln = ac1c[(run << 4) | nbits]
            w.put(code, ln)
            w.put(emitv, nbits)
            run = 0
        if run > 0:
            code, ln = ac1c[0x00]
            w.put(code, ln)
    out += w.flush()
    out += seg(0xDA, bytes([1, 1, 0x00, 0, 0, ((al_first << 4) | al_ref) & 0xFF]))
    w = BitWriter()
    bits = []
    for i in range(nb):
        b = (coefs[i][0] >> al_ref) & 1
        bits.append(b)
        w.put(b, 1)
    out += w.flush()
    out += seg(0xDA, bytes([1, 1, 0x01, 1, 63, ((al_first << 4) | al_ref) & 0xFF]))
    w = BitWriter()
    encode_ac_refine([list(c) for c in coefs], 1, 63, al_ref,
                     lambda s: ac2c[s], w)
    out += w.flush()
    out += b"\xff\xd9"
    print("DC 精化位分布（0 个数 / 1 个数）: %d / %d" % (bits.count(0), bits.count(1)))
    return bytes(out)

def main():
    coefs = []
    for i in range(16):
        b = [0] * 64
        b[0] = 40 + i * 7
        if i % 2:
            b[ZIG[1]] = -41
        else:
            b[ZIG[1]] = 41
        if i % 3:
            b[ZIG[8]] = 37
        else:
            b[ZIG[8]] = -37
        b[ZIG[63]] = 43 if (i % 2 == 0) else -43
        coefs.append(b)
    d = make_prog4_gray(coefs, 32, 32)
    save_checked("truth_prog4.jpg", d, coefs)
    _save_coef("truth_prog4", 32, 32, coefs)
    print("truth_prog4.jpg %d 字节 已入库（四道扫描：DC首扫Al=1/AC首扫Al=1/DC精化/AC精化）" % len(d))

if __name__ == "__main__":
    main()
