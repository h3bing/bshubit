#!/usr/bin/env bash
# ================================================================
# 信任边界表同步门禁（VER-04）：docs/trust_boundaries.md 里的 extern 清点
# 必须与 bootcompiler/runtime.bs 现算值一致。
#
# 为什么：文档里的数字不会因为代码改了而变，而它**看起来仍然是对的**。
# 这与 bug-index.md 不写行号、gap_todo 金标化是同一族规矩（§118/§207）。
#
# 用法: bash tests/trust_boundaries.sh
# 退出码: 0 = 一致；1 = 过期（按提示 --update 后人工看 diff）
# ================================================================
set -u
cd "$(dirname "$0")/.." || exit 1
out="$(python3 tests/tools/trust_inventory.py 2>&1)"
rc=$?
printf '%s\n' "$out"
if [ "$rc" -eq 0 ]; then
    echo "RESULT: PASS"
else
    echo "RESULT: FAIL"
fi
exit "$rc"
