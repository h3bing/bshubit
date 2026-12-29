#!/usr/bin/env bash
# ================================================================
# 本地 HTTP 端点的活体测试：真起服务进程，用 Python urllib 当外部客户端。
#
# 与 ml_serve 金标案的分工：金标案在进程内用回环套接字调 ml_serve_handle；
# 这里测的是**没被测过的那一段**：ml_serve_run 的 accept 循环、多连接、
# 以及与真 HTTP 客户端（urllib）的协议往返。
#
# 2026-12-29：外部客户端从 curl 换成 Python stdlib urllib（tests/tools/http_*.py），
#   消除测试对系统 curl 的依赖。
#
# 用法: bash tests/ml_serve_live.sh [port]
# 退出码: 0 = 通过；1 = 失败
# ================================================================
source "$(dirname "$0")/paths.sh"
set -u
cd "$(dirname "$0")/.." || exit 1

PORT=${1:-18141}
TMP=$(mktemp -d "$BSH_TEMP/bsh_serve_live.XXXXXX") || { echo "FAIL: mktemp"; exit 1; }
PID=""
cleanup() {
    [ -n "$PID" ] && kill "$PID" 2>/dev/null
    rm -rf "$TMP"
}
trap cleanup EXIT

command -v python3 >/dev/null 2>&1 || { echo "FAIL: 缺 python3（外部客户端）"; echo "RESULT: FAIL"; exit 1; }

bin/bshost tests/probe/serve_launch.bs -o "$TMP/serve" --no-arena --quiet || {
    echo "FAIL: 服务端编译失败"; echo "RESULT: FAIL"; exit 1; }

SERVE_MODEL=tests/data/ai_ml/tiny_qwen.gguf SERVE_PORT="$PORT" "$TMP/serve" > "$TMP/serve.log" 2>&1 &
PID=$!

# 等端口就绪（最多约 10 秒）：能收到任意 HTTP 响应就算起来了
ready=0
for _ in $(seq 1 50); do
    if python3 tests/tools/http_ready.py "http://127.0.0.1:$PORT/"; then
        ready=1
        break
    fi
    sleep 0.2
done
if [ "$ready" != "1" ]; then
    echo "FAIL: 端口 $PORT 没起来"
    head -3 "$TMP/serve.log" | sed 's/^/    /'
    echo "RESULT: FAIL"
    exit 1
fi

resp=$(python3 tests/tools/http_post.py "http://127.0.0.1:$PORT/v1/chat/completions" '{"messages":[{"role":"user","content":"hi"}],"max_tokens":0}')
echo "resp=$resp"
expected='{"id":"bs-local","object":"chat.completion","choices":[{"index":0,"message":{"role":"assistant","content":""},"finish_reason":"stop"}],"usage":{"prompt_tokens":21,"completion_tokens":0,"total_tokens":21}}'
if [ "$resp" = "$expected" ]; then
    echo "RESULT: PASS"
    exit 0
fi
echo "want=$expected"
echo "RESULT: FAIL"
exit 1
