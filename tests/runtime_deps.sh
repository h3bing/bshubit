#!/usr/bin/env bash
# ================================================================
# @title: runtime_deps 门禁 — 运行时 extern 依赖台账
# @description: 项目是封闭系统：运行时依赖越少越好，能 BS 实现就不加 C extern。
#   本门禁把 bootcompiler/runtime.bs 的 extern 清单与 tests/data/runtime_externs.txt
#   对表：新增 extern 判红（要求先给「为什么不能 BS 实现」），移除只 INFO。
#   同时把 runtime_audit.py 判为「BS 可化」的存量候选与 docs/RUNTIME_DEPS.md 对表：
#   每个候选必须有处置行（保留理由或迁移计划），防止增量/存量两本账漂移。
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

# 去 CR：Windows 检出（core.autocrlf=true）下基线文件可能是 CRLF，而 runtime.bs 带
# eol=lf 属性——不对齐换行时 comm 会把 223 条全部当成「新增」，门禁在 Windows 恒红。
cur=$(grep '^extern fn' "$SRC" | sed -E 's/^extern fn ([A-Za-z0-9_]+).*/\1/' | tr -d '\r' | sort)
base=$(tr -d '\r' < "$BASE" | sort)
new=$(comm -13 <(printf '%s\n' "$base") <(printf '%s\n' "$cur"))
gone=$(comm -23 <(printf '%s\n' "$base") <(printf '%s\n' "$cur"))

n_cur=$(printf '%s\n' "$cur" | grep -c . || true)
n_base=$(printf '%s\n' "$base" | grep -c . || true)
echo "运行时 extern：当前 $n_cur / 基线 $n_base"

if [ -n "$new" ]; then
  echo "!! 新增运行时 extern（优先用 BS 实现；确需 C 时先更新基线与理由）："
  printf '%s\n' "$new" | sed 's/^/   + /'
  # 2026-12-29：新增 extern 还必须在 docs/RUNTIME_DEPS.md 里有一行登记（反引号名字），
  # 否则「更新基线」就变成了「把理由也一起跳过」。存量不在本检查内（存量见该文件的分组表）。
  miss=""
  for n in $new; do
    if ! grep -q "\`$n\`" docs/RUNTIME_DEPS.md 2>/dev/null; then
      miss="$miss $n"
    fi
  done
  if [ -n "$miss" ]; then
    echo "!! 以上新增 extern 未在 docs/RUNTIME_DEPS.md 登记「为什么 BS 做不到」：$miss"
  fi
fi
if [ -n "$gone" ]; then
  echo "INFO 可从基线移除（已不再声明）："
  printf '%s\n' "$gone" | sed 's/^/   - /'
fi

# 2026-12-29：存量半边 —— runtime_audit.py 判为「BS 可化」的每个名字，必须在
# docs/RUNTIME_DEPS.md 里有处置行（反引号名字）。新门口管增量，这条管存量，
# 两条合起来才是「运行时最小化」；任何一侧漂移都会在这里判红。
cand_miss=""
if [ -f tests/tools/runtime_audit.py ] && [ -f docs/RUNTIME_DEPS.md ]; then
  # Windows 的 python stdout 是 CRLF，不剔 \r 会把候选名当成「`hub_cos\r`」去对表 → 全判缺失
  cands=$(python3 tests/tools/runtime_audit.py --names 2>/dev/null | tr -d '\r' || true)
  n_cand=$(printf '%s\n' "$cands" | grep -c . || true)
  for n in $cands; do
    if ! grep -q "\`$n\`" docs/RUNTIME_DEPS.md; then
      cand_miss="$cand_miss $n"
    fi
  done
  n_miss=$(printf '%s' "$cand_miss" | grep -o 'hub_' | wc -l | tr -d ' ')
  echo "BS 可化候选：$n_cand 个；台账已处置 $((n_cand - n_miss)) 个"
  if [ -n "$cand_miss" ]; then
    echo "!! 以下 BS 可化候选未在 docs/RUNTIME_DEPS.md 逐条处置：$cand_miss"
  fi
else
  echo "!! 缺 tests/tools/runtime_audit.py 或 docs/RUNTIME_DEPS.md，无法核对存量候选"
  cand_miss="__missing__"
fi

# 分类计数（按前缀粗分，便于看「哪一类最重」）。
echo "分类计数："
for p in hub_ptr_ hub_tcc_ hub_win_ hub_x11_ hub_gdi_ hub_clip_ hub_tls_ hub_http_ hub_tcp_ hub_zip_ hub_deflate_ hub_thread_ hub_mutex_ hub_cond_ hub_sem_; do
  n=$(printf '%s\n' "$cur" | grep -c "^$p" || true)
  [ "$n" -gt 0 ] && echo "  $p $n"
done

if [ -n "$new" ] || [ -n "$cand_miss" ]; then
  echo "RESULT: FAIL"
  exit 1
fi
echo "RESULT: PASS"
exit 0
