#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bug-index.md（连字符版）生成器 —— tests/doc_index_sync.sh 的判据对象。

另一份 `bug_index.md`（下划线版）由 bug_index_gen.py 生成、带行号；本门禁读的是
连字符版，且**明令禁止行号**（行号随正文编辑腐烂，看起来却仍像对的，§297）。
此前这份索引没有生成器，停在 §300 而正文已 §384，doc_index_sync 必然真红（§385）。

用法：
    python3 tests/tools/bug_index_hyphen_gen.py      # 重新生成
    python3 tests/tools/bug_index_hyphen_gen.py --check  # 只核对（一致退出 0）
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUG = ROOT / 'bug.md'
INDEX = ROOT / 'bug-index.md'
HEAD = """# bug-index.md —— bug.md 的 § 号索引（生成物）

> **本文件由 `python3 tests/tools/bug_index_hyphen_gen.py` 生成，不要手改。**
> `tests/doc_index_sync.sh` 判它的节号集合与 `bug.md` 的 `^## §` 逐条一致，
> 且**不许含行号**（行号会腐烂，腐烂后看起来仍然是对的 —— §297）。
> 找某一节用 `grep -n "^## §N" bug.md`，永远比跳索引准。
>

| 节 | 标题 |
| --- | --- |
"""


def collect():
    text = BUG.read_text(encoding='utf-8')
    out = []
    for ln in text.splitlines():
        m = re.match(r'^## §(\d+)\s*(.*)$', ln)
        if m:
            out.append((int(m.group(1)), m.group(2).strip()))
    return out


def render(rows):
    lines = [HEAD.rstrip('\n')]
    for no, title in rows:
        title = title.replace('|', '\\|')
        lines.append('| [§%d](#§%d) | %s |' % (no, no, title))
    return '\n'.join(lines) + '\n'


def main():
    rows = collect()
    want = render(rows)
    if '--check' in sys.argv:
        got = INDEX.read_text(encoding='utf-8') if INDEX.exists() else ''
        ok = got == want
        print('index check: %s (%d sections)' % ('OK' if ok else 'STALE', len(rows)))
        return 0 if ok else 1
    INDEX.write_text(want, encoding='utf-8', newline='\n')
    print('generated %s (%d sections)' % (INDEX.name, len(rows)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
