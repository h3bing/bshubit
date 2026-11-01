#!/usr/bin/env bash
# ================================================================
# 注入还原自检门禁 —— 本文件只是 tests/inject_restore_gate.py 的一层壳。
#
# 三层判据（前置基线 ≡ 源件 / 逐条只判还原 / 事后外部审计）与
# 「为什么默认只跑四支」都写在那支 .py 的头部注释里，这里不重复。
#
# 与 `inject_base_sync.sh` 同一形状：**判据本体一律放 .py**。
# 2026-11-01 那次搬家的理由在这台机器上仍然成立 —— 有 bash 时它也可能是
# WSL 的 bash，`cd "$(dirname "$0")/.."` 落不到仓里，于是判据一次都没跑过。
# 保留 bash 入口只为让 `bash tests/all_gates.sh` 这类既有调用点继续可用。
#
# ★Windows 上请直接跑 `python tests/inject_restore_gate.py`：本机 bash 是 WSL 的，
#   而 `bin/bshost` 是 PE32+（Windows）可执行 —— 在这层壳里注入工具跑不动，
#   红的会是「bshost 起不来」而不是还原判据。判据本体与平台无关，别被壳骗了。
# ================================================================
set -u
cd "$(dirname "$0")/.." || exit 1
exec python3 tests/inject_restore_gate.py "$@"
