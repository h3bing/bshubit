#!/usr/bin/env bash
# HEAPGUARD 探针门禁（2026-11-23 加，bug.md §404 / DEBT D-11 ②）
#
# 为什么需要单独一道：探针（`bootcompiler/bscc_runtime.h` 的 TEMP-PROBE）
# 原先是「命中即 AV」—— 于是它的读数只有两种：崩了（≥1 次）或没崩（0 次）。
# 而「没崩」**什么都没排除**：命中与否取决于越界写**落在哪**（§404 的 vtt
# 实证：一块 16B 缓冲被写了第 17 字节，落点在 padding 上 ⇒ 0 命中）。
# 三遍全量回归的命中数 10 → 3 → 0，而真正修掉的 bug 与那 4 个消失无关 ——
# 消失的时间点正好是重建 `bin/bshost`。
#
# 所以这道门判两件事，缺一件都不算判：
#   A. **灵敏度**：一个**确定性**的越界写（Tier-2 块尾 8B 哨兵 0xC5 被改）
#      必须被探针抓到（hits≥1），且程序**必须跑完**（rc=0）——
#      这一条同时钉住「探针还活着」与「探针不再故意 AV」（① 的两半）。
#   B. **干净**：一个不越界的程序必须 hits=0。
#   C. **真实案例抽检**：几个历史命中案的当前读数。
#      ★**这一档必须连着它的局限一起读**：它是「这一遍的布局没把越界写送到
#      哨兵上」，**不是**「没有越界写」（§404）。③（逐案修越界写）未完成前，
#      这一档的绿**不构成**内存安全证据 —— 它只构成「探针在读数」。
#
# 用法： bash tests/heapguard_gate.sh
set -u
cd "$(dirname "$0")/.." || exit 1
BSCC=${BSCC:-bin/bshost}
W="$PWD/.temp/hg_gate"
rm -rf "$W"; mkdir -p "$W" || { echo "RESULT: FAIL"; exit 1; }
export BS_HEAPGUARD_PROBE=1
PASS=0; FAIL=0; FAILED=()

# ---- A. 灵敏度：确定性越界写（Tier-2 尾哨兵）必须命中且程序存活 ----
cat > "$W/oob.bs" <<'EOF'
fn main() -> I32:
    let p: Ptr = hub_heap_alloc(8)
    hub_set_byte(p, 8, 65)      # 第 9 字节 = 尾哨兵区（8B 0xC5）
    hub_heap_free(p)
    hub_print("alive")
    return 0
EOF
timeout 120 "$BSCC" "$W/oob.bs" -o "$W/oob.exe" > "$W/oob.cc" 2>&1
crc=$?
if [ "$crc" -ne 0 ]; then
  echo "FAIL 灵敏度: 编译失败 rc=$crc"; cat "$W/oob.cc"; FAIL=$((FAIL+1)); FAILED+=("灵敏度-编译")
else
  timeout 60 "$W/oob.exe" > "$W/oob.out" 2> "$W/oob.err"
  rrc=$?
  hits=$(sed -n 's/.*\[HEAPGUARD\] hits=\([0-9]*\).*/\1/p' "$W/oob.err")
  if [ "$rrc" -eq 0 ] && [ "${hits:-x}" -ge 1 ] 2>/dev/null && grep -q alive "$W/oob.out"; then
    echo "ok 灵敏度: 越界写被命中 hits=$hits 且程序跑完 rc=0（不再故意 AV）"
    PASS=$((PASS+1))
  else
    echo "FAIL 灵敏度: rc=$rrc hits=${hits:-缺失} out=$(cat "$W/oob.out")"
    echo "  ↑ 三种可能：① 探针被静默掉（hits 缺失 = 判据缺席，§297 那一族）；
      ② 越界写没被哨兵抓到（探针失效）；③ 命中后又崩了（AV 没删干净）。"
    sed -n '1,12p' "$W/oob.err"
    FAIL=$((FAIL+1)); FAILED+=("灵敏度")
  fi
fi

# ---- B. 干净程序必须 hits=0（判据缺席与恒非零都要红） ----
cat > "$W/clean.bs" <<'EOF'
fn main() -> I32:
    let s: string = "hello"
    hub_print(s)
    return 0
EOF
timeout 120 "$BSCC" "$W/clean.bs" -o "$W/clean.exe" > "$W/clean.cc" 2>&1
if [ $? -ne 0 ]; then
  echo "FAIL 干净档: 编译失败"; cat "$W/clean.cc"; FAIL=$((FAIL+1)); FAILED+=("干净-编译")
else
  timeout 60 "$W/clean.exe" > "$W/clean.out" 2> "$W/clean.err"
  hits=$(sed -n 's/.*\[HEAPGUARD\] hits=\([0-9]*\).*/\1/p' "$W/clean.err")
  if [ "${hits:-缺失}" = "0" ]; then
    echo "ok 干净档: hits=0"
    PASS=$((PASS+1))
  else
    echo "FAIL 干净档: hits=${hits:-缺失} —— 要么读数缺席（§297），要么有案外命中"
    sed -n '1,12p' "$W/clean.err"
    FAIL=$((FAIL+1)); FAILED+=("干净档")
  fi
fi

# ---- C. 真实案例抽检（★布局敏感，见头注）----
for case in hub_path vtt; do
  src="tests/cases/$case.bs"
  [ -f "$src" ] || { echo "FAIL 抽检 $case: 案源缺席 $src"; FAIL=$((FAIL+1)); FAILED+=("$case-缺席"); continue; }
  timeout 300 "$BSCC" "$src" -o "$W/$case.exe" > "$W/$case.cc" 2>&1
  if [ $? -ne 0 ]; then
    echo "FAIL 抽检 $case: 编译失败"; tail -5 "$W/$case.cc"; FAIL=$((FAIL+1)); FAILED+=("$case-编译")
    continue
  fi
  timeout 180 "$W/$case.exe" > "$W/$case.out" 2> "$W/$case.err"
  hits=$(sed -n 's/.*\[HEAPGUARD\] hits=\([0-9]*\).*/\1/p' "$W/$case.err")
  if [ "${hits:-缺失}" = "0" ]; then
    echo "ok 抽检 $case: hits=0（★布局敏感，见头注 —— 不等于「无越界写」）"
    PASS=$((PASS+1))
  else
    echo "FAIL 抽检 $case: hits=${hits:-缺失}"
    grep -m3 -A4 "HEAPGUARD\[" "$W/$case.err"
    FAIL=$((FAIL+1)); FAILED+=("$case")
  fi
done

# ---- D. 确定性档：guard page（D-11③ 的前置，2026-12-11）----
# A 档证明尾哨兵能抓到越界，但它仍取决于越界写落在哨兵上；这一档把 Tier-2 每块
# 放到 guard page 之前，越过 16B 对齐余量即**当场 SIGSEGV**，不再取决于布局。
if [ "${OS:-}" = "Windows_NT" ]; then
  echo "skip guard 档: Windows 无 mmap（普通档仍由 A/B/C 判）"
else
  export BS_HEAPGUARD_GUARD=1
  cat > "$W/guard.bs" <<'EOF'
fn main() -> I32:
    let p: Ptr = hub_heap_alloc(8)
    hub_set_byte(p, 16, 65)     # 8B 载荷 → 16B 对齐尾；再越 8B 就踩 guard 页
    hub_heap_free(p)
    return 0
EOF
  timeout 120 "$BSCC" "$W/guard.bs" -o "$W/guard.exe" > "$W/guard.cc" 2>&1
  if [ $? -ne 0 ]; then
    echo "FAIL guard 档: 编译失败"; tail -5 "$W/guard.cc"; FAIL=$((FAIL+1)); FAILED+=("guard-编译")
  else
    # 外层再收一次 stderr：SIGSEGV 时 bash 自己会打一行 "Segmentation fault"，
    # 那不是被测程序的读数；程序自己的 stderr 仍进 guard.err。
    { timeout 60 "$W/guard.exe" > "$W/guard.out" 2> "$W/guard.err"; grc=$?; } 2>/dev/null
    if [ "$grc" -eq 139 ]; then
      echo "ok guard 档: 越界写当场 SIGSEGV（rc=139，确定性）"
      PASS=$((PASS+1))
    else
      echo "FAIL guard 档: rc=$grc（期望 139）—— guard 页没生效或越界没踩到它"
      sed -n '1,8p' "$W/guard.err"; FAIL=$((FAIL+1)); FAILED+=("guard")
    fi
  fi
  cat > "$W/gclean.bs" <<'EOF'
fn main() -> I32:
    let s: string = "hello"
    hub_print(s)
    return 0
EOF
  timeout 120 "$BSCC" "$W/gclean.bs" -o "$W/gclean.exe" > "$W/gclean.cc" 2>&1
  if [ $? -ne 0 ]; then
    echo "FAIL guard 干净档: 编译失败"; FAIL=$((FAIL+1)); FAILED+=("guard-clean-编译")
  else
    timeout 60 "$W/gclean.exe" > "$W/gclean.out" 2> "$W/gclean.err"
    ghits=$(sed -n 's/.*\[HEAPGUARD\] hits=\([0-9]*\).*/\1/p' "$W/gclean.err")
    if [ "${ghits:-缺失}" = "0" ]; then
      echo "ok guard 干净档: hits=0"
      PASS=$((PASS+1))
    else
      echo "FAIL guard 干净档: hits=${ghits:-缺失}"
      sed -n '1,8p' "$W/gclean.err"; FAIL=$((FAIL+1)); FAILED+=("guard-clean")
    fi
  fi
  unset BS_HEAPGUARD_GUARD
fi

echo "============================="
echo "PASS=$PASS FAIL=$FAIL"
if [ ${#FAILED[@]} -gt 0 ]; then printf 'FAILED: %s\n' "${FAILED[@]}"; fi
# ★判决行（§297）：本道此前不存在；补上它与聚合器的四半判据对齐。
if [ "$FAIL" -eq 0 ] && [ "$PASS" -gt 0 ]; then
  echo "RESULT: PASS"
  exit 0
fi
echo "RESULT: FAIL"
exit 1
