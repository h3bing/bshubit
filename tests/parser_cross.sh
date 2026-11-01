#!/bin/bash
# 语法交叉验证门禁: bscc --emit-ast (C 递归下降语法器) vs L4-domain/compiler/parser.bs
# 两侧对同一文件逐字节比对 AST 导出树, 并核对退出码 (树在有错误时仍须一致打印)
cd "$(dirname "$0")/.." || exit 1

BSPARSE="$(mktemp /tmp/bsparse.XXXXXX)"
trap 'rm -f "$BSPARSE"' EXIT

if ! bin/bshost L4-domain/compiler/parser.bs -o "$BSPARSE" >/dev/null 2>&1; then
    echo "语法交叉: 构建 parser.bs 失败"
    exit 1
fi

FILES=(
    tests/fixtures/parse_edge.bs
    L1-base/hub_ptr.bs
    L4-domain/compiler/lexcore.bs
    L4-domain/compiler/lexer.bs
    L4-domain/compiler/parser.bs
    L2-structure/hub_buffer.bs
    L2-structure/hub_fmt.bs
    L4-domain/network/hub_sse.bs
    L5-pipe/net_pipe.bs
    L5-pipe/doc_pipe.bs
    tests/cases/static_table.bs
    # 长字面量回归：AST dump 同样必须走完整串（str_val），
    # 否则 C 侧停在 4095、BS 侧全文（bug.md §262）。
    tests/cases/long_string.bs
    plans/gap_todo.bs
)

pass=0; fail=0; total=0
for f in "${FILES[@]}"; do
    [ -f "$f" ] || { echo "SKIP 缺失文件: $f"; continue; }
    total=$((total + 1))
    bin/bscc "$f" --emit-ast - >"$BSPARSE.c" 2>/dev/null; rc1=$?
    BSPARSE_IN="$f" "$BSPARSE" >"$BSPARSE.bs" 2>/dev/null; rc2=$?
    if [ "$rc1" -ne "$rc2" ]; then
        echo "FAIL $f (退出码 $rc1 vs $rc2)"
        fail=$((fail + 1))
    elif ! cmp -s "$BSPARSE.c" "$BSPARSE.bs"; then
        echo "FAIL $f (AST 不一致)"
        diff "$BSPARSE.c" "$BSPARSE.bs" | head -8
        fail=$((fail + 1))
    else
        pass=$((pass + 1))
    fi
done

echo "语法交叉: files=$total pass=$pass fail=$fail"
[ "$fail" -eq 0 ] || exit 1

# AST→hub_ir 确定性: 同文件两次规范序列化 hex 必须逐字节一致
IRFILES=(tests/fixtures/parse_edge.bs tests/cases/static_table.bs L4-domain/compiler/parser.bs)
irpass=0; irfail=0
for f in "${IRFILES[@]}"; do
    [ -f "$f" ] || continue
    BSPARSE_IR=1 BSPARSE_IN="$f" "$BSPARSE" >/tmp/pzir1.$$ 2>/dev/null; r1=$?
    BSPARSE_IR=1 BSPARSE_IN="$f" "$BSPARSE" >/tmp/pzir2.$$ 2>/dev/null; r2=$?
    if [ "$r1" -ne "$r2" ] || ! cmp -s /tmp/pzir1.$$ /tmp/pzir2.$$ || [ ! -s /tmp/pzir1.$$ ]; then
        echo "FAIL IR $f (序列化不确定)"
        irfail=$((irfail + 1))
    else
        irpass=$((irpass + 1))
    fi
    rm -f /tmp/pzir1.$$ /tmp/pzir2.$$
done
[ "$irfail" -eq 0 ] || exit 1
echo "IR 序列化确定性: files=${#IRFILES[@]} pass=$irpass fail=$irfail"
if [ "$fail" -eq 0 ] && [ "$irfail" -eq 0 ]; then echo "RESULT: PASS"; else echo "RESULT: FAIL"; fi
[ "$irfail" -eq 0 ] || exit 1
