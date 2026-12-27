#!/usr/bin/env bash
# ================================================================
# 第 22 道门：字幕外部裁判（T-SUB-JUDGE，bug.md §326）
# 跑 tests/tools/ref_subtitle.py（pysrt + webvtt-py 复验正档口径），
# 判据 = 全部夹具 OK + RESULT: PASS，且读数行与金标逐行一致。
# 裁判 python 优先用**装了 pysrt/webvtt-py 的系统 python**（SUB_REF_PY 可覆盖）。
# 旧版默认写死 /tmp/vv/bin/python3：那是某轮建过的一次性 venv，别的机器/
# 重装后根本不在场 ⇒ 全门禁集里唯一一道默认红，而实现没漂（2026-11-26 修）。
# ================================================================
set -u
cd "$(dirname "$0")/.."
# 路径唯一真相：config/paths.conf（2026-12-27 裁定，见 tests/paths.sh 头部）
source "$(dirname "$0")/paths.sh"
EXPECTED=tests/expected/subtitle_aref.out
GOT=$(mktemp "$BSH_TEMP/subaref.XXXXXX")
trap 'rm -f "$GOT"' EXIT

if [ -n "${SUB_REF_PY:-}" ]; then
    REF_PY="$SUB_REF_PY"
elif python3 -c 'import pysrt, webvtt' >/dev/null 2>&1; then
    REF_PY=python3
elif python -c 'import pysrt, webvtt' >/dev/null 2>&1; then
    REF_PY=python
else
    # 本机 PATH 可能只有 python.exe（无 python3.exe）；两个都试过后仍没有带
    # pysrt/webvtt 的解释器 ⇒ 交给下面统一的 FAIL 档（§297：裁判链断就是红）。
    REF_PY=python3
fi
if ! command -v "$REF_PY" >/dev/null 2>&1 || ! "$REF_PY" -c 'import pysrt, webvtt' >/dev/null 2>&1; then
    # §297 的语义：SKIP 档不存在 —— 裁判链断就是红，但把原因说清（是环境缺
    # 裁判，不是实现漂移）。装好 pysrt + webvtt-py 即复绿。
    echo "FAIL: 字幕外部裁判 python 不在场或缺 pysrt/webvtt-py（$REF_PY）"
    echo "  修法: pip install pysrt webvtt-py，或 SUB_REF_PY=<带这两个包的解释器> bash tests/subtitle_aref_gate.sh"
    echo "RESULT: FAIL"
    exit 1
fi
"$REF_PY" tests/tools/ref_subtitle.py > "$GOT" 2>&1
rc=$?
if grep -q '^RESULT: PASS$' "$GOT" && grep -q ' MISMATCH\|!!' "$GOT"; then
    # 不可能同时出现，防御式：红
    echo "FAIL: 读数与 RESULT 打架"
    echo "RESULT: FAIL"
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
