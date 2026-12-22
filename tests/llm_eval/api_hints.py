#!/usr/bin/env python3
"""未定义标识符 → 最近可用 API 名的提示（模型无关的修复增强）。

数据源是 bootcompiler/runtime.bs 的 extern 名单（自动加载的那批），
加上一点点编辑距离。它只**追加提示**到修复提示里，不改编译器、不改语法。

自检: python3 tests/llm_eval/api_hints.py --selftest
"""

import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RUNTIME = os.path.join(ROOT, "bootcompiler", "runtime.bs")
EXT_RE = re.compile(r"^extern\s+fn\s+([A-Za-z_][A-Za-z0-9_]*)")
UNDEF_RE = re.compile(r"未定义的(?:函数|标识符) '([A-Za-z_][A-Za-z0-9_]*)'")


def load_names(path=RUNTIME):
    names = []
    try:
        for line in open(path, encoding="utf-8", errors="replace"):
            m = EXT_RE.match(line)
            if m:
                names.append(m.group(1))
    except OSError:
        return []
    return sorted(set(names))


def lev(a, b):
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def nearest(name, names, k=3):
    # 「同尾名」优先：ptr_add 与 hub_ptr_add 只差前缀，编辑距离会把它排远，
    # 但模型写错时最常见的正是丢掉/写错前缀。
    tail = sorted((n for n in names if n != name and (n.endswith(name) or name.endswith(n))),
                  key=lambda n: lev(name, n))
    out = tail[:k]
    limit = max(2, len(name) // 3)
    for d, n in sorted((lev(name, x), x) for x in names if x != name):
        if len(out) >= k:
            break
        if d <= limit and n not in out:
            out.append(n)
    return out[:k]


def hints(text, names):
    out = []
    for h in UNDEF_RE.findall(text or ""):
        ns = nearest(h, names)
        if ns:
            out.append("%s -> 最近可用: %s" % (h, ", ".join(ns)))
    return out


def selftest():
    names = load_names()
    bad = 0
    if not names:
        print("! runtime.bs 名单为空"); bad += 1
    if "hub_ptr_add" not in names:
        print("! 名单里应有 hub_ptr_add"); bad += 1
    if lev("kitten", "sitting") != 3:
        print("! lev(kitten,sitting) != 3"); bad += 1
    ns = nearest("ptr_add", names)
    if "hub_ptr_add" not in ns:
        print("! nearest(ptr_add) 应含 hub_ptr_add，实际 %s" % ns); bad += 1
    hs = hints("未定义的函数 'ptr_add': 全项目无此声明", names)
    if not hs or "hub_ptr_add" not in hs[0]:
        print("! hints 没给出 hub_ptr_add: %s" % hs); bad += 1
    if hints("一切正常", names):
        print("! 无错文本不该有提示"); bad += 1
    print("api_hints selftest: names=%d bad=%d" % (len(names), bad))
    return bad


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(1 if selftest() else 0)
    print("\n".join(hints(sys.stdin.read(), load_names())))
