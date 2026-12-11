#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
T-DOC-06 反向注入：把 latex.bs / rst.bs 的实现改坏，验证 tests/cases/latex.bs 与
tests/cases/rst.bs 的判据确实**承重**（能红），而不是凑出来的绿灯。

规则（与 inject_csv.py / inject_xml.py 同一套）：
  · 每条注入声明它**应当**打红的判线 tag 前缀（精确红集）。
  · 实际打红集合 ⊇ 期望集合 ⇒ 承重；未变红 ⇒ 不承重，单独列出。
  · 编译不过 / 超时 / 被 OOM 杀 ⇒ **模式未命中**，单独列出，不算承重。
  · **每条注入后立即还原源**：不还原的话，下一条注入的 `cur` 是上一条改坏后的
    文本，旧串找不到（模式未命中）或找到了也不是原意 —— 读数会变成「上一条的
    红集残留」，看起来像「红了但非期望」。
  · 注入基线在 tests/data/*_inject_base.bs —— 脚本中途被 kill 时脏源不会留在树上
    （`finally` 里 `open(...,'w', newline='')` 先截断再抛异常那次，xml.bs 被清空过，见 bug.md §134）。

用法：python3 tests/tools/inject_latex_rst.py
"""
import os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# ★四份源件/门禁与四份基线各写成**模块级键名** `SRC`/`BASE`/`GATE`/`GBASE`（rst 用 2 后缀），
#   不再只藏在 `GATES` 一个字典里：`tests/inject_base_sync.sh` 只在模块级**赋值**按键名发现配对，
#   字典里的四项它一个都读不到 ⇒ 这五份基件此前整件逃在同步网外（bug.md §303 查出）。
#   字典留着，只是改成引用这些键 —— 下面的跑法一字未动。
SRC = 'L4-domain/codec/document/latex.bs'
BASE = 'tests/data/latex_inject_base.bs'
GATE = 'tests/cases/latex.bs'
GBASE = 'tests/data/latex_gate_base.bs'
SRC2 = 'L4-domain/codec/document/rst.bs'
BASE2 = 'tests/data/rst_inject_base.bs'
GATE2 = 'tests/cases/rst.bs'
GBASE2 = 'tests/data/rst_gate_base.bs'

GATES = {
    'latex': (SRC, BASE, GATE, GBASE),
    'rst':   (SRC2, BASE2, GATE2, GBASE2),
}

# 文件里的 "\n" 是**两个字符**（反斜杠 + n），Python 串里要写 "\\n"。
BS_N = "\\n"

INJECTIONS = [
    # ---------------- latex ----------------
    ('latex', 'list_ordered_flag_lost',
     'l_add_block(a, root, DOC_BLOCK_LIST as U8, mode - 1, arg)',
     'l_add_block(a, root, DOC_BLOCK_LIST as U8, 0, arg)',
     ['lx.enum.ord']),

    ('latex', 'list_merge_broken',
     '                lt_puts(out, "\\\\item " as Ptr)\n'
     '                lt_puts(out, ir_text_of(a, h2))',
     '                lt_puts(out, "\\\\itemX " as Ptr)\n'
     '                lt_puts(out, ir_text_of(a, h2))',
     ['lx.rt.canon']),

    ('latex', 'enum_env_wrong',
     'lt_puts(out, "\\\\begin{enumerate}" as Ptr)',
     'lt_puts(out, "\\\\begin{itemize}" as Ptr)',
     ['lx.rt.enum']),

    ('latex', 'quote_end_newline_lost',
     '        lt_puts(out, text)\n'
     '        # **文本与 `\\end{quote}` 之间要有换行**：少了它写回去是\n'
     '        # `quoted\\end{quote}` —— 同一行，而原文是两行。\n'
     '        lt_nl(out)\n        lt_puts(out, "\\\\end{quote}" as Ptr)',
     '        lt_puts(out, text)\n        # **文本与 `\\end{quote}` 之间要有换行**\n        lt_puts(out, "\\\\end{quote}" as Ptr)',
     ['lx.rt.quote']),

    ('latex', 'para_sep_at_end',
     '            let m1: Ptr = hub_text_cat2(L_ACC, "' + BS_N + '")\n'
     '            let m2: Ptr = hub_text_cat2(m1, t)',
     '            let m1: Ptr = hub_text_cat2(L_ACC, t)\n'
     '            let m2: Ptr = hub_text_cat2(m1, "' + BS_N + '")',
     ['lx.para.merge']),


    ('latex', 'verbatim_end_newline_lost',
     '        lt_puts(out, text)\n        lt_nl(out)\n        lt_puts(out, "\\\\end{verbatim}" as Ptr)',
     '        lt_puts(out, text)\n        lt_puts(out, "\\\\end{verbatim}" as Ptr)',
     ['lx.rt.canon']),

    ('latex', 'unknown_env_dropped',
     '                    l_add_block(a, root, DOC_BLOCK_PARA as U8, 0, t)\n'
     '                hub_free(arg)\n'
     '                hub_free(line)\n'
     '                continue',
     '                    hub_free(arg)\n'
     '                hub_free(line)\n'
     '                continue',
     ['lx.unknown.txt']),

    # ---------------- rst ----------------

    ('rst', 'para_sep_at_end',
     '        when R_ACC != 0:\n'
     '            let m1: Ptr = hub_text_cat2(R_ACC, "' + BS_N + '")\n'
     '            let m2: Ptr = hub_text_cat2(m1, R_PEND)',
     '        when R_ACC != 0:\n'
     '            let m1: Ptr = hub_text_cat2(R_ACC, R_PEND)\n'
     '            let m2: Ptr = hub_text_cat2(m1, "' + BS_N + '")',
     ['rst.table.t']),

    ('rst', 'table_btype_para',
     'r_add_block(a, root, DOC_BLOCK_TABLE as U8, 0, rt)',
     'r_add_block(a, root, DOC_BLOCK_PARA as U8, 0, rt)',
     ['rst.tbl.simple.c0', 'rst.tbl.grid.b0']),

    ('rst', 'table_prev_blank_lost',
     ' || (tg & 255) as U8 == DOC_BLOCK_HEADING || (tg & 255) as U8 == DOC_BLOCK_TABLE:',
     ' || (tg & 255) as U8 == DOC_BLOCK_HEADING:',
     ['rst.tbl.grid.enc']),

    ('rst', 'title_prev_blank',
     '        when tg == DOC_IR_TAG_TITLE || (tg & 255) as U8 == DOC_BLOCK_PARA'
     ' || (tg & 255) as U8 == DOC_BLOCK_HEADING:\n            prev_blank = 1',
     '        when (tg & 255) as U8 == DOC_BLOCK_PARA'
     ' || (tg & 255) as U8 == DOC_BLOCK_HEADING:\n            prev_blank = 1',
     ['rst.rt.canon']),

    ('rst', 'quote_indents',
     '    when btype == DOC_BLOCK_QUOTE:\n'
     '        # **原文 + 单换行，不加缩进**',
     '    when btype == DOC_BLOCK_QUOTE:\n'
     '        rs_indent(out, 4)\n'
     '        # **原文 + 单换行，不加缩进**',
     ['rst.rt.quote']),

    ('rst', 'code_ind_guessed',
     '            when code_ind == 0:\n'
     '                # 第一个内容行：它的缩进就是块的缩进\n'
     '                code_ind = ind',
     '            when code_ind == 0:\n'
     '                code_ind = ind + 1',
     ['rst.code.deep']),


    ('rst', 'ol_ordered_flag_lost',
     'r_add_block(a, root, DOC_BLOCK_LIST as U8, 1, hub_ptr_add(line, 3))',
     'r_add_block(a, root, DOC_BLOCK_LIST as U8, 0, hub_ptr_add(line, 3))',
     ['rst.ol.ord', 'rst.ol.paren']),

    ('rst', 'uline_len_check_dropped',
     '            when len >= R_PEND_LEN - R_PEND_IND:',
     '            when len >= 0:',
     ['rst.uline.short']),

    ('rst', 'code_pos_restore_dropped',
     '                R_POS = save\n                let endblk: I32 = 0',
     '                let endblk: I32 = 0',
     ['rst.code']),
]


def run_gate(gate):
    try:
        r = subprocess.run(['./bin/bshost', gate, '--run'], cwd=ROOT,
                           capture_output=True, timeout=180)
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
    for fmt, (src, base, gate, gbase) in GATES.items():
        if open(src, encoding='utf-8').read() != open(base, encoding='utf-8').read():
            print('!! %s 注入基线与线上源不一致' % fmt)
            return 2
        if open(gate, encoding='utf-8').read() != open(gbase, encoding='utf-8').read():
            print('!! %s 门禁与基线不一致' % fmt)
            return 2
        st, red = run_gate(gate)
        print('基线 %-5s 状态=%s 打红=%d' % (fmt, st, len(red)))
        if st != 'ok':
            print('!! 基线不是全绿，注入无意义')
            return 2

    load = ok = bad = nomatch = 0
    try:
        for fmt, name, old, new, expect in INJECTIONS:
            src, base, gate, _ = GATES[fmt]
            cur = open(src, encoding='utf-8').read()
            if cur.count(old) != 1:
                nomatch += 1
                print('  [模式未命中] %s/%s 旧串出现 %d 次' % (fmt, name, cur.count(old)))
                continue
            open(src, 'w', encoding='utf-8', newline='').write(cur.replace(old, new, 1))
            st, red = run_gate(gate)
            # **每条注入后立即还原**（见模块 docstring）
            open(src, 'w', encoding='utf-8', newline='').write(cur)
            if st in ('compile', 'kill'):
                nomatch += 1
                print('  [%s] %s/%s 打红 %d 条' % (st, fmt, name, len(red)))
                continue
            hit = [t for t in red if any(t.startswith(e) for e in expect)]
            if not red:
                bad += 1
                print('  [未变红] %s/%s' % (fmt, name))
            elif not hit:
                bad += 1
                print('  [红了但非期望] %s/%s 实际 %s' % (fmt, name, ','.join(red[:5])))
            else:
                ok += 1
                print('  [承重] %s/%s 红 %d 条：%s' % (fmt, name, len(hit), ','.join(hit[:4])))
            load += 1
    finally:
        for fmt, (src, base, _, _) in GATES.items():
            open(src, 'w', encoding='utf-8', newline='').write(open(base, encoding='utf-8').read())

    print('\n注入 %d 条：承重 %d，不承重 %d，模式未命中 %d' % (load, ok, bad, nomatch))
    return 0 if bad == 0 and nomatch == 0 else 1


if __name__ == '__main__':
    sys.exit(main())