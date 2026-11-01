#!/usr/bin/env bash
# ================================================================
# 解析器诊断门禁 —— 本文件只是 tests/parser_diag_gate.py 的一层壳。
#
# 判据（25 份反例必须被两侧拒绝、诊断逐条相同、不许出现 `(E码)` 圆括号形状、
# 诊断行不许抽到 0 条）都写在那支 .py 的头部注释里，这里不重复。
#
# 与 `inject_base_sync.sh` / `inject_restore_gate.sh` 同一形状：**判据本体一律放 .py**。
# 理由仍成立：有 bash 时它也可能是 WSL 的 bash，`cd "$(dirname "$0")/.."`
# 落不到仓里。Windows 上请直接跑 `python tests/parser_diag_gate.py`。
# ================================================================
set -u
cd "$(dirname "$0")/.." || exit 1
exec python3 tests/parser_diag_gate.py "$@"
