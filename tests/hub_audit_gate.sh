#!/usr/bin/env bash
# ================================================================
# @title: hub_audit 门禁 — Hub 分层/可达性/重复基线
# @description:
#   调 tests/tools/hub_audit.py --check，把 2026-12-29 的审计读数钉成基线：
#   · 全量/used-only 子域 SCC 必须为空（L4 三环已断）；
#   · 上层→下层反向边 0；
#   · orphan 0；test-only ≤59；头注 8/8 = 394；@score 394；
#   · 精确重复簇 ≤5、结构重复簇 ≤220、近重复 ≤15、跨文件 6 行块 ≤204
#   （2026-12-31：统一 CAD MCP 合入 caduni_lib/hub_scene/hub_cad_dxf 并退役
#    stepmcp.bs/sdfmcp.bs 两个独立入口；结构簇基线 217→220，精确簇仍 ≤5）
#     （line_has / L6 push/finish / MCP 公共层后调用点同构 +14）。
#   2026-12-30 新增 L4-domain/gis、codec/document/geojson 与 gismcp 入口/实现后：模块 387、
#   test-only 仍 59（两只是 used）、结构簇仍 217、块仍 204；再加 L6-app/agent/mcp/binmcp
#   入口/实现（616+56 行）后：模块 389、test-only 58、结构簇仍 217、块仍 204
#   （binmcp 复用 mcp_common 的 mcp_tool_name/mcp_tool_args/mcp_env_flag/mcp_push_i64）；
#   再加 L6-app/sfx 两只（stub/pack）+ L4-domain/binary/hub_sfx 后：模块 392、entry 22、结构簇仍 217、
#   块仍 204（写文件助手收敛到 L4 hub_file_write_all）；再加 L6-app/agent/mcp/docmcp 两只后：
#   模块 394、entry 23、结构簇仍 217、块仍 204（MCP 错误回执/资源回执/请求句柄收进 mcp_common，
#   docmcp handle 走 mcp_req_id/mcp_req_method，未新增重复簇）。
#   只许变好、不许变坏；要改基线，先改 tests/tools/hub_audit.py 的 check() 并说明理由。
# @usage: bash tests/hub_audit_gate.sh
# @complexity: small
# ================================================================
set -u
cd "$(dirname "$0")/.." || exit 1
python3 tests/tools/hub_audit.py --check
