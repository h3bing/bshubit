#!/usr/bin/env bash
# Tests runner for ByteStream compiler (bshost).
# Each test: tests/cases/<name>.bs  ->  expected stdout in tests/expected/<name>.out
#   --args "..."                    ->  extra CLI args to the compiler (e.g. "--check")
#
# 2026-10-10：发现范围从 `tests/cases/` **扩到 `tests/L1/` `tests/L2/` `tests/L3/`**。
# 理由不是「顺手」，是一条硬账：`tests/L1|L2|L3/` 下 25 个单元件**只印读数、不自断言**，
# 它们的回归网**只能是金标**；而在此之前 run.sh 只扫 `tests/cases/`，于是这 25 件
# **一次也没被跑过** —— 正是 bug.md §4565 说的「**没有考卷的层不是干净的层，只是没人去看**」，
# 同一族还有 §5202（test_text 是「休眠证人」）与 §9386（`test_tree.bs` `--check` 零诊断、
# `--run` 直接 SIGSEGV，当时无人跑所以无人知）。
# 这一层正是「把 L4-L6 往 L1-L3 数据结构上收敛」的地基，地基自己没网就不能先动上层。
# 三个目录的文件名与 `tests/cases/` 无撞名（`test_*.bs` 那一族只在 L1/L2/L3 下出现），
# 故金标仍统一放 `tests/expected/<name>.out`，下面的判据与跳过逻辑一字未改。
# Usage: bash tests/run.sh [filter]
set -u
BSCC=${BSCC:-bin/bshost}   # 主力编译器 bshost；BSCC=bin/bscc 可切回 C 引导器做差分
# 单案超时。**30 秒是拍脑袋的，而最慢的几案实测贴着它跑**（本轮实测，机器空载）：
#   gui_render_headless 27s · agent_ui_event 25s · agent_four_verbs 24s · agent_cancel 24s
# 也就是 90% 的余量 —— 于是一有并行任务（另一个门禁、一次变异跑批），
# 这几案就**假红**：两次实测分别红在 {agent_cancel, agent_four_verbs} 与
# {agent_ui_event, gui_render_headless} 四对不同的案上，而**逐个单跑全部通过**。
# 假红的代价比慢的代价大（真红会被追，假红会让人怀疑门禁本身），所以放宽到 120s
# （= 真值 4 倍以上），并留 `CASE_TIMEOUT` 供 CI 按机器调整。
# 这**不是**把超时放大到「等不出来」：真挂死的那一档会打印调用栈（§77.5 的读法），
# 而 120s 足够短到不会让一轮门禁变成一轮小时。
CASE_TIMEOUT=${CASE_TIMEOUT:-120}
cd "$(dirname "$0")/.." || exit 1
PASS=0; FAIL=0; FAILED=(); SKIPPED=()
filter="${1:-}"
for src in tests/cases/*.bs tests/L1/*.bs tests/L2/*.bs tests/L3/*.bs; do
  name=$(basename "$src" .bs)
  if [ -n "$filter" ] && [[ "$name" != *"$filter"* ]]; then continue; fi
  expected="tests/expected/$name.out"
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
      # —— 固定返回码的复现件：设计成 exit 42，金标文件对它没有意义
      field_fnptr_repro)
        SKIPPED+=("$name (复现件：设计成固定 exit 42)") ;;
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
        SKIPPED+=("$name (外部依赖：拿系统 openssl 的 s_server 当对面)") ;;
      *_probe|net_*_realtime|net_*_debug|net_dns_debug*|agent_bench_live|net_udp_raw|net_udp_send)
        SKIPPED+=("$name (探针/活服务)") ;;
      *)
        SKIPPED+=("$name (**欠金标文件**)") ;;
    esac
    continue
  fi
  extra=""
  if [ -f "tests/cases/$name.args" ]; then extra=$(cat "tests/cases/$name.args"); fi
  actual=$(timeout "$CASE_TIMEOUT" "$BSCC" "$src" --run --quiet $extra 2>&1)
  ec=$?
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
fi
exit $((FAIL>0))