#!/usr/bin/env bash
# ================================================================
# 文生图联机门禁：本地 mock（127.0.0.1）跑 images/generations 往返。
#
# 为什么单独一道门而不是塞进 run.sh：run.sh 的主链必须断网可重放、每例 30s 上限；
# 这里只碰 127.0.0.1、不出公网，所以可以放在门禁层。
#
# 判据（任何一条不成立即红）：
#   · 请求体确实是 OpenAI 兼容形状（model / prompt / response_format=b64_json / size / n）
#   · b64_json 分支落出的文件是真 PNG（魔数 89 50 4E 47）且字节数与 mock 给的一致
#   · url 分支如实回地址、**不落盘**（不假装下载）
#   · 端点 error 对象必须失败且原文带出
#   · 缺 prompt / 缺 out 当场回 schema 错（不该发出请求）
#   · 密钥（BSAGENT_IMAGE_KEY）**不得出现在任何输出里**
#
# 用法: bash tests/agent_image_roundtrip.sh
# ================================================================
set -u
cd "$(dirname "$0")/.." || exit 1

PORT=18782
MOCK=$(mktemp)
GOT=$(mktemp)
LOG=$(mktemp)
EXP=$(mktemp)
REQ=$(mktemp)
# 工作区放在**仓内**：门禁不该往系统临时目录写（Windows 上受沙箱/权限限制，
# 实测往 %TEMP% 落盘会「打不开输出」，那是环境限制不是工具缺陷）。
WS=".temp/agent_image_gate"
rm -rf "$WS"; mkdir -p "$WS"
trap 'rm -f "$MOCK" "$GOT" "$LOG" "$EXP" "$REQ"; rm -rf "$WS"' EXIT

cat > "$MOCK" <<'PY'
import base64, json, sys
from http.server import BaseHTTPRequestHandler, HTTPServer

# 1x1 真 PNG（IHDR 1x1 8bit RGB + IDAT + IEND），69 字节
PNG_B64 = ("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4z8AAAAMBAQDJ"
           "/pLvAAAAAElFTkSuQmCC")

REQLOG = sys.argv[2]


class H(BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(n) or b"{}"
        with open(REQLOG, "ab") as f:
            f.write(self.path.encode() + b"\t" + self.headers.get("Authorization", "").encode()
                    + b"\t" + raw + b"\n")
        if self.path != "/v1/images/generations":
            self.reply(404, {"error": {"message": "no such path " + self.path}})
            return
        try:
            req = json.loads(raw)
        except ValueError:
            self.reply(400, {"error": {"message": "bad json"}})
            return
        prompt = req.get("prompt")
        if not isinstance(prompt, str) or not prompt:
            self.reply(400, {"error": {"message": "prompt missing"}})
            return
        if req.get("response_format") != "b64_json":
            self.reply(400, {"error": {"message": "response_format must be b64_json"}})
            return
        if prompt == "ERR":
            self.reply(400, {"error": {"message": "model not found"}})
            return
        if prompt == "URL":
            self.reply(200, {"data": [{"url": "https://example.invalid/pic.png"}]})
            return
        self.reply(200, {"created": 1, "data": [{"b64_json": PNG_B64}]})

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

python3 "$MOCK" "$PORT" "$REQ" > "$LOG" 2>&1 &
SRV=$!
for _ in $(seq 1 50); do
    if python3 tests/tools/http_ready.py "http://127.0.0.1:$PORT/v1/images/generations"; then break; fi
    sleep 0.1
done
if ! kill -0 "$SRV" 2>/dev/null; then
    echo "FAIL mock 未能启动:"; cat "$LOG"; echo "RESULT: FAIL"; exit 1
fi

# 工作区必须是**绝对路径**：tool_path_resolve_into 对相对路径直接回 -31。
case "$(uname -s)" in
  MINGW*|MSYS*|CYGWIN*) WSABS=$(cd "$WS" && pwd -W) ;;
  *)                    WSABS=$(cd "$WS" && pwd) ;;
esac
echo "工作区: $WSABS"

KEY="sk-gate-secret-do-not-leak"
# Windows 上 bshost 冷编译该驱动（含 import 闭包）比 Linux 慢得多，60 秒会把
# 正常驱动掐成 124（实测 >60s）；放宽到 180（门自身上限也随之放宽）。
env BSH_IMAGE_GATE_WS="$WSABS" \
    BSAGENT_IMAGE_HOST="127.0.0.1" \
    BSAGENT_IMAGE_PORT="$PORT" \
    BSAGENT_IMAGE_TLS="0" \
    BSAGENT_IMAGE_MODEL="mock-image-1" \
    BSAGENT_IMAGE_KEY="$KEY" \
    timeout 180 bin/bshost tests/fixtures/agent_image_driver.bs --run --quiet > "$GOT" 2>&1
RC=$?
kill "$SRV" 2>/dev/null; wait "$SRV" 2>/dev/null

cat > "$EXP" <<'EXP_TEXT'
i1 ok=1 code=0 said=1 png=1 size=69 good=1
i2 ok=1 code=0 url=1 nofile=1 good=1
i3 ok=0 code=-4 said=1 good=1
i4 ok=0 code=-3 said=1 good=1
i5 ok=0 code=-3 said=1 good=1
fails=0
EXP_TEXT

fail() { echo "FAIL $1"; echo "RESULT: FAIL"; exit 1; }

if [ "$RC" -ne 0 ]; then
    echo "FAIL 驱动退出码 $RC:"; cat "$GOT"; echo "RESULT: FAIL"; exit 1
fi
if ! diff -u "$EXP" "$GOT" > /dev/null; then
    echo "FAIL 驱动输出与判据不一致:"; diff -u "$EXP" "$GOT"; echo "RESULT: FAIL"; exit 1
fi

# 请求体形状：三次联网调用（i1/i2/i3）都要带对 model/prompt/response_format，
# 且 Authorization 头确实是 Bearer <key>（密钥进得了线，但进不了输出）。
nreq=$(wc -l < "$REQ" | tr -d ' ')
[ "$nreq" = "3" ] || fail "联网请求数应为 3（i1/i2/i3），实得 $nreq"
if ! grep -q '"response_format":"b64_json"' "$REQ"; then
    fail "请求体缺 response_format=b64_json"
fi
if ! grep -q '"model":"mock-image-1"' "$REQ"; then
    fail "请求体缺 model（应取 BSAGENT_IMAGE_MODEL）"
fi
if ! grep -q '"size":"1024x1024"' "$REQ"; then
    fail "请求体缺省 size 应为 1024x1024"
fi
if ! grep -q '"n":1' "$REQ"; then
    fail "请求体缺省 n 应为 1"
fi
if ! grep -q "Bearer $KEY" "$REQ"; then
    fail "请求未带 Authorization: Bearer <key>"
fi

# 密钥永不外泄：驱动的任何输出里都不得出现 key 本身。
if grep -q "$KEY" "$GOT"; then
    fail "密钥出现在工具返回文本里（泄漏）"
fi

echo "agent_image_roundtrip: OK（5 臂 + 请求体形状 + 密钥不外泄）"
echo "RESULT: PASS"
exit 0
