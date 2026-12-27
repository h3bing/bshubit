#!/bin/bash
# P1-06 控制面端到端门禁：真 bin/bsagent + 本地 mock LLM。
# 判据：prompt 跑到 bash sleep 3 时发 session/cancel，agent 必须回 status=-76 / cancelled=true。
# 缺 bin/bsagent 或 python3 时 SKIP（与 agent_llm_wired_stdio 同口径）。
cd "$(dirname "$0")/.." || exit 1
# 路径唯一真相：config/paths.conf（2026-12-27 裁定，见 tests/paths.sh 头部）
source "$(dirname "$0")/paths.sh"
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
# Windows 下 BS 运行时的 proc_tmpdir() 用 TEMP 写 tool_bash 的 .bat 捕获脚本；
# 受限环境里系统 TEMP 不可写时 tool_bash 会立刻 rc=-2，prompt 在取消帧发出前
# 就跑完，cancel 出现假红。指进工作区临时目录，Linux 分支不受影响。
# ★2026-12-27：值改为 config/paths.conf 驱动（$BSH_TEMP_WIN），不再 pwd 拼接。
case "$(uname -s)" in
    MINGW*|MSYS*|CYGWIN*)
        mkdir -p "$BSH_TEMP/bsctl"
        TEMP="${BSH_TEMP_WIN}\\bsctl"
        TMP="$TEMP"
        export TEMP TMP
        ;;
esac
BSAGENT="$BSAGENT" python3 tests/tools/agent_control_plane.py