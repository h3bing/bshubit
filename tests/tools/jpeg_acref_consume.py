#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
渐进 JPEG 的 **AC 精化扫描逐扫描位流消费量**量具（诊断工具，**不是门禁**）。

**它量什么**：每个 SOS 段解完后，位读取器应该正好停在下一个标记之前 —— 即
「消费字节数 == 该扫描熵数据实长」。这是**比像素比对更强**的判据：像素比对
要等 IDCT + 上采样 + 色彩变换之后才分得出胜负，而位消费量在熵解码层就分得出。

**为什么需要它**：bug.md §132.3 / §151 记的那类 bug（AC 精化多零 Run）
症状是「图花了一部分」，像素比对要么看不出、要么被容差吃掉。而**消费不足**
是熵解码层可直接量出的硬事实：位流提前收手 ⇒ 后面的块全部从错位读起。

**它不复用本仓任何 .bs 代码**：自带段解析（含**跳过熵数据**这一步——
不做就��把熵数据里的 0xFF 当成标记）、哈夫曼表构造（规范附录 F 的
MINCODE/MAXCODE/VALPTR）、位读取器，以及 DC/AC 首次/精化四类原语。

**它不是门禁的原因**：它给出的是「消费是否精确」这一个侧面，
不能单独判定解码结果对不对；但它是**给多种写法分胜负**的裁判，
而 bug.md §151 需要的正是这个 —— 那里的 16 种写法组合里没有一种
能让 `prog.jpg` 与 `prog_acrun.jpg` 同时全对（见该节实测表）。

用法:
    python3 tests/tools/jpeg_acref_consume.py [夹具...] [--variant 代码]
    默认跑 tests/data/jpeg/ 下所有渐进夹具，variant 见 VARIANTS。
退出码: 0 = 全部扫描消费精确；1 = 存在少消费/越界的扫描。
"""
import os
import sys

ZIG = [0, 1, 8, 16, 9, 2, 3, 10, 17, 24, 32, 25, 18, 11, 4, 5, 12, 19, 26, 33,
       40, 48, 41, 34, 27, 20, 13, 6, 7, 14, 21, 28, 35, 42, 49, 56, 57, 50,
       43, 36, 29, 22, 15, 23, 30, 37, 44, 51, 58, 59, 52, 45, 38, 31, 39,
       46, 53, 60, 61, 54, 47, 55, 62, 63]

# 四种 AC 精化写法的设计自由度。bug.md §151 的 16 种组合 = 这四维各取两值。
#   V[0] ZRL(r=15,sz=0)：'w' 走游走并补校正位 / 's' 纯跳 16 格
#   V[1] 写完目标系数后：'w' 继续读本块下一个符号 / 'b' 结束本块
#   V[2] ZRL 走完是否额外吃 1 位：'1' 吃 / '0' 不吃
#   V[3] 新系数：'s' 先符号位再 s 位 / 'n' 直接 s 位符号扩展
#   V[4] 新系数的读法（本轮新增，正是上一轮漏掉的那一维）：
#       'z' 位为 0 就整个不写、且不读 s 位（本仓现行写法）
#       'p' **符号位在游走之前读**，且无论正负都照样读 s 位（libjpeg 的写法）
#       'n' 不读符号位，直接 s 位符号扩展
VARIANTS = []
for _v0 in 'ws':          # ZRL：走游走 / 纯跳
    for _v1 in 'wb':      # 写完目标：继续本块 / 结束本块
        for _v2 in '01':  # ZRL 走完是否补吃 1 位
            for _v3 in 'sn':   # 新系数：先符号位 / 直接 s 位
                for _v4 in 'zpn':  # 新系数读法：零判定位 / 符号位前置 / 符号扩展
                    VARIANTS.append(_v0 + _v1 + _v2 + _v3 + _v4)

def entropy_len(D, start):
    """从 start 起熵数据的实长：直到下一个**真标记**（0xFF 后不是 0x00 填充、
    也不是 RSTn）。**不做这一步就会把熵数据里的 0xFF 误当标记** ——
    这正是本工具第一版的错。"""
    j = start
    while j < len(D) - 1:
        if D[j] == 0xFF and D[j + 1] != 0x00 and not (0xD0 <= D[j + 1] <= 0xD7):
            break
        j += 1
    return j - start


def parse(D):
    """返回 (宽, 高, [(分量 id, h, v, 块宽, 块高)], [扫描…])。
    每个扫描**在自己的起点给哈夫曼表拍快照** —— 后面扫描的 DHT 不能回头
    覆盖前面的（本工具第二版的错）。"""
    tabs = {}
    scans = []
    sof = None
    i = 2
    while i < len(D) - 1:
        if D[i] != 0xFF:
            i += 1
            continue
        m = D[i + 1]
        if m == 0xD9:
            break
        if m in (0x01, 0xD8) or 0xD0 <= m <= 0xD7:
            i += 2
            continue
        n = (D[i + 2] << 8) | D[i + 3]
        if m == 0xC4:
            seg = D[i + 4:i + 2 + n]
            p = 0
            while p < len(seg):
                t = seg[p]
                p += 1
                c = list(seg[p:p + 16])
                p += 16
                tot = sum(c)
                s = list(seg[p:p + tot])
                p += tot
                tabs[(t >> 4, t & 15)] = (c, s)
        elif m == 0xC2:
            h = (D[i + 5] << 8) | D[i + 6]
            w = (D[i + 7] << 8) | D[i + 8]
            nc = D[i + 9]
            comps = []
            for k in range(nc):
                hv = D[i + 11 + 3 * k]
                comps.append((D[i + 10 + 3 * k], hv >> 4, hv & 15))
            sof = (w, h, comps)
        elif m == 0xDA:
            ns = D[i + 4]
            sel = [(D[i + 5 + 2 * k], D[i + 6 + 2 * k] >> 4, D[i + 6 + 2 * k] & 15)
                   for k in range(ns)]
            p = i + 5 + 2 * ns
            scans.append({'sel': sel, 'ss': D[p], 'se': D[p + 1],
                          'ah': D[p + 2] >> 4, 'al': D[p + 2] & 15,
                          'start': i + 2 + n, 'tabs': dict(tabs)})
            j = i + 2 + n
            while j < len(D) - 1:
                if D[j] == 0xFF and D[j + 1] != 0x00 and not (0xD0 <= D[j + 1] <= 0xD7):
                    break
                j += 1
            i = j
            continue
        i += 2 + n
    return sof, scans


class BitReader:
    def __init__(s, D, pos):
        s.D = D
        s.p = pos
        s.b = 0
        s.c = 0
        s.over = False

    def bit(s):
        if s.c == 0:
            if s.p >= len(s.D):
                s.over = True
                return 0
            b = s.D[s.p]
            s.p += 1
            if b == 0xFF:
                nx = s.D[s.p] if s.p < len(s.D) else 0
                if nx == 0x00:
                    s.p += 1
                else:
                    s.over = True
                    return 0
            s.b = b
            s.c = 8
        s.c -= 1
        return (s.b >> s.c) & 1

    def bits(s, k):
        v = 0
        for _ in range(k):
            v = (v << 1) | s.bit()
        return v

    def hdec(s, lut):
        """规范附录 F：MINCODE/MAXCODE/VALPTR。注意「长度 L 的首码」不是
        sum(counts[:L-1]) —— 本工具第一版就是这么错的，解出来全是垃圾。"""
        counts, syms = lut
        MINC = [0] * 17
        MAXC = [-1] * 17
        VALP = [0] * 17
        k = 0
        code = 0
        for L in range(1, 17):
            if counts[L - 1]:
                MINC[L] = code
                MAXC[L] = code + counts[L - 1] - 1
                VALP[L] = k
                k += counts[L - 1]
                code = MAXC[L] + 1
            code <<= 1
        c = 0
        for L in range(1, 17):
            c = (c << 1) | s.bit()
            if MAXC[L] >= 0 and c <= MAXC[L]:
                return syms[VALP[L] + c - MINC[L]]
        return -1

    def recv(s, k):
        v = s.bits(k)
        if v < (1 << (k - 1)):
            v -= (1 << k) - 1
        return v


def decode(D, variant, detail=False):
    """返回 [(扫描号, Ss, Se, Ah, Al, ns, 熵实长, 消费, 越界)]"""
    (W, H, comps), scans = parse(D)
    hmax = max(c[1] for c in comps)
    vmax = max(c[2] for c in comps)
    mcux = (W + 8 * hmax - 1) // (8 * hmax)
    mcuy = (H + 8 * vmax - 1) // (8 * vmax)
    info = [{'id': cid, 'hs': hs, 'vs': vs, 'bw': mcux * hs, 'bh': mcuy * vs}
            for (cid, hs, vs) in comps]
    blks = [[[0] * 64 for _ in range(x['bw'] * x['bh'])] for x in info]
    ids = [x['id'] for x in info]
    zrl_walk = variant[0] == 'w'
    after_write = variant[1]
    zrl_extra = variant[2] == '1'
    newsign = variant[3] == 's'
    newmode = variant[4] if len(variant) > 4 else 'z'
    out = []
    for si, sc in enumerate(scans):
        br = BitReader(D, sc['start'])
        ss, se, ah, al = sc['ss'], sc['se'], sc['ah'], sc['al']
        if len(sc['sel']) == 3:
            order, nunits = [0, 1, 2], mcux * mcuy
        else:
            ci = ids.index(sc['sel'][0][0])
            order, nunits = [ci], info[ci]['bw'] * info[ci]['bh']
        preds = {c: 0 for c in order}
        eobs = {c: 0 for c in order}
        for u in range(nunits):
            for ci in order:
                blk = blks[ci][u]
                slot = sc['sel'][ci] if len(sc['sel']) == 3 else sc['sel'][0]
                td, ta = slot[1], slot[2]
                lut_dc = sc['tabs'].get((0, td))
                lut_ac = sc['tabs'].get((1, ta))
                if lut_dc is None or (ss > 0 and ah > 0 and lut_ac is None):
                    br.over = True       # 引用了未定义的表：这份档解不了，标记越界
                    continue
                if ss == 0:
                    if ah == 0:
                        rs = br.hdec(lut_dc)
                        if rs < 0:
                            br.over = True
                            continue
                        preds[ci] += (br.recv(rs) << al) if rs else 0
                        blk[0] = preds[ci]
                    else:
                        p1 = 1 << al
                        if br.bit() and (blk[0] & p1) == 0:
                            blk[0] += p1 if blk[0] >= 0 else -p1
                        preds[ci] = blk[0]
                    continue
                if ah == 0:
                    if eobs[ci] > 0:
                        eobs[ci] -= 1
                        continue
                    k = ss
                    while k <= se:
                        rs = br.hdec(lut_ac)
                        if rs < 0:
                            br.over = True
                            break
                        r, sz = rs >> 4, rs & 15
                        if sz == 0:
                            if r == 15:
                                k += 16
                                continue
                            eobs[ci] = (1 << r) - 1
                            break
                        k += r
                        blk[ZIG[k]] = br.recv(sz) << al
                        k += 1
                    continue
                p1 = 1 << al
                m1 = (-1) << al
                if eobs[ci] > 0:
                    for k in range(ss, se + 1):
                        nat = ZIG[k]
                        if blk[nat] != 0 and br.bit() and (blk[nat] & p1) == 0:
                            blk[nat] += p1 if blk[nat] >= 0 else m1
                    eobs[ci] -= 1
                    continue
                k = ss
                while k <= se:
                    rs = br.hdec(lut_ac)
                    if rs < 0:
                        br.over = True
                        break
                    r, sz = rs >> 4, rs & 15
                    if sz == 0 and r == 15:
                        if not zrl_walk:
                            k += 16
                            continue
                    elif sz == 0:
                        eobs[ci] = (1 << r) - 1
                        break
                    # 'p' 读法：**符号位在游走之前**读掉
                    sgn = 0
                    if sz != 0 and newmode == 'p':
                        sgn = 1 if br.bit() else -1
                    need = r
                    tgt = None
                    while True:
                        if k > se:
                            break
                        nat = ZIG[k]
                        if blk[nat] != 0:
                            if br.bit() and (blk[nat] & p1) == 0:
                                blk[nat] += p1 if blk[nat] >= 0 else m1
                            k += 1
                            continue
                        if need == 0:
                            tgt = k
                            break
                        need -= 1
                        k += 1
                    if tgt is None:
                        break
                    if sz == 0 and r == 15:
                        if zrl_extra:
                            br.bit()
                    elif sz != 0:
                        if newmode == 'p':
                            blk[ZIG[tgt]] = sgn * (br.recv(sz) << al)
                        elif newmode == 'n':
                            blk[ZIG[tgt]] = br.recv(sz) << al
                        else:
                            blk[ZIG[tgt]] = (br.recv(sz) << al) if br.bit() else 0
                    k = tgt + 1
                    if after_write == 'b':
                        break
            if br.over:
                break
        out.append((si, ss, se, ah, al, len(sc['sel']),
                    entropy_len(D, sc['start']), br.p - sc['start'], br.over))
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    variant = 'ww10s'
    for a in sys.argv[1:]:
        if a.startswith('--variant='):
            variant = a.split('=', 1)[1]
    here = os.path.dirname(os.path.abspath(__file__))
    jdir = os.path.join(here, '..', 'data', 'jpeg')
    files = args or [os.path.join(jdir, f) for f in sorted(os.listdir(jdir))
                     if f.endswith('.jpg')]
    bad = 0
    for path in files:
        D = open(path, 'rb').read()
        sof, scans = parse(D)
        if sof is None:
            continue                      # 基线 JPEG（本量具只管渐进）
        W, H, comps = sof
        rows = decode(D, variant)
        if not any(r[3] > 0 and r[1] > 0 for r in rows):
            print('%s  %dx%d：无 AC 精化扫描，跳过' % (os.path.basename(path), W, H))
            continue
        print('%s  %dx%d  variant=%s' % (os.path.basename(path), W, H, variant))
        for (si, ss, se, ah, al, ns, av, used, over) in rows:
            note = ''
            if used > av or (over and used > av):
                note = '  ★ 越界（消费超过熵实长）'
                bad += 1
            elif over:
                note = '  ⚠ 解码中断，少消费 %d 字节' % (av - used)
                bad += 1
            elif used < av:
                note = '  ⚠ 少消费 %d 字节' % (av - used)
                bad += 1
            print('  扫描%-2d Ss=%-2d Se=%-2d Ah=%d Al=%d ns=%d  熵=%2d 消费=%2d%s'
                  % (si, ss, se, ah, al, ns, av, used, note))
    print('== 异常扫描数 %d ==' % bad)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())