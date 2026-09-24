#!/usr/bin/env bash
# Scan all library .bs files with the compiler --check and print per-file error counts.
set -u
BSCC=${BSCC:-bin/bshost}   # 主力编译器 bshost；BSCC=bin/bscc 可切回 C 引导器做差分
cd "$(dirname "$0")/.." || exit 1
dirs="${1:-L1-base L2-structure L3-interaction L4-domain codec protocol L6-app}"
total=0; clean=0; files=0
for d in $dirs; do
  [ -d "$d" ] || continue
  while IFS= read -r f; do
    files=$((files+1))
    out=$(timeout 60 "$BSCC" "$f" --check --quiet 2>&1)
    n=$(printf '%s' "$out" | grep -cE '\[E[0-9]+\]|[^导入]错误|找不到|类型不匹配|未定义|不匹配|必须|不能' )
    # count actual error lines more robustly: lines starting with spaces + path:line:
    n=$(printf '%s' "$out" | grep -cE '^  [^ ].*:[0-9]+:[0-9]+:')
    total=$((total+n))
    if [ "$n" -eq 0 ]; then clean=$((clean+1)); printf '%-52s OK\n' "$f"
    else printf '%-52s %s\n' "$f" "$n"; fi
  done < <(find "$d" -name '*.bs' | sort)
done
echo "------------------------------"
echo "files=$files clean=$clean total_errors=$total"
