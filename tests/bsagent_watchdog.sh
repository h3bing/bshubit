#!/usr/bin/env bash
# ================================================================
# @title: bsagent_watchdog 门禁 — 守护重启/上限/kill -9 恢复
# @description: 用假命令验三件事：非 0 退出按 --max-restarts 重启后放弃；
#   正常退出 0 不重启；kill -9 子进程后 1 秒内重新拉起。另检查 systemd 单元
#   含 Restart=always / RestartSec=1。
# @related: scripts/bsagent_watchdog.sh, deploy/bsagent.service
# @usage: bash tests/bsagent_watchdog.sh
# @complexity: small
# ================================================================
set -u
cd "$(dirname "$0")/.." || exit 1

TMPROOT=".temp"
mkdir -p "$TMPROOT"
TMP=$(mktemp -d "$TMPROOT/bswd.XXXXXX") || exit 1
cleanup() {
  if [ -n "${WD_PID:-}" ]; then kill "$WD_PID" 2>/dev/null || true; fi
  rm -rf "$TMP"
}
trap cleanup EXIT

fails=0
u() {
  local tag="$1" ok="$2"
  if [ "$ok" -eq 1 ]; then
    echo "$tag ok=1"
  else
    echo "$tag ok=0"
    fails=$((fails + 1))
  fi
}

cat > "$TMP/fail.sh" <<'EOF'
#!/usr/bin/env bash
echo x >> "$WD_COUNTER"
exit 1
EOF
cat > "$TMP/ok.sh" <<'EOF'
#!/usr/bin/env bash
echo x >> "$WD_COUNTER"
exit 0
EOF
cat > "$TMP/killme.sh" <<'EOF'
#!/usr/bin/env bash
echo $$ >> "$WD_PIDFILE"
exec sleep 30
EOF
chmod +x "$TMP"/*.sh

# 1) 非 0 退出：初始 1 次 + 3 次重启 = 4 行，最终 rc=1。
WD_COUNTER="$TMP/count_fail"
export WD_COUNTER
: > "$TMP/count_fail"
bash scripts/bsagent_watchdog.sh --max-restarts 3 --restart-delay 0 -- bash "$TMP/fail.sh" >/dev/null 2>&1
rc=$?
n=$(wc -l < "$TMP/count_fail" | tr -d ' ')
u "wd.fail_rc" "$([ "$rc" -eq 1 ] && echo 1 || echo 0)"
u "wd.fail_count" "$([ "$n" -eq 4 ] && echo 1 || echo 0)"

# 2) 正常退出 0：只跑 1 次，rc=0。
WD_COUNTER="$TMP/count_ok"
export WD_COUNTER
: > "$TMP/count_ok"
bash scripts/bsagent_watchdog.sh --max-restarts 3 --restart-delay 0 -- bash "$TMP/ok.sh" >/dev/null 2>&1
rc=$?
n=$(wc -l < "$TMP/count_ok" | tr -d ' ')
u "wd.ok_rc" "$([ "$rc" -eq 0 ] && echo 1 || echo 0)"
u "wd.ok_count" "$([ "$n" -eq 1 ] && echo 1 || echo 0)"

# 3) kill -9：子进程被杀后应重新拉起（第二次写 PID）。
WD_PIDFILE="$TMP/pids"
export WD_PIDFILE
: > "$TMP/pids"
bash scripts/bsagent_watchdog.sh --max-restarts 2 --restart-delay 1 -- bash "$TMP/killme.sh" >/dev/null 2>&1 &
WD_PID=$!
i=0
while [ "$i" -lt 50 ] && [ "$(wc -l < "$TMP/pids" | tr -d ' ')" -lt 1 ]; do
  sleep 0.1
  i=$((i + 1))
done
first=$(head -1 "$TMP/pids" 2>/dev/null || true)
if [ -n "$first" ]; then kill -9 "$first" 2>/dev/null || true; fi
i=0
while [ "$i" -lt 50 ] && [ "$(wc -l < "$TMP/pids" | tr -d ' ')" -lt 2 ]; do
  sleep 0.1
  i=$((i + 1))
done
n=$(wc -l < "$TMP/pids" | tr -d ' ')
u "wd.kill_restart" "$([ "$n" -ge 2 ] && echo 1 || echo 0)"
second=$(sed -n '2p' "$TMP/pids" 2>/dev/null || true)
kill "$WD_PID" 2>/dev/null || true
wait "$WD_PID" 2>/dev/null || true
WD_PID=""
# 守护退出时 trap 里 kill + wait，子进程应已被回收（不是 defunct/存活）。
alive=0
if [ -n "$second" ] && ps -p "$second" >/dev/null 2>&1; then alive=1; fi
u "wd.no_zombie" "$([ "$alive" -eq 0 ] && echo 1 || echo 0)"

# 4) systemd 单元：Restart=always / RestartSec=1。
u "wd.unit_restart" "$(grep -q '^Restart=always' deploy/bsagent.service && echo 1 || echo 0)"
u "wd.unit_sec" "$(grep -q '^RestartSec=1' deploy/bsagent.service && echo 1 || echo 0)"
# 5) supervisord 配置：autostart/autorestart。
u "wd.supervisord_auto" "$(grep -q '^autostart=true' deploy/bsagent.supervisord.conf && echo 1 || echo 0)"
u "wd.supervisord_restart" "$(grep -q '^autorestart=true' deploy/bsagent.supervisord.conf && echo 1 || echo 0)"

echo "== bsagent_watchdog 完成，失败 $fails 项 =="
if [ "$fails" -ne 0 ]; then
  echo "RESULT: FAIL"
  exit 1
fi
echo "RESULT: PASS"
exit 0
