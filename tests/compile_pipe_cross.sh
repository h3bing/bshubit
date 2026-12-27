#!/bin/bash
# L5 编译管道交叉验证门禁: bscc --emit-c (基准) vs L5-pipe/compile_pipe.bs 注册表管道
# 语料级比对 .c 逐字节 + rc; 管道驱动自身附带同进程重编译稳定性校验 (rc=3 即失败)
source "$(dirname "$0")/paths.sh"
cd "$(dirname "$0")/.." || exit 1

CPD="$(mktemp "$BSH_TEMP/cpd.XXXXXX")"
CA="$(mktemp "$BSH_TEMP/cpd.a.XXXXXX").c"
CB="$(mktemp "$BSH_TEMP/cpd.b.XXXXXX").c"
OA="$(mktemp "$BSH_TEMP/cpd.o1.XXXXXX")"; OB="$(mktemp "$BSH_TEMP/cpd.o2.XXXXXX")"
EA="$(mktemp "$BSH_TEMP/cpd.e1.XXXXXX")"; EB="$(mktemp "$BSH_TEMP/cpd.e2.XXXXXX")"
trap 'rm -f "$CPD" "$CA" "$CB" "$OA" "$OB" "$EA" "$EB"' EXIT

# ★两个天花板与 `bshost_cross` 共用一份（§299；取值理由写在 `tests/lib/cross_timeouts.sh` 里，
#   §62「一条规则不许写三处」）。★这道门此前**一个 `timeout` 都没有** ⇒ 任何一份语料挂死就把
#   整道门带走，而 `--full` 「实际不可跑」那条叙述里「跑不完」的一半原因就是这个（§298）。
. "$(dirname "$0")/lib/cross_timeouts.sh"
if ! cross_pg_timeout "$FRONT_TIMEOUT" bin/bshost tests/cases/compile_pipe_drv.bs -o "$CPD" >/dev/null 2>&1; then
    echo "编译管道交叉: 构建驱动失败"
    bin/bshost tests/cases/compile_pipe_drv.bs -o "$CPD" 2>&1 | head -8
    exit 1
fi

pass=0; fail=0; total=0
# ---- 心跳 / 分片（bug.md §290 那格 `T-TOOL-FULLDIFF`，形状同 codegen_cross）----
PROGRESS_EVERY=${PROGRESS_EVERY:-25}
# ★分片的解析/校验/取片抽成一份（§300：四道门各写一遍、校验还在循环**内**）
SHARD_NAME="编译管道交叉"
. "$(dirname "$0")/lib/cross_shard.sh"
CORPUS=$(find . -name '*.bs' -not -path './attic/*' -not -path './bootcompiler/*' \
        -not -path './tests/fixtures/*' -not -path './.git/*' | sed 's|^\./||' | sort)
NALL=$(printf '%s\n' $CORPUS | grep -c .)
_idx=0
for f in $CORPUS; do
    _idx=$((_idx + 1)); _shard_take || continue
    total=$((total + 1))
    cross_pg_timeout "$FRONT_TIMEOUT" bin/bscc "$f" --emit-c "$CA" --quiet >"$OA" 2>"$EA"; rc1=$?
    CP_IN="$f" CP_ROOT="$(pwd)" CP_OUT="$CB" cross_pg_timeout "$FRONT_TIMEOUT" "$CPD" >"$OB" 2>"$EB"; rc2=$?
    bad=""
    [ "$rc1" != "$rc2" ] && bad="FAIL $f (rc $rc1 vs $rc2 —— ★124 = 超过 ${FRONT_TIMEOUT}s 被杀，不是实现不一致)"
    if [ -z "$bad" ] && [ "$rc1" = "0" ] && ! cmp -s "$CA" "$CB"; then
        bad="FAIL $f (.c 不一致)"
    fi
    if [ -n "$bad" ]; then
        echo "$bad"
        [ "$rc1" = "0" ] && [ "$rc2" = "0" ] && diff "$CA" "$CB" | head -8
        fail=$((fail + 1))
    else
        pass=$((pass + 1))
    fi
    if [ "$PROGRESS_EVERY" -gt 0 ] && [ $((total % PROGRESS_EVERY)) -eq 0 ]; then
        echo "进度 $total/$NALL $f" >&2
    fi
done

# ★没处理任何文件就不算通过（语料为空 / 分片写错都该红，而不是印 `pass=0 fail=0`）。
if [ "$total" -eq 0 ]; then
    echo "编译管道交叉: **未处理任何文件**（total=0）—— 这不是通过" >&2
    echo "RESULT: FAIL"
    exit 1
fi
echo "编译管道交叉: pass=$pass fail=$fail total=$total"
# ★判决行（§297，同 `codegen_cross` / `bshost_cross`）：`all_gates` 现在要求绿必须印判决。
if [ "$fail" -eq 0 ]; then echo "RESULT: PASS"; exit 0; fi
echo "RESULT: FAIL"
exit 1
