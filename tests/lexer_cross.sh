#!/bin/bash
# 词法交叉验证门禁: bscc --emit-tokens (C 词法器) vs L4-domain/compiler/lexer.bs
# 两侧对同一文件逐字节比对 token 流 (LABEL \t LINE \t LEXEME), 并核对退出码
cd "$(dirname "$0")/.." || exit 1

BSLEX="$(mktemp /tmp/bslex.XXXXXX)"
trap 'rm -f "$BSLEX"' EXIT

if ! bin/bshost L4-domain/compiler/lexer.bs -o "$BSLEX" >/dev/null 2>&1; then
    echo "词法交叉: 构建 lexer.bs 失败"
    exit 1
fi

FILES=(
    tests/fixtures/lex_edge.bs
    L4-domain/compiler/lexer.bs
    L4-domain/compiler/lexcore.bs
    core.bs
    L1-base/hub_ptr.bs
    L2-structure/hub_buffer.bs
    L2-structure/hub_fmt.bs
    L4-domain/network/hub_sse.bs
    L5-pipe/net_pipe.bs
    tests/cases/static_table.bs
)

pass=0; fail=0; total=0
for f in "${FILES[@]}"; do
    [ -f "$f" ] || { echo "SKIP 缺失文件: $f"; continue; }
    total=$((total + 1))
    bin/bscc "$f" --emit-tokens - >"$BSLEX.c" 2>/dev/null; rc1=$?
    BSLEX_IN="$f" "$BSLEX" >"$BSLEX.bs" 2>/dev/null; rc2=$?
    if [ "$rc1" -ne "$rc2" ]; then
        echo "FAIL $f (退出码 $rc1 vs $rc2)"
        fail=$((fail + 1))
    elif ! cmp -s "$BSLEX.c" "$BSLEX.bs"; then
        echo "FAIL $f (token 流不一致)"
        diff "$BSLEX.c" "$BSLEX.bs" | head -8
        fail=$((fail + 1))
    else
        pass=$((pass + 1))
    fi
done

echo "词法交叉: files=$total pass=$pass fail=$fail"
if [ "$fail" -eq 0 ]; then echo "RESULT: PASS"; else echo "RESULT: FAIL"; fi
[ "$fail" -eq 0 ] || exit 1
exit 0
