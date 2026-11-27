import os as _os
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
import bz2

def bits_of(data):
    bits = []
    for b in data:
        for j in range(7, -1, -1):
            bits.append((b >> j) & 1)
    return bits

raw = open(_ROOT + "/tests/data/lz4/text.raw", "rb").read()
ref = bz2.compress(raw, 9)
mine = open("/tmp/py_huff.bz2", "rb").read()

ref_bits = bits_of(ref)
mine_bits = bits_of(mine)

print("ref bits:", len(ref_bits), "mine bits:", len(mine_bits))

offset = 32
pos = offset
diff_count = 0
context = 40
while pos < min(len(ref_bits), len(mine_bits)) and diff_count < 10:
    if ref_bits[pos] != mine_bits[pos]:
        print("DIFF at bit %d (byte %d): ref=%d mine=%d" % (pos, pos // 8, ref_bits[pos], mine_bits[pos]))
        ctx_start = max(0, pos - context)
        ctx_end = min(len(ref_bits), pos + context)
        r = "".join(str(b) for b in ref_bits[ctx_start:ctx_end])
        m = "".join(str(b) for b in mine_bits[ctx_start:ctx_end])
        print("  ref[%d:%d]: %s" % (ctx_start, ctx_end, r))
        print("  mine[%d:%d]: %s" % (ctx_start, ctx_end, m))
        diff_count += 1
    pos += 1

print("Total diffs found: %d" % diff_count)
