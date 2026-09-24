#!/bin/bash
# LLM 传输联机门禁：本地 mock（127.0.0.1）跑 HTTP 往返，验证读环、回填、非 2xx、连接拒绝。
# 与 run.sh 分开，因为门禁主链必须断网可重放、且每例 30s 上限；这里只碰 127.0.0.1，不出公网。
# 用法: bash tests/agent_http_roundtrip.sh
cd "$(dirname "$0")/.." || exit 1

MOCK=$(mktemp)
GOT=$(mktemp)
LOG=$(mktemp)
EXP=$(mktemp)
trap 'rm -f "$MOCK" "$GOT" "$LOG" "$EXP"' EXIT

cat > "$MOCK" <<'PY'
import json, sys
from http.server import BaseHTTPRequestHandler, HTTPServer

CALL = {"choices": [{"message": {"role": "assistant", "content": None, "tool_calls": [
    {"id": "call_1", "type": "function", "function": {
        "name": "write",
        # 键间留空格：回填必须保住这段不透明文本的原样字节
        "arguments": json.dumps({"path": "a.bs", "content": "fn main() -> I32:\n    return 0\n"})}}]},
    "finish_reason": "tool_calls"}], "usage": {"prompt_tokens": 15, "completion_tokens": 12}}
DONE = {"choices": [{"message": {"role": "assistant", "content": "已完成"}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 20, "completion_tokens": 3}}


class H(BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length", "0"))
        req = json.loads(self.rfile.read(n) or b"{}")
        if self.path != "/v1/chat/completions":
            self.reply(404, {"error": {"message": "no such path " + self.path}})
            return
        if not isinstance(req.get("messages"), list):
            self.reply(400, {"error": {"message": "messages missing"}})
            return
        has_tool = any(m.get("role") == "tool" for m in req["messages"])
        self.reply(200, DONE if has_tool else CALL)

    def reply(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


HTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
PY

python3 "$MOCK" 18781 > "$LOG" 2>&1 &
SRV=$!
for _ in $(seq 1 50); do
    if curl -s -m 1 -o /dev/null "http://127.0.0.1:18781/v1/chat/completions" 2>/dev/null; then break; fi
    sleep 0.1
done
if ! kill -0 "$SRV" 2>/dev/null; then
    echo "FAIL mock 未能启动:"; cat "$LOG"; exit 1
fi

timeout 60 bin/bshost tests/fixtures/agent_http_driver.bs --run --quiet > "$GOT" 2>&1
RC=$?
kill "$SRV" 2>/dev/null; wait "$SRV" 2>/dev/null

cat > "$EXP" <<'EXP_TEXT'
h1 err=0 finish=2 tok=27 call=call_1 name=write
h1 args_keeps_spacing=1
h2 err=0 finish=1 content=[已完成] calls_null=1
h3 err=-53 diag_has_status=1
h4 err=-52
h5 count=0
EXP_TEXT

if [ $RC -ne 0 ]; then
    echo "FAIL 驱动退出码 $RC:"; cat "$GOT"; exit 1
fi
if diff -u "$EXP" "$GOT" > /dev/null; then
    echo "agent_http_roundtrip: OK (6/6)"
    exit 0
fi
echo "FAIL agent_http_roundtrip 输出不一致:"
diff -u "$EXP" "$GOT"
exit 1
