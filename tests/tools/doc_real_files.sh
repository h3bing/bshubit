#!/usr/bin/env bash
# ================================================================
# 真实文档文件语料扫描器：在给定根目录里按扩展名取样，生成
# "格式<TAB>路径" 清单并交给 tests/probe/doc_file_probe.bs 解码。
#
# 用法: bash tests/tools/doc_real_files.sh [根目录...]
#   缺省根: /usr/share /etc /usr/lib
#   DOC_PROBE_N=3   每格式最多取几份
#
# 它不是门禁（语料随机器而变、且有已记名的拒档）：退出码 0 恒成立，
# 读数是 ok/fail/skip 三档。真要把某个格式的边界钉死，用 tests/cases 的金标。
# ================================================================
source "$(dirname "$0")/../tests/paths.sh"
set -u
cd "$(dirname "$0")/../.." || exit 1
MAN="$BSH_TEMP/doc_real_files.tsv"
: > "$MAN"
N="${DOC_PROBE_N:-3}"
roots=("$@")
if [ ${#roots[@]} -eq 0 ]; then
  roots=(/usr/share /etc /usr/lib)
fi
take() { # fmt ext
  local fmt="$1" ext="$2"
  find "${roots[@]}" -type f -name "*.$ext" -size -4M 2>/dev/null \
    | head -n "$N" \
    | while IFS= read -r f; do printf '%s\t%s\n' "$fmt" "$f"; done >> "$MAN"
}
take markdown md
take rst rst
take asciidoc adoc
take latex tex
take toml toml
take yaml yaml
take yaml yml
take ini ini
take ini cfg
take xml xml
take json json
take jsonc jsonc
take json5 json5
take ipynb ipynb
take ics ics
take vcf vcf
take srt srt
take vtt vtt
take eml eml
take dxf dxf
take mermaid mmd
take csv csv
take tsv tsv
take txt txt
take pdf pdf
take docx docx
take xlsx xlsx
take pptx pptx
take odt odt
take ods ods
take odp odp
take odg odg
take fodt fodt
take fods fods
take fodp fodp
take fodg fodg
take epub epub
take rtf rtf
take mhtml mhtml
take mhtml mht
take xhtml xhtml
take html html
take html htm
take svg svg
take ndjson ndjson
take jsonl jsonl
take properties properties
echo "清单: $MAN（$(wc -l < "$MAN") 份）"
DOC_PROBE_MANIFEST="$MAN" bin/bshost tests/probe/doc_file_probe.bs --run --quiet
