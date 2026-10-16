#!/usr/bin/env python3
# ================================================================
# @title: 独立 4:1:1 基线 JPEG 编码器（夹具生成 + libjpeg 4× 上采样反推）
# @layer: tools
# @category: tool
# @description: 造 `tests/data/jpeg/rgb_411.jpg`（真 4:1:1：Y 采样 0x41 = h=4,v=1）。
#
#   **为什么必须自己写**（而不是用 Pillow）：Pillow 的高层 `subsampling=`
#   只认 0/1/2（4:4:4 / 4:2:2 / 4:2:0），传 `'4:1:1'` 会被**静默映射成 4:2:0**
#   （实测 samp=0x22）—— 也就是说 Pillow 造不出真 4:1:1。仓里也没有 `cjpeg`，
#   `libjpeg.so.8` 有但没装 `jpeglib.h`。于是只剩一条路：**自己按 T.81 写一遍**。
#
#   与 `make_prog_truth.py` 同一纪律：本工具是**我另写的一套编码器**，只证明
#   「BS 解码器能否解出**我写的** 4:1:1」，**不能**证明「能解 libjpeg 编的」。
#   所以产出的档**一律先让 Pillow 解一遍**（`Pillow 认它是合法 JPEG` 才入库），
#   且 `.ref` 金标就是 **Pillow（libjpeg）解回的裸像素** —— 判据仍是
#   「BS 对 libjpeg」，不是「BS 对我」。
#
#   **量化表来源**：直接从一张 Pillow 产的正例（`rgb_444.jpg`）里**抄** DQT/DHT
#   段原字节 —— 表是标准的，抄出来最省事也最不容易错。探针模式另用全 1 表
#   （见下），好把「量化损失」这一维从读数里摘掉，只剩上采样滤波。
#
#   **上采样倍数 4 是关键未知量**：`jpeg_ref_pixels.upsample_triangle` 只把
#   fx∈{1,2} 做对（libjpeg 的 h2v1/h2v2 fancy），fx>2 走的是**最近邻**
#   —— 本工具 `probe` 实测：**这恰好就是** libjpeg 的行为（libjpeg 对 4:1:1 走
#   `int_upsample`，那是**复制**不是三角）。读数（全 1 量化表，逐格比 B 通道）：
#     · 4:2:2（h_expand=2）：fancy 三角 maxΔB=**0**，最近邻 2（自校准：探针可信）；
#     · 4:1:1（h_expand=4）：**复制 maxΔB=0**，线性插值 5，对称三角 4。
#   ⇒ 倍数 >2 的上采样必须写成**复制**；写成三角会与 libjpeg 差出整条色带
#     （BS 的 `j_up_hrow` 原先 >2 时只落 1 格，也是错的）。
#
# @related: L4-domain/codec/image/jpeg.bs, tests/tools/make_jpeg_fixtures.py,
#   tests/tools/jpeg_ref_pixels.py
# @ai_keywords: JPEG, 4:1:1, 采样因子, 上采样, int_upsample, 夹具, 独立编码器
# @usage: python3 tests/tools/jpeg_write411.py gen      # 生成 rgb_411.jpg + .ref
#         python3 tests/tools/jpeg_write411.py probe     # 反推 libjpeg 4× 上采样
# @complexity: medium
# ================================================================
"""独立 4:1:1 基线 JPEG 编码器。"""

import io
import os
import sys

from PIL import Image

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

# 反查：NAT[n] = 自然序下标 n 对应的之字序位置
ZIGINV = [0] * 64
for _k, _n in enumerate(ZIG):
    ZIGINV[_n] = _k

_C = [1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0]  # 占位，见 fdct
import math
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
    # 每段可能含多张表；按顺序展开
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
    """与 `jpeg_ref_pixels.idct` **同约定**：1/4·C(u)C(v)·ΣΣ f·cos·cos。"""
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
    """幅值位：正数原码、负数反码（(1<<s)-1+v）。"""
    s = _bits(-v if v < 0 else v)
    return (((1 << s) - 1) + v) if v < 0 else v, s


def rgb_to_ycbcr(r, g, b):
    """libjpeg `jccolor.c` 的定点正变换（含 +ONE_HALF 舍入、Cb/Cr +128）。"""
    y = (19595 * r + 38470 * g + 7471 * b + 32768) >> 16
    cb = ((-11059 * r - 21709 * g + 32768 * b + 32768) >> 16) + 128
    cr = ((32768 * r - 27439 * g - 5329 * b + 32768) >> 16) + 128
    return y, cb, cr


def encode_blocks(Y, Cb, Cr, W, H, qt_lum, qt_chr, dht, HMAX=4, VMAX=1):
    """Y (W×H)、Cb/Cr (CW×CH)，全部已是 0..255 样本值。
    返回熵编码字节。色度采样固定 (1,1)；Y 采样 (HMAX,VMAX)。"""
    HC, VC = 1, 1
    CW = (W * HC + HMAX - 1) // HMAX
    CH = (H * VC + VMAX - 1) // VMAX
    mcux = (W + 8 * HMAX - 1) // (8 * HMAX)
    mcuy = (H + 8 * VMAX - 1) // (8 * VMAX)
    dc_l = build_codes(*dht[(0, 0)])
    ac_l = build_codes(*dht[(1, 0)])
    dc_c = build_codes(*dht[(0, 1)])
    ac_c = build_codes(*dht[(1, 1)])
    bw = BW()
    pred = [0, 0, 0]

    def emit_block(plane, pw, ph, px0, py0, qt, dctab, actab, ci):
        blk = [0] * 64
        for j in range(8):
            py = py0 + j
            if py >= ph:
                py = ph - 1
            for i in range(8):
                px = px0 + i
                if px >= pw:
                    px = pw - 1
                blk[j * 8 + i] = plane[py * pw + px] - 128
        coef = fdct(blk)
        q = [0] * 64
        for k in range(64):
            v = coef[k] / qt[k]
            q[k] = int(math.floor(v + 0.5)) if v >= 0 else -int(math.floor(-v + 0.5))
        # DC
        diff = q[0] - pred[ci]
        pred[ci] = q[0]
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

    for my in range(mcuy):
        for mx in range(mcux):
            for vy in range(VMAX):
                for hx in range(HMAX):  # HMAX×VMAX 个 Y 块
                    emit_block(Y, W, H, mx * 8 * HMAX + hx * 8, my * 8 * VMAX + vy * 8,
                               qt_lum, dc_l, ac_l, 0)
            for vy in range(VC):
                for hx in range(HC):
                    emit_block(Cb, CW, CH, mx * 8 * HC + hx * 8, my * 8 * VC + vy * 8,
                               qt_chr, dc_c, ac_c, 1)
                    emit_block(Cr, CW, CH, mx * 8 * HC + hx * 8, my * 8 * VC + vy * 8,
                               qt_chr, dc_c, ac_c, 2)
    bw.flush()
    return bytes(bw.out)


def build_stream(W, H, entropy, dqt_segs, dht_segs, yhv=0x41):
    """拼 SOI + APP0 + DQT + SOF0 + DHT + SOS + 熵 + EOI。yhv = Y 采样字节。"""
    out = bytearray()
    out += b'\xff\xd8'
    out += b'\xff\xe0' + (16).to_bytes(2, 'big') + b'JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00'
    for seg in dqt_segs:
        out += seg
    sof = bytearray()
    sof.append(8)
    sof += H.to_bytes(2, 'big')
    sof += W.to_bytes(2, 'big')
    sof.append(3)
    for cid, hv, tq in ((1, yhv, 0), (2, 0x11, 1), (3, 0x11, 1)):
        sof.append(cid)
        sof.append(hv)
        sof.append(tq)
    out += b'\xff\xc0' + (len(sof) + 2).to_bytes(2, 'big') + bytes(sof)
    for seg in dht_segs:
        out += seg
    sos = bytearray()
    sos.append(3)
    for cid, tdta in ((1, 0x00), (2, 0x11), (3, 0x11)):
        sos.append(cid)
        sos.append(tdta)
    sos += bytes([0, 63, 0])
    out += b'\xff\xda' + (len(sos) + 2).to_bytes(2, 'big') + bytes(sos)
    out += entropy
    out += b'\xff\xd9'
    return bytes(out)


def downsample_411(plane, W, H):
    """色度 4×1 盒平均 → CW×H（CW=ceil(W/4)）。边缘外按重复取样。"""
    CW = (W + 3) // 4
    out = [0] * (CW * H)
    for y in range(H):
        for cx in range(CW):
            acc = 0
            for s in range(4):
                x = cx * 4 + s
                if x >= W:
                    x = W - 1
                acc += plane[y * W + x]
            out[y * CW + cx] = (acc + 2) // 4
    return out


def encode_rgb411(rgb, W, H, qt_lum, qt_chr, dqt_segs, dht_segs, dht):
    """RGB 字节（W*H*3）→ 4:1:1 基线 JPEG 字节。"""
    Y = [0] * (W * H)
    Cb = [0] * (W * H)
    Cr = [0] * (W * H)
    for i in range(W * H):
        r, g, b = rgb[i * 3], rgb[i * 3 + 1], rgb[i * 3 + 2]
        y, cb, cr = rgb_to_ycbcr(r, g, b)
        Y[i] = y
        Cb[i] = cb
        Cr[i] = cr
    CbD = downsample_411(Cb, W, H)
    CrD = downsample_411(Cr, W, H)
    ent = encode_blocks(Y, CbD, CrD, W, H, qt_lum, qt_chr, dht)
    return build_stream(W, H, ent, dqt_segs, dht_segs)


# ---------------------------------------------------------------- 夹具
def mk_image(W, H):
    """32×16；亮度平滑渐变，**色度按 8×8 色度块取常量**（每块覆盖 32×8 像素）。

    色度按块取常量这条**不是省事，是判据设计**（同 `make_jpeg_fixtures.py`）：
    libjpeg 对 4:1:1 走 `int_upsample`（**复制**），BS 也走复制；只要色度在块内恒定，
    两种滤波**在数学上给同一个结果**，容差就只剩 IDCT 定点舍入那 ±1 ——
    门禁才钉得住 4:1:1 的**几何**（MCU 划分 / 块序 / DC 预测），而不是滤波细节。
    """
    im = Image.new('RGB', (W, H))
    px = im.load()
    # 色度：按 4×1 源块取常量（每个 8×8 色度块 = 32×8 像素区）
    for y in range(H):
        for x in range(W):
            cb = 96 + ((x // 32) * 40 + (y // 8) * 20) % 64
            cr = 160 - ((x // 32) * 30 + (y // 8) * 15) % 64
            # 亮度渐变：让 AC 上桌、逼出 DC 预测跨块
            yy = 90 + (x * 3 + y * 5) % 60
            r = yy + ((91881 * (cr - 128) + 32768) >> 16)
            g = yy - ((22554 * (cb - 128) + 46802 * (cr - 128) + 32768) >> 16)
            b = yy + ((116130 * (cb - 128) + 32768) >> 16)
            px[x, y] = (max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b)))
    return im


def main_gen():
    ref = open(os.path.join(D, 'rgb_444.jpg'), 'rb').read()
    dqt_segs, dht_segs = collect_tables(ref)
    dht = parse_huff(dht_segs)
    ql = parse_quant(dqt_segs, 0)
    qc = parse_quant(dqt_segs, 1)
    W, H = 32, 16
    im = mk_image(W, H)
    data = encode_rgb411(im.tobytes(), W, H, ql, qc, dqt_segs, dht_segs, dht)
    with open(os.path.join(D, 'rgb_411.jpg'), 'wb') as f:
        f.write(data)
    # Pillow（libjpeg）解回 —— 它认它是合法 JPEG 才有资格当夹具
    back = Image.open(io.BytesIO(data))
    back.load()
    assert back.size == (W, H), (back.size, (W, H))
    assert back.mode == 'RGB', back.mode
    with open(os.path.join(D, 'rgb_411.ref'), 'wb') as f:
        f.write(back.tobytes())
    # 采样必须真是 4:1:1
    i = data.find(b'\xff\xc0')
    samp = [data[i + 11 + 3 * c] for c in range(data[i + 9])]
    print('rgb_411.jpg: %d bytes, samp=%s' % (len(data), [hex(s) for s in samp]))
    print('Pillow decoded %dx%d %s OK -> rgb_411.ref' % (back.size[0], back.size[1], back.mode))


# ---------------------------------------------------------------- 上采样探针
def _fancy2(seq):
    """libjpeg `h2v1_fancy`（§193 反推）：输出两格夹在相邻输入之间。"""
    n = len(seq)
    out = [seq[0]]
    for i in range(n - 1):
        a, b = seq[i], seq[i + 1]
        out.append((3 * a + b + 2) // 4)
        out.append((a + 3 * b + 2) // 4)
    out.append(seq[n - 1])
    return out


def _probe_one(HMAX, yhv, label):
    """Y 恒定 128、Cr 恒定 128、Cb 一条已知水平图案、量化表全 1（无量化损失）。
    解出的 B = 128 + ((116130·(Cb_up-128)+32768)>>16) —— 直接比预测 B，
    绕开反解，逐格读出 libjpeg 实际用的上采样。返回 (pattern, gotB, W)。"""
    dht_segs = collect_tables(open(os.path.join(D, 'rgb_444.jpg'), 'rb').read())[1]
    dht = parse_huff(dht_segs)
    ones = bytes([0] + [1] * 64)
    dqt = [b'\xff\xdb' + (67).to_bytes(2, 'big') + ones,
           b'\xff\xdb' + (67).to_bytes(2, 'big') + bytes([1]) + ones[1:]]
    W, H = 32, 8
    CW = (W + HMAX - 1) // HMAX
    # ★值贴近 128：Cb 太偏会让 B 撞 [0,255] 钳位，读数被污染
    pattern = [128 + (i - CW // 2) * 4 for i in range(CW)]
    Y = [128] * (W * H)
    Cb = [0] * (CW * H)
    Cr = [128] * (CW * H)
    for y in range(H):
        for cx in range(CW):
            Cb[y * CW + cx] = pattern[cx]
    ent = encode_blocks(Y, Cb, Cr, W, H, [1] * 64, [1] * 64, dht, HMAX=HMAX, VMAX=1)
    data = build_stream(W, H, ent, dqt, dht_segs, yhv=yhv)
    back = Image.open(io.BytesIO(data))
    back.load()
    rgb = back.tobytes()
    row = 4
    got = [rgb[(row * W + x) * 3 + 2] for x in range(W)]
    print('--- %s (Y 采样 0x%02x, h_expand=%d) ---' % (label, yhv, HMAX))
    print('  源图案   :', pattern)
    print('  libjpeg B:', got)
    return pattern, got, W


def _pred_b(cbup, W):
    return [max(0, min(255, 128 + ((116130 * (cbup[x] - 128) + 32768) >> 16))) for x in range(W)]


def main_probe():
    """读 libjpeg 对各倍数的 **水平上采样**到底怎么算，并用已知的 2× 自校准探针。"""
    # 自校准：4:2:2（h_expand=2）应当是 fancy 三角
    pat, got, W = _probe_one(2, 0x21, '4:2:2')
    for name, arr in (('fancy2 ', _fancy2(pat)[:W]), ('最近邻 ', [pat[min(len(pat) - 1, x // 2)] for x in range(W)])):
        print('  %s maxΔB=%d' % (name, max(abs(_pred_b(arr, W)[x] - got[x]) for x in range(W))))
    # 目标：4:1:1（h_expand=4）
    pat, got, W = _probe_one(4, 0x41, '4:1:1')
    n = len(pat)
    cands = {
        '最近邻(复制)': [pat[min(n - 1, x // 4)] for x in range(W)],
        '线性int     ': [(pat[i] * (4 - h) + (pat[i + 1] if i + 1 < n else pat[i]) * h + 2) // 4
                         for i in range(n) for h in range(4)][:W],
    }
    for name, arr in cands.items():
        print('  %s maxΔB=%d' % (name, max(abs(_pred_b(arr, W)[x] - got[x]) for x in range(W))))
    # 目标：3:1:1（h_expand=3）—— 采样因子 3 是 T.81 合法值（h,v ∈ 1..4）。
    # 若 libjpeg 走 int_upsample，这里应当是**复制**（与 4 倍同族），不是三角/线性。
    pat, got, W = _probe_one(3, 0x31, '3:1:1')
    n = len(pat)
    cands = {
        '最近邻(复制)': [pat[min(n - 1, x // 3)] for x in range(W)],
        '线性int     ': [(pat[i] * (3 - h) + (pat[i + 1] if i + 1 < n else pat[i]) * h + 1) // 3
                         for i in range(n) for h in range(3)][:W],
    }
    for name, arr in cands.items():
        print('  %s maxΔB=%d' % (name, max(abs(_pred_b(arr, W)[x] - got[x]) for x in range(W))))


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'gen'
    if cmd == 'probe':
        main_probe()
    else:
        main_gen()
