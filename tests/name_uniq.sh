#!/usr/bin/env bash
# 全库顶层函数重名检查：BS 没有命名空间，一个文件只要 import 闭包里出现两个同名顶层
# 函数，后声明的那个就把前一个遮掉 —— 于是**类型不同的同名函数会在调用点报类型错**。
# ★而类型**相同**的那一对**完全静默**：`--check` 一个字都不报，实际生效的是
#   **先 import 的那一份**，新写的那一份一次都不会被执行。bug.md §282 实测踩过：
#   新写的 `hub_deflate_stored` 被 `hub_deflate.bs` 里一个零调用者的同名旧函数遮住，
#   症状是「stored 档产出的字节与我刚写的那份不符」—— 本闸一跑就指名道姓。
#   ⇒ 2026-10-31 起本闸进 `tests/all_gates.sh` 默认集（此前它只能手动跑，所以没人跑）。
# 用法: bash tests/name_uniq.sh        # 无违规退 0，有违规退 1 并逐条指名
set -u
cd "$(dirname "$0")/.." || exit 1
python3 - <<'PY'
import os, re, sys
from collections import defaultdict

# ---- 收 .bs 源（bin/build/.git 不算）----
files = {}
for dp, dn, fn in os.walk('.'):
    dn[:] = [d for d in dn if d not in ('.git', 'bin', 'build')]
    for f in fn:
        if f.endswith('.bs'):
            p = os.path.normpath(os.path.join(dp, f))
            # ★排除 `tests/data/parser_diag/`：那一层是**故意**写坏的反例集
            #   （2026-11-01 起含 `dup_fn_same_sig.bs`，正是「同名同签名 fn」本身），
            #   它们由 `tests/parser_diag_gate.py` 负责「必须被两侧拒绝」。
            #   不排除的话本闸会把自己那条反例判红 —— 反例不是违规。
            if 'parser_diag' in p.replace('\\', '/'):
                continue
            files[p] = open(p, encoding='utf-8', errors='replace').read()

imp_re = re.compile(r'^\s*import\s+"([^"]+)"', re.M)
fn_re = re.compile(r'^fn\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(', re.M)

# ---- import 图：先按根相对解析，再按同目录相对解析（"core.bs" 这种）----
imports, unresolved = {}, []
for p, s in files.items():
    out = []
    for m in imp_re.finditer(s):
        t = m.group(1)
        hit = None
        for cand in (t, os.path.normpath(os.path.join(os.path.dirname(p), t))):
            if cand in files:
                hit = cand
                break
        if hit is None:
            unresolved.append((p, t))
        else:
            out.append(hit)
    imports[p] = out

# ---- 每个文件的顶层函数名 -> 行号 ----
fns = {}
for p, s in files.items():
    d = defaultdict(list)
    for m in fn_re.finditer(s):
        d[m.group(1)].append(s[:m.start()].count('\n') + 1)
    fns[p] = d

def closure(p, seen=None):
    if seen is None:
        seen = set()
    if p in seen:
        return seen
    seen.add(p)
    for q in imports.get(p, ()):
        closure(q, seen)
    return seen

# ---- 判据：每个文件的闭包内，同一函数名只能被一个文件声明一次 ----
# 注意判据的形状：**不是**「全库不许重名」（用例各写各的 c1/b2i 是常态，全库重名有几百处），
# 而是「同一个闭包里不许有两个声明」—— 因为遮蔽只在这时候才发生。
# ★这一格补的是 `--check` 的那半边盲区：它只在两侧**类型不同**时于调用点报类型错，
#   类型相同的一对**静默取先 import 的那份**（bug.md §282 实测）。
bad = defaultdict(list)
for p in sorted(files):
    seen = defaultdict(list)
    for q in sorted(closure(p)):
        for name, lines in fns[q].items():
            for ln in lines:
                seen[name].append((q, ln))
    for name, locs in sorted(seen.items()):
        if len(locs) > 1:
            bad[p].append((name, locs))

n_pairs = sum(len(v) for v in bad.values())
print('files=%d closures_with_dup=%d dup_pairs=%d' % (len(files), len(bad), n_pairs))
if unresolved:
    # 解析不到的 import 由 --check 那一档负责（E1005），这里只报数不判红：
    # _unimplemented/ 那一层引用着 13 个还没落地的 API，它本来就红（bug.md §78.17）。
    print('unresolved_imports=%d（不判红：由 --check 负责）' % len(unresolved))
if n_pairs:
    for p, v in sorted(bad.items(), key=lambda kv: -len(kv[1])):
        print('\n%s  (%d)' % (p, len(v)))
        for name, locs in v:
            print('   %s: %s' % (name, ', '.join('%s:%d' % (q, l) for q, l in locs)))
    print('RESULT: FAIL')
    sys.exit(1)
print('RESULT: PASS')
PY
