#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""注入还原自检门禁：把「改坏一处 → 跑门禁 → 还原写回」这条链真正跑一遍。

## 为什么要有这道

`tests/tools/inject_*.py` 三十几支反向注入工具**没有任何门禁在驱动**：它们只在
有人想起来时手跑。而它们做的是**改写真实源件**这件事 —— 一旦哪一支的还原写回
写坏了（截断、半套、行尾被规范化），树里的源码就带着注入残留，而所有门禁照绿
（绿的是「改坏之后」的那份，证据已经和被测对象无关）。

本仓为此栽过：`mutate_png_dims.py` 第一版在 `open(...,'w')` 之后、`write` 之前抛
`TypeError`，把 `L4-domain/codec/image/png.bs` 写成 0 字节，而那一版的还原检查
也被一起跳过 —— 「树里的源码是半套」这件事**没有任何一处会报出来**。

所以现在每支工具的还原写回都带一条读回比对自检。**但自检自己也需要被验**：
「量具的静默通过比量具的报错更危险」（§205/§207 那一族）。一道没人跑的
自检等于没有。

## 判据（三层，缺一层就是自证）

① **前置**：注入基线必须与源件逐字节一致（复用 `inject_base_sync.collect`）。
   基线落后时「还原」本身就是把源件回滚到旧版 —— 那样跑出来的读数与还原
   自检都失去意义。工具自己也检这一条（不一致就 rc=2 拒跑）。
② **逐条**：被驱动的工具退出码必须在 {0, 1}，且输出里不得出现
   `!! 还原失败` / `!! 写回失败` / `[基线坏]`。
   ★`1` **不判红**：那是工具对「注入判据不承重/模式未命中」的结论，属于
   `run.sh` 那一层的职责。本门禁只管还原，越界判红会让两道门禁互相顶牛。
   `2`（前置不一致）、`3`（还原自检自己报错）、其它（崩溃/超时）一律红。
③ **事后**：跑完再审计一遍「源件 ≡ 基线」。跑前干净、跑后不干净 ⇒ 工具的
   还原自检**没抓住**（或有路径绕过了它）—— 这一层独立于工具自证，是外部审计。

## 默认只跑四支

四支各覆盖一种还原写回形态，约 96 秒：

    inject_render_media.py  单文件文本写回（循环内 + finally 两处）
    inject_wav.py           dict 多文件写回 + `_restore()` 兜底（finally/atexit/signal）
    inject_net_pipe_i64.py  shutil.copyfile 还原
    inject_apng.py          `_write_src()` 统一写盘入口（注入与还原共用）

`--all` 跑全部 `inject_*.py`（三十几支，每支都要跑完整门禁，十几分钟起）。

@usage: python3 tests/inject_restore_gate.py
@usage: python3 tests/inject_restore_gate.py --all
@related: tests/tools/inject_*.py, tests/inject_base_sync.py
"""
import glob
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tests'))

from inject_base_sync import collect  # noqa: E402

SUBSET = [
    ('tests/tools/inject_render_media.py', '单文件写回 + finally'),
    ('tests/tools/inject_wav.py', 'dict 多文件 + _restore 兜底'),
    ('tests/tools/inject_net_pipe_i64.py', 'copyfile 还原'),
    ('tests/tools/inject_apng.py', '_write_src 统一写盘'),
]

RED_MARKS = ('!! 还原失败', '!! 写回失败', '[基线坏]')
TIMEOUT = 1800


def build_pairs():
    """(脚本, 源件绝对路径, 基件绝对路径, 是否必需) —— 与 inject_base_sync 同口径。"""
    pairs = []
    scripts = (glob.glob(os.path.join(ROOT, 'tests/tools/inject_*.py'))
               + glob.glob(os.path.join(ROOT, 'tests/mutate_*.py')))
    for path in sorted(scripts):
        rel = os.path.relpath(path, ROOT)
        for target, base, must in collect(path):
            pairs.append((rel, os.path.join(ROOT, target),
                          os.path.join(ROOT, base), must))
    return pairs


def audit(pairs):
    """只返回不干净的那些（OK 的不占行）。"""
    bad = []
    for script, target, base, must in pairs:
        name = '%s -> %s' % (os.path.basename(script), os.path.basename(base))
        if not os.path.isfile(target):
            bad.append((name, 'MISS 被验对象不存在: %s' % target))
            continue
        if not os.path.isfile(base):
            if must:
                bad.append((name, 'MISS 基线不存在'))
            continue
        with open(target, 'rb') as f:
            a = f.read()
        with open(base, 'rb') as f:
            b = f.read()
        if a != b:
            bad.append((name, 'DIFF 源件与基线不一致（%d 字节 / %d 字节）' % (len(a), len(b))))
    return bad


def run_tool(rel):
    path = os.path.join(ROOT, rel)
    try:
        p = subprocess.run([sys.executable, path], cwd=ROOT, capture_output=True,
                           text=True, encoding='utf-8', errors='replace',
                           timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        return -1, '!! 超时（%ds）' % TIMEOUT
    return p.returncode, (p.stdout or '') + (p.stderr or '')


def judge(rc, out):
    """返回 (是否通过, 结论文本)。判据见文件头 ②。

    ★抽成独立函数是为了**让它可被反向验证**：一个只会 PASS 的判据，
    与没有判据是同一件事（§205/§207 那一族的原话）。
    """
    marks = [m for m in RED_MARKS if m in out]
    if marks:
        return False, 'FAIL（自检报错：%s）' % '、'.join(marks)
    if rc not in (0, 1):
        # 1 = 工具对「注入不承重/模式未命中」的结论，属于 run.sh 那一层，不越界判红
        return False, 'FAIL（异常退出 rc=%d）' % rc
    return True, 'PASS（rc=%d）' % rc


def main():
    run_all = '--all' in sys.argv
    if run_all:
        tools = [(os.path.relpath(p, ROOT), '') for p in
                 sorted(glob.glob(os.path.join(ROOT, 'tests/tools/inject_*.py')))]
    else:
        tools = SUBSET

    pairs = build_pairs()
    print('注入还原自检：%d 支工具，%d 对「源件/基线」' % (len(tools), len(pairs)))
    print()

    bad = 0
    pre = audit(pairs)
    print('[① 前置] 注入基线 ≡ 源件：', end='')
    if pre:
        print('不干净（%d 处）' % len(pre))
        for name, why in pre[:8]:
            print('    %-64s %s' % (name, why))
        print('  —— 树在开跑前就不干净，本轮读数无意义。先修这个，别在这儿往下走。')
        print()
        print('RESULT: FAIL')
        return 1
    print('干净')
    print()

    print('[② 逐条] 跑注入工具（只判还原，不判注入读数）')
    for rel, note in tools:
        rc, out = run_tool(rel)
        ok, verdict = judge(rc, out)
        print('  %-46s %-28s %s' % (rel.replace('tests/tools/', ''),
                                    note, verdict))
        if not ok:
            bad += 1
            for line in out.splitlines():
                if any(k in line for k in RED_MARKS) or line.startswith('!!'):
                    print('      │ %s' % line.strip()[:150])
    print()

    print('[③ 事后] 源件 ≡ 基线：', end='')
    post = audit(pairs)
    if post:
        print('不干净（%d 处）—— 跑前干净、跑后脏，说明还原自检没抓住' % len(post))
        for name, why in post[:8]:
            print('    %-64s %s' % (name, why))
        bad += 1
    else:
        print('干净')
    print()

    print('------------------------------')
    print('tools=%d bad=%d pairs=%d' % (len(tools), bad, len(pairs)))
    print('RESULT: %s' % ('PASS' if bad == 0 else 'FAIL'))
    return 0 if bad == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
