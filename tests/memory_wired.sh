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
#   写口 mem_note   —— L6-app/agent/memory/wire.bs 的 mem_wire_note 调用
#   读口 mem_load   —— prompt_build.bs / tool_compile.bs / wire.bs 调用
#   读口 mem_render —— prompt_build.bs 的 pb_mem_section 调用
# ★判据是**逐 API 点名、一个都不能少**。旧版只判 `nwrite>0 && nread>0`，
#   实测「写 1/2、读 2/3」照样 PASS —— 那不是接线门禁，是「至少碰过一下」门禁：
#   任何一个写口或读口被摘掉，它都不会红。现在缺席即红。
#
# 「mem_remember / mem_lookup 为什么不算」：两者是 store 层的**便捷/查询 API**，
#   生产调用者一个都没有 —— `mem_remember`（store.bs:823）等价于
#   `mem_note + mem_save`，wire.bs:30-34 已经逐步做完；`mem_lookup`（store.bs:522）
#   目前只在 `tests/cases/memory_store.bs` 里出现。把它们列成必接检查点，等于
#   要求生产代码写两遍同一件事。**据实收窄车牌**：本门判「三根生产线是否在」，
#   不判「store 的每个公开函数是否都有人用」（后者不是接线，是 API 利用率）。
#   若将来某根线改用 mem_remember / mem_lookup 实现，检查点随之改，并在此记账。
#
# 2026-11-26 前本门注释写「当前应当 FAIL / 故意不并进 all_gates.sh」，
# 但事实早已相反（三个生产接线点已接，且已在 all_gates.sh GATES 第 21 道）。
# 过期注释比没有注释更坏：它会让人以为门禁还没生效。现按实况改写。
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

# 三个生产接线点（逐 API 点名，缺席即红）
WIRES="mem_note mem_render mem_load"

echo "记忆通道接线台账（store.bs 954 行 / 51 个公开函数）"
echo "  import store.bs 的非测试代码：$(printf '%s\n' "$CALLERS" | grep -c . ) 个"
printf '%s\n' "$CALLERS" | sed 's/^/    /'

missing=""
for w in $WIRES; do
    if printf '%s\n' "$CALLERS" | xargs -r grep -l "\b$w(" 2>/dev/null | grep -q .; then
        echo "  OK   $w 已被生产代码调用"
    else
        echo "  FAIL $w 无生产调用者"
        missing="$missing $w"
    fi
done

if [ -n "$missing" ]; then
    echo "★ 生产接线点缺席:$missing —— 记忆通道断开（写进去不会被读回来）"
    echo "  三根线：写 wire.bs:mem_wire_note → 读 prompt_build.bs:pb_mem_section"
    echo "          → 用 tool_compile.bs:tool_compile_memhint"
    echo "RESULT: FAIL"
    exit 1
fi

# **据实说明本门禁只验「接线在不在」**。第三根「用线」（编译失败时先查 bug 库）
# 在 `tools/tool_compile.bs` 的 `tool_compile_memhint` 里，**它调用的是读口**
# （`mem_load` / `mem_fix_of`），所以门禁看见的仍是上面的调用点 ——
# **这不是漏报，是本判据的表达力到这儿为止**（§125 那一族：判据声称的要比它验的多）。
#
# 用线**另有独立判据**：`tests/cases/agent_mem_hint.bs`（15 条断言，由 run.sh 跑）。
# 它判的是用线独有的那个面 —— **编译失败且 bug 库有该码时，返回文本必须带上修法** ——
# 那才是能分开三根线的东西，光数 import/调用是分不开的（§157 写下这条时的推论，
# 现在兑现了）。本门禁只管接线在不在，那道管它管得对不对。
echo "三个生产接线点都在；用线由 tests/cases/agent_mem_hint.bs 单独判别（15 条断言）"
echo "RESULT: PASS"
exit 0
