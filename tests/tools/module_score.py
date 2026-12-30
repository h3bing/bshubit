#!/usr/bin/env python3
# ================================================================
# @title: module_score — 模块四维评分（@score）扫描/复算/校验
# @layer: tests
# @category: test
# @description:
#   扫描 .bs 模块头部的 `# @score: doc=.. fn=.. perf=.. test=.. avg=.. grade=.. trust=..`，
#   复算四维的证据（doc=头注字段数；test=tests/cases + tests/*.sh 引用；perf=基准脚本引用；
#   fn=TODO/未实现/stub 反向校验），并做格式/范围/一致性校验。
#   用法：
#     python3 tests/tools/module_score.py --report
#     python3 tests/tools/module_score.py --module L1-base/hub_text.bs
#     python3 tests/tools/module_score.py --init      # 给未评分模块批量落复算值
#     python3 tests/tools/module_score.py --refresh   # 按复算值重写非试点评分
#     python3 tests/tools/module_score.py --check     # 格式/证据 + 100% 覆盖
# @related: docs/module_score.md, tests/module_score_gate.sh
# @ai_keywords: module, score, quality, audit, 评分
# @usage: python3 tests/tools/module_score.py --report
# @complexity: medium
# ================================================================
import glob
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCAN_DIRS = ("core.bs", "L1-base", "L2-structure", "L3-interaction", "L4-domain", "L5-pipe", "L6-app")
HEADER_FIELDS = ("title", "layer", "category", "description", "related", "ai_keywords", "usage", "complexity")
GRADES = ("S", "A", "B", "C", "D")
TRUST = ("yes", "touch", "fix", "experimental")
TODO_RE = re.compile(r"\bTODO\b|未实现|待实现|\bstub\b|not implemented", re.IGNORECASE)
SCORE_RE = re.compile(r"^\s*#\s*@score:\s*(.+)$")
KV_RE = re.compile(r"(\w+)=([0-9.]+|[A-Za-z]+)")


def sh(cmd):
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True).stdout


def modules():
    out = sh(["git", "ls-files", "*.bs"]).split()
    keep = []
    for p in out:
        if p.startswith(("tests/", "attic/", "bootcompiler/", "plans/", "tmp/", ".temp/")):
            continue
        if p == "core.bs" or p.startswith(SCAN_DIRS):
            keep.append(p)
    return sorted(keep)


def read(p):
    with open(os.path.join(ROOT, p), encoding="utf-8", errors="replace") as f:
        return f.read()


def write(p, text):
    with open(os.path.join(ROOT, p), "w", encoding="utf-8") as f:
        f.write(text)


def header_lines(text):
    """文件最前的连续注释块（允许块内空行）；评分只认这一段。"""
    out = []
    started = False
    for line in text.splitlines():
        if line.startswith("#"):
            out.append(line)
            started = True
            continue
        if started and line.strip() == "":
            out.append(line)
            continue
        if started:
            break
        if line.strip() == "":
            continue
        break
    return out


def header_fields(text):
    fields = {}
    for line in header_lines(text):
        m = re.match(r"^\s*#\s*@([a-z_]+):\s*(.*)$", line)
        if m and m.group(1) != "score":
            fields[m.group(1)] = m.group(2).strip()
    return fields


def parse_score(text):
    for line in header_lines(text):
        m = SCORE_RE.match(line)
        if not m:
            continue
        kv = dict(KV_RE.findall(m.group(1)))
        return kv
    return None


def refs(path):
    """tests/cases/*.bs 与 tests/*.sh 里引用该模块的文件（相对路径）。"""
    hits = []
    for pattern in ("tests/cases/*.bs", "tests/*.sh"):
        for f in glob.glob(os.path.join(ROOT, pattern)):
            try:
                with open(f, encoding="utf-8", errors="replace") as fh:
                    if path in fh.read():
                        hits.append(os.path.relpath(f, ROOT))
            except OSError:
                pass
    return sorted(set(hits))


def neg_refs(files):
    for f in files:
        txt = read(f) if os.path.isfile(os.path.join(ROOT, f)) else ""
        if re.search(r"neg|reject|inject|mutate", txt, re.IGNORECASE):
            return True
    return False


def bench_refs(path):
    hit = []
    for f in glob.glob(os.path.join(ROOT, "tests/*.sh")):
        base = os.path.basename(f)
        if "bench" not in base and base not in ("sdf_bench.sh", "ml_serve_live.sh"):
            continue
        try:
            with open(f, encoding="utf-8", errors="replace") as fh:
                if path in fh.read():
                    hit.append(os.path.relpath(f, ROOT))
        except OSError:
            pass
    return sorted(hit)


def compute(path, text):
    fields = header_fields(text)
    doc = 0
    if len(fields) >= 4:
        doc = 4 if len(fields) >= 8 else (3 if len(fields) >= 7 else (2 if len(fields) >= 6 else 1))
    # test：专属案 > 间接引用 > 只有 scan
    r = refs(path)
    base = os.path.basename(path)[:-3] if path.endswith(".bs") else os.path.basename(path)
    # 专属案：文件名等于模块名，或模块名是测试名的一部分（hub_ir_flow.bs）；
    # `hub_` 前缀模块另有不带前缀的专属案（orc.bs / ssh_auth.bs）。
    def is_dedicated(f):
        b = os.path.basename(f)
        if b == base + ".bs" or base in b:
            return True
        return base.startswith("hub_") and b == base[4:] + ".bs"
    dedicated = [f for f in r if is_dedicated(f)]
    test = 0
    if dedicated:
        test = 4 if neg_refs(dedicated) else 3
    elif r:
        test = 2
    elif any(path in read(f) for f in ("tests/scan.sh", "tests/name_uniq.sh")):
        test = 1
    # perf
    b = bench_refs(path)
    if b:
        perf = 3
    elif "complexity" in fields:
        perf = 2
    else:
        perf = 1
    # fn (hint; self-declared in @score)
    if TODO_RE.search(text):
        fn = 2
    elif r:
        fn = 4
    else:
        fn = 3
    avg = round((doc + fn + perf + test) / 4.0, 2)
    if avg >= 3.75:
        grade = "S"
    elif avg >= 3.0:
        grade = "A"
    elif avg >= 2.0:
        grade = "B"
    elif avg >= 1.0:
        grade = "C"
    else:
        grade = "D"
    trust = {"S": "yes", "A": "yes", "B": "touch", "C": "fix", "D": "experimental"}[grade]
    return {
        "doc": doc, "fn": fn, "perf": perf, "test": test,
        "avg": avg, "grade": grade, "trust": trust,
        "refs": r, "bench": b, "fields": len(fields),
    }


def fmt_declared(kv):
    if not kv:
        return "-"
    return f"D{kv.get('doc','?')} F{kv.get('fn','?')} P{kv.get('perf','?')} T{kv.get('test','?')} {kv.get('avg','?')} {kv.get('grade','?')}"


def score_line(c):
    return (f"# @score: doc={c['doc']} fn={c['fn']} perf={c['perf']} test={c['test']} "
            f"avg={c['avg']:.2f} grade={c['grade']} trust={c['trust']}")


def insert_score(text, line):
    """把 @score 插到 @complexity 之后；没有 @complexity 就用最后一个头注字段。"""
    lines = text.splitlines()
    idx = -1
    last_field = -1
    started = False
    for i, l in enumerate(lines):
        if l.startswith("#"):
            started = True
            if re.match(r"^\s*#\s*@complexity:", l):
                idx = i
            elif re.match(r"^\s*#\s*@[a-z_]+:", l):
                last_field = i
            continue
        if started and l.strip() == "":
            continue
        if started:
            break
        if l.strip() == "":
            continue
        break
    if idx < 0:
        idx = last_field
    lines.insert(idx + 1, line)
    return "\n".join(lines) + "\n"


def cmd_init():
    mods = modules()
    added = 0
    for p in mods:
        text = read(p)
        if parse_score(text):
            continue
        c = compute(p, text)
        write(p, insert_score(text, score_line(c)))
        added += 1
    print(f"@score 初始化：新增 {added}，已有 {len(mods) - added}/{len(mods)}")
    return 0


def replace_score(text, line):
    lines = text.splitlines()
    for i, l in enumerate(lines):
        if SCORE_RE.match(l):
            lines[i] = line
            return "\n".join(lines) + "\n"
    return insert_score(text, line)


def pilot_paths():
    p = os.path.join(ROOT, "tests/data/module_score_pilot.txt")
    out = set()
    if not os.path.exists(p):
        return out
    for line in open(p, encoding="utf-8"):
        line = line.strip()
        if line and not line.startswith("#"):
            out.add(line)
    return out


def cmd_refresh():
    mods = modules()
    keep = pilot_paths()
    updated = 0
    for p in mods:
        if p in keep:
            continue
        text = read(p)
        c = compute(p, text)
        write(p, replace_score(text, score_line(c)))
        updated += 1
    print(f"@score 刷新：更新 {updated}，保留试点 {len(mods) - updated}/{len(mods)}")
    return 0


def cmd_report():
    mods = modules()
    declared_n = 0
    rows = []
    for p in mods:
        text = read(p)
        kv = parse_score(text)
        c = compute(p, text)
        if kv:
            declared_n += 1
            rows.append((p, fmt_declared(kv), c, "ok"))
        else:
            rows.append((p, "-", c, "unscored"))
    print(f"模块总数：{len(mods)}；已评分：{declared_n}；未评分：{len(mods) - declared_n}")
    print(f"{'module':48} {'declared':30} {'computed(D F P T avg grade)':30} refs")
    for p, d, c, st in rows:
        comp = f"{c['doc']} {c['fn']} {c['perf']} {c['test']} {c['avg']:.2f} {c['grade']}"
        print(f"{p:48} {d:30} {comp:30} {len(c['refs'])}")
    grades = {}
    for p, _, c, st in rows:
        kv = parse_score(read(p)) if st == "ok" else None
        g = kv["grade"] if kv else c["grade"]
        grades[g] = grades.get(g, 0) + 1
    dist = " / ".join(f"{g} {grades.get(g, 0)}" for g in ("S", "A", "B", "C", "D"))
    print(f"\n分布：{dist}")
    print("\n未评分（按 C 处理，待办队列）：")
    for p, d, c, st in rows:
        if st == "unscored":
            print("  " + p)


def cmd_module(path):
    if not os.path.isfile(os.path.join(ROOT, path)):
        print(f"!! 没有 {path}")
        return 2
    text = read(path)
    kv = parse_score(text)
    c = compute(path, text)
    print(f"{path}")
    print(f"  声明：{fmt_declared(kv)}")
    print(f"  复算：doc={c['doc']} fn={c['fn']} perf={c['perf']} test={c['test']} avg={c['avg']:.2f} grade={c['grade']} trust={c['trust']}")
    print(f"  头注字段：{c['fields']}/8；test 引用：{len(c['refs'])} 份（{', '.join(c['refs'][:3])}{'…' if len(c['refs']) > 3 else ''}）；bench：{c['bench'] or '无'}")
    return 0


def cmd_check():
    mods = modules()
    errs = []
    declared = 0
    unscored = []
    for p in mods:
        text = read(p)
        kv = parse_score(text)
        if not kv:
            unscored.append(p)
            continue
        declared += 1
        try:
            doc = int(kv.get("doc", "-1"))
            fn = int(kv.get("fn", "-1"))
            perf = int(kv.get("perf", "-1"))
            test = int(kv.get("test", "-1"))
        except ValueError:
            errs.append(f"{p}: @score 含非整数维度")
            continue
        for name, v in (("doc", doc), ("fn", fn), ("perf", perf), ("test", test)):
            if not (0 <= v <= 4):
                errs.append(f"{p}: {name}={v} 越界（0..4）")
        avg = round((doc + fn + perf + test) / 4.0, 2)
        grade = "S" if avg >= 3.75 else "A" if avg >= 3.0 else "B" if avg >= 2.0 else "C" if avg >= 1.0 else "D"
        trust = {"S": "yes", "A": "yes", "B": "touch", "C": "fix", "D": "experimental"}[grade]
        if kv.get("avg") and abs(float(kv["avg"]) - avg) > 0.011:
            errs.append(f"{p}: avg 声明 {kv['avg']} != 复算 {avg:.2f}")
        if kv.get("grade") not in GRADES or kv.get("grade") != grade:
            errs.append(f"{p}: grade 声明 {kv.get('grade')} != 复算 {grade}")
        if kv.get("trust") not in TRUST or kv.get("trust") != trust:
            errs.append(f"{p}: trust 声明 {kv.get('trust')} != 复算 {trust}")
        c = compute(p, text)
        if doc >= 4 and c["fields"] < 8:
            errs.append(f"{p}: doc={doc} 但头注只有 {c['fields']}/8 字段")
        if test >= 3 and not c["refs"]:
            errs.append(f"{p}: test={test} 但 tests/ 里没有专属引用")
        if perf >= 3 and not c["bench"]:
            errs.append(f"{p}: perf={perf} 但基准脚本里没有该模块")
        if fn >= 3 and TODO_RE.search(text):
            errs.append(f"{p}: fn={fn} 但文件里有 TODO/未实现/stub")
    if unscored:
        sample = ", ".join(unscored[:5])
        more = f" …（另 {len(unscored) - 5} 个）" if len(unscored) > 5 else ""
        errs.append(f"未评分模块 {len(unscored)} 个（基线 0）：{sample}{more}")
    print(f"已评分模块：{declared}")
    if errs:
        print("!! 评分校验失败：")
        for e in errs:
            print("   " + e)
        return 1
    print("评分格式/范围/证据一致性：OK")
    return 0


def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if args[0] == "--report":
        cmd_report()
        return 0
    if args[0] == "--module" and len(args) >= 2:
        return cmd_module(args[1])
    if args[0] == "--init":
        return cmd_init()
    if args[0] == "--refresh":
        return cmd_refresh()
    if args[0] == "--check":
        return cmd_check()
    print(f"未知参数: {args[0]}")
    return 2


if __name__ == "__main__":
    sys.exit(main())
