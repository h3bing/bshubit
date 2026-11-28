#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""runtime.bs 暴露面使用报告（runtime 瘦身的量具，不判红）。

目的
----
`bootcompiler/runtime.bs` 里的 `extern fn` 是编译器自动导入到所有 BS 编译单元的
运行时声明面。它长期只有正向门禁（runtime_sync.sh：声明 ⇒ C 定义），没有反向量具
（声明 ⇒ 被谁使用）。本工具补齐反向报告，用于后续把 runtime 收敛成薄平台原语层。

口径
----
* 默认扫描 git ls-files 中的 `*.bs / *.c / *.h / *.sh`，排除 runtime.bs 自身与
  bscc_runtime.h（实现文件自己引用自己没有意义）。`.sh` 必须纳入：仓库里有多处
  heredoc 内嵌 BS 夹具（如 heapguard_gate.sh 的 hub_set_byte），只扫 .bs/.c/.h
  会把真实调用误判为 unused。
* 对每个 extern fn 统计：
  - `direct_calls`：剥掉注释与字符串后的 `name(` 调用数；
  - `raw_hits`：原文中出现 `name` 的文件数（含字符串/注释/模板）；
  - `where`：原文命中的前若干个文件名。
* `direct_calls == 0 && raw_hits > 0` = 只出现在字符串/注释/模板，必须人工确认；
* `raw_hits == 0` = 强候选（按上下文确认后删除/下沉/白名单）。

用法
----
    python3 tests/tools/runtime_usage_report.py
    python3 tests/tools/runtime_usage_report.py --json out.json
    python3 tests/tools/runtime_usage_report.py --whitelist tests/runtime_whitelist.txt

退出码永远是 0（本工具只报告，不判红）；判红由 tests/runtime_unused_gate.sh 承担。
"""
import argparse
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RT = os.path.join(ROOT, 'bootcompiler', 'runtime.bs')
EXCLUDE = {'bootcompiler/runtime.bs', 'bootcompiler/bscc_runtime.h'}


# 一次性剥掉注释与字符串；交替顺序保证“字符串里的 # // /*”不会被误当注释，
# “注释里的引号”也不会被误当字符串。只把命中片段按原长度替换成空白/换行，
# 这样后续正则的 `\b` / 行号口径都不变。
_STRIP_RE = re.compile(
    r'''#[^\n]*|//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*' ''',
    re.S | re.X,
)


def strip_code(text):
    """剥掉 BS 的 `#` 行注释、C 的 // 与 /* */ 注释、字符串字面量；保留换行。"""
    def blank(m):
        s = m.group(0)
        return re.sub(r'[^\n]', ' ', s)
    return _STRIP_RE.sub(blank, text)


def git_files():
    out = subprocess.check_output(
        ['git', 'ls-files', '-z', '--', '*.bs', '*.c', '*.h', '*.sh'], cwd=ROOT)
    return [p.decode('utf-8') for p in out.split(b'\0') if p and p.decode('utf-8') not in EXCLUDE]


def load_whitelist(path):
    if not path:
        return {}
    p = os.path.join(ROOT, path) if not os.path.isabs(path) else path
    res = {}
    if not os.path.isfile(p):
        return res
    for line in open(p, encoding='utf-8'):
        s = line.strip()
        if not s or s.startswith('#') or s.startswith('//'):
            continue
        parts = s.split(None, 1)
        res[parts[0]] = parts[1] if len(parts) > 1 else 'whitelisted'
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--json', help='把完整报告写成 JSON 文件（相对仓库根或绝对路径）')
    ap.add_argument('--whitelist', default='tests/runtime_whitelist.txt',
                    help='白名单文件（默认 tests/runtime_whitelist.txt）')
    ap.add_argument('--baseline', default='tests/runtime_unused_baseline.txt',
                    help='已知技术债基线（默认 tests/runtime_unused_baseline.txt）')
    args = ap.parse_args()

    rt = open(RT, encoding='utf-8').read()
    names = sorted(set(re.findall(r'^extern\s+fn\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(', rt, re.M)))
    files = git_files()
    raw = {}
    clean = {}
    for rel in files:
        full = os.path.join(ROOT, rel)
        try:
            t = open(full, encoding='utf-8', errors='ignore').read()
        except OSError:
            continue
        raw[rel] = t
        clean[rel] = strip_code(t)

    # 一次扫描收集所有目标符号，避免 930 文件 × 277 函数那种 O(N*M) 正则风暴。
    word_re = re.compile(r'(?<![A-Za-z0-9_])([A-Za-z_][A-Za-z0-9_]*)(?:\s*\()?')
    name_set = set(names)
    direct = {n: 0 for n in names}
    raw_hits = {n: [] for n in names}
    for rel, t in raw.items():
        seen = set()
        for m in word_re.finditer(t):
            nm = m.group(1)
            if nm in name_set and nm not in seen:
                seen.add(nm)
                raw_hits[nm].append(rel)
    for rel, t in clean.items():
        for m in word_re.finditer(t):
            nm = m.group(1)
            # `\s*\(` 被捕获在 group(0) 尾部：没有跟左括号就是单纯出现，不是调用。
            if nm in name_set and m.group(0).endswith('('):
                direct[nm] += 1
    rows = []
    for name in names:
        rows.append({
            'name': name,
            'direct_calls': direct[name],
            'raw_files': len(raw_hits[name]),
            'where': raw_hits[name][:8],
        })

    wl = load_whitelist(args.whitelist)
    baseline = load_whitelist(args.baseline)
    template_only = [r for r in rows if r['direct_calls'] == 0 and r['raw_files'] > 0]
    unused = [r for r in rows if r['raw_files'] == 0]
    whitelisted = [r for r in unused if r['name'] in wl]
    baselined = [r for r in unused if r['name'] in baseline and r['name'] not in wl]
    novel = [r for r in unused if r['name'] not in baseline and r['name'] not in wl]

    print('runtime.bs extern fn       = %d' % len(names))
    print('扫描文件数                 = %d' % len(files))
    print('白名单条目                 = %d' % len(wl))
    print('基线条目                   = %d' % len(baseline))
    print('直接调用 > 0               = %d' % sum(1 for r in rows if r['direct_calls'] > 0))
    print('只在字符串/注释/模板        = %d' % len(template_only))
    print('完全无出现（强候选）        = %d' % len(unused))
    print('其中已在白名单              = %d' % len(whitelisted))
    print('其中已在技术债基线          = %d' % len(baselined))
    print('未登记的新增强候选          = %d' % len(novel))
    print('\n# 只在字符串/注释/模板出现（必须人工确认）')
    for r in template_only:
        print('  %-32s where=%s' % (r['name'], ', '.join(r['where'])))
    print('\n# 完全无出现（白名单=长期保留；基线=待清理技术债）')
    for r in unused:
        tag = ''
        if r['name'] in wl:
            tag = ' [白名单] ' + wl[r['name']]
        elif r['name'] in baseline:
            tag = ' [基线] ' + baseline[r['name']]
        print('  %-32s%s' % (r['name'], tag))
    if novel:
        print('\n# 未登记的新增强候选（门禁会判红）')
        for r in novel:
            print('  %s' % r['name'])

    if args.json:
        p = args.json if os.path.isabs(args.json) else os.path.join(ROOT, args.json)
        with open(p, 'w', encoding='utf-8') as f:
            json.dump({'rows': rows, 'whitelist': wl, 'baseline': baseline,
                       'novel': [r['name'] for r in novel]}, f,
                      ensure_ascii=False, indent=2)
        print('\nJSON 已写入 %s' % p)
    return 0


if __name__ == '__main__':
    sys.exit(main())
