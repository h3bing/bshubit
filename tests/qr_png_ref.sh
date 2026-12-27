#!/bin/bash
# QR 出图的**外部裁判**接进门禁（账本 `T-IMG-QR-PNGREF`）
#
# 为什么必须有这一道：`tests/cases/qr.bs` 的 PNG 那一格只比**容器说了什么**
# （签名 / IHDR 大端长度 / 宽高 / 位深 / 颜色类型），压缩字节与滤波字节是 BS
# 自己写的 zlib 直存 —— 那一段「BS 编 → BS 解」是自己看自己（§209/§232）。
# §232 数过这一族的形状：**只动元数据 / 容器、不动像素**的缺陷，像素比对分不出。
# 于是「BS 写的 PNG 别人读得动」必须换一个读手：这里换 Pillow（本仓唯一在场的
# 独立图像读手）。PGM 也一条腿：只有 PNG 绿而 PGM 红 ⇒ 问题在压缩/容器；
# 两个都红 ⇒ 问题在「模块 → 像素」那一步。
#
# 两段缺一不可：
#   ① `bin/bshost tests/probe/qr_png_dump.bs --run` 把 BS 产的字节落盘
#      `tests/data/qr/rd_*.png|.pgm`（确定性，与 tracked fixtures 逐字节一致）；
#   ② `python3 tests/tools/qr_png_ref.py` 用 Pillow 读回，与「第三方认过的点阵
#      按渲染公式展开的平面」逐字节对表。
#
# 三态（§77.2「测不出来不是 0」）：agree=逐字节相同；silent=读回来的平面与参考
# 不同（**缺陷**）；missing=判据缺席（**必须点名**）。★本机没有 Pillow 时这一道
# **红**（不是 SKIP）—— 这条腿的全部意义就是那个独立裁判，「缺席即绿」正是
# §278 那一族「证据在、证人不在」的入口。
#
# 缺 `bin/bshost` / `python3` 时 SKIP（没有交付件/解释器是「还没构建」，不是红）。
#
# 用法: bash tests/qr_png_ref.sh
source "$(dirname "$0")/paths.sh"
cd "$(dirname "$0")/.." || exit 1

BSHOST="${BSHOST:-bin/bshost}"
if [ ! -x "$BSHOST" ]; then
    echo "SKIP: $BSHOST 不存在（先构建交付件）"
    echo "RESULT: SKIP"
    exit 0
fi
if ! command -v python3 >/dev/null 2>&1; then
    echo "SKIP: 需要 python3 跑外部裁判"
    echo "RESULT: SKIP"
    exit 0
fi

W=$(mktemp -d "$BSH_TEMP/qrref.XXXXXX")
trap 'rm -rf "$W"' EXIT

# ---------- ① 写侧：BS 自产 PNG/PGM 落盘 ----------
rc=0
timeout 120 "$BSHOST" tests/probe/qr_png_dump.bs --run > "$W/dump.out" 2>&1 || rc=$?
if [ "$rc" != "0" ]; then
    echo "FAIL: tests/probe/qr_png_dump.bs 退出码 $rc（0 才对；先跑写侧才轮得到读侧）"
    tail -20 "$W/dump.out"
    echo "RESULT: FAIL"
    exit 1
fi

# ---------- ② 读侧：Pillow 外部裁判 ----------
rc=0
python3 tests/tools/qr_png_ref.py > "$W/ref.out" 2>&1 || rc=$?
if [ "$rc" != "0" ]; then
    echo "FAIL: 外部裁判（Pillow 读回）退出码 $rc"
    tail -30 "$W/ref.out"
    echo "RESULT: FAIL"
    exit 1
fi
if grep -q 'missing：本机没有 Pillow' "$W/ref.out"; then
    echo "FAIL: 本机没有 Pillow —— 独立裁判缺席，不许折算成 0 或跳过（§77.2）"
    tail -5 "$W/ref.out"
    echo "RESULT: FAIL"
    exit 1
fi

tail -20 "$W/ref.out"
echo "RESULT: PASS"
exit 0
