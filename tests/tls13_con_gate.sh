#!/usr/bin/env bash
# ================================================================
# TLS 1.3 客户端端到端门禁（2026-12-11 加，plans/tls13_integration.md 阶段 1）
# ================================================================
# 裁判是**外部实现**：本机 `openssl s_server -tls1_3`。本仓只当客户端。
# 三档，缺一档都不算判：
#   ① 正路：真 CA + localhost ⇒ 握手完成、发出 HTTP 请求、读回响应字节；
#   ② 负路：空信任锚 ⇒ 必须打开失败，且分档是 -9（证书链）；
#   ③ 负路：错主机名 ⇒ 同样必须 -9。
# ②③ 是①的对照臂：只有①绿的话，「永远返回成功」也会绿。
# ★本门判的是**能互通**，不是「TLS 实现完整」：0x1301 之外的套件、HRR、
#   客户端证书都在模块头注明拒。
# 用法: bash tests/tls13_con_gate.sh
source "$(dirname "$0")/paths.sh"
set -u
cd "$(dirname "$0")/.." || exit 1
[ -x bin/bshost ] || { echo "!! 交付件缺席（bin/bshost）"; echo "RESULT: FAIL"; exit 1; }
command -v openssl >/dev/null 2>&1 || { echo "!! openssl 缺席：外部裁判不在场即红"; echo "RESULT: FAIL"; exit 1; }
command -v python3 >/dev/null 2>&1 || { echo "!! python3 缺席"; echo "RESULT: FAIL"; exit 1; }
W=$(mktemp -d "$BSH_TEMP/bshub_tls13.XXXXXX") || { echo "RESULT: FAIL"; exit 1; }
SPID=0
SPID2=0
SPID3=0
SPID4=0
SPID5=0
cleanup() {
    if [ "$SPID" != 0 ]; then kill "$SPID" 2>/dev/null; fi
    if [ "$SPID2" != 0 ]; then kill "$SPID2" 2>/dev/null; fi
    if [ "$SPID3" != 0 ]; then kill "$SPID3" 2>/dev/null; fi
    if [ "$SPID4" != 0 ]; then kill "$SPID4" 2>/dev/null; fi
    if [ "$SPID5" != 0 ]; then kill "$SPID5" 2>/dev/null; fi
    rm -rf "$W"
}
trap cleanup EXIT

gen() { "$@" >/dev/null 2>&1; }
# ★MSYS/Git Bash 会把 `-subj "/CN=..."` 当成 POSIX 路径改写成 `C:/Program Files/Git/CN=...`
#   ⇒ openssl 报「subject name is not in that format」，证书一步都生成不出来
#   （2026-12-20 Windows 实测）。多写一个前导 '/'（`//CN=...`）MSYS 会还原成 `/CN=...`；
#   非 MSYS 平台保持单斜杠（Linux 上 `//CN=` 不是合法 subject）。
SS="/"
case "$(uname -s 2>/dev/null || echo unknown)" in
    MINGW*|MSYS*|CYGWIN*) SS="//" ;;
esac
# 根 CA → 中间 CA → 叶子：服务端只发「叶子 + 中间」，信任锚只有根。
# 这条形状专门钉「Certificate 消息里不止一张证书」那一格。
if ! gen openssl req -x509 -newkey rsa:2048 -nodes -keyout "$W/ca.key" -out "$W/ca.pem" -subj "${SS}CN=bshubit root CA" -days 2 \
   || ! gen openssl req -newkey rsa:2048 -nodes -keyout "$W/int.key" -out "$W/int.csr" -subj "${SS}CN=bshubit intermediate CA" -addext "basicConstraints=critical,CA:TRUE" -addext "keyUsage=critical,keyCertSign" \
   || ! gen openssl x509 -req -in "$W/int.csr" -CA "$W/ca.pem" -CAkey "$W/ca.key" -CAcreateserial -out "$W/int.pem" -days 2 -sha256 -copy_extensions copy \
   || ! gen openssl req -newkey rsa:2048 -nodes -keyout "$W/srv.key" -out "$W/srv.csr" -subj "${SS}CN=localhost" -addext "subjectAltName=DNS:localhost" \
   || ! gen openssl x509 -req -in "$W/srv.csr" -CA "$W/int.pem" -CAkey "$W/int.key" -CAcreateserial -out "$W/srv.pem" -days 2 -sha256 -copy_extensions copy \
   || ! gen openssl ecparam -name prime256v1 -genkey -noout -out "$W/ec.key" \
   || ! gen openssl req -new -key "$W/ec.key" -out "$W/ec.csr" -subj "${SS}CN=localhost" -addext "subjectAltName=DNS:localhost" \
   || ! gen openssl x509 -req -in "$W/ec.csr" -CA "$W/ca.pem" -CAkey "$W/ca.key" -CAcreateserial -out "$W/ec.pem" -days 2 -sha256 -copy_extensions copy; then
    echo "!! 测试证书生成失败（openssl 版本？）"; echo "RESULT: FAIL"; exit 1
fi
PORT=$(python3 -c 'import socket;s=socket.socket();s.bind(("127.0.0.1",0));print(s.getsockname()[1]);s.close()')
PORT2=$(python3 -c 'import socket;s=socket.socket();s.bind(("127.0.0.1",0));print(s.getsockname()[1]);s.close()')
PORT5=$(python3 -c 'import socket;s=socket.socket();s.bind(("127.0.0.1",0));print(s.getsockname()[1]);s.close()')
PORT4=$(python3 -c 'import socket;s=socket.socket();s.bind(("127.0.0.1",0));print(s.getsockname()[1]);s.close()')
PORT3=$(python3 -c 'import socket;s=socket.socket();s.bind(("127.0.0.1",0));print(s.getsockname()[1]);s.close()')
openssl s_server -tls1_3 -accept "$PORT" -cert "$W/srv.pem" -key "$W/srv.key" -cert_chain "$W/int.pem" -www -quiet >"$W/s.log" 2>&1 &
SPID=$!
openssl s_server -tls1_2 -accept "$PORT2" -cert "$W/srv.pem" -key "$W/srv.key" -cert_chain "$W/int.pem" -www -quiet >"$W/s2.log" 2>&1 &
SPID2=$!
# 第三台：ECDSA(P-256) 证书，专钉 CV 的 ecdsa_secp256r1_sha256 腿
openssl s_server -tls1_3 -accept "$PORT3" -cert "$W/ec.pem" -key "$W/ec.key" -www -quiet >"$W/s3.log" 2>&1 &
SPID3=$!
# 第四台：只支持 P-256 ⇒ 必然发 HelloRetryRequest（CH1 只报 x25519）
openssl s_server -tls1_3 -accept "$PORT4" -cert "$W/srv.pem" -key "$W/srv.key" -cert_chain "$W/int.pem" -groups P-256 -www -quiet >"$W/s4.log" 2>&1 &
SPID4=$!
# 第五台：请求客户端证书（-verify 不强制）⇒ 客户端必须回空 Certificate 并继续
openssl s_server -tls1_3 -accept "$PORT5" -cert "$W/srv.pem" -key "$W/srv.key" -cert_chain "$W/int.pem" -verify 1 -CAfile "$W/ca.pem" -www -quiet >"$W/s5.log" 2>&1 &
SPID5=$!
python3 - "$PORT" "$PORT2" "$PORT3" "$PORT4" "$PORT5" <<'PY'
import socket, sys, time
ports = [int(x) for x in sys.argv[1:]]
for port in ports:
    ok = False
    for _ in range(50):
        try:
            s = socket.create_connection(('127.0.0.1', port), 0.1)
            s.close()
            ok = True
            break
        except OSError:
            time.sleep(0.1)
    if not ok:
        sys.exit(1)
sys.exit(0)
PY
if [ $? -ne 0 ]; then
    echo "!! s_server 没起来"; sed -n '1,5p' "$W/s.log"; echo "RESULT: FAIL"; exit 1
fi

PASS=0; FAIL=0
run() {
    local name="$1"; shift
    local out rc
    out=$(env "$@" bin/bshost tests/probe/tls13_con_probe.bs --run 2>&1); rc=$?
    if [ "$rc" -eq 0 ]; then
        echo "ok   $name: $(printf '%s' "$out" | tail -1)"
        PASS=$((PASS + 1))
    else
        echo "FAIL $name: $(printf '%s' "$out" | tail -2 | tr '\n' '|')"
        FAIL=$((FAIL + 1))
    fi
}

run "正路(真 CA + localhost)" T13_CA="$W/ca.pem" T13_PORT="$PORT"
run "正路(主通道 BS_TLS13=1)"  BS_TLS13=1 T13_MAIN=1 T13_CA="$W/ca.pem" T13_PORT="$PORT"
run "负路(空信任锚)"           T13_PORT="$PORT" T13_EXPECT_FAIL=1
run "负路(错主机名)"           T13_CA="$W/ca.pem" T13_HOST="wrong.example" T13_PORT="$PORT" T13_EXPECT_FAIL=1
run "auto(1.3 服务端真谈 1.3)" BS_TLS13=auto T13_MAIN=1 T13_CA="$W/ca.pem" T13_PORT="$PORT"
run "auto(1.2 服务端回退 1.2)" BS_TLS13=auto T13_MAIN=1 T13_CA="$W/ca.pem" T13_PORT="$PORT2"
run "EC 证书(ECDSA CV)"      T13_CA="$W/ca.pem" T13_PORT="$PORT3"
run "HRR(P-256 重试)"       T13_CA="$W/ca.pem" T13_PORT="$PORT4"
run "客户端证书请求(空表)" T13_CA="$W/ca.pem" T13_PORT="$PORT5"

echo "PASS=$PASS FAIL=$FAIL"
if [ "$FAIL" -eq 0 ] && [ "$PASS" -gt 0 ]; then
    echo "RESULT: PASS"
    exit 0
fi
echo "RESULT: FAIL"
exit 1
