#!/usr/bin/env python3
# 生成 tests/data/bmp/ 下的 Windows BMP 夹具（bmp 门禁用）。
# 手写 BITMAPFILEHEADER + BITMAPINFOHEADER + 调色板 + 栅格，字节完全可控，
# 于是它能扮演「外部工具产出的真实文件」；期望像素在 tests/cases/bmp.bs 里写死。
#
# 放行档：
#   bmp_1bit_4x1.bmp    1bpp 调色板（MSB 先行、每行补到 4 字节）
#   bmp_4bit_4x1.bmp    4bpp 调色板（高半字节在左）
#   bmp_8bit_3x1.bmp    8bpp 调色板
#   bmp_24bit_3x2.bmp   24bpp BGR，自下而上
#   bmp_32bit_2x2.bmp   32bpp BGRA，自下而上
#   bmp_topdown_3x2.bmp 24bpp，高度为负（自上而下）
#   bmp_16bit_2x2.bmp   16bpp X1R5G5B5
# 拒档：
#   rej_badmagic.bmp    魔数非 BM
#   rej_compression.bmp 压缩=1（BI_RLE8，未在册）
#   rej_planes.bmp      planes=2
#   rej_badbpp.bmp      位深 7
#   rej_trunc.bmp       24bpp 但栅格截断
#   rej_coreheader.bmp  DIB 头 12（BITMAPCOREHEADER，未在册）
#   rej_badindex.bmp    8bpp 但 clrUsed=2 且出现索引 5
import os
import struct

D = os.path.join(os.path.dirname(__file__), '..', 'data', 'bmp')


def build(w, h, bpp, rows, palette=None, topdown=False, clrused=0, compression=0, planes=1, dib=40, trunc=0):
    """rows: 图像行（自上而下），每行是 bytes；返回完整 BMP 字节。"""
    stride = ((w * bpp + 31) // 32) * 4
    pal = b''
    if palette is not None:
        for (r, g, b) in palette:
            pal += bytes([b, g, r, 0])
    raster = b''
    order = rows if topdown else list(reversed(rows))
    for row in order:
        raster += row + b'\x00' * (stride - len(row))
    if trunc:
        raster = raster[:-trunc]
    off = 14 + dib + len(pal)
    hh = -h if topdown else h
    dibb = struct.pack('<IiiHHIIiiII', dib, w, hh, planes, bpp, compression, len(raster), 2835, 2835, clrused, 0)
    fh = b'BM' + struct.pack('<IHHI', off + len(raster), 0, 0, off)
    return fh + dibb + pal + raster


FILES = {}

FILES['bmp_1bit_4x1.bmp'] = build(4, 1, 1, [bytes([0xA0])], palette=[(10, 20, 30), (200, 210, 220)], clrused=2)
FILES['bmp_4bit_4x1.bmp'] = build(4, 1, 4, [bytes([0x01, 0x20])], palette=[(1, 2, 3), (4, 5, 6), (7, 8, 9)], clrused=3)
FILES['bmp_8bit_3x1.bmp'] = build(3, 1, 8, [bytes([0, 1, 2])], palette=[(9, 8, 7), (6, 5, 4), (3, 2, 1)], clrused=3)

# 24bpp：像素 (r,g,b) = (1,2,3),(4,5,6),... 存成 BGR
r24_0 = bytes([3, 2, 1, 6, 5, 4, 9, 8, 7])
r24_1 = bytes([12, 11, 10, 15, 14, 13, 18, 17, 16])
FILES['bmp_24bit_3x2.bmp'] = build(3, 2, 24, [r24_0, r24_1])
FILES['bmp_topdown_3x2.bmp'] = build(3, 2, 24, [r24_0, r24_1], topdown=True)

# 32bpp BGRA
r32_0 = bytes([3, 2, 1, 4, 7, 6, 5, 8])
r32_1 = bytes([11, 10, 9, 12, 15, 14, 13, 16])
FILES['bmp_32bit_2x2.bmp'] = build(2, 2, 32, [r32_0, r32_1])

# 16bpp X1R5G5B5（小端）：行 0 = 红、绿；行 1 = 蓝、白
r16_0 = struct.pack('<HH', 0x7C00, 0x03E0)
r16_1 = struct.pack('<HH', 0x001F, 0x7FFF)
FILES['bmp_16bit_2x2.bmp'] = build(2, 2, 16, [r16_0, r16_1])

# 拒档
bad = build(2, 2, 24, [b'\x01\x02\x03' * 2, b'\x04\x05\x06' * 2])
FILES['rej_badmagic.bmp'] = b'XX' + bad[2:]
FILES['rej_compression.bmp'] = build(3, 1, 8, [bytes([0, 1, 2])], palette=[(9, 8, 7), (6, 5, 4), (3, 2, 1)], compression=1)
FILES['rej_planes.bmp'] = build(2, 2, 24, [b'\x01\x02\x03' * 2, b'\x04\x05\x06' * 2], planes=2)
FILES['rej_badbpp.bmp'] = build(2, 2, 7, [b'\x00\x00'])
FILES['rej_trunc.bmp'] = build(3, 2, 24, [r24_0, r24_1], trunc=5)
FILES['rej_coreheader.bmp'] = build(2, 2, 24, [b'\x01\x02\x03' * 2, b'\x04\x05\x06' * 2], dib=12)
FILES['rej_badindex.bmp'] = build(3, 1, 8, [bytes([0, 1, 5])], palette=[(9, 8, 7), (6, 5, 4)], clrused=2)


def main():
    os.makedirs(D, exist_ok=True)
    for name, data in sorted(FILES.items()):
        with open(os.path.join(D, name), 'wb') as f:
            f.write(data)
    print('wrote %d fixtures to %s' % (len(FILES), os.path.normpath(D)))


if __name__ == '__main__':
    main()
