#!/usr/bin/env bash
# ================================================================
# 一键门禁：把「确定性」那几道依次跑完，最后给一个总红绿。
#
# **它只管能自判红绿的几道** —— `run.sh`（金标回归，245 案、每案最长
# 240s，见该文件头部为何是 240 而不是早先写的 120）**故意不在这里**：把半小时的回归塞进「一键」会让日常改一行代码
# 也等半天，那就没人跑了。回归仍由 `tests/run.sh` 单独跑（提交前必跑）。
#
# 覆盖的**十五道**（这张表与下面的 GATES 数组必须一致 —— 清单与实现对不上，
# 是本仓 §118 那一族的又一格。**道数以本文件的 GATES 数组为唯一真相**，
# 别处引用这个数时以它为准，不要在文档里另立一份）：
#   scan.sh                 文件级静态扫描（import 解析/幻影 API/换行参数表）
#   bshost_fixed_point.sh   自举定点：产物 C ≡ bscc 产物 C、重建件冒烟
#   lexer_cross.sh          词法交叉：BS 与 bscc 两侧 token 流逐字节相同
#   parser_cross.sh         语法交叉：IR 序列化确定性
#   sema_cross.sh           语义交叉：诊断文本差分
#   bshost_failmodes.sh     失败路径：崩溃 vs 拒绝
#   l123_consumers.sh       L1-L3 消费者：收敛计划逐条给结论
#   runtime_sync.sh         运行时声明同步：runtime.bs 的每个 extern fn 都要有 C 定义
#   inject_base_sync.sh     注入基线同步：tests/data/*_inject_base.bs ≡ 被验对象
#   utf8_out.sh             金标输出编码：每份 tests/expected/*.out 必须能按 UTF-8 解码
#   compression_gates.sh    压缩族金标五道（deflate/gzip/zip/lz4+bzip2/bzip2 闭环，约 2 分）
#   name_uniq.sh            顶层函数重名（2026-10-31 加，bug.md §282）：同闭包内两个同名声明，遮蔽的那一对
#   inject_restore_gate.sh  注入还原自检：真跑四支代表工具，事后审计源件 ≡ 基线
#   parser_diag_gate.sh     解析器反例：必被两侧拒绝、诊断逐条相同、不许 (E码) 形状
#   view_layout_gate.sh     view 布局（§7.1）：产物 C 的布局断言 + sizeof/offset_of 探针
# 
# 每道末尾都印 `RESULT: PASS` / `RESULT: FAIL`，这里汇总成总红绿；
# 退出码 0 = 全绿，1 = 至少一道红。
#
# 为什么需要它：这些门禁此前**各自为政、输出形状不一**，没有一处能一眼看出
# 「今天全绿了吗」。0.3 之前更糟 —— 定点那道只印 `ok=5 fail=0` 一行，
# 要人自己读。现在每道自己判、这里只汇总。
#
# 用法： bash tests/all_gates.sh          # 默认十五道
#        bash tests/all_gates.sh --full   # 追加三道全语料差分（改编译器后必跑）
# ================================================================
set -u

cd "$(dirname "$0")/.." || exit 1

# 默认十五道：都是「自判红绿且相对快」的。
# 2026-10-15 加 `runtime_sync.sh`（bug.md §207）：`bootcompiler/runtime.bs` 是
# **编译器自动导入**的运行时声明源，头注释与 `compiler.c:3691` 都写着它与
# `bscc_runtime.h`「一一对应」—— 而那句话**此前没有任何东西在验**。
# 本轮据此查出并删掉一条**幻觉 API**（`hub_isxdigit`：有声明、无 C 定义、无人用）。
#
# 2026-10-30 加 `compression_gates.sh`（bug.md §277）：同一族的又一格 ——
# 压缩那五道金标案**此前只活在 run.sh 那套半小时回归里**，而本文件刻意不接 run.sh，
# 于是「改了 `hub_deflate.bs` 随手按一下一键门禁」的压缩覆盖面是**零**。
# 它约 2 分 07 秒，慢在 bzip2 编码闭环那一道（122s，`CASE_TIMEOUT` 240s 的一半）；
# 两分钟换「压缩有人看着」划得来，半小时不划得来 —— 判据与逐道耗时写在该文件头部。
# 2026-10-31 加 `name_uniq.sh`（bug.md §282）：这道闸**早就在仓里**，但只能手动跑，
# 于是本轮「新写一个 `hub_deflate_stored`」撞进 `hub_deflate.bs` 里那个同名零调用者的
# 旧函数时，`--check` 一个字没报（类型相同 ⇒ 静默取先 import 的那份），压缩门禁也照样绿
# —— 症状只剩「产出的字节与刚写的那份不符」。代价约 1 秒（扫 647 个 .bs），
# 判据是「同一 import 闭包里同名声明只能出现一次」，逐条指名到文件:行。
# 2026-11-01 加 `inject_restore_gate.sh`：`tests/tools/inject_*.py` 三十几支
# 反向注入工具**此前没有任何门禁在驱动**，只在有人想起来时手跑 —— 而它们做的
# 是「改写真实源件、跑门禁、再还原」。本仓为此栽过：`mutate_png_dims.py` 第一版
# 在 `open(...,'w')` 后、`write` 前抛 `TypeError`，把 `L4-domain/codec/image/png.bs`
# 写成 0 字节，而**那一版的还原检查也被一起跳过**，没有任何一处会报出来。
# 现在每支工具的还原写回都带读回比对自检；**但自检自己没人跑时一样是绿的**。
# 这道闸真跑四支（各覆盖一种写回形态）+ 事后审计「源件 ≡ 基线」，
# 实测 140 秒，与压缩那道同量级；四支之外的三十支仍需手跑（`--all`）。
# 2026-11-01 再加 `parser_diag_gate.sh`：`tests/data/parser_diag/` 那 25 份反例
# **全仓 0 引用**（`grep -rn parser_diag` 无命中）—— 又一条「存在但不在跑」的判据。
# 它钉的是 S8.1 那个真缺陷：`static_assert` 的非字符串 message 发布成
# `...(E0011)` **圆括号**，而 §18.2 的消费约定是「输出含 `[E` 前缀即失败」，
# 于是这条诊断在工具链眼里等于**没报错**。现在两侧都发 `[E0011]`，门禁比
# 「两侧诊断逐条相同」+「全仓不许再出现 `(E码)` 形状」。代价约 2 秒。
# 2026-11-01 再加 `view_layout_gate.sh`（release_readiness S7.1）：规范 §7.1 的
# 「view 布局字节级一致」此前只有「gen_view 逐字段补 padding」这一个实现动作撑着，
# **没有任何东西在验**。现在两层：编译期由 gen_view 在产物 C 里为每个 view 生成
# `typedef char __bsl_<View>[(sizeof(<View>) == <total>) ? 1 : -1];`（随每次
# bootstrap 走）；求值期由 `tests/data/view_layout_probe.bs` 把 sizeof/offset_of
# 逐条对一遍，**全对退出码 0**。门禁再把「产物断言里的 total」与「人按 §7.1 推的数」
# 交叉 —— 只比一边的话，编译器和探针一起错会绿。代价约 1 秒。
GATES=(
  "scan.sh:文件静态扫描"
  "bshost_fixed_point.sh:自举定点"
  "lexer_cross.sh:词法交叉"
  "parser_cross.sh:语法交叉"
  "sema_cross.sh:语义交叉"
  "bshost_failmodes.sh:失败路径"
  "l123_consumers.sh:L1-L3 消费者"
  "runtime_sync.sh:运行时声明同步"
  "inject_base_sync.sh:注入基线同步"
  "utf8_out.sh:金标输出编码"
  "compression_gates.sh:压缩族门禁"
  "name_uniq.sh:顶层函数重名"
  "inject_restore_gate.sh:注入还原自检"
  "parser_diag_gate.sh:解析器反例诊断"
  "view_layout_gate.sh:view 布局"
)

# `--full` 加三道**全语料级**差分门禁（codegen / bshost 主力 / 编译管道）。
#
# **实测代价（2026-10-14）**：`codegen_cross` 单道跑 **58 分钟仍未结束**，
# 另两道更慢 ⇒ 「必跑」那一档实际是**一两个小时**。
# **一道跑一小时的门禁，喊「必跑」等于喊「不会跑」**（bug.md §154）。
# 所以它们**保留在 `--full` 里但不进默认集**，且注释如实标注耗时 ——
# 那样至少不会有人以为随手按一下就有覆盖。
#
# 真正覆盖「改了编译器」那一档的是**默认集里的三道**：`lexer_cross` /
# `parser_cross` / `sema_cross` —— 它们逐文件比退出码 + stderr 全文 + stdout 全文，
# 足以发现「bscc 接受而 bshost 拒绝」这类分歧（2026-10-14 那轮据此判定
# 无需 `codegen_cross` 兜底，论证写在 bug.md §154）。
for a in "$@"; do
  if [ "$a" = "--full" ]; then
    GATES+=(
      "codegen_cross.sh:代码生成交叉"
      "bshost_cross.sh:主力交叉"
      "compile_pipe_cross.sh:编译管道交叉"
    )
  fi
done

# ★**自检（2026-10-15 加，bug.md §207）**：本文件头部那张「覆盖的 N 道」清单
# 与下面的 GATES 数组**必须对得上**。
#   为什么要有：加 `runtime_sync.sh` 时我**忘了改头部那张表** ——
#   头部还写着「覆盖的六道」且**根本没有列 `l123_consumers.sh`**（它早就在数组里）。
#   **清单与实现对不上，正是 §118 那一族**（「字段被读才对一半」），
#   而这张表**恰恰是给人判断覆盖面的那一份** —— 它错了，覆盖面就被讲错了。
#   代价 4 行。**别的地方也有这个毛病，本轮只堵这一处。**
#
# ★**这道自检自己也栽了一次，必须记**：第一版的模式是
#   `^#   [a-z_]*\.sh ` 与 `^  "[a-z_]*\.sh:` —— **`[a-z_]` 不含数字**，
#   于是 `l123_consumers.sh`（**名字里就有 `123`**）在**两侧同时匹配不上**：
#   头部删掉那一行，`_have` 仍然是 7、`_want` 仍然是 7 ⇒ **自检照样 PASS**。
#   **它对它自己要抓的那个 bug 完全失明** —— 而读数「7 == 7」看着还挺像在工作。
#   改法：模式补上数字 `[A-Za-z0-9_]`。**教训与 §207 的 static 分类器、
#   §205 的注入基线一脉相承：量具的静默通过比量具的报错更危险。**
_have=$(grep -c '^#   [A-Za-z0-9_]*\.sh ' "$0")
_want=$(grep -c '^  "[A-Za-z0-9_]*\.sh:' "$0")
if [ "$_have" != "$_want" ]; then
  echo "!! 头部清单列了 $_have 道，GATES 数组有 $_want 道 —— 两者对不上（§207）"
  echo "RESULT: FAIL"
  exit 1
fi

bad=0
if printf '%s\n' "$@" | grep -qx -- --full; then
  echo "=== 一键门禁（全量）：${#GATES[@]} 道 ==="
else
  echo "=== 一键门禁：${#GATES[@]} 道（加 --full 可并入三道全语料差分）==="
fi
echo

for entry in "${GATES[@]}"; do
  script="${entry%%:*}"
  label="${entry#*:}"
  printf '%-28s ' "$label"
  out="$(bash "tests/$script" 2>&1)"
  rc=$?
  res="$(printf '%s\n' "$out" | grep -c '^RESULT: PASS')"
  refail="$(printf '%s\n' "$out" | grep -c '^RESULT: FAIL')"
  if [ "$rc" -eq 0 ] && [ "$refail" -eq 0 ]; then
    echo "PASS  ($script)"
  else
    echo "FAIL  ($script, rc=$rc, RESULT行 pass=$res fail=$refail)"
    # ★把红的那道**自己的**输出贴出来：这里原先收尾写「详见上方各道的输出」,
    #   而上面什么都没有 —— out 被捕获后就丢了。「一键门禁红了」必须再手工逐道
    #   跑一遍才知道红在哪, 与 §277 门禁层「静默通过」同族: 不是判据错,
    #   是**判据拒绝说出它看见了什么**。
    #   ★第一版取「尾 25 行」, 当场量出**贴错了部位**：`inject_base_sync` 按脚本名
    #   字典序打印, DIFF/MISS 全排在头部, 尾巴是一串 OK —— **有界不等于有用**。
    #   现在按**判据自己标红的词**挑行（有界：15 行）, 挑不到才退回尾 25 行,
    #   保证「红但没有一句解释」这种形状不会再次出现。
    reason=$(printf '%s\n' "$out" | grep -E 'FAIL|DIFF|MISS|^!!' | head -n 15)
    [ -n "$reason" ] || reason=$(printf '%s\n' "$out" | tail -n 25)
    printf '%s\n' "$reason" | sed 's/^/    │ /'
    bad=$((bad + 1))
  fi
done

echo
echo "=============================="
if [ "$bad" -eq 0 ]; then
  echo "全部 ${#GATES[@]} 道门禁通过"
  echo "RESULT: PASS"
  exit 0
fi
echo "$bad / ${#GATES[@]} 道门禁失败 —— 红的那几道已把自身标红的行贴在各自行下（≤15 行, 前缀 │）"
echo "RESULT: FAIL"
exit 1
