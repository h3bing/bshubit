#!/usr/bin/env python3
"""BS 输出规范化（编译前，模型无关）。

规则只做**保守、可解释**的几件事：
  1. 制表符展开成 4 空格；行尾空白去掉；统一 LF。
  2. 若程序最后一个非空行是一个**纯值表达式**（字面量/变量/算术，不含函数调用），
     而它所在最近的外层函数返回类型不是 Void ⇒ 补上 `return `。
     这正是 E0017 诊断给的改法；只在「补了必然语义不变」的形状上动手。

不做的事：不猜 API、不重排代码、不修缩进层级、不改语义。

自检: python3 tests/llm_eval/normalize_bs.py --selftest
"""

import re

KEYWORDS = {"return", "let", "const", "when", "else", "loop", "break", "continue",
            "import", "extern", "fn", "view", "trap", "static_assert"}
FN_RE = re.compile(r"^fn\s+[A-Za-z0-9_]+\s*\(.*\)\s*(?:->\s*([A-Za-z0-9_]+))?\s*:")
# 纯值表达式：只有字面量/变量/算术/括号，且不含「标识符后跟 (」这种调用形状
VALUE_RE = re.compile(r"^[-+*/%&|^~() 0-9A-Za-z_.]+$")
CALL_RE = re.compile(r"[A-Za-z0-9_]\s*\(")


def _indent(line):
    return len(line) - len(line.lstrip(" "))


def normalize(text):
    lines = [ln.rstrip() for ln in text.replace("\r\n", "\n").replace("\r", "\n").replace("\t", "    ").split("\n")]
    # 最近的外层函数返回类型（按行序跟踪，只认缩进 0 的 fn 行）
    last_fn_ret = None
    for ln in lines:
        if not ln.strip():
            continue
        if ln.startswith("fn "):
            m = FN_RE.match(ln)
            last_fn_ret = (m.group(1) or "Void") if m else None
    # 找最后一个非空行
    idx = len(lines) - 1
    while idx >= 0 and not lines[idx].strip():
        idx -= 1
    if idx >= 0 and last_fn_ret not in (None, "Void"):
        ln = lines[idx].strip()
        first = ln.split()[0] if ln.split() else ""
        if (first not in KEYWORDS and VALUE_RE.match(ln) and not CALL_RE.search(ln)
                and not ln.startswith("return ")):
            lines[idx] = " " * _indent(lines[idx]) + "return " + ln
    out = "\n".join(lines)
    return out if out.endswith("\n") else out + "\n"


def selftest():
    cases = [
        # (输入, 期望)
        ("fn main() -> I32:\n    hub_print_int(1)\n    0\n", True),
        ("fn main() -> I32:\n    hub_print_int(1)\n    return 0\n", False),
        ("fn u(x: I32):\n    hub_print_int(x)\n    0\n", False),          # Void 函数不补
        ("fn main() -> I32:\n    hub_print_int(1)\n    hub_print_int(2)\n", False),  # 调用不补
        ("fn main() -> I32:\n\tlet a: I32 = 1\n\ta + 2\n", True),
    ]
    bad = 0
    for i, (src, want_changed) in enumerate(cases):
        got = normalize(src)
        changed = got != src.replace("\t", "    ")
        if want_changed and "return " not in got:
            print("! case %d: 期望补 return，实际: %r" % (i, got)); bad += 1
        if (not want_changed) and got != src.replace("\t", "    "):
            print("! case %d: 不该改却改了: %r" % (i, got)); bad += 1
    print("normalize selftest: %d 案，%d 坏" % (len(cases), bad))
    return bad


if __name__ == "__main__":
    import sys
    if "--selftest" in sys.argv:
        sys.exit(1 if selftest() else 0)
    sys.stdout.write(normalize(sys.stdin.read()))
