#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""反向注入基线同步门禁（Python 版；`inject_base_sync.sh` 现在只是它的一层壳）。

每个 `tests/tools/inject_*.py` 都把「干净基线」放在 `tests/data/*_inject_base.bs`，
每条注入前先 `shutil.copyfile(BASE, TARGET)` 还原。**BASE 一旦落后于 TARGET，
注入脚本就不再是「改坏一处再还原」，而是「把 TARGET 回滚到旧版本」** ——
真实修复会被静默抹掉，而注入结果仍可能全绿（因为金标也是旧的）。

本仓已经发生过一次：`net_pipe.bs` 的阶段计划驱动器（plan/plan_len/plan_cur）
未同步进 `tests/data/net_pipe_inject_base.bs`，跑一次 `inject_net_sendrecv.py`
就会把整块驱动器和扩大后的 `NET_PIPE_SIZE=136` 一起还原成 120 字节的旧版。
这是「还原基线」与「被验对象」之间的**双份真相**，和 ARCH_REVIEW §3.1
「一份语言两份实现」同族：差分抓得到不一致，但没人跑差分时它永远绿。

判据：对每个脚本里声明的 (TARGET|SRC, BASE)（含 `SRC2`/`BASE2` 这类**带后缀的
第二、三份源**）与 (GATE, GBASE|GATE_BASE)（同样含 `GATE2`/`GBASE2` 这类**带后缀的
第二、三份门禁**）逐字节比较；缺文件 / 不一致都算红。

★`GATES` 字典（`inject_latex_rst.py` 那种一工具多案的形式）也纳进来：
  `GATES = {'latex': (src, base, gate, gate_base), ...}` 的四个槽按
  (src, base) 与 (gate, gate_base) 各配一对。原先 bash 版只认 `SRC*`/`GATE*`
  这几个**名字**，用字典声明的工具整支不在同步网内 —— 它落后时注入脚本
  自己会「基线不一致」拒跑（fail-safe），但**同步门禁照绿**：它数的是它认识的键。

★`BAK` 也是基件的一个别名：`inject_csv.py` 把干净基线叫 `BAK`
  （`tests/data/csv_inject_base.bs`），只认 `BASE` 的话它那对**一直不在网内** ——
  磁盘上那份基件看起来像个「孤儿」。按**可选配对**收：文件在就比、不在就 SKIP
  （多数工具的 `BAK` 是临时备份，`SRC + '.apnginj.bak'` 那种 `ev()` 求不出来会自己漏掉）。

★`tests/mutate_*.py` 也扫：它们**现在**一支都不用基件（`mutate_icon_path.py` 的
  `GATES` 是 `(源, 门禁案, 金标 .out)` 三元组，还原靠内存里的原样副本，比 cp 更安全）
  ⇒ 眼下贡献 0 对；纳进来只为将来谁改用基件时自动上网。

现有 68 对（`inject_*` 67 + `csv` 1）。

@usage: python3 tests/inject_base_sync.py
@related: tests/inject_base_sync.sh, tests/tools/inject_*.py
"""
import ast
import glob
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SUFFIXES = ("", "2", "3", "4")


def ev(node):
    """只求值字符串字面量与 os.path.join(...)，其余返回 None。

    ★`os.path.join(ROOT, 'a', 'b')` 里的 `ROOT` 是 `Name` 节点、求不出来 ——
      这里**丢掉求不出的项、把剩下的拼起来**（`ROOT` 本来就是绝对前缀，
      丢掉它只留下相对路径）。这与 `inject_base_sync.sh` 里那段内嵌 Python
      同口径；返回的相对路径由 main() 再挂到仓库根上。
      早先写成「只要有一项求不出就整条放弃」，结果 53 对只剩 4 对被认出来。
    """
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
            and node.func.attr == "join"):
        parts = [p for p in (ev(a) for a in node.args) if p is not None]
        return os.path.join(*parts) if parts else None
    return None


def collect(path):
    """返回该脚本声明的 (源, 基件) 对。"""
    tree = ast.parse(open(path, encoding='utf-8').read(), filename=path)
    vals = {}
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        for t in node.targets:
            if isinstance(t, ast.Name):
                v = ev(node.value)
                if v is not None:
                    vals[t.id] = v

    pairs = []
    # 源件按**后缀**配对：`SRC`/`BASE`、`SRC2`/`BASE2`、`TARGET2`/`BASE2`……
    # 一个注入工具可以同时改几份源（`inject_aiff.py` 是仓里第一个双源工具：
    # `.slen` 那六格钉的缺陷在 `hub_audio.bs`，不归 codec 那份管）。
    for suffix in SUFFIXES:
        target = vals.get("TARGET" + suffix) or vals.get("SRC" + suffix)
        base = vals.get("BASE" + suffix)
        if target and base:
            pairs.append((target, base, True))
        elif target and vals.get("BAK" + suffix):
            # ★`inject_csv.py` 把基件叫 `BAK`（`tests/data/csv_inject_base.bs`），
            #   只认 `BASE` 的话它那对**一直不在同步网内**。这里按「可选配对」收：
            #   文件在就比、不在就 SKIP —— 多数工具里的 `BAK` 是**临时**备份
            #   （`SRC + '.apnginj.bak'` 那种，`ev()` 求不出来会自己漏掉），
            #   真求出来又不存在的，不该冒充「基线缺失」去报红。
            pairs.append((target, vals.get("BAK" + suffix), False))
    gate = vals.get("GATE")
    gbase = vals.get("GBASE") or vals.get("GATE_BASE")
    if gate and gbase:
        pairs.append((gate, gbase, True))
    # 门禁也按后缀配对：一个工具可以拿**两支门禁**量同一处退化
    # （`inject_timed_text.py` 改的是两支 codec 共用的 `timed_text.bs`，
    #   srt 与 vtt 两案各量一半 —— 只配 `GATE` 的话 `GATE2` 就漏在同步网外）。
    for suffix in SUFFIXES[1:]:
        gate = vals.get("GATE" + suffix)
        gbase = vals.get("GBASE" + suffix) or vals.get("GATE_BASE" + suffix)
        if gate and gbase:
            pairs.append((gate, gbase, True))
    # ★字典形式：`GATES = {案名: (源, 基件, 门禁案, 门禁基件)}`。
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        if not any(isinstance(t, ast.Name) and t.id == 'GATES' for t in node.targets):
            continue
        if not isinstance(node.value, ast.Dict):
            continue
        for v in node.value.values:
            if not isinstance(v, ast.Tuple) or len(v.elts) < 4:
                continue
            quad = [ev(e) for e in v.elts[:4]]
            if quad[0] and quad[1]:
                pairs.append((quad[0], quad[1], True))
            if quad[2] and quad[3]:
                pairs.append((quad[2], quad[3], True))
    return pairs


def main():
    pairs = []
    # ★`tests/mutate_*.py` 也扫：它们**现在**一支都不用基件（靠内存里的原样还原，
    #   比 cp 更安全），所以眼下贡献 0 对；纳进来是为了将来谁改用它时自动上网。
    #   实测纳入后仍是 68 对、diff=0 —— 即「扫了但没东西」而不是「没扫」。
    scripts = (glob.glob(os.path.join(ROOT, 'tests/tools/inject_*.py'))
               + glob.glob(os.path.join(ROOT, 'tests/mutate_*.py')))
    for path in sorted(scripts):
        rel = os.path.relpath(path, ROOT)
        for target, base, must in collect(path):
            pairs.append((rel, os.path.join(ROOT, target),
                          os.path.join(ROOT, base), must))

    bad = 0
    for script, target, base, must in pairs:
        name = '%s -> %s' % (os.path.basename(script), os.path.basename(base))
        if not os.path.isfile(target):
            print('MISS  %-72s 被验对象不存在: %s' % (name, target))
            bad += 1
            continue
        if not os.path.isfile(base):
            if must:
                print('MISS  %-72s 基线不存在' % name)
                bad += 1
            else:
                print('SKIP  %-72s 可选基件不在盘上（临时备份，不是基线）' % name)
            continue
        with open(target, 'rb') as f:
            a = f.read()
        with open(base, 'rb') as f:
            b = f.read()
        if a == b:
            print('OK    %-72s' % name)
            continue
        bad += 1
        print('DIFF  %-72s（基线落后于被验对象，注入会把修复回滚）' % name)
        al, bl = a.splitlines(), b.splitlines()
        for i in range(min(len(al), len(bl))):
            if al[i] != bl[i]:
                where = '首个差异行 %d' % (i + 1)
                if al[i] == bl[i] + b'\r':
                    where += '（差的是行尾 CRLF）'
                print('      ' + where + ':')
                print('        target: %s' % al[i].decode('utf-8', 'replace')[:160])
                print('        base  : %s' % bl[i].decode('utf-8', 'replace')[:160])
                break
        else:
            print('      行数不同：target %d 行 / base %d 行' % (len(al), len(bl)))

    print('------------------------------')
    print('pairs=%d diff=%d' % (len(pairs), bad))
    print('RESULT: %s' % ('PASS' if bad == 0 else 'FAIL'))
    return 0 if bad == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
