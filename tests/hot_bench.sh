#!/usr/bin/env bash
# ================================================================
# @title: hot_bench — 模块级性能基线（非 all_gates，机器相关）
# @description:
#   给 5 个热点模块各跑一条既有用例，记录耗时并与**宽松上限**比较。
#   上限按 2026-12-30 本机读数 ~3–5 倍设置，避免机器波动误红；
#   用途是抓“数量级回归”（例如 deflate 从 1.4s 变成 14s），不是微基准。
#   `module_score.py` 把本脚本视为这些模块的基准证据（perf=3）。
#   用法: bash tests/hot_bench.sh   （BSCC=bin/bscc 可切 C 引导器）
# @related: docs/module_score.md, tests/sdf_bench.sh
# @ai_keywords: perf, bench, deflate, png, jpeg, hub_text, hub_slice
# @usage: bash tests/hot_bench.sh
# @complexity: small
# ================================================================
set -u
cd "$(dirname "$0")/.." || exit 1
BSCC=${BSCC:-bin/bshost}

run() {
  module="$1"; case="$2"; ceiling_ms="$3"
  start=$(date +%s%N)
  timeout 120 "$BSCC" "tests/cases/${case}.bs" --run --quiet >/dev/null 2>&1
  rc=$?
  end=$(date +%s%N)
  ms=$(( (end - start) / 1000000 ))
  if [ "$rc" -ne 0 ]; then
    echo "FAIL $module（用例 $case rc=$rc）"
    return 1
  fi
  if [ "$ms" -gt "$ceiling_ms" ]; then
    echo "FAIL $module ${ms}ms > ${ceiling_ms}ms（用例 $case）"
    return 1
  fi
  echo "OK   $module ${ms}ms / ${ceiling_ms}ms（$case）"
}

fail=0
# 5 个热点模块；路径同时是 module_score 的基准证据。
run "L1-base/hub_text.bs"            hub_text          1000 || fail=1
run "L2-structure/hub_slice.bs"      slice_min         1000 || fail=1
run "L1-base/hub_deflate.bs"         deflate_roundtrip 5000 || fail=1
run "L4-domain/codec/image/png.bs"   png_filter        3000 || fail=1
run "L4-domain/codec/image/jpeg.bs"  jpeg              6000 || fail=1
run "L4-domain/codec/image/gif.bs"   gif               1500 || fail=1
run "L4-domain/codec/image/bmp.bs"   bmp               1500 || fail=1
run "L4-domain/codec/image/tiff.bs"  tiff              1800 || fail=1
run "L2-structure/hub_ir.bs"         hub_ir_flow       1500 || fail=1
run "L4-domain/compression/hub_zip.bs"  zip_roundtrip  4000 || fail=1
run "L4-domain/compression/hub_gzip.bs" gzip_roundtrip 3000 || fail=1
run "L4-domain/compression/hub_lz4_frame.bs" lz4_bzip2_roundtrip 3000 || fail=1
run "L4-domain/codec/video/mkv.bs" mkv 8000 || fail=1
run "L4-domain/codec/video/mp4.bs" mp4 6000 || fail=1
run "L4-domain/codec/video/avi.bs" avi 5000 || fail=1
run "L4-domain/codec/video/anim_gif.bs" anim_gif 2000 || fail=1
run "L4-domain/codec/video/apng.bs" apng 3000 || fail=1
run "L4-domain/codec/audio/wav.bs" wav 1200 || fail=1
run "L4-domain/codec/audio/aiff.bs" aiff 1200 || fail=1
run "L4-domain/font/hub_font_render.bs" font_render 2000 || fail=1
run "L4-domain/codec/image/ico.bs" ico 2000 || fail=1
run "L4-domain/codec/data/cbor.bs" cbor_indef 1500 || fail=1
run "L4-domain/codec/data/msgpack.bs" msgpack_bigint 1500 || fail=1
run "L4-domain/codec/document/xml.bs" xml_ns 1800 || fail=1
run "L4-domain/codec/document/feed.bs" feed_roundtrip 2500 || fail=1
run "L4-domain/codec/document/roff.bs" roff_roundtrip 2000 || fail=1
run "L4-domain/codec/document/rtf.bs" rtf_roundtrip 2000 || fail=1
run "L4-domain/codec/document/calendar_vcard.bs" calendar_vcard_roundtrip 2000 || fail=1
run "L4-domain/codec/document/html.bs" html_roundtrip 3500 || fail=1
run "L4-domain/codec/document/markdown.bs" markdown_inline 2000 || fail=1
run "L4-domain/codec/barcode/qr.bs" qr 8000 || fail=1
run "L4-domain/font/hub_font_bake.bs" font_bake 3000 || fail=1
run "L4-domain/codec/document/json.bs" json_kv_min 1800 || fail=1
run "L4-domain/codec/document/csv.bs" fmt_csv 1500 || fail=1
run "L4-domain/codec/document/ini.bs" fmt_ini 1500 || fail=1
run "L2-structure/hub_flatbuf.bs" flatbuf 1200 || fail=1
run "L4-domain/media/hub_gfx.bs" gfx_curves 1500 || fail=1
run "L4-domain/gui/hub_font_color.bs" hub_font_color 2200 || fail=1
run "L4-domain/media/hub_audio.bs" audio 1200 || fail=1
run "L4-domain/media/hub_color.bs" color_pack_flow 800 || fail=1
run "L2-structure/hub_fmt.bs" json_escape 8000 || fail=1
run "L4-domain/ai-ml/hub_gguf.bs" gguf 1200 || fail=1
run "L4-domain/ai-ml/hub_ml_safetensors.bs" ml_safetensors 2500 || fail=1
run "L4-domain/ai-ml/hub_ml_onnx.bs" ml_onnx 2000 || fail=1
run "L4-domain/ai-ml/hub_qwen.bs" qwen 3000 || fail=1
run "L4-domain/ai-ml/hub_nn.bs" nn 800 || fail=1
run "L4-domain/ai-ml/hub_bpe.bs" bpe 1800 || fail=1
run "L2-structure/hub_map.bs" hub_map_sorted_flow 1200 || fail=1
run "L4-domain/codec/data/table_csv.bs" fmt_table_csv 1000 || fail=1
run "L6-app/agent/hub_plugin.bs" hub_plugin 1800 || fail=1
run "L6-app/agent/tool_package.bs" tool_package 1800 || fail=1
run "L4-domain/system/hub_file.bs" hub_file_io 1600 || fail=1
run "L4-domain/binary/hub_binary.bs" binary_formats 1200 || fail=1
# 同案覆盖（不重复跑）：L4-domain/binary/hub_elf.bs、hub_pe.bs、hub_binfmt.bs -> binary_formats
# 同案覆盖（不重复跑）：L4-domain/media/hub_gpath.bs -> gfx_curves
# 同案覆盖（不重复跑，只为 module_score 留下基准证据）：
#   L1-base/hub_deflate_enc.bs  -> deflate_roundtrip
#   L1-base/hub_lz4.bs -> lz4_bzip2_roundtrip
#   L1-base/hub_crc32.bs -> zip_roundtrip

if [ "$fail" -ne 0 ]; then
  echo "RESULT: FAIL"
  exit 1
fi
echo "RESULT: PASS"
