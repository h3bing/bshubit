#!/usr/bin/env bash
# ================================================================
# 差分随机测试（借鉴 Rattle 的「验证锚点」思路，VER-02）
#
# 同一份**随机生成的合法 BS 程序**交给两条独立实现：
#   ① C 引导器 bin/bscc（根信任，固定不变）
#   ② 自举编译器 bin/bshost（会被改动的那一侧）
# 比三样：编译退出码 / 运行 stdout / 运行退出码；再对 bshost 比
# 「JIT --run」与「原生 -o」两条执行路径。
#
# ★ 为什么需要它：现有 lexer/parser/sema 交叉门禁是**固定语料**，
#   只覆盖语料恰好包含的形状；随机生成补的是「没被写进语料的组合」。
# ★ 它证明不了什么：两侧同错时全绿（差分天花板，ARCH_REVIEW §3.1）。
#
# ★ 灵敏度自检（量具的量具）：开跑前先造一对**必然不同**的程序
#   （同一程序多打一个字符），比较器必须报差异，否则本门自己判红。
#   没有这一步，「N 个种子全一致」与「比较器永远说一致」读数相同。
#
# 用法: bash tests/diff_fuzz.sh [N]      N = 种子数，缺省 50
# 退出码: 0 = 全一致且比较器灵敏；1 = 有差异或比较器失灵
# ================================================================
source "$(dirname "$0")/paths.sh"
set -u
cd "$(dirname "$0")/.." || exit 1

N=${1:-50}
CC=${BSCC:-bin/bscc}
HOST=${BSHOST:-bin/bshost}
STEP_TIMEOUT=${STEP_TIMEOUT:-20}

for b in "$CC" "$HOST" python3; do
    command -v "$b" >/dev/null 2>&1 || { echo "FAIL: 缺 $b"; echo "RESULT: FAIL"; exit 1; }
done

TMP=$(mktemp -d "$BSH_TEMP/bsh_diff_fuzz.XXXXXX") || { echo "FAIL: mktemp"; exit 1; }
trap 'rm -rf "$TMP"' EXIT

bad=0
err() { echo "  $*"; }

# 编译一份源到可执行件；回显退出码，日志留在 $2
compile() { # $1=编译器 $2=源 $3=产物 $4=日志前缀
    timeout "$STEP_TIMEOUT" "$1" "$2" -o "$3" >"$4.out" 2>"$4.err"
    return $?
}

# 跑一份可执行件，把 stdout 写进文件、退出码写进文件
runbin() { # $1=可执行件 $2=输出前缀
    timeout "$STEP_TIMEOUT" "$1" >"$2.out" 2>"$2.err"
    echo $? >"$2.rc"
}

# 比较两份运行读数；不一致返回 1 并打印差在哪
cmp_run() { # $1=标签 $2/$3=前缀
    local tag=$1 a=$2 b=$3
    local ra rb
    ra=$(cat "$a.rc"); rb=$(cat "$b.rc")
    if [ "$ra" != "$rb" ]; then
        err "$tag: 退出码 $ra != $rb"
        return 1
    fi
    if ! cmp -s "$a.out" "$b.out"; then
        err "$tag: stdout 不同"
        diff -u "$a.out" "$b.out" | head -12 | sed 's/^/    /'
        return 1
    fi
    return 0
}

# ---- 0. 灵敏度自检：比较器必须抓得住一对必然不同的程序 ----
python3 tests/tools/gen_bs_program.py 0 >"$TMP/s0.bs"
sed 's/    return 0$/    hub_print_char(88)\n    return 0/' "$TMP/s0.bs" >"$TMP/s0mut.bs"
if compile "$HOST" "$TMP/s0.bs" "$TMP/sens_a" "$TMP/sens_a" &&
   compile "$HOST" "$TMP/s0mut.bs" "$TMP/sens_b" "$TMP/sens_b"; then
    runbin "$TMP/sens_a" "$TMP/sens_a"
    runbin "$TMP/sens_b" "$TMP/sens_b"
    if cmp_run "灵敏度自检" "$TMP/sens_a" "$TMP/sens_b" >/dev/null 2>&1; then
        err "比较器对一对必然不同的程序报了「一致」—— 本门失灵"
        bad=1
    fi
else
    err "灵敏度自检的程序编不过（先修生成器或编译器）"
    bad=1
fi

# ---- 1. 逐种子差分 ----
same=0
for seed in $(seq 0 $((N - 1))); do
    src="$TMP/p$seed.bs"
    python3 tests/tools/gen_bs_program.py "$seed" >"$src" || { err "seed $seed: 生成失败"; bad=1; continue; }

    compile "$CC"   "$src" "$TMP/c$seed" "$TMP/c$seed"
    crc=$?
    compile "$HOST" "$src" "$TMP/h$seed" "$TMP/h$seed"
    hrc=$?

    if [ "$crc" != "$hrc" ]; then
        err "seed $seed: 编译退出码 bscc=$crc bshost=$hrc"
        head -5 "$TMP/c$seed.err" | sed 's/^/    bscc: /'
        head -5 "$TMP/h$seed.err" | sed 's/^/    bshost: /'
        bad=1
        continue
    fi
    if [ "$crc" != 0 ]; then
        # 两侧都拒：合法程序被同一理由拒收不是差分问题，但生成器该修
        err "seed $seed: 两侧都编不过（生成器产生了非法程序？）"
        head -5 "$TMP/c$seed.err" | sed 's/^/    /'
        bad=1
        continue
    fi

    runbin "$TMP/c$seed" "$TMP/c$seed"
    runbin "$TMP/h$seed" "$TMP/h$seed"
    if ! cmp_run "seed $seed bscc vs bshost" "$TMP/c$seed" "$TMP/h$seed"; then
        bad=1
        continue
    fi

    # bshost 两条执行路径：JIT --run vs 原生 -o
    timeout "$STEP_TIMEOUT" "$HOST" "$src" --run >"$TMP/j$seed.out" 2>"$TMP/j$seed.err"
    echo $? >"$TMP/j$seed.rc"
    if ! cmp_run "seed $seed bshost --run vs -o" "$TMP/j$seed" "$TMP/h$seed"; then
        bad=1
        continue
    fi
    same=$((same + 1))
done

echo "============================="
echo "seeds=$N same=$same bad=$bad"
if [ "$bad" -ne 0 ]; then
    echo "RESULT: FAIL"
    exit 1
fi
echo "RESULT: PASS"
