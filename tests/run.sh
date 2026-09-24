#!/usr/bin/env bash
# Tests runner for ByteStream compiler (bshost).
# Each test: tests/cases/<name>.bs  ->  expected stdout in tests/expected/<name>.out
#   --args "..."                    ->  extra CLI args to the compiler (e.g. "--check")
# Usage: bash tests/run.sh [filter]
set -u
BSCC=${BSCC:-bin/bshost}   # 主力编译器 bshost；BSCC=bin/bscc 可切回 C 引导器做差分
cd "$(dirname "$0")/.." || exit 1
PASS=0; FAIL=0; FAILED=()
filter="${1:-}"
for src in tests/cases/*.bs; do
  name=$(basename "$src" .bs)
  if [ -n "$filter" ] && [[ "$name" != *"$filter"* ]]; then continue; fi
  expected="tests/expected/$name.out"
  [ -f "$expected" ] || { continue; }
  extra=""
  if [ -f "tests/cases/$name.args" ]; then extra=$(cat "tests/cases/$name.args"); fi
  actual=$(timeout 30 "$BSCC" "$src" --run --quiet $extra 2>&1)
  ec=$?
  if [ $ec -ne 0 ]; then
    FAIL=$((FAIL+1)); FAILED+=("$name (exit $ec)")
    echo "FAIL $name: $BSCC exit $ec"
    echo "$actual" | head -5 | sed 's/^/    /'
    continue
  fi
  want=$(cat "$expected")
  if [ "$actual" = "$want" ]; then
    PASS=$((PASS+1))
  else
    FAIL=$((FAIL+1)); FAILED+=("$name (output mismatch)")
    echo "FAIL $name: output mismatch"
    echo "  want: $(echo "$want" | head -3 | tr '\n' '|')"
    echo "  got:  $(echo "$actual" | head -3 | tr '\n' '|')"
  fi
done
echo "============================="
echo "PASS=$PASS FAIL=$FAIL"
if [ ${#FAILED[@]} -gt 0 ]; then printf 'FAILED: %s\n' "${FAILED[@]}"; fi
exit $((FAIL>0))