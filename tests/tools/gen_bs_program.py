#!/usr/bin/env python3
"""生成合法 BS 子集程序（确定性），供 tests/diff_fuzz.sh 做双编译器差分。

用法: python3 tests/tools/gen_bs_program.py <seed>
输出: 程序正文到 stdout

设计约束（故意保守）:
  · 只用两侧都稳定支持的形状：let / 赋值 / when-else / loop+break / fn / 整数算术。
  · 每个二元运算后 `& 65535`：值域有界，避开 C 侧有符号溢出的 UB，
    否则差分红了也分不清是编译器错还是未定义行为。
  · 不生成除法和取模（零除数）；不生成指针（内存布局两侧不同）。
  · 同一种子必须逐字节复现同一程序（随机源只有 seed）。
"""

import random
import sys


def gen_expr(rng, names, depth):
    """返回一个值域有界的 I32 表达式。"""
    if depth <= 0 or rng.random() < 0.30:
        if names and rng.random() < 0.6:
            return rng.choice(names)
        return str(rng.randint(0, 97))
    op = rng.choice(["+", "-", "&", "|", "^"])
    a = gen_expr(rng, names, depth - 1)
    b = gen_expr(rng, names, depth - 1)
    return "((%s %s %s) & 65535)" % (a, op, b)


def gen_program(seed):
    rng = random.Random(seed)
    a0 = rng.randint(0, 97)
    n = rng.randint(0, 6)
    k = rng.randint(0, 2000)
    body = gen_expr(rng, ["x"], 2)
    mix_threshold = rng.randint(0, 3000)
    mix_delta = rng.randint(1, 500)
    pa = gen_expr(rng, [], 1)
    pb = gen_expr(rng, [], 1)
    lines = [
        'import "core.bs"',
        "",
        "view Pair:",
        "    a: I32 @ 0",
        "    b: I32 @ 4",
        "",
        "fn mix(x: I32) -> I32:",
        "    let y: I32 = %s" % body,
        "    when y > %d:" % mix_threshold,
        "        y = y - %d" % mix_delta,
        "    return y",
        "",
        "fn bump(p: Pair, d: I32) -> I32:",
        "    p.a = p.a + d",
        "    p.b = p.b - d",
        "    return (p.a + p.b) & 65535",
        "",
        "fn pick(x: I32, y: I32) -> I32:",
        "    when x > y:",
        "        return (x - y) & 65535",
        "    else:",
        "        return (x + y) & 65535",
        "",
        "fn main() -> I32:",
        "    let a: I32 = %d" % a0,
        "    let p: Pair = Pair { a: %s, b: %s }" % (pa, pb),
        "    let i: I32 = 0",
        "    let acc: I32 = 0",
        "    loop:",
        "        when i >= %d:" % n,
        "            break",
        "        acc = (acc + pick(mix(a + i), bump(p, i))) & 65535",
        "        i = i + 1",
        "    hub_print(\"acc=\")",
        "    hub_print_int(acc)",
        "    hub_print_char(10)",
        "    hub_print_int(p.a)",
        "    hub_print_char(10)",
        "    hub_print_int(p.b)",
        "    hub_print_char(10)",
        "    when acc > %d:" % k,
        "        hub_print_int(1)",
        "    else:",
        "        hub_print_int(0)",
        "    hub_print_char(10)",
        "    return 0",
        "",
    ]
    return "\n".join(lines)


def main(argv):
    if len(argv) != 2:
        sys.stderr.write("用法: gen_bs_program.py <seed>\n")
        return 2
    seed = int(argv[1])
    sys.stdout.write(gen_program(seed))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
