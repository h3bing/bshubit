#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
二维码出图的**外部裁判**（第二腿）：用 Pillow 读回 BS 自己写出的 PNG 与 PGM，
与「已经被 qrencode 的 PNG 逐模块认过的那份点阵」按渲染公式展开的平面逐字节对表。

链路（两段，缺一不可）：
  1. `bin/bshost tests/probe/qr_png_dump.bs --run` 把 BS 产出的字节落盘成
     tests/data/qr/rd_<fid>_<scale>_<quiet>.png / .pgm；
  2. 本工具把它们**交给 Pillow** 读回来比。
★为什么门禁不能替代这一条：`tests/cases/qr.bs` 的 `.png` 那一格比的是**容器说了什么**
  （签名、IHDR 的大端长度、宽高、位深 8、颜色类型 0），压缩字节与滤波字节是 BS 自己
  写的 zlib 直存 —— 那一段「BS 编 → BS 解」是自己看自己（§209/§232）。而 §232 数过
  这一族的形状：**只动元数据/容器、不动像素的缺陷，像素比对完全分不出**。
  所以「别人读得动」必须换一个读手，这里换的是 Pillow（本仓唯一在场的独立图像读手）。
★同样为什么 PGM 也要一条腿：PGM 不经过 zlib、不经过滤波，如果只有 PNG 绿而 PGM 红，
  问题就在压缩/容器；两个都红就在「模块 → 像素」那一步。两条腿把一次失败拆成两处。

三态输出（§77.2「测不出来不是 0」）：
  agree   与参考平面逐字节相同
  silent  Pillow 读出来的平面与参考不同  —— **这是缺陷**
  missing 判据缺席（没有 Pillow、没有落盘件）—— **必须点名，不许折算成 0 或跳过**

@usage: bin/bshost tests/probe/qr_png_dump.bs --run && python3 tests/tools/qr_png_ref.py
@related: tests/probe/qr_png_dump.bs, tests/tools/make_qr_fixtures.py, L4-domain/codec/barcode/qr_render.bs, tests/cases/qr.bs
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, "tests", "data", "qr")

sys.path.insert(0, os.path.join(ROOT, "tests", "tools"))
import make_qr_fixtures as MQ  # noqa: E402  ★参考平面与展开公式复用同一份代码

try:
    from PIL import Image
except Exception:
    Image = None

# 与 tests/probe/qr_png_dump.bs、tests/cases/qr.bs 的 rd_leg 一字相同的四组
TAGS = [("b_v01L", 4, 4), ("p_mask3", 1, 2), ("b_v07Q", 3, 0), ("b_v40H", 1, 4)]


def check_one(fid, scale, quiet, kind, stats):
    """kind 取 "png" 或 "pgm"；比的是 Pillow 读回来的**像素面**。"""
    side, mat = MQ.load_qrm_matrix(fid)
    ref, n = MQ.expand_gray(mat, side, scale, quiet)
    path = os.path.join(DATA, "rd_%s_%d_%d.%s" % (fid, scale, quiet, kind))
    if not os.path.exists(path):
        stats["missing"] += 1
        print("  missing %-34s 落盘件不在（先跑 tests/probe/qr_png_dump.bs）" % path)
        return
    try:
        im = Image.open(path)
        im.load()
    except Exception as e:
        stats["silent"] += 1
        print("  silent  %-24s Pillow 读不动：%s" % (os.path.basename(path), e))
        return
    got = im.tobytes()
    if im.mode != "L":
        stats["silent"] += 1
        print("  silent  %-24s Pillow 认成 mode=%s（应为 L：灰度 8-bit）"
              % (os.path.basename(path), im.mode))
        return
    if im.size != (n, n):
        stats["silent"] += 1
        print("  silent  %-24s 尺寸 %r 不是 %d×%d"
              % (os.path.basename(path), (im.size[0], im.size[1]), n, n))
        return
    if got != ref:
        nd = sum(1 for a, b in zip(got, ref) if a != b)
        stats["silent"] += 1
        print("  silent  %-24s 平面差 %d/%d 字节（第一个差在第 %d 字节）"
              % (os.path.basename(path), nd, len(ref),
                 next(i for i in range(len(ref)) if got[i] != ref[i])))
        return
    stats["agree"] += 1
    print("  agree   %-24s mode=L %dx%d，逐字节等于参考平面（%d 字节）"
          % (os.path.basename(path), n, n, len(ref)))


def main(argv):
    if not os.path.isdir(DATA):
        print("  missing %s 不在" % DATA)
        return 2
    if Image is None:
        # ★缺席要点名，不许悄悄 return 0（§77.2）
        print("missing：本机没有 Pillow（PIL），这一条腿**不在** —— "
              "「BS 写的 PNG 别人读得动」当下无独立裁判")
        print("agree=0 silent=0 missing=%d" % (2 * len(TAGS)))
        return 2
    stats = dict(agree=0, silent=0, missing=0)
    for fid, scale, quiet in TAGS:
        check_one(fid, scale, quiet, "png", stats)
        check_one(fid, scale, quiet, "pgm", stats)
    print("------------------------------")
    print("外部裁判（Pillow 读回）：agree=%d silent=%d missing=%d"
          % (stats["agree"], stats["silent"], stats["missing"]))
    if stats["silent"] or stats["missing"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
