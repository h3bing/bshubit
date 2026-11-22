#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

§267/§271 反向注入：字幕 IR（`L4-domain/media/hub_subtitle.bs`）的**三处单位混淆**与
**两处口径**是本案的全部风险面：

  · `cues` 切片的 `len`/`cap` 是**条数**，字节步长是 `HUB_SUB_CUE_SIZE=24`；
    `text` 切片的 `text_off`/`text_len` 是**字节**。两套单位一旦互相顶包，
    缺陷不会崩，只会「读到隔壁那条」—— §230/§261 同族。
  · 取样口径是半开区间 `[start, end)`，交叠取表序第一条命中；
  · 文本只收 UTF-8 良构（非良构明拒，否则 bless 出来的金标会撞 `utf8_out.sh`）。

★还有一条是**实测才找得到的**：`hub_subtitle_append` 末尾那两行 `(...).cues.len = ...`
必须写在 `p`（堆对象的指针）上。写成 `(p as HubSubtitle)` 的**局部视图副本**上，
改动就只落在栈影子里 —— 编译、运行、退出码全正常，只有条数永远是 0
（hub.md:103 那条 ABI 事实，本仓已为此设计过 `video.setshadow.*` 那种成对判据）。
`append_len_writes_shadow` 就是把这一笔照历史上的错法写一遍。

@usage: python3 tests/tools/inject_subtitle.py --probe
@usage: python3 tests/tools/inject_subtitle.py
@related: L4-domain/media/hub_subtitle.bs, tests/cases/subtitle.bs
"""
import atexit
import os
import re
import signal
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'L4-domain/media/hub_subtitle.bs')
BASE = os.path.join(ROOT, 'tests/data/subtitle_inject_base.bs')
GATE = os.path.join(ROOT, 'tests/cases/subtitle.bs')
GBASE = os.path.join(ROOT, 'tests/data/subtitle_gate_base.bs')

CRASH = '!crash'

INJECTIONS = [
    # ① 记录基址的步长把「条数」当「字节数」用（隔 1 字节读一条 ⇒ 整表错位）
    ('rec_stride_is_cellcount',
     "    return hub_ptr_add((*(p as *HubSubtitle)).cues.data, i * HUB_SUB_CUE_SIZE)",
     "    return hub_ptr_add((*(p as *HubSubtitle)).cues.data, i)",
     [
      'sub.u64.end',
      'sub.add2.off',
      'sub.ok3.tlen',
      'sub.ok4.tlen',
      'sub.u64.start',
      'sub.okall.off',
      'sub.okmix.tlen'], None),

    # ② 同一处步长混淆，落在**取样**那一条独立循环里（它不走 hub_sub_rec）
    ('active_stride_is_cellcount',
     "        let r: Ptr = hub_ptr_add(base, i * HUB_SUB_CUE_SIZE)",
     "        let r: Ptr = hub_ptr_add(base, i)",
     ['sub.at.end', 'sub.u64.hit', 'sub.ov.only2'], None),

    # ③ `text_off` 是字节偏移，却按「每条 4 字节」换算（取文全从错位置抄）
    ('text_off_scaled_by_cells',
     "    hub_memcpy(out, hub_ptr_add((*(p as *HubSubtitle)).text.data, off), n as U64)",
     "    hub_memcpy(out, hub_ptr_add((*(p as *HubSubtitle)).text.data, off * 4), n as U64)",
     ['sub.heap2.b0', 'sub.heap2.b1'], None),

    # ④ 起/止两格写反（`end > start` 的校验在入口，写完就没人再判 ⇒ 表里全是倒挂区间）
    ('start_end_swapped',
     "    ptr_write_u64(rec, start_us)\n    ptr_write_u64(hub_ptr_add(rec, HUB_SUB_CUE_END), end_us)",
     "    ptr_write_u64(rec, end_us)\n    ptr_write_u64(hub_ptr_add(rec, HUB_SUB_CUE_END), start_us)",
     [
      'sub.at.end',
      'sub.add.end',
      'sub.at.last',
      'sub.u64.end',
      'sub.u64.hit',
      'sub.at.start',
      'sub.ov.first',
      'sub.ov.only2',
      'sub.add.start',
      'sub.u64.start',
      'sub.atom.start'], None),

    # ⑤ 零长 cue（end == start）被放行 —— 它在半开区间下**永远取不到**，是纯噪声
    ('range_allows_equal',
     "    when end_us <= start_us:",
     "    when end_us < start_us:",
     ['sub.rej.range', 'sub.atom.tlen', 'sub.atom.count', 'sub.rej.cuefull2'], None),

    # ⑥ 取样口径从半开 `[start, end)` 改成闭区间 ⇒ 接缝那一瞬间同时命中两条
    ('active_at_closed_interval',
     "        when t_us >= ptr_read_u64(r) && t_us < ptr_read_u64(hub_ptr_add(r, HUB_SUB_CUE_END)):",
     "        when t_us >= ptr_read_u64(r) && t_us <= ptr_read_u64(hub_ptr_add(r, HUB_SUB_CUE_END)):",
     ['sub.at.end'], None),

    # ⑦ ★写进栈影子：条数与文本长度落在局部视图副本上，堆对象一格未动
    ('append_len_writes_shadow',
     "    (p as HubSubtitle).cues.len = (used + 1) as U32\n    (p as HubSubtitle).text.len = (tused + tlen) as U32",
     "    let sh: HubSubtitle = (p as HubSubtitle)\n    sh.cues.len = (used + 1) as U32\n    sh.text.len = (tused + tlen) as U32",
     [
      'sub.okall',
      'sub.line.1',
      'sub.heap.copy',
      'sub.line.0',
      'sub.heap2.line',
      'sub.at.end',
      'sub.add.end',
      'sub.add.off',
      'sub.add.len',
      'sub.at.last',
      'sub.u64.end',
      'sub.u64.hit',
      'sub.line.2b',
      'sub.heap2.n',
      'sub.add.tlen',
      'sub.add2.off',
      'sub.at.start',
      'sub.ov.first',
      'sub.ov.only2',
      'sub.ok2.tlen',
      'sub.ok3.tlen',
      'sub.ok4.tlen',
      'sub.heap2.b0',
      'sub.heap2.b1',
      'sub.add.count',
      'sub.add.start',
      'sub.add2.tlen',
      'sub.oob.count',
      'sub.u64.start',
      'sub.heap2.off',
      'sub.okmix.tlen',
      'sub.atom.start',
      'sub.heap.write',
      'sub.okmix.lines',
      'sub.rej.textfull2',
      'sub.heap.stalerestore',
      'sub.rej.cuefull',
      'sub.line.n',
      'sub.line.2'], None),

    # ⑧ UTF-8 良构校验形同虚设（`hub_sub_text_check` 算了但没人看结果）
    ('utf8_gate_absent',
     "    let bad: I32 = hub_sub_text_check(tp, tlen)\n    when bad < 0:\n        return bad",
     "    let bad: I32 = hub_sub_text_check(tp, tlen)\n    when bad == 2147483647:\n        return bad",
     [
      'sub.rej.cr',
      'sub.rej.f8',
      'sub.rej.surr',
      'sub.rej.trunc',
      'sub.atom.tlen',
      'sub.rej.toobig',
      'sub.atom.count',
      'sub.rej.overlong',
      'sub.rej.barecont',
      'sub.rej.cuefull1',
      'sub.rej.cuefull2',
      'sub.rej.nul'], None),

    # ⑨ 首行字节序列里「一个字节最多几位」写错（2 字节序列被当 3 字节解 ⇒ 后续码点错位）
    ('utf8_lead_len_short',
     "    when v < 224:\n        return 2",
     "    when v < 224:\n        return 1",
     [
      'sub.ok2',
      'sub.okall',
      'sub.ok3.tlen',
      'sub.ok4.tlen',
      'sub.okmix.tlen',
      'sub.okmix.lines'], None),

    # ⑩ cue 容量校验让出一格（写越界到隔壁，且不报 E_CUE_FULL）
    ('cue_cap_off_by_one',
     "    when used >= ((*(p as *HubSubtitle)).cues.cap as I32) || used >= HUB_SUB_MAX_CUES:",
     "    when used > ((*(p as *HubSubtitle)).cues.cap as I32) || used >= HUB_SUB_MAX_CUES:",
     ['sub.rej.cuefull'], None),

    # ⑪ 文本块容量校验把「已用」算了两遍（越界写进块尾之外）
    ('text_cap_ignores_used',
     "    when tlen > ((*(p as *HubSubtitle)).text.cap as I32) - tused:",
     "    when tlen > ((*(p as *HubSubtitle)).text.cap as I32):",
     ['sub.rej.textfull2'], None),

    # ⑫ 空间不够时**截断着写**（交出一份看着完整、其实少字节的文本当真值用）
    ('cue_text_truncates',
     "    when n > out_cap - 1:\n        return -1",
     "    when n > out_cap:\n        n = out_cap - 1",
     ['sub.heap.small'], None),

    # ⑬ 行数把「\n 的个数」当答案（忘记 1 起始）⇒ 单行 cue 报 0 行
    ('cue_lines_starts_zero',
     "    let lines: I32 = 1",
     "    let lines: I32 = 0",
     ['sub.line.2', 'sub.okmix.lines', 'sub.line.n', 'sub.heap2.line'], None),

    # ⑭ 记录头不是 HubSubtitle（类型自检塌掉）⇒ 随便一颗指针都被当字幕对象读数
    ('type_check_absent',
     "    when (*(p as *HubSubtitle)).header.type != HUB_SUBTITLE as U16:\n        return false",
     "    when (*(p as *HubSubtitle)).header.type != HUB_SUBTITLE as U16:\n        return true",
     ['sub.rej.type'], None),

    # ⑮ 越界下标的读数不回哨兵而回 0（`-1` 与「合法的 0 字节」撞车 —— 头注里那条
    #     「唯一的例外」正是靠这两个哨兵的分工才立得住）
    ('cue_text_len_oob_returns_zero',
     "    when r == null:\n        return -1\n    return ptr_read_u32(hub_ptr_add(r, HUB_SUB_CUE_TLEN)) as I32",
     "    when r == null:\n        return 0\n    return ptr_read_u32(hub_ptr_add(r, HUB_SUB_CUE_TLEN)) as I32",
     ['sub.oob.len', 'sub.line.single'], None),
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
