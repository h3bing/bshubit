#!/bin/bash
# bshost 主力化交叉门禁: bshost 封装（L6）与 bscc（C 引导器）对同一语料:
#   1) --check: 退出码 + stderr（诊断全文）逐字节一致
#   2) --emit-c: 产出 C 逐字节一致（含 import 闭包 + 预lude）
#   3) 运行时: bscc --run（落盘 exe）与 bshost --run（进程内 jit）stdout +
#      退出码一致 —— 直接盯住"同一 AST 过两次 codegen"这类折叠失稳缺陷
# 语料与 sema_cross 相同（全仓 .bs, 排除 bootcompiler 与 fixtures, 附 errors 负例）
cd "$(dirname "$0")/.." || exit 1

if [ ! -x bin/bshost ]; then
    echo "bshost 交叉: bin/bshost 不存在, 先构建"
    echo "RESULT: FAIL"
    exit 1
fi

# ★脚手架/草稿目录一并排除（2026-11-22）：`tmp/`（1115 份，含一份完整的旧检出
#   `tmp/head_wt/`）、`.temp/`（门禁自己的 mktemp 落点）、`out/`。同一句 glob 在
#   sema_cross / codegen_cross 也各有一份；它们占掉全语料 57%，把差分门抬到超时被杀。
FILES=$(find . -name '*.bs' \
    -not -path './attic/*' \
    -not -path './bootcompiler/*' \
    -not -path './tests/fixtures/*' \
    -not -path './.git/*' \
    -not -path './tmp/*' \
    -not -path './.temp/*' \
    -not -path './out/*' | sed 's|^\./||' | sort)
FILES="$FILES tests/errors/countof_not_table.bs tests/errors/dangling_view_ret.bs tests/errors/mutability.bs tests/errors/null_view_arg.bs tests/errors/numeric_to_ptr.bs"

pass=0; fail=0; total=0; cpass=0; cfail=0; ctotal=0
# ---- 心跳 / 分片（bug.md §290 那格 `T-TOOL-FULLDIFF`，形状同 codegen_cross）----
# 收尾才有读数 ⇒ 中途被中断时「在推进」与「死锁」不可分。stderr 印进度，
# `CROSS_SHARD=i/n` 只跑第 i 片（★§300 起**三个循环都吃**它：`check` / `emit-c` 共用一份
#   语料序、`运行` 自己数有金标的那些；此前**运行段根本不认**这个开关，见 §300）；
#   ★stdout 一行都不加，那道门的收尾行是给人读的。
PROGRESS_EVERY=${PROGRESS_EVERY:-25}
# ★**两个天花板从 `tests/lib/cross_timeouts.sh` source 来**（§298 查出这道门运行段写 `timeout 60`
#   ⇒ 四案恒红；§299 把数收进一份共用文件，另两道门 `codegen_cross` / `compile_pipe_cross` 此前
#   **一个 `timeout` 都没有** ⇒ 一次挂死就把整道门带走）。取值的理由（240 借 `run.sh:63` 那份同名预算、
#   ★前端两段用 600 而**不能**共用 240 是因为 `--emit-c` 最长一份实测 2 分 13 秒）写在那份文件里，
#   ★**只写一处**（§62「一条规则不许写三处」—— §298 当时把它抄在了两个脚本里，本轮收口）。
. "$(dirname "$0")/lib/cross_timeouts.sh"
# ★分片的解析/校验/取片也抽成一份（§300：四道门各写一遍且已漂开、★校验在循环内）
SHARD_NAME="bshost 交叉"
. "$(dirname "$0")/lib/cross_shard.sh"
CORPUS=$(printf '%s\n' $FILES | sort -u)
NALL=$(printf '%s\n' $CORPUS | grep -c .)
_idx=0
E1=$(mktemp); E2=$(mktemp); C1=$(mktemp); C2=$(mktemp)
R1=$(mktemp); R2=$(mktemp)
trap 'rm -f "$E1" "$E2" "$C1" "$C2" "$R1" "$R2"' EXIT
for f in $CORPUS; do
    _idx=$((_idx + 1)); _shard_take || continue
    [ -f "$f" ] || continue
    # 1) check
    total=$((total + 1))
    cross_pg_timeout "$FRONT_TIMEOUT" bin/bscc "$f" --check --quiet >/dev/null 2>"$E1"; r1=$?
    cross_pg_timeout "$FRONT_TIMEOUT" bin/bshost --check "$f" >/dev/null 2>"$E2"; r2=$?
    if [ "$r1" -ne "$r2" ]; then
        echo "FAIL $f (check 退出码 $r1 vs $r2 —— ★124 = 超过 ${FRONT_TIMEOUT}s 被杀)"; fail=$((fail+1))
    elif ! cmp -s "$E1" "$E2"; then
        # ★这里**原先**是一条豁免：语法/词法级诊断文本差异「印出来但单独计数、不计入
        #   fail」（§78.18），依据是「B 侧 29 处累加 `TK_ERRS` 里只有 2 处接上了
        #   位置 + 消息通道，其余 27 处只计数 ⇒ 那两条恢复期的错读回 `0:0` + 空消息」。
        #   2026-11-04 按 §295 给 `sema_cross` 收的同一套办法撤掉，两条都当场量过：
        #   ① 那个计数器今天在整份语料上读 **0** —— NOTE 分支的**充要**触发条件是
        #      「C 侧 stderr 命中 `[E000N]` **且** 两侧 stderr 不同」，所以先用 C 侧一遍
        #      把命中集找出来（判据的超集）：**652 份语料里 10 份命中**（`tests/data/parser_diag/`
        #      七份 + `tests/probe/ev_{n,ps,st}.bs` 三份），对这 10 份跑两侧比对 **10/10 逐字节相同**
        #      （`/tmp/lexscan_bshost.txt`，退出码两侧也都一致）⇒ 豁免已是一条**从不触发**的分支，
        #      留着只会把未来的真红降格成一行 `NOTE`；
        #   ② 依据本身今天也不成立：全仓**裸 `TK_ERRS = TK_ERRS + 1` 归零**（仅剩 `tk_note_msg`
        #      内部那一处），`tk_note_msg` 调用点 **31** 处，连无消息的退化形式 `tk_note` 都
        #      **零调用点** ⇒ 「27 处只有计数」这句话已经写不出对应的代码。
        #   ★撤之前必须先量到 0，否则门立刻恒红（§291：恒红的门等于没有门）。
        echo "FAIL $f (check stderr 不一致)"
        diff "$E1" "$E2" | head -6
        fail=$((fail+1))
    else
        pass=$((pass+1))
    fi
    # 2) emit-c
    cross_pg_timeout "$FRONT_TIMEOUT" bin/bscc "$f" --emit-c "$C1" >/dev/null 2>&1; r1=$?
    cross_pg_timeout "$FRONT_TIMEOUT" bin/bshost --emit-c -o "$C2" "$f" >/dev/null 2>&1; r2=$?
    if [ "$r1" -ne 0 ] || [ "$r2" -ne 0 ]; then
        if [ "$r1" -ne "$r2" ]; then
            echo "FAIL $f (emit-c 失败码不一致 $r1 vs $r2 —— ★124 = 超过 ${FRONT_TIMEOUT}s 被杀)"; cfail=$((cfail+1))
        else
            cpass=$((cpass+1))   # 双侧同败 = 一致
        fi
    else
        ctotal=$((ctotal + 1))
        if ! cmp -s "$C1" "$C2"; then
            echo "FAIL $f (emit-c 字节不一致)"; diff "$C1" "$C2" | head -4; cfail=$((cfail+1))
        else
            cpass=$((cpass+1))
        fi
    fi
    if [ "$PROGRESS_EVERY" -gt 0 ] && [ $((total % PROGRESS_EVERY)) -eq 0 ]; then
        echo "进度 check $total/$NALL $f" >&2
    fi
done
# 3) 运行时交叉: 基线 = 有期望输出的门禁语料（离线、确定性）
#    其余 tests/cases/*.bs 是开发探针, 输出含指针地址(ASLR)/实时网络,
#    两次运行自身都不一致, 不构成差分基准; 另有 pipe 驱动在 jit 下
#    需 tcc_* 外部符号（exe 才链接 -ltcc）, 亦不适用。
npass=0; nfail=0; ntotal=0; _idx=0
# ★分母换成**这个循环真正会处理的集合**（有金标的那些）—— 此前进度行印 `运行 k/245`
#   （分母取 `ls tests/cases/*.bs | wc -l`）而收尾行印 `total=212`，⇒ ★一道门的自报数
#   在两份账里各指一件事（§118 那一族）。★口径沿用前端那段的「已处理/整份语料」：
#   分片时这里会停在 `k/212` 的第 i 片长度上，与 `check k/652` 同形。
NCASES=$(for f in tests/cases/*.bs; do [ -f "tests/expected/$(basename "$f" .bs).out" ] && echo x; done | wc -l)
for f in tests/cases/*.bs; do
    [ -f "$f" ] || continue
    [ -f "tests/expected/$(basename "$f" .bs).out" ] || continue
    _idx=$((_idx + 1)); _shard_take || continue
    ntotal=$((ntotal + 1))
    cross_pg_timeout "$CASE_TIMEOUT" bin/bscc "$f" --run --quiet >"$R1" 2>/dev/null; r1=$?
    cross_pg_timeout "$CASE_TIMEOUT" bin/bshost --run "$f"       >"$R2" 2>/dev/null; r2=$?
    if [ "$r1" -ne "$r2" ]; then
        echo "FAIL $f (运行退出码 $r1 vs $r2 —— ★124 = 超过 ${CASE_TIMEOUT}s 被杀，不是实现不一致)"; nfail=$((nfail+1))
    elif ! cmp -s "$R1" "$R2"; then
        echo "FAIL $f (运行输出不一致)"; diff "$R1" "$R2" | head -4; nfail=$((nfail+1))
    else
        npass=$((npass+1))
    fi
    if [ "$PROGRESS_EVERY" -gt 0 ] && [ $((ntotal % PROGRESS_EVERY)) -eq 0 ]; then
        echo "进度 运行 $ntotal/$NCASES $f" >&2
    fi
done
# ★第二道护栏：一条**没处理任何文件**的门禁不许绿（语料为空 / 过滤器写错 /
#   分片算术出 bug，三者都应该红，而不是印一个 `pass=0 fail=0` 让人以为过了）。
# ★§300 起**逐段**判：只查 `check` 段那一格是不够的 —— 运行段现在也吃 `CROSS_SHARD`，
#   ⇒ 一片里「运行 0 件」完全可能出自**片号算术出 bug**，而它从前会连着一句 `total=212`
#   一起被当成绿。★判据用**已处理**（pass+fail）而不是 `ctotal`/`ntotal`：那两类计数器
#   只数「双侧都成功」的那些（emit 段 `:82-95`），拿它们当护栏会让一片合法的同败读成 0 件。
_s1=$((pass + fail)); _s2=$((cpass + cfail)); _s3=$((npass + nfail))
if [ "$_s1" -eq 0 ] || [ "$_s2" -eq 0 ] || [ "$_s3" -eq 0 ]; then
    echo "bshost 交叉: **有一段未处理任何文件**（check=$_s1 emit-c=$_s2 运行=$_s3，CROSS_SHARD='${CROSS_SHARD:-未设}'）—— 这不是通过" >&2
    echo "RESULT: FAIL"
    exit 1
fi
echo "============================="
echo "bshost 交叉: check pass=$pass fail=$fail total=$total | emit-c pass=$cpass fail=$cfail | 运行 pass=$npass fail=$nfail total=$ntotal"
# ★判决行（§297）：`all_gates` 现在要求「绿必须印 `RESULT: PASS`」，而**这道门此前整份文件
#   一句判决行都没有** —— ★本轮的记录里把它列进「改过的九道」，**文件里却没落笔**
#   （2026-11-04 补：`grep -c RESULT tests/bshost_cross.sh` = 0/0 撞出来的）。
#   它只在 `--full` 里跑，而 `--full` 从未在改动当天完整跑过 ⇒ 这条**假陈述躲过了两遍
#   17/17**：默认集根本不包含它，而 `all_gates.sh` 的清单自检只比**名字**不比**内容**。
if [ "$fail" -eq 0 ] && [ "$cfail" -eq 0 ] && [ "$nfail" -eq 0 ]; then echo "RESULT: PASS"; exit 0; fi
echo "RESULT: FAIL"
exit 1
