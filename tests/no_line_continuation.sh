#!/bin/bash
# 全树机检：**BS 表达式不能跨行**（hub.md「表达式不能跨行」一节的门禁）。
#
# 为什么值得一张门禁：这条规则踩中时的症状是 `bshost` 报
# 「编译错误 (N)」而**每条消息与位置全空**（bug.md §97）——
# 诊断指不出位置，定位只能靠二分截断文件。实测 7 处续行让定位成本远高于缺陷本身。
# 规则写在 hub.md 里靠人记，所以这里把它变成可机检的判据。
#
# 判定口径（**故意保守，宁可漏报不可误报**）：
#   · 先去掉行尾注释（`#` 到行末）与整行注释
#   · 再找「行尾是二元运算符」的行：`+ - * / && ||`
#   · **不把 `,` 算进去** —— 多行结构体字面量 / 多行实参列表以 `,` 结尾是**合法**的，
#     例如 `DocFormatOps { format: "x" as Ptr, decode: f, …,` 跨行；
#     把 `,` 算进去会把这批正常代码全部误报，那样的门禁第一次跑就会被关掉。
#   · 字符串字面量里含运算符的情形不判（判不准的东西不进门禁）。
cd "$(dirname "$0")/.." || exit 1
R="$(pwd)"

# 去掉注释：'#' 到行末。BS 没有字符串内的 '#' 转义约定，
# 而含 '#' 的行如果只是字面量里的井号，误判代价是「门禁红了但人看不出为什么」——
# 所以这里**只对明显是注释的部分动手**：行首空白后第一个非空白字符是 '#' 的整行，
# 以及行内出现 `  #`（两空格或更多空白后）之后的部分。
# §340：BS 的行注释是 `//`（不只 `#`）——ssh 族注释风格 `// ---- x ----`
# 尾字符是 `-`，不剥会被误判成续行。剥行首 `//` 与「空格后 `//` 到行尾」
#（URL 的 `//` 前是非空白字符，不受影响）。
#
# ★实现层（2026-11-22）：旧版是**每份文件 fork 一对 sed|grep**（695 份 = 1390 次
#   fork），实测 64 秒，被 60 秒上限杀掉（rc=124）。改成**单趟 gawk**：剥注释与
#   行尾运算符判据在同一个进程里做完，fork 数从 2N 降到 1。
#   ★判据没有改宽/改窄：同一趟对全语料（含 `tests/data/parser_diag/` 里故意写坏
#     的夹具、CRLF 行尾、行内注释、整行注释、字符串里以运算符收尾）与旧管线
#     **逐字节对表**完全相同（diff 空）—— 不是「重写了一个看起来对的」。
#   `strip()` 保留为**对表基准**（取证用），主判不再走它。
strip() {
  sed -e 's/^[[:space:]]*#.*$//' -e 's/[[:space:]]\{2,\}#.*$//' \
      -e 's/^[[:space:]]*\/\/.*$//' -e 's/[[:space:]]\/\/.*$//' "$1"
}

# 单趟判据：与 strip() 的四条规则 + 行尾运算符判据逐条对齐（见上面对表说明）。
# 输出：`FAIL <file>` 后跟最多 4 条 `      <lineno>:<剥注释后的行>`，与旧版同格式。
nlc_scan() {
  awk '
    FILENAME != _prev { inblk = 0; _prev = FILENAME }   # ★每份文件重置块注释状态：否则某份未闭合的 `/*` 会把后面所有文件都吞进注释里
    {
      line = $0
      if (line ~ /^[[:space:]]*#/) next
      if (line ~ /^[[:space:]]*\/\//) next
      # ★2026-11-22（bug.md §399）：块注释也要剥。`/* … */` 的收尾行以 `*/`
      #   结尾，`/` 正是本判据的运算符之一 ⇒ 每一处块注释的收尾行都是一次误报。
      #   实测本轮两处新加的块注释（`hub_host.bs` / `hub_process.bs`）让本道
      #   第一次红，而红的**不是代码**，是判据没剥块注释。
      #   状态机跨行：`inblk` 在 BEGIN 里初始化，行序处理天然跨行。
      out = ""; i = 1; n = length(line)
      while (i <= n) {
        if (inblk) {
          if (substr(line, i, 2) == "*/") { inblk = 0; i = i + 2 } else { i = i + 1 }
        } else {
          if (substr(line, i, 2) == "/*") { inblk = 1; i = i + 2 } else { out = out substr(line, i, 1); i = i + 1 }
        }
      }
      line = out
      sub(/[[:space:]][[:space:]]+#.*$/, "", line)
      sub(/[[:space:]]\/\/.*$/, "", line)
      if (line ~ /(\+|\-|\*|\/|&&|\|\|)[[:space:]]*$/) {
        if (!(FILENAME in seen)) { print "FAIL " FILENAME; seen[FILENAME] = 0 }
        if (seen[FILENAME] < 4) { printf "      %d:%s\n", FNR, line; seen[FILENAME]++ }
      }
    }
  ' "$@"
}

bad=0
files=0
# 关键是**行尾**是运算符（`…operator[[:space:]]*$`）。
# 第一版写成 `grep -E '[+*/]|&&|\|\|[[:space:]]*$'` —— 那个交替的绑定是错的，
# `+*/` 变成「任意位置出现其中之一」，于是**每一行 import 都被报**（路径里有 `/`），
# 444 个文件全红。门禁第一次跑就全红、且理由一眼看不出，等于没有门禁。
# 判据本身必须先在自己身上验一遍：**先拿已知干净的文件跑，确认它不响**。
# ★`tests/data/` **必须排除**（bug.md §291）：那底下是**故意写坏**的输入夹具
#   （`parser_diag/` 一族：`let x: I32 = 1 +` 这种），它们**正是**「跨行续行」的
#   形状 —— 门禁扫它们就永远红，而红的不是「仓里有代码违规」，是「门禁自己不认识
#   夹具目录」。一条长期红着的门禁等于没有门禁：它只能靠「已知它红着」来读，
#   于是新增的真违规混在假红里看不见。夹具的**内容**由各自的案判，不归这条管。
# ★脚手架/草稿目录同样排除（2026-11-22）：`tmp/`（1115 份，含一份完整的旧检出
#   `tmp/head_wt/`）、`.temp/`、`out/` —— 旧检出的副本里是**旧版源码**，
#   扫它等于给「历史版本」判违规。
mapfile -t NLC_FILES < <(find . -name '*.bs' -not -path './attic/*' -not -path './.git/*' -not -path './tests/data/*' \
    -not -path './tmp/*' -not -path './.temp/*' -not -path './out/*' | sort)
files=${#NLC_FILES[@]}
NLC_OUT="$(mktemp)"
trap 'rm -f "$NLC_OUT"' EXIT
if [ "$files" -gt 0 ]; then
  nlc_scan "${NLC_FILES[@]}" > "$NLC_OUT"
  while IFS= read -r line; do
    case "$line" in
      "FAIL "*) bad=$((bad + 1)) ;;
    esac
    printf '%s\n' "$line"
  done < "$NLC_OUT"
fi

echo "============================================"
# ★空集护栏 + 判决行（§297）：这道门此前**不印** `RESULT:` 行，而 `all_gates` 的判定式是
#   「rc==0 且没有 `RESULT: FAIL`」⇒ 「一句不说」与「说了绿」在它眼里是同一件事。
#   同一句 `all_gates.sh:41` 的注释自己写着「每道末尾都印 `RESULT: PASS` / `RESULT: FAIL`」——
#   ★那句话在本轮之前对 `scan.sh` 与这道门都是假的。
if [ "$files" -eq 0 ]; then
  echo "no_line_continuation: **未处理任何文件**（files=0）—— 这不是通过" >&2
  echo "RESULT: FAIL"
  exit 1
fi
if [ "$bad" -eq 0 ]; then
  echo "no_line_continuation: 扫 $files 个 .bs，跨行续行 0 处 (PASS)"
  echo "RESULT: PASS"
  exit 0
fi
echo "no_line_continuation: $bad 个文件含跨行续行 —— 改法是拆中间 let（hub.md 那一节）"
echo "RESULT: FAIL"
exit 1
