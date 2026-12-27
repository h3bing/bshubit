#!/usr/bin/env bash
# ================================================================
# 非法输入差分门禁：两侧编译器对**该被拒的输入**必须给同一条诊断
# ================================================================
# 为什么要有这张门禁（它是 2026-09-30 盘点时撞出来的第一手证据）：
#
#   `while` / `for` 在 BS 里**不是关键字**——本语言只有 `when` / `loop`
#   （lang_spec §9.3「控制流：只有 when / loop」）。所以它们是**非法输入**，
#   编译器本该回一条 E1xxx 诊断。实测两侧行为分岔：
#
#     bin/bscc   （C 引导编译器）→ rc=1，「编译错误 (1)」  ✅ 正确拒绝
#     bin/bshost （BS 编译器）    → rc=139，SIGSEGV core dumped  ❌ 崩溃
#
#   崩溃比拒绝坏得多，理由有三条，按重要性排：
#     ① **正对着范式的核心指标**。这一族的输入恰是 LLM 写 C 习惯时的常客；
#        崩掉意味着「整条编译流水线挂掉」，而拒绝会给一句可照着改的诊断。
#     ② 崩在 codegen 而不是 parser，栈是空的（strip 过），现场无法自证。
#     ③ `tests/parser_cross.sh` 那张差分门禁**结构上抓不到**：它的语料是一份
#        固定清单（几个合法 .bs 文件），而这一族的分歧发生在**该被拒的输入**上。
#        「只喂合法文件」的差分门禁，恰好对「非法输入处理不一致」是盲的。
#
# 判据（两侧都必须 rc≠0，且**都不是信号死**）：
#   139/134/135…（SIGSEGV/SIGABRT/SIGBUS）= 判红。判据只问「是不是活着回的」，
#   不问诊断文本逐字节一致 —— 那是 spec 门禁的活；本件只抓「崩溃 vs 拒绝」这一族，
#   那是差分门禁漏掉、而它恰恰最贵的那一格。
#
# 为什么现在先立门禁不修：修点在 parsercore 的 `for`/`while` 跳过分支
# （L4-domain/compiler/parsercore.bs:1500 附近），那是编译器内核层，
# 改它要先弄清「跳过 token 后游标落在哪、外层再 next_t() 有没有越过块尾」，
# 属于需要专门一轮的改动。本件把缺陷**变成一条红着的、有读数的判据**，
# 修好时它自己转绿 —— 修之前它一直在，不会被忘掉。
#
# 用法: bash tests/reject_input_cross.sh
#   BSCC_REJ=bin/bscc BSHOST_REJ=bin/bshost 可指定两侧
# ================================================================
source "$(dirname "$0")/paths.sh"
set -u
cd "$(dirname "$0")/.." || exit 1

BSCC=${BSCC_REJ:-bin/bscc}
BSHOST=${BSHOST_REJ:-bin/bshost}
W=$(mktemp -d "$BSH_TEMP/bsh_rej.XXXXXX"); trap 'rm -rf "$W"' EXIT

pass=0; fail=0; FAILED=()

# 判一侧：跑它、拿退出码。信号死（>=128）单独记，因为那是本件要抓的那一格。
run_one() {
    local impl="$1" src="$2" tag="$3"
    local out ec
    # **不套 timeout**：套了会把子进程的信号死翻译成它自己的退出码（本件第一版
    # 实测 timeout 60 ... 遇 SIGSEGV 时给的是 ec=1），于是「编译器崩了」在
    # 判据里长得像「编译器正常拒绝」—— 门禁全 PASS 而缺陷仍在。
    # 本件只跑四个极小的编译（各 < 1s），不需要超时保护；真要防挂死交给外层
    # CI 的作业超时，那一层不会改写子进程的死因。
    out=$("$impl" --root "$PWD" "$src" -o "$W/$tag.bin" 2>&1)
    ec=$?
    if [ "$ec" -ge 128 ]; then
        echo "  $tag: rc=$ec（信号死：$((ec-128)) 号信号）"
    else
        echo "  $tag: rc=$ec"
    fi
    return $ec
}

judge() {
    local name="$1" why="$2" kw="$3"
    local src="$W/$name.bs"
    # 源文件在这里写出来。**第一版把它放进一个没被调用的 case_src 里**，
    # 于是 judge 引用的是一个从未落盘的路径，两侧都报「无法读取文件」rc=1 ——
    # 「拒绝非法输入」与「读不到文件」在 rc 上长得一模一样，门禁因此全 PASS 而
    # 缺陷仍在。教训与 §80.2 同族：**判据要能区分「按你要的方式失败」与
    # 「因为别的原因失败」**，否则它测的不是它声称测的东西。
    cat > "$src" <<EOF
import "core.bs"
fn main() -> I32:
    let i: I32 = 0
    $kw i < 3:
        i = i + 1
    return 0
EOF
    # 源没写出来就直接判红：那后面的「两侧都拒绝」是空转
    if [ ! -s "$src" ]; then
        echo "FAIL $name: 源文件没落盘，本案是空转"
        fail=$((fail+1)); FAILED+=("$name")
        return
    fi

    echo "案 $name: $why"
    run_one "$BSCC"   "$src" "bscc"   ; local rc_c=$?
    run_one "$BSHOST" "$src" "bshost" ; local rc_h=$?

    local bad=0
    # 一侧信号死 = 判红（不管是哪一侧）
    if [ "$rc_c" -ge 128 ]; then echo "FAIL $name: bscc 信号死（rc=$rc_c）"; bad=1; fi
    if [ "$rc_h" -ge 128 ]; then echo "FAIL $name: bshost 信号死（rc=$rc_h）—— 该被拒的输入不该让编译器崩"; bad=1; fi
    # 一侧收下（rc=0）也是错：非法输入被编译过了
    if [ "$rc_c" -eq 0 ]; then echo "FAIL $name: bscc 收下了非法输入（rc=0）"; bad=1; fi
    if [ "$rc_h" -eq 0 ]; then echo "FAIL $name: bshost 收下了非法输入（rc=0）"; bad=1; fi
    # 两侧都活着拒 = 通过
    if [ "$bad" -eq 0 ]; then
        echo "  PASS $name: 两侧都拒绝了（bscc=$rc_c bshost=$rc_h）"
        pass=$((pass+1))
    else
        fail=$((fail+1)); FAILED+=("$name")
    fi
}

echo "=============================================="
echo "非法输入差分门禁：崩溃 vs 拒绝"
echo "=============================================="

judge while_loop "while 不是 BS 关键字（§9.3 只有 when/loop），该拒绝不该崩" while
judge for_loop  "for  同上" for
judge if_stmt   "if   同上（本语言只有 when）" if
judge else_stmt "else 同上" else

echo "=============================================="
echo "pass=$pass fail=$fail"
if [ "$fail" -gt 0 ]; then
    printf 'FAILED: %s\n' "${FAILED[@]}"
    echo
    echo "修法指向 L4-domain/compiler/parsercore.bs 的 for/while 跳过分支"
    echo "（约 1500 行）：跳过 token 后游标落在哪、外层再 next_t() 有没有越过块尾。"
    echo "修好后本门禁自己转绿。"
fi
exit $((fail>0))
