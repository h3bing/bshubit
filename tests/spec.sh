#!/usr/bin/env bash
# ================================================================
# 规范一致性门禁：两侧实现**各自**对上 lang_spec.md 的明文，而不是互相对
# ================================================================
# 与 tests/*_cross.sh 抓的不是同一件事（ARCH_REVIEW.md §3.1）：
#   差分（cross）  抓「两边实现不一致」
#   一致性（本件）  抓「两边一起错」—— 差分对那**永远绿**
#
# 三方一致才算过：
#   规范文本 → tests/spec/expected/*   ← 手写自规范，**不许抄某一次运行**
#   bin/bscc   → 必须对上那份期望
#   bin/bshost → 必须对上那份期望
#
# 「期望不许抄运行结果」是这套件的全部意义所在：抄了就退化成差分测试，
# 那时它什么也不证明（MANIFEST.md 里有每一案指着规范哪一条）。
#
# 判读约定（三档，第三档是**补上**的，见下）：
#   expected/<案>.out   → 两侧都须**逐字节**产出它，且退出码 0
#   expected/<案>.err   → 两侧都须**非零退出**且 stderr 含它的内容（**编译期**错误）
#   expected/<案>.trap  → 两侧**必须能编译过**，--run 后须**非零退出**，
#                         且**退出码不许是 139**（139 = SIGSEGV = UB）
#
# `.trap` 这一档是 2026-09-29 补的，起因是**我自己把两件事混成一件**：
# §11.3 明文分了两条 —— **常量**移位量越界 = 编译期错误 `[E1018]`，
# **变量**移位量越界 = **运行期** trap。我头一版给 `shift_var_oob` 写了 `.err`
# （编译期错误），于是**一个实现正确的编译器被我判成红的**，
# 而且我顺手把它的 `abort()` 读成了「SIGSEGV」记进 bug.md。
# 判据的类型必须**跟着规范那句话走**，不能跟着「我以为会怎么错」走。
#
# 用法: bash tests/spec.sh [案名过滤]
#   BSCC_SPEC=bin/bscc BSHOST_SPEC=bin/bshost  可指定两侧
# ================================================================
set -u
cd "$(dirname "$0")/.." || exit 1

BSCC=${BSCC_SPEC:-bin/bscc}
BSHOST=${BSHOST_SPEC:-bin/bshost}
CASES="tests/spec/cases"
EXPECTED="tests/spec/expected"
filter="${1:-}"

pass=0; fail=0; total=0
FAILED=()

# 一侧的结果判读：$1=实现 $2=案名 $3=期望文件 后缀（out|err）
judge() {
    local impl="$1" name="$2" kind="$3"
    local src="$CASES/$name.bs" want="$EXPECTED/$name.$kind"
    [ -f "$src" ] || { echo "FAIL $name: 案不存在于 $CASES"; return 1; }
    case "$kind" in out|err|trap) ;; *) echo "FAIL $name: 未知判据类型 '$kind'"; return 1;; esac
    [ -f "$want" ] || { echo "FAIL $name: 期望不存在于 $EXPECTED（不许现生成——那会把它变成差分测试）"; return 1; }

    local out ec
    if [ "$kind" = "trap" ]; then
        # `.trap` 分两段量，因为规范那句话本身就是两段：
        # 「变量移位量为**运行时 trap**」—— 所以**编译必须过**，
        # 不许拿「编译期就拒了」来冒充合规（那是 `[E1018]` 那一档的事，
        # 混掉就把「提前拒绝了」算成「按规范 trap 了」）。
        out=$(timeout 60 "$impl" "$src" --check --quiet 2>&1); ec=$?
        if [ "$ec" -ne 0 ]; then
            echo "FAIL $name [$(basename "$impl")]: **编译期就拒了**（退出 $ec）——"
            echo "    规范对**变量**移位量要的是**运行期 trap**，提前拒是另一档（[E1018]）的行为"
            return 1
        fi
        out=$(timeout 60 "$impl" "$src" --run --quiet 2>&1); ec=$?
        if [ "$ec" -eq 0 ]; then
            echo "FAIL $name [$(basename "$impl")]: **跑完了**（退出 0）—— 规范要的是 trap"
            return 1
        fi
        # 唯一的**否决项**是 139 = SIGSEGV = UB。规范明文说这一格「非 UB」，
        # 而 trap 本来就是终止 —— `abort()` 给的是 134 = SIGABRT，
        # 那是**合规**的实现。头一版我写成 `[ $ec -ge 128 ]` 就红，
        # 等于把「合规的 trap」判成了「UB」，方向整个反了（bug.md §79.5）。
        if [ "$ec" -eq 139 ]; then
            echo "FAIL $name [$(basename "$impl")]: 退出码 139 = SIGSEGV"
            echo "    规范明文说这一格是**已定义行为**（trap），**非 UB** ——"
            echo "    SIGSEGV 是 UB。所以这一格是**实打实的 UB**，不是合规实现"
            return 1
        fi
        return 0
    fi
    out=$(timeout 60 "$impl" "$src" --check --quiet 2>&1); ec=$?
    local pos_src="--check"
    if [ "$kind" = "out" ]; then
        # 正路要**运行**的结果，不是 --check 的
        out=$(timeout 60 "$impl" "$src" --run --quiet 2>&1); ec=$?
        pos_src="--run"
    fi

    if [ "$kind" = "out" ]; then
        if [ "$ec" -ne 0 ]; then
            echo "FAIL $name [$(basename "$impl")]: $pos_src 退出码 $ec（期望 0）"
            echo "$out" | head -3 | sed 's/^/    /'
            return 1
        fi
        local want_txt; want_txt=$(cat "$want")
        if [ "$out" != "$want_txt" ]; then
            echo "FAIL $name [$(basename "$impl")]: 与**规范**期望不符"
            echo "  规范: $(echo "$want_txt" | tr '\n' '|')"
            echo "  实得: $(echo "$out" | head -2 | tr '\n' '|')"
            return 1
        fi
    else
        if [ "$ec" -eq 0 ]; then
            echo "FAIL $name [$(basename "$impl")]: 编译**过了**（期望非零退出）"
            return 1
        fi
        local want_txt; want_txt=$(cat "$want")
        if [ "$want_txt" = "!139" ]; then
            if [ "$ec" -ge 128 ] || [ "$ec" = "139" ]; then
                echo "FAIL $name [$(basename "$impl")]: 退出码 $ec —— 规范说这是**已定义行为**（trap），不是 UB"
                return 1
            fi
        else
            if ! printf '%s' "$out" | grep -qF "$want_txt"; then
                echo "FAIL $name [$(basename "$impl")]: stderr 不含规范要求的 '$want_txt'"
                echo "$out" | head -3 | sed 's/^/    /'
                return 1
            fi
        fi
    fi
    return 0
}

for src in "$CASES"/*.bs; do
    [ -f "$src" ] || continue
    name=$(basename "$src" .bs)
    if [ -n "$filter" ] && [[ "$name" != *"$filter"* ]]; then continue; fi
    total=$((total + 1))
    kind="out"
    [ -f "$EXPECTED/$name.trap" ] && kind="trap"
    [ -f "$EXPECTED/$name.err" ]  && kind="err"

    r1=0; r2=0
    judge "$BSCC"   "$name" "$kind" || r1=1
    judge "$BSHOST" "$name" "$kind" || r2=1
    if [ $r1 -eq 0 ] && [ $r2 -eq 0 ]; then
        pass=$((pass + 1))
    else
        fail=$((fail + 1)); FAILED+=("$name")
    fi
done

echo "============================="
echo "规范一致性: pass=$pass fail=$fail total=$total （两侧：$BSCC / $BSHOST）"
if [ ${#FAILED[@]} -gt 0 ]; then printf 'FAILED: %s\n' "${FAILED[@]}"; fi
# ★判决行（接进 all_gates.sh 的硬要求）：聚合器只认 `RESULT: PASS` 行，
#   「只印 pass=/fail= 然后 exit」会被读成「这道门没说自己绿」= 不通过（§297）。
# ★空集不是通过：total=0（cases 目录空、或过滤名拼错）必须判红 ——
#   「没处理任何案」与「所有案都过」在旧判据下读数相同（§207 那一族）。
if [ "$total" -le 0 ]; then
    echo "!! 没有可跑的规范一致性命案（cases 目录空，或过滤名未命中）"
    echo "RESULT: FAIL"
    exit 1
fi
if [ "$fail" -eq 0 ]; then
    echo "RESULT: PASS"
    exit 0
fi
echo "RESULT: FAIL"
exit 1
