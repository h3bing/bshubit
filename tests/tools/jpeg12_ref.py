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


# ---------------------------------------------------------------- IJG 调用
def write_ppm(path, w, h, samples):
    """写 16-bit **P6** PPM（maxval 4095），再由 cjpeg `-grayscale` 收成单分量。

    为什么不用 P5：**实测** 12-bit 编译版的 cjpeg 拒收 16-bit P5
    （`Bogus input colorspace`，P5/P6 都试过，见 §224 记录），
    而 P6 + `-grayscale` 正常，且产出仍是 Nf=1 灰度 —— 输入容器是 P6，
    但**码流里只有单分量**，不引入任何色度成分。
    """
    with open(path, 'wb') as f:
        f.write(b'P6\n%d %d\n4095\n' % (w, h))
        for v in samples:
            f.write(struct.pack('>HHH', v, v, v))


def run(cmd):
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError('%s failed rc=%d: %s' % (cmd, r.returncode, r.stderr.decode()[:400]))


def cjpeg_encode(ppm, jpg, quality, baseline):
    """调 IJG cjpeg 编码。`baseline` 为真时强制 SOF0（拒 SOF1/extended）。"""
    cmd = [CJPEG, '-quality', str(quality), '-grayscale']
    if baseline:
        cmd.append('-baseline')
    cmd += ['-outfile', jpg, ppm]
    run(cmd)


def djpeg_decode(jpg, pgm):
    """调 IJG djpeg 解码成 16-bit 灰度 PGM（maxval 4095）。

    **PGM raw 载荷是大端**（Netpbm 规定 MSB first）—— 首次实现时按小端读，
    读出 max=65287 的荒谬值才暴露。金标 `.ref` 另存为**小端** u16 以与
    §218 既有夹具（`jpeg_write12.py` 写的是 `.to_bytes(2,'little')`）一致。
    """
    run([DJPEG, '-outfile', pgm, jpg])
    with open(pgm, 'rb') as f:
        d = f.read()
    if d[:2] != b'P5':
        raise ValueError('not P5: %r' % d[:2])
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
    body = d[i:i + w * h * 2]
    if len(body) != w * h * 2:
        raise ValueError('short payload %d != %d' % (len(body), w * h * 2))
    samples = struct.unpack('>%dH' % (w * h), body)
    if w * h != len(samples):
        raise ValueError('sample count mismatch')
    return w, h, list(samples)


# ---------------------------------------------------------------- 主流程
def build_one(name, w, h, fn, quality=95, baseline=True):
    ppm = os.path.join(D, '.%s.ppm' % name)
    jpg = os.path.join(D, '%s.jpg' % name)
    pgm = os.path.join(D, '.%s.pgm' % name)
    ref = os.path.join(D, '%s.ref' % name)

    src = fn(w, h)
    assert len(src) == w * h
    assert all(0 <= v <= 4095 for v in src), 'sample out of 12-bit range'

    write_ppm(ppm, w, h, src)
    cjpeg_encode(ppm, jpg, quality, baseline)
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


def main_build():
    if not (os.path.exists(CJPEG) and os.path.exists(DJPEG)):
        print('!! 缺 IJG 12-bit 裁判：%s / %s 不存在' % (CJPEG, DJPEG))
        print('   构建：cmake -S <libjpeg-turbo-src> -B <build> -DWITH_12BIT=1 ...')
        return 1
    total = 0
    for name, w, h, fn in PATTERNS:
        n, dev, sz = build_one(name, w, h, fn)
        total += 1
        print('%-12s %2dx%-2d  %4dB  %d samples  IJG 解回 vs 原图 max|d|=%d'
              % (name + '.jpg', w, h, sz, n, dev))
    print('\n共 %d 张，金标 %d 份（.ref = djpeg 裸 u16 小端平面）' % (total, total))
    return 0


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'build'
    sys.exit(main_build() if cmd == 'build' else 1)