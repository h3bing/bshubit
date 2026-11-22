#!/bin/bash
# 语法交叉验证门禁: bscc --emit-ast (C 递归下降语法器) vs L4-domain/compiler/parser.bs
# 两侧对同一文件逐字节比对 AST 导出树, 并核对退出码 (树在有错误时仍须一致打印)
cd "$(dirname "$0")/.." || exit 1

# ★WSL→Windows 互操作两约束（2026-11-08 定，§291）：产物落仓库内相对
#   路径（`bin/bshost` 是 PE，`-o /tmp/...` 会写到宿主机 `E:\tmp\`）；
#   `BSPARSE_*` 须登记 WSLENV 才透传给 PE 进程（不登记则驱动读不到输入、
#   回用法退出码 2）。WSLENV 在原生 Linux（CI）无副作用。
TMPD="$(mktemp -d tests/.gates_tmp.XXXXXX)"
BSPARSE="$TMPD/bsparse"
OUT_C="$TMPD/out.c"; OUT_BS="$TMPD/out.bs"
trap 'rm -rf "$TMPD"' EXIT
export WSLENV=BSPARSE_IN:u:BSPARSE_IR:u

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
    bin/bscc "$f" --emit-ast - >"$OUT_C" 2>/dev/null; rc1=$?
    BSPARSE_IN="$f" "$BSPARSE" >"$OUT_BS" 2>/dev/null; rc2=$?
    if [ "$rc1" -ne "$rc2" ]; then
        echo "FAIL $f (退出码 $rc1 vs $rc2)"
        fail=$((fail + 1))
    elif ! cmp -s "$OUT_C" "$OUT_BS"; then
        echo "FAIL $f (AST 不一致)"
        diff "$OUT_C" "$OUT_BS" | head -8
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
    BSPARSE_IR=1 BSPARSE_IN="$f" "$BSPARSE" >"$TMPD/pzir1" 2>/dev/null; r1=$?
    BSPARSE_IR=1 BSPARSE_IN="$f" "$BSPARSE" >"$TMPD/pzir2" 2>/dev/null; r2=$?
    if [ "$r1" -ne "$r2" ] || ! cmp -s "$TMPD/pzir1" "$TMPD/pzir2" || [ ! -s "$TMPD/pzir1" ]; then
        echo "FAIL IR $f (序列化不确定)"
        irfail=$((irfail + 1))
    else
        irpass=$((irpass + 1))
    fi
    rm -f "$TMPD/pzir1" "$TMPD/pzir2"
done
[ "$irfail" -eq 0 ] || exit 1
echo "IR 序列化确定性: files=${#IRFILES[@]} pass=$irpass fail=$irfail"
if [ "$fail" -eq 0 ] && [ "$irfail" -eq 0 ]; then echo "RESULT: PASS"; else echo "RESULT: FAIL"; fi
[ "$irfail" -eq 0 ] || exit 1
