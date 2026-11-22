#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
§265/§271 反向注入：把 WAV 解码器的**一处**守卫撤掉，验证 `tests/cases/wav.bs`
那 199 条判线确实承重。

规矩与 inject_aiff.py 同一套：一条注入只破坏一处语义；`old` 必须**恰好一次**命中；
红集必须**恰好等于**登记集（族外新红算失败）；`expect == []` 是**声明式缺口** ——
注入必须不红，红了就要求复核（不为了让它承重去造一张恰好绕过另一条守卫的假夹具）。

两个源件：
  · `L4-domain/codec/audio/wav.bs` —— 本案的实现（边界、EXTENSIBLE、块走查、量化调用）；
  · `L4-domain/media/hub_audio.bs` —— 布局算术（popcount / layout_default）住在这里，
    打在它上面的注入会**同时**波及 aiff/audio 两案，本工具只跑 wav 一案，红集只看
    wav 的格子；跨案影响由收尾的全量 `run.sh` 负责。

★`!crash` 是本仓登记的**合法证据形式**：撤掉「游标为负」那道守卫后，门禁不是某个数
  读错，而是进程当场段错误（实测 exit 139 + core dumped，§265 在 aiff 侧的同族）。
  它在判线表上表现为「一格都没印出来」，记成「不承重」就说反了。

@usage: python3 tests/tools/inject_wav.py --probe     # 只量红集，不作结论
@usage: python3 tests/tools/inject_wav.py             # 出权威结论（bad/nomatch 必须为 0）
@related: tests/cases/wav.bs, L4-domain/codec/audio/wav.bs, L4-domain/media/hub_audio.bs
"""
import atexit
import os
import re
import signal
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'L4-domain/codec/audio/wav.bs')
BASE = os.path.join(ROOT, 'tests/data/wav_inject_base.bs')
SRC2 = os.path.join(ROOT, 'L4-domain/media/hub_audio.bs')
BASE2 = os.path.join(ROOT, 'tests/data/hub_audio_inject_base.bs')
GATE = os.path.join(ROOT, 'tests/cases/wav.bs')
GBASE = os.path.join(ROOT, 'tests/data/wav_gate_base.bs')

CRASH = '!crash'

INJECTIONS = [
    # ① `data` 自述长度不再对照缓冲尾：谎报的文件被安静地多读一截（§263 的原始缺陷）
    #    ★实测红两条：`wav.rej.liedata`（专门那张谎报长度的）与 `wav.rej.trunc`
    #      （那张**截断**的文件里 data 也自述得比缓冲区长 —— 同一道守卫的两个产地）。
    ('data_bounds_unchecked',
     "    when data_len < 0 || data_off + data_len > n:",
     "    when data_len < 0:",
     ['wav.rej.liedata', 'wav.rej.trunc'], None),

    # ② 块走查不判「游标为负」：一条大到把 I32 加绕的 csize 把 off 送出缓冲**之前**。
    #    ★实测**进程当场段错误**（exit 139），一条判线都没来得及印 ⇒ 登记 `!crash`。
    ('chunk_cursor_sign_unchecked',
     "        when off < 0 || off + 8 > n:",
     "        when off + 8 > n:",
     [CRASH], None),

    # ③ 块长度不再对照缓冲尾（只留「csize 为负」那半条）：撤掉后全绿 ⇒ 声明式缺口。
    #    机制与 §261 在 aiff 侧量出的那条**完全同型**：能走出缓冲的 csize 必然先把
    #    `off` 加成正的超大值，被下一轮的 `off + 8 > n` 接住 —— 这一条是**报错点更早**，
    #    不是「唯一防线」。照实记名，不为凑承重造夹具。
    ('chunk_size_unchecked',
     "        when csize < 0 || off + 8 + csize > n:",
     "        when csize < 0:",
     [], None),

    # ④ fmt 长度不再对照缓冲尾：撤掉 `20 + fmt_size > n` 后全绿 ⇒ 声明式缺口。
    #    实测红 0 的原因：谎大到越出缓冲的 fmt_size，随后必然撞上块走查的
    #    `off + 8 > n`（off = 20 + fmt_size 已经在缓冲之外）⇒ 两道守卫合一。
    #    ★要让它独立承重需要一张「fmt 自述很长、但后续字段区读来又自洽」的文件 ——
    #      那等于让**缓冲区之外**的字节恰好凑成合法 GUID，是运气不是判据（§271 记名）。
    ('fmt_bounds_unchecked',
     "    when fmt_size < 16 || 20 + fmt_size > n:",
     "    when fmt_size < 16:",
     [], None),

    # ⑤ 块对齐只做下界（谎报 blockalign 的文件照常解出列序错位的样本）
    ('blockalign_check_relaxed',
     "    when blockalign != frame_size:",
     "    when blockalign < frame_size:",
     ['wav.rej.blockalign'], None),

    # ⑥ 字节率同上
    ('byterate_check_relaxed',
     "    when byterate != sr * frame_size:",
     "    when byterate < sr * frame_size:",
     ['wav.rej.byterate'], None),

    # ⑦ SubFormat GUID 不比对（IEEE-float 的子格式会被当 PCM 交出全零音频）
    ('ext_guid_ignored',
     "            when ptr_read_u8(hub_ptr_add(data, 44 + g)) != (wav_subtype_pcm(g) as U8):",
     "            when ptr_read_u8(hub_ptr_add(data, 44 + g)) != ptr_read_u8(hub_ptr_add(data, 44 + g)):",
     ['wav.rej.extfloat'], None),

    # ⑧ cbSize 下限从 22 撤到 0：短 EXTENSIBLE 头读进下一个块。
    #    ★计划里预登记的是 expect `[]`（当时刻疑它被下游 GUID 校验兜住），实测**红**
    #      （`wav.rej.extcb`）⇒ 这一条自己就承重，按实测改登记。这就是「先量后写」的意义。
    ('ext_cbsize_min_relaxed',
     "        when wav_r16le(hub_ptr_add(data, 36)) < 22:",
     "        when wav_r16le(hub_ptr_add(data, 36)) < 0:",
     ['wav.rej.extcb'], None),

    # ⑨ EXTENSIBLE 的 fmt 长度下限从 40 撤到 18：掩码/GUID 的字节落在缓冲之外。
    #    实测红 0：撤掉后那张短 EXTENSIBLE 头仍被 GUID 逐字节比对挡下 ⇒ 两道守卫合一，
    #    这一条的独立价值是**不进缓冲区外读数**（越界读不可观测 ≠ 无害，照实记名）。
    ('ext_fmt_min_relaxed',
     "        when fmt_size < 40:",
     "        when fmt_size < 18:",
     [], None),

    # ⑩ 掩码位数与声道数不再相等校验（「自称 5.1 却给 8 列」的文件被接受）
    ('ext_mask_popcount_ignored',
     "        when hub_audio_layout_channels(mask) != ch:",
     "        when hub_audio_layout_channels(mask) == 0:",
     ['wav.rej.extmask'], None),

    # ⑪ 非 EXTENSIBLE 的 fmt 号被放行（`audio_fmt` 白名单塌成「除 2 以外全收」）。
    #    实测红 0：本机没有一张「经典头 + fmt∉{1,0xFFFE}」的夹具 —— 浮点那张走的是
    #    EXTENSIBLE 分支，仍被 GUID 逐字节比对挡下 ⇒ 记声明式缺口。
    #    ★缺口要收口得造 `r_fmt3.wav`（fmt=3 IEEE float、blockalign/byterate 全自洽），
    #      但那种文件**只有**靠这条守卫才拦得住，造它是这一条的活，不是这一条的果。
    ('ext_fmt_gate_widened',
     "        when audio_fmt != WAV_FMT_EXTENSIBLE:\n            return null",
     "        when audio_fmt == WAV_FMT_PCM + 1:\n            return null",
     [], None),

    # ⑫ 经典头替 3 声道以上的文件**猜**布局（今天必须留未声明 —— 文件没说的不许有产地）
    ('classic_ch6_fabricates_mask',
     "        when ch <= 2:\n            layout = hub_audio_layout_default(ch)",
     "        layout = hub_audio_layout_default(ch)",
     ['w16_ch6.mask'], None),

    # ⑬ 尾巴不是帧大小整数倍时**进位**而不是丢弃。实测红 `w_tail.fr`（4→5）与
    #     `w_tail.slen`（32→40）两条；`w_tail.bits` 量的是「一个样本的位深」，与帧数无关，
    #     撤掉取整方向它一格不动 ⇒ 从期望集里摘掉（挂着就是猜）。
    ('tail_rounded_up',
     "    let frames: I32 = data_len / frame_size",
     "    let frames: I32 = (data_len + frame_size - 1) / frame_size",
     ['w_tail.fr', 'w_tail.slen'], None),

    # ⑭ 声道上限撤掉（只留下限）：r_chmax 那张被静默接受
    ('channels_cap_absent',
     "    when sr <= 0 || ch < 1 || ch > HUB_AUDIO_MAX_CH:\n        return null",
     "    when sr <= 0 || ch < 1:\n        return null",
     ['wav.rej.chmax'], None),

    # ⑮ 位深白名单塌成「非负就收」：实测红 0 —— 12-bit 那张的 `blockalign` 是**真**的
    #    （6 字节 = 4ch×12bit÷8…按构造），而 `frame_size = ch * (12>>3)` 只有 ch 字节，
    #    两者不可能相等 ⇒ ⑤ 那道块对齐校验先把它挡了。§261 在 AIFF 侧「白名单缺失 ⇒
    #    静默交出全零音频」这条路径在 WAV 侧**不成立**（这里的 bps 分支是 `else` 落空，
    #    样本保持 calloc 的 0.0，但根本走不到那一步）。照实记声明式缺口。
    ('bps_whitelist_absent',
     "    when bps != 8 && bps != 16 && bps != 24 && bps != 32:\n        return null",
     "    when bps < 0:\n        return null",
     [], None),

    # ⑯ 量化口径退回 `×32767 + 向零截断`（T-AUD-Q1 的原始缺陷形状）。
    #     ★打在 SRC2（`hub_audio.bs` 的 `hub_audio_q16`）上：wav 与 aiff 现在**共用**这一处
    #       定义 ⇒ 一处改错，两支编码器的产物字节、解码读数、往返判线一起红。
    #       这正是「收成一处」想要的效果，也是本工具把它放进 wav 案的原因：
    #       wav 的 `enc.*.bytes` 那组格拿的是 python `wave` **亲手写的同参数文件**当尺，
    #       偏 1 就是逐字节不同 —— 这是全仓对量化口径**最锋利**的一把判据。
    #       实测红 4 条，全是 `enc.<夹具>.bytes`：单声道差 8 字节、立体声差 12、
    #       经典 6 声道差 24、EXTENSIBLE 差 24（样本数远不止这些，差的是**奇偶列**——
    #       向零截断对正负号两侧偏的方向不同，负样本少 1 而正样本也少 1，
    #       低字节改动只在上半区显形）。逐字节判据把「偏 1/32768」这种容差判据
    #       看不见的缺陷直接量成了非零计数（T-AUD-Q1 当初就是这么漏过去的）。
    #    ★2026-10-31：口径合并后 `hub_audio_q16` 只剩一行委托、公式搬进 `hub_audio_qscale`，
    #    且尺子已经参数化（`scale`）—— 单改一行再也复现不出「×32767 + 截断」这个合成形状，
    #    故改为一次替换一整块（尺子与取整方向），红集不变。
    ('quant_truncate_32767',
     "    let x: F64 = (fv as F64) * (scale as F64)\n"
     "    let sv: I64 = 0\n"
     "    when x >= 0.0:\n        sv = (x + 0.5) as I64\n    else:\n        sv = (x - 0.5) as I64",
     "    let x: F64 = (fv as F64) * ((scale - 1) as F64)\n"
     "    let sv: I64 = 0\n"
     "    when x >= 0.0:\n        sv = x as I64\n    else:\n        sv = x as I64",
     ['enc.'], SRC2),

    # ⑰ 布局算术：popcount 的游标一次移两位 ⇒ 「掩码里有几位」数成位长的一半。
    #     ★打在 SRC2（`hub_audio.bs`）上：位数校验住在那一层，wav 只是它的调用方。
    #     实测红 33 条：`w_ext6.*` 全组（解码在 `popcount != ch` 处明拒 ⇒ 指针空、
    #     后续读数全 -1）+ `enc.w_ext6.dec` + `wav.units`（判线数守门格）。
    ('popcount_shifts_two_bits',
     "        m = m >> 1\n    return n",
     "        m = m >> 2\n    return n",
     ['w_ext6.', 'wav.units'], SRC2),
]

PAIRS = [(SRC, BASE), (SRC2, BASE2)]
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
        # ★WSL→Windows 互操作：bin/bshost 是 PE,绝对 WSL 路径（/mnt/e/...）会被
        #   当成盘符根相对路径 ⇒ 读不到文件。配合 cwd=ROOT 传**仓库内相对路径**。
        r = subprocess.run(['./bin/bshost', os.path.relpath(GATE, ROOT), '--run'],
                           cwd=ROOT, capture_output=True, timeout=timeout)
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
