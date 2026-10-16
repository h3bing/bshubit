#!/usr/bin/env python3
# ================================================================
# @title: 独立 YCCK（Adobe transform=2）基线编码器 —— 造 4 分量夹具
# @layer: tools
# @category: tool
# @description: 造 `tests/data/jpeg/ycck*.jpg`：**4 分量 YCCK**（Y/Cb/Cr + K，
#   带 Adobe APP14 `transform=2`）。解码器收 4 分量后要按 transform 分流：
#   transform 0 → CMYK（四平面直接是 C/M/Y/K），transform 2 → YCCK
#   （前三分量先走 601 得**未取反**的 R'G'B'，再取反成 C/M/Y，K 原样过）。
#
#   **为什么必须自己写**：Pillow 的 CMYK 写出**永远**是 transform=0
#   （实测 subsampling 0/1/2 三档 APP14 的 transform 字节都是 0），也就是
#   Pillow **造不出 YCCK**。仓里没有 cjpeg，网络不通。只剩一条路：自己按
#   T.81 + libjpeg `jdcolor.c` 的 YCCK 约定写一遍 —— 与 `jpeg_write411.py`
#   对 4:1:1 用的是同一招。
#
#   与那两个工具同一纪律：本工具是**我另写的一套编码器**，只证明
#   「BS 解码器能否解出**我写的** YCCK」，**不能**证明「能解 libjpeg 编的」。
#   所以产出的档**一律先让 Pillow 解一遍**（`Pillow 认它是合法 JPEG` 才入库），
#   且 `.ref` 金标就是 **Pillow（libjpeg）解回并 `convert('RGB')` 的裸像素** ——
#   判据仍是「BS 对 libjpeg」，不是「BS 对我」。
#
#   量化表/DHT 仍从一张 Pillow 正例（`rgb_444.jpg`）里**抄**原字节。
#
# @related: L4-domain/codec/image/jpeg.bs, tests/tools/jpeg_write411.py,
#   tests/tools/make_jpeg_fixtures.py
# @ai_keywords: JPEG, YCCK, CMYK, Adobe, APP14, transform=2, 夹具, 独立编码器
# @usage: python3 tests/tools/jpeg_write_ycck.py gen     # 生成 ycck*.jpg + .ref
# @complexity: medium
# ================================================================
"""独立 YCCK 基线编码器（4 分量，Adobe transform=2）。"""

import io
import math
import os
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import jpeg_write411 as w  # noqa: E402  复用 fdct / 位写入 / 表解析

D = w.D
ZIG = w.ZIG
_bits = w._bits
_amp = w._amp
fdct = w.fdct
BW = w.BW
build_codes = w.build_codes
rgb_to_ycbcr = w.rgb_to_ycbcr
collect_tables = w.collect_tables
parse_huff = w.parse_huff
parse_quant = w.parse_quant


def encode_multi(W, H, comps):
    """交错基线熵编码，分量数任意。

    comps: list of dict(plane, pw, ph, hs, vs, qt, dct, act)：
      · plane 是该分量已降采样的样本（0..255），pw×ph = ceil(W·hs/hmax)×ceil(H·vs/vmax)；
      · hs/vs 是相对 hmax/vmax 的采样因子；qt 是 64 项量化表（自然序）；
      · dct/act 是 (counts, syms) 哈夫曼表。
    返回熵编码字节（不含 SOS 头）。
    """
    hmax = max(c['hs'] for c in comps)
    vmax = max(c['vs'] for c in comps)
    mcux = (W + 8 * hmax - 1) // (8 * hmax)
    mcuy = (H + 8 * vmax - 1) // (8 * vmax)
    tabs = [(build_codes(*c['dct']), build_codes(*c['act'])) for c in comps]
    bw = BW()
    pred = [0] * len(comps)

    def emit_block(ci, px0, py0):
        c = comps[ci]
        plane, pw, ph, qt = c['plane'], c['pw'], c['ph'], c['qt']
        dctab, actab = tabs[ci]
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
        diff = q[0] - pred[ci]
        pred[ci] = q[0]
        s = _bits(-diff if diff < 0 else diff)
        code, length = dctab[s]
        bw.put(code, length)
        if s:
            a, _ = _amp(diff)
            bw.put(a, s)
        run = 0
        for k in range(1, 64):
            v = q[ZIG[k]]
            if v == 0:
                run += 1
                continue
            while run > 15:
                code, length = actab[0xF0]
                bw.put(code, length)
                run -= 16
            s = _bits(-v if v < 0 else v)
            code, length = actab[(run << 4) | s]
            bw.put(code, length)
            a, _ = _amp(v)
            bw.put(a, s)
            run = 0
        if run > 0:
            code, length = actab[0x00]
            bw.put(code, length)

    for my in range(mcuy):
        for mx in range(mcux):
            for ci, c in enumerate(comps):
                for vy in range(c['vs']):
                    for hx in range(c['hs']):
                        emit_block(ci, mx * 8 * c['hs'] + hx * 8,
                                   my * 8 * c['vs'] + vy * 8)
    bw.flush()
    return bytes(bw.out)


def build_stream4(W, H, entropy, dqt_segs, dht_segs, comps, transform):
    """拼 SOI + APP14(Adobe) + DQT + SOF0(4 分量) + DHT + SOS(4 分量) + 熵 + EOI。

    **不发 JFIF APP0**：JFIF 是给 YCbCr 用的，4 分量片里带上它反而让 libjpeg 的
    色彩空间推断多一层歧义；Adobe 的 YCCK 片本来就是 APP14 说话、不带 JFIF。
    """
    out = bytearray()
    out += b'\xff\xd8'
    payload = b'Adobe' + (100).to_bytes(2, 'big') + (0).to_bytes(2, 'big') \
        + (0).to_bytes(2, 'big') + bytes([transform])
    out += b'\xff\xee' + (len(payload) + 2).to_bytes(2, 'big') + payload
    for seg in dqt_segs:
        out += seg
    sof = bytearray()
    sof.append(8)
    sof += H.to_bytes(2, 'big')
    sof += W.to_bytes(2, 'big')
    sof.append(4)
    for cid, hv, tq in comps:
        sof.append(cid)
        sof.append(hv)
        sof.append(tq)
    out += b'\xff\xc0' + (len(sof) + 2).to_bytes(2, 'big') + bytes(sof)
    for seg in dht_segs:
        out += seg
    sos = bytearray()
    sos.append(4)
    for cid, tdta in ((1, 0x00), (2, 0x11), (3, 0x11), (4, 0x11)):
        sos.append(cid)
        sos.append(tdta)
    sos += bytes([0, 63, 0])
    out += b'\xff\xda' + (len(sos) + 2).to_bytes(2, 'big') + bytes(sos)
    out += entropy
    out += b'\xff\xd9'
    return bytes(out)


def downsample_box(plane, W, H, hs, vs, hmax, vmax):
    """盒平均降采样到 ceil(W·hs/hmax) × ceil(H·vs/vmax)。边缘外按重复取样。"""
    cw = (W * hs + hmax - 1) // hmax
    ch = (H * vs + vmax - 1) // vmax
    out = [0] * (cw * ch)
    sx = hmax / hs
    sy = vmax / vs
    for cy in range(ch):
        for cx in range(cw):
            acc = 0
            n = 0
            y0 = int(cy * sy)
            y1 = int((cy + 1) * sy)
            for y in range(y0, max(y0 + 1, y1)):
                if y >= H:
                    y = H - 1
                x0 = int(cx * sx)
                x1 = int((cx + 1) * sx)
                for x in range(x0, max(x0 + 1, x1)):
                    if x >= W:
                        x = W - 1
                    acc += plane[y * W + x]
                    n += 1
            out[cy * cw + cx] = (acc + n // 2) // n
    return out


def make_ycck(W, H, yhv, name):
    """构造一张 YCCK 片。

    在 **R'G'B' 域**里造图案（这样 Cb/Cr 与 K 都是可控的）：
      · R'G'B' = 平滑梯度（逼 IDCT 与 AC）；
      · K = 另一条平滑梯度（K 是满幅分量，且**直接缩放**最终 RGB，
        是 YCCK 里唯一能证明「K 平面确实参与上色」的那一维）；
      · 四个分量按 yhv 采样。
    最终 RGB 由 Pillow 解回决定（金标），本函数只管写出一份**合法** YCCK。
    """
    ref = open(os.path.join(D, 'rgb_444.jpg'), 'rb').read()
    dqt_segs, dht_segs = collect_tables(ref)
    dht = parse_huff(dht_segs)
    ql = parse_quant(dqt_segs, 0)
    qc = parse_quant(dqt_segs, 1)

    yh, yv = yhv >> 4, yhv & 15
    hmax, vmax = yh, yv
    Rp = [0] * (W * H)
    Gp = [0] * (W * H)
    Bp = [0] * (W * H)
    Kp = [0] * (W * H)
    for y in range(H):
        for x in range(W):
            Rp[y * W + x] = 40 + (x * 11 + y * 7) % 160
            Gp[y * W + x] = 60 + (x * 5 + y * 13) % 150
            Bp[y * W + x] = 80 + (x * 9 + y * 3) % 140
            Kp[y * W + x] = 20 + (x * 3 + y * 17) % 180

    Y = [0] * (W * H)
    Cb = [0] * (W * H)
    Cr = [0] * (W * H)
    for i in range(W * H):
        Y[i], Cb[i], Cr[i] = rgb_to_ycbcr(Rp[i], Gp[i], Bp[i])

    def down(plane, hs, vs):
        if hs == hmax and vs == vmax:
            return plane, W, H
        cw = (W * hs + hmax - 1) // hmax
        ch = (H * vs + vmax - 1) // vmax
        return downsample_box(plane, W, H, hs, vs, hmax, vmax), cw, ch

    comps = []
    for i, (plane, hs, vs, q) in enumerate((
            (Y, yh, yv, ql), (Cb, 1, 1, qc), (Cr, 1, 1, qc), (Kp, 1, 1, qc))):
        p, pw, ph = down(plane, hs, vs)
        comps.append(dict(plane=p, pw=pw, ph=ph, hs=hs, vs=vs, qt=q,
                          dct=dht[(0, 0 if i == 0 else 1)],
                          act=dht[(1, 0 if i == 0 else 1)]))
    ent = encode_multi(W, H, comps)
    sof = [(1, yhv, 0), (2, 0x11, 1), (3, 0x11, 1), (4, 0x11, 1)]
    data = build_stream4(W, H, ent, dqt_segs, dht_segs, sof, 2)
    with open(os.path.join(D, name), 'wb') as f:
        f.write(data)
    # Pillow（libjpeg）解回 —— 它认它是合法 JPEG 才有资格当夹具。
    # **金标 = convert('RGB')**：本仓解码器对 4 分量输出 RGB（合成公式见 jpeg.bs）。
    back = Image.open(io.BytesIO(data))
    back.load()
    assert back.mode == 'CMYK', back.mode
    assert back.size == (W, H), (back.size, (W, H))
    rgb = back.convert('RGB')
    with open(os.path.join(D, name.replace('.jpg', '.ref')), 'wb') as f:
        f.write(rgb.tobytes())
    i = data.find(b'\xff\xc0')
    samp = [hex(data[i + 11 + 3 * c]) for c in range(data[i + 9])]
    tr = data[data.find(b'\xff\xee') + 4 + 11]
    print('%s: %d bytes, Nf=%d samp=%s transform=%d, Pillow CMYK->RGB -> .ref'
          % (name, len(data), data[i + 9], samp, tr))


def main_gen():
    make_ycck(16, 12, 0x11, 'ycck_444.jpg')   # 4:4:4：先摘掉上采样这一维
    make_ycck(16, 12, 0x22, 'ycck_420.jpg')   # 4:2:0：再把它加回来


if __name__ == '__main__':
    main_gen()
