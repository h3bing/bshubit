#!/usr/bin/env python3
# 生成 tests/data/gif/ 下的 GIF 夹具（gif 门禁用）。
# 手写 GIF87a/89a：逻辑屏幕描述符、全局/局部调色板、图文控制扩展（透明色）、
# 图像描述符、LZW 最小码长、数据子块。LZW 用小而直白的编码器写出，再用 Pillow
# （独立实现）解回来断言索引一致 —— 「我编的它认」才入库。
#
# 放行档（tests/cases/gif.bs 里的期望像素见该文件）：
#   gif_global_2x2.gif    全局调色板 4 色，索引 0,1,2,3
#   gif_local_3x2.gif     无全局表、局部表 4 色，索引 0,1,2,0,1,2
#   gif_interlace_8x8.gif 交织，索引 (x+y)%4
#   gif_trans_2x2.gif     透明色索引 0（89a + GCE）
#   gif_big_128x128.gif   大图，索引 (x*37+y*53+x*y*11)%4（压 LZW 码长成长）
#   gif_mcs8_2x2.gif      256 项调色板 → 最小码长 8
# 拒档（decode 必须回空指针）：
#   rej_magic.gif   魔数版本 "GIF88a"
#   rej_nopal.gif   无全局表也无局部表
#   rej_trunc.gif   文件截断
#   rej_badmcs.gif  最小码长 1（不在 2..8）
#   rej_badidx.gif  调色板 2 项却出现索引 3
#   rej_nosep.gif   首字节不是 'G'
#   rej_noend.gif   缺 END 码
import os
import struct

D = os.path.join(os.path.dirname(__file__), '..', 'data', 'gif')

PAL4 = [(10, 20, 30), (40, 50, 60), (70, 80, 90), (100, 110, 120)]
PAL2 = [(255, 0, 0), (0, 255, 0)]


def table_bits(ncolors):
    bits = 1
    while (1 << bits) < ncolors:
        bits += 1
    return bits


def pal_bytes(pal, size):
    out = bytearray()
    for i in range(size):
        if i < len(pal):
            r, g, b = pal[i]
        else:
            r = g = b = 0
        out += bytes([r, g, b])
    return bytes(out)


class BitWriter:
    def __init__(self):
        self.acc = 0
        self.n = 0
        self.out = bytearray()

    def write(self, code, size):
        for i in range(size):
            bit = (code >> i) & 1
            self.acc |= bit << self.n
            self.n += 1
            if self.n == 8:
                self.out.append(self.acc & 0xFF)
                self.acc = 0
                self.n = 0

    def finish(self):
        if self.n > 0:
            self.out.append(self.acc & 0xFF)
            self.acc = 0
            self.n = 0
        return bytes(self.out)


def lzw(indices, mcs, emit_end=True):
    clear = 1 << mcs
    end = clear + 1
    w = BitWriter()
    csize = mcs + 1
    d = {}
    nxt = end + 1
    w.write(clear, csize)
    prev = None
    for k in indices:
        if prev is None:
            prev = k
            continue
        key = (prev, k)
        if key in d:
            prev = d[key]
            continue
        w.write(prev, csize)
        d[key] = nxt
        nxt += 1
        if nxt > (1 << csize) and csize < 12:
            csize += 1
        if nxt == 4096:
            w.write(clear, csize)
            d = {}
            nxt = end + 1
            csize = mcs + 1
        prev = k
    if prev is not None:
        w.write(prev, csize)
    if emit_end:
        w.write(end, csize)
    return w.finish()


def interlace_order(h):
    order = []
    for start, step in [(0, 8), (4, 8), (2, 4), (1, 2)]:
        y = start
        while y < h:
            order.append(y)
            y += step
    return order


def storage_indices(indices, w, h, interlace):
    if not interlace:
        return list(indices)
    out = []
    for y in interlace_order(h):
        out.extend(indices[y * w:(y + 1) * w])
    return out


def subblocks(codes):
    out = bytearray()
    i = 0
    while i < len(codes):
        chunk = codes[i:i + 255]
        out += bytes([len(chunk)]) + chunk
        i += 255
    out += b'\x00'
    return bytes(out)


def build(w, h, indices, gp=None, lp=None, trans=None, interlace=False, mcs_override=None, emit_end=True, no_pal=False):
    out = bytearray()
    out += b'GIF89a'
    gct_flag = 1 if (gp is not None and not no_pal) else 0
    gbits = table_bits(len(gp)) if gp else 1
    packed = (gct_flag << 7) | (0b111 << 4) | ((gbits - 1) & 7)
    out += struct.pack('<HHBBB', w, h, packed, 0, 0)
    if gct_flag:
        out += pal_bytes(gp, 1 << gbits)
    if trans is not None:
        out += bytes([0x21, 0xF9, 0x04, 0x01, 0, 0, trans, 0])
    lbits = table_bits(len(lp)) if lp else 1
    ipacked = ((1 if lp else 0) << 7) | ((1 if interlace else 0) << 6) | ((lbits - 1) & 7)
    out += bytes([0x2C]) + struct.pack('<HHHH', 0, 0, w, h) + bytes([ipacked])
    if lp:
        out += pal_bytes(lp, 1 << lbits)
    tbl = lp if lp else gp
    mcs = mcs_override if mcs_override is not None else max(table_bits(len(tbl)), 2)
    out += bytes([mcs])
    data = storage_indices(indices, w, h, interlace)
    out += subblocks(lzw(data, mcs, emit_end=emit_end))
    out += b'\x3B'
    return bytes(out)


FILES = {}

FILES['gif_global_2x2.gif'] = build(2, 2, [0, 1, 2, 3], gp=PAL4)

FILES['gif_local_3x2.gif'] = build(3, 2, [0, 1, 2, 0, 1, 2], lp=PAL4)

idx_i = []
for y in range(8):
    for x in range(8):
        idx_i.append((x + y) % 4)
FILES['gif_interlace_8x8.gif'] = build(8, 8, idx_i, gp=PAL4, interlace=True)

FILES['gif_trans_2x2.gif'] = build(2, 2, [0, 1, 2, 3], gp=PAL4, trans=0)

idx_b = []
for y in range(128):
    for x in range(128):
        idx_b.append((x * 37 + y * 53 + x * y * 11) % 4)
FILES['gif_big_128x128.gif'] = build(128, 128, idx_b, gp=PAL4)

PAL256 = [(i, (i * 3) % 256, (i * 7) % 256) for i in range(256)]
FILES['gif_mcs8_2x2.gif'] = build(2, 2, [0, 1, 2, 3], gp=PAL256)

# 拒档
base = build(2, 2, [0, 1, 2, 3], gp=PAL4)
FILES['rej_magic.gif'] = base[:4] + b'88a' + base[7:]
FILES['rej_nosep.gif'] = b'X' + base[1:]
FILES['rej_trunc.gif'] = base[:-3]
FILES['rej_badmcs.gif'] = build(2, 2, [0, 1, 2, 3], gp=PAL4, mcs_override=1)
FILES['rej_badidx.gif'] = build(2, 2, [3, 3, 3, 3], gp=PAL2)
FILES['rej_nopal.gif'] = build(2, 2, [0, 1, 2, 3], gp=PAL4, no_pal=True)
FILES['rej_noend.gif'] = build(2, 2, [0, 1, 2, 3], gp=PAL4, emit_end=False)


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
        got = list(im.convert('RGB').get_flattened_data())
        w, h = im.size
        idxs = im.tobytes()  # P 模式原始索引
        want = []
        pal = im.getpalette()
        for i in idxs:
            want.append((pal[i * 3], pal[i * 3 + 1], pal[i * 3 + 2]))
        assert got == want, name
        checked += 1
    return checked


def main():
    os.makedirs(D, exist_ok=True)
    for name, data in sorted(FILES.items()):
        with open(os.path.join(D, name), 'wb') as f:
            f.write(data)
    n = validate()
    print('wrote %d gif fixtures to %s, PIL 自检通过 %d' % (len(FILES), os.path.normpath(D), n))


if __name__ == '__main__':
    main()
