#!/bin/bash
# 「已接端点 + session/prompt」这一条腿的离线门禁（bug.md §289）
#
# 为什么必须有这一道：传输层那两张联机门禁（agent_http/https_roundtrip）跑的是
# `tests/fixtures/agent_http_driver.bs`——**直调传输层**，从不经过 bin/bsagent 的
# ACP 派发；两张 soak 门禁**不接端点**，`session/prompt` 在「没接」那一格就早退
# （-104）。于是「接了端点之后走 prompt」这一整条腿在任何门禁里都没跑过，而它
# 一跑就 SIGSEGV：`--model`/`--transport` 存下的是 `hub_argv` 给的 **arena 拷贝**
# （产物 main 里 `hub_arena_init()` 把 arena 开着），`host_set_llm` 按契约只**借用**，
# 而 `host_serve_stdio` 每帧末尾 `hub_arena_reset()` 把分配指针归零——第一帧之后宿主
# 那两格就是野指针，`session/prompt` 组请求体时踩上去。**一个从没被执行过的分支，
# 可以带着任何缺陷活很久。**
#
# ★判据盯的是**请求体里的 model 到底是不是那个名字**，不是退出码。
#   这版本是第一版的反面教材：第一版只盯 rc 与错误码，于是它对自身要抓的缺陷
#   **有一半是失明的**。实测同一个未打补丁的源码，两份构建读数不同——14:29 那份
#   恒 rc=139（请求根本没发出去），bin/ 里 17:01 那份恒 rc=0 **且模型名照发不误**。
#   症状由「后续帧往 arena 起点重写了多少」决定：没被重写就不崩也不歪。所以
#   「没崩」既不等于「对」，也不等于「这条腿没问题」——必须验内容，且**两帧之间
#   必须再走一轮 prompt**（第一次 arena_reset 之后那份才算被测到）。
#
# 六条判据各钉一件事，前五条只碰 127.0.0.1（本地 mock，不出公网）：
#   ① argv 接线（`--model/--transport/--host/--port/--path/--auth`）⇒ 两轮 prompt
#      都 `status":0`、进程 rc=0，且 **mock 收到的每一个请求体里 "model" 逐字节等于
#      接线时给的那个名字**。一次挡住 139（请求数为 0）与「悄悄发歪」两种形状。
#   ② 同一件事改走 `--config` ⇒ 读数必须与 ① 一致（同模型名、同样 status、同请求数）。
#      钉的是「两条接线路走同一条实现」：§289 正是靠两条路的不对称藏住的——
#      config 侧本来就 `hub_heap_dup` 到真堆，argv 侧没有。
#   ③ 完全不接端点 ⇒ `-104`（HOST_ERR_NO_LLM）且 rc=0，不许崩；
#      挡住「把『没接』与『接了但连不上』混成一种红」。
#   ④ 接一个**没人监听**的端点 ⇒ `-52`（连接建立失败）且 rc=0，不许崩；
#      钉失败路径本身，与 ① 的成功路径互补。
#   ⑤ `BSAGENT_AUTH` 通道 ⇒ mock 收到的 Authorization: 头逐字节等于环境变量值，
#      把凭据从命令行挪到进程环境之后仍能发出请求。
#   ⑥ `--help` ⇒ 退出码 0，且 `--auth` 的 /proc/<pid>/cmdline 警告与
#      `BSAGENT_AUTH` 替代通道都在输出里（声明式 CLI 的 -2 不许漏成 254）。
#
# 缺 `bin/bsagent` 或缺 `python3` 时 SKIP 而不是 FAIL（与两张 soak 门禁同口径：
# 没有交付件是「还没构建」，不是「构建坏了」；mock 需要解释器）。
# 自检/复现可换被测二进制：`BSAGENT=/path/to/unpatched bash tests/agent_llm_wired_stdio.sh`
# ——本门禁在**未打 §289 补丁**的构建上必须红（实测 14:29 那份：rc=139、请求数 0）。
#
# 用法: bash tests/agent_llm_wired_stdio.sh
source "$(dirname "$0")/paths.sh"
cd "$(dirname "$0")/.." || exit 1

BSAGENT="${BSAGENT:-bin/bsagent}"
if [ ! -x "$BSAGENT" ]; then
    echo "SKIP: $BSAGENT 不存在（先构建交付件；本门禁量的是交付件的 ACP 路径）"
    echo "RESULT: SKIP"
    exit 0
fi
if ! command -v python3 >/dev/null 2>&1; then
    echo "SKIP: 需要 python3 起本地 mock 端点"
    echo "RESULT: SKIP"
    exit 0
fi

W=$(mktemp -d "$BSH_TEMP/agentwired.XXXXXX")
trap 'rm -rf "$W"' EXIT
M="$W/mock.py"

# ---- 本地 mock：为每个请求记下 body 里的 model（可选：header 里的 Authorization），回一个合法的 chat.completion ----
cat > "$M" <<'PYEOF'
import json, os, socket, sys, time
port_file, body_file = sys.argv[1], sys.argv[2]
auth_file = sys.argv[3] if len(sys.argv) > 3 else None
srv = socket.socket(); srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv.bind(("127.0.0.1", 0)); srv.listen(8)
open(port_file, "w").write(str(srv.getsockname()[1]))
REPLY = {"choices": [{"message": {"role": "assistant", "content": "Mock 就绪。"},
                      "finish_reason": "stop"}],
         "usage": {"prompt_tokens": 1, "completion_tokens": 2}}
while True:
    c, _ = srv.accept()
    data = b""
    while b"\r\n\r\n" not in data:
        chunk = c.recv(65536)
        if not chunk: break
        data += chunk
    head, _, rest = data.partition(b"\r\n\r\n")
    cl = 0
    authhdr = ""
    for line in head.split(b"\r\n")[1:]:
        if line.lower().startswith(b"content-length:"):
            cl = int(line.split(b":")[1])
        elif line.lower().startswith(b"authorization:"):
            authhdr = line.split(b":", 1)[1].strip().decode("utf-8", "replace")
    while len(rest) < cl:
        more = c.recv(65536)
        if not more: break
        rest += more
    model = "<<UNPARSEABLE>>"
    try:
        model = json.loads(rest[:cl].decode("utf-8", "replace")).get("model")
    except Exception:
        pass
    with open(body_file, "a") as f:
        f.write(json.dumps({"model": model}, ensure_ascii=False) + "\n")
    if auth_file:
        with open(auth_file, "a") as f:
            f.write(authhdr + "\n")
    if os.environ.get("MOCK_DRIP") == "1":
        # 慢滴流：头说 1MB，正文每 0.2 秒一个字节，永不结束。
        # 单次 recv 超时(300s)永远等不到，只有「一次交换的总时限」能叫停。
        c.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
                  b"Content-Length: 1000000\r\n\r\n")
        try:
            while True:
                c.sendall(b" ")
                time.sleep(0.2)
        except Exception:
            pass
        c.close()
        continue
    payload = json.dumps(REPLY, ensure_ascii=False).encode()
    c.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
              b"Content-Length: %d\r\nConnection: close\r\n\r\n" % len(payload) + payload)
    c.close()
PYEOF

# 模型名取满 60 字节：短名字在被覆写的 arena 里恰好还是原样的概率不低，
# 长一点才量得出「那一段确实被别的分配动过」。
MODEL="m-wired-gate-0123456789abcdef0123456789abcdef0123456789abcdef"

# 两轮 prompt：第一轮之后 arena 才被 reset 一次，第二次的请求体才是 §289 影响的那一份
{
    echo '{"jsonrpc":"2.0","id":1,"method":"initialize"}'
    echo '{"jsonrpc":"2.0","id":2,"method":"session/new","params":{"id":"w1"}}'
    echo '{"jsonrpc":"2.0","id":3,"method":"session/prompt","params":{"id":"w1","goal":"read","text":"说一句你好"}}'
    echo '{"jsonrpc":"2.0","id":4,"method":"session/prompt","params":{"id":"w1","goal":"read","text":"再说一句你好"}}'
} > "$W/req"

fail=0
MOCK_PID=""

mock_start() {                       # 置 MOCK_PORT / MOCK_BODIES
    MOCK_BODIES="$W/bodies.$1"
    : > "$MOCK_BODIES"
    python3 "$M" "$W/port.$1" "$MOCK_BODIES" "$W/auth.$1" >/dev/null 2>&1 &
    MOCK_PID=$!
    local _i=0
    while [ ! -s "$W/port.$1" ] && [ $_i -lt 100 ]; do sleep 0.05; _i=$((_i+1)); done
    MOCK_PORT=$(cat "$W/port.$1" 2>/dev/null)
    [ -n "$MOCK_PORT" ] || { echo "!! mock 端点起不来"; exit 1; }
}
mock_stop() { kill $MOCK_PID 2>/dev/null; wait $MOCK_PID 2>/dev/null; }

# drive <tag> <输出文件> <参数...>  → 置 RC / NREQ / BADMODEL / NSTATUS
drive() {
    local tag="$1" out="$2"; shift 2
    RC=0
    timeout 90 "$BSAGENT" --store "$W/store.$tag" --account a --ws "$W/ws" "$@" \
        < "$W/req" > "$out" 2>/dev/null || RC=$?
    NREQ=$(wc -l < "$W/bodies.$tag" 2>/dev/null); NREQ=${NREQ:-0}
    if kill -0 $MOCK_PID 2>/dev/null; then MOCK_LIVE="mock 存活"; else MOCK_LIVE="★mock 已退出（它自己崩了，读数不可信）"; fi
    BADMODEL=$(python3 -c "
import json, sys
want, path = sys.argv[1], sys.argv[2]
try:
    lines = open(path).read().splitlines()
except Exception:
    print('(读不到 mock 记录)'); raise SystemExit
bad = [l for l in lines if json.loads(l).get('model') != want]
print('model=' + repr(json.loads(bad[0])['model']) if bad else '')" "$MODEL" "$W/bodies.$tag" 2>/dev/null)
    # 两轮 prompt 都要正常收尾（status:0），否则「发了请求但没跑完」也算红
    NSTATUS=$(grep -o '"status":0' "$out" 2>/dev/null | wc -l)
}

mkdir -p "$W/ws"

# ---------- ① argv 接线 ----------
mock_start argv
drive argv "$W/argv.out" --model "$MODEL" --transport http --host 127.0.0.1 \
    --port "$MOCK_PORT" --path /v1/chat/completions --auth "Bearer gate-x"
mock_stop
if [ "$RC" != "0" ]; then
    echo "FAIL ①: argv 接线跑两轮 prompt 后进程退出码 $RC（0 才对；139=段错误，就是 §289）"
    fail=1
fi
if [ "$NREQ" != "2" ]; then
    echo "FAIL ①: mock 只收到 $NREQ 个请求（应为 2：每轮 prompt 一个；0 个 = 请求根本没发出去，即崩在组请求体那一步）[$MOCK_LIVE]"
    fail=1
fi
if [ -n "$BADMODEL" ]; then
    echo "FAIL ①: 请求体里的模型名不对 ⇒ $BADMODEL（接线给的是 '$MODEL'）"
    echo "        这正是「没崩但发歪」的形状：悬垂 arena 指针被后面的分配覆写后，"
    echo "        模型名会静默变成别的字节串，比崩溃更坏。"
    fail=1
fi
if [ "$NSTATUS" != "2" ]; then
    echo "FAIL ①: 两轮 prompt 里 status:0 只有 $NSTATUS 个（应为 2）"
    fail=1
fi
[ "$fail" = "0" ] && echo "ok ①: argv 接线 ⇒ 2 请求 / 模型名逐字节一致 / 两轮 status:0 / rc=$RC"

# ---------- ② config 接线（必须与 ① 同读数）----------
mock_start cfg
printf '{"model":"%s","transport":"http","host":"127.0.0.1","port":%s,"path":"/v1/chat/completions","auth":"Bearer gate-x"}' \
    "$MODEL" "$MOCK_PORT" > "$W/agent.json"
drive cfg "$W/cfg.out" --config "$W/agent.json"
mock_stop
if [ "$RC" != "0" ]; then
    echo "FAIL ②: config 接线后进程退出码 $RC"
    fail=1
fi
if [ "$NREQ" != "2" ]; then
    echo "FAIL ②: config 那条腿 mock 收到 $NREQ 个请求（应为 2）[$MOCK_LIVE]"
    fail=1
fi
if [ -n "$BADMODEL" ]; then
    echo "FAIL ②: config 那条腿请求体模型名不对 ⇒ $BADMODEL"
    fail=1
fi
if [ "$NSTATUS" != "2" ]; then
    echo "FAIL ②: config 那条腿 status:0 只有 $NSTATUS 个（应为 2）"
    fail=1
fi
a=$(grep '"id":4' "$W/argv.out"); b=$(grep '"id":4' "$W/cfg.out")
if [ "$a" != "$b" ]; then
    echo "FAIL ②: 两条接线路的第二轮读数不一致（§289 的藏身处就是这种不对称）"
    echo "   argv:   $a"
    echo "   config: $b"
    fail=1
else
    echo "ok ②: config 与 argv 的第二轮读数逐字节一致"
fi

# ---------- ③ 完全不接端点 ----------
: > "$W/bodies.noe"; RC=0
timeout 90 "$BSAGENT" --store "$W/store.noe" --account a --ws "$W/ws" \
    < "$W/req" > "$W/noe.out" 2>/dev/null || RC=$?
if [ "$RC" != "0" ]; then
    echo "FAIL ③: 未接端点时进程退出码 $RC"
    fail=1
fi
if ! grep -q '"code":-104' "$W/noe.out"; then
    echo "FAIL ③: 未接端点没回 -104（HOST_ERR_NO_LLM），实际轮次读数："
    grep -o '"code":[-0-9]*' "$W/noe.out" | head -3
    fail=1
fi
[ "$fail" = "0" ] && echo "ok ③: 未接端点 ⇒ -104 且未崩"

# ---------- ④ 接一个没人监听的端点 ----------
: > "$W/bodies.dead"; RC=0
timeout 90 "$BSAGENT" --store "$W/store.dead" --account a --ws "$W/ws" \
    --model "$MODEL" --transport http --host 127.0.0.1 --port 1 \
    --path /v1/chat/completions --auth "Bearer gate-x" \
    < "$W/req" > "$W/dead.out" 2>/dev/null || RC=$?
if [ "$RC" != "0" ]; then
    echo "FAIL ④: 接死端点后进程退出码 $RC（139=段错误）"
    fail=1
fi
if ! grep -q '"code":-52' "$W/dead.out"; then
    echo "FAIL ④: 接死端点没回 -52（连接建立失败），实际读数："
    grep -o '"code":[-0-9]*' "$W/dead.out" | head -3
    fail=1
fi
[ "$fail" = "0" ] && echo "ok ④: 接死端点 ⇒ -52 且未崩"

# ---------- ⑤ 环境变量 BSAGENT_AUTH（T-TOOL-AGENT-AUTHARG）----------
# 把 auth 从命令行/配置文件挪到环境变量，验证 LLM 请求带上了该凭据。
# 这一条是：当 --config 里没 auth 字段、但 BSAGENT_AUTH 环境变量设了，
# bsagent 应把环境变量值原样放进 Authorization: 头，且请求成功发出。
mock_start env
export BSAGENT_AUTH="Bearer gate-env"
printf '{"model":"%s","transport":"http","host":"127.0.0.1","port":%s,"path":"/v1/chat/completions"}' \
    "$MODEL" "$MOCK_PORT" > "$W/agent.env.json"
drive env "$W/env.out" --config "$W/agent.env.json"
mock_stop
unset BSAGENT_AUTH
if [ "$RC" != "0" ]; then
    echo "FAIL ⑤: env auth 进程退出码 $RC（0 才对）"
    fail=1
fi
[ "$NSTATUS" != "2" ] && { echo "FAIL ⑤: env auth 两轮 prompt 非 status:0"; fail=1; }
if [ "$NREQ" != "2" ]; then
    echo "FAIL ⑤: env auth mock 收到 $NREQ 请求（应为 2）"
    fail=1
fi
if ! grep -q "Bearer gate-env" "$W/auth.env" 2>/dev/null; then
    echo "FAIL ⑤: env auth 下 mock 未收到 BSAGENT_AUTH='Bearer gate-env' 的 Authorization"
    fail=1
else
    echo "ok ⑤: 环境变量凭据 ⇒ Authorization='Bearer gate-env' 且请求成功"
fi

# ---------- ⑥ --help 的退出码与凭据警告（T-TOOL-AGENT-AUTHARG ①）----------
# 这一腿为什么值一条：帮助改走声明式 `hub_cli` 之后，`cli_parse` 用 -2 区分
# 「已打印帮助」，而 `main` 曾把任何非零都原样 return ⇒ `--help` 退出码 254、
# 末尾两行凭据警告也没人打印。判据只看**交付件自己**：0 退出 + 两行警告都在。
RC=0
timeout 30 "$BSAGENT" --help > "$W/help.out" 2>&1 || RC=$?
if [ "$RC" != "0" ]; then
    echo "FAIL ⑥: --help 退出码 $RC（应为 0；254 = cli_parse 的 -2 被原样返回）"
    fail=1
fi
if ! grep -q '/proc/<pid>/cmdline' "$W/help.out" || ! grep -q 'BSAGENT_AUTH' "$W/help.out"; then
    echo "FAIL ⑥: --help 没打印 --auth 的 /proc/<pid>/cmdline 警告或 BSAGENT_AUTH 替代通道"
    fail=1
fi
[ "$fail" = "0" ] && echo "ok ⑥: --help ⇒ 退出码 0 且两行凭据警告都在"

# ---------- ⑦ 慢滴流：一次交换的总时限必须收手（D-33）----------
# BS_LLM_TOTAL_MS 把总时限缩到 3 秒，好让这条进得了 330 秒的门。
printf '%s\n' \
  '{"jsonrpc":"2.0","id":1,"method":"initialize"}' \
  '{"jsonrpc":"2.0","id":2,"method":"session/new","params":{"id":"w1"}}' \
  '{"jsonrpc":"2.0","id":3,"method":"session/prompt","params":{"id":"w1","goal":"read","text":"你好"}}' \
  > "$W/req1"
MOCK_DRIP=1 mock_start drip
t0=$(date +%s)
RC=0
BS_LLM_TOTAL_MS=3000 timeout 120 "$BSAGENT" --store "$W/store.drip" --account a --ws "$W/ws" \
    --model "$MODEL" --transport http --host 127.0.0.1 --port "$MOCK_PORT" \
    --path /v1/chat/completions < "$W/req1" > "$W/drip.out" 2>/dev/null || RC=$?
t1=$(date +%s)
mock_stop
if [ "$RC" != "0" ]; then
    echo "FAIL ⑦: 慢滴流下进程退出码 $RC"; fail=1
fi
if ! grep -q "总时限" "$W/drip.out"; then
    echo "FAIL ⑦: 没有总时限错误 ⇒ 读环还在无限等"; fail=1
fi
if [ $((t1 - t0)) -gt 60 ]; then
    echo "FAIL ⑦: 用时 $((t1 - t0))s，总时限没生效"; fail=1
fi
[ "$fail" = "0" ] && echo "ok ⑦: 慢滴流在总时限后收手（$((t1 - t0))s）"

if [ "$fail" = "0" ]; then
    echo "RESULT: PASS"
    exit 0
fi
echo "RESULT: FAIL"
exit 1
