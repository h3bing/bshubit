#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ================================================================
# @title: AVI 门禁反向注入
# @layer: tests/tools
# @category: tool
# @description: 对 `tests/cases/avi.bs` 做反向注入：每条只破坏 `avi.bs` 的一处语义，
#   红集必须恰好等于登记集。规矩与 inject_mkv.py 同一套（`old` 恰好命中一次；
#   `--probe` 只量不作结论；跑完恢复源件）。
# @usage: python3 tests/tools/inject_avi.py --probe
# @usage: python3 tests/tools/inject_avi.py
# @related: L4-domain/codec/video/avi.bs, tests/cases/avi.bs
# ================================================================
import atexit
import os
import signal
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'L4-domain/codec/video/avi.bs')
BASE = os.path.join(ROOT, 'tests/data/avi_inject_base.bs')
GATE = os.path.join(ROOT, 'tests/cases/avi.bs')

INJECTIONS = [
    # ① 帧时长的分子少一个 0 ⇒ 每帧延时短 10 倍。三份夹具各三条延时判线。
    ('frame_us_scale',
     "    let us: I64 = ((1000000 as I64) * scale + rate / 2 as I64) / rate",
     "    let us: I64 = ((100000 as I64) * scale + rate / 2 as I64) / rate",
     ['avi.delay.0', 'avi.delay.1', 'avi.delay.2',
      's24.delay.0', 's24.delay.1', 's24.delay.2',
      'f32.delay.0', 'f32.delay.1', 'f32.delay.2', 'odml.delay.0', 'odml.delay.1', 'odml.delay.2',
      'avi.rt.delay', 's24.rt.delay', 'f32.rt.delay']),

    # ② 24-bit 样本走 16-bit 的尺子 ⇒ 只有 s24 那份音频比对红。
    ('pcm24_uses_d16',
     "                fv = hub_audio_d24(avi_i24le(p))",
     "                fv = hub_audio_d16(avi_i24le(p))",
     ['s24.audio.diff', 's24.rt.audbits']),

    # ③ 浮点样本写 0 ⇒ 只有 f32 那份音频比对红。
    ('float_audio_zero',
     "                fv = *(p as *F32)",
     "                fv = 0.0 as F32",
     ['f32.audio.diff']),

    # ④ RIFF 块不跳填充字节 ⇒ 奇数大小的视频块之后整条链错位，三份全解不出来。
    ('chunk_padding_dropped',
     "fn avi_next(body: I32, sz: I32) -> I32:\n    return body + sz + (sz & 1)",
     "fn avi_next(body: I32, sz: I32) -> I32:\n    return body + sz",
     ['avi.ptr', 's24.ptr', 'f32.ptr', 'odml.ptr', 'snd.ptr', 'snd.h264', 'snd.multi',
      'avi.rt.dec', 's24.rt.dec', 'f32.rt.dec', 'reg.dec', 'reg.enc.len', 'avi.units']),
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
        print('!! 基线不一致（avi.bs 被改过而基件未同步）')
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
            got = [r.split(' ')[0] for r in red]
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
