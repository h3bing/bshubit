# 逐模块附录（由 `hub_audit.py --modules` 生成）
# `@score` 列 = doc/fn/perf/test + avg + grade；完整四维见各模块头部或 `module_score.py --report`。

| # | 模块 | 层/子域 | 行 | 函数 | 可达 | 头注 | @score | 零引用 | 裸Ptr | 重复(精确/结构) | 最长函数 | 备注 |
|---:|---|---|---:|---:|---|---|---:|---:|---:|---|---:|---|
| 1 | `L1-base/hub_cell.bs` | L1-base | 101 | 10 | used | 8/8 | D4 F4 P2 T3 3.25 A | 7 | 10 | 0/2 | 7 | 零引用70% |
| 2 | `L1-base/hub_crc32.bs` | L1-base | 52 | 1 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 1 | 0/0 | 25 |  |
| 3 | `L1-base/hub_deflate.bs` | L1-base | 872 | 28 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 12 | 0/0 | 126 |  |
| 4 | `L1-base/hub_deflate_enc.bs` | L1-base | 1289 | 38 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 17 | 0/5 | 177 |  |
| 5 | `L1-base/hub_fn.bs` | L1-base | 45 | 0 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 0 | 0/0 | 0 |  |
| 6 | `L1-base/hub_handle.bs` | L1-base | 215 | 12 | test-only | 8/8 | D4 F3 P2 T0 2.25 B | 12 | 4 | 0/1 | 38 | 零引用100% |
| 7 | `L1-base/hub_header.bs` | L1-base | 155 | 11 | used | 8/8 | D4 F4 P2 T2 3.00 A | 9 | 6 | 0/0 | 13 | 零引用82% |
| 8 | `L1-base/hub_lz4.bs` | L1-base | 310 | 10 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 7 | 0/0 | 85 |  |
| 9 | `L1-base/hub_math.bs` | L1-base | 30 | 2 | used | 8/8 | D4 F3 P2 T0 2.25 B | 0 | 0 | 0/0 | 7 |  |
| 10 | `L1-base/hub_meta.bs` | L1-base | 196 | 12 | used | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 12 | 0/2 | 20 |  |
| 11 | `L1-base/hub_ptr.bs` | L1-base | 157 | 30 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 29 | 0/0 | 7 |  |
| 12 | `L1-base/hub_ref.bs` | L1-base | 133 | 12 | used | 8/8 | D4 F3 P2 T0 2.25 B | 8 | 12 | 0/3 | 17 | 零引用67% |
| 13 | `L1-base/hub_slot.bs` | L1-base | 39 | 6 | used | 8/8 | D4 F3 P2 T0 2.25 B | 6 | 6 | 0/4 | 3 | 零引用100% |
| 14 | `L1-base/hub_text.bs` | L1-base | 1034 | 54 | used | 8/8 | D4 F4 P2 T3 3.25 A | 20 | 35 | 0/7 | 68 |  |
| 15 | `L1-base/hub_value.bs` | L1-base | 221 | 19 | used | 8/8 | D4 F4 P2 T2 3.00 A | 15 | 3 | 0/0 | 22 | 零引用79% |
| 16 | `L2-structure/hub_array.bs` | L2-structure | 178 | 16 | test-only | 8/8 | D4 F3 P2 T0 2.25 B | 12 | 2 | 0/0 | 15 | 零引用75% |
| 17 | `L2-structure/hub_buffer.bs` | L2-structure | 106 | 8 | used | 8/8 | D4 F4 P2 T2 3.00 A | 4 | 3 | 0/1 | 15 | 零引用50% |
| 18 | `L2-structure/hub_deque.bs` | L2-structure | 102 | 12 | test-only | 8/8 | D4 F3 P2 T0 2.25 B | 11 | 7 | 0/1 | 15 | 零引用92% |
| 19 | `L2-structure/hub_ebml.bs` | L2-structure | 240 | 11 | used | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 9 | 0/0 | 27 |  |
| 20 | `L2-structure/hub_flatbuf.bs` | L2-structure | 258 | 23 | used | 8/8 | D4 F4 P2 T2 3.00 A | 7 | 23 | 0/1 | 20 |  |
| 21 | `L2-structure/hub_fmt.bs` | L2-structure | 244 | 11 | used | 8/8 | D4 F4 P2 T3 3.25 A | 2 | 8 | 0/0 | 75 |  |
| 22 | `L2-structure/hub_heap.bs` | L2-structure | 112 | 11 | test-only | 8/8 | D4 F3 P2 T0 2.25 B | 7 | 5 | 0/1 | 15 | 零引用64% |
| 23 | `L2-structure/hub_intmap.bs` | L2-structure | 283 | 18 | used | 8/8 | D4 F4 P2 T2 3.00 A | 3 | 1 | 0/0 | 29 |  |
| 24 | `L2-structure/hub_ir.bs` | L2-structure | 1222 | 84 | used | 8/8 | D4 F4 P2 T3 3.25 A | 7 | 81 | 0/5 | 58 |  |
| 25 | `L2-structure/hub_list.bs` | L2-structure | 291 | 23 | test-only | 8/8 | D4 F3 P2 T0 2.25 B | 18 | 17 | 0/4 | 24 | 零引用78% |
| 26 | `L2-structure/hub_map.bs` | L2-structure | 330 | 20 | used | 8/8 | D4 F4 P2 T3 3.25 A | 3 | 19 | 0/1 | 29 | TODO1 |
| 27 | `L2-structure/hub_path.bs` | L2-structure | 453 | 21 | used | 8/8 | D4 F4 P2 T3 3.25 A | 6 | 16 | 0/1 | 74 |  |
| 28 | `L2-structure/hub_set.bs` | L2-structure | 114 | 14 | test-only | 8/8 | D4 F3 P2 T0 2.25 B | 7 | 4 | 0/1 | 13 | TODO1 零引用50% |
| 29 | `L2-structure/hub_slice.bs` | L2-structure | 598 | 38 | used | 8/8 | D4 F4 P2 T2 3.00 A | 13 | 15 | 0/3 | 47 |  |
| 30 | `L2-structure/hub_stack.bs` | L2-structure | 69 | 8 | test-only | 8/8 | D4 F3 P2 T0 2.25 B | 7 | 3 | 0/0 | 8 | 零引用88% |
| 31 | `L2-structure/hub_table.bs` | L2-structure | 164 | 15 | used | 8/8 | D4 F4 P2 T2 3.00 A | 3 | 6 | 0/1 | 16 |  |
| 32 | `L2-structure/hub_tree.bs` | L2-structure | 206 | 15 | test-only | 8/8 | D4 F4 P2 T2 3.00 A | 10 | 11 | 0/0 | 34 | 零引用67% |
| 33 | `L3-interaction/hub_command.bs` | L3-interaction | 182 | 10 | test-only | 8/8 | D4 F4 P2 T2 3.00 A | 8 | 7 | 0/2 | 18 | 零引用80% |
| 34 | `L3-interaction/hub_config.bs` | L3-interaction | 131 | 14 | test-only | 8/8 | D4 F3 P2 T0 2.25 B | 9 | 8 | 0/1 | 15 | 零引用64% |
| 35 | `L3-interaction/hub_event.bs` | L3-interaction | 212 | 12 | test-only | 8/8 | D4 F4 P2 T2 3.00 A | 11 | 8 | 0/3 | 22 | 零引用92% |
| 36 | `L3-interaction/hub_log.bs` | L3-interaction | 166 | 13 | used | 8/8 | D4 F3 P2 T0 2.25 B | 10 | 8 | 0/0 | 21 | 零引用77% |
| 37 | `L3-interaction/hub_message.bs` | L3-interaction | 298 | 23 | used | 8/8 | D4 F4 P2 T2 3.00 A | 18 | 14 | 0/2 | 18 | 零引用78% |
| 38 | `L3-interaction/hub_pipeline.bs` | L3-interaction | 85 | 4 | test-only | 8/8 | D4 F4 P2 T2 3.00 A | 4 | 2 | 0/1 | 18 | 零引用100% |
| 39 | `L3-interaction/hub_queue.bs` | L3-interaction | 180 | 10 | used | 8/8 | D4 F3 P2 T0 2.25 B | 6 | 4 | 0/0 | 38 | 零引用60% |
| 40 | `L3-interaction/hub_rpc.bs` | L3-interaction | 361 | 24 | test-only | 8/8 | D4 F4 P2 T3 3.25 A | 18 | 13 | 0/3 | 27 | 零引用75% |
| 41 | `L3-interaction/hub_scheduler.bs` | L3-interaction | 171 | 9 | test-only | 8/8 | D4 F4 P2 T2 3.00 A | 9 | 1 | 0/1 | 34 | 零引用100% |
| 42 | `L3-interaction/hub_statemachine.bs` | L3-interaction | 99 | 6 | test-only | 8/8 | D4 F4 P2 T2 3.00 A | 6 | 0 | 0/0 | 20 | 零引用100% |
| 43 | `L4-domain/ai-ml/hub_autograd.bs` | L4-domain/ai-ml | 1310 | 37 | test-only | 8/8 | D4 F4 P2 T2 3.00 A | 28 | 37 | 0/1 | 588 | 长函数588 零引用76% |
| 44 | `L4-domain/ai-ml/hub_bpe.bs` | L4-domain/ai-ml | 547 | 21 | used | 8/8 | D4 F4 P2 T2 3.00 A | 3 | 14 | 0/2 | 88 |  |
| 45 | `L4-domain/ai-ml/hub_gguf.bs` | L4-domain/ai-ml | 1919 | 70 | used | 8/8 | D4 F4 P2 T2 3.00 A | 11 | 61 | 0/9 | 281 |  |
| 46 | `L4-domain/ai-ml/hub_jinja.bs` | L4-domain/ai-ml | 3314 | 96 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 92 | 0/3 | 403 | 大文件 长函数403 |
| 47 | `L4-domain/ai-ml/hub_ml_convert.bs` | L4-domain/ai-ml | 105 | 2 | test-only | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 2 | 0/0 | 43 | 零引用100% |
| 48 | `L4-domain/ai-ml/hub_ml_data.bs` | L4-domain/ai-ml | 262 | 10 | test-only | 8/8 | D4 F4 P2 T2 3.00 A | 6 | 5 | 0/0 | 78 | 零引用60% |
| 49 | `L4-domain/ai-ml/hub_ml_model.bs` | L4-domain/ai-ml | 563 | 23 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 23 | 1/2 | 140 |  |
| 50 | `L4-domain/ai-ml/hub_ml_onnx.bs` | L4-domain/ai-ml | 398 | 5 | test-only | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 5 | 0/0 | 233 |  |
| 51 | `L4-domain/ai-ml/hub_ml_runtime.bs` | L4-domain/ai-ml | 264 | 17 | test-only | 8/8 | D4 F4 P2 T2 3.00 A | 11 | 17 | 1/4 | 37 | 零引用65% |
| 52 | `L4-domain/ai-ml/hub_ml_safetensors.bs` | L4-domain/ai-ml | 361 | 8 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 7 | 0/1 | 135 |  |
| 53 | `L4-domain/ai-ml/hub_ml_serve.bs` | L4-domain/ai-ml | 588 | 19 | test-only | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 19 | 0/0 | 105 |  |
| 54 | `L4-domain/ai-ml/hub_ml_train.bs` | L4-domain/ai-ml | 816 | 46 | test-only | 8/8 | D4 F4 P2 T2 3.00 A | 31 | 22 | 0/3 | 59 | 零引用67% |
| 55 | `L4-domain/ai-ml/hub_nn.bs` | L4-domain/ai-ml | 394 | 18 | used | 8/8 | D4 F4 P2 T2 3.00 A | 5 | 16 | 0/2 | 102 |  |
| 56 | `L4-domain/ai-ml/hub_qwen.bs` | L4-domain/ai-ml | 1177 | 43 | used | 8/8 | D4 F4 P2 T2 3.00 A | 8 | 43 | 0/3 | 91 |  |
| 57 | `L4-domain/ai-ml/hub_sparse_tensor.bs` | L4-domain/ai-ml | 584 | 28 | used | 8/8 | D4 F4 P2 T2 3.00 A | 11 | 2 | 0/0 | 54 |  |
| 58 | `L4-domain/ai-ml/hub_tensor.bs` | L4-domain/ai-ml | 312 | 28 | used | 8/8 | D4 F4 P2 T2 3.00 A | 14 | 9 | 0/0 | 29 | 零引用50% |
| 59 | `L4-domain/ai-ml/hub_tensor_ops.bs` | L4-domain/ai-ml | 564 | 25 | used | 8/8 | D4 F4 P2 T2 3.00 A | 9 | 1 | 0/0 | 70 |  |
| 60 | `L4-domain/binary/hub_binary.bs` | L4-domain/binary | 475 | 27 | used | 8/8 | D4 F4 P2 T2 3.00 A | 4 | 25 | 0/2 | 34 |  |
| 61 | `L4-domain/binary/hub_binfmt.bs` | L4-domain/binary | 67 | 2 | test-only | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 2 | 0/0 | 32 | 零引用50% |
| 62 | `L4-domain/binary/hub_elf.bs` | L4-domain/binary | 673 | 19 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 14 | 1/1 | 393 | 长函数393 |
| 63 | `L4-domain/binary/hub_macho.bs` | L4-domain/binary | 384 | 4 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 2 | 0/0 | 309 | 长函数309 |
| 64 | `L4-domain/binary/hub_pe.bs` | L4-domain/binary | 649 | 10 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 10 | 1/1 | 175 |  |
| 65 | `L4-domain/codec/audio/aiff.bs` | L4-domain/codec | 373 | 11 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 8 | 0/2 | 149 |  |
| 66 | `L4-domain/codec/audio/wav.bs` | L4-domain/codec | 349 | 10 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 6 | 0/2 | 139 |  |
| 67 | `L4-domain/codec/barcode/barcode_err.bs` | L4-domain/codec | 39 | 0 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 0 | 0/0 | 0 | TODO1 |
| 68 | `L4-domain/codec/barcode/qr.bs` | L4-domain/codec | 751 | 27 | used | 8/8 | D4 F4 P2 T4 3.50 A | 2 | 21 | 0/1 | 109 |  |
| 69 | `L4-domain/codec/barcode/qr_render.bs` | L4-domain/codec | 162 | 6 | test-only | 8/8 | D4 F4 P2 T2 3.00 A | 3 | 2 | 0/0 | 34 | 零引用50% |
| 70 | `L4-domain/codec/barcode/qr_tables.bs` | L4-domain/codec | 883 | 45 | used | 8/8 | D4 F4 P2 T2 3.00 A | 7 | 4 | 0/0 | 90 |  |
| 71 | `L4-domain/codec/codec_registry.bs` | L4-domain/codec | 157 | 8 | used | 8/8 | D4 F4 P2 T2 3.00 A | 3 | 6 | 0/0 | 28 |  |
| 72 | `L4-domain/codec/data/arrow_encode.bs` | L4-domain/codec | 278 | 10 | test-only | 8/8 | D4 F4 P2 T3 3.25 A | 3 | 8 | 0/0 | 38 |  |
| 73 | `L4-domain/codec/data/arrow_encode2.bs` | L4-domain/codec | 787 | 34 | test-only | 8/8 | D4 F4 P2 T4 3.50 A | 7 | 34 | 1/1 | 296 | TODO10 |
| 74 | `L4-domain/codec/data/arrow_stream.bs` | L4-domain/codec | 787 | 9 | test-only | 8/8 | D4 F4 P2 T4 3.50 A | 2 | 8 | 0/1 | 339 | TODO1 长函数339 |
| 75 | `L4-domain/codec/data/avro.bs` | L4-domain/codec | 231 | 10 | test-only | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 6 | 0/4 | 74 |  |
| 76 | `L4-domain/codec/data/base64.bs` | L4-domain/codec | 224 | 8 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 4 | 0/1 | 75 |  |
| 77 | `L4-domain/codec/data/bson.bs` | L4-domain/codec | 396 | 23 | test-only | 8/8 | D4 F4 P2 T4 3.50 A | 1 | 13 | 0/4 | 48 |  |
| 78 | `L4-domain/codec/data/cbor.bs` | L4-domain/codec | 409 | 21 | test-only | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 11 | 1/9 | 73 |  |
| 79 | `L4-domain/codec/data/gltf.bs` | L4-domain/codec | 417 | 13 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 12 | 0/2 | 117 |  |
| 80 | `L4-domain/codec/data/hub_feather2.bs` | L4-domain/codec | 498 | 26 | test-only | 8/8 | D4 F4 P2 T2 3.00 A | 5 | 26 | 1/1 | 112 | TODO2 |
| 81 | `L4-domain/codec/data/hub_orc.bs` | L4-domain/codec | 942 | 20 | test-only | 0/8 | D0 F4 P1 T2 1.75 C | 1 | 18 | 0/0 | 306 | 头注-title,layer,category,description,related,ai_keywords,usage,complexity 长函数306 |
| 82 | `L4-domain/codec/data/mesh_formats.bs` | L4-domain/codec | 460 | 12 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 12 | 0/0 | 139 |  |
| 83 | `L4-domain/codec/data/msgpack.bs` | L4-domain/codec | 411 | 24 | test-only | 8/8 | D4 F4 P2 T4 3.50 A | 1 | 12 | 1/9 | 94 |  |
| 84 | `L4-domain/codec/data/parquet.bs` | L4-domain/codec | 132 | 5 | test-only | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 3 | 0/1 | 43 | TODO2 |
| 85 | `L4-domain/codec/data/proto_schema.bs` | L4-domain/codec | 1122 | 61 | test-only | 8/8 | D4 F4 P2 T4 3.50 A | 12 | 40 | 0/8 | 83 |  |
| 86 | `L4-domain/codec/data/protobuf.bs` | L4-domain/codec | 344 | 17 | test-only | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 12 | 0/6 | 45 |  |
| 87 | `L4-domain/codec/data/table_csv.bs` | L4-domain/codec | 175 | 6 | test-only | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 4 | 0/1 | 59 |  |
| 88 | `L4-domain/codec/document/calendar_vcard.bs` | L4-domain/codec | 471 | 22 | used | 8/8 | D4 F4 P2 T4 3.50 A | 2 | 19 | 0/4 | 99 |  |
| 89 | `L4-domain/codec/document/csv.bs` | L4-domain/codec | 455 | 14 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 10 | 0/2 | 101 |  |
| 90 | `L4-domain/codec/document/doc_json.bs` | L4-domain/codec | 281 | 6 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 6 | 0/0 | 63 |  |
| 91 | `L4-domain/codec/document/dxf.bs` | L4-domain/codec | 3718 | 148 | used | 8/8 | D4 F4 P2 T3 3.25 A | 3 | 90 | 3/10 | 129 | 大文件 |
| 92 | `L4-domain/codec/document/epub.bs` | L4-domain/codec | 569 | 16 | used | 8/8 | D4 F4 P2 T4 3.50 A | 1 | 15 | 0/1 | 105 |  |
| 93 | `L4-domain/codec/document/feed.bs` | L4-domain/codec | 206 | 7 | used | 8/8 | D4 F4 P2 T4 3.50 A | 2 | 5 | 1/4 | 69 |  |
| 94 | `L4-domain/codec/document/html.bs` | L4-domain/codec | 893 | 24 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 21 | 0/3 | 192 |  |
| 95 | `L4-domain/codec/document/ini.bs` | L4-domain/codec | 156 | 6 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 5 | 0/1 | 41 |  |
| 96 | `L4-domain/codec/document/ipynb.bs` | L4-domain/codec | 248 | 11 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 10 | 0/5 | 68 | TODO3 |
| 97 | `L4-domain/codec/document/json.bs` | L4-domain/codec | 904 | 25 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 17 | 0/4 | 94 | TODO1 |
| 98 | `L4-domain/codec/document/json5.bs` | L4-domain/codec | 300 | 7 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 2 | 0/2 | 177 |  |
| 99 | `L4-domain/codec/document/latex.bs` | L4-domain/codec | 773 | 22 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 20 | 0/3 | 198 |  |
| 100 | `L4-domain/codec/document/lightweight_markup.bs` | L4-domain/codec | 386 | 12 | used | 8/8 | D4 F4 P2 T4 3.50 A | 0 | 10 | 2/5 | 70 |  |
| 101 | `L4-domain/codec/document/markdown.bs` | L4-domain/codec | 692 | 17 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 13 | 1/3 | 169 |  |
| 102 | `L4-domain/codec/document/md_variants.bs` | L4-domain/codec | 420 | 16 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 13 | 1/4 | 112 |  |
| 103 | `L4-domain/codec/document/mermaid.bs` | L4-domain/codec | 1002 | 55 | used | 8/8 | D4 F4 P2 T4 3.50 A | 0 | 24 | 3/7 | 54 |  |
| 104 | `L4-domain/codec/document/odf_formats.bs` | L4-domain/codec | 1666 | 69 | used | 8/8 | D4 F4 P2 T2 3.00 A | 9 | 53 | 4/14 | 153 |  |
| 105 | `L4-domain/codec/document/office_formats.bs` | L4-domain/codec | 3957 | 112 | used | 8/8 | D4 F3 P2 T0 2.25 B | 6 | 101 | 3/8 | 220 | TODO1 大文件 |
| 106 | `L4-domain/codec/document/ooxml_util.bs` | L4-domain/codec | 257 | 13 | used | 8/8 | D4 F3 P2 T0 2.25 B | 1 | 10 | 0/1 | 65 |  |
| 107 | `L4-domain/codec/document/pdf.bs` | L4-domain/codec | 5753 | 158 | used | 8/8 | D4 F4 P2 T3 3.25 A | 2 | 135 | 1/5 | 388 | TODO2 大文件 长函数388 |
| 108 | `L4-domain/codec/document/roff.bs` | L4-domain/codec | 356 | 13 | used | 8/8 | D4 F4 P2 T4 3.50 A | 2 | 10 | 0/5 | 107 | TODO3 |
| 109 | `L4-domain/codec/document/rst.bs` | L4-domain/codec | 856 | 24 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 17 | 1/5 | 245 |  |
| 110 | `L4-domain/codec/document/rst_inline.bs` | L4-domain/codec | 216 | 5 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 5 | 0/0 | 123 |  |
| 111 | `L4-domain/codec/document/rtf.bs` | L4-domain/codec | 330 | 10 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 7 | 2/3 | 152 |  |
| 112 | `L4-domain/codec/document/subtitle.bs` | L4-domain/codec | 416 | 22 | used | 8/8 | D4 F4 P2 T3 3.25 A | 2 | 18 | 0/3 | 100 |  |
| 113 | `L4-domain/codec/document/svg.bs` | L4-domain/codec | 2623 | 73 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 37 | 1/5 | 241 | 大文件 |
| 114 | `L4-domain/codec/document/table_md.bs` | L4-domain/codec | 297 | 10 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 9 | 0/1 | 58 |  |
| 115 | `L4-domain/codec/document/text_formats.bs` | L4-domain/codec | 389 | 30 | used | 8/8 | D4 F4 P2 T2 3.00 A | 5 | 24 | 1/7 | 54 |  |
| 116 | `L4-domain/codec/document/toml.bs` | L4-domain/codec | 318 | 8 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 6 | 0/3 | 102 | TODO1 |
| 117 | `L4-domain/codec/document/web_formats.bs` | L4-domain/codec | 473 | 20 | used | 8/8 | D4 F4 P2 T2 3.00 A | 3 | 15 | 1/4 | 83 |  |
| 118 | `L4-domain/codec/document/xml.bs` | L4-domain/codec | 792 | 28 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 21 | 1/5 | 149 |  |
| 119 | `L4-domain/codec/document/yaml.bs` | L4-domain/codec | 780 | 32 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 19 | 1/4 | 91 |  |
| 120 | `L4-domain/codec/image/bmp.bs` | L4-domain/codec | 268 | 7 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 4 | 0/1 | 73 |  |
| 121 | `L4-domain/codec/image/gif.bs` | L4-domain/codec | 734 | 15 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 12 | 0/3 | 197 |  |
| 122 | `L4-domain/codec/image/ico.bs` | L4-domain/codec | 225 | 7 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 4 | 1/2 | 55 |  |
| 123 | `L4-domain/codec/image/jpeg.bs` | L4-domain/codec | 6995 | 117 | used | 8/8 | D4 F2 P2 T4 3.00 A | 5 | 91 | 0/7 | 753 | TODO1 大文件 长函数753 |
| 124 | `L4-domain/codec/image/png.bs` | L4-domain/codec | 996 | 20 | used | 8/8 | D4 F4 P2 T4 3.50 A | 2 | 13 | 0/1 | 367 | TODO1 长函数367 |
| 125 | `L4-domain/codec/image/pnm.bs` | L4-domain/codec | 315 | 10 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 6 | 0/0 | 61 |  |
| 126 | `L4-domain/codec/image/tiff.bs` | L4-domain/codec | 770 | 21 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 16 | 1/4 | 198 |  |
| 127 | `L4-domain/codec/video/anim_gif.bs` | L4-domain/codec | 618 | 10 | used | 7/8 | D3 F4 P2 T4 3.25 A | 1 | 8 | 1/2 | 162 | 头注-ai_keywords |
| 128 | `L4-domain/codec/video/apng.bs` | L4-domain/codec | 772 | 11 | used | 7/8 | D3 F4 P2 T3 3.00 A | 1 | 8 | 1/2 | 160 | 头注-ai_keywords |
| 129 | `L4-domain/codec/video/ass.bs` | L4-domain/codec | 514 | 12 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 10 | 0/1 | 97 |  |
| 130 | `L4-domain/codec/video/avi.bs` | L4-domain/codec | 1121 | 39 | used | 8/8 | D4 F4 P2 T4 3.50 A | 2 | 34 | 4/7 | 295 |  |
| 131 | `L4-domain/codec/video/mkv.bs` | L4-domain/codec | 2127 | 72 | used | 8/8 | D4 F4 P2 T4 3.50 A | 3 | 63 | 3/11 | 368 | TODO2 大文件 长函数368 |
| 132 | `L4-domain/codec/video/mp4.bs` | L4-domain/codec | 2192 | 69 | used | 8/8 | D4 F4 P2 T4 3.50 A | 4 | 66 | 5/9 | 403 | 大文件 长函数403 |
| 133 | `L4-domain/codec/video/srt.bs` | L4-domain/codec | 314 | 8 | used | 8/8 | D4 F4 P2 T4 3.50 A | 1 | 6 | 0/2 | 89 |  |
| 134 | `L4-domain/codec/video/timed_text.bs` | L4-domain/codec | 558 | 17 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 16 | 0/0 | 99 |  |
| 135 | `L4-domain/codec/video/ttml.bs` | L4-domain/codec | 640 | 17 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 14 | 0/1 | 94 |  |
| 136 | `L4-domain/codec/video/vtt.bs` | L4-domain/codec | 348 | 8 | used | 8/8 | D4 F4 P2 T4 3.50 A | 1 | 6 | 0/2 | 84 |  |
| 137 | `L4-domain/compiler/codegen.bs` | L4-domain/compiler | 22 | 1 | entry | 7/8 | D3 F4 P1 T3 2.75 B | 1 | 0 | 0/0 | 2 | 头注-complexity 零引用100% |
| 138 | `L4-domain/compiler/codegencore.bs` | L4-domain/compiler | 2652 | 82 | used | 6/8 | D2 F4 P1 T2 2.25 B | 0 | 29 | 0/1 | 240 | 头注-usage,complexity 大文件 |
| 139 | `L4-domain/compiler/lexcore.bs` | L4-domain/compiler | 852 | 33 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 4 | 0/1 | 201 |  |
| 140 | `L4-domain/compiler/lexer.bs` | L4-domain/compiler | 183 | 3 | entry | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 2 | 0/0 | 121 |  |
| 141 | `L4-domain/compiler/parser.bs` | L4-domain/compiler | 75 | 3 | entry | 7/8 | D3 F4 P1 T3 2.75 B | 1 | 2 | 0/0 | 34 | 头注-complexity |
| 142 | `L4-domain/compiler/parsercore.bs` | L4-domain/compiler | 2273 | 112 | used | 7/8 | D3 F2 P1 T2 2.00 B | 4 | 55 | 0/2 | 122 | 头注-complexity TODO2 大文件 |
| 143 | `L4-domain/compiler/sema.bs` | L4-domain/compiler | 15 | 1 | entry | 7/8 | D3 F4 P1 T4 3.00 A | 1 | 0 | 0/0 | 2 | 头注-complexity 零引用100% |
| 144 | `L4-domain/compiler/semacore.bs` | L4-domain/compiler | 4437 | 125 | used | 6/8 | D2 F3 P1 T0 1.50 C | 8 | 76 | 0/6 | 900 | 头注-usage,complexity 大文件 长函数900 |
| 145 | `L4-domain/compression/hub_bzip2.bs` | L4-domain/compression | 640 | 5 | used | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 4 | 0/0 | 507 | 长函数507 |
| 146 | `L4-domain/compression/hub_bzip2_enc.bs` | L4-domain/compression | 488 | 9 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 5 | 0/0 | 267 |  |
| 147 | `L4-domain/compression/hub_gzip.bs` | L4-domain/compression | 259 | 7 | test-only | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 5 | 0/2 | 51 |  |
| 148 | `L4-domain/compression/hub_lz4_frame.bs` | L4-domain/compression | 372 | 8 | test-only | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 7 | 0/0 | 114 |  |
| 149 | `L4-domain/compression/hub_zip.bs` | L4-domain/compression | 727 | 20 | used | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 13 | 0/2 | 156 | TODO1 |
| 150 | `L4-domain/crypto/hub_aes.bs` | L4-domain/crypto | 375 | 19 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 17 | 0/0 | 45 | TODO1 |
| 151 | `L4-domain/crypto/hub_asn1.bs` | L4-domain/crypto | 440 | 21 | used | 8/8 | D4 F4 P2 T2 3.00 A | 5 | 19 | 0/0 | 77 |  |
| 152 | `L4-domain/crypto/hub_bn.bs` | L4-domain/crypto | 645 | 33 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 31 | 0/1 | 67 |  |
| 153 | `L4-domain/crypto/hub_chain.bs` | L4-domain/crypto | 551 | 16 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 16 | 1/2 | 121 |  |
| 154 | `L4-domain/crypto/hub_crerr.bs` | L4-domain/crypto | 53 | 1 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 1 | 0/0 | 4 |  |
| 155 | `L4-domain/crypto/hub_gcm.bs` | L4-domain/crypto | 489 | 26 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 26 | 0/0 | 52 |  |
| 156 | `L4-domain/crypto/hub_hash.bs` | L4-domain/crypto | 186 | 10 | used | 8/8 | D4 F3 P2 T0 2.25 B | 7 | 5 | 0/0 | 22 | 零引用70% |
| 157 | `L4-domain/crypto/hub_hkdf.bs` | L4-domain/crypto | 103 | 2 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 2 | 0/0 | 56 |  |
| 158 | `L4-domain/crypto/hub_hmac.bs` | L4-domain/crypto | 210 | 9 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 8 | 0/0 | 28 |  |
| 159 | `L4-domain/crypto/hub_host.bs` | L4-domain/crypto | 352 | 13 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 11 | 0/2 | 60 |  |
| 160 | `L4-domain/crypto/hub_md5.bs` | L4-domain/crypto | 190 | 6 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 4 | 0/0 | 116 |  |
| 161 | `L4-domain/crypto/hub_p256.bs` | L4-domain/crypto | 491 | 13 | used | 7/8 | D3 F4 P2 T2 2.75 B | 0 | 13 | 0/0 | 111 | 头注-usage |
| 162 | `L4-domain/crypto/hub_rc4.bs` | L4-domain/crypto | 53 | 1 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 1 | 0/0 | 37 |  |
| 163 | `L4-domain/crypto/hub_rsa.bs` | L4-domain/crypto | 290 | 12 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 12 | 0/2 | 55 |  |
| 164 | `L4-domain/crypto/hub_rsapss.bs` | L4-domain/crypto | 161 | 3 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 3 | 0/0 | 94 |  |
| 165 | `L4-domain/crypto/hub_sha2.bs` | L4-domain/crypto | 539 | 23 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 19 | 0/1 | 54 |  |
| 166 | `L4-domain/crypto/hub_tls_session.bs` | L4-domain/crypto | 63 | 2 | used | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 1 | 0/0 | 13 | 零引用100% |
| 167 | `L4-domain/crypto/hub_trust.bs` | L4-domain/crypto | 570 | 25 | used | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 23 | 1/3 | 84 |  |
| 168 | `L4-domain/crypto/hub_x509.bs` | L4-domain/crypto | 594 | 10 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 10 | 0/0 | 207 |  |
| 169 | `L4-domain/crypto/sha1.bs` | L4-domain/crypto | 134 | 1 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 1 | 0/0 | 120 |  |
| 170 | `L4-domain/crypto/tls13_certverify.bs` | L4-domain/crypto | 295 | 9 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 9 | 0/0 | 52 |  |
| 171 | `L4-domain/crypto/tls13_clientauth.bs` | L4-domain/crypto | 185 | 5 | test-only | 7/8 | D3 F4 P2 T3 3.00 A | 3 | 5 | 0/0 | 60 | 头注-usage 零引用60% |
| 172 | `L4-domain/crypto/tls13_clienthello.bs` | L4-domain/crypto | 143 | 4 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 4 | 0/0 | 101 |  |
| 173 | `L4-domain/crypto/tls13_finished.bs` | L4-domain/crypto | 98 | 4 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 4 | 0/0 | 28 |  |
| 174 | `L4-domain/crypto/tls13_handshake.bs` | L4-domain/crypto | 295 | 10 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 10 | 0/0 | 92 |  |
| 175 | `L4-domain/crypto/tls13_hrr.bs` | L4-domain/crypto | 166 | 4 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 4 | 0/0 | 53 |  |
| 176 | `L4-domain/crypto/tls13_keys.bs` | L4-domain/crypto | 71 | 3 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 2 | 0/0 | 35 |  |
| 177 | `L4-domain/crypto/tls13_record.bs` | L4-domain/crypto | 130 | 5 | used | 8/8 | D4 F4 P2 T3 3.25 A | 2 | 5 | 0/0 | 43 |  |
| 178 | `L4-domain/crypto/tls13_serverhello.bs` | L4-domain/crypto | 160 | 2 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 2 | 0/0 | 110 |  |
| 179 | `L4-domain/crypto/tls13_ticket.bs` | L4-domain/crypto | 80 | 3 | test-only | 6/8 | D2 F4 P2 T3 2.75 B | 3 | 2 | 0/0 | 38 | 头注-related,usage 零引用100% |
| 180 | `L4-domain/crypto/tls_consts.bs` | L4-domain/crypto | 71 | 0 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 0 | 0/0 | 0 |  |
| 181 | `L4-domain/crypto/tls_entropy.bs` | L4-domain/crypto | 49 | 2 | used | 8/8 | D4 F4 P2 T4 3.50 A | 0 | 2 | 0/0 | 8 |  |
| 182 | `L4-domain/crypto/tls_handshake.bs` | L4-domain/crypto | 1448 | 67 | used | 8/8 | D4 F4 P2 T4 3.50 A | 12 | 67 | 0/2 | 94 |  |
| 183 | `L4-domain/crypto/tls_prf.bs` | L4-domain/crypto | 115 | 3 | used | 8/8 | D4 F4 P2 T4 3.50 A | 0 | 3 | 0/0 | 54 |  |
| 184 | `L4-domain/crypto/tls_record.bs` | L4-domain/crypto | 276 | 15 | used | 8/8 | D4 F4 P2 T4 3.50 A | 3 | 15 | 0/1 | 35 |  |
| 185 | `L4-domain/document/doc_layout.bs` | L4-domain/document | 880 | 22 | used | 8/8 | D4 F4 P2 T3 3.25 A | 4 | 16 | 0/2 | 289 |  |
| 186 | `L4-domain/document/doc_normalize.bs` | L4-domain/document | 674 | 26 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 25 | 2/6 | 118 |  |
| 187 | `L4-domain/document/doc_vector.bs` | L4-domain/document | 802 | 42 | used | 8/8 | D4 F4 P2 T3 3.25 A | 2 | 39 | 0/1 | 89 |  |
| 188 | `L4-domain/document/hub_document.bs` | L4-domain/document | 370 | 30 | used | 8/8 | D4 F4 P2 T2 3.00 A | 12 | 18 | 0/2 | 34 |  |
| 189 | `L4-domain/document/hub_kv.bs` | L4-domain/document | 109 | 14 | used | 8/8 | D4 F4 P2 T2 3.00 A | 9 | 11 | 0/3 | 8 | 零引用64% |
| 190 | `L4-domain/font/hub_font.bs` | L4-domain/font | 161 | 14 | used | 8/8 | D4 F4 P2 T3 3.25 A | 2 | 8 | 0/0 | 20 |  |
| 191 | `L4-domain/font/hub_font_bake.bs` | L4-domain/font | 308 | 18 | used | 8/8 | D4 F4 P2 T2 3.00 A | 7 | 16 | 0/2 | 54 | TODO1 |
| 192 | `L4-domain/font/hub_font_colr.bs` | L4-domain/font | 440 | 11 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 6 | 0/0 | 92 |  |
| 193 | `L4-domain/font/hub_font_draw.bs` | L4-domain/font | 136 | 2 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 2 | 0/0 | 51 | TODO2 |
| 194 | `L4-domain/font/hub_font_render.bs` | L4-domain/font | 677 | 34 | used | 8/8 | D4 F4 P2 T2 3.00 A | 8 | 29 | 1/14 | 74 |  |
| 195 | `L4-domain/font/hub_text_wrap.bs` | L4-domain/font | 506 | 24 | used | 8/8 | D4 F4 P2 T2 3.00 A | 4 | 17 | 0/1 | 100 |  |
| 196 | `L4-domain/font/hub_truetype.bs` | L4-domain/font | 751 | 39 | used | 7/8 | D3 F4 P1 T2 2.50 B | 11 | 3 | 0/3 | 136 | 头注-complexity |
| 197 | `L4-domain/gui/gui_backend.bs` | L4-domain/gui | 641 | 42 | used | 7/8 | D3 F4 P2 T3 3.00 A | 11 | 31 | 0/8 | 68 | 头注-ai_keywords |
| 198 | `L4-domain/gui/gui_doc_view.bs` | L4-domain/gui | 87 | 4 | test-only | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 4 | 0/0 | 31 | TODO1 |
| 199 | `L4-domain/gui/gui_fontset.bs` | L4-domain/gui | 1077 | 45 | used | 8/8 | D4 F4 P2 T3 3.25 A | 17 | 42 | 0/13 | 73 | TODO22 |
| 200 | `L4-domain/gui/gui_frame.bs` | L4-domain/gui | 1396 | 60 | used | 8/8 | D4 F4 P2 T3 3.25 A | 15 | 40 | 0/2 | 194 | TODO1 |
| 201 | `L4-domain/gui/gui_icon.bs` | L4-domain/gui | 812 | 25 | used | 8/8 | D4 F4 P2 T4 3.50 A | 1 | 25 | 0/2 | 91 | TODO2 |
| 202 | `L4-domain/gui/gui_interact.bs` | L4-domain/gui | 2605 | 98 | used | 8/8 | D4 F4 P2 T4 3.50 A | 1 | 94 | 0/2 | 214 | TODO2 大文件 |
| 203 | `L4-domain/gui/gui_layout.bs` | L4-domain/gui | 888 | 44 | used | 8/8 | D4 F4 P2 T4 3.50 A | 10 | 43 | 0/12 | 410 | TODO1 长函数410 |
| 204 | `L4-domain/gui/gui_surface.bs` | L4-domain/gui | 4022 | 129 | used | 8/8 | D4 F4 P2 T2 3.00 A | 5 | 105 | 0/6 | 183 | TODO7 大文件 |
| 205 | `L4-domain/gui/gui_svg.bs` | L4-domain/gui | 1674 | 36 | used | 8/8 | D4 F4 P2 T4 3.50 A | 1 | 20 | 0/0 | 380 | 长函数380 |
| 206 | `L4-domain/gui/gui_text.bs` | L4-domain/gui | 331 | 19 | used | 8/8 | D4 F4 P2 T4 3.50 A | 7 | 16 | 0/8 | 86 |  |
| 207 | `L4-domain/gui/gui_theme.bs` | L4-domain/gui | 733 | 29 | used | 8/8 | D4 F4 P2 T4 3.50 A | 3 | 26 | 0/3 | 95 |  |
| 208 | `L4-domain/gui/gui_view3d.bs` | L4-domain/gui | 185 | 6 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 4 | 0/0 | 64 |  |
| 209 | `L4-domain/gui/gui_widget.bs` | L4-domain/gui | 1080 | 66 | used | 8/8 | D4 F2 P2 T3 2.75 B | 16 | 59 | 0/8 | 84 | TODO5 |
| 210 | `L4-domain/gui/hub_font_color.bs` | L4-domain/gui | 188 | 4 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 0 | 0/0 | 103 |  |
| 211 | `L4-domain/gui/hub_imagedoc.bs` | L4-domain/gui | 3302 | 181 | used | 8/8 | D4 F4 P2 T2 3.00 A | 5 | 156 | 0/18 | 162 | TODO1 大文件 |
| 212 | `L4-domain/gui/hub_timeline_render.bs` | L4-domain/gui | 383 | 14 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 11 | 0/0 | 93 |  |
| 213 | `L4-domain/media/hub_audio.bs` | L4-domain/media | 485 | 28 | used | 8/8 | D4 F4 P2 T2 3.00 A | 5 | 3 | 0/2 | 45 |  |
| 214 | `L4-domain/media/hub_camera.bs` | L4-domain/media | 194 | 14 | used | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 14 | 2/2 | 35 |  |
| 215 | `L4-domain/media/hub_color.bs` | L4-domain/media | 277 | 31 | used | 8/8 | D4 F4 P2 T2 3.00 A | 19 | 11 | 0/0 | 21 | 零引用61% |
| 216 | `L4-domain/media/hub_gfx.bs` | L4-domain/media | 1345 | 63 | used | 8/8 | D4 F4 P2 T2 3.00 A | 5 | 22 | 0/1 | 152 |  |
| 217 | `L4-domain/media/hub_gpath.bs` | L4-domain/media | 299 | 23 | used | 8/8 | D4 F4 P2 T2 3.00 A | 4 | 1 | 0/2 | 37 |  |
| 218 | `L4-domain/media/hub_image.bs` | L4-domain/media | 425 | 18 | used | 8/8 | D4 F4 P2 T2 3.00 A | 9 | 1 | 0/0 | 109 | 零引用50% |
| 219 | `L4-domain/media/hub_image_fx.bs` | L4-domain/media | 505 | 22 | used | 8/8 | D4 F4 P2 T2 3.00 A | 11 | 2 | 1/1 | 53 | 零引用50% |
| 220 | `L4-domain/media/hub_layer.bs` | L4-domain/media | 298 | 23 | used | 8/8 | D4 F4 P2 T2 3.00 A | 18 | 17 | 0/8 | 47 | 零引用78% |
| 221 | `L4-domain/media/hub_mat4.bs` | L4-domain/media | 216 | 15 | used | 8/8 | D4 F4 P2 T2 3.00 A | 3 | 15 | 0/2 | 32 |  |
| 222 | `L4-domain/media/hub_mesh.bs` | L4-domain/media | 166 | 11 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 11 | 0/0 | 41 |  |
| 223 | `L4-domain/media/hub_mesh_render.bs` | L4-domain/media | 104 | 1 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 1 | 0/0 | 79 |  |
| 224 | `L4-domain/media/hub_render.bs` | L4-domain/media | 940 | 20 | used | 8/8 | D4 F4 P2 T2 3.00 A | 9 | 7 | 0/0 | 235 |  |
| 225 | `L4-domain/media/hub_scene2d.bs` | L4-domain/media | 135 | 4 | test-only | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 3 | 0/1 | 80 |  |
| 226 | `L4-domain/media/hub_scene3d.bs` | L4-domain/media | 198 | 13 | used | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 13 | 0/0 | 29 |  |
| 227 | `L4-domain/media/hub_scene_render.bs` | L4-domain/media | 214 | 3 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 3 | 0/0 | 165 |  |
| 228 | `L4-domain/media/hub_sdf.bs` | L4-domain/media | 8608 | 339 | used | 8/8 | D4 F4 P2 T2 3.00 A | 43 | 248 | 2/16 | 428 | 大文件 长函数428 |
| 229 | `L4-domain/media/hub_shape.bs` | L4-domain/media | 250 | 9 | used | 7/8 | D4 F4 P1 T2 2.75 B | 8 | 0 | 0/1 | 58 | 头注-complexity 零引用89% |
| 230 | `L4-domain/media/hub_subtitle.bs` | L4-domain/media | 497 | 22 | used | 8/8 | D4 F4 P2 T2 3.00 A | 5 | 21 | 0/0 | 44 |  |
| 231 | `L4-domain/media/hub_timeline.bs` | L4-domain/media | 345 | 17 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 17 | 0/2 | 49 |  |
| 232 | `L4-domain/media/hub_video.bs` | L4-domain/media | 713 | 36 | used | 8/8 | D4 F4 P2 T2 3.00 A | 15 | 7 | 0/0 | 79 | TODO1 |
| 233 | `L4-domain/media/hub_video_fx.bs` | L4-domain/media | 503 | 10 | used | 8/8 | D4 F4 P2 T2 3.00 A | 4 | 1 | 0/0 | 128 |  |
| 234 | `L4-domain/network/hub_dns.bs` | L4-domain/network | 298 | 8 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 4 | 0/0 | 54 |  |
| 235 | `L4-domain/network/hub_ftp.bs` | L4-domain/network | 650 | 27 | used | 8/8 | D4 F4 P2 T2 3.00 A | 8 | 27 | 0/5 | 80 |  |
| 236 | `L4-domain/network/hub_hpack.bs` | L4-domain/network | 626 | 13 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 12 | 0/0 | 210 | TODO1 |
| 237 | `L4-domain/network/hub_http.bs` | L4-domain/network | 550 | 25 | used | 8/8 | D4 F4 P2 T2 3.00 A | 10 | 23 | 0/3 | 74 |  |
| 238 | `L4-domain/network/hub_http2.bs` | L4-domain/network | 581 | 40 | test-only | 8/8 | D4 F4 P2 T2 3.00 A | 17 | 18 | 0/0 | 66 |  |
| 239 | `L4-domain/network/hub_imap.bs` | L4-domain/network | 544 | 20 | used | 8/8 | D4 F4 P2 T2 3.00 A | 4 | 19 | 0/2 | 44 |  |
| 240 | `L4-domain/network/hub_jsonrpc.bs` | L4-domain/network | 398 | 8 | test-only | 8/8 | D4 F4 P2 T2 3.00 A | 5 | 8 | 0/0 | 122 | 零引用62% |
| 241 | `L4-domain/network/hub_mqtt.bs` | L4-domain/network | 738 | 38 | used | 8/8 | D4 F4 P2 T2 3.00 A | 9 | 37 | 0/1 | 56 |  |
| 242 | `L4-domain/network/hub_notify.bs` | L4-domain/network | 149 | 3 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 1 | 0/0 | 58 |  |
| 243 | `L4-domain/network/hub_pop3.bs` | L4-domain/network | 468 | 22 | used | 8/8 | D4 F4 P2 T2 3.00 A | 7 | 22 | 0/6 | 54 |  |
| 244 | `L4-domain/network/hub_redis.bs` | L4-domain/network | 657 | 32 | used | 8/8 | D4 F4 P2 T2 3.00 A | 5 | 31 | 0/3 | 101 |  |
| 245 | `L4-domain/network/hub_smtp.bs` | L4-domain/network | 588 | 22 | used | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 19 | 0/0 | 48 |  |
| 246 | `L4-domain/network/hub_sse.bs` | L4-domain/network | 551 | 8 | test-only | 8/8 | D4 F4 P2 T2 3.00 A | 6 | 8 | 0/1 | 196 | 零引用75% |
| 247 | `L4-domain/network/hub_ssh.bs` | L4-domain/network | 331 | 16 | used | 8/8 | D4 F4 P2 T2 3.00 A | 7 | 15 | 0/0 | 34 |  |
| 248 | `L4-domain/network/hub_ssh_auth.bs` | L4-domain/network | 210 | 10 | test-only | 0/8 | D0 F4 P1 T2 1.75 C | 7 | 10 | 0/0 | 34 | 头注-title,layer,category,description,related,ai_keywords,usage,complexity // 零引用70% |
| 249 | `L4-domain/network/hub_ssh_cipher.bs` | L4-domain/network | 181 | 6 | test-only | 0/8 | D0 F4 P1 T2 1.75 C | 2 | 6 | 0/0 | 50 | 头注-title,layer,category,description,related,ai_keywords,usage,complexity // |
| 250 | `L4-domain/network/hub_ssh_crypto.bs` | L4-domain/network | 155 | 8 | used | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 8 | 0/0 | 82 |  |
| 251 | `L4-domain/network/hub_ssh_hostkey.bs` | L4-domain/network | 180 | 4 | test-only | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 4 | 0/0 | 51 |  |
| 252 | `L4-domain/network/hub_ssh_kex.bs` | L4-domain/network | 145 | 6 | test-only | 6/8 | D2 F4 P2 T2 2.50 B | 4 | 6 | 0/0 | 29 | 头注-related,usage 零引用67% |
| 253 | `L4-domain/network/hub_ssh_proto.bs` | L4-domain/network | 1035 | 27 | draft | 8/8 | D4 F2 P2 T0 2.00 B | 11 | 27 | 0/0 | 151 | TODO2 |
| 254 | `L4-domain/network/hub_ssh_transport.bs` | L4-domain/network | 341 | 14 | used | 8/8 | D4 F4 P2 T2 3.00 A | 4 | 14 | 1/3 | 39 |  |
| 255 | `L4-domain/network/hub_tcp_socket.bs` | L4-domain/network | 152 | 12 | used | 8/8 | D4 F4 P2 T2 3.00 A | 6 | 7 | 2/2 | 29 | 零引用50% |
| 256 | `L4-domain/network/hub_tls13_con.bs` | L4-domain/network | 849 | 22 | used | 8/8 | D4 F3 P2 T0 2.25 B | 1 | 21 | 0/2 | 334 | 长函数334 |
| 257 | `L4-domain/network/hub_tls_con.bs` | L4-domain/network | 466 | 16 | used | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 14 | 0/1 | 66 |  |
| 258 | `L4-domain/network/hub_tls_recv_http.bs` | L4-domain/network | 98 | 3 | used | 8/8 | D4 F3 P2 T0 2.25 B | 0 | 3 | 0/0 | 41 |  |
| 259 | `L4-domain/network/hub_url.bs` | L4-domain/network | 209 | 5 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 2 | 0/0 | 98 |  |
| 260 | `L4-domain/network/hub_web_socket.bs` | L4-domain/network | 280 | 9 | used | 8/8 | D4 F4 P2 T2 3.00 A | 3 | 9 | 0/3 | 83 |  |
| 261 | `L4-domain/network/hub_ws_server.bs` | L4-domain/network | 460 | 11 | used | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 9 | 0/1 | 138 |  |
| 262 | `L4-domain/network/net_common.bs` | L4-domain/network | 200 | 9 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 4 | 0/0 | 28 |  |
| 263 | `L4-domain/network/ssh_crypto_adapt.bs` | L4-domain/network | 279 | 17 | used | 6/8 | D2 F4 P1 T2 2.25 B | 0 | 15 | 0/0 | 40 | 头注-usage,complexity |
| 264 | `L4-domain/network/tls_session_ops.bs` | L4-domain/network | 109 | 15 | test-only | 8/8 | D4 F4 P2 T2 3.00 A | 15 | 9 | 2/2 | 21 | 零引用100% |
| 265 | `L4-domain/system/hub_cli.bs` | L4-domain/system | 244 | 8 | used | 8/8 | D4 F3 P2 T0 2.25 B | 0 | 8 | 0/0 | 59 |  |
| 266 | `L4-domain/system/hub_datetime.bs` | L4-domain/system | 70 | 10 | used | 8/8 | D4 F4 P2 T2 3.00 A | 9 | 2 | 0/0 | 9 | 零引用90% |
| 267 | `L4-domain/system/hub_file.bs` | L4-domain/system | 236 | 15 | used | 8/8 | D4 F4 P2 T2 3.00 A | 6 | 12 | 0/1 | 35 |  |
| 268 | `L4-domain/system/hub_linebuf.bs` | L4-domain/system | 119 | 7 | used | 8/8 | D4 F3 P2 T0 2.25 B | 1 | 7 | 0/1 | 32 |  |
| 269 | `L4-domain/system/hub_process.bs` | L4-domain/system | 535 | 19 | used | 8/8 | D4 F4 P2 T2 3.00 A | 7 | 14 | 0/0 | 91 |  |
| 270 | `L4-domain/system/hub_thread.bs` | L4-domain/system | 103 | 13 | used | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 13 | 0/0 | 21 |  |
| 271 | `L5-pipe/compile_pipe.bs` | L5-pipe | 535 | 25 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 20 | 0/1 | 38 |  |
| 272 | `L5-pipe/doc_pipe.bs` | L5-pipe | 446 | 18 | used | 8/8 | D4 F4 P2 T3 3.25 A | 9 | 12 | 0/1 | 52 | 零引用50% |
| 273 | `L5-pipe/lsp_pipe.bs` | L5-pipe | 972 | 52 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 49 | 1/3 | 72 |  |
| 274 | `L5-pipe/net_pipe.bs` | L5-pipe | 1227 | 74 | test-only | 8/8 | D4 F2 P2 T4 3.00 A | 7 | 67 | 0/4 | 50 | TODO5 |
| 275 | `L5-pipe/render_pipe.bs` | L5-pipe | 531 | 16 | used | 8/8 | D4 F2 P2 T3 2.75 B | 1 | 15 | 0/1 | 63 | TODO1 |
| 276 | `L5-pipe/renderdocpipe.bs` | L5-pipe | 2161 | 78 | used | 7/8 | D3 F4 P2 T2 2.75 B | 2 | 73 | 4/4 | 147 | 头注-ai_keywords TODO1 大文件 |
| 277 | `L6-app/agent/acp.bs` | L6-app/agent | 229 | 10 | used | 8/8 | D4 F2 P2 T3 2.75 B | 7 | 6 | 0/0 | 28 | TODO3 零引用70% |
| 278 | `L6-app/agent/acp_agent.bs` | L6-app/agent | 144 | 5 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 5 | 0/0 | 39 |  |
| 279 | `L6-app/agent/acp_peer.bs` | L6-app/agent | 126 | 5 | test-only | 8/8 | D4 F4 P2 T3 3.25 A | 5 | 5 | 0/0 | 31 | 零引用100% |
| 280 | `L6-app/agent/acp_wire.bs` | L6-app/agent | 127 | 7 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 7 | 0/4 | 42 |  |
| 281 | `L6-app/agent/agent_host.bs` | L6-app/agent | 3073 | 112 | used | 8/8 | D4 F4 P2 T4 3.50 A | 12 | 111 | 0/10 | 297 | 大文件 |
| 282 | `L6-app/agent/agent_tool.bs` | L6-app/agent | 383 | 27 | used | 8/8 | D4 F4 P2 T2 3.00 A | 8 | 24 | 0/15 | 43 |  |
| 283 | `L6-app/agent/approve_list.bs` | L6-app/agent | 102 | 3 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 3 | 0/0 | 38 |  |
| 284 | `L6-app/agent/audit.bs` | L6-app/agent | 233 | 11 | used | 8/8 | D4 F4 P2 T3 3.25 A | 4 | 11 | 0/5 | 59 |  |
| 285 | `L6-app/agent/autonomy.bs` | L6-app/agent | 148 | 9 | used | 8/8 | D4 F4 P2 T3 3.25 A | 7 | 7 | 0/2 | 35 | 零引用78% |
| 286 | `L6-app/agent/backup.bs` | L6-app/agent | 287 | 7 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 7 | 0/0 | 96 |  |
| 287 | `L6-app/agent/backup_enc.bs` | L6-app/agent | 167 | 4 | test-only | 8/8 | D4 F4 P2 T3 3.25 A | 2 | 4 | 0/0 | 61 | 零引用50% |
| 288 | `L6-app/agent/bs_agent.bs` | L6-app/agent | 1106 | 53 | entry | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 50 | 0/0 | 293 |  |
| 289 | `L6-app/agent/bs_cli.bs` | L6-app/agent | 1240 | 38 | entry | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 36 | 0/1 | 132 |  |
| 290 | `L6-app/agent/catalog.bs` | L6-app/agent | 98 | 3 | used | 8/8 | D4 F3 P2 T0 2.25 B | 0 | 3 | 0/0 | 37 |  |
| 291 | `L6-app/agent/ckb/index.bs` | L6-app/agent | 2063 | 99 | used | 8/8 | D4 F4 P2 T3 3.25 A | 2 | 91 | 0/11 | 126 | 大文件 |
| 292 | `L6-app/agent/fix_ledger.bs` | L6-app/agent | 245 | 10 | used | 8/8 | D4 F4 P2 T3 3.25 A | 2 | 10 | 0/5 | 40 |  |
| 293 | `L6-app/agent/hub_agent.bs` | L6-app/agent | 177 | 9 | used | 8/8 | D4 F4 P2 T2 3.00 A | 6 | 6 | 0/0 | 22 | 零引用67% |
| 294 | `L6-app/agent/hub_plugin.bs` | L6-app/agent | 165 | 6 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 6 | 0/0 | 32 |  |
| 295 | `L6-app/agent/hub_plugin_conformance.bs` | L6-app/agent | 79 | 2 | test-only | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 2 | 0/0 | 32 | 零引用50% |
| 296 | `L6-app/agent/hub_plugin_registry.bs` | L6-app/agent | 208 | 9 | test-only | 8/8 | D4 F4 P2 T3 3.25 A | 6 | 9 | 0/5 | 47 | 零引用67% |
| 297 | `L6-app/agent/idle.bs` | L6-app/agent | 392 | 17 | used | 8/8 | D4 F4 P2 T3 3.25 A | 2 | 17 | 0/5 | 50 |  |
| 298 | `L6-app/agent/journal.bs` | L6-app/agent | 476 | 23 | used | 8/8 | D4 F4 P2 T3 3.25 A | 4 | 23 | 0/4 | 63 |  |
| 299 | `L6-app/agent/llm/llm_provider.bs` | L6-app/agent | 1194 | 53 | used | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 51 | 2/19 | 168 |  |
| 300 | `L6-app/agent/llm/llm_transport.bs` | L6-app/agent | 220 | 12 | used | 8/8 | D4 F4 P2 T2 3.00 A | 7 | 10 | 0/3 | 24 | 零引用58% |
| 301 | `L6-app/agent/llm/llm_wire.bs` | L6-app/agent | 795 | 40 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 31 | 0/5 | 81 |  |
| 302 | `L6-app/agent/llm/transport_http.bs` | L6-app/agent | 200 | 6 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 5 | 0/1 | 59 |  |
| 303 | `L6-app/agent/llm/transport_https.bs` | L6-app/agent | 462 | 16 | used | 8/8 | D4 F4 P2 T2 3.00 A | 3 | 10 | 0/1 | 87 |  |
| 304 | `L6-app/agent/manifest_util.bs` | L6-app/agent | 112 | 5 | used | 8/8 | D4 F3 P2 T0 2.25 B | 0 | 5 | 0/0 | 28 |  |
| 305 | `L6-app/agent/mcp/audiomcp.bs` | L6-app/agent | 53 | 1 | entry | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 0 | 0/0 | 39 | 零引用100% |
| 306 | `L6-app/agent/mcp/audiomcp_lib.bs` | L6-app/agent | 5255 | 192 | used | 8/8 | D4 F4 P2 T2 3.00 A | 4 | 122 | 2/35 | 194 | 大文件 |
| 307 | `L6-app/agent/mcp/broker.bs` | L6-app/agent | 622 | 31 | used | 8/8 | D4 F4 P2 T3 3.25 A | 4 | 31 | 0/12 | 74 |  |
| 308 | `L6-app/agent/mcp/client.bs` | L6-app/agent | 496 | 27 | used | 8/8 | D4 F4 P2 T3 3.25 A | 2 | 25 | 0/2 | 69 |  |
| 309 | `L6-app/agent/mcp/guimcp.bs` | L6-app/agent | 113 | 3 | entry | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 2 | 0/0 | 43 |  |
| 310 | `L6-app/agent/mcp/guimcp_lib.bs` | L6-app/agent | 1756 | 64 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 62 | 1/11 | 100 |  |
| 311 | `L6-app/agent/mcp/imagemcp.bs` | L6-app/agent | 54 | 1 | entry | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 0 | 0/0 | 40 | 零引用100% |
| 312 | `L6-app/agent/mcp/imagemcp_lib.bs` | L6-app/agent | 3092 | 114 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 79 | 1/22 | 96 | 大文件 |
| 313 | `L6-app/agent/mcp/sdfmcp.bs` | L6-app/agent | 57 | 1 | entry | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 0 | 0/0 | 43 | 零引用100% |
| 314 | `L6-app/agent/mcp/sdfmcp_lib.bs` | L6-app/agent | 5821 | 200 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 148 | 2/36 | 356 | 大文件 长函数356 |
| 315 | `L6-app/agent/mcp/server_lib.bs` | L6-app/agent | 351 | 14 | used | 8/8 | D4 F2 P2 T2 2.50 B | 0 | 13 | 0/6 | 56 | TODO1 |
| 316 | `L6-app/agent/mcp/server_main.bs` | L6-app/agent | 30 | 1 | entry | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 0 | 0/0 | 16 | 零引用100% |
| 317 | `L6-app/agent/mcp/videomcp.bs` | L6-app/agent | 52 | 1 | entry | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 0 | 0/0 | 40 | 零引用100% |
| 318 | `L6-app/agent/mcp/videomcp_core.bs` | L6-app/agent | 345 | 27 | used | 8/8 | D4 F3 P2 T0 2.25 B | 1 | 22 | 1/10 | 33 |  |
| 319 | `L6-app/agent/mcp/videomcp_lib.bs` | L6-app/agent | 95 | 2 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 2 | 0/0 | 44 |  |
| 320 | `L6-app/agent/mcp/videomcp_plan.bs` | L6-app/agent | 905 | 39 | used | 8/8 | D4 F3 P2 T0 2.25 B | 0 | 38 | 0/4 | 94 |  |
| 321 | `L6-app/agent/mcp/videomcp_render.bs` | L6-app/agent | 1148 | 38 | used | 8/8 | D4 F3 P2 T0 2.25 B | 1 | 30 | 1/4 | 111 |  |
| 322 | `L6-app/agent/mcp/videomcp_tools.bs` | L6-app/agent | 974 | 17 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 15 | 0/1 | 248 |  |
| 323 | `L6-app/agent/media/image_gen.bs` | L6-app/agent | 185 | 8 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 8 | 2/2 | 54 |  |
| 324 | `L6-app/agent/memory/store.bs` | L6-app/agent | 945 | 50 | used | 8/8 | D4 F4 P2 T4 3.50 A | 9 | 46 | 2/15 | 72 |  |
| 325 | `L6-app/agent/memory/wire.bs` | L6-app/agent | 94 | 2 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 2 | 0/0 | 40 | 零引用50% |
| 326 | `L6-app/agent/msg_log.bs` | L6-app/agent | 265 | 19 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 19 | 0/10 | 23 |  |
| 327 | `L6-app/agent/notify_queue.bs` | L6-app/agent | 377 | 20 | used | 8/8 | D4 F4 P2 T3 3.25 A | 2 | 20 | 0/4 | 37 |  |
| 328 | `L6-app/agent/orchestrator.bs` | L6-app/agent | 1854 | 73 | used | 8/8 | D4 F4 P2 T2 3.00 A | 9 | 68 | 0/18 | 133 |  |
| 329 | `L6-app/agent/prompt_build.bs` | L6-app/agent | 946 | 39 | used | 8/8 | D4 F4 P2 T4 3.50 A | 7 | 37 | 0/5 | 70 |  |
| 330 | `L6-app/agent/repair_plan.bs` | L6-app/agent | 170 | 11 | used | 8/8 | D4 F4 P2 T3 3.25 A | 4 | 11 | 0/3 | 21 |  |
| 331 | `L6-app/agent/router.bs` | L6-app/agent | 60 | 2 | used | 8/8 | D4 F4 P2 T4 3.50 A | 0 | 2 | 0/0 | 36 |  |
| 332 | `L6-app/agent/rpc_frame.bs` | L6-app/agent | 544 | 30 | used | 8/8 | D4 F4 P2 T2 3.00 A | 3 | 30 | 0/13 | 115 |  |
| 333 | `L6-app/agent/session.bs` | L6-app/agent | 861 | 35 | used | 8/8 | D4 F4 P2 T4 3.50 A | 4 | 34 | 2/12 | 143 | TODO1 |
| 334 | `L6-app/agent/skill.bs` | L6-app/agent | 245 | 10 | used | 8/8 | D4 F4 P2 T4 3.50 A | 1 | 9 | 0/0 | 78 |  |
| 335 | `L6-app/agent/subagent.bs` | L6-app/agent | 1194 | 58 | used | 8/8 | D4 F4 P2 T3 3.25 A | 5 | 58 | 0/13 | 93 |  |
| 336 | `L6-app/agent/task_tree.bs` | L6-app/agent | 1413 | 80 | used | 8/8 | D4 F4 P2 T4 3.50 A | 13 | 76 | 0/9 | 75 |  |
| 337 | `L6-app/agent/tool_args.bs` | L6-app/agent | 142 | 7 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 7 | 0/1 | 27 |  |
| 338 | `L6-app/agent/tool_ctx.bs` | L6-app/agent | 598 | 43 | used | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 43 | 0/23 | 31 |  |
| 339 | `L6-app/agent/tool_guard.bs` | L6-app/agent | 656 | 22 | used | 8/8 | D4 F4 P2 T2 3.00 A | 3 | 17 | 0/0 | 148 |  |
| 340 | `L6-app/agent/tool_package.bs` | L6-app/agent | 153 | 8 | used | 8/8 | D4 F4 P2 T3 3.25 A | 2 | 8 | 0/4 | 42 |  |
| 341 | `L6-app/agent/tool_package_canary.bs` | L6-app/agent | 225 | 11 | test-only | 8/8 | D4 F4 P2 T3 3.25 A | 7 | 11 | 0/8 | 41 | 零引用64% |
| 342 | `L6-app/agent/tool_package_check.bs` | L6-app/agent | 63 | 2 | test-only | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 2 | 0/0 | 25 | 零引用50% |
| 343 | `L6-app/agent/tool_package_registry.bs` | L6-app/agent | 150 | 6 | test-only | 8/8 | D4 F4 P2 T3 3.25 A | 4 | 6 | 0/5 | 42 | 零引用67% |
| 344 | `L6-app/agent/tool_path.bs` | L6-app/agent | 415 | 8 | used | 8/8 | D4 F4 P2 T4 3.50 A | 1 | 7 | 0/0 | 118 |  |
| 345 | `L6-app/agent/tools/api_detail.bs` | L6-app/agent | 44 | 1 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 1 | 0/0 | 25 |  |
| 346 | `L6-app/agent/tools/api_lookup.bs` | L6-app/agent | 73 | 2 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 2 | 0/0 | 43 |  |
| 347 | `L6-app/agent/tools/registry.bs` | L6-app/agent | 194 | 3 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 2 | 0/0 | 80 |  |
| 348 | `L6-app/agent/tools/tool_anim.bs` | L6-app/agent | 123 | 2 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 2 | 0/0 | 91 |  |
| 349 | `L6-app/agent/tools/tool_bash.bs` | L6-app/agent | 90 | 1 | used | 8/8 | D4 F3 P2 T0 2.25 B | 0 | 1 | 0/0 | 59 |  |
| 350 | `L6-app/agent/tools/tool_common.bs` | L6-app/agent | 230 | 7 | used | 8/8 | D4 F3 P2 T0 2.25 B | 1 | 7 | 0/0 | 46 |  |
| 351 | `L6-app/agent/tools/tool_compile.bs` | L6-app/agent | 422 | 11 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 11 | 0/0 | 74 |  |
| 352 | `L6-app/agent/tools/tool_context.bs` | L6-app/agent | 127 | 5 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 5 | 0/0 | 30 |  |
| 353 | `L6-app/agent/tools/tool_doc.bs` | L6-app/agent | 171 | 3 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 3 | 0/0 | 66 |  |
| 354 | `L6-app/agent/tools/tool_edit.bs` | L6-app/agent | 71 | 1 | used | 8/8 | D4 F3 P2 T0 2.25 B | 0 | 1 | 0/0 | 48 |  |
| 355 | `L6-app/agent/tools/tool_image.bs` | L6-app/agent | 179 | 3 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 3 | 0/0 | 129 |  |
| 356 | `L6-app/agent/tools/tool_mail_read.bs` | L6-app/agent | 60 | 1 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 1 | 0/0 | 39 |  |
| 357 | `L6-app/agent/tools/tool_mail_send.bs` | L6-app/agent | 63 | 1 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 1 | 0/0 | 42 |  |
| 358 | `L6-app/agent/tools/tool_mcp.bs` | L6-app/agent | 90 | 1 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 1 | 0/0 | 67 |  |
| 359 | `L6-app/agent/tools/tool_memory.bs` | L6-app/agent | 138 | 2 | used | 8/8 | D4 F3 P2 T0 2.25 B | 0 | 2 | 0/0 | 88 |  |
| 360 | `L6-app/agent/tools/tool_notify.bs` | L6-app/agent | 49 | 1 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 1 | 0/0 | 27 |  |
| 361 | `L6-app/agent/tools/tool_plan.bs` | L6-app/agent | 292 | 11 | used | 8/8 | D4 F4 P2 T4 3.50 A | 0 | 11 | 0/0 | 51 |  |
| 362 | `L6-app/agent/tools/tool_read.bs` | L6-app/agent | 121 | 3 | used | 8/8 | D4 F3 P2 T0 2.25 B | 0 | 3 | 0/0 | 37 |  |
| 363 | `L6-app/agent/tools/tool_run.bs` | L6-app/agent | 126 | 2 | used | 8/8 | D4 F3 P2 T0 2.25 B | 0 | 2 | 0/0 | 55 |  |
| 364 | `L6-app/agent/tools/tool_task.bs` | L6-app/agent | 326 | 7 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 7 | 0/0 | 137 |  |
| 365 | `L6-app/agent/tools/tool_write.bs` | L6-app/agent | 67 | 1 | used | 8/8 | D4 F3 P2 T0 2.25 B | 0 | 1 | 0/0 | 43 |  |
| 366 | `L6-app/agent/ui_chat.bs` | L6-app/agent | 166 | 3 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 3 | 0/0 | 97 |  |
| 367 | `L6-app/agent/ui_page.bs` | L6-app/agent | 667 | 38 | used | 8/8 | D4 F4 P2 T3 3.25 A | 10 | 34 | 0/8 | 81 |  |
| 368 | `L6-app/agent/ui_stream.bs` | L6-app/agent | 288 | 11 | used | 8/8 | D4 F4 P2 T4 3.50 A | 3 | 9 | 0/3 | 104 |  |
| 369 | `L6-app/agent/ui_template.bs` | L6-app/agent | 858 | 43 | used | 8/8 | D4 F4 P2 T2 3.00 A | 6 | 41 | 0/8 | 164 |  |
| 370 | `L6-app/agent/verifier.bs` | L6-app/agent | 1613 | 41 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 41 | 0/0 | 170 |  |
| 371 | `L6-app/compiler/bs_host.bs` | L6-app/compiler | 474 | 16 | entry | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 12 | 1/2 | 103 |  |
| 372 | `L6-app/compiler/bs_lsp.bs` | L6-app/compiler | 80 | 2 | entry | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 1 | 0/0 | 29 | 零引用50% |
| 373 | `L6-app/gui/agent_channel.bs` | L6-app/gui | 287 | 9 | used | 7/8 | D3 F4 P2 T2 2.75 B | 0 | 9 | 0/2 | 73 | 头注-ai_keywords |
| 374 | `L6-app/gui/bs_client.bs` | L6-app/gui | 618 | 8 | entry | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 7 | 1/2 | 288 |  |
| 375 | `L6-app/gui/bsagent_client.bs` | L6-app/gui | 483 | 21 | entry | 7/8 | D3 F3 P2 T0 2.00 B | 2 | 16 | 0/1 | 124 | 头注-ai_keywords |
| 376 | `L6-app/gui/bsclient.bs` | L6-app/gui | 2500 | 87 | entry | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 64 | 1/5 | 211 | 大文件 |
| 377 | `L6-app/gui/gui_app.bs` | L6-app/gui | 2064 | 100 | used | 8/8 | D4 F4 P2 T2 3.00 A | 5 | 44 | 0/2 | 322 | 大文件 长函数322 |
| 378 | `L6-app/gui/gui_demo_tabs.bs` | L6-app/gui | 2118 | 40 | entry | 8/8 | D4 F3 P2 T0 2.25 B | 1 | 27 | 2/3 | 755 | 大文件 长函数755 |
| 379 | `L6-app/gui/gui_window.bs` | L6-app/gui | 310 | 19 | used | 8/8 | D4 F4 P2 T2 3.00 A | 9 | 15 | 0/8 | 80 |  |
| 380 | `L6-app/gui/ui_event.bs` | L6-app/gui | 131 | 5 | used | 7/8 | D3 F3 P2 T0 2.00 B | 1 | 4 | 0/1 | 26 | 头注-ai_keywords |
| 381 | `core.bs` | core | 427 | 4 | used | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 1 | 0/0 | 132 | TODO1 零引用50% |
