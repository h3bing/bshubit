#!/usr/bin/env bash
# ================================================================
# view 布局门禁 —— 本文件只是 tests/view_layout_gate.py 的一层壳。
#
# 判据（两侧 --check / 探针退出码 / 产物 C 里的布局断言 / 与人工期望交叉）
# 都写在那支 .py 的头部注释里，这里不重复。
#
# 与 `inject_base_sync.sh` / `inject_restore_gate.sh` / `parser_diag_gate.sh`
# 同一形状：**判据本体一律放 .py**。Windows 上请直接跑
# `python tests/view_layout_gate.py`。
# ================================================================
set -u
cd "$(dirname "$0")/.." || exit 1
exec python3 tests/view_layout_gate.py "$@"
