#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""找出 .bs 全仓调用、但 runtime.bs 既无声明也无本地定义的 hub_* 名字。"""
import re, os, sys
from pathlib import Path

ROOT = Path('.').resolve()
RT = ROOT / 'bootcompiler' / 'runtime.bs'
rt = RT.read_text(encoding='utf-8')
declared = set(m.group(1) for m in re.finditer(r'^extern fn (\w+)', rt, re.M))

# 本地定义（全仓任何 .bs 的 fn）也算「有出处」
defined = set()
bs_files = [p for p in ROOT.rglob('*.bs') if '.git' not in str(p) and 'tcc' not in str(p)]
for p in bs_files:
    try:
        s = p.read_text(encoding='utf-8', errors='replace')
    except Exception:
        continue
    defined.update(m.group(1) for m in re.finditer(r'^\s*fn (\w+)\s*\(', s, re.M))

missing = {}
for p in bs_files:
    try:
        s = p.read_text(encoding='utf-8', errors='replace')
    except Exception:
        continue
    for m in re.finditer(r'\b(hub_[a-z0-9_]+)\s*\(', s):
        n = m.group(1)
        if n in declared or n in defined:
            continue
        missing.setdefault(n, []).append(str(p.relative_to(ROOT)))

for n in sorted(missing):
    print('%-28s %s' % (n, ' '.join(sorted(set(missing[n]))[:3])))
print('total missing = %d' % len(missing))