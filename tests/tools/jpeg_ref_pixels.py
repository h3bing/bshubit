#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
**独立**渐进/基线 JPEG 解码器 + 像素判据（第三方裁判）。

## 为什么要有它

bug.md §163/§164 的实测结论：位数消费尺子（`jpeg_acref_consume.py`）**红能证伪、
绿不能判对错** —— 它在更接近正确的档上更红、在错得更离谱的档上更绿。

于是需要一把**不复用被测对象**的尺子。这把尺子：
- **不复用** `jpeg_acref_consume.py` 的任何解码代码（§164 记着：解码器与判据必须分离，
  否则「修尺子」等于「改判据」）
- **不复用**本仓任何 .bs 代码（BS 的 jpeg.bs 是被审对象之一）

## 它量什么

解出的像素与 **libjpeg（Pillow）** 逐格比。判据：`max|Δ| <= TOL`（默认 2 ——
浮点 IDCT 与 libjpeg 整数 IDCT 的固有差异；系数一旦错就是几十上百）。

## 范围与已知边界

- 支持：SOF0/SOF2、DQT、DHT、DRI/RSTn、基线与渐进（DC 首扫/精化、AC 首扫/精化）、
  交错与非交错扫描、MCU 子块结构（子采样 h×v）
- 上采样用 libjpeg 的三角滤波（h2v1 / h2v2），与 Pillow 默认一致
- **不实现** 算术编码（SOF9/10/11/13）、层次 JPEG、渐进最优 Huffman 表（默认表已够）

用法:
    python3 tests/tools/jpeg_ref_pixels.py <夹具...>     # 只报像素差
    python3 tests/tools/jpeg_ref_pixels.py --dump <夹具>  # 另打印逐扫描消费量（自检用）
    python3 tests/tools/jpeg_ref_pixels.py --selftest     # 已知必须对的输入，逐格必须相等
    python3 tests/tools/jpeg_ref_pixels.py --known        # 已知红的进度台账（只报数）
    python3 tests/tools/jpeg_ref_pixels.py --invariant    # 只查性质、不算期望值的不变量检查
    python3 tests/tools/jpeg_ref_pixels.py --diffdct <夹具>  # 像素差 DCT：与 libjpeg 逐系数对账
"""
import os
import sys
import math

ZIG = [0, 1, 8, 16, 9, 2, 3, 10, 17, 24, 32, 25, 18, 11, 4, 5, 12, 19, 26, 33,
       40, 48, 41, 34, 27, 20, 13, 6, 7, 14, 21, 28, 35, 42, 49, 56, 57, 50,
       43, 36, 29, 22, 15, 23, 30, 37, 44, 51, 58, 59, 52, 45, 38, 31, 39,
       46, 53, 60, 61, 54, 47, 55, 62, 63]


# ---------------------------------------------------------------- 段解析
class Reader:
    def __init__(self, d):
        self.d = d
        self.i = 2

    def u8(self):
        v = self.d[self.i]
        self.i += 1
        return v

    def u16(self):
        v = (self.d[self.i] << 8) | self.d[self.i + 1]
        self.i += 2
        return v


def entropy_len(d, start):
    """熵数据实长：直到下一个**真标记**（0xFF 后既不是 0x00 填充也不是 RSTn）。"""
    j = start
    while j < len(d) - 1:
        if d[j] == 0xFF and d[j + 1] != 0x00 and not (0xD0 <= d[j + 1] <= 0xD7):
            break
        j += 1
    return j - start


def parse(d):
    """返回 (W,H,comps,qtabs,hufftabs,scans,ri)。每扫描**快照**自己的哈夫曼表 ——
    后面的 DHT 不能回头覆盖前面的。"""
    q = {}
    huff = {}
    scans = []
    comps = None
    W = H = 0
    prog = 0
    ri = 0
    i = 2
    while i < len(d) - 1:
        if d[i] != 0xFF:
            i += 1
            continue
        m = d[i + 1]
        if m == 0xD9:
            break
        if m == 0x01 or (0xD0 <= m <= 0xD7) or m == 0xD8:
            i += 2
            continue
        n = (d[i + 2] << 8) | d[i + 3]
        seg = d[i + 4:i + 2 + n]
        if m == 0xDB:                                    # DQT
            p = 0
            while p < len(seg):
                pq, tq = seg[p] >> 4, seg[p] & 15
                p += 1
                tbl = []
                for z in range(64):
                    if pq:
                        tbl.append((seg[p + (z >> 1)] << 8) | seg[p + (z >> 1) + 1])
                    else:
                        tbl.append(seg[p + z])
                p += 128 if pq else 64
                q[tq] = tbl
        elif m in (0xC0, 0xC1, 0xC2):                  # SOF0/1/2
            prog = 1 if m == 0xC2 else 0
            H = (seg[1] << 8) | seg[2]
            W = (seg[3] << 8) | seg[4]
            nc = seg[5]
            comps = []
            for k in range(nc):
                cid = seg[6 + 3 * k]
                hv = seg[7 + 3 * k]
                tq = seg[8 + 3 * k]
                comps.append({'id': cid, 'h': hv >> 4, 'v': hv & 15, 'q': tq})
        elif m == 0xC4:                                  # DHT
            p = 0
            while p < len(seg):
                tc, th = seg[p] >> 4, seg[p] & 15
                p += 1
                counts = list(seg[p:p + 16])
                p += 16
                tot = sum(counts)
                syms = list(seg[p:p + tot])
                p += tot
                huff[(tc, th)] = build_huff(counts, syms)
        elif m == 0xDD:                                  # DRI
            ri = (seg[0] << 8) | seg[1]
        elif m == 0xDA:                                  # SOS
            ns = seg[0]
            sel = []
            for k in range(ns):
                cs = seg[1 + 2 * k]
                td = seg[2 + 2 * k] >> 4
                ta = seg[2 + 2 * k] & 15
                sel.append((cs, td, ta))
            p = 1 + 2 * ns
            scans.append({'sel': sel, 'ss': seg[p], 'se': seg[p + 1],
                          'ah': seg[p + 2] >> 4, 'al': seg[p + 2] & 15,
                          'start': i + 2 + n, 'tabs': dict(huff), 'ri': ri})
            j = i + 2 + n
            while j < len(d) - 1:
                if d[j] == 0xFF and d[j + 1] != 0x00 and not (0xD0 <= d[j + 1] <= 0xD7):
                    break
                j += 1
            i = j
            continue
        i += 2 + n
    return W, H, comps, q, scans, prog


def build_huff(counts, syms):
    """规范附录 F：MINCODE/MAXCODE/VALPTR。返回每长度一个 (min, max, valptr)。"""
    tbl = [None] * 17
    code = 0
    k = 0
    for L in range(1, 17):
        if counts[L - 1]:
            tbl[L] = (code, code + counts[L - 1] - 1, k)
            k += counts[L - 1]
            code = tbl[L][1] + 1
        code <<= 1
    return (tbl, syms)


# ---------------------------------------------------------------- 位读取
class Bits:
    def __init__(self, d, pos):
        self.d = d
        self.p = pos          # 字节位（下次要取的字节下标）
        self.b = 0
        self.c = 0
        self.over = False

    def bit(self):
        if self.c == 0:
            if self.p >= len(self.d):
                self.over = True
                return 0
            b = self.d[self.p]
            self.p += 1
            if b == 0xFF:
                nx = self.d[self.p] if self.p < len(self.d) else 0
                if nx == 0x00:
                    self.p += 1
                else:
                    self.over = True
                    return 0
            self.b = b
            self.c = 8
        self.c -= 1
        return (self.b >> self.c) & 1

    def bits(self, k):
        v = 0
        for _ in range(k):
            v = (v << 1) | self.bit()
        return v

    def hdec(self, lut):
        tbl, syms = lut
        c = 0
        for L in range(1, 17):
            c = (c << 1) | self.bit()
            e = tbl[L]
            if e and c <= e[1]:
                return syms[e[2] + c - e[0]]
        return -1

    def recv(self, k):
        if k == 0:
            return 0
        v = self.bits(k)
        if v < (1 << (k - 1)):
            v -= (1 << k) - 1
        return v

    def align(self):
        """对齐到字节边界（RSTn 之前）。"""
        self.c = 0

    def skip_rst(self):
        self.align()
        if self.p + 1 < len(self.d) and self.d[self.p] == 0xFF and 0xD0 <= self.d[self.p + 1] <= 0xD7:
            self.p += 2


# ---------------------------------------------------------------- 反量化 / IDCT
def dezig_q(coef, q):
    """反量化，**结果按自然序**。

    两个数组的索引含义不同，这是本函数唯一容易错的地方（我写错过两次）：
    - `coef[i]` 的 i 是**自然位置**（解码器写的是 `coef[ZIG[k]] = v`）
    - `q[z]` 的 z 是**之字序位置**，对应自然位置 `ZIG[z]`

    所以结果必须写到 `d[ZIG[z]]`。写成 `d[z]` 等于把整块系数按之字形重排了一次 ——
    症状是「几乎每一格都错几十」，而**消费量完全正常**（§164 那个坑的同一个）。
    """
    d = [0.0] * 64
    for z in range(64):
        d[ZIG[z]] = coef[ZIG[z]] * q[z]
    return d


_C = [math.sqrt(0.5)] + [1.0] * 7
_COS = [[math.cos((2 * x + 1) * u * math.pi / 16) for u in range(8)] for x in range(8)]


def fdct(blk):
    """正变换，**与 `idct` 同约定**（1/4 · C(u)C(v) · ΣΣ f·cos·cos）。

    `--diffdct` 用：像素差经它变成**反量化系数的差**。
    必须与 `idct` 同约定 —— 否则差值差一个归一化因子，读数会整体偏。
    """
    out = [0.0] * 64
    for v in range(8):
        for u in range(8):
            cu = _C[u]; cv = _C[v]
            t = 0.0
            for y in range(8):
                for x in range(8):
                    t += blk[y * 8 + x] * _COS[x][u] * _COS[y][v]
            out[v * 8 + u] = 0.25 * cu * cv * t
    return out


def idct(blk):
    out = [0.0] * 64
    for y in range(8):
        for x in range(8):
            s = 0.0
            for v in range(8):
                t = 0.0
                for u in range(8):
                    t += _C[u] * blk[v * 8 + u] * _COS[x][u]
                s += _C[v] * t * _COS[y][v]
            out[y * 8 + x] = s * 0.25
    return out


def clamp(v):
    return 0 if v < 0 else (255 if v > 255 else int(v))


def _fancy2(seq):
    """libjpeg fancy 上采样 2×（h2v1 与 h2v2 是同一套权重）。

    ★ **交错对齐**（§193），不是 `out[2i] = in[i]`：

        out[0]     = in[0]
        out[2i+1]  = (3*in[i] + in[i+1] + 2) >> 2
        out[2i+2]  = (in[i] + 3*in[i+1] + 2) >> 2
        out[2n-1]  = in[n-1]

    即：输出的两个点**夹在相邻两个输入样本之间**，而不是一个对齐、一个插值。

    由**量化表全 1** 的 4:2:0 跳变夹具逐格反推（无钳位，往返可信）：
    水平、垂直两向最大差 **0.19**；我原先用的对称 1-2-1 在同一夹具上最大差 **29.96**。

    教训（§193 五）：`out[2i]=in[i]` 那版是在**量化表默认**的夹具上推出来的，
    阶跃的 DCT 量化误差把判据污染了 —— 两个方向给出一模一样的 30.19，
    而两个方向的夹具根本不同。**「两个方向读数完全相同」本身就是可疑信号。**
    """
    n = len(seq)
    out = [seq[0]]
    for i in range(n - 1):
        a, b = seq[i], seq[i + 1]
        out.append((3 * a + b + 2) // 4)
        out.append((a + 3 * b + 2) // 4)
    out.append(seq[n - 1])
    return out


def _fit(seq, want):
    """上采样结果裁/补到 `want`：**块网格尺寸 ≠ 图尺寸**（§190 第四种长相同根）。"""
    if len(seq) >= want:
        return seq[:want]
    return seq + [seq[-1]] * (want - len(seq))


def upsample_triangle(plane, W, H, fx, fy):
    """libjpeg 的 fancy upsampling：先水平，再垂直。**返回的尺寸保证 ≥ (H, W)**。"""
    ph = len(plane)
    # 水平
    if fx == 1:
        hplane = plane
    elif fx == 2:
        # 输出宽度是 **W**（§192）：原写法 `new = [0.0]*pw` + `for x in range(pw)`
        # **根本没放大**，只是原地平滑 —— 于是 fx==2 的分量仍只有 pw 列，
        # `to_pixels` 按 W 列索引即越界（rgb_422 就是这么崩的）。
        hplane = [_fit(_fancy2(plane[y]), W) for y in range(ph)]
    else:
        # fx>2（4:1:1 时 fx=4）：libjpeg 走 `int_upsample`，是**复制**不是三角
        # （2026-10-16 用 jpeg_write411.py 的 probe 实测：复制 maxΔB=0、对称三角 4）。
        pw = len(plane[0])
        hplane = [[plane[y][min(pw - 1, x * fx)] for x in range(W)] for y in range(ph)]
    # 垂直
    if fy == 1:
        vplane = hplane
    elif fy == 2:
        # 源行号是 **y // fy**（§192）：原写法 `yb = y` 拿**输出行号**当**源行号**
        # 用，源只有 H//fy 行 ⇒ y 到 H-1 就越界（rgb_420 就是这么崩的）。
        # 这里整列做一次 `_fancy2`（它本身就自带 ÷2 与边界退化），再裁到 H。
        cols = [_fit(_fancy2([hplane[y][x] for y in range(ph)]), H) for x in range(W)]
        vplane = [[cols[x][y] for x in range(W)] for y in range(H)]
    else:
        vplane = [[hplane[min(ph - 1, y * fy)][x] for x in range(W)] for y in range(H)]
    return vplane

# ---------------------------------------------------------------- 解码原语
def dec_baseline(br, blk, zz, pred):
    """基线（SOF0）一个块。返回新的 DC 预测值。"""
    t = br.hdec(zz['dc'])
    diff = br.recv(t) if t else 0
    pred = pred + diff
    blk[0] = pred
    k = 1
    while k <= 63:
        rs = br.hdec(zz['ac'])
        if rs < 0:
            return pred
        r, s = rs >> 4, rs & 15
        if s == 0:
            if r != 15:
                break
            k += 16
            continue
        k += r
        if k > 63:
            break
        blk[ZIG[k]] = br.recv(s)
        k += 1
    return pred


def dec_dc_first(br, blk, zz, pred, al):
    t = br.hdec(zz['dc'])
    diff = br.recv(t) if t else 0
    pred = pred + diff
    blk[0] = pred << al
    return pred


def dec_dc_ref(br, blk, al):
    p1 = 1 << al
    if br.bit() and (blk[0] & p1) == 0:
        blk[0] += p1 if blk[0] >= 0 else -p1
    return blk[0]


def dec_ac_first(br, blk, zz, ss, se, al, eob):
    # ★EOB 游程**必须真的跳块**（§201）：原来这里只把 EOBRUN 存进 `eob`，
    #   下一块**照旧去读符号** —— 首扫等于**根本没实现 EOB 游程**。
    #   藏得住是因为所有旧夹具的游程都**顶到扫描末尾**：后面没数据了，
    #   `hdec` 返回 -1 → 整块保持全零，**结果碰巧是对的**（§195 的假绿）。
    #   游程一旦在**扫描中间**收尾，后面还有真数据，漏跳立刻暴露。
    if eob[0] > 0:
        eob[0] -= 1
        return True          # 首扫被跳过的块：AC 保持 0
    k = ss
    while k <= se:
        rs = br.hdec(zz['ac'])
        if rs < 0:
            return False
        r, s = rs >> 4, rs & 15
        if s == 0:
            if r != 15:
                v = (1 << r) + (br.bits(r) if r else 0)
                if OPT['eob_spec'] == 0:
                    eob[0] = (1 << r) - 1
                elif OPT['eob_spec'] == 1:
                    eob[0] = v
                else:
                    eob[0] = v - 1
                return True
            k += 16
            continue
        k += r
        if k > se:
            return False
        blk[ZIG[k]] = br.recv(s) << al
        k += 1
    return True


OPT = {'zrl_write': 0, 'eob_spec': 2, 'newmode': 'n'}   # 变体搜索的三个自由度
# ★ `eob_spec=2` 是实测判出来的（§201），**三个取值里唯一对的**：
#   0 → (1<<r)-1        2 → (1<<r)+bits-1  ← 默认
#   1 → (1<<r)+bits
# 两件实测撑住这个结论：
#   ① **编码器口径**（闸二，门禁同口径）：EOB 游程值含**当前块**。
#      同一张「游程在扫描中间」的档，发 9 ⇒ max|Δ|=1 绿；发 8 ⇒ max|Δ|=31 红。
#   ② **解码器读法**（同档，我的解码器 vs libjpeg，越界格必须为 0）：
#      =0 越界 213 / max 31   =1 越界 157 / max 31   =2 越界 0 / max 1 ✓
# 规范 F.2.3.3 写的是 `EOBRUN = (1<<r) + get_bits(r)`，那是**含当前块**的计数；
# 而解码器把这个值存给**后续**块用，所以必须先减一。
# §197/§190 之所以判不出来：所有旧夹具的游程都**顶到扫描末尾**，
# 多跳/少跳的那一块**根本不存在**，±1 于是被完全掩盖。


def dec_ac_ref(br, blk, zz, ss, se, al, eob):
    """**逐字按 ITU-T T.81 F.2.3.3 decode_mcu_AC_refine**。

    两条要点（本仓 BS 版把第一条写错了）：
    1) **Run 走满是正常出口**，不是结束标志 —— 走满后停在**第一个零系数**上，
       那里就是新系数的位置。只有 **k > Se** 才是本段结束。
    2) 非零系数无论 Run 多少都**要吃校正位**并继续 —— Run 数的是「零的个数」，
       不是位置跨度。
    """
    p1 = 1 << al
    if eob[0] > 0:
        for k in range(ss, se + 1):
            nat = ZIG[k]
            if blk[nat] != 0 and br.bit() and (blk[nat] & p1) == 0:
                blk[nat] += p1 if blk[nat] >= 0 else -p1
        eob[0] -= 1
        return True
    k = ss
    while k <= se:
        rs = br.hdec(zz['ac'])
        if rs < 0:
            return False
        r, s = rs >> 4, rs & 15
        if s == 0 and r != 15:
            # 规范 F.2.3.3 原文：`EOBRUN = 1 << r; if (r) EOBRUN += get_bits(r);`
            # 两处都要照抄：① r>=1 时**还要读 r 个附加位**（我先前一个都没读 ⇒
            # 每遇一次 r>=1 的 EOBn 就整段错位）；② **没有 -1** ——
            # 块首是 `if (EOBRUN > 0) { EOBRUN--; …校正位…; return; }`，
            # 所以 EOBRUN=1<<0=1 意味着**下一个块还要走一遍校正位**，
            # 而写 (1<<0)-1=0 会**一个块都不跳**，正好差一块。
            # 两版可切（§174）：'spec' 照规范（1<<r 再加 r 个附加位），
            # 'minus1' 是本仓原写法（(1<<r)-1，不读附加位）。**由判据选，不由我拍板**。
            v = (1 << r) + (br.bits(r) if r else 0)
            if OPT['eob_spec'] == 0:
                eob[0] = (1 << r) - 1
            elif OPT['eob_spec'] == 1:
                eob[0] = v
            else:
                eob[0] = v - 1
            return True
        # s 可能是 0（ZRL，r==15）：走 15 个零，不写新系数
        need = r
        # 走过已经非零的系数（吃校正位），以及 need 个零
        while k <= se:
            nat = ZIG[k]
            if blk[nat] != 0:
                if br.bit() and (blk[nat] & p1) == 0:
                    blk[nat] += p1 if blk[nat] >= 0 else -p1
                k += 1
                continue
            if need == 0:
                break
            need -= 1
            k += 1
        if k > se:
            return False                      # 本段结束（损坏则 False）
        if s != 0:
            if OPT['newmode'] == 'n':
                blk[ZIG[k]] = br.recv(s) << al
            elif OPT['newmode'] == 'z':
                blk[ZIG[k]] = (br.recv(s) << al) if br.bit() else 0
        elif OPT['zrl_write']:
            blk[ZIG[k]] = p1 if br.bit() else 0
        # s == 0 且 r == 15（ZRL）：默认不写新系数，跳过这一格
        k += 1
    return True


# ---------------------------------------------------------------- 主解码
def decode(d, snap=None):
    """**唯一的解码循环**。

    `snap` 若给一个 list，每道扫描解完就往里追加 `(扫描号, [(分量id, 块数组快照), …])`。
    §177 的教训：判据/不变量检查**不得自己重建一遍扫描遍历** —— 那样它解码的
    状态就不是被测的那个状态（第一版 `invariants()` 就漏了 RSTn，于是两套结果）。
    """
    W, H, comps, q, scans, prog = parse(d)
    hmax = max(c['h'] for c in comps)
    vmax = max(c['v'] for c in comps)
    mcux = (W + 8 * hmax - 1) // (8 * hmax)
    mcuy = (H + 8 * vmax - 1) // (8 * vmax)
    for c in comps:
        c['bw'] = mcux * c['h']
        c['bh'] = mcuy * c['v']
        c['blk'] = [[0] * 64 for _ in range(c['bw'] * c['bh'])]
    ids = [c['id'] for c in comps]
    report = []

    for sc in scans:
        ss, se, ah, al = sc['ss'], sc['se'], sc['ah'], sc['al']
        sel = sc['sel']
        br = Bits(d, sc['start'])
        preds = {c['id']: 0 for c in comps}
        eobs = {c['id']: 0 for c in comps}
        inter = len(sel) > 1
        # MCU 序列：交错时每 MCU 内按分量的 v×h 子块展开
        units = []
        if inter:
            for my in range(mcuy):
                for mx in range(mcux):
                    for cs, td, ta in sel:
                        c = comps[ids.index(cs)]
                        for v in range(c['v']):
                            for h in range(c['h']):
                                by = my * c['v'] + v
                                bx = mx * c['h'] + h
                                units.append((cs, td, ta, by * c['bw'] + bx))
        else:
            cs, td, ta = sel[0]
            c = comps[ids.index(cs)]
            for u in range(c['bw'] * c['bh']):
                units.append((cs, td, ta, u))
        ri = sc.get('ri', 0)
        # ★DRI 的间隔单位是 **MCU**，不是块（T.81 §B.1.2 / K.1；bug.md §221 实测）。
        #   旧写法拿 `units` 的下标直接取模，交错扫描里一个 MCU 摊成 `h*v` 个块，
        #   于是 4:2:0 的每一重启被提前 6 倍触发、且落在 MCU **中间**（重启只允许
        #   出现在 MCU 边界）。症状：libjpeg 自己产的 `restart_marker_blocks=2`
        #   彩色档，本尺子报「98.83% 越界格 max|Δ|=255」，而灰度档（1 块 = 1 MCU）
        #   全绿 —— 是尺子的单位错，不是被测解码器的错。
        bpm = 1
        if inter:
            bpm = sum(comps[ids.index(cs)]['h'] * comps[ids.index(cs)]['v']
                      for cs, td, ta in sel)
        bad = False
        for n, (cs, td, ta, u) in enumerate(units):
            if ri and n and n % (ri * bpm) == 0:
                br.skip_rst()
                for k in preds:
                    preds[k] = 0
                for k in eobs:
                    eobs[k] = 0
            c = comps[ids.index(cs)]
            blk = c['blk'][u]
            zz = {'dc': sc['tabs'].get((0, td)), 'ac': sc['tabs'].get((1, ta))}
            ok = True
            if not prog:
                preds[cs] = dec_baseline(br, blk, zz, preds[cs])
            elif ss == 0:
                if ah == 0:
                    preds[cs] = dec_dc_first(br, blk, zz, preds[cs], al)
                else:
                    preds[cs] = dec_dc_ref(br, blk, al)
            else:
                # **EOBn 游程必须跨块传递** —— 用 `[eobs[cs]]` 现场造一个 list
                # 的话，函数里的更新全丢，EOB 游程永远传不到下一个块。单块夹具里
                # EOBn 毫无意义，所以这个错能一直藏着（实测：仓里 prog_ac 的精化
                # 扫描只读了 183 字节里的 23 字节）。写回靠下面两行。
                _eob = [eobs[cs]]
                if ah == 0:
                    ok = dec_ac_first(br, blk, zz, ss, se, al, _eob)
                else:
                    ok = dec_ac_ref(br, blk, zz, ss, se, al, _eob)
                eobs[cs] = _eob[0]
            if not ok or br.over:
                bad = True
                break
        ent = entropy_len(d, sc['start'])
        if snap is not None:
            snap.append((ss, se, ah, al,
                         [x[0] for x in sel],
                         [(c['id'], [list(b) for b in c['blk']]) for c in comps]))
        report.append((ss, se, ah, al, ent, br.p - sc['start'], br.over or bad))
    return W, H, comps, q, report


def _fx(comps, c):
    """水平上采样倍数 = **最大采样因子 / 本分量采样因子**。

    ★ 不是 `c['h']`（§192）：4:2:0 是 luma 2×2 / chroma 1×1，色度该按 **2** 倍
    放大到图尺寸；传 `c['h']`=1 会走 `upsample_triangle` 的 `fx==1 && fy==1`
    分支**原样返回**，8×8 的色度平面被当成 16×12 用 ⇒ `to_pixels` 越界崩溃。
    这与 §187/§189b/§190 是**同一个病根的第四种长相**：
    `upsample_triangle` 只在 fx/fy ≠ 1 时才把它放大到 (W,H)，其余情况返回原网格。
    """
    return max(x['h'] for x in comps) // c['h']


def _fy(comps, c):
    """垂直上采样倍数，理由同 `_fx`。"""
    return max(x['v'] for x in comps) // c['v']


def to_planes(W, H, comps, q):
    """**不过 RGB 往返**，直接给 Y / Cb / Cr 三个上采样平面。

    为什么需要它（§189）：`to_pixels` 只输出 RGB，要拿 Y 就得走
    YCbCr→RGB→Y 往返 —— 而**色度若有错，这个往返会在每一个系数上留一点偏差**，
    形态恰是「所有位置都偏一点」。于是无法区分「Y 也错」与「只有色度错」。
    这个出口把三条路分开。
    """
    out = []
    for c in comps:
        pw, ph = c['bw'] * 8, c['bh'] * 8
        raw = [[0] * pw for _ in range(ph)]
        for by in range(c['bh']):
            for bx in range(c['bw']):
                deq = dezig_q(c['blk'][by * c['bw'] + bx], q[c['q']])
                px = idct(deq)
                for yy in range(8):
                    for xx in range(8):
                        raw[by * 8 + yy][bx * 8 + xx] = clamp(round(px[yy * 8 + xx]) + 128)
        up = upsample_triangle(raw, W, H, _fx(comps, c), _fy(comps, c))
        # ★ 裁到图的实际尺寸（§190）：`upsample_triangle` 在 fx==1 且 fy==1 时
        # **原样返回块网格**，16x12 的图会给出 16x16。`to_pixels` 靠只索引
        # [0..H-1] 绕过它，这个出口却没有 —— 于是「全图均值」把 256 个像素的和
        # 除以 192，凭空造出一个 +43.6 的假偏差。**同一个坑的第三种长相**：
        # §187 少取了几行、§189b 多算了几个像素、这里是求和时越界。
        # 三种长相同一个病根：**块网格尺寸 ≠ 图尺寸**。
        out.append([row[:min(W, len(row))] for row in up[:min(H, len(up))]])
    return out


def to_pixels(W, H, comps, q):
    planes = []
    for c in comps:
        pw, ph = c['bw'] * 8, c['bh'] * 8
        raw = [[0] * pw for _ in range(ph)]
        for by in range(c['bh']):
            for bx in range(c['bw']):
                co = c['blk'][by * c['bw'] + bx]
                deq = dezig_q(co, q[c['q']])
                px = idct(deq)
                for yy in range(8):
                    for xx in range(8):
                        raw[by * 8 + yy][bx * 8 + xx] = clamp(round(px[yy * 8 + xx]) + 128)
        up = upsample_triangle(raw, W, H, _fx(comps, c), _fy(comps, c))
        planes.append(up)
    out = []
    for y in range(H):
        row = []
        for x in range(W):
            if len(comps) == 3:
                Y = planes[0][y][x]
                Cb = planes[1][y][x] - 128
                Cr = planes[2][y][x] - 128
                row.append((clamp(round(Y + 1.402 * Cr)),
                            clamp(round(Y - 0.344136 * Cb - 0.714136 * Cr)),
                            clamp(round(Y + 1.772 * Cb))))
            else:
                g = clamp(round(planes[0][y][x]))
                row.append((g, g, g))
        out.append(row)
    return out


def selftest():
    """**判据必须自带「它可信」的证据**（§162/§163/§164 反复栽在这里）。

    现造三张**当场由 Pillow 编**的档，逐格必须相等；不等就是**判据自己坏了**，
    后面的读数一概不作数。三张分别覆盖三条不同的路径：
      基线 · 平坦渐进（AC 全零） · 少量非零 AC 系数的渐进
    """
    import tempfile
    try:
        from PIL import Image
    except Exception as e:
        print("自检跳过：没有 Pillow（%s）" % e)
        return 0
    tmp = tempfile.mkdtemp(prefix='jrefselftest')
    # 1) 基线
    im = Image.new('L', (8, 8)); px = im.load()
    for y in range(8):
        for x in range(8):
            px[x, y] = (x * 31 + y * 17) % 256
    p1 = os.path.join(tmp, 'b.jpg'); im.save(p1, 'JPEG', subsampling=0, quality=90)
    # 2) 平坦渐进（AC 系数全零）
    im2 = Image.new('L', (8, 8)); px = im2.load()
    for y in range(8):
        for x in range(8):
            px[x, y] = 128
    p2 = os.path.join(tmp, 'flat.jpg')
    im2.save(p2, 'JPEG', progressive=True, subsampling=0, quality=90)
    # 3) 单个非零 AC 系数的渐进（DCT 基函数）
    im3 = Image.new('L', (8, 8)); px = im3.load()
    for y in range(8):
        for x in range(8):
            px[x, y] = max(0, min(255, int(round(128 + 20 * math.cos((2 * x + 1) * math.pi / 16)
                                                          * math.cos((2 * y + 1) * math.pi / 16)))))
    p3 = os.path.join(tmp, 'basis.jpg')
    im3.save(p3, 'JPEG', progressive=True, subsampling=0, quality=100)

    bad = 0
    for tag, path in (('基线', p1), ('平坦渐进', p2), ('单AC系数渐进', p3)):
        ref = Image.open(path).convert('RGB')
        d = open(path, 'rb').read()
        W, H, comps, q, rep = decode(d)
        got = to_pixels(W, H, comps, q)
        w = 0
        for y in range(H):
            for x in range(W):
                r = ref.getpixel((x, y))
                for ch in range(3):
                    w = max(w, abs(got[y][x][ch] - r[ch]))
        ok = (w <= 2)
        if not ok:
            bad += 1
        print("  自检 %-12s max|Δ|=%-3d %s" % (tag, w, "OK" if ok else "红 —— 判据自己坏了，后面的读数不作数"))
    return bad


def known():
    """**已知红的进度台账** —— 只报数，不参与退出码。

    为什么要有它：§168 记的教训是「单块夹具会掩盖跨块状态这一整类 bug」。
    自检必须保持绿（它是「工具可信」的证据），所以修不好的那一批**不进自检**；
    但它们得**有个固定的地方记着当前读数**，否则「修好了」与「碰巧没跑」
    分不开 —— 一旦有人把 bug 改回去，台账里那一项会重新变红。
    """
    import tempfile
    from PIL import Image
    tmp = tempfile.mkdtemp(prefix='jrefknown')
    made = []
    # **多块**：8x16 与 16x16，分量 1×1 ⇒ 每分量 2×2 / 4×4 块。
    # 单块夹具测不到 EOB 游程传递、也测不到块间状态接力（§168）。
    for name, (W, H) in (('blk8x16', (8, 16)), ('blk16x16', (16, 16))):
        im = Image.new('L', (W, H)); px = im.load()
        for y in range(H):
            for x in range(W):
                px[x, y] = (x * 37 + y * 53 + ((x * y) % 17)) % 256
        f = os.path.join(tmp, name + '.jpg')
        im.save(f, 'JPEG', progressive=True, subsampling=0, quality=90)
        made.append((name + '（多块 %dx%d）' % (W, H), f))
    # 仓里的渐进夹具（真·多块多分量）
    here = os.path.dirname(os.path.abspath(__file__))
    jd = os.path.join(here, '..', 'data', 'jpeg')
    for f in ('prog_acrun.jpg', 'prog.jpg', 'prog32.jpg', 'prog_ac.jpg'):
        p2 = os.path.join(jd, f)
        if os.path.exists(p2):
            made.append(('仓夹具 ' + f, p2))
    print("已知红台账（只报数，不判红绿；绿=修好了）：")
    for tag, path in made:
        try:
            ref = Image.open(path).convert('RGB')
            d = open(path, 'rb').read()
            W, H, comps, q, rep = decode(d)
            got = to_pixels(W, H, comps, q)
            w = 0
            for y in range(H):
                for x in range(W):
                    r = ref.getpixel((x, y))
                    for ch in range(3):
                        w = max(w, abs(got[y][x][ch] - r[ch]))
            badscan = [i for i, r in enumerate(rep) if r[5] != r[4] or r[6]]
            print("  %-34s max|Δ|=%-5d %-4s 异常扫描=%s"
                  % (tag, w, "绿" if w <= 2 else "红", badscan if badscan else "无"))
        except Exception as e:
            print("  %-34s 异常: %s" % (tag, e))
    return 0


def invariants(d, tag, errs):
    """**只查性质，不算期望值。**

    动机见 bug.md §177：§171 的错是「期望值少乘了 2^Al」，而那条错本来有一条
    能直接查的性质 —— **AC 首扫（Al=a）存的是 (v>>a)<<a，低 a 位必然为 0**。
    查性质不需要知道 v 是多少，所以不会像手算期望那样在某个前置条件上栽跟头。

    **只调 `decode()`，不自建遍历**（§177 的教训：两套遍历 = 两个状态）。
    性质 1 必须在**那道扫描刚解完、下一道还没开始**的快照上查 ——
    ���一道扫描解完之后，低位已经被后面的精化改掉了。
    """
    snap = []
    decode(d, snap=snap)
    prev = {}
    for (ss, se, ah, al, selids, blocks) in snap:
        cur = {}
        for cid, blks in blocks:
            # **只查这道扫描真正选中的分量。** 前两版都栽在这：
            # ① 只看 ss>0（漏了 AC/DC 的分别） ② 遍历了全部分量 —— 而一道扫描
            # 只覆盖 `sel` 里的分量，别的分量的值来自更早、别的 Al 的扫描，
            # 拿本扫描的 Al 去卡它们必然误判（prog.jpg 的 #4 就是这样假红的）。
            if cid not in selids:
                continue
            for bi, b in enumerate(blks):
                cur[(cid, bi)] = b
                if ss > 0 and ah == 0 and al > 0:
                    # 性质 1：**只限 AC 首扫带内**（ss>0）。第一版套到 DC 扫描上，恒红。
                    for z in range(ss, se + 1):
                        t = ZIG[z]
                        if b[t] & ((1 << al) - 1):
                            errs.append('%s AC首扫(Al=%d) 之字序%d: 系数 nat%d=%d 的低 %d 位非 0'
                                        % (tag, al, z, t, b[t], al))
                            break
                if ss == 0 and ah > 0 and prev.get((cid, bi)) is not None:
                    # 性质 2：DC 精化只把 blk[0] 改动 ±(1<<al)。
                    # **必须拿精化前的快照比** —— 第一版拿未移位的预测值比，恒红。
                    before = prev[(cid, bi)][0]
                    if abs(b[0] - before) > (1 << al):
                        errs.append('%s DC精化: DC 由 %d 变 %d，增量 %d 超过 ±%d'
                                    % (tag, before, b[0], abs(b[0] - before), 1 << al))
        prev = cur
    return errs


def invariant_mode():
    """跑一批夹具的不变量检查；不变量全过才退 0。"""
    import tempfile
    from PIL import Image
    errs = []
    tmp = tempfile.mkdtemp(prefix='jrefinv')
    cases = []
    def mk(name, im, **kw):
        f = os.path.join(tmp, name + '.jpg')
        im.save(f, 'JPEG', **kw)
        cases.append((name, f))
    im = Image.new('L', (8, 8)); px = im.load()
    for y in range(8):
        for x in range(8): px[x, y] = (x * 31 + y * 17) % 256
    mk('基线', im, subsampling=0, quality=90)
    im2 = Image.new('L', (8, 8)); px = im2.load()
    for y in range(8):
        for x in range(8): px[x, y] = 128
    mk('平坦渐进', im2, progressive=True, subsampling=0, quality=90)
    im3 = Image.new('L', (8, 8)); px = im3.load()
    for y in range(8):
        for x in range(8):
            px[x, y] = max(0, min(255, int(round(128 + 20 * math.cos((2 * x + 1) * math.pi / 16)
                                                          * math.cos((2 * y + 1) * math.pi / 16)))))
    mk('单AC系数渐进', im3, progressive=True, subsampling=0, quality=100)
    im4 = Image.new('L', (8, 16)); px = im4.load()
    for y in range(16):
        for x in range(8): px[x, y] = (x * 37 + y * 53 + ((x * y) % 17)) % 256
    mk('两块已知', im4, progressive=True, subsampling=0, quality=90)
    here = os.path.dirname(os.path.abspath(__file__))
    jd = os.path.join(here, '..', 'data', 'jpeg')
    for fn in ('prog_acrun.jpg', 'prog.jpg', 'prog32.jpg', 'prog_ac.jpg'):
        p2 = os.path.join(jd, fn)
        if os.path.exists(p2): cases.append((fn, p2))
    for tag, path in cases:
        invariants(open(path, 'rb').read(), tag, errs)
    if errs:
        print("不变量检查 **不通过**（%d 条）：" % len(errs))
        for e in errs[:20]: print("  " + e)
        return 1
    print("  自检 不变量  %d 张夹具全部通过" % len(cases))
    return 0


def diffdct(path):
    """**像素差 DCT**：把「我解的」与 libjpeg 解的**逐系数**摆开。

    方法（§186）：两者只在系数上不同 ⇒ 像素差经 FDCT 就是反量化系数的差，
    再除 Q 得量化系数的差。**不需要 libjpeg 暴露任何东西。**

    **三路分开**（§189 的判别）：Y 与 Cb/Cr 各算各的。
    为什么必须分开 —— `to_pixels` 只输出 RGB，要拿 Y 就得走 YCbCr→RGB→Y 往返；
    而**色度若有错，这个往返会在每一个系数上留一点偏差**，形态恰是「所有位置都偏一点」，
    于是无法区分「Y 也错」与「只有色度错」。这个函数把三条路分开。

    两个坑（§187，都已修）：
    1. **部分填充的块行**：`H` 不是 8 的倍数时，最后一块行只有 `H - by*8` 行高，
       必须按实际高度取，否则越界、且相邻块会算出相同结果。
    2. **「两个块结果相同」不等于取样串块**：先比 DC 确认两块内容不同，
       否则「相同」什么也不说明。
    """
    from PIL import Image
    d = open(path, 'rb').read()
    W, H, comps, q, report = decode(d)
    planes = to_planes(W, H, comps, q)
    ref = Image.open(path).convert('YCbCr')
    for ci, name in enumerate(("Y", "Cb", "Cr")):
        P = planes[ci]
        c = comps[ci]
        # **按块网格算出来的尺寸可能大于图**（12 行 ⇒ 2 个块行 ⇒ 16 像素高）。
        # 平面必须裁到图的实际尺寸，否则越界 —— 这与 §187 坑 1 是同一件事的
        # 另一面：那里是「少取了几行」，这里是「多算了几行」。
        rw = min(c['bw'] * c['h'] * 8, W)
        rhh = min(c['bh'] * c['v'] * 8, H)
        same = 0; diff = 0; worst = 0; wa = None
        for y in range(rhh):
            for x in range(rw):
                pv = ref.getpixel((x, y))[ci]
                a = P[y][x] if y < len(P) and x < len(P[0]) else None
                if a is None:
                    continue
                dd = abs(a - pv)
                if dd:
                    diff += 1
                    if dd > worst:
                        worst, wa = dd, (x, y, a, pv)
                else:
                    same += 1
        tot = same + diff
        print("  %-3s  %dx%d  相等 %d  不等 %d (%5.1f%%)  最大差 %s"
              % (name, rw, rhh, same, diff, 100.0 * diff / tot if tot else 0,
                 worst if worst else "-"))
        if worst and worst >= 3:
            print("       最差@%s" % (wa,))
    return 0


def main():
    tol = 2
    dump = '--dump' in sys.argv
    files = [a for a in sys.argv[1:] if not a.startswith('--')]
    rc = 0
    for path in files:
        try:
            from PIL import Image
            ref = Image.open(path).convert('RGB')
        except Exception as e:
            print("%-22s 跳过（%s）" % (os.path.basename(path), e))
            continue
        d = open(path, 'rb').read()
        try:
            W, H, comps, q, report = decode(d)
        except Exception as e:
            print("%-22s 解码异常: %s" % (os.path.basename(path), e))
            rc = 1
            continue
        got = to_pixels(W, H, comps, q)
        badscans = [r for r in report if r[5] != r[4] or r[6]]
        worst = 0; wa = None; bad = 0
        for y in range(H):
            for x in range(W):
                p = ref.getpixel((x, y))
                for ch in range(3):
                    dd = abs(got[y][x][ch] - p[ch])
                    if dd:
                        bad += 1
                    if dd > worst:
                        worst, wa = dd, (x, y, ch, got[y][x][ch], p[ch])
        tot = W * H * 3
        verdict = "OK" if worst <= tol else "红"
        if worst > tol:
            rc = 1
        print("%-22s %dx%d  越界格=%d/%d (%5.2f%%)  max|Δ|=%-4d %s  %s"
              % (os.path.basename(path), W, H, bad, tot, 100.0 * bad / tot,
                 worst, verdict, ('最差@%s' % (wa,)) if worst > tol else ''))
        if badscans or dump:
            print("    扫描（熵实长/消费/异常）: %s" %
                  " ".join("%d:%d/%d%s" % (i, r[4], r[5], "★" if (r[5] != r[4] or r[6]) else "")
                           for i, r in enumerate(report)))
    return rc


if __name__ == '__main__':
    if '--selftest' in sys.argv:
        sys.exit(1 if selftest() else 0)
    if '--known' in sys.argv:
        sys.exit(known())
    if '--invariant' in sys.argv:
        sys.exit(invariant_mode())
    if '--diffdct' in sys.argv:
        files = [a for a in sys.argv[1:] if not a.startswith('--')]
        rc = 0
        for f in files:
            diffdct(f)
        sys.exit(rc)
    sys.exit(main())
