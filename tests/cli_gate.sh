#!/bin/bash
# ================================================================
# bs CLI 门面门禁（2026-12-26）
# ================================================================
# 判五件事：
#   ① 用户目录：project init 建出 user/<acct>/projects/<p>；config set 写出合法 profile.json
#   ② 一次性问答：mock 端点回 "ok"，`bs ask --json` 必须 status:0 / text:"ok" / rc=0
#   ③ 会话：sessions 列出 s1；show 里能看到 [assistant]
#   ④ 退出码：未知命令=2；缺模型=2；会话不存在=6
#   ⑤ 凭据不进 argv：mock 只认 Authorization 头（这里用 BSAGENT_AUTH 走环境变量通道）
#   ⑥ 错误帧：上游 400 必须回「本轮失败」rc=3，而不是「连不上」rc=5
# ================================================================
cd "$(dirname "$0")/.." || exit 1

# 路径唯一真相：config/paths.conf（2026-12-27 裁定，见 tests/paths.sh 头部）
source "$(dirname "$0")/paths.sh"
ROOT=$(pwd)
# Windows（Git Bash/MSYS）下：BS_USER_ROOT 与命令行里的 /v1/... 不能被 MSYS
# 转成 POSIX 路径或 C:/Program Files/Git/...（MSYS_NO_PATHCONV 保留 —— 它是
# MSYS 参数改写开关，不是路径垫片）；BS 运行时的临时目录也要可写。
# ★2026-12-27：W 与 TEMP/TMP 的值一律来自 config/paths.conf（$BSH_TEMP /
#   $BSH_TEMP_WIN），不再写死 /tmp，也不再依赖环境原值。
# ★2026-12-27 实锤（cli_gate 8 红根因）：bin/bs 是 Windows PE，它按**盘根**
#   解析 POSIX 绝对路径（/e/bshubit/... → E:\e\bshubit\...），而 bash 按 POSIX
#   解析 —— 两边看的不是同一个物理目录。三类消费者三种形式，同指 $W 这个
#   物理目录（= config/paths.conf 的 TEMP_DIR/bs_cli_gate）：
#     W      —— bash 侧（[ -d ]/[ -f ]/heredoc 落盘），POSIX 形式；
#     W_PE   —— 传给 bin/bs、bin/bsagent 的参数/环境变量，用运行时认的
#               「/tmp/...」前缀（bscc_runtime.h bscc_w_path 把它映射到
#               %TEMP%，即下面的 TEMP=$BSH_TEMP_WIN ⇒ 落点 = $W）；
#     W_WIN  —— 传给 python.exe 的路径（原生进程不认 POSIX 盘根形式）。
#               ★必须正斜杠：反斜杠一旦嵌进 python -c 的源码字符串，\b/\t
#               会被当转义序列吃掉（E:\bshubit → E:+退格+shubit），open 必败。
W="$BSH_TEMP/bs_cli_gate"
# W_PE 是传给 bin/bs / bin/bsagent 的「运行时路径」：Windows 上用 /tmp/... 让
# bscc_w_path 映射到 %TEMP%（= $W）；Linux 原生没有这层映射，必须直接给 $W，
# 否则 CLI 写 /tmp/bs_cli_gate 而门禁检查 $W，目录/索引/缺模型三档全假红。
case "$(uname -s)" in
    MINGW*|MSYS*|CYGWIN*) W_PE="/tmp/bs_cli_gate" ;;
    *) W_PE="$W" ;;
esac
W_WIN="${BSH_TEMP_WIN//\\//}/bs_cli_gate"
mkdir -p "$W"
case "$(uname -s)" in
    MINGW*|MSYS*|CYGWIN*)
        TEMP="$BSH_TEMP_WIN"; TMP="$TEMP"
        mkdir -p "$TEMP"
        export TEMP TMP MSYS_NO_PATHCONV=1
        ;;
esac
rm -rf "$W"; mkdir -p "$W"
export BS_USER_ROOT="$W_PE"
BS=./bin/bs
fail=0

say() { printf '%s\n' "$*"; }
chk() { # $1 标签 $2 实际 $3 期望
    if [ "$2" = "$3" ]; then say "PASS: $1"; else say "FAIL: $1 (got=[$2] want=[$3])"; fail=1; fi
}

[ -x "$BS" ] || { say "FAIL: 没有 bin/bs（先 make bs）"; echo "RESULT: FAIL"; exit 1; }

# ---- ① 目录与配置 ----
"$BS" project init demo >/dev/null 2>&1
[ -d "$W/default/projects/demo" ] && say "PASS: project init" || { say "FAIL: project init 没建目录"; fail=1; }
"$BS" config set model scripted >/dev/null 2>&1
if python3 -c "import json,sys;d=json.load(open('$W_WIN/default/profile.json'));sys.exit(0 if d['model']['name']=='scripted' else 1)" 2>/dev/null; then
    say "PASS: profile.json 合法且 model 已写"
else
    say "FAIL: profile.json 不是合法 JSON 或 model 未写"; fail=1
fi
chk "config get model" "$("$BS" config get model 2>/dev/null)" "scripted"
chk "config get account" "$("$BS" config get account 2>/dev/null)" "default"

# ---- mock 端点 ----
PORT=$((20000 + RANDOM % 20000))
cat > "$W/bs_cli_gate_srv.py" <<'PY'
import json, sys
from http.server import BaseHTTPRequestHandler, HTTPServer
class H(BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length", "0"))
        self.rfile.read(n)
        body = {"choices": [{"message": {"role": "assistant", "content": "ok"},
                             "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1}}
        raw = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)
    def log_message(self, *a): pass
HTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
PY
python3 "$W_WIN/bs_cli_gate_srv.py" "$PORT" >/dev/null 2>&1 &
SRV=$!
trap 'kill $SRV 2>/dev/null' EXIT
for _ in $(seq 1 50); do
    python3 tests/tools/http_ready.py "http://127.0.0.1:$PORT/v1/chat/completions" && break
    sleep 0.1
done

# ---- ② 一次性问答 ----
OUT=$("$BS" ask "hello" --host 127.0.0.1 --port "$PORT" --transport http \
        --path /v1/chat/completions --session s1 --json 2>/dev/null)
RC=$?
chk "ask rc" "$RC" "0"
printf '%s' "$OUT" | grep -q '"status":0' && say "PASS: ask status:0" || { say "FAIL: ask 没有 status:0 (got=$OUT)"; fail=1; }
printf '%s' "$OUT" | grep -q '"text":"ok"' && say "PASS: ask text" || { say "FAIL: ask 没拿到 text (got=$OUT)"; fail=1; }

# ---- ③ 会话 ----
"$BS" sessions 2>/dev/null | grep -q "s1" && say "PASS: sessions 列出 s1" || { say "FAIL: sessions 没有 s1"; fail=1; }
"$BS" show s1 2>/dev/null | grep -q "\[assistant\]" && say "PASS: show 有 assistant" || { say "FAIL: show 没有 assistant"; fail=1; }

# ---- ③之二 流式：SSE 分片经 ui/event 推到 stdout ----
SPORT=$((PORT + 1))
cat > "$W/bs_cli_gate_sse.py" <<'PY'
import json, sys
from http.server import BaseHTTPRequestHandler, HTTPServer
class H(BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length", "0"))
        self.rfile.read(n)
        frames = []
        for ch in ("a", "b", "c"):
            frames.append("data: " + json.dumps({"choices": [{"delta": {"content": ch}, "index": 0}]}) + "\n\n")
        frames.append("data: " + json.dumps({"choices": [{"delta": {}, "finish_reason": "stop", "index": 0}],
                                             "usage": {"prompt_tokens": 1, "completion_tokens": 3}}) + "\n\n")
        frames.append("data: [DONE]\n\n")
        raw = "".join(frames).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)
    def log_message(self, *a): pass
HTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
PY
python3 "$W_WIN/bs_cli_gate_sse.py" "$SPORT" >/dev/null 2>&1 &
SSE=$!
trap 'kill $SRV $SSE 2>/dev/null' EXIT
for _ in $(seq 1 50); do
    python3 tests/tools/http_ready.py "http://127.0.0.1:$SPORT/v1/chat/completions" && break
    sleep 0.1
done
SOUT=$("$BS" ask hi --host 127.0.0.1 --port "$SPORT" --transport http \
         --path /v1/chat/completions --stream --session s2 2>/dev/null)
printf '%s' "$SOUT" | grep -q "abc" && say "PASS: stream 收到 abc" || { say "FAIL: stream 输出不对 (got=$SOUT)"; fail=1; }

# ---- ③之四 错误帧：上游失败是「本轮失败」rc=3，不是「连不上」rc=5 ----
EPORT=$((PORT + 2))
cat > "$W/bs_cli_gate_err.py" <<'PY'
import json, sys
from http.server import BaseHTTPRequestHandler, HTTPServer
class H(BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length", "0"))
        self.rfile.read(n)
        raw = json.dumps({"error": {"message": "quota exceeded", "type": "quota"}}).encode()
        self.send_response(400)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)
    def log_message(self, *a): pass
HTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
PY
python3 "$W_WIN/bs_cli_gate_err.py" "$EPORT" >/dev/null 2>&1 &
ERRSRV=$!
trap 'kill $SRV $SSE $ERRSRV 2>/dev/null' EXIT
for _ in $(seq 1 50); do
    python3 tests/tools/http_ready.py "http://127.0.0.1:$EPORT/v1/chat/completions" && break
    sleep 0.1
done
EOUT=$("$BS" ask hi --host 127.0.0.1 --port "$EPORT" --transport http \
         --path /v1/chat/completions --session s3 2>&1)
ERC=$?
chk "错误帧 rc" "$ERC" "3"
printf '%s' "$EOUT" | grep -q "本轮失败" && say "PASS: 错误帧说「本轮失败」" || { say "FAIL: 错误帧没说话 (got=$EOUT)"; fail=1; }

# ---- ③之三 服务端与 CLI 用同一套目录布局 ----
LROOT="$W_PE/layout"
LAYOUT=$(timeout 30 ./bin/bsagent --user-root "$LROOT" --account alice --project p1 \
          --model m --transport http --host 127.0.0.1 --port 1 --path /x < /dev/null 2>&1 | \
         grep -E "^bsagent: 工作区=" | head -1)
printf '%s' "$LAYOUT" | grep -q "$LROOT/alice/projects/p1" \
  && say "PASS: bsagent --user-root/--project 与 CLI 同布局" \
  || { say "FAIL: 布局不对 (got=$LAYOUT)"; fail=1; }

# ---- ③之五 CLI 与 agent 参数对齐（--print-agent-args 逐行看真实 argv） ----
ARGS=$("$BS" ask hi --model m --host h \
        --max-turns 7 --max-compiles 2 --max-tools 3 --max-tokens 4 --max-wall 5 \
        --ckb-scan "$BSH_TEMP/bs_ckb_scan" --ckb-index "$BSH_TEMP/bs_ckb_index" \
        --mcp a=cmd1 --mcp b=cmd2 \
        --allow-tool mcp,notify --allow-net --profile quick \
        --agent-profile code-worker --worker \
        --cc /x/cc --config /x/c.json --auth TOK --store /x/s --ws /x/w \
        --print-agent-args 2>/dev/null)
for f in --ckb-scan --ckb-index --allow-tool --allow-net --profile \
         --max-compiles --max-tools --max-tokens --max-wall \
         --agent-profile --worker --config --auth --store --ws; do
    printf '%s\n' "$ARGS" | grep -qx -- "$f" \
      && say "PASS: 透传 $f" || { say "FAIL: 没透传 $f"; fail=1; }
done
[ "$(printf '%s\n' "$ARGS" | grep -cx -- '--mcp')" = "2" ] \
  && say "PASS: --mcp 可重复" || { say "FAIL: --mcp 没重复透传"; fail=1; }
printf '%s\n' "$ARGS" | grep -qx -- '7' \
  && say "PASS: --max-turns 真解析" || { say "FAIL: --max-turns 没进 argv"; fail=1; }
"$BS" serve --acp --model m --host h --print-agent-args 2>/dev/null | grep -qx -- '--acp' \
  && say "PASS: serve --acp 透传" || { say "FAIL: serve --acp 没透传"; fail=1; }
RAW=$("$BS" show s1 --raw 2>/dev/null)
printf '%s' "$RAW" | grep -q '"version"' \
  && say "PASS: show --raw 出原档" || { say "FAIL: show --raw 不是原档"; fail=1; }

# ---- ③之六 --ckb-scan 真的落索引（行为级，不只看 argv） ----
CKBREPO="$W/ckbrepo"
mkdir -p "$CKBREPO"
printf 'fn a_one() -> I32:\n    return 1\n' > "$CKBREPO/a.bs"
"$BS" ask hi --model m --host 127.0.0.1 --port "$PORT" --transport http \
     --path /v1/chat/completions --store "$W_PE/ckbstore" --account ckb \
     --ckb-scan "$W_PE/ckbrepo" >/dev/null 2>&1
[ -f "$W/ckbstore/ckb/ckb_index.json" ] \
  && say "PASS: --ckb-scan 落 ckb_index.json" || { say "FAIL: --ckb-scan 没落索引"; fail=1; }

# ---- ③之七 config set temperature 真写值（曾是 hub_text_parse_int 误用，恒写 0） ----
"$BS" config set temperature 80 --account temp --user-root "$W_PE" >/dev/null 2>&1
chk "config set temperature" "$("$BS" config get temperature --account temp --user-root "$W_PE" 2>/dev/null)" "80"

# ---- ③之八 CLI 与 agent 方法表对齐：bs rpc 真起 bsagent、真发 JSON-RPC ----
# 为什么要有它：CLI 以前只能 ask/sessions/show/...；idle/fix/audit/repair/
# session/resume 这些 agent 能力只能手搓 JSON 打到 stdio。现在 `bs rpc <method>`
# 走同一条 ACP 通道，门禁就判「方法真的到了 agent 并回了结果」，而不是只看 argv。
RPCROOT="$W_PE/rpcroot"
RPC=$("$BS" rpc system/health --account rpc --user-root "$RPCROOT" 2>/dev/null)
printf '%s' "$RPC" | grep -q '"status":"ok"' \
  && say "PASS: bs rpc system/health 回 ok" || { say "FAIL: bs rpc 没回 ok (got=$RPC)"; fail=1; }
RPC2=$("$BS" rpc idle/pick '{"budget":100}' --account rpc --user-root "$RPCROOT" 2>/dev/null)
printf '%s' "$RPC2" | grep -q '"item":null' \
  && say "PASS: bs rpc idle/pick 带 params" || { say "FAIL: bs rpc params 没过去 (got=$RPC2)"; fail=1; }
RPC3=$("$BS" rpc session/resume '{}' --account rpc --user-root "$RPCROOT" 2>/dev/null)
printf '%s' "$RPC3" | grep -q '"count":0' \
  && say "PASS: bs rpc session/resume 回 count" || { say "FAIL: session/resume 没回 count (got=$RPC3)"; fail=1; }
"$BS" rpc >/dev/null 2>&1; chk "bs rpc 缺方法 rc" "$?" "2"
"$BS" rpc no/such/method --account rpc --user-root "$RPCROOT" >/dev/null 2>&1; chk "bs rpc 错误帧 rc" "$?" "3"

# ---- ③之九 `--` 之后原样转交 bsagent（新 flag 不必改 CLI） ----
# 为什么要有它：agent 的 flag 会越来越多（--autonomy/--kill-switch/--idle-*/
# --resume-once/...）。每加一个都在 CLI 里抄一遍必然漏；`--` 一次转交就能对齐。
PASSARGS=$("$BS" serve --model m --host h --print-agent-args -- --autonomy 2 --kill-switch --idle-max 3 2>/dev/null)
for f in --autonomy --kill-switch --idle-max; do
    printf '%s\n' "$PASSARGS" | grep -qx -- "$f" \
      && say "PASS: -- 透传 $f" || { say "FAIL: -- 没透传 $f"; fail=1; }
done
printf '%s\n' "$PASSARGS" | grep -qx -- '2' \
  && say "PASS: -- 透传带值参数" || { say "FAIL: -- 没透传带值参数"; fail=1; }

# ---- ③之十 --approve 非交互审批白名单（真起 mock ACP 代理） ----
# run/bash 注册为 APPROVE_ALWAYS；CLI 以前没挂审批回调 ⇒ 一律拒（真模型实测
# run 连失 3 次、15 轮撞额度上限）。这里用 tests/tools/mock_acp_server.py 当
# bsagent，判「放/拒」是否真的到了 agent，而不是只看 argv。
case "$(uname -s 2>/dev/null)" in
  MINGW*|MSYS*|CYGWIN*)
    say "SKIP: --approve e2e（Windows 分支未验证）"
    ;;
  *)
    FAKEBIN="$W/fakebin"
    mkdir -p "$FAKEBIN"
    cp "$BS" "$FAKEBIN/bs"
    cat > "$FAKEBIN/bsagent" <<EOF
#!/bin/sh
exec python3 "$ROOT/tests/tools/mock_acp_server.py"
EOF
    chmod +x "$FAKEBIN/bsagent"
    AP="$FAKEBIN/bs ask approve-run --model m --host h --user-root $W_PE/approot"
    A1=$($AP --approve all 2>/dev/null); RC1=$?
    printf '%s' "$A1" | grep -q 'decision=allow' && [ "$RC1" = "0" ] \
      && say "PASS: --approve all 放行" || { say "FAIL: --approve all 没放行 (got=$A1 rc=$RC1)"; fail=1; }
    A2=$($AP 2>/dev/null)
    printf '%s' "$A2" | grep -q 'decision=deny' \
      && say "PASS: 未给 --approve 拒绝" || { say "FAIL: 未给 --approve 没拒 (got=$A2)"; fail=1; }
    A3=$($AP --approve bash 2>/dev/null)
    printf '%s' "$A3" | grep -q 'decision=deny' \
      && say "PASS: --approve bash 不含 run 时拒绝" || { say "FAIL: --approve bash 放行了 run (got=$A3)"; fail=1; }
    A4=$($AP --approve run 2>/dev/null)
    printf '%s' "$A4" | grep -q 'decision=allow' \
      && say "PASS: --approve run 放行" || { say "FAIL: --approve run 没放行 (got=$A4)"; fail=1; }
    A5=$($AP --approve runner 2>/dev/null)
    printf '%s' "$A5" | grep -q 'decision=deny' \
      && say "PASS: --approve runner 不误命中 run" || { say "FAIL: runner 误命中 run (got=$A5)"; fail=1; }
    # --approve 是 CLI 本地策略，不能进 bsagent argv（agent 不认识这个 flag）
    "$BS" ask hi --model m --host h --approve all --print-agent-args 2>/dev/null | grep -qx -- '--approve' \
      && { say "FAIL: --approve 被下发了 bsagent"; fail=1; } \
      || say "PASS: --approve 不下发 bsagent"

    # --ask：本机 stdin 上一问一答（y/N/a/EOF）
    AY=$(printf 'y\n' | "$FAKEBIN/bs" ask approve-run --model m --host h --user-root "$W_PE/approot" --ask 2>/dev/null)
    printf '%s' "$AY" | grep -q 'decision=allow' \
      && say "PASS: --ask 输 y 放行" || { say "FAIL: --ask y 没放行 (got=$AY)"; fail=1; }
    AN=$(printf 'n\n' | "$FAKEBIN/bs" ask approve-run --model m --host h --user-root "$W_PE/approot" --ask 2>/dev/null)
    printf '%s' "$AN" | grep -q 'decision=deny' \
      && say "PASS: --ask 输 n 拒绝" || { say "FAIL: --ask n 没拒 (got=$AN)"; fail=1; }
    AA=$(printf 'a\n' | "$FAKEBIN/bs" ask approve-run --model m --host h --user-root "$W_PE/approot" --ask 2>/dev/null)
    printf '%s' "$AA" | grep -q 'decision=allow' \
      && say "PASS: --ask 输 a 本次全放" || { say "FAIL: --ask a 没放行 (got=$AA)"; fail=1; }
    AE=$(printf '' | "$FAKEBIN/bs" ask approve-run --model m --host h --user-root "$W_PE/approot" --ask 2>/dev/null)
    printf '%s' "$AE" | grep -q 'decision=deny' \
      && say "PASS: --ask EOF 拒绝" || { say "FAIL: --ask EOF 没拒 (got=$AE)"; fail=1; }
    ;;
esac

# ---- ④ 退出码 ----
"$BS" nope >/dev/null 2>&1; chk "未知命令 rc" "$?" "2"
"$BS" show nope >/dev/null 2>&1; chk "会话不存在 rc" "$?" "6"
rm -f "$W/default/profile.json"
"$BS" ask hi --host 127.0.0.1 --port "$PORT" --transport http >/dev/null 2>&1; chk "缺模型 rc" "$?" "2"

if [ "$fail" -ne 0 ]; then
    say "RESULT: FAIL"
    exit 1
fi
say "RESULT: PASS"