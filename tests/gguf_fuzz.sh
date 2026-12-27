#!/usr/bin/env bash
# ================================================================
# GGUF 读器的变异模糊测试（VER-02 的同类：随机坏输入必须被拒，不许崩）。
#
# 做法：拿一份合法 GGUF 当种子，随机破坏（截断 / 翻字节 / 超大计数 / 清零 /
#       全 0xFF 窗口），逐个交给 tests/probe/gguf_fuzz_open.bs 打开。
# 判据：每个样例都必须以 0 退出（接受或拒绝都行），崩溃/超时即 FAIL。
# 灵敏度自检：原样样例必须被接受（ok ≥ 1），坏 magic 样例必须被拒（reject ≥ 1）――
# 否则「N 个样例全过」与「读器永远说拒绝」读数相同。
#
# 用法: bash tests/gguf_fuzz.sh [N]      N = 变异样例数，缺省 40
# 退出码: 0 = 无崩溃且灵敏度自检通过；1 = 否则
# ================================================================
source "$(dirname "$0")/paths.sh"
set -u
cd "$(dirname "$0")/.." || exit 1

N=${1:-40}
STEP_TIMEOUT=${STEP_TIMEOUT:-30}
TMP=$(mktemp -d "$BSH_TEMP/bsh_gguf_fuzz.XXXXXX") || { echo "FAIL: mktemp"; exit 1; }
trap 'rm -rf "$TMP"' EXIT

for b in bin/bshost python3; do
    command -v "$b" >/dev/null 2>&1 || { echo "FAIL: 缺 $b"; echo "RESULT: FAIL"; exit 1; }
done

bin/bshost tests/probe/gguf_fuzz_open.bs -o "$TMP/fuzz_exe" --no-arena --quiet || {
    echo "FAIL: 执行体编译失败"; echo "RESULT: FAIL"; exit 1; }

mkdir -p "$TMP/cases"
nseed=0
for seed in tests/data/ai_ml/tiny.gguf tests/data/ai_ml/tiny_qwen.gguf tests/data/ai_ml/tiny_kquant.gguf; do
    [ -f "$seed" ] || continue
    python3 tests/tools/gguf_fuzz_gen.py "$seed" "$TMP/cases_$nseed" "$N" || {
        echo "FAIL: 样例生成失败 ($seed)"; echo "RESULT: FAIL"; exit 1; }
    for f in "$TMP"/cases_$nseed/*.gguf; do
        mv "$f" "$TMP/cases/seed${nseed}_$(basename "$f")"
    done
    nseed=$((nseed+1))
done

crash=0; ok=0; reject=0
for f in "$TMP"/cases/*.gguf; do
    GGUF_PATH="$f" timeout "$STEP_TIMEOUT" "$TMP/fuzz_exe" > "$TMP/out.txt" 2>&1
    rc=$?
    if [ $rc -ne 0 ]; then
        crash=$((crash+1))
        echo "CRASH rc=$rc $f"
        head -3 "$TMP/out.txt" | sed 's/^/    /'
    fi
    grep -q "^ok" "$TMP/out.txt" && ok=$((ok+1))
    grep -q "^reject" "$TMP/out.txt" && reject=$((reject+1))
done

total=$(ls "$TMP"/cases/*.gguf | wc -l)
echo "gguf_fuzz cases=$total ok=$ok reject=$reject crash=$crash"
if [ "$ok" -lt 1 ] || [ "$reject" -lt 1 ]; then
    echo "FAIL: 灵敏度自检不通过（ok=$ok reject=$reject）"
    echo "RESULT: FAIL"
    exit 1
fi
if [ "$crash" -ne 0 ]; then
    echo "RESULT: FAIL"
    exit 1
fi
echo "RESULT: PASS"
