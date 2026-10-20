#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""算术解码（QM-coder）探针：把 jpeg.bs 里那套算法用 Python 重写一遍，
与**真 IJG 算术解码器**的金标对拍。

用途：BS 侧调试 QM-coder 极难（错一步只表现为「解出来是噪声」且不报错），
所以先用**同一套算法**在 Python 里跑通、逐步对照 IJG 的解码输出，
确认「算法理解」无误之后，再回头查 BS 那边的**转写**差异。
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, '..', 'data', 'jpeg')

# IJG jaricom.c 的 jpeg_aritab（压法：(Qe<<16)|(NM<<8)|(SW<<7)|NL）
ARITAB = None
TRACE = False


def load_aritab():
    global ARITAB
    import re
    src = '/tmp/opencode/jt/libjpeg-turbo-2.1.2/jaricom.c'
    if not os.path.exists(src):
        # 从 BS 侧那份表反解：BS 存的是压好的整数
        bs = open(os.path.join(HERE, '..', '..', 'L4-domain', 'codec', 'image', 'jpeg.bs'),
                  encoding='utf-8').read()
        vals = [int(m) for m in re.findall(
            r'ptr_write_i32\(hub_ptr_add\(t, (\d+)\), (\d+)\)', bs)]
        vals = [v for _, v in [(0, 0)]]
        return None
    txt = open(src, encoding='utf-8', errors='replace').read()
    rows = []
    for m in re.finditer(r'V\(\s*(\d+)\s*,\s*0x([0-9a-fA-F]+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)', txt):
        i, qe, nl, nm, sw = m.groups()
        # ★**必须按原索引排序**：本探针第一版把 (qe,nl,nm,sw) 直接 append 后
        # rows.sort()，那是**按 Qe 值排**的 —— 整张表被打乱，症状是
        # 「解出来是噪声且不报错」，最难查的一类。
        rows.append((int(i), (int(qe, 16) << 16) | (int(nm) << 8) | (int(sw) << 7) | int(nl)))
    rows.sort(key=lambda r: r[0])
    rows = [p for _, p in rows]
    ARITAB = rows
    return rows


def s64(v):
    """转成**有符号** 64 位（IJG 的 JLONG 是有符号的！）。
    本探针第一版把中间值掩成无符号 64 位，于是 `temp = a - qe` 为负时
    `c >= temp` 的比较方向整个反过来 ⇒ 解出噪声且不报错。
    本仓 BS 侧用的是**有符号 I64**，天然没有这个问题。"""
    v &= 0xFFFFFFFFFFFFFFFF
    return v - (1 << 64) if v >= (1 << 63) else v


class Arith:
    """QM 解码器：与 IJG jdarith.c 的 arith_decode 同构。"""

    def __init__(self, data, pos):
        self.data = data
        self.pos = pos
        self.a = 0
        self.c = 0
        self.ct = -16          # IJG: force reading 2 initial bytes to fill C
        self.hit = False

    def get_byte(self):
        if self.hit:
            return 0
        if self.pos >= len(self.data):
            self.hit = True
            return 0
        b = self.data[self.pos]
        self.pos += 1
        if b == 0xFF:
            b2 = 0xFF
            eof = False
            while b2 == 0xFF:
                if self.pos >= len(self.data):
                    self.hit = True
                    eof = True
                    b2 = 0
                    break
                b2 = self.data[self.pos]
                self.pos += 1
            if eof:
                b = 0
            elif b2 == 0:
                b = 0xFF
            else:
                self.hit = True
                b = 0
        return b

    ntrace = 100000

    def dec(self, arr, idx):
        """arr[idx] 是状态字节（IJG 的 *st）。**idx 是指针下标**：
        IJG 的 `st += 3` 是**指针前进**，不是「状态值 + 3」—— 本探针第一版
        就错在这里（把状态值当成了下标）。"""
        st = [arr[idx]]
        while self.a < 0x8000:
            self.ct -= 1
            if self.ct < 0:
                d = self.get_byte()
                self.c = s64((self.c << 8) | d)
                self.ct += 8
                if self.ct < 0:
                    self.ct += 1
                    if self.ct == 0:
                        self.a = 0x8000
            self.a = s64(self.a << 1)
        sv = st[0]
        # ★必须照 IJG 的解包：nl = packed & 0xFF（**含 SW 在第 7 位**）、
        #   nm = (packed>>8)&0xFF、qe = packed>>16。本探针第一版存的是
        #   **拆开**的 (qe,nl,nm,sw) 却按「打包值」解包 ⇒ **丢了 Switch_MPS 位**
        #   ⇒ 状态机走错、整条流解成噪声。本仓 BS 侧存的是**打包值**、
        #   解包与 IJG 同构，那边是对的。
        packed = ARITAB[sv & 0x7F]
        qe = (packed >> 16) & 0xFFFF
        nl = packed & 0xFF
        nm = (packed >> 8) & 0xFF
        temp = s64(self.a - qe)
        self.a = temp
        temp = s64(temp << self.ct)
        if self.c >= temp:
            self.c = s64(self.c - temp)
            if self.a < qe:
                self.a = qe
                st[0] = ((sv & 0x80) ^ nm) & 0xFF
            else:
                self.a = qe
                st[0] = ((sv & 0x80) ^ nl) & 0xFF
                sv ^= 0x80
        elif self.a < 0x8000:
            if self.a < qe:
                st[0] = ((sv & 0x80) ^ nl) & 0xFF
                sv ^= 0x80
            else:
                st[0] = ((sv & 0x80) ^ nm) & 0xFF
        arr[idx] = st[0]
        if TRACE and self.ntrace > 0:
            self.ntrace -= 1
            print('  P dec sv=%d qe=%d nl=%d nm=%d -> %d a=%d c=%d ct=%d'
                  % (sv, qe, nl, nm, sv >> 7,
                     (self.a & 0xFFFFFFFFFFFFFFFF) - (1 << 64) if self.a & 0x8000000000000000 else self.a & 0xFFFFFFFFFFFFFFFF,
                     (self.c & 0xFFFFFFFFFFFFFFFF) - (1 << 64) if self.c & 0x8000000000000000 else self.c & 0xFFFFFFFFFFFFFFFF,
                     self.ct))
        return sv >> 7


def parse(path):
    d = open(path, 'rb').read()
    p = 2
    qt = {}
    dht = {}
    sof = None
    sos = None
    while p < len(d):
        if d[p] != 0xFF:
            p += 1
            continue
        m = d[p + 1]
        p += 2
        if m in (0xD8,) or 0xD0 <= m <= 0xD7 or m == 0x01:
            continue
        if m == 0xD9:
            break
        ln = (d[p] << 8) | d[p + 1]
        seg = d[p + 2:p + ln]
        if m == 0xDB:
            i = 0
            while i < len(seg):
                pq = seg[i] >> 4
                tq = seg[i] & 15
                i += 1
                if pq == 0:
                    vals = seg[i:i + 64]
                    i += 64
                else:
                    vals = [(seg[i + 2 * k] << 8) | seg[i + 2 * k + 1] for k in range(64)]
                    i += 128
                # ★DQT 里的值是**之字序**，而系数是**自然序** ⇒ 必须去之字。
                #   本探针第一版没去（直接 nat[k] = vals[k]）⇒ IDCT 用的表整个错位，
                #   症状是「每个像素都差几千」——与 QM 解码无关。
                nat = [0] * 64
                for k, v in enumerate(vals):
                    nat[ZIG[k]] = v
                qt[tq] = nat
        elif m == 0xC4:
            i = 0
            while i < len(seg):
                tc = seg[i] >> 4
                th = seg[i] & 15
                counts = seg[i + 1:i + 17]
                tot = sum(counts)
                syms = seg[i + 17:i + 17 + tot]
                dht[(tc, th)] = (counts, syms)
                i += 17 + tot
        elif 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
            sof = (m, seg)
        elif m == 0xDA:
            sos = (seg, p + ln)
            break
        p += ln
    return d, qt, dht, sof, sos


ZIG = [0, 1, 8, 16, 9, 2, 3, 10, 17, 24, 32, 25, 18, 11, 4, 5,
       12, 19, 26, 33, 40, 48, 41, 34, 27, 20, 13, 6, 7, 14, 21, 28,
       35, 42, 49, 56, 57, 50, 43, 36, 29, 22, 15, 23, 30, 37, 44, 51,
       58, 59, 52, 45, 38, 31, 39, 46, 53, 60, 61, 54, 47, 55, 62, 63]


CENTER = 128


def decode_gray_arith(path):
    d, qt, dht, sof, sos = parse(path)
    m, seg = sof
    prec = seg[0]
    h = (seg[1] << 8) | seg[2]
    w = (seg[3] << 8) | seg[4]
    nf = seg[5]
    comps = []
    for c in range(nf):
        o = 6 + c * 3
        comps.append((seg[o], seg[o + 1] >> 4, seg[o + 1] & 15, seg[o + 2]))
    sseg, estart = sos
    ns = sseg[0]
    scomps = []
    for c in range(ns):
        scomps.append((sseg[1 + 2 * c], sseg[2 + 2 * c] >> 4, sseg[2 + 2 * c] & 15))
    ss, se, ahal = sseg[1 + 2 * ns], sseg[2 + 2 * ns], sseg[3 + 2 * ns]
    ah, al = ahal >> 4, ahal & 15

    ar = Arith(d, estart)
    dcst = [bytearray(64) for _ in range(16)]
    acst = [bytearray(256) for _ in range(16)]
    fixed = bytearray(4)
    fixed[0] = 113
    dcc = [0] * 4
    last = [0] * 4
    qtab = qt[comps[0][3]]
    dcno = scomps[0][1]
    acno = scomps[0][2]

    mcux = (w + 7) // 8
    mcuy = (h + 7) // 8
    blocks = []
    for my in range(mcuy):
        for mx in range(mcux):
            blk = [0] * 64
            # DC（IJG jdarith.c:decode_mcu_DC_first，st 是**指针**）
            d = dcst[dcno]
            if ar.dec(d, dcc[0]) == 0:
                dcc[0] = 0
            else:
                sign = ar.dec(d, dcc[0] + 1)
                s2 = dcc[0] + 2 + sign
                mm = ar.dec(d, s2)
                if mm != 0:
                    s3 = 20
                    while ar.dec(d, s3):
                        mm <<= 1
                        if mm == 0x8000:
                            raise ValueError('DC 幅值溢出')
                        s3 += 1
                    s2 = s3
                if mm > 1:
                    dcc[0] = 12 + sign * 4
                else:
                    dcc[0] = 4 + sign * 4
                v = mm
                s4 = s2 + 14
                m2 = mm
                while True:
                    m2 >>= 1
                    if m2 == 0:
                        break
                    if ar.dec(d, s4):
                        v |= m2
                v += 1
                if sign:
                    v = -v
                last[0] = (last[0] + v) & 0xFFFF
                if TRACE:
                    print('  P DC: m=%d sign=%d v=%d dcc=%d' % (mm, sign, v, dcc[0]))
            # ★DC 是**有符号 16 位**（IJG: (*block)[0] = (JCOEF)last_dc_val，
            #   JCOEF 是 short）。不符号扩展就会把 -183 当成 65353 喂进 IDCT。
            dcv = last[0] & 0xFFFF
            if dcv >= 0x8000:
                dcv -= 0x10000
            blk[0] = dcv
            if DCONLY:
                blocks.append(blk)
                break
            # AC
            k = 1
            while k <= se:
                a = acst[acno]
                so = 3 * (k - 1)          # st 指针：每系数 3 格
                if ar.dec(a, so):
                    break                  # EOB
                while True:
                    if ar.dec(a, so + 1):
                        break
                    so += 3               # ★指针前进（不是「状态值 + 3」）
                    k += 1
                    if k > se:
                        raise ValueError('AC 频谱溢出')
                sign = ar.dec(fixed, 0)
                so += 2
                mm = ar.dec(a, so)
                if mm != 0:
                    if ar.dec(a, so):
                        mm <<= 1
                        base = 189 if k <= 5 else 217
                        so = base
                        while ar.dec(a, so):
                            mm <<= 1
                            if mm == 0x8000:
                                raise ValueError('AC 幅值溢出')
                            so += 1
                v = mm
                s4 = so + 14
                m2 = mm
                while True:
                    m2 >>= 1
                    if m2 == 0:
                        break
                    if ar.dec(a, s4):
                        v |= m2
                v += 1
                if sign:
                    v = -v
                blk[ZIG[k]] = v
                k += 1
            blocks.append(blk)
            if TRACE and len(blocks) <= 3:
                print('  block %d DC=%d' % (len(blocks)-1, blk[0]))
    return w, h, blocks, qtab


def idct(blk, qtab, center=128):
    # 浮点 IDCT：与 jpeg.bs 的 Q12 定点略有差，够用来判「算法对不对」
    import math
    C = [1 / math.sqrt(2)] + [1.0] * 7
    COS = [[math.cos((2 * x + 1) * u * math.pi / 16) for u in range(8)] for x in range(8)]
    coef = [0] * 64
    for k in range(64):
        coef[k] = blk[k] * qtab[k]
    out = [0] * 64
    for y in range(8):
        for x in range(8):
            s = 0.0
            for u in range(8):
                for v in range(8):
                    s += C[u] * C[v] * coef[v * 8 + u] * COS[x][u] * COS[y][v]
            # ★居中量随精度变：8-bit 是 128、12-bit 是 2048。本探针第一版
            #   写死 2048（那是 12-bit 的值）⇒ 8-bit 档整图差 1920。
            out[y * 8 + x] = 0.25 * s + CENTER
    return out


def main():
    load_aritab()
    if ARITAB is None:
        print('!! 拿不到 aritab')
        return 1
    global TRACE
    name = sys.argv[1] if len(sys.argv) > 1 else 'arith_flat'
    if len(sys.argv) > 2:
        TRACE = True
    globals()['DCONLY'] = len(sys.argv) > 2 and sys.argv[2] == 'dconly'
    path = os.path.join(D, name + '.jpg')
    w, h, blocks, qtab = decode_gray_arith(path)
    # ★按**光栅序**铺像素：块序（by,bx）≠ 图像行序，直接 append 会把
    #   「块0 的 8 行」当成「图像前 8 行」⇒ 与金标整体错位。
    #   本探针第一版就这么错的，症状是「右半幅与左半幅一模一样」。
    px = [0] * (w * h)
    for by in range((h + 7) // 8):
        for bx in range((w + 7) // 8):
            blk = blocks[by * ((w + 7) // 8) + bx]
            plane = idct(blk, qtab)
            for y in range(8):
                for x in range(8):
                    oy, ox = by * 8 + y, bx * 8 + x
                    if oy < h and ox < w:
                        v = int(round(plane[y * 8 + x]))
                        px[oy * w + ox] = max(0, min(4095, v))
    raw = open(os.path.join(D, name + '.ref'), 'rb').read()
    if len(raw) == w * h * 2:
        gold = list(struct.unpack('<%dH' % (w * h), raw))
    else:                       # 8-bit 灰度金标
        gold = list(raw)
    d = [abs(a - b) for a, b in zip(px, gold)]
    print('%s: %dx%d  max|d|=%d  ndiff=%d' % (name, w, h, max(d) if d else 0, sum(1 for x in d if x)))
    if d and max(d) <= 8:
        print('  ✓ Python 侧算法与 IJG 金标一致 ⇒ 算法理解无误，问题在 BS 转写')
    return 0


if __name__ == '__main__':
    sys.exit(main())
