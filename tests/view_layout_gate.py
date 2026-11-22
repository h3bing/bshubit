#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""view 布局门禁：规范 §7.1 的「字节级一致」从「设计上成立」变成「有门禁看着」。

## 为什么要有这道

§7.1 说三句话：**无自动 padding**、**偏移是显式的**、**大小 = 最大字段结束位置**。
在此之前这三句只有「gen_view 逐字段补 `char _padN[]`」这一个实现动作撑着 ——
实现里写着就等于成立吗？`view_type_size(ft)` 与 `c_type_size(ct)` 只要对某一个
字段类型估错一个字节，C 的落点就悄悄偏掉，而 BS 侧仍按自己的 `@偏移` 读写：
症状是**字段串位**，这类症状在读数里长得最像「别的东西坏了」。
（同族：§284 记的「同名 fn 静默覆盖」也是「编译器不说话」的一格。）

## 两层判据，各自独立算同一个数

1. **编译期**（随每次 `make bootstrap` 走）：`gen_view` 在产物 C 里为每个 view 生成
   `typedef char __bsl_<View>[(sizeof(<View>) == <total>) ? 1 : -1];`。
   一旦 C 的实际布局与 BS 算出的 `total` 不符，那个视图所在的程序**编不过**。
   ★不用 `_Static_assert`：tcc 0.9.27 不认（实测 `<string>:12: error: identifier expected`），
   而产物 C 正是交给内嵌 tcc 编的。代价是 tcc 只报 `invalid array size`、**不带 view 名**，
   定位要靠二分或临时打印 —— 这一格如实记在 `bug.md §285`。

2. **求值期**（本门禁）：`tests/data/view_layout_probe.bs` 用 `sizeof` / `offset_of`
   把四项布局逐条对一遍，**全对退出码 0、否则是失败条数**。用退出码而不是 stdout：
   Windows 上 `bshost` 的 stdout 是 UTF-16、Linux 上是 UTF-8，靠 stdout 比会变成
   平台读数（§283 记过这一格）。

3. ★**两个来源交叉**：探针里的期望值是**人按规范写的**，产物 C 里的 `total` 是
   **编译器算的**。本门禁把两边逐项对上 —— 只比一边的话，「编译器和探针一起错」会绿。

@usage: python tests/view_layout_gate.py
@related: tests/data/view_layout_probe.bs, bootcompiler/lang_spec.md §7.1,
          bootcompiler/compiler.c 的 gen_view, L4-domain/compiler/codegencore.bs 的 cg gen view
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

# ★Windows 控制台默认 GBK，打不出 ⇒ / § 等字符 → 中途 UnicodeEncodeError，
#   门禁打一半就断、退出码还是 1 —— 「门禁红」与「门禁没跑完」在判据上必须分得开。
#   与 spelling_probe 的同一处修法（同一族平台坑，见 bug.md §286 尾）。
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROBE = 'tests/data/view_layout_probe.bs'

# 人工按 §7.1 推出来的期望值（**不是**从编译器输出里抄的）：
#   VLPacked  I32@0 + I32@4                ⇒ 4+4 = 8
#   VLTight   I8@0 + I8@1 + I16@2          ⇒ 1+1+2 = 4（无对齐填充）
#   VLGap     I32@0 + I64@8                ⇒ 8+8 = 16（4..8 是空洞，不算进谁）
#   VLInner   VLPacked@0 + I32@8           ⇒ 8+4 = 12（嵌套 view 按自身大小）
#   VLUGroup  U8@0 + union@sizeof(Ptr){I32,Ptr} ⇒ 8 + max(4,8) = 16（§7.6 组内同址）
EXPECTED = {'VLPacked': 8, 'VLTight': 4, 'VLGap': 16, 'VLInner': 12, 'VLUGroup': 16}

ASSERT_RE = re.compile(
    r'typedef char __bsl_(\w+)\[\(sizeof\(\1\) == (\d+)\) \? 1 : -1\];')


def pick(name):
    for cand in (os.path.join(ROOT, 'bin', name + '.exe'),
                 os.path.join(ROOT, 'bin', name)):
        if os.path.isfile(cand):
            return cand
    return None


def run(exe, args, cwd=ROOT):
    return subprocess.run([exe] + args, cwd=cwd, capture_output=True,
                          encoding='utf-8', errors='replace')


def main():
    bscc, bshost = pick('bscc'), pick('bshost')
    if not bscc or not bshost:
        print('!! 缺 bin/bscc 或 bin/bshost —— 先 make && make bootstrap')
        print('RESULT: FAIL')
        return 1

    bad = 0
    print('probe: %s' % PROBE)
    print('期望（按 §7.1 推）: %s' % EXPECTED)
    print()

    # ① 两侧 --check：探针本身必须合法
    for tag, exe in (('bscc', bscc), ('bshost', bshost)):
        p = run(exe, [PROBE, '--check'])
        if p.returncode != 0:
            bad += 1
            print('FAIL  %-7s --check rc=%d' % (tag, p.returncode))
            for line in ((p.stdout or '') + (p.stderr or '')).splitlines()[:6]:
                if 'E0' in line or 'E1' in line:
                    print('      │ %s' % line.strip())
        else:
            print('OK    %-7s --check rc=0' % tag)

    # ② 求值期：退出码就是失败条数
    p = run(bshost, [PROBE, '--run', '--quiet'])
    if p.returncode != 0:
        bad += 1
        print('FAIL  bshost --run rc=%d ⇒ §7.1 求值有 %d 条不符'
              % (p.returncode, p.returncode))
        for line in ((p.stdout or '') + (p.stderr or '')).splitlines()[:8]:
            if line.strip():
                print('      │ %s' % line.strip()[:120])
    else:
        print('OK    bshost --run rc=0 ⇒ sizeof / offset_of 与 §7.1 条文一致')

    # ③④ 编译期断言：存在 + 与人工期望交叉
    # ★WSL→Windows 互操作（2026-11-08 定，§291）：产物必须落**仓库内相对路径**。
    #   `bscc` 是 Windows PE，`/tmp/...` 会写到宿主机 `E:\tmp\`，而 WSL 侧
    #   `os.path.isfile` 读的是 WSL `/tmp`（两个文件系统）⇒ 本门禁恒红。
    tmpdir = tempfile.mkdtemp(prefix='.gates_tmp_', dir='tests')
    cpath = os.path.join(tmpdir, 'probe.c')
    # PE 的 bscc 不认绝对 WSL 路径（`/mnt/e/...` 落到 `E:\mnt\e\...`），
    # 传**相对**路径，靠 cwd=ROOT 解析；Python 侧仍用绝对 WSL 路径读写。
    rel_cpath = os.path.relpath(cpath, ROOT)
    p = run(bscc, [PROBE, '--emit-c', rel_cpath])
    if p.returncode != 0 or not os.path.isfile(cpath):
        bad += 1
        print('FAIL  bscc --emit-c rc=%d（拿不到产物 C，编译期断言无从核对）'
              % p.returncode)
    else:
        with open(cpath, encoding='utf-8', errors='replace') as f:
            text = f.read()
        found = {m.group(1): int(m.group(2)) for m in ASSERT_RE.finditer(text)}
        for name, want in sorted(EXPECTED.items()):
            got = found.get(name)
            if got is None:
                bad += 1
                print('FAIL  %-9s 产物 C 里没有布局断言（gen_view 漏了这一支？）' % name)
            elif got != want:
                bad += 1
                print('FAIL  %-9s 断言说 total=%d，按 §7.1 应为 %d' % (name, got, want))
            else:
                print('OK    %-9s 产物断言 sizeof==%d ≡ 人工推算 %d' % (name, got, want))
        extra = set(found) - set(EXPECTED)
        if extra:
            print('      （产物里另有 %d 个 view 断言：%s）'
                  % (len(extra), ', '.join(sorted(extra)[:6])))

    # 用完即清（§291）：此前每次跑都漏一只 tests/.gates_tmp_* 残壳（probe.c），
    # gitignore 只能兜住不进库，目录本身还是越积越多 —— 清场是门禁自己的事。
    shutil.rmtree(tmpdir, ignore_errors=True)

    print()
    print('------------------------------')
    print('RESULT: %s' % ('PASS' if bad == 0 else 'FAIL'))
    return 0 if bad == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
