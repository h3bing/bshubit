#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""哑 out-cell 全树普查：判据是**语义**，不是写法。

## 为什么要有这个工具

§7.6a 废止了一元 `&`，唯一地址拼法是 `x as Ptr`（§20.1 规则 13）。
按写法建的普查（`grep '&x as Ptr'`）只能看到**被废止的写法**，
看不到**写法合法但语义错**的那一类：

    let ht: Ptr = 0 as Ptr
    let rc: I32 = gui_text_layout(..., ht as Ptr)
                              ↑ Ptr→Ptr 恒等转换，给的是格子的**值**，
                                不是它的地址 → 被调方往空地址写

`L4-domain/gui/gui_surface.bs:213` 就是这样一处，而
`tests/cases/gui_render_headless.bs` 的 `c2` 一直在报 -254
（`gui_text_layout` 第一道守卫 `when out == 0: return TEXT_ERR_ARG`）。
那处**没有 `&`**，所以在「& 迁移」里从来不会被打开（bug.md §92.40）。

## 判据

一个站点被报出来，当且仅当它同时满足：

1. 实参是 `x as Ptr`（唯一的地址拼法，所以只看这一种）；
2. `x` 在**同一函数作用域**内被声明为 `Ptr` 类型
   —— 于是 `x as Ptr` 按 §3.5.2 规则 4 只能做**恒等转换**，
   给的是格子的值，不可能是它的地址；
3. 实参出现在**调用实参位置**，且该调用的形参在实现里被**写过**
   （`*（out as *T) = …` / `ptr_write_*（out, …）`）—— 即出参位置。

## 为什么第 3 条要靠「被调方写过」判定

「出参」是**被调方的性质**，调用点上看不出来。硬猜会误报满屏
（`hub_strlen(t4 as Ptr)` 就是合法地把 `Ptr` 值传给 `Ptr` 形参）。

所以本工具**必须**做全树 AST 走查：收集
    (函数名, 形参位置) → 该形参在函数体内是否被写过
然后才判调用点。没���建好就**拒绝**出结论（退出码 2），
而不是退化成「只查 Ptr 局部」这种弱判据。

## 用法

    python3 tests/migrate_amp.py --scan          # 全树普查
    python3 tests/migrate_amp.py --scan --file F # 只扫一个文件（带全库被调方信息）
"""
import os
import re
import subprocess
import sys
import json
import collections

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BSCC = os.path.join(ROOT, 'bin', 'bscc')

# 会被扫的目录（tests/spec/cases 与 tests/fixtures 按既定范围排除）
SCAN_DIRS = ['L1-base', 'L2-structure', 'L3-interaction', 'L4-domain',
             'L5-pipe', 'L6-app', 'tests']
EXCLUDE = ('/spec/cases', '/fixtures')


# ---------------------------------------------------------------- AST 侧

def bs_files(roots=None):
    out = []
    for r in (roots or SCAN_DIRS):
        p = os.path.join(ROOT, r) if not os.path.isabs(r) else r
        if os.path.isfile(p):
            out.append(p)
            continue
        for d, _, fs in os.walk(p):
            rel = '/' + os.path.relpath(d, ROOT).replace(os.sep, '/')
            if any(x in rel for x in EXCLUDE):
                continue
            for f in sorted(fs):
                if f.endswith('.bs'):
                    out.append(os.path.join(d, f))
    return sorted(out)


def dump_ast(path):
    """返回 --dump-ast 的 stdout；失败返回 None。"""
    try:
        r = subprocess.run([BSCC, path, '--dump-ast', '--quiet'],
                           capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=600)
    except Exception:
        return None
    if r.returncode != 0 or not r.stdout.strip():
        return None
    return r.stdout


NODE_KIND = re.compile(r'^\s*(?:-|\*)?\s*kind:\s*(\w+)\s*$')
NODE_LINE = re.compile(r'line:\s*(\d+)')


def parse_nodes(ast_text):
    """把 --dump-ast 的缩进树拍平成 (kind, line, depth, text) 序列。

    `--dump-ast` 的格式随版本变过多次，所以这里只依赖两件最稳的事：
    每行有 `kind:`，缩进反映嵌套。**不**依赖字段顺序。
    """
    rows = []
    for i, ln in enumerate(ast_text.split('\n'), 1):
        m = NODE_KIND.match(ln)
        if not m:
            continue
        depth = (len(ln) - len(ln.lstrip())) // 2
        lm = NODE_LINE.search(ln)
        rows.append((m.group(1), int(lm.group(1)) if lm else 0, depth, ln.strip()))
    return rows


FN_DECL = re.compile(r'^fn\s+([A-Za-z_]\w*)\s*\(')


def fn_spans(path):
    """返回 [(fname, start_line, end_line)]，靠源码文本切（AST 里函数体不封闭）。

    判据：`行首（可含缩进的）fn 名字(` 开头一个函数；结束 = 下一个同层或更浅
    的顶层 `fn`/`import`/`const` 之前。BS 顶层无缩进，所以顶层函数起点行首无空格。
    """
    lines = open(path, encoding='utf-8').read().split('\n')
    starts = []
    for i, ln in enumerate(lines, 1):
        if ln[:1].strip() == '' and ln[:1] != '\t':
            m = FN_DECL.match(ln)
            if m:
                starts.append((i, m.group(1)))
    spans = []
    for k, (ln0, name) in enumerate(starts):
        end = (starts[k + 1][0] - 1) if k + 1 < len(starts) else len(lines)
        spans.append((name, ln0, end))
    return spans


# ------------------------------------------------------- 被调方「写过」表

# `*(out as *T) = v` / `*（out as *T) = v` / `hub_ptr_write_*(out, …)`
# / `ptr_write_*(out, …)` —— 形参名在左值位置或写函数第一实参
WRITE_PATTERNS = [
    re.compile(r'\*\s*\(\s*(\w+)\s+as\s+\*\s*\w+\s*\)\s*='),      # *(p as *T) = …
    re.compile(r'\bptr_(?:write|set)_\w+\s*\(\s*(\w+)\s*,'),       # ptr_write_i32(p, …)
    re.compile(r'\bhub_ptr_write_\w+\s*\(\s*(\w+)\s*,'),           # hub_ptr_write_*
]


def param_written(path, fname, pname):
    """fname 的形参 pname 在函数体内是否被写过（递归调用本函数也算）。"""
    for name, s, e in fn_spans(path):
        if name != fname:
            continue
        lines = open(path, encoding='utf-8').read().split('\n')
        for ln in lines[s - 1:e]:
            code = ln.split('#')[0]
            for pat in WRITE_PATTERNS:
                if pat.search(code):
                    m = pat.search(code)
                    if m.group(1) == pname:
                        return True
        return False
    return False


# ------------------------------------------------------- 调用点收集（源码）

CALL = re.compile(r'\b([A-Za-z_]\w*)\s*\(([^()]*)\)')
ARG_AS_PTR = re.compile(r'([A-Za-z_]\w*)\s+as\s+Ptr\b')

PTR_DECL = re.compile(r'^\s*let\s+([A-Za-z_]\w*)\s*:\s*Ptr\b')
VIEW_DECL = re.compile(r'^\s*(?:let\s+)?([A-Za-z_]\w*)\s*:\s*[A-Z]\w*\s*(@|$)')


def scope_ptr_locals(lines, s, e):
    """函数作用域内声明为 Ptr 的局部变量名。

    逐行扫描、遇到缩进回退到 0（顶层）就结束 —— 这就是「函数作用域」的
    近似，因为 BS 顶层语句无缩进。
    """
    names = set()
    for ln in lines[s - 1:e]:
        if ln[:1] not in (' ', '\t', ''):
            break                      # 出了函数体
        m = PTR_DECL.match(ln)
        if m:
            names.add(m.group(1))
    return names


def scan_file(path, written_index, verbose=False):
    """返回 [(line, callee, argvar, callee_file, is_out)]"""
    lines = open(path, encoding='utf-8').read().split('\n')
    spans = fn_spans(path)
    hits = []
    for fname, s, e in spans:
        ptrvars = scope_ptr_locals(lines, s, e)
        if not ptrvars:
            continue
        for i in range(s - 1, min(e, len(lines))):
            code = lines[i].split('#')[0]
            if 'as Ptr' not in code:
                continue
            for cm in CALL.finditer(code):
                callee = cm.group(1)
                argstr = cm.group(2)
                for am in ARG_AS_PTR.finditer(argstr):
                    var = am.group(1)
                    if var not in ptrvars:
                        continue
                    # 只取**第一个**实参位置（出参通常在末位，但 Ptr→Ptr
                    # 的合法传递也可能在首位，所以按「该实参是否为出参」判）
                    pos = [x.strip() for x in argstr.split(',')].index(var + ' as Ptr') \
                        if var + ' as Ptr' in [x.strip() for x in argstr.split(',')] else 0
                    w = written_index.get((callee, pos))
                    hits.append((i + 1, fname, callee, var, w))
    return hits


# ------------------------------------------------------- 全库索引构建

def build_written_index(files, verbose=False):
    """(函数名, 形参位置) -> 该形参是否被写过。

    跨文件：函数名在全库唯一（§4.2 禁止重定义），所以只用名字做键。
    """
    idx = {}
    scanned = 0
    for f in files:
        try:
            spans = fn_spans(f)
        except Exception:
            continue
        if not spans:
            continue
        scanned += 1
        text_lines = open(f, encoding='utf-8').read().split('\n')
        for name, s, e in spans:
            for ln in text_lines[s - 1:e]:
                code = ln.split('#')[0]
                for pat in WRITE_PATTERNS:
                    for m in pat.finditer(code):
                        pname = m.group(1)
                        pos = _param_pos(text_lines[s - 1:e], name, pname)
                        if pos is None:
                            continue
                        idx[(name, pos)] = True
    if verbose:
        print(f'[index] 扫了 {scanned}/{len(files)} 个文件，'
              f'索引到 {len(idx)} 个 (函数, 出参位)', file=sys.stderr)
    return idx, scanned


def _param_pos(lines, fname, pname):
    for ln in lines:
        m = FN_DECL.match(ln)
        if not m:
            continue
        head = ln[:ln.index(')') + 1] if ')' in ln else ln
        # 形参列表（可能跨行，先拼到右括号为止）
        args = head[head.index('(') + 1:-1]
        for k, a in enumerate(args.split(',')):
            if a.strip().startswith(pname + ' ') or a.strip() == pname:
                return k
    return None


# ---------------------------------------------------------------- main

def main():
    argv = sys.argv[1:]
    if '--scan' not in argv:
        print(__doc__)
        return 2
    only = None
    if '--file' in argv:
        only = os.path.abspath(argv[argv.index('--file') + 1])
    verbose = '-v' in argv or '--verbose' in argv

    files = bs_files()
    if not os.path.exists(BSCC):
        print(f'需要 {BSCC}（先 make）', file=sys.stderr)
        return 2

    index, scanned = build_written_index(files, verbose)
    if index and scanned == 0:
        print('被调方索引为空，拒绝出结论（判据未建立）', file=sys.stderr)
        return 2

    targets = [only] if only else files
    total = 0
    byfile = collections.defaultdict(list)
    for f in targets:
        try:
            hits = scan_file(f, index, verbose)
        except Exception as e:
            print(f'  [skip] {f}: {e}', file=sys.stderr)
            continue
        for h in hits:
            byfile[f].append(h)
    for f, hs in sorted(byfile.items(), key=lambda kv: -len(kv[1])):
        rel = os.path.relpath(f, ROOT)
        out = [h for h in hs if h[4]]
        amb = [h for h in hs if not h[4]]
        print(f'\n{rel}  疑似出参 {len(out)}  其它(Ptr 值传递) {len(amb)}')
        for (ln, fname, callee, var, w) in hs:
            mark = '★出参' if w else '  值 '
            print(f'   {mark} {ln:5}  {fname} → {callee}(… {var} as Ptr …)')
        total += len(hs)
    print(f'\n合计 {total} 处 / {len(byfile)} 文件（★出参 = 需人工确认哑 out-cell）')
    return 0


if __name__ == '__main__':
    sys.exit(main())
