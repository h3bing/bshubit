#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
§232 反向注入：把编码器写的 **JFIF 版本号**改回错的那两个字节，验证
`tests/cases/jpeg.bs` 的 `app0ver` / `psapp0ver` 判线确实**承重**。

规则与 inject_jpeg_dqt / inject_jpeg_enc12 / inject_jpeg_arith 同套：
基线必须绿，每条注入必须**在期望的那一格**红，**族外新红也算失败**。

为什么这条值得单列（它与别的注入**不同族**）：
  · 这道错**只动元数据、不动像素** ⇒ **往返像素比对完全分不出**（改坏了像素一模一样）；
  · 而且**外部读到的元数据是坏的** ⇒ 真 IJG 对本仓**每一张**自产流都 warn
    `unknown JFIF revision number 0.01`（§222「元数据验收要换一个解析器」同族）；
  · 两个写入点是**分开的**（基线 `jpeg_encode` / 渐进 `jpeg_encode_prog`）⇒
    改一处**不犯**另一处 ⇒ 两条注入各钉一条判线。

★期望格必须**先量红集再定**：本工具第一版把期望写成「两条都红」，实测
「只改基线 ⇒ 只有 `app0ver` 红」⇒ 期望改成各钉各的。

@usage: python3 tests/tools/inject_jpeg_app0.py
@related: tests/cases/jpeg.bs, L4-domain/codec/image/jpeg.bs
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'L4-domain/codec/image/jpeg.bs')
BASE = os.path.join(ROOT, 'tests/data/jpeg_inject_base.bs')
GATE = os.path.join(ROOT, 'tests/cases/jpeg.bs')
GBASE = os.path.join(ROOT, 'tests/data/jpeg_gate_inject_base.bs')

# 基线写入点（原 §228 那处写歪的）
OLD_BASE = """    slice_wbyte(out, 0x00)
    # ★JFIF 版本号是**两个字节**（major、minor）—— T.81 B.2 / JFIF 1.02 规格：
    #   'J''F''I''F' 0x00 | major | minor | density_units | Xdensity | Ydensity | ...
    #   原先写 `j_w16(out, 1)` ⇒ **0x00 0x01** ⇒ 版本 0.01（major=0）
    #   ⇒ 真 IJG 对本仓**每张**自产流 warn `unknown JFIF revision number 0.01`。
    #   像素不受影响，但**外部读到的元数据是坏的**（§222 同族）。
    slice_wbyte(out, 0x01)  # version major = 1
    slice_wbyte(out, 0x01)  # version minor = 1
    slice_wbyte(out, 0x01)  # density units: dpi"""

NEW_BASE = """    slice_wbyte(out, 0x00)
    j_w16(out, 1)          # ★注入：写回 0x00 0x01（版本 0.01）—— 错的那两个字节
    slice_wbyte(out, 0x01)  # density units: dpi"""

# 渐进写入点
OLD_PROG = """    slice_wbyte(out, 0x00)
    # ★JFIF 版本号**两个字节**（major、minor）—— 与基线编码器同一处修（bug.md §232）
    slice_wbyte(out, 0x01)  # version major = 1
    slice_wbyte(out, 0x01)  # version minor = 1
    slice_wbyte(out, 0x01)  # density units: dpi"""

NEW_PROG = """    slice_wbyte(out, 0x00)
    j_w16(out, 1)          # ★注入：写回 0x00 0x01（版本 0.01）
    slice_wbyte(out, 0x01)  # density units: dpi"""

INJECTIONS = [
    ('app0_ver_base',
     OLD_BASE, NEW_BASE,
     ['app0ver.app0ver']),
    ('app0_ver_prog',
     OLD_PROG, NEW_PROG,
     ['psapp0ver.app0ver']),
]


def run_gate(timeout=600):
    try:
        r = subprocess.run(['./bin/bshost', os.path.relpath(GATE, ROOT), '--run'], cwd=ROOT,
                           capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 'kill', []
    out = (r.stdout + r.stderr).decode('utf-8', 'replace')
    if '编译错误' in out or '错误 (' in out:
        return 'compile', []
    red = [l.strip()[:70] for l in out.splitlines() if ' ok=0' in l or l.startswith('!! ')]
    return ('red', red) if (red or r.returncode != 0) else ('ok', red)


def main():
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
    try:
        for name, old, new, expect in INJECTIONS:
            if cur.count(old) != 1:
                nomatch += 1
                print('  [模式未命中] %-28s 出现 %d 次' % (name, cur.count(old)))
                continue
            open(SRC, 'w', encoding='utf-8', newline='').write(cur.replace(old, new, 1))
            st, red = run_gate()
            open(SRC, 'w', encoding='utf-8', newline='').write(cur)
            if open(SRC, 'rb').read() != cur.encode('utf-8'):
                print('!! 还原失败：%s 与运行前内存原件字节不一致，立刻停手' % SRC, flush=True)
                raise SystemExit(3)
            if st in ('compile', 'kill'):
                nomatch += 1
                print('  [%s] %s 红=%d' % (st, name, len(red)))
                continue
            hit = [r for r in red if any(e in r for e in expect)]
            extra = [r for r in red if not any(e in r for e in expect)]
            if not red:
                bad += 1
                print('  [未变红] %s  ★判据不承重' % name)
            elif not hit:
                bad += 1
                print('  [红了但非期望格] %-22s %s' % (name, red[:3]))
            elif extra:
                bad += 1
                print('  [族外新红] %-22s %s' % (name, extra[:3]))
            else:
                ok += 1
                print('  [承重] %-28s 期望格红 %d 条（总红 %d）' % (name, len(hit), len(red)))
    finally:
        open(SRC, 'w', encoding='utf-8', newline='').write(cur)
        if open(SRC, 'rb').read() != cur.encode('utf-8'):
            print('!! 还原失败：%s 与运行前内存原件字节不一致，立刻停手' % SRC, flush=True)
            raise SystemExit(3)
    print('\n注入 %d 条：承重 %d，不承重 %d，未命中 %d'
          % (len(INJECTIONS), ok, bad, nomatch))
    return 0 if bad == 0 and nomatch == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
