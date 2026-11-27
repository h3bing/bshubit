# bzip2 encoder with corrected IBWT + variable-length Huffman
# Fixed: IBWT now does next_arr[origPtr] first indirection (matching BS decoder)
import os as _os
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
import bz2

def rle1(b):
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

def bwt_forward(s):
    n = len(s)
    def rot_key(i):
        return s[i:] + s[:i]
    indices = sorted(range(n), key=lambda i: (rot_key(i), i))
    last = bytearray(n)
    for j, i in enumerate(indices):
        last[j] = s[(i + n - 1) % n]
    orig_ptr = indices.index(0)
    return bytes(last), orig_ptr

def ibwt(last, orig_ptr):
    """Inverse BWT matching BS decoder algorithm exactly."""
    n = len(last)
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
    result = bytearray(n)
    p = next_arr[orig_ptr]
    k = 0
    while k < n:
        result[k] = last[p]
        p = next_arr[p]
        k += 1
    return bytes(result)

def calc_lens(freq, alpha_size):
    if alpha_size <= 0:
        return []
    pairs = [(freq[i], i) for i in range(alpha_size)]
    pairs.sort(reverse=True)
    lens = [20] * alpha_size
    remaining = 1
    cur_len = 1
    idx = 0
    while idx < alpha_size and cur_len <= 20:
        available = remaining
        assigned = 0
        while assigned < available and idx < alpha_size:
            _, sym = pairs[idx]
            lens[sym] = cur_len
            assigned += 1
            idx += 1
        remaining = (remaining - assigned) * 2
        cur_len += 1
    for i in range(alpha_size):
        if lens[i] > 20:
            lens[i] = 20
    return lens

def encode_lens_delta(lens):
    if not lens:
        return []
    bits = []
    cur = lens[0]
    def pb(v, n):
        for i in range(n - 1, -1, -1):
            bits.append((v >> i) & 1)
    pb(cur, 5)
    for L in lens:
        while cur != L:
            pb(1, 1)
            if cur < L:
                cur += 1
                pb(0, 1)
            else:
                cur -= 1
                pb(1, 1)
        pb(0, 1)
    return bits

def enc_block(chunk):
    r = rle1(chunk)
    last, op = bwt_forward(r)
    recovered = ibwt(last, op)
    assert recovered == r, f"BWT/IBWT roundtrip failed: len(r)={len(r)} recovered[:20]={recovered[:20]!r}"
    seq = sorted(set(r))
    nused = len(seq)
    alpha_size = nused + 2
    mtf = bytearray(seq)
    zr = 0
    syms = []
    freq = [1] * alpha_size
    for b_val in last:
        v = mtf.index(b_val)
        if v == 0:
            zr += 1
        else:
            while zr > 0:
                d = ((zr - 1) & 1) + 1
                syms.append(d - 1)
                freq[d - 1] += 1
                zr = (zr - d) // 2
            syms.append(v + 1)
            freq[v + 1] += 1
            mtf.pop(v)
            mtf.insert(0, b_val)
    while zr > 0:
        d = ((zr - 1) & 1) + 1
        syms.append(d - 1)
        freq[d - 1] += 1
        zr = (zr - d) // 2
    syms.append(alpha_size - 1)
    freq[alpha_size - 1] += 1
    lens = calc_lens(freq, alpha_size)
    cnt = [0] * 21
    for L in lens:
        cnt[L] += 1
    code_val = [0] * alpha_size
    assigned = [0] * 21
    for ai in range(alpha_size):
        L = lens[ai]
        code_val[ai] = assigned[L]
        assigned[L] += 1
    bcrc = 0xFFFFFFFF
    for b_val in chunk:
        c = bcrc
        c ^= b_val << 24
        for _ in range(8):
            c = ((c << 1) ^ 0x04C11DB7) & 0xFFFFFFFF if c & 0x80000000 else (c << 1) & 0xFFFFFFFF
        bcrc = c
    bcrc ^= 0xFFFFFFFF
    total_bits = []
    def pb(v, n):
        for i in range(n - 1, -1, -1):
            total_bits.append((v >> i) & 1)
    pb(0x31415926, 32)
    pb(0x5359, 16)
    pb((bcrc >> 24) & 255, 8); pb((bcrc >> 16) & 255, 8)
    pb((bcrc >> 8) & 255, 8); pb(bcrc & 255, 8)
    pb(0, 1)
    pb(op, 24)
    used_set = set(r)
    gmap = 0
    for g in range(16):
        if any((g * 16 + h) in used_set for h in range(16)):
            gmap |= 1 << (15 - g)
    pb(gmap, 16)
    for g in range(16):
        if gmap & (1 << (15 - g)):
            bm = 0
            for h in range(16):
                if (g * 16 + h) in used_set:
                    bm |= 1 << (15 - h)
            pb(bm, 16)
    ngroups = 2
    nsel = max(1, (len(syms) + 49) // 50)
    pb(ngroups, 3)
    pb(nsel, 15)
    for _ in range(nsel):
        pb(0, 1)
    delta_bits = encode_lens_delta(lens)
    for _ in range(ngroups):
        total_bits.extend(delta_bits)
    for s in syms:
        L = lens[s]
        cv = code_val[s]
        pb(cv, L)
    return total_bits, bcrc

def enc(data):
    out = bytearray(b"BZh9")
    crc_all = 0
    off = 0
    while off < len(data):
        clen = min(len(data) - off, 600000)
        chunk = data[off:off + clen]
        bits, bcrc = enc_block(chunk)
        while len(bits) % 8:
            bits.append(0)
        for i in range(0, len(bits), 8):
            v = 0
            for j in range(8):
                v = (v << 1) | bits[i + j]
            out.append(v)
        crc_all = (((crc_all << 1) | (crc_all >> 31)) ^ bcrc) & 0xFFFFFFFF
        off += clen
    eos = []
    def pb2(v, n):
        for i in range(n - 1, -1, -1):
            eos.append((v >> i) & 1)
    pb2(0x17724538, 32)
    pb2(0x5090, 16)
    for s in [24, 16, 8, 0]:
        pb2((crc_all >> s) & 255, 8)
    while len(eos) % 8:
        eos.append(0)
    for i in range(0, len(eos), 8):
        v = 0
        for j in range(8):
            v = (v << 1) | eos[i + j]
        out.append(v)
    return bytes(out)

if __name__ == '__main__':
    failed = 0
    for fn in ["text", "rand", "rep", "tiny", "empty"]:
        path = _ROOT + "/tests/data/lz4/%s.raw" % fn
        try:
            raw = open(path, "rb").read()
        except FileNotFoundError:
            print("  %s: raw not found" % fn)
            failed += 1
            continue
        z = enc(raw)
        try:
            d = bz2.decompress(z)
            ok = d == raw
            print("  %s: %d -> %d bz2=%s" % (fn, len(raw), len(z), "OK" if ok else "MISMATCH"))
            if not ok:
                failed += 1
        except Exception as e:
            print("  %s: %d -> %d bz2=FAIL %s" % (fn, len(raw), len(z), str(e)[:80]))
            failed += 1
    print("fails=%d" % failed)
