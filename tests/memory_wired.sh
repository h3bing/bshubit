#!/usr/bin/env bash
# ================================================================
# 记忆通道「有读取方」门禁（0.3 之 0.2，1.1 的前置机制）
#
# 问题：`L6-app/agent/memory/store.bs` 954 行 / 51 个公开函数，
# 而**全仓对它的引用只有一处**：`tests/cases/memory_store.bs`（它自己的测试）。
# 也就是说这层能力**没有任何生产代码在用** —— 沉淀通道存在但断开：
# 写进去不会被读回来喂给生成，用户每次都要重新指出同一个问题。
#
# 为什么不能靠「有没有测试」判断：它**有**一张 50+ 格的测试门禁，**全绿**。
# 门禁密度不等于门禁有效（§125 那一族）—— 测的是「这层本身对不对」，
# 不是「有没有人在用」。本门禁问的是**后者**。
#
# 检查点用**真实存在的 API 名**（清单里写的 `mem_get` **不存在**，bug.md §156 记了）：
#   写口 mem_note / mem_remember · 读口 mem_lookup / mem_render / mem_load
# 判据：这些名字必须出现在 **L6-app/ 下非测试、非 store 自身**的代码里被**调用**
# （不是只有 import）。只 import 不调用，同样是「没接上」。
#
# **当前应当 FAIL** —— 1.1 还没做。这道门禁在 1.1 完成前一直红，是它该有的样子。
#
# **故意不并进 `tests/all_gates.sh`**：并进去，`all_gates.sh` 就变成一道
# **永远红**的门禁，而永远红的门禁没人看（同 §152）—— 那等于用一个恒假的信号
# 换掉一个本来有效的汇总。1.1 落地、它转绿之后，再并进去。
#
# 用法: bash tests/memory_wired.sh
# ================================================================
cd "$(dirname "$0")/.." || exit 1

STORE="L6-app/agent/memory/store.bs"

if [ ! -f "$STORE" ]; then
    echo "FAIL: $STORE 不存在"
    echo "RESULT: FAIL"
    exit 1
fi

# 非测试、非 store 自身的调用方
CALLERS=$(grep -rl 'memory/store\.bs' --include=*.bs L6-app/ 2>/dev/null \
          | grep -v "memory/store.bs")
CALLERS=$(printf '%s\n' "$CALLERS" | grep -v '^$')

WRITE="mem_note mem_remember"
READ="mem_lookup mem_render mem_load"

nwrite=0
nread=0
for w in $WRITE; do
    if printf '%s\n' "$CALLERS" | xargs -r grep -l "\b$w(" 2>/dev/null | grep -q .; then
        nwrite=$((nwrite + 1))
    fi
done
for r in $READ; do
    if printf '%s\n' "$CALLERS" | xargs -r grep -l "\b$r(" 2>/dev/null | grep -q .; then
        nread=$((nread + 1))
    fi
done

echo "记忆通道接线台账（store.bs 954 行 / 51 个公开函数）"
echo "  import store.bs 的非测试代码：$(printf '%s\n' "$CALLERS" | grep -c . ) 个"
printf '%s\n' "$CALLERS" | sed 's/^/    /'
echo "  写口被调用：$nwrite / 2（mem_note mem_remember）"
echo "  读口被调用：$nread / 3（mem_lookup mem_render mem_load）"
echo

if [ "$nwrite" -eq 0 ] && [ "$nread" -eq 0 ]; then
    echo "★ 记忆层零生产调用者 —— 沉淀通道存在但**断开**"
    echo "  写进去不会被读回来喂给生成。1.1 要接的三根线："
    echo "    写：外循环收到用户反馈时落一条 mem_note"
    echo "    读：prompt_build.bs 拼提示词时把相关记忆带进去"
    echo "    用：内循环编译失败时先查 bug 库，命中就按记录的修法改"
    echo "RESULT: FAIL"
    exit 1
fi
if [ "$nwrite" -eq 0 ]; then
    echo "★ 读口已接、**写口未接** —— 记忆只进不出"
    echo "RESULT: FAIL"
    exit 1
fi
if [ "$nread" -eq 0 ]; then
    echo "★ 写口已接、**读口未接** —— 写了没人读，与没写同形"
    echo "RESULT: FAIL"
    exit 1
fi

# **据实说明本门禁只验两根**（写口 / 读口）。第三根「用线」（编译失败时先查 bug 库）
# 在 `tools/tool_compile.bs` 的 `tool_compile_memhint` 里，**它调用的是读口**
# （`mem_load` / `mem_fix_of`），所以门禁看见的仍是上面那两个计数 ——
# **这不是漏报，是本判据的表达力到这儿为止**（§125 那一族：判据声称的要比它验的多）。
#
# 用线**另有独立判据**：`tests/cases/agent_mem_hint.bs`（15 条断言，由 run.sh 跑）。
# 它判的是用线独有的那个面 —— **编译失败且 bug 库有该码时，返回文本必须带上修法** ——
# 那才是能分开三根线的东西，光数 import/调用是分不开的（§157 写下这条时的推论，
# 现在兑现了）。本门禁只管接线在不在，那道管它管得对不对。
echo "写口与读口都已接上；用线由 tests/cases/agent_mem_hint.bs 单独判别（15 条断言）"
echo "RESULT: PASS"
exit 0