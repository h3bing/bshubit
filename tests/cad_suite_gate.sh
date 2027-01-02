#!/usr/bin/env bash
# ================================================================
# @title: cad_suite 门禁 — STEP/CAD 几何内核基准回归
# @description: 用 config/cad_suite.json 跑逐特征/退化/布尔矩阵/STEP 语料/
#   roundtrip 基准，并与 tests/data/cad_suite_baseline.json 比对：
#   基线 pass 的当前若失败 = 回归（红）；基线 fail 的当前若通过 = 已修（黄，不红）。
#   无环境变量、无硬编码绝对路径、产物落项目内 $BSH_TEMP（config/paths.conf）。
# @related: tests/tools/cad_suite.py, tests/tools/cad_mesh_diag.py,
#   config/cad_suite.json, tests/data/cad_suite_baseline.json
# @usage: bash tests/cad_suite_gate.sh
# ================================================================
source "$(dirname "$0")/paths.sh"
cd "$(dirname "$0")/.." || exit 1

if ! command -v python3 >/dev/null 2>&1; then
    echo "SKIP: 需要 python3"
    echo "RESULT: SKIP"
    exit 0
fi
BIN="bin/gbcadmcp"
if [ ! -x "$BIN" ]; then
    echo "SKIP: $BIN 不存在（先 make gbcadmcp）"
    echo "RESULT: SKIP"
    exit 0
fi
# 只用项目内 .temp（paths.sh 的 $BSH_TEMP），不碰 /tmp、不读环境变量。
python3 tests/tools/cad_suite.py --gate --fast --config config/cad_suite.json
rc=$?
if [ "$rc" -eq 0 ]; then
    echo "RESULT: PASS"
    exit 0
fi
if [ "$rc" -eq 2 ]; then
    echo "SKIP: 基准/配置不可用（rc=2）"
    echo "RESULT: SKIP"
    exit 0
fi
echo "RESULT: FAIL"
exit 1
