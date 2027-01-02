#!/usr/bin/env bash
# ================================================================
# @title: cad_gate 门禁 — STEP 解析 / 三角化 / 预览导出 / gbcadmcp / 统一 CAD 路由
# @description: 把 Phase 1 的四支 CAD 门禁串成一道：step21（Part 21 解析）、
#   step_mesh（平面/曲面/孔洞/细分三角化 + 网格水密）、step_view（PNG/STL/OBJ/GLB）、
#   stepmcp（STEP 底层内核库，17 工具，已并入 gbcadmcp）、gbcadmcp（JSON 特征树建模 MCP，16 工具）、step_brep（B-rep 模型/缝合）、step_corpus（50+ 语料回归）、step_feature（特征树/可编辑 STEP）、unified_scene（双内核同树求值/渲染/导出）、caduni（统一 CAD MCP 路由，40 工具）。每案走 tests/run.sh 的精确匹配金标比对。
# @related: docs/step_cad.md, docs/gbcadmcp.md, plans/step_cad_kernel.md,
#   tests/cases/step21.bs, tests/cases/step_mesh.bs, tests/cases/step_view.bs, tests/cases/gbcadmcp.bs, tests/cases/stepmcp.bs,
#   tests/cases/step_brep.bs, tests/cases/step_corpus.bs
# @ai_keywords: cad, step, iso-10303-21, tessellate, gbcadmcp, gate
# @usage: bash tests/cad_gate.sh
# @complexity: small
# ================================================================
source "$(dirname "$0")/paths.sh"
set -u
cd "$(dirname "$0")/.." || exit 1

fail=0
for c in step21 step_mesh step_view gbcadmcp step_brep step_corpus step_feature stepmcp unified_scene caduni; do
    out=$(bash tests/run.sh "=$c" 2>&1)
    rc=$?
    if [ "$rc" -eq 0 ] && printf '%s\n' "$out" | grep -q 'PASS=1 FAIL=0'; then
        echo "cad.$c ok=1"
    else
        echo "cad.$c ok=0"
        fail=$((fail + 1))
        printf '%s\n' "$out" | tail -n 6
    fi
done

# 扩展基准：配置驱动（config/cad_suite.json），与 tests/data/cad_suite_baseline.json 比对。
# 覆盖逐特征/退化输入/布尔矩阵/STEP 语料/roundtrip/尺度；基线 pass 转红 = 回归。
out=$(timeout 900 bash tests/cad_suite_gate.sh 2>&1)
rc=$?
if [ "$rc" -eq 0 ] && printf '%s\n' "$out" | grep -q 'RESULT: PASS'; then
    echo "cad.suite ok=1"
elif printf '%s\n' "$out" | grep -q 'RESULT: SKIP'; then
    echo "cad.suite ok=1（SKIP）"
else
    echo "cad.suite ok=0"
    fail=$((fail + 1))
    printf '%s\n' "$out" | tail -n 20
fi

echo "SUMMARY fail=$fail"
if [ "$fail" -eq 0 ]; then
    echo "RESULT: PASS"
    exit 0
fi
echo "RESULT: FAIL"
exit 1
