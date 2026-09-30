#!/usr/bin/env bash
# Tests runner for ByteStream compiler (bshost).
# Each test: tests/cases/<name>.bs  ->  expected stdout in tests/expected/<name>.out
#   --args "..."                    ->  extra CLI args to the compiler (e.g. "--check")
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
for src in tests/cases/*.bs; do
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
      # —— 外部依赖：openssl 在不在、版本如何都不由本仓库定
      tls_ossl)
        SKIPPED+=("$name (外部依赖：系统 openssl)") ;;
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