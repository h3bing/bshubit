#!/usr/bin/env bash
# agent_reason_frame.sh — 失败帧带有界原因文本（账本 T-TOOL-AGENT-ERRMSG，bug.md §329）
#
# 病（want 原文）：ACP 帧把域内错误码送回、把错误文本丢掉 —— `session/prompt`
# 失败帧恒为 `{"code":-53,"message":"method failed"}`，而行层其实产出过具体诊断
# （「上游返回 HTTP 503：…」「chunked 解码后的总长超过 2MB 上限」…）。
# 修：handler 在 free cfg 前把 `orch_err_msg` 抄进宿主槽（有界 256），派发层失败帧
# 的 message 带它；没留诊断时退回恒名。
#
# ★判据（want 钉的形状）：同一 mock 形状下「没人监听」与「回 500」两种红，
# 帧里的 message 必须不同，且都不是 "method failed"。只坏返回值不换文本的
# 假实现在这里活不过第一条。
# 需 bin/bsagent + python3（mock 端点）；缺则红并明说（聚合器没有 SKIP 档）。
source "$(dirname "$0")/paths.sh"
set -u
cd "$(dirname "$0")/.." || exit 1
R="$(pwd)"
W=$(mktemp -d "$BSH_TEMP/agentreason.XXXXXX"); trap 'rm -rf "$W"' EXIT

[ -x bin/bsagent ] || { echo "FAIL: bin/bsagent 不存在（先 make）"; echo "RESULT: FAIL"; exit 1; }
command -v python3 >/dev/null 2>&1 || { echo "FAIL: 需要 python3 起本地 mock"; echo "RESULT: FAIL"; exit 1; }
BSAGENT="${BSAGENT:-bin/bsagent}"

# mock：mode=ok 恒回 200 REPLY；mode=e500 回 500 + 短文本体
cat > "$W/mock.py" <<'PYEOF'
import sys, json, socket
port_file, mode = sys.argv[1], sys.argv[2]
srv = socket.socket(); srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv.bind(("127.0.0.1", 0)); srv.listen(8)
with open(port_file, "w") as f: f.write(str(srv.getsockname()[1]))
REPLY = {"choices": [{"message": {"role": "assistant", "content": "Mock 就绪。"},
                      "finish_reason": "stop"}],
         "usage": {"prompt_tokens": 1, "completion_tokens": 2}}
while True:
    c, _ = srv.accept()
    data = b""
    while b"\r\n\r\n" not in data:
        chunk = c.recv(65536)
        if not chunk: break
        data += chunk
    head, _, rest = data.partition(b"\r\n\r\n")
    cl = 0
    for line in head.split(b"\r\n")[1:]:
        if line.lower().startswith(b"content-length:"):
            cl = int(line.split(b":")[1])
    while len(rest) < cl:
        more = c.recv(65536)
        if not more: break
        rest += more
    if mode == "e500":
        payload = b'{"error": {"message": "upstream exploded"}}'
        c.sendall(b"HTTP/1.1 500 Internal Server Error\r\nContent-Type: application/json\r\n"
                  b"Content-Length: %d\r\nConnection: close\r\n\r\n" % len(payload) + payload)
    else:
        payload = json.dumps(REPLY, ensure_ascii=False).encode()
        c.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
                  b"Content-Length: %d\r\nConnection: close\r\n\r\n" % len(payload) + payload)
    c.close()
PYEOF

mock_start() {   # $1=tag $2=mode → MOCK_PORT
    python3 "$W/mock.py" "$W/port.$1" "$2" >/dev/null 2>&1 &
    MOCK_PID=$!
    local _i=0
    while [ ! -s "$W/port.$1" ] && [ $_i -lt 100 ]; do sleep 0.05; _i=$((_i+1)); done
    MOCK_PORT=$(cat "$W/port.$1" 2>/dev/null)
}
mock_stop() { kill "$MOCK_PID" 2>/dev/null; wait "$MOCK_PID" 2>/dev/null; }

REQ="$W/req"
{
    echo '{"jsonrpc":"2.0","id":1,"method":"initialize"}'
    echo '{"jsonrpc":"2.0","id":2,"method":"session/new","params":{"id":"w1"}}'
    echo '{"jsonrpc":"2.0","id":3,"method":"session/prompt","params":{"id":"w1","goal":"read","text":"说一句你好"}}'
} > "$REQ"

drive() {   # $1=tag  其余=额外参数
    local tag="$1"; shift
    RC=0
    timeout 90 "$BSAGENT" --store "$W/store.$tag" --account a --ws "$W/ws" "$@" \
        < "$REQ" > "$W/$tag.out" 2>/dev/null || RC=$?
}

# ---------- ① 接死端点（没人监听）→ message 非 "method failed" ----------
drive dead --model m-reason --transport http --host 127.0.0.1 --port 1 --path /v1/chat/completions
fail=0
if [ "$RC" != "0" ]; then echo "FAIL ①: 死端点进程 rc=$RC"; fail=1; fi
MSG_DEAD=$(python3 - "$W/dead.out" <<'PY'
import sys, json
best = None
for ln in open(sys.argv[1], encoding="utf-8", errors="replace"):
    ln = ln.strip()
    if not ln.startswith("{"): continue
    try: o = json.loads(ln)
    except Exception: continue
    e = o.get("error")
    if isinstance(e, dict) and o.get("id") == 3:
        best = e.get("message", "")
print(best or "")
PY
)
if [ -z "$MSG_DEAD" ]; then
    echo "FAIL ①: id=3 失败帧缺失或 message 读不出"
    grep -o '"code":[-0-9]*' "$W/dead.out" | head -3
    fail=1
elif [ "$MSG_DEAD" = "method failed" ]; then
    echo "FAIL ①: 死端点的失败帧仍是恒名 method failed —— 诊断没被带上"
    fail=1
else
    echo "ok ①: 死端点 message=\"$MSG_DEAD\""
fi

# ---------- ② 端点回 500 → message 与 ① 不同，且也非恒名 ----------
mock_start e500 e500
drive e500 --model m-reason --transport http --host 127.0.0.1 --port "$MOCK_PORT" --path /v1/chat/completions
mock_stop
if [ "$RC" != "0" ]; then echo "FAIL ②: 500 端点进程 rc=$RC"; fail=1; fi
MSG_500=$(python3 - "$W/e500.out" <<'PY'
import sys, json
best = None
for ln in open(sys.argv[1], encoding="utf-8", errors="replace"):
    ln = ln.strip()
    if not ln.startswith("{"): continue
    try: o = json.loads(ln)
    except Exception: continue
    e = o.get("error")
    if isinstance(e, dict) and o.get("id") == 3:
        best = e.get("message", "")
print(best or "")
PY
)
if [ -z "$MSG_500" ]; then
    echo "FAIL ②: id=3 失败帧缺失"
    fail=1
elif [ "$MSG_500" = "method failed" ]; then
    echo "FAIL ②: 500 的失败帧仍是恒名 method failed"
    fail=1
else
    echo "ok ②: 500 端点 message=\"$MSG_500\""
fi

# ---------- ③ 两种红的文本必须不同（want 的判据核心）----------
if [ -n "$MSG_DEAD" ] && [ -n "$MSG_500" ] && [ "$MSG_DEAD" = "$MSG_500" ]; then
    echo "FAIL ③: 两种红文本相同（\"$MSG_DEAD\"）—— 码之外仍然读不出区别"
    fail=1
elif [ -n "$MSG_DEAD" ] && [ -n "$MSG_500" ]; then
    echo "ok ③: 两种红文本不同 —— 失败帧可归因"
fi

# ---------- ④ message 有界：不超过 256 字节 ----------
for m in "$MSG_DEAD" "$MSG_500"; do
    n=$(python3 -c "import sys; print(len(sys.argv[1].encode('utf-8')))" "$m" 2>/dev/null || echo 999)
    if [ "$n" -gt 256 ]; then echo "FAIL ④: message $n 字节 > 256 上限"; fail=1; fi
done
[ "$fail" = "0" ] && echo "ok ④: message 均在 256 字节内"

echo "------------------------------"
if [ "$fail" = "0" ]; then
    echo "agent_reason_frame: PASS"
    echo "RESULT: PASS"
    exit 0
else
    echo "agent_reason_frame: FAIL"
    echo "RESULT: FAIL"
    exit 1
fi
