#!/bin/bash
# 词法交叉验证门禁: bscc --emit-tokens (C 词法器) vs L4-domain/compiler/lexer.bs
# 两侧对同一文件逐字节比对 token 流 (LABEL \t LINE \t LEXEME), 并核对退出码
cd "$(dirname "$0")/.." || exit 1

# ★WSL→Windows 互操作两约束（2026-11-08 定，§291）：产物落仓库内相对
#   路径（`bin/bshost` 是 PE，`-o /tmp/...` 会写到宿主机 `E:\tmp\`）；
#   `BSLEX_IN` 须登记 WSLENV 才透传给 PE 进程（不登记则驱动读不到输入、
#   回用法退出码 2）。WSLENV 在原生 Linux（CI）无副作用。
TMPD="$(# ★2026-11-23（bug.md §412）：临时目录建在**仓库树内**是刻意的 ——
# bash 侧与 PE 侧必须看到同一个目录（`-o /tmp/...` 会落到 E:\tmp）。
# 但 `timeout` 杀进程时 EXIT trap 未必跑得成 ⇒ 被杀的那一遍会留下残壳，
# 而 `find . -name '*.bs'` 会把它当语料扫（实测 bshost_cross 语料里出现
# `tests/.gates_tmp.JdWB46/bsema.bs`）。⇒ 启动时先清旧残壳。
rm -rf tests/.gates_tmp.* 2>/dev/null || true
mktemp -d tests/.gates_tmp.XXXXXX)"
BSLEX="$TMPD/bslex"
OUT_C="$TMPD/out.c"; OUT_BS="$TMPD/out.bs"
trap 'rm -rf "$TMPD"' EXIT
export WSLENV=BSLEX_IN:u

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
    # ★越界字面量语料（>4095 字节）：plans/gap_todo.bs 的 T-IMG-04 值本体
    #   4802 / 22649 字节；tests/cases/long_string.bs 是定向回归（4094 个 'a' +
    #   「中」+ TAIL = 4101 字节，旧上限会切进「中」的 UTF-8 序列）。
    #   契约：两侧都打**完整**词素 —— C 侧 dump 走 Token.value.str_val（完整串；
    #   lexeme 仍是 4096 的诊断副本），BS 侧 driver 运行时按需读全文
    #   （lexcore.bs 的 LEX_CAP / buf_grow）。2026-10-28 对齐后本门禁全绿；
    #   历史见 bug.md §259 / §261 / §262。
    plans/gap_todo.bs
    tests/cases/long_string.bs
)

pass=0; fail=0; total=0
for f in "${FILES[@]}"; do
    # ★清单里的一份**不存在 = 这道门自己失效了**，不是「跳过这一档」。
    #   旧写法是 `echo SKIP; continue`（实测 §297：把三份改名后仍能读
    #   `files=9 pass=9 fail=0` + `RESULT: PASS`，rc=0 —— 少跑了三份而判决一字未变）。
    #   这里的语料是**手写的固定清单**（不是 glob），清单本身就是契约 ⇒ 缺件必红。
    [ -f "$f" ] || { echo "FAIL 清单里的语料不存在: $f（固定清单少一份 = 门禁覆盖面自己缩水）"; fail=$((fail + 1)); continue; }
    total=$((total + 1))
    bin/bscc "$f" --emit-tokens - >"$OUT_C" 2>/dev/null; rc1=$?
    BSLEX_IN="$f" "$BSLEX" >"$OUT_BS" 2>/dev/null; rc2=$?
    if [ "$rc1" -ne "$rc2" ]; then
        echo "FAIL $f (退出码 $rc1 vs $rc2)"
        fail=$((fail + 1))
    elif ! cmp -s "$OUT_C" "$OUT_BS"; then
        echo "FAIL $f (token 流不一致)"
        diff "$OUT_C" "$OUT_BS" | head -8
        fail=$((fail + 1))
    else
        pass=$((pass + 1))
    fi
done

echo "词法交叉: files=$total/${#FILES[@]} pass=$pass fail=$fail"
# ★「**一段都没处理**」不是通过（§300 补：那三道差分门早有这条护栏，★这两道交叉门
#   此前**根本没有** —— 把 `FILES` 清单清空 ⇒ 循环一次不进 ⇒ `fail=0` 读起来就是绿。
#   §297 修的是「清单里的文件不存在」，这一格修的是「清单本身为空」，两条不是同一条。）
if [ "$fail" -eq 0 ] && [ "$total" -gt 0 ]; then echo "RESULT: PASS"; else echo "RESULT: FAIL"; fi
[ "$fail" -eq 0 ] && [ "$total" -gt 0 ] || exit 1
exit 0
