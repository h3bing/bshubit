#!/bin/bash
# MCP 安全相关门禁汇总：逐工具 allowlist/isError/image、session 隔离、多服务器配置、控制面。
# 这些案各自已是门禁；本脚本把它们串成一条安全基线，便于 all_gates 一次跑。
source "$(dirname "$0")/paths.sh"
cd "$(dirname "$0")/.." || exit 1
fail=0
for c in mcp_broker_tools mcp_broker_session gismcp binmcp docmcp; do
    out=$(bash tests/run.sh "$c" 2>&1)
    if ! printf '%s' "$out" | grep -q '^PASS=1 FAIL=0'; then
        echo "FAIL: $c"
        printf '%s\n' "$out" | tail -10
        fail=1
    else
        echo "PASS: $c"
    fi
done
if ! bash tests/mcp_config.sh > "$BSH_TEMP/mcp_security_config.out" 2>&1; then
    echo "FAIL: mcp_config.sh"
    tail -10 "$BSH_TEMP/mcp_security_config.out"
    fail=1
else
    echo "PASS: mcp_config.sh"
fi
if ! bash tests/agent_control_plane.sh > "$BSH_TEMP/mcp_security_control.out" 2>&1; then
    echo "FAIL: agent_control_plane.sh"
    tail -10 "$BSH_TEMP/mcp_security_control.out"
    fail=1
else
    echo "PASS: agent_control_plane.sh"
fi
if [ "$fail" -ne 0 ]; then
    echo "RESULT: FAIL"
    exit 1
fi
echo "RESULT: PASS"