#!/usr/bin/env python3
# 生成 tests/data/ico/ 下的 ICO 夹具（ico 门禁用）。
# 手写 ICONDIR/ICONDIRENTRY，内嵌图像两种腿都造：
#   ① DIB 腿：BITMAPINFOHEADER + 调色板 + XOR 位图 + AND 掩码（32/24/8 bpp 各一）
#   ② PNG 腿：把 tests/data/png/plain_4x4.png 整段塞进一项
# 造完用 Pillow（独立实现）解回来断言 —— 「我编的它认」才入库。
# 拒档：类型非法、项数 0、内嵌段越界、文件截断、DIB 头 <40。
import os
import struct

HERE = os.path.dirname(__file__)
D = os.path.join(HERE, '..', 'data', 'ico')
PNG_SRC = os.path.join(HERE, '..', 'data', 'png', 'plain_4x4.png')


def u16(v):
    return struct.pack('<H', v)


def u32(v):
    return struct.pack('<I', v)


def xor_stride(w, bpp):
    return ((w * bpp + 31) // 32) * 4


def and_stride(w):
    return ((w + 31) // 32) * 4


def pack_xor(pix, w, h, bpp):
    # pix: 自顶向下、行优先、每像素 (R,G,B) 或 (R,G,B,A)（0..255）
    out = bytearray()
    for y in range(h - 1, -1, -1):          # DIB 自底向上
        row = bytearray()
        for x in range(w):
            p = pix[y * w + x]
            if bpp == 32:
                row += bytes([p[2], p[1], p[0], p[3]])
            elif bpp == 24:
                row += bytes([p[2], p[1], p[0]])
            else:
                row += bytes([p[0]])         # 8bpp：p[0] 是索引
        while len(row) < xor_stride(w, bpp):
            row += b'\x00'
        out += row
    return bytes(out)


def pack_and(transparent, w, h):
    # transparent: list[bool]，自顶向下。1=透明。MSB 先行、自底向上、每行 4 字节对齐。
    out = bytearray()
    for y in range(h - 1, -1, -1):
        row = bytearray(and_stride(w))
        for x in range(w):
            if transparent[y * w + x]:
                row[x // 8] |= (0x80 >> (x % 8))
        out += row
    return bytes(out)


def dib(w, h, bpp, xor, andm, palette=None):
    hdr = bytearray()
    hdr += u32(40) + struct.pack('<ii', w, 2 * h)
    hdr += u16(1) + u16(bpp) + u32(0)
    hdr += u32(len(xor) + len(andm))
    hdr += struct.pack('<ii', 0, 0)
    hdr += u32(0) + u32(0)
    pal = b''
    if palette is not None:
        for (r, g, b) in palette:
            pal += bytes([b, g, r, 0])
    return bytes(hdr) + pal + xor + andm


def icon_file(images):
    # images: list of (w,h,colorcount,bitcount,data)
    n = len(images)
    out = bytearray(u16(0) + u16(1) + u16(n))
    off = 6 + 16 * n
    ents = bytearray()
    for (w, h, cc, bc, data) in images:
        ww = 0 if w == 256 else w
        hh = 0 if h == 256 else h
        ents += bytes([ww, hh, cc & 0xFF, 0])
        ents += u16(1) + u16(bc) + u32(len(data)) + u32(off)
        off += len(data)
    out += ents
    for im in images:
        out += im[4]
    return bytes(out)


FILES = {}

# ① 32bpp DIB：像素第 4 字节当 alpha
p32 = [(1, 2, 3, 4), (5, 6, 7, 8), (9, 10, 11, 12), (13, 14, 15, 16)]
d32 = dib(2, 2, 32, pack_xor(p32, 2, 2, 32), pack_and([False] * 4, 2, 2))
FILES['ico_32_2x2.ico'] = icon_file([(2, 2, 0, 32, d32)])

# ② 24bpp DIB + AND 掩码：左上角透明
p24 = [(1, 2, 3), (4, 5, 6), (7, 8, 9), (10, 11, 12)]
d24 = dib(2, 2, 24, pack_xor(p24, 2, 2, 24), pack_and([True, False, False, False], 2, 2))
FILES['ico_24_2x2.ico'] = icon_file([(2, 2, 0, 24, d24)])

# ③ 8bpp DIB + 调色板 + AND 掩码（全不透明）
PAL8 = [(1, 2, 3), (4, 5, 6), (7, 8, 9), (10, 11, 12)] + [(0, 0, 0)] * 252
p8 = [(0,), (1,), (2,), (3,)]
d8 = dib(2, 2, 8, pack_xor(p8, 2, 2, 8), pack_and([False] * 4, 2, 2), palette=PAL8)
FILES['ico_8_2x2.ico'] = icon_file([(2, 2, 4, 8, d8)])

# ④ PNG 腿：整段 PNG 塞进一项
png_bytes = open(PNG_SRC, 'rb').read()
FILES['ico_png_4x4.ico'] = icon_file([(4, 4, 0, 32, png_bytes)])

# 拒档
base = FILES['ico_32_2x2.ico']
FILES['rej_type.ico'] = base[:2] + u16(3) + base[4:]
FILES['rej_count0.ico'] = base[:4] + u16(0) + base[6:]
FILES['rej_offrange.ico'] = base[:22] + u32(0x7FFFFFFF) + base[26:]
FILES['rej_trunc.ico'] = base[:-4]
# DIB 头 biSize 改成 32（<40）
bad = bytearray(base)
bad[6 + 16] = 32
FILES['rej_dibshort.ico'] = bytes(bad)


def flat(im):
    return list(im.convert('RGBA').get_flattened_data())


def flat_px(px):
    out = []
    for p in px:
        out.extend(p)
    return out


def validate():
    try:
        from PIL import Image
    except Exception as e:
        print('PIL 不在，跳过自检：%s' % e)
        return 0
    checked = 0
    for name, data in FILES.items():
        if name.startswith('rej_'):
            continue
        p = os.path.join(D, name)
        with open(p, 'wb') as f:
            f.write(data)
        im = Image.open(p)
        im.load()
        if name == 'ico_png_4x4.ico':
            # PNG 腿：与直接解该 PNG 比
            assert flat(im) == flat(Image.open(PNG_SRC)), name
        elif name == 'ico_32_2x2.ico':
            assert flat(im) == flat_px(p32), name
        elif name == 'ico_24_2x2.ico':
            want = [(1, 2, 3, 0), (4, 5, 6, 255), (7, 8, 9, 255), (10, 11, 12, 255)]
            assert flat(im) == flat_px(want), (name, flat(im))
        elif name == 'ico_8_2x2.ico':
            want = [(1, 2, 3, 255), (4, 5, 6, 255), (7, 8, 9, 255), (10, 11, 12, 255)]
            assert flat(im) == flat_px(want), (name, flat(im))
        checked += 1
    return checked


def main():
    os.makedirs(D, exist_ok=True)
    for name, data in sorted(FILES.items()):
        with open(os.path.join(D, name), 'wb') as f:
            f.write(data)
    n = validate()
    print('wrote %d ico fixtures to %s, PIL 自检通过 %d' % (len(FILES), os.path.normpath(D), n))


if __name__ == '__main__':
    main()
