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
import json, socket, struct, sys, time
from http.server import BaseHTTPRequestHandler, HTTPServer

CALL = {"choices": [{"message": {"role": "assistant", "content": None, "tool_calls": [
    {"id": "call_1", "type": "function", "function": {
        "name": "write",
        # 键间留空格：回填必须保住这段不透明文本的原样字节
        "arguments": json.dumps({"path": "a.bs", "content": "fn main() -> I32:\n    return 0\n"})}}]},
    "finish_reason": "tool_calls"}], "usage": {"prompt_tokens": 15, "completion_tokens": 12}}
DONE = {"choices": [{"message": {"role": "assistant", "content": "已完成"}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 20, "completion_tokens": 3}}
# 这一份只由 **chunked** 那一档回：真端点（ModelScope 一类）对 stream=false 照样回分帧，
# 所以两行传输必须各自在真 socket 上走一遍同一台分帧机，而不只在离线考卷里。
CHUNKED = {"choices": [{"message": {"role": "assistant", "content": "分帧完成"}, "finish_reason": "stop"}],
           "usage": {"prompt_tokens": 21, "completion_tokens": 4}}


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
        if "CHUNK" in json.dumps(req, ensure_ascii=False):
            self.reply_chunked(200, CHUNKED)
            return
        # SSE 流式档：真端点对 stream=true 的回法是 text/event-stream + chunked。
        # 这一档同时钉两件事：请求体确实带上了 stream:true，且读环把分帧后的
        # data: 帧合成了一条等价补全（而不是把整个 SSE 正文当 JSON 解析）。
        if "STREAMSSE" in json.dumps(req, ensure_ascii=False):
            self.reply_sse(200)
            return
        # 掐流两档与 TLS 门禁**同名同形状**（RSTNOW / RSTBODY）：同一个 socket 事件在两条
        # 传输行上必须给出同一个码同一句话，两门的 EXP 并排读就是那条口径的凭据（bug.md §71）。
        if "RSTNOW" in json.dumps(req, ensure_ascii=False):
            self.abort()
            return
        if "RSTBODY" in json.dumps(req, ensure_ascii=False):
            self.reply_rst(200, 5000, 900)
            return
        has_tool = any(m.get("role") == "tool" for m in req["messages"])
        self.reply(200, DONE if has_tool else CALL)

    def abort(self):
        # SO_LINGER(1,0) 之后的 close() 直接掐成 RST：对面下一次 recv 得到 ECONNRESET，
        # 而不是读到 EOF。明文这一侧本来就是 hub_recv 的负数，等价于超时那一族事件，
        # 只是门禁等不起 60 秒那一分钟。
        self.close_connection = True
        self.connection.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
        try:
            self.connection.close()
        except OSError:
            pass

    def reply_rst(self, code, declared, sent):
        # 头与一部分体已在对面手里，然后 RST：声明 5000、只写 900。
        # 那 0.4 秒是让对面先把这 900 字节取进自己的缓冲 —— RST 一到，内核还没交出去的字节
        # 会被丢掉，那一格读到的就不再是这一族事件了。
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(declared))
        self.end_headers()
        self.wfile.write(b"x" * sent)
        self.wfile.flush()
        time.sleep(0.4)
        self.abort()

    def reply(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def reply_chunked(self, code, obj):
        # 37 字节一块：一次响应里就有好几帧 + trailer 块，走的是「多帧 + 收尾空行」那条最长的路
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()
        i = 0
        while i < len(body):
            piece = body[i:i + 37]
            self.wfile.write(b"%x\r\n" % len(piece) + piece + b"\r\n")
            i += 37
        self.wfile.write(b"0\r\nX-Mock-Trailer: 1\r\n\r\n")
        self.close_connection = True

    def reply_sse(self, code):
        # 每个事件单独成帧（真端点就是这样滴），末尾 data: [DONE] + 终止块。
        self.send_response(code)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()
        frames = [
            b'data: {"choices":[{"delta":{"content":"\xe6\xb5\x81"}}]}\r\n\r\n',
            b'data: {"choices":[{"delta":{"content":"\xe5\xbc\x8f"}}]}\r\n\r\n',
            b'data: {"choices":[{"delta":{},"finish_reason":"stop"}],'
            b'"usage":{"prompt_tokens":3,"completion_tokens":2}}\r\n\r\n',
            b'data: [DONE]\r\n\r\n',
        ]
        for f in frames:
            self.wfile.write(b"%x\r\n" % len(f) + f + b"\r\n")
            self.wfile.flush()
        self.wfile.write(b"0\r\n\r\n")
        self.close_connection = True

    def log_message(self, *a):
        pass


HTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
PY

python3 "$MOCK" 18781 > "$LOG" 2>&1 &
SRV=$!
for _ in $(seq 1 50); do
    if python3 tests/tools/http_ready.py "http://127.0.0.1:18781/v1/chat/completions"; then break; fi
    sleep 0.1
done
if ! kill -0 "$SRV" 2>/dev/null; then
    echo "FAIL mock 未能启动:"; cat "$LOG"; exit 1
fi

# 2026-12-29 实测：该驱动的 JIT 闭包（19 件工具 + llm/*）单次 --run 约 61 秒；
# 60 秒贴着跑会假红（本次实测 61.12s，输出 10/10 正确）。按 3× 取 180 秒，
# 与 all_gates「上限是实测的推论，不是常量」同一条口径。
timeout 180 bin/bshost tests/fixtures/agent_http_driver.bs --run --quiet > "$GOT" 2>&1
RC=$?
kill "$SRV" 2>/dev/null; wait "$SRV" 2>/dev/null

cat > "$EXP" <<'EXP_TEXT'
h1 err=0 finish=2 tok=27 call=call_1 name=write
h1 args_keeps_spacing=1
h2 err=0 finish=1 content=[已完成] calls_null=1
h3 err=-53 diag_has_status=1
h4 err=-52
h5 chunked err=0 finish=1 content=[分帧完成] calls_null=1
h9 stream err=0 finish=1 content=[流式] tok=5
h7 err=-53 headless=1 record_blamed=0
h8 err=-54 broke=1 record_blamed=0
h6 count=0
EXP_TEXT

if [ $RC -ne 0 ]; then
    echo "FAIL 驱动退出码 $RC:"; cat "$GOT"; exit 1
fi
if diff -u "$EXP" "$GOT" > /dev/null; then
    # 10 行 = h1 两行 + h2..h5 + h9（SSE 流式）+ h7 + h8 + h6。h7/h8 是掐流两档，
    # 与 https 门的 s12/s13 逐条对齐 —— 「同一个 socket 事件在两条传输行上同一个码
    # 同一句话」这句话的凭据就是这两门 EXP 并排读（bug.md §71）
    echo "agent_http_roundtrip: OK (10/10)"
    exit 0
fi
echo "FAIL agent_http_roundtrip 输出不一致:"
diff -u "$EXP" "$GOT"
exit 1
