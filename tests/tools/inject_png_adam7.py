#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
T-IMG-03 反向注入：把 png.bs 的 Adam7 真解改坏，验证 tests/cases/png_interlace.bs
的判据确实**承重**。规则与 inject_csv / inject_xml / inject_render_media 同套。
"""
import os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'L4-domain/codec/image/png.bs')
BASE = os.path.join(ROOT, 'tests/data/png_inject_base.bs')
GATE = os.path.join(ROOT, 'tests/cases/png_interlace.bs')
GBASE = os.path.join(ROOT, 'tests/data/png_interlace_gate_base.bs')

INJECTIONS = [
    # ① 某趟的 dx 写错 → 散射步长错 → 像素错位
    ('adam7_pass4_dx',
     '''    when p == 4:
        ptr_write_i32(hub_ptr_add(out, 4), 2)
        ptr_write_i32(hub_ptr_add(out, 8), 2)''',
     '''    when p == 4:
        ptr_write_i32(hub_ptr_add(out, 4), 2)
        ptr_write_i32(hub_ptr_add(out, 8), 1)''',
     ['adam7_']),

    # ② 某趟的 y0 写错 → 落位错
    ('adam7_pass6_y0',
     '''    when p == 6:
        ptr_write_i32(hub_ptr_add(out, 4), 1)''',
     '''    when p == 6:
        ptr_write_i32(hub_ptr_add(out, 4), 0)''',
     ['adam7_']),

    # ③ 散射时行步长写错（用 w 而不是 stride+1）→ 像素挤在一行里
    ('adam7_scatter_stride',
     'hub_memcpy(hub_ptr_add(dst, y * (stride + 1) + 1 + x * bpp), hub_ptr_add(rowpix, i * bpp), bpp as U64)',
     'hub_memcpy(hub_ptr_add(dst, (y * w + x) * bpp), hub_ptr_add(rowpix, i * bpp), bpp as U64)',
     ['adam7_']),

    # ④ 空趟不跳过（pw=0 的趟也解滤波+散射）→ 越界读
    ('adam7_empty_pass_not_skipped',
     '        when pw != 0 && ph != 0:\n            let pass_bytes: I64',
     '        when pw >= 0 && ph >= 0:\n            let pass_bytes: I64',
     ['adam7_', 'plain_']),

    # ⑤ 长度判失效（解压长度不等也放行）→ forged 4x4/16x16 被误放行
    ('adam7_len_check_removed',
     '    when raw_len != raw_cap:',
     '    when raw_len < 0:',
     ['adam7_forged']),

    # ⑥ 交织走整图 unfilter（去掉分叉）→ 二次滤波全错
    ('adam7_double_unfilter',
     '''    when interlace == 1:
        let sc: Ptr = png_adam7_scatter(raw, w, h, bpp)''',
     '''    when interlace == 2:
        let sc: Ptr = png_adam7_scatter(raw, w, h, bpp)''',
     ['adam7_']),
]


def run_gate():
    try:
        r = subprocess.run(['./bin/bshost', os.path.relpath(GATE, ROOT), '--run'], cwd=ROOT,
                           capture_output=True, timeout=120)
    except subprocess.TimeoutExpired:
        return 'kill', []
    out = (r.stdout + r.stderr).decode('utf-8', 'replace')
    if '编译错误' in out or '错误 (' in out:
        return 'compile', []
    red = []
    for line in out.splitlines():
        if line.startswith('! ') or '误拒' in line or '必须拒绝' in line:
            red.append(line.strip()[:40])
    return ('red', red) if (red or r.returncode != 0) else ('ok', red)


def main():
    if open(SRC, encoding='utf-8').read() != open(BASE, encoding='utf-8').read():
        print('!! 基线不一致'); return 2
    if open(GATE, encoding='utf-8').read() != open(GBASE, encoding='utf-8').read():
        print('!! 门禁不一致'); return 2
    st, red = run_gate()
    print('基线自检：状态=%s 红=%d' % (st, len(red)))
    if st != 'ok':
        print('!! 基线不绿'); return 2

    load = ok = bad = nomatch = 0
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
            if not red:
                bad += 1
                print('  [未变红] %s' % name)
            elif not hit:
                bad += 1
                print('  [红了但非期望] %-26s %s' % (name, red[:2]))
            else:
                ok += 1
                print('  [承重] %-30s 红 %d 条' % (name, len(hit)))
            load += 1
    finally:
        open(SRC, 'w', encoding='utf-8', newline='').write(cur)
        if open(SRC, 'rb').read() != cur.encode('utf-8'):
            print('!! 还原失败：%s 与运行前内存原件字节不一致，立刻停手' % SRC, flush=True)
            raise SystemExit(3)
    print('\n注入 %d 条：承重 %d，不承重 %d，未命中 %d' % (load, ok, bad, nomatch))
    return 0 if bad == 0 and nomatch == 0 else 1


if __name__ == '__main__':
    sys.exit(main())