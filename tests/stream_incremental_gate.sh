#!/bin/bash
# ================================================================
# 真增量流式门禁（D-51）：首片必须**早于**整段响应收满
# ================================================================
# 背景：文本增量的链路（钩子 → ui/event → bs --stream）早已通了，但传输层是
# 「先把整个 body 读完再解析」，于是所谓增量只是「收完后按序吐出」，首字延迟没有降。
# 2026-12-26 把 SSE 帧级解码下沉到报文层（`llm_wire_stream_drain`）：读环每收一段
# 就把完整的 `data:` 帧交给 provider，provider 取 content 调 delta 钩子；终点解析
# 仍只有 `llm_resp_parse_sse` 一处（`LLM_SSE_STREAM_FED` 保证同一片不吐两遍）。
#
# 判据：mock 先发响应头，再隔 300ms 发第 1 帧、之后每 250ms 一帧（共 4 片 + [DONE]）。
#   ① 第一片到达 < 总耗时 - 250ms（收满才吐必然违反）
#   ② 第一片 < 900ms（留足调度抖动）
#   ③ 片数恰为 4（增量与收满重放不重复）
#   ④ 合成正文 == "abcd"
# ================================================================
source "$(dirname "$0")/paths.sh"
cd "$(dirname "$0")/.." || exit 1
W="$BSH_TEMP/bs_stream_inc"
rm -rf "$W"; mkdir -p "$W"
PORT=$((20000 + RANDOM % 20000))

cat > "$W/mock.py" <<'PY'
import sys, time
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
        time.sleep(0.30)                     # 头先到，第一片晚一点
        frames = [
            b'data: {"choices":[{"delta":{"content":"a"}}]}\r\n\r\n',
            b'data: {"choices":[{"delta":{"content":"b"}}]}\r\n\r\n',
            b'data: {"choices":[{"delta":{"content":"c"}}]}\r\n\r\n',
            b'data: {"choices":[{"delta":{"content":"d"}}]}\r\n\r\n',
            b'data: [DONE]\r\n\r\n',
        ]
        for f in frames:
            self.wfile.write(b"%x\r\n" % len(f) + f + b"\r\n")
            self.wfile.flush()
            time.sleep(0.25)
        self.wfile.write(b"0\r\n\r\n")
        self.close_connection = True

    def log_message(self, *a):
        pass

HTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
PY
python3 "$W/mock.py" "$PORT" >/dev/null 2>&1 &
MPID=$!
trap 'kill $MPID 2>/dev/null' EXIT
sleep 0.4

BS_STREAM_PORT=$PORT bin/bshost tests/tools/stream_incremental_driver.bs --run > "$W/out.txt" 2> "$W/err.txt"
RC=$?
line=$(grep '^first_ms=' "$W/out.txt" | tail -1)
echo "$line"
if [ -z "$line" ]; then
    echo "FAIL: 驱动没给出读数（rc=$RC）"
    tail -5 "$W/err.txt"
    echo "RESULT: FAIL"
    exit 1
fi

first=$(echo "$line" | sed -n 's/.*first_ms=\([0-9]*\).*/\1/p')
total=$(echo "$line" | sed -n 's/.*total_ms=\([0-9]*\).*/\1/p')
n=$(echo "$line" | sed -n 's/.*deltas=\([0-9]*\).*/\1/p')
content=$(echo "$line" | sed -n 's/.*content=\[\(.*\)\]/\1/p')

ok=1
[ "$RC" -eq 0 ] || ok=0
[ -n "$first" ] && [ -n "$total" ] || ok=0
[ "$n" = "4" ] || ok=0
[ "$content" = "abcd" ] || ok=0
if [ -n "$first" ] && [ -n "$total" ]; then
    [ "$first" -le 900 ] || ok=0
    [ $((total - first)) -ge 250 ] || ok=0
fi

if [ "$ok" = "1" ]; then
    echo "PASS: 首片 $first ms < 收满 $total ms（$n 片，正文 $content）"
    echo "RESULT: PASS"
    exit 0
fi
echo "FAIL: first=$first total=$total deltas=$n content=$content rc=$RC"
tail -5 "$W/err.txt" 2>/dev/null
echo "RESULT: FAIL"
exit 1
