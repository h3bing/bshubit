#!/bin/bash
# 二阶段定点检验: C-bscc 编译出 bscc1 → bscc1 编译出 bscc2 → 两者输出逐字节相等
# 语料级复验: bscc2 对全部可通过 --check 的 .bs 复现 C-bscc 的 --emit-c 输出
source "$(dirname "$0")/paths.sh"
cd "$(dirname "$0")/.." || exit 1

SRC=L4-domain/compiler/codegen.bs
B1="$(mktemp "$BSH_TEMP/fp.b1.XXXXXX")"; B2="$(mktemp "$BSH_TEMP/fp.b2.XXXXXX")"
T1="$(mktemp "$BSH_TEMP/fp.t1.XXXXXX")"
C1="$(mktemp "$BSH_TEMP/fp.c1.XXXXXX").c"; C2="$(mktemp "$BSH_TEMP/fp.c2.XXXXXX").c"
GA="$(mktemp "$BSH_TEMP/fp.ga.XXXXXX").c"; GB="$(mktemp "$BSH_TEMP/fp.gb.XXXXXX").c"
FL="${T1}.files"; WK="${T1}.wk"; RSLT="${T1}.res"
trap 'rm -f "$B1" "$B2" "$T1" "$C1" "$C2" "$GA" "$GB" "$FL" "$WK" "$RSLT"' EXIT

echo "[1/4] C-bscc → bscc1"
bin/bshost "$SRC" -o "$B1" >/dev/null 2>&1 || { echo "FAIL: bscc1 构建失败"; exit 1; }

echo "[2/4] bscc1 自举编译 → codegen1.c; 管道内部 libtcc (check→c→exe) → bscc2"
BSCODEGEN_IN="$SRC" BSCODEGEN_ROOT="$(pwd)" BSCODEGEN_OUT="$C1" "$B1" >/dev/null 2>&1 \
    || { echo "FAIL: bscc1 自举编译失败"; exit 1; }
bin/bshost tests/cases/pipe_exe_tool.bs -o "$T1" >/dev/null 2>&1 \
    || { echo "FAIL: pipe_exe_tool 构建失败"; exit 1; }
CP_IN="$SRC" CP_ROOT="$(pwd)" CP_EXE="$B2" "$T1" >/dev/null 2>&1 \
    || { echo "FAIL: bscc2 内部 libtcc 编译失败"; exit 1; }

echo "[3/4] bscc2 自举编译 → codegen2.c, 定点比对"
BSCODEGEN_IN="$SRC" BSCODEGEN_ROOT="$(pwd)" BSCODEGEN_OUT="$C2" "$B2" >/dev/null 2>&1 \
    || { echo "FAIL: bscc2 自举编译失败"; exit 1; }
if ! cmp -s "$C1" "$C2"; then
    echo "FAIL: codegen1.c 与 codegen2.c 不一致"
    diff "$C1" "$C2" | head -8
    exit 1
fi

echo "[4/4] 语料复验: bscc2 ≡ C-bscc (--emit-c)"
# 语料上千份、大闭包一案一两分钟：串行跑要一小时以上。各案独立（自己的 temp C，
# 无共享状态），按 CROSS_JOBS（默认 4）并行；FAIL 行与计数在收尾统一聚合，顺序无关。
JOBS=${CROSS_JOBS:-4}
case "$JOBS" in ''|*[!0-9]*|0) JOBS=4;; esac
find . -name '*.bs' -not -path './attic/*' -not -path './bootcompiler/*' \
        -not -path './tests/fixtures/*' -not -path './.git/*' -not -path './.temp/*' \
        -not -path './tmp/*' -print0 | sort -z > "$FL"
cat > "$WK" <<'WKS'
#!/bin/bash
f="${1#./}"
ga="$(mktemp "$BSH_TP/fp.ga.XXXXXX").c"
gb="$(mktemp "$BSH_TP/fp.gb.XXXXXX").c"
trap 'rm -f "$ga" "$gb"' EXIT
if bin/bscc "$f" --emit-c "$ga" --quiet >/dev/null 2>&1; then
    BSCODEGEN_IN="$f" BSCODEGEN_ROOT="$ROOT_PWD" BSCODEGEN_OUT="$gb" "$B2_P" >/dev/null 2>&1
    if cmp -s "$ga" "$gb"; then echo "OK $f"; else echo "FAIL $f"; fi
fi
WKS
_xargs_rc=0
BSH_TP="$BSH_TEMP" ROOT_PWD="$(pwd)" B2_P="$B2" \
    xargs -0 -r -P "$JOBS" -I{} bash "$WK" "{}" < "$FL" > "$RSLT" 2>/dev/null || _xargs_rc=$?
if [ "$_xargs_rc" -ne 0 ]; then
    echo "FAIL: fixed-point 语料调度失败（xargs rc=$_xargs_rc）" >&2
    exit 1
fi
pass=$(grep -c '^OK ' "$RSLT" || true)
fail=$(grep -c '^FAIL ' "$RSLT" || true)
grep '^FAIL ' "$RSLT" || true
# ★空结果（pass=0 且 fail=0）不配打 OK：worker 里 bin/bscc 失败时什么都不印，
#   语料「全没跑」与「全通过」在行上无法区分 ⇒ 摘要必须与最终退出码同口径。
if [ "$pass" -eq 0 ] && [ "$fail" -eq 0 ]; then
    echo "FAIL: 语料列表为空（没有任何 worker 产出 OK/FAIL 行）" >&2
    exit 1
fi
if [ "$fail" -eq 0 ]; then
    echo "定点检验: fixed-point=OK corpus_pass=$pass corpus_fail=$fail (jobs=$JOBS)"
else
    echo "定点检验: fixed-point=FAIL corpus_pass=$pass corpus_fail=$fail (jobs=$JOBS)"
fi
[ "$fail" -eq 0 ] || exit 1
exit 0
