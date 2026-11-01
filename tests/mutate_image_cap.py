#!/usr/bin/env python3
# ================================================================
# @title: mutate_image_cap — 「一张图要多少像素字节」那一格的突变取证
# @layer: tests
# @category: fixture
# @description: 对 `hub_image_create` / `hub_image_pixel_bytes` / `hub_image_need_bytes` /
#   `gui_surface_create` / `png_encode` 五处下刀，每刀跑一次
#   `bin/bshost tests/cases/image_cap.bs --run --quiet`，记下**哪一格红**（或进程当场死）。
#   这一组与 `tests/mutate_png_dims.py`（**收**的一侧：IHDR 里的两个数乘起来）**不重叠**：
#   那边管「解一张图」，这里管「造一张图」；判点所在是 `media/hub_image.bs` 那一处，
#   下游四个调用方都是**消费者**（bug.md §73）。
#   跑法：`python3 tests/mutate_image_cap.py`（前台串行跑，中途不要 kill：SIGTERM 会跳过还原）。
# @related: L4-domain/media/hub_image.bs, L4-domain/media/hub_image_fx.bs, L4-domain/gui/gui_surface.bs, L4-domain/codec/image/png.bs, tests/cases/image_cap.bs, tests/mutate_png_dims.py
# @ai_keywords: 突变, mutation, hub_image, 整数溢出, 尺寸上限, HUB_IMAGE_MAX, arena oom, 门禁
# @usage: python3 tests/mutate_image_cap.py
# @complexity: medium
# ================================================================
#
# 靶子的来历（bug.md §73）：`hub_image_create` 算 `row_stride * h`（U32 后 `as I32`），
# 而三个出口各自长得不一样 —— `2^31` → 负数 → `as U64` 是 1.8e19 字节 → **arena OOM abort**；
# `2^32` → 0 → 零字节的「图」→ `png_encode` 越界写（SIGSEGV）；`hub_image_need_bytes`
# 第三份 I32 乘积 → `from_buffer` 的 `len < need` 在 need=0 时放行。
# 修法把这条规则收成**一个出处**（`hub_image_pixel_bytes`），于是三刀各钉一格：
#
#   I1 乘法退回 I32      → 案 1 / 案 5（`2^31` 与 `2^32` 两档 + need_bytes 的两格）
#   I2 上限判撤掉        → 案 1 的两档（那 8 GiB / 4 GiB 会被照分）
#   I3 上限判 `<` 写成 `<=` → **只有案 8**（边界的两侧）
#   I4 尺寸合法性撤掉     → 案 1 的 `2^32` 档（`w=0` 那一条走的是 `h*(0*ch+1) = h`）
#   I5 失败形状不归零 row_stride → 案 3（一张「尺寸自相矛盾」的图）
#   I6 失败形状不归零 width    → 案 1 / 案 2 / 案 3
#   I7 `need_bytes` 回到自己乘 → 案 5
#   I8 `png_encode` 回到自己乘 → **进程死**（SIGSEGV）
#   I9 `png_encode` 不在写之前收空图 → 案 3（33 字节那具「解不回来的 PNG」）
#   I10 `png_encode` 的 calloc 返回值不判 → 结构型，量不出（见下）
#
# EQUIV 三组明知不该红，列出来是给下一个改这一处的人划边界：
#   E1 上限放宽到 128 MiB / E2 收到 8 MiB：都不红。判点写成 `HUB_IMAGE_MAX` 本身
#      （`const` 对导入方可见），而 A 族最小的越界档真值 4 GiB、最大的放行档 307200
#      字节，两侧都离这两个数两个数量级。**上限是政策**（写在 `hub_image.bs`
#      那段注释里），焊进门禁只会让下一个调它的人先红一次而那次红什么都不证明。
#   E3 `row_stride` 那一格算成 `w * ch * (depth/8)` 的另一种等价写法（先乘后除 vs
#      先除后乘在 depth∈{8,16} 上同值）：不红。留着的理由是**这一格将来会长出新位深**
#      （depth=12 时先除后乘是 12/8=1、先乘后除是 12 —— 那是另一个故事，不在本轮）。
#
# **两条按构造量不出来的，写在这里而不是假装没有**：`hub_image_create` 里
# `slice_create` 的返回值与 `png_encode` 里那次 `calloc`（I10）——
# 要真的分配失败才红得出来，输出型突变测不到「没有越界」这件事。
# 同 `png_filter` 对 `written + len > out_cap` 的记账、`png_dims` 对 P5/P6 的记账同源。

import hashlib
import os
import subprocess
import sys

IMG = "L4-domain/media/hub_image.bs"
FX = "L4-domain/media/hub_image_fx.bs"
SURF = "L4-domain/gui/gui_surface.bs"
PNG = "L4-domain/codec/image/png.bs"
CASE = "tests/cases/image_cap.bs"
HOST = "bin/bshost"
WANT = ["1", "2", "3", "4", "45", "5", "6", "7", "8", "9", "10", "11"]   # 12 行：每案先印案号

# ---- 锚点（修好之后的原文；每条在它那个文件里必须恰好出现一次）----
A_MUL = """    let need: I64 = (w as I64) * (h as I64) * (ch as I64) * ((depth as I64) / 8)"""
A_MUL_I32 = """    let need: I64 = (w as I32 * h as I32 * ch as I32 * (depth as I32 / 8)) as I64"""
A_CAP = """    when need > (HUB_IMAGE_MAX as I64):
        return -1 as I64"""
A_CAP_LE = """    when need >= (HUB_IMAGE_MAX as I64):
        return -1 as I64"""
A_DIM = """    when w < 0 || h < 0 || ch < 0 || depth < 0:
        return -1 as I64"""
A_DIM_DROP = """    when false:
        return -1 as I64"""
A_MAXLINE = "const HUB_IMAGE_MAX = 67108864"

# create 的失败形状：四格必须一起归零
A_FAILSHAPE = """        img.width = 0 as U32
        img.height = 0 as U32
        img.row_stride = 0 as U32
        img.pixels = slice_create(1, 0)"""
A_FAIL_NO_STRIDE = """        img.width = 0 as U32
        img.height = 0 as U32
        img.row_stride = 7 as U32
        img.pixels = slice_create(1, 0)"""
A_FAIL_NO_WIDTH = """        img.width = 1 as U32
        img.height = 0 as U32
        img.row_stride = 0 as U32
        img.pixels = slice_create(1, 0)"""
A_STRIDE = """    img.row_stride = (w as I32 * bpp) as U32"""
A_STRIDE_U32 = """    img.row_stride = (w * (ch as U32 * (depth as U32 / 8)))"""

# need_bytes 那一层壳
A_FX = """    return hub_image_pixel_bytes(w, h, ch as I32, depth as I32) as I32"""
A_FX_I32 = """    return w * h * (ch as I32) * dpp"""

# png_encode：容量判的位置与形状
A_ENC_HEAD = """    let need0: I64 = hub_image_pixel_bytes(img.width as I32, img.height as I32,
                                           img.channels as I32, img.depth as I32)
    when need0 < 0:
        return png_encode_nothing()"""
A_ENC_HEAD_DROP = """    let need0: I64 = hub_image_pixel_bytes(img.width as I32, img.height as I32,
                                           img.channels as I32, img.depth as I32)
    when false:
        return png_encode_nothing()"""
A_ENC_TAIL = """    # `need0` 已经在函数头判过（那里才是「分配之前」），这里只取它算出来的那个数
    let need64: I64 = need0
    let stride: I32 = img.row_stride as I32
    let raw64: I64 = need64 + (img.height as I64)
    let raw_len: I32 = raw64 as I32"""
A_ENC_TAIL_I32 = """    # `need0` 已经在函数头判过（那里才是「分配之前」），这里只取它算出来的那个数
    let need64: I64 = need0
    let stride: I32 = img.row_stride as I32
    let raw64: I64 = need64 + (img.height as I64)
    let raw_len: I32 = (img.height as I32 * (stride + 1))"""

# 表面那一格：它的两道守卫必须**在分配之后仍然成立**，但真正的判在 create 里
A_SURF = """    let img: HubImage = hub_image_create(w as U32, h as U32, ch, depth, fmt)
    when img.pixels.data == 0:
        ptr_free(p)
        return 0 as Ptr"""
A_SURF_DROP = """    let img: HubImage = hub_image_create(w as U32, h as U32, ch, depth, fmt)
    when false:
        ptr_free(p)
        return 0 as Ptr"""


MUTS = [
    ("I1 i32-mul", "乘法退回 I32（上限判留着）—— 案 1 / 案 5",
     [(IMG, A_MUL, A_MUL_I32)]),
    ("I2 no-cap", "撤掉上限判（乘法在 I64、不绕，但 4 GiB 那一档会照分）",
     [(IMG, A_CAP, "    when false:\n        return -1 as I64\n")]),
    ("I3 cap-le", "上限判 `<` 写成 `>=`（恰好等于上限时判死）—— **只有案 8**",
     [(IMG, A_CAP, A_CAP_LE)]),
    ("I4 no-dim", "撤掉尺寸合法性（`w=0` 那一格算出 `h`，看着很正常）",
     [(IMG, A_DIM, A_DIM_DROP)]),
    ("I5 fail-keeps-stride", "失败形状只归 width/height，`row_stride` 留原值 —— 案 3",
     [(IMG, A_FAILSHAPE, A_FAIL_NO_STRIDE)]),
    ("I6 fail-keeps-width", "失败形状留 `width=1`（不是空图，是一张 1×0 的图）",
     [(IMG, A_FAILSHAPE, A_FAIL_NO_WIDTH)]),
    ("I7 fx-own-mul", "`need_bytes` 回到自己那份 I32 乘积（第三处判点）",
     [(FX, A_FX, A_FX_I32)]),
    ("I9 enc-late-reject", "`png_encode` 不在写第一个字节之前收空图 —— 案 3（33 字节那具）",
     [(PNG, A_ENC_HEAD, A_ENC_HEAD_DROP)]),
    ("I10 surf-no-data-check", "表面那一格不判 `pixels.data == 0`（判点真的在 create 里）",
     [(SURF, A_SURF, A_SURF_DROP)]),
]

UNMEASURABLE = [
    ("I11 no-calloc-check", "create 里 `slice_create` 的返回值不判",
     [(IMG, "    img.pixels.elem_type = HUB_V_PTR\n    # 图像创建即填充全部像素区",
           "    img.pixels.elem_type = HUB_V_PTR\n    # 图像创建即填充全部像素区")]),
]

EQUIV = [
    ("E3 enc-own-mul", "`png_encode` 回到 `height * (stride + 1)` 的 I32 乘积（等价，不该红）",
     [(PNG, A_ENC_TAIL, A_ENC_TAIL_I32)]),
    ("E1 cap-128M", "上限放宽到 128 MiB（等价，不该红）",
     [(IMG, A_MAXLINE, "const HUB_IMAGE_MAX = 134217728")]),
    ("E2 cap-8M", "上限收到 8 MiB（等价，不该红：判点是「有没有」与「比不等号」）",
     [(IMG, A_MAXLINE, "const HUB_IMAGE_MAX = 8388608")]),
    ("E4 stride-reorder", "行步长先除后乘改成先乘后除（depth∈{8,16} 上同值）",
     [(IMG, A_STRIDE, A_STRIDE_U32)]),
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
        return p.returncode, ["<被信号 %d 打死：越界写或空指针写>" % (-p.returncode)], True
    if p.returncode > 128:
        return p.returncode, ["<运行时 abort（exit %d）：多半是 arena OOM>" % p.returncode], True
    got = [l.strip() for l in out.splitlines() if l.strip() != ""]
    if got == WANT:
        return p.returncode, [], False
    # chk 的失败渲染成**两行**（案号一行、`0` 一行），所以读法是「相邻的 (tag, "0")
    # 是一格红」——把那个 `0` 当成一个独立 token 去数会多报一格「案0」，
    # 而把「案号」与「0」首尾相接时（改之前那一版）又会报成「案230」而真红格是第 23 格。
    # 两版都试过；第三版（两行）是对的，于是这里就按两行读。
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
            print("%-22s SKIP 靶点在 %s 里不唯一（先修靶点）" % (tag, path))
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
    print("%-22s %s :: rc=%d 红 %s" % (tag, what, rc, "; ".join(red[:5]) if red else "0 处"))
    return red


def main():
    os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    paths = [IMG, FX, SURF, PNG]
    orig = {p: open(p, "rb").read() for p in paths}
    digest = {p: hashlib.sha256(orig[p]).hexdigest() for p in paths}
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
    print("---- 结构型（按构造量不出来，撤掉之后本组测不到「没有越界」）----")
    for tag, what, edits in UNMEASURABLE:
        apply_and_run(orig, tag, what, edits)
    for p in paths:
        now = hashlib.sha256(open(p, "rb").read()).hexdigest()
        if now != digest[p]:
            print("!! 还原失败：%s sha256 对不上 —— 树里的源码是半套，先修这个" % p)
            return 2
    print("== 突变取证：%d 刀（未红/漂移 %d）+ 等价 %d 组（红了的 %d）+ 结构型 %d 条（量不出）；"
          "四个文件按字节还原，sha256 已核 ==" % (len(MUTS), bad, len(EQUIV), eq_bad, len(UNMEASURABLE)))
    return 1 if (bad or eq_bad) else 0


sys.exit(main())
