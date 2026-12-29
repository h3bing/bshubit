#!/usr/bin/env bash
# ================================================================
# @title: runtime_deps 门禁 — 运行时 extern 依赖台账
# @description: 项目是封闭系统：运行时依赖越少越好，能 BS 实现就不加 C extern。
#   本门禁把 bootcompiler/runtime.bs 的 extern 清单与 tests/data/runtime_externs.txt
#   对表：新增 extern 判红（要求先给「为什么不能 BS 实现」），移除只 INFO。
# @usage: bash tests/runtime_deps.sh
# @complexity: small
# ================================================================
set -u
cd "$(dirname "$0")/.." || exit 1

BASE="tests/data/runtime_externs.txt"
SRC="bootcompiler/runtime.bs"
if [ ! -f "$BASE" ] || [ ! -f "$SRC" ]; then
  echo "!! 缺 $BASE 或 $SRC"
  echo "RESULT: FAIL"
  exit 1
fi

cur=$(grep '^extern fn' "$SRC" | sed -E 's/^extern fn ([A-Za-z0-9_]+).*/\1/' | sort)
base=$(sort "$BASE")
new=$(comm -13 <(printf '%s\n' "$base") <(printf '%s\n' "$cur"))
gone=$(comm -23 <(printf '%s\n' "$base") <(printf '%s\n' "$cur"))

n_cur=$(printf '%s\n' "$cur" | grep -c . || true)
n_base=$(printf '%s\n' "$base" | grep -c . || true)
echo "运行时 extern：当前 $n_cur / 基线 $n_base"

if [ -n "$new" ]; then
  echo "!! 新增运行时 extern（优先用 BS 实现；确需 C 时先更新基线与理由）："
  printf '%s\n' "$new" | sed 's/^/   + /'
fi
if [ -n "$gone" ]; then
  echo "INFO 可从基线移除（已不再声明）："
  printf '%s\n' "$gone" | sed 's/^/   - /'
fi

# 分类计数（按前缀粗分，便于看「哪一类最重」）。
echo "分类计数："
for p in hub_ptr_ hub_tcc_ hub_win_ hub_x11_ hub_gdi_ hub_clip_ hub_tls_ hub_http_ hub_tcp_ hub_zip_ hub_deflate_ hub_thread_ hub_mutex_ hub_cond_ hub_sem_; do
  n=$(printf '%s\n' "$cur" | grep -c "^$p" || true)
  [ "$n" -gt 0 ] && echo "  $p $n"
done

if [ -n "$new" ]; then
  echo "RESULT: FAIL"
  exit 1
fi
echo "RESULT: PASS"
exit 0
