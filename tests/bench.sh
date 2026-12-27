#!/usr/bin/env bash
# ================================================================
# P7-4 三档基准的判卷人：新写 / 改代码 / 审查
#
# 三个模式，同一张表、同一套收敛判据（conv = 收尾门放行 且 申报的树跑完 且 该档的
# 编译/改动口径达标）：
#   mock 档   —— tests/cases/agent_bench.bs，剧本写在 BS 里，进门禁、逐字节可比
#   socket 档 —— tests/cases/agent_bench_live.bs 打到本脚本临时起的 127.0.0.1 剧本服务，
#                真 HTTP 传输 + 真序列化/解析，验的是「换一个脑子，链路还通不通」
#   live 档   —— 同一个 .bs 打到真端点，端点参数只从环境变量来（不落盘、不打印凭据）
#
# 用法: bash tests/bench.sh [--live]
#   --live 需 BENCH_LLM_HOST / BENCH_LLM_MODEL（可选 BENCH_LLM_PORT / BENCH_LLM_PATH /
#   BENCH_LLM_AUTH；BENCH_CKB_ROOT 指定代码索引根，缺省当前目录）。
#
#   **改动（bug.md §80.1）**：原文是「没给就跳过这一档并说明原因，**不判失败**」。
#   那一档是**唯一有真模型**的一档，也就是范式核心指标
#   （「BS 语言为提高生成成功率服务」）**唯一可能的来源** ——
#   而它当时是整个基准里**唯一不会被判失败**的一档。
#   于是「核心指标没在量」这件事**没有任何一处会报出来**：
#   mock 与 socket 档都进离线门禁并全绿，读数上看起来基准是在跑的。
#   现在：跑成了就把读数**落盘**到 `tests/bench/last_live.txt`（凭据从不落盘），
#   门禁 `tests/bench_live_owed.sh` 判**那份读数在不在、在的话三档收不收敛**。
#   「从来没量过」因此从一件**没人知道的事**变成一条**红着、且写着怎么消掉**的账。
# 退出码：任一大于 0 的硬指标没满足即 1。改代码档收敛必须 > 0（计划 P7 的硬指标）。
# ================================================================
source "$(dirname "$0")/paths.sh"
set -u
cd "$(dirname "$0")/.." || exit 1
BSCC=${BSCC:-bin/bshost}
# 端口每次随机：固定 18791 时，上一次跑挂了/被 timeout 杀掉而留下的剧本服务会把端口占着，
# 下一次 bench.sh 的新服务 bind 不上、就绪探测却打到那个旧服务上（旧剧本 → 收尾门循环 →
# 180 秒超时且**一行输出都没有**，因为 stdout 是管道、块缓冲，SIGTERM 时缓冲全丢）。
# 这种假红排查起来极贵，而随机端口让两件事都不发生。
PORT=${BENCH_PORT:-$((20000 + RANDOM % 20000))}
WITH_LIVE=0
[ "${1:-}" = "--live" ] && WITH_LIVE=1

RC=0
SOCK=""
LIVE=""
say() { printf '%s\n' "$*"; }
pick_conv() { # $1 = 表文本, $2 = tier 名
  # 行首可能被门禁的 F 编号占了（判负时它们与表格同流），所以按子串认行、不按列位
  printf '%s\n' "$1" | awk -v t="$2" 'BEGIN { f = 0 } { if (index($0, "tier=" t " ") > 0) { for (i = 1; i <= NF; i++) { split($i, a, "="); if (a[1] == "conv") { print a[2]; f = 1 } } } } END { if (f == 0) print "missing" }'
}

# ---------------- 一、mock 档（门禁里那一遍） ----------------
MOCK=$(timeout 120 "$BSCC" tests/cases/agent_bench.bs --run --quiet 2>&1)
rc=$?
say "## mock 档（tests/cases/agent_bench.bs）"
printf '%s\n' "$MOCK"
if [ $rc -ne 0 ]; then say "FAIL mock 档退出码 $rc"; RC=1; fi

# ---------------- 二、socket 档（真传输，同一份剧本） ----------------
SRV=$(mktemp)
LOGF=$(mktemp)
trap 'rm -f "$SRV" "$LOGF"; [ -n "${SRVPID:-}" ] && kill "$SRVPID" 2>/dev/null' EXIT
cat > "$SRV" <<'PY'
import json, os, sys
from http.server import BaseHTTPRequestHandler, HTTPServer

ROOT = os.getcwd()
def cmd(f): return "%s/bin/bscc --check %s" % (ROOT, f)

SCRIPTS = {
    "W": [("plan", {"nodes": "w1|produce|新建 n||n.bs\nv1|verify|校验 n|w1|%s" % cmd("n.bs")}),
          ("write", {"path": "n.bs", "content": "// new"}),
          ("compile", {"path": "n.bs"}),
          ("bash", {"command": cmd("n.bs")}),
          # D-30 的收尾门默认要求「编译过还不够，得真跑一次」（BS_ORCH_REQUIRE_RUN 缺省=1）。
          # 剧本里没有这一条，收尾门就永远不放行 —— 量到的是 fixture 的缺口，不是模型的能力。
          ("run", {"path": "n.bs"})],
    "C": [("plan", {"nodes": "a1|action|读现状||\nc1|produce|改那一行|a1|c.bs\nv1|verify|校验 c|c1|%s" % cmd("c.bs")}),
          ("read", {"path": "c.bs"}),
          ("edit", {"path": "c.bs", "old_string": "// old", "new_string": "// new"}),
          ("compile", {"path": "c.bs"}),
          ("bash", {"command": cmd("c.bs")}),
          ("run", {"path": "c.bs"})],
    "R": [("plan", {"nodes": "a1|action|读一遍||\nb1|verify|跑校验|a1|%s" % cmd("r.bs")}),
          ("read", {"path": "r.bs"}),
          ("bash", {"command": cmd("r.bs")})],
}

# 档位靠题面里的产出文件名认：三档各提自己那一个，剧本也不会把别的名字写进结果
def tier_of(req):
    text = json.dumps(req, ensure_ascii=False)
    for k in ("n.bs", "c.bs", "r.bs"):
        if k in text:
            return {"n.bs": "W", "c.bs": "C", "r.bs": "R"}[k]
    return "R"

class H(BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length", "0"))
        req = json.loads(self.rfile.read(n) or b"{}")
        msgs = req.get("messages") or []
        step = sum(1 for m in msgs if m.get("role") == "tool")
        script = SCRIPTS[tier_of(req)]
        if step < len(script):
            name, args = script[step]
            body = {"choices": [{"message": {"role": "assistant", "content": None, "tool_calls": [
                {"id": "call_%d" % step, "type": "function",
                 "function": {"name": name, "arguments": json.dumps(args, ensure_ascii=False)}}]},
                "finish_reason": "tool_calls"}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5}}
        else:
            # 收口那条不带 usage：BS 侧的 mock 剧本同样不给，两档的 tok 才逐字可比
            body = {"choices": [{"message": {"role": "assistant", "content": "这一档做完了。"},
                                 "finish_reason": "stop"}]}
        raw = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *a):
        pass

HTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
PY
python3 "$SRV" "$PORT" > "$LOGF" 2>&1 &
SRVPID=$!
ready=0
for _ in $(seq 1 50); do
  if curl -s -m 1 -o /dev/null "http://127.0.0.1:$PORT/v1/chat/completions" 2>/dev/null; then ready=1; break; fi
  sleep 0.1
done
say "## socket 档（agent_bench_live.bs → 127.0.0.1:$PORT 剧本服务）"
if [ "$ready" != 1 ]; then
  say "FAIL 剧本服务没能起来："; cat "$LOGF"; RC=1
else
  SOCK=$(rm -rf "$BSH_TEMP/bsh_agent_bench_live"; BENCH_LLM_HOST=127.0.0.1 BENCH_LLM_PORT="$PORT" BENCH_LLM_MODEL=scripted \
         timeout 600 "$BSCC" tests/cases/agent_bench_live.bs --run --quiet 2>&1)
  rc=$?
  printf '%s\n' "$SOCK"
  if [ $rc -ne 0 ]; then say "FAIL socket 档退出码 $rc"; RC=1; fi
  kill "$SRVPID" 2>/dev/null; wait "$SRVPID" 2>/dev/null; SRVPID=""
fi

# ---------------- 三、live 档（真模型，只在给了端点时） ----------------
if [ "$WITH_LIVE" = 1 ]; then
  if [ -z "${BENCH_LLM_HOST:-}" ] || [ -z "${BENCH_LLM_MODEL:-}" ]; then
    say "## live 档：**欠账** —— 未设 BENCH_LLM_HOST / BENCH_LLM_MODEL"
    say "  这是范式核心指标唯一可能的来源，而它是唯一不会被判失败的一档。"
    say "  门禁 tests/bench_live_owed.sh 现在**判这份读数在不在**；跑一次即可消掉："
    say "    BENCH_LLM_HOST=… BENCH_LLM_MODEL=… bash tests/bench.sh --live"
  else
    say "## live 档（host=$BENCH_LLM_HOST model=$BENCH_LLM_MODEL，凭据不回显；每档 3 次重复）"
    # socket 档的单案上限从 180 抬到 600：这一档要跑三档 + CKB 扫仓 + 若干次 bscc 子进程，
# 空载 62 秒；机器上一有编译/测试在跑就会超 180 —— 那是**负载**不是挂死，
# 而超时被报成 FAIL 会让人去查一个不存在的 bug（本轮实测：同时 make 三个交付件就红）。
# 为什么是 3 次：真模型单次方差很大（同一档一次 plan=0 left=1、重跑 plan=1 left=0；
    # 传输层还会偶发 rc=-53 直接终止一档）。单次读数不能当基线，也不能当「模型不行」的证据。
    # 判据：每档 3 次里至少 2 次 conv=1（多数），逐次读数全部打印，可复核。
    rm -rf "$BSH_TEMP/bsh_agent_bench_live"
    LIVE_REPS=3
    LIVE=""
    LIVE_W=0
    LIVE_C=0
    LIVE_R=0
    live_ok=1
    for rep in 1 2 3; do
      # 传输层重试（D-45）：rc=-53 = LLM_ERR_EXCHANGE（连接/状态码层），
      # 与模型能力无关。整轮重跑到「这一遍没有 -53」或试满 3 次为止 ——
      # 否则一次网络抖动就要把这一档判成 0，而多数判定会被它拖红。
      try=0
      while [ "$try" -lt 3 ]; do
        L=$(timeout 900 "$BSCC" tests/cases/agent_bench_live.bs --run --quiet 2>&1)
        lrc=$?
        if printf '%s' "$L" | grep -q 'rc=-53'; then
          try=$((try + 1))
          [ "$try" -lt 3 ] && sleep 2
          continue
        fi
        break
      done
      printf '%s\n' "$L"
      LIVE="$LIVE
$L"
      [ $lrc -eq 0 ] || say "FAIL live 档第 $rep 次退出码 $lrc"
      cw=$(pick_conv "$L" write); cc=$(pick_conv "$L" change); cr=$(pick_conv "$L" review)
      [ "$cw" = 1 ] && LIVE_W=$((LIVE_W + 1))
      [ "$cc" = 1 ] && LIVE_C=$((LIVE_C + 1))
      [ "$cr" = 1 ] && LIVE_R=$((LIVE_R + 1))
    done
    say "live 档 write: $LIVE_W/$LIVE_REPS 次收敛"
    say "live 档 change: $LIVE_C/$LIVE_REPS 次收敛"
    say "live 档 review: $LIVE_R/$LIVE_REPS 次收敛"
    [ "$LIVE_W" -ge 2 ] || { say "FAIL live 档 write 未收敛（$LIVE_W/$LIVE_REPS）"; RC=1; live_ok=0; }
    [ "$LIVE_C" -ge 2 ] || { say "FAIL live 档 change 未收敛（$LIVE_C/$LIVE_REPS）"; RC=1; live_ok=0; }
    [ "$LIVE_R" -ge 2 ] || { say "FAIL live 档 review 未收敛（$LIVE_R/$LIVE_REPS）"; RC=1; live_ok=0; }
    # 落盘读数：**凭据一个字节都不写**（只写 host 名与 model 名）。
    # 「只有收敛了才落盘」—— 一份没收敛的读数不该消掉这条账，它该继续红着。
    if [ "$live_ok" = 1 ]; then
      mkdir -p tests/bench
      {
        echo "# live 档读数 —— 由 bash tests/bench.sh --live 写入（凭据从不落盘）"
        echo "# 这份文件是「范式核心指标被量过」的**唯一凭据**；门禁 tests/bench_live_owed.sh 判它"
        echo "date=$(date -u +%Y-%m-%d)"
        echo "host=$BENCH_LLM_HOST"
        echo "model=$BENCH_LLM_MODEL"
        echo "reps=$LIVE_REPS"
        printf '%s\n' "$LIVE" | grep -E '^tier='
      } > tests/bench/last_live.txt
      say "读数已落盘 tests/bench/last_live.txt（凭据未落盘）"
    else
      say "未落盘读数（未收敛或退出码非 0）—— 这条账继续红着"
    fi
  fi
else
  say "## live 档：**欠账** —— 未跑。要消掉这一条："
  say "    BENCH_LLM_HOST=… BENCH_LLM_MODEL=… bash tests/bench.sh --live"
  say "  门禁 tests/bench_live_owed.sh 判 tests/bench/last_live.txt 在不在。"
fi

# ---------------- 四、硬指标 ----------------
for mode in "mock:$MOCK" "socket:$SOCK"; do
  name=${mode%%:*}; table=${mode#*:}
  [ -n "$table" ] || continue
  for t in write change review; do
    c=$(pick_conv "$table" "$t")
    if [ "$c" != 1 ]; then say "FAIL $name 档 $t 未收敛（conv=$c）"; RC=1; fi
  done
done

if [ "$RC" = 0 ]; then say "bench: OK（mock / socket 两档三档全收敛）"; else say "bench: FAIL"; fi
exit $RC
