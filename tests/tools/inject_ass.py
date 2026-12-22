#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ================================================================
# @title: Matroska 门禁反向注入
# @layer: tests/tools
# @category: tool
# @description: 对 `tests/cases/ass.bs`（299 格）做反向注入：每条只破坏 `mkv.bs` 的
#   一处语义，红集必须**恰好等于**登记集（族外新红算失败）。
#   规矩与 inject_av_sync.py / inject_apng.py 同一套：`old` 必须恰好命中一次；
#   `expect == []` 是声明式缺口（注入必须全绿并如实记名，不假装承重）；
#   `--probe` 只量不作结论。
#   每条注入都配「为什么这一格承重」的一句话：红的必须正是它声称钉住的那件事。
# @usage: python3 tests/tools/inject_ass.py --probe
# @usage: python3 tests/tools/inject_ass.py
# @related: L4-domain/codec/video/ass.bs, tests/cases/ass.bs
# ================================================================
import atexit
import os
import signal
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'L4-domain/codec/video/ass.bs')
BASE = os.path.join(ROOT, 'tests/data/ass_inject_base.bs')
GATE = os.path.join(ROOT, 'tests/cases/ass.bs')

INJECTIONS = [
    # ① 厘秒不乘到 µs：时刻整体短 10 倍。真夹具与内联档的时间判线全红。
    ('time_cs_scale',
     "    return ((h * 3600 as I64 + m * 60 as I64 + s) * 100 as I64 + cs) * 10000 as I64",
     "    return ((h * 3600 as I64 + m * 60 as I64 + s) * 100 as I64 + cs) * 1000 as I64",
     ['real.e0', 'real.s1', 'real.e2', 'tag.s', 'tag.e', 'order.s', 'order.e', 'def.s',
      'enc.rt.bad', 'enc.round.s', 'enc.round.e']),

    # ② 覆盖块不剥：标签留在文本里 ⇒ 长度与内容都变。
    ('clean_keeps_tags',
     "        when c == 123:",
     "        when c == 999:",
     ['tag.len', 'tag.txt', 'rej.draw', 'rej.brace']),

    # ③ 画图模式的守卫失效 ⇒ 矢量命令被当成文本收下（本该明拒）。
    ('drawing_guard_off',
     "                        when has == 1 && pv > 0:\n                            return ASS_E",
     "                        when has == 1 && pv > 1000000:\n                            return ASS_E",
     ['rej.draw']),

    # ④ Format 行不跳前缀：字段下标整体错一位，换序那份当场解不出。
    ('format_prefix_kept',
     "        let rc: I32 = ass_field(data, pos + off, len - off, idx, false, offc)",
     "        let rc: I32 = ass_field(data, pos, len, idx, false, offc)",
     ['order.ptr', 'order.s', 'order.e', 'order.t']),

    # ⑤ Text 字段按普通字段截断：文本里的逗号被当成分隔符。
    ('last_field_truncated',
     "                when last:\n                    ptr_write_i32(hub_ptr_add(out, 4), len - start)",
     "                when last:\n                    ptr_write_i32(hub_ptr_add(out, 4), i - start)",
     ['tag.txt1']),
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
