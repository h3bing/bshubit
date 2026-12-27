# 诊断顺序/列号差分门禁（bug.md §295，缺口格 `T-TOOL-DIAG-XORDERSYNC`）：
# **同一份坏输入上，C 侧与 BS 侧的诊断必须逐字节相同**。
#
# ★这道门是**全仓第一道**把「两侧诊断文本逐字节相同」当判据的门（2026-11-03 立）。
#   它一立就红 3 档，红的不是编码（`ascii_multierr` 一行 `$ $ $`，纯 ASCII 也红），
#   而是两侧架构不同 —— BS 侧 `lex_tokens()` 把整个文件**预词法**成 token 数组，
#   所有词法错必然排在所有语法错之前；C 侧 `bscc` **惰性**逐 token 取，两者按真实
#   读取顺序**交错**。另有一处**列号**语义差：词法错之后的那条语法诊断，C 报非法
#   字符「消费之后」的列，BS 报它的起始列（同一文件里那条规则原本只写在一处）。
#
# 2026-11-03 定契约并改两侧实现、2026-11-04 撤掉 `sema_cross` 那条豁免并进默认集。
#   顺序契约为「按 (行, 列, 消息逐字节) 的**规范序**」，落点是两侧**诊断表完整的那一点**
#   （C：`main` 报告层的 `bscc_errors_canonicalize`；BS：`sm_compile_core` 收尾的
#   `sm_err_sort`），★**不是**打印函数 —— 见下面那条「三个出口」，
#   也不动任何一侧的词法架构 —— 把 BS 改成惰性词法是拆架构，代价远超这一格。
#   ★键里的行/列**就是消息文本里打印的那两个数**，所以「两侧多重集相同」蕴含
#   「两侧排序结果逐字节相同」⇒ 这道门从此判的是**内容**，顺序不再是分歧来源；
#   多一条、少一条、消息换个字，它照样红。
#   ⇒ 实测 5/8 红 → **8/8 绿**，同轮进 `tests/all_gates.sh` 默认集（第 17 道）。
#
# ★它为什么值得进默认集：立起来那一版把排序写在 BS 的打印函数里，`bshost --check`
#   走的却是**第三个**出口（`L6-app/compiler/bs_host.bs` 的 `bh_report` 经
#   `L5-pipe/compile_pipe.bs` 直接引用 `SM_ER`）—— 于是当场从 5 红 3 变成**红 4**
#   （`mb_trail` 新增一档：语义错 1:1 排在词法错之后）。**一条规则写在三个出口里，
#   就会漂成三个样**（§62），而这道门是唯一看见这件事的证人。
#   ★它与 `tests/diag_utf8.sh` **共用**夹具单 `tests/diag_utf8_cases.sh`。
source "$(dirname "$0")/paths.sh"
cd "$(dirname "$0")/.." || exit 1
R="$(pwd)"
W=$(mktemp -d "$BSH_TEMP/diagbsync.XXXXXX"); trap 'rm -rf "$W"' EXIT

if [ ! -x bin/bshost ] || [ ! -x bin/bscc ]; then echo "FAIL: bin/bshost 或 bin/bscc 不存在"; exit 1; fi
. tests/diag_utf8_cases.sh || exit 1
diag_make_fixtures "$W" || { echo "FAIL: 造夹具失败"; exit 1; }

N=$(ls "$W"/*.bs 2>/dev/null | wc -l)
if [ "$N" -eq 0 ]; then
    echo "diag_bytesync: **未处理任何文件**（夹具 0 份）—— 这不是通过" >&2
    exit 1
fi

pass=0; fail=0
for f in "$W"/*.bs; do
    name=$(basename "$f")
    bin/bscc "$f" --check --quiet > "$W/c.out" 2>&1; rc1=$?
    bin/bshost --root "$R" --check "$f" > "$W/b.out" 2>&1; rc2=$?

    if [ "$rc2" -ge 128 ]; then
        echo "FAIL $name: bshost 被信号杀死 (rc=$rc2)"; fail=$((fail+1)); continue
    fi
    if [ "$rc1" -eq 0 ] || [ ! -s "$W/c.out" ]; then
        echo "FAIL $name: 夹具不再出错（rc=$rc1、诊断为空）—— 覆盖损失，不是通过"
        fail=$((fail+1)); continue
    fi
    if [ "$rc1" != "$rc2" ]; then
        echo "FAIL $name: 退出码 $rc1 vs $rc2"; fail=$((fail+1)); continue
    fi
    if ! cmp -s "$W/c.out" "$W/b.out"; then
        dpos=$(cmp "$W/c.out" "$W/b.out" 2>/dev/null | sed 's/.*byte //;s/,.*//')
        echo "FAIL $name: 诊断不一致（首个不同字节 ${dpos:-?}，C $(wc -c <"$W/c.out") 字节 / BS $(wc -c <"$W/b.out") 字节）"
        diff "$W/c.out" "$W/b.out" | head -6
        fail=$((fail+1)); continue
    fi
    echo "OK   $name （两侧逐字节相同，rc=$rc1）"; pass=$((pass+1))
done

echo "------------------------------"
echo "diag_bytesync: $N 份夹具，pass=$pass fail=$fail"
if [ "$fail" -ne 0 ]; then echo "RESULT: FAIL"; exit 1; fi
echo "RESULT: PASS"; exit 0
