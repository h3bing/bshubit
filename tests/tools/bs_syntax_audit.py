#!/usr/bin/env python3
# ================================================================
# @title: bs_syntax_audit — BS 语法特性使用审计
# @layer: tests
# @category: test
# @description:
#   按 docs/audit_target.md 的 B 面（语法特性：三零 + 最简）做全树使用审计。
#   剥离 # 注释与 "..." 字符串后，按 token 统计：
#     - 20 个保留关键字 + 上下文 union
#     - 15 种基本类型 + Ptr32 遗留
#     - 语法特性：view / union 字段组 / typed fn 字段 / static_assert /
#       sizeof / offset_of / countof / extern / import / Args 变参
#     - 迁移期/禁用项：mut、if/while/for/enum/match、Ptr32 直调、一元 &
#   输出：生产源（core.bs + L1..L6）与测试源（tests/）分列，含 Top 文件。
#   用法：python3 tests/tools/bs_syntax_audit.py [--top N]
# @related: docs/audit_target.md, tests/syntax_surface.sh, bootcompiler/lang_spec.md
# @ai_keywords: 语法, 审计, 关键字, 三零, syntax, audit
# @usage: python3 tests/tools/bs_syntax_audit.py --top 10
# @complexity: medium
# ================================================================
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

KEYWORDS = [
    "as", "break", "const", "continue", "else", "extern", "false", "fn",
    "import", "let", "loop", "null", "return", "sizeof", "offset_of",
    "static_assert", "trap", "true", "when", "view",
]
TYPES = [
    "U8", "I8", "U16", "I16", "U32", "I32", "U64", "I64",
    "F32", "F64", "Bool", "Ptr", "string", "Args", "Void", "Ptr32",
]
LEGACY = ["mut", "if", "while", "for", "enum", "match"]
FEATURES = {
    "union 字段组": r"\bunion\b",
    "typed fn 字段": r"\bfn\s*\(",
    "static_assert": r"\bstatic_assert\s*\(",
    "sizeof": r"\bsizeof\s*\(",
    "offset_of": r"\boffset_of\s*\(",
    "countof": r"\bcountof\s*\(",
    "extern": r"\bextern\b",
    "import": r"\bimport\b",
    "Args 变参": r"\bArgs\b",
    "view": r"\bview\b",
    "as 转换": r"\bas\b",
    "loop": r"\bloop\b",
    "when": r"\bwhen\b",
    "let": r"\blet\b",
    "const": r"\bconst\b",
    "return": r"\breturn\b",
    "break": r"\bbreak\b",
    "continue": r"\bcontinue\b",
    "trap": r"\btrap\b",
    "null": r"\bnull\b",
    "true/false": r"\b(?:true|false)\b",
    "-> 返回": r"->",
    "单 &（位与/地址）": r"(?<!&)&(?!&)",
    "&& 逻辑与": r"&&",
    "Ptr32": r"\bPtr32\b",
}


def is_prod(p):
    return p == "core.bs" or p.startswith(("L1-", "L2-", "L3-", "L4-", "L5-", "L6-"))


def strip_code(text):
    """去掉 # 注释与 "..." 字符串内容，保留换行。"""
    out = []
    in_str = False
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if in_str:
            if c == "\\" and i + 1 < n:
                i += 2
                continue
            if c == '"':
                in_str = False
            if c == "\n":
                out.append("\n")
            i += 1
            continue
        if c == '"':
            in_str = True
            i += 1
            continue
        if c == "#":
            while i < n and text[i] != "\n":
                i += 1
            continue
        out.append(c)
        i += 1
    return "".join(out)


def main():
    top_n = 10
    if "--top" in sys.argv:
        i = sys.argv.index("--top")
        if i + 1 < len(sys.argv):
            top_n = int(sys.argv[i + 1])

    files = subprocess.check_output(["git", "ls-files", "*.bs"], cwd=ROOT, text=True).split()
    prod, test = [], []
    for p in files:
        (prod if is_prod(p) else test).append(p)

    # 统计：每类 token 的 {文件: 次数}
    kw = {k: {} for k in KEYWORDS}
    ty = {t: {} for t in TYPES}
    lg = {k: {} for k in LEGACY}
    ft = {k: {} for k in FEATURES}

    for p in files:
        text = strip_code(open(os.path.join(ROOT, p), encoding="utf-8", errors="replace").read())
        for k in KEYWORDS:
            c = len(re.findall(r"\b%s\b" % re.escape(k), text))
            if c:
                kw[k][p] = c
        for t in TYPES:
            c = len(re.findall(r"\b%s\b" % re.escape(t), text))
            if c:
                ty[t][p] = c
        for k in LEGACY:
            c = len(re.findall(r"\b%s\b" % re.escape(k), text))
            if c:
                lg[k][p] = c
        for k, pat in FEATURES.items():
            c = len(re.findall(pat, text))
            if c:
                ft[k][p] = c

    def total(d):
        return sum(sum(v.values()) for v in d.values())

    def subset(d, paths):
        return sum(sum(c for f, c in v.items() if f in set(paths)) for v in d.values())

    print("=== BS 语法特性使用审计（剥离注释/字符串后按 token）===")
    print(f"跟踪 .bs：{len(files)}（生产 {len(prod)} / 测试与其它 {len(test)}）")
    print()

    print("--- 关键字（20）---")
    for k in KEYWORDS:
        print(f"  {k:14} 总={total({k: kw[k]}):6}  生产={subset({k: kw[k]}, prod):6}  测试={subset({k: kw[k]}, test):6}")
    print()
    print("--- 基本类型（15 + Ptr32 遗留）---")
    for t in TYPES:
        print(f"  {t:8} 总={total({t: ty[t]}):6}  生产={subset({t: ty[t]}, prod):6}  测试={subset({t: ty[t]}, test):6}")
    print()
    print("--- 语法特性 ---")
    for k in FEATURES:
        print(f"  {k:20} 总={total({k: ft[k]}):6}  生产={subset({k: ft[k]}, prod):6}  测试={subset({k: ft[k]}, test):6}")
    print()
    print("--- 迁移期 / 禁用项（应接近 0）---")
    for k in LEGACY:
        files_hit = sorted(lg[k].items(), key=lambda x: -x[1])
        print(f"  {k:8} 总={total({k: lg[k]}):4}  文件={len(files_hit)}")
        for f, c in files_hit[:5]:
            print(f"      {c:4}  {f}")

    print()
    print(f"--- Top {top_n}：union 字段组 ---")
    for f, c in sorted(ft["union 字段组"].items(), key=lambda x: -x[1])[:top_n]:
        print(f"  {c:4}  {f}")
    print(f"--- Top {top_n}：typed fn 字段 ---")
    for f, c in sorted(ft["typed fn 字段"].items(), key=lambda x: -x[1])[:top_n]:
        print(f"  {c:4}  {f}")
    print(f"--- Top {top_n}：static_assert ---")
    for f, c in sorted(ft["static_assert"].items(), key=lambda x: -x[1])[:top_n]:
        print(f"  {c:4}  {f}")
    print(f"--- Top {top_n}：countof ---")
    for f, c in sorted(ft["countof"].items(), key=lambda x: -x[1])[:top_n]:
        print(f"  {c:4}  {f}")

    # 判据
    bad = []
    for k in ("if", "while", "for", "enum", "match"):
        if total({k: lg[k]}):
            bad.append(f"{k} 出现 {total({k: lg[k]})} 次（应为 0）")
    if total({"mut": lg["mut"]}):
        bad.append(f"mut 出现 {total({'mut': lg['mut']})} 次（应仅在注释/文档，代码里 0）")
    print()
    print("=== 判据 ===")
    if bad:
        for b in bad:
            print("  !! " + b)
    else:
        print("  OK: if/while/for/enum/match/mut 代码使用均为 0")
    print("  （Ptr32 / 单 & / typed fn / union 的合法性需人工看上下文，见报告）")


if __name__ == "__main__":
    main()
