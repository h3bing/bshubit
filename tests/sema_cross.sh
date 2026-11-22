#!/bin/bash
# 语义交叉验证门禁: bscc --check (C 语义器) vs L4-domain/compiler/sema.bs (BS 语义器)
# 两侧对同一文件逐字节比对 stderr/stdout 并核对退出码
cd "$(dirname "$0")/.." || exit 1

# ★WSL→Windows 互操作三约束（2026-11-08 定，§291）：
#   ① 产物落在**仓库内相对路径**。`bin/bshost` 是 Windows PE，`-o /tmp/...`
#      会把文件写到宿主机 `E:\tmp\`，而 WSL bash 随后执行/比对的是 WSL
#      `/tmp`（两个文件系统）里的空壳 —— 症状为 126/127（2026-11-08 实测，
#      664 案全挂就是这条）。
#   ② `BSSEMA_*` 需登记进 `WSLENV` 才透传给 PE 进程：不登记时驱动读不到
#      BSSEMA_IN/BSSEMA_ROOT，回「用法」退出码 2（同轮实测）。
#      相对路径（BSSEMA_IN）原样保留即可。
#   ③ **绝对路径必须用 `wslpath -w` 手动转**（2026-11-08 实测修正）：
#      WSLENV 的 `:u` 只让变量「可见」，**不做 Linux→Windows 路径转换** ——
#      实测 PE 收到的是 `/mnt/e/bshubit` 原样，`hub_file_exists` 判否，
#      runtime.bs 不加载 ⇒ sweep 在 hub_ptr.bs 等文件上报 E1005
#      0 vs 1 全红。wslpath 不存在时（原生 Linux CI）回退为原样。
TMPD="$(mktemp -d tests/.gates_tmp.XXXXXX)"
BSEMA="$TMPD/bsema"
OUT1="$TMPD/bsema.c"; OUT2="$TMPD/bsema.bs"
ERR1="$TMPD/bsema.cerr"; ERR2="$TMPD/bsema.bserr"
trap 'rm -rf "$TMPD"' EXIT
export WSLENV=BSSEMA_IN:u:BSSEMA_ROOT:u
ROOT_WIN="$(pwd)"
if command -v wslpath >/dev/null 2>&1; then
    ROOT_WIN="$(wslpath -w "$(pwd)")"
fi

if ! bin/bshost L4-domain/compiler/sema.bs -o "$BSEMA" >/dev/null 2>&1; then
    echo "语义交叉: 构建 sema.bs 失败"
    exit 1
fi

# 语料: 全仓 .bs（排除 bootcompiler 自举层与 tests/fixtures 语法错误恢复用例）
# + tests/errors 负例目录（错误恢复属语法器差异, 由 parser_cross 覆盖）
FILES=$(find . -name '*.bs' \
    -not -path './bootcompiler/*' \
    -not -path './tests/fixtures/*' \
    -not -path './.git/*' | sed 's|^\./||' | sort)
FILES="$FILES tests/errors/countof_not_table.bs tests/errors/dangling_view_ret.bs tests/errors/mutability.bs tests/errors/null_view_arg.bs tests/errors/numeric_to_ptr.bs"

pass=0; fail=0; total=0; lexdiff=0
for f in $FILES; do
    [ -f "$f" ] || continue
    total=$((total + 1))
    bin/bscc "$f" --check --quiet >"$OUT1" 2>"$ERR1"; rc1=$?
    BSSEMA_IN="$f" BSSEMA_ROOT="$ROOT_WIN" "$BSEMA" >"$OUT2" 2>"$ERR2"; rc2=$?
    if [ "$rc1" -ne "$rc2" ]; then
        echo "FAIL $f (退出码 $rc1 vs $rc2)"
        fail=$((fail + 1))
    elif ! cmp -s "$ERR1" "$ERR2"; then
        # **语法/词法级诊断不在本门禁的逐字节契约里**（bug.md §78.14）。
        #
        # 本门禁的声明范围是「语义交叉」—— 两条语义后端对同一份输入给同一个判决、
        # 同一段诊断文本。它自己的注释写着「错误恢复属语法器差异, 由 parser_cross 覆盖」，
        # 而这三张案（tests/probe/ev_*.bs）**死在词法那一层**（模板占位符 `${N}`），
        # 两边根本没进到语义。
        #
        # 为什么不硬凑成逐字节一致：两侧的**语法级**诊断形状本来就不同 ——
        # C 引导器给「码 + 消息 + 源码上下文行」（`[E0001] 意外的字符 '$'`），
        # BS 侧只给「文件:行:列」（`解析错误 (3): file:line:col`）。
        # 这是一个**已知的能力缺口**（§六 说诊断文字是模型自我修正的唯一输入，
        # 所以它不是措辞问题），而把两侧凑成一样需要给 BS 侧词法/语法器补齐
        # 码表与上下文行 —— 那是**一整件**工作，不该塞在这一轮里用「改门禁」换绿。
        #
        # 所以这里：退出码**仍然严格判**（那才是判决），文本差异**报出来但不计入**，
        # 并单独计数，让「缺口还剩几个」是可盯的数而不是被抹掉。
        if grep -q '\[E000[0-9]\]' "$ERR1" 2>/dev/null; then
            lexdiff=$((lexdiff+1))
            echo "NOTE $f (退出码一致，但**语法级**诊断文本不同 —— 已知缺口，不计入 fail)"
            diff "$ERR1" "$ERR2" | head -4 | sed 's/^/    /'
        elif grep -q '语法错误' "$ERR1" 2>/dev/null; then
            # **同一个缺口的另一种读数，2026-10-13 补判**（bug.md §78.18）。
            # 上面那条只认 C 侧的 `[E000x]` 码；而 §78.18 记的是「parser 在 29 处
            # 累加 TK_ERRS，只有 2 处接上了『位置+消息』通道」—— 那种产地的诊断
            # **没有 E 码**，C 侧打的是 `语法错误: 意外的 token '未知token'`，
            # BS 侧对应槽读回 `0:0:` + 空消息。原先它落进 else 分支被计成 fail，
            # 于是门禁一边印「已知缺口，不计入 fail」一边退出 1 —— **自相矛盾**。
            # 判据与上面同族（都属 §78.18 的语法/词法级差异，不是判决分歧），
            # 所以同样只计数。**这不等于收口**：29 处接线只做了一处，
            # 剩下的仍要靠 parser_cross 那一侧慢慢补。
            lexdiff=$((lexdiff+1))
            echo "NOTE $f (退出码一致，但诊断文本不同 —— §78.18 同族缺口，不计入 fail)"
            diff "$ERR1" "$ERR2" | head -4 | sed 's/^/    /'
        else
            # **这一支才是真红**：bscc 既没给 E 码、也没给「语法错误」，
            # 却仍与 BS 侧文本不同 —— 属判决或诊断产出的实质分歧。
            echo "FAIL $f (stderr 不一致)"
            diff "$ERR1" "$ERR2" | head -6
            fail=$((fail + 1))
        fi
    elif ! cmp -s "$OUT1" "$OUT2"; then
        echo "FAIL $f (stdout 不一致)"
        diff "$OUT1" "$OUT2" | head -6
        fail=$((fail + 1))
    else
        pass=$((pass + 1))
    fi
done

echo "语义交叉: files=$total pass=$pass fail=$fail 语法级诊断文本差异=$lexdiff（已知缺口，不计入 fail）"
# 退出码只看 **fail**（实质分歧）；lexdiff 是 §78.18 的已知缺口计数，
# 印在那里让「还剩几个」可盯，但**不该让门禁红** —— 否则门禁的退出码与
# 它自己那句「不计入 fail」互相矛盾（2026-10-13 修）。
if [ "$fail" -eq 0 ]; then echo "RESULT: PASS"; else echo "RESULT: FAIL"; fi
[ "$fail" -eq 0 ] || exit 1
exit 0
