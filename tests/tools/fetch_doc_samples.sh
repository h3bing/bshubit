#!/usr/bin/env bash
# ================================================================
# 下载真实外部文档样本，生成探针清单，可选地直接跑解码。
#
# 用法: bash tests/tools/fetch_doc_samples.sh [--run]
#   样本落点：仓库内 .temp/doc_samples（config/paths.conf 驱动，见 tests/paths.sh；
#   2026-12-27 裁定：不再支持 DOC_SAMPLES_DIR 环境覆盖）。
#
# 清单是 tests/tools/doc_samples.tsv（格式<TAB>URL<TAB>文件名）。
# 网络不可达/超时的条目逐条报 MISS 并继续；已下载的文件不重复拉。
# 这不是门禁：外部 URL 的可达性不该决定 CI 红绿。
# ================================================================
set -u
cd "$(dirname "$0")/../.." || exit 1
# 路径唯一真相：config/paths.conf（2026-12-27 裁定，见 tests/paths.sh 头部）
source tests/paths.sh
DIR="$BSH_TEMP/doc_samples"
MAN="tests/tools/doc_samples.tsv"
OUT="$DIR/probe.tsv"
mkdir -p "$DIR"
: > "$OUT"
ok=0
miss=0
while IFS=$'\t' read -r fmt url name; do
  case "$fmt" in ''|'#'*) continue ;; esac
  dst="$DIR/$name"
  if [ -s "$dst" ] || curl -fsSL --retry 2 --max-time 40 -o "$dst" "$url" 2>/dev/null; then
    printf '%s\t%s\n' "$fmt" "$dst" >> "$OUT"
    ok=$((ok + 1))
  else
    echo "MISS $fmt $url"
    miss=$((miss + 1))
  fi
done < "$MAN"
echo "下载: ok=$ok miss=$miss 清单=$OUT"
if [ "${1:-}" = "--run" ]; then
  DOC_PROBE_MANIFEST="$OUT" bin/bshost tests/probe/doc_file_probe.bs --run --quiet
fi
