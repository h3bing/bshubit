#!/usr/bin/env bash
# ================================================================
# @title: 语法面基线门禁 — 关键字表（C 引导器 / BS 自举 / 基线三方对表）
# @description:
#   规范 §1.1/附录 G 承诺「关键字固定 20 个、非必要不增加语法特性」。
#   此前没有任何门禁钉住它：新增一个关键字只需改两侧词法表，而
#   lexer_cross 只在「有新用例用到它」时才看得见，规范文本可以继续写 20。
#   本门禁把三方钉在一起：
#     ① bootcompiler/compiler.c 的 keywords[]（C 引导器）
#     ② L4-domain/compiler/lexcore.bs 的 kw_code（BS 自举）
#     ③ tests/data/syntax_keywords.txt（基线，改它 = 一次语言面变更）
#   外加两条：
#     ④ 上下文关键字 union 不得出现在两侧保留字表里（它只在 view 体内识别，§7.6）；
#     ⑤ 规范里写死的「关键字（N 个）」必须与基线条数一致（防文档与实现漂移）。
# @usage: bash tests/syntax_surface.sh
# @complexity: small
# ================================================================
set -u
cd "$(dirname "$0")/.." || exit 1

C=bootcompiler/compiler.c
BS=L4-domain/compiler/lexcore.bs
SPEC=bootcompiler/lang_spec.md
BASE=tests/data/syntax_keywords.txt

for f in "$C" "$BS" "$SPEC" "$BASE"; do
  [ -f "$f" ] || { echo "!! 缺少 $f"; echo "RESULT: FAIL"; exit 2; }
done

# ① C 侧：keywords[] 表里形如 {"as", TOK_AS} 的条目
c_kw=$(sed -n '/static const KeywordEntry keywords\[\]/,/^};/p' "$C" \
  | grep -oE '"[a-z_]+"' | tr -d '"' | sort -u)

# ② BS 侧：kw_code() 里形如 hub_str_eq(name, "as" as Ptr) 的条目
bs_kw=$(sed -n '/^fn kw_code(/,/^    return T_IDENT/p' "$BS" \
  | grep -oE '"[a-z_]+"' | tr -d '"' | sort -u)

base_kw=$(grep -vE '^\s*(#|$)' "$BASE" | sort -u)

n_c=$(printf '%s\n' "$c_kw" | grep -c . || true)
n_bs=$(printf '%s\n' "$bs_kw" | grep -c . || true)
n_base=$(printf '%s\n' "$base_kw" | grep -c . || true)
echo "关键字面：C=$n_c / BS=$n_bs / 基线=$n_base"

fail=0
d1=$(comm -3 <(printf '%s\n' "$c_kw") <(printf '%s\n' "$bs_kw"))
if [ -n "$d1" ]; then
  echo "!! C 引导器与 BS 自举的关键字表不一致（左=C 独有，右=BS 独有）："
  printf '%s\n' "$d1" | sed 's/^/   /'
  fail=1
fi

d2=$(comm -3 <(printf '%s\n' "$base_kw") <(printf '%s\n' "$c_kw"))
if [ -n "$d2" ]; then
  echo "!! 关键字表与基线 tests/data/syntax_keywords.txt 不一致（左=基线独有，右=实现独有）："
  printf '%s\n' "$d2" | sed 's/^/   /'
  echo "   改基线 = 一次语言面变更：先回答「为什么不能用既有 20 个关键字 + 库函数表达」"
  fail=1
fi

# ④ union 是上下文关键字，不得占用保留字名额
for side in "C:$C" "BS:$BS"; do
  tag=${side%%:*}; file=${side#*:}
  if grep -q '"union"' "$file"; then
    # 只在该文件的「关键字表」区间里查（C 用 keywords[] 块，BS 用 kw_code 块）
    if [ "$tag" = "C" ]; then
      hit=$(sed -n '/static const KeywordEntry keywords\[\]/,/^};/p' "$C" | grep -c '"union"' || true)
    else
      hit=$(sed -n '/^fn kw_code(/,/^    return T_IDENT/p' "$BS" | grep -c '"union"' || true)
    fi
    if [ "$hit" -gt 0 ]; then
      echo "!! $tag 侧把上下文关键字 union 放进了保留字表（规范 §7.6：它不占 20 个名额）"
      fail=1
    fi
  fi
done

# ⑤ 规范里写死的「关键字（N 个）」必须与基线条数一致
spec_n=$(grep -oE '关键字（[0-9]+ 个' "$SPEC" | grep -oE '[0-9]+' | sort -u)
for n in $spec_n; do
  if [ "$n" != "$n_base" ]; then
    echo "!! 规范里写「关键字（$n 个）」而基线有 $n_base 个 —— 文档与实现漂移"
    fail=1
  fi
done

if [ "$fail" -ne 0 ]; then
  echo "RESULT: FAIL"
  exit 1
fi

# ⑥ 迁移别名 mut：生产源不得再依赖（注释/字符串里的说明不算）
if [ -f tests/tools/mut_scan.py ]; then
  if ! python3 tests/tools/mut_scan.py; then
    fail=1
  fi
else
  echo "!! 缺少 tests/tools/mut_scan.py"
  fail=1
fi

if [ "$fail" -ne 0 ]; then
  echo "RESULT: FAIL"
  exit 1
fi
echo "RESULT: PASS"
exit 0
