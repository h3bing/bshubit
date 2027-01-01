#!/usr/bin/env bash
# Scan all library .bs files with the compiler --check and print per-file error counts.
set -u
BSCC=${BSCC:-bin/bshost}   # 主力编译器 bshost；BSCC=bin/bscc 可切回 C 引导器做差分
source "$(dirname "$0")/paths.sh"
cd "$(dirname "$0")/.." || exit 1
# ★清单里原先还有 `codec` 与 `protocol` 两项，而**这两个顶层目录在仓里不存在**
#   （2026-11-04 实测：`ls -d codec protocol` 均无；`git log --all --diff-filter=A -- 'codec/*'`
#   零命中，近 200 个 revision 的文件清单里 `^(codec|protocol)/` 计数 0）⇒
#   它们是重命名前的旧路径残留，配上原先那句 `[ -d "$d" ] || continue` 就是
#   **两个谁都不扫的死条目 + 一句都不吭的跳过**。⇒ 删掉，并让目录缺失变成红（见下）。
# ★L5-pipe 曾经不在默认清单里（这是一层完整目录，不是"重命名前的死条目"）。
#   它只是被 L6 的 import 闭包间接检查过：编译 L6 任一入口都会走到 compile_pipe /
#   net_pipe 等文件，可**单独改坏一个没被任何入口 import 的 L5 文件**，扫描门
#   不会变色（run.sh 里也只有 compile_pipe_drv 这一个驱动件，且缺金标被跳过）。
#   默认清单 = 全部库层，L5 必须在里面。
dirs=("$@")
if [ "${#dirs[@]}" -eq 0 ]; then
  dirs=(L1-base L2-structure L3-interaction L4-domain L5-pipe L6-app)
fi
# 显式跳过「写下但没写完」的一层（bug.md §78.17）。**跳过要有名有姓**：
# `L4-domain/network/_unimplemented/` 里那两个文件引用的一批 API 全项目不存在
# （`fe_*` 有限域算术 / `x25519_*` / `cryp_*` / `rng_crypaesencblk`），
# 没有任何模块 import 它们 —— 结构面已于 2026-10-13 搬到
# `L4-domain/network/hub_ssh_transport.bs` 并接上真 API（门禁 `ssh_transport`），
# 本目录现在只剩 X25519 及其下游（KEX / 密钥派生 / AES-GCM 通道 / userauth / channel）。
# 它们原先留在 `L4-domain/network/` 里，于是扫描基线是 `total_errors=48` ——
# **而「48」本身成了一个正常值**：判据变成「别让 48 变大」，
# 于是任何真错误只要不超过 48 就不会被看见。挪走之后基线是 **0**，
# 判据回到「一个都不许有」。
# 补齐条件见那一层的 README：**别把「13 个名字」当目标**（其中 4 个其实早就有、
# 只是叫法不同），真正欠的是 X25519 那一族；落地后还要 `--check` 干净 + **有门禁在看**。
# ★**这道门此前不可能红**（bug.md §297 实测）：脚本从头到尾没有一处按判据退出，
#   唯一的 `exit 1` 是第 5 行那句 `cd ... || exit 1`；`all_gates` 的判定式是
#   「rc==0 且没有 `RESULT: FAIL` 行」⇒ 三个独立的方向都通向绿：
#   ① `total_errors` 多大都一样（rc 恒 0）；
#   ② `dirs` 写错或整个语料目录不存在 ⇒ `files=0` 也是绿（实测 `bash tests/scan.sh nope_dir`
#      → `files=0 clean=0 total_errors=0` / rc=0）；
#   ③ **被测件根本不存在** ⇒ `out` 为空、`n=0`、每份都记 OK，读数与健康的一遍
#      **逐字相同**（实测 `BSCC=/bin/true bash tests/scan.sh` → `files=216 clean=216 total_errors=0`）。
#   ⇒ 本段之下补的三样（退出码、空集护栏、判决行）不是增强，是**让它第一次成为门禁**。
#   历史读数（`files=216 clean=216 total_errors=0`）本身没有错 —— 那些是**人读 stdout** 得到的，
#   只是这道门从来没有替任何人看过它。
[ -x "$BSCC" ] || { echo "!! 被测件不存在或不可执行: $BSCC"; echo "RESULT: FAIL"; exit 1; }
# ★**负对照**：拿一份「已知必错」的夹具问一遍编译器，它必须报出至少一条可数的诊断。
#   没有这一句，`BSCC=/bin/true`（对每份文件都不输出、退出码 0）读起来与真跑一遍
#   **逐字相同** —— 实测 §297：那样跑出来的仍是 `files=216 clean=216 total_errors=0`。
#   ⇒ 判据必须能区分「都干净」与「没人看」，这条就是那个区分。
#   夹具选 `tests/errors/mutability.bs`：两侧实测各 n=3（`bin/bshost` / `bin/bscc`，2026-11-04）。
neg=$(timeout 60 "$BSCC" tests/errors/mutability.bs --check --quiet 2>&1 | grep -cE '^  [^ ].*:[0-9]+:[0-9]+:')
if [ "$neg" -eq 0 ]; then
    # ★这里原先写的是反引号 `` `tests/errors/mutability.bs` `` —— 双引号里的反引号是
    #   **命令替换**，shell 于是真的把那份 BS 夹具当命令执行：bash 逐行读它，第 1 行
    #   `view Point:` 命中系统的 `view`（= `vim -R`）⇒ **打开交互式 vim 挂住**。
    #   2026-11-22 实测：`BSCC=/bin/true bash tests/scan.sh` 卡死在这里，`gatebite` 的
    #   `scan-fake-cc` 档因此读到 NOWALL（还以为是语料涨了）。点名路径用单引号。
    echo "!! 负对照 'tests/errors/mutability.bs' 没被诊断出任何错误（n=0）⇒ 这道门数到的「干净」不可信"
    echo "RESULT: FAIL"
    exit 1
fi
W=$(mktemp -d "$BSH_TEMP/scan.XXXXXX") || { echo "!! 无法创建临时目录"; echo "RESULT: FAIL"; exit 1; }
trap 'rm -rf "$W"' EXIT
total=0; clean=0; files=0; missdir=0
LIST="$W/list"
: > "$LIST"
for d in "${dirs[@]}"; do
  # 目录清单是**手写的契约**：少一个目录 = 少扫一层，不能静默跳过（§77.2 同一口径）
  [ -d "$d" ] || { echo "!! 语料目录不存在: $d"; missdir=$((missdir+1)); continue; }
  while IFS= read -r -d '' f; do
    case "$f" in
      */_unimplemented/*) continue ;;   # 见上面那段：显式跳过，理由在那一层的 README
    esac
    printf '%d\n%s\0' "$files" "$f" >> "$LIST"
    files=$((files+1))
  done < <(find "$d" -name '*.bs' -print0 | sort -z)
done
# 全库 1000+ 份逐个起编译器检查，串行在 Windows 上要 12 分钟以上（超 720 秒预算被杀）。
# 各文件相互独立，按 SCAN_JOBS（默认 nproc，上限 8）并行；结果按原序号落盘、收尾按序打印，
# 输出与串行逐行同序；判据/计数/退出码口径不变。
JOBS=${SCAN_JOBS:-${CROSS_JOBS:-$(nproc 2>/dev/null || echo 1)}}
case "$JOBS" in ''|*[!0-9]*|0) JOBS=1;; esac
[ "$JOBS" -gt 8 ] && JOBS=8
# 单文件 --check 超时：Windows（MSYS）实测 bs_agent.bs 单独 ≈120 秒（Linux ≈65 秒），
# 沿用 120 会把「慢」误判成「超时红」；默认按平台给，环境变量可覆盖。
case "$(uname -s)" in
  MINGW*|MSYS*|CYGWIN*) _def_fto=360 ;;
  *) _def_fto=120 ;;
esac
SCAN_FILE_TIMEOUT=${SCAN_FILE_TIMEOUT:-$_def_fto}
case "$SCAN_FILE_TIMEOUT" in ''|*[!0-9]*|0) SCAN_FILE_TIMEOUT=$_def_fto;; esac
WORK="$W/wk.sh"
cat > "$WORK" <<'SH'
#!/bin/bash
record="$1"
idx="${record%%$'\n'*}"
f="${record#*$'\n'}"
out=$(timeout "$SCAN_FILE_TIMEOUT" "$BSCC" "$f" --check --quiet 2>&1); rc=$?
n=$(printf '%s' "$out" | grep -cE '^  [^ ].*:[0-9]+:[0-9]+:')
{
if [ "$rc" -ne 0 ] && [ "$n" -eq 0 ]; then
    n=1
    printf '%-52s 退出码 %s 而无可数诊断:\n' "$f" "$rc"
    printf '%s\n' "$out" | head -4 | sed 's/^/      /'
fi
if [ "$n" -eq 0 ]; then clean=1; printf '%-52s OK\n' "$f"
else clean=0; printf '%-52s %s\n' "$f" "$n"; fi
} > "$W_DIR/out.$idx"
if [ "$n" -eq 0 ]; then printf '0 1\n' > "$W_DIR/st.$idx"
else printf '%s 0\n' "$n" > "$W_DIR/st.$idx"; fi
SH
export BSCC W_DIR="$W" SCAN_FILE_TIMEOUT
if ! xargs -0 -r -P "$JOBS" -n 1 bash "$WORK" < "$LIST" 2>/dev/null; then
    echo "文件静态扫描: **调度器失败**（xargs 非零退出）—— 这不是通过" >&2
    echo "RESULT: FAIL"
    exit 1
fi
while IFS= read -r -d '' record; do
    idx="${record%%$'\n'*}"
    f="${record#*$'\n'}"
    # ★落盘文件名用的是清单里自带的序号（0 起、逐条递增），不另设计数器 ——
    #   枚举、worker、收尾读回三处必须读同一个 idx；少一处接线就把结果串到别人头上。
    if [ -f "$W/st.$idx" ]; then
        read -r n c < "$W/st.$idx"
        [ -f "$W/out.$idx" ] && cat "$W/out.$idx"
        total=$((total+n))
        clean=$((clean+c))
    else
        printf '%-52s 并行子进程无结果（按红算）\n' "$f"
        total=$((total+1))
    fi
done < "$LIST"
echo "------------------------------"
echo "files=$files clean=$clean total_errors=$total"
# ★空集护栏（与 `codegen_cross` / `bshost_cross` / `sema_cross` 同一条规则）：
#   一份没扫 = 这道门什么也没说，不能读成绿。
if [ "$files" -eq 0 ]; then
    echo "文件静态扫描: **未处理任何文件**（files=0）—— 这不是通过" >&2
    echo "RESULT: FAIL"
    exit 1
fi
if [ "$missdir" -ne 0 ] || [ "$total" -ne 0 ] || [ "$clean" -ne "$files" ]; then
    echo "RESULT: FAIL"
    exit 1
fi
echo "RESULT: PASS"
exit 0
