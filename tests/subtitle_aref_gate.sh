#!/usr/bin/env bash
# ================================================================
# 第 22 道门：字幕外部裁判（T-SUB-JUDGE，bug.md §326）
# 跑 tests/tools/ref_subtitle.py（pysrt + webvtt-py 复验正档口径），
# 判据 = 全部夹具 OK + RESULT: PASS，且读数行与金标逐行一致。
# 裁判 python 在 /tmp/vv（SUB_REF_PY 可覆盖）——不在则 SKIP 并明说。
# ================================================================
set -u
cd "$(dirname "$0")/.."
EXPECTED=tests/expected/subtitle_aref.out
GOT=$(mktemp /tmp/subaref.XXXXXX)
trap 'rm -f "$GOT"' EXIT

REF_PY="${SUB_REF_PY:-/tmp/vv/bin/python3}"
if [ ! -x "$REF_PY" ]; then
    # §297 的语义：SKIP 档不存在 —— 裁判链断就是红，但把原因说清（是环境缺
    # 裁判，不是实现漂移）。装回 /tmp/vv 即复绿。
    echo "FAIL: 字幕外部裁判 python 不在场（$REF_PY）—— 装回后复绿"
    echo "RESULT: FAIL"
    exit 1
fi
"$REF_PY" tests/tools/ref_subtitle.py > "$GOT" 2>&1
rc=$?
if grep -q '^RESULT: PASS$' "$GOT" && grep -q ' MISMATCH\|!!' "$GOT"; then
    # 不可能同时出现，防御式：红
    echo "FAIL: 读数与 RESULT 打架"
    exit 1
fi
if ! diff -u "$EXPECTED" "$GOT" > /dev/null; then
    echo "FAIL: 裁判读数与金标不一致（rc=$rc）"
    diff "$EXPECTED" "$GOT" | head -20
    echo "RESULT: FAIL"
    exit 1
fi
echo "PASS: 字幕外部裁判 15 夹具全对表（金标逐行一致）"
echo "RESULT: PASS"
exit 0
