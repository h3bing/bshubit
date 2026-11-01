#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按 `git diff` **逐行**恢复仍缺的 `&`（bug.md §91）。

**为什么需要这一步**：`tests/recover_amp.py` 只补 `bin/bscc --check` 报
`[E1001] 不能直接转 Ptr` 的位置。而 `X as Ptr` 用作**类型化指针形参**
（`*string` / `*U8` 等）时，**cast 目标不是字面 `Ptr`，类型上仍合法** ——
所以恢复脚本**看不见它们**，实测漏掉 **232 处**，
而那 232 处正好落在 `run.sh` 失败的 19 个案所属的模块里
（`hub_x509` 118 / `hub_chain` 48 / `hub_asn1` 22 / `hub_host` 14 / tls_* / `hub_trust`）。

**判据是 `git diff`，不是正则、不是编译器**：
逐行比较「HEAD 的行」与「当前树的行」——
若当前行恰好等于「HEAD 行去掉 `&X as Ptr` 的 `&`」，就把它**还原成 HEAD 行**。
这是**逐行精确还原**，不是重新推断，所以：
- 可验证：`git diff` 里这类行会归零；
- 可回退：把该行再改回去即可。
"""
import re, subprocess, sys, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AMP = re.compile(r'&([A-Za-z_]\w*)(\s+as\s+Ptr\b)')

def head_lines(f):
    p = subprocess.run(['git', 'show', f'HEAD:{f}'], capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=ROOT)
    if p.returncode != 0:
        return None
    return p.stdout.split('\n')

def strip_amp(line):
    """把 `&x as Ptr` 还原成 `x as Ptr`（模拟我那次误删）"""
    return AMP.sub(r'\1\2', line)

def recover(f, apply=True):
    h = head_lines(f)
    if h is None:
        return 0, 0
    path = os.path.join(ROOT, f)
    if not os.path.exists(path):
        return 0, 0                      # 文件已被移走（HEAD 里有、树里没有）
    cur = open(path, encoding='utf-8').read().split('\n')
    # 计数用：HEAD 行去掉 & 后，在当前树里出现的次数
    from collections import Counter
    curcnt = Counter(cur)
    fixed = 0; lines = 0
    out = list(cur)
    for i, hl in enumerate(h):
        if '&' not in hl:
            continue
        n = len(AMP.findall(hl))
        if n == 0:
            continue
        target = strip_amp(hl)
        # 当前树里对应位置（或任意位置）是否是「去掉 & 的版本」
        if out[i] == target or curcnt.get(target, 0) > 0:
            out[i] = hl
            curcnt[target] -= 1
            fixed += n; lines += 1
    if apply and fixed:
        open(path, 'w', encoding='utf-8', newline='').write('\n'.join(out))
    return fixed, lines

if __name__ == '__main__':
    args = sys.argv[1:]
    # 参数处理曾有 bug：`--dry` 与文件名同时给出时，`args != ['--dry']`
    # 判成 apply=True，**所谓 dry-run 真的写了文件**（全仓 232 → 229 暴露了它）。
    # 现在显式剥掉标志位 —— **一个「演习」如果会真动手，就不叫演习**。
    apply = True
    if '--dry' in args:
        args = [a for a in args if a != '--dry']
        apply = False
    if args:
        tot = 0
        for f in args:
            fx, ln = recover(f, apply)
            print(f"  {f}: 恢复 {fx} 处（{ln} 行）")
            tot += fx
        print(f"合计 {tot} 处" + ('' if apply else '（dry-run）'))
    else:
        files = [l for l in subprocess.run(['git', 'diff', '--name-only', '--', '*.bs'],
                  capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=ROOT).stdout.split('\n') if l.strip()]
        tot = 0
        for f in files:
            fx, ln = recover(f, apply)
            if fx:
                print(f"  {f}: {fx} 处")
            tot += fx
        print(f"合计恢复 {tot} 处" + ('' if apply else '（dry-run）'))
