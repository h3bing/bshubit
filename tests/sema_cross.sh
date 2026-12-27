#!/bin/bash
# 语义交叉验证门禁: bscc --check (C 语义器) vs L4-domain/compiler/sema.bs (BS 语义器)
# 两侧对同一文件逐字节比对 stderr/stdout 并核对退出码
#
# ★并行度（bug.md §348）：CROSS_JOBS=N（默认 = nproc，上限 8；CROSS_JOBS=1 回到串行）。
#   逐文件的判据彼此独立、输出逐字节比，**并行不改变判定**；聚合按文件序号排序，
#   失败行顺序与串行一致。动机：默认集里它是最长的一道（§295 实测 512 秒、
#   本机 774 份语料单线程要跑满 1470 秒天花板），慢机器上会假红。
source "$(dirname "$0")/paths.sh"
cd "$(dirname "$0")/.." || exit 1

# ★WSL→Windows 互操作三约束（2026-11-08 定，§291）：
#   ① 产物落在**仓库内相对路径**。`bin/bshost` 是 Windows PE，`-o /tmp/...`
#      会把文件写到宿主机 `E:	mp\`，而 WSL bash 随后执行/比对的是 WSL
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
# ★2026-11-23（bug.md §412）：启动先清旧残壳 —— `timeout` 杀进程时 EXIT trap
#   未必跑得成，被杀那一遍留下的 `tests/.gates_tmp.*` 会被 `find . -name '*.bs'`
#   当语料扫（实测 bshost_cross 语料里出现 `tests/.gates_tmp.JdWB46/bsema.bs`）。
rm -rf tests/.gates_tmp.* 2>/dev/null || true
BSEMA="$(mktemp "$BSH_TEMP/bsema.XXXXXX")"
# ★并行化：每份文件的两侧输出落到**自己的**目录，互不覆盖（此前四个共享的
#   mktemp 文件在并行下会互相踩，读数就不可信）。文件名按 _idx 命名 ⇒ 聚合可排序。
WORK="$(mktemp -d "$BSH_TEMP/bsema.work.XXXXXX")"
trap 'rm -rf "$WORK"; rm -f "$BSEMA"' EXIT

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
    -not -path './attic/*' \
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

# ---- 并行度（CROSS_JOBS）----
# 判据逐文件独立 ⇒ 并行只改墙钟。非法值**直接红**（不悄悄退回 1，§300 的教训）。
JOBS=${CROSS_JOBS:-$(nproc 2>/dev/null || echo 1)}
case "$JOBS" in
    ''|*[!0-9]*|0)
        echo "语义交叉: CROSS_JOBS='$JOBS' 非法（需正整数）" >&2
        echo "RESULT: FAIL"
        exit 1 ;;
esac
[ "$JOBS" -gt 8 ] && JOBS=8
# wait -n 需要 bash >= 4.3；老 shell 上退回串行（不是静默降级：stderr 说一句）
if [ "$JOBS" -gt 1 ] && { [ "${BASH_VERSINFO[0]:-0}" -lt 4 ] || \
   { [ "${BASH_VERSINFO[0]}" -eq 4 ] && [ "${BASH_VERSINFO[1]:-0}" -lt 3 ]; }; }; then
    echo "语义交叉: bash ${BASH_VERSION} 不支持 wait -n，退回串行" >&2
    JOBS=1
fi

# 单份文件的两侧对拍：结果整份写进 $WORK/<idx>.res（首行 PASS/FAIL，失败带 diff）。
# ★下面这条「语法级诊断文本差异」的历史不能丢：它**原先**是一条不计入 fail 的豁免
#   （§78.14 / §78.18 为了让门能绿加的，收尾单列一格 `语法级诊断文本差异=N`），
#   2026-11-04 随 `T-TOOL-DIAG-XORDERSYNC`（§295）一起撤：
#   ① 两侧语法/词法级诊断的形状本来就不同（BS 侧只给「文件:行:列」），那时真补不了；
#      豁免的作用是**把缺口显式记成一个数**，而不是把门改松到看不出来；
#   ② 撤之前实测该计数器在 657 份语料上读到 **0** ⇒ 它已是一条从不触发的分支，
#      留着只会在将来把真红降格成一行 NOTE。
#   如今口径：**不同就是红**。
check_one() {
    local idx="$1" f="$2"
    local o1="$WORK/$idx.o1" o2="$WORK/$idx.o2" e1="$WORK/$idx.e1" e2="$WORK/$idx.e2"
    local rc1 rc2
    bin/bscc "$f" --check --quiet >"$o1" 2>"$e1"; rc1=$?
    BSSEMA_IN="$f" BSSEMA_ROOT="$(pwd)" "$BSEMA" >"$o2" 2>"$e2"; rc2=$?
    if [ "$rc1" -ne "$rc2" ]; then
        printf 'FAIL %s (退出码 %s vs %s)\n' "$f" "$rc1" "$rc2" >"$WORK/$idx.res"
    elif ! cmp -s "$e1" "$e2"; then
        { printf 'FAIL %s (stderr 不一致)\n' "$f"; diff "$e1" "$e2" | head -6; } >"$WORK/$idx.res"
    elif ! cmp -s "$o1" "$o2"; then
        { printf 'FAIL %s (stdout 不一致)\n' "$f"; diff "$o1" "$o2" | head -6; } >"$WORK/$idx.res"
    else
        printf 'PASS %s\n' "$f" >"$WORK/$idx.res"
    fi
    rm -f "$o1" "$o2" "$e1" "$e2"
}

running=0
declare -A F_OF
for f in $FILES; do
    _idx=$((_idx + 1)); _shard_take || continue
    [ -f "$f" ] || continue
    total=$((total + 1))
    F_OF[$_idx]="$f"
    check_one "$_idx" "$f" &
    running=$((running + 1))
    if [ "$running" -ge "$JOBS" ]; then
        wait -n 2>/dev/null || true
        running=$((running - 1))
    fi
    if [ "$PROGRESS_EVERY" -gt 0 ] && [ $((total % PROGRESS_EVERY)) -eq 0 ]; then
        echo "进度 $total/$NALL $f" >&2
    fi
done
wait

# ★OOM 隔离档（2026-12-14，全量 all_gates 实测）：单份 `bscc --check` 的峰值 RSS 实测
#   agent_budget **1,390,024 KB** / agent_ui_show **1,255,464 KB**（约 1.4 GB），而本机只有
#   3.3 GB；JOBS=nproc=4 时最坏要 5.5 GB ⇒ 2026-12-14 的 41 道全量里 OOM killer 杀掉了
#   bscc（`dmesg`：Killed process … (bscc) anon-rss:371324kB），该文件读成「退出码 137 vs 0」。
#   同一道门单跑（并行度仍是 4）PASS 1012/1012 ⇒ 那是**掷硬币式假红**，不是实现分歧。
#   处置：任何一侧 rc=137（SIGKILL）的结果，**在所有并发结束后串行重跑该文件一次**；
#   重跑仍 137 才算红。重跑份数印出来，不静默。
retried=0
for idx in $(ls "$WORK" 2>/dev/null | grep '\.res$' | sed 's/\.res$//' | sort -n); do
    grep -qE '\(退出码 ([0-9]+) vs 137\)|\(退出码 137 vs' "$WORK/$idx.res" || continue
    echo "语义交叉: 第 $idx 份被 SIGKILL（137，大概率 OOM）⇒ 串行重跑 ${F_OF[$idx]}" >&2
    check_one "$idx" "${F_OF[$idx]}"
    retried=$((retried + 1))
done
[ "$retried" -gt 0 ] && echo "语义交叉: OOM 隔离重跑 $retried 份（重跑结果已覆盖原读数）" >&2

# 聚合：按文件序号排序 ⇒ 失败行顺序与串行一致（并行不改变可读读数）。
for res in $(ls "$WORK" 2>/dev/null | grep '\.res$' | sed 's/\.res$//' | sort -n); do
    if head -1 "$WORK/$res.res" | grep -q '^PASS '; then
        pass=$((pass + 1))
    else
        cat "$WORK/$res.res"
        fail=$((fail + 1))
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
