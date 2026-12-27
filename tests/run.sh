#!/usr/bin/env bash
# Tests runner for ByteStream compiler (bshost).
# Each test: tests/cases/<name>.bs  ->  expected stdout in tests/expected/<name>.out
#   --args "..."                    ->  extra CLI args to the compiler (e.g. "--check")
#
# 2026-10-10：发现范围从 `tests/cases/` **扩到 `tests/L1/` `tests/L2/` `tests/L3/`**。
# 理由不是「顺手」，是一条硬账：`tests/L1|L2|L3/` 下 25 个单元件**只印读数、不自断言**，
# 它们的回归网**只能是金标**；而在此之前 run.sh 只扫 `tests/cases/`，于是这 25 件
# **一次也没被跑过** —— 正是 bug.md 归档区 4565 行说的「**没有考卷的层不是干净的层，只是没人去看**」，
# 同一族还有归档区 5202 行（test_text 是「休眠证人」）与归档区 9386 行（`test_tree.bs` `--check` 零诊断、
# `--run` 直接 SIGSEGV，当时无人跑所以无人知）。
# 这一层正是「把 L4-L6 往 L1-L3 数据结构上收敛」的地基，地基自己没网就不能先动上层。
# 三个目录的文件名与 `tests/cases/` 无撞名（`test_*.bs` 那一族只在 L1/L2/L3 下出现），
# 故金标仍统一放 `tests/expected/<name>.out`，下面的判据与跳过逻辑一字未改。
#
# 2026-10-15：发现范围**再扩到 `plans/`**（bug.md §205）。同一族、且更难看一档：
# `plans/gap_todo.bs` 是**缺口账本**，头注释写着「谁改了代码，`--run` 一下就知道
# 哪几项的现状读数过期了」—— 可它自己在 2026-10-14 之后**编译不过**（81 处
# view 字段类型不匹配，bscc/bshost 两侧一致），而**没有人知道**，因为
# ① `plans/` 不在 `tests/scan.sh` 的扫描目录里；② 没有任何门禁 `--run` 过它。
# **一份用来让读数诚实的账本，读数本身已经读不出来了** —— 且它在 `README` 里被引用、
# 在 `bug.md` 里被当成判据来源，于是「读它的人」拿到的是一个从未被执行过的文件。
# 扩进来之后它的定位就明确了：**金标 = 缺口清单本身**，
# 谁改了 `probe`/`gap`/`sev` 字段而没同步金标 ⇒ 立刻红 —— 这正是它自陈的那个用途。
# `plans/` 下当前只有 `gap_todo.bs` 一个 `.bs`，文件名与前三个目录无撞名。
# Usage: bash tests/run.sh [filter]
#        filter 默认是**子串**；写成 `=精确名` 则只匹配那一案。
#        为什么要加这一格（2026-10-30，bug.md §277）：`tests/compression_gates.sh`
#        要**逐道**跑压缩案并对每道单独计数，而子串匹配下
#        `zip_roundtrip` 同时命中 `gzip_roundtrip`、`bzip2_roundtrip` 同时命中
#        `lz4_bzip2_roundtrip` —— 靠子串挑一道案会把邻居一起跑掉，
#        「这道案红了吗」的读数被邻居污染（PASS=2 而不是 1）。
#        不带 `=` 的历史用法一字未改。
set -u
# 路径唯一真相：config/paths.conf（2026-12-27 裁定，见 tests/paths.sh 头部）
source "$(dirname "$0")/paths.sh"
BSCC=${BSCC:-bin/bshost}   # 主力编译器 bshost；BSCC=bin/bscc 可切回 C 引导器做差分
# 单案超时。
#
# **下面这份「真值」名单作废了，别再照它推余量。** 它记的是
# 「agent_four_verbs 24s」，据此定出「×4 = 96s，留 120s」。实测这个前提**从来就没
# 成立过**（bug.md §160）：
#
#   耗时不在编译器前端，而在 BS→C 代码生成，且**总耗时 ∝ 闭包行数²**。实测曲线
#   （--emit-c，同机）：4205 行 1s · 8532 行 5s · 13325 行 14s · 23000 行 50s ·
#   31819 行 113s —— 每行的 ms 数随规模线性上升。`--check`（前端）只要 6 秒。
#   按这条曲线，闭包 27643 行就已要 ~60 秒；而抽查 7 个历史提交，这个用例的闭包一直
#   是 72–78 文件 / 27643–31822 行。**所以 24 秒在任何被抽查的历史点上都不成立。**
#
# 当前实测最慢的几案（空载，逐个单跑）：
#   agent_four_verbs 112–116s（31819 行）· agent_ui_show 114s（31954 行，全仓最大闭包）
#   agent_ui_event / agent_ui_show / probe_av3 同档（31800+ 行）
# 余量只剩 3–7%，于是这几个案**掷硬币式地假红**。
#
# 放宽到 400s（2026-11-01，发布就绪 S5.3）：假红的代价比慢的代价大（真红会被追，
# 假红会让人怀疑门禁本身）—— 这条判断是本文件原有的，**没变**，它先后假定的真值是
# 24s → 120s → 240s，本轮到 400s。理由：最慢几案仍在 112–116s，而机器空载/满载的
# 抖动本身就能吃掉几十秒；**放宽不多花时间** —— 这些案 115s 自然结束，只有真挂死
# 才会走到 400s。
# ★**更正一处转抄错误**：`release_readiness.md` S5.3 那句「最慢案 116s，当前余量仅
# 3–7%」是 **120s 时代**的读数（116/120），被原样带进计划后又落在 240s 这一版上；
# 240s 对 116s 的余量是 **~107%**，不是 3–7%。判据不变、依据更正 ——「清单与实现
# 对不上」这一族连**计划文档里的百分数**也算（§118）。
# 这**不是**把超时放大到「等不出来」：真挂死的那一档会打印调用栈（§77.5 的读法）。
# 留 `CASE_TIMEOUT` 供 CI 按机器调整。
#
# 想让这几个案回到十几秒，杠杆在**闭包大小**（平方级）：最重的四个用例闭包里有
# svg.bs / tls_handshake.bs / hub_gfx.bs / net_pipe.bs（net_pipe 一口气 import 了
# 15 个协议模块），一个只断言四动词的测试要编 3 万行。拆它是独立一项，本文件只记账。
CASE_TIMEOUT=${CASE_TIMEOUT:-400}
# ★运行时平台探针（2026-11-14，bug.md §291）：金标按「**被测运行时**」的平台走，
# 不按 shell 的 uname 走 —— 本机 bash 是 WSL 的（uname=Linux），而被测产物是 Windows
# PE（proc_capture_win / cmd 语义），两类平台语义差异案（如 proc_capture 的
# timeout/ulimit）在 Windows 上有独立的行为真相。探针印 hub_platform()
# （"windows"/"unix"，tests/data/platform_probe.bs）；某案存在
# tests/expected/<案>.<平台>.out 时优先于默认 <案>.out。unix 恒走默认，
# Linux CI 路径零变化；探针本身失败（空串）也按 unix 处理，不让量具把回归网打穿。
PLATFORM=$(timeout 120 "$BSCC" tests/data/platform_probe.bs --run --quiet 2>/dev/null)
[ "$PLATFORM" != "windows" ] && PLATFORM="unix"
# 单案输出的临时文件（§161 的替代物，见下面 actual= 那段）
RUN_TMP=$(mktemp "$BSH_TEMP/bsrun_out.XXXXXX") || exit 1
trap 'rm -f "$RUN_TMP"; exit 130' INT TERM
trap 'rm -f "$RUN_TMP"' EXIT
cd "$(dirname "$0")/.." || exit 1
# ★进程组级超时（2026-12-14，D-13 的活体复现）：裸 `timeout` 只杀直接子进程，而
#   `bshost --run` 会 fork 出编译/运行孙进程；实测见过一个 `bshost tests/cases/redis_tls.bs`
#   被 PPID 1 收养后继续存活。helper 用 setsid 起独立组、超时对整组 TERM→KILL、退出码归一成 124
#   （与 run.sh 原有的 124=超时 判据同语义）；无 setsid 的平台退回 plain timeout。
#   合成挂死实测：`cross_pg_timeout 2 sh -c 'sleep 31 & wait'` → rc=124 / 3 秒 / 无残留。
. tests/lib/cross_timeouts.sh
# ★2026-11-23（bug.md §410）：TEMP/TMP 必须指向**工作区**，否则
# `bscc_w_path`（`bootcompiler/bscc_runtime.h`）把 `/tmp/...` 映射成
# `%TEMP%\...`，而本机安全策略只放行工作区写（§405）⇒ 每个写 /tmp 的案假红。
# 实测：漏这一行时全量回归一次 **10 条假红**（forwhile_nocrash / proc_capture /
# agent_* 的 `compiles=0` / doc_full_flow 与 ml_dense_sparse 的 exit 139 全是它），
# 同一份代码补上后 SCOPE=313 PASS=265 FAIL=0。
# ★为什么 export 本身**不能删**（2026-12-27 裁定，§410 的补充）：
# 原生 PE 子进程（bscc/bshost/MinGW gcc）在 Windows 上只能经环境变量拿临时目录
#（GetTempPath 只读 TEMP/TMP/TMPDIR），而 bscc_runtime.h 又把 BS 程序的 `/tmp/...`
# 写映射成 `%TEMP%\...`（§410）；本地安全策略只放行工作区写（§405）。
# ⇒ export 必须留着，但**值**一律来自 config/paths.conf（tests/paths.sh 的
# BSH_TEMP / BSH_TEMP_WIN），不再各入口自己 pwd 拼目录、不再看环境原值。
case "$(uname -s)" in
  MINGW*|MSYS*|CYGWIN*)
    export TEMP="$BSH_TEMP_WIN" TMP="$BSH_TEMP_WIN" TMPDIR="$BSH_TEMP_WIN"
    ;;
  *)
    export TEMP="$BSH_TEMP" TMP="$BSH_TEMP" TMPDIR="$BSH_TEMP"
    ;;
esac
PASS=0; FAIL=0; FAILED=(); SKIPPED=(); SCOPE=0
filter="${1:-}"
exact=""
if [ "${filter:0:1}" = "=" ]; then exact=1; filter="${filter:1}"; fi
for src in tests/cases/*.bs tests/L1/*.bs tests/L2/*.bs tests/L3/*.bs plans/*.bs; do
  name=$(basename "$src" .bs)
  if [ -n "$filter" ]; then
    if [ -n "$exact" ]; then
      if [ "$name" != "$filter" ]; then continue; fi
    elif [[ "$name" != *"$filter"* ]]; then
      continue
    fi
  fi
  expected="tests/expected/$name.out"
  # 平台金标回落（§291）：仅当探针判出非 unix 且对应后缀的金标真实在册时才换。
  # 判据自检：换错名（平台金标存在但内容是 unix 的复制品）会在下一步比对里自己红。
  if [ "$PLATFORM" != "unix" ] && [ -f "tests/expected/$name.$PLATFORM.out" ]; then
    expected="tests/expected/$name.$PLATFORM.out"
  fi
  SCOPE=$((SCOPE+1))
  # —— 平台边界（§291）：这些卷的**对面**是本仓之外的东西，而它们在 Windows 上起不来 ——
  #    不是「实现坏了」，也不是「本机缺个包」，是**平台根本没有那个东西**：
  #    · 13 个 TLS/网络卷用 `proc_run("openssl s_server …")` 起对面。proc_run 在 Windows
  #      上走 cmd（/bin/sh 不存在），`mkdir -p`、`/tmp/...`、openssl 的 s_server 全都不成立；
  #      它们跑起来的表现不是红，而是**挂死**（对面没起来，客户端在 accept/recv 上等到超时）。
  #    · ssh_transport 要 python3 起的 ssh 服务端（同一个原因）。
  #    · symlink_fence 要 `ln -s` 造符号链接；Windows 建符号链接要管理员/开发者模式，
  #      建不出来时「越界文件被拦住」那几格会变成「普通文件写得进去」—— 判的不是围栏，是权限。
  #    舍取说清：这些卷在 Linux 上照跑（它们的金标就是 Linux 的读数），**Windows 上的
  #    TLS 字节层由 tls_handshake / tls_record / tls_entropy / tls_flight / crypto_* 说话**，
  #    那几张不依赖外部服务端，本轮已在 Windows 上全绿。跳过是**明说的**（逐个点名），
  #    不并进「欠金标」那一档（§100：把跳过理由加回来吞读数，正是那一笔账）。
  if [ "$PLATFORM" != "unix" ]; then
    case "$name" in
      tls_net_con|ftp_tls|imap_tls|jsonrpc_tls|mqtt_tls|mqtt_read|net_pipe_tls|net_pipe_sendrecv|net_pipe_implicit_tls|pop3_tls|redis_tls|smtp_tls|sse_tls)
        SKIPPED+=("$name (平台：$PLATFORM 上起不来 POSIX openssl 服务端当对面)")
        continue ;;
      ssh_transport)
        SKIPPED+=("$name (平台：$PLATFORM 上起不来 python3 的 ssh 服务端)")
        continue ;;
      symlink_fence)
        SKIPPED+=("$name (平台：$PLATFORM 上建不了 POSIX 符号链接)")
        continue ;;
    esac
  fi
  # **不许静默跳过**（bug.md §77.2）。这一个 `continue` 曾经让
  # `tests/cases/` 里 168 个案中的 57 个**一次也没跑过**，而收尾那行读出来
  # 仍然是「PASS=110 FAIL=0」—— 一个让人以为全套都跑过的数字。
  #
  # 本轮把 57 个逐个量了一遍（跑两遍比读数、量退出码、看有没有判据），
  # 结论是**没有一笔真欠账**：31 个补了金标（+24 案进门禁，PASS 111 → 135），
  # 余下 7 个各自有**具体到个案的**不进门禁理由，列在下面；
  # 19 个是 `net_*_realtime` 那一族活服务探针，按命名约定归类。
  # 于是收尾的 SKIPPED 现在读作「本就不进门禁 N，欠金标 0」——
  # **欠金标 0 是一条可以被盯着的数**：它一涨就说明又有人放了个案进来而忘了基线。
  if [ ! -f "$expected" ]; then
    case "$name" in
      # —— 驱动件：靠 env 变量喂输入（CP_IN / CP_ROOT / CP_OUT|CP_EXE），不带就 exit 2
      compile_pipe_drv|pipe_exe_tool)
        SKIPPED+=("$name (驱动件：要 env 喂输入，裸跑只回用法)") ;;
      # —— 负例诊断复现件：不是「固定 exit 42」（那是注释写错，2026-11-26 实测
      #    三次都是 exit 1 + [E1026] 诊断），而是一份没有 stdout 金标的负例。
      #    它该由负例诊断门按「预期非零 + 诊断逐字」接管，不该挂在 run.sh 的
      #    退出码判据里 —— 后者只认 exit 0，给它补金标也跑不过。
      field_fnptr_repro)
        SKIPPED+=("$name (负例诊断件：exit 1 + [E1026]，由 errors.sh 判)") ;;
      # —— 非确定性：印的是地址（ASLR），金标会每次都红
      doc_state_probe2)
        SKIPPED+=("$name (非确定：印地址，ASLR)") ;;
      # —— 外部依赖：本卷要拿系统 openssl 的 `s_server` 当**对面**，
      #    也就是拿本仓之外的实现当裁判（自己给自己打分不算数，见 bug.md §39）。
      #    依赖在不在不由本仓库定，所以它不进 run.sh，单独跑：
      #      bin/bshost tests/cases/tls_ossl.bs --run
      #
      #    曾经把 tls_net_con 也登记在这里 —— 那是**一条死规则**：本分支只在
      #    「没有金标文件」时才进，而 tls_net_con 有金标，于是它照跑不误（PASS 145→146），
      #    跳过理由写在 run.sh 里却从未生效。**存在但无效的保护比没有更坏**：
      #    它让人以为「别的机器上不会假红」。现已改成进门禁并写明理由 ——
      #    ① 门禁里本来就已有 10 个案硬依赖系统 openssl 与 python3
      #       （crypto_aes/asn1/bn/chain/host/rsa/sha1/sha2/trust/x509、tls_flight、tls_handshake），
      #       「缺 openssl 会假红」不是本轮新引入的失效模式；
      #    ② 它比 tls_ossl 更该进门禁：它覆盖的是**网络域共用传输层**，
      #       TLS 字节层由 tls_ossl 说话，两张各管一段，缺一张就有一段没人看；
      #    ③ 它在别人机器上红时**自己解释自己**：to.open 失败会打出 openssl 版本
      #       与服务端日志（`-cipher ...@SECLEVEL=0` 是 3.x 专有语法，1.1.1 上
      #       s_server 直接拒绝启动，而症状与「证书不被信」「端口没监听」完全一样）。
      #    代价要说清：**本机 openssl 不是 3.x 时这一案会红**，那时该修的是环境或该案，
      #    不是把跳过理由加回来把读数吞掉（这正是 §100 记的那笔账）。
      tls_ossl)
        # §345（2026-11-19 改判）：真跑过一次（本机 OpenSSL 3.0.13，全部
        # 断言 ok=1、0 失败）——它不是「依赖缺失」而是**非确定**：
        # to.wait 印的是微秒级等待实测数（170480/171474/…每次不同），
        # 金标会每次都红，与 doc_state_probe2 同档。跳过理由如实改写；
        # 探针读数见 bug.md §345。
        SKIPPED+=("$name (非确定：to.wait 印微秒实测数 + 要 openssl ≥3 当对面)") ;;
      *_probe|net_*_realtime|net_*_debug|net_dns_debug*|agent_bench_live|net_udp_raw|net_udp_send)
        SKIPPED+=("$name (探针/活服务)") ;;
      *)
        SKIPPED+=("$name (**欠金标文件**)") ;;
    esac
    continue
  fi
  extra=""
  if [ -f "tests/cases/$name.args" ]; then extra=$(cat "tests/cases/$name.args"); fi
  # **不用 `$(...)` 收输出**（§161）：命令替换要等管道 EOF，而管道 EOF 取决于
  # **最后一个写端持有者** —— 那可能是本该被 CASE_TIMEOUT 杀掉的**孙进程**。
  # net_pipe_implicit_tls 这一族会起后台活服务并继承被测进程的标准输出，于是
  # bshost 退了、服务没退，这一行就**永久阻塞**（实测：run.sh 卡 21 分 57 秒、
  # 零子进程、输出 0 字节，管道写端被 17 个孤儿攥着）。
  # 写普通文件没有这个问题：文件长度确定，`cat` 读到自己看见的 EOF 就返回，
  # 不关心还有谁开着它。真挂死由 CASE_TIMEOUT + 组级杀兜住（`cross_pg_timeout`，2026-12-14）。
  out=$RUN_TMP
  cross_pg_timeout "$CASE_TIMEOUT" "$BSCC" "$src" --run --quiet $extra >"$out" 2>&1
  ec=$?
  actual=$(cat "$out")
  if [ $ec -ne 0 ]; then
    FAIL=$((FAIL+1)); FAILED+=("$name (exit $ec)")
    if [ $ec -eq 124 ]; then
      # 124 = timeout 打的，**不是**断言红。分开报，因为两者的下一步完全不同：
      # 断言红是「实现坏了」，超时是「跑太慢 / 挂死 / 机器被占」
      FAILED+=("$name (超时 ${CASE_TIMEOUT}s —— 单案跑一遍再判；并行时大概率是被占)")
    fi
    echo "FAIL $name: $BSCC exit $ec"
    echo "$actual" | head -5 | sed 's/^/    /'
    continue
  fi
  want=$(cat "$expected")
  if [ "$actual" = "$want" ]; then
    PASS=$((PASS+1))
  else
    FAIL=$((FAIL+1)); FAILED+=("$name (output mismatch)")
    echo "FAIL $name: output mismatch"
    echo "  want: $(echo "$want" | head -3 | tr '\n' '|')"
    echo "  got:  $(echo "$actual" | head -3 | tr '\n' '|')"
  fi
done
echo "============================="
echo "PASS=$PASS FAIL=$FAIL"
if [ ${#FAILED[@]} -gt 0 ]; then printf 'FAILED: %s\n' "${FAILED[@]}"; fi
# 未进门禁的一律**报出来**，并把「欠金标文件」与「本就是探针」分开 ——
# 后者是分类，前者是**欠账**。两者的区别只在有没有人认领。
if [ ${#SKIPPED[@]} -gt 0 ]; then
  owe=(); probe=()
  for s in "${SKIPPED[@]}"; do
    case "$s" in
      *"**欠金标文件**"*) owe+=("$s") ;;
      *) probe+=("$s") ;;
    esac
  done
  echo "SKIPPED=${#SKIPPED[@]}（探针/活服务 ${#probe[@]}，欠金标 ${#owe[@]}）"
  [ ${#owe[@]} -gt 0 ] && printf '  欠金标（还没进门禁）: %s\n' "${owe[@]}"
  [ ${#probe[@]} -gt 0 ] && printf '  探针/活服务（本就不进门禁）: %s\n' "${probe[@]}"
  # D-07（2026-11-19）：按「缺什么」细分打印——括号里的原因短语归组计数，
  # 让「33 个跳过件」读得出成分，而不是一个黑盒总数。
  declare -A reason_cnt=()
  for s in "${SKIPPED[@]}"; do
    reason="其它"
    case "$s" in
      *驱动件*) reason="驱动件：要 env 喂输入，裸跑只回用法" ;;
      *负例诊断件*) reason="负例诊断件：由 errors.sh 判" ;;
      *复现件*) reason="复现件：设计成固定 exit 42" ;;
      *to.wait*微秒*|*非确定：to.wait*) reason="非确定：印实测等待数（微秒）" ;;
      *非确定*) reason="非确定：印地址（ASLR）" ;;
      *外部依赖*) reason="外部依赖：系统 openssl s_server 当对面" ;;
      *平台：*) reason="平台边界：Windows 上起不来 POSIX 外部服务/符号链接" ;;
      *探针/活服务*|*探针*) reason="探针/活服务（本就不进门禁）" ;;
      *欠金标文件*) reason="欠金标文件（还没进门禁）" ;;
    esac
    reason_cnt[$reason]=$(( ${reason_cnt[$reason]:-0} + 1 ))
  done
  echo "  按缺因分组:"
  for k in "${!reason_cnt[@]}"; do
    echo "    ${reason_cnt[$k]} × $k"
  done | sort -rn
else
  echo "SKIPPED=0（探针/活服务 0，欠金标 0）"
fi
# ★**守恒行**（bug.md §283）：收尾的三行读数过去**不做自检**，于是「PASS=241 FAIL=1」
# 被抄进两份文档时没人发现它凑不回来 —— 241+1+33=275 而范围里没有 275 这一档。
# 这一行把「范围」也印出来，并把三档加起来对一次：等式不成立就当场印 !!，
# 让**读数自己携带它的算术约束**，而不是让读者去心算。
SUM=$((PASS + FAIL + ${#SKIPPED[@]}))
if [ "$SUM" = "$SCOPE" ]; then
  echo "SCOPE=$SCOPE（PASS $PASS + FAIL $FAIL + SKIPPED ${#SKIPPED[@]} = $SUM ✓）"
else
  echo "SCOPE=$SCOPE（PASS $PASS + FAIL $FAIL + SKIPPED ${#SKIPPED[@]} = $SUM）!! 三档之和不等于范围：有案既没跑也没被记进 SKIPPED"
fi
exit $((FAIL>0))