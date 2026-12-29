#!/usr/bin/env python3
# ================================================================
# @title: mut 迁移别名扫描 — 生产源不得再依赖无操作别名
# @description:
#   规范 §3.1/§4.0/附录 A 记录：迁移期内编译器仍接受 `mut` 与 `let mut`
#   作为无操作别名，并计划 v0.2.0 移除。本工具扫生产 .bs（排除 tests/），
#   把注释与字符串字面量里的说明文字剔除后，找真正的 `let mut` / `x: mut T`
#   / 参数后缀 `mut` 用法。命中即说明仓库自己还在依赖这个别名，
#   移除它之前必须先清干净（否则“移除”会当场编译失败）。
# @usage: python3 tests/tools/mut_scan.py
# @complexity: small
# ================================================================
import re
import subprocess
import sys


def strip_code(line: str) -> str:
    """去掉 # 注释与 "..." 字符串内容，只留代码骨架。"""
    out = []
    in_str = False
    i = 0
    while i < len(line):
        c = line[i]
        if c == '"' and (i == 0 or line[i - 1] != '\\'):
            in_str = not in_str
            out.append(' ')
        elif c == '#' and not in_str:
            break
        elif in_str:
            out.append(' ')
        else:
            out.append(c)
        i += 1
    return ''.join(out)


def main() -> int:
    try:
        files = subprocess.check_output(['git', 'ls-files', '*.bs'], text=True).split()
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f'!! 无法枚举 git 跟踪的 .bs：{exc}')
        return 2

    pat = re.compile(r'\blet\s+mut\b|\bmut\s+[A-Za-z_]|\)\s*:\s*mut\b')
    hits = []
    for f in files:
        if f.startswith('tests/'):
            continue
        try:
            with open(f, encoding='utf-8', errors='replace') as fh:
                for n, line in enumerate(fh, 1):
                    if pat.search(strip_code(line)):
                        hits.append(f'{f}:{n}: {line.rstrip()}')
        except OSError as exc:
            print(f'!! 读不了 {f}：{exc}')
            return 2

    if hits:
        print('!! 生产源里仍有 mut 迁移别名用法（计划 v0.2.0 移除）：')
        for h in hits[:20]:
            print('   ' + h)
        if len(hits) > 20:
            print(f'   … 另有 {len(hits) - 20} 处')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
