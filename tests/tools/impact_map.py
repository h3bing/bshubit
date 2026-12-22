#!/usr/bin/env python3
"""改动 → 受影响测试案 / 门禁 的映射（VER-07 的一半：测试影响分析）。

用法:
  python3 tests/tools/impact_map.py [--run] [file ...]
  · 不给 file：取 `git status --porcelain` 的工作区改动（含未跟踪件）
  · --run：对映射出的每一案执行 `bash tests/run.sh =名字`，汇总红绿

判据（诚实部分）:
  · 每个「没映射出去」的改动都**必须**出现在 UNMAPPED 段，不许静默丢弃。
  · 映射是**保守的**（import 传递闭包），它只会多跑、不会少跑；
    唯一会少跑的是数据夹具/工具这类无静态归属的改动 —— 它们被点名。
  · 它不替代全量回归；它的用途是把「改一行跑 25 分钟」压到「改一行跑相关的几案」。
"""

import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
IMPORT_RE = re.compile(r'^\s*import\s+"([^"]+)"')
CASE_GLOB_DIRS = ["tests/cases", "tests/L1", "tests/L2", "tests/L3", "plans"]
# 参与 import 图的主源目录（tcc/ 与 .scratch/ 不算本仓源）
SRC_TOP = ["core.bs", "L1-base", "L2-structure", "L3-interaction", "L4-domain",
           "L5-pipe", "L6-app", "plans", "tests/cases", "tests/L1", "tests/L2", "tests/L3"]


def rel(p):
    return os.path.relpath(p, ROOT).replace("\\", "/")


def walk_bs(top):
    p = os.path.join(ROOT, top)
    if os.path.isfile(p):
        yield rel(p)
        return
    for d, dirs, files in os.walk(p):
        dirs[:] = sorted(x for x in dirs if x not in (".git", "out", "bin", "tmp", ".temp", ".scratch"))
        for f in sorted(files):
            if f.endswith(".bs"):
                yield rel(os.path.join(d, f))


def build_graph():
    files = []
    for t in SRC_TOP:
        files.extend(walk_bs(t))
    imports = {}
    for f in files:
        try:
            txt = open(os.path.join(ROOT, f), encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        deps = []
        for line in txt.splitlines():
            m = IMPORT_RE.match(line)
            if not m:
                continue
            imp = m.group(1).replace("\\", "/")
            for cand in (imp, os.path.normpath(os.path.join(os.path.dirname(f), imp)).replace("\\", "/")):
                if os.path.isfile(os.path.join(ROOT, cand)):
                    deps.append(cand)
                    break
            else:
                deps.append("!UNRESOLVED!" + imp)
        imports[f] = deps
    return imports


def closure(start, imports):
    seen, stack = set(), [start]
    while stack:
        cur = stack.pop()
        if cur in seen:
            continue
        seen.add(cur)
        for d in imports.get(cur, []):
            if not d.startswith("!"):
                stack.append(d)
    return seen


def case_name(src):
    return os.path.basename(src)[:-3]


def main(argv):
    do_run = "--run" in argv
    args = [a for a in argv if a != "--run"]
    if not args:
        out = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT,
                             capture_output=True, text=True).stdout
        for line in out.splitlines():
            p = line[3:].strip().strip('"')
            if " -> " in p:
                p = p.split(" -> ")[-1]
            args.append(p)
    if not args:
        print("没有改动（或不在 git 仓库里）：无事可做")
        return 0

    imports = build_graph()
    drivers = [f for f in imports if any(f.startswith(d + "/") for d in CASE_GLOB_DIRS)]
    affected, gates, unmapped = set(), set(), []

    for ch in sorted(set(a.replace("\\", "/") for a in args)):
        if not os.path.exists(os.path.join(ROOT, ch)):
            unmapped.append("%s（文件不存在：改名/删除的旧路径？）" % ch)
            continue
        base = os.path.basename(ch)
        if ch.startswith("tests/expected/") and ch.endswith(".out"):
            nm = re.sub(r"\.(windows|unix)?\.?out$", "", base)
            affected.add(nm)
            continue
        if ch.startswith(tuple(d + "/" for d in CASE_GLOB_DIRS)) and ch.endswith(".bs"):
            affected.add(case_name(ch))
            continue
        if ch.startswith("tests/data/") or ch.startswith("tests/fixtures/"):
            # 数据夹具：按**字面路径引用**归属（case 源码或 *_inject_base.bs 里写了这个名字）。
            # 映射依据是可 grep 的字符串，不是猜测；引用不到就进 UNMAPPED。
            nm = os.path.basename(ch)
            refs = []
            for d in ("tests/cases", "tests/L1", "tests/L2", "tests/L3", "tests/data", "plans"):
                p = os.path.join(ROOT, d)
                if not os.path.isdir(p):
                    continue
                for f in sorted(os.listdir(p)):
                    fp = os.path.join(p, f)
                    if not (os.path.isfile(fp) and f.endswith(".bs")):
                        continue
                    try:
                        txt = open(fp, encoding="utf-8", errors="replace").read()
                    except OSError:
                        continue
                    if nm in txt:
                        refs.append(rel(fp))
            hits = set()
            for r in refs:
                if r.startswith(tuple(d + "/" for d in CASE_GLOB_DIRS)):
                    hits.add(case_name(r))
                else:
                    # 它是 *_inject_base.bs 之类的中间件：再找引用它的 case
                    rn = os.path.basename(r)
                    for d in CASE_GLOB_DIRS:
                        p = os.path.join(ROOT, d)
                        if not os.path.isdir(p):
                            continue
                        for f in sorted(os.listdir(p)):
                            if f.endswith(".bs") and rn in open(os.path.join(p, f), encoding="utf-8", errors="replace").read():
                                hits.add(case_name(f))
            if hits:
                affected.update(hits)
            else:
                unmapped.append("%s（数据夹具：无源码字面引用，归属不可判定，跑相关域或全量）" % ch)
            continue
        if ch.startswith("tests/tools/"):
            unmapped.append("%s（测试工具：检查它的 inject_base_sync 基线与调用它的门）" % ch)
            continue
        if ch.startswith("tests/") and ch.endswith(".sh"):
            gates.add(base)
            continue
        if ch.startswith("bootcompiler/"):
            gates.update(["bshost_fixed_point.sh", "lexer_cross.sh", "parser_cross.sh",
                          "sema_cross.sh", "runtime_sync.sh", "compiler_robustness.sh"])
            continue
        if ch == "Makefile" or ch.endswith(".md") or ch.endswith(".yml") or ch.endswith(".json"):
            if ch.endswith(".md"):
                gates.update(["xref_ledger.sh", "doc_index_sync.sh"])
            else:
                unmapped.append("%s（构建/配置：无测试案归属，至少跑 make 与 ci_entry_sync.sh）" % ch)
            continue
        if ch.endswith(".bs"):
            hit = [d for d in drivers if ch in closure(d, imports)]
            for h in hit:
                affected.add(case_name(h))
            if not hit:
                unmapped.append("%s（.bs 但没有任何测试案 import 它：考虑补案或跑全量）" % ch)
            continue
        unmapped.append("%s（未知类别）" % ch)

    print("受影响测试案（%d）:" % len(affected))
    for n in sorted(affected):
        print("  " + n)
    print("建议门禁（%d）:" % len(gates))
    for g in sorted(gates):
        print("  " + g)
    print("UNMAPPED（必须人工看，%d）:" % len(unmapped))
    for u in unmapped:
        print("  " + u)

    if not do_run:
        return 0
    if not affected:
        print("--run：没有可跑的案")
        return 0
    bad = 0
    for n in sorted(affected):
        print("== run %s" % n, flush=True)
        rc = subprocess.run(["bash", "tests/run.sh", "=" + n], cwd=ROOT).returncode
        if rc != 0:
            bad += 1
    print("--run 汇总：%d 案，%d 红" % (len(affected), bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
