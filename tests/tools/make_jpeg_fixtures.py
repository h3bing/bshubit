#!/usr/bin/env python3
# 生成 tests/data/jpeg/ 下的 JPEG 夹具（jpeg 门禁用）。
#
# 与 tiff 那张同一纪律：**每张正例都用 Pillow 解回断言后才入库**（我编的它认）。
#
# 放行档（decode 必须解出且像素落在容差内）：
#   rgb_444.jpg    16x12 RGB 基线 **4:4:4**（h=v=1，色度不降采样）
#   rgb_422.jpg    16x12 RGB 基线 **4:2:2**（h=2 v=1）
#   rgb_420.jpg    16x12 RGB 基线 **4:2:0**（h=2 v=2）
#   gray.jpg       16x12 灰度基线（1 分量，无色度）
#   prog.jpg       16x12 RGB **渐进**（SOF2，全套扫描脚本）
#   small.jpg      8x8 RGB 基线 4:4:4（最小尺寸）
#   cmyk_444.jpg   16x12 **4 分量 CMYK**（Adobe transform=0，四分量都 0x11）
#   cmyk_420.jpg   16x12 **4 分量 CMYK**（transform=0；Pillow 的 subsampling=2 实际是
#                  「分量 0（C）0x22、其余 0x11」）—— 这两张的金标是 Pillow 解回再
#                  `convert('RGB')`，不是 CMYK 裸字节（本仓对 4 分量输出 RGB）
#   （YCCK 的 `ycck_*.jpg` Pillow 造不出，另由 tests/tools/jpeg_write_ycck.py 生成）
# 拒档（decode 必须回空指针）：
#   rej_no_soi / rej_sof1 / rej_sof3 / rej_sof9 / rej_sof13   —— 非 SOF0/SOF2 的 SOF
#   rej_comp5（5 分量）/ rej_hv3（采样因子 3）/ rej_qt4（量化表 ID 4）
#   rej_ht4（哈夫曼表 class 4）/ rej_trunc（数据截断）/ rej_no_eoi（缺 EOI）
#   rej_prog3（渐进里引用的 AC 表未定义）
#   ★2026-10-16（bug.md §214）：**CMYK 不再是拒档**（4 分量转放行），故 `rej_cmyk` 删除。
#
# **色度为什么是「按子采样块取常量」**（这一条不是省事，是判据设计）：
# 解码器的上采样是最近邻（x·h/hmax 整数除），libjpeg 默认是三角滤波（fancy）。
# 两者在**平坦色块**上逐字节相同，在有梯度的色块上最多差 ±16 —— 门禁若照抄
# Pillow 的输出，就得把这个 ±16 写进容差，那道判据就几乎不承重了。
# 把色度做成「每个 hs×vs 块内恒定」之后，两种上采样方式在数学上给同一个结果，
# 容差就只剩 IDCT 定点舍入那 ±1，门禁重新变紧。

def mk_acrun(w, h):
    """**让 AC 精化走多零 Run 分支**的图案：横竖条纹块，块内前导几格常非零。
    scan_prog_fixtures 实测这一档 run>0=11 / 校正位=2 / eobn=3 / 4 块 ——
    是当前唯一「BS 能解且 AC 精化真的走了多零 Run」的档（见 bug.md §136）。"""
    im = Image.new('RGB', (w, h))
    px = im.load()
    for y in range(h):
        for x in range(w):
            v = 255 if ((x % 8 < 4) != (y % 8 < 4)) else 20
            px[x, y] = (v, v, v)
    return im


def make_acrun():
    """产出 prog_acrun.jpg（放行档）并用 Pillow 解回 .ref 金标。"""
    im = mk_acrun(16, 12)
    p = os.path.join(D, 'prog_acrun.jpg')
    im.save(p, quality=75, subsampling='4:4:4', progressive=True)
    d = open(p, 'rb').read()
    # **金标由 Pillow 解回裸像素**再入库（与其它放行档同一契约）：
    # 门禁拿它比对 BS 的解码，而不是让门禁现调 Pillow。
    #
    # ★布局必须是**交错 RGB**（bug.md §206 修）：本函数原先按 `split()` 拆通道
    # 再**逐平面**写（先整张 R、再整张 G、再整张 B），而门禁的 `check_pixels`
    # 拿 `HubImage.pixels`（`HUB_IMG_FMT_RGB` = **交错**）逐字节比 ⇒ 两端布局不同。
    # **这道错一直没人看见，因为这张档从未进门禁** —— 而它恰恰是
    # 「AC 精化走多零 Run」那唯一一档（§136）。拿一个布局都不对的金标去判解码，
    # 判出来的 max|Δ| = 243 **全是通道错位**，与解码器无关（§203 同款：
    # **比较的两端必须先核对覆盖范围**）。`save_checked` 走 `back.tobytes()`，
    # 那才是交错；本函数当时是全仓唯一手写的一条路，也就只有它错。
    ref = os.path.join(D, 'prog_acrun.ref')
    back = Image.open(p)
    assert back.mode == 'RGB', back.mode
    with open(ref, 'wb') as f:
        f.write(back.tobytes())          # 交错，**不是** split() 之后逐平面
    print('prog_acrun.jpg', len(d), 'ref', os.path.getsize(ref))
    return p



# Y 仍然是满幅梯度（逼 IDCT 与 AC 解码），色度是块内常量（消掉上采样这一维）。
from PIL import Image
import io
import os

D = os.path.join(os.path.dirname(__file__), '..', 'data', 'jpeg')


def mk_flat_chroma(w, h, hs, vs):
    """YCbCr 里构造：Y 满幅梯度，Cb/Cr 在每个 hs×vs 子采样块内恒定。"""
    im = Image.new('YCbCr', (w, h))
    px = im.load()
    for y in range(h):
        for x in range(w):
            yy = (x * 16 + y * 20) & 255
            bx = (x // hs) * hs
            by = (y // vs) * vs
            cb = (bx * 3 + by * 5) & 255
            cr = (bx * 7 + by * 11) & 255
            px[x, y] = (yy, cb, cr)
    return im.convert('RGB')


def mk_gray(w, h):
    im = Image.new('L', (w, h))
    px = im.load()
    for y in range(h):
        for x in range(w):
            px[x, y] = (x * 16 + y * 20) & 255
    return im


def save_checked(name, im, **kw):
    """Pillow 写出 → Pillow 解回 → 断言模式与尺寸一致，并把解回像素存成金标。

    金标 `<name>.ref` 是**Pillow（libjpeg）解出来的原始像素**，门禁拿它当唯一
    参照。存成裸像素入库而不是让门禁现调 Pillow，是为了让 `tests/jpeg.out`
    在没有 Pillow 的机器上也能逐字节复现 —— 金标必须入库，不能由被验环境现算。
    """
    b = io.BytesIO()
    im.save(b, format='JPEG', **kw)
    data = b.getvalue()
    with open(os.path.join(D, name), 'wb') as f:
        f.write(data)
    back = Image.open(io.BytesIO(data))
    back.load()
    assert back.size == im.size, (name, back.size, im.size)
    assert back.mode == im.mode, (name, back.mode, im.mode)
    with open(os.path.join(D, name.replace('.jpg', '.ref')), 'wb') as f:
        f.write(back.tobytes())
    return data, back


def write(name, data):
    with open(os.path.join(D, name), 'wb') as f:
        f.write(data)


def mk_cmyk(w, h):
    """CMYK 测试图：四通道各一条不同斜率/截距的梯度（四条都上桌）。

    刻意让 C/M/Y/K 都随 x,y 变化 —— 4 分量的合成 `(255-C)*(255-K)/255` 里
    K 是**乘性**的，只有四通道都动才能把「K 漏掉 / 顺序写反」这类错逼出来。
    """
    im = Image.new('CMYK', (w, h))
    px = im.load()
    for y in range(h):
        for x in range(w):
            px[x, y] = ((x * 9 + y * 5) & 255, (x * 5 + y * 11) & 255,
                        (x * 13 + y * 3) & 255, (x * 3 + y * 7) & 255)
    return im


def save_checked_cmyk(name, im, **kw):
    """CMYK（Adobe transform=0）片：Pillow 写出 → Pillow 解回（CMYK）→
    **convert('RGB')** 存金标。

    本仓解码器对 4 分量**输出 RGB**（见 `jpeg.bs` 的 nf==4 分支），所以金标取
    `convert('RGB')` 的裸交错字节，而不是 CMYK 裸字节 —— 两端必须同布局（§203）。
    """
    b = io.BytesIO()
    im.save(b, format='JPEG', **kw)
    data = b.getvalue()
    write(name, data)
    back = Image.open(io.BytesIO(data))
    back.load()
    assert back.mode == 'CMYK', (name, back.mode)
    assert back.size == im.size, (name, back.size, im.size)
    with open(os.path.join(D, name.replace('.jpg', '.ref')), 'wb') as f:
        f.write(back.convert('RGB').tobytes())
    return data, back


def find(d, marker):
    return d.find(bytes([0xFF, marker]))


def main():
    os.makedirs(D, exist_ok=True)
    w, h = 16, 12

    # ---- 放行档 ----
    d1, _ = save_checked('rgb_444.jpg', mk_flat_chroma(w, h, 1, 1),
                         quality=95, subsampling='4:4:4')
    d2, _ = save_checked('rgb_422.jpg', mk_flat_chroma(w, h, 2, 1),
                         quality=95, subsampling='4:2:2')
    d3, _ = save_checked('rgb_420.jpg', mk_flat_chroma(w, h, 2, 2),
                         quality=95, subsampling='4:2:0')
    d4, _ = save_checked('gray.jpg', mk_gray(w, h), quality=95)
    # 渐进档用 16×12（4 个 Y 块）。**32×32 这张做了又撤**：块数一多，
    # libjpeg 编出的扫描脚本里出现 EOBn 游程，本解码器的 AC 精化就会
    # 多消费位流、最终整份拒档（见 bug.md 的 JPEG 渐进条目）。把一张
    # 合法 JPEG 钉成「必须拒」比不收更糟 —— 那样门禁会把缺陷固化成规格。
    # 这一格按**未收**记账，不拿它当判据。
    d5, _ = save_checked('prog.jpg', mk_flat_chroma(w, h, 1, 1),
                         quality=95, subsampling='4:4:4', progressive=True)
    d6, _ = save_checked('small.jpg', mk_flat_chroma(8, 8, 1, 1),
                         quality=95, subsampling='4:4:4')

    # ---- 4 分量放行档（bug.md §214）：CMYK（Adobe transform=0）----
    #   cmyk_444：四分量都 0x11（不降采样）—— 只考 IDCT + 合成公式；
    #   cmyk_420：**分量 0（C）0x22、其余 0x11**（Pillow 对 CMYK 的 subsampling=2
    #     实际是「降 C、不降 M/Y/K」）—— 把 4 分量下的**上采样**这一维也考进来。
    #   YCCK（transform=2）Pillow 造不出，另由 tests/tools/jpeg_write_ycck.py 生成。
    save_checked_cmyk('cmyk_444.jpg', mk_cmyk(w, h), quality=95, subsampling=0)
    save_checked_cmyk('cmyk_420.jpg', mk_cmyk(w, h), quality=95, subsampling=2)

    # ---- 拒档（手拼，改一个字节就坏在**要说清楚的那一格**上）----
    def sof0_index(d):
        i = find(d, 0xC0)
        if i < 0:
            i = find(d, 0xC2)
        assert i >= 0
        return i

    # 非 SOF 开头
    write('rej_no_soi.jpg', b'\x00\x01\x02\x03' + d1[4:])

    # SOF1 扩展 DCT / SOF3 无损 / SOF9 / SOF13 算术
    for name, mk in (('rej_sof1.jpg', 0xC1), ('rej_sof3.jpg', 0xC3),
                     ('rej_sof9.jpg', 0xC9), ('rej_sof13.jpg', 0xCD)):
        b = bytearray(d1)
        i = sof0_index(b)
        b[i + 1] = mk
        write(name, bytes(b))

    # ★偏移口径（2026-10-16 修，bug.md §213）：`sof0_index` 返回 **0xFF 的下标**，
    #   于是 SOF 段里各字段的下标是 i+4 precision / i+5..6 高 / i+7..8 宽 /
    #   i+9 **Nf** / 之后每分量 i+10+3c id、i+11+3c **采样**、i+12+3c **Tq**。
    #   原先这三张写的是 i+7 / i+9 / i+10 —— **整体少 2**，即改的全是别的字段：
    #   所谓「5 分量」改的是**宽**、「采样因子 3」改的是 **Nf**、「量化表 ID 4」
    #   改的是**分量 id**。三张仍会拒（改坏的字段恰好也让别的判据先红），
    #   于是**没有任何一条门禁在测「采样因子越界」这一格**。这里逐张改到真字段上。

    # 5 分量：Nf = 5（本解码器只收 1 / 3 / 4）
    b = bytearray(d1)
    i = sof0_index(b)
    b[i + 9] = 5
    write('rej_comp5.jpg', bytes(b))

    # 采样因子 3（h=v=3）：本解码器只收 h∈{1,2,4}×v∈{1,2}
    b = bytearray(d1)
    i = sof0_index(b)
    b[i + 11] = 0x33
    write('rej_hv3.jpg', bytes(b))

    # 量化表 ID 4：把 **分量 0 的 Tq** 改成 4（>3）
    b = bytearray(d1)
    i = sof0_index(b)
    b[i + 12] = 0x04
    write('rej_qt4.jpg', bytes(b))

    # 哈夫曼表 class 4：DHT 的 **Tc 字段**（TcTh 字节）高 4 位 ——
    #   下标是 FF C4 len len **TcTh** ⇒ i+4（原先写 i+2 改的是**段长**）。
    b = bytearray(d1)
    i = find(b, 0xC4)
    assert i >= 0
    b[i + 4] = 0x40
    write('rej_ht4.jpg', bytes(b))

    # 数据截断
    write('rej_trunc.jpg', d1[:len(d1) // 2])

    # 缺 EOI —— **不是把 EOI 截掉**，那会让「标记扫描跑到文件尾」先一步拒掉，
    # 于是「必须见到 EOI」那条判据在门禁上恒真（改坏也不红）。
    # 这里改成：摘掉 EOI，再补一段**合法的空 COM 段**，让标记扫描能正常走完，
    # 只有 EOI 判据能把这份档拒掉 —— 它才是这张夹具要证明的那一格。
    b = bytearray(d1)
    if bytes(b[-2:]) == b'\xff\xd9':
        b = b[:-2]
    b += b'\xff\xfe\x00\x02'
    write('rej_no_eoi.jpg', bytes(b))

    # CMYK（4 分量）—— **不再是拒档**（bug.md §214）：transform 0 现在**放行**，
    # 解出 RGB 与 Pillow `convert('RGB')` 比。正面档见下面的 cmyk_444 / cmyk_420。

    # 渐进：把某幅 AC 扫描的 Ta 改成一张**从未定义**的表
    b = bytearray(d5)
    i = find(b, 0xDA)
    assert i >= 0
    ns = b[i + 4]
    b[i + 6] = 0x33          # Td=3, Ta=3 —— 3 号 DC 表存在，3 号 AC 表不存在
    write('rej_prog_ac.jpg', bytes(b))

    # **多零 Run 分支的放行夹具**（bug.md §136）：scan_prog_fixtures 实测这是唯一
    # 「BS 能解且 AC 精化真的走多零 Run」的档 —— run>0=11 / 校正位=2 / eobn=3。
    # 少了它，改动 AC 精化循环没有任何判据能证明对错（prog.jpg 那张恰好同值）。
    make_acrun()

    print('jpeg fixtures written to', os.path.abspath(D))


if __name__ == '__main__':
    main()
