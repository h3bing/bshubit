#!/usr/bin/env bash
# ================================================================
# 执行路径一致性门禁：同一份用例，`--run` 与 `-o` 两条路径必须**逐字节同输出**
# ================================================================
# 这条门禁补的是一个**结构性盲区**（2026-09-30 撞出来的）:
#
#   `tests/run.sh` 跑用例的方式是 `bshost <案> --run --quiet`
#   （JIT，走编译器内部那份 tcc），而
#   `tests/{lexer,parser,sema,codegen,compile_pipe,bshost}_cross.sh`
#   跑的是 `bshost <案> -o <产物>` 再执行（libtcc 落原生可执行）。
#
#   **这两条路径此前从未被同一份用例同时验过** —— 各自都绿，中间那条缝没人看。
#   本轮 `session_trim_blocks` 就掉进那条缝里：它用裸指针大小比较
#   （`cc > first_drop`）判链上先后，而堆布局在两条路径上不同，于是
#   `--run` 下丢 0 条、`-o` 下丢 4 条。表现是「run.sh 红了而我手动 -o 跑是绿的」。
#
# 判据：对**每张有金标的案**，两条路径的 stdout+stderr 必须逐字节相同。
# 本门禁不判「输出对不对」（那是 run.sh 与金标的活）——它只判**两条路一样**。
# 少了它，上面那类缺陷的下一次形态是「改了一处，另一处悄悄不同」，
# 而发现它的代价是「门禁红了但手动跑是绿的」那种最难查的形态。
#
# 用法: bash tests/runpath_same.sh [案名过滤]
#   RUNPATH_BSH=bin/bshost 可指定编译器
# ================================================================
source "$(dirname "$0")/paths.sh"
set -u
cd "$(dirname "$0")/.." || exit 1

BSH=${RUNPATH_BSH:-bin/bshost}
filter="${1:-}"
W=$(mktemp -d "$BSH_TEMP/bsh_runpath.XXXXXX"); trap 'rm -rf "$W"' EXIT

pass=0; fail=0; FAILED=()

for src in tests/cases/*.bs; do
    name=$(basename "$src" .bs)
    [ -f "tests/expected/$name.out" ] || continue          # 只看有金标的（run.sh 管的那些）
    if [ -n "$filter" ] && [[ "$name" != *"$filter"* ]]; then continue; fi
    # 与 run.sh 的跳过名单同口径：这几类不是「跑起来比输出」的案
    case "$name" in
        compile_pipe_drv|pipe_exe_tool|field_fnptr_repro|doc_state_probe2|tls_ossl) continue ;;
        *_probe|net_*_realtime|net_*_debug|net_dns_debug*|agent_bench_live|net_udp_raw|net_udp_send) continue ;;
    esac

    a=$("$BSH" "$src" --run --quiet 2>&1); ea=$?
    if ! "$BSH" --root "$PWD" "$src" -o "$W/$name.bin" >/dev/null 2>&1; then
        echo "FAIL $name: -o 编译失败（--run 侧 rc=$ea）"
        fail=$((fail+1)); FAILED+=("$name"); continue
    fi
    b=$("$W/$name.bin" 2>&1); eb=$?

    if [ "$a" != "$b" ] || [ "$ea" -ne "$eb" ]; then
        fail=$((fail+1)); FAILED+=("$name")
        echo "FAIL $name: 两条路径不同（--run rc=$ea / -o rc=$eb）"
        # 只印第一处不同：全量 diff 在这两条路径上可能很大，而第一处就够定位
        diff <(printf '%s\n' "$a") <(printf '%s\n' "$b") | head -6 | sed 's/^/    /'
    else
        pass=$((pass+1))
    fi
done

echo "=============================================="
echo "pass=$pass fail=$fail"
if [ "$fail" -gt 0 ]; then
    printf 'FAILED: %s\n' "${FAILED[@]}"
    echo
    echo "两条路径：--run（JIT / 内部 tcc）与 -o（libtcc 落原生）。"
    echo "差异多半来自**依赖堆布局**的写法：裸指针大小比较、按地址排序、"
    echo "以及任何「地址当值用」的地方。链上先后要用序号问（见 session.bs 的 sess_index_of）。"
fi
exit $((fail>0))
