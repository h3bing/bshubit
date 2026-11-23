#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bug_index.md 生成器与核对器 —— bug.md 的索引（§291 遗留清单第 3 条的落地）。

**为什么存在**：bug.md 已过 2.1 万行、88 个 §条目 + 数十个中文序号大节。
账本的价值在「能查到」，检索成本一高，它就从资产变成遗迹。本工具把
「全仓缺陷账本」变成一张可再生的目录：§ 号速查 + 全部主节。

**用法**：
    python3 tests/tools/bug_index_gen.py            # 重新生成 bug_index.md
    python3 tests/tools/bug_index_gen.py --check    # 只核对：索引与 bug.md 不一致则退出码 1

**口径**：
    1. 只认行首 `^## ` 的主节（`###` 子节不入索引 —— 那是各节自己的事）。
    2. 显式 `## §N ...` 进「§ 号速查」表（N 为数字）；中文序号大节（十六、…）
       进「全部主节」表，不强行猜 § 号 —— 猜错比不索引更坏。
    3. 行号是生成时的读数，bug.md 变了索引就会过期 —— 所以有 --check，
       且 CI/门禁可以在意它。**过期即红，不许静默漂移**。

**本工具自我证伪的历史**：无。第一版就按「生成物必须可被 --check 拒绝」
设计（对 bug_index.md 任何一字节的改动都会让 --check 红），这是它唯一的承重方式。
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUG_MD = ROOT / "bug.md"
INDEX_MD = ROOT / "bug_index.md"

HEAD = """# bug_index.md —— bug.md 的目录索引（可再生）

> **本文件是生成物，不要手改。** 改了 bug.md 之后重新生成：
>
>     python3 tests/tools/bug_index_gen.py
>
> 核对（不一致退出码 1，可挂进任何门禁）：
>
>     python3 tests/tools/bug_index_gen.py --check
>
> 口径：只索引行首 `## ` 主节；显式 § 号进速查表，中文序号大节不猜 § 号。
> 行号是生成时的读数，bug.md 一变索引即过期 —— **过期即红**（--check）。

"""


def collect():
    text = BUG_MD.read_text(encoding="utf-8")
    lines = text.splitlines()
    mains = []          # (line_no, raw_title)
    sec_re = re.compile(r"^## §(\d+)\s*(.*)$")
    for i, ln in enumerate(lines, start=1):
        if ln.startswith("## "):
            mains.append((i, ln[3:].strip()))
    secs = []
    for no, title in mains:
        m = sec_re.match("## " + title)
        if m:
            secs.append((int(m.group(1)), no, m.group(2).strip()))
    return mains, secs


def cut_title(title):
    """截标题时**不许**把 `T-TOOL-GATECEIL` 这类缺口名切成残缺 token：
    xref_ledger.sh 会把残片当未定义缺口名判红（§385）。
    截点落在 token 内部时退到该 token 的起点。"""
    if len(title) <= 96:
        return title
    cut = title[:93]
    if re.search(r'T-[A-Za-z0-9-]*$', cut) and re.match(r'[A-Za-z0-9-]', title[93:94]):
        cut = cut[:re.search(r'T-[A-Za-z0-9-]*$', cut).start()]
    return cut.rstrip() + "…"


def render(mains, secs):
    out = [HEAD]
    out.append("## § 号速查（显式编号条目，%d 条）\n\n" % len(secs))
    out.append("| § | bug.md 行 | 标题 |\n|---|---|---|\n")
    for n, no, title in secs:
        title = cut_title(title)
        out.append("| §%d | %d | %s |\n" % (n, no, title))
    out.append("\n## 全部主节（`^## `，%d 条，按文件顺序）\n\n" % len(mains))
    out.append("| bug.md 行 | 标题 |\n|---|---|\n")
    for no, title in mains:
        title = cut_title(title)
        out.append("| %d | %s |\n" % (no, title))
    out.append(
        "\n---\n\n**读数**：bug.md 主节 %d 条，其中显式 § 编号 %d 条、"
        "中文序号大节 %d 条。生成的行号范围 %d–%d。\n\n> AI生成\n"
        % (len(mains), len(secs), len(mains) - len(secs),
           mains[0][0] if mains else 0, mains[-1][0] if mains else 0)
    )
    return "".join(out)


def main():
    check = "--check" in sys.argv
    mains, secs = collect()
    body = render(mains, secs)
    if check:
        if not INDEX_MD.exists():
            print("FAIL: %s 不存在 —— 先跑一次生成" % INDEX_MD.name)
            return 1
        cur = INDEX_MD.read_text(encoding="utf-8")
        if cur != body:
            print("FAIL: bug_index.md 与 bug.md 不一致（账本变了，索引过期）—— 重新生成：")
            print("    python3 tests/tools/bug_index_gen.py")
            return 1
        print("OK: bug_index.md 与 bug.md 一致（主节 %d / §条目 %d）" % (len(mains), len(secs)))
        return 0
    INDEX_MD.write_text(body, encoding="utf-8", newline="\n")
    print("written: %s（主节 %d / §条目 %d）" % (INDEX_MD.name, len(mains), len(secs)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
