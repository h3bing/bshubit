#!/usr/bin/env python3
# ================================================================
# @title: 外部裁判 —— 用 Pillow 解回**本仓视频编码器**产出的动画 GIF / APNG
# @layer: tests/tools
# @category: tool
# @description: 编码侧的门禁判据此前全是「BS 解 → BS 编 → BS 再解 → 与第一份 IR 比」，
#   那是**自洽**，不是「别人能读」（bug.md §209 写死的纪律）。本工具把
#   `tests/probe/video_enc_dump.bs` 落盘的 `xg_*.gif` / `xp_*.png` 逐张交给
#   **Pillow** 解，并把解回的逐帧读数写成同目录的 `.ref` 金标（VREF 格式，
#   与 make_video_fixtures.py 的 write_ref 一字对应）；门禁 `tests/cases/video_enc.bs`
#   再拿 **BS 对同一份字节的解码结果**与这份金标逐格比 —— 裁判是 Pillow，不是我们自己。
#
#   两道判据分别钉不同的事（与 jpeg_enc_ref.py 同一分工）：
#     · **Pillow 能不能解开**（open + 逐帧 load 不抛）⇒ 钉**容器与位流合规**：
#       GIF 的调色板/LZW 位序、APNG 的 acTL/fcTL/fdAT 块序与序号、zlib 流本身
#       错了，这里当场炸，`.ref` 一个字节也不写。
#     · **Pillow 读出的逐帧像素 == BS 读出的逐帧像素**（门禁那一格）⇒ 钉**两侧语义一致**：
#       容器合法但含义读歪（通道数、透明那格、帧序、交织与非交织的对应）在这里显形。
#
#   ★**元数据两条腿，与夹具生成器同一口径**：延时与循环次数**不拿 Pillow 的读数当真值** ——
#     Pillow 只给毫秒（GIF 恰好整除，APNG 的 1/3 s 就被它截成 333），精确那条腿永远落在
#     「裸字段 + 规范公式」上：`gif_parse` 读厘秒 ×10000、`png_parse` 读 fcTL 的
#     num/den 走 us_round。Pillow 的毫秒读数只做**容差裁判**（±1ms）与「键在不在」的
#     三态对照。裸解析器来自 make_video_fixtures（逐 chunk 验 CRC、独立于 Pillow 也
#     独立于本仓解码器），**复用而不是重写**（§118：两处判同一件事迟早长得不一样）。
#
#   ★**金标入库**而不是门禁现调 Pillow：没有 Pillow 的机器也要能复现门禁。
#
#   ★★**改了编码器必须连着重跑**：`video_enc_dump.bs`（重落盘）→ 本工具（重出 `.ref`）
#     → `bash tests/run.sh video_enc`（红则重生成金标）。少一步要么假绿要么假红；
#     门禁每文件那一格 `.stale` 会先把「忘了重落盘」报成红。
#
# @related: tests/probe/video_enc_dump.bs, tests/cases/video_enc.bs,
#   tests/tools/make_video_fixtures.py, L4-domain/codec/video/anim_gif.bs, L4-domain/codec/video/apng.bs
# @ai_keywords: 视频, 编码器, 外部裁判, Pillow, GIF, APNG, 金标, VREF, fcTL, NETSCAPE
# @usage: timeout 300 bin/bshost tests/probe/video_enc_dump.bs --run --quiet
#         python3 tests/tools/video_enc_ref.py
# @complexity: medium
# ================================================================
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_video_fixtures import (D, LOOP_UNDECLARED, gif_parse, png_parse,   # noqa: E402
                                pil_read_bytes, us_round, write_ref)

# (金标名, 容器)。清单与 tests/probe/video_enc_dump.bs 一一对应；
# 少一个名字 ⇒ 那张文件的字节没人验过而门禁全绿，故下面有一格反向检查：
# 目录里出现的 xg_/xp_ 必须在这个名单里。
GIF_SET = ['xg_2f_4x3', 'xg_2f_4x2_trans', 'xg_3f_2x2_loop2', 'xg_2f_ilv_8x8',
           'xg_4f_64x64', 'xg_1f_2x2', 'xg_5f_1x1', 'xg_synth_opaque', 'xg_synth_dmax']
PNG_SET = ['xp_2f_4x3', 'xp_3f_2x2_plays2', 'xp_1f_2x2', 'xp_3f_8x8_rgba',
           'xp_2f_3x2_gray', 'xp_2f_2x2_denden0', 'xp_2f_5x4_pil',
           'xp_synth_graya', 'xp_synth_loop1', 'xp_synth_700s', 'xp_synth_opaque0']

CT_CH = {0: 1, 2: 3, 4: 2, 6: 4}        # IHDR 色型 → IR 通道数（0 灰 / 2 RGB / 4 灰+α / 6 RGBA）


def read(name, ext):
    with open(os.path.join(D, name + ext), 'rb') as fp:
        return fp.read()


def gif_exp(name):
    """GIF 字节 → (期望 exp, 对表行)。Pillow 给像素，裸解析给元数据。"""
    data = read(name, '.gif')
    cw, chh, loop_raw, pfr = gif_parse(data)
    res = pil_read_bytes(data, '.gif')                       # 解不开就在这里抛
    assert res['size'] == (cw, chh), (name, 'Pillow 画布', res['size'], (cw, chh))
    assert res['n'] == len(pfr) == len(res['frames']), (name, 'Pillow 帧数', res['n'], len(pfr))
    ch = 4 if any(f['gce'] and f['gce']['trans'] is not None for f in pfr) else 3
    # ↑ 通道数由**文件自己的声明**决定（有没有任何一帧打了透明标记），
    #   不是由「输入 IR 是不是 RGBA」决定 —— 后者是自家政策的读数，拿它当真值
    #   就等于让编码器自评。它与本仓解码器的判据（任一帧声明 ⇒ 整面 RGBA）同一条。
    frames = []
    for i, pf in enumerate(pfr):
        assert (pf['x'], pf['y'], pf['w'], pf['h']) == (0, 0, cw, chh), (name, i, '非全画幅', pf)
        assert pf['mcs'] >= 2, (name, i, 'mcs', pf['mcs'])
        us = pf['gce']['delay'] * 10000 if pf['gce'] else 0
        ms = res['frames'][i]['info'].get('duration')
        assert ms == us // 1000, (name, i, 'Pillow 延时 ms', ms, us)   # GIF 整除，不留容差
        frames.append({'delay_us': us, 'px': res['frames'][i]['px']})
    loop = LOOP_UNDECLARED if loop_raw is None else (0 if loop_raw == 0 else loop_raw + 1)
    exp = {'w': cw, 'h': chh, 'ch': ch, 'loop': loop, 'frames': frames}
    rows = [(name, 'loop', 'IR %d' % loop, '原值 %s' % loop_raw, 'N+1 换算'),
            (name, 'ch', ch, res['mode'], '透明声明→通道'),
            (name, 'n', len(frames), res['n'], 'eq')]
    return exp, rows


def png_exp(name):
    """APNG 字节 → (期望 exp, 对表行)。"""
    data = read(name, '.png')
    ihdr, actl, fctls, order = png_parse(data)              # 每个 chunk 的 CRC 都验
    assert ihdr['bitdepth'] == 8 and ihdr['interlace'] == 0, (name, 'IHDR', ihdr)
    assert ihdr['colortype'] in CT_CH, (name, '色型不在接受集', ihdr['colortype'])
    assert actl and actl['num_frames'] == len(fctls), (name, 'acTL/fcTL 数', actl, len(fctls))
    w, h = ihdr['w'], ihdr['h']
    res = pil_read_bytes(data, '.png')
    assert res['size'] == (w, h), (name, 'Pillow 画布', res['size'])
    assert res['n'] == len(fctls), (name, 'Pillow 帧数', res['n'], len(fctls))
    ch = CT_CH[ihdr['colortype']]
    frames = []
    for i, fc in enumerate(fctls):
        assert (fc['x'], fc['y'], fc['w'], fc['h']) == (0, 0, w, h), (name, i, '非全画幅', fc)
        assert fc['blend'] == 0 and fc['dispose'] in (0, 1), (name, i, '接受集外的档位', fc)
        us = us_round(fc['dn'], fc['dd'])
        ms = res['frames'][i]['info'].get('duration', res['frames'][i]['info'].get('delay'))
        assert ms is None or abs(ms * 1000 - us) <= 1000, (name, i, 'Pillow 延时 ms', ms, us)
        frames.append({'delay_us': us, 'px': res['frames'][i]['px']})
        # Pillow 只给毫秒，它这一腿是**容差**；精确那条在 us_round（裸字段 + 规范公式）
    exp = {'w': w, 'h': h, 'ch': ch, 'loop': actl['num_plays'], 'frames': frames}
    rows = [(name, 'loop', actl['num_plays'], res['info'].get('num_plays', res['info'].get('loop')), 'eq'),
            (name, 'ch', ch, res['mode'], '色型→通道'),
            (name, 'n', len(frames), res['n'], 'eq')]
    return exp, rows


def main():
    missing = []
    exts = ('.gif', '.png')
    # 只收「名字.单一扩展名」这种形状（`xg_1.gif` 进，`xg_1.ref` 与任何 `.ref` 套壳不进）：
    # 上一轮的金标若被当成名单外的新产出，本工具会自己判自己红。
    have = set(f[:-4] for f in os.listdir(D) if f.endswith(exts) and '.' not in f[:-4])
    for name in GIF_SET + PNG_SET:
        if name not in have:
            missing.append(name)
    assert not missing, '探针没落盘这几张：%s' % (missing,)
    stray = sorted((f for f in have if (f.startswith('xg_') or f.startswith('xp_'))
                    and f not in GIF_SET + PNG_SET), key=str)
    assert not stray, '目录里有名单外的编码器产出（名单忘了加 ⇒ 那张没人验）：%s' % (stray,)

    # 先全部对表，全过才写 —— 半套金标比没有金标更坏（门禁会吃新旧混着的一批）
    pend = []
    rows = []
    for name in GIF_SET:
        exp, r = gif_exp(name)
        pend.append((name, exp))
        rows += r
    for name in PNG_SET:
        exp, r = png_exp(name)
        pend.append((name, exp))
        rows += r
    for name, exp in pend:
        n = write_ref(name, exp)
        print('ref %-24s %dx%d n=%d ch=%d loop=%d 首帧延时 %d µs  VREF %d 字节'
              % (name, exp['w'], exp['h'], len(exp['frames']), exp['ch'], exp['loop'],
                 exp['frames'][0]['delay_us'], n))
    for r in rows:
        print('   对表 %-24s %-14s 裸解析=%s  Pillow=%s  判据=%s' % r)
    print('== video_enc_ref：%d 张全部被 Pillow 解开，金标已写入 ==' % len(pend))
    return 0


if __name__ == '__main__':
    sys.exit(main())
