#!/bin/bash
# P1-06 控制面端到端门禁：真 bin/bsagent + 本地 mock LLM。
# 判据：prompt 跑到 bash sleep 3 时发 session/cancel，agent 必须回 status=-76 / cancelled=true。
# 缺 bin/bsagent 或 python3 时 SKIP（与 agent_llm_wired_stdio 同口径）。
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
BSAGENT="$BSAGENT" python3 tests/tools/agent_control_plane.py