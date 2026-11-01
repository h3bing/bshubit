#!/usr/bin/env python3
# 生成 tests/data/png/ 下的 Adam7 夹具（png_interlace 门禁用）。
#
# 三类，每个尺寸各一份：
#   adam7_<W>x<H>.png         真实 Adam7（裸数据比 h*(w*ch+1) 长）
#   adam7_forged_<W>x<H>.png  **伪造等长版**：滤波标记全置 0 并截到恰好 h*(w*ch+1)
#                             —— 这一档危险：长度检查与「滤波标记值 5..255」两道同时失效，
#                             只有 IHDR 的 interlace 字段判定挡得住。修之前它会解出错图且不报错。
#   plain_<W>x<H>.png         非交织对照（必须仍解出；没有它，把 interlace 判成
#                             「一律拒绝」也能让「交织全拒」那一半绿）
#
# 为什么入库而不是门禁现生成：门禁要能离线/异机复现，而 zlib 的压缩输出随版本变化。
import zlib, struct, os

# Adam7 七趟的起点与步长（PNG 规范）
STARTS = [(0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4),
          (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2)]
SIZES = [(1, 1), (4, 4), (16, 16)]
CH = 3


def chunk(t: bytes, d: bytes) -> bytes:
    c = t + d
    return struct.pack('>I', len(d)) + c + struct.pack('>I', zlib.crc32(c) & 0xffffffff)


def pix(x, y, c):
    return (x * 40 + y * 9 + c * 7) & 255


def adam7_pass_dims(W, H, p):
    """该趟的 (宽, 高)；宽或高为 0 表示**该趟不产出任何数据**。"""
    x0, y0, dx, dy = p
    pw = (W - x0 + dx - 1) // dx if W > x0 else 0
    ph = (H - y0 + dy - 1) // dy if H > y0 else 0
    return pw, ph


def adam7_body(W, H):
    """**宽或高为 0 的趟整个跳过**（PNG 规范：那一趟不贡献任何字节）。

    早先这里对每一趟都先写一个滤波标记再进像素循环，于是 1×1 / 4×4 这种
    「有几趟落不到任何像素」的图会多出**空趟的行标记**（1×1 多 3 字节、4×4 多 1），
    裸数据长度与规范算得的对不上。真解按规范解交织时，长度对不上的那张会直接
    被 `raw_len != cap` 判死 —— 也就是**夹具自己不合规**，不是解码器的锅。
    """
    body = b''
    for p in STARTS:
        pw, ph = adam7_pass_dims(W, H, p)
        if pw == 0 or ph == 0:
            continue
        for j in range(ph):
            body += b'\x00'                     # 该趟每行的滤波标记
            for i in range(pw):
                x = p[0] + i * p[2]
                y = p[1] + j * p[3]
                for c in range(CH):
                    body += bytes([pix(x, y, c)])
    return body


def plain_body(W, H):
    rows = b''
    for y in range(H):
        rows += b'\x00' + bytes([pix(x, y, c) for x in range(W) for c in range(CH)])
    return rows


def png(W, H, interlace, body):
    ihdr = struct.pack('>IIBBBBB', W, H, 8, 2, 0, 0, interlace)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', ihdr)
            + chunk(b'IDAT', zlib.compress(body, 9)) + chunk(b'IEND', b''))


def main():
    D = os.path.join(os.path.dirname(__file__), '..', 'data', 'png')
    os.makedirs(D, exist_ok=True)
    for (W, H) in SIZES:
        a = adam7_body(W, H)
        plain_len = H * (W * CH + 1)
        forged = bytearray(a[:plain_len])
        for row in range(H):                      # 让 unfilter 读到的行首标记都是 0(None)
            forged[row * (W * CH + 1)] = 0
        for name, data in (
            (f'adam7_{W}x{H}.png', png(W, H, 1, a)),
            (f'adam7_forged_{W}x{H}.png', png(W, H, 1, bytes(forged))),
            (f'plain_{W}x{H}.png', png(W, H, 0, plain_body(W, H))),
        ):
            open(os.path.join(D, name), 'wb').write(data)
            print(f'{name}: {len(data)} 字节')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
