| # | 模块 | 层/子域 | 行 | 函数 | 可达 | 头注 | @score | 零引用 | 裸Ptr | 重复(精确/结构) | 最长函数 | 备注 |
|---:|---|---|---:|---:|---|---|---:|---:|---:|---|---:|---|
| 1 | `L1-base/hub_cell.bs` | L1-base | 100 | 10 | used | 8/8 | N | 7 | 10 | 0/2 | 7 | 无@score 零引用70% |
| 2 | `L1-base/hub_crc32.bs` | L1-base | 51 | 1 | used | 8/8 | N | 0 | 1 | 0/0 | 25 | 无@score |
| 3 | `L1-base/hub_deflate.bs` | L1-base | 871 | 28 | used | 8/8 | N | 1 | 12 | 0/0 | 126 | 无@score |
| 4 | `L1-base/hub_deflate_enc.bs` | L1-base | 1288 | 38 | used | 8/8 | N | 0 | 17 | 0/5 | 177 | 无@score |
| 5 | `L1-base/hub_fn.bs` | L1-base | 44 | 0 | used | 8/8 | N | 0 | 0 | 0/0 | 0 | 无@score |
| 6 | `L1-base/hub_handle.bs` | L1-base | 214 | 12 | test-only | 8/8 | N | 12 | 4 | 0/1 | 38 | 无@score 零引用100% |
| 7 | `L1-base/hub_header.bs` | L1-base | 154 | 11 | used | 8/8 | N | 9 | 6 | 0/0 | 13 | 无@score 零引用82% |
| 8 | `L1-base/hub_lz4.bs` | L1-base | 309 | 10 | used | 8/8 | N | 0 | 7 | 0/0 | 85 | 无@score |
| 9 | `L1-base/hub_math.bs` | L1-base | 29 | 2 | used | 8/8 | N | 0 | 0 | 0/0 | 7 | 无@score |
| 10 | `L1-base/hub_meta.bs` | L1-base | 195 | 12 | used | 8/8 | N | 2 | 12 | 0/2 | 20 | 无@score |
| 11 | `L1-base/hub_ptr.bs` | L1-base | 143 | 28 | used | 8/8 | N | 0 | 27 | 0/0 | 7 | 无@score |
| 12 | `L1-base/hub_ref.bs` | L1-base | 132 | 12 | used | 8/8 | N | 8 | 12 | 0/3 | 17 | 无@score 零引用67% |
| 13 | `L1-base/hub_slot.bs` | L1-base | 38 | 6 | used | 8/8 | N | 6 | 6 | 0/4 | 3 | 无@score 零引用100% |
| 14 | `L1-base/hub_text.bs` | L1-base | 786 | 39 | used | 8/8 | Y | 20 | 23 | 2/4 | 45 | 零引用51% |
| 15 | `L1-base/hub_value.bs` | L1-base | 220 | 19 | used | 8/8 | N | 15 | 3 | 0/0 | 22 | 无@score 零引用79% |
| 16 | `L2-structure/hub_array.bs` | L2-structure | 177 | 16 | test-only | 8/8 | N | 12 | 2 | 0/0 | 15 | 无@score 零引用75% |
| 17 | `L2-structure/hub_buffer.bs` | L2-structure | 105 | 8 | used | 8/8 | N | 4 | 3 | 0/1 | 15 | 无@score 零引用50% |
| 18 | `L2-structure/hub_deque.bs` | L2-structure | 101 | 12 | test-only | 8/8 | N | 11 | 7 | 0/1 | 15 | 无@score 零引用92% |
| 19 | `L2-structure/hub_ebml.bs` | L2-structure | 239 | 11 | used | 8/8 | N | 2 | 9 | 0/0 | 27 | 无@score |
| 20 | `L2-structure/hub_flatbuf.bs` | L2-structure | 257 | 23 | used | 8/8 | N | 7 | 23 | 0/1 | 20 | 无@score |
| 21 | `L2-structure/hub_fmt.bs` | L2-structure | 243 | 11 | used | 8/8 | N | 2 | 8 | 0/0 | 75 | 无@score |
| 22 | `L2-structure/hub_heap.bs` | L2-structure | 111 | 11 | test-only | 8/8 | N | 7 | 5 | 0/1 | 15 | 无@score 零引用64% |
| 23 | `L2-structure/hub_intmap.bs` | L2-structure | 282 | 18 | used | 8/8 | N | 3 | 1 | 0/0 | 29 | 无@score |
| 24 | `L2-structure/hub_ir.bs` | L2-structure | 1194 | 80 | used | 8/8 | N | 7 | 77 | 0/4 | 58 | 无@score |
| 25 | `L2-structure/hub_list.bs` | L2-structure | 290 | 23 | test-only | 8/8 | N | 18 | 17 | 0/4 | 24 | 无@score 零引用78% |
| 26 | `L2-structure/hub_map.bs` | L2-structure | 329 | 20 | used | 8/8 | N | 3 | 19 | 0/1 | 29 | 无@score TODO1 |
| 27 | `L2-structure/hub_path.bs` | L2-structure | 453 | 21 | used | 8/8 | Y | 6 | 16 | 1/2 | 74 |  |
| 28 | `L2-structure/hub_set.bs` | L2-structure | 113 | 14 | test-only | 8/8 | N | 7 | 4 | 0/1 | 13 | 无@score TODO1 零引用50% |
| 29 | `L2-structure/hub_slice.bs` | L2-structure | 549 | 32 | used | 8/8 | Y | 13 | 10 | 0/1 | 47 |  |
| 30 | `L2-structure/hub_stack.bs` | L2-structure | 68 | 8 | test-only | 8/8 | N | 7 | 3 | 0/0 | 8 | 无@score 零引用88% |
| 31 | `L2-structure/hub_table.bs` | L2-structure | 163 | 15 | used | 8/8 | N | 3 | 6 | 0/1 | 16 | 无@score |
| 32 | `L2-structure/hub_tree.bs` | L2-structure | 205 | 15 | test-only | 8/8 | N | 10 | 11 | 0/0 | 34 | 无@score 零引用67% |
| 33 | `L3-interaction/hub_command.bs` | L3-interaction | 181 | 10 | test-only | 8/8 | N | 8 | 7 | 0/2 | 18 | 无@score 零引用80% |
| 34 | `L3-interaction/hub_config.bs` | L3-interaction | 130 | 14 | test-only | 8/8 | N | 9 | 8 | 0/1 | 15 | 无@score 零引用64% |
| 35 | `L3-interaction/hub_event.bs` | L3-interaction | 211 | 12 | test-only | 8/8 | N | 11 | 8 | 0/3 | 22 | 无@score 零引用92% |
| 36 | `L3-interaction/hub_log.bs` | L3-interaction | 165 | 13 | used | 8/8 | N | 10 | 8 | 0/0 | 21 | 无@score 零引用77% |
| 37 | `L3-interaction/hub_message.bs` | L3-interaction | 298 | 23 | used | 8/8 | Y | 18 | 14 | 0/2 | 18 | 零引用78% |
| 38 | `L3-interaction/hub_pipeline.bs` | L3-interaction | 84 | 4 | test-only | 8/8 | N | 4 | 2 | 0/1 | 18 | 无@score 零引用100% |
| 39 | `L3-interaction/hub_queue.bs` | L3-interaction | 179 | 10 | used | 8/8 | N | 6 | 4 | 0/0 | 38 | 无@score 零引用60% |
| 40 | `L3-interaction/hub_rpc.bs` | L3-interaction | 360 | 24 | test-only | 8/8 | N | 18 | 13 | 0/3 | 27 | 无@score 零引用75% |
| 41 | `L3-interaction/hub_scheduler.bs` | L3-interaction | 170 | 9 | test-only | 8/8 | N | 9 | 1 | 0/1 | 34 | 无@score 零引用100% |
| 42 | `L3-interaction/hub_statemachine.bs` | L3-interaction | 98 | 6 | test-only | 8/8 | N | 6 | 0 | 0/0 | 20 | 无@score 零引用100% |
| 43 | `L4-domain/ai-ml/hub_autograd.bs` | L4-domain/ai-ml | 1309 | 37 | test-only | 8/8 | N | 28 | 37 | 0/1 | 588 | 无@score 长函数588 零引用76% |
| 44 | `L4-domain/ai-ml/hub_bpe.bs` | L4-domain/ai-ml | 546 | 21 | used | 8/8 | N | 3 | 14 | 0/2 | 88 | 无@score |
| 45 | `L4-domain/ai-ml/hub_gguf.bs` | L4-domain/ai-ml | 1918 | 70 | used | 8/8 | N | 11 | 61 | 0/9 | 281 | 无@score |
| 46 | `L4-domain/ai-ml/hub_jinja.bs` | L4-domain/ai-ml | 3313 | 96 | used | 8/8 | N | 1 | 92 | 0/4 | 403 | 无@score 大文件 长函数403 |
| 47 | `L4-domain/ai-ml/hub_ml_convert.bs` | L4-domain/ai-ml | 104 | 2 | test-only | 8/8 | N | 2 | 2 | 0/0 | 43 | 无@score 零引用100% |
| 48 | `L4-domain/ai-ml/hub_ml_data.bs` | L4-domain/ai-ml | 261 | 10 | test-only | 8/8 | N | 6 | 5 | 0/0 | 78 | 无@score 零引用60% |
| 49 | `L4-domain/ai-ml/hub_ml_model.bs` | L4-domain/ai-ml | 562 | 23 | used | 8/8 | N | 1 | 23 | 1/2 | 140 | 无@score |
| 50 | `L4-domain/ai-ml/hub_ml_onnx.bs` | L4-domain/ai-ml | 397 | 5 | test-only | 8/8 | N | 1 | 5 | 0/0 | 233 | 无@score |
| 51 | `L4-domain/ai-ml/hub_ml_runtime.bs` | L4-domain/ai-ml | 263 | 17 | test-only | 8/8 | N | 11 | 17 | 1/4 | 37 | 无@score 零引用65% |
| 52 | `L4-domain/ai-ml/hub_ml_safetensors.bs` | L4-domain/ai-ml | 360 | 8 | used | 8/8 | N | 0 | 7 | 0/1 | 135 | 无@score |
| 53 | `L4-domain/ai-ml/hub_ml_serve.bs` | L4-domain/ai-ml | 587 | 19 | test-only | 8/8 | N | 1 | 19 | 0/0 | 105 | 无@score |
| 54 | `L4-domain/ai-ml/hub_ml_train.bs` | L4-domain/ai-ml | 815 | 46 | test-only | 8/8 | N | 31 | 22 | 0/3 | 59 | 无@score 零引用67% |
| 55 | `L4-domain/ai-ml/hub_nn.bs` | L4-domain/ai-ml | 393 | 18 | used | 8/8 | N | 5 | 16 | 0/2 | 102 | 无@score |
| 56 | `L4-domain/ai-ml/hub_qwen.bs` | L4-domain/ai-ml | 1176 | 43 | used | 8/8 | N | 8 | 43 | 0/3 | 91 | 无@score |
| 57 | `L4-domain/ai-ml/hub_sparse_tensor.bs` | L4-domain/ai-ml | 583 | 28 | used | 8/8 | N | 11 | 2 | 0/0 | 54 | 无@score |
| 58 | `L4-domain/ai-ml/hub_tensor.bs` | L4-domain/ai-ml | 311 | 28 | used | 8/8 | N | 14 | 9 | 0/0 | 29 | 无@score 零引用50% |
| 59 | `L4-domain/ai-ml/hub_tensor_ops.bs` | L4-domain/ai-ml | 563 | 25 | used | 8/8 | N | 9 | 1 | 0/0 | 70 | 无@score |
| 60 | `L4-domain/binary/hub_binary.bs` | L4-domain/binary | 474 | 27 | used | 8/8 | N | 4 | 25 | 0/2 | 34 | 无@score |
| 61 | `L4-domain/binary/hub_binfmt.bs` | L4-domain/binary | 66 | 2 | test-only | 8/8 | N | 1 | 2 | 0/0 | 32 | 无@score 零引用50% |
| 62 | `L4-domain/binary/hub_elf.bs` | L4-domain/binary | 672 | 19 | used | 8/8 | N | 0 | 14 | 1/1 | 393 | 无@score 长函数393 |
| 63 | `L4-domain/binary/hub_macho.bs` | L4-domain/binary | 383 | 4 | used | 8/8 | N | 0 | 2 | 0/0 | 309 | 无@score 长函数309 |
| 64 | `L4-domain/binary/hub_pe.bs` | L4-domain/binary | 648 | 10 | used | 8/8 | N | 1 | 10 | 1/1 | 175 | 无@score |
| 65 | `L4-domain/codec/audio/aiff.bs` | L4-domain/codec | 372 | 11 | used | 8/8 | N | 1 | 8 | 0/2 | 149 | 无@score |
| 66 | `L4-domain/codec/audio/wav.bs` | L4-domain/codec | 348 | 10 | used | 8/8 | N | 1 | 6 | 0/2 | 139 | 无@score |
| 67 | `L4-domain/codec/barcode/barcode_err.bs` | L4-domain/codec | 38 | 0 | used | 8/8 | N | 0 | 0 | 0/0 | 0 | 无@score TODO1 |
| 68 | `L4-domain/codec/barcode/qr.bs` | L4-domain/codec | 750 | 27 | used | 8/8 | N | 2 | 21 | 0/1 | 109 | 无@score |
| 69 | `L4-domain/codec/barcode/qr_render.bs` | L4-domain/codec | 161 | 6 | test-only | 8/8 | N | 3 | 2 | 0/0 | 34 | 无@score 零引用50% |
| 70 | `L4-domain/codec/barcode/qr_tables.bs` | L4-domain/codec | 882 | 45 | used | 8/8 | N | 7 | 4 | 0/0 | 90 | 无@score |
| 71 | `L4-domain/codec/codec_registry.bs` | L4-domain/codec | 156 | 8 | used | 8/8 | N | 3 | 6 | 0/0 | 28 | 无@score |
| 72 | `L4-domain/codec/data/arrow_encode.bs` | L4-domain/codec | 277 | 10 | test-only | 8/8 | N | 3 | 8 | 0/0 | 38 | 无@score |
| 73 | `L4-domain/codec/data/arrow_encode2.bs` | L4-domain/codec | 786 | 34 | test-only | 8/8 | N | 7 | 34 | 1/1 | 296 | 无@score TODO10 |
| 74 | `L4-domain/codec/data/arrow_stream.bs` | L4-domain/codec | 786 | 9 | test-only | 8/8 | N | 2 | 8 | 0/1 | 339 | 无@score TODO1 长函数339 |
| 75 | `L4-domain/codec/data/avro.bs` | L4-domain/codec | 238 | 11 | test-only | 8/8 | N | 1 | 7 | 1/5 | 74 | 无@score |
| 76 | `L4-domain/codec/data/base64.bs` | L4-domain/codec | 223 | 8 | used | 8/8 | N | 1 | 4 | 0/1 | 75 | 无@score |
| 77 | `L4-domain/codec/data/bson.bs` | L4-domain/codec | 395 | 23 | test-only | 8/8 | N | 1 | 13 | 0/4 | 48 | 无@score |
| 78 | `L4-domain/codec/data/cbor.bs` | L4-domain/codec | 417 | 22 | test-only | 8/8 | N | 1 | 12 | 2/10 | 73 | 无@score |
| 79 | `L4-domain/codec/data/gltf.bs` | L4-domain/codec | 416 | 13 | used | 8/8 | N | 0 | 12 | 0/2 | 117 | 无@score |
| 80 | `L4-domain/codec/data/hub_feather2.bs` | L4-domain/codec | 497 | 26 | test-only | 8/8 | N | 5 | 26 | 1/1 | 112 | 无@score TODO2 |
| 81 | `L4-domain/codec/data/hub_orc.bs` | L4-domain/codec | 941 | 20 | test-only | 0/8 | N | 1 | 18 | 0/0 | 306 | 头注-title,layer,category,description,related,ai_keywords,usage,complexity 无@score 长函数306 |
| 82 | `L4-domain/codec/data/mesh_formats.bs` | L4-domain/codec | 468 | 15 | used | 8/8 | N | 0 | 14 | 3/3 | 139 | 无@score |
| 83 | `L4-domain/codec/data/msgpack.bs` | L4-domain/codec | 418 | 25 | test-only | 8/8 | N | 1 | 13 | 2/10 | 94 | 无@score |
| 84 | `L4-domain/codec/data/parquet.bs` | L4-domain/codec | 149 | 7 | test-only | 8/8 | N | 1 | 5 | 2/3 | 43 | 无@score TODO2 |
| 85 | `L4-domain/codec/data/proto_schema.bs` | L4-domain/codec | 1121 | 61 | test-only | 8/8 | N | 12 | 40 | 0/8 | 83 | 无@score |
| 86 | `L4-domain/codec/data/protobuf.bs` | L4-domain/codec | 351 | 18 | test-only | 8/8 | N | 1 | 13 | 1/7 | 45 | 无@score |
| 87 | `L4-domain/codec/data/table_csv.bs` | L4-domain/codec | 174 | 6 | test-only | 8/8 | N | 1 | 4 | 0/1 | 59 | 无@score |
| 88 | `L4-domain/codec/document/calendar_vcard.bs` | L4-domain/codec | 480 | 23 | used | 8/8 | N | 2 | 20 | 1/5 | 99 | 无@score |
| 89 | `L4-domain/codec/document/csv.bs` | L4-domain/codec | 454 | 14 | used | 8/8 | N | 0 | 10 | 0/2 | 101 | 无@score |
| 90 | `L4-domain/codec/document/doc_json.bs` | L4-domain/codec | 280 | 6 | used | 8/8 | N | 0 | 6 | 0/0 | 63 | 无@score |
| 91 | `L4-domain/codec/document/dxf.bs` | L4-domain/codec | 3743 | 151 | used | 8/8 | N | 3 | 92 | 6/13 | 129 | 无@score 大文件 |
| 92 | `L4-domain/codec/document/epub.bs` | L4-domain/codec | 636 | 17 | used | 8/8 | N | 1 | 16 | 1/2 | 105 | 无@score |
| 93 | `L4-domain/codec/document/feed.bs` | L4-domain/codec | 215 | 8 | used | 8/8 | N | 2 | 6 | 1/5 | 69 | 无@score |
| 94 | `L4-domain/codec/document/html.bs` | L4-domain/codec | 966 | 26 | used | 8/8 | N | 0 | 22 | 2/5 | 192 | 无@score |
| 95 | `L4-domain/codec/document/ini.bs` | L4-domain/codec | 155 | 6 | used | 8/8 | N | 1 | 5 | 0/1 | 41 | 无@score |
| 96 | `L4-domain/codec/document/ipynb.bs` | L4-domain/codec | 247 | 11 | used | 8/8 | N | 1 | 10 | 0/5 | 68 | 无@score TODO3 |
| 97 | `L4-domain/codec/document/json.bs` | L4-domain/codec | 903 | 25 | used | 8/8 | N | 0 | 17 | 0/4 | 94 | 无@score TODO1 |
| 98 | `L4-domain/codec/document/json5.bs` | L4-domain/codec | 308 | 8 | used | 8/8 | N | 0 | 2 | 1/3 | 177 | 无@score |
| 99 | `L4-domain/codec/document/latex.bs` | L4-domain/codec | 797 | 24 | used | 8/8 | N | 0 | 22 | 2/5 | 198 | 无@score |
| 100 | `L4-domain/codec/document/lightweight_markup.bs` | L4-domain/codec | 385 | 12 | used | 8/8 | N | 0 | 10 | 2/5 | 70 | 无@score |
| 101 | `L4-domain/codec/document/markdown.bs` | L4-domain/codec | 702 | 18 | used | 8/8 | N | 0 | 14 | 2/4 | 169 | 无@score |
| 102 | `L4-domain/codec/document/md_variants.bs` | L4-domain/codec | 430 | 17 | used | 8/8 | N | 1 | 14 | 2/5 | 112 | 无@score |
| 103 | `L4-domain/codec/document/mermaid.bs` | L4-domain/codec | 1003 | 56 | used | 8/8 | N | 0 | 24 | 4/8 | 54 | 无@score |
| 104 | `L4-domain/codec/document/odf_formats.bs` | L4-domain/codec | 1755 | 71 | used | 8/8 | N | 9 | 55 | 5/16 | 153 | 无@score |
| 105 | `L4-domain/codec/document/office_formats.bs` | L4-domain/codec | 4045 | 114 | used | 8/8 | N | 6 | 103 | 5/10 | 220 | 无@score TODO1 大文件 |
| 106 | `L4-domain/codec/document/ooxml_util.bs` | L4-domain/codec | 287 | 15 | used | 8/8 | N | 1 | 12 | 2/3 | 65 | 无@score |
| 107 | `L4-domain/codec/document/pdf.bs` | L4-domain/codec | 5785 | 161 | used | 8/8 | N | 2 | 137 | 4/8 | 388 | 无@score TODO2 大文件 长函数388 |
| 108 | `L4-domain/codec/document/roff.bs` | L4-domain/codec | 365 | 14 | used | 8/8 | N | 2 | 11 | 1/6 | 107 | 无@score TODO3 |
| 109 | `L4-domain/codec/document/rst.bs` | L4-domain/codec | 877 | 26 | used | 8/8 | N | 0 | 19 | 3/7 | 245 | 无@score |
| 110 | `L4-domain/codec/document/rst_inline.bs` | L4-domain/codec | 215 | 5 | used | 8/8 | N | 1 | 5 | 0/0 | 123 | 无@score |
| 111 | `L4-domain/codec/document/rtf.bs` | L4-domain/codec | 339 | 11 | used | 8/8 | N | 1 | 7 | 3/4 | 152 | 无@score |
| 112 | `L4-domain/codec/document/subtitle.bs` | L4-domain/codec | 415 | 22 | used | 8/8 | N | 2 | 18 | 0/3 | 100 | 无@score |
| 113 | `L4-domain/codec/document/svg.bs` | L4-domain/codec | 2632 | 74 | used | 8/8 | N | 0 | 38 | 2/6 | 241 | 无@score 大文件 |
| 114 | `L4-domain/codec/document/table_md.bs` | L4-domain/codec | 306 | 11 | used | 8/8 | N | 1 | 10 | 1/2 | 58 | 无@score |
| 115 | `L4-domain/codec/document/text_formats.bs` | L4-domain/codec | 399 | 31 | used | 8/8 | N | 5 | 25 | 2/8 | 54 | 无@score |
| 116 | `L4-domain/codec/document/toml.bs` | L4-domain/codec | 327 | 9 | used | 8/8 | N | 0 | 7 | 1/4 | 102 | 无@score TODO1 |
| 117 | `L4-domain/codec/document/web_formats.bs` | L4-domain/codec | 483 | 21 | used | 8/8 | N | 3 | 16 | 2/5 | 83 | 无@score |
| 118 | `L4-domain/codec/document/xml.bs` | L4-domain/codec | 802 | 29 | used | 8/8 | N | 1 | 22 | 2/6 | 149 | 无@score |
| 119 | `L4-domain/codec/document/yaml.bs` | L4-domain/codec | 788 | 33 | used | 8/8 | N | 1 | 20 | 2/5 | 91 | 无@score |
| 120 | `L4-domain/codec/image/bmp.bs` | L4-domain/codec | 275 | 8 | used | 8/8 | N | 1 | 4 | 1/2 | 73 | 无@score |
| 121 | `L4-domain/codec/image/gif.bs` | L4-domain/codec | 733 | 15 | used | 8/8 | N | 1 | 12 | 0/3 | 197 | 无@score |
| 122 | `L4-domain/codec/image/ico.bs` | L4-domain/codec | 231 | 8 | used | 8/8 | N | 1 | 4 | 2/3 | 55 | 无@score |
| 123 | `L4-domain/codec/image/jpeg.bs` | L4-domain/codec | 6994 | 117 | used | 4/8 | N | 5 | 91 | 0/7 | 753 | 头注-related,ai_keywords,usage,complexity 无@score TODO1 大文件 长函数753 |
| 124 | `L4-domain/codec/image/png.bs` | L4-domain/codec | 995 | 20 | used | 8/8 | N | 2 | 13 | 0/1 | 367 | 无@score TODO1 长函数367 |
| 125 | `L4-domain/codec/image/pnm.bs` | L4-domain/codec | 314 | 10 | used | 8/8 | N | 1 | 6 | 0/0 | 61 | 无@score |
| 126 | `L4-domain/codec/image/tiff.bs` | L4-domain/codec | 777 | 22 | used | 8/8 | N | 1 | 16 | 2/5 | 198 | 无@score |
| 127 | `L4-domain/codec/video/anim_gif.bs` | L4-domain/codec | 620 | 11 | used | 7/8 | N | 1 | 9 | 2/3 | 162 | 头注-ai_keywords 无@score |
| 128 | `L4-domain/codec/video/apng.bs` | L4-domain/codec | 774 | 12 | used | 7/8 | N | 1 | 9 | 2/3 | 160 | 头注-ai_keywords 无@score |
| 129 | `L4-domain/codec/video/ass.bs` | L4-domain/codec | 518 | 13 | used | 8/8 | N | 1 | 11 | 1/2 | 97 | 无@score |
| 130 | `L4-domain/codec/video/avi.bs` | L4-domain/codec | 1132 | 41 | used | 8/8 | N | 2 | 36 | 6/9 | 295 | 无@score |
| 131 | `L4-domain/codec/video/mkv.bs` | L4-domain/codec | 2138 | 74 | used | 8/8 | N | 3 | 65 | 5/13 | 368 | 无@score TODO2 大文件 长函数368 |
| 132 | `L4-domain/codec/video/mp4.bs` | L4-domain/codec | 2203 | 71 | used | 8/8 | N | 6 | 68 | 7/11 | 403 | 无@score 大文件 长函数403 |
| 133 | `L4-domain/codec/video/srt.bs` | L4-domain/codec | 313 | 8 | used | 8/8 | N | 1 | 6 | 0/2 | 89 | 无@score |
| 134 | `L4-domain/codec/video/timed_text.bs` | L4-domain/codec | 557 | 17 | used | 8/8 | N | 0 | 16 | 0/0 | 99 | 无@score |
| 135 | `L4-domain/codec/video/ttml.bs` | L4-domain/codec | 646 | 19 | used | 8/8 | N | 1 | 15 | 2/3 | 94 | 无@score |
| 136 | `L4-domain/codec/video/vtt.bs` | L4-domain/codec | 347 | 8 | used | 8/8 | N | 1 | 6 | 0/2 | 84 | 无@score |
| 137 | `L4-domain/compiler/codegen.bs` | L4-domain/compiler | 21 | 1 | entry | 7/8 | N | 1 | 0 | 0/0 | 2 | 头注-complexity 无@score 零引用100% |
| 138 | `L4-domain/compiler/codegencore.bs` | L4-domain/compiler | 2651 | 82 | used | 6/8 | N | 0 | 29 | 0/1 | 240 | 头注-usage,complexity 无@score 大文件 |
| 139 | `L4-domain/compiler/lexcore.bs` | L4-domain/compiler | 853 | 34 | used | 8/8 | N | 0 | 4 | 1/2 | 201 | 无@score |
| 140 | `L4-domain/compiler/lexer.bs` | L4-domain/compiler | 182 | 3 | entry | 8/8 | N | 1 | 2 | 0/0 | 121 | 无@score |
| 141 | `L4-domain/compiler/parser.bs` | L4-domain/compiler | 78 | 4 | entry | 7/8 | N | 1 | 2 | 1/1 | 34 | 头注-complexity 无@score |
| 142 | `L4-domain/compiler/parsercore.bs` | L4-domain/compiler | 2277 | 113 | used | 7/8 | N | 4 | 55 | 1/3 | 122 | 头注-complexity 无@score TODO2 大文件 |
| 143 | `L4-domain/compiler/sema.bs` | L4-domain/compiler | 14 | 1 | entry | 7/8 | N | 1 | 0 | 0/0 | 2 | 头注-complexity 无@score 零引用100% |
| 144 | `L4-domain/compiler/semacore.bs` | L4-domain/compiler | 4449 | 126 | used | 6/8 | N | 8 | 76 | 0/7 | 900 | 头注-usage,complexity 无@score 大文件 长函数900 |
| 145 | `L4-domain/compression/hub_bzip2.bs` | L4-domain/compression | 639 | 5 | used | 8/8 | N | 2 | 4 | 0/0 | 507 | 无@score 长函数507 |
| 146 | `L4-domain/compression/hub_bzip2_enc.bs` | L4-domain/compression | 487 | 9 | used | 8/8 | N | 1 | 5 | 0/0 | 267 | 无@score |
| 147 | `L4-domain/compression/hub_gzip.bs` | L4-domain/compression | 258 | 7 | test-only | 8/8 | N | 2 | 5 | 0/2 | 51 | 无@score |
| 148 | `L4-domain/compression/hub_lz4_frame.bs` | L4-domain/compression | 371 | 8 | test-only | 8/8 | N | 2 | 7 | 0/0 | 114 | 无@score |
| 149 | `L4-domain/compression/hub_zip.bs` | L4-domain/compression | 726 | 20 | used | 8/8 | N | 2 | 13 | 0/2 | 156 | 无@score TODO1 |
| 150 | `L4-domain/crypto/hub_aes.bs` | L4-domain/crypto | 374 | 19 | used | 8/8 | N | 1 | 17 | 0/0 | 45 | 无@score TODO1 |
| 151 | `L4-domain/crypto/hub_asn1.bs` | L4-domain/crypto | 439 | 21 | used | 8/8 | N | 5 | 19 | 0/0 | 77 | 无@score |
| 152 | `L4-domain/crypto/hub_bn.bs` | L4-domain/crypto | 644 | 33 | used | 8/8 | N | 0 | 31 | 0/1 | 67 | 无@score |
| 153 | `L4-domain/crypto/hub_chain.bs` | L4-domain/crypto | 555 | 17 | used | 8/8 | N | 1 | 17 | 2/3 | 121 | 无@score |
| 154 | `L4-domain/crypto/hub_crerr.bs` | L4-domain/crypto | 46 | 0 | used | 8/8 | N | 0 | 0 | 0/0 | 0 | 无@score |
| 155 | `L4-domain/crypto/hub_gcm.bs` | L4-domain/crypto | 488 | 26 | used | 8/8 | N | 0 | 26 | 0/0 | 52 | 无@score |
| 156 | `L4-domain/crypto/hub_hash.bs` | L4-domain/crypto | 185 | 10 | used | 8/8 | N | 7 | 5 | 0/0 | 22 | 无@score 零引用70% |
| 157 | `L4-domain/crypto/hub_hkdf.bs` | L4-domain/crypto | 102 | 2 | used | 8/8 | N | 0 | 2 | 0/0 | 56 | 无@score |
| 158 | `L4-domain/crypto/hub_hmac.bs` | L4-domain/crypto | 209 | 9 | used | 8/8 | N | 1 | 8 | 0/0 | 28 | 无@score |
| 159 | `L4-domain/crypto/hub_host.bs` | L4-domain/crypto | 355 | 14 | used | 8/8 | N | 1 | 11 | 1/3 | 60 | 无@score |
| 160 | `L4-domain/crypto/hub_md5.bs` | L4-domain/crypto | 189 | 6 | used | 8/8 | N | 1 | 4 | 0/0 | 116 | 无@score |
| 161 | `L4-domain/crypto/hub_p256.bs` | L4-domain/crypto | 490 | 13 | used | 7/8 | N | 0 | 13 | 0/0 | 111 | 头注-usage 无@score |
| 162 | `L4-domain/crypto/hub_rc4.bs` | L4-domain/crypto | 52 | 1 | used | 8/8 | N | 0 | 1 | 0/0 | 37 | 无@score |
| 163 | `L4-domain/crypto/hub_rsa.bs` | L4-domain/crypto | 289 | 12 | used | 8/8 | N | 1 | 12 | 0/2 | 55 | 无@score |
| 164 | `L4-domain/crypto/hub_rsapss.bs` | L4-domain/crypto | 160 | 3 | used | 8/8 | N | 0 | 3 | 0/0 | 94 | 无@score |
| 165 | `L4-domain/crypto/hub_sha2.bs` | L4-domain/crypto | 538 | 23 | used | 8/8 | N | 0 | 19 | 0/1 | 54 | 无@score |
| 166 | `L4-domain/crypto/hub_tls_session.bs` | L4-domain/crypto | 62 | 2 | used | 8/8 | N | 2 | 1 | 0/0 | 13 | 无@score 零引用100% |
| 167 | `L4-domain/crypto/hub_trust.bs` | L4-domain/crypto | 574 | 26 | used | 8/8 | N | 2 | 24 | 2/4 | 84 | 无@score |
| 168 | `L4-domain/crypto/hub_x509.bs` | L4-domain/crypto | 603 | 11 | used | 8/8 | N | 1 | 10 | 1/1 | 207 | 无@score |
| 169 | `L4-domain/crypto/sha1.bs` | L4-domain/crypto | 133 | 1 | used | 8/8 | N | 0 | 1 | 0/0 | 120 | 无@score |
| 170 | `L4-domain/crypto/tls13_certverify.bs` | L4-domain/crypto | 294 | 9 | used | 8/8 | N | 1 | 9 | 0/0 | 52 | 无@score |
| 171 | `L4-domain/crypto/tls13_clientauth.bs` | L4-domain/crypto | 184 | 5 | test-only | 7/8 | N | 3 | 5 | 0/0 | 60 | 头注-usage 无@score 零引用60% |
| 172 | `L4-domain/crypto/tls13_clienthello.bs` | L4-domain/crypto | 142 | 4 | used | 8/8 | N | 0 | 4 | 0/0 | 101 | 无@score |
| 173 | `L4-domain/crypto/tls13_finished.bs` | L4-domain/crypto | 97 | 4 | used | 8/8 | N | 1 | 4 | 0/0 | 28 | 无@score |
| 174 | `L4-domain/crypto/tls13_handshake.bs` | L4-domain/crypto | 294 | 10 | used | 8/8 | N | 1 | 10 | 0/0 | 92 | 无@score |
| 175 | `L4-domain/crypto/tls13_hrr.bs` | L4-domain/crypto | 165 | 4 | used | 8/8 | N | 1 | 4 | 0/0 | 53 | 无@score |
| 176 | `L4-domain/crypto/tls13_keys.bs` | L4-domain/crypto | 70 | 3 | used | 8/8 | N | 0 | 2 | 0/0 | 35 | 无@score |
| 177 | `L4-domain/crypto/tls13_record.bs` | L4-domain/crypto | 129 | 5 | used | 8/8 | N | 2 | 5 | 0/0 | 43 | 无@score |
| 178 | `L4-domain/crypto/tls13_serverhello.bs` | L4-domain/crypto | 159 | 2 | used | 8/8 | N | 0 | 2 | 0/0 | 110 | 无@score |
| 179 | `L4-domain/crypto/tls13_ticket.bs` | L4-domain/crypto | 79 | 3 | test-only | 6/8 | N | 3 | 2 | 0/0 | 38 | 头注-related,usage 无@score 零引用100% |
| 180 | `L4-domain/crypto/tls_consts.bs` | L4-domain/crypto | 70 | 0 | used | 8/8 | N | 0 | 0 | 0/0 | 0 | 无@score |
| 181 | `L4-domain/crypto/tls_entropy.bs` | L4-domain/crypto | 48 | 2 | used | 8/8 | N | 0 | 2 | 0/0 | 8 | 无@score |
| 182 | `L4-domain/crypto/tls_handshake.bs` | L4-domain/crypto | 1447 | 67 | used | 8/8 | N | 12 | 67 | 0/2 | 94 | 无@score |
| 183 | `L4-domain/crypto/tls_prf.bs` | L4-domain/crypto | 114 | 3 | used | 8/8 | N | 0 | 3 | 0/0 | 54 | 无@score |
| 184 | `L4-domain/crypto/tls_record.bs` | L4-domain/crypto | 275 | 15 | used | 8/8 | N | 3 | 15 | 0/1 | 35 | 无@score |
| 185 | `L4-domain/document/doc_layout.bs` | L4-domain/document | 891 | 23 | used | 8/8 | N | 4 | 17 | 1/3 | 289 | 无@score |
| 186 | `L4-domain/document/doc_normalize.bs` | L4-domain/document | 685 | 27 | used | 8/8 | N | 0 | 26 | 3/7 | 118 | 无@score |
| 187 | `L4-domain/document/doc_vector.bs` | L4-domain/document | 812 | 43 | used | 8/8 | N | 2 | 40 | 1/2 | 89 | 无@score |
| 188 | `L4-domain/document/hub_document.bs` | L4-domain/document | 369 | 30 | used | 8/8 | N | 12 | 18 | 0/2 | 34 | 无@score |
| 189 | `L4-domain/document/hub_kv.bs` | L4-domain/document | 108 | 14 | used | 8/8 | N | 9 | 11 | 0/3 | 8 | 无@score 零引用64% |
| 190 | `L4-domain/font/hub_font.bs` | L4-domain/font | 160 | 14 | used | 8/8 | N | 2 | 8 | 0/0 | 20 | 无@score |
| 191 | `L4-domain/font/hub_font_bake.bs` | L4-domain/font | 307 | 18 | used | 8/8 | N | 7 | 16 | 0/2 | 54 | 无@score TODO1 |
| 192 | `L4-domain/font/hub_font_colr.bs` | L4-domain/font | 439 | 11 | used | 8/8 | N | 0 | 6 | 0/0 | 92 | 无@score |
| 193 | `L4-domain/font/hub_font_draw.bs` | L4-domain/font | 135 | 2 | used | 8/8 | N | 0 | 2 | 0/0 | 51 | 无@score TODO2 |
| 194 | `L4-domain/font/hub_font_render.bs` | L4-domain/font | 676 | 34 | used | 8/8 | N | 8 | 29 | 1/14 | 74 | 无@score |
| 195 | `L4-domain/font/hub_text_wrap.bs` | L4-domain/font | 505 | 24 | used | 8/8 | N | 4 | 17 | 0/1 | 100 | 无@score |
| 196 | `L4-domain/font/hub_truetype.bs` | L4-domain/font | 750 | 39 | used | 7/8 | N | 11 | 3 | 0/3 | 136 | 头注-complexity 无@score |
| 197 | `L4-domain/gui/gui_backend.bs` | L4-domain/gui | 641 | 42 | used | 7/8 | Y | 11 | 31 | 0/8 | 68 | 头注-ai_keywords |
| 198 | `L4-domain/gui/gui_doc_view.bs` | L4-domain/gui | 86 | 4 | test-only | 8/8 | N | 1 | 4 | 0/0 | 31 | 无@score TODO1 |
| 199 | `L4-domain/gui/gui_fontset.bs` | L4-domain/gui | 1076 | 45 | used | 8/8 | N | 17 | 42 | 0/13 | 73 | 无@score TODO22 |
| 200 | `L4-domain/gui/gui_frame.bs` | L4-domain/gui | 1395 | 60 | used | 8/8 | N | 15 | 40 | 0/2 | 194 | 无@score TODO1 |
| 201 | `L4-domain/gui/gui_icon.bs` | L4-domain/gui | 811 | 25 | used | 8/8 | N | 1 | 25 | 0/2 | 91 | 无@score TODO2 |
| 202 | `L4-domain/gui/gui_interact.bs` | L4-domain/gui | 2618 | 99 | used | 8/8 | N | 1 | 95 | 1/3 | 214 | 无@score TODO2 大文件 |
| 203 | `L4-domain/gui/gui_layout.bs` | L4-domain/gui | 887 | 44 | used | 8/8 | N | 10 | 43 | 0/12 | 410 | 无@score TODO1 长函数410 |
| 204 | `L4-domain/gui/gui_surface.bs` | L4-domain/gui | 4037 | 130 | used | 8/8 | N | 5 | 106 | 1/8 | 183 | 无@score TODO7 大文件 |
| 205 | `L4-domain/gui/gui_svg.bs` | L4-domain/gui | 1673 | 36 | used | 8/8 | N | 1 | 20 | 0/0 | 380 | 无@score 长函数380 |
| 206 | `L4-domain/gui/gui_text.bs` | L4-domain/gui | 330 | 19 | used | 8/8 | N | 7 | 16 | 0/8 | 86 | 无@score |
| 207 | `L4-domain/gui/gui_theme.bs` | L4-domain/gui | 732 | 29 | used | 8/8 | N | 3 | 26 | 0/3 | 95 | 无@score |
| 208 | `L4-domain/gui/gui_view3d.bs` | L4-domain/gui | 184 | 6 | used | 8/8 | N | 0 | 4 | 0/0 | 64 | 无@score |
| 209 | `L4-domain/gui/gui_widget.bs` | L4-domain/gui | 1065 | 65 | used | 8/8 | N | 16 | 58 | 0/8 | 84 | 无@score TODO5 |
| 210 | `L4-domain/gui/hub_font_color.bs` | L4-domain/gui | 187 | 4 | used | 8/8 | N | 1 | 0 | 0/0 | 103 | 无@score |
| 211 | `L4-domain/gui/hub_imagedoc.bs` | L4-domain/gui | 3301 | 181 | used | 8/8 | N | 5 | 156 | 0/18 | 162 | 无@score TODO1 大文件 |
| 212 | `L4-domain/gui/hub_timeline_render.bs` | L4-domain/gui | 397 | 15 | used | 8/8 | N | 0 | 12 | 1/1 | 93 | 无@score |
| 213 | `L4-domain/media/hub_audio.bs` | L4-domain/media | 484 | 28 | used | 8/8 | N | 5 | 3 | 0/2 | 45 | 无@score |
| 214 | `L4-domain/media/hub_camera.bs` | L4-domain/media | 193 | 14 | used | 8/8 | N | 2 | 14 | 2/2 | 35 | 无@score |
| 215 | `L4-domain/media/hub_color.bs` | L4-domain/media | 276 | 31 | used | 8/8 | N | 19 | 11 | 0/0 | 21 | 无@score 零引用61% |
| 216 | `L4-domain/media/hub_gfx.bs` | L4-domain/media | 1344 | 63 | used | 8/8 | N | 5 | 22 | 0/1 | 152 | 无@score |
| 217 | `L4-domain/media/hub_gpath.bs` | L4-domain/media | 298 | 23 | used | 8/8 | N | 4 | 1 | 0/2 | 37 | 无@score |
| 218 | `L4-domain/media/hub_image.bs` | L4-domain/media | 424 | 18 | used | 8/8 | N | 9 | 1 | 0/0 | 109 | 无@score 零引用50% |
| 219 | `L4-domain/media/hub_image_fx.bs` | L4-domain/media | 504 | 22 | used | 8/8 | N | 11 | 2 | 1/1 | 53 | 无@score 零引用50% |
| 220 | `L4-domain/media/hub_layer.bs` | L4-domain/media | 297 | 23 | used | 8/8 | N | 18 | 17 | 0/8 | 47 | 无@score 零引用78% |
| 221 | `L4-domain/media/hub_mat4.bs` | L4-domain/media | 215 | 15 | used | 8/8 | N | 3 | 15 | 0/2 | 32 | 无@score |
| 222 | `L4-domain/media/hub_mesh.bs` | L4-domain/media | 165 | 11 | used | 8/8 | N | 0 | 11 | 0/0 | 41 | 无@score |
| 223 | `L4-domain/media/hub_mesh_render.bs` | L4-domain/media | 103 | 1 | used | 8/8 | N | 0 | 1 | 0/0 | 79 | 无@score |
| 224 | `L4-domain/media/hub_render.bs` | L4-domain/media | 939 | 20 | used | 8/8 | N | 9 | 7 | 0/0 | 235 | 无@score |
| 225 | `L4-domain/media/hub_scene2d.bs` | L4-domain/media | 134 | 4 | test-only | 8/8 | N | 1 | 3 | 0/1 | 80 | 无@score |
| 226 | `L4-domain/media/hub_scene3d.bs` | L4-domain/media | 197 | 13 | used | 8/8 | N | 2 | 13 | 0/0 | 29 | 无@score |
| 227 | `L4-domain/media/hub_scene_render.bs` | L4-domain/media | 213 | 3 | used | 8/8 | N | 0 | 3 | 0/0 | 165 | 无@score |
| 228 | `L4-domain/media/hub_sdf.bs` | L4-domain/media | 8607 | 339 | used | 8/8 | N | 43 | 248 | 2/16 | 428 | 无@score 大文件 长函数428 |
| 229 | `L4-domain/media/hub_shape.bs` | L4-domain/media | 249 | 9 | used | 7/8 | N | 8 | 0 | 0/1 | 58 | 头注-complexity 无@score 零引用89% |
| 230 | `L4-domain/media/hub_subtitle.bs` | L4-domain/media | 496 | 22 | used | 8/8 | N | 5 | 21 | 0/0 | 44 | 无@score |
| 231 | `L4-domain/media/hub_timeline.bs` | L4-domain/media | 344 | 17 | used | 8/8 | N | 0 | 17 | 0/2 | 49 | 无@score |
| 232 | `L4-domain/media/hub_video.bs` | L4-domain/media | 712 | 36 | used | 8/8 | N | 15 | 7 | 0/0 | 79 | 无@score TODO1 |
| 233 | `L4-domain/media/hub_video_fx.bs` | L4-domain/media | 502 | 10 | used | 8/8 | N | 4 | 1 | 0/0 | 128 | 无@score |
| 234 | `L4-domain/network/hub_dns.bs` | L4-domain/network | 226 | 6 | used | 8/8 | N | 1 | 2 | 0/0 | 52 | 无@score |
| 235 | `L4-domain/network/hub_ftp.bs` | L4-domain/network | 649 | 27 | used | 8/8 | N | 8 | 27 | 0/5 | 80 | 无@score |
| 236 | `L4-domain/network/hub_hpack.bs` | L4-domain/network | 625 | 13 | used | 8/8 | N | 1 | 12 | 0/0 | 210 | 无@score TODO1 |
| 237 | `L4-domain/network/hub_http.bs` | L4-domain/network | 559 | 26 | used | 8/8 | N | 10 | 24 | 1/4 | 74 | 无@score |
| 238 | `L4-domain/network/hub_http2.bs` | L4-domain/network | 580 | 40 | test-only | 8/8 | N | 17 | 18 | 0/0 | 66 | 无@score |
| 239 | `L4-domain/network/hub_imap.bs` | L4-domain/network | 543 | 20 | used | 8/8 | N | 4 | 19 | 0/2 | 44 | 无@score |
| 240 | `L4-domain/network/hub_jsonrpc.bs` | L4-domain/network | 397 | 8 | test-only | 8/8 | N | 5 | 8 | 0/0 | 122 | 无@score 零引用62% |
| 241 | `L4-domain/network/hub_mqtt.bs` | L4-domain/network | 737 | 38 | used | 8/8 | N | 9 | 37 | 0/1 | 56 | 无@score |
| 242 | `L4-domain/network/hub_notify.bs` | L4-domain/network | 148 | 3 | used | 8/8 | N | 0 | 1 | 0/0 | 58 | 无@score |
| 243 | `L4-domain/network/hub_pop3.bs` | L4-domain/network | 467 | 22 | used | 8/8 | N | 7 | 22 | 0/6 | 54 | 无@score |
| 244 | `L4-domain/network/hub_redis.bs` | L4-domain/network | 656 | 32 | used | 8/8 | N | 5 | 31 | 0/3 | 101 | 无@score |
| 245 | `L4-domain/network/hub_smtp.bs` | L4-domain/network | 587 | 22 | used | 8/8 | N | 2 | 19 | 0/0 | 48 | 无@score |
| 246 | `L4-domain/network/hub_sse.bs` | L4-domain/network | 550 | 8 | test-only | 8/8 | N | 6 | 8 | 0/1 | 196 | 无@score 零引用75% |
| 247 | `L4-domain/network/hub_ssh.bs` | L4-domain/network | 330 | 16 | used | 8/8 | N | 7 | 15 | 0/0 | 34 | 无@score |
| 248 | `L4-domain/network/hub_ssh_auth.bs` | L4-domain/network | 209 | 10 | test-only | 0/8 | N | 7 | 10 | 0/0 | 34 | 头注-title,layer,category,description,related,ai_keywords,usage,complexity 无@score // 零引用70% |
| 249 | `L4-domain/network/hub_ssh_cipher.bs` | L4-domain/network | 180 | 6 | test-only | 0/8 | N | 2 | 6 | 0/0 | 50 | 头注-title,layer,category,description,related,ai_keywords,usage,complexity 无@score // |
| 250 | `L4-domain/network/hub_ssh_crypto.bs` | L4-domain/network | 154 | 8 | used | 8/8 | N | 2 | 8 | 0/0 | 82 | 无@score |
| 251 | `L4-domain/network/hub_ssh_hostkey.bs` | L4-domain/network | 179 | 4 | test-only | 8/8 | N | 1 | 4 | 0/0 | 51 | 无@score |
| 252 | `L4-domain/network/hub_ssh_kex.bs` | L4-domain/network | 144 | 6 | test-only | 6/8 | N | 4 | 6 | 0/0 | 29 | 头注-related,usage 无@score 零引用67% |
| 253 | `L4-domain/network/hub_ssh_proto.bs` | L4-domain/network | 1034 | 27 | draft | 8/8 | N | 11 | 27 | 0/0 | 151 | 无@score TODO2 |
| 254 | `L4-domain/network/hub_ssh_transport.bs` | L4-domain/network | 340 | 14 | used | 8/8 | N | 4 | 14 | 1/3 | 39 | 无@score |
| 255 | `L4-domain/network/hub_tcp_socket.bs` | L4-domain/network | 146 | 11 | used | 8/8 | N | 6 | 6 | 3/3 | 29 | 无@score 零引用55% |
| 256 | `L4-domain/network/hub_tls13_con.bs` | L4-domain/network | 859 | 23 | used | 8/8 | N | 1 | 22 | 1/3 | 334 | 无@score 长函数334 |
| 257 | `L4-domain/network/hub_tls_con.bs` | L4-domain/network | 478 | 17 | used | 8/8 | N | 2 | 15 | 1/2 | 66 | 无@score |
| 258 | `L4-domain/network/hub_tls_recv_http.bs` | L4-domain/network | 97 | 3 | used | 8/8 | N | 0 | 3 | 0/0 | 41 | 无@score |
| 259 | `L4-domain/network/hub_url.bs` | L4-domain/network | 208 | 5 | used | 8/8 | N | 1 | 2 | 0/0 | 98 | 无@score |
| 260 | `L4-domain/network/hub_web_socket.bs` | L4-domain/network | 279 | 9 | used | 8/8 | N | 3 | 9 | 0/3 | 83 | 无@score |
| 261 | `L4-domain/network/hub_ws_server.bs` | L4-domain/network | 459 | 11 | used | 8/8 | N | 2 | 9 | 0/1 | 138 | 无@score |
| 262 | `L4-domain/network/net_common.bs` | L4-domain/network | 199 | 9 | used | 8/8 | N | 0 | 4 | 0/0 | 28 | 无@score |
| 263 | `L4-domain/network/ssh_crypto_adapt.bs` | L4-domain/network | 278 | 17 | used | 6/8 | N | 0 | 15 | 0/0 | 40 | 头注-usage,complexity 无@score |
| 264 | `L4-domain/network/tls_session_ops.bs` | L4-domain/network | 108 | 15 | test-only | 8/8 | N | 15 | 9 | 3/3 | 21 | 无@score 零引用100% |
| 265 | `L4-domain/system/hub_cli.bs` | L4-domain/system | 243 | 8 | used | 8/8 | N | 0 | 8 | 0/0 | 59 | 无@score |
| 266 | `L4-domain/system/hub_datetime.bs` | L4-domain/system | 69 | 10 | used | 8/8 | N | 9 | 2 | 0/0 | 9 | 无@score 零引用90% |
| 267 | `L4-domain/system/hub_file.bs` | L4-domain/system | 235 | 15 | used | 8/8 | N | 6 | 12 | 0/1 | 35 | 无@score |
| 268 | `L4-domain/system/hub_linebuf.bs` | L4-domain/system | 118 | 7 | used | 8/8 | N | 1 | 7 | 0/1 | 32 | 无@score |
| 269 | `L4-domain/system/hub_process.bs` | L4-domain/system | 552 | 21 | used | 8/8 | N | 7 | 15 | 2/2 | 91 | 无@score |
| 270 | `L4-domain/system/hub_thread.bs` | L4-domain/system | 102 | 13 | used | 8/8 | N | 2 | 13 | 0/0 | 21 | 无@score |
| 271 | `L5-pipe/compile_pipe.bs` | L5-pipe | 534 | 25 | used | 8/8 | N | 1 | 20 | 0/1 | 38 | 无@score |
| 272 | `L5-pipe/doc_pipe.bs` | L5-pipe | 446 | 18 | used | 8/8 | Y | 9 | 12 | 0/1 | 52 | 零引用50% |
| 273 | `L5-pipe/lsp_pipe.bs` | L5-pipe | 1004 | 54 | used | 8/8 | N | 1 | 51 | 3/6 | 72 | 无@score |
| 274 | `L5-pipe/net_pipe.bs` | L5-pipe | 1226 | 74 | test-only | 8/8 | N | 7 | 67 | 0/4 | 50 | 无@score TODO5 |
| 275 | `L5-pipe/render_pipe.bs` | L5-pipe | 542 | 17 | used | 8/8 | N | 1 | 16 | 1/2 | 63 | 无@score TODO1 |
| 276 | `L5-pipe/renderdocpipe.bs` | L5-pipe | 2173 | 79 | used | 7/8 | N | 2 | 74 | 5/5 | 147 | 头注-ai_keywords 无@score TODO1 大文件 |
| 277 | `L6-app/agent/acp.bs` | L6-app/agent | 229 | 10 | used | 8/8 | Y | 7 | 6 | 0/0 | 28 | TODO3 零引用70% |
| 278 | `L6-app/agent/acp_agent.bs` | L6-app/agent | 164 | 7 | used | 8/8 | N | 0 | 7 | 2/2 | 39 | 无@score |
| 279 | `L6-app/agent/acp_peer.bs` | L6-app/agent | 125 | 5 | test-only | 8/8 | N | 5 | 5 | 0/0 | 31 | 无@score 零引用100% |
| 280 | `L6-app/agent/acp_wire.bs` | L6-app/agent | 144 | 9 | used | 8/8 | N | 1 | 9 | 2/6 | 42 | 无@score |
| 281 | `L6-app/agent/agent_host.bs` | L6-app/agent | 3094 | 114 | used | 8/8 | N | 12 | 113 | 2/12 | 297 | 无@score 大文件 |
| 282 | `L6-app/agent/agent_tool.bs` | L6-app/agent | 382 | 27 | used | 8/8 | N | 8 | 24 | 0/15 | 43 | 无@score |
| 283 | `L6-app/agent/approve_list.bs` | L6-app/agent | 101 | 3 | used | 8/8 | N | 0 | 3 | 0/0 | 38 | 无@score |
| 284 | `L6-app/agent/audit.bs` | L6-app/agent | 243 | 12 | used | 8/8 | N | 4 | 12 | 1/6 | 59 | 无@score |
| 285 | `L6-app/agent/autonomy.bs` | L6-app/agent | 147 | 9 | used | 8/8 | N | 7 | 7 | 0/2 | 35 | 无@score 零引用78% |
| 286 | `L6-app/agent/backup.bs` | L6-app/agent | 286 | 7 | used | 8/8 | N | 0 | 7 | 0/0 | 96 | 无@score |
| 287 | `L6-app/agent/backup_enc.bs` | L6-app/agent | 166 | 4 | test-only | 8/8 | N | 2 | 4 | 0/0 | 61 | 无@score 零引用50% |
| 288 | `L6-app/agent/bs_agent.bs` | L6-app/agent | 1122 | 56 | entry | 8/8 | N | 1 | 53 | 3/3 | 293 | 无@score |
| 289 | `L6-app/agent/bs_cli.bs` | L6-app/agent | 1266 | 41 | entry | 8/8 | N | 2 | 39 | 3/4 | 132 | 无@score |
| 290 | `L6-app/agent/catalog.bs` | L6-app/agent | 111 | 4 | used | 8/8 | N | 0 | 4 | 1/1 | 37 | 无@score |
| 291 | `L6-app/agent/ckb/index.bs` | L6-app/agent | 2075 | 100 | used | 8/8 | N | 2 | 92 | 1/13 | 126 | 无@score 大文件 |
| 292 | `L6-app/agent/fix_ledger.bs` | L6-app/agent | 255 | 11 | used | 8/8 | N | 2 | 11 | 1/6 | 40 | 无@score |
| 293 | `L6-app/agent/hub_agent.bs` | L6-app/agent | 176 | 9 | used | 8/8 | N | 6 | 6 | 0/0 | 22 | 无@score 零引用67% |
| 294 | `L6-app/agent/hub_plugin.bs` | L6-app/agent | 170 | 7 | used | 8/8 | N | 1 | 7 | 1/1 | 32 | 无@score |
| 295 | `L6-app/agent/hub_plugin_conformance.bs` | L6-app/agent | 78 | 2 | test-only | 8/8 | N | 1 | 2 | 0/0 | 32 | 无@score 零引用50% |
| 296 | `L6-app/agent/hub_plugin_registry.bs` | L6-app/agent | 218 | 10 | test-only | 8/8 | N | 6 | 10 | 1/6 | 47 | 无@score 零引用60% |
| 297 | `L6-app/agent/idle.bs` | L6-app/agent | 391 | 17 | used | 8/8 | N | 2 | 17 | 0/5 | 50 | 无@score |
| 298 | `L6-app/agent/journal.bs` | L6-app/agent | 486 | 24 | used | 8/8 | N | 4 | 24 | 1/5 | 63 | 无@score |
| 299 | `L6-app/agent/llm/llm_provider.bs` | L6-app/agent | 1199 | 54 | used | 8/8 | N | 2 | 52 | 3/20 | 168 | 无@score |
| 300 | `L6-app/agent/llm/llm_transport.bs` | L6-app/agent | 219 | 12 | used | 8/8 | N | 7 | 10 | 0/3 | 24 | 无@score 零引用58% |
| 301 | `L6-app/agent/llm/llm_wire.bs` | L6-app/agent | 794 | 40 | used | 8/8 | N | 0 | 31 | 0/5 | 81 | 无@score |
| 302 | `L6-app/agent/llm/transport_http.bs` | L6-app/agent | 199 | 6 | used | 8/8 | N | 0 | 5 | 0/1 | 59 | 无@score |
| 303 | `L6-app/agent/llm/transport_https.bs` | L6-app/agent | 461 | 16 | used | 8/8 | N | 3 | 10 | 0/1 | 87 | 无@score |
| 304 | `L6-app/agent/manifest_util.bs` | L6-app/agent | 111 | 5 | used | 8/8 | N | 0 | 5 | 0/0 | 28 | 无@score |
| 305 | `L6-app/agent/mcp/audiomcp.bs` | L6-app/agent | 52 | 1 | entry | 8/8 | N | 1 | 0 | 0/0 | 39 | 无@score 零引用100% |
| 306 | `L6-app/agent/mcp/audiomcp_lib.bs` | L6-app/agent | 5273 | 196 | used | 8/8 | N | 4 | 126 | 6/39 | 194 | 无@score 大文件 |
| 307 | `L6-app/agent/mcp/broker.bs` | L6-app/agent | 621 | 31 | used | 8/8 | N | 4 | 31 | 0/12 | 74 | 无@score |
| 308 | `L6-app/agent/mcp/client.bs` | L6-app/agent | 495 | 27 | used | 8/8 | N | 2 | 25 | 0/2 | 69 | 无@score |
| 309 | `L6-app/agent/mcp/guimcp.bs` | L6-app/agent | 112 | 3 | entry | 8/8 | N | 1 | 2 | 0/0 | 43 | 无@score |
| 310 | `L6-app/agent/mcp/guimcp_lib.bs` | L6-app/agent | 1760 | 65 | used | 8/8 | N | 1 | 63 | 2/12 | 100 | 无@score |
| 311 | `L6-app/agent/mcp/imagemcp.bs` | L6-app/agent | 53 | 1 | entry | 8/8 | N | 1 | 0 | 0/0 | 40 | 无@score 零引用100% |
| 312 | `L6-app/agent/mcp/imagemcp_lib.bs` | L6-app/agent | 3110 | 118 | used | 8/8 | N | 1 | 83 | 5/26 | 96 | 无@score 大文件 |
| 313 | `L6-app/agent/mcp/sdfmcp.bs` | L6-app/agent | 56 | 1 | entry | 8/8 | N | 1 | 0 | 0/0 | 43 | 无@score 零引用100% |
| 314 | `L6-app/agent/mcp/sdfmcp_lib.bs` | L6-app/agent | 5830 | 202 | used | 8/8 | N | 1 | 150 | 4/38 | 356 | 无@score 大文件 长函数356 |
| 315 | `L6-app/agent/mcp/server_lib.bs` | L6-app/agent | 369 | 16 | used | 8/8 | N | 0 | 15 | 2/8 | 56 | 无@score TODO1 |
| 316 | `L6-app/agent/mcp/server_main.bs` | L6-app/agent | 29 | 1 | entry | 8/8 | N | 1 | 0 | 0/0 | 16 | 无@score 零引用100% |
| 317 | `L6-app/agent/mcp/videomcp.bs` | L6-app/agent | 51 | 1 | entry | 8/8 | N | 1 | 0 | 0/0 | 40 | 无@score 零引用100% |
| 318 | `L6-app/agent/mcp/videomcp_core.bs` | L6-app/agent | 354 | 29 | used | 8/8 | N | 1 | 24 | 3/12 | 33 | 无@score |
| 319 | `L6-app/agent/mcp/videomcp_lib.bs` | L6-app/agent | 94 | 2 | used | 8/8 | N | 0 | 2 | 0/0 | 44 | 无@score |
| 320 | `L6-app/agent/mcp/videomcp_plan.bs` | L6-app/agent | 904 | 39 | used | 8/8 | N | 0 | 38 | 0/4 | 94 | 无@score |
| 321 | `L6-app/agent/mcp/videomcp_render.bs` | L6-app/agent | 1147 | 38 | used | 8/8 | N | 1 | 30 | 1/4 | 111 | 无@score |
| 322 | `L6-app/agent/mcp/videomcp_tools.bs` | L6-app/agent | 973 | 17 | used | 8/8 | N | 0 | 15 | 0/1 | 248 | 无@score |
| 323 | `L6-app/agent/media/image_gen.bs` | L6-app/agent | 184 | 8 | used | 8/8 | N | 0 | 8 | 2/2 | 54 | 无@score |
| 324 | `L6-app/agent/memory/store.bs` | L6-app/agent | 950 | 51 | used | 8/8 | N | 9 | 47 | 3/16 | 72 | 无@score |
| 325 | `L6-app/agent/memory/wire.bs` | L6-app/agent | 93 | 2 | used | 8/8 | N | 1 | 2 | 0/0 | 40 | 无@score 零引用50% |
| 326 | `L6-app/agent/msg_log.bs` | L6-app/agent | 264 | 19 | used | 8/8 | N | 1 | 19 | 0/10 | 23 | 无@score |
| 327 | `L6-app/agent/notify_queue.bs` | L6-app/agent | 387 | 22 | used | 8/8 | N | 2 | 22 | 2/6 | 37 | 无@score |
| 328 | `L6-app/agent/orchestrator.bs` | L6-app/agent | 1853 | 73 | used | 8/8 | N | 9 | 68 | 0/18 | 133 | 无@score |
| 329 | `L6-app/agent/prompt_build.bs` | L6-app/agent | 955 | 40 | used | 8/8 | N | 7 | 38 | 1/6 | 70 | 无@score |
| 330 | `L6-app/agent/repair_plan.bs` | L6-app/agent | 174 | 12 | used | 8/8 | N | 4 | 12 | 1/4 | 21 | 无@score |
| 331 | `L6-app/agent/router.bs` | L6-app/agent | 60 | 2 | used | 8/8 | Y | 0 | 2 | 0/0 | 36 |  |
| 332 | `L6-app/agent/rpc_frame.bs` | L6-app/agent | 547 | 31 | used | 8/8 | N | 3 | 31 | 1/14 | 115 | 无@score |
| 333 | `L6-app/agent/session.bs` | L6-app/agent | 864 | 36 | used | 8/8 | N | 4 | 35 | 3/13 | 143 | 无@score TODO1 |
| 334 | `L6-app/agent/skill.bs` | L6-app/agent | 259 | 11 | used | 8/8 | Y | 1 | 10 | 1/1 | 78 |  |
| 335 | `L6-app/agent/subagent.bs` | L6-app/agent | 1210 | 60 | used | 8/8 | N | 5 | 60 | 2/15 | 93 | 无@score |
| 336 | `L6-app/agent/task_tree.bs` | L6-app/agent | 1416 | 81 | used | 8/8 | N | 13 | 77 | 1/10 | 75 | 无@score |
| 337 | `L6-app/agent/tool_args.bs` | L6-app/agent | 141 | 7 | used | 8/8 | N | 1 | 7 | 0/1 | 27 | 无@score |
| 338 | `L6-app/agent/tool_ctx.bs` | L6-app/agent | 597 | 43 | used | 8/8 | N | 2 | 43 | 0/23 | 31 | 无@score |
| 339 | `L6-app/agent/tool_guard.bs` | L6-app/agent | 655 | 22 | used | 8/8 | N | 3 | 17 | 0/0 | 148 | 无@score |
| 340 | `L6-app/agent/tool_package.bs` | L6-app/agent | 159 | 9 | used | 8/8 | N | 2 | 9 | 1/5 | 42 | 无@score |
| 341 | `L6-app/agent/tool_package_canary.bs` | L6-app/agent | 235 | 12 | test-only | 8/8 | N | 7 | 12 | 1/9 | 41 | 无@score 零引用58% |
| 342 | `L6-app/agent/tool_package_check.bs` | L6-app/agent | 62 | 2 | test-only | 8/8 | N | 1 | 2 | 0/0 | 25 | 无@score 零引用50% |
| 343 | `L6-app/agent/tool_package_registry.bs` | L6-app/agent | 160 | 7 | test-only | 8/8 | N | 4 | 7 | 1/6 | 42 | 无@score 零引用57% |
| 344 | `L6-app/agent/tool_path.bs` | L6-app/agent | 414 | 8 | used | 8/8 | N | 1 | 7 | 0/0 | 118 | 无@score |
| 345 | `L6-app/agent/tools/api_detail.bs` | L6-app/agent | 43 | 1 | used | 8/8 | N | 0 | 1 | 0/0 | 25 | 无@score |
| 346 | `L6-app/agent/tools/api_lookup.bs` | L6-app/agent | 72 | 2 | used | 8/8 | N | 0 | 2 | 0/0 | 43 | 无@score |
| 347 | `L6-app/agent/tools/registry.bs` | L6-app/agent | 194 | 3 | used | 8/8 | Y | 1 | 2 | 0/0 | 80 |  |
| 348 | `L6-app/agent/tools/tool_anim.bs` | L6-app/agent | 122 | 2 | used | 8/8 | N | 0 | 2 | 0/0 | 91 | 无@score |
| 349 | `L6-app/agent/tools/tool_bash.bs` | L6-app/agent | 89 | 1 | used | 8/8 | N | 0 | 1 | 0/0 | 59 | 无@score |
| 350 | `L6-app/agent/tools/tool_common.bs` | L6-app/agent | 232 | 8 | used | 8/8 | N | 1 | 7 | 1/1 | 46 | 无@score |
| 351 | `L6-app/agent/tools/tool_compile.bs` | L6-app/agent | 421 | 11 | used | 8/8 | N | 0 | 11 | 0/0 | 74 | 无@score |
| 352 | `L6-app/agent/tools/tool_context.bs` | L6-app/agent | 126 | 5 | used | 8/8 | N | 0 | 5 | 0/0 | 30 | 无@score |
| 353 | `L6-app/agent/tools/tool_doc.bs` | L6-app/agent | 170 | 3 | used | 8/8 | N | 0 | 3 | 0/0 | 66 | 无@score |
| 354 | `L6-app/agent/tools/tool_edit.bs` | L6-app/agent | 70 | 1 | used | 8/8 | N | 0 | 1 | 0/0 | 48 | 无@score |
| 355 | `L6-app/agent/tools/tool_image.bs` | L6-app/agent | 178 | 3 | used | 8/8 | N | 0 | 3 | 0/0 | 129 | 无@score |
| 356 | `L6-app/agent/tools/tool_mail_read.bs` | L6-app/agent | 59 | 1 | used | 8/8 | N | 0 | 1 | 0/0 | 39 | 无@score |
| 357 | `L6-app/agent/tools/tool_mail_send.bs` | L6-app/agent | 62 | 1 | used | 8/8 | N | 0 | 1 | 0/0 | 42 | 无@score |
| 358 | `L6-app/agent/tools/tool_mcp.bs` | L6-app/agent | 89 | 1 | used | 8/8 | N | 0 | 1 | 0/0 | 67 | 无@score |
| 359 | `L6-app/agent/tools/tool_memory.bs` | L6-app/agent | 137 | 2 | used | 8/8 | N | 0 | 2 | 0/0 | 88 | 无@score |
| 360 | `L6-app/agent/tools/tool_notify.bs` | L6-app/agent | 48 | 1 | used | 8/8 | N | 0 | 1 | 0/0 | 27 | 无@score |
| 361 | `L6-app/agent/tools/tool_plan.bs` | L6-app/agent | 291 | 11 | used | 8/8 | N | 0 | 11 | 0/0 | 51 | 无@score |
| 362 | `L6-app/agent/tools/tool_read.bs` | L6-app/agent | 133 | 4 | used | 8/8 | N | 0 | 4 | 1/1 | 37 | 无@score |
| 363 | `L6-app/agent/tools/tool_run.bs` | L6-app/agent | 125 | 2 | used | 8/8 | N | 0 | 2 | 0/0 | 55 | 无@score |
| 364 | `L6-app/agent/tools/tool_task.bs` | L6-app/agent | 338 | 8 | used | 8/8 | N | 0 | 8 | 1/1 | 137 | 无@score |
| 365 | `L6-app/agent/tools/tool_write.bs` | L6-app/agent | 66 | 1 | used | 8/8 | N | 0 | 1 | 0/0 | 43 | 无@score |
| 366 | `L6-app/agent/ui_chat.bs` | L6-app/agent | 165 | 3 | used | 8/8 | N | 0 | 3 | 0/0 | 97 | 无@score |
| 367 | `L6-app/agent/ui_page.bs` | L6-app/agent | 666 | 38 | used | 8/8 | N | 10 | 34 | 0/8 | 81 | 无@score |
| 368 | `L6-app/agent/ui_stream.bs` | L6-app/agent | 287 | 11 | used | 8/8 | N | 3 | 9 | 0/3 | 104 | 无@score |
| 369 | `L6-app/agent/ui_template.bs` | L6-app/agent | 857 | 43 | used | 8/8 | N | 6 | 41 | 0/8 | 164 | 无@score |
| 370 | `L6-app/agent/verifier.bs` | L6-app/agent | 1612 | 41 | used | 8/8 | N | 1 | 41 | 0/0 | 170 | 无@score |
| 371 | `L6-app/compiler/bs_host.bs` | L6-app/compiler | 523 | 21 | entry | 8/8 | N | 1 | 17 | 6/7 | 103 | 无@score |
| 372 | `L6-app/compiler/bs_lsp.bs` | L6-app/compiler | 93 | 5 | entry | 8/8 | N | 1 | 4 | 3/3 | 29 | 无@score |
| 373 | `L6-app/gui/agent_channel.bs` | L6-app/gui | 286 | 9 | used | 7/8 | N | 0 | 9 | 0/2 | 73 | 头注-ai_keywords 无@score |
| 374 | `L6-app/gui/bs_client.bs` | L6-app/gui | 623 | 9 | entry | 8/8 | N | 1 | 8 | 2/3 | 288 | 无@score |
| 375 | `L6-app/gui/bsagent_client.bs` | L6-app/gui | 482 | 21 | entry | 7/8 | N | 2 | 16 | 0/1 | 124 | 头注-ai_keywords 无@score |
| 376 | `L6-app/gui/bsclient.bs` | L6-app/gui | 2499 | 87 | entry | 8/8 | N | 1 | 64 | 1/5 | 211 | 无@score 大文件 |
| 377 | `L6-app/gui/gui_app.bs` | L6-app/gui | 2068 | 101 | used | 8/8 | N | 5 | 45 | 1/3 | 322 | 无@score 大文件 长函数322 |
| 378 | `L6-app/gui/gui_demo_tabs.bs` | L6-app/gui | 2123 | 41 | entry | 8/8 | N | 1 | 28 | 3/4 | 755 | 无@score 大文件 长函数755 |
| 379 | `L6-app/gui/gui_window.bs` | L6-app/gui | 309 | 19 | used | 8/8 | N | 9 | 15 | 0/8 | 80 | 无@score |
| 380 | `L6-app/gui/ui_event.bs` | L6-app/gui | 130 | 5 | used | 7/8 | N | 1 | 4 | 0/1 | 26 | 头注-ai_keywords 无@score |
| 381 | `core.bs` | core | 426 | 4 | used | 8/8 | N | 2 | 1 | 0/0 | 132 | 无@score TODO1 零引用50% |
