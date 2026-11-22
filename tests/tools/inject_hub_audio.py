#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

§264/§271 反向注入：`L4-domain/media/hub_audio.bs` 这一层是**样本区与布局算术的唯一持有者**
（`hub_audio_layout_channels` / `hub_audio_relayout` / `hub_audio_downmix_stereo` /
`hub_audio_q16` / `hub_audio_d16` 全住在这里），所以打在它上面的每一处退化，两支 codec
（wav / aiff）、IR 构造函数、以及 `av_sync` 那条协同腿要**一起**红。

本工具跑的是 `tests/cases/audio.bs` 那 77 条判线 —— 这一层的缺陷在 codec 案里可能被
codec 自己的守卫挡住（§271 在 wav 侧量出四条「撤掉也不红」的守卫，全是这个形状），
只有拿**这一层自己的**门禁才量得准。

规矩与 inject_aiff.py / inject_wav.py 同一套：一条注入只破坏一处语义；`old` 必须**恰好
一次**命中；红集必须**恰好等于**登记集（族外新红算失败）；`expect == []` 是声明式缺口，
注入必须不红。`--probe` 只量不作结论。

@usage: python3 tests/tools/inject_hub_audio.py --probe
@usage: python3 tests/tools/inject_hub_audio.py
@related: L4-domain/media/hub_audio.bs, tests/cases/audio.bs, tests/tools/inject_wav.py
"""
import atexit
import os
import re
import signal
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'L4-domain/media/hub_audio.bs')
BASE = os.path.join(ROOT, 'tests/data/hub_audio_inject_base.bs')
GATE = os.path.join(ROOT, 'tests/cases/audio.bs')
GBASE = os.path.join(ROOT, 'tests/data/audio_gate_base.bs')

CRASH = '!crash'

INJECTIONS = [
    # ① 构造函数收下 layout 参数却不写进 IR ⇒ wrap/empty_layout 路径静默交回「未声明」
    #    ★2026-10-31：构造函数里 `a.layout = layout` 与 `let n = ...` 之间插进了
    #    `a.bits = HUB_AUDIO_BITS_UNDECLARED`，旧模式（直连到 `let n`）不再命中；
    #    这里改跟 `a.bits` 那一行（实测红 33 条，与 bug.md §271 记的 33 格一致）。
    ('empty_layout_ignores_param',
     "    a.layout = layout\n    a.bits = HUB_AUDIO_BITS_UNDECLARED",
     "    a.layout = HUB_AUDIO_LAYOUT_UNDECLARED\n    a.bits = HUB_AUDIO_BITS_UNDECLARED",
     [
      'rl.wide',
      'rl.drop',
      'dmx.flc',
      'dmx.mono',
      'dmx.path',
      'dmx.center',
      'rl.ch',
      'rl.bits',
      'rl.col0',
      'rl.col1',
      'rl.col2',
      'rl.ident',
      'dmx.over',
      'rl.frames',
      'dmx.s51.r',
      'dmx.s51.ch',
      'ctor.explicit',
      'dmx.s51.layout',
      'dmx.s51.l'], None),

    # ② 样本区只填 cap 不填 len（§261 那条原始缺陷的形状：slice_create 的 len 留 0，
    #    于是任何按 samples.len 取数的消费者读到 0）
    ('sample_len_never_written',
     "    let sl: HubSlice = slice_create(1 as U8, n)\n    sl.len = n as U32",
     "    let sl: HubSlice = slice_create(1 as U8, n)",
     ['wav.q', 'wav.dec', 'wav.enc', 'wav.x.wdec', 'wav.x.adec'], None),

    # ③ 字节数漏乘 4（f32 的「一个样本」被当成「一个字节」）
    ('byte_count_drops_f32_width',
     "    let n: I64 = (frames as I64) * (ch as I64) * 4",
     "    let n: I64 = (frames as I64) * (ch as I64)",
     [
      'wav.q',
      'wav.dec',
      'rl.wide.f2',
      'wav.enc',
      'wav.x.wdec',
      'wav.x.adec',
      'rl.wide.f1'], None),

    # ④ 取列的步长把「帧×声道」写成「帧+声道」—— 交错算术里最经典的一次混淆
    ('channel_at_stride_is_frames',
     "    return hub_ptr_read_f32(hub_ptr_add(a.samples.data, (frame * c + ch) * 4))",
     "    return hub_ptr_read_f32(hub_ptr_add(a.samples.data, (frame * f + ch) * 4))",
     ['rl.wide.f2', 'rl.wide.f1'], None),

    # ⑤ popcount 一次移两位 ⇒ 掩码位数数成位长的一半（wav 侧的量法见 inject_wav ⑰）
    ('popcount_shifts_two_bits',
     "        m = m >> 1\n    return n",
     "        m = m >> 2\n    return n",
     [
      'rl.wide',
      'rl.drop',
      'dmx.flc',
      'dmx.center',
      'rl.ch',
      'lay.51',
      'lay.71',
      'rl.bits',
      'rl.col2',
      'lay.hand',
      'rl.ident',
      'dmx.s51.r',
      'dmx.s51.ch',
      'lay.ok.match',
      'ctor.explicit',
      'dmx.s51.layout',
      'dmx.s51.l'], None),

    # ⑥ 缺省布局表兜不住的情形**编造**一个立体声（奇数声道本该如实回「未声明」）
    ('layout_default_fabricates_stereo',
     "    return HUB_AUDIO_LAYOUT_UNDECLARED\n\n# 布局名",
     "    return HUB_AUD_LAYOUT_STEREO\n\n# 布局名",
     ['lay.def.3'], None),

    # ⑦ 位号读数偏一格 ⇒「第 i 列是谁」整体错位（重排列序、下混增益口全跟着歪）
    ('layout_bit_off_by_one',
     "            when k == idx:\n                return b",
     "            when k == idx:\n                return b + 1",
     [
      'dmx.flc',
      'dmx.path',
      'dmx.lfe',
      'dmx.over',
      'dmx.s51.lr',
      'lay.bit.st0',
      'lay.bit.st1',
      'dmx.center.r',
      'lay.bit.51lfe',
      'dmx.s51.l'], None),

    # ⑧ 保留位（bit 16..31）不再拒 ⇒ 一个「自称合法」的掩码里藏着没有名字的声道
    ('layout_ok_accepts_reserved_bits',
     "    when (mask & HUB_AUD_CH_ALL) != mask:\n        return false\n    return hub_audio_layout_channels(mask) == ch",
     "    return hub_audio_layout_channels(mask) == ch",
     ['lay.ok.resv'], None),

    # ⑨ 重排的写侧步长用「源列数」而不是「目标列数」（列序对了、字节位置错）
    ('relayout_stride_is_cellcount',
     "                hub_ptr_write_f32(hub_ptr_add(out.samples.data, (k * wcc + j) * 4), hub_audio_channel_at(a, k, si))",
     "                hub_ptr_write_f32(hub_ptr_add(out.samples.data, (k * sc + j) * 4), hub_audio_channel_at(a, k, si))",
     ['rl.wide.f2', 'rl.wide.f1'], None),

    # ⑩ 重排时「源里没有的列」不填静音，而是照抄前一列（猜一份副本 = 凭空造声）
    ('relayout_missing_channel_duplicates',
     "        let si: I32 = -1",
     "        let si: I32 = 0",
     ['rl.col1'], None),

    # ⑪ −3 dB 系数写成 0 ⇒ 中置/环绕整族静音（BS.775 那几格读数直接归零）
    ('downmix_coeff_zeroed',
     "const HUB_DMX_MINUS3DB: F32 = 0.703125",
     "const HUB_DMX_MINUS3DB: F32 = 0.0",
     ['dmx.path', 'dmx.center', 'dmx.s51.r', 'dmx.flc.l', 'dmx.s51.l'], None),

    # ⑫ 系数写成 1.0（0 dB）—— 「几路相加」这件事还在，但增益口径换了
    ('downmix_coeff_is_unity',
     "const HUB_DMX_MINUS3DB: F32 = 0.703125",
     "const HUB_DMX_MINUS3DB: F32 = 1.0",
     ['dmx.path', 'dmx.center', 'dmx.s51.r', 'dmx.flc.l', 'dmx.s51.l'], None),

    # ⑬ ★把 LFE 折进左口 —— 这一条是**决策**不是事实，门禁专门有一格 `dmx.lfe.dropped`
    #     钉它（把 LFE 填成非零、看两口读数纹丝不动）；改这条决策要动的是那格判据，
    #     不是悄悄改系数
    ('downmix_lfe_into_left',
     "    when bit == 2 || bit == 4 || bit == 6 || bit == 8 || bit == 10 || bit == 11 || bit == 12 || bit == 13:\n        return HUB_DMX_MINUS3DB as F32",
     "    when bit == 2 || bit == 3 || bit == 4 || bit == 6 || bit == 8 || bit == 10 || bit == 11 || bit == 12 || bit == 13:\n        return HUB_DMX_MINUS3DB as F32",
     ['dmx.lfe', 'dmx.s51.lr', 'dmx.center.l', 'dmx.s51.l'], None),

    # ⑭ 单声道源「只进左耳」（丢掉两口同值的口径）
    ('downmix_mono_only_left',
     "            when sc == 1:\n                l = (l + s) as F32\n                r = (r + s) as F32",
     "            when sc == 1:\n                l = (l + s) as F32",
     ['dmx.mono.r'], None),

    # ⑮ 量化丢掉上钳位（满幅 1.0 越界成 32768，写进 int16 就是回绕成 -32768）
    #    ★2026-10-31：钳位搬进 `hub_audio_qscale` 后上界写成 `scale - 1`（四档共用），
    #    判据跟着换成 `sv > scale` ⇒ 满幅那一档晚一步钳、仍是 32768 回绕成 -32768。
    ('q16_clamp_upper_absent',
     "    when sv > scale - 1:\n        sv = scale - 1",
     "    when sv > scale:\n        sv = scale - 1",
     ['wav.q.full', 'wav.q.near'], None),

    # ⑯ 量化不退到最近（只舍不入）⇒ 每一个正样本少 1，`wav.q.half` 这类档当场红
    ('q16_rounding_dropped',
     "        sv = (x + 0.5) as I64",
     "        sv = x as I64",
     ['wav.q.pos1', 'wav.q.third'], None),

    # ⑰ 解码侧尺子换成（满幅-1）⇒ q16/d16 不再是互逆的一对
    #    ★2026-10-31：除法搬进 `hub_audio_dscale`（四档共用），故 `32768 → 32767`
    #    写成 `scale → scale - 1`；红集不变（`wav.rt` 前缀命中 `wav.rt.fixed`）。
    ('d16_scale_by_32767',
     "    return (((v as F64) / (scale as F64)) as F32) as F32",
     "    return (((v as F64) / ((scale - 1) as F64)) as F32) as F32",
     ['wav.rt', 'wav.q.full', 'wav.q.near', 'wav.q.nfull'], None),

    # ⑱ 撤掉「布局未声明 ⇒ 拒」这一腿 —— ★实测**全绿**，不是判据不承重，而是
    #   mask==UNDECLARED(0) 一定过不了下一条 `channels(mask)!=channels` 的 popcount 检查
    #   （上面已保证 sc>=1）。这是一条**冗余守卫**：语义等价，除了崩溃/红集都没有读数
    #   ⇒ 照实登记成 `[]`（声明式缺口），不假装修对了什么。（bug.md §271）
    ('downmix_accepts_undeclared',
     "    when mask == HUB_AUDIO_LAYOUT_UNDECLARED || (mask & HUB_AUD_CH_ALL) != mask:\n        return hub_audio_reject(sr)",
     "    when (mask & HUB_AUD_CH_ALL) != mask:\n        when mask != HUB_AUDIO_LAYOUT_UNDECLARED:\n            return hub_audio_reject(sr)",
     [], None),
]

PAIRS = [(SRC, BASE)]
BAKS = {}


def _restore():
    for path, data in BAKS.items():
        with open(path, 'wb') as f:
            f.write(data)
    _bad = [p for p, d in BAKS.items() if open(p, 'rb').read() != d]
    BAKS.clear()
    if _bad:
        print('!! 还原失败：%s 字节与备份不一致，立刻停手' % _bad, flush=True)
        os._exit(3)


def _on_signal(signum, frame):
    _restore()
    sys.exit(130)


def run_gate(timeout=300):
    try:
        r = subprocess.run(['./bin/bshost', os.path.relpath(GATE, ROOT), '--run'], cwd=ROOT,
                           capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 'crash', []
    out = (r.stdout + r.stderr).decode('utf-8', 'replace')
    if '编译错误' in out or '错误 (' in out:
        return 'compile', []
    red = [l.strip()[:90] for l in out.splitlines() if ' ok=0' in l]
    if r.returncode != 0 and not red:
        return 'crash', []
    return ('red', red) if red else ('ok', red)


def main():
    probe = '--probe' in sys.argv
    atexit.register(_restore)
    for sig in filter(None, (signal.SIGINT, signal.SIGTERM,
                             getattr(signal, 'SIGHUP', None))):
        try:
            signal.signal(sig, _on_signal)
        except (ValueError, OSError):
            pass
    for path, base in PAIRS:
        if not os.path.exists(base):
            print('!! 缺基线件 %s' % base)
            return 2
        if open(path, encoding='utf-8').read() != open(base, encoding='utf-8').read():
            print('!! 基线不一致（%s 被改过而基件未同步）' % os.path.basename(path))
            return 2
    if open(GATE, encoding='utf-8').read() != open(GBASE, encoding='utf-8').read():
        print('!! 门禁基件不一致')
        return 2
    st, red = run_gate()
    print('基线自检：状态=%s 红=%d' % (st, len(red)))
    if st != 'ok':
        print('!! 基线不绿：%s' % red[:3])
        return 2

    ok = bad = nomatch = 0
    cur = {}
    for path, _ in PAIRS:
        cur[path] = open(path, encoding='utf-8').read()
        BAKS[path] = cur[path].encode('utf-8')
    try:
        for name, old, new, expect, target in INJECTIONS:
            path = target or SRC
            if cur[path].count(old) != 1:
                nomatch += 1
                print('  [模式未命中] %-28s 出现 %d 次' % (name, cur[path].count(old)))
                continue
            open(path, 'w', encoding='utf-8', newline='').write(cur[path].replace(old, new, 1))
            st, red = run_gate()
            open(path, 'w', encoding='utf-8', newline='').write(cur[path])
            if open(path, 'rb').read() != cur[path].encode('utf-8'):
                print('!! 还原失败：%s 与运行前内存原件字节不一致，立刻停手' % path, flush=True)
                raise SystemExit(3)
            if st == 'compile':
                nomatch += 1
                print('  [%s] %-28s 红=%d' % (st, name, len(red)))
                continue
            if st == 'crash':
                if CRASH in expect:
                    ok += 1
                    print('  [承重·崩溃] %-26s 进程没活到打完判线' % name)
                elif probe:
                    print('  [探测·崩溃] %-26s 进程死掉（期望集请填 %r）' % (name, CRASH))
                else:
                    bad += 1
                    print('  [崩溃未登记] %-24s 期望集里没有 %r' % (name, CRASH))
                continue
            if probe:
                print('  [探测] %-28s 总红 %d 条' % (name, len(red)))
                for r in red[:80]:
                    print('        %s' % r)
                continue
            if expect == []:
                if red:
                    bad += 1
                    print('  [声明缺口被打破] %-14s 红=%d %s' % (name, len(red), red[:3]))
                else:
                    ok += 1
                    print('  [声明缺口] %-28s 全绿（照实记名，不假装承重）' % name)
                continue
            hit = [r for r in red if any(e in r for e in expect)]
            extra = [r for r in red if not any(e in r for e in expect)]
            if not red:
                bad += 1
                print('  [未变红] %s  ★这一格不承重' % name)
            elif not hit:
                bad += 1
                print('  [红了但非期望格] %-18s %s' % (name, red[:3]))
            elif extra:
                bad += 1
                print('  [族外新红] %-18s %s' % (name, extra[:3]))
            else:
                ok += 1
                print('  [承重] %-28s 期望格红 %d 条（总红 %d）' % (name, len(hit), len(red)))
    finally:
        _restore()
    if probe:
        return 0
    print('\n注入 %d 条：承重/缺口 %d，不承重 %d，未命中 %d'
          % (len(INJECTIONS), ok, bad, nomatch))
    return 0 if bad == 0 and nomatch == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
