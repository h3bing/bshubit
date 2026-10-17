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
不能单独判定解码结果对不对。

**★2026-10-15：加了 `--variant=L`（bug.md §206），走位在「MCU 铺满」的形状上是可信的。**
原先 VARIANTS 那 48 格晶格是**从 `jpeg_ref_pixels.py` 的 `dec_ac_ref` 反推**的，
libjpeg 的真实走位规则「一次也没被独立验证过」（§204 原话）——
于是 §151/§204 都卡在「拿一把没校准的尺子去造夹具，再拿夹具去量这把尺子」。
本轮取到 libjpeg-turbo `src/jdphuff.c` 的实际源码，把 `decode_mcu_AC_refine`
**逐行转写**成 `ac_refine_libjpeg`（就是 `--variant=L`），与晶格并排跑：

    --variant=ww10s（原晶格最好的一格）  ⇒ 异常扫描数 18
    --variant=L   （逐行转写 libjpeg）  ⇒ 异常扫描数  1

剩下的 1 处是 `rej_prog_ac.jpg` 的扫描 0 —— 那是**故意的截断拒绝档**，本来就该断。
**四处形状差与各自的判据力见 §206 的表**（D1/D2/D3 单独去掉会红到 19/15/17；
**D4 判不出，因为消费字节数恒等** —— 它只能靠值层判据，也就是 `jpeg` 门禁的
maxdiff 抓。两把尺子缺一不可。）

**★★2026-10-16 复核（bug.md §220）：那句「从此可信」下面埋着三个量具缺陷**。
本轮重跑时全目录报 L 档 26 处 / 晶格 52 处，第一反应是「编码器退步了」——**错**。
26 处里一处都不是编码器缺陷；修完尺子后本仓 20 张 `enc*/encv*` 与 §206 那 12 张夹具**全 0**。
三个缺陷各自单独可证伪、各自单独承重（反向注入：退回 A ⇒ 24 处、B ⇒ 12 处、C ⇒ 16 处）：
  A **AC 首次扫描的 EOBn 少读 r 位追加位**：原先写 `(1<<r)-1`，而 F.1.2.2.1 /
    `jdphuff.c decode_mcu_AC_first` 是 `EOBRUN = 2^r (+ GET_BITS(r)) - 1`。§206 的 `--variant=L`
    **只替换了精化路径**（那一支规范式确实是 `2^r-1`），AC 首次扫描这一支从没被校准碰过 ——
    §162「EOBn 不是主因」的结论因此被误推广到了这里。
  B **交错扫描每 MCU 只取 1 块**：`blks[ci][u]` 把分量在 MCU 内的 `hs*vs` 个块当 1 个
    ⇒ 这把尺子当时实际只能量 4:4:4 / 灰度。
  C **非交错扫描错用了补满的 MCU 栅格**：含虚拟块的固定栅格是**交错**扫描的规则（§6.3.4.1），
    非交错按该分量自己的块栅格数块。20×20 4:2:0 的 Y：真实 9 块 vs 栅格 16 块。
（另：判据原先按**字节**比 `used < av`，而规范允许扫描末尾填 ≤7 位（§B.1.2）
 ⇒ 末字节几乎全是填充的合法扫描恒报「少消费」。现在按**位**判，`≤7 位`不算异常。）

**教训（§220 要留下的那一条）**：一把尺子的「校准」必须说清校准在**哪些形状**上。
§206 的验收条件「Pillow 编一张渐进档，尺子必须报 0」只验了**一张**，于是「可信」被顺手推广到
色度子采样 / 交错扫描 / 非铺满尺寸三处从没验过的地方 —— 验收条件本身要带**矩阵**。
矩阵就是 `--selfcheck`：3 种采样 × 4 个尺寸 = 12 张 **libjpeg 自产**渐进档、共 120 道扫描，
被量者不可能错 ⇒ **任何一处非 0 都是尺子的错**。Pillow 这版 `subsampling` 只收整数
（实测 0=4:4:4、1=4:2:2、2=4:2:0），**4:1:1 / 4:4:0 无 libjpeg 对照档**，那两档弱一级、
靠 `tests/tools/jpeg_write411.py` 的独立产出与 `truth_*` 夹具覆盖。

**与像素对拍的关系不变**：§217/§218 的结论建立在「BS 解 vs libjpeg 解逐格比」上，与本尺子无关；
两把尺子缺一不可本来就是 §206 的原话。

用法:
    python3 tests/tools/jpeg_acref_consume.py [夹具...] [--variant 代码]
    python3 tests/tools/jpeg_acref_consume.py --selfcheck     # 尺子自己的门禁（§220）
    默认跑 tests/data/jpeg/ 下所有渐进夹具。
    `--variant=L` = 校准档（逐行转写 libjpeg，**日常就用这个**）；
    不给则跑 48 格晶格（VARIANTS），保留是为了让「晶格为何不够」这件事可复核。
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


# ================================================================================
# ★ 校准档 `L`（2026-10-15，bug.md §206）—— **逐行照抄 libjpeg 的解码器**
# ================================================================================
# 前面那个 48 格 VARIANTS 晶格是**反推出来的**，从没有拿 libjpeg 核对过
# （§204：「我用一把没校准的尺子去造夹具，再拿夹具去量这把尺子」）。
# 本轮取到 libjpeg-turbo `src/jdphuff.c` 的实际源码，把 `decode_mcu_AC_refine`
# **逐行转写**成 `ac_refine_libjpeg`，两者并排跑，差多少是量出来的。
#
# 抄出来的形状与原晶格有**四处**不同，每一处都会独立地把位流读歪：
#
#   D1 **EOBn 命中后，本块剩余系数仍要读校正位**。
#      原晶格 `eobs[ci] = (1<<r)-1; break` —— 直接跳出，**本块的尾巴被丢了**。
#      libjpeg 是 `break` 出符号循环后，再走 `if (EOBRUN > 0)` 那段
#      「从当前 k 扫到 Se」的尾循环，然后才 `EOBRUN--`。
#      ⇒ D1 是**最贵的一处**：尾扫的校正位一丢，后面每块都从错位读起。
#
#   D2 **EOBRUN = 2^r + GET_BITS(r)**，不是 2^r − 1。
#      原晶格没读那 r 位追加位。r=0 时两者相同（0），所以旧夹具上**看不出来**；
#      r>0 时整条游程长度就错。
#
#   D3 **新非零只读 1 位（符号位），不读 s 位幅值位**。
#      libjpeg：`if (s != 1) WARNMS(...); if (GET_BITS(1)) s = p1; else s = m1;`
#      —— 新非零的幅值恒为 `1<<Al`，所以**只需一个符号位，没有幅值位**。
#      原晶格最好的 `newmode='p'` 读了符号位之后**又读了 s 位**，白吃 s 位。
#
#   D4 **符号位在走位之前读**（libjpeg 在 `if (s)` 分支里就 `GET_BITS(1)`，
#      走位循环在其后）。原晶格只有 `newmode='p'` 这一格对，其余三格都错。
#
# 另有一条**原晶格本来就对、别改掉的**：ZRL（s=0, r=15）**要走位并读校正位**。
# libjpeg 对 ZRL 不 break，让它落进同一个 `do{}while`，`--r < 0` 要数满 **16 个零**。
# （「ZRL 直接跳 16 格不读位」那个常见误解，在 AC 精化里是错的。）

def ac_refine_libjpeg(br, blk, lut_ac, ss, se, al, eobrun):
    """libjpeg `jdphuff.c: decode_mcu_AC_refine` 的逐行转写。返回新的 EOBRUN。"""
    p1 = 1 << al
    m1 = -1 << al                      # (NEG_1) << Al
    k = ss
    if eobrun == 0:                    # libjpeg: if (EOBRUN == 0) { for (; k <= Se; k++) {
        while k <= se:
            s = br.hdec(lut_ac)
            if s < 0:
                br.over = True
                break
            r = s >> 4
            s &= 15
            newnz = False
            if s:                      # libjpeg: if (s) { ...GET_BITS(1)... }
                # s != 1 时 libjpeg 只 WARN 不改行为；合法档恒为 1。
                # ★只吃这 1 位符号位**就在走位之前**（D3/D4）
                s = p1 if br.bit() else m1
                newnz = True
            else:
                if r != 15:            # EOBn
                    eobrun = 1 << r    # ★ 2^r + 追加位，不是 2^r − 1（D2）
                    if r:
                        eobrun += br.bits(r)
                    break              # 退出符号循环 —— 但**还要走尾扫**（D1）
                # r == 15 ⇒ ZRL，s 保持 0，落进下面的走位
            # do { ... } while (k <= Se)：
            while True:
                if k > se:
                    break
                nat = ZIG[k]
                if blk[nat] != 0:      # 已非零 ⇒ 1 位校正位
                    if br.bit() and (blk[nat] & p1) == 0:
                        blk[nat] += p1 if blk[nat] >= 0 else m1
                else:
                    r -= 1
                    if r < 0:          # 目标零系数；break **不** k++
                        break
                k += 1
            if newnz:
                if k > se:             # 越界档兜底：libjpeg 此处会越界写
                    br.over = True
                    break
                blk[ZIG[k]] = s
            k += 1                     # 外层 for 的 k++
    if eobrun > 0:                     # ★ D1：EOB 段的尾扫
        while k <= se:
            nat = ZIG[k]
            if blk[nat] != 0:
                if br.bit() and (blk[nat] & p1) == 0:
                    blk[nat] += p1 if blk[nat] >= 0 else m1
            k += 1
        eobrun -= 1
    return eobrun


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
    calibrated = variant[0] == 'L'      # ★ 校准档（见 ac_refine_libjpeg）
    zrl_walk = variant[0] == 'w'
    after_write = variant[1] if len(variant) > 1 else 'w'
    zrl_extra = len(variant) > 2 and variant[2] == '1'
    newsign = len(variant) > 3 and variant[3] == 's'
    newmode = variant[4] if len(variant) > 4 else 'z'
    out = []
    for si, sc in enumerate(scans):
        br = BitReader(D, sc['start'])
        ss, se, ah, al = sc['ss'], sc['se'], sc['ah'], sc['al']
        if len(sc['sel']) == 3:
            order = [0, 1, 2]
        else:
            order = [ids.index(sc['sel'][0][0])]
        # ★块序（bug.md §220）：原先每个 MCU 只取**一个**块（`blks[ci][u]`），
        #   等于把「每 MCU 每分量 hs*vs 个块」当成了 1 个 ⇒ 只适用于 4:4:4/灰度。
        #   交错扫描必须按 T.81 §6.3.4.1 的 MCU 序展开：MCU → 分量 → MCU 内 hs*vs 个块。
        #   非交错扫描同样要乘上 hs*vs（块的**序号**在这把尺子上不影响消费量判据，
        #   但**个数**影响，所以两支共用这一份展开）。
        units = []
        if len(sc['sel']) == 3:
            for u in range(mcux * mcuy):
                for ci in order:
                    n = info[ci]['hs'] * info[ci]['vs']
                    for b in range(n):
                        units.append((ci, blks[ci][u * n + b]))
        else:
            # ★非交错扫描（ns=1）按**该分量自己的块栅格**数块，不是补了虚拟块的
            #   MCU 栅格（T.81 §6.3.3/§6.3.4.1：只有**交错**扫描的 MCU 栅格是固定的）。
            #   分量宽 = W*hs/hmax，块数 = ceil(宽/8)×ceil(高/8)。
            #   实测（bug.md §220）：libjpeg 自己产的 20×20 / 24×24 4:2:0 渐进档，
            #   用补满的 MCU 栅格数块会让 Y 的 AC 扫描多要 7 个块 ⇒ 越界假阳性。
            ci = order[0]
            n = info[ci]['hs'] * info[ci]['vs']
            bx = (W * info[ci]['hs'] + hmax * 8 - 1) // (hmax * 8)
            by = (H * info[ci]['vs'] + vmax * 8 - 1) // (vmax * 8)
            for bi in range(bx * by):
                units.append((ci, blks[ci][bi]))
        preds = {c: 0 for c in order}
        eobs = {c: 0 for c in order}
        for (ci, blk) in units:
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
                            # ★ T.81 F.1.2.2.1 / jdphuff.c `decode_mcu_AC_first`：
                            #   `EOBRUN = 2^r; if (r) EOBRUN += GET_BITS(r); EOBRUN--`
                            #   —— 那 r 位**追加位** carrying 游程的低位，缺了它游程就短报，
                            #   于是本扫描后面的每个块都从错位读起 ⇒ 量具自己造出「越界」
                            #   假阳性（bug.md §220：libjpeg 自产的 20×20 渐进档被这格判 3 处）。
                            #   §162 当年量的是**精化**路径（那里的模型确实是 2^r-1，见 D2 注），
                            #   所以「EOBn 不是主因」的结论不适用于 AC 首次扫描这一支。
                            run = 1 << r
                            if r:
                                run += br.bits(r)
                            eobs[ci] = run - 1
                            break
                        k += r
                        blk[ZIG[k]] = br.recv(sz) << al
                        k += 1
                    continue
                if calibrated:
                    # ★ 走逐行转写的 libjpeg 模型，本格完全绕开原晶格
                    eobs[ci] = ac_refine_libjpeg(br, blk, lut_ac, ss, se, al, eobs[ci])
                    if br.over:
                        break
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
                    entropy_len(D, sc['start']), br.p - sc['start'],
                    # ★按**位**判的消费量（bug.md §220）：字节粒度会把「末字节只剩填充」
                    #   的合法扫描恒报成少消费；规范允许扫描末尾填 ≤7 位（T.81 §B.1.2）。
                    (br.p - sc['start']) * 8 - br.c, br.over))
    return out


def selfcheck(variant):
    """★量具自己的门禁（2026-10-16，bug.md §220）。
    §206 把验收条件写死成「当场用 Pillow 编一张渐进档，尺子必须报 0」，但那条当时
    只在**一个尺寸、一种采样**上跑过 —— 于是三处量具缺陷（AC 首次扫描 EOBn 少读
    r 位追加位 / 交错扫描每 MCU 只取 1 块 / 非交错扫描错用了补满的 MCU 栅格）
    全都藏在「报 0」里。这里把那句话铺成矩阵：**被量的编码器是 libjpeg 自己**，
    它不可能错，所以任何一处非 0 都是**尺子**的错。
    覆盖：3 种采样 × 4 个尺寸，含「MCU 铺不满」与铺满两种形状。
    （4:1:1 / 4:4:0 这两个 libjpeg-turbo 渐进编码不产的形状，由仓里
      `tests/tools/jpeg_write411.py` 的独立产出档与 `truth_*` 夹具覆盖。）
    """
    try:
        from PIL import Image
    except ImportError:
        print('selfcheck 需要 Pillow（裁判是 libjpeg）'); return 2
    import shutil
    import tempfile
    d = tempfile.mkdtemp(prefix='acref_selfcheck_')
    bad = 0
    try:
        for (w, h) in ((16, 16), (20, 20), (24, 24), (32, 32)):
            im = Image.new('RGB', (w, h))
            px = im.load()
            for y in range(h):
                for x in range(w):
                    px[x, y] = ((x * 3 + y * 5) % 256, (x * 11 + y) % 256,
                                (y * 13 + 40) % 256)
            for ss in (0, 1, 2):        # Pillow: 0=4:4:4 1=4:2:2 2=4:2:0
                p = os.path.join(d, 'lj_%dx%d_s%d.jpg' % (w, h, ss))
                im.save(p, 'JPEG', quality=75, progressive=True, subsampling=ss)
                rows = decode(open(p, 'rb').read(), variant)
                n = sum(1 for r in rows
                        if r[9] or r[8] > r[6] * 8 or r[6] * 8 - r[8] > 7)
                print('  %dx%d subsampling=%d  扫描 %d  异常 %d%s'
                      % (w, h, ss, len(rows), n, '' if not n else '  ★'))
                bad += n
    finally:
        shutil.rmtree(d, ignore_errors=True)
    print('== selfcheck：%s ==' % ('全部 0 异常 ⇒ 尺子在 libjpeg 档上校准成立'
                                   if not bad else '%d 处异常 ⇒ **尺子错**，不是被量者错' % bad))
    return 1 if bad else 0


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    variant = 'ww10s'
    for a in sys.argv[1:]:
        if a.startswith('--variant='):
            variant = a.split('=', 1)[1]
    if '--selfcheck' in sys.argv:
        sc = variant if variant[0] == 'L' else 'L'
        print('selfcheck variant=%s' % sc)
        return selfcheck(sc)
    here = os.path.dirname(os.path.abspath(__file__))
    jdir = os.path.join(here, '..', 'data', 'jpeg')
    files = args or [os.path.join(jdir, f) for f in sorted(os.listdir(jdir))
                     if f.endswith('.jpg')]
    # ★**具名**排除拒绝档（2026-10-15，bug.md §206）。
    #   `rej_*` 是**故意的畸形档**（缺 SOI / SOF1 / 5 分量 / 截断 / 缺 EOI …），
    #   它们「解不下去」**是正确行为**。而本量具的退出码把两种东西混成一种：
    #   「这张合法档读歪了」与「这张畸形档被正确拒了」都会让 `bad += 1`。
    #   ⇒ 校准之后跑一次满仓，退出码恒为 1，那这个码就**不再携带任何信息**
    #   （一个永远红的判据等于没有判据 —— §118 那一族）。
    #   **不是静默跳过**：命中的名字照印，理由写在下面那一行。
    #   显式给了文件名的（`args`）**一律照跑**，不排除 —— 想量哪张量哪张。
    rejected = []
    if not args:
        keep = []
        for f in files:
            if os.path.basename(f).startswith('rej_'):
                rejected.append(os.path.basename(f))
            else:
                keep.append(f)
        files = keep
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
        for (si, ss, se, ah, al, ns, av, used, used_bits, over) in rows:
            note = ''
            # 判据按**位**：可用位 = 熵实长×8；未读满的部分 ≤7 位是规范允许的末尾填充
            # （T.81 §B.1.2），不算异常（bug.md §220 —— 原先按字节判，恒报假阳性）。
            slack = av * 8 - used_bits
            if used_bits > av * 8:
                note = '  ★ 越界（消费超过熵实长）'
                bad += 1
            elif over:
                note = '  ⚠ 解码中断，少消费 %d 位' % slack
                bad += 1
            elif slack > 7:
                note = '  ⚠ 少消费 %d 位（>7 位不可能是填充）' % slack
                bad += 1
            print('  扫描%-2d Ss=%-2d Se=%-2d Ah=%d Al=%d ns=%d  熵=%2d 消费=%2d(%3d位)%s'
                  % (si, ss, se, ah, al, ns, av, used, used_bits, note))
    if rejected:
        print('---- 具名排除的拒绝档（解不下去是**正确**行为，不计入异常）----')
        for name in rejected:
            print('  rej_*: %s' % name)
    print('== 异常扫描数 %d（只统计**合法**渐进档）==' % bad)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())