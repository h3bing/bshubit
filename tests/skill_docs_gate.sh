#!/usr/bin/env bash
# ================================================================
# @title: 技能文档门禁 — .agent/skills/*.md 与基线/索引/工具名对表
# @description:
#   技能是给 agent 的过程性规范（审计/运行时/语言/挂载/跨平台/封闭系统/书写/进化）。
#   它们不是"写了就算"的文档：首行 `allowed_tools:` 由 tool_guard 硬执行，
#   工具名写错 = 该技能在运行期被静默当成"白名单为空"或拒掉；文件与索引/基线漂移
#   会让 agent 找不到该读哪份。本门禁把四件事钉在一起：
#     ① 基线 tests/data/skill_docs.txt 与磁盘 .agent/skills/*.md 双向一致；
#     ② 每个文件首行是 `allowed_tools: a,b,...`；
#     ③ 白名单里的每个工具名都在 L6-app/agent/tools/registry.bs 的注册表里；
#     ④ 正文非空，且 docs/agent_skills.md 的索引提到它。
#   判据是"能红"：任一条不满足就 RESULT: FAIL。
# @usage: bash tests/skill_docs_gate.sh
# @complexity: small
# ================================================================
set -u
cd "$(dirname "$0")/.." || exit 1

BASE=tests/data/skill_docs.txt
DIR=.agent/skills
INDEX=docs/agent_skills.md
REG=L6-app/agent/tools/registry.bs

for f in "$BASE" "$INDEX" "$REG"; do
  [ -f "$f" ] || { echo "!! 缺少 $f"; echo "RESULT: FAIL"; exit 2; }
done
[ -d "$DIR" ] || { echo "!! 缺少目录 $DIR"; echo "RESULT: FAIL"; exit 2; }

# 注册表里的工具名（19 件，与 tools/registry.bs 的 tool_registry_one 对齐）
tools=$(grep -oE 'tool_registry_one\("[a-z_]+"' "$REG" | sed -E 's/.*"([a-z_]+)"/\1/' | sort -u)
n_tools=$(printf '%s\n' "$tools" | grep -c . || true)
if [ "$n_tools" -eq 0 ]; then
  echo "!! 从 $REG 抽不到任何 tool_registry_one 名字 —— 量具坏了"
  echo "RESULT: FAIL"
  exit 2
fi
echo "注册表工具：$n_tools 件"

base_list=$(grep -vE '^\s*(#|$)' "$BASE" | sort -u)
n_base=$(printf '%s\n' "$base_list" | grep -c . || true)
echo "技能基线：$n_base 份"

fail=0

# ① 基线 ↔ 磁盘 双向
disk_list=$(for f in "$DIR"/*.md; do [ -f "$f" ] && basename "$f" .md; done | sort -u)
d1=$(comm -3 <(printf '%s\n' "$base_list") <(printf '%s\n' "$disk_list"))
if [ -n "$d1" ]; then
  echo "!! 基线 tests/data/skill_docs.txt 与 $DIR 不一致（左=基线独有，右=磁盘独有）："
  printf '%s\n' "$d1" | sed 's/^/   /'
  fail=1
fi

# ②③④ 逐份
for name in $base_list; do
  f="$DIR/$name.md"
  if [ ! -f "$f" ]; then
    echo "!! 基线里有 '$name'，但 $f 不存在"
    fail=1
    continue
  fi
  first=$(head -1 "$f")
  case "$first" in
    "allowed_tools: "*) ;;
    *)
      echo "!! $f 首行不是 'allowed_tools: a,b,...'（实际：$first）"
      fail=1
      continue
      ;;
  esac
  ts=${first#allowed_tools: }
  ts=$(printf '%s' "$ts" | tr -d ' \r')
  if [ -z "$ts" ]; then
    echo "!! $f 的 allowed_tools 为空（空 = 不限制，技能文档不该这样）"
    fail=1
  fi
  IFS=',' read -r -a arr <<< "$ts"
  for t in "${arr[@]}"; do
    [ -n "$t" ] || continue
    if ! printf '%s\n' "$tools" | grep -qx "$t"; then
      echo "!! $f 的白名单含未注册工具 '$t'（注册表里没有）"
      fail=1
    fi
  done
  body_lines=$(tail -n +2 "$f" | grep -c . || true)
  if [ "$body_lines" -lt 3 ]; then
    echo "!! $f 正文不足 3 行（只有头行/空文件）"
    fail=1
  fi
  if ! grep -q "\`$name\`" "$INDEX"; then
    echo "!! $INDEX 没有提到 '$name'（技能索引缺项）"
    fail=1
  fi
done

if [ "$fail" -ne 0 ]; then
  echo "RESULT: FAIL"
  exit 1
fi
echo "RESULT: PASS"
exit 0
