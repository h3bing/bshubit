#!/bin/bash
# 彻底自足门禁: 仅用 bshost（不调用 bscc）重建全部 .bs 交付物, 与仓内 bin/ 下的
# 交付件逐字节比对。通过即证明 C 引导编译器对"构建产物"已非必需（bscc 只剩
# 差分测试基准的角色）。边界如实声明: bootcompiler/compiler.c 与 bscc_runtime.h
# + 内嵌 libtcc 是 C 运行时/引导层, 无法由任何 .bs 编译器产出（与 GCC/clang/GHC
# 依赖 C 运行时的固有边界同构）。
#
# 比对对象是 **.gitignore 的构建产物、不入库**（原先这里写"仓内已提交二进制"，
# 是错的: git 不兜底，源码动了而没重建就只有这条门禁会红）。
# bug.md §117: 本脚本头部写的是"全部交付物"，实际只 rebuild 了 bshost/bslsp ——
# bsagent / bsclientgui 长期在承诺之外，bin/bsclientgui 与源码漂了 2416 字节而
# 没有任何门禁会红。**声称全覆盖比明说"只覆盖两件"更危险**，下面补上。
source "$(dirname "$0")/paths.sh"
cd "$(dirname "$0")/.." || exit 1
R="$(pwd)"
W=$(mktemp -d "$BSH_TEMP/bsonly.XXXXXX"); trap 'rm -rf "$W"' EXIT
# Windows/MSYS：本机 bin/bshost 是原生 Windows PE，不认 bash 的 POSIX 路径
# （`/e/...` / `/tmp/...` 喂给 `--root` 与 `-o` 会被映射到错误盘根或系统 Temp，
# 触发 Permission denied 而全件判 fail）。cygpath -m 转成 E:/... 盘符路径；
# bash 自身的 cmp/重定向同样认这种写法。Linux 原样不动。
case "$(uname -s)" in
    MINGW*|MSYS*|CYGWIN*)
        R="$(cygpath -m "$R" 2>/dev/null || echo "$R")"
        W="$(cygpath -m "$W" 2>/dev/null || echo "$W")"
        ;;
esac
# Windows 上 TCC/libtcc 按输出文件扩展名选 PE 格式：`-o` 无后缀会被当成目标文件
# 而不是可执行（见 Makefile 注释），故 Windows 产物一律落到 `<name>.exe` 再与
# bin/<name>.exe 比对（Makefile 的 BS_PROG_RULE 产出的就是它）。
EXE=""
case "$(uname -s)" in
    MINGW*|MSYS*|CYGWIN*) EXE=".exe" ;;
esac

if [ ! -x bin/bshost ]; then echo "FAIL: bin/bshost 不存在"; exit 1; fi

ok=0; bad=0
# T-TOOL-BINTRACE：每件一条**稳定判线** `bor.<name> ok|fail`（金标按件名对齐，
# 漂移精确红到件名，不再靠 ok=6/7 这种会把「换了一件漂」和「多漂一件」
# 混成同一读数的计数）。od diff 只给人看，不进判线。
rebuild() {  # 交付物名 源文件
    local name="$1" src="$2"
    local out="$W/$name$EXE" want="bin/$name$EXE"
    [ -f "$want" ] || want="bin/$name"
    if ! bin/bshost --root "$R" "$src" -o "$out" >/dev/null 2>&1; then
        echo "FAIL $name: bshost 重建失败"; bad=$((bad+1)); echo "bor.$name fail"; return
    fi
    # 「交付件不在」与「交付件不一致」是两件事：前者是没构建，后者才是缺陷。
    # 旧写法在文件缺失时拿 od 去读空文件，报出来的是 20 行 diff，读者得自己猜。
    if [ ! -f "$want" ]; then
        echo "FAIL $name: $want 不存在 —— 这是「没构建」不是「不一致」（先 make）"
        bad=$((bad+1)); echo "bor.$name fail"; return
    fi
    if cmp -s "$out" "$want"; then
        echo "OK   $name ← $src （与 bin/ 交付件逐字节一致）"; ok=$((ok+1)); echo "bor.$name ok"
    else
        echo "FAIL $name: 与 bin/ 交付件不一致"; diff <(od -c "$out"|head -20) <(od -c "$want"|head -20)|head -6
        bad=$((bad+1)); echo "bor.$name fail"
    fi
}

# MCP 长驻件用 --no-arena 构建（与 Makefile 的 BS_MCP_RULE 同一条）；比对必须同参。
rebuild_noarena() {
    local name="$1" src="$2"
    local out="$W/$name$EXE" want="bin/$name$EXE"
    [ -f "$want" ] || want="bin/$name"
    if ! bin/bshost --root "$R" "$src" -o "$out" --no-arena >/dev/null 2>&1; then
        echo "FAIL $name: bshost 重建失败"; bad=$((bad+1)); echo "bor.$name fail"; return
    fi
    if [ ! -f "$want" ]; then
        echo "FAIL $name: $want 不存在（先 make）"; bad=$((bad+1)); echo "bor.$name fail"; return
    fi
    if cmp -s "$out" "$want"; then
        echo "OK   $name ← $src （--no-arena，与 bin/ 交付件逐字节一致）"; ok=$((ok+1)); echo "bor.$name ok"
    else
        echo "FAIL $name: 与 bin/ 交付件不一致"; bad=$((bad+1)); echo "bor.$name fail"
    fi
}

echo "[1] bshost 自身可复现构建"
rebuild bshost L6-app/compiler/bs_host.bs
echo "[2] bslsp 可复现构建"
rebuild bslsp L6-app/compiler/bs_lsp.bs
echo "[2b] bsagent / bsclientgui 可复现构建（§117 补齐，兑现头部的「全部交付物」）"
rebuild bsagent     L6-app/agent/bs_agent.bs
rebuild bs          L6-app/agent/bs_cli.bs
rebuild bsclientgui L6-app/gui/bs_client.bs
rebuild bsclient    L6-app/gui/bsclient.bs
echo "[2c] MCP 交付件（--no-arena）"
rebuild_noarena guimcp L6-app/agent/mcp/guimcp.bs

echo "[3] 二级自举: bshost 重建 bshost, 再重建一次 → 定点稳定"
"$W/bshost$EXE" --root "$R" L6-app/compiler/bs_host.bs -o "$W/bshost.b$EXE" >/dev/null 2>&1
if cmp -s "$W/bshost$EXE" "$W/bshost.b$EXE"; then
    echo "OK   定点: 重建的 bshost 再构建产出相同二进制"; ok=$((ok+1)); echo "bor.fixedpoint ok"
else
    echo "FAIL 定点: 二次重建不一致"; bad=$((bad+1)); echo "bor.fixedpoint fail"
fi

echo "[4] 运行时链验证: 重建产物能编译并运行程序（内部 libtcc, 无外部编译器）"
printf 'import "core.bs"\nfn main() -> I32:\n    hub_print("rebuild-ok" as Ptr)\n    return 0\n' > "$W/prog.bs"
"$W/bshost$EXE" --root "$R" "$W/prog.bs" -o "$W/prog$EXE" >/dev/null 2>&1 && "$W/prog$EXE" > "$W/prog.out" 2>&1
if [ "$?" -eq 0 ] && grep -q rebuild-ok "$W/prog.out" 2>/dev/null; then
    echo "OK   重建产物可编译可运行"; ok=$((ok+1)); echo "bor.runlink ok"
else
    echo "FAIL 重建产物运行异常: $(head -3 "$W/prog.out" 2>/dev/null)"; bad=$((bad+1)); echo "bor.runlink fail"
fi
"$W/bshost$EXE" --root "$R" --jit --string 'fn main() -> I32:
    return 5' >/dev/null 2>&1
if [ "$?" -eq 5 ]; then echo "OK   重建产物 jit 退出码透传"; ok=$((ok+1)); echo "bor.jit ok"; else echo "FAIL jit"; bad=$((bad+1)); echo "bor.jit fail"; fi

echo "============================="
echo "bshost-only 重建: ok=$ok fail=$bad"
echo "bor ok=$ok fail=$bad"
[ "$bad" -eq 0 ]
