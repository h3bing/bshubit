#!/bin/bash
# ================================================================
# WS 控制面门禁（D-42 + D-51）：--listen 下取消能**在帧边界上**打断正在跑的 prompt
# ================================================================
# 背景：`ag_serve_ws` 原先「读一帧 → 派发（可能跑一整轮）→ 回一帧」，派发期间没人读
# socket，于是 session/cancel / session/permission 永远排不到。修法：起一条读线程把
# 所有帧推进 ctrl 队列（与 stdio 同构），主循环从 pend/ctrl 取帧派发；orch_run 期间
# host_poll_control 取取消/审批。D-51 又把取消下沉到 SSE 读环的帧边界：每交一帧问一次
# 控制面，于是取消不必等整段响应收完。
#
# 判据：mock 是**真流式**端点（头先到，每 0.3 秒一帧，最多 40 帧），prompt 带
#      stream:1；0.5 秒后发 session/cancel，必须在 3 秒内收到 id=3 的响应且
#      cancelled:true 或业务码 -76。收满 12 秒才回取消 ⇒ 判红。
# ================================================================
cd "$(dirname "$0")/.." || exit 1
W=/tmp/bs_ws_gate
rm -rf "$W"; mkdir -p "$W/store" "$W/ws"
PORT=$((20000 + RANDOM % 20000))
LLM=$((PORT + 1))

cat > /tmp/bs_ws_gate_llm.py <<'PY'
import json, sys, time
from http.server import BaseHTTPRequestHandler, HTTPServer

class H(BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length", "0"))
        self.rfile.read(n)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()
        self.wfile.flush()
        for _ in range(40):
            f = b'data: {"choices":[{"delta":{"content":"x"}}]}\r\n\r\n'
            self.wfile.write(b"%x\r\n" % len(f) + f + b"\r\n")
            self.wfile.flush()
            time.sleep(0.3)
        f = b'data: [DONE]\r\n\r\n'
        self.wfile.write(b"%x\r\n" % len(f) + f + b"\r\n")
        self.wfile.write(b"0\r\n\r\n")
        self.close_connection = True

    def log_message(self, *a):
        pass

HTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
PY
python3 /tmp/bs_ws_gate_llm.py "$LLM" >/dev/null 2>&1 &
LLMPID=$!
trap 'kill $LLMPID 2>/dev/null' EXIT
sleep 0.5

./bin/bsagent --listen "$PORT" --store "$W/store" --account a --ws "$W/ws" \
  --model scripted --transport http --host 127.0.0.1 --port "$LLM" \
  --path /v1/chat/completions >/dev/null 2>"$W/err.log" &
APID=$!

cat > /tmp/bs_ws_gate_client.py <<'PY'
import json, sys, time
import websockets, asyncio

port = int(sys.argv[1])

async def main():
    uri = "ws://127.0.0.1:%d" % port
    for _ in range(50):
        try:
            ws = await websockets.connect(uri)
            break
        except Exception:
            await asyncio.sleep(0.1)
    else:
        return 2
    async def send(obj):
        await ws.send(json.dumps(obj))
    async def recv_id(want, timeout=10):
        end = time.time() + timeout
        while time.time() < end:
            try:
                msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=max(0.1, end - time.time())))
            except Exception:
                return None
            if msg.get("id") == want:
                return msg
        return None
    await send({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
    if not await recv_id(1):
        return 3
    await send({"jsonrpc": "2.0", "id": 2, "method": "session/new", "params": {"id": "s1"}})
    if not await recv_id(2):
        return 4
    t0 = time.time()
    await send({"jsonrpc": "2.0", "id": 3, "method": "session/prompt",
                "params": {"id": "s1", "text": "slow", "goal": "read", "stream": 1}})
    await asyncio.sleep(0.5)
    await send({"jsonrpc": "2.0", "id": 4, "method": "session/cancel", "params": {"id": "s1"}})
    r = await recv_id(3, timeout=10)
    dt = time.time() - t0
    if r is None:
        return 5
    res = r.get("result") or {}
    err = (r.get("error") or {}).get("data") or {}
    # 取消被观察到：要么 result.cancelled，要么业务码 -76（ORCH_ERR_CANCEL）。
    # dt < 3：mock 每 0.3 秒一帧，取消在 0.5 秒发出，最晚在下一帧（~0.6 秒）被
    # 读环看到；3 秒是给调度/慢机留的余量。收满 12 秒才回取消则判红。
    ok = (bool(res.get("cancelled")) or err.get("code") == -76) and dt < 3.0
    print("cancel=%s code=%s dt=%.2f" % (res.get("cancelled"), err.get("code"), dt))
    await ws.close()
    return 0 if ok else 6

sys.exit(asyncio.run(main()))
PY

# 不要在这里用 /dev/tcp 探活：`ag_serve_ws` 只 accept **一次**，探活那条连接会被
# 当成客户端、握手失败后进程退出，真正的客户端就再也连不上了。
# 让客户端自己重试（它已有 50 × 0.1s 的重连循环）。

python3 /tmp/bs_ws_gate_client.py "$PORT"
RC=$?
kill $APID 2>/dev/null
wait $APID 2>/dev/null

if [ "$RC" -eq 0 ]; then
    echo "PASS: WS 取消在帧边界打断 prompt"
    echo "RESULT: PASS"
    exit 0
fi
echo "FAIL: WS 取消没生效（rc=$RC）"
tail -5 "$W/err.log" 2>/dev/null
echo "RESULT: FAIL"
exit 1
