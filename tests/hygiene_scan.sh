#!/usr/bin/env bash
# ================================================================
# 入仓卫生扫描（bug.md §348）—— 别把可执行件和凭据送进仓库
# ================================================================
# 判两类东西（都是「一旦推上去就抹不掉」）：
#   ① 入仓的**可执行二进制**（ELF / PE / Mach-O）。本仓根目录的 `orc_probe5`
#      就是一件 108 KB 的 ELF：它是某轮探针的产物，全仓零引用，却跟着 clone
#      分发给每个使用者。判据只看魔数不看扩展名（扩展名可改，魔数不能）。
#   ② 入仓文本里的**凭据样式**：oauth2 内嵌令牌、GitHub/GitLab PAT、AWS AK、
#      PEM 私钥头。★只报**文件**不报内容（`git grep -l`），避免这道门自己
#      把密钥打进 CI 日志 —— 门禁不该成为泄漏渠道。
#   ③ 只 WARN：`*.pem` / `id_rsa` / `.env` 之类**文件名**像凭据的入仓件
#      （可能是测试夹具，需人判）。
#
# 为什么在 pre-push：它是唯一能在「推上去之前」拦住的一道，~1 秒
# （常态；高负载下 `git grep` 单项可到 6 秒，魔数扫描已改成单进程）。
# CI 也会跑（bug.md §348），但那时已经推到远端了。
#
# 用法: bash tests/hygiene_scan.sh
# ================================================================
set -u
cd "$(dirname "$0")/.." || exit 1

if ! command -v git >/dev/null 2>&1 || ! git rev-parse --git-dir >/dev/null 2>&1; then
    echo "RESULT: FAIL（不是 git 工作区 —— 这道门无从判起）"
    exit 1
fi

fail=0; warn=0
ok() { printf 'OK   %s\n' "$*"; }
ng() { printf 'FAIL %s\n' "$*"; fail=$((fail + 1)); }
wn() { printf 'WARN %s\n' "$*"; warn=$((warn + 1)); }

# ----------------------------------------------------------------
# 允许清单（**必须写明理由**，且只允许夹具，不允许产物）
#   ① tests/data/：二进制/可执行**格式解析器**的输入夹具（ELF/PE/Mach-O 的
#      好样本与畸形样本）。它们不是「构建产物」，恰恰是被测数据的正样本/负样本。
#   ② tests/pki_gen.py：X.509 门禁的取证脚本，里面是**固定的一次性测试私钥**
#      字面量（用例要能离线复现，不能依赖运行时生成）。它不是真凭据。
#   ③ tcc/ 下的三件 vendored 第三方 TCC 可执行件（tcc.exe / i386-win32-tcc.exe /
#      libtcc.dll）：它们是**上游 TinyCC 0.9.27 的原样分发物**，不是本仓的构建
#      产物——Windows 引导链依赖 libtcc.a（导入库）+ libtcc.dll，外部编译器
#      用另两个 exe；许可证与来源见 tcc/THIRD_PARTY_LICENSES.md、
#      plans/release_readiness.md S1.2（明确要求 vendored libtcc.dll 入库）。
#      这里按**精确文件名**放行，不整目录放行，防止新的产物混进来。
# 允许清单本身也被数出来（`豁免=N`），避免「悄悄放行」。
# ----------------------------------------------------------------
BIN_ALLOW_RE='^tests/data/'
BIN_ALLOW_EXACT_RE='^tcc/(i386-win32-tcc\.exe|libtcc\.dll|tcc\.exe)$'
CRED_ALLOW_RE='^tests/pki_gen\.py$'
bin_ok=0; cred_ok=0

# ----------------------------------------------------------------
# ① 入仓可执行件（魔数判定：ELF=7f 45 4c 46；PE=MZ；Mach-O=feedface/feedfacf/cafebabe）
# ----------------------------------------------------------------
# 单进程读魔数：早先的实现对每个入仓件 fork 两次（head + od），2491 个文件在
# 高负载机器上实测 54 秒 —— 门禁自己成了慢源。改成一次 python 走完（~0.15 秒）。
bins=$(python3 - <<'PY'
import subprocess
files = subprocess.run(['git', 'ls-files', '-z'], capture_output=True).stdout.split(b'\0')
MACHO = {b'\xfe\xed\xfa\xce', b'\xce\xfa\xed\xfe', b'\xfe\xed\xfa\xcf',
         b'\xcf\xfa\xed\xfe', b'\xca\xfe\xba\xbe', b'\xbe\xba\xfe\xca'}
for raw in files:
    if not raw:
        continue
    p = raw.decode('utf-8', 'surrogateescape')
    try:
        with open(p, 'rb') as fh:
            m = fh.read(4)
    except OSError:
        continue
    tag = ''
    if m == b'\x7fELF':
        tag = 'ELF'
    elif m[:2] == b'MZ':
        tag = 'PE'
    elif m in MACHO:
        tag = 'Mach-O'
    if tag:
        print('%s(%s)' % (p, tag))
PY
)
if [ -n "$bins" ]; then
    for b in $bins; do
        p=${b%%(*}
        if printf '%s' "$p" | grep -qE "$BIN_ALLOW_RE|$BIN_ALLOW_EXACT_RE"; then
            bin_ok=$((bin_ok + 1)); continue
        fi
        ng "入仓可执行件: $b —— 产物不入库（要么删，要么进 .gitignore 并用外部存储分发）"
    done
else
    ok "入仓件里没有可执行二进制"
fi
[ "$bin_ok" -gt 0 ] && ok "可执行件豁免 $bin_ok 件（tests/data 解析器夹具 + tcc/ vendored 第三方件；非本仓产物）"

# ----------------------------------------------------------------
# ② 凭据样式（只列文件，不打印内容）
# ----------------------------------------------------------------
PAT='oauth2:[0-9a-f]{32}@|(ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}|glpat-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----'
hits=$(git grep -lE "$PAT" -- . 2>/dev/null || true)
if [ -n "$hits" ]; then
    while IFS= read -r f; do
        [ -n "$f" ] || continue
        if printf '%s' "$f" | grep -qE "$CRED_ALLOW_RE"; then
            cred_ok=$((cred_ok + 1)); continue
        fi
        ng "疑似凭据入仓: $f（内容不打印；请改为环境变量，并轮换该凭据）"
    done <<EOF
$hits
EOF
else
    ok "入仓文本里没有高置信凭据样式"
fi
[ "$cred_ok" -gt 0 ] && ok "凭据样式豁免 $cred_ok 件（tests/pki_gen.py：一次性测试私钥字面量）"

# ----------------------------------------------------------------
# ③ 文件名像凭据的入仓件（只警告）
# ----------------------------------------------------------------
name_hits=$(git ls-files | grep -E '(^|/)\.env$|\.pem$|(^|/)id_rsa$|\.p12$|\.pfx$' || true)
if [ -n "$name_hits" ]; then
    while IFS= read -r f; do
        [ -n "$f" ] || continue
        wn "入仓文件名像凭据: $f（若是夹具请在 .gitignore 或本脚本登记豁免）"
    done <<EOF
$name_hits
EOF
else
    ok "没有文件名像凭据的入仓件"
fi

echo "------------------------------"
echo "入仓卫生: FAIL=$fail WARN=$warn"
if [ "$fail" -ne 0 ]; then
    echo "RESULT: FAIL"
    exit 1
fi
echo "RESULT: PASS"
exit 0