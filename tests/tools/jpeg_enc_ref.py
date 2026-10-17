#!/usr/bin/env python3
# ================================================================
# @title: 外部裁判 —— 用 Pillow（libjpeg）解回**本仓编码器**产出的 JPEG
# @layer: tools
# @category: tool
# @description: 编码侧的判据此前全是「BS 编 → BS 解 → 对原图」，那是**自洽**，
#   不是「别人能读」（bug.md §209 写死的纪律：别把自洽当验收）。
#   本工具把 `tests/probe/jpeg_enc_dump.bs` 落盘的四十三条流逐个交给
#   **Pillow（libjpeg）** 解，解出的裸像素写成
#   （三套各十张 = 五种采样 × {基线,渐进}：`enc_*` 16×16 整块、`encv_*` 20×20 半块、
#   `encr_*` 同图**带重启**；`encg_*` 灰度 40×40 一对；
#   `encx_*` EXIF 方向 11 条 —— 方向八档 + 大端一张 + 渐进一张，另有无标签孪生）
#   `.ref` 金标入库；门禁 `tests/cases/jpeg.bs` 再拿 **BS 自己的解码结果**与
#   这份金标逐格比 —— 于是裁判是 libjpeg，不是我们自己。
#
#   两道判据分别钉不同的事：
#     · **Pillow 能不能解开**（`load()` 不抛）⇒ 钉**位流合规**：
#       扫描脚本、采样声明、熵编码布局错了，这里当场炸。
#     · **BS 解出来的像素对不对得上 libjpeg**（门禁里的 max|Δ|）⇒ 钉**两侧语义一致**：
#       位流合法但含义读歪（例如虚拟块、平面序）会在这里显形。
#
#   金标**入库**而不是门禁现调 Pillow：否则没有 Pillow 的机器复现不出来
#   （与 make_jpeg_fixtures.py 同一口径）。
#
#   ★★**改了编码器必须连着重跑**：`jpeg_enc_dump.bs`（重落盘）→ 本工具（重出 `.ref`）
#     → `bash tests/run.sh jpeg`（红则重生成金标）。门禁吃的是**入库字节**，
#     少一步就要么假绿（注入了缺陷却没重 dump）要么假红（恢复了编码器却没重 dump）——
#     bug.md §218 的「未收」里两个方向都有实测记录。
#
# @related: tests/probe/jpeg_enc_dump.bs, tests/cases/jpeg.bs, L4-domain/codec/image/jpeg.bs
# @ai_keywords: JPEG, 编码器, 外部裁判, libjpeg, Pillow, 金标, 渐进, 子采样
# @usage: timeout 300 bin/bshost tests/probe/jpeg_enc_dump.bs --run --quiet
#         python3 tests/tools/jpeg_enc_ref.py
# @complexity: low
# ================================================================
import os
import sys
from PIL import Image, ImageOps

D = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'jpeg')
MODES = ('420', '422', '440', '444', '411')
# 前缀 → 边长：enc_* 是「整图恰好铺满 MCU」的 16×16，
# encv_* 是**铺不满**的 20×20（右列/下行有虚拟块，末行/末列是半块），
# encr_* 与 encv_* **同图同尺寸**，唯一差别是 `j_enc_dri=2`（带重启，bug.md §221）。
SETS = (('enc_', 16), ('encv_', 20), ('encr_', 20))
# 灰度那一组单独列：`mode` 是 `L` 而不是 `RGB`，且只有 40×40 一张
# （40 不是 16 的倍数 ⇒ 它是**唯一**能看见「灰度渐进补全网格多发全零块」
#   那一格的尺寸，见 tests/probe/jpeg_enc_dump.bs 的④）。
GREY_SETS = (('encg_', 40),)


def nrst(d):
    """数流里的 RSTn（0xD0..0xD7）。熵码里的 0xFF 一律填成 FF00，故裸扫安全。"""
    return sum(1 for i in range(len(d) - 1)
               if d[i] == 0xFF and 0xD0 <= d[i + 1] <= 0xD7)


def main():
    bad = 0
    for prefix, side in SETS:
        for kind in ('b', 'p'):
            for m in MODES:
                name = '%s%s%s.jpg' % (prefix, kind, m)
                jpg = os.path.join(D, name)
                if not os.path.exists(jpg):
                    print('%-16s 缺文件 —— 先跑 tests/probe/jpeg_enc_dump.bs' % name)
                    bad += 1
                    continue
                try:
                    im = Image.open(jpg)
                    im.load()
                except Exception as e:
                    print('%-16s libjpeg **拒**：%s: %s' % (name, type(e).__name__, e))
                    bad += 1
                    continue
                assert im.mode == 'RGB' and im.size == (side, side), (im.mode, im.size)
                refp = os.path.join(D, name[:-4] + '.ref')
                with open(refp, 'wb') as f:
                    f.write(im.tobytes())
                line = '%-16s libjpeg 解回 %s %s -> .ref (%d bytes)' % (
                    name, im.size, im.mode, os.path.getsize(jpg))
                # ★带重启那一组（encr_*）再加两道**libjpeg 侧**的判据：
                #   ① 流里必须真有标记（nrst>0）—— 否则「加了 DRI」可以退化成
                #     一个标记都不发而全绿；
                #   ② 与**同一张图、同一尺寸、只是不带重启**的那条流（encv_*）
                #     解出的像素必须**逐字节相同**。重启只该改**编码**的分段方式，
                #     不该改任何一个系数 —— 这一条把「MCU 数错一格 / 预测器没复位 /
                #     末格该抑制没抑制」全部在**外部裁判**面前钉死（bug.md §221）。
                if prefix == 'encr_':
                    raw = open(jpg, 'rb').read()
                    n = nrst(raw)
                    twin = os.path.join(D, '%s%s%s.ref' % ('encv_', kind, m))
                    same = open(twin, 'rb').read() == im.tobytes() if os.path.exists(twin) else None
                    line += '  RSTn=%d 与 encv 同图像素 %s' % (
                        n, '一致' if same else ('缺孪生' if same is None else '**分叉**'))
                    if n <= 0 or same is not True:
                        bad += 1
                print(line)
    if bad:
        print('!! %d 条流 libjpeg 不认 / 缺文件 / 重启判据不过' % bad)
        return 1
    for prefix, side in GREY_SETS:
        for kind in ('b', 'p'):
            name = '%s%s.jpg' % (prefix, kind)
            jpg = os.path.join(D, name)
            if not os.path.exists(jpg):
                print('%-16s 缺文件 —— 先跑 tests/probe/jpeg_enc_dump.bs' % name)
                bad += 1
                continue
            try:
                im = Image.open(jpg)
                im.load()
            except Exception as e:
                print('%-16s libjpeg **拒**：%s: %s' % (name, type(e).__name__, e))
                bad += 1
                continue
            assert im.mode == 'L' and im.size == (side, side), (im.mode, im.size)
            with open(os.path.join(D, name[:-4] + '.ref'), 'wb') as f:
                f.write(im.tobytes())
            print('%-16s libjpeg 解回 %s %s -> .ref (%d bytes)' % (
                name, im.size, im.mode, os.path.getsize(jpg)))
    # ★EXIF 方向那一组（`encx_*`，bug.md §222）。两个裁判缺一不可：
    #   ① **Pillow 读不读得出档位**（`getexif()[274]`）⇒ 钉「别人能读懂本仓**写**的元数据」。
    #     落盘第一版就是在这里坏的：大端（MM）那支把 32 位的**字间序**写反了（偏移 8 →
    #     0x00080000），Pillow 读出 `None`；而「BS 编 → BS 解 → 对原图」**全绿** ——
    #     我们的读侧把坏偏移兜成「无 EXIF、不转」，于是自洽判据恰好把它抵消掉了。
    #   ② **带标签的流与无 EXIF 孪生（`encx_n.jpg`）的存储序像素逐字节相同**
    #     ⇒ 钉「写标签没动像素、也没挤掉别的段」；孪生自己还必须**一个 APP1 都没有**。
    #   金标 `.ref` = Pillow `ImageOps.exif_transpose` 的裸像素（5..8 档宽高互换）——
    #   那八种几何由 Pillow 自己实现，门禁再拿 BS 的解码结果与之逐格比。
    exif_names = [('encx_o%d.jpg' % o, o) for o in range(1, 9)]
    exif_names += [('encx_be6.jpg', 6), ('encx_p6.jpg', 6)]
    twin = None
    tp = os.path.join(D, 'encx_n.jpg')
    if not os.path.exists(tp):
        print('%-16s 缺文件 —— 先跑 tests/probe/jpeg_enc_dump.bs' % 'encx_n.jpg')
        bad += 1
    else:
        raw_t = open(tp, 'rb').read()
        tim = Image.open(tp)
        tim.load()
        twin = tim.tobytes()
        # `FF E1` 在熵码里不可能裸出现（真 0xFF 一律填成 FF00），故裸扫安全
        if b'\xff\xe1' in raw_t or tim.getexif().get(274) is not None:
            print('!! encx_n.jpg 带了 APP1 / Orientation —— `j_enc_orient=0` 必须**整段不写**')
            bad += 1
        else:
            with open(os.path.join(D, 'encx_n.ref'), 'wb') as f:
                f.write(twin)
            print('%-16s 无 APP1（孪生）libjpeg 解回 %s %s -> .ref' % ('encx_n.jpg', tim.size, tim.mode))
    for name, want_o in exif_names:
        jpg = os.path.join(D, name)
        if not os.path.exists(jpg):
            print('%-16s 缺文件 —— 先跑 tests/probe/jpeg_enc_dump.bs' % name)
            bad += 1
            continue
        try:
            im = Image.open(jpg)
            im.load()
        except Exception as e:
            print('%-16s libjpeg **拒**：%s: %s' % (name, type(e).__name__, e))
            bad += 1
            continue
        got = im.getexif().get(274)
        same = twin is not None and im.tobytes() == twin
        line = '%-16s Pillow 读 tag274=%s(期望 %d) 存储序与孪生 %s' % (
            name, got, want_o, '一致' if same else ('缺孪生' if twin is None else '**分叉**'))
        if got != want_o or not same:
            bad += 1
            line += '  <<不通过'
        rot = ImageOps.exif_transpose(im)
        with open(os.path.join(D, name[:-4] + '.ref'), 'wb') as f:
            f.write(rot.tobytes())
        print(line + '  转正 %s -> .ref (%d bytes)' % (rot.size, os.path.getsize(jpg)))
    if bad:
        print('!! %d 条流 libjpeg 不认 / 缺文件 / 重启判据不过 / EXIF 判据不过' % bad)
        return 1
    print('全部 43 条（30 条 = 基线/渐进 × {16x16 整块, 20x20 半块, 20x20 半块+重启} × 五种采样'
          '+ 灰度 40x40 两条 + EXIF 那 11 条〔方向八档 + 大端一张 + 渐进一张〕，外加孪生 encx_n）'
          'libjpeg 认，重启那 10 条与不带重启的孪生逐字节同像素，'
          '金标已写入', os.path.abspath(D))
    return 0


if __name__ == '__main__':
    sys.exit(main())
