#!/usr/bin/env bash
# Scan all library .bs files with the compiler --check and print per-file error counts.
set -u
BSCC=${BSCC:-bin/bshost}   # 主力编译器 bshost；BSCC=bin/bscc 可切回 C 引导器做差分
cd "$(dirname "$0")/.." || exit 1
dirs="${1:-L1-base L2-structure L3-interaction L4-domain codec protocol L6-app}"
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
total=0; clean=0; files=0
for d in $dirs; do
  [ -d "$d" ] || continue
  while IFS= read -r f; do
    case "$f" in
      */_unimplemented/*) continue ;;   # 见上面那段：显式跳过，理由在那一层的 README
    esac
    files=$((files+1))
    out=$(timeout 60 "$BSCC" "$f" --check --quiet 2>&1)
    n=$(printf '%s' "$out" | grep -cE '\[E[0-9]+\]|[^导入]错误|找不到|类型不匹配|未定义|不匹配|必须|不能' )
    # count actual error lines more robustly: lines starting with spaces + path:line:
    n=$(printf '%s' "$out" | grep -cE '^  [^ ].*:[0-9]+:[0-9]+:')
    total=$((total+n))
    if [ "$n" -eq 0 ]; then clean=$((clean+1)); printf '%-52s OK\n' "$f"
    else printf '%-52s %s\n' "$f" "$n"; fi
  done < <(find "$d" -name '*.bs' | sort)
done
echo "------------------------------"
echo "files=$files clean=$clean total_errors=$total"
