#!/usr/bin/env bash
# Negative tests: each file under tests/errors/<name>.bs must emit the
# E-codes listed in tests/errors/<name>.codes (one code per line).
set -u
BSCC=${BSCC:-bin/bshost}   # 主力编译器 bshost；BSCC=bin/bscc 可切回 C 引导器做差分
cd "$(dirname "$0")/.." || exit 1
PASS=0; FAIL=0; FAILED=()
for src in tests/errors/*.bs; do
  [ -f "$src" ] || continue
  name=$(basename "$src" .bs)
  codes="tests/errors/$name.codes"
  [ -f "$codes" ] || continue
  out=$(timeout 60 "$BSCC" "$src" --check --quiet 2>&1)
  ok=1
  while IFS= read -r code; do
    [ -n "$code" ] || continue
    code=${code%$'\r'}   # Windows checkout（core.autocrlf=true）会给 .codes 落 CRLF，
                         # 剥掉 \r 再比对 —— Linux（LF）下这一条是空操作
    if ! printf '%s' "$out" | grep -qF "$code"; then
      ok=0
      echo "FAIL $name: missing $code"
    fi
  done < "$codes"
  if [ "$ok" -eq 1 ]; then PASS=$((PASS+1)); else FAIL=$((FAIL+1)); FAILED+=("$name"); fi
done
echo "============================="
echo "PASS=$PASS FAIL=$FAIL"
if [ ${#FAILED[@]} -gt 0 ]; then printf 'FAILED: %s\n' "${FAILED[@]}"; fi
exit $((FAIL>0))
