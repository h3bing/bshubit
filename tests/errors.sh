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
# ★负例也可能落在 tests/cases/ 里：`field_fnptr_repro` 的 stdout 为空、exit 1，
# run.sh 的「exit 0 + stdout 逐字节」判据天生接不住它（旧注释还写成「固定 exit 42」）。
# 按本门口径这里点名核对诊断码，不复制源码（复制会漂），金标语义仍只认 E 码。
if [ -f tests/cases/field_fnptr_repro.bs ]; then
  case_out=$(timeout 60 "$BSCC" tests/cases/field_fnptr_repro.bs --check --quiet 2>&1)
  if printf '%s' "$case_out" | grep -qF 'E1026'; then
    PASS=$((PASS+1)); echo "OK   cases/field_fnptr_repro （E1026）"
  else
    FAIL=$((FAIL+1)); FAILED+=("cases/field_fnptr_repro"); echo "FAIL cases/field_fnptr_repro: 缺 E1026"
  fi
fi
echo "============================="
echo "PASS=$PASS FAIL=$FAIL"
if [ ${#FAILED[@]} -gt 0 ]; then printf 'FAILED: %s\n' "${FAILED[@]}"; fi
# ★判决行（§297）：本道此前**只印 PASS=/FAIL= 就 exit** —— 聚合器 `all_gates.sh`
#   的绿要四半一起点头（rc==0 ∧ ≥1 个 RESULT: PASS ∧ 0 个 FAIL ∧ 0 个 SKIP），
#   少了这一行，一道 24/24 全绿的门会被读成「一句不说的门 = 没印判决 = 不过」。
#   2026-11-22 接线时补上。
if [ "$FAIL" -eq 0 ] && [ "$PASS" -gt 0 ]; then
  echo "RESULT: PASS"
  exit 0
fi
echo "RESULT: FAIL"
exit 1
