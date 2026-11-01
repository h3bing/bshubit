#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""解析器诊断门禁：`tests/data/parser_diag/*.bs` 这 25 份反例必须被**两侧**拒绝，
且两侧诊断**逐条相同**。

## 为什么要有这道

这 25 份反例早在仓里，但 `grep -rn parser_diag` 全仓 **0 命中** —— 它们
**没有任何门禁在跑**。这正是本仓 §282/§277 反复记的那一族：「门禁存在」
与「门禁在跑」是两件事，一条不在一键路径上的判据等于没有判据。

## 它钉住的那个真缺陷（release_readiness S8.1）

`static_assert` 的 message 不是字符串字面量时，两侧发的诊断是
`... for message (E0011)` —— **圆括号**。而规范 §18.2 的消费约定是
「输出含 `[E` 前缀即失败」：于是这条诊断在工具链眼里**等于没报错**，
一次本该失败的编译被读成成功。全仓其余所有码都是 `[E码] 描述`，
它是唯一的 `(E0011)`。

## 判据（四条，缺一条就会绿得没有意义）

① 每个反例必须被 **bscc 与 bshost 两侧都拒绝**（`--check` 返回非 0）。
② 两侧的**诊断行**逐条相同（`<file>:<line>:<col>: <text>`，路径分隔符归一）。
③ 两侧诊断里都**不允许出现 `(E码)` 圆括号形状** —— 这是 S8.1 的回归判据，
   不是「E0011 这一条被特判」，而是「这条漏判形状全仓不许再出现」。
④ 每份反例抽出的诊断行**不能为 0**。

★④是拿自己的错误换来的：本文件的第一版把正则漏了 `re.M`，于是 `^` 只锚在
  整串开头、25 份各抽出 0 条诊断 —— 而「两侧都是空」当然相等，读数印出
  **25/25 一致**。判据没坏，是**读数方式**坏了，与 §205/§207 同族。

@usage: python tests/parser_diag_gate.py
@related: tests/data/parser_diag/, bootcompiler/compiler.c, L4-domain/compiler/parsercore.bs
"""
import glob
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DIAG = re.compile(r'^\s+(\S+):(\d+):(\d+): (.*)$', re.M)
# ★S8.1 的回归判据：任何「(E0011)」式圆括号形状都算红（允许 [E0011]）
PAREN_CODE = re.compile(r'\(\s*E\d{3,4}\s*\)')


def pick(name):
    """Windows 是 .exe，Linux 无后缀。"""
    for cand in (os.path.join(ROOT, 'bin', name + '.exe'),
                 os.path.join(ROOT, 'bin', name)):
        if os.path.isfile(cand):
            return cand
    return None


def run(exe, path):
    p = subprocess.run([exe, path, '--check'], capture_output=True,
                       encoding='utf-8', errors='replace')
    text = (p.stdout or '') + '\n' + (p.stderr or '')
    diags = [m.groups() for m in DIAG.finditer(text)]
    norm = [(a.replace('\\', '/'), b, c, e) for a, b, c, e in diags]
    return p.returncode, norm


def main():
    bscc, bshost = pick('bscc'), pick('bshost')
    if not bscc or not bshost:
        print('!! 缺 bin/bscc 或 bin/bshost —— 先 make && make bootstrap')
        print('RESULT: FAIL')
        return 1

    files = sorted(glob.glob(os.path.join(ROOT, 'tests/data/parser_diag/*.bs')))
    if not files:
        print('!! tests/data/parser_diag/ 下没有反例 —— 夹具被删或被挪了')
        print('RESULT: FAIL')
        return 1

    bad = 0
    for path in files:
        rel = os.path.relpath(path, ROOT).replace('\\', '/')
        rc1, d1 = run(bscc, rel)
        rc2, d2 = run(bshost, rel)
        why = []
        if rc1 == 0:
            why.append('bscc 未拒绝')
        if rc2 == 0:
            why.append('bshost 未拒绝')
        if len(d1) == 0 or len(d2) == 0:
            why.append('诊断行抽到 0 条（读数方式坏了，见文件头 ★）')
        elif d1 != d2:
            first = next((i for i, (a, b) in enumerate(zip(d1, d2)) if a != b),
                         min(len(d1), len(d2)))
            why.append('两侧诊断不同（首个差异 #%d）' % first)
        for tag, ds in (('bscc', d1), ('bshost', d2)):
            for _, ln, col, text in ds:
                if PAREN_CODE.search(text):
                    why.append('%s 发了圆括号码形状：%s:%s %s'
                               % (tag, ln, col, text[:80]))
        if why:
            bad += 1
            print('FAIL  %-44s %s' % (rel, ' | '.join(why)))
            if d1 != d2:
                for i in range(max(len(d1), len(d2))):
                    a = d1[i] if i < len(d1) else None
                    b = d2[i] if i < len(d2) else None
                    if a != b:
                        print('      │ bscc  : %s' % (a,))
                        print('      │ bshost: %s' % (b,))
        else:
            print('OK    %-44s %d 条诊断（两侧逐条相同）' % (rel, len(d1)))

    print('------------------------------')
    print('files=%d bad=%d' % (len(files), bad))
    print('RESULT: %s' % ('PASS' if bad == 0 else 'FAIL'))
    return 0 if bad == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
