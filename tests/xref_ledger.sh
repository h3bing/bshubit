#!/usr/bin/env bash
# ================================================================
# 缺口名交叉引用门禁（bug.md §313 / 账本 T-TOOL-XREF）
# ----------------------------------------------------------------
# 判据：全仓正文里**作为缺口名引用**的每一个 `T-…` 记号，必须在 `plans/gap_todo.bs`
# 的 `G_GAP` 表里有对应 `id:`（或落在一条**已定义的族名**里）。红在「引用了一个账本里
# 从来没有的缺口名」——这类缺陷**没有任何行为后果**：`--check` / 扫描 / 金标 / 注入四层门
# 可以一路全绿，而注释/文档指向一条不存在的缺口（§272 那起 `T-COMP-LIT6DIG`、本轮写这道门
# 时 bug.md:20921 自己复发的 `T-DOC-LEDGER`，都是靠人工 `grep 'id: "T-'` 逐条对名单才抓住）。
#
# ★判据落在**文本**上而不是行为上（§209 的口径要求「裁判必须是别人」——这里第二家实现就是
#   账本那张 `id:` 名单本身；文本比对不需要运行任何编译器）。
# ★只读、不改任何东西；不改实现去迁就引用（引用错了就改引用，或补立那条缺口）。
# ================================================================
# ----------------------------------------------------------------
# 本门判**两件事**（账本 `T-TOOL-XREF` 的 want 原样列了两件）：
#   ① **缺口名**：全仓引用的 `T-…` 记号必须在 `G_GAP` 的 `id:` 名单里（封闭可枚举 ⇒ 子集判定）。
#   ② **bug.md 节号的上界**：`§NNN` 里 `NNN > max(^## §)` ⇒ 红。
#
# ★② 只判**上界**，不判存在性 —— 这是 2026-11-12 本轮实测之后收窄的口径，理由写在这里：
#   (a) **存在性在这棵树上恒红**：`bug.md` 是滚动文档，标题只留 `## §91` 往上这一窗，
#       窗内的空洞（§92..§144 大部分不在）是**有意截断**，拿「必须有标题」当判据会把大量
#       合法的历史引用判红（§291：恒红的门等于没有门）。
#   (b) **上界恒不成立**：比现存最大节号大的 `§NNN`，无论如何都不可能是有人写过又被截断的节号
#       ⇒ 判它红**不会**冤枉历史引用；而 bug.md 每轮只增不减，阈值自动跟着长。
#   (c) ★但 `§` 这个记号在本仓**同形四义**，本轮实测过（数字由本门每次运行时重数，抄在注释里会烂）：
#       全仓 `§数字` 引用 = 收尾那行打印的 `§引用=`；其中越过上界的 = `越界=`，本轮清扫之前实测 25 处，
#       开卷逐处读下来是四种东西：
#         · **bug.md 归档区的行号**（旧写法在行号前加了节号记号：4565 / 5202 / 9386 这三个数 ——
#           `bug.md` 在 `## §91` 之前还有约 9200 行 `### N.M` 式旧账，那些数字是**行号**）；
#         · **类型码区间**（`hub.md` 那句旧写法把 `core.bs` 的 1400 号段写成了带节号记号的区间，与节号无关）；
#         · **写错的节号**（旧写法里的 399 想指「代码先行、账本未收」那一族 = §304；2491 想指
#           §225 里那句「现实里 12-bit CMYK 极罕见」）；
#         · **规范节号**（`lang_spec.md` 的 `§6.2`、`§7.6a`、`§20.1` —— 全部远小于上界，
#           所以落在**本判据的射程之外**，不需要豁免清单）。
#       ⇒ 本轮先做 **§313a 的清扫**：把这 25 处改成各自可解析的写法（行号式改「归档区 NNNN 行」、
#         类型码改「1400 号段」、两处写错的改指真节号），清完之后全仓**越界 = 0**，
#         ② 才第一次**不带豁免清单**地接上。★顺序不能反：先接门再清扫 = 一道开局红 25 档的门。
#   (d) 残留的判不到的形状（如实说，别当它不存在）：指错一个**窗内存在**的节号（§304 的教训
#       「同一件事标在 §263 而真事实在 §264/§265」）本门**仍抓不到** —— 那要的是「引用位置 vs
#       该节内容」的语义比对，want 自己也警告过别扩成「所有引用一字不差」⇒ 不做。
#   ★判据落在**文本**上而不是行为上（§209 的口径要求「裁判必须是别人」——这里第二家实现就是
#     账本那张 `id:` 名单与 bug.md 那张 `^## §` 标题名单本身；文本比对不需要运行任何编译器）。
# ★只读、不改任何东西；不改实现去迁就引用（引用错了就改引用，或补立那条缺口）。
# ★**自检常态随主判一起跑**（本轮改）：`--selftest` 此前是个**只有人手动才会敲的旗标**，
#   也就是「量具能区分恒过/恒红」这件事本身没有证人 —— §278 那一族（修好了但没人看）。
#   现在它先跑、红了整道门就红。代价实测：`--selftest` 单独一趟 **0.091 秒**（16 档，含取两份名单），
#   主判一趟 **5.2 秒**（扫 888 件正文）⇒ 自检不是负担；而它此前是**只有人手动敲旗标才跑**的一段代码。
# ----------------------------------------------------------------
cd "$(dirname "$0")/.." || exit 1

LEDGER="plans/gap_todo.bs"
SELFTEST=0
[ "${1:-}" = "--selftest" ] && SELFTEST=1

# ---- 扩展名过滤：只扫**有源文本**（金标 tests/expected/*.out 是程序产出、派生件，不扫，
#      免得把 golden 里成批的 id 当引用重复计数；tests/data/*_base.bs 是有源件（注入用的原始
#      账本/门源），扫）----
# ★名单 = **已入库 ∪ 未入库但没被 .gitignore 排除**（本轮扩法，理由要记死）：
#   只扫 `git ls-files` 的那一版，§313 当天实测就漏了 —— 未入库的 QR 那一族源件里有
#   **4 个从未在账本出现过的缺口名**（`T-IMG-QR` / `-GIF` / `-PNGREF` / `T-IMG-PNGZLIB`，
#   都是注释里「账本 X 那一格」的口语说法），门看不见未入库的件 ⇒ 报零红。
#   §304 已经数过：这棵树有 709 个文件从未入库。「门看不见自己管不到的件」正是本门要抓的形状。
# ★`core.quotepath=false` 是**判据的一部分**，不是显示偏好（2026-11-22 实测）：
#   git 默认把非 ASCII 路径 C 引号化（`"bug-archive/chapters/01-\344\270\200-….md"`），
#   而下面 `[ -f "$f" ] && SRCS+=("$f")` 对这种名字**静默跳过** —— 实测 94 份
#   `bug-archive/chapters/*.md` 从未进过语料，门一路绿而它们根本没被读过。
#   这正是本仓最恨的形状（§297「读不到名单 ⇒ 静默绿」）：量具不报自己看不见什么。
#   ⇒ 名单必须取**原始字节**路径；`-z` 也不必要（本树没有换行文件名，`:` 在 Windows
#     文件名里非法 ⇒ 后面 `grep -nH` 的 `file:line:` 切分是安全的）。
mapfile -t ALL < <({ git -c core.quotepath=false ls-files; \
                    git -c core.quotepath=false ls-files --others --exclude-standard; \
                  } 2>/dev/null | sort -u)
SRCS=()
for f in "${ALL[@]}"; do
    case "$f" in
        *.bs|*.md|*.sh|*.py|*.c|*.h|*.txt) [ -f "$f" ] && SRCS+=("$f") ;;
    esac
done

# ---- 名单 1：账本里定义的缺口名（★只从 LEDGER 这一份权威源取，不从 golden/base 取）----
if [ ! -f "$LEDGER" ]; then
    echo "缺口名交叉引用: 找不到账本 $LEDGER —— 这不是通过" >&2
    echo "RESULT: FAIL"; exit 1
fi
mapfile -t IDS < <(grep -oE 'id: "T-[A-Za-z0-9-]+"' "$LEDGER" | sed -E 's/id: "//;s/"//' | sort -u)

# ★空集护栏（§297：一份都没定义 = 这道门什么也没说，不能读成零红的绿）
if [ "${#IDS[@]}" -eq 0 ]; then
    echo "缺口名交叉引用: 账本里解析到 **0 条 id** —— 名单空集，判据失效，不能当通过" >&2
    echo "RESULT: FAIL"; exit 1
fi

# ---- 名单 2：bug.md 现存最大节号（= ② 的上界；★每次现算，注释里不抄这个数）----
if [ ! -f bug.md ]; then
    echo "缺口名交叉引用: 找不到 bug.md —— 节号上界无从取，② 那半判不了，这不是通过" >&2
    echo "RESULT: FAIL"; exit 1
fi
MAXSEC=0
while read -r n; do [ "$n" -gt "$MAXSEC" ] && MAXSEC=$n; done \
    < <(grep -oE '^## §[0-9]+' bug.md 2>/dev/null | grep -oE '[0-9]+')
# ★同样要有空集护栏：解析不到任何 `^## §` ⇒ MAXSEC=0 ⇒ **每个** `§NNN` 都会被判越界，
#   那是一道「因为读不到名单而恒红」的门，与 §297 那道「读不到名单而恒绿」的门正好对称。
if [ "$MAXSEC" -le 0 ]; then
    echo "缺口名交叉引用: bug.md 里解析到 **0 个** ^## § 标题 —— 上界空集，判据失效，不能当通过" >&2
    echo "RESULT: FAIL"; exit 1
fi

# 允许集 = 已定义 id ∪ 已定义 id 的「整段前缀」（族名简写：`T-VID-GIF` 是 `T-VID-GIF-BADIDX`
# 的一个连字符段前缀 ⇒ 放行；而在**段中间**切一刀留下的那种名字不是任何 id 的段前缀 ⇒ 判红）。
is_defined() { local t="$1" d; for d in "${IDS[@]}"; do [ "$d" = "$t" ] && return 0; done; return 1; }
is_family_prefix() {
    local t="$1" d
    for d in "${IDS[@]}"; do case "$d" in "$t"-*) return 0 ;; esac; done
    return 1
}
allowed() { is_defined "$1" || is_family_prefix "$1"; }

# ★显式放行清单（**每条都必须带理由，且理由要可核**）——不是「遮掩」，是把「这一记号本就不是
#   账本 cell」的判据说清楚；新的、没有理由的 `T-…` 记号照旧判红。真正**未入账本的缺口**
#   （本轮的 `T-AUD-ENC-DEPTH`，被 4 处注释当已立缺口引用）不进这里，而是**补立那一行**——
#   补行让引用命中 defined，比塞进 allowlist 诚实（塞进来就是把「其实没记账」读成「记账了」）。
declare -a ALLOW_EXTRA=(
  "T-VID-REF"        # 视频编码器**外部裁判链**的既定名（产地件 tests/probe/video_enc_dump.bs
                     #   → tests/tools/video_enc_ref.py，由 `video_enc` 案执行）。它是**工具/链
                     #   的名字**，不是一条 ledger cell；`video_enc.bs` 头注那句「账本 T-VID-REF
                     #   那一格」是把它当工作流标签的口语说法。真给它造一行 ledger cell 反而是
                     #   为已存在的门禁编一个假缺口。★可核：`[ -f tests/tools/video_enc_ref.py ]`。
  "T-DOC-LEDGER"     # 仅出现在 bug.md §272:20921 一条 bullet 里，**作为「引用了不存在的缺口名」
                     #   的反面例子**被点名（原话：账本里没有这一条）。它是这道门要抓的那类缺陷
                     #   的**标本**，不是真缺口；改动 bug.md 那段会毁掉那条现场记录的价值。
                     #   ★可核：账本里确无此 id（`grep 'id: "T-DOC-LEDGER"' plans/gap_todo.bs` 空）。
)
in_extra() { local t="$1" x; for x in "${ALLOW_EXTRA[@]:-}"; do [ "$x" = "$t" ] && return 0; done; return 1; }

# ★放行清单的每条理由要**站得住**：被 allowlist 的名字若其实**有**同名 ledger cell，那是清单
#   写歪（该走 defined 分支），当场红 —— 免得 allowlist 变成「把一条真缺口标成已处理」的后门。
for _x in "${ALLOW_EXTRA[@]:-}"; do
    [ -n "$_x" ] || continue
    if is_defined "$_x"; then
        echo "缺口名交叉引用: allowlist 项 $_x 其实**已在账本定义** ⇒ 清单写歪，请删掉这条放行" >&2
        echo "RESULT: FAIL"; exit 1
    fi
done
# ★T-VID-REF 的理由依赖那条链的产物件还在；链拆了就该让这条放行失效（而非静默放行一个悬空名）
if printf '%s\n' "${ALLOW_EXTRA[@]:-}" | grep -qx 'T-VID-REF' && [ ! -f tests/tools/video_enc_ref.py ]; then
    echo "缺口名交叉引用: 放行 T-VID-REF 的前提（video_enc_ref.py 这条外部裁判链）已不存在 ⇒ 撤这条放行" >&2
    echo "RESULT: FAIL"; exit 1
fi

# 从一个 token 抽出全部最大段 `T-…` 记号（grep -oE 贪婪，`T-VID-APNG-GAPS` 整段捕获）
extract_tokens() { grep -oE '\bT-[A-Z][A-Z0-9]*(-[A-Z0-9]+)*' 2>/dev/null; }

# ★★负例标本必须**运行时拼**，不能写成字面量 —— 本门判的是**源码文本**，而自检测试里那些
#   「必须判红的假名」和「必须判红的越界节号」一旦写死在源码上，主判就会把自家探针当成
#   真引用报红（本轮实测：把扫描范围扩到未入库文件之后，第一批红里就有这几处，
#   门把自己的量具读成了缺陷）。拼法要同时保住两件事：
#     ① 源码文本里不出现 `T-大写字母` 与 `§数字` 这两个形状（`T-$1` 里 `T-` 后面跟 `$`，
#        外层 grep 的模式 `\bT-[A-Z]` 抓不到 ⇒ 那行连内层都不进）；
#     ② 拼出来的**片段**要么本身已定义、要么落不进正则 —— 所以切点要在**连字符**上，
#        不能在段中间：段中间切一刀留下的前半截自己就是个未定义名，等于换个地方红。
PH() { printf 'T-%s' "$1"; }

check_text() {  # $1=来源标签  $2=文本  → 把未定义且非族名的 token 打到 stdout
    local tok
    while read -r tok; do
        [ -n "$tok" ] || continue
        allowed "$tok" || in_extra "$tok" || printf '%s\n' "$tok"
    done < <(extract_tokens <<<"$2")
}

# ② 的那半靠下面 `sec_bad_line`，★纯 bash 正则、不 fork（见那处的实测）。

SEC_HITS=()
sec_bad_line() {  # $1=一行文本 → 把 > MAXSEC 的节号（**裸数字**）追加进全局 SEC_HITS
    # ★主判与自检**共用这一份**：上一版自检直接调 `sec_offend`、主循环里另写一次比较，
    #   结果主循环拿**归档区行号那种四位数**去 `-gt` 上界（非整数字符串 ⇒ 恒假）⇒ **自检 14/14 全绿、
    #   主判一条也判不出来**，收尾还印「越界=0」。这就是 §297/§62 说的「量具的静默通过」。
    # ★★结果走**全局数组**而不是命令替换：`$(…)` 每行要 fork 一个子壳，加上原先每行三个 grep，
    #   整门从单跑的几秒被顶到聚合器里的 **29.4 秒**（本轮实测）；纯 bash 的 `=~` 不 fork，
    #   再给缺口名那一半加一道 `*T-*` 闸门（`§` 的行远多于缺口名的行）⇒ 落回 **5.2 秒**（888 件）。
    local s=$1 n
    SEC_HITS=()
    # ★`[0-9]` **不是 ASCII 数字**：在 en_US.UTF-8 下，bash 的区间匹配按 collation
    #   走，`§277⑩` 里的 `⑩` 会被吞进 `[0-9]+` ⇒ `BASH_REMATCH[1]="277⑩"`，
    #   下一行 `(( 10#$n > MAXSEC ))` 当场语法错（stderr 一片），而整道门仍印 PASS。
    #   那是「量具静默跳过」的又一例：症状只出现在 stderr，判据看不见它。
    #   用 POSIX 字符类（实测 `[[:digit:]]` 不吞 `⑩`；更保守可写 `[0123456789]`）。
    while [[ $s =~ §([[:digit:]]+) ]]; do
        n=${BASH_REMATCH[1]}
        (( 10#$n > MAXSEC )) && SEC_HITS+=("$n")
        s=${s#*"§$n"}
    done
}


# ---- 判别自检：证明**两个**判定各自真的区分，而不是恒过/恒红（§62「一条规则不许只靠它自己声明」）
# ★★本轮把它从「只有敲 `--selftest` 才跑」改成**每次主判之前都跑**：一个只有人手动才会敲的
#   旗标，等于「量具能不能区分」这件事本身没有证人（§278 那一族：修好了但没人看）。
#   `--selftest` 仍然可用，含义改成「只跑自检、并且逐档打印」；常态模式下只印一行汇总，
#   失败的那几档无论哪种模式都逐档印出来。
run_selftest() {
    local st=0 nok=0
    say() {  # $1=0|1  $2=说明 —— 1 恒印，0 只在 `--selftest` 下印
        if [ "$1" -eq 0 ]; then nok=$((nok + 1)); else st=1; fi
        if [ "$1" -ne 0 ] || [ "$SELFTEST" -eq 1 ]; then
            if [ "$1" -eq 0 ]; then printf 'selftest OK    %s\n' "$2"; else printf 'selftest FAIL  %s\n' "$2"; fi
        fi
    }
    # 必须放行：一条定义 id、一条族名前缀
    if allowed "T-TOOL-XREF"; then say 0 "定义 id 放行"; else say 1 "定义 id 被误判"; fi
    if is_defined "T-TOOL-XREF"; then say 0 "定义 id 命中 defined"; else say 1 "定义 id 未命中 defined"; fi
    if is_family_prefix "T-VID"; then say 0 "域族简写 T-VID 放行"; else say 1 "域族简写被误判"; fi
    # 必须判红：段内切、平空造的名、末段少写
    if is_family_prefix "$(PH VID-GI)"; then say 1 "段内切（整段前缀少字母）被当成族名"; else say 0 "段内切那种名判红"; fi
    if allowed "$(PH NOPE-DOES-NOT-EXIST)"; then say 1 "平空造的 id 被放行"; else say 0 "平空造的 id 判红"; fi
    if allowed "$(PH TOOL-CHEK)"; then say 1 "拼错的 id 被放行"; else say 0 "拼错的 id 判红"; fi
    # ★反向注入：往一份真实文本里塞一个假名，端到端必须被扫出来
    local hit ghit phantom
    phantom="$(PH SELFTEST-PHANTOM)"
    hit=$(check_text "selftest" "# 探针：引用缺口 $phantom 那一格")
    if [ "$hit" = "$phantom" ]; then say 0 "端到端扫出假名"; else say 1 "端到端漏扫假名 (得:$hit)"; fi
    ghit=$(check_text "selftest" '# 引用 T-TOOL-XREF 与族名 T-VID-GIF')
    if [ -z "$ghit" ]; then say 0 "真名+族名不误报"; else say 1 "真名被误报 ($ghit)"; fi
    # ② 节号上界那一半：边界值与两个方向都要对上，★并且**走主判用的同一个函数、同一份全局结果**
    sec_bad_line "见 §${MAXSEC} 那一条";  if [ "${#SEC_HITS[@]}" -eq 0 ]; then say 0 "§==上界 放行（它确实存在）"; else say 1 "§==上界 被误判越界 [${SEC_HITS[*]}]"; fi
    sec_bad_line "见 §$((MAXSEC + 1)) 那一条"; if [ "${#SEC_HITS[@]}" -eq 1 ]; then say 0 "上界 +1 判红"; else say 1 "上界 +1 未被判红 [${SEC_HITS[*]}]"; fi
    # ★同 §T- 假名那条：越界探针的**数字**也要运行时拼（写成字面的「节号记号 + 大数」，
    #   主判会先把自家这行判红；行内比较用的裸数字则无所谓 —— 正则只认节号记号后面的）。
    local oldline=4565 huge=99999 mixed
    sec_bad_line "这就是 bug.md §$oldline 说的"; if [ "${SEC_HITS[*]:-}" = "$oldline" ]; then say 0 "行号式旧引用判红（取回裸数字）"; else say 1 "行号式旧引用未被判红 [${SEC_HITS[*]:-}]"; fi
    sec_bad_line "规范 §6.2 与 §7.6a";   if [ "${#SEC_HITS[@]}" -eq 0 ]; then say 0 "规范小节号不误报（远小于上界）"; else say 1 "规范小节号被误报 [${SEC_HITS[*]}]"; fi
    sec_bad_line "core.bs 的 1400 号段"; if [ "${#SEC_HITS[@]}" -eq 0 ]; then say 0 "类型码改写成号段后不落在 § 记号上"; else say 1 "号段写法仍被当节号 [${SEC_HITS[*]}]"; fi
    # ★带圈数字后缀（`§277⑩`）不能吞进节号：`[0-9]` 在 UTF-8 collation 下会吞 `⑩`，
    #   于是 `10#277⑩` 语法错、stderr 一片而门照绿（见 sec_bad_line 上的长注释）。
    sec_bad_line "§$((MAXSEC + 1))⑩ 的同族引用"; circled="${SEC_HITS[*]:-}"
    if [ "$circled" = "$((MAXSEC + 1))" ]; then say 0 "带圈后缀只取 ASCII 数字 $((MAXSEC + 1))"; else say 1 "带圈后缀解析成 [$circled]（要 $((MAXSEC + 1))）"; fi
    # 同一行里既有合法节号又有越界节号 ⇒ 只该报后者（免得「一红全红」把定位信息淹掉）
    sec_bad_line "§118/§$huge 同族"; mixed="${SEC_HITS[*]:-}"
    if [ "$mixed" = "99999" ]; then say 0 "同行混合只报越界那一个"; else say 1 "同行混合报成 [$mixed]（要 99999）"; fi
    # ★函数每次调用要**清空**上一次的结果，否则红会跨行传染（这是最容易写错的一格）
    sec_bad_line "干净的一行 §118"; sec_bad_line "干净的一行 §118"
    if [ "${#SEC_HITS[@]}" -eq 0 ]; then say 0 "连续两次干净行不残留"; else say 1 "上一行的命中残留下来 [${SEC_HITS[*]}]"; fi
    # ★上界本身要非零且与 bug.md 一致（否则整个 ② 是拿一个空名单在判，见上面的空集护栏）
    if [ "$MAXSEC" -gt 0 ]; then say 0 "节号上界取到 = §${MAXSEC}"; else say 1 "节号上界为 0"; fi
    SELFTEST_NOK=$nok
    return $st
}

if run_selftest; then
    [ "$SELFTEST" -eq 1 ] || echo "自检 ${SELFTEST_NOK} 档: PASS"
else
    echo "============================="
    echo "缺口名交叉引用: **自检红** ⇒ 判定函数不再区分恒过/恒红，主判结果不可信" >&2
    if [ "$SELFTEST" -eq 1 ]; then echo "xref_ledger 自检: FAIL"; else echo "RESULT: FAIL"; fi
    exit 1
fi
if [ "$SELFTEST" -eq 1 ]; then
    echo "============================="
    echo "xref_ledger 自检: PASS（${SELFTEST_NOK} 档）"
    exit 0
fi


# ---- 主判 ----
# ★本门自己（tests/xref_ledger.sh）在注释里引用 `T-TOOL-XREF` / `T-DOC-LEDGER` 等：
#   T-TOOL-XREF 已定义；bug.md 那条负例说明的 `T-DOC-LEDGER` 由主判在改文后消解，若仍出现
#   说明「拿不存在的名字当例子」这行没落到文本层 ⇒ 一并受检（不豁免本门自身，免得豁免成为
#   「门看不见自己」的洞）。
total_files=${#SRCS[@]}
bad=0; badsec=0
declare -A SEEN   # token -> 1，用于收尾聚合
declare -A SEENSEC   # §NNN -> 1
# ★两趟 grep 都**把整份 SRCS 一次喂完**（`-H` 让 grep 自己带文件名前缀），而不是
#   「每份文件 fork 一次 grep」：上一版 1151 份 = 1151 次 fork，实测 sys 时间 57 秒、
#   整门 **89.5 秒**，越过 60 秒上限（rc=124）。改两趟后实测 <2 秒。
#   ★`scanned` 的语义仍是「喂给判据的文件数」：两趟都喂整份名单 ⇒ 它就是 total_files。
#      （逐文件计数正是上一版 fork 的来源，不是判据的一部分。）
scanned=$total_files

# ---- ① `§NNN` 越界：只喂含 `§数字` 的行，仍然走**与自检共用**的 sec_bad_line（§62）----
#   `-nH` 的行首是 `文件:行号:`；文件名不含 `:`（Windows 非法字符），正文里的 `:`
#   由 `${rest#*:}` 只切第一个冒号来保住。
while IFS= read -r line; do
    [ -n "$line" ] || continue
    f=${line%%:*}
    rest=${line#*:}
    lineno=${rest%%:*}
    sec_bad_line "${rest#*:}"
    for sn in "${SEC_HITS[@]:-}"; do
        [ -n "$sn" ] || continue
        echo "XREF-SEC $f:$lineno 引用不存在的 bug.md 节号 §$sn（现存最大 §$MAXSEC）⇒ 要么写错，要么那是**归档区行号**，请写「归档区 $sn 行」"
        SEENSEC["§$sn"]=1
        badsec=$((badsec + 1))
    done
done < <(grep -nHE '§[[:digit:]]' "${SRCS[@]}" 2>/dev/null)

# ---- ② 未定义缺口名：`-o` 让每个 `T-…` 记号单独一行，`allowed`/`in_extra` 是纯 bash 判据 ----
while IFS= read -r line; do
    [ -n "$line" ] || continue
    f=${line%%:*}
    rest=${line#*:}
    lineno=${rest%%:*}
    tok=${rest#*:}
    if ! allowed "$tok" && ! in_extra "$tok"; then
        echo "XREF-FAIL $f:$lineno 引用未定义的缺口名 $tok"
        SEEN["$tok"]=1
        bad=$((bad + 1))
    fi
done < <(grep -nHoE '\bT-[A-Z][A-Z0-9]*(-[A-Z0-9]+)*' "${SRCS[@]}" 2>/dev/null)

# ---- 心跳（stderr，stdout 不加行；分片照 cross_shard 的口径：这里单趟扫文件，无需分片）----
# ★② 的**读数**单独再数一遍：上面只数**越界**的，这里要的是「一共多少处」，
#   因为注释里抄这个数会烂（§118 那一族）⇒ 让它每次由门自己印出来。
sec_refs=$(grep -ohE '§[[:digit:]]+' "${SRCS[@]}" 2>/dev/null | wc -l)
sec_files=$(grep -olE '§[[:digit:]]+' "${SRCS[@]}" 2>/dev/null | wc -l)
echo "进度 $scanned/$total_files 文件已扫" >&2

echo "============================="
if [ "$total_files" -eq 0 ] || [ "$scanned" -eq 0 ]; then
    echo "缺口名交叉引用: **未处理任何文件**（scanned=0）—— 这不是通过" >&2
    echo "RESULT: FAIL"; exit 1
fi
nuniq=${#SEEN[@]}
nsecuniq=${#SEENSEC[@]}
echo "缺口名交叉引用: defined=${#IDS[@]} files=$scanned 未定义引用=$bad（去重名 $nuniq）"
echo "节号上界: max(## §)=§${MAXSEC}；§数字 引用=$sec_refs 处 / $sec_files 件；越界=$badsec（去重 $nsecuniq 个）"
if [ "$bad" -eq 0 ] && [ "$badsec" -eq 0 ]; then echo "RESULT: PASS"; exit 0; fi
for t in "${!SEEN[@]}"; do echo "  ↳ 未定义名: $t"; done
for t in "${!SEENSEC[@]}"; do echo "  ↳ 越界节号: $t"; done
echo "RESULT: FAIL"; exit 1

