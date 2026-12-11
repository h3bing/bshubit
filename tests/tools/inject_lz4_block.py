#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
bug.md §285 反向注入：把 `L1-base/hub_lz4.bs` 块解码器 255 扩展链的**逐字节上限判**
改坏，验证 `tests/cases/lz4_bzip2_roundtrip.bs` 的 F 段判线确实承重。

为什么这一批注入必须存在：本轮修的是一条**能复现的 SIGSEGV**（token 高/低 4 位
=15 时链上累计长度不设界，加过 I32 上界变负 ⇒ 容量判与输入判**双双为假** ⇒
`ll as U64` 成为 ~1.8e19 交给 ptr_memcpy）。它在全套金标绿色下存在了很久，
缺的从来不是修复，是「谁能让它变红」。所以第 ① ② 条注入就是把两处
**原样改回修之前的样子**。

选注入的规矩（与 inject_apng.py / inject_png_depth16.py 同套）：一条只破坏一个
判据，然后看哪些格变红。★`expect == []` 是**声明式条目**：它**必须不红**，
脚本记下它。本批一条，是「过度确定」那一族：
  · `ll_inner_sign_removed`：`ll < 0` 只在**余量本身接近 I32 上界**（2GB 级
    src 与 out_cap）时才唯一生效，本批夹具造不出那一档。
⇒ 它不是「撤了没用」，是「两道守卫叠在同一判据上」。哪天容量判改了形式，
它会自己要求复核。

★反过来，第 ③ 条**写着写着被实测推翻**：我原本以为链上那道输入界也过度确定
（memcpy 前那道同错码的判据还在），跑出来是 `字面量越输入` 从 -2 DATA 变成
-3 CAP —— 错码**换了个 diagnosis**，而判据钉的就是「在哪一档拒的」。
链上判界不是 memcpy 前那道判据的重复：它把「越输入」与「越容量」分开在同一
步说清。这条记在这里，因为「以为冗余、实测承重」正是注入要抓的那类读数。

本批覆盖（★=声明式）：
  ① 字面量链回绕**原样复发**（撤逐字节上限判 + 容量/输入判改回加法形式）⇒ 崩溃；
  ② 匹配链回绕原样复发 ⇒ 默默截断当成功返回；
  ③ 撤链上输入界 ⇒ 判线漂到**另一个错码**（实测，不是冗余）；
  ④★ 撤 `ll < 0` 符号项；
  ⑤ 链上输入界改得过紧（早 256 字节毙掉合法长字面量）；
  ⑥ 链上容量界改得过紧（差一字节把「容量刚好」也毙掉）。
⑤⑥ 是**好档**那一侧的注入：只补坏档判据的话，把上限判写得过紧、把合法长
字面量一起毙掉，F 段仍会全绿 —— 这条不测就等于允许「用拒绝换安全」。

@usage: python3 tests/tools/inject_lz4_block.py
@related: tests/cases/lz4_bzip2_roundtrip.bs, L1-base/hub_lz4.bs, plans/gap_todo.bs
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'L1-base/hub_lz4.bs')
BASE = os.path.join(ROOT, 'tests/data/lz4_block_inject_base.bs')
GATE = os.path.join(ROOT, 'tests/cases/lz4_bzip2_roundtrip.bs')
GBASE = os.path.join(ROOT, 'tests/data/lz4_block_gate_base.bs')

# F 段的判线标签（金标里 `!` 开头即红）
ML_WRAP = '匹配链回绕'
LL_OVER = '字面量越输入'
RT = '长字面量往返'

INJECTIONS = [
    # ① 本轮 SIGSEGV 的原样复发：链上不设界，容量/输入判改回加法形式
    ('ll_wrap_restored_as_buggy',
     '''                ll = ll + b
                # ★链上每加一步就判一次上限，而且用**减法**形式
                # （`ll > 余量`，不是 `opos + ll > out_cap`）。累计值不设上限时
                # ll 加到越过 I32 上界就变负，于是输出越界与输入越界两道判
                # **双双为假**，`ll as U64` 成为 ~1.8e19 交给 ptr_memcpy
                # —— 一次 SIGSEGV（bug.md §285）。
                # `ll < 0` 那一项管余量本身接近 I32 上界（2GB 级 src 与 out_cap）
                # 时加法回绕：那一刻减法判据也已失效，只能直接认符号。
                when ll < 0 || ll > out_cap - opos:
                    return LZ4_ERR_CAP
                when ll > n - pos:
                    return LZ4_ERR_DATA
                when b != 255:
                    done = 1
        when ll > out_cap - opos:
            return LZ4_ERR_CAP
        when ll > n - pos:
            return LZ4_ERR_DATA''',
     '''                ll = ll + b
                when b != 255:
                    done = 1
        when opos + ll > out_cap:
            return LZ4_ERR_CAP
        when pos + ll > n:
            return LZ4_ERR_DATA''',
     ['crash']),

    # ② 匹配链同一条路：撤界后 ml 回绕成负，拷贝循环一次不跑
    ('ml_wrap_restored_as_buggy',
     '''                ml = ml + b2
                # 字面量链同款的逐字节上限判：匹配长度不设上限也会回绕成负，
                # 而负 ml 让下面那道容量判为假、拷贝循环 `j >= ml` 一次不跑
                # —— 不崩，但**默默截断输出**当成功返回，比崩更难查（§285）。
                when ml < 0 || ml > out_cap - opos:
                    return LZ4_ERR_CAP
                when b2 != 255:
                    done2 = 1
        ml = ml + 4
        when ml < 0 || ml > out_cap - opos:
            return LZ4_ERR_CAP''',
     '''                ml = ml + b2
                when b2 != 255:
                    done2 = 1
        ml = ml + 4
        when opos + ml > out_cap:
            return LZ4_ERR_CAP''',
     [ML_WRAP]),

    # ③ 撤链上的输入界：越输入的块会一路扩到撞上容量界，错码从 DATA 漂成 CAP
    ('ll_inner_data_removed',
     '''                when ll > n - pos:
                    return LZ4_ERR_DATA
                when b != 255:''',
     '''                when b != 255:''',
     [LL_OVER]),

    # ④★ 撤 `ll < 0` 符号项（2GB 级余量才唯一生效的那一项）
    ('ll_inner_sign_removed',
     '                when ll < 0 || ll > out_cap - opos:',
     '                when ll > out_cap - opos:',
     []),

    # ⑤ 输入界写得过紧：合法长字面量被提前 256 字节毙掉
    ('ll_inner_data_too_strict',
     '                when ll > n - pos:',
     '                when ll > n - pos - 256:',
     [RT]),

    # ⑥ 容量界写得过紧：连「容量刚好」也毙掉
    ('ll_inner_cap_too_strict',
     '                when ll < 0 || ll > out_cap - opos:',
     '                when ll < 0 || ll > out_cap - opos - 1:',
     [RT]),
]


def run_gate():
    try:
        r = subprocess.run(['./bin/bshost', GATE, '--run', '--quiet'], cwd=ROOT,
                           capture_output=True, timeout=600)
    except subprocess.TimeoutExpired:
        return 'kill', []
    out = (r.stdout + r.stderr).decode('utf-8', 'replace')
    if '编译错误' in out or '错误 (' in out:
        return 'compile', []
    if r.returncode < 0:
        # 崩溃是一等证据（§266），但**输出会随进程一起丢**，只能按状态记
        return 'crash', []
    red = [l.strip() for l in out.splitlines() if l.startswith('!')]
    return ('red', red) if (red or r.returncode != 0) else ('ok', red)


def main():
    cur = open(SRC, encoding='utf-8').read()
    if cur != open(BASE, encoding='utf-8').read():
        print('!! 基线不一致（%s 落后于 %s）' % (BASE, SRC))
        return 2
    if open(GATE, encoding='utf-8').read() != open(GBASE, encoding='utf-8').read():
        print('!! 门禁基线不一致')
        return 2
    st, red = run_gate()
    print('基线自检：状态=%s 红=%d' % (st, len(red)))
    if st != 'ok':
        print('!! 基线不绿：%s' % (red[:3],))
        return 2

    load = ok = bad = nomatch = declared = 0
    try:
        for name, old, new, expect in INJECTIONS:
            if cur.count(old) != 1:
                nomatch += 1
                print('  [模式未命中] %-28s 出现 %d 次' % (name, cur.count(old)))
                continue
            # §421：写盘必须 newline=''（Windows 文本模式否则会把 \n 翻成 \r\n）
            open(SRC, 'w', encoding='utf-8', newline='').write(cur.replace(old, new, 1))
            st, red = run_gate()
            open(SRC, 'w', encoding='utf-8', newline='').write(cur)
            if 'crash' in expect:
                if st == 'crash':
                    ok += 1
                    print('  [承重] %-28s 崩溃（判线连同输出一起消失）' % name)
                else:
                    bad += 1
                    print('  [该崩未崩] %-24s 状态=%s 红=%d' % (name, st, len(red)))
                load += 1
                continue
            if st in ('compile', 'kill', 'crash'):
                nomatch += 1
                print('  [%s] %-26s 红=%d' % (st, name, len(red)))
                continue
            hit = [r for r in red if any(e in r for e in expect)]
            if expect == []:
                if red:
                    bad += 1
                    print('  [声明式条目变红，请复核] %-20s %s' % (name, red[:2]))
                else:
                    declared += 1
                    print('  [声明式·过度确定] %-22s 撤守卫仍不红' % name)
                load += 1
                continue
            if not red:
                bad += 1
                print('  [未变红] %s' % name)
            elif not hit:
                bad += 1
                print('  [红了但非期望] %-22s %s' % (name, red[:2]))
            else:
                ok += 1
                print('  [承重] %-30s 红 %d 条' % (name, len(hit)))
            load += 1
    finally:
        open(SRC, 'w', encoding='utf-8', newline='').write(cur)
    print('\n注入 %d 条：承重 %d，不承重 %d，未命中 %d；声明式（过度确定）%d' %
          (load, ok, bad, nomatch, declared))
    if ok + bad + declared + nomatch != len(INJECTIONS):
        print('!! 判据力读数不完整：跑起来的 %d + 未命中 %d != 总数 %d'
              % (ok + bad + declared, nomatch, len(INJECTIONS)))
    return 0 if bad == 0 and nomatch == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
