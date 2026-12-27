# Minimal manual bzip2 encoder - encode single character 'A'
# Goal: produce a valid bzip2 stream that python bz2 can decompress
# Using fixed Kraft-valid code lengths: [2,2,2,2] for alpha_size=4
# —— 路径唯一真相：config/paths.conf（tests/paths.sh 的 py 侧镜像，2026-12-27 裁定）——
def _bsh_temp():
    from pathlib import Path
    p = Path(__file__).resolve().parent
    while not (p / "config" / "paths.conf").is_file():
        if p.parent == p:
            raise FileNotFoundError("bshubit root: config/paths.conf not found")
        p = p.parent
    d = ".temp"
    for ln in (p / "config" / "paths.conf").read_text(encoding="utf-8").splitlines():
        ln = ln.strip()
        if ln and not ln.startswith("#") and "=" in ln:
            k, _, v = ln.partition("=")
            if k.strip() == "TEMP_DIR":
                d = v.strip()
    t = p / d
    t.mkdir(parents=True, exist_ok=True)
    return t
_TEMP = _bsh_temp()
import bz2

def bits_to_bytes(bits):
    while len(bits) % 8:
        bits.append(0)
    out = bytearray()
    for i in range(0, len(bits), 8):
        v = 0
        for j in range(8):
            v = (v << 1) | bits[i + j]
        out.append(v)
    return bytes(out)

def pb(bits, v, n):
    for i in range(n - 1, -1, -1):
        bits.append((v >> i) & 1)

# Input: single byte 0x41 ('A')
data = b'A'
print("Input:", data)

# RLE1: 1 byte, no runs >= 4, output = input
rle = data
print("RLE1:", rle)

# BWT: 1 byte → 1 rotation
n = len(rle)
rotations = [(rle[i:] + rle[:i], i) for i in range(n)]
rotations.sort(key=lambda x: (x[0], x[1]))
last = bytes(rle[(i + n - 1) % n] for _, i in rotations)
op = [j for j, (_, i) in enumerate(rotations) if i == 0][0]
print("BWT last:", last.hex(), "origPtr:", op)

# Verify IBWT
count = [0] * 256
for b in last:
    count[b] += 1
total = 0
first_pos = [0] * 256
for i in range(256):
    first_pos[i] = total
    total += count[i]
next_arr = [0] * n
pos = first_pos.copy()
for i in range(n):
    b = last[i]
    next_arr[pos[b]] = i
    pos[b] += 1
recovered = bytearray(n)
p = next_arr[op]
for k in range(n):
    recovered[k] = last[p]
    p = next_arr[p]
print("IBWT self-check:", bytes(recovered) == rle)

# Alphabet
used = sorted(set(rle))
nused = len(used)
alpha_size = nused + 2
print("used:", [hex(x) for x in used], "nused:", nused, "alpha_size:", alpha_size)

# MTF + RLE2
seq = bytearray(used)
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
            syms.append(d - 1)
            zr = (zr - d) // 2
        syms.append(v + 1)
        mtf.pop(v)
        mtf.insert(0, b)
while zr > 0:
    d = ((zr - 1) & 1) + 1
    syms.append(d - 1)
    zr = (zr - d) // 2
syms.append(alpha_size - 1)  # EOB
print("syms:", syms)

# Fixed code lengths: Kraft-valid for alpha_size=4, L=2 for all
# cnt[2]=4, 4 ≤ 2^2 ✓
lens = [2, 2, 2, 2]

# Build canonical codes
cnt = [0] * 21
for L in lens:
    cnt[L] += 1
first = [0] * 21
for L in range(2, 21):
    first[L] = (first[L - 1] + cnt[L - 1]) * 2
code_val = [0] * alpha_size
assigned = [0] * 21
for ai in range(alpha_size):
    L = lens[ai]
    code_val[ai] = assigned[L]
    assigned[L] += 1
print("code_val:", code_val)  # Should be [0, 1, 2, 3]

# Block CRC
bcrc = 0xFFFFFFFF
for b in data:
    c = bcrc
    c ^= b << 24
    for _ in range(8):
        c = ((c << 1) ^ 0x04C11DB7) & 0xFFFFFFFF if c & 0x80000000 else (c << 1) & 0xFFFFFFFF
    bcrc = c
bcrc ^= 0xFFFFFFFF
print("bcrc:", hex(bcrc))

# Build bitstream
bits = []

# Stream header
bits.extend([0, 1, 0, 0, 0, 0, 1, 0])  # 'B' = 0x42
bits.extend([0, 1, 0, 1, 1, 0, 1, 0])  # 'Z' = 0x5A
bits.extend([0, 1, 1, 0, 1, 0, 0, 0])  # 'h' = 0x68
bits.extend([0, 0, 1, 1, 1, 0, 0, 1])  # '9' = 0x39

# Block magic
pb(bits, 0x31415926, 32)
pb(bits, 0x5359, 16)

# Block CRC
pb(bits, (bcrc >> 24) & 255, 8)
pb(bits, (bcrc >> 16) & 255, 8)
pb(bits, (bcrc >> 8) & 255, 8)
pb(bits, bcrc & 255, 8)

# Randomized = 0
pb(bits, 0, 1)

# origPtr
pb(bits, op, 24)

# Bitmap: only byte 0x41 (65) → group 4 (64-79), bit 15-4 = 11
# gmap: bit 15=0, 14=0, 13=0, 12=0, 11=1 (group 4)
gmap = 0
for g in range(16):
    if any((g * 16 + h) in set(rle) for h in range(16)):
        gmap |= 1 << (15 - g)
pb(bits, gmap, 16)

# Per-group bitmaps
for g in range(16):
    if gmap & (1 << (15 - g)):
        bm = 0
        for h in range(16):
            if (g * 16 + h) in set(rle):
                bm |= 1 << (15 - h)
        pb(bits, bm, 16)

# Groups and selectors
ngroups = 2
nsel = max(1, (len(syms) + 49) // 50)
pb(bits, ngroups, 3)
pb(bits, nsel, 15)
for _ in range(nsel):
    pb(bits, 0, 1)  # Selector: group 0

# Huffman tables: delta encode lens for each group
for gi in range(ngroups):
    cur = lens[0]
    pb(bits, cur, 5)
    for L in lens:
        while cur != L:
            pb(bits, 1, 1)
            if cur < L:
                cur += 1
                pb(bits, 0, 1)
            else:
                cur -= 1
                pb(bits, 1, 1)
        pb(bits, 0, 1)  # d=0

# Symbol stream
for s in syms:
    L = lens[s] if s < len(lens) else 1
    cv = code_val[s] if s < len(code_val) else 0
    pb(bits, cv, L)

# EOS
pb(bits, 0x17724538, 32)
pb(bits, 0x5090, 16)

# Combined CRC for single-block stream
crc_all = bcrc  # For single block, crc_all = bcrc (since initial crc_all=0, (0<<1|0>>31)=0, 0^bcrc=bcrc)
pb(bits, (crc_all >> 24) & 255, 8)
pb(bits, (crc_all >> 16) & 255, 8)
pb(bits, (crc_all >> 8) & 255, 8)
pb(bits, crc_all & 255, 8)

# Convert to bytes
out = bits_to_bytes(bits)
print("\nEncoded", len(data), "->", len(out), "bytes")
print("Hex:", out.hex())

# Verify
open(str(_TEMP / "mini.bz2"), "wb").write(out)
try:
    d = bz2.decompress(out)
    print("bz2.decompress OK:", d, "eq:", d == data)
except Exception as e:
    print("bz2.decompress FAIL:", e)
    # Try python's reference for comparison
    ref = bz2.compress(data, 9)
    print("Ref hex:", ref.hex())
    print("Ref len:", len(ref))
    # Find first diff byte
    for i in range(min(len(out), len(ref))):
        if out[i] != ref[i]:
            print(f"First diff at byte {i}: mine={out[i]:#x} ref={ref[i]:#x}")
            print(f"  context mine: {out[max(0,i-2):i+5].hex()}")
            print(f"  context ref:  {ref[max(0,i-2):i+5].hex()}")
            break
