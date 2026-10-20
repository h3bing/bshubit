#!/usr/bin/env python3
# ================================================================
# @title: 12-bit 夹具的**外部裁判**生成器（libjpeg-turbo 12-bit 编译版）
# @layer: tools
# @category: tool
# @description: 用**真 IJG**（libjpeg-turbo `WITH_12BIT=1` 编译出的 cjpeg/djpeg）
#   为 12-bit 夹具造码流与金标，替掉 §218 当时「无独立裁判」的自证格局。
#
#   **为什么现在做得到**（§218 当时的判断已被推翻）：
#   §218 记的是「Pillow/libjpeg 都是 8-bit 编译，造不出 12-bit 夹具，
#   故无独立裁判」。这个判断对**发行版二进制**成立，但漏了一条路：
#   `apt-get source libjpeg-turbo` 能拿到**真源码**，而 libjpeg-turbo 自带
#   `WITH_12BIT` 编译开关（CMakeLists.txt:187），编出来的 cjpeg/djpeg
#   就是**货真价实的 IJG 12-bit 编解码器**。本工具就是那把裁判。
#
#   **与 §218 的自证格局的差别（这是本工具存在的全部理由）**：
#   §218 的链路是「我写的编码器 → BS 解码器 → 我写的金标」，三头两尾都是
#   我自己，共谋错误互相抵消即全绿。本工具的链路是
#   「**IJG 编码** → BS 解码器 → **IJG 解码金标**」，
#   夹具与金标两头都是 IJG，BS 夹在中间当被考者 ——
#   BS 与 IJG 不可能共享同一个对 T.81 的误读。
#
#   **纪律**（与 jpeg_write411.py 同一族）：
#   ① 夹具 `.jpg` = cjpeg 的**原始字节**（不转手）；
#   ② 金标 `.ref` = djpeg 解回的**裸 u16 小端平面**（不转手）；
#   ③ 两者都由 IJG 产出，本工具**只负责调 cjpeg/djpeg 并排版**，
#      不参与任何一个像素值的决定。
#
#   ---------------------------------------------------------------
#   **重建这把裁判的完整步骤**（入库的 `.jpg`/`.ref` 是门禁的真值；
#    这段只在需要重造夹具时用，日常门禁**不依赖**它，见下）
#
#     # 1) 取真源码（发行版只有 8-bit 编译的二进制，必须走源码）
#     sed -i 's|^deb \(http.*ubuntu\)|deb-src \1|' /etc/apt/sources.list
#     apt-get update
#     apt-get source libjpeg-turbo8          # → libjpeg-turbo-2.1.2/
#
#     # 2) 打开 12-bit 开关编出 cjpeg/djpeg
#     cmake -S libjpeg-turbo-2.1.2 -B b12 -DWITH_12BIT=1 \
#           -DENABLE_SHARED=0 -DENABLE_STATIC=1 \
#           -DWITH_SIMD=0 -DWITH_TURBOJPEG=0 -DWITH_JAVA=0 \
#           -DCMAKE_BUILD_TYPE=Release
#     cmake --build b12 -j"$(nproc)" --target djpeg-static cjpeg-static
#     #   ⇒ b12/djpeg-static、b12/cjpeg-static（12-bit 版 djpeg 不再报
#     #     `Unsupported JPEG data precision 12`）
#
#     # 3) 造夹具
#     python3 tests/tools/jpeg12_ref.py build
#
#   **门禁不依赖本工具**：`tests/cases/jpeg.bs` 吃的是**已入库**的 `.jpg`/`.ref`
#   字节，判据由 `tests/expected/jpeg.out` 兜。裁判链只需在**重造夹具时**可用 ——
#   这与 §222 那条「改编码器后必须重跑 dump→referee→金标整条链」是同一个纪律：
#   **门禁吃入库字节，但入库字节的来历必须可重演**，否则没人能说清它们是谁编的。
#
#   @usage: python3 tests/tools/jpeg12_ref.py build
#   @env:   JPEG12_CJPEG / JPEG12_DJPEG（默认 /tmp/opencode/jt/b12/{c,d}jpeg-static）
# ================================================================

"""用真 IJG 12-bit cjpeg/djpeg 造 12-bit 夹具与金标。"""

import os
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, '..', 'data', 'jpeg')

CJPEG = os.environ.get('JPEG12_CJPEG', '/tmp/opencode/jt/b12/cjpeg-static')
DJPEG = os.environ.get('JPEG12_DJPEG', '/tmp/opencode/jt/b12/djpeg-static')


# ---------------------------------------------------------------- 测试图案
def pat_gradient(w, h):
    """左→右 + 上→下 双斜坡，满 12-bit 量程。逼出 AC 直流与多个 AC 系数。"""
    out = []
    for y in range(h):
        for x in range(w):
            out.append(((x * 4095) // max(w - 1, 1) + (y * 2047) // max(h - 1, 1)) & 0xFFF)
    return out


def pat_checker(w, h):
    """8×8 格棋盘（块内恒定、块间跳变）：逼出块 DC 差分 + ZRL/EOB 混合。"""
    out = []
    for y in range(h):
        for x in range(w):
            blk = ((x // 8) + (y // 8)) % 2
            out.append(4095 if blk else 0)
    return out


def pat_zigzag(w, h):
    """之字序频率斜坡：同一块内相邻样本差很大 ⇒ AC 高频系数显著。"""
    out = []
    for y in range(h):
        for x in range(w):
            v = ((x * 4095) // max(w - 1, 1)) if (x + y) % 2 == 0 else ((4095 * y) // max(h - 1, 1))
            out.append(v)
    return out


def pat_ramp_blocks(w, h):
    """逐块递增的常量块：每个块 DC 不同、块内 AC 全 0 ⇒ 专考 DC 差分预测链。

    这张与其它张互补：其它张 AC 满块，它一块 AC 都没有。
    没有它，「DC 预测器跨块累加」这条判据就没有能钉住它的正例 ——
    全 AC 零 + 全 DC 零的常量图会让该判据恒真（恒真的判据不是判据）。
    """
    out = []
    nbx = (w + 7) // 8
    for y in range(h):
        for x in range(w):
            out.append(((x // 8) + (y // 8) * nbx) * 137 % 4096)
    return out


def pat_noise(w, h):
    """确定性伪随机（固定 LCG，非真随机）：保证每次生成逐字节可复现。"""
    out = []
    s = 12345
    for _ in range(w * h):
        s = (1103515245 * s + 12345) & 0x7FFFFFFF
        out.append((s >> 12) & 0xFFF)
    return out


PATTERNS = [
    ('g12_grad',   16, 12, pat_gradient),
    ('g12_check',  16, 12, pat_checker),
    ('g12_zigzag', 24, 16, pat_zigzag),
    ('g12_ramp',   32, 16, pat_ramp_blocks),
    ('g12_noise',  16, 16, pat_noise),
    ('g12_wide',   40, 24, pat_gradient),
]

# --- 12-bit 且 **PQ=1（16-bit 量化表）**（bug.md §228）---
# 上面六张全是 `-quality 95/75` 档：实测 IJG 12-bit cjpeg 只有 quality≤20 才会
# 切到 PQ=1。★原因**不是**「按精度把表放大 16 倍」（§228 当初这么猜，本轮读源码
# 推翻）：`jcparam.c:52-59` 里唯一与精度有关的是 `temp>32767` 那道夹子，表值仍是
# `basic*5000/quality/100`；而 `cjpeg.c:283` 默认 `force_baseline=FALSE`（"allow
# 16-bit quantizers"），于是 8-bit 那条 `>255 ⇒ 255` 的钳位**不生效** —— 表值一到
# 303（q=20）就越过 255，DQT 只能改用 16-bit 表项（PQ=1）。门在 quality≈20 处。
# 于是「12-bit 解码已收」这个说法在**夹具层面有个洞**：
# 一批 quality≤20 的真 IJG 文件，本仓解码器当场返回 NULL（实测 q20/q10/q1 三张），
# 因为 DQT 解析里挂着一条 `val > 255 ⇒ 拒` 的夹子 + qtab 按 u8 存。
# 这两张就是钉那个洞的：表值 303..6050，全部 >255，走的是 u16 那条槽。
# ★**这两个 quality 档必须不带 `-baseline`**：实测 IJG 在 baseline 模式下把量化表
#   项**夹到 ≤255 并发 PQ=0**（q=10 带 `-baseline` ⇒ 表值正好卡在 255），于是
#   「PQ=1」这个夹具的前提悄悄没了。下面的断言就是为了让这种退化当场响。
PQ1_PATTERNS = [
    ('g12_pq1_grad',  16, 12, pat_gradient, 10),
    ('g12_pq1_noise', 16, 16, pat_noise,     1),
]

# --- 彩色 12-bit（bug.md §225）---
# 灰度那组只考「IDCT + u16 写出 + DC 差分」；彩色另考两维：
#   ① **色度中心**：12-bit 的 CENTERJSAMPLE 是 2048 而非 128。用 8-bit 的中心
#      去减 2048 量级的色度，误差是**整档**的（不是偏一点点），所以图案必须
#      在**色度上**也铺开量程才照得出来 —— 纯灰度图案（cb=cr=2048）照不出来。
#   ② **上采样**：色度平面比亮度小（4:2:0 是 1/4 样本），插值滤波选得对不对
#      直接落在色带上。
# 因此这组的图案都**不是**灰度图：色度随坐标大幅摆动，且相邻色度样本刻意取不同值。
def c_grad(w, h):
    """RGB 三通道各自铺满量程的缓坡；色度随之大幅摆动。"""
    out = []
    for y in range(h):
        for x in range(w):
            r = (x * 4095) // max(w - 1, 1)
            g = (y * 4095) // max(h - 1, 1)
            b = ((x * 2 + y * 3) * 4095) // (2 * (w - 1) + 3 * (h - 1))
            out.append((r, g, b))
    return out


def c_chroma(w, h):
    """**色度主导**：亮度压在中灰不动，色度上下左右摆 —— 专钉「中心 2048」那一格。

    若 BS 仍拿 128 当中心，cb/cr 会在 -1920..+1919 上取样，整片色带全偏；
    亮度恒定又保证偏差**只可能**来自色度那一维，不会与 IDCT 误差混淆。
    """
    out = []
    for y in range(h):
        for x in range(w):
            r = 2048
            g = 2048
            b = 2048 + (((x * 2 - (w - 1)) * 2047) // max(w - 1, 1)) + \
                (((y * 2 - (h - 1)) * 2047) // max(h - 1, 1))
            out.append((max(0, min(4095, r)), max(0, min(4095, g)), max(0, min(4095, b))))
    return out


def c_sat(w, h):
    """高饱和色块（相邻块跳变）：逼出**色度 DC 差分**与**块边界**的插值行为。"""
    out = []
    for y in range(h):
        for x in range(w):
            k = ((x // 8) + (y // 8)) % 2
            if k == 0:
                out.append((4095, 0, 0))
            elif k == 1:
                out.append((0, 4095, 0))
            else:
                out.append((0, 0, 4095))
    return out


COLOR_PATTERNS = [
    # 名字 / w / h / 图案 / cjpeg 子采样
    ('c12_444',  16, 12, c_grad,   '1x1'),   # 无上采样，只考色度中心
    ('c12_422',  16, 12, c_grad,   '2x1'),
    ('c12_420',  16, 12, c_grad,   '2x2'),
    ('c12_chroma', 24, 16, c_chroma, '1x1'),  # 亮度恒定、只摆色度：专钉中心 2048
    ('c12_sat',  24, 16, c_sat,    '2x2'),   # 饱和色块：色度 DC 差分 + 块边界
]

# --- 12-bit 渐进（SOF2，bug.md §226）---
# 载体早就是通的（IJG 对 progressive 一律发 M_SOF2，BS 本就收 SOF2），
# 所以这里要验的不是「找不找得到文件」，而是**渐进那套 DC 首次/精化、
# AC 首次/精化、逐次逼近 Al=2→1→0 在 bps=2 下对不对**。
# 灰度/彩色那两组全是非渐进，一次扫描就把系数写完；渐进要多走
# 几轮「补位」逻辑，那是**完全不同的代码路径**。
PROG_QUALITY = 75   # 见 main_build 里的理由：q≥90 时 DC 精化结构性退化

PROG_PATTERNS = [
    # 名字 / w / h / 图案 / 灰度? / 子采样
    ('g12p_gray', 16, 12, pat_gradient, True,  '1x1'),   # 4 块，基础渐进 DC/AC 精化
    ('g12p_noise', 16, 16, pat_noise,    True,  '1x1'),   # AC 饱满，逼高段哈夫曼符号
    # ★块数 > 4：正是 §206 记的「会编出 EOBn 游程」那个形状。
    #   渐进在块数少时 libjpeg 不发 EOBn，块一多才发 —— 没有这一张，
    #   「渐进 AC 精化」这条判据就可能只在**退化**形状上被验过（§206 教训）。
    ('g12p_wide', 40, 24, pat_noise,     True,  '1x1'),   # 5×3 = 15 块 ⇒ EOBn
    ('c12p_444',  16, 12, c_grad,        False, '1x1'),   # 彩色渐进 + 无上采样
    ('c12p_420',  16, 12, c_grad,        False, '2x2'),   # 彩色渐进 + 上采样
]


# ---------------------------------------------------------------- IJG 调用
def write_ppm(path, w, h, samples, gray=True):
    """写 16-bit **P6** PPM（maxval 4095），再由 cjpeg 决定收成 1 还是 3 分量。

    为什么不用 P5：**实测** 12-bit 编译版的 cjpeg 拒收 16-bit P5
    （`Bogus input colorspace`，P5/P6 都试过，见 §224 记录），
    而 P6 + `-grayscale` 正常，且产出仍是 Nf=1 灰度 —— 输入容器是 P6，
    但**码流里只有单分量**，不引入任何色度成分。
    彩色档不加 `-grayscale`，P6 原样进 ⇒ cjpeg 自己转 YCbCr（与 §225 的考题同形）。
    """
    with open(path, 'wb') as f:
        f.write(b'P6\n%d %d\n4095\n' % (w, h))
        for v in samples:
            if gray:
                f.write(struct.pack('>HHH', v, v, v))
            else:
                f.write(struct.pack('>HHH', v[0], v[1], v[2]))


def run(cmd):
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError('%s failed rc=%d: %s' % (cmd, r.returncode, r.stderr.decode()[:400]))


def cjpeg_encode(ppm, jpg, quality, baseline, gray=True, sample=None, prog=False):
    """调 IJG cjpeg 编码。`baseline` 为真时强制 SOF0（拒 SOF1/extended）。

    ★`-baseline` 对 12-bit **无效**且**不必**指望它：IJG `jcmarker.c:517`
    在 `data_precision != 8` 时直接 `is_baseline = FALSE` ⇒ 必发 SOF1。
    参数留着是为了让「压不住」这件事**每次跑都被验证一次**而不是靠注释断言。
    同理 `-progressive` 与 `-baseline` 互斥（IJG 报错），所以两者不同时给。

    ★渐进档发的是 **SOF2**（`jcmarker.c:540`：progressive Huffman ⇒ M_SOF2），
    **与精度无关** —— 12-bit 渐进同样是 SOF2。故 §224 放行 SOF1 之后，
    12-bit 渐进这条路的**载体早就是通的**（BS 本就收 SOF2），本节要验的是
    「渐进那套 DC/AC 精化在 bps=2 下对不对」，而不是「能不能找到载体」。
    """
    cmd = [CJPEG, '-quality', str(quality)]
    if gray:
        cmd.append('-grayscale')
    if sample:
        cmd += ['-sample', sample]
    if prog:
        cmd.append('-progressive')
    elif baseline:
        cmd.append('-baseline')
    cmd += ['-outfile', jpg, ppm]
    run(cmd)


def djpeg_decode(jpg, pgm, ch=1):
    """调 IJG djpeg 解码成 16-bit PGM/PPM（maxval 4095）。`ch` = 1 灰度 / 3 彩色。

    **PGM/PPM raw 载荷是大端**（Netpbm 规定 MSB first）—— 首次实现时按小端读，
    读出 max=65287 的荒谬值才暴露。金标 `.ref` 另存为**小端** u16 以与
    §218 既有夹具（`jpeg_write12.py` 写的是 `.to_bytes(2,'little')`）一致。

    彩色档 djpeg 出的是 **P6**（R'G'B'，非 YCbCr）—— 金标因此在 RGB 域，
    与 BS 的输出同域，详见 `build_color_one` 的注释。
    """
    run([DJPEG, '-outfile', pgm, jpg])
    with open(pgm, 'rb') as f:
        d = f.read()
    want_magic = b'P5' if ch == 1 else b'P6'
    if d[:2] != want_magic:
        raise ValueError('not %s: %r' % (want_magic.decode(), d[:2]))
    # 逐 token 跳过头（magic 之后：w h maxval），不用 isspace 免得空切片死循环
    i = 2
    vals = []
    while len(vals) < 3:
        if d[i] == 0x0A or d[i] == 0x20 or d[i] == 0x09 or d[i] == 0x0D:
            i += 1
            continue
        j = i
        while not (d[j] in (0x0A, 0x20, 0x09, 0x0D)):
            j += 1
        vals.append(int(d[i:j]))
        i = j
    i += 1  # 吃掉 maxval 后的单个分隔符
    w, h, maxval = vals
    if maxval < 256:
        raise ValueError('djpeg produced %d-bit PGM, want 16-bit' % maxval)
    n = w * h * ch
    body = d[i:i + n * 2]
    if len(body) != n * 2:
        raise ValueError('short payload %d != %d' % (len(body), n * 2))
    samples = struct.unpack('>%dH' % n, body)
    if n != len(samples):
        raise ValueError('sample count mismatch')
    return w, h, list(samples)


# ---------------------------------------------------------------- 主流程
def dqt_info(jpg):
    """读码流里各张量化表的 (tq, PQ, max)。PQ=1 ⇒ 表项是 16-bit。

    用来**自证夹具的来历**：PQ=1 那组如果哪天 IJG 改flags、或 quality 选得不
    够低，退化成 PQ=0 表，这批夹具就悄悄不再考 u16 那条槽了 —— 断言让它当场响。
    """
    d = open(jpg, 'rb').read()
    out = []
    i = 2
    while i + 4 <= len(d):
        if d[i] != 0xFF:
            break
        mk = d[i + 1]
        ln = struct.unpack('>H', d[i + 2:i + 4])[0]
        if mk == 0xDB:
            p = i + 4
            end = i + 2 + ln
            while p < end:
                pq = d[p] >> 4
                step = pq + 1
                if step == 1:
                    vals = [d[p + 1 + k] for k in range(64)]
                else:
                    vals = [struct.unpack('>H', d[p + 1 + 2 * k:p + 3 + 2 * k])[0]
                            for k in range(64)]
                out.append((d[p] & 15, pq, max(vals)))
                p += 1 + 64 * step
        if mk == 0xDA:
            break
        i += 2 + ln
    return out


def build_one(name, w, h, fn, quality=95, baseline=True, prog=False):
    ppm = os.path.join(D, '.%s.ppm' % name)
    jpg = os.path.join(D, '%s.jpg' % name)
    pgm = os.path.join(D, '.%s.pgm' % name)
    ref = os.path.join(D, '%s.ref' % name)

    src = fn(w, h)
    assert len(src) == w * h
    assert all(0 <= v <= 4095 for v in src), 'sample out of 12-bit range'

    write_ppm(ppm, w, h, src)
    cjpeg_encode(ppm, jpg, quality, baseline, prog=prog)
    gw, gh, got = djpeg_decode(jpg, pgm)
    if (gw, gh) != (w, h):
        raise ValueError('IJG size %dx%d != %dx%d' % (gw, gh, w, h))

    # 金标 = djpeg 解回的裸 u16 小端平面。**不与原图混为一谈**：
    # 有损编解码必然有误差，原图不是金标，IJG 的解码输出才是。
    with open(ref, 'wb') as f:
        for v in got:
            f.write(struct.pack('<H', v))

    # 自证：原图 vs 金标的偏离，作为容差选型的**实测**依据
    dev = max(abs(a - b) for a, b in zip(src, got))
    for p in (ppm, pgm):
        os.remove(p)
    return len(got), dev, os.path.getsize(jpg)


def build_color_one(name, w, h, fn, sample, prog=False, quality=95):
    """彩色档：码流与金标两端都是 IJG。金标 = **djpeg 转回 RGB 后的 u16 平面**。

    ★这里有一处**必须说清**的不对称：djpeg 默认把 YCbCr 转回 **RGB** 输出，
    所以金标是 RGB，而**不是**原始的 YCbCr 样本。BS 输出的也是 RGB，两边同域
    才能逐格比 —— 若拿 BS 的 YCbCr 去比 IJG 的 RGB，比的是两样不同的东西。
    但这也意味着「金标」含**两重**误差：① 有损量化误差；② IJG 自己的 YCbCr→RGB
    舍入。BS 用的是同一套 BT.601 定点系数（照 jdcolor.c 抄），故 ② 基本抵消，
    剩下的 ① 与 IDCT 舍入同量级 —— 容差按**实测**定，不按猜。
    """
    ppm = os.path.join(D, '.%s.ppm' % name)
    jpg = os.path.join(D, '%s.jpg' % name)
    pgm = os.path.join(D, '.%s.ppm.out' % name)
    ref = os.path.join(D, '%s.ref' % name)

    src = fn(w, h)
    assert len(src) == w * h
    for px in src:
        assert len(px) == 3
        for v in px:
            assert 0 <= v <= 4095, 'sample out of 12-bit range: %r' % (px,)

    write_ppm(ppm, w, h, src, gray=False)
    cjpeg_encode(ppm, jpg, quality, True, gray=False, sample=sample, prog=prog)
    gw, gh, got = djpeg_decode(jpg, pgm, ch=3)
    if (gw, gh) != (w, h):
        raise ValueError('IJG size %dx%d != %dx%d' % (gw, gh, w, h))
    if len(got) != w * h * 3:
        raise ValueError('color gold sample count %d != %d' % (len(got), w * h * 3))

    with open(ref, 'wb') as f:
        for v in got:
            f.write(struct.pack('<H', v))

    # 逐通道的最大偏离；仅作读数（门禁拿的是 djpeg 的输出，不是这个）
    # ★首版写成 `got[c]`（把**交错平面**当**逐像素数组**取），报出 max|d|=4095
    #   的荒谬值 —— 与当年 PGM 大小端那次同一族的「读错导致读数荒谬」。
    #   正确索引是 `got[i*3 + c]`。
    dev = 0
    for i, px in enumerate(src):
        for c in range(3):
            dev = max(dev, abs(px[c] - got[i * 3 + c]))
    for p in (ppm, pgm):
        os.remove(p)
    return w * h * 3, dev, os.path.getsize(jpg)


def build_reject_cmyk12(src_name='cmyk_444'):
    """造 12-bit **四分量**（CMYK/YCCK 形状）的**拒档**。

    为什么需要：§225 放开了彩色 12-bit，却把 `prec==12 && nfc==4` **明拒**了。
    一条**没有夹具**的明拒就是**没有判据的明拒** —— 哪天有人把那行删了，
    门禁不会有任何反应（那只是「本来就没测过」的那种绿）。

    ★**怎么造才对**（本函数改过一次，第一版是错的，记下来备查）：

    第一版拿一张 12-bit **三分量**档把 Nf 由 3 改成 4。实测**钉不住**：
    去掉那条拒档守卫后，门禁输出**逐字节相同** —— 因为那份文件除了
    「Nf 声明为 4」之外**本身就不合法**（载荷里只有 3 个分量表项），
    它**本来就会因为别的原因被拒**，于是「守卫在不在」观测不到差别。
    这正是本仓反复记的那条：**拒档要改在真字段上，且改完必须仍然合法**，
    否则它钉的是别的格子。

    正确做法：拿一张**本来就合法的 8-bit 四分量**档（`cmyk_444.jpg`，
    SOF0 P=8 Nf=4），把 **P 由 8 改成 12**。于是：
      · 守卫在 ⇒ 因 `prec==12 && nfc==4` 拒 ⇒ 判据绿；
      · 守卫被删 ⇒ 文件**合法**，会一路走进 CMYK 路径（用 255 基数去解
        12-bit 样本，解出错图但**非空**）⇒ `rej_cmyk12.reject` 变 1 ⇒ **红**。
    这样这条守卫才真的被钉住。

    偏移口径：SOF 段 `FF Cx | len(2) | P | H(2) | W(2) | Nf | 分量…`，
    `FF` 的下标 i ⇒ **P 在 i+4**（§213 修过的那套口径）。
    金标：**没有金标**。它是拒档，判据只有「必须拒档」。
    """
    src = os.path.join(D, '%s.jpg' % src_name)
    dst = os.path.join(D, 'rej_cmyk12.jpg')
    d = bytearray(open(src, 'rb').read())
    i = d.find(b'\xff\xc0')          # 8-bit 四分量是 SOF0
    if i < 0:
        raise ValueError('%s: no SOF0' % src_name)
    if d[i + 4] != 8:
        raise ValueError('%s: expected P=8, got %d' % (src_name, d[i + 4]))
    if d[i + 9] != 4:
        raise ValueError('%s: expected Nf=4, got %d' % (src_name, d[i + 9]))
    d[i + 4] = 12
    with open(dst, 'wb') as f:
        f.write(bytes(d))
    return os.path.getsize(dst), i


def main_build():
    if not (os.path.exists(CJPEG) and os.path.exists(DJPEG)):
        print('!! 缺 IJG 12-bit 裁判：%s / %s 不存在' % (CJPEG, DJPEG))
        print('   构建：见本文件头注「重建这把裁判的完整步骤」')
        return 1
    total = 0
    print('--- 灰度 12-bit（SOF1 扩展顺序，§224）---')
    for name, w, h, fn in PATTERNS:
        n, dev, sz = build_one(name, w, h, fn)
        total += 1
        print('%-12s %2dx%-2d  %4dB  %5d 样本  IJG 解回 vs 原图 max|d|=%d'
              % (name + '.jpg', w, h, sz, n, dev))
    print('\n--- 彩色 12-bit（YCbCr 3 分量，§225）---')
    for name, w, h, fn, sample in COLOR_PATTERNS:
        n, dev, sz = build_color_one(name, w, h, fn, sample)
        total += 1
        print('%-12s %2dx%-2d  %4dB  %5d 样本  %-4s  IJG RGB 解回 vs 原图 max|d|=%d'
              % (name + '.jpg', w, h, sz, n, sample, dev))
    print('\n--- 12-bit 渐进（SOF2，§226）---')
    # ★**质量必须低于 90**，否则 DC 精化那一格**结构性退化**（§226 实测）：
    #   libjpeg 亮度 DC 量化步长 = (16 × (200−2q))/100；块 DC 系数 = 8m/步长。
    #     q=95 → 步长 2 → q0 = 4m ⇒ **低两位恒为 0** ⇒ DC 精化补的那一位
    #            永远是 0，「把 DC 精化整个丢掉」这种错**照不出来**。
    #     q=75 → 步长 8 → q0 = m ⇒ 低两位随内容变 ⇒ 那一格才真的被验到。
    #   实测：q=95 的渐进夹具对「DC 精化丢位」注入**零红**，q=75 立刻红。
    for name, w, h, fn, gray, sample in PROG_PATTERNS:
        if gray:
            n, dev, sz = build_one(name, w, h, fn, quality=PROG_QUALITY, prog=True)
        else:
            n, dev, sz = build_color_one(name, w, h, fn, sample, prog=True, quality=PROG_QUALITY)
        total += 1
        print('%-12s %2dx%-2d  %4dB  %5d 样本  %-4s  IJG 解回 vs 原图 max|d|=%d'
              % (name + '.jpg', w, h, sz, n, sample, dev))
    print('\n--- 12-bit **PQ=1（16-bit 量化表）**（bug.md §228）---')
    for name, w, h, fn, q in PQ1_PATTERNS:
        # ★`baseline=False` 是**必须**的：实测 `-baseline` 会把量化表**钳到 8-bit**
        #   （q=10 带 `-baseline` ⇒ PQ=0 max=255；去掉 ⇒ PQ=1 max=605）。也就是说
        #   `-baseline` 除了压不住 SOF1，还会**改表精度** —— 这一条是本轮断言替我们抓到的。
        n, dev, sz = build_one(name, w, h, fn, quality=q, baseline=False)
        info = dqt_info(os.path.join(D, '%s.jpg' % name))
        if not info or any(t[1] != 1 for t in info):
            raise ValueError('%s: IJG 没发 PQ=1 表（q=%d，%r）—— 夹具退化，'
                             '这一组不再考 u16 量化表槽' % (name, q, info))
        if max(t[2] for t in info) <= 255:
            raise ValueError('%s: 表值未越过 255（%r）—— 钉不住 u16 槽' % (name, info))
        total += 1
        print('%-14s %2dx%-2d  %4dB  %5d 样本  q=%-3d %-24s  IJG 解回 vs 原图 max|d|=%d'
              % (name + '.jpg', w, h, sz, n, q,
                 ' '.join('tq%d PQ%d max=%d' % t for t in info), dev))
    sz, off = build_reject_cmyk12()
    print('\n--- 拒档（无金标，判据只有「必须拒档」）---')
    print('rej_cmyk12.jpg  %4dB  SOF1 的 Nf 由 3 改 4（偏移 %d）' % (sz, off))
    print('\n共 %d 张正例 + %d 张拒档，金标 %d 份（.ref = djpeg 裸 u16 小端平面）'
          % (total, 1, total))
    return 0


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'build'
    sys.exit(main_build() if cmd == 'build' else 1)