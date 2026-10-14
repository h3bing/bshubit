#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
L1–L3 模块的**上层消费者**台账（0.1 的机器检查）。

**它量什么**：每个 L1/L2/L3 模块，从 **L4/L5/L6 + plans/** 出发经 `import`
**传递闭包**能不能到达；到达不了的就是「闲置」。

**为什么必须算传递闭包而不是数 import 次数**：
本工具第一版只数「谁直接 import 了它」，得出「只有 1 个不可达」——
因为 `hub_set` 被 `tests/L2/test_set.bs` import，而那张文件又 import 了 `hub_map`，
`hub_map` 被 L4 用，于是工具把 `tests/` 里的引用也当成上层引用。
**结论反了**：真实情况是 18 个模块对上层完全不可达，而那 18 个**每一个都有测试**。
教训与 bug.md §152 同族：**判据的传播路径算错，整张表就是反的**。

**为什么不能对「闲置」直接判红**：那 18 个是既成事实，直接判红 = 一道永远红的门禁，
而永远红的门禁没人看（同 §152「一条记录的半截状态比没有记录更难查」）。
所以本工具把已知的闲置清单写成 `KNOWN_IDLE` 基线，
**只对「基线之外新出现的闲置」判红** —— 那才是「又长出来了」。

**复用判据集**：上层入口取 L4/L5/L6 全部 .bs + `plans/*.bs`。
`tests/` **不进**种子集 —— 测试引用不算「上层用得上」，否则每张单测都能把
一个死模块「洗白」（`hub_set` 就是这样被洗白过的）。

用法:
    python3 tests/tools/l123_consumers.py            # 打印台账 + 判红
    python3 tests/tools/l123_consumers.py --report   # 只打印，不判红
退出码: 0 = 没有新增闲置；1 = 有基线之外的闲置模块。
"""
import os
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                   '..', '..'))

LAYERS = (('L1-base', 1), ('L2-structure', 2), ('L3-interaction', 3))

# 已知的闲置模块（实测于 2026-10-14，**17 个 / 2,805 行 / 32%**）。
#   `hub_value` **不在其中**：它被 `L2-structure/hub_array.bs` import，而 `hub_array`
#   从 L4 可达 —— 第一版台账漏了这一跳（只跟「L1-L3 文件自身」没跟「同层模块的
#   文件」），得出 18 个 / 3,025 行 / 34% 这个**看起来合理但错误**的数字。
# **每一个都有独立测试**（tests/L1/test_handle.bs 之类），所以「上层没人用」
# **不等于**「可以删」——按 1.2/1.4 的三分类逐个给结论，不要批量处理。
# 新增闲置时它**必须出现在这个列表里**才能让门禁转绿，这就是本工具的全部作用。
KNOWN_IDLE = {
    'hub_command', 'hub_config', 'hub_deque', 'hub_event', 'hub_handle',
    'hub_heap', 'hub_list', 'hub_meta', 'hub_pipeline', 'hub_protocol',
    'hub_queue', 'hub_rpc', 'hub_scheduler', 'hub_set', 'hub_stack',
    'hub_statemachine', 'hub_tree',
}


def modname(path):
    return os.path.basename(path)[:-3]


def build():
    """返回 (模块表 {名: (层, 行数)}, 文件级 import 图 {文件: {L123模块名}})。"""
    mods = {}
    for d, _lv in LAYERS:
        dd = os.path.join(REPO, d)
        if not os.path.isdir(dd):
            continue
        for f in sorted(os.listdir(dd)):
            if not f.endswith('.bs'):
                continue
            p = os.path.join(dd, f)
            with open(p, encoding='utf-8', errors='replace') as fh:
                mods[modname(p)] = (d, sum(1 for _ in fh))
    l123 = set(mods)
    graph = {}
    for root, dirs, files in os.walk(REPO):
        dirs[:] = [x for x in dirs if x not in ('.git', 'tests', 'bootcompiler', 'bin')]
        for fn in files:
            if not fn.endswith('.bs'):
                continue
            p = os.path.join(root, fn)
            try:
                with open(p, encoding='utf-8', errors='replace') as fh:
                    s = fh.read()
            except OSError:
                continue
            deps = set()
            for line in s.split('\n'):
                if not line.startswith('import '):
                    continue
                q = line.find('"')
                if q < 0:
                    continue
                r = line.find('"', q + 1)
                if r < 0:
                    continue
                m = modname(line[q + 1:r])
                if m in l123:
                    deps.add(m)
            if deps:
                graph[p] = deps
    return mods, graph


def reachable_from_upper(mods, graph):
    """从 L4/L5/L6 与 plans 出发，沿 import 图求传递闭包。"""
    seed = []
    for p in graph:
        rel = os.path.relpath(p, REPO)
        if (rel.startswith('L4-') or rel.startswith('L5-')
                or rel.startswith('L6-') or rel.startswith('plans')):
            seed.append(p)
    # L123 文件自身也可能在闭包里（它们 import 同层模块），按文件级展开
    seen = set(seed)
    reach = set()
    stack = list(seed)
    while stack:
        p = stack.pop()
        for m in graph.get(p, ()):
            if m in reach:
                continue
            reach.add(m)
            for d, _lv in LAYERS:
                q = os.path.join(REPO, d, m + '.bs')
                if os.path.exists(q):
                    stack.append(q)
                    break
    return reach


def main():
    report_only = '--report' in sys.argv
    mods, graph = build()
    reach = reachable_from_upper(mods, graph)
    idle = sorted(set(mods) - reach)
    tot_lines = sum(v[1] for v in mods.values())
    idle_lines = sum(mods[m][1] for m in idle)

    print('L1–L3 模块消费者台账（种子 = L4/L5/L6 + plans，传递闭包；tests/ 不算上层）')
    print('')
    print('%-20s %-16s %6s %8s' % ('模块', '层', '行数', '上层可达'))
    print('-' * 54)
    order = {d: i for i, (d, _lv) in enumerate(LAYERS)}
    by_layer = {}
    for m, (d, n) in sorted(mods.items(), key=lambda kv: (order[kv[1][0]], -kv[1][1])):
        ok = m in reach
        by_layer.setdefault(d, [0, 0, 0])
        by_layer[d][0] += 1
        by_layer[d][1] += n
        by_layer[d][2] += 0 if ok else 1
        print('%-20s %-16s %6d %8s' % (m, d, n, '是' if ok else '★ 0'))
    print('-' * 54)
    print('合计 %d 个模块 / %d 行；上层不可达 %d 个 / %d 行（%.0f%%）'
          % (len(mods), tot_lines, len(idle), idle_lines,
             100.0 * idle_lines / tot_lines if tot_lines else 0))
    for d in sorted(by_layer):
        c, l, i = by_layer[d]
        print('  %-16s %2d 个模块 / %5d 行 / 不可达 %d' % (d, c, l, i))

    new = [m for m in idle if m not in KNOWN_IDLE]
    gone = [m for m in KNOWN_IDLE if m not in mods]
    if gone:
        print('')
        print('⚠ 基线里有 %d 个模块已不存在（应从 KNOWN_IDLE 删掉）：%s'
              % (len(gone), ' '.join(sorted(gone))))
    if report_only:
        return 0
    if new:
        print('')
        print('★ 新增闲置模块（不在 KNOWN_IDLE 基线里）%d 个：%s'
              % (len(new), ' '.join(new)))
        print('  新加一个没人用的模块会让闲置面变大 —— 要么接进上层，')
        print('  要么把它写进 KNOWN_IDLE 并在此处说明为什么现在不需要。')
        print('RESULT: FAIL')
        return 1
    print('')
    print('无新增闲置（已知闲置 %d 个 = 实测不可达 %d 个，与基线一致）'
          % (len(KNOWN_IDLE), len(idle)))
    print('RESULT: PASS')
    return 0


if __name__ == '__main__':
    sys.exit(main())