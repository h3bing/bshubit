#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 tests/data/png/ 下的**位深 16** 夹具（png_depth16 门禁用）。

为什么单独一张表：`png_decode` 的位深 16 一路（灰 / 彩 / RGBa 收，灰+alpha、
调色板、16+Adam7、非 {8,16} 位深拒）**此前没有任何夹具**，而「没人看」正是它写出
堆越界的地方 —— `hub_image_create` 被按位深 8 分配，逐行却按 2 字节/样本写，
**每解一张 16-bit PNG 就是一次越界写**（bug.md §284）。

夹具形状（全部滤波法 0，除 `d16_rgb_sub_2x2` 用 Sub 以钉 bpp=2×样本数）：
  放行档（decode 必须解出，且逐样本**精确**）：
    d16_gray_3x2.png      色型 0 + 位深 16 → GRAY，ch=1，6 个 u16 样本
    d16_rgb_2x2.png       色型 2 + 位深 16 → RGB，ch=3，12 个 u16 样本
    d16_rgba_2x2.png      色型 6 + 位深 16 → RGBA，ch=4，16 个 u16 样本
    d16_rgb_sub_2x2.png   同 rgb_2x2 的样本，但每行滤波标记 = 1（Sub）
  拒档（decode 必须回空指针）：
    d16_graya_2x2.png     色型 4 + 位深 16：留待独立裁判（头注那一档之外）
    d16_pal_2x2.png       色型 3 + 位深 16：调色板位深上限是 8，规范组合就不成立
    d16_ilv_4x4.png       位深 16 + Adam7：交织 × 16-bit 是「没人验过的组合」⇒ 明拒
    d12_rgb_2x2.png       位深 12：`位深 ∈ {8,16}` 那道闸的另一半，不放行也不误收
    d4_gray_4x4.png       位深 4（灰）：同上，子字节位深本层不支持

真值的两腿（§209：裁判必须是别人）：
  · **Pillow 读回**钉结构（尺寸/模式）与每样本**高字节**；
  · **低字节**由这张显式样本表钉死：样本 = `hi*256 + lo`，`lo` 与 `hi` 取不同值，
    于是「按 8-bit 读」「端序读反」「窄化成高字节」三种错法都会撞上具体数字。
  · 表里的数**逐格手写**（不是公式生成），门禁案里再手抄一遍 —— 抄错会让两边
    同时错的可能很小，而公式在两边各实现一次反而更容易各自腐烂。

用法：python3 tests/tools/make_png_depth16_fixtures.py
      （三方对表不过就一个字节都不写；写完打印期望样本表，供案里手抄）
"""
import os
import struct
import sys
import zlib

D = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                  '..', 'data', 'png'))

SIG = b'\x89PNG\r\n\x1a\n'

# ================================================================
# 一、显式样本表（放行档）
# ================================================================
# 每个样本都是 (hi, lo) 两个不同的小值：高字节给 Pillow 那条腿、低字节给构造表那条腿
GRAY = [0x03E8, 0xFFFF, 0x8000, 0x0102, 0x0001, 0x0000]          # 1000, 65535, 32768, 258, 1, 0
RGB = [0x012C, 0x0258, 0x0384, 0xFFFF, 0x0000, 0x8000,           # 300, 600, 900, 65535, 0, 32768
       0x0080, 0x1F40, 0x0BB8, 0x00FF, 0x0100, 0xFFFE]           # 128, 8000, 3000, 255, 256, 65534
RGBA = [0x012C, 0x0258, 0x0384, 0xFFFF, 0x9C00, 0x4B00,         # 300, 600, 900, 65535, 39936, 19200
        0xA6C0, 0x03A4, 0x00FF, 0x0100, 0xFFFE, 0x7FFF,
        0x0000, 0x8000, 0xFFFF, 0x0001]


def chunk(t: bytes, d: bytes) -> bytes:
    c = t + d
    return struct.pack('>I', len(d)) + c + struct.pack('>I', zlib.crc32(c) & 0xffffffff)


def samples_be(vals) -> bytes:
    """u16 样本 → **大端**字节串（PNG 的位深 16 就是每样本 2 字节大端）。"""
    out = bytearray()
    for v in vals:
        assert 0 <= v <= 0xFFFF, v
        out += struct.pack('>H', v)
    return bytes(out)


def sub_filter(row: bytes, bpp: int) -> bytes:
    """PNG Sub 滤波： Recon(x) - Recon(x-bpp)，x<bpp 时减 0。解码器按 bpp 还原，
    所以这一格钉的是「16-bit 的 bpp = 2×样本数」而不是 8-bit 那个值。"""
    out = bytearray(len(row))
    for i in range(len(row)):
        left = row[i - bpp] if i >= bpp else 0
        out[i] = (row[i] - left) & 0xFF
    return bytes(out)


def png(w, h, depth, color, vals, interlace=0, filt=0, plte=None, extra_rows=None):
    """单帧、非动画、滤波法 0 或 Sub(1) 的 PNG。`vals` 是 u16 样本序列（位深 16）
    或 u8 样本序列（位深 8/4 —— 只用于拒档，故不接受期望）。"""
    ssz = 2 if depth == 16 else 1
    ch = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color]
    rowbytes = w * ch * ssz
    if depth == 4:
        rowbytes = (w + 1) // 2                       # 子字节：每行 4 像素一字节
    assert extra_rows is None or len(extra_rows) == h
    rows = b''
    raw = samples_be(vals) if ssz == 2 else bytes(vals)
    for y in range(h):
        line = raw[y * rowbytes:(y + 1) * rowbytes]
        assert len(line) == rowbytes, (y, len(line), rowbytes)
        if filt == 1:
            line = sub_filter(line, ch * ssz)
        rows += bytes([filt]) + line
    ihdr = struct.pack('>IIBBBBB', w, h, depth, color, 0, 0, interlace)
    out = SIG + chunk(b'IHDR', ihdr)
    if plte is not None:
        out += chunk(b'PLTE', plte)
    out += chunk(b'IDAT', zlib.compress(rows, 9)) + chunk(b'IEND', b'')
    return out


# ================================================================
# 二、拒档样本（只要结构合法，值不需要有意义）
# ================================================================
GRAYA16 = png(2, 2, 16, 4, [0x0100, 0x0200, 0x0300, 0x0400,
                            0x0500, 0x0600, 0x0700, 0x0800])
PAL16 = png(2, 2, 16, 3, [0x0001, 0x0002, 0x0003, 0x0000],
            plte=bytes([10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120]))
ILV16 = SIG + chunk(b'IHDR', struct.pack('>IIBBBBB', 4, 4, 16, 2, 0, 0, 1)) + \
    chunk(b'IDAT', zlib.compress(b'\x00' * (7 * (4 * 3 * 2 + 1)), 9)) + chunk(b'IEND', b'')
D12 = png(2, 2, 12, 2, [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11])       # 位深 12：本层不收
D4 = png(4, 4, 4, 0, [0x12, 0x34, 0x56, 0x78, 0x9a, 0xbc, 0xde, 0xf0])   # 位深 4：本层不收


# ================================================================
# 三、三方对表：Pillow 读回钉结构与高字节
# ================================================================
def pil_check(name, data, exp_vals, w, h, ch, deep=True):
    """让 Pillow 解一遍我们写的字节：模式/尺寸/高字节必须与构造表一致。
    低字节 Pillow 不给（RGB/RGBA 会被它窄化到 8-bit），所以那一腿由显式表钉。"""
    from io import BytesIO
    from PIL import Image
    im = Image.open(BytesIO(data))
    im.load()
    assert im.size == (w, h), (name, 'size', im.size)
    px = list(im.getdata())
    if im.mode == 'I;16':
        got = [p & 0xFFFF for p in px]
        want = [v for v in exp_vals]
        assert got == want, (name, 'I;16 全样本', got, want)
    elif im.mode in ('RGB', 'RGBA'):
        ssz = 2 if deep else 1
        got = []
        for p in px:
            for c in range(ch):
                v = p[c]
                got.append(v * 256 if ssz == 2 else v)
        want = [(v // 256) * 256 for v in exp_vals]
        assert got == want, (name, '高字节', got, want)
    else:
        raise AssertionError((name, 'Pillow 模式不在预料内', im.mode))
    return im.mode


def main():
    try:
        import PIL  # noqa: F401
    except ImportError:
        print('!! 没有 Pillow ⇒ 拿不到第三方裁判，一个字节都不写')
        return 1
    ACCEPT = [
        ('d16_gray_3x2', png(3, 2, 16, 0, GRAY), GRAY, 3, 2, 1),
        ('d16_rgb_2x2', png(2, 2, 16, 2, RGB), RGB, 2, 2, 3),
        ('d16_rgba_2x2', png(2, 2, 16, 6, RGBA), RGBA, 2, 2, 4),
        ('d16_rgb_sub_2x2', png(2, 2, 16, 2, RGB, filt=1), RGB, 2, 2, 3),
    ]
    for (name, data, vals, w, h, ch) in ACCEPT:
        mode = pil_check(name, data, vals, w, h, ch)
        print('%-18s Pillow mode=%-6s 样本 %d' % (name, mode, len(vals)))
    REJECT = [
        ('d16_graya_2x2', GRAYA16), ('d16_pal_2x2', PAL16), ('d16_ilv_4x4', ILV16),
        ('d12_rgb_2x2', D12), ('d4_gray_4x4', D4),
    ]
    for (name, data) in REJECT:
        with open(os.path.join(D, name + '.png'), 'wb') as f:
            f.write(data)
        print('%-18s 拒档 %d 字节' % (name, len(data)))
    for (name, data, vals, w, h, ch) in ACCEPT:
        with open(os.path.join(D, name + '.png'), 'wb') as f:
            f.write(data)
        print('%-18s 放行 %d 字节' % (name, len(data)))
    print('--- 期望样本（供案里手抄）---')
    for label, vals in (('GRAY', GRAY), ('RGB', RGB), ('RGBA', RGBA)):
        print('%s: %s' % (label, ', '.join(str(v) for v in vals)))
    print('目录：%s' % D)
    return 0


if __name__ == '__main__':
    sys.exit(main())
