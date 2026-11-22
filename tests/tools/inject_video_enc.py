#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
§259 反向注入（第三张）：证明 `tests/cases/video_enc.bs` 那**两格新判据**承重。
本案比 jpeg 那条链多两格：`.rf.stale` 与 `.rf.tskip`，两格都是「不验就等于没有」的
那一类 —— 前者防的是**金标过期**（入库的字节与当前编码器产出的字节不再是同一份），
后者防的是**豁免变成空白支票**（透明像素不比，那比掉了多少格必须有数）。

  ① `.stale`：在文件结束符之后**多写一个字节**。解码器走到 0x3B 就停 ⇒ 那一格
     不影响解档（`.dec`/`.w`/`.px` 全绿），只让「自己重跑一遍编码器拿到的字节数 ==
     入库那份的字节数」这一句变红。★这一条正是 §209 的守门人：裁判读的是**入库的字节**，
     字节换了而 .ref 没换，别人就会拿旧金标验新编码器。
  ② `.tskip`：把透明索引比错位（`ix == trans` 写成 `ix == trans + 1`）。豁免格数
     当场对不上构造真值 ⇒ 这一格红（同时逐像素也红 —— 两格一起红才说明豁免的
     **位置**和**数量**都在盯）。

@usage: python3 tests/tools/inject_video_enc.py --probe
@usage: python3 tests/tools/inject_video_enc.py
@related: tests/cases/video_enc.bs, L4-domain/codec/video/anim_gif.bs, tests/tools/video_enc_ref.py
"""
import atexit
import os
import signal
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'L4-domain/codec/video/anim_gif.bs')
BASE = os.path.join(ROOT, 'tests/data/anim_gif_inject_base.bs')
GATE = os.path.join(ROOT, 'tests/cases/video_enc.bs')
GBASE = os.path.join(ROOT, 'tests/data/video_enc_gate_base.bs')

INJECTIONS = [
    # ① 文件结束符后面多一个字节：解档照旧，金标过期判据必须红。
    ('stale_after_trailer',
     "    slice_wbyte(out, 0x3B)\n    ptr_free(keys)",
     "    slice_wbyte(out, 0x3B)\n    slice_wbyte(out, 0x21)\n    ptr_free(keys)",
     ['.rf.stale']),

    # ② 透明索引错位：豁免格数对不上构造真值。
    ('tskip_wrong_index',
     "                when trans >= 0 && ix == trans:",
     "                when trans >= 0 && ix == trans + 1:",
     ['.rf.tskip', '.rf.px']),
]

BAK = SRC + '.avideinj.bak'


def _restore():
    if os.path.exists(BAK):
        with open(BAK, 'rb') as f:
            data = f.read()
        with open(SRC, 'wb') as f:
            f.write(data)
        if open(SRC, 'rb').read() != data:
            print('!! 还原失败：%s 字节与备份不一致，立刻停手' % SRC, flush=True)
            os._exit(3)
        os.remove(BAK)


def _on_signal(signum, frame):
    _restore()
    sys.exit(130)


def run_gate(timeout=300):
    try:
        r = subprocess.run(['./bin/bshost', os.path.relpath(GATE, ROOT), '--run'], cwd=ROOT,
                           capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 'kill', []
    out = (r.stdout + r.stderr).decode('utf-8', 'replace')
    if '编译错误' in out or '错误 (' in out:
        return 'compile', []
    red = [l.strip()[:90] for l in out.splitlines() if ' ok=0' in l]
    return ('red', red) if (red or r.returncode != 0) else ('ok', red)


def main():
    probe = '--probe' in sys.argv
    atexit.register(_restore)
    for sig in filter(None, (signal.SIGINT, signal.SIGTERM,
                             getattr(signal, 'SIGHUP', None))):
        try:
            signal.signal(sig, _on_signal)
        except (ValueError, OSError):
            pass
    if open(SRC, encoding='utf-8').read() != open(BASE, encoding='utf-8').read():
        print('!! 基线不一致（源文件被改过而基件未同步）')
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
    cur = open(SRC, encoding='utf-8').read()
    with open(BAK, 'wb') as f:
        f.write(cur.encode('utf-8'))
    try:
        for name, old, new, expect in INJECTIONS:
            if cur.count(old) != 1:
                nomatch += 1
                print('  [模式未命中] %-24s 出现 %d 次' % (name, cur.count(old)))
                continue
            open(SRC, 'w', encoding='utf-8', newline='').write(cur.replace(old, new, 1))
            st, red = run_gate()
            open(SRC, 'w', encoding='utf-8', newline='').write(cur)
            if open(SRC, 'rb').read() != cur.encode('utf-8'):
                print('!! 还原失败：%s 与运行前内存原件字节不一致，立刻停手' % SRC, flush=True)
                raise SystemExit(3)
            if st in ('compile', 'kill'):
                nomatch += 1
                print('  [%s] %-24s 红=%d' % (st, name, len(red)))
                continue
            if probe:
                print('  [探测] %-24s 总红 %d 条' % (name, len(red)))
                for r in red[:40]:
                    print('        %s' % r)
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
                print('  [承重] %-24s 期望格红 %d 条（总红 %d）'
                      % (name, len(hit), len(red)))
    finally:
        open(SRC, 'w', encoding='utf-8', newline='').write(cur)
        if open(SRC, 'rb').read() != cur.encode('utf-8'):
            print('!! 还原失败：%s 与运行前内存原件字节不一致，立刻停手' % SRC, flush=True)
            raise SystemExit(3)
    if probe:
        return 0
    print('\n注入 %d 条：承重 %d，不承重 %d，未命中 %d'
          % (len(INJECTIONS), ok, bad, nomatch))
    return 0 if bad == 0 and nomatch == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
