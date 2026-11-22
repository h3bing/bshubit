#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
§270/§271 反向注入：跨模块协同门禁 `tests/cases/av_sync.bs`（一帧画面 + 一条 5.1 音轨
+ 一条字幕轨挂在**同一颗** HubVideo 上，按播放时刻同时取样，最后把当时那条字幕烧进像素）。

这条门禁是本轮唯一一处「四个模块同时在场」的地方，所以它要回答的问题与单模块门禁不同：
**换掉任何一个模块的算术，协同读数必须红**。打在它上面的注入因此分四个源件：

  · `L4-domain/media/hub_video.bs` —— 挂载（样本/ cue 两块切片 + 率/声道/布局三格镜像）
    与时间轴算术（`hub_video_audio_frame_at` 全在 I64 里、`hub_video_subtitle_at` 把
    口径交给 `hub_subtitle_active_at` 唯一一处）；
  · `L4-domain/media/hub_audio.bs` —— 声道交错的步长（列序 = 掩码位号）；
  · `L4-domain/font/hub_font_draw.bs` —— 烧录的**字幕带裁剪**（行/列两道守卫）。
  · 门禁自己 `tests/cases/av_sync.bs`。

规矩与 inject_wav.py / inject_timed_text.py 同一套：一条注入只破坏一处语义；`old` 必须
**恰好一次**命中；红集必须**恰好等于**登记集（族外新红算失败）；`expect == []` 是声明式
缺口，注入必须不红。`--probe` 只量不作结论。

@usage: python3 tests/tools/inject_av_sync.py --probe
@usage: python3 tests/tools/inject_av_sync.py
@related: L4-domain/media/hub_video.bs, L4-domain/font/hub_font_draw.bs, tests/cases/av_sync.bs
"""
import atexit
import os
import signal
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'L4-domain/media/hub_video.bs')
BASE = os.path.join(ROOT, 'tests/data/hub_video_inject_base.bs')
SRC2 = os.path.join(ROOT, 'L4-domain/font/hub_font_draw.bs')
BASE2 = os.path.join(ROOT, 'tests/data/hub_font_draw_inject_base.bs')
SRC3 = os.path.join(ROOT, 'L4-domain/media/hub_audio.bs')
BASE3 = os.path.join(ROOT, 'tests/data/hub_audio_inject_base.bs')
GATE = os.path.join(ROOT, 'tests/cases/av_sync.bs')
GBASE = os.path.join(ROOT, 'tests/data/av_sync_gate_base.bs')

CRASH = '!crash'

INJECTIONS = [
    # ============================================================
    # 一、挂载：交进来的那颗 HubAudio/HubSubtitle 的字段必须**逐格镜像**进视频
    # ============================================================
    # ① 布局不镜像（音轨带着 5.1 进来，视频这边却报「未声明」）
    ('attach_audio_drops_layout',
     "    (vp as HubVideo).audio_layout = a.layout",
     "    (vp as HubVideo).audio_layout = 0 as U32",
     ['av.big.audio', 'av.copy.layout', 'av.att51.layout', 'av.alias.layout'], SRC),

    # ② 采样率不镜像 ⇒ 时刻→帧号的算术从此没有分母
    ('attach_audio_drops_rate',
     "    (vp as HubVideo).audio_rate = a.sample_rate",
     "    (vp as HubVideo).audio_rate = 0 as U32",
     [
      'av.sf.edge',
      'av.sf.clamp',
      'av.sf.0',
      'av.sf.10',
      'av.sf.11',
      'av.sf.21',
      'av.sf.32',
      'av.sf.42',
      'av.sf.53',
      'av.j3.sfx',
      'av.sf.next',
      'av.big.sf0',
      'av.big.i64',
      'av.big.sf11',
      'av.att6.rate',
      'av.j1.sample',
      'av.j4.sample',
      'av.big.clamp',
      'av.att.pad.rate',
      'av.big.deep.sample'], SRC),

    # ③ 声道数不镜像 ⇒ 交错步长与「哪几列是谁」分头长
    ('attach_audio_drops_channels',
     "    (vp as HubVideo).audio_channels = a.channels",
     "    (vp as HubVideo).audio_channels = 2 as U8",
     [
      'av.s.f1',
      'av.s.f3',
      'av.sf.edge',
      'av.sf.clamp',
      'av.j3.lfe',
      'av.att6.ch',
      'av.sf.next',
      'av.s.f0.c2',
      'av.s.f0.c3',
      'av.s.f0.c4',
      'av.s.f0.c5',
      'av.copy.ch',
      'av.big.i64',
      'av.s.lfe.val',
      'av.j4.sample',
      'av.copy.s3c2',
      'av.big.clamp',
      'av.att.liar.ch',
      'av.back6.frames',
      'av.alias.frames',
      'av.att.pad.frames',
      'av.big.deep.sample',
      'av.j4.fr'], SRC),

    # ④ 拷贝长度改用**自述的** samples.len 而不是算出来的 need（§262 那族：
    #    「算出来的」与「自述的」两份真相，只有 need 是逐样本×声道×4 字节那一份）
    #    ★实测**全绿**，不是判据不承重，而是这条改动在 API 边界上**取不到可印的差**：
    #      仓库里每个 HubAudio 的 samples.len 都恰好等于 frames×ch×4（两支 codec、三个
    #      ctor、wrap/from_buffer 全部按 need 记账 —— `av.wr.len` 钉的就是这句话），
    #      而 `need > samples.len` 那一半早在上一道守卫就被拒掉 ⇒ 唯一够得着的差异方向是
    #      「len 比 need 长」= 往小缓冲区里**越界写**，本宿主不 trap，打不出格子。
    #      如实记为声明式缺口（判据欠的是「堆写坏」这类裁判，不是「再想一条注入」）。
    ('attach_audio_copy_uses_self_len',
     "    hub_video_copy_samples(sl, a.samples.data, need)",
     "    hub_video_copy_samples(sl, a.samples.data, (a.samples.len as I64))",
     [], SRC),

    # ④' 反方向那道守卫（自述帧数多到样本区装不下）撤成「只判 need 为负」：
    #     `av.att.liar` 从此挂得进，且已有音轨被换掉 ⇒ `av.att.liar.*` 三格一起红
    ('attach_audio_len_guard_dropped',
     "    when need > (a.samples.len as I64):\n        return -3",
     "    when need < (0 as I64):\n        return -3",
     ['av.att.liar.start', 'av.att.liar.survive', 'av.att.liar'], SRC),

    # ⑤ 挂载时刻丢掉（永远当 0 起）⇒ 轨在片中的偏移从此不存在
    ('attach_audio_drops_start',
     "    (vp as HubVideo).audio_start_us = start_us",
     "    (vp as HubVideo).audio_start_us = 0 as U64",
     [
      'av.sf.0',
      'av.sf.10',
      'av.sf.11',
      'av.sf.21',
      'av.sf.32',
      'av.sf.42',
      'av.j3.sfx',
      'av.big.sf0',
      'av.big.sf11',
      'av.sf.before',
      'av.j1.sample',
      'av.j2.sample',
      'av.big.start',
      'av.big.before',
      'av.att51.start',
      'av.att.liar.start'], SRC),

    # ⑥ cue 表字节数按**条数**算（步长 24 被当成 1）⇒ 只拷进第一条
    ('attach_sub_stride_is_cells',
     "    let cneed: I64 = (cues as I64) * (HUB_SUB_CUE_SIZE as I64)",
     "    let cneed: I64 = cues as I64",
     [
      'av.burn.two',
      'av.big.cue.at',
      'av.j2.cue',
      'av.j4.cue',
      'av.j5.cue',
      'av.sub.cue2',
      'av.j5.lines',
      'av.copy.cue1',
      'av.burn.diff',
      'av.delegate.2',
      'av.delegate.3',
      'av.burn.lines',
      'av.sub.cue0.end',
      'av.big.deep.cue',
      'av.burn.one.diff',
      'av.burn.narrow.less',
      'av.big.cue.end'], SRC),

    # ⑦ 字幕格式不镜像 ⇒ 视频这边永远报「未声明」
    ('attach_sub_drops_format',
     "    (vp as HubVideo).sub_format = sub.format",
     "    (vp as HubVideo).sub_format = 0 as U8",
     ['av.sub.fmt'], SRC),

    # ============================================================
    # 二、时间轴算术（I64 承重面）
    # ============================================================
    # ⑧ 折成 I32 里算：48 秒就绕回（本轮立这一句的全部理由）
    ('audio_frame_arith_in_i32',
     "    let f: I64 = (((rel as I64) * (v.audio_rate as I64)) + 500000 as I64) / 1000000 as I64",
     "    let f: I64 = (((rel as I32) * (v.audio_rate as I32)) + 500000) / 1000000 as I64",
     ['av.big.i64', 'av.j4.sample', 'av.sf.clamp.big'], SRC),

    # ⑨ 就近取整的 +0.5 腿丢掉 ⇒ 每个时刻都往回偏一帧
    ('audio_frame_nearest_dropped',
     "    let f: I64 = (((rel as I64) * (v.audio_rate as I64)) + 500000 as I64) / 1000000 as I64",
     "    let f: I64 = ((rel as I64) * (v.audio_rate as I64)) / 1000000 as I64",
     ['av.sf.11', 'av.sf.32', 'av.sf.53', 'av.big.sf11'], SRC),

    # ⑩ 步长少乘字节宽（16/32-bit 都拿声道数当步长）⇒ 末帧数算多，钳位失效
    #     ★锚点必须带上后面那两行：`hub_video_audio(v)` 回放那颗 HubAudio 时
    #       有**同一行**步长算式（那里紧接的是 `when step <= 0 || v.audio.data == 0`），
    #       单写这一行会命中两次 —— 而「恰好一次」是本仓注入的立身规矩。
    ('audio_frame_step_is_channels',
     "    let step: I32 = (v.audio_channels as I32) * 4\n    when step <= 0:\n        return -1 as I64",
     "    let step: I32 = v.audio_channels as I32\n    when step <= 0:\n        return -1 as I64",
     [
      'av.sf.edge',
      'av.sf.clamp',
      'av.sf.next',
      'av.big.i64',
      'av.j4.sample',
      'av.big.clamp',
      'av.big.deep.sample'], SRC),

    # ⑪ 末帧钳位差一格（`>=` 松成 `>`）⇒ 交回一个出轨尾的帧号
    ('audio_frame_clamp_off_by_one',
     "    when f >= last:\n        return (last - 1 as I64) as I64",
     "    when f > last:\n        return (last - 1 as I64) as I64",
     ['av.sf.edge'], SRC),

    # ⑫ 取样时刻整体偏一格 ⇒ 接缝那一瞬归错条（半开区间那条口径被挪走）
    ('subtitle_at_shifted',
     "    return hub_subtitle_active_at(s as Ptr, t_us)",
     "    return hub_subtitle_active_at(s as Ptr, t_us + 1)",
     ['av.j2.cue', 'av.delegate.2'], SRC),

    # ============================================================
    # 三、声道交错（`hub_audio.bs`：列序 = 掩码位号）
    # ============================================================
    # ⑬ 读数步长丢掉声道数那一乘（交错布局从此按帧序读）⇒ 5.1 的第 3 列读到别的列
    ('channel_at_stride_is_frames',
     "    return hub_ptr_read_f32(hub_ptr_add(a.samples.data, (frame * c + ch) * 4))",
     "    return hub_ptr_read_f32(hub_ptr_add(a.samples.data, (frame + ch) * 4))",
     ['av.s.f1', 'av.s.f3', 'av.j3.lfe', 'av.copy.s3c2', 'av.j4.fr'], SRC3),

    # ============================================================
    # 四、烧录的字幕带裁剪（`hub_font_draw.bs`）
    # ============================================================
    # ⑭ 行方向的裁剪判据只剩画布边界 ⇒ 墨越出字幕带（clip 这一条本轮的立身之本）
    ('draw_row_clip_dropped',
     "        when dy >= cy0 && dy < cy1 && dy >= 0 && dy < dh:",
     "        when dy >= 0 && dy < dh:",
     ['av.burn.hug.clip'], SRC2),

    # ⑮ 列方向同上
    ('draw_col_clip_dropped',
     "                when dx >= cx0 && dx < cx1 && dx >= 0 && dx < dw:",
     "                when dx >= 0 && dx < dw:",
     ['av.burn.narrow'], SRC2),

    # ⑯ 图集越界的那道守卫撤掉 ⇒ 记录与像素对不上时按越界地址去读
    #    ★实测**全绿**，理由是这条守卫在本案**没有产地**：draw 读的记录只来自自家 baker，
    #      而 baker 在登记之前就量过「这一张放不放得下」（放不下走 `hub_font_baker_bad` 计数，
    #      `font_bake` 那一案钉住），于是 `x0 + gw > aw` 恒假。要让它可判只能**手工伪造一条
    #      图集记录**（写进字体对象内部的表），那是伪造自家内部结构、不是伪造交件 ——
    #      这条守卫的正当定位是纵深防御，记名而不假装承重。
    ('draw_atlas_bounds_unchecked',
     "    when x0 + gw > aw || y0 + gh > ah:\n        return TEXT_ERR_ARG",
     "    when x0 + gw < 0 || y0 + gh < 0:\n        return TEXT_ERR_ARG",
     [], SRC2),
]

PAIRS = [(SRC, BASE), (SRC2, BASE2), (SRC3, BASE3), (GATE, GBASE)]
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


def run_gate(timeout=600):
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
                print('  [模式未命中] %-32s 出现 %d 次' % (name, cur[path].count(old)))
                continue
            open(path, 'w', encoding='utf-8', newline='').write(cur[path].replace(old, new, 1))
            st, red = run_gate()
            open(path, 'w', encoding='utf-8', newline='').write(cur[path])
            if open(path, 'rb').read() != cur[path].encode('utf-8'):
                print('!! 还原失败：%s 与运行前内存原件字节不一致，立刻停手' % path, flush=True)
                raise SystemExit(3)
            if st == 'compile':
                nomatch += 1
                print('  [%s] %-32s 红=%d' % (st, name, len(red)))
                continue
            if st == 'crash':
                if CRASH in expect:
                    ok += 1
                    print('  [承重·崩溃] %-30s 进程没活到打完判线' % name)
                elif probe:
                    print('  [探测·崩溃] %-30s 进程死掉（期望集请填 %r）' % (name, CRASH))
                else:
                    bad += 1
                    print('  [崩溃未登记] %-28s 期望集里没有 %r' % (name, CRASH))
                continue
            if probe:
                print('  [探测] %-32s 总红 %d 条' % (name, len(red)))
                for r in red[:170]:
                    print('        %s' % r)
                continue
            if expect == []:
                if red:
                    bad += 1
                    print('  [声明缺口被打破] %-20s 红=%d %s' % (name, len(red), red[:3]))
                else:
                    ok += 1
                    print('  [声明缺口] %-32s 全绿（照实记名，不假装承重）' % name)
                continue
            hit = [r for r in red if any(e in r for e in expect)]
            extra = [r for r in red if not any(e in r for e in expect)]
            if not red:
                bad += 1
                print('  [未变红] %s  ★这一格不承重' % name)
            elif not hit:
                bad += 1
                print('  [红了但非期望格] %-24s %s' % (name, red[:3]))
            elif extra:
                bad += 1
                print('  [族外新红] %-24s %s' % (name, extra[:3]))
            else:
                ok += 1
                print('  [承重] %-32s 期望格红 %d 条（总红 %d）' % (name, len(hit), len(red)))
    finally:
        _restore()
    if probe:
        return 0
    print('\n注入 %d 条：承重/缺口 %d，不承重 %d，未命中 %d'
          % (len(INJECTIONS), ok, bad, nomatch))
    return 0 if bad == 0 and nomatch == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
