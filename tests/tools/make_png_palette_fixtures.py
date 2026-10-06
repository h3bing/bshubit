#!/usr/bin/env python3
# 生成 tests/data/png/ 下的调色板 / 灰度+alpha 夹具（png_palette 门禁用），
# 全部 8 位色深、滤波标记恒 0（与 make_png_interlace_fixtures.py 同风格）。
#
# 放行档（decode 必须解出且像素逐字节精确）：
#   pal_3x2.png        色型 3 + PLTE 四色 → 展开 RGB（ch=3）
#   pal_trns_3x2.png   同上 + tRNS 逐项 alpha → 展开 RGBA（ch=4）
#   graya_3x2.png      色型 4（灰度+alpha）→ GRAYA（ch=2）
# 拒档（decode 必须回空指针，明拒或不支持都要拒）：
#   pal_noplte_3x2.png     色型 3 无 PLTE（索引无表可查）
#   pal_badindex_3x2.png   索引越出 PLTE 项数（必须回 0 而不是错图）
#   pal_depth4_3x2.png     色型 3 但位深 4（子字节位深仍不支持）
#   gray_trns_3x2.png      色型 0 带 tRNS 透明键（静默忽略 = 错图，明拒）
#   gray_plte_3x2.png      色型 0 带 PLTE（规范违规组合，明拒）
#
# 为什么入库而不是门禁现生成：与交织夹具同一理由 —— 门禁要能离线/异机复现，
# 而 zlib 的压缩输出随版本变化。
import zlib, struct, os

PLTE = bytes([200, 30, 10,   40, 160, 80,   10, 120, 220,   250, 200, 0])
PIX  = [0, 1, 2, 3, 0, 1]          # 3×2 的索引（行优先）
TRNS = bytes([0, 128, 255, 60])     # 四项 alpha


def chunk(t: bytes, d: bytes) -> bytes:
    c = t + d
    return struct.pack('>I', len(d)) + c + struct.pack('>I', zlib.crc32(c) & 0xffffffff)


def body(pix: bytes, rowbytes: int) -> bytes:
    rows = b''
    for y in range(2):
        rows += b'\x00' + pix[y * rowbytes:(y + 1) * rowbytes]
    return rows


def png(W, H, color, depth=8, plte=None, trns=None, pix=None, ch=3):
    rowbytes = W * ch
    assert len(pix) == 2 * rowbytes, f'pix len {len(pix)} != rows {2 * rowbytes}'
    ihdr = struct.pack('>IIBBBBB', W, H, depth, color, 0, 0, 0)
    out = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', ihdr)
    if plte is not None:
        out += chunk(b'PLTE', plte)
    if trns is not None:
        out += chunk(b'tRNS', trns)
    out += chunk(b'IDAT', zlib.compress(body(pix, rowbytes), 9)) + chunk(b'IEND', b'')
    return out


def main():
    D = os.path.join(os.path.dirname(__file__), '..', 'data', 'png')
    os.makedirs(D, exist_ok=True)
    files = {
        'pal_3x2.png':      png(3, 2, 3, ch=1, plte=PLTE, pix=bytes(PIX)),
        'pal_trns_3x2.png': png(3, 2, 3, ch=1, plte=PLTE, trns=TRNS, pix=bytes(PIX)),
        'graya_3x2.png':    png(3, 2, 4, ch=2,
                                pix=bytes([0, 255, 80, 60, 200, 128, 30, 10, 250, 200, 140, 0])),
        'pal_noplte_3x2.png':   png(3, 2, 3, ch=1, pix=bytes(PIX)),
        'pal_badindex_3x2.png': png(3, 2, 3, ch=1, plte=PLTE, pix=bytes([0, 1, 7, 3, 0, 1])),
        'pal_depth4_3x2.png':   png(3, 2, 3, ch=1, depth=4, plte=PLTE, pix=bytes([0, 1, 2, 3, 0, 1])),
        'gray_trns_3x2.png':    png(3, 2, 0, ch=1, trns=b'\x00\x80', pix=bytes([5, 10, 15, 20, 25, 30])),
        'gray_plte_3x2.png':    png(3, 2, 0, ch=1, plte=PLTE, pix=bytes([5, 10, 15, 20, 25, 30])),
    }
    for name, data in files.items():
        with open(os.path.join(D, name), 'wb') as f:
            f.write(data)
        print('wrote', name, len(data), 'bytes')


if __name__ == '__main__':
    main()