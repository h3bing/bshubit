#!/usr/bin/env bash
# ================================================================
# @title: hub_audit 门禁 — Hub 分层/可达性/重复基线
# @description:
#   调 tests/tools/hub_audit.py --check，把 2026-12-29 的审计读数钉成基线：
#   · 全量/used-only 子域 SCC 必须为空（L4 三环已断）；
#   · 上层→下层反向边 0；
#   · orphan 0；test-only ≤59；头注 8/8 = 382；@score 382；
#   · 精确重复簇 ≤33、结构重复簇 ≤237、近重复 ≤15、跨文件 6 行块 ≤209
#     （line_has / L6 push/finish / MCP 公共层后调用点同构 +14）。
#   只许变好、不许变坏；要改基线，先改 tests/tools/hub_audit.py 的 check() 并说明理由。
# @usage: bash tests/hub_audit_gate.sh
# @complexity: small
# ================================================================
set -u
cd "$(dirname "$0")/.." || exit 1
python3 tests/tools/hub_audit.py --check
