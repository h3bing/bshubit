#!/usr/bin/env python3
"""信任边界表的读数同步（VER-04）：让 docs/trust_boundaries.md 里的
extern 清点不会腐烂。

外因很简单：runtime.bs 加一个 extern，文档里的数字就旧了，而旧数字
看起来仍然是对的（格式没坏）。所以把清点写成机器可读块，由本工具重算比对：

  python3 tests/tools/trust_inventory.py          # 比对，过期即红
  python3 tests/tools/trust_inventory.py --update # 重写文档里的块

判据：总数与逐域计数必须与 bootcompiler/runtime.bs 现算值完全一致。
"""

import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RUNTIME = os.path.join(ROOT, "bootcompiler", "runtime.bs")
DOC = os.path.join(ROOT, "docs", "trust_boundaries.md")
BEGIN = "<!-- trust-inventory:begin -->"
END = "<!-- trust-inventory:end -->"
EXTERN_RE = re.compile(r"^extern\s+fn\s+hub_([A-Za-z0-9]+)")


def counts():
    total = 0
    per = {}
    with open(RUNTIME, encoding="utf-8", errors="replace") as f:
        for line in f:
            m = EXTERN_RE.match(line)
            if not m:
                continue
            total += 1
            per[m.group(1)] = per.get(m.group(1), 0) + 1
    return total, per


def render(total, per):
    lines = [BEGIN, "extern_total=%d" % total]
    for k in sorted(per):
        lines.append("%s=%d" % (k, per[k]))
    lines.append(END)
    return "\n".join(lines)


def parse_doc(text):
    if BEGIN not in text or END not in text:
        return None
    block = text.split(BEGIN, 1)[1].split(END, 1)[0]
    vals = {}
    for line in block.splitlines():
        line = line.strip()
        if not line or "=" not in line:
            continue
        k, v = line.split("=", 1)
        vals[k.strip()] = v.strip()
    return vals


def main(argv):
    total, per = counts()
    text = open(DOC, encoding="utf-8", errors="replace").read()
    want = parse_doc(text)
    if want is None:
        print("FAIL: %s 里没有 %s ... %s 块" % (DOC, BEGIN, END))
        return 1
    if "--update" in argv:
        new = text.split(BEGIN)[0] + render(total, per) + text.split(END, 1)[1]
        open(DOC, "w", encoding="utf-8").write(new)
        print("已更新：extern_total=%d" % total)
        return 0
    bad = []
    if want.get("extern_total") != str(total):
        bad.append("extern_total: 文档=%s 现算=%d" % (want.get("extern_total"), total))
    for k in sorted(set(per) | {x for x in want if x != "extern_total"}):
        if k == "extern_total":
            continue
        doc_v = want.get(k)
        now_v = per.get(k)
        if doc_v is None:
            bad.append("文档缺 %s（现算 %d）" % (k, now_v))
        elif now_v is None:
            bad.append("文档多 %s=%s（现算没有这个域）" % (k, doc_v))
        elif doc_v != str(now_v):
            bad.append("%s: 文档=%s 现算=%d" % (k, doc_v, now_v))
    if bad:
        print("FAIL: 信任边界表的 extern 清点已过期（%d 处）：" % len(bad))
        for b in bad:
            print("  " + b)
        print("修法：python3 tests/tools/trust_inventory.py --update（然后人工看一遍 diff）")
        return 1
    print("PASS: %d 条 extern / %d 个域，与 runtime.bs 一致" % (total, len(per)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
