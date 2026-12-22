#!/usr/bin/env python3
"""汇总 run_eval.py 的 TSV 读数：每臂 compile/pass 率 + Wilson 95% 区间。

用法: python3 tests/llm_eval/summarize.py /tmp/opencode/m_full.tsv [...]
TSV 每行: task<TAB>sample<TAB>compiled<TAB>passed
"""

import math
import sys


def wilson(k, n, z=1.96):
    if n == 0:
        return 0.0, 0.0
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def main(argv):
    if not argv:
        sys.stderr.write("用法: summarize.py <tsv> [...]\n")
        return 2
    for path in argv:
        try:
            rows = [l.rstrip("\n").split("\t") for l in open(path, encoding="utf-8") if l.strip()]
        except OSError as e:
            print("%s: %s" % (path, e))
            continue
        n = len(rows)
        comp = sum(int(r[2]) for r in rows)
        pas = sum(int(r[3]) for r in rows)
        wrong = sum(1 for r in rows if int(r[2]) == 1 and int(r[3]) == 0)
        lo, hi = wilson(pas, n)
        print("%-34s n=%-3d compile=%d (%.0f%%)  pass=%d (%.0f%%, 95%%CI %.0f-%.0f%%)  silent_wrong=%d"
              % (path.split("/")[-1], n, comp, 100.0 * comp / n if n else 0,
                 pas, 100.0 * pas / n if n else 0, 100 * lo, 100 * hi, wrong))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
