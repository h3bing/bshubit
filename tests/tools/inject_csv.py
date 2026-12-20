#!/usr/bin/env python3
"""CSV 方言门禁（tests/cases/csv_dialect.bs）的反向注入证明。

每条改动单独跑一次门禁，记录**变红的判据条数**。三种读数分开报，不混为一谈：

  红 N 条   —— 判据确实承重
  未变红    —— 这条判据在当前门禁下证明不了（**不是**「注入无效」，是「没证据」）
  超时      —— 注入把解码器弄挂了。挂死本身也是**坏**，但它**不是**「判据红」，
              两者在读数上完全不是一回事，所以必须分开记（见 bug.md §132.4 同一纪律）。

分批跑（`python3 tests/tools/inject_csv.py <idx> <total>`）是为了让每批都在
单次工具调用的超时内跑完；`total=1` 一次跑全部，约 20 秒。
"""
import subprocess
import sys
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'L4-domain/codec/document/csv.bs')
# ★键名是 **BASE** 而不是早先那个三字缩写：`tests/inject_base_sync.sh` 按**键名**发现配对
#   （`SRC`/`BASE`、`TARGET`/`BASE`、`GATE`/`GBASE`，含 2/3/4 后缀），名字不合规的那份基线
#   整件**逃在同步网外** —— 它落后时这道门照样绿（bug.md §303 查出）。
BASE = os.path.join(ROOT, 'tests/data/csv_inject_base.bs')

INJS = [
    ("分隔符写死 44（解码侧）",
     "        when c == CSV_DELIM || c == 10 || c == 13:",
     "        when c == 44 || c == 10 || c == 13:"),
    ("分隔符写死 44（编码侧探测）",
     "        when c == CSV_DELIM || c == CSV_QUOTE || c == CSV_ESCAPE || c == 10 || c == 13:",
     "        when c == 44 || c == CSV_QUOTE || c == CSV_ESCAPE || c == 10 || c == 13:"),
    ("编码行分隔符写死 0x2C",
     "            slice_wbyte(out, CSV_DELIM)",
     "            slice_wbyte(out, 0x2C)"),
    ("引号写死 34",
     "    let w: I32 = 0\n    when csv_cur() == CSV_QUOTE:",
     "    let w: I32 = 0\n    when csv_cur() == 34:"),
    ("引号字段内把换行当终止符",
     "            hub_ptr_write_u8(hub_ptr_add(buf, w), c as U8)\n            w = w + 1\n            CSV_POS = CSV_POS + 1\n        return buf",
     "            when c == 10 || c == 13:\n                break\n            hub_ptr_write_u8(hub_ptr_add(buf, w), c as U8)\n            w = w + 1\n            CSV_POS = CSV_POS + 1\n        return buf"),
    ("引号翻倍无条件（不看 escape）",
     "            when c == CSV_QUOTE && c == CSV_ESCAPE:",
     "            when c == CSV_QUOTE:"),
    ("转义那一格删掉（只认引号）",
     "            when c == CSV_ESCAPE:\n                when CSV_POS + 1 < CSV_LEN:",
     "            when c == 200:\n                when CSV_POS + 1 < CSV_LEN:"),
    ("表头开关被忽略（永远当表头）",
     "    when CSV_HEADER != 0:\n        csv_parse_row(a, cols)",
     "    csv_parse_row(a, cols)"),
    ("空 columns 也写一行",
     "        when ir_child_count(a, cols) > 0:\n            csv_write_row(out, a, cols)",
     "        csv_write_row(out, a, cols)"),
    ("编码里去掉 continue（when 落空后继续往下走）",
     "            slice_wbyte(out, CSV_ESCAPE)\n            slice_wbyte(out, c)\n            k = k + 1\n            continue\n        when c == CSV_QUOTE && CSV_QUOTE != CSV_ESCAPE:",
     "            slice_wbyte(out, CSV_ESCAPE)\n            slice_wbyte(out, c)\n        when c == CSV_QUOTE && CSV_QUOTE != CSV_ESCAPE:"),
    ("引号≠转义时不转义闭引号",
     "        when c == CSV_QUOTE && CSV_QUOTE != CSV_ESCAPE:\n            # 引号与转义不同字节时",
     "        when c == CSV_QUOTE && CSV_QUOTE == CSV_ESCAPE:\n            # 引号与转义不同字节时"),
    # 注意：**不能**拿 CO_DELIM 做这条注入（它是 0，`0 * 4` 与 `0` 同值，
    # 注入是个恒等变换，读数会永远是「未变红」而看上去像判据不承重）。
    # 换第二格 CO_QUOTE=1：`1` 与 `1 * 4` 才是真的不同。
    ("选项下标少乘 4（读错格，CO_QUOTE）",
     "    let q: I32 = hub_ptr_read_u8(hub_ptr_add(opt, CO_QUOTE * 4)) as I32",
     "    let q: I32 = hub_ptr_read_u8(hub_ptr_add(opt, CO_QUOTE)) as I32"),
    ("强制推进那格删掉（行不再保证前进）",
     "        when CSV_POS < CSV_LEN:\n            CSV_POS = CSV_POS + 1\n        return",
     "        return"),
]


def run_one(name, src, a, b):
    if a not in src:
        print('%-40s !! 模式未命中' % name)
        return 'miss'
    # §421：写盘必须 newline=''（Windows 文本模式否则会把 \n 翻成 \r\n）
    # 读写都显式 UTF-8：Windows 默认 open() 是 CP936，读 UTF-8 源/金标会 UnicodeDecodeError（2026-12-20 实测）
    with open(SRC, 'w', encoding='utf-8', newline='') as fw:
        fw.write(src.replace(a, b, 1))
    try:
        r = subprocess.run(['./bin/bshost', 'tests/cases/csv_dialect.bs', '--run'],
                           capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=25, cwd=ROOT)
    except subprocess.TimeoutExpired:
        print('%-40s !! 超时（注入把解码器弄挂死了）' % name)
        return 'hang'
    bad = [l.strip() for l in r.stdout.split('\n') if 'ok=0' in l]
    print('%-40s %s' % (name, ('红 %d 条' % len(bad)) if bad else '!! 未变红'))
    for l in bad[:2]:
        print('        ', l)
    return 'red' if bad else 'green'


def main():
    idx = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    total = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    src = open(BASE, encoding='utf-8').read()
    tally = {'red': 0, 'green': 0, 'hang': 0, 'miss': 0}
    for i, (name, a, b) in enumerate(INJS):
        if i % total != idx:
            continue
        tally[run_one(name, src, a, b)] += 1
    with open(SRC, 'w', encoding='utf-8', newline='') as fw:
        fw.write(src)
    n = tally['red'] + tally['green'] + tally['hang'] + tally['miss']
    print('\n本批：承重 %d / %d（未变红 %d，超时 %d，未命中 %d）'
          % (tally['red'], n, tally['green'], tally['hang'], tally['miss']))


if __name__ == '__main__':
    main()