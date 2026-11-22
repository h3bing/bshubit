#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
T-REN-01 反向注入：把 render_pipe.bs 的 media 后端改坏，验证 tests/cases/render_media.bs
的判据确实**承重**（能红）。规则与 inject_csv.py / inject_xml.py / inject_latex_rst.py 同套：
每条注入声明它**应当**打红的判线 tag 前缀；编译不过/超时 ⇒ 模式未命中；未变红 ⇒ 不承重。
注入基线在 tests/data/render_pipe_inject_base.bs。
"""
import os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'L5-pipe/render_pipe.bs')
BASE = os.path.join(ROOT, 'tests/data/render_pipe_inject_base.bs')
GATE = os.path.join(ROOT, 'tests/cases/render_media.bs')
GBASE = os.path.join(ROOT, 'tests/data/render_media_gate_base.bs')

# (名字, 旧串, 新串, 期望红集 tag 前缀)
INJECTIONS = [
    ('media_rect_pixel_scrambled',
     'rp_media_int(s, hub_ptr_read_u8(hub_ptr_add(px, i)) as I32)',
     'rp_media_int(s, (255 - hub_ptr_read_u8(hub_ptr_add(px, i)) as I32))',
     ['rm.rect.tl', 'rm.rect.mid', 'rm.rect.right', 'rm.loop.rect']),

    ('media_magic_byte_wrong',
     'slice_wbyte(s, 0x50); slice_wbyte(s, 0x33); slice_wbyte(s, 0x0A)   # "P3\\n"',
     'slice_wbyte(s, 0x50); slice_wbyte(s, 0x36); slice_wbyte(s, 0x0A)   # "P6\\n"（故意错的）',
     ['rm.rect.magic', 'rm.rect.size', 'rm.loop']),

    ('media_size_default_wrong',
     'rp_media_dim(a, h, "width" as Ptr, 64)',
     'rp_media_dim(a, h, "width" as Ptr, 32)',
     ['rm.dim.default']),


    ('media_code_domain_passthrough',
     'when rc == SVG_ERR_SYNTAX:\n        rrc = RENDER_ERR_ARG',
     'when rc == SVG_ERR_SYNTAX:\n        rrc = RENDER_ERR_TARGET',
     ['rm.doc.arg']),

    ('media_code_domain_when_chain',
     'when rc == SVG_ERR_SYNTAX:\n        rrc = RENDER_ERR_ARG        # 树不是可光栅的 SVG 树\n'
     '    else when rc == SVG_ERR_UNSUPPORTED:\n        rrc = RENDER_ERR_UNSUPPORTED  # SVG 子集不支持（与本管线同码）\n'
     '    else when rc != 0:\n        rrc = RENDER_ERR_UNSUPPORTED',
     'when rc == SVG_ERR_SYNTAX:\n        rrc = RENDER_ERR_ARG\n'
     '    when rc == SVG_ERR_UNSUPPORTED:\n        rrc = RENDER_ERR_UNSUPPORTED\n'
     '    when rc != 0:\n        rrc = RENDER_ERR_UNSUPPORTED',
     ['rm.doc.arg']),

    ('media_atoi_drops_tens',
     '        v = v * 10 + (c - 48)',
     '        v = (c - 48)',
     ['rm.dim.attr', 'rm.rect.size']),

    ('media_bg_skipped',
     'hub_render_bg(img, hub_color_rgba(0 as U8, 0 as U8, 0 as U8, 255 as U8))',
     'hub_render_bg(img, hub_color_rgba(255 as U8, 255 as U8, 255 as U8, 255 as U8))',
     ['rm.rect.right', 'rm.loop.rect']),
]


def run_gate():
    try:
        # ★WSL→Windows 互操作：bin/bshost 是 PE,绝对 WSL 路径（/mnt/e/...）会被
        #   当成盘符根相对路径 ⇒ 读不到文件。配合 cwd=ROOT 传**仓库内相对路径**。
        r = subprocess.run(['./bin/bshost', os.path.relpath(GATE, ROOT), '--run'],
                           cwd=ROOT, capture_output=True, timeout=120)
    except subprocess.TimeoutExpired:
        return 'kill', []
    out = (r.stdout + r.stderr).decode('utf-8', 'replace')
    if '编译错误' in out or '错误 (' in out:
        return 'compile', []
    red = []
    for line in out.splitlines():
        m = re.match(r'^(\S+) rc=(-?\d+) want=(-?\d+) ok=(\d+)', line)
        if m and m.group(4) == '0':
            red.append(m.group(1))
    return ('red', red) if (red or r.returncode != 0) else ('ok', red)


def main():
    if open(SRC, encoding='utf-8').read() != open(BASE, encoding='utf-8').read():
        print('!! 注入基线与线上源不一致'); return 2
    if open(GATE, encoding='utf-8').read() != open(GBASE, encoding='utf-8').read():
        print('!! 门禁与基线不一致'); return 2
    st, red = run_gate()
    print('基线自检：状态=%s 打红=%d' % (st, len(red)))
    if st != 'ok':
        print('!! 基线不是全绿'); return 2

    load = ok = bad = nomatch = 0
    cur = open(SRC, encoding='utf-8').read()
    try:
        for name, old, new, expect in INJECTIONS:
            if cur.count(old) != 1:
                nomatch += 1
                print('  [模式未命中] %-32s 旧串出现 %d 次' % (name, cur.count(old)))
                continue
            open(SRC, 'w', encoding='utf-8', newline='').write(cur.replace(old, new, 1))
            st, red = run_gate()
            open(SRC, 'w', encoding='utf-8', newline='').write(cur)   # 每条后还原
            if open(SRC, 'rb').read() != cur.encode('utf-8'):
                print('!! 还原失败：%s 与运行前内存原件字节不一致，立刻停手' % SRC, flush=True)
                raise SystemExit(3)
            if st in ('compile', 'kill'):
                nomatch += 1
                print('  [%s] %s 打红 %d 条' % (st, name, len(red)))
                continue
            hit = [t for t in red if any(t.startswith(e) for e in expect)]
            if not red:
                bad += 1
                print('  [未变红] %s' % name)
            elif not hit:
                bad += 1
                print('  [红了但非期望] %-28s 实际 %s' % (name, ','.join(red[:5])))
            else:
                ok += 1
                print('  [承重] %-32s 红 %d 条：%s' % (name, len(hit), ','.join(hit[:4])))
            load += 1
    finally:
        open(SRC, 'w', encoding='utf-8', newline='').write(cur)
        if open(SRC, 'rb').read() != cur.encode('utf-8'):
            print('!! 还原失败：%s 与运行前内存原件字节不一致，立刻停手' % SRC, flush=True)
            raise SystemExit(3)
    print('\n注入 %d 条：承重 %d，不承重 %d，模式未命中 %d' % (load, ok, bad, nomatch))
    return 0 if bad == 0 and nomatch == 0 else 1


if __name__ == '__main__':
    sys.exit(main())