#!/bin/bash
# ================================================================
# ACP 能力门禁汇总：进程内总线（acp_bus）+ 跨进程线格式（acp_peer）
#                 + 交付件 `bsagent --acp` 端到端
# ================================================================
# 为什么是汇总脚本：`all_gates.sh` 的默认集只收 `tests/*.sh`，逐条 case 由 `run.sh` 判。
# 这里把三件 ACP 门禁串起来，给聚合器一个 `RESULT: PASS` 的出口
# （§297：没有 RESULT 行的门等于没有门）。
# ================================================================
source "$(dirname "$0")/paths.sh"
cd "$(dirname "$0")/.." || exit 1
fail=0
say() { printf '%s\n' "$*"; }

for c in acp_bus acp_peer acp_agent; do
  out=$(bash tests/run.sh "$c" 2>&1)
  if printf '%s' "$out" | grep -q '^PASS=1 FAIL=0'; then
    say "PASS: $c"
  else
    say "FAIL: $c"
    printf '%s\n' "$out" | tail -8
    fail=1
  fi
done

# ---- 交付件 `bsagent --acp` 真说 ACP 线格式 ----
# 只验 CONNECT/DISCONNECT（不需要 LLM）：ACK 里必须带 acp-1 与 session_id。
cat > "$BSH_TEMP/bs_acp_e2e.py" <<'PY'
import json, subprocess, sys, tempfile
root = sys.argv[1]
d = tempfile.mkdtemp(prefix="bs_acp_e2e_")
p = subprocess.Popen([root + "/bin/bsagent", "--acp", "--store", d, "--account", "a",
                      "--ws", d + "/ws", "--model", "m", "--transport", "http",
                      "--host", "127.0.0.1", "--port", "1", "--path", "/x"],
                     stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                     stderr=subprocess.DEVNULL, text=True)
def send(t, c, body):
    p.stdin.write(json.dumps({"t": t, "c": c, "a": "", "b": body}) + "\n")
    p.stdin.flush()
def recv():
    line = p.stdout.readline()
    return json.loads(line) if line.strip() else None
send(1, 1, json.dumps({"id": "s1"}))
ack = recv()
ok = bool(ack and ack.get("t") == 2 and "acp-1" in (ack.get("b") or "")
          and "session_id" in (ack.get("b") or ""))
send(7, 2, "")
bye = recv()
ok = ok and bool(bye and bye.get("t") == 5 and "bye" in (bye.get("b") or ""))
try:
    p.wait(timeout=5)
except Exception:
    p.kill()
sys.exit(0 if ok else 1)
PY
if python3 "$BSH_TEMP/bs_acp_e2e.py" "$(pwd)" >/dev/null 2>&1; then
  say "PASS: bsagent --acp 真说 ACP（CONNECT→ACK / DISCONNECT→bye）"
else
  say "FAIL: bsagent --acp 的 CONNECT/DISCONNECT 没按 ACP 线格式回"
  fail=1
fi

if [ "$fail" -ne 0 ]; then
  say "RESULT: FAIL"
  exit 1
fi
say "RESULT: PASS"