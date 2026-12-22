#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ================================================================
# @title: Matroska 门禁反向注入
# @layer: tests/tools
# @category: tool
# @description: 对 `tests/cases/mkv.bs`（299 格）做反向注入：每条只破坏 `mkv.bs` 的
#   一处语义，红集必须**恰好等于**登记集（族外新红算失败）。
#   规矩与 inject_av_sync.py / inject_apng.py 同一套：`old` 必须恰好命中一次；
#   `expect == []` 是声明式缺口（注入必须全绿并如实记名，不假装承重）；
#   `--probe` 只量不作结论。
#   每条注入都配「为什么这一格承重」的一句话：红的必须正是它声称钉住的那件事。
# @usage: python3 tests/tools/inject_mkv.py --probe
# @usage: python3 tests/tools/inject_mkv.py
# @related: L4-domain/codec/video/mkv.bs, tests/cases/mkv.bs
# ================================================================
import atexit
import os
import signal
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'L4-domain/codec/video/mkv.bs')
BASE = os.path.join(ROOT, 'tests/data/mkv_inject_base.bs')
GATE = os.path.join(ROOT, 'tests/cases/mkv.bs')

INJECTIONS = [
    # ① 帧间间隔取反 ⇒ 延时成负数 ⇒ 整份材料化在 finalize 明拒。
    #    红的只有每份视频夹具的 `.ptr` 一格：它是「解出来了」的唯一读数。
    ('delay_order_flipped',
     "            d = ptr_read_i64(hub_ptr_add(tsa, (i + 1) * 8)) - ptr_read_i64(hub_ptr_add(tsa, i * 8))",
     "            d = ptr_read_i64(hub_ptr_add(tsa, i * 8)) - ptr_read_i64(hub_ptr_add(tsa, (i + 1) * 8))",
     ['mkv.ptr', 'live.ptr', 'zlib.ptr', 'bz2.ptr', 'strip.ptr', 'laced.ptr', 'gray.ptr', 's24.ptr', 's32.ptr', 'f32.ptr',
      'mkv.rt.dec', 'gray.rt.dec', 's24.rt.dec', 'reg.dec', 'reg.enc.len', 'mkv.units']),

    # ② 末帧不用 DefaultDuration ⇒ 末帧延时落 0（ASAP）。
    #    红的是每份夹具的最后一格 `delay.2`（每份 3 帧，末帧下标 2）。
    ('last_frame_no_defdur',
     "        else:\n            d = defdur as I64",
     "        else:\n            d = 0 as I64",
     ['mkv.delay.2', 'live.delay.2', 'zlib.delay.2', 'bz2.delay.2', 'strip.delay.2', 'laced.delay.2',
      'gray.delay.2', 's24.delay.2', 's32.delay.2', 'f32.delay.2']),

    # ③ header stripping 的 ContentCompSettings 不拼回 ⇒ 被剥掉 SOI 的 JPEG 解不开。
    #    只有 strip 那份夹具红（其它夹具没有 strip 设置）。
    ('strip_prefix_dropped',
     "        when t.strip_len > 0:\n            hub_memcpy(out, hub_ptr_add(data, t.strip_off), t.strip_len as U64)",
     "        when t.strip_len > 1000000:\n            hub_memcpy(out, hub_ptr_add(data, t.strip_off), t.strip_len as U64)",
     ['strip.ptr', 'mkv.units']),

    # ④ 24-bit PCM 走 16-bit 的尺子 ⇒ 样本值差 256 倍。只有 s24 那份的音频比对红。
    ('pcm24_uses_d16',
     "                fv = hub_audio_d24(mkv_i24le(p))",
     "                fv = hub_audio_d16(mkv_i24le(p))",
     ['s24.audio.diff']),

    # ⑤ lacing 最后一格尺寸 +1 ⇒ 越出块尾 ⇒ laced 那份明拒（其它夹具没有 lacing）。
    ('lacing_last_size_over',
     "    ptr_write_i32(hub_ptr_add(sizes, (lc - 1) * 4), rest as I32)",
     "    ptr_write_i32(hub_ptr_add(sizes, (lc - 1) * 4), (rest + 1 as I64) as I32)",
     ['laced.ptr', 'mkv.units']),

    # ⑥ zlib 帧改用裸 deflate 解（不走 zlib 容器头尾校验）⇒ zlib 那份解出的不是原帧。
    #    这一条钉的是「压缩走的是 hub 压缩模块的 zlib 入口，不是裸 inflate」。
    ('zlib_as_raw_deflate',
     "            rc = hub_zlib_inflate(src, n, out, cap)",
     "            rc = hub_inflate(src, n, out, cap)",
     ['zlib.ptr', 'mkv.rt.dec2', 'gray.rt.dec2', 's24.rt.dec2', 'mkv.units']),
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
