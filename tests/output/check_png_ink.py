import zlib
import struct
import sys


def read_png(p):
    d = open(p, 'rb').read()
    pos = 8
    idat = b''
    w = 0
    h = 0
    while pos < len(d):
        ln = struct.unpack('>I', d[pos:pos + 4])[0]
        typ = d[pos + 4:pos + 8]
        body = d[pos + 8:pos + 8 + ln]
        if typ == b'IHDR':
            w, h = struct.unpack('>II', body[:8])
        elif typ == b'IDAT':
            idat += body
        pos += 12 + ln
    raw = zlib.decompress(idat)
    stride = w * 3
    out = bytearray()
    prev = bytearray(stride)
    q = 0
    for y in range(h):
        f = raw[q]
        q += 1
        line = bytearray(raw[q:q + stride])
        q += stride
        for i in range(stride):
            a = line[i - 3] if i >= 3 else 0
            b = prev[i]
            c = prev[i - 3] if i >= 3 else 0
            if f == 1:
                line[i] = (line[i] + a) & 255
            elif f == 2:
                line[i] = (line[i] + b) & 255
            elif f == 3:
                line[i] = (line[i] + ((a + b) >> 1)) & 255
            elif f == 4:
                pp = a + b - c
                pa = abs(pp - a)
                pb = abs(pp - b)
                pc = abs(pp - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 255
        out += line
        prev = line
    return w, h, bytes(out)


for p in sys.argv[1:]:
    w, h, px = read_png(p)
    ink = 0
    rows = set()
    for i in range(0, len(px), 3):
        r = px[i]
        g = px[i + 1]
        b = px[i + 2]
        if not (r > 245 and g > 245 and b > 245):
            ink += 1
            rows.add((i // 3) // w)
    print('%-38s w=%d h=%d ink_px=%d ink_rows=%d' % (p, w, h, ink, len(rows)))
