#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
L4–L6 零引用导出函数台账（bug.md §348）。

**它量什么**：`L4-domain` / `L5-pipe` / `L6-app` / `core.bs` 里定义的每个顶层
`fn`，在整个仓库的 `.bs` 代码里**除定义行之外一次都没出现过**的（注释行不算）。
这类函数是「写了、但任何调用点都没有」——本轮修的 `gui_widget` 五个读口正是
这个形状：它们不但在模块内没人调，在整个仓库也没有调用点，而它们又恰好写成了
本语言无法调用的形状（返回 `fn(...)`），于是只留下一份坏 C，把 12 个用例拖进
JIT 失败。**「没人调用」不等于「该删」**（可能是待接线的 API），所以判据是
「基线之外**新增**的零引用函数判红」，而不是对零引用直接判红 —— 与
`tests/tools/l123_consumers.py` 同一套哲学（§152：恒红的门没人看）。

**为什么不数「同文件内没被调用」**：BS 没有 `static`，文件内自用的 helper
（如 `gui_stub_noops3`）是同文件其它函数的实现细节，不是死代码。判据必须是
「全仓零出现」——文件内 helper 会被同文件的调用点数到，不会被误报。

**引用怎么数**：
  · 逐行读，**跳过整行注释**（`#` 开头的行；`@usage`/`@description` 等元注释
    也是注释行）。★这一条是必须的：`gui_widget` 的 `@usage` 里正好写着
    `widget_row_draw(row)(w, img)`，把注释算成引用就会把死 API 洗白。
  · 按词边界 `\\bname\\b` 匹配，函数被当值用（函数指针表里 `measure: gui_stub_noops3`）
    也算引用 —— 只有「真的有人提到这个名字」才算活。

用法:
    python3 tests/tools/l46_idle.py            # 判红（基线外新增零引用 ⇒ 1）
    python3 tests/tools/l46_idle.py --report   # 只打印
    python3 tests/tools/l46_idle.py --write-baseline   # 重写基线（人工复核后）
退出码: 0 = 无新增；1 = 有基线之外的零引用函数（或基线文件缺失）。
"""
import os
import re
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                   '..', '..'))
BASELINE = os.path.join(REPO, 'tests', 'tools', 'l46_idle.baseline')

# 定义侧扫描范围（引用侧是全仓）
LAYERS = ('L4-domain', 'L5-pipe', 'L6-app')
DEF_FILES_EXTRA = ('core.bs',)

DEF_RE = re.compile(r'^fn\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(')


def all_bs_files():
    out = []
    for root, dirs, files in os.walk(REPO):
        # ★本地草稿/临时目录不算仓库源（2026-12-14）：`.scratch` / `.temp` / `tmp` 被
        #   `.gitignore` 排除，却曾被算进**引用侧** ⇒ 一份草稿副本可以替一个真死函数
        #   「作证它还活着」。实测排除后死函数 334 → 350（+16：各格式 `*_codec()` 注册入口
        #   与 `gui_backend_init`，它们此前只被 `.scratch` 里的探针调用）；这 16 条按
        #   「对外注册入口」登记进基线，与基线里既有的 17 条 `_codec` 同口径。
        dirs[:] = [d for d in dirs if d not in ('.git', '.scratch', '.temp', 'tmp')]
        for f in files:
            if f.endswith('.bs'):
                out.append(os.path.join(root, f))
    return sorted(out)


def code_lines(path):
    """产出非注释行（整行注释跳过；行尾注释保留 —— 它也可能提到名字）。"""
    try:
        with open(path, 'r', encoding='utf-8', errors='replace') as fh:
            for line in fh:
                if line.lstrip().startswith('#'):
                    continue
                yield line
    except OSError:
        return


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ''
    files = all_bs_files()

    defs = []  # (file_rel, name, lineno)
    for path in files:
        rel = os.path.relpath(path, REPO)
        # 基线键统一用正斜杠：Windows 下 relpath 出反斜杠，不归一会让基线里
        # `L4-domain/...` 的条目全部失配成「基线外新增」假红（实测 366 条假 FAIL）。
        rel_key = rel.replace(os.sep, '/')
        if not (rel.split(os.sep)[0] in LAYERS or rel_key in DEF_FILES_EXTRA):
            continue
        with open(path, 'r', encoding='utf-8', errors='replace') as fh:
            for ln, line in enumerate(fh, 1):
                if line.startswith('#'):
                    continue
                m = DEF_RE.match(line)
                if m:
                    defs.append((rel_key, m.group(1), ln))

    # 先建「名字 → 出现次数（跳过注释行，含定义行）」
    counts = {}
    for path in files:
        for line in code_lines(path):
            for m in re.finditer(r'\b[A-Za-z_][A-Za-z0-9_]*\b', line):
                n = m.group(0)
                counts[n] = counts.get(n, 0) + 1

    dead = []
    for rel, name, ln in defs:
        # 定义行本身算 1 次；同名多处定义时每次定义都被看到，故用「出现次数 <= 定义次数」
        # 作为判定（重名在 name_uniq 门里另判）。
        if counts.get(name, 0) <= 1:
            dead.append((rel, name, ln))

    dead_keys = {'%s:%s' % (rel, name) for rel, name, _ in dead}
    try:
        with open(BASELINE, 'r', encoding='utf-8') as fh:
            baseline = {line.strip() for line in fh
                        if line.strip() and not line.startswith('#')}
    except OSError:
        baseline = None

    if mode == '--write-baseline':
        with open(BASELINE, 'w', encoding='utf-8') as fh:
            fh.write('# L4–L6 零引用导出函数的既成事实基线（人工复核后重写）\n')
            fh.write('# 新增零引用函数要么接线、要么在此登记并写清为什么保留。\n')
            for key in sorted(dead_keys):
                fh.write(key + '\n')
        print('已写入基线: %s（%d 条）' % (os.path.relpath(BASELINE, REPO),
                                          len(dead_keys)))
        return 0

    if baseline is None:
        print('FAIL: 基线文件缺失 %s（先 --write-baseline 并人工复核）'
              % os.path.relpath(BASELINE, REPO))
        return 1

    new = sorted(dead_keys - baseline)
    gone = sorted(baseline - dead_keys)

    print('L4–L6 零引用台账: 定义=%d 零引用=%d 基线=%d 新增=%d 已消=%d'
          % (len(defs), len(dead_keys), len(baseline), len(new), len(gone)))
    for key in gone:
        print('  INFO 已不再零引用（可从基线摘除）: %s' % key)
    for key in new:
        print('  FAIL 新增零引用函数: %s（接线，或登记进基线并写明为什么保留）' % key)

    if mode == '--report':
        return 0
    if new:
        print('RESULT: FAIL')
        return 1
    print('RESULT: PASS')
    return 0


if __name__ == '__main__':
    sys.exit(main())