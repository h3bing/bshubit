#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
扫描一批渐进 JPEG 尺寸档，回答两个问题：

  ① 哪些档 BS 当前**能解**（jpeg_decode 返回非空）？
  ② 每张的 AC 精化扫描里 **run>0 / 多零 / 校正位** 出现没有？

交集 = 「BS 能解」且「AC 精化真的走多零 Run 分支」的档 —— 那才是有判据力的夹具。
若交集为空，则说明 BS 在多零 Run 上**从来没有对过**，此时必须先修实现再用 Pillow 金标验。

用法: python3 tests/tools/scan_prog_fixtures.py [--keep]
"""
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
import os, subprocess, sys, tempfile
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TMP = str(_TEMP / "opencode/progscan")

# ---- 图案：三种 AC 分布，用来逼出不同的 run 结构 ----
def pat_flat(w, h):
    """大面积平坦 + 孤立亮点：AC 极稀疏，多 EOBn。"""
    im = Image.new('RGB', (w, h)); px = im.load()
    for y in range(h):
        for x in range(w):
            px[x, y] = (30 + (x // 16) * 60, 40 + (y // 16) * 60, 200)
    for by in range(0, h, 8):
        for bx in range(0, w, 8):
            if (bx + by) % 3 == 0:
                px[bx + 3, by + 3] = (255, 255, 255)
    return im


def pat_text(w, h):
    """横竖条纹：AC 集中在低频，块内前导几格常非零。"""
    im = Image.new('RGB', (w, h)); px = im.load()
    for y in range(h):
        for x in range(w):
            v = 255 if ((x % 8 < 4) != (y % 8 < 4)) else 20
            px[x, y] = (v, v, v)
    return im


def pat_mixed(w, h):
    """一块平坦一块条纹：让不同块的 AC 稀疏度不同。"""
    im = Image.new('RGB', (w, h)); px = im.load()
    for y in range(h):
        for x in range(w):
            if (x // 8 + y // 8) % 2 == 0:
                px[x, y] = (200, 30, 30)
            else:
                v = 255 if (x % 8 < 4) else 10
                px[x, y] = (v, v, v)
    return im


PATS = {'flat': pat_flat, 'text': pat_text, 'mixed': pat_mixed}


# ---- 独立实现：自动定位 Ss=1,Ah>=1 的 AC 精化扫描，统计 run>0 次数 ----
ZIG = [0, 1, 8, 16, 9, 2, 3, 10, 17, 24, 32, 25, 18, 11, 4, 5,
       12, 19, 26, 33, 40, 48, 41, 34, 27, 20, 13, 6, 7, 14, 21, 28,
       35, 42, 49, 56, 57, 50, 43, 36, 29, 22, 15, 23, 30, 37, 44, 51,
       58, 59, 52, 45, 38, 31, 39, 46, 53, 60, 61, 54, 47, 55, 62, 63]


def parse_dht(d):
    tables = {}
    i = 2
    while i < len(d) - 1:
        if d[i] != 0xFF:
            i += 1; continue
        m = d[i + 1]
        if m == 0xD9:
            break
        if m == 0xC4:
            n = (d[i + 2] << 8) | d[i + 3]
            seg = d[i + 4:i + 2 + n]
            p = 0
            while p < len(seg):
                tc_th = seg[p]; p += 1
                counts = list(seg[p:p + 16]); p += 16
                syms = seg[p:p + sum(counts)]; p += sum(counts)
                code = 0; k = 0; lut = {}
                for l in range(1, 17):
                    for _ in range(counts[l - 1]):
                        lut[(l, code)] = syms[k]; k += 1; code += 1
                    code <<= 1
                tables[(tc_th >> 4, tc_th & 15)] = lut
        i += 2
    return tables


def find_ac_refine(d):
    """返回 (熵数据起始, ss, se, ah, al, ac_lut)；找不到回 None。"""
    tables = parse_dht(d)
    i = 2
    while i < len(d) - 1:
        if d[i] != 0xFF:
            i += 1; continue
        m = d[i + 1]
        if m == 0xD9:
            break
        if m == 0xDA:
            n = (d[i + 2] << 8) | d[i + 3]
            seg = d[i + 4:i + 2 + n]
            ns = seg[0]
            ss, se = seg[1 + ns * 2], seg[2 + ns * 2]
            ahal = seg[3 + ns * 2]
            ah, al = ahal >> 4, ahal & 15
            if ss > 0 and ah > 0 and ns == 1:
                act = seg[2] & 15
                return (i + 2 + n, ss, se, ah, al, tables[(1, act)])
        i += 2
    return None


class BR:
    def __init__(s, data, pos):
        s.d = data; s.p = pos; s.b = 0; s.c = 0; s.eof = False

    def bit(s):
        if s.c == 0:
            if s.p >= len(s.d):
                s.eof = True; return 0
            b = s.d[s.p]; s.p += 1
            if b == 0xFF:
                nx = s.d[s.p] if s.p < len(s.d) else 0
                if nx == 0x00:
                    s.p += 1
                else:
                    s.eof = True; return 0
            s.b = b; s.c = 8
        s.c -= 1
        return (s.b >> s.c) & 1

    def bits(s, k):
        v = 0
        for _ in range(k):
            v = (v << 1) | s.bit()
        return v

    def hdec(s, lut):
        code = 0
        for l in range(1, 17):
            code = (code << 1) | s.bit()
            if (l, code) in lut:
                return lut[(l, code)]
        return -1

    def recv(s, sss):
        v = s.bits(sss)
        if v < (1 << (sss - 1)):
            v -= (1 << sss) - 1
        return v


def ac_refine_stats(path):
    """跑独立实现，返回 (run_gt0 次数, 校正位次数, 消费字节, EOBn 次数)。"""
    d = open(path, 'rb').read()
    f = find_ac_refine(d)
    if f is None:
        return None
    start, ss, se, ah, al, lut = f
    br = BR(d, start)
    blk = [0] * 64
    p1, m1 = 1 << al, -1 << al
    run_gt0 = corr = eobn = 0
    eob = 0
    # 块数：从 SOF 读。**SOF 段布局**：prec(1) height(2) width(2) Nf(1) ...
    # 于是 H = seg[1..2]、W = seg[3..4]、Nf = seg[5]。
    # （早先按 seg[1]=H/seg[2]=W/seg[3]=Nf 读，每个值都**偏移一格**，
    #   于是 Nf 读到的是 0 → 块数算成 0 → 统计全空而表看着「有输出」。）
    nblk = 0
    i = 2
    while i < len(d) - 1:
        if d[i] != 0xFF:
            i += 1; continue
        if d[i + 1] in (0xC0, 0xC2):
            seg = d[i + 4:i + 2 + ((d[i + 2] << 8) | d[i + 3])]
            nf = seg[5]
            # 非交错 4:4:4 → Y 分量块网格 = ceil(W/8) × ceil(H/8)，这里按 1 分量算
            W = (seg[3] << 8) | seg[4]
            H = (seg[1] << 8) | seg[2]
            nblk = ((W + 7) // 8) * ((H + 7) // 8)
            break
        i += 2
    for _ in range(nblk):
        if eob > 0:
            for k in range(ss, se + 1):
                if blk[ZIG[k]] != 0:
                    br.bit(); corr += 1
            eob -= 1; eobn += 1
            continue
        k = ss
        while k <= se:
            rs = br.hdec(lut)
            if rs < 0:
                return None
            r, sz = rs >> 4, rs & 15
            if sz == 0 and r != 15:
                eob = (1 << r) - 1; eobn += 1; break
            if r > 0:
                run_gt0 += 1
            need, tgt = r, None
            while k <= se:
                nat = ZIG[k]
                if blk[nat] != 0:
                    if br.bit():
                        corr += 1
                        if (blk[nat] & p1) == 0:
                            blk[nat] += p1 if blk[nat] >= 0 else m1
                    k += 1; continue
                if need == 0:
                    tgt = k; break
                need -= 1; k += 1
            if tgt is None:
                break
            nat2 = ZIG[tgt]
            if sz != 0:
                blk[nat2] = (br.recv(sz) << al) if br.bit() else 0
            else:
                br.bit()
            k = tgt + 1
    return (run_gt0, corr, br.p - start, eobn, nblk)


BS_MAIN = r'''import "core.bs"
import "L1-base/hub_ptr.bs"
import "L2-structure/hub_slice.bs"
import "L4-domain/codec/image/jpeg.bs"
fn main() -> I32:
    let p: Ptr = "%s" as Ptr
    let n: I32 = hub_file_size(p) as I32
    when n <= 0:
        hub_println("size0" as Ptr)
        return 0
    let buf: Ptr = ptr_calloc(1, (n + 1) as U64)
    let f: Ptr = hub_fopen(p, "rb" as Ptr)
    when f == 0:
        hub_println("openfail" as Ptr)
        return 0
    let got: I32 = hub_fread(buf, 1, n as U64, f) as I32
    hub_fclose(f)
    let img: Ptr = jpeg_decode(buf, got)
    hub_println(hub_format("%%p" as Ptr, img) as Ptr)
    return 0
'''


def bs_decodes(path):
    src = BS_MAIN % path
    bsrc = str(_TEMP / "opencode/progscan/one.bs")
    open(bsrc, 'w').write(src)
    r = subprocess.run(['./bin/bshost', bsrc, '--run'], cwd=ROOT,
                       capture_output=True, timeout=120)
    out = (r.stdout + r.stderr).decode('utf-8', 'replace')
    for line in out.splitlines():
        if line.strip() in ('size0', 'openfail'):
            return None
        if line.startswith('0x') and 'nil' not in line:
            return line.strip()
    return None


def main():
    os.makedirs(TMP, exist_ok=True)
    sizes = [(16, 12), (16, 16), (24, 16), (24, 24), (32, 16), (32, 24),
             (32, 32), (48, 32)]
    rows = []
    for (w, h) in sizes:
        for pname, fn in PATS.items():
            for q in (75, 95):
                im = fn(w, h)
                p = os.path.join(TMP, 'p_%dx%d_%s_q%d.jpg' % (w, h, pname, q))
                im.save(p, quality=q, subsampling='4:4:4', progressive=True)
                st = ac_refine_stats(p)
                dec = bs_decodes(p)
                rows.append((w, h, pname, q, st, dec))
                tag = 'OK ' if dec else 'REJ'
                if st:
                    print('%s %2dx%-2d %-5s q%-2d  run>0=%-3d corr=%-4d 消费=%-4d eobn=%-3d 块=%d'
                          % (tag, w, h, pname, q, st[0], st[1], st[2], st[3], st[4]))
                else:
                    print('%s %2dx%-2d %-5s q%-2d  (无 AC 精化扫描)' % (tag, w, h, pname, q))

    print()
    good = [r for r in rows if r[5] and r[4] and r[4][0] > 0]
    print('BS 能解 且 run>0 的档: %d' % len(good))
    for r in good:
        print('   %dx%d %s q%d  run>0=%d corr=%d 消费=%d eobn=%d'
              % (r[0], r[1], r[2], r[3], r[4][0], r[4][1], r[4][2], r[4][3]))
    if not good:
        print('   → 交集为空：BS 在多零 Run 上从未对过，必须先修实现再用 Pillow 金标验。')
    else:
        print()
        print('交集命中的档（即**有判据力**的夹具候选）:')
        for r in good:
            src = os.path.join(TMP, 'p_%dx%d_%s_q%d.jpg' % (r[0], r[1], r[2], r[3]))
            print('   %dx%d %s q%d  run>0=%d corr=%d 消费=%d eobn=%d  ← %s'
                  % (r[0], r[1], r[2], r[3], r[4][0], r[4][1], r[4][2], r[4][3], src))


if __name__ == '__main__':
    main()