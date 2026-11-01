#!/usr/bin/env python3
# ================================================================
# @title: mutate_png_dims — 尺寸上限那一格的突变取证
# @layer: tests
# @category: fixture
# @description: 对 `png_decode` / `png_raw_cap` 的尺寸上限下刀，每刀跑一次
#   `bin/bshost tests/cases/png_dims.bs --run --quiet`，记下**哪一格红**（或进程当场崩）。
#   这一组与 `tests/mutate_icon_path.py` 里那 19 刀 png 靶（滤波四条腿 / 长度三条判据）**不重叠**：
#   那些刀打在「流里的字节」，这一组打在「IHDR 里的两个数乘起来」——
#   两者是 `png_decode` 里两组不同的判据（bug.md §69.4）。
#   跑法：`python3 tests/mutate_png_dims.py`（前台串行跑，中途不要 kill：SIGTERM 会跳过还原）。
# @related: L4-domain/codec/image/png.bs, tests/cases/png_dims.bs, tests/mutate_icon_path.py, tests/mutate_p2h.py, bug.md
# @ai_keywords: 突变, mutation, png, 整数溢出, I32 绕回, png_raw_cap, 尺寸上限, 越界写, 门禁
# @usage: python3 tests/mutate_png_dims.py
# @complexity: medium
# ================================================================
#
# 靶子的来历（bug.md §69）：修之前 `raw_cap = h * (w*ch + 1)` 算在 I32 里，
# `w=2^30, h=4, ch=1` 绕回成 4，缓冲 4 字节而 unfilter 按 2^30 宽的行写出去 ——
# 72 字节的输入 SIGSEGV。修法三件事各有一刀，且**各有一族案**：
#   P1 乘法退回 I32      → A 族（走 decode 的八案）红，且是**进程死**不是红一格
#   P2/P3 上限判两型     → A 族红（1 GiB 与 8 GiB 那两档）+ B 族（边界的两格）红
#   P4 上限判 `<` 写成 `<=` → **只有 B 族红**（A 族没有恰好等于上限那一档：
#                        问「放行侧真的解出来了」就要 64 MB 的 IDAT，见考卷头那段）
#   —— 正是这一刀逼出 B 族：第一版把边界写在 A 族、判据取「不崩」，`>=` 写成 `>` 时它照绿。
#
# EQUIV 两组明知不该红，列出来是给下一个改这一处的人划边界：
#   E1/E2 改**上限的值**（128 MiB / 1 MiB，在 `hub_image.bs` 那一行）：都不红。
#      理由是 B 族把判据写成 `HUB_IMAGE_MAX` 本身（`const` 对导入方可见）而不是它的
#      字面值，于是**边界跟着政策数一起动** —— 收窄时 `w16` 同步收窄，两侧仍然分得开。
#      换句话说：**门禁量的是「有没有上限」（P3）与「上限比不等号」（P2）这条关系，
#      不是那个数值**。A 族也不响：A 族最小的越界档真值 1 GiB（案 2）、最大的放行档
#      4 KiB，两侧都离这两个政策数两个数量级。
#      **这是有意的**：上限是**政策**（写在 `hub_image.bs` 那段注释里），把它焊进门禁
#      只会让下一个调它的人先红一次再回来改期望，而那次红什么都不证明。
#      第一版把 B 族写死字面值，于是「改上限的值」都红了 —— 记在这里是因为那些红是
#      「判据钉住了政策」而不是「判据塌了」，改法是换判据而不是改实现。
#      「收到 1 MiB」那一刀（原先叫 P5）**实测不红**而我以为它该红：正因为 B 族是
#      按 `HUB_IMAGE_MAX` 定位的，方向不重要、幅度也不重要。改判成 E2 并记在这里。
#
# 另两条**按构造量不出来**的，写在这里而不是假装没有：P6（`raw == 0`）与
# P7（`img.pixels.data == null`）要真的分配失败才红得出来，输出型突变测不到
# 「没有越界」这件事 —— 与 `png_filter` 对 `written + len > out_cap` 的记账同源。
# （编号是 P6/P7 而不是 P5/P6：P5 让给了「上限收到 1 MiB」那一刀，
#  它与 E1 同一处代码、只差**值的方向**，并排才说得清门禁量的是关系不是数值。）
# 这两条的语义由 `hub_image_fx` 里同形状的 `when img.pixels.data == null` 背书。

import hashlib
import os
import subprocess
import sys

SRC = "L4-domain/codec/image/png.bs"
CASE = "tests/cases/png_dims.bs"
HOST = "bin/bshost"
WANT = [str(i) for i in range(1, 15)]     # 考卷印 14 行：每案先印案号

# ---- 锚点（修好之后的原文；每条在文件里必须恰好出现一次）----
A_MUL = """    let cap: I64 = (h as I64) * ((w as I64) * (ch as I64) + 1)"""
A_MUL_I32 = """    let cap: I64 = (h as I32 * ((w as I32 * ch as I32) + 1)) as I64"""
A_CAP = """    when cap > (HUB_IMAGE_MAX as I64) + (h as I64):
        return -1 as I64"""
A_CAP_LT = """    when cap >= (HUB_IMAGE_MAX as I64) + (h as I64):
        return -1 as I64"""
A_CAP_NONE = """    when cap > (HUB_IMAGE_MAX as I64) + (h as I64):
        return -1 as I64
    return cap"""
A_NULCHK = """    when raw == 0:
        hub_free(idat)
        return 0 as Ptr
"""
A_IMGCHK = """    when img.pixels.data == null:
        hub_free(raw)
        return 0 as Ptr
"""
A_NEGCHK = """    when w <= 0 || h <= 0:
        return -1 as I64"""
A_NEG_DROP = """    when false:
        return -1 as I64"""
# 上限的**值**现在归 `media/hub_image.bs` 一处（bug.md §73.3：`PNG_RAW_MAX` 已删，
# 裸数据是像素区的**超集**，判据是 `HUB_IMAGE_MAX + h`），所以改政策数要改那一行。
IMG = "L4-domain/media/hub_image.bs"
A_MAXLINE = "const HUB_IMAGE_MAX = 67108864"

MUTS = [
    ("P1 i32-mul", "乘法的**位宽**退回 I32（上限判留着）—— A 族红，且是进程死",
     [(SRC, A_MUL, A_MUL_I32)]),
    ("P2 cap-lt-only", "上限判从 `<=` 变成 `<`（恰好等于上限时判死）—— **只有 B 族红**",
     [(SRC, A_CAP, A_CAP_LT)]),
    ("P3 no-cap", "撤掉上限判（乘法在 I64、不绕，但 1 GiB 那一档会照分）",
     [(SRC, A_CAP, "    when false:\n")]),
    ("P4 no-dim-check", "撤掉 `w <= 0 || h <= 0`（0 宽那一张**非空的零宽图**就出来了）",
     [(SRC, A_NEGCHK, A_NEG_DROP)]),
]

# P5「上限收到 1 MiB」原被写成**正向刀**（我当时的理由是「B 族的边界会落到放行侧之下」，
# 于是它该红）。**实测不红，而且不红是对的**：B 族把判据写成 `HUB_IMAGE_MAX` 本身
# （`const` 对导入方可见）而不是它的字面值，于是**边界跟着政策数一起动** ——
# 政策数收窄时 `w16` 那一格同步收窄，两侧仍然分得开。
# 也就是说：**门禁量的是「有没有上限」与「上限比不等号」这条关系，不是那个数值**。
# E1（放宽到 128 MiB）与 P5（收到 1 MiB）于是是**同一把刀**：
# 同一处代码、同一族案，两侧都动而读数不变 —— 方向也不重要。
# 改判成等价组 E2，记在这里是因为「我以为收窄会红」这件事本身要留痕
# （§60.9 的读法：猜不如量，量出来的「不红」比猜出来的「该红」更值钱）。

# 结构型两条：撤掉之后本组**测不出来**（要真的分配失败），如实记为「量不出」而不是「未红」
UNMEASURABLE = [
    ("P6 no-calloc-check", "撤掉 `when raw == 0`", [(SRC, A_NULCHK, "")]),
    ("P7 no-pixels-check", "撤掉 `when img.pixels.data == null`", [(SRC, A_IMGCHK, "")]),
]

EQUIV = [
    ("E1 cap-128M", "上限放宽到 128 MiB（等价，不该红）",
     [(IMG, A_MAXLINE, "const HUB_IMAGE_MAX = 134217728")]),
    ("E2 cap-1M", "上限收到 1 MiB（等价，不该红：与 E1 同一把刀，方向也不重要）",
     [(IMG, A_MAXLINE, "const HUB_IMAGE_MAX = 1048576")]),
]


def run_case():
    """返回 (rc, 红格名册, 崩了没有)。绿 = 恰好印出 WANT 那 14 行。"""
    try:
        p = subprocess.run([HOST, CASE, "--run", "--quiet"],
                           capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300)
    except subprocess.TimeoutExpired:
        return 124, ["<超时>"], False
    out = p.stdout + p.stderr
    if p.returncode < 0:
        return p.returncode, ["<被信号 %d 打死：越界写或空指针写>" % (-p.returncode)], True
    got = [l.strip() for l in out.splitlines() if l.strip() != ""]
    if got == WANT:
        return p.returncode, [], False
    # chk 的失败渲染成**两行**（案号一行、`0` 一行），所以读法是「相邻的 (tag, "0")
    # 是一格红」—— 把那个 `0` 当成一个独立 token 去数会多报一格，而
    # 「案号」与「0」首尾相接时又会报成「案230」而真红格是第 23 格。两版都试过。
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
    """锚点按**子串唯一**预检：0 次 = 实现被重构过或锚点写宽了，多次 = 改的不是
    我想改的那一处。两种都当场停，一条也不跑。

    为什么要有这一步（第一版没有，代价已经付过两次）：漂移是**逐条**报 SKIP 的，
    于是「4 刀里跑掉了 2 刀」与「4 刀都跑了、2 刀没红」在收尾那行读出来是同一个数
    ——「未红/漂移 2」。读数分不出这两种，而它们要修的东西完全不同：
    本脚本上一轮正是这样把两条等价组**当刀跑掉了**（锚点随 §73.3 的重构失配）。
    先停下来问一句「锚点在不在」，比跑完再猜便宜。"""
    bad = []
    for tag, what, edits in MUTS + EQUIV + UNMEASURABLE:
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
            print("%-18s SKIP 靶点在 %s 里不唯一（先修靶点）" % (tag, path))
            return None
    # edits 里的路径是字符串（`SRC` 或 `IMG`），`books` 是 {路径: 字节}
    mut = {p: b.decode() for p, b in books.items()}
    for path, old, new in edits:
        mut[path] = mut[path].replace(old, new, 1)
    # ---- 写盘**整段**在 try 里 ----
    # `open(path, "w")` 在**打开**的那一刻就把文件截成 0，所以「先 open、后算内容、
    # 中间抛异常」这一路会把源码留在 0 字节。本脚本第一版正是这样把
    # `L4-domain/codec/image/png.bs` 写空的（一次 `TypeError` 发生在 open 之后、
    # write 之前，而那时 `try/finally` 还没进去）—— 而那一版脚本的还原检查
    # 也一起被跳过，于是「树里的源码是半套」这件事**没有任何一处会报出来**。
    # 现在：内容先算齐，写盘在 try 里，还原在 finally 里。
    try:
        for path, txt in mut.items():
            open(path, "w", encoding="utf-8", newline='').write(txt)
        rc, red, _ = run_case()
    finally:
        for path, blob in books.items():
            open(path, "wb").write(blob)
    print("%-18s %s :: rc=%d 红 %s" % (tag, what, rc,
                                       "; ".join(red[:5]) if red else "0 处"))
    return red


def main():
    os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    paths = [SRC, IMG]
    orig = {p: open(p, "rb").read() for p in paths}
    sha0 = hashlib.sha256(orig[SRC]).hexdigest()
    if not preflight(orig):
        print("== 突变取证：0 条（锚点预检未过，一条也没跑）==")
        return 2
    _rc, red0, _ = run_case()
    if red0:
        print("基线不绿（%s）—— 先修考卷或实现，一条也不跑" % "; ".join(red0[:5]))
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
    # 两条结构型：如实跑一遍并记读数（预期「0 处红」），但**不计入**未红
    print("---- 结构型（按构造量不出来，撤掉之后本组测不到「没有越界」）----")
    for tag, what, edits in UNMEASURABLE:
        apply_and_run(orig, tag, what, edits)
    for p in paths:
        now = hashlib.sha256(open(p, "rb").read()).hexdigest()
        if now != hashlib.sha256(orig[p]).hexdigest():
            print("!! 还原失败：%s sha256 对不上 —— 树里的源码是半套，先修这个" % p)
            return 2
    print("== 突变取证：%d 刀（未红/漂移 %d）+ 等价 %d 组（红了的 %d）+ 结构型 %d 条（量不出）；"
          "源码按字节还原，sha256 已核 ==" % (len(MUTS), bad, len(EQUIV), eq_bad, len(UNMEASURABLE)))
    return 1 if (bad or eq_bad) else 0


sys.exit(main())
