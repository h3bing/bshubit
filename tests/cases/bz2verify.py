# Verify each subsystem of bzip2 encoding independently
# Decode reference bz2 → get raw → re-encode → compare intermediate results
import os as _os
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
import bz2, struct


def rle1(b):
    """RLE1 encoding: >=4 consecutive same bytes → 4+1 count byte"""
    o = bytearray()
    i = 0
    while i < len(b):
        r = 1
        while i + r < len(b) and b[i + r] == b[i] and r < 259:
            r += 1
        if r >= 4:
            o += bytes([b[i]] * 4) + bytes([r - 4])
        else:
            o += bytes([b[i]] * r)
        i += r
    return bytes(o)


def bwt_simple(s):
    """BWT forward transform: sort rotations, emit last column + origPtr."""
    n = len(s)
    rots = sorted(range(n), key=lambda i: s[i:] + s[:i])
    last = bytes(s[(i + n - 1) % n] for i in rots)
    op = rots.index(0)
    return last, op


def mtf_rle2(last, seq):
    """MTF + RLE2: produce symbol sequence for Huffman coding."""
    mtf = bytearray(seq)
    zr = 0
    syms = []
    for b in last:
        v = mtf.index(b)
        if v == 0:
            zr += 1
        else:
            while zr > 0:
                d = ((zr - 1) & 1) + 1
                syms.append(("RUNA", "RUNB")[d - 1] if d == 2 else "RUNA")
                syms.append(d - 1)  # 0=RUNA, 1=RUNB symbol value
                zr = (zr - d) // 2
            syms.append(v + 1)  # literal symbol
            mtf.pop(v)
            mtf.insert(0, b)
    while zr > 0:
        d = ((zr - 1) & 1) + 1
        syms.append(0 if d == 1 else 1)
        zr = (zr - d) // 2
    syms.append(len(seq) + 1)  # EOB
    return [s for s in syms if isinstance(s, int)]


# Load test data
raw = open(_ROOT + "/tests/data/lz4/text.raw", "rb").read()
ref_bz2 = open(_ROOT + "/tests/data/bzip2/text.bz2", "rb").read()

print("=" * 60)
print("Step 1: Verify RLE1 output size")
print("=" * 60)
rle_out = rle1(raw)
print("raw:", len(raw), "rle1:", len(rle_out))
print("rle1 first 32 bytes:", rle_out[:32].hex())
print("rle1 unique bytes:", len(set(rle_out)))

print()
print("=" * 60)
print("Step 2: Verify BWT forward transform")
print("=" * 60)
bwt_last, orig_ptr = bwt_simple(rle_out)
print("bwt last column len:", len(bwt_last))
print("origPtr:", orig_ptr)
print("bwt last first 32 bytes:", bwt_last[:32].hex())

print()
print("=" * 60)
print("Step 3: Verify MTF+RLE2 symbol count")
print("=" * 60)
seq = sorted(set(rle_out))
print("alphabet size (used):", len(seq), "alpha_size (used+2):", len(seq) + 2)
syms = mtf_rle2(bwt_last, seq)
print("symbols count (incl EOB):", len(syms))
print("RUNA (0) count:", syms.count(0))
print("RUNB (1) count:", syms.count(1))
print("Literal+EOB count:", sum(1 for s in syms if s >= 2))

print()
print("=" * 60)
print("Step 4: Verify reference stream can be decoded by our BS decoder")
print("=" * 60)
# Decode reference to verify it matches raw
decoded = bz2.decompress(ref_bz2)
print("bz2.decompress OK, eq_raw:", decoded == raw)

print()
print("=" * 60)
print("Step 5: Parse reference stream block header fields")
print("=" * 60)


class BR:
    def __init__(s, data, start_pos=4):
        s.d = data
        s.p = start_pos
        s.b = 0
        s.c = 0

    def bit(s):
        if s.c == 0:
            s.b = s.d[s.p]
            s.p += 1
            s.c = 8
        s.c -= 1
        return (s.b >> s.c) & 1

    def bits(s, n):
        v = 0
        for _ in range(n):
            v = (v << 1) | s.bit()
        return v


r = BR(ref_bz2)
print("stream header:", ref_bz2[:4])
m48 = r.bits(48)
crc = r.bits(32)
rnd = r.bits(1)
op = r.bits(24)
print("block_magic=%x crc=%x randomized=%d origPtr=%d" % (m48, crc, rnd, op))

# bitmap
gmap = r.bits(16)
used = []
for g in range(16):
    if (gmap >> (15 - g)) & 1:
        bm = r.bits(16)
        for h in range(16):
            if (bm >> (15 - h)) & 1:
                used.append(g * 16 + h)
print("gmap=%x nused=%d used=%s" % (gmap, len(used), str(used[:10]) + "..." if len(used) > 10 else str(used)))

# groups and selectors
ng = r.bits(3)
ns = r.bits(15)
print("ngroups=%d nsel=%d" % (ng, ns))

sels = []
for i in range(min(ns, 50)):
    j = 0
    while j < ng and r.bit():
        j += 1
    if j < ng:
        sels.append(j)
print("first selectors:", sels[:10])

# code lengths for each group
for gi in range(ng):
    cur = r.bits(5)
    alpha_size = len(used) + 2
    lens = [0] * alpha_size
    for ai in range(alpha_size):
        while True:
            d = r.bit()
            if d == 0:
                break
            e = r.bit()
            if e == 0:
                cur += 1
            else:
                cur -= 1
        lens[ai] = cur
    cnt = {}
    for L in set(lens):
        cnt[L] = lens.count(L)
    print("group %d codelen init=%d distribution=%s" % (gi, lens[0] if lens else -1, str(dict(sorted(cnt.items())))))

print()
print("Compared to our: origPtr=%d vs ref=%d" % (orig_ptr, op))
