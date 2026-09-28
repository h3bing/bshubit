#!/bin/bash
# LLM 传输联机门禁（TLS 档）：本地 mock（127.0.0.1，自签 2048 位）跑「https」行的七条路径 ——
# 无信任库硬失败、握手+密封往返、回填二轮、TLS 里的非 2xx、不受信证书、端口未监听、跨记录的大请求。
# 与 run.sh 分开：门禁主链必须**断网**可重放（只碰 127.0.0.1，不出公网），且每例 30s 上限。
# 证书每次现签：仓库自带的 tests/pki_gen.py 是 1024 位测试密钥，openssl 3.x 不肯用它当服务端。
# 用法: bash tests/agent_https_roundtrip.sh
cd "$(dirname "$0")/.." || exit 1

PKI=$(mktemp -d)
MOCK=$(mktemp)
GOT=$(mktemp)
EXP=$(mktemp)
LOGA=$(mktemp)
LOGB=$(mktemp)
trap 'rm -rf "$PKI"; rm -f "$MOCK" "$GOT" "$EXP" "$LOGA" "$LOGB"' EXIT

mint() {  # mint CN SAN
    openssl req -x509 -newkey rsa:2048 -nodes -keyout "$PKI/$1.key" -out "$PKI/$1.pem" \
        -days 3000 -subj "/CN=$1" \
        -addext "subjectAltName=$3" \
        -addext "basicConstraints=critical,CA:TRUE" \
        -addext "keyUsage=critical,digitalSignature,keyEncipherment,keyCertSign" \
        -addext "extendedKeyUsage=serverAuth" >/dev/null 2>&1
}
mint good "127.0.0.1" "IP:127.0.0.1,DNS:localhost"
# 另一把键、另一个名字：它**不在** good 装成的信任库里，链判决必须在应用数据之前挡住它
mint other "127.0.0.1" "IP:127.0.0.1,DNS:localhost"

cat > "$MOCK" <<'PY'
import json, sys, ssl
from http.server import BaseHTTPRequestHandler, HTTPServer

CALL = {"choices": [{"message": {"role": "assistant", "content": None, "tool_calls": [
    {"id": "call_1", "type": "function", "function": {
        "name": "write",
        # 键间留空格：回填必须保住这段不透明文本的原样字节（与 http 档同一判据）
        "arguments": json.dumps({"path": "a.bs", "content": "fn main() -> I32:\n    return 0\n"})}}]},
    "finish_reason": "tool_calls"}], "usage": {"prompt_tokens": 15, "completion_tokens": 12}}
DONE = {"choices": [{"message": {"role": "assistant", "content": "已完成"}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 20, "completion_tokens": 3}}
# 见 CHUNK 标记即回 chunked：TLS 那一侧的每一条记录边界都可能切在帧中间，
# 所以分帧机必须在**密封记录**的节奏上再走一遍（与 http 档同一判据、同一份实现）
CHUNKED = {"choices": [{"message": {"role": "assistant", "content": "分帧完成"}, "finish_reason": "stop"}],
           "usage": {"prompt_tokens": 21, "completion_tokens": 4}}


class H(BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length", "0"))
        req = json.loads(self.rfile.read(n) or b"{}")
        # 凭据必须出现在请求头里：这是「auth 只进头、不进正文」的可观测面
        if self.headers.get("Authorization") != "Bearer SUPERSECRET-ONLY-IN-HEADER-9137":
            self.reply(401, {"error": {"message": "bad auth"}})
            return
        if self.path != "/v1/chat/completions":
            self.reply(404, {"error": {"message": "no such path " + self.path}})
            return
        if "CHUNK" in json.dumps(req, ensure_ascii=False):
            self.reply_chunked(200, CHUNKED)
            return
        # 跨记录档：把**对面真正读到的体长**回进 content。客户端只发得出一条记录时，
        # 这里根本凑不满 Content-Length（读不到就挂在 rfile.read 上），所以这一格同时
        # 是「发全了」与「发的是那么多字节」两件事的对端口径。
        if "BIGPAD" in json.dumps(req, ensure_ascii=False):
            self.reply(200, {"choices": [{"message": {"role": "assistant", "content": "got=%d" % n},
                                          "finish_reason": "stop"}],
                             "usage": {"prompt_tokens": 1, "completion_tokens": 1}})
            return
        has_tool = any(m.get("role") == "tool" for m in req.get("messages", []))
        self.reply(200, DONE if has_tool else CALL)

    def reply(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def reply_chunked(self, code, obj):
        # 37 字节一块 + trailer 块收尾：一次响应里好几帧，走的正是「多帧 + 空行」那条最长的路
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

    def log_message(self, *a):
        pass


srv = HTTPServer(("127.0.0.1", int(sys.argv[1])), H)
ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
ctx.load_cert_chain(sys.argv[2], sys.argv[3])
# 只留本层唯一 offer 的套件：换成别的 = 门禁在考一个我们根本没实现的东西
ctx.set_ciphers("AES256-GCM-SHA384")
ctx.minimum_version = ssl.TLSVersion.TLSv1_2
ctx.maximum_version = ssl.TLSVersion.TLSv1_2
srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
srv.serve_forever()
PY

wait_port() {
    for _ in $(seq 1 50); do
        if (exec 3<>/dev/tcp/127.0.0.1/"$1") 2>/dev/null; then exec 3<&- ; exec 3>&-; return 0; fi
        sleep 0.1
    done
    return 1
}

python3 "$MOCK" 18443 "$PKI/good.pem" "$PKI/good.key" > "$LOGA" 2>&1 &
SRVA=$!
python3 "$MOCK" 18444 "$PKI/other.pem" "$PKI/other.key" > "$LOGB" 2>&1 &
SRVB=$!
trap 'kill $SRVA $SRVB 2>/dev/null; rm -rf "$PKI"; rm -f "$MOCK" "$GOT" "$EXP" "$LOGA" "$LOGB"' EXIT
if ! wait_port 18443 || ! wait_port 18444; then
    echo "FAIL TLS mock 未能启动:"; cat "$LOGA" "$LOGB"; exit 1
fi

: > "$GOT"
S_MODE=notrust S_CA="$PKI/good.pem" S_BAD_CA="$PKI/absent-bundle.pem" \
    timeout 90 bin/bshost tests/fixtures/agent_https_driver.bs --run --quiet >> "$GOT" 2>&1
RC=$?
S_CA="$PKI/good.pem" S_BAD_CA="$PKI/absent-bundle.pem" \
    timeout 90 bin/bshost tests/fixtures/agent_https_driver.bs --run --quiet >> "$GOT" 2>&1
RC=$((RC + $?))

cat > "$EXP" <<'EXP_TEXT'
t1 err=-52 open_reason=-161
s1 err=0 finish=2 tok=27 call=call_1 name=write
s1 args_keeps_spacing=1
s2 err=0 finish=1 content=[已完成] calls_null=1
s3 err=-53 diag_has_status=1
s4 err=-162 chain_said=1
s5 err=-52 open_reason=-52
s6 chunked err=0 finish=1 content=[分帧完成] calls_null=1
s8 err=0 finish=1 sent=20146 over_record=1 got_equals=1
s7 count=0
EXP_TEXT

if [ $RC -ne 0 ]; then
    echo "FAIL 驱动退出码 $RC:"; cat "$GOT"; exit 1
fi
# 凭据红线：auth 承载密钥，任何一行输出里出现它都是事故
if grep -q "SUPERSECRET" "$GOT"; then
    echo "FAIL 诊断里漏出了凭据"; exit 1
fi
if diff -u "$EXP" "$GOT" > /dev/null; then
    echo "agent_https_roundtrip: OK (10/10)"
    exit 0
fi
echo "FAIL agent_https_roundtrip 输出不一致:"
diff -u "$EXP" "$GOT"
exit 1
