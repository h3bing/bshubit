#!/usr/bin/env python3
# ================================================================
# @title: mutate_b64_neg — base64 解码器四条判据的突变取证
# @layer: tests
# @category: fixture
# @description: 对 `base64_decode` / `b64_val` / `base64_decode_entry` 的四条判据下刀，
#   每刀跑一次 `bin/bshost tests/cases/b64_neg.bs --run --quiet`，记下**哪一格红**。
#   与 `mutate_png_dims.py` / `mutate_image_cap.py` 不重叠：那两组在图像侧，
#   这一组在字节转换侧（bug.md §74）。
#   跑法：`python3 tests/mutate_b64_neg.py`（前台串行跑，中途不要 kill：SIGTERM 会跳过还原）。
# @related: L4-domain/codec/data/base64.bs, tests/cases/b64_neg.bs, tests/mutate_png_dims.py, tests/mutate_image_cap.py, bug.md
# @ai_keywords: 突变, mutation, base64, 越界读, 静默兜底, 填充规则, 门禁
# @usage: python3 tests/mutate_b64_neg.py
# @complexity: medium
# ================================================================
#
# 四条判据各一格（bug.md §74.2）：
#   B2 字母表外回 -1        → 撤掉之后案 4 的六档照收（`b64_val` 回 0 = 'A'）
#   B3 填充规则（位置/组）  → 撤掉之后案 5 的五档照收，而案 5.5 的合法档**不许**红
#   B3c `last` 的不等号      → 原先误列为等价，实测**崩**（见下）
#   B1 与 B4 **没有输出可观测的靶** —— 两条各有一段**证明**在下面，不是「忘了写刀」
#
# EQUIV 一组明知不该红，列出来是给下一个改这一处的人划边界：
#   E1 目的缓冲多给几字节（`groups*3 + 8`）—— 不红。判据 1 成立之后
#      `oi <= groups*3` 是**恒真的**，多给的那几格没人写得到；
#      留着这一刀是因为「多给几字节」是这一族最容易被当成「修好了」的动作。
#   （原先这里还有一组 E3「`last` 判据改成 `>`，两侧同值所以不该红」—— **实测它红**，
#     而且是**崩**。它错在把「`si + 4 == len` 是末组」这一档当成了不存在：
#     循环条件是 `si < len`，所以 `si + 4 == len` 恰恰是**唯一**能让末组进循环的
#     那一档。于是 `>=` 是必需的，`>` 会把每一个带填充的末组判成「填充不在最后一组」。
#     已改判成正向刀 B3c。写在这里是因为「我以为它等价」这件事本身要留痕。）
#
# **两条按构造量不出来的，写在这里而不是假装没有**：
#   ① 泄漏的**准确**数量 —— 要真的跑满分配器才数得出来，而分配器的形状是门禁看不见的；
#   ② 越界读**读到了什么** —— 输出型门禁只看得见结果，而修之前的结果是「解出了几个字节」
#      （那一格能抓住它，靠的是**长度**变了而不是读到了什么）。

import hashlib
import os
import subprocess
import sys

SRC = "L4-domain/codec/data/base64.bs"
CASE = "tests/cases/b64_neg.bs"
HOST = "bin/bshost"
WANT = ["1", "2", "3", "4", "5", "55", "6", "7", "75", "8", "9", "10"]

# ---- 锚点（修好之后的原文；每条在文件里必须恰好出现一次）----
# B1：长度判
A_LEN = """    let groups: I32 = len / 4
    when len % 4 != 0:
        return b64_fail()                  # 判据 1（同时是那一道读越界关）"""
A_LEN_DROP = """    let groups: I32 = len / 4
    when false:
        return b64_fail()                  # 判据 1（同时是那一道读越界关）"""
A_BUF = """    let out: Ptr = hub_calloc((groups * 3 + 1) as U64, 1)"""
A_BUF_BIG = """    let out: Ptr = hub_calloc((groups * 3 + 8) as U64, 1)"""

# B2：b64_val 的 -1
A_VAL_NEG = """    when c == 43:
        return 62 as I32
    when c == 47:
        return 63 as I32
    return -1 as I32"""
A_VAL_ZERO = """    when c == 43:
        return 62 as I32
    when c == 47:
        return 63 as I32
    return 0 as I32"""
A_VAL_PAD = """    when c == 61:
        return -1 as I32                   # 填充不是字母表成员，由调用方单独判位置"""
A_VAL_PAD_ZERO = """    when c == 61:
        return 0 as I32                    # 突变：把填充也当成 'A'"""

# B3：填充规则
A_PAD_POS = """            when last == false:
                hub_free(out)
                return b64_fail()          # 判据 3：填充只许在最后一组"""
A_PAD_POS_DROP = """            when false:
                hub_free(out)
                return b64_fail()          # 判据 3：填充只许在最后一组"""
A_PAD_PAIR = """                when e3 == false:
                    hub_free(out)
                    return b64_fail()      # 判据 3：`c2=='='` 时 `c3` 必须也是"""
A_PAD_PAIR_DROP = """                when false:
                    hub_free(out)
                    return b64_fail()      # 判据 3：`c2=='='` 时 `c3` 必须也是"""
A_LAST = """        let last: Bool = (si + 4 >= len)"""
A_LAST_EQ = """        let last: Bool = (si + 4 > len)"""

# B4：失败形状
A_FAILSHAPE = """    let none: HubSlice = slice_create(1, 0)
    none.data = null
    none.len = 0 as U32
    none.cap = 0 as U32
    return none"""
A_FAIL_NO_NULL = """    let none: HubSlice = slice_create(1, 0)
    none.data = none.data
    none.len = 0 as U32
    none.cap = 0 as U32
    return none"""

MUTS = [
    ("B2 val-zero", "字母表外回 0（= 'A'）—— 静默兜底回来了",
     [(SRC, A_VAL_NEG, A_VAL_ZERO)]),
    ("B2b val-pad-zero", "把填充也当成 'A'（`b64_val` 连 `=` 一起收）",
     [(SRC, A_VAL_PAD, A_VAL_PAD_ZERO)]),
    ("B3 pad-any-group", "填充不再限定在最后一组 —— 案 5 的几档照收",
     [(SRC, A_PAD_POS, A_PAD_POS_DROP)]),
    ("B3b pad-pair", "`c2=='='` 时不再要求 `c3` 也是",
     [(SRC, A_PAD_PAIR, A_PAD_PAIR_DROP)]),
    ("B3c last-gt", "`last` 判据 `>=` 写成 `>`（原误列为等价，实测崩）",
     [(SRC, A_LAST, A_LAST_EQ)]),
]

# B1 没有独立靶，而且是**可证的**（不是「忘了写刀」）：
#   撤掉「长度是 4 的倍数」之后，最后那一组一定从 `si = len - (len % 4)` 读起，
#   而这一组的**第一个字节就是 `s[len]`** —— 也就是那个结尾 0。
#   `b64_val(0) = -1`（B2）于是必然把它收掉，于是**任何** 4 的倍数以外的
#   NUL 结尾串，在撤掉 B1 之后**仍然**返回 `b64_fail`。
#   换句话说：对 NUL 结尾的输入，**B1 与 B2 联合充分，去掉任一条都还绿** ——
#   读数上分不出「B1 在干活」与「B2 顺手兜住了」。
#   但 B1 **不是冗余**：那三次读发生在字母表判**之前**，所以撤掉 B1 之后
#   「越界读」这个动作**真的发生了**，只是它读到的值恰好是 0、于是被 B2 收掉。
#   输出型门禁看不见「有没有越界读」—— 与 §60.9 对 `written + len > out_cap`
#   的记账同源：**两条判据在同一份输入上给同一个答案**。
#   所以 B1 归「按构造量不出来」，而它的**存在理由**是内存安全（不越界读），
#   不是判决。考卷案 3 的第二段（把结尾 0 之后那几格摆成合法 base64 字符）
#   钉的是「那一档仍然失败」—— 那是 B1+B2 联合的读数，不是 B1 单独的。
#
# B4 没有独立靶：失败与空结果的分离**骑在** `ptr_calloc(0, 1)` 回 0 这件事上，
# 而那不是一条声明、是分配器的行为 —— 于是把 `none.data = null` 删掉，
# `slice_create(1, 0)` 本来就回空指针，这一刀**空转**。
# 替代见证在考卷里（案 7.5）：`slice_create(1, 0).data == 0` 被钉成一条判据，
# 于是「这条依赖还在」变成可判的；哪天分配器改了，那一格红，而改的必须是
# 形状的实现（显式 free 掉那块再置 0），不是把那一格改成接受 `data != 0`
# —— 那会把两态并掉，正是 §74.1 ③ 那个病。
B4_UNMEASURABLE = [
    ("B1 no-len-check", "撤掉「长度是 4 的倍数」—— 越界读发生了，只是被 B2 收掉",
     [(SRC, A_LEN, A_LEN_DROP)]),
    ("B4 fail-as-empty", "失败形状不再 `data = 0`", [(SRC, A_FAILSHAPE, A_FAIL_NO_NULL)]),
]

EQUIV = [
    ("E1 buffer-bigger", "目的缓冲多给几字节（等价，不该红）",
     [(SRC, A_BUF, A_BUF_BIG)]),
]


def run_case():
    """返回 (rc, 红格名册, 崩了没有)。绿 = 恰好印出 WANT 那 11 行。"""
    try:
        p = subprocess.run([HOST, CASE, "--run", "--quiet"],
                           capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300)
    except subprocess.TimeoutExpired:
        return 124, ["<超时>"], False
    out = p.stdout + p.stderr
    if p.returncode < 0:
        return p.returncode, ["<被信号 %d 打死：越界读或空指针写>" % (-p.returncode)], True
    if p.returncode > 128:
        return p.returncode, ["<运行时 abort（exit %d）>" % p.returncode], True
    got = [l.strip() for l in out.splitlines() if l.strip() != ""]
    if got == WANT:
        return p.returncode, [], False
    # chk 的失败渲染成**两行**（案号一行、`0` 一行），所以相邻的 (tag, "0") 是一格红
    red = []
    for i in range(len(got) - 1):
        if got[i + 1] == "0" and got[i] != "0":
            red.append("chk%s" % got[i])
    for t in got:
        if t not in WANT and not t.isdigit():
            red.append("<多出来的行：%s>" % t)
    if not red:
        red = ["<红了但认不出是哪一格：%s>" % ("/".join(got[:8]) or "(空)")]
    return p.returncode, red, False


def preflight(books):
    bad = []
    for tag, what, edits in MUTS + EQUIV + B4_UNMEASURABLE:
        for path, old, _new in edits:
            n = books[path].decode().count(old)
            if n != 1:
                bad.append((tag, path, n))
    if bad:
        for tag, path, n in bad:
            print("预检未过：%s 的靶点在 %s 里出现 %d 次（考卷与实现已漂移，先修靶点）" % (tag, path, n))
        return False
    return True


def apply_and_run(books, tag, what, edits):
    for path, old, _new in edits:
        if books[path].decode().count(old) != 1:
            print("%-20s SKIP 靶点在 %s 里不唯一（先修靶点）" % (tag, path))
            return None
    mut = dict(books)
    for path, old, new in edits:
        mut[path] = mut[path].decode().replace(old, new, 1).encode()
    for path in mut:
        open(path, "wb").write(mut[path])
    try:
        rc, red, _ = run_case()
    finally:
        for path, blob in books.items():
            open(path, "wb").write(blob)
    print("%-20s %s :: rc=%d 红 %s" % (tag, what, rc, "; ".join(red[:6]) if red else "0 处"))
    return red


def main():
    os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    paths = [SRC]
    orig = {p: open(p, "rb").read() for p in paths}
    digest = {p: hashlib.sha256(orig[p]).hexdigest() for p in paths}
    if not preflight(orig):
        print("== 突变取证：0 条（锚点预检未过，一条也没跑）==")
        return 2
    _rc, red0, _ = run_case()
    if red0:
        print("基线不绿（%s）—— 先修考卷或实现，一条也不跑" % "; ".join(red0[:6]))
        return 2
    bad = 0
    for tag, what, edits in MUTS:
        red = apply_and_run(orig, tag, what, edits)
        if red is None or not red:
            bad += 1
    eq_bad = 0
    for tag, what, edits in EQUIV:
        red = apply_and_run(orig, tag, what, edits)
        if red is None or red:
            eq_bad += 1
    for p in paths:
        now = hashlib.sha256(open(p, "rb").read()).hexdigest()
        if now != digest[p]:
            print("!! 还原失败：%s sha256 对不上 —— 树里的源码是半套，先修这个" % p)
            return 2
    print("== 突变取证：%d 刀（未红/漂移 %d）+ 等价 %d 组（红了的 %d）+ 结构型 %d 条（量不出）；"
          "源码按字节还原，sha256 已核 ==" % (len(MUTS), bad, len(EQUIV), eq_bad, len(B4_UNMEASURABLE)))
    return 1 if (bad or eq_bad) else 0


sys.exit(main())
