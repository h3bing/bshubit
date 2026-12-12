#!/bin/bash
# LLM 传输联机门禁（TLS 档）：本地 mock（127.0.0.1，自签 2048 位）跑「https」行的十六条路径 ——
# 无信任库硬失败、握手+密封往返、回填二轮、TLS 里的非 2xx、不受信证书、端口未监听、
# 跨记录的大请求、跨记录的大响应（定长一档、分帧一档）、对面发完 close_notify 才收摊、
# 对面掐流（第一个字节之前、声明长度之前）、握手没走完就被掐（裸监听 accept 完就 RST）。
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
import json, os, socket, struct, sys, ssl, threading, time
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
# 收的一侧两档共用的体：与驱动里 __s9_hay 同一生成式（第 i 个字符 = 'a' + i mod 26）。
# 周期 26 不整除一条记录的明文上限 16384，所以「长度凑对但中间错位」会改字符 —— 全 'x' 填对错位是瞎的。
HAY = "".join(chr(97 + (i % 26)) for i in range(40000))
BIG = {"choices": [{"message": {"role": "assistant", "content": HAY}, "finish_reason": "stop"}],
       "usage": {"prompt_tokens": 1, "completion_tokens": 1}}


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
        blob = json.dumps(req, ensure_ascii=False)
        # 收的一侧：BIGHAY 走定长、BIGCHUNK 走分帧，两者体都是 HAY（40000 字节，跨三条记录）。
        # 判在 CHUNK 之前：BIGCHUNK 这个串里含 CHUNK，晚一步就被小档截走。
        if "BIGHAY" in blob:
            self.reply(200, BIG)
            return
        if "BIGCHUNK" in blob:
            self.reply_chunked_blocks(200, BIG)
            return
        if "CHUNK" in blob:
            self.reply_chunked(200, CHUNKED)
            return
        # 跨记录档：把**对面真正读到的体长**回进 content。客户端只发得出一条记录时，
        # 这里根本凑不满 Content-Length（读不到就挂在 rfile.read 上），所以这一格同时
        # 是「发全了」与「发的是那么多字节」两件事的对端口径。
        if "BIGPAD" in blob:
            self.reply(200, {"choices": [{"message": {"role": "assistant", "content": "got=%d" % n},
                                          "finish_reason": "stop"}],
                             "usage": {"prompt_tokens": 1, "completion_tokens": 1}})
            return
        if "SHORTCLOSE" in blob:
            self.reply_short(200, 5000, 900)
            return
        # 掐流两档（来历见 bug.md §71）：RST 让对面的 recv **报错**而不是读到 EOF，
        # 撞的是 60 秒超时墙那一族事件，只是它不用等 60 秒就能在门禁里复现。
        if "RSTNOW" in blob:
            self.abort()
            return
        if "RSTBODY" in blob:
            self.reply_rst(200, 5000, 900)
            return
        has_tool = any(m.get("role") == "tool" for m in req.get("messages", []))
        self.reply(200, DONE if has_tool else CALL)

    def abort(self):
        # SO_LINGER(1,0) 之后的 close() 不发 close_notify、也不走完 TLS 收尾，直接把连接
        # 掐成 RST：对面下一次 recv 得到 ECONNRESET。这一档要的就是「fd 上报错」这一族，
        # 而不是 reply_short 那一档的「对面按规矩收了尾」—— 两族事件的判决不一样。
        self.close_connection = True
        self.connection.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
        try:
            self.connection.close()
        except OSError:
            pass

    def reply_rst(self, code, declared, sent):
        # 头与一部分体已在对面手里，然后 RST：声明 5000、只写 900。
        # 那 0.4 秒不是礼貌等待，是让对面的 recv 先把这 900 字节取进自己的缓冲 ——
        # RST 一到，内核还没交出去的字节会被丢掉，那一格读到的就不再是这一族事件了。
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

    def reply_short(self, code, declared, sent):
        # 声明 5000 字节的体，只写 900 个就收摊：finish() 那一步走 TLS 收尾，
        # 于是**对端最后一条记录是密封的 close_notify**。这一档要的就是这个形状 ——
        # 公网端点回完 `Connection: close` 就是这么结束的，而它不是错误。
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(declared))
        self.end_headers()
        self.wfile.write(b"x" * sent)
        self.wfile.flush()
        # 只把 TCP 掐断不算这一档：那客户端读到的是 EOF，跟 close_notify 是同码不同 why
        # 的两件事，而这一格要钉的正是「对端自己收了尾」那一条。unwrap() 就是发那条
        # **密封的**告警记录（26 字节的密文），发完等不到我们的那一封，抛错就随它抛。
        try:
            self.connection.unwrap()
        except OSError:
            pass
        self.close_connection = True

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

    def reply_chunked_blocks(self, code, obj):
        # 与 reply_chunked 同一套帧（37 字节一帧 + trailer 收尾），**不同处在落线方式**：
        # 先把整条 chunked 流编好，再按 5000 字节一块 SSL_write。于是记录边界落在
        # 帧中间（5000 / 37 不整除），而帧边界又落在记录中间 —— 客户端要跨边界续走游标。
        # 小档 reply_chunked 做不到这件事：那里一帧就是一块，两种边界是对齐的。
        body = json.dumps(obj, ensure_ascii=False).encode()
        stream = bytearray()
        i = 0
        while i < len(body):
            piece = body[i:i + 37]
            stream += b"%x\r\n" % len(piece) + piece + b"\r\n"
            i += 37
        stream += b"0\r\nX-Mock-Trailer: 1\r\n\r\n"
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()
        for j in range(0, len(stream), 5000):
            self.wfile.write(stream[j:j + 5000])
        self.close_connection = True

    def log_message(self, *a):
        pass


def rst_listener(port):
    # 一个**不做 TLS** 的裸监听：accept 之后 0.05 秒把连接直接掐成 RST。客户端在握手中途
    # recv 报错，这是「握手没走完就断了」那一族事件 —— 判决必须留在 -162，不许滑到记录层，
    # 也不许被兜底那句「握手或记录收发失败」含糊过去（bug.md §71）。
    ls = socket.socket()
    ls.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    ls.bind(("127.0.0.1", port))
    ls.listen(8)
    while True:
        try:
            conn, _ = ls.accept()
        except OSError:
            return
        time.sleep(0.05)
        conn.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
        conn.close()


if len(sys.argv) > 4:
    threading.Thread(target=rst_listener, args=(int(sys.argv[4]),), daemon=True).start()

srv = HTTPServer(("127.0.0.1", int(sys.argv[1])), H)
ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
ctx.load_cert_chain(sys.argv[2], sys.argv[3])
# 只留本层唯一 offer 的套件：换成别的 = 门禁在考一个我们根本没实现的东西
ctx.set_ciphers("AES256-GCM-SHA384")
ctx.minimum_version = ssl.TLSVersion.TLSv1_2
ctx.maximum_version = ssl.TLSVersion.TLSv1_2
if os.environ.get('BS_TLS13') not in (None, '', '0'):
    ctx.maximum_version = ssl.TLSVersion.MAXIMUM_SUPPORTED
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

python3 "$MOCK" 18443 "$PKI/good.pem" "$PKI/good.key" 18446 > "$LOGA" 2>&1 &
SRVA=$!
python3 "$MOCK" 18444 "$PKI/other.pem" "$PKI/other.key" > "$LOGB" 2>&1 &
SRVB=$!
trap 'kill $SRVA $SRVB 2>/dev/null; rm -rf "$PKI"; rm -f "$MOCK" "$GOT" "$EXP" "$LOGA" "$LOGB"' EXIT
if ! wait_port 18443 || ! wait_port 18444 || ! wait_port 18446; then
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
s9 err=0 finish=1 got=40000 want=40000 over_ring=1 exact=1
s10 err=0 finish=1 got=40000 want=40000 exact=1
s11 err=-54 close_said=1 record_blamed=0
s12 err=-53 headless=1 record_blamed=0
s13 err=-54 broke=1 record_blamed=0
s14 err=-162 hs_break=1 record_blamed=0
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
    echo "agent_https_roundtrip: OK (13/13)"
    exit 0
fi
echo "FAIL agent_https_roundtrip 输出不一致:"
diff -u "$EXP" "$GOT"
exit 1
