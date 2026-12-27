#!/bin/bash
# P2-02 多服务器配置门禁：bsagent.json 的 mcpServers 能起两个服务器并登记到 per-host broker。
# 判据：stderr 出现两个服务器名 + “2 个服务器”；进程正常退出。
source "$(dirname "$0")/paths.sh"
cd "$(dirname "$0")/.." || exit 1
BSAGENT="${BSAGENT:-bin/bsagent}"
if [ ! -x "$BSAGENT" ]; then
    echo "SKIP: $BSAGENT 不存在（先构建交付件）"
    echo "RESULT: SKIP"
    exit 0
fi
if ! command -v python3 >/dev/null 2>&1; then
    echo "SKIP: 需要 python3"
    echo "RESULT: SKIP"
    exit 0
fi
# Windows 下 BS 运行时的 TEMP/proc_tmpdir 受工作区外写权限限制，临时目录
# 落进工作区；且 /tmp/... 传进 JSON 后不会被 MSYS 自动转换。
case "$(uname -s)" in
    MINGW*|MSYS*|CYGWIN*)
        WS_WIN="$(pwd -W 2>/dev/null || pwd)"
        W="$WS_WIN/.temp/mcpcfg.$$"
        mkdir -p "$W"
        ;;
    *) W=$(mktemp -d "$BSH_TEMP/mcpcfg.XXXXXX") ;;
esac
trap 'rm -rf "$W"' EXIT
mkdir -p "$W/store" "$W/ws"
cat > "$W/bsagent.json" <<JSON
{
  "store": "$W/store",
  "account": "alice",
  "ws": "$W/ws",
  "mcpServers": {
    "a": "python3 tests/tools/mock_mcp_server.py",
    "b": {
      "command": "python3 tests/tools/mock_mcp_server.py",
      "timeout_ms": 30000
    }
  }
}
JSON
"$BSAGENT" --config "$W/bsagent.json" < /dev/null > "$W/out" 2> "$W/err"
rc=$?
if [ "$rc" -ne 0 ]; then
    echo "FAIL: bsagent rc=$rc"
    tail -20 "$W/err"
    echo "RESULT: FAIL"
    exit 1
fi
if ! grep -q "MCP 服务器已登记 a" "$W/err"; then
    echo "FAIL: 没登记服务器 a"
    tail -20 "$W/err"
    echo "RESULT: FAIL"
    exit 1
fi
if ! grep -q "MCP 服务器已登记 b" "$W/err"; then
    echo "FAIL: 没登记服务器 b"
    tail -20 "$W/err"
    echo "RESULT: FAIL"
    exit 1
fi
if ! grep -q "2 个服务器" "$W/err"; then
    echo "FAIL: broker 计数不是 2"
    tail -20 "$W/err"
    echo "RESULT: FAIL"
    exit 1
fi
if ! grep -q "8 个工具" "$W/err"; then
    echo "FAIL: 逐工具注册数不是 8"
    tail -20 "$W/err"
    echo "RESULT: FAIL"
    exit 1
fi
echo "mcp_config: a/b registered, count=2, tools=8"
# 动态 MCP 工具必须在 --agent-profile 白名单裁剪之后注册：read-only 下 mcp.* 应被停用，
# 对照臂（无 profile）审批放行后能真实执行。W 在 Windows 下已落在工作区内。
W="$W" BSAGENT="$BSAGENT" python3 tests/tools/profile_mcp_guard.py || {
    echo "FAIL: profile/MCP 动态注册白名单门禁失败"
    echo "RESULT: FAIL"
    exit 1
}
echo "RESULT: PASS"