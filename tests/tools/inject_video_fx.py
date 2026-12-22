#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ================================================================
# @title: Matroska 门禁反向注入
# @layer: tests/tools
# @category: tool
# @description: 对 `tests/cases/video_fx.bs`（299 格）做反向注入：每条只破坏 `mkv.bs` 的
#   一处语义，红集必须**恰好等于**登记集（族外新红算失败）。
#   规矩与 inject_av_sync.py / inject_apng.py 同一套：`old` 必须恰好命中一次；
#   `expect == []` 是声明式缺口（注入必须全绿并如实记名，不假装承重）；
#   `--probe` 只量不作结论。
#   每条注入都配「为什么这一格承重」的一句话：红的必须正是它声称钉住的那件事。
# @usage: python3 tests/tools/inject_video_fx.py --probe
# @usage: python3 tests/tools/inject_video_fx.py
# @related: L4-domain/media/hub_video_fx.bs, tests/cases/video_fx.bs
# ================================================================
import atexit
import os
import signal
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'L4-domain/media/hub_video_fx.bs')
BASE = os.path.join(ROOT, 'tests/data/video_fx_inject_base.bs')
GATE = os.path.join(ROOT, 'tests/cases/video_fx.bs')

INJECTIONS = [
    # ① 裁切按行拷贝时不加 y 偏移 ⇒ 取到的是画布顶端那几行。
    ('crop_row_ignores_y',
     "                       hub_ptr_add(sb, ((y as I32) + yy) * (v.row_stride as I32) + (x as I32) * bpp),",
     "                       hub_ptr_add(sb, yy * (v.row_stride as I32) + (x as I32) * bpp),",
     ['crop.px', 'crop.px2']),

    # ② 首帧不按交集截短 ⇒ 它的时长还是原始整帧。
    ('trim_first_no_clip',
     "            let a: I64 = fs\n            when start > a:\n                a = start",
     "            let a: I64 = fs",
     ['trim.d0']),

    # ③ 音轨切片永远从样本 0 拷 ⇒ 起点对了、内容错了。
    ('trim_audio_offset_ignored',
     "hub_memcpy(a.samples.data, hub_ptr_add(v.audio.data, (so as I32) * 4), ((cnt as I64) * ach * 4 as I64) as U64)",
     "hub_memcpy(a.samples.data, v.audio.data, ((cnt as I64) * ach * 4 as I64) as U64)",
     ['trim.aud.first']),

    # ④ 字幕不整体平移 ⇒ 起止还是原片时间轴。
    ('trim_sub_no_shift',
     "hub_subtitle_append(out, (a2 - start) as U64, (b2 - start) as U64, tb, tl)",
     "hub_subtitle_append(out, a2 as U64, b2 as U64, tb, tl)",
     ['trim3.s0', 'trim3.e0', 'trim3.s1', 'trim3.e1']),

    # ⑥ 缩放的行取样恒 0 ⇒ 纵向位置丢了。
    ('scale_row_zero',
     "            let sy: I32 = (((dy as I64) * (sh as I64)) / (dh as I64)) as I32",
     "            let sy: I32 = 0",
     ['scale.px75']),

    # ⑦ 缩放的列取样恒 0 ⇒ 横向位置丢了。
    ('scale_col_zero',
     "                let sx: I32 = (((dx as I64) * (sw as I64)) / (dw as I64)) as I32",
     "                let sx: I32 = 0",
     ['scale.px20', 'scale.px75', 'scale.down.px1']),

    # ⑧ 拼接时 b 的字幕不后移 ⇒ 两条时间轴重叠。
    ('concat_sub_no_shift',
     "hub_subtitle_append(out, hub_subtitle_cue_start(sb as Ptr, k) + atot, hub_subtitle_cue_end(sb as Ptr, k) + atot, tb2, tl2)",
     "hub_subtitle_append(out, hub_subtitle_cue_start(sb as Ptr, k), hub_subtitle_cue_end(sb as Ptr, k), tb2, tl2)",
     ['cat.subs.b0']),

    # ⑨ 音轨不连续性不判 ⇒ 中间有空档的拼接被当成功。
    ('concat_audio_no_contig',
     "                when b.audio_start_us != aend:",
     "                when b.audio_start_us > aend + 100000000 as U64:",
     ['cat.audio.mismatch']),

    # ⑩ 亮度式的绿系数错 ⇒ 灰度读数偏。
    ('luma_green_off',
     "    return (77 * r + 150 * g + 29 * b + 128) >> 8",
     "    return (77 * r + 100 * g + 29 * b + 128) >> 8",
     ['conv.r2g.v']),

    # ⑪ alpha 守卫不判 ⇒ 非不透明的 RGBA 被静默转成 RGB。
    ('alpha_not_checked',
     "            when wc != 4 && a != 255:",
     "            when wc != 4 && sc == 3 && a != 255:",
     ['conv.rej.alpha']),

    # ⑫ 灰度展开只写 R ⇒ 三通道不再同值。
    ('gray_replicate_broken',
     "                r = gy\n                g = gy\n                b = gy",
     "                r = gy\n                g = 0\n                b = gy",
     ['conv.g2r.g']),

    # ⑤ 裁切丢掉音轨 ⇒ 空间操作把时间轴上的东西弄没了。
    ('crop_drops_audio',
     "    when v.audio.len > 0 as U32:\n        let a: HubAudio = hub_video_audio(v)",
     "    when v.audio.len > 1000000 as U32:\n        let a: HubAudio = hub_video_audio(v)",
     ['crop.audio']),
]

BAKS = {}


def _restore():
    for path, data in BAKS.items():
        with open(path, 'wb') as f:
            f.write(data)
    BAKS.clear()


def _on_signal(signum, frame):
    _restore()
    sys.exit(130)


def run_gate(timeout=600):
    try:
        r = subprocess.run(['./bin/bshost', GATE, '--run'], cwd=ROOT,
                           capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 'crash', []
    out = (r.stdout + r.stderr).decode('utf-8', 'replace')
    if '编译错误' in out or '错误 (' in out:
        return 'compile', []
    red = [l.strip() for l in out.splitlines() if ' ok=0' in l]
    if r.returncode != 0 and not red:
        return 'crash', []
    return ('red', red) if red else ('ok', red)


def name_of(line):
    return line.split(' ')[0]


def main():
    probe = '--probe' in sys.argv
    atexit.register(_restore)
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        try:
            signal.signal(sig, _on_signal)
        except (ValueError, OSError):
            pass
    if not os.path.exists(BASE):
        print('!! 缺基线件 %s' % BASE)
        return 2
    src = open(SRC, encoding='utf-8').read()
    if src != open(BASE, encoding='utf-8').read():
        print('!! 基线不一致（mkv.bs 被改过而基件未同步）')
        return 2
    st, red = run_gate()
    print('基线自检：状态=%s 红=%d' % (st, len(red)))
    if st != 'ok':
        print('!! 基线不绿：%s' % red[:3])
        return 2
    ok = bad = nomatch = 0
    BAKS[SRC] = src.encode('utf-8')
    try:
        for name, old, new, expect in INJECTIONS:
            if src.count(old) != 1:
                nomatch += 1
                print('  [模式未命中] %-28s 出现 %d 次' % (name, src.count(old)))
                continue
            open(SRC, 'w', encoding='utf-8', newline='').write(src.replace(old, new, 1))
            st, red = run_gate()
            open(SRC, 'w', encoding='utf-8', newline='').write(src)
            if st == 'compile':
                nomatch += 1
                print('  [编译错误] %-28s' % name)
                continue
            if st == 'crash':
                bad += 1
                print('  [崩溃未登记] %-26s' % name)
                continue
            got = [name_of(r) for r in red]
            if probe:
                print('  [探测] %-30s 总红 %d 条：%s' % (name, len(red), got[:12]))
                continue
            if expect == []:
                if red:
                    bad += 1
                    print('  [声明缺口被打破] %-18s 红=%d %s' % (name, len(red), got[:3]))
                else:
                    ok += 1
                    print('  [声明缺口] %-30s 全绿（照实记名）' % name)
                continue
            miss = [e for e in expect if e not in got]
            extra = [g for g in got if g not in expect]
            if not red:
                bad += 1
                print('  [未变红] %s  ★这一格不承重' % name)
            elif miss or extra:
                bad += 1
                print('  [红集不符] %-28s 缺=%s 多=%s' % (name, miss[:4], extra[:4]))
            else:
                ok += 1
                print('  [承重] %-32s 恰好 %d 格红' % (name, len(got)))
    finally:
        _restore()
    if probe:
        return 0
    print('\n注入 %d 条：承重 %d，不承重 %d，未命中 %d'
          % (len(INJECTIONS), ok, bad, nomatch))
    return 0 if bad == 0 and nomatch == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
