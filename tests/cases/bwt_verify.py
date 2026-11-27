# Verify BWT forward transform correctness
# Strategy: decode reference bz2 → get raw → RLE1 → BWT forward
# Compare origPtr and last column with reference stream decoded BWT info
import os as _os
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
import bz2

raw = open(_ROOT + "/tests/data/lz4/text.raw", "rb").read()
ref_bz2 = open(_ROOT + "/tests/data/bzip2/text.bz2", "rb").read()

# RLE1: text has no runs >=4, so output == input
rle_out = raw
print("RLE1: raw==rle (no runs>=4)", len(raw), "bytes")

# BWT forward using Python sorted with tie-breaking
n = len(rle_out)
# Create rotations as (rotation_string, original_index)
rotations = [(rle_out[i:] + rle_out[:i], i) for i in range(n)]
# Sort: primary key is the byte string, secondary key is index (stable sort)
rotations.sort(key=lambda x: x[0])
last = bytes(rle_out[(i + n - 1) % n] for _, i in rotations)
op = [i for idx, (_, i) in enumerate(rotations) if i == 0][0]
print("BWT forward: origPtr=%d last[:20]=%s" % (op, last[:20].hex()))
print("Reference origPtr=439")

# Also try with index as tiebreaker
rotations2 = [(rle_out[i:] + rle_out[:i], i) for i in range(n)]
rotations2.sort(key=lambda x: (x[0], x[1]))
last2 = bytes(rle_out[(i + n - 1) % n] for _, i in rotations2)
op2 = [idx for idx, (_, i) in enumerate(rotations2) if i == 0][0]
print("BWT forward (index tiebreak): origPtr=%d" % op2)

# Decode reference bz2 to confirm it decompresses correctly
decoded = bz2.decompress(ref_bz2)
print("\nbz2.decompress OK, eq_raw:", decoded == raw)

# Now verify: if we BWT our raw, can we still reconstruct it?
# Test with inverse BWT
print("\n=== Inverse BWT sanity check ===")
def ibwt(last_col, orig_ptr):
    n = len(last_col)
    # Count occurrences of each byte
    count = [0] * 256
    for b in last_col:
        count[b] += 1
    # Cumulative counts (prefix sum)
    total = 0
    for i in range(256):
        count[i], total = total, total + count[i]
    # Build next array (LF mapping)
    next_arr = [0] * n
    pos = [0] * 256
    for i in range(256):
        pos[i] = count[i]
    for i in range(n):
        b = last_col[i]
        next_arr[pos[b]] = i
        pos[b] += 1
    # Reconstruct
    result = bytearray(n)
    idx = orig_ptr
    for i in range(n - 1, -1, -1):
        idx = next_arr[idx]
        result[i] = last_col[idx]
    return bytes(result)

reconstructed = ibwt(last, op)
print("IBWT self-check: eq_rle:", reconstructed == rle_out)

# Test on reference's origPtr with our last column
reconstructed2 = ibwt(last, 439)
print("IBWT with ref origPtr(439) on our last: eq_rle:", reconstructed2 == rle_out)

# Test on our last with correct origPtr
print("\n=== Detailed comparison ===")
print("Our origPtr vs ref: %d vs 439, diff=%d" % (op, op - 439))
print("This means rotations starting at position 400 and 439 compare equal?")
print("Let's check:")
r400 = rle_out[400:] + rle_out[:400]
r439 = rle_out[439:] + rle_out[:439]
print("rot[400]==rot[439]:", r400 == r439)
print("If True, tiebreaking matters. Let's check how many equal rotations:")
all_rots = [rle_out[i:] + rle_out[:i] for i in range(n)]
from collections import Counter
c = Counter(all_rots)
multi = {k: v for k, v in c.items() if v > 1}
print("Rotations appearing >1 time:", len(multi))
if multi:
    for k, v in list(multi.items())[:3]:
        print("  appears", v, "times, first 10 bytes:", k[:10])
