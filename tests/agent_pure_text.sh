#!/usr/bin/env bash
# agent_pure_text.sh — 纯文本交付不再被 edit 收尾门推着调工具（账本 T-TOOL-AGENT-GOAL，bug.md §331）
#
# 病（want 原文）：`session/prompt` 不带 goal（默认 GOAL_EDIT）时，收尾门把
# 「一轮都没写文件」的纯文本交付（诗/文案/纪要）推着反复调工具，直到两次
# 提醒后 ORCH_ERR_GATE——同一道题 goal=read 9 秒收口、不带 goal 80 秒 -53。
# 修（want 出路①）：本轮一次工具都没调（tool_calls==0）且 finish=stop ⇒
# 按 read 口径收口；调过工具却没写文件的轮次**不适用**（那是撂下没干）。
#
# ★判据（want 钉的形状）：同一道题两种 goal 的轮末读数一致——
#   ① 纯文本 + 不带 goal ⇒ status=0、1 轮收口（改前：门推 2 次 → gate 红）；
#   ② 纯文本 + goal=read ⇒ 与 ① 同读数（status=0）；
#   ③ 模型先调工具（mock 返回带 tool_calls 的响应）不带 goal ⇒ 收尾门仍
#      要求数据落盘（writes==0 时 gate 提醒出现在日志/最终 gate 红）——
#      「调过工具却没写文件」不享受纯文本豁免。
# 需 bin/bsagent + python3；缺则红并明说（聚合器没有 SKIP 档）。
source "$(dirname "$0")/paths.sh"
set -u
cd "$(dirname "$0")/.." || exit 1
R="$(pwd)"
W=$(mktemp -d "$BSH_TEMP/agentpt.XXXXXX"); trap 'rm -rf "$W"' EXIT

[ -x bin/bsagent ] || { echo "FAIL: bin/bsagent 不存在（先 make）"; echo "RESULT: FAIL"; exit 1; }
command -v python3 >/dev/null 2>&1 || { echo "FAIL: 需要 python3 起本地 mock"; echo "RESULT: FAIL"; exit 1; }
BSAGENT="${BSAGENT:-bin/bsagent}"

cat > "$W/mock.py" <<'PYEOF'
import sys, json, socket
port_file, mode = sys.argv[1], sys.argv[2]
srv = socket.socket(); srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv.bind(("127.0.0.1", 0)); srv.listen(8)
with open(port_file, "w") as f: f.write(str(srv.getsockname()[1]))
TEXT = {"choices": [{"message": {"role": "assistant", "content": " 春眠不觉晓，处处闻啼鸟。"},
                     "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 3, "completion_tokens": 5}}
TOOL = {"choices": [{"message": {"role": "assistant", "content": "",
                                 "tool_calls": [{"id": "c1", "type": "function",
                                                 "function": {"name": "list", "arguments": "{}"}}]},
                     "finish_reason": "tool_calls"}],
        "usage": {"prompt_tokens": 3, "completion_tokens": 5}}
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
    if mode == "tool":
        payload = json.dumps(TOOL, ensure_ascii=False).encode()
    else:
        payload = json.dumps(TEXT, ensure_ascii=False).encode()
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

REQ_NOWIRE="$W/req_nowire"
{
    echo '{"jsonrpc":"2.0","id":1,"method":"initialize"}'
    echo '{"jsonrpc":"2.0","id":2,"method":"session/new","params":{"id":"w1"}}'
    echo '{"jsonrpc":"2.0","id":3,"method":"session/prompt","params":{"id":"w1","text":"写一句诗"}}'
} > "$REQ_NOWIRE"

REQ_READ="$W/req_read"
{
    echo '{"jsonrpc":"2.0","id":1,"method":"initialize"}'
    echo '{"jsonrpc":"2.0","id":2,"method":"session/new","params":{"id":"w1"}}'
    echo '{"jsonrpc":"2.0","id":3,"method":"session/prompt","params":{"id":"w1","goal":"read","text":"写一句诗"}}'
} > "$REQ_READ"

REQ_TOOL="$W/req_tool"
{
    echo '{"jsonrpc":"2.0","id":1,"method":"initialize"}'
    echo '{"jsonrpc":"2.0","id":2,"method":"session/new","params":{"id":"w1"}}'
    echo '{"jsonrpc":"2.0","id":3,"method":"session/prompt","params":{"id":"w1","text":"把目录列一下"}}'
} > "$REQ_TOOL"

run() {   # $1=tag $2=req
    RC=0
    timeout 90 "$BSAGENT" --store "$W/store.$1" --account a --ws "$W/ws" \
        --model m-pt --transport http --host 127.0.0.1 --port "$MOCK_PORT" \
        --path /v1/chat/completions \
        < "$2" > "$W/$1.out" 2>/dev/null || RC=$?
}

# ---------- ① 纯文本 + 默认 goal（edit）→ status=0 一轮收口 ----------
mock_start pt text
run nowire "$REQ_NOWIRE"
mock_stop
fail=0
if [ "$RC" != "0" ]; then echo "FAIL ①: 进程 rc=$RC"; fail=1; fi
N3=$(python3 - "$W/nowire.out" <<'PY'
import sys, json
for ln in open(sys.argv[1], encoding="utf-8", errors="replace"):
    ln = ln.strip()
    if not ln.startswith("{"): continue
    try: o = json.loads(ln)
    except Exception: continue
    if o.get("id") == 3:
        r = o.get("result") or {}
        print(r.get("status", "?"), r.get("turns", "?"))
        break
PY
)
ST=${N3%% *}; TN=${N3#* }
if [ "$ST" != "0" ]; then
    echo "FAIL ①: 纯文本默认 goal 轮末 status=$ST（应为 0——收尾门不该推纯文本交付）"
    grep -o '"code":[-0-9]*' "$W/nowire.out" | head -2
    fail=1
else
    echo "ok ①: 纯文本默认 goal ⇒ status=0 turns=$TN"
fi

# ---------- ② 同题 goal=read ⇒ 与 ① 同读数 ----------
mock_start rd text
run readreq "$REQ_READ"
mock_stop
ST2=$(python3 - "$W/readreq.out" <<'PY'
import sys, json
for ln in open(sys.argv[1], encoding="utf-8", errors="replace"):
    ln = ln.strip()
    if not ln.startswith("{"): continue
    try: o = json.loads(ln)
    except Exception: continue
    if o.get("id") == 3:
        print((o.get("result") or {}).get("status", "?"))
        break
PY
)
if [ "$ST2" != "0" ]; then
    echo "FAIL ②: goal=read 轮末 status=$ST2（应为 0）"; fail=1
elif [ "$ST" = "0" ] && [ "$ST2" = "0" ]; then
    echo "ok ②: 同一道题两种 goal 轮末读数一致（status=0 = status=0）"
fi

# ---------- ③ 调过工具却没写文件 ⇒ 不享受豁免（gate 提醒仍来）----------
mock_start tool tool
run toolork "$REQ_TOOL"
mock_stop
if [ "$RC" != "0" ]; then echo "FAIL ③: 进程 rc=$RC"; fail=1; fi
HADGATE=$(grep -c '收尾被拒' "$W/toolork.out" 2>/dev/null || true)
HADGATEERR=$(grep -c '"code":-2[0-9]' "$W/toolork.out" 2>/dev/null || true)
if [ "$HADGATE" -eq 0 ] && [ "$HADGATEERR" -eq 0 ]; then
    echo "FAIL ③: 调过工具却零写文件的轮次没有触发收尾门（豁免被滥用）"
    tail -2 "$W/toolork.out" | head -c 300
    fail=1
else
    echo "ok ③: 调过工具零写文件 ⇒ 收尾门仍在场（提醒/错误出现）"
fi

echo "------------------------------"
if [ "$fail" = "0" ]; then
    echo "agent_pure_text: PASS"
    echo "RESULT: PASS"
    exit 0
else
    echo "agent_pure_text: FAIL"
    echo "RESULT: FAIL"
    exit 1
fi
