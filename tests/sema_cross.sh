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
TMPD="$(# ★2026-11-23（bug.md §412）：临时目录建在**仓库树内**是刻意的 ——
# bash 侧与 PE 侧必须看到同一个目录（`-o /tmp/...` 会落到 E:\tmp）。
# 但 `timeout` 杀进程时 EXIT trap 未必跑得成 ⇒ 被杀的那一遍会留下残壳，
# 而 `find . -name '*.bs'` 会把它当语料扫（实测 bshost_cross 语料里出现
# `tests/.gates_tmp.JdWB46/bsema.bs`）。⇒ 启动时先清旧残壳。
rm -rf tests/.gates_tmp.* 2>/dev/null || true
mktemp -d tests/.gates_tmp.XXXXXX)"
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
# ★脚手架/草稿目录一并排除（2026-11-22）：`tmp/`（1115 份，含一份完整的旧检出
#   `tmp/head_wt/`）、`.temp/`（50 份，门禁自己的 mktemp 落点）、`out/`（5 份）
#   都不是源件 —— 实测它们占掉全语料的 57%，把本道从 ~500 秒抬到 1470 秒上限
#   被杀（rc=124），更糟的是 `.temp/bsparse.*.bs` 这类**别的门落下的残壳**会
#   让两侧诊断不一致而假红（残壳是 AST dump 文本，根本不是 BS 源）。
#   同一句 glob 在 codegen_cross / bshost_cross 也各有一份（§62 的债）。
FILES=$(find . -name '*.bs' \
    -not -path './bootcompiler/*' \
    -not -path './tests/fixtures/*' \
    -not -path './.git/*' \
    -not -path './tmp/*' \
    -not -path './.temp/*' \
    -not -path './out/*' | sed 's|^\./||' | sort)
FILES="$FILES tests/errors/countof_not_table.bs tests/errors/dangling_view_ret.bs tests/errors/mutability.bs tests/errors/null_view_arg.bs tests/errors/numeric_to_ptr.bs"

pass=0; fail=0; total=0
# ★显式追加的那五份负例是**手写的契约**，不在 `find` 的排除项里、也不该被 `[ -f ] || continue`
#   静默吞掉（§297：`lexer_cross` / `parser_cross` 就是被这一句吞掉了三份而照旧绿）。
#   缺一份 ⇒ 直接判红。（glob 那一半仍允许 continue：那是不可能发生的形状，不是契约。）
for negf in tests/errors/countof_not_table.bs tests/errors/dangling_view_ret.bs tests/errors/mutability.bs tests/errors/null_view_arg.bs tests/errors/numeric_to_ptr.bs; do
    [ -f "$negf" ] || { echo "FAIL 显式追加的负例不存在: $negf"; fail=$((fail + 1)); }
done
# ---- 心跳 / 分片（§290 那一格 `T-TOOL-FULLDIFF` 的同款；★本轮补给它的原因：
#      它是默认集里**最长的一道**，§295 实测 512 秒，而它此前既没有进度行、
#      也没有 `CROSS_SHARD` —— 中途被中断时「在推进」与「卡死」不可分）----
#   ★stderr 印进度，stdout 一行不加（那道门的收尾行是给人读的）。
#   ★这条规则现在存在于**三个脚本**里（`codegen_cross` / `bshost_cross` / 本文件），
#     §62「一条规则不许写三处」对它成立 —— 该抽成一份被 source 的 helper 并自带自检，
#     本轮**没有**动那两道已经验证过的门去冒这个险，只把债记在这里与 bug.md §297。
PROGRESS_EVERY=${PROGRESS_EVERY:-100}
# ★分片的解析/校验/取片抽成一份（§300：这道门本来就是四份里**唯一在循环外验片号**的那份，
#   现在四份统一到这份**校验形状更好**的 helper 上 —— §297/这里那条「该抽成一份被 source 的
#   helper 并自带自检」的债，本轮还了一半，★自检那一半见未做）
SHARD_NAME="语义交叉"
. "$(dirname "$0")/lib/cross_shard.sh"
NALL=$(printf '%s\n' $FILES | sort -u | grep -c .)
_idx=0
for f in $FILES; do
    _idx=$((_idx + 1)); _shard_take || continue
    [ -f "$f" ] || continue
    total=$((total + 1))
    bin/bscc "$f" --check --quiet >"$OUT1" 2>"$ERR1"; rc1=$?
    BSSEMA_IN="$f" BSSEMA_ROOT="$ROOT_WIN" "$BSEMA" >"$OUT2" 2>"$ERR2"; rc2=$?
    if [ "$rc1" -ne "$rc2" ]; then
        echo "FAIL $f (退出码 $rc1 vs $rc2)"
        fail=$((fail + 1))
    elif ! cmp -s "$ERR1" "$ERR2"; then
        # ★这里**原先**有一条「语法/词法级诊断文本差异不计入 fail」的豁免（§78.14 /
        #   §78.18 当年为了让门能绿加的，收尾单列一格 `语法级诊断文本差异=N`）。
        #   ★2026-11-04 撤掉这条豁免，按缺口格 `T-TOOL-DIAG-XORDERSYNC`（§295）收的口
        #   （立案与两侧改动在 11-03，撤豁免与撤后的那份验证读数在 11-04）：
        #   ① 两侧语法/词法级诊断的形状本来就不同（BS 侧只给「文件:行:列」），这件事
        #      在 §294/§295 之前是真的补不了 —— 豁免当时的作用是**把缺口显式记成一个数**，
        #      而不是把门改松到看不出来；
        #   ② 撤之前实测那个计数器在 657 份语料上读到 **0**（改前 /tmp/sema_295.txt、
        #      改后 /tmp/sema_295b.txt 两读都是 `fail=0 语法级诊断文本差异=0`）⇒ 它已经是
        #      一条**从不触发**的分支，留着只会在将来某一轮把真红降格成一行 NOTE。
        #      ★撤之后重跑：`files=657 pass=657 fail=0`、`rc=0`（/tmp/sema_295c.txt）⇒ 绿。
        #   ★撤之前必须先确认计数器为 0，否则门立刻恒红（§291：恒红的门等于没有门）。
        echo "FAIL $f (stderr 不一致)"
        diff "$ERR1" "$ERR2" | head -6
        fail=$((fail + 1))
    elif ! cmp -s "$OUT1" "$OUT2"; then
        echo "FAIL $f (stdout 不一致)"
        diff "$OUT1" "$OUT2" | head -6
        fail=$((fail + 1))
    else
        pass=$((pass + 1))
    fi
    if [ "$PROGRESS_EVERY" -gt 0 ] && [ $((total % PROGRESS_EVERY)) -eq 0 ]; then
        echo "进度 $total/$NALL $f" >&2
    fi
done

# ★空集护栏（与 `codegen_cross` / `bshost_cross` / `compile_pipe_cross` 同一条）：
#   一份没比 = 这道门什么也没说，不能读成 `files=0 pass=0 fail=0` 的那种绿。
if [ "$total" -eq 0 ]; then
    echo "语义交叉: **未处理任何文件**（total=0）—— 这不是通过" >&2
    echo "RESULT: FAIL"
    exit 1
fi
echo "语义交叉: files=$total pass=$pass fail=$fail"
# 退出码只看 **fail**。原先收尾还印一格 `语法级诊断文本差异=N`（§78.18 的已知缺口计数，
# 印在那里是为了让「还剩几个」可盯），2026-11-04 随上面那条豁免一起撤 ——
# 豁免存在期间门禁的退出码与它自己那句「不计入 fail」是自相矛盾的（2026-10-13 修过一回），
# 如今二者一致：**不同就是红**。
if [ "$fail" -eq 0 ]; then echo "RESULT: PASS"; else echo "RESULT: FAIL"; fi
[ "$fail" -eq 0 ] || exit 1
exit 0
