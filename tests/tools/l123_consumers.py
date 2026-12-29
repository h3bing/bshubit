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
import datetime
import os
import sys

# Windows 管道默认 GBK/CP936：台账里有 ★/⚠ 等非 GBK 字符，print 会 UnicodeEncodeError
# 让工具 rc=1（门禁读成 FAIL，而台账实际是 PASS 的）。统一 UTF-8 输出。
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                   '..', '..'))

LAYERS = (('L1-base', 1), ('L2-structure', 2), ('L3-interaction', 3))

# 已知的闲置模块（2026-12-29 复核：`hub_array`/`hub_value` 补登）。
#   `hub_value` 曾被 `L2-structure/hub_array.bs` import，而 `hub_array` 从 L4 可达；
#   2026-12-29 归档 `L4-domain/database/hub_result_set.bs`（hub_array 唯一生产 importer）
#   后，`hub_array` 与 `hub_value` 都转闲置，按 infra 容器登记为「保留预览」。
# **每一个都有独立测试**（tests/L1/test_handle.bs 之类），所以「上层没人用」
# **不等于**「可以删」——按 1.2/1.4 的三分类逐个给结论，不要批量处理。
# 新增闲置时它**必须出现在这个列表里**才能让门禁转绿，这就是本工具的全部作用。
# 分类（2026-11-13 补）：把「上层没人用」拆成性质不同的几类，因为正确处置相反。
# 混在一个「不可达 N 个 / M 行」里，读数看着严重，却谁也说不清下一步该干嘛。
#   infra        基础设施库：通用运行时设施（事件 / 队列 / 定时 / 状态机 / 容器）。
#                允许暂时无生产消费者，**前提是有独立测试且契约在源码里写明**；
#                处置 = 保留，等真实需求出现再接。
#   container    容器件：倾向并入调用方或等接线。
#   integration  集成组件：把外部协议 / 集成模型落成可复用的件。**无消费者即缺陷**，
#                要么给出接入计划与目标上层，要么删除，不许无限期躺在基线里。
# 字段：(类目, 复检日期, 处置结论)。复检日期供 --audit 算「最久未复检天数」。
KNOWN_IDLE_KIND = {
    # --- infra：运行时设施 / 通用容器（允许无生产消费者，前提是有独立测试且契约写明）---
    'hub_event':        ('infra',       '2026-11-13', '保留：事件表，等 GUI/agent 真需要再接入'),
    'hub_queue':        ('infra',       '2026-11-13', '保留：优先级队列，等并发/异步需求'),
    'hub_scheduler':    ('infra',       '2026-11-13', '保留：定时任务，等 tick 驱动方出现'),
    'hub_statemachine': ('infra',       '2026-11-13', '保留：GUI 窗口表语义不同不接，见 gui_window.bs 注释'),
    'hub_deque':        ('infra',       '2026-10-14', '保留：双端队列，等需求'),
    'hub_heap':         ('infra',       '2026-10-14', '保留：堆，等需求'),
    'hub_list':         ('infra',       '2026-10-14', '保留：链表，等需求'),
    'hub_stack':        ('infra',       '2026-10-14', '保留：栈，等需求'),
    'hub_tree':         ('infra',       '2026-10-14', '保留：树，等需求'),
    'hub_handle':       ('infra',       '2026-10-14', '保留：句柄表，等需求'),
    'hub_array':        ('infra',       '2026-12-29', '保留：通用数组；原唯一生产 importer hub_result_set 已归档，转预览'),
    'hub_value':        ('infra',       '2026-12-29', '保留：通用值容器；随 hub_array 一起转预览（hub_array import 它）'),
    'hub_meta':         ('infra',       '2026-10-14', '保留：元信息，等需求'),
    # 更正归类（2026-11-13）：hub_config 是 KV 容器不是协议件。此前按名字归 integration 是错的；
    # bs_agent.bs:ag_load_config 直接用 json.bs 解析到局部变量，不需要通用 KV 容器 —— 无消费者的
    # 原因成立，不是缺陷。分类错会让「5 个欠接入计划」这个读数失真。
    'hub_config':       ('infra',       '2026-11-13', '更正归类：KV 容器，非集成协议件；agent 用 json.bs 直接解析，不需要通用容器'),
    # --- container：建在上层容器之上的语义层 ---
    'hub_set':          ('container',   '2026-11-13', '保留：不是 hub_map 的重复 —— 内嵌 HubMap 之上做 union/intersect/diff/subset，hub_map 无集合运算'),
    # --- integration：无消费者即缺陷，必须给出接入目标或删除结论 ---
    'hub_rpc':          ('integration', '2026-11-13', '接 acp.bs：ACP 有 REQUEST/RESPONSE/CANCEL 三态却无待决调用表（acp.bs:168 只设 correlation_id，无人配对）；hub_jsonrpc 是 HTTP 帧编解码，不是重复实现'),
    'hub_command':      ('integration', '2026-11-13', '保留且不并入 agent_tool：AgentTool 带 risk/approval/input_schema 属模型工具目录，hub_command 是纯名分发；接入目标上层待定'),
    'hub_pipeline':     ('integration', '2026-11-13', '建议删除或并入 hub_command：职能与 hub_command_pipe（hub_command.bs:166）自带的中间件链重叠，本件仅 84 行'),
}
KNOWN_IDLE = set(KNOWN_IDLE_KIND)

# 复检阈值：超过这么多天没复检就 WARN，**不判红** —— 永远红的门禁没人看（bug.md §152）。
AUDIT_STALE_DAYS = 60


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


def audit_report(idle, verbose):
    """分类台账复检。返回要打印的行。超期只 WARN，不判红（bug.md §152）。"""
    today = datetime.date.today()
    kinds = {}
    for m in sorted(idle):
        kind, d, verdict = KNOWN_IDLE_KIND.get(m, ('unknown', '?', '未登记'))
        kinds.setdefault(kind, []).append((m, d, verdict))
    label = {'infra': '基础设施库', 'container': '容器件',
             'integration': '集成组件', 'unknown': '未登记'}
    lines = []
    oldest = None
    oldest_mod = None
    for k in ('infra', 'container', 'integration', 'unknown'):
        if k not in kinds:
            continue
        items = kinds[k]
        for m, d, _v in items:
            if not d or d == '?':
                continue
            try:
                dd = datetime.date.fromisoformat(d)
            except ValueError:
                continue
            if oldest is None or dd < oldest:
                oldest = dd
                oldest_mod = m
        if verbose:
            lines.append('')
            lines.append('[%s] %s：%d 个' % (k, label.get(k, k), len(items)))
            for m, d, verdict in sorted(items):
                lines.append('  %-18s 复检 %-10s %s' % (m, d, verdict))
    head_parts = []
    for k in ('infra', 'container', 'integration', 'unknown'):
        if k in kinds:
            head_parts.append('%s %d' % (k, len(kinds[k])))
    head = '豁免台账：' + ' / '.join(head_parts)
    if oldest is not None:
        age = (today - oldest).days
        head += '；最久未复检 %d 天（%s，%s）' % (age, oldest.isoformat(), oldest_mod)
        if age > AUDIT_STALE_DAYS:
            head += '  ⚠ 超期 >%d 天，请复检' % AUDIT_STALE_DAYS
    lines.insert(0, head)
    return lines


def main():
    report_only = '--report' in sys.argv
    do_audit = '--audit' in sys.argv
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

    for ln in audit_report(idle, do_audit):
        print(ln)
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