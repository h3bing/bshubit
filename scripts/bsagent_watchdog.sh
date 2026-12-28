#!/usr/bin/env bash
# ================================================================
# @title: bsagent_watchdog.sh — bsagent 的进程守护/重启
# @description: 以子进程方式跑任意命令；非 0 退出（含 kill -9 的 137）后按
#   --restart-delay 秒重启，最多 --max-restarts 次（0=不限）；正常退出 0 则收手。
#   给 P3-01 的「kill -9 后 5 秒内恢复」一个不依赖 systemd 的兜底。
# @usage: scripts/bsagent_watchdog.sh [--max-restarts N] [--restart-delay SEC] -- bin/bsagent ...
# @complexity: small
# ================================================================
set -u

MAX=0
DELAY=1
while [ $# -gt 0 ]; do
  case "$1" in
    --max-restarts) MAX="${2:-0}"; shift 2 ;;
    --restart-delay) DELAY="${2:-1}"; shift 2 ;;
    --) shift; break ;;
    *) break ;;
  esac
done

if [ $# -eq 0 ]; then
  echo "usage: $0 [--max-restarts N] [--restart-delay SEC] -- <command...>" >&2
  exit 2
fi

child=0
trap 'if [ "$child" -ne 0 ]; then kill "$child" 2>/dev/null || true; wait "$child" 2>/dev/null || true; fi; exit 0' INT TERM

restarts=0
while true; do
  "$@" &
  child=$!
  wait "$child"
  rc=$?
  child=0
  if [ "$rc" -eq 0 ]; then
    exit 0
  fi
  restarts=$((restarts + 1))
  echo "watchdog: command exited rc=$rc; restart #$restarts" >&2
  if [ "$MAX" -gt 0 ] && [ "$restarts" -gt "$MAX" ]; then
    echo "watchdog: max restarts ($MAX) reached; giving up" >&2
    exit 1
  fi
  sleep "$DELAY"
done
