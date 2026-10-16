#!/usr/bin/env bash
# ================================================================
# 一键门禁：把「确定性」那几道依次跑完，最后给一个总红绿。
#
# **它只管能自判红绿的几道** —— `run.sh`（金标回归，245 案、每案最长
# 240s，见该文件头部为何是 240 而不是早先写的 120）**故意不在这里**：把半小时的回归塞进「一键」会让日常改一行代码
# 也等半天，那就没人跑了。回归仍由 `tests/run.sh` 单独跑（提交前必跑）。
#
# 覆盖的**八道**（这张表与下面的 GATES 数组必须一致 —— 清单与实现对不上，
# 是本仓 §118 那一族的又一格）：
#   scan.sh                 文件级静态扫描（import 解析/幻影 API/换行参数表）
#   bshost_fixed_point.sh   自举定点：产物 C ≡ bscc 产物 C、重建件冒烟
#   lexer_cross.sh          词法交叉：BS 与 bscc 两侧 token 流逐字节相同
#   parser_cross.sh         语法交叉：IR 序列化确定性
#   sema_cross.sh           语义交叉：诊断文本差分
#   bshost_failmodes.sh     失败路径：崩溃 vs 拒绝
#   l123_consumers.sh       L1-L3 消费者：收敛计划逐条给结论
#   runtime_sync.sh         运行时声明同步：runtime.bs 的每个 extern fn 都要有 C 定义
# 
# 每道末尾都印 `RESULT: PASS` / `RESULT: FAIL`，这里汇总成总红绿；
# 退出码 0 = 全绿，1 = 至少一道红。
#
# 为什么需要它：这六道此前**各自为政、输出形状不一**，没有一处能一眼看出
# 「今天全绿了吗」。0.3 之前更糟 —— 定点那道只印 `ok=5 fail=0` 一行，
# 要人自己读。现在每道自己判、这里只汇总。
#
# 用法： bash tests/all_gates.sh          # 默认六道
#        bash tests/all_gates.sh --full   # 追加三道全语料差分（改编译器后必跑）
# ================================================================
set -u

cd "$(dirname "$0")/.." || exit 1

# 默认八道：都是「自判红绿且相对快」的。
# 2026-10-15 加 `runtime_sync.sh`（bug.md §207）：`bootcompiler/runtime.bs` 是
# **编译器自动导入**的运行时声明源，头注释与 `compiler.c:3691` 都写着它与
# `bscc_runtime.h`「一一对应」—— 而那句话**此前没有任何东西在验**。
# 本轮据此查出并删掉一条**幻觉 API**（`hub_isxdigit`：有声明、无 C 定义、无人用）。
GATES=(
  "scan.sh:文件静态扫描"
  "bshost_fixed_point.sh:自举定点"
  "lexer_cross.sh:词法交叉"
  "parser_cross.sh:语法交叉"
  "sema_cross.sh:语义交叉"
  "bshost_failmodes.sh:失败路径"
  "l123_consumers.sh:L1-L3 消费者"
  "runtime_sync.sh:运行时声明同步"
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
echo "$bad / ${#GATES[@]} 道门禁失败 —— 详见上方各道的输出"
echo "RESULT: FAIL"
exit 1
