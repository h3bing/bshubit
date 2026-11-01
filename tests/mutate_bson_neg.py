#!/usr/bin/env python3
# ================================================================
# @title: mutate_bson_neg — BSON 读侧三道边界的突变取证
# @layer: tests
# @category: fixture
# @description: 对 `b_cstring`（键名长度）/ `b_raw` 与 `b_parse_container`（剩余量判据）
#   下刀，每刀跑一次 `bin/bshost tests/cases/bson_neg.bs --run --quiet`，记下**哪一格红**。
#   与 `mutate_png_dims.py` / `mutate_image_cap.py` / `mutate_b64_neg.py` 不重叠：
#   那三组在图像侧与字节转换侧，这一组在**变长二进制文档**的解析侧（bug.md §76）。
#   跑法：`python3 tests/mutate_bson_neg.py`（前台串行跑，中途不要 kill：SIGTERM 会跳过还原）。
# @related: L4-domain/codec/data/bson.bs, tests/cases/bson_neg.bs, bug.md
# @ai_keywords: 突变, mutation, bson, cstring, 堆溢出写, 剩余量判据, 整数溢出, 门禁
# @usage: python3 tests/mutate_bson_neg.py
# @complexity: medium
# ================================================================
#
# 三刀各一格：
#   D1 键名上限那一判撤掉      → 案 1 的 256 那一档 + 案 7 的连跑档
#   D2 `b_raw` 判据退回「走过多少」 → 案 3（**崩**）
#   D3 `b_parse_container` 判据退回「走过多少」 → 案 4
#   D4 缓冲回到 128 字节（配合撤掉上限判） → **这一刀才是修之前那个病本身**
#
# D2 与 D3 形状相同而**病不同**（这一条改判过，第一版我写的是「同一处绕写在两个地方」）：
# `b_raw` 那一处 `B_POS + n` **真的绕**（`B_POS=11`、`n=0x7FFFFFFF` → 和是 -2147483638，
# 实测），而 `b_parse_container` 那一处 `B_POS + total - 5` **绕不回来** ——
# `total` 至多 2^31-1、那个 `- 5` 把它压在范围内，和恒在 I32 里
# （实测 `4 + 2147483647 - 5 = 2147483646`，没绕）。
# 所以 **D3 是一次真正的等价突变**：两种写法在同一份输入上同解。
# 留着它是因为「形状相同」很容易被读成「病相同」，而这一刀正是那句读法的量法。
#
# 案 3 那一族的第一版**判错了地方**（total=13 而缓冲 11 字节，容器那一关先收掉，
# 压根走不到 `b_raw`）—— 于是 D2 那一刀当时**不红**。判据要钉在被测的那一格上，
# 这是 §60.3「判点在 A 处、消费者在 B 处」的又一次。
#
# 正向刀 E1（上限收到 128）留在 MUTS 里而**不在** EQUIV：「上限取 128 还是 255」
# 是一个**政策选择**，而考卷钉的是 `B_KEY_MAX` 那个数（案 6）而不是「≤ 128」——
# 换句话说这一刀该红，理由是「政策数改了」，与 §72.5 那一族同源。
# EQUIV 两组明知不该红：
#   D3 上面已写：`b_parse_container` 那一处绕不回来，两种写法同解；
#   E3 键名缓冲按上限多留 8 字节：没人写得到那几格（上限那一判先收）。

import hashlib
import os
import subprocess
import sys

SRC = "L4-domain/codec/data/bson.bs"
CASE = "tests/cases/bson_neg.bs"
HOST = "bin/bshost"
WANT = ["1", "2", "3", "4", "5", "6", "7"]

# ---- 锚点（修好之后的原文；每条在文件里必须恰好出现一次）----
A_KEYMAX = "const B_KEY_MAX = 255"
A_KEYCHK = """        when w >= B_KEY_MAX:
            # 太长 = 畸形。`hub_calloc` 已清零，交回一个 1 字节的空串即可
            B_FAIL = 1 as U8
            hub_free(buf)
            return hub_calloc(1, 1)"""
A_KEYCHK_DROP = """        when false:
            # 突变：上限判撤掉（缓冲也一起回到 128 字节 = 修之前那个病本身）
            B_FAIL = 1 as U8
            hub_free(buf)
            return hub_calloc(1, 1)"""
A_ALLOC = """    let buf: Ptr = hub_calloc((B_KEY_MAX + 1) as U64, 1)"""
A_ALLOC_128 = """    let buf: Ptr = hub_calloc(128, 1)"""
A_RAW = """    when n < 0 || n > B_LEN - B_POS:"""
A_RAW_OLD = """    when n < 0 || B_POS + n > B_LEN:"""
A_CONT = """    when total < 5 || total - 5 > B_LEN - B_POS:"""
A_CONT_OLD = """    when total < 5 || B_POS + total - 5 > B_LEN:"""

EQUIV_PRE = [
    ("D3 cont-walk-form", "`b_parse_container` 判据退回「走过多少」（等价，不该红：那一处绕不回来）",
     [(SRC, A_CONT, A_CONT_OLD)]),
]

MUTS = [
    ("D1 key-no-limit", "撤掉键名上限那一判（缓冲仍是 B_KEY_MAX+1）",
     [(SRC, A_KEYCHK, A_KEYCHK_DROP)]),
    ("D2 raw-walk-form", "`b_raw` 判据退回「走过多少」（加法绕回）",
     [(SRC, A_RAW, A_RAW_OLD)]),
    ("D4 key-128", "缓冲回到 128 字节**且**上限判撤掉 = 修之前那一对",
     [(SRC, A_KEYCHK, A_KEYCHK_DROP), (SRC, A_ALLOC, A_ALLOC_128)]),
    ("E1 cap-128", "键名上限收到 128（政策选择，**要红**：案 6 钉的是那个数）",
     [(SRC, A_KEYMAX, "const B_KEY_MAX = 128")]),
]

EQUIV = EQUIV_PRE + [
    ("E3 buffer-bigger", "键名缓冲按上限多留 8 字节（等价，不该红：没人写得到那几格）",
     [(SRC, A_ALLOC, "    let buf: Ptr = hub_calloc((B_KEY_MAX + 9) as U64, 1)")]),
]


def run_case():
    try:
        p = subprocess.run([HOST, CASE, "--run", "--quiet"],
                           capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300)
    except subprocess.TimeoutExpired:
        return 124, ["<超时>"]
    out = p.stdout + p.stderr
    if p.returncode < 0:
        return p.returncode, ["<被信号 %d 打死：越界写或空指针写>" % (-p.returncode)]
    if p.returncode > 128:
        return p.returncode, ["<运行时 abort（exit %d）>" % p.returncode]
    got = [l.strip() for l in out.splitlines() if l.strip() != ""]
    if got == WANT:
        return p.returncode, []
    red = []
    for i in range(len(got) - 1):
        if got[i + 1] == "0" and got[i] != "0":
            red.append("chk%s" % got[i])
    for t in got:
        if t not in WANT and not t.isdigit():
            red.append("<多出来的行：%s>" % t)
    if not red:
        red = ["<红了但认不出是哪一格：%s>" % ("/".join(got[:8]) or "(空)")]
    return p.returncode, red


def preflight(books):
    bad = []
    for tag, what, edits in MUTS + EQUIV:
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
    mut = {p: b.decode() for p, b in books.items()}
    for path, old, new in edits:
        mut[path] = mut[path].replace(old, new, 1)
    # 内容先算齐，写盘整段在 try 里，还原在 finally 里（§75.3）
    try:
        for path, txt in mut.items():
            open(path, "w", encoding="utf-8", newline='').write(txt)
        rc, red = run_case()
    finally:
        for path, blob in books.items():
            open(path, "wb").write(blob)
    print("%-20s %s :: rc=%d 红 %s" % (tag, what, rc, "; ".join(red[:6]) if red else "0 处"))
    return red


def main():
    os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    paths = [SRC]
    orig = {p: open(p, "rb").read() for p in paths}
    if not preflight(orig):
        print("== 突变取证：0 条（锚点预检未过，一条也没跑）==")
        return 2
    _rc, red0 = run_case()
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
        if now != hashlib.sha256(orig[p]).hexdigest():
            print("!! 还原失败：%s sha256 对不上 —— 树里的源码是半套，先修这个" % p)
            return 2
    print("== 突变取证：%d 刀（未红/漂移 %d）+ 等价 %d 组（红了的 %d）；源码按字节还原，sha256 已核 =="
          % (len(MUTS), bad, len(EQUIV), eq_bad))
    return 1 if (bad or eq_bad) else 0


sys.exit(main())
