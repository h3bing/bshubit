#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按**编译器诊断**逐条恢复被误删的 `&`（bug.md §89.1）。

**判据来自编译器，不来自正则**（§89.2 的教训：正则扫全仓毁了 60 个文件）。
流程：
  1. `bin/bscc --check` 逐文件跑，收集 `file:line:col: [E1001] ... 不能直接转 Ptr`；
  2. 诊断列指向 **`as` 运算符**（实测 hub_ir.bs:648 col=19 指向 `as`，操作数在它前面），
     所以从该列**往回**跳过空白找到标识符，在它前面插 `&`；
  3. **只改诊断指出的位置**，改完立刻重跑该文件校验；
  4. 循环到没有 E1001 为止。

**不碰**：`Ptr` 变量的恒等 cast（不报错）、view 形参的 `p as Ptr`
（§17.1 地址通路 B，**合法**，E1027 已撤回所以不报错）。
"""
import re, subprocess, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMPL = 'bin/bscc'
DIAG = re.compile(r'^(?P<f>[^\s:]+\.bs):(?P<l>\d+):(?P<c>\d+): \[E1001\] .*不能直接转 Ptr')
IDENT_BEFORE = re.compile(r'([A-Za-z_]\w*)\s*$')

def check(f):
    p = subprocess.run([IMPL, f, '--check', '--quiet'], capture_output=True,
                       text=True, encoding='utf-8', errors='replace', cwd=ROOT, timeout=180)
    return (p.stdout or '') + (p.stderr or '')

def hits(f):
    out = []
    for ln in check(f).split('\n'):
        m = DIAG.match(ln.strip())
        if m and m.group('f').endswith(f.split('/')[-1]):
            out.append((int(m.group('l')), int(m.group('c'))))
    return sorted(out)

def fix_one(path, line, col):
    lines = open(path, encoding='utf-8').read().split('\n')
    src = lines[line - 1]
    head = src[:col - 1]                     # 到 `as` 之前
    m = IDENT_BEFORE.search(head)
    if not m:
        return None
    name = m.group(1)
    if head[:m.start(1)].rstrip().endswith('&'):
        return None                          # 已有 &
    lines[line - 1] = src[:m.start(1)] + '&' + src[m.start(1):]
    open(path, 'w', encoding='utf-8', newline='').write('\n'.join(lines))
    return name

def recover(files, verbose=True):
    total = 0
    for f in files:
        for rnd in range(1, 7):
            h = hits(f)
            if not h:
                break
            n = 0
            for l, c in h:
                if fix_one(os.path.join(ROOT, f), l, c):
                    n += 1
            total += n
            if verbose and n:
                print(f"  {f}: 第 {rnd} 轮补 {n} 处")
            if n == 0:
                if verbose:
                    print(f"  {f}: 停（有 {len(h)} 处补不进去，需人工看）")
                break
    return total

if __name__ == '__main__':
    args = sys.argv[1:]
    if args:
        print(f"只处理: {args}")
        print(f"补回 {recover(args)} 处")
    else:
        files = [l for l in subprocess.run(['bash', '-c',
            "find . -name '*.bs' -not -path './.git/*' -not -path './bootcompiler/*' "
            "-not -path './tests/fixtures/*' -not -path './tests/probe/*' | sort"],
            capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=ROOT).stdout.split('\n') if l.strip()]
        print(f"目标 {len(files)} 个文件")
        print(f"补回 {recover(files)} 处")

# ================================================================
# 它同时是「`&` 废止迁移」的工具（规范 §7.6a）：
#   ① 编译器先给 `&` 加定位诊断（让存量站点先红，并给出改法）
#   ② 本脚本按诊断逐处把 `&x as Ptr` 改成 `x as Ptr`
#   ③ 门禁抓出其中的**写站点** —— 因为只读迁移**不可观测**
#      （入口副本与调用方对象在入口处内容相同，实测两者读到同一个值，
#        bug.md §90.1），而**写**才可观测。
# 顺序不能颠倒：先迁移再加诊断，就永远抓不到哪些是写站点。
# ================================================================
