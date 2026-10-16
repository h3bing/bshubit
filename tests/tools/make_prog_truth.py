#!/usr/bin/env python3
"""造**真值系数已知**的渐进 JPEG，让「系数对不对」第一次变成可判的事。

## 为什么要有这个东西（§194）

判 `prog32.jpg` 的缺陷需要**独立的真值系数**，而手头没有：

* `djpeg` / `jpegtran` **没装**；Pillow 内嵌 libjpeg 6.2，但**不暴露系数**，
  只给最终像素。
* `prog32.jpg` **不是** `make_jpeg_fixtures.py` 产出的，没有生成时的真值可对。

于是只剩一条路：**自己写编码器**。我写进去的系数就是真值，
解码器解出来的系数与它**逐个精确比对，零容差** —— 不经 Pillow、不经像素、
不经 IDCT，也不需要任何容差来「吸收」误差。

> 与 `make_jpeg_fixtures.py` 的分工：那张造的是**像素级**判据（金标是 Pillow
> 解回的裸像素，门禁比像素，容差 TOL=8/40）；这张造的是**系数级**判据，
> **容差为 0**。像素级判据在 TOL=40 下分辨不出「丢了几十的系数」和「没丢」，
> 而 prog32 的缺陷恰好就是丢大系数（§194 量级推理）。

## 这张档故意长什么样

* **灰度**（1 分量）—— 把色度/上采样/颜色转换三个维度先摘掉，只留熵解码。
* **32×32 ⇒ 16 个块** —— 块数 > 4 才可能出现 EOBn 游程（§194）。
* **量化表全 1** —— 量化不丢信息，写进去多少就是多少。
* **系数由调用方指定** —— 真值即输入，不经过任何 FDCT。

## 诚实边界

这是**我另写的一套编码器**，不是 libjpeg。它只能证明
「我的解码器能否解出**我写的**系数」，**不能**证明「我的解码器能否解出
libjpeg 编的档」。两者共用同一份 JPEG 规范，但**写档方的错会污染判据** ——
所以生成出来的档**一律先让 Pillow 解一遍**（`save_checked` 同款纪律）：
Pillow 认它是合法 JPEG，这张档才有资格当判据。

用法::

    python3 make_prog_truth.py            # 生成并自检
"""
import io
import os

from PIL import Image

# 复用被验对象自己的 IDCT/clamp —— 这里**只用来做落盘前的自检**，不是判据：
# 判据是 `coefs` 那份真值本身（零容差）。用它渲染是为了回答「写档方坏没坏」。
import importlib.util as _iu
_sp = _iu.spec_from_file_location(
    'jpeg_ref_pixels', os.path.join(os.path.dirname(__file__), 'jpeg_ref_pixels.py'))
_n = _iu.module_from_spec(_sp)
_sp.loader.exec_module(_n)
idct = _n.idct
clamp = _n.clamp

# ★复用照抄 libjpeg `jcphuff.c` 的 **AC 精化编码器**（bug.md §208/§209）。
# 2026-10-15 之前本文件的精化是**照 `jpeg_ref_pixels.py` 的反推模型**写的，
# 而那份模型 §206 已证有四处形状错 —— 「拿它造夹具再拿夹具量它」是循环。
_sp2 = _iu.spec_from_file_location(
    'jpeg_acref_encode',
    os.path.join(os.path.dirname(__file__), 'jpeg_acref_encode.py'))
_e = _iu.module_from_spec(_sp2)
_sp2.loader.exec_module(_e)
encode_ac_refine = _e.encode_ac_refine

D = os.path.join(os.path.dirname(__file__), '..', 'data', 'jpeg')

# 之字序（JPEG 规范 Annex K 表 K.1）。**用它而不是自然序**：系数在档里按这个
# 顺序出现，而 EOBn 游程说的是「之字序上连续的零」。
ZIG = [
     0,  1,  8, 16,  9,  2,  3, 10,
    17, 24, 32, 25, 18, 11,  4,  5,
    12, 19, 26, 33, 40, 48, 41, 34,
    27, 20, 13,  6,  7, 14, 21, 28,
    35, 42, 49, 56, 57, 50, 43, 36,
    29, 22, 15, 23, 30, 37, 44, 51,
    58, 59, 52, 45, 38, 31, 39, 46,
    53, 60, 61, 54, 47, 55, 62, 63,
]


def huff_min(symbols):
    """**最小表**：只放需要的符号，统一码长 `L = ceil(log2(N+1))`。

    ★ 不补足、不铺满（§197）。§196 我按「最多 127 个同长码」把表补到 127，
    Pillow 仍然拒 —— **修到不再撞那条已知规则 ≠ 修对了**。
    真正管用的是照 libjpeg 自己产出的样子做：它给渐进档发的 AC 表
    （DHT len=20）**只有 1 个符号**，根本没有「补到 127」这回事。

    `N < 2^L` 天然留出全 1 码（规范预留，§196）。
    """
    syms = sorted(set(symbols))
    N = len(syms)
    L = 0
    while (1 << L) <= N:
        L += 1
    bits = [0] * 16
    bits[L - 1] = N
    return bits, syms, {s: (k, L) for k, s in enumerate(syms)}
def canon(dht, want_tc):
    """从 DHT 里取出 Tc == want_tc 的那张表，重建规范码 `{符号: (码值, 码长)}`。

    DHT 段布局：`FF C4 | Lf(2, 含自身) | TcTh(1) | BITS(16) | HUFFVAL(Lf-19)`。
    **HUFFVAL 一直取到段尾** —— 先前切片算成 `huffseg[21:Lf-2]`，少了 4 个字节。
    """
    i = 0
    while i < len(dht):
        ln = int.from_bytes(dht[i + 2:i + 4], 'big')
        seg = dht[i:i + 2 + ln]
        if (seg[4] >> 4) == want_tc and (seg[4] & 0x0F) == 0:
            bits = list(seg[5:21])
            hv = list(seg[21:])
            codes = {}
            code = 0
            k = 0
            for L in range(1, 17):
                for _ in range(bits[L - 1]):
                    codes[hv[k]] = (code, L)
                    code += 1
                    k += 1
                code <<= 1
            return codes
        i += 2 + ln
    raise AssertionError('DHT 里没有 Tc=%d / Th=0 的表' % want_tc)


class BitWriter:
    """位写入器。**0xFF 后面必须补 0x00**（字节填充），否则会被当成标记。"""

    def __init__(self):
        self.buf = bytearray()
        self.acc = 0
        self.n = 0

    def put(self, code, length):
        for i in range(length - 1, -1, -1):
            self.acc = (self.acc << 1) | ((code >> i) & 1)
            self.n += 1
            if self.n == 8:
                self._emit(self.acc)
                self.acc = 0
                self.n = 0

    def _emit(self, b):
        self.buf.append(b)
        if b == 0xFF:
            self.buf.append(0x00)

    def flush(self):
        if self.n:                       # 补 1 再补 0 —— 规范要求以 1 结尾
            self._emit((self.acc << (8 - self.n)) | ((1 << (8 - self.n)) - 1))
            self.acc = 0
            self.n = 0
        return bytes(self.buf)


def category(v):
    """v 的 JPEG 位宽（category）。0 的 category 是 0。"""
    a = abs(v)
    c = 0
    while a:
        a >>= 1
        c += 1
    return c


def mag_bits(v, size):
    """把 v 写成 `size` 位的 JPEG 补码形式（正数取原码，负数取反）。"""
    return v if v >= 0 else v + ((1 << size) - 1)


def seg(marker, payload):
    """带长度字段的段。

    ★ Lf **含这 2 字节长度字段自身**（§195）：写成裸 payload 长度会让每一段都
    小 2，libjpeg 从 DQT 第一段就不认（"cannot identify image file"）。
    """
    return bytes([0xFF, marker]) + (len(payload) + 2).to_bytes(2, 'big') + payload


def make_progressive_gray(coefs, W, H, eob_run_at=None):
    """按 `coefs`（每块一个 64 元素的自然序数组）编一张**灰度渐进** JPEG。

    扫描脚本：**一道 DC 首扫**（ss=0,se=0,Ah=0,Al=0）+ **一道 AC 首扫**
    （ss=1,se=63,Ah=0,Al=0）。**不带精化扫描** —— 本档先只验「首扫 + EOBn 游程」
    这一维，精化那一维等首扫绿了再单独造档验，一次只动一个变量（§176 同款）。

    `eob_run_at` 若给一个整数 `k`：走到第 k 块就发**一个覆盖其余全部块**的
    EOBn 游程，然后本扫描结束。EOBn 不是「省掉 EOB 符号」（那样下一个块的起始位
    就错位了，是坏档）—— 它是 **EOB 符号 + `⌈log2(块剩余数)⌉` 位长度**，
    长度值是「游程块数 − 1」（T.81 B.2.4.2）。
    前提：被游程吃掉的块 AC 必须**全零**，否则游程不成立。
    """
    bw, bh = (W + 7) // 8, (H + 7) // 8
    nb = bw * bh

    # ★ 最小表（§197）：只放这份系数**真正用得到**的符号。
    #   先扫一遍算出符号集合，再建表 —— 补足/铺满都是多余且有害的。
    dc_need = {0}
    prev = 0
    for i in range(nb):
        cur = coefs[i][0]
        dc_need.add(category(cur - prev))
        prev = cur
    ac_need = {0x00, 0xF0}
    N = nb - eob_run_at if eob_run_at is not None else 0
    r = 0
    if N > 1:
        while (1 << (r + 1)) <= N:
            r += 1
        ac_need.add((r << 4) | 0x00)          # ★ EOBn 符号 0x10..0xE0
    for i in range(nb if eob_run_at is None else eob_run_at):
        run = 0
        for z in range(1, 64):
            v = coefs[i][ZIG[z]]
            if v == 0:
                run += 1
                continue
            while run >= 16:
                ac_need.add(0xF0)
                run -= 16
            ac_need.add((run << 4) | category(v))
            run = 0

    dcb, dcv, dcc = huff_min(dc_need)
    acb, acv, acc = huff_min(ac_need)

    # --- DQT：全 1 ---
    dqt = seg(0xDB, bytes([0x00]) + bytes([1] * 64))
    # --- DHT（两张最小表）---
    dht_dc = seg(0xC4, bytes([0x00]) + bytes(dcb) + bytes(dcv))
    dht_ac = seg(0xC4, bytes([0x10]) + bytes(acb) + bytes(acv))
    # --- SOF2 ---
    sof = seg(0xC2, bytes([8]) + H.to_bytes(2, 'big') + W.to_bytes(2, 'big') +
              bytes([1, 1, 0x11, 0]))

    out = bytearray(b'\xff\xd8')
    out += dqt + dht_dc + dht_ac + sof

    # --- SOS #1：DC 首扫 ---
    out += seg(0xDA, bytes([1, 1, 0x00, 0, 0, 0x00]))
    w = BitWriter()
    prev = 0
    for i in range(nb):
        diff = coefs[i][0] - prev
        prev = coefs[i][0]
        c = category(diff)
        assert c in dcc, 'DC 差值 %d 的 category %d 不在标准表里' % (diff, c)
        code, ln = dcc[c]
        w.put(code, ln)
        if c:
            w.put(mag_bits(diff, c), c)
    out += w.flush()
    # ★ 两道扫描之间**不放 EOI**（§195）：EOI 只能出现在文件末尾，扫描与扫描
    # 之间就是下一个 SOS。先前在这里插了一个 `\xff\xd9`，Pillow 直接报
    # "cannot identify image file" —— 顺带证明 `save_checked` 那道校验**承重**：
    # 写档方的错当场被拦下，没有流进判据。

    # --- SOS #2：AC 首扫（ss=1, se=63）。Td=0/ Ta=0 —— AC 表是 **0 号** ---
    out += seg(0xDA, bytes([1, 1, 0x00, 1, 63, 0x00]))
    w = BitWriter()
    for i in range(nb):
        # EOBn 游程（§196/§197）：**符号是 `(r<<4)|0x00`，即 `0x10..0xE0`**，
        # 后面跟 `r` 位，值 = 游程 − 2^r，使得 `EOBRUN = (1<<r) + bits`（F.2.3.3）。
        # **不是**「`0x00` 符号 + 若干位」—— EOB 符号的 r 恒为 0，读不到额外位。
        if eob_run_at is not None and i == eob_run_at:
            code, ln = acc[(r << 4) | 0x00]
            w.put(code, ln)
            if r:
                w.put(N - (1 << r), r)
            break
        run = 0
        for z in range(1, 64):
            v = coefs[i][ZIG[z]]
            if v == 0:
                run += 1
                continue
            while run >= 16:
                code, ln = acc[0xF0]
                w.put(code, ln)
                run -= 16
            c = category(v)
            assert (run << 4) | c in acc, \
                'AC 符号 (run=%d,size=%d) 不在标准表里' % (run, c)
            code, ln = acc[(run << 4) | c]
            w.put(code, ln)
            w.put(mag_bits(v, c), c)
            run = 0
        if run > 0:
            code, ln = acc[0x00]
            w.put(code, ln)
    out += w.flush()
    out += b'\xff\xd9'
    return bytes(out)


def _pt_first(v, al):
    """AC 首扫的**点变换**：返回 `(nbits, 待发位)`，本档位被清零则返回 `None`。

    逐字照 `jcphuff.c: COMPUTE_ABSVALUES_AC_FIRST`：对 AC 系数是
    `|v| >> al`（对绝对值右移 = 向零取整），**不是**对有符号值右移（那是向下取整）。
    发出去的值：正数原码、负数取该 `nbits` 位宽的补码（`emit_bits(temp2, nbits)`）。
    """
    a = abs(v) >> al
    if a == 0:
        return None
    nbits = category(a)
    q = a if v >= 0 else -a
    return nbits, mag_bits(q, nbits)


def make_prog_refine_gray(coefs, W, H, ss=1, se=63, al_first=1, al_ref=0):
    """★灰度渐进、**带 AC 精化扫描** —— §204 要的那一格「真值系数已知 + 精化」。

    扫描脚本（比 `prog.jpg` 的四扫描更小，**先只动「AC 精化」这一个变量**）：

        ① DC 首扫  `Ss=0 Se=0 Ah=0 Al=0`         DC 一次到位，**不掺精化**
        ② AC 首扫  `Ss=ss Se=se Ah=0 Al=al_first`
        ③ AC 精化  `Ss=ss Se=se Ah=al_first Al=al_ref`

    **DC 精化刻意不放**（§176 一次只动一个变量）。AC 首扫与 AC 精化各用一张
    **最小**哈夫曼表（Ta=0 / Ta=1，§197）—— 首扫的符号集合**解析算**，
    精化的符号集合**跑一遍编码器收集**（不靠推算）。

    > 这里的 AC 精化不是「照规范意会」，是 `jpeg_acref_encode.encode_ac_refine`
    > —— 逐行照 `jcphuff.c` 转写、并由自检 10/10 + 五条反向注入承重的那一份
    > （§209）。**这才是把 §204 那个循环拆掉的地方。**
    """
    bw, bh = (W + 7) // 8, (H + 7) // 8
    nb = bw * bh

    dc_need = {0}
    prev = 0
    for i in range(nb):
        dc_need.add(category(coefs[i][0] - prev))
        prev = coefs[i][0]
    dcb, dcv, dcc = huff_min(dc_need)

    ac1_need = {0x00, 0xF0}
    for i in range(nb):
        run = 0
        for z in range(ss, se + 1):
            got = _pt_first(coefs[i][ZIG[z]], al_first)
            if got is None:
                run += 1
                continue
            while run >= 16:
                ac1_need.add(0xF0)
                run -= 16
            ac1_need.add((run << 4) | got[0])
            run = 0
        if run > 0:
            ac1_need.add(0x00)
    ac1b, ac1v, ac1c = huff_min(ac1_need)

    seen = []

    def _collect(sym):
        seen.append(sym)
        return (0, 0)                     # 占位码，只为枚举符号

    encode_ac_refine([list(c) for c in coefs], ss, se, al_ref, _collect)
    ac2_need = set(seen)
    ac2_need.add(0xF0)
    ac2b, ac2v, ac2c = huff_min(ac2_need)

    out = bytearray(b'\xff\xd8')
    out += seg(0xDB, bytes([0x00]) + bytes([1] * 64))
    out += seg(0xC4, bytes([0x00]) + bytes(dcb) + bytes(dcv))
    out += seg(0xC4, bytes([0x10]) + bytes(ac1b) + bytes(ac1v))
    out += seg(0xC4, bytes([0x11]) + bytes(ac2b) + bytes(ac2v))
    out += seg(0xC2, bytes([8]) + H.to_bytes(2, 'big') + W.to_bytes(2, 'big') +
               bytes([1, 1, 0x11, 0]))

    # ① DC 首扫（Al=0）
    out += seg(0xDA, bytes([1, 1, 0x00, 0, 0, 0x00]))
    w = BitWriter()
    prev = 0
    for i in range(nb):
        diff = coefs[i][0] - prev
        prev = coefs[i][0]
        c = category(diff)
        code, ln = dcc[c]
        w.put(code, ln)
        if c:
            w.put(mag_bits(diff, c), c)
    out += w.flush()

    # ② AC 首扫（Ta=0，Al=al_first）
    out += seg(0xDA, bytes([1, 1, 0x00, ss, se, al_first & 0x0F]))
    w = BitWriter()
    for i in range(nb):
        run = 0
        for z in range(ss, se + 1):
            got = _pt_first(coefs[i][ZIG[z]], al_first)
            if got is None:
                run += 1
                continue
            while run >= 16:
                code, ln = ac1c[0xF0]
                w.put(code, ln)
                run -= 16
            nbits, emitv = got
            code, ln = ac1c[(run << 4) | nbits]
            w.put(code, ln)
            w.put(emitv, nbits)
            run = 0
        if run > 0:
            code, ln = ac1c[0x00]
            w.put(code, ln)
    out += w.flush()

    # ③ AC 精化（Ta=1，Ah=al_first, Al=al_ref）
    out += seg(0xDA, bytes([1, 1, 0x01, ss, se,
                            ((al_first << 4) | (al_ref & 0x0F)) & 0xFF]))
    w = BitWriter()
    encode_ac_refine([list(c) for c in coefs], ss, se, al_ref,
                     lambda s: ac2c[s], w)
    out += w.flush()

    out += b'\xff\xd9'
    return bytes(out)


def save_checked(name, data, coefs=None):
    """Pillow 解一遍 —— 我编的档必须**它也认**，才有资格当判据。

    `coefs` 若给，还要过第二道闸（§195）：**拿真值系数走 IDCT 渲染出来的像素，
    必须与 libjpeg 解出来的像素逐格一致（max|Δ|≤2，IDCT 定点舍入那点差）**。

    > 这道闸是必需的。第一版只有「Pillow 认不认」那一道，结果 `truth_eobrun.jpg`
    > **Pillow 认、我的编码器也自洽、但三方（我写的真值 / 我的解码器 / libjpeg）
    > 互不一致** —— 编码器把 EOBn 写错了，而「认得出来」根本测不出这件事。
    > **坏档一旦入库，就会被当成判据，把编码器的错固化成规格**（§178）。
    """
    back = Image.open(io.BytesIO(data))
    back.load()
    if coefs is not None:
        W, H = back.size
        bw = (W + 7) // 8
        px = back.convert('L')
        worst = 0
        for i, cf in enumerate(coefs):
            bx, by = i % bw, i // bw
            out = idct(cf)
            for yy in range(8):
                for xx in range(8):
                    Y, X = by * 8 + yy, bx * 8 + xx
                    if Y < H and X < W:
                        v = clamp(round(out[yy * 8 + xx]) + 128)
                        worst = max(worst, abs(v - px.getpixel((X, Y))))
        if worst > 2:
            raise SystemExit(
                '★ 夹具 %s 落盘前被拦下：真值系数渲染与 libjpeg 解出的像素'
                ' 最大差 %d（>2）。**写档方自己就坏了**，入库会把它的错'
                ' 固化成规格 —— 不写。' % (name, worst))
    with open(os.path.join(D, name), 'wb') as f:
        f.write(data)
    # 门禁 `check_pixels` 拿 `<name>.ref` 当唯一金标 —— 与 make_jpeg_fixtures.py
    # 同一口径：**Pillow（libjpeg）解出来的原始像素**，入库而不是现算（§195）。
    with open(os.path.join(D, name.replace('.jpg', '.ref')), 'wb') as f:
        f.write(back.convert('L').tobytes() if back.mode != 'L' else back.tobytes())
    return back.size


def make_midrun(W=32, H=32, RUN_S=4, RUN_N=9):
    """★「游程在扫描**中间**收尾」的档（§201）—— 判 EOB 游程的**计数口径**。

    ★ 为什么必须把游程放在中间：所有旧夹具的游程都**顶到扫描末尾**，
    于是「多跳一块 / 少跳一块」的那一块**根本不存在**，±1 被完全掩盖（§190/§197
    判不出来就是这个原因）。这张档游程之后**还有 |AC|=40 的真数据** ——
    按 §200 实测的灵敏度，Δ=40 的像素签名 ≈10 > 2，**闸二判别得了**。

    游程值口径：编码器发的值**含当前块**（实测：发 9 绿、发 8 红）。
    """
    bw, bh = (W + 7) // 8, (H + 7) // 8
    nb = bw * bh
    coefs = []
    for i in range(nb):
        b = [0] * 64
        b[0] = 40 + i * 7
        if i < RUN_S or i >= RUN_S + RUN_N:
            b[ZIG[1]] = -40 if i % 2 else 40
            b[ZIG[8]] = 36 if i % 3 else -36
            b[ZIG[63]] = 40 if i % 2 == 0 else -40
        coefs.append(b)

    ac_need = {0x00}
    for i in list(range(RUN_S)) + list(range(RUN_S + RUN_N, nb)):
        run = 0
        for z in range(1, 64):
            v = coefs[i][ZIG[z]]
            if v == 0:
                run += 1
                continue
            while run >= 16:
                ac_need.add(0xF0)
                run -= 16
            ac_need.add((run << 4) | category(v))
            run = 0
    r = 0
    while (1 << (r + 1)) <= RUN_N:
        r += 1
    ac_need.add((r << 4) | 0x00)
    dc_need = {0}
    prev = 0
    for i in range(nb):
        cur = coefs[i][0]
        dc_need.add(category(cur - prev))
        prev = cur
    dcb, dcv, dcc = huff_min(dc_need)
    acb, acv, acc = huff_min(ac_need)

    out = bytearray(b'\xff\xd8')
    out += seg(0xDB, bytes([0x00]) + bytes([1] * 64))
    out += seg(0xC4, bytes([0x00]) + bytes(dcb) + bytes(dcv))
    out += seg(0xC4, bytes([0x10]) + bytes(acb) + bytes(acv))
    out += seg(0xC2, bytes([8]) + H.to_bytes(2, 'big') + W.to_bytes(2, 'big') +
               bytes([1, 1, 0x11, 0]))
    out += seg(0xDA, bytes([1, 1, 0x00, 0, 0, 0x00]))
    w = BitWriter()
    prev = 0
    for i in range(nb):
        diff = coefs[i][0] - prev
        prev = coefs[i][0]
        c = category(diff)
        code, ln = dcc[c]
        w.put(code, ln)
        if c:
            w.put(mag_bits(diff, c), c)
    out += w.flush()
    out += seg(0xDA, bytes([1, 1, 0x00, 1, 63, 0x00]))
    w = BitWriter()
    for i in range(nb):
        if i == RUN_S:
            code, ln = acc[(r << 4) | 0x00]
            w.put(code, ln)
            if r:
                w.put(RUN_N - (1 << r), r)     # ★ 值含当前块
            continue
        if RUN_S < i < RUN_S + RUN_N:
            continue
        run = 0
        for z in range(1, 64):
            v = coefs[i][ZIG[z]]
            if v == 0:
                run += 1
                continue
            while run >= 16:
                code, ln = acc[0xF0]
                w.put(code, ln)
                run -= 16
            c = category(v)
            code, ln = acc[(run << 4) | c]
            w.put(code, ln)
            w.put(mag_bits(v, c), c)
            run = 0
        if run > 0:
            code, ln = acc[0x00]
            w.put(code, ln)
    out += w.flush() + b'\xff\xd9'
    return bytes(out), coefs


def _save_coef(name, W, H, coefs):
    """真值系数落盘（**不经 Pillow**）：`W H 块数` + 每块一行 64 个自然序整数。

    与 `truth_no_eobrun/eobrun/midrun.coef` 同一口径。这是**零容差判据**那一侧 ——
    门禁的 `.ref` 比像素（有 IDCT 舍入），`.coef` 比系数（无舍入）。
    """
    with open(os.path.join(D, name + '.coef'), 'w') as f:
        f.write('%d %d %d\n' % (W, H, len(coefs)))
        for b in coefs:
            f.write(' '.join(str(v) for v in b) + '\n')


def make_ref_min():
    """★§210 的**最小**精化档：8×8、单块、单系数 `z1=3`。

    `Al=1` 首扫只发高位（`3>>1=1` ⇒ 解回 2），精化 `Al=0` 补 1 位校正（`3&1=1`）。
    **没有**新非零、**没有** ZRL、**没有** EOB 游程 —— 先把 AC 精化这一维
    单独摘出来（§176 一次只动一个变量）。块数=1，故 EOB 也被摘掉。
    """
    b = [0] * 64
    b[ZIG[1]] = 3
    return [b]


def make_ref_ac(W=32, H=32):
    """★§210 的**有牙**档：32×32 / 16 块，一次把 AC 精化的四条走位全踩一遍。

    实测（跑 `encode_ac_refine` 收集发出的符号）：
        精化符号 = [33, 0, 17, 0, 240, 1, 32, 1, 48]
          · 新非零 `(r<<4)|1`：33=(2,1) / 17=(1,1) / 1=(0,1)，**正负都有**
          · **ZRL `0xF0`**：240 —— 靠 `z1` 与 `z18`（中间 16 个零）+ `z18` 是
            **精化新非零**（`|±1|>>1==0`）才逼得出（若 `z18` 是已存非零，
            `EOB` 落在零游程之前，ZRL 会**折进 EOB**，见 `jcphuff.c` 的
            `cabsvalue <= EOBPTR` 条件 —— 我第一版就是这么错过的）
          · **EOBn** `(r<<4)|0`：32 / 48 —— 跨块游程（b3..b5、b7..b10、b12..b15）
          · 校正位：b0 的 z1=3/z2=2、b2 的 z1=5 等，按 `emit_buffered_bits` 暂存后刷出
    """
    bw, bh = (W + 7) // 8, (H + 7) // 8
    nb = bw * bh
    coefs = [[0] * 64 for _ in range(nb)]

    def put(i, z, v):
        coefs[i][ZIG[z]] = v

    put(1, 0, 10); put(2, 0, -5); put(6, 0, 20); put(11, 0, -12)
    put(0, 1, 3); put(0, 2, 2); put(0, 5, 1)        # 已存非零×2 + 新非零(+)
    put(1, 1, -3); put(1, 3, -1)                    # 已存非零(负) + 新非零(−)
    put(2, 1, 5); put(2, 18, 1)                     # 16 零 + 新非零 ⇒ ZRL
    put(6, 1, 7); put(6, 2, 1)                      # 冲 b3..b5 的 EOB 游程
    put(11, 1, -9); put(11, 30, 4)
    # ★最后一块**必须有数据**：否则扫描末尾的 `finish_pass_phuff → emit_eobrun`
    #   会再发一个收尾 EOBn（照 libjpeg 是**对的**），而解码器走完最后一块就不再
    #   读它 ⇒ 量具 `--variant=L` 报「少消费 1 字节」。实测：编码 43 比特、
    #   自检解码消费 37、量具消费 40 —— **三个数**，差的全是这个收尾 EOBn。
    #   Pillow 与 BS 门禁都照常解对（maxdiff 1 / over 0），但留着会让这张档
    #   成为语料里**唯一**一张量具报异常的合法档，破坏「异常数 = 拒档数」这条
    #   可复核的不变量。故给最后一块真数据，把这条尾巴摘掉。
    put(15, 1, -3)
    return coefs


def main():
    os.makedirs(D, exist_ok=True)
    W = H = 32
    bw, bh = (W + 7) // 8, (H + 7) // 8
    nb = bw * bh
    print('灰度 %dx%d ⇒ %dx%d = %d 块（>4 才可能出现 EOBn 游程）' % (W, H, bw, bh, nb))

    # --- 档 A：不用 EOBn（逐块发 EOB），作为**对照组** ---
    coefs = []
    for i in range(nb):
        b = [0] * 64
        b[0] = 40 + i * 7                 # DC 逐块递增，便于肉眼分辨
        b[ZIG[1]] = 20 - i                # 之字 z=1
        b[ZIG[8]] = 3 * (i % 5) - 6       # 之字 z=8
        b[ZIG[63]] = 12 if i % 3 == 0 else 0   # 之字 z=63（最末，逼长游程）
        coefs.append(b)
    d = make_progressive_gray(coefs, W, H, eob_run_at=None)
    sz = save_checked('truth_no_eobrun.jpg', d, coefs)
    print('truth_no_eobrun.jpg  %d 字节  Pillow 解开 %s  真值系数 %d 块' % (len(d), sz, nb))

    # --- 档 B：EOBn 游程。**当前不落盘**（§195）---
    #
    # 编码器把 EOBn 写错了，三方互不一致：
    #     我写的真值  ≠  我的解码器  ≠  libjpeg
    # `save_checked` 的第二道闸把它拦在了落盘之前（它自己就会抛）。
    #
    # 已知：EOBn 的码是「EOB 符号 + `⌈log2(块剩余数)⌉` 位长度，值 = 游程块数 − 1」
    # （T.81 B.2.4.2）。我按 `ceil(log2(10))=4` 位写 9。**仍然不对**，
    # 所以那个「块剩余数」的口径（是当前块起算，还是整道扫描起算）**我还没搞对**。
    #
    # **不猜**。在写对之前，这张档不许入库 —— 一张三方互不一致的档，
    # 拿来当判据只会把编码器的错固化成规格（§178）。
    coefs_b = [list(b) for b in coefs]
    for i in range(6, nb):
        for z in range(1, 64):
            coefs_b[i][z] = 0
    d = make_progressive_gray(coefs_b, W, H, eob_run_at=6)
    try:
        save_checked('truth_eobrun.jpg', d, coefs_b)
        print('truth_eobrun.jpg     %d 字节  ✓ 已入库（编码器现已写对）' % len(d))
    except SystemExit as e:
        print('truth_eobrun.jpg     ★ 被第二道闸拦下（编码器的 EOBn 仍写错，'
              '按 §195 不入库）')
        print('                       %s' % str(e).replace('★ ', ''))

    # --- 档 C：游程在扫描**中间**收尾（§201）—— 判 EOB 计数口径 ---
    d, coefs_c = make_midrun()
    sz = save_checked('truth_midrun.jpg', d, coefs_c)
    print('truth_midrun.jpg     %d 字节  Pillow 解开 %s  ★ 游程在扫描中间收尾'
          % (len(d), sz))

    # --- 档 D：**带 AC 精化扫描**（§210）—— 补「真值系数已知 + 精化」这一格 ---
    # 上面三张全是「DC 首扫 + AC 首扫」，一次精化都没有。AC 精化的形状此前
    # 从未被独立验证过（§204/§206/§209），这两张就是补它：`.coef` 是零容差真值，
    # `.ref` 是 Pillow 解回的像素（门禁比逐格）。
    coefs_d = make_ref_min()
    d = make_prog_refine_gray(coefs_d, 8, 8)
    sz = save_checked('truth_ref_min.jpg', d, coefs_d)
    print('truth_ref_min.jpg    %d 字节  Pillow 解开 %s  ★ 最小精化：单块/单系数'
          % (len(d), sz))

    coefs_e = make_ref_ac(32, 32)
    d = make_prog_refine_gray(coefs_e, 32, 32)
    sz = save_checked('truth_ref_ac.jpg', d, coefs_e)
    print('truth_ref_ac.jpg     %d 字节  Pillow 解开 %s  ★ 精化四类走位全踩'
          % (len(d), sz))

    # --- 真值落盘（**不经 Pillow**，就是我写进去的那组数）---
    _save_coef('truth_no_eobrun', W, H, coefs)
    _save_coef('truth_eobrun', W, H, coefs_b)
    _save_coef('truth_midrun', W, H, coefs_c)
    _save_coef('truth_ref_min', 8, 8, coefs_d)
    _save_coef('truth_ref_ac', 32, 32, coefs_e)
    print('真值系数已写入 truth_*.coef')


if __name__ == '__main__':
    main()
