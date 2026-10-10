#!/usr/bin/env python3
# 生成 tests/data/tiff/ 下的 TIFF 夹具（tiff 门禁用）。
#
# 为什么入库而不是门禁自己现编：与 bmp/pnm/gif/ico 同一理由 —— 门禁要离线/异机
# 复现，且这些字节要扮演「外部实现产出的真实文件」。放行档**每一张都用 Pillow 独立
# 解回断言**（我编的它认，才敢拿来验自己的解码器）：Pillow 写出的用 Pillow 读回，
# 手工按 IFD 拼的直接交给 Pillow 读 —— 两者产地把「只会照抄自己编码器」挡在门外。
#
# 放行档（decode 必须解出且像素逐字节精确，期望见 tests/cases/tiff.bs）：
#   rgb_raw.tif       6x4 RGB，无压缩（Pillow 写）
#   rgb_pb.tif        同像素，PackBits（Pillow 写）
#   rgb_lzw.tif       同像素，LZW（Pillow 写；本仓首个 MSB 先出 LZW）
#   rgb_def.tif       同像素，Deflate（Pillow 写）
#   gray_raw.tif      8x5 灰度，无压缩（Pillow 写）
#   gray_lzw.tif      同灰度，LZW（Pillow 写）
#   b1_raw.tif        9x2 二值，无压缩（Pillow 写，Photo=1 BlackIsZero）
#   b1_def.tif        同二值，Deflate（Pillow 写）
#   pal_raw.tif       3x2 调色板（Pillow 写，ColorMap 16 位平面前后）
#   big_lzw.tif       64x48 RGB 噪声，LZW（Pillow 写；逼 LZW 码宽成长）
#   mm_rgb.tif        4x2 RGB，**大端 MM** 手拼（Pillow 只能写小端，故手工拼）
#   wiz_raw.tif       5x2 灰度，**Photo=0 WhiteIsZero** 手拼（Pillow 写不出，能读）
#   multi_raw.tif     8x5 RGB，无压缩，**3 条 strip**（RowsPerStrip=2）手拼
#   pred2_def.tif     4x3 RGB，Deflate + **Predictor=2**（水平差分）手拼
# 拒档（decode 必须回空指针，值见下）：
#   bigtiff.tif       magic=43（BigTIFF，本期未收）
#   rej_magic.tif     magic=99
#   rej_planar.tif    PlanarConfig=2（planar 未收）
#   rej_tile.tif      有 TileWidth（分块未收）
#   rej_photo.tif     Photometric=6（YCbCr 未收）
#   rej_bits16.tif    BitsPerSample=16（16 位样本未收）
#   rej_comp.tif      Compression=6（旧 JPEG 未收）
#   rej_nostrip.tif   无 StripOffsets/StripByteCounts
#   rej_badcmap.tif   调色板 ColorMap 项数=6（≠768）
#   rej_trunc.tif     rgb_raw 截断到一半（条偏移越出文件）
#   rej_lzw_short.tif 手拼 LZW：clear 后只给 1 字节就 EOI，解出长度≠应有（长度不齐）
#   rej_lzw_code.tif  手拼 LZW：clear 后首码即 300（不在字面区、也不在表内）→ 坏码
import os
import struct
import io
import zlib

from PIL import Image

D = os.path.join(os.path.dirname(__file__), '..', 'data', 'tiff')

T_SHORT = 3
T_LONG = 4

# ---------- 像素图案（tests/cases/tiff.bs 里是同一条公式） ----------

def rgb_at(x, y, c):
    return (x * 40 + y * 60 + c * 17 + 7) & 255

def gray_at(x, y):
    return (x * 37 + y * 53 + 11) & 255

def pal_at(x, y):
    return (x + y * 3) & 7

def pal_rgb(i):
    return (i, (i * 3) & 255, (i * 7) & 255)

def b1_at(x, y):
    return 1 if ((x * 2 + y * 5) % 4) < 2 else 0

def big_at(x, y, c):
    return (x * 41 + y * 29 + (x * y) % 7 + c * 97) & 255

def pbr_at(x, y):
    # 整行常值：逼 PackBits 走「重复段」分支（RLE），而非全是字面段
    return (y * 50 + 20) & 255

def mk_rgb(w, h):
    im = Image.new('RGB', (w, h))
    px = im.load()
    for y in range(h):
        for x in range(w):
            px[x, y] = (rgb_at(x, y, 0), rgb_at(x, y, 1), rgb_at(x, y, 2))
    return im

def mk_gray(w, h):
    im = Image.new('L', (w, h))
    px = im.load()
    for y in range(h):
        for x in range(w):
            px[x, y] = gray_at(x, y)
    return im

def mk_pal(w, h):
    im = Image.new('P', (w, h))
    px = im.load()
    for y in range(h):
        for x in range(w):
            px[x, y] = pal_at(x, y)
    flat = []
    for i in range(256):
        flat += list(pal_rgb(i))
    im.putpalette(flat)
    return im

def mk_b1(w, h):
    im = Image.new('1', (w, h))
    px = im.load()
    for y in range(h):
        for x in range(w):
            px[x, y] = b1_at(x, y)
    return im

def mk_pbr(w, h):
    im = Image.new('L', (w, h))
    px = im.load()
    for y in range(h):
        for x in range(w):
            px[x, y] = pbr_at(x, y)
    return im

def mk_big(w, h):
    im = Image.new('RGB', (w, h))
    px = im.load()
    for y in range(h):
        for x in range(w):
            px[x, y] = (big_at(x, y, 0), big_at(x, y, 1), big_at(x, y, 2))
    return im

# ---------- 手工拼 TIFF（大端 / WhiteIsZero / 多 strip / Predictor=2 / 拒档） ----------

def enc(order, typ, vals):
    if typ == T_SHORT:
        return b''.join(struct.pack(order + 'H', v & 0xFFFF) for v in vals)
    return b''.join(struct.pack(order + 'I', v & 0xFFFFFFFF) for v in vals)

def build(order, specs0, strips, magic=42):
    """specs0: [(tag, typ, [vals])]；strips: [bytes]。自动追加 StripOffsets/StripByteCounts。"""
    end = 'little' if order == '<' else 'big'
    if strips:
        specs = list(specs0) + [(273, T_LONG, [0] * len(strips)),
                                (279, T_LONG, [len(s) for s in strips])]
    else:
        specs = list(specs0)
    n = len(specs)
    base = 8 + 2 + n * 12 + 4
    pos = base
    blob_off = [0] * n
    for i, (tag, typ, vals) in enumerate(specs):
        raw = enc(order, typ, vals)
        if len(raw) > 4:
            blob_off[i] = pos
            pos += len(raw)
    strip_offsets = []
    for s in strips:
        strip_offsets.append(pos)
        pos += len(s)
    if strips:
        specs[-2] = (273, T_LONG, strip_offsets)
    entries = b''
    blobs = b''
    for i, (tag, typ, vals) in enumerate(specs):
        raw = enc(order, typ, vals)
        if len(raw) <= 4:
            fv = int.from_bytes(raw.ljust(4, b"\x00"), end)
        else:
            fv = blob_off[i]
            blobs += raw
        entries += struct.pack(order + 'HHI', tag, typ, len(vals)) + struct.pack(order + 'I', fv)
    header = (b'II' if order == '<' else b'MM') + struct.pack(order + 'H', magic) + struct.pack(order + 'I', 8)
    out = header + struct.pack(order + 'H', n) + entries + struct.pack(order + 'I', 0) + blobs
    if strip_offsets:
        assert len(out) == strip_offsets[0], (len(out), strip_offsets[0])
    for s in strips:
        out += s
    return out

def write(name, data):
    with open(os.path.join(D, name), 'wb') as f:
        f.write(data)

def lzw_stream(codes, width=9):
    """把 9 位 MSB 先出的 LZW 码序列打包成字节（仅用于手拼长度不齐/坏码的拒档）。"""
    bits = 0
    nbits = 0
    out = bytearray()
    for c in codes:
        bits = (bits << width) | (c & ((1 << width) - 1))
        nbits += width
        while nbits >= 8:
            nbits -= 8
            out.append((bits >> nbits) & 0xFF)
    if nbits > 0:
        out.append((bits << (8 - nbits)) & 0xFF)
    return bytes(out)

# Pillow 写出的放行档：写 → 读回 → 逐像素断言
def save_pillow(name, im, comp, expect):
    b = io.BytesIO()
    im.save(b, format='TIFF', compression=comp)
    data = b.getvalue()
    write(name, data)
    back = Image.open(io.BytesIO(data))
    back.load()
    got = list(back.convert('RGB').getdata())
    assert got == expect, name

def save_pillow_mode(name, im, comp, mode, expect):
    b = io.BytesIO()
    im.save(b, format='TIFF', compression=comp)
    data = b.getvalue()
    write(name, data)
    back = Image.open(io.BytesIO(data))
    back.load()
    conv = back.convert(mode)
    got = list(conv.getdata())
    assert got == expect, name
    return data

def main():
    os.makedirs(D, exist_ok=True)

    # ---- 放行档（Pillow 写 + Pillow 读回断言） ----
    rgb_im = mk_rgb(6, 4)
    rgb_exp = list(rgb_im.getdata())
    save_pillow('rgb_raw.tif', rgb_im, 'raw', rgb_exp)
    save_pillow('rgb_pb.tif', rgb_im, 'packbits', rgb_exp)
    save_pillow('rgb_lzw.tif', rgb_im, 'tiff_lzw', rgb_exp)
    save_pillow('rgb_def.tif', rgb_im, 'tiff_adobe_deflate', rgb_exp)

    gray_im = mk_gray(8, 5)
    gray_exp = list(gray_im.getdata())
    save_pillow_mode('gray_raw.tif', gray_im, 'raw', 'L', gray_exp)
    save_pillow_mode('gray_lzw.tif', gray_im, 'tiff_lzw', 'L', gray_exp)

    b1_im = mk_b1(9, 2)
    b1_exp = [255 * b1_at(x, y) for y in range(2) for x in range(9)]
    save_pillow_mode('b1_raw.tif', b1_im, 'raw', 'L', b1_exp)
    save_pillow_mode('b1_def.tif', b1_im, 'tiff_adobe_deflate', 'L', b1_exp)

    pal_im = mk_pal(3, 2)
    pal_exp = [tuple(pal_rgb(pal_at(x, y))) for y in range(2) for x in range(3)]
    save_pillow_mode('pal_raw.tif', pal_im, 'raw', 'RGB', pal_exp)

    big_im = mk_big(64, 48)
    big_exp = list(big_im.getdata())
    save_pillow('big_lzw.tif', big_im, 'tiff_lzw', big_exp)

    # PackBits 走 RLE 重复段：24x6 灰度，整行常值
    pbr_im = mk_pbr(24, 6)
    pbr_exp = list(pbr_im.getdata())
    save_pillow_mode('pb_run.tif', pbr_im, 'packbits', 'L', pbr_exp)

    # ---- 大端 MM ----
    w, h = 4, 2
    raster = bytes(rgb_at(x, y, c) for y in range(h) for x in range(w) for c in range(3))
    mm = build('>', [
        (256, T_LONG, [w]), (257, T_LONG, [h]),
        (258, T_SHORT, [8, 8, 8]), (259, T_SHORT, [1]), (262, T_SHORT, [2]),
        (277, T_SHORT, [3]), (278, T_LONG, [h]), (284, T_SHORT, [1]),
    ], [raster], magic=42)
    write('mm_rgb.tif', mm)
    chk = Image.open(io.BytesIO(mm)); chk.load()
    assert list(chk.convert('RGB').getdata()) == [(rgb_at(x, y, 0), rgb_at(x, y, 1), rgb_at(x, y, 2)) for y in range(h) for x in range(w)], 'mm_rgb'

    # ---- WhiteIsZero 灰度 ----
    w, h = 5, 2
    stored = bytes(gray_at(x, y) for y in range(h) for x in range(w))
    wiz = build('<', [
        (256, T_LONG, [w]), (257, T_LONG, [h]),
        (258, T_SHORT, [8]), (259, T_SHORT, [1]), (262, T_SHORT, [0]),
        (277, T_SHORT, [1]), (278, T_LONG, [h]), (284, T_SHORT, [1]),
    ], [stored], magic=42)
    write('wiz_raw.tif', wiz)
    chk = Image.open(io.BytesIO(wiz)); chk.load()
    assert list(chk.convert('L').getdata()) == [((255 - gray_at(x, y)) & 255) for y in range(h) for x in range(w)], 'wiz_raw'

    # ---- 多 strip：8x5 RGB，RowsPerStrip=2 → 3 条 ----
    w, h = 8, 5
    rows = [bytes(rgb_at(x, y, c) for x in range(w) for c in range(3)) for y in range(h)]
    strips = [rows[0] + rows[1], rows[2] + rows[3], rows[4]]
    multi = build('<', [
        (256, T_LONG, [w]), (257, T_LONG, [h]),
        (258, T_SHORT, [8, 8, 8]), (259, T_SHORT, [1]), (262, T_SHORT, [2]),
        (277, T_SHORT, [3]), (278, T_LONG, [2]), (284, T_SHORT, [1]),
    ], strips, magic=42)
    write('multi_raw.tif', multi)
    chk = Image.open(io.BytesIO(multi)); chk.load()
    assert list(chk.convert('RGB').getdata()) == [(rgb_at(x, y, 0), rgb_at(x, y, 1), rgb_at(x, y, 2)) for y in range(h) for x in range(w)], 'multi_raw'

    # ---- Deflate + Predictor=2：4x3 RGB ----
    w, h = 4, 3
    orig = bytes(rgb_at(x, y, c) for y in range(h) for x in range(w) for c in range(3))
    rowb = w * 3
    diff = bytearray()
    for y in range(h):
        r = orig[y * rowb:(y + 1) * rowb]
        d = bytearray(rowb)
        for i in range(rowb):
            d[i] = (r[i] - (r[i - 3] if i >= 3 else 0)) & 255
        diff += d
    comp = zlib.compress(bytes(diff), 9)
    pred2 = build('<', [
        (256, T_LONG, [w]), (257, T_LONG, [h]),
        (258, T_SHORT, [8, 8, 8]), (259, T_SHORT, [8]), (262, T_SHORT, [2]),
        (277, T_SHORT, [3]), (278, T_LONG, [h]), (284, T_SHORT, [1]), (317, T_SHORT, [2]),
    ], [comp], magic=42)
    write('pred2_def.tif', pred2)
    chk = Image.open(io.BytesIO(pred2)); chk.load()
    assert list(chk.convert('RGB').getdata()) == [(rgb_at(x, y, 0), rgb_at(x, y, 1), rgb_at(x, y, 2)) for y in range(h) for x in range(w)], 'pred2_def'

    # ---- 拒档 ----
    w, h = 2, 2
    raw_rgb = bytes(rgb_at(x, y, c) for y in range(h) for x in range(w) for c in range(3))
    base_tags = [
        (256, T_LONG, [w]), (257, T_LONG, [h]),
        (258, T_SHORT, [8, 8, 8]), (259, T_SHORT, [1]), (262, T_SHORT, [2]),
        (277, T_SHORT, [3]), (278, T_LONG, [h]), (284, T_SHORT, [1]),
    ]
    write('bigtiff.tif', build('<', base_tags, [raw_rgb], magic=43))
    write('rej_magic.tif', build('<', base_tags, [raw_rgb], magic=99))
    planar_tags = [t for t in base_tags if t[0] != 284] + [(284, T_SHORT, [2])]
    write('rej_planar.tif', build('<', planar_tags, [raw_rgb], magic=42))
    tile_tags = base_tags + [(322, T_SHORT, [16]), (323, T_SHORT, [16])]
    write('rej_tile.tif', build('<', tile_tags, [raw_rgb], magic=42))
    photo_tags = [t for t in base_tags if t[0] != 262] + [(262, T_SHORT, [6])]
    write('rej_photo.tif', build('<', photo_tags, [raw_rgb], magic=42))
    bits_tags = [t for t in base_tags if t[0] != 258] + [(258, T_SHORT, [16, 16, 16])]
    write('rej_bits16.tif', build('<', bits_tags, [raw_rgb], magic=42))
    comp_tags = [t for t in base_tags if t[0] != 259] + [(259, T_SHORT, [6])]
    write('rej_comp.tif', build('<', comp_tags, [raw_rgb], magic=42))
    write('rej_nostrip.tif', build('<', base_tags, [], magic=42))
    cmap_tags = [
        (256, T_LONG, [w]), (257, T_LONG, [h]),
        (258, T_SHORT, [8]), (259, T_SHORT, [1]), (262, T_SHORT, [3]),
        (277, T_SHORT, [1]), (278, T_LONG, [h]), (284, T_SHORT, [1]),
        (320, T_SHORT, [0] * 6),
    ]
    write('rej_badcmap.tif', build('<', cmap_tags, [bytes([0, 1, 2, 3])], magic=42))
    raw_full = open(os.path.join(D, 'rgb_raw.tif'), 'rb').read()
    write('rej_trunc.tif', raw_full[:len(raw_full) // 2])

    # LZW 拒档×2：一条长度不齐（解出 1 字节≠应得 2），一条首码即坏码（300 在 clear 之后）
    short_lzw = build('<', [
        (256, T_LONG, [2]), (257, T_LONG, [1]),
        (258, T_SHORT, [8]), (259, T_SHORT, [5]), (262, T_SHORT, [1]),
        (277, T_SHORT, [1]), (278, T_LONG, [1]), (284, T_SHORT, [1]),
    ], [lzw_stream([256, 0, 257])], magic=42)
    write('rej_lzw_short.tif', short_lzw)
    bad_stream = lzw_stream([256, 300, 44, 257])
    bad_lzw = build('<', [
        (256, T_LONG, [2]), (257, T_LONG, [1]),
        (258, T_SHORT, [8]), (259, T_SHORT, [5]), (262, T_SHORT, [1]),
        (277, T_SHORT, [1]), (278, T_LONG, [1]), (284, T_SHORT, [1]),
    ], [bad_stream], magic=42)
    write('rej_lzw_code.tif', bad_lzw)

    print('tiff fixtures written to', os.path.abspath(D))

if __name__ == '__main__':
    main()
