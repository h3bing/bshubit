#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""**用编译器诊断作判据**，找出「函数头被替换/丢失」的行级损坏。

**为什么不用正则**（bug.md §89.5 的教训）：
`&` 的恢复脚本（`tests/recover_amp.py` / `tests/recover_amp2.py`）按行匹配
「HEAD 行去掉 `&`」，一旦某行**同时**含 `&` 又被别处改动，就可能把
**函数头**整行替换成函数体的第一行 —— 那行**语法仍然合法**（`let x: ...`
是个完整语句），所以**任何不看编译器的判据都发现不了它**。

实测：它把 `fn b_w(out: HubSlice, byte: U8):` 换成了
`    let bp: Ptr = &v as Ptr`，`bson.bs` 因此 21 个错 → 现在 0 个。

**判据来自编译器本身**：一个函数头丢失后，它的函数体就成了**孤立语句**，
编译器报 `[E0015] 不可达代码`（位于 `return` 之后）或「未定义的标识符」。

**用法**：`python3 tests/find_lost_fn.py [文件...]`（不给则扫全部库目录）
"""
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BSCC = os.path.join(ROOT, 'bin/bscc')
DIRS = ['L1-base', 'L2-structure', 'L3-interaction', 'L4-domain', 'L5-pipe', 'L6-app']

# `fn 名(参数...):` —— 只认行首的裸函数头（view/常量都不是这个形状）
FN_HEAD = re.compile(r'^fn\s+([A-Za-z_]\w*)\s*\(')


def head_fns(text):
    """返回 {函数名: 行号}，只看行首裸函数头。"""
    out = {}
    for i, line in enumerate(text.split('\n')):
        m = FN_HEAD.match(line)
        if m:
            out.setdefault(m.group(1), i + 1)
    return out


def head_fns_git(path):
    rel = os.path.relpath(path, ROOT)
    p = subprocess.run(['git', 'show', f'HEAD:{rel}'],
                       capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=ROOT)
    if p.returncode != 0:
        return None          # 未跟踪文件：git 看不见（§91.5 同一个盲区）
    return head_fns(p.stdout)


def diagnose(path):
    p = subprocess.run([BSCC, os.path.relpath(path, ROOT), '--check', '--quiet'],
                       capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=ROOT, timeout=120)
    # 诊断行形如  path:line:col: [Exxxx] ...
    # 注意 `\[E\d+\]`：第一版写成 `\[Ex+\]`（只匹配字母 E），
    # 于是 `[E1005]` 这种带数字的码一个都匹配不上 → 检测器**报 0 条诊断**。
    # **判据写错就会静默漏报** —— 这与「正则猜形态」是同一类错的两个面：
    # 前者选错了判据的**对象**，后者把判据的**内容**写错。两者都不会自己报警。
    return re.findall(r'^  (\S+\.bs):(\d+):(\d+): (\[E\d+\][^\n]*)', p.stderr, re.M)


def main():
    args = sys.argv[1:]
    if args:
        files = [a if os.path.isabs(a) else os.path.join(ROOT, a) for a in args]
    else:
        files = []
        for d in DIRS:
            dp = os.path.join(ROOT, d)
            if not os.path.isdir(dp):
                continue
            for root, _, names in os.walk(dp):
                if '_unimplemented' in root:
                    continue
                files += [os.path.join(root, n) for n in names if n.endswith('.bs')]

    total_missing = 0
    total_diag = 0
    dirty = []
    for f in sorted(files):
        if not os.path.exists(f):
            continue
        diags = diagnose(f)
        hf = head_fns_git(f)
        missing = []
        if hf is not None:
            cur = head_fns(open(f, encoding='utf-8').read())
            for name, ln in hf.items():
                if name not in cur:
                    missing.append((name, ln))
        if diags or missing:
            rel = os.path.relpath(f, ROOT)
            print(f'{rel}')
            print(f'    诊断 {len(diags)} 条' + (f'，函数名差异 {len(missing)} 个' if missing else ''))
            for name, ln in missing:
                # **函数名差异只是线索，不是判据**（第一版把它当判据，报了 5 个「丢失」，
                # 核实后**全是误报**：比如 `hub_path_free` 只是被在制品从 HEAD 第 46 行
                # 移到了 73 行，定义好好地在那里，而编译器一条诊断都没报）。
                # 真正的判据是**编译器诊断** —— 函数头被替换会让函数体变成孤立语句
                # （E0015 不可达代码）或引用不存在的标识符（E1005）。
                print(f'      [线索] HEAD 有 fn {name}（第 {ln} 行），本文件无同名定义 —— '
                      f'若编译器未报诊断则**是移动/改名，不是损坏**')
            for fn_, ln, col, msg in diags[:4]:
                print(f'      {fn_}:{ln}:{col}: {msg[:96]}')
            if len(diags) > 4:
                print(f'      …… 另有 {len(diags) - 4} 条')
            total_missing += len(missing)
            total_diag += len(diags)
            dirty.append(rel)

    print('=' * 60)
    print(f'检查 {len(files)} 个文件')
    print(f'**有诊断的文件 {len(dirty)} 个，共 {total_diag} 条诊断**'
          + (f'（另有 {total_missing} 处函数名差异，均需编译器诊断佐证）' if total_missing else '，函数名差异 0'))
    for d in dirty:
        print(f'  {d}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
