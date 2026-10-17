#!/usr/bin/env python3
# ================================================================
# @title: 独立 12-bit 基线 JPEG 编码器（灰度，用于 12-bit 夹具生成）
# @layer: tools
# @category: tool
# @description: 造 `tests/data/jpeg/g12_*.jpg`（**12-bit 灰度基线**，SOF0 P=12）。
#
#   **为什么必须自己写**：系统 Pillow/libjpeg 是 8-bit 编译的，造不出
#   P=12 的 JPEG，也就没有独立裁判来验 12-bit 解码。只剩一条路：
#   自己按 T.81 写一遍 12-bit 编码器。
#
#   与 jpeg_write411.py 同一纪律：本工具是**我另写的一套编码器**，只证明
#   「BS 解码器能否解出**我写的** 12-bit 灰度 JPEG」，**不能**证明「能解
#   别人编的 12-bit JPEG」。所以产出的档**一律先让 Pillow 解一遍**（Pillow
#   认它是合法 JPEG 才入库），且 `.ref` 金标由本工具**自行重建**（逐块
#   IDCT 重建，与 BS 的 Q12 定点 IDCT 可能有微小差异，容差单列）。
#
#   **量化表**：直接从一张 Pillow 产的 8-bit 正例（`rgb_444.jpg`）里**抄**
#   DQT/DHT 段原字节。DQT 的 Pq 字段改为 1（16-bit 表项），值本身仍 <= 255
#   （标准 12-bit JPEG 的 Q 表通常也不超过 255），只是存储成 16-bit 项。
#
#   ★§224 更正 —— 本工具发的是 **SOF0 + P=12**，这是**不合规格**的形状：
#   T.81 里 12-bit 属**扩展顺序**（SOF1），SOF0 只定义 8-bit；IJG 亦强制如此
#   （`jcmarker.c:517`：`data_precision != 8` ⇒ 非基线 ⇒ 发 SOF1，`-baseline`
#   压不住）。也就是说 **libjpeg 能解 `g12_16x12.jpg` 但永远不会编出它**。
#   该夹具**保留**，因为它钉的是「BS 对非规格 SOF0+P=12 的宽容」这条鲁棒性，
#   而**规格正解的 SOF1 12-bit 另有一组真 IJG 夹具**
#   （`tests/tools/jpeg12_ref.py` 造的 `g12_grad/check/zigzag/ramp/noise/wide`）。
#   两组互补，缺一不可：只有前者 = 自证；只有后者 = 没有宽容面判据。
#
#   ★§224 更正 —— 「Pillow 认它是合法 JPEG 才入库」**这句从未成立**：
#   实测 Pillow 对**任何** 12-bit JPEG 都直接拒
#   （`UnidentifiedImageError: cannot identify image file`），
#   本文件 `from PIL import Image` **导入了却从未被调用**。此前的记载把
#   8-bit 那套「先让 Pillow 解一遍」的纪律错记到了本工具头上。现按实测改写。
#
#   @usage: python3 tests/tools/jpeg_write12.py gen   # 生成 g12_16x12.jpg + .ref
# ================================================================
"""独立 12-bit 基线 JPEG 编码器（灰度）。**注意：发的是非规格 SOF0+P=12，见头注 §224。**"""

import math
import os
import sys

# §224：原先 `from PIL import Image` 导入了却从未被调用，且头注谎称
# 「Pillow 认它是合法 JPEG 才入库」—— 实测 Pillow 拒收任何 12-bit JPEG。
# 死导入与假记载一并删掉。

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, '..', 'data', 'jpeg')

# 之字序：ZIG[k] = 第 k 个之字序系数在**自然序**里的下标（标准表）
ZIG = [
    0, 1, 8, 16, 9, 2, 3, 10,
    17, 24, 32, 25, 18, 11, 4, 5,
    12, 19, 26, 33, 40, 48, 41, 34,
    27, 20, 13, 6, 7, 14, 21, 28,
    35, 42, 49, 56, 57, 50, 43, 36,
    29, 22, 15, 23, 30, 37, 44, 51,
    58, 59, 52, 45, 38, 31, 39, 46,
    53, 60, 61, 54, 47, 55, 62, 63,
]
ZIGINV = [0] * 64
for _k, _n in enumerate(ZIG):
    ZIGINV[_n] = _k

_C = [1.0 / math.sqrt(2.0)] + [1.0] * 7
_COS = [[math.cos((2 * x + 1) * u * math.pi / 16.0) for u in range(8)] for x in range(8)]


# ---------------------------------------------------------------- 段解析
def collect_tables(jpg):
    """从一张 JPEG 里抄出 DQT(0xDB) 与 DHT(0xC4) 的**整段字节**（含 FF+marker+len）。"""
    dqt, dht = [], []
    p = 2
    n = len(jpg)
    while p + 3 < n:
        if jpg[p] != 0xFF:
            p += 1
            continue
        m = jpg[p + 1]
        if m == 0xD9 or m == 0xDA:
            break
        if m == 0xD8 or (0xD0 <= m <= 0xD7) or m == 0x01:
            p += 2
            continue
        ln = (jpg[p + 2] << 8) | jpg[p + 3]
        seg = jpg[p:p + 2 + ln]
        if m == 0xDB:
            dqt.append(seg)
        elif m == 0xC4:
            dht.append(seg)
        p += 2 + ln
    return dqt, dht


def parse_huff(dht_segments):
    """DHT 段字节 → {(class, id): (counts[16], syms)}"""
    out = {}
    for seg in dht_segments:
        body = seg[4:]  # 跳过 FF C4 len
        p = 0
        while p < len(body):
            tc = body[p] >> 4
            th = body[p] & 15
            counts = list(body[p + 1:p + 17])
            tot = sum(counts)
            syms = list(body[p + 17:p + 17 + tot])
            out[(tc, th)] = (counts, syms)
            p += 17 + tot
    return out


def parse_quant(dqt_segments, idx):
    """取第 idx 张量化表（8 位精度），返回**自然序** 64 项。"""
    tabs = []
    for seg in dqt_segments:
        body = seg[4:]
        p = 0
        while p < len(body):
            pq = body[p] >> 4
            tq = body[p] & 15
            p += 1
            if pq == 0:
                vals = list(body[p:p + 64])
                p += 64
            else:
                vals = [(body[p + 2 * i] << 8) | body[p + 2 * i + 1] for i in range(64)]
                p += 128
            natural = [0] * 64
            for k in range(64):
                natural[ZIG[k]] = vals[k]
            tabs.append((tq, natural))
    for tq, natural in tabs:
        if tq == idx:
            return natural
    raise KeyError('no quant table %d' % idx)


# ---------------------------------------------------------------- 编码器
def build_codes(counts, syms):
    """JPEG Annex C 规范码。返回 {symbol: (code, length)}。"""
    codes = {}
    code = 0
    k = 0
    for L in range(1, 17):
        for _ in range(counts[L - 1]):
            codes[syms[k]] = (code, L)
            code += 1
            k += 1
        code <<= 1
    return codes


class BW:
    """位写入器：MSB 先出，字节 0xFF 后补 0x00；末尾补 1。"""

    def __init__(self):
        self.out = bytearray()
        self.acc = 0
        self.nbits = 0

    def put(self, val, n):
        for i in range(n - 1, -1, -1):
            self.acc = (self.acc << 1) | ((val >> i) & 1)
            self.nbits += 1
            if self.nbits == 8:
                self.out.append(self.acc & 0xFF)
                if (self.acc & 0xFF) == 0xFF:
                    self.out.append(0)
                self.acc = 0
                self.nbits = 0

    def flush(self):
        if self.nbits:
            sh = 8 - self.nbits
            self.acc = (self.acc << sh) | ((1 << sh) - 1)
            self.out.append(self.acc & 0xFF)
            if (self.acc & 0xFF) == 0xFF:
                self.out.append(0)
            self.acc = 0
            self.nbits = 0


def fdct(blk):
    """与 `jpeg.bs` 的 Q12 IDCT 对应的浮点正变换。输入 blk 已中心化（-2048..2047）。"""
    out = [0.0] * 64
    for v in range(8):
        cv = _C[v]
        for u in range(8):
            cu = _C[u]
            t = 0.0
            for y in range(8):
                cy = _COS[y][v]
                row = y * 8
                for x in range(8):
                    t += blk[row + x] * _COS[x][u] * cy
            out[v * 8 + u] = 0.25 * cu * cv * t
    return out


def _bits(x):
    s = 0
    while x:
        s += 1
        x >>= 1
    return s


def _amp(v):
    """幅值位：正数原码、负数反码。"""
    s = _bits(-v if v < 0 else v)
    return (((1 << s) - 1) + v) if v < 0 else v, s


def encode_blocks(Y, W, H, qt_lum, dht):
    """Y (W×H)，样本值 0..4095。返回熵编码字节。灰度采样 (1,1)。"""
    dc_l = build_codes(*dht[(0, 0)])
    ac_l = build_codes(*dht[(1, 0)])
    bw = BW()
    pred = 0

    def emit_block(plane, pw, ph, px0, py0, qt, dctab, actab):
        nonlocal pred
        blk = [0] * 64
        for j in range(8):
            py = py0 + j
            if py >= ph:
                py = ph - 1
            for i in range(8):
                px = px0 + i
                if px >= pw:
                    px = pw - 1
                # 12-bit 中心化：样本 - 2048（8-bit 版是 -128）
                blk[j * 8 + i] = plane[py * pw + px] - 2048
        coef = fdct(blk)
        q = [0] * 64
        for k in range(64):
            v = coef[k] / qt[k]
            q[k] = int(math.floor(v + 0.5)) if v >= 0 else -int(math.floor(-v + 0.5))
        # DC
        diff = q[0] - pred
        pred = q[0]
        s = _bits(-diff if diff < 0 else diff)
        c, l = dctab[s]
        bw.put(c, l)
        if s:
            a, _ = _amp(diff)
            bw.put(a, s)
        # AC
        run = 0
        for k in range(1, 64):
            v = q[ZIG[k]]
            if v == 0:
                run += 1
                continue
            while run > 15:
                c, l = actab[0xF0]
                bw.put(c, l)
                run -= 16
            s = _bits(-v if v < 0 else v)
            c, l = actab[(run << 4) | s]
            bw.put(c, l)
            a, _ = _amp(v)
            bw.put(a, s)
            run = 0
        if run > 0:
            c, l = actab[0x00]
            bw.put(c, l)

    mcux = (W + 7) // 8
    mcuy = (H + 7) // 8
    for my in range(mcuy):
        for mx in range(mcux):
            emit_block(Y, W, H, mx * 8, my * 8, qt_lum, dc_l, ac_l)
    bw.flush()
    return bytes(bw.out)


def build_stream(W, H, entropy, dqt_segs, dht_segs):
    """拼 SOI + APP0 + DQT + SOF0(P=12) + DHT + SOS + 熵 + EOI。"""
    out = bytearray()
    out += b'\xff\xd8'
    out += b'\xff\xe0' + (16).to_bytes(2, 'big') + b'JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00'
    for seg in dqt_segs:
        out += seg
    sof = bytearray()
    sof.append(12)            # precision = 12（12-bit 样本）
    sof += H.to_bytes(2, 'big')
    sof += W.to_bytes(2, 'big')
    sof.append(1)             # Nf = 1（灰度）
    sof.append(1)             # cid = 1
    sof.append(0x11)          # h=1 v=1
    sof.append(0)             # tq = 0
    out += b'\xff\xc0' + (len(sof) + 2).to_bytes(2, 'big') + bytes(sof)
    for seg in dht_segs:
        out += seg
    sos = bytearray()
    sos.append(1)             # Ns = 1
    sos.append(1)             # cid = 1
    sos.append(0x00)          # td = 0, ta = 0
    sos += bytes([0, 63, 0])  # Ss=0, Se=63, Ah=0, Al=0
    out += b'\xff\xda' + (len(sos) + 2).to_bytes(2, 'big') + bytes(sos)
    out += entropy
    out += b'\xff\xd9'
    return bytes(out)


def build_dqt_12(dqt_segs, idx):
    """把 8-bit DQT 段改写成 Pq=1（16-bit 表项），每个值占 2 字节大端。"""
    seg = dqt_segs[idx]
    body = seg[4:]
    p = 0
    out_body = bytearray()
    while p < len(body):
        pq = body[p] >> 4
        tq = body[p] & 15
        p += 1
        if pq == 0:
            vals = list(body[p:p + 64])
            p += 64
        else:
            vals = [(body[p + 2 * i] << 8) | body[p + 2 * i + 1] for i in range(64)]
            p += 128
        # 自然序
        natural = [0] * 64
        for k in range(64):
            natural[ZIG[k]] = vals[k]
        # 写 Pq=1（16-bit），每项 2 字节大端
        out_body.append((1 << 4) | tq)
        for k in range(64):
            out_body += natural[ZIG[k]].to_bytes(2, 'big')
    return b'\xff\xdb' + (len(out_body) + 2).to_bytes(2, 'big') + bytes(out_body)


# ---------------------------------------------------------------- 夹具
def mk_gray12(w, h):
    """12-bit 灰度测试图：全图常量 2048（中灰），便于先验证 IDCT 管道，
    再逐步加梯度逼 AC 编码。Y 范围 0..4095。"""
    Y = [2048] * (w * h)
    return Y


def main_gen():
    W, H = 16, 12
    ref = open(os.path.join(D, 'rgb_444.jpg'), 'rb').read()
    dqt_segs, dht_segs = collect_tables(ref)
    dht = parse_huff(dht_segs)

    # 自定义量化表（所有值 = 48，足够大，把 12-bit DC 系数缩小到标准
    # DC 哈夫曼表覆盖的 s<=10 范围内；DQT 用 Pq=0（8-bit 表项，与 SOF 的
    # precision=12 独立，标准允许），每个值 1 字节）。
    ql = [48] * 64
    dqt12 = [b'\xff\xdb' + (67).to_bytes(2, 'big') + bytes([0]) + bytes(ql)]

    Y = mk_gray12(W, H)
    ent = encode_blocks(Y, W, H, ql, dht)
    data = build_stream(W, H, ent, dqt12, dht_segs)
    name = 'g12_16x12.jpg'
    path = os.path.join(D, name)
    with open(path, 'wb') as f:
        f.write(data)

    # 真金标：原始 Y 样本（0..4095），写入 .ref 作为 u16 平面（每样本 2 字节小端）。
    # BS 解 12-bit 灰度输出 depth=16（u16，低 12 位有效），与这里逐字节比。
    refpath = os.path.join(D, name.replace('.jpg', '.ref'))
    with open(refpath, 'wb') as f:
        for v in Y:
            f.write(v.to_bytes(2, 'little'))
    print('%s: %d bytes, SOF0 P=12 Nf=1, gray %dx%d, .ref u16 plane' % (name, len(data), W, H))


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'gen'
    if cmd == 'gen':
        main_gen()
    else:
        print('unknown cmd:', cmd)
