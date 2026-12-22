#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ================================================================
# @title: MP4 门禁反向注入
# @layer: tests/tools
# @category: tool
# @description: 对 `tests/cases/mp4.bs` 做反向注入：每条只破坏 `mp4.bs` 的一处语义，
#   红集必须恰好等于登记集。规矩与 inject_mkv.py / inject_avi.py 同一套。
# @usage: python3 tests/tools/inject_mp4.py --probe
# @usage: python3 tests/tools/inject_mp4.py
# @related: L4-domain/codec/video/mp4.bs, tests/cases/mp4.bs
# ================================================================
import atexit
import os
import signal
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'L4-domain/codec/video/mp4.bs')
BASE = os.path.join(ROOT, 'tests/data/mp4_inject_base.bs')
GATE = os.path.join(ROOT, 'tests/cases/mp4.bs')

INJECTIONS = [
    # ① cmov 的 dcom 判据取反 ⇒ 压缩 moov 那一份被拒。
    ('cmov_algo_flipped',
     "    when mp4_u32(data, dcom) != MP4_E_ZLIB:",
     "    when mp4_u32(data, dcom) == MP4_E_ZLIB:",
     ['cmov.ptr', 'cmov.rt.dec', 'mp4.units']),

    # ② 样本大小表差 4 字节（读到 sample_count 当第一个样本大小）⇒ 三份全解不出来。
    ('stsz_table_off',
     "                ssz = (mp4_u32(meta, t.stsz + 12 + si * 4) as I64) & 4294967295 as I64",
     "                ssz = (mp4_u32(meta, t.stsz + 8 + si * 4) as I64) & 4294967295 as I64",
     ['mp4.ptr', 'fast.ptr', 'cmov.ptr', 's24.ptr', 'mp4.rt.dec', 'fast.rt.dec', 'cmov.rt.dec',
      's24.rt.dec', 'mov.ptr', 'be.ptr', 'frag.rt.dec2', 'msub.ptr', 'msub.n', 'msub.e0',
      'msub.h264.ptr', 'msub.h264.n', 'multi.sub', 'reg.dec', 'reg.enc.len', 'mp4.units']),

    # ③ 前导空编辑不累加 ⇒ 音轨起始时刻落 0（三份各一格）。
    ('elst_lead_dropped',
     "            lead = lead + us",
     "            lead = lead",
     ['mp4.audio.start', 'fast.audio.start', 'cmov.audio.start', 's24.audio.start', 'mov.audio.start', 'be.audio.start']),

    # ④ 16-bit PCM 的字节序判据取反 ⇒ 样本位型错（三份各一格）。
    ('pcm16_endian_flipped',
     "            when le == false:\n                raw = ((ptr_read_u8(p) as I32) << 8) | (ptr_read_u8(hub_ptr_add(p, 1)) as I32)",
     "            when le == true:\n                raw = ((ptr_read_u8(p) as I32) << 8) | (ptr_read_u8(hub_ptr_add(p, 1)) as I32)",
     ['mp4.audio.diff', 'fast.audio.diff', 'cmov.audio.diff', 'mp4.rt.audbits', 'fast.rt.audbits', 'cmov.rt.audbits', 's24.rt.audbits', 'mov.audio.diff', 'be.audio.diff', 'frag.audio.diff', 'frag.rt.audbits']),

    # ④之二 QuickTime 的 `jpeg` 视频条目不再被认作 MJPEG ⇒ MOV 那份整份拒。
    ('jpeg_entry_rejected',
     "            when t.entry != MP4_E_MJPG as U32 && t.entry != MP4_E_MP4V as U32 && t.entry != MP4_E_JPEG as U32:",
     "            when t.entry != MP4_E_MJPG as U32 && t.entry != MP4_E_MP4V as U32:",
     ['mov.ptr', 'be.ptr', 'mp4.units']),

    # ④之三 QuickTime 的 `text` 字幕条目不再被认 ⇒ MOV 那份整份拒。
    ('text_entry_rejected',
     "        when etyp != MP4_E_TX3G && etyp != MP4_E_TEXT:",
     "        when etyp != MP4_E_TX3G:",
     ['mov.ptr', 'be.ptr', 'maud.ptr', 'mp4.units']),

    # ⑤ 末帧不用末样本时长 ⇒ 末帧延时落 0（三份各一格）。
    ('last_frame_no_duration',
     "            d = mp4_cget(ctx, MP4_C_LASTAT) as I64",
     "            d = 0 as I64",
     ['mp4.delay.2', 'fast.delay.2', 'cmov.delay.2', 's24.delay.2', 'mov.delay.2', 'be.delay.2', 'frag.delay.2']),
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
        print('!! 基线不一致（mp4.bs 被改过而基件未同步）')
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
