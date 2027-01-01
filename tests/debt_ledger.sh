#!/usr/bin/env bash
# ================================================================
# 欠账账本门禁（DEBT.md）—— 判「已知欠账有没有被悄悄忘掉」
#
# 为什么需要它（bug.md §278 / §291 / §297 同一族）：
#   历史评估报告里列出的 P1/P2/P3 项，此前**只活在文档里**。
#   文档不会红。于是「核心指标从未量过」「双实现只靠差分耦合」「AST 没有 teardown」
#   这些事，写下来之后**没有任何机制阻止它们被遗忘** —— 下一轮的人读不到，就等于不存在。
#
#   本仓自己反复记过这个形状：
#     §278「修好了但没人看」  §291「恒红的门等于没有门」  §297「静默通过比报错更危险」
#   而 `tests/bench_live_owed.sh` 就是活标本：它存在、能跑、当前是红的，
#   README 与 ARCH_REVIEW 都把它写成「门禁」，**但它不在任何门禁集里**。
#
# 本门禁判的不是「欠账还完了没有」—— 那不可能全绿，恒红的门没人看（§291）。
# 它判的是**账本自身可不可信**，四件事：
#   ① 每条 `## D-NN` 都有 登记 / 严重度 / 现状 / 消账 四行，且格式合法
#   ② `消账` 不是空话 —— 必须含一个**可执行标记**（反引号命令 / tests/ 路径 / make 目标）
#   ③ 编号 D-01…D-NN **连续无洞** —— ★ 这是关键：删掉一条比还掉它容易得多，
#      连续性让「悄悄删掉」变成一道会红的门
#   ④ `登记` 日期合法、不晚于今天、且不早于本文件的 git 首次提交（防伪造历史）
#
# ★ 为什么 ③ 比 ①②④ 都重要：
#   ①②④ 都能靠「写得更仔细」满足，而 ③ 是**唯一一条让删除变贵的规则**。
#   一份可以随便删条目的账本，等于一份没有账本。
#
# ★ 为什么 ④ 要查「不早于 git 首次提交」：
#   否则有人可以给一条新欠账填一个很早的日期，让它看起来「早就登记过了」，
#   从而绕过「这笔账是不是这轮才冒出来的」这个追问。
#
# 用法: bash tests/debt_ledger.sh
# 退出码: 0 = 账本可信，1 = 账本自身有问题
# ================================================================
set -u
cd "$(dirname "$0")/.." || exit 1

LEDGER="DEBT.md"

if [ ! -f "$LEDGER" ]; then
    echo "FAIL: $LEDGER 不存在 —— 欠账账本没了，所有已知欠账重新变成「没人记得」"
    echo "RESULT: FAIL"
    exit 1
fi

# ---- 取全部 ## D-NN 小节编号 ----------------------------------------
# ★ 只认行首 `## D-` 且后面是两位数字：`### D-01` 或 `## D-1` 都不算，
#   否则「格式写歪了」会被读成「这条不存在」= 静默少验一条（§297）。
mapfile -t NUMS < <(grep -oE '^## D-[0-9]{2}( |$)' "$LEDGER" | grep -oE '[0-9]{2}')

if [ "${#NUMS[@]}" -eq 0 ]; then
    echo "FAIL: $LEDGER 里解析到 **0 个** '## D-NN' 小节 —— 空集不是通过（§297）"
    echo "RESULT: FAIL"
    exit 1
fi

bad=0
err() { echo "  $*"; bad=1; }

# ---- ③ 编号连续无洞 ------------------------------------------------
# 排序后逐位比对 01..N。★ 用 printf 补零，避免 08/09 被当八进制。
prev=0
for n in "${NUMS[@]}"; do
    want=$(printf '%02d' $((prev + 1)))
    if [ "$n" != "$want" ]; then
        err "编号不连续：期望 D-$want，实际 D-$n —— 中间那条被删了？（删一条比还一条容易，所以这条会红）"
        bad=1
        break
    fi
    prev=$((10#$n))
done
total=$prev

# ---- ④ 日期上界：不晚于今天 ----------------------------------------
# 用本地日历日而非 UTC 日：「登记」按人写账的本地日期填（UTC+8 每天 00:00–08:00 之间
# 本地已是次日，date -u 还停在昨天 ⇒ 当天新登记的条目被误判成「未来日期占位」假红）。
# UTC 时区下本地日即 UTC 日，Linux CI 行为不变。
today=$(date +%Y-%m-%d)

# ---- ④ 下界：不早于本文件的 git 首次提交 ----------------------------
# ★ 只在 git 可用且本文件已入库时判；未入库（新加、还没 commit）时跳过并说明，
#   不静默通过 —— 说清楚「这一半今天没验」比假装验过好（§77.2）。
first=$(git log --diff-filter=A --format=%ad --date=short -- "$LEDGER" 2>/dev/null | tail -1)

# ---- 逐条校验 ①②④（单次 awk 扫全文）-------------------------------
# 原先每条调 7+ 个 awk/sed/grep，69 条就是 ~700 次进程创建；Windows 上每次
# ~0.08–0.1 秒 ⇒ 单跑就要 60–90 秒，all_gates 的 60 秒上限直接误杀。判据一字未改：
# 四行齐全 / 登记日期与严重度取值 / 消账含可执行标记 / 日期上界与下界。
awk_out=$(awk -v today="$today" -v first="$first" '
function trim(s) { sub(/^[ \t\r]+/, "", s); sub(/[ \t\r]+$/, "", s); return s }
function flush(   ){
    if (cur == "") return
    if (!has_reg) { print "  D-" cur " 缺 - 登记: … 一行（四行缺一，这条欠账就不可执行）"; bad = 1 }
    if (!has_sev) { print "  D-" cur " 缺 - 严重度: … 一行（四行缺一，这条欠账就不可执行）"; bad = 1 }
    if (!has_st)  { print "  D-" cur " 缺 - 现状: … 一行（四行缺一，这条欠账就不可执行）"; bad = 1 }
    if (!has_fix) { print "  D-" cur " 缺 - 消账: … 一行（四行缺一，这条欠账就不可执行）"; bad = 1 }
    if (d != "") {
        if (d !~ /^[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]$/) {
            print "  D-" cur " 的登记日期 " d " 不是 YYYY-MM-DD"; bad = 1
        } else if (d > today) {
            print "  D-" cur " 的登记日期 " d " 晚于今天 " today " —— 未来日期不是登记，是占位"; bad = 1
        } else if (first != "" && d < first) {
            print "  D-" cur " 的登记日期 " d " 早于本账本首次入库 " first " —— 伪造历史（新欠账不该有旧日期）"; bad = 1
        }
    }
    if (sev != "") {
        if (sev != "P0" && sev != "P1" && sev != "P2" && sev != "P3") {
            print "  D-" cur " 的严重度 " sev " 不在 P0/P1/P2/P3 里"; bad = 1
        }
    }
    if (fixtext != "") {
        if (fixtext !~ /`[^`]+`|tests\/[A-Za-z0-9_./-]+|make [a-z]+/) {
            print "  D-" cur " 的消账是空话（没有反引号命令 / tests/ 路径 / make 目标）—— 「以后注意」不是消账路径"; bad = 1
        }
    }
    cur = ""; d = ""; sev = ""; fixtext = ""
    has_reg = 0; has_sev = 0; has_st = 0; has_fix = 0; infix = 0
}
BEGIN { bad = 0; cur = ""; infix = 0 }
{
    line = $0; sub(/\r$/, "", line)
    if (line ~ /^## /) {
        flush()
        if (line ~ /^## D-[0-9][0-9]( |$)/) {
            cur = substr(line, 6, 2)
            d = ""; sev = ""; fixtext = ""
            has_reg = 0; has_sev = 0; has_st = 0; has_fix = 0; infix = 0
        }
        next
    }
    if (cur == "") next
    if (line ~ /^- 登记:/) {
        if (line ~ /^- 登记: .+/) has_reg = 1
        v = line; sub(/^- 登记: */, "", v); v = trim(v); if (d == "" && v != "") d = v
        infix = 0; next
    }
    if (line ~ /^- 严重度:/) {
        if (line ~ /^- 严重度: .+/) has_sev = 1
        v = line; sub(/^- 严重度: */, "", v); v = trim(v); if (sev == "" && v != "") sev = v
        infix = 0; next
    }
    if (line ~ /^- 现状: .+/) { has_st = 1; infix = 0; next }
    if (line ~ /^- 消账: /) {
        if (line ~ /^- 消账: .+/) has_fix = 1
        v = line; sub(/^- 消账: */, "", v); v = trim(v)
        if (v != "") fixtext = fixtext " " v
        infix = 1; next
    }
    if (infix) {
        if (line ~ /^- /) infix = 0
        else if (line ~ /^  /) { v = trim(line); if (v != "") fixtext = fixtext " " v }
        else infix = 0
    }
}
END { flush(); exit bad }
' "$LEDGER")
rc=$?
if [ -n "$awk_out" ]; then printf '%s\n' "$awk_out"; fi
if [ "$rc" -ne 0 ]; then bad=1; fi

if [ -n "$first" ]; then
    date_note="登记下界 = 本文件首次入库 $first"
else
    date_note="登记下界**未验**（本文件尚未入库，git 取不到首次提交日期）"
fi

# ---- 收尾 ----------------------------------------------------------
echo "欠账账本：$total 条（D-01…D-$(printf '%02d' "$total")）"
echo "  日期上界 = 今天 $today；$date_note"
echo "  判据：四行齐全 / 消账可执行 / 编号连续 / 日期合法"
echo

if [ "$bad" -ne 0 ]; then
    echo "★ 账本自身不可信 —— 上面每一条都是「这笔欠账会重新变成没人记得」的具体路径"
    echo "RESULT: FAIL"
    exit 1
fi

echo "账本可信：$total 条欠账都在账上、都有消账路径、编号无洞、日期合法"
echo "  ★ 注意：本门禁判的是「**账本可信**」，不是「欠账还完了」。"
echo "    欠账还完与否看各条自己的 现状 / 消账，以及 D-01 那条 live 档读数。"
echo "RESULT: PASS"
exit 0
