#!/usr/bin/env bash
# 引导器（bin/bscc）的标识符上限闸门。
#
# ★判据形状：**不是**「超长标识符要报错」，而是「报错 + **不许静默截断**」。
#   原先 `read_ident`（compiler.c:338）用 `char buf[MAX_IDENT_LEN]`（128）**静默截断**：
#   两个只在第 128 个字符之后才分开的名字会变成**同一个符号** —— 于是
#   「读一个从未声明的名字」照样编得过，读的是**另一个变量的存储**
#   （实测旧 bscc 对本闸①那形状的程序 0 错误、rc=0，把 `_two`
#   绑到了 `_one` 的 7 上）。错的是**符号绑定**，看不见 ⇒ 只能钉死。
#   2026-11-02 改成越界即 `bscc_error`（编译失败），上限本身仍是 127 字节：
#   代码生成里符号名都是定长小缓冲（`char fnpt[512]` 等），把这个数抬到
#   lexeme 的 4096 只会把截断**挪到下游**、而下游一声不报。
#
# ★为什么这道**不进** `tests/errors.sh`：那道默认 `BSCC=bin/bshost`，而 BS 侧
#   词法器（`lexcore.bs` 的 `buf_grow`）是**按需增长、无上限**的 —— 超长标识符
#   在 bshost 那边合法（且正确），所以这个用例**只有 C 引导器会红**。
#   两侧在这条上本来就不一致，已由 `lexer_cross`/`sema_cross` 逐文件比对：
#   全库没有 >127 字节的标识符，所以两侧今天都绿；这条不一致记在
#   `plans/gap_todo.bs`（有人真写这么长的名字时它才会咬人）。
#
# 用法: bash tests/bscc_ident.sh      # 全绿退 0，任一条不成立退 1
set -u
cd "$(dirname "$0")/.." || exit 1
BSCC=${BSCC:-bin/bscc}
fail=0

# ①正向：两个只在第 128 字符后分开的名字，必须**逐处**报错并拒绝编译。
p=$(printf 'a%.0s' $(seq 1 126))
src=$(mktemp -t bscc_ident.XXXXXX.bs)
trap 'rm -f "$src"' EXIT
printf '# 超长标识符探针\nfn main() -> I32:\n    let %s_one: I32 = 7\n    return %s_two\n' \
       "$p" "$p" >"$src"
out=$("$BSCC" "$src" --check --quiet 2>&1); rc=$?
n=$(printf '%s\n' "$out" | grep -c '标识符超长')
if [ "$n" -ne 2 ]; then
  echo "FAIL 超长标识符应逐处报错（2 处），实际 $n 处"; fail=1
fi
if [ "$rc" -eq 0 ]; then
  echo "FAIL 超长标识符必须拒绝编译（rc!=0），实际 rc=0"; fail=1
fi
# ★报错里必须出现**完整**名字那一段的前缀，且不许把截断后的前缀当名字使：
#   旧诊断会把 `aaa..._` 这个不存在的名字印出来（bug.md 本轮），误导比沉默更贵。
if printf '%s\n' "$out" | grep -q "'${p}_'"; then
  echo "FAIL 诊断里出现了截断前缀当符号名 —— 说明还在静默别名"; fail=1
fi

# ②反向：真语料不许被误报。取四个覆盖各层的文件，要求 0 条「标识符超长」。
for f in core.bs L1-base/hub_ptr.bs L4-domain/compiler/lexcore.bs plans/gap_todo.bs; do
  if "$BSCC" "$f" --check --quiet 2>&1 | grep -q '标识符超长'; then
    echo "FAIL $f 被误报标识符超长"; fail=1
  fi
done

if [ "$fail" -ne 0 ]; then echo "RESULT: FAIL"; exit 1; fi
echo "RESULT: PASS"
