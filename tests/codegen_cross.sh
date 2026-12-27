#!/bin/bash
# 代码生成交叉验证门禁: bscc --emit-c (C 后端) vs L4-domain/compiler/codegen.bs (BS 后端)
# 两侧对同一文件产出的 .c 逐字节比对, 并核对退出码/stdout/stderr
source "$(dirname "$0")/paths.sh"
cd "$(dirname "$0")/.." || exit 1

BSCG="$(mktemp "$BSH_TEMP/bscg.XXXXXX")"
CA="$(mktemp "$BSH_TEMP/bscg.a.XXXXXX")"; CB="$(mktemp "$BSH_TEMP/bscg.b.XXXXXX")"
OA="$(mktemp "$BSH_TEMP/bscg.o1.XXXXXX")"; OB="$(mktemp "$BSH_TEMP/bscg.o2.XXXXXX")"
EA="$(mktemp "$BSH_TEMP/bscg.e1.XXXXXX")"; EB="$(mktemp "$BSH_TEMP/bscg.e2.XXXXXX")"
trap 'rm -f "$BSCG" "$CA" "$CB" "$OA" "$OB" "$EA" "$EB"' EXIT

# ★两个天花板与 `bshost_cross` 共用一份（§299；取值理由写在 `tests/lib/cross_timeouts.sh` 里，
#   §62「一条规则不许写三处」）。★这道门此前**一个 `timeout` 都没有** ⇒ 任何一份语料挂死就把
#   整道门带走，而 `--full` 「实际不可跑」那条叙述里「跑不完」的一半原因就是这个（§298）。
. "$(dirname "$0")/lib/cross_timeouts.sh"
if ! cross_pg_timeout "$FRONT_TIMEOUT" bin/bshost L4-domain/compiler/codegen.bs -o "$BSCG" >/dev/null 2>&1; then
    echo "代码生成交叉: 构建 codegen.bs 失败"
    exit 1
fi

# 语料: 全仓 .bs（排除 bootcompiler 自举层与 tests/fixtures 语法错误恢复用例）
# + tests/errors 负例（rc 路径覆盖）
# ★脚手架/草稿目录一并排除（2026-11-22）：`tmp/`（1115 份，含一份完整的旧检出
#   `tmp/head_wt/`）、`.temp/`（门禁自己的 mktemp 落点）、`out/`。同一句 glob 在
#   sema_cross / bshost_cross 也各有一份；它们占掉全语料 57%，把差分门抬到超时被杀。
FILES=$(find . -name '*.bs' \
    -not -path './attic/*' \
    -not -path './bootcompiler/*' \
    -not -path './tests/fixtures/*' \
    -not -path './.git/*' \
    -not -path './tmp/*' \
    -not -path './.temp/*' \
    -not -path './out/*' | sed 's|^\./||' | sort)
FILES="$FILES tests/errors/countof_not_table.bs tests/errors/dangling_view_ret.bs tests/errors/mutability.bs tests/errors/null_view_arg.bs tests/errors/numeric_to_ptr.bs"

# ---- 心跳 / 分片（bug.md §290 那格 `T-TOOL-FULLDIFF`）----
# 这道门原来**只在收尾印一行**（逐文件的 `FAIL` 例外）⇒ 跑到中途被中断时，
# 「还在正常推进」与「已经死锁」在读数上**一模一样**。★而「等不起的门禁」最终
# 等于没有门禁（§154 同族）：2026-11-03 三道 `--full` 各给 1500 秒，全部 `rc=124`
# 且**零行输出** —— 那零行只说明「至今没 fail」，不说明停在第几档。
#   PROGRESS_EVERY=N  每处理 N 份往 **stderr** 印一行 `进度 k/总数 文件名`（0 = 关）
#   CROSS_SHARD=i/n   只跑语料的第 i 片（i 从 0 起，n 片轮转均分）⇒ 改一行编译器
#                     时可以 `CROSS_SHARD=0/6` 抽查六分之一，而不是整等或整杀
# ★走 stderr 不走 stdout：那道门的收尾行是被 `all_gates --full` 与人一起读的。
PROGRESS_EVERY=${PROGRESS_EVERY:-25}
# ★分片的解析/校验/取片抽成一份（§300：四道门各写一遍、校验还在循环**内**）
SHARD_NAME="代码生成交叉"
. "$(dirname "$0")/lib/cross_shard.sh"
CORPUS=$(printf '%s\n' $FILES | sort -u)
NALL=$(printf '%s\n' $CORPUS | grep -c .)
_idx=0

pass=0; fail=0; total=0
for f in $CORPUS; do
    _idx=$((_idx + 1)); _shard_take || continue
    [ -f "$f" ] || continue
    total=$((total + 1))
    cross_pg_timeout "$FRONT_TIMEOUT" bin/bscc "$f" --emit-c "$CA" --quiet >"$OA" 2>"$EA"; rc1=$?
    BSCODEGEN_IN="$f" BSCODEGEN_ROOT="$(pwd)" BSCODEGEN_OUT="$CB" cross_pg_timeout "$FRONT_TIMEOUT" "$BSCG" >"$OB" 2>"$EB"; rc2=$?
    bad=""
    [ "$rc1" != "$rc2" ] && bad="FAIL $f (rc $rc1 vs $rc2 —— ★124 = 超过 ${FRONT_TIMEOUT}s 被杀，不是实现不一致)"
    [ -z "$bad" ] && ! cmp -s "$OA" "$OB" && bad="FAIL $f (stdout 不一致)"
    if [ -z "$bad" ] && ! cmp -s "$EA" "$EB"; then
        # ★这里**原先**是一条豁免：语法/词法级诊断文本差异「印出来但单独计数、不计入
        #   fail」（§78.14 的理由是「两侧诊断形状本来就不同：C 给『码 + 消息 + 上下文行』，
        #   BS 只给『文件:行:列』」）。2026-11-04 按 §295 给 `sema_cross` 收的同一套办法撤掉：
        #   ① 那个计数器今天在整份语料上读 **0** —— NOTE 分支的**充要**触发条件是
        #      「C 侧 stderr 命中 `[E000N]` **且** 两侧 stderr 不同」，先用 C 侧一遍把命中集
        #      找出来（判据的超集）：**652 份语料里 10 份命中**，对这 10 份跑本门禁那两条
        #      一字不改的命令 ⇒ **10/10 逐字节相同**、退出码也一致（`/tmp/lexscan_codegen.txt`）；
        #      豁免于是是一条**从不触发**的分支，留着只会把未来的真红降格成一行 `NOTE`。
        #   ② 理由本身也被这两轮的量推翻了：§294 把两侧的**形状**对齐（同一表头、同一
        #      消息、同一上下文行、多字节按字符边界截），§295 把**顺序**定成 (行,列,消息)
        #      的规范序并落在「诊断表完整的那一点」⇒「形状本来就不同」这句今天写不出对应代码。
        #   ★撤之前必须先量到 0，否则门立刻恒红（§291：恒红的门等于没有门）。
        bad="FAIL $f (stderr 不一致)"
    fi
    if [ -z "$bad" ] && [ "$rc1" = "0" ] && ! cmp -s "$CA" "$CB"; then
        bad="FAIL $f (.c 不一致)"
    fi
    if [ -n "$bad" ]; then
        echo "$bad"
        [ "$rc1" = "0" ] && [ "$rc2" = "0" ] && diff "$CA" "$CB" | head -8
        # 红在 stderr 那一半时把**它的**差异也印出来（撤掉豁免之后这条路径不再有 `NOTE`
        # 替它印了；不印就只剩一句「stderr 不一致」，得人工重跑一遍才知道差在哪）
        ! cmp -s "$EA" "$EB" && diff "$EA" "$EB" | head -6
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
    echo "代码生成交叉: **未处理任何文件**（total=0）—— 这不是通过" >&2
    echo "RESULT: FAIL"
    exit 1
fi
echo "代码生成交叉: pass=$pass fail=$fail total=$total"
# ★判决行（§297）：`all_gates` 现在要求「绿必须印 `RESULT: PASS`」，
#   而这三道全语料门此前**只靠退出码**说话 —— 与 `scan.sh` 同一格（一句不说也算过）。
if [ "$fail" -eq 0 ]; then echo "RESULT: PASS"; exit 0; fi
echo "RESULT: FAIL"
exit 1
