#!/usr/bin/env bash
# T-TOOL-GATEBIT ②收口：把「量具的量具」登记表结果**落金标 + 接成门**
# （all_gates.sh 的一道；序号随 GATES 数组增长而变，别写死）。跑 tests/tools/inject_gate_bite.py（每条三档：
# 基线绿 ⇒ 注入落期望档 ⇒ 还原回绿），抽**稳定判线**（条目名 期望->读到 落位）
# 与金标 tests/expected/gate_bite.out 逐行对表。自报秒数与 rc 是读数，
# 不进对表；工具 rc!=0（档不落位 / 还原比对失败）直接红。
# 金标语义 = 全部落位 + RESULT: PASS；对表缺席/多出/不符一律红。
source "$(dirname "$0")/paths.sh"
cd "$(dirname "$0")/.." || exit 1
EXPECT=tests/expected/gate_bite.out
TMP="$(mktemp "$BSH_TEMP/gbite.XXXXXX")"; trap 'rm -f "$TMP" "$TMP.got"' EXIT

[ -f "$EXPECT" ] || { echo "FAIL gate_bite: 金标 $EXPECT 不存在（欠账）"; exit 1; }

python3 tests/tools/inject_gate_bite.py > "$TMP" 2>&1
rc=$?
if [ "$rc" -ne 0 ]; then
    echo "FAIL gate_bite: 工具 rc=$rc（有档不落位或还原比对失败）"
    grep -E '✗|!!' "$TMP" | head -5
    exit 1
fi

python3 - "$TMP" "$TMP.got" <<'PYEOF'
import sys, re
src, dst = sys.argv[1], sys.argv[2]
out = []
result_line = None
for ln in open(src, encoding='utf-8'):
    m = re.match(r'^(\S+)\s+(GREEN|FAIL|SKIP|TIMEOUT)\s+(GREEN|FAIL|SKIP|TIMEOUT|NOVERDICT|PASS)\s+(-?\d+)\s+[\d.]+\s+(✓|✗)\s*$', ln)
    if m:
        out.append('%s %s->%s %s' % (m.group(1), m.group(2), m.group(3), m.group(5)))
    m2 = re.match(r'^RESULT: .*$', ln)
    if m2: result_line = ln.rstrip()
with open(dst, 'w', encoding='utf-8') as f:
    f.write(chr(10).join(out) + chr(10) + (result_line or '') + chr(10))
PYEOF

fail=0
while IFS= read -r line; do
    [ -z "$line" ] && continue
    if ! grep -qxF "$line" "$TMP.got"; then
        echo "FAIL gate_bite: $line"
        fail=$((fail+1))
    fi
done < "$EXPECT"

# 多出/落位 ✗ 的判线也红
bad2="$(grep -vxF -f "$EXPECT" "$TMP.got" || true)"
if [ -n "$bad2" ]; then
    printf '%s
' "$bad2" | sed 's/^/FAIL gate_bite: 多出或不符 /'
    fail=$((fail + $(printf '%s
' "$bad2" | grep -c '')))
fi

if [ "$fail" -gt 0 ]; then
    echo "RESULT: FAIL（$fail 条判线不符）"
    exit 1
fi
total="$(grep -c '✓\|✗' "$TMP")"
okn="$(grep -c '✓' "$TMP")"
echo "RESULT: PASS（量具的量具：$okn/$total 档全落期望位）"
