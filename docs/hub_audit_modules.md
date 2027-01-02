# 逐模块附录（由 `hub_audit.py --modules` 生成）
# `@score` 列 = doc/fn/perf/test + avg + grade；完整四维见各模块头部或 `module_score.py --report`。

| # | 模块 | 层/子域 | 行 | 函数 | 可达 | 头注 | @score | 零引用 | 裸Ptr | 重复(精确/结构) | 最长函数 | 备注 |
|---:|---|---|---:|---:|---|---|---:|---:|---:|---|---:|---|
| 1 | `L1-base/hub_cell.bs` | L1-base | 101 | 10 | used | 8/8 | D4 F4 P2 T3 3.25 A | 7 | 10 | 0/2 | 7 | 零引用70% |
| 2 | `L1-base/hub_crc32.bs` | L1-base | 52 | 1 | used | 8/8 | D4 F4 P3 T2 3.25 A | 0 | 1 | 0/0 | 25 |  |
| 3 | `L1-base/hub_deflate.bs` | L1-base | 874 | 28 | used | 8/8 | D4 F4 P3 T2 3.25 A | 1 | 12 | 0/0 | 126 |  |
| 4 | `L1-base/hub_deflate_enc.bs` | L1-base | 1289 | 38 | used | 8/8 | D4 F4 P3 T2 3.25 A | 0 | 17 | 0/5 | 177 |  |
| 5 | `L1-base/hub_fn.bs` | L1-base | 45 | 0 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 0 | 0/0 | 0 |  |
| 6 | `L1-base/hub_handle.bs` | L1-base | 215 | 12 | test-only | 8/8 | D4 F3 P2 T0 2.25 B | 12 | 4 | 0/1 | 38 | 零引用100% |
| 7 | `L1-base/hub_header.bs` | L1-base | 155 | 11 | used | 8/8 | D4 F4 P2 T2 3.00 A | 9 | 6 | 0/0 | 13 | 零引用82% |
| 8 | `L1-base/hub_lz4.bs` | L1-base | 310 | 10 | used | 8/8 | D4 F4 P3 T2 3.25 A | 0 | 7 | 0/0 | 85 |  |
| 9 | `L1-base/hub_math.bs` | L1-base | 39 | 3 | used | 8/8 | D4 F3 P2 T0 2.25 B | 0 | 0 | 0/0 | 7 |  |
| 10 | `L1-base/hub_meta.bs` | L1-base | 196 | 12 | used | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 12 | 0/2 | 20 |  |
| 11 | `L1-base/hub_ptr.bs` | L1-base | 175 | 33 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 32 | 0/0 | 7 |  |
| 12 | `L1-base/hub_ref.bs` | L1-base | 133 | 12 | used | 8/8 | D4 F3 P2 T0 2.25 B | 8 | 12 | 0/3 | 17 | 零引用67% |
| 13 | `L1-base/hub_slot.bs` | L1-base | 39 | 6 | used | 8/8 | D4 F3 P2 T0 2.25 B | 6 | 6 | 0/4 | 3 | 零引用100% |
| 14 | `L1-base/hub_text.bs` | L1-base | 1090 | 58 | used | 8/8 | D4 F4 P3 T3 3.50 A | 20 | 38 | 0/9 | 68 |  |
| 15 | `L1-base/hub_value.bs` | L1-base | 221 | 19 | used | 8/8 | D4 F4 P2 T2 3.00 A | 15 | 3 | 0/0 | 22 | 零引用79% |
| 16 | `L2-structure/hub_array.bs` | L2-structure | 178 | 16 | test-only | 8/8 | D4 F3 P2 T0 2.25 B | 12 | 2 | 0/0 | 15 | 零引用75% |
| 17 | `L2-structure/hub_buffer.bs` | L2-structure | 106 | 8 | used | 8/8 | D4 F4 P2 T2 3.00 A | 4 | 3 | 0/1 | 15 | 零引用50% |
| 18 | `L2-structure/hub_deque.bs` | L2-structure | 102 | 12 | test-only | 8/8 | D4 F3 P2 T0 2.25 B | 11 | 7 | 0/1 | 15 | 零引用92% |
| 19 | `L2-structure/hub_ebml.bs` | L2-structure | 240 | 11 | used | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 9 | 0/0 | 27 |  |
| 20 | `L2-structure/hub_flatbuf.bs` | L2-structure | 258 | 23 | used | 8/8 | D4 F4 P3 T4 3.75 S | 7 | 23 | 0/1 | 20 |  |
| 21 | `L2-structure/hub_fmt.bs` | L2-structure | 244 | 11 | used | 8/8 | D4 F4 P3 T3 3.50 A | 2 | 8 | 0/0 | 75 |  |
| 22 | `L2-structure/hub_heap.bs` | L2-structure | 112 | 11 | test-only | 8/8 | D4 F3 P2 T0 2.25 B | 7 | 5 | 0/1 | 15 | 零引用64% |
| 23 | `L2-structure/hub_intmap.bs` | L2-structure | 283 | 18 | used | 8/8 | D4 F4 P2 T3 3.25 A | 3 | 1 | 0/0 | 29 |  |
| 24 | `L2-structure/hub_ir.bs` | L2-structure | 1379 | 100 | used | 8/8 | D4 F4 P3 T3 3.50 A | 7 | 97 | 0/13 | 58 |  |
| 25 | `L2-structure/hub_list.bs` | L2-structure | 291 | 23 | test-only | 8/8 | D4 F3 P2 T0 2.25 B | 18 | 17 | 0/4 | 24 | 零引用78% |
| 26 | `L2-structure/hub_map.bs` | L2-structure | 330 | 20 | used | 8/8 | D4 F4 P3 T3 3.50 A | 3 | 19 | 0/1 | 29 |  |
| 27 | `L2-structure/hub_path.bs` | L2-structure | 460 | 21 | used | 8/8 | D4 F4 P2 T3 3.25 A | 6 | 16 | 0/1 | 74 |  |
| 28 | `L2-structure/hub_set.bs` | L2-structure | 114 | 14 | test-only | 8/8 | D4 F3 P2 T0 2.25 B | 7 | 4 | 0/1 | 13 | 零引用50% |
| 29 | `L2-structure/hub_slice.bs` | L2-structure | 624 | 41 | used | 8/8 | D4 F4 P3 T2 3.25 A | 13 | 16 | 0/3 | 47 |  |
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
| 44 | `L4-domain/ai-ml/hub_bpe.bs` | L4-domain/ai-ml | 547 | 21 | used | 8/8 | D4 F4 P3 T3 3.50 A | 3 | 14 | 0/2 | 88 |  |
| 45 | `L4-domain/ai-ml/hub_gguf.bs` | L4-domain/ai-ml | 1919 | 70 | used | 8/8 | D4 F4 P3 T4 3.75 S | 11 | 61 | 0/9 | 281 |  |
| 46 | `L4-domain/ai-ml/hub_jinja.bs` | L4-domain/ai-ml | 3314 | 96 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 92 | 0/3 | 403 | 大文件 长函数403 |
| 47 | `L4-domain/ai-ml/hub_ml_convert.bs` | L4-domain/ai-ml | 105 | 2 | test-only | 8/8 | D4 F4 P2 T4 3.50 A | 2 | 2 | 0/0 | 43 | 零引用100% |
| 48 | `L4-domain/ai-ml/hub_ml_data.bs` | L4-domain/ai-ml | 262 | 10 | test-only | 8/8 | D4 F4 P2 T3 3.25 A | 6 | 5 | 0/0 | 78 | 零引用60% |
| 49 | `L4-domain/ai-ml/hub_ml_model.bs` | L4-domain/ai-ml | 554 | 22 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 22 | 0/1 | 140 |  |
| 50 | `L4-domain/ai-ml/hub_ml_onnx.bs` | L4-domain/ai-ml | 398 | 5 | test-only | 8/8 | D4 F4 P3 T4 3.75 S | 1 | 5 | 0/0 | 233 |  |
| 51 | `L4-domain/ai-ml/hub_ml_runtime.bs` | L4-domain/ai-ml | 256 | 16 | test-only | 8/8 | D4 F4 P2 T2 3.00 A | 11 | 16 | 0/3 | 37 | 零引用69% |
| 52 | `L4-domain/ai-ml/hub_ml_safetensors.bs` | L4-domain/ai-ml | 361 | 8 | used | 8/8 | D4 F4 P3 T4 3.75 S | 0 | 7 | 0/1 | 135 |  |
| 53 | `L4-domain/ai-ml/hub_ml_serve.bs` | L4-domain/ai-ml | 588 | 19 | test-only | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 19 | 0/0 | 105 |  |
| 54 | `L4-domain/ai-ml/hub_ml_train.bs` | L4-domain/ai-ml | 816 | 46 | test-only | 8/8 | D4 F4 P2 T2 3.00 A | 31 | 22 | 0/3 | 59 | 零引用67% |
| 55 | `L4-domain/ai-ml/hub_nn.bs` | L4-domain/ai-ml | 394 | 18 | used | 8/8 | D4 F4 P3 T3 3.50 A | 5 | 16 | 0/2 | 102 |  |
| 56 | `L4-domain/ai-ml/hub_qwen.bs` | L4-domain/ai-ml | 1177 | 43 | used | 8/8 | D4 F4 P3 T3 3.50 A | 8 | 43 | 0/3 | 91 |  |
| 57 | `L4-domain/ai-ml/hub_sparse_tensor.bs` | L4-domain/ai-ml | 584 | 28 | used | 8/8 | D4 F4 P2 T2 3.00 A | 11 | 2 | 0/0 | 54 |  |
| 58 | `L4-domain/ai-ml/hub_tensor.bs` | L4-domain/ai-ml | 312 | 28 | used | 8/8 | D4 F4 P2 T2 3.00 A | 14 | 9 | 0/0 | 29 | 零引用50% |
| 59 | `L4-domain/ai-ml/hub_tensor_ops.bs` | L4-domain/ai-ml | 564 | 25 | used | 8/8 | D4 F4 P2 T2 3.00 A | 9 | 1 | 0/0 | 70 |  |
| 60 | `L4-domain/binary/hub_binary.bs` | L4-domain/binary | 691 | 37 | used | 8/8 | D4 F4 P3 T2 3.25 A | 5 | 35 | 0/2 | 51 |  |
| 61 | `L4-domain/binary/hub_binfmt.bs` | L4-domain/binary | 73 | 2 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 2 | 0/0 | 32 |  |
| 62 | `L4-domain/binary/hub_elf.bs` | L4-domain/binary | 840 | 22 | used | 8/8 | D4 F4 P3 T2 3.25 A | 0 | 16 | 0/0 | 406 | 长函数406 |
| 63 | `L4-domain/binary/hub_macho.bs` | L4-domain/binary | 384 | 4 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 2 | 0/0 | 309 | 长函数309 |
| 64 | `L4-domain/binary/hub_pe.bs` | L4-domain/binary | 835 | 13 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 13 | 0/0 | 228 |  |
| 65 | `L4-domain/binary/hub_sfx.bs` | L4-domain/binary | 110 | 10 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 10 | 0/0 | 27 |  |
| 66 | `L4-domain/cad/hub_cad_dxf.bs` | L4-domain/cad | 827 | 27 | used | 8/8 | D4 F4 P3 T2 3.25 A | 1 | 21 | 0/0 | 202 |  |
| 67 | `L4-domain/cad/hub_scene.bs` | L4-domain/cad | 236 | 18 | test-only | 8/8 | D4 F4 P3 T2 3.25 A | 17 | 18 | 0/0 | 27 | 零引用94% |
| 68 | `L4-domain/cad/hub_sdf.bs` | L4-domain/cad | 8608 | 339 | used | 8/8 | D4 F4 P3 T3 3.50 A | 42 | 248 | 2/16 | 428 | 大文件 长函数428 |
| 69 | `L4-domain/cad/hub_step21.bs` | L4-domain/cad | 918 | 34 | used | 8/8 | D4 F4 P2 T4 3.50 A | 0 | 21 | 0/1 | 126 |  |
| 70 | `L4-domain/cad/hub_step_boolean.bs` | L4-domain/cad | 1428 | 35 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 33 | 0/0 | 204 |  |
| 71 | `L4-domain/cad/hub_step_feature.bs` | L4-domain/cad | 1498 | 51 | used | 8/8 | D4 F4 P2 T3 3.25 A | 3 | 51 | 0/0 | 120 |  |
| 72 | `L4-domain/cad/hub_step_mesh.bs` | L4-domain/cad | 8092 | 121 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 111 | 0/0 | 308 | 大文件 长函数308 |
| 73 | `L4-domain/cad/hub_step_pbr.bs` | L4-domain/cad | 894 | 19 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 10 | 0/1 | 317 | 长函数317 |
| 74 | `L4-domain/cad/hub_step_query.bs` | L4-domain/cad | 1781 | 52 | used | 8/8 | D4 F4 P2 T2 3.00 A | 14 | 49 | 0/1 | 366 | 长函数366 |
| 75 | `L4-domain/cad/hub_step_view.bs` | L4-domain/cad | 471 | 8 | used | 8/8 | D4 F4 P2 T4 3.50 A | 1 | 8 | 0/0 | 114 |  |
| 76 | `L4-domain/codec/audio/aiff.bs` | L4-domain/codec | 377 | 11 | used | 8/8 | D4 F4 P3 T3 3.50 A | 1 | 8 | 0/2 | 153 |  |
| 77 | `L4-domain/codec/audio/wav.bs` | L4-domain/codec | 354 | 10 | used | 8/8 | D4 F4 P3 T3 3.50 A | 1 | 6 | 0/2 | 144 |  |
| 78 | `L4-domain/codec/barcode/barcode_err.bs` | L4-domain/codec | 39 | 0 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 0 | 0/0 | 0 |  |
| 79 | `L4-domain/codec/barcode/qr.bs` | L4-domain/codec | 751 | 27 | used | 8/8 | D4 F4 P3 T4 3.75 S | 2 | 21 | 0/1 | 109 |  |
| 80 | `L4-domain/codec/barcode/qr_render.bs` | L4-domain/codec | 162 | 6 | test-only | 8/8 | D4 F4 P2 T2 3.00 A | 3 | 2 | 0/0 | 34 | 零引用50% |
| 81 | `L4-domain/codec/barcode/qr_tables.bs` | L4-domain/codec | 883 | 45 | used | 8/8 | D4 F4 P2 T2 3.00 A | 7 | 4 | 0/0 | 90 |  |
| 82 | `L4-domain/codec/codec_registry.bs` | L4-domain/codec | 157 | 8 | used | 8/8 | D4 F4 P2 T2 3.00 A | 3 | 6 | 0/0 | 28 |  |
| 83 | `L4-domain/codec/data/arrow_encode.bs` | L4-domain/codec | 278 | 10 | test-only | 8/8 | D4 F4 P2 T3 3.25 A | 3 | 8 | 0/0 | 38 |  |
| 84 | `L4-domain/codec/data/arrow_encode2.bs` | L4-domain/codec | 781 | 33 | test-only | 8/8 | D4 F4 P2 T4 3.50 A | 7 | 33 | 0/0 | 296 |  |
| 85 | `L4-domain/codec/data/arrow_stream.bs` | L4-domain/codec | 811 | 9 | test-only | 8/8 | D4 F4 P2 T4 3.50 A | 2 | 8 | 0/1 | 346 | 长函数346 |
| 86 | `L4-domain/codec/data/avro.bs` | L4-domain/codec | 252 | 10 | test-only | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 6 | 0/4 | 74 |  |
| 87 | `L4-domain/codec/data/base64.bs` | L4-domain/codec | 224 | 8 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 4 | 0/1 | 75 |  |
| 88 | `L4-domain/codec/data/bson.bs` | L4-domain/codec | 409 | 23 | test-only | 8/8 | D4 F4 P2 T4 3.50 A | 1 | 13 | 0/4 | 48 |  |
| 89 | `L4-domain/codec/data/cbor.bs` | L4-domain/codec | 424 | 22 | test-only | 8/8 | D4 F4 P3 T3 3.50 A | 1 | 12 | 0/8 | 76 |  |
| 90 | `L4-domain/codec/data/gltf.bs` | L4-domain/codec | 439 | 13 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 12 | 0/2 | 125 |  |
| 91 | `L4-domain/codec/data/hub_feather2.bs` | L4-domain/codec | 492 | 25 | test-only | 8/8 | D4 F4 P2 T3 3.25 A | 5 | 25 | 0/0 | 112 |  |
| 92 | `L4-domain/codec/data/hub_orc.bs` | L4-domain/codec | 995 | 20 | test-only | 8/8 | D4 F4 P2 T4 3.50 A | 1 | 18 | 0/0 | 334 | 长函数334 |
| 93 | `L4-domain/codec/data/mesh_formats.bs` | L4-domain/codec | 482 | 12 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 12 | 0/0 | 152 |  |
| 94 | `L4-domain/codec/data/msgpack.bs` | L4-domain/codec | 414 | 24 | test-only | 8/8 | D4 F4 P3 T4 3.75 S | 1 | 12 | 0/8 | 97 |  |
| 95 | `L4-domain/codec/data/parquet.bs` | L4-domain/codec | 142 | 5 | test-only | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 3 | 0/1 | 50 |  |
| 96 | `L4-domain/codec/data/proto_schema.bs` | L4-domain/codec | 1139 | 61 | test-only | 8/8 | D4 F4 P2 T4 3.50 A | 12 | 40 | 0/8 | 91 |  |
| 97 | `L4-domain/codec/data/protobuf.bs` | L4-domain/codec | 367 | 17 | test-only | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 12 | 0/6 | 59 |  |
| 98 | `L4-domain/codec/data/table_csv.bs` | L4-domain/codec | 175 | 6 | test-only | 8/8 | D4 F4 P3 T3 3.50 A | 1 | 4 | 0/1 | 59 |  |
| 99 | `L4-domain/codec/document/calendar_vcard.bs` | L4-domain/codec | 471 | 22 | used | 8/8 | D4 F4 P3 T4 3.75 S | 2 | 19 | 0/4 | 99 |  |
| 100 | `L4-domain/codec/document/csv.bs` | L4-domain/codec | 455 | 14 | used | 8/8 | D4 F4 P3 T3 3.50 A | 0 | 10 | 0/2 | 101 |  |
| 101 | `L4-domain/codec/document/doc_json.bs` | L4-domain/codec | 281 | 6 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 6 | 0/0 | 63 |  |
| 102 | `L4-domain/codec/document/dxf.bs` | L4-domain/codec | 3692 | 142 | used | 8/8 | D4 F4 P2 T3 3.25 A | 3 | 85 | 0/4 | 129 | 大文件 |
| 103 | `L4-domain/codec/document/epub.bs` | L4-domain/codec | 569 | 16 | used | 8/8 | D4 F4 P2 T4 3.50 A | 1 | 15 | 0/1 | 105 |  |
| 104 | `L4-domain/codec/document/feed.bs` | L4-domain/codec | 200 | 6 | used | 8/8 | D4 F4 P3 T4 3.75 S | 2 | 4 | 0/3 | 69 |  |
| 105 | `L4-domain/codec/document/geojson.bs` | L4-domain/codec | 314 | 21 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 20 | 0/0 | 39 |  |
| 106 | `L4-domain/codec/document/html.bs` | L4-domain/codec | 1066 | 27 | used | 8/8 | D4 F4 P3 T3 3.50 A | 1 | 24 | 0/3 | 234 |  |
| 107 | `L4-domain/codec/document/ini.bs` | L4-domain/codec | 156 | 6 | used | 8/8 | D4 F4 P3 T3 3.50 A | 1 | 5 | 0/1 | 41 |  |
| 108 | `L4-domain/codec/document/ipynb.bs` | L4-domain/codec | 248 | 11 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 10 | 0/5 | 68 |  |
| 109 | `L4-domain/codec/document/json.bs` | L4-domain/codec | 925 | 25 | used | 8/8 | D4 F4 P3 T3 3.50 A | 0 | 17 | 0/4 | 94 |  |
| 110 | `L4-domain/codec/document/json5.bs` | L4-domain/codec | 300 | 7 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 2 | 0/2 | 177 |  |
| 111 | `L4-domain/codec/document/latex.bs` | L4-domain/codec | 773 | 22 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 20 | 0/3 | 198 |  |
| 112 | `L4-domain/codec/document/lightweight_markup.bs` | L4-domain/codec | 364 | 10 | used | 8/8 | D4 F4 P2 T4 3.50 A | 0 | 8 | 0/3 | 70 |  |
| 113 | `L4-domain/codec/document/markdown.bs` | L4-domain/codec | 685 | 16 | used | 8/8 | D4 F4 P3 T3 3.50 A | 0 | 12 | 0/2 | 172 |  |
| 114 | `L4-domain/codec/document/md_variants.bs` | L4-domain/codec | 415 | 15 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 12 | 0/3 | 112 |  |
| 115 | `L4-domain/codec/document/mermaid.bs` | L4-domain/codec | 979 | 50 | used | 8/8 | D4 F4 P2 T4 3.50 A | 0 | 19 | 0/2 | 54 |  |
| 116 | `L4-domain/codec/document/odf_formats.bs` | L4-domain/codec | 1636 | 65 | used | 8/8 | D4 F4 P2 T2 3.00 A | 9 | 50 | 0/10 | 153 |  |
| 117 | `L4-domain/codec/document/office_formats.bs` | L4-domain/codec | 3934 | 109 | used | 8/8 | D4 F3 P2 T0 2.25 B | 6 | 99 | 0/5 | 220 | 大文件 |
| 118 | `L4-domain/codec/document/ooxml_util.bs` | L4-domain/codec | 287 | 15 | used | 8/8 | D4 F3 P2 T0 2.25 B | 1 | 12 | 0/2 | 67 |  |
| 119 | `L4-domain/codec/document/pdf.bs` | L4-domain/codec | 5924 | 160 | used | 8/8 | D4 F4 P2 T3 3.25 A | 2 | 137 | 0/4 | 388 | 大文件 长函数388 |
| 120 | `L4-domain/codec/document/roff.bs` | L4-domain/codec | 356 | 13 | used | 8/8 | D4 F4 P3 T4 3.75 S | 2 | 10 | 0/5 | 107 |  |
| 121 | `L4-domain/codec/document/rst.bs` | L4-domain/codec | 849 | 23 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 17 | 0/4 | 245 |  |
| 122 | `L4-domain/codec/document/rst_inline.bs` | L4-domain/codec | 216 | 5 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 5 | 0/0 | 123 |  |
| 123 | `L4-domain/codec/document/rtf.bs` | L4-domain/codec | 309 | 8 | used | 8/8 | D4 F4 P3 T3 3.50 A | 1 | 5 | 0/1 | 152 |  |
| 124 | `L4-domain/codec/document/subtitle.bs` | L4-domain/codec | 416 | 22 | used | 8/8 | D4 F4 P2 T3 3.25 A | 2 | 18 | 0/3 | 100 |  |
| 125 | `L4-domain/codec/document/svg.bs` | L4-domain/codec | 2593 | 71 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 35 | 0/3 | 241 | 大文件 |
| 126 | `L4-domain/codec/document/table_md.bs` | L4-domain/codec | 297 | 10 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 9 | 0/2 | 58 |  |
| 127 | `L4-domain/codec/document/text_formats.bs` | L4-domain/codec | 384 | 29 | used | 8/8 | D4 F4 P2 T2 3.00 A | 5 | 23 | 0/6 | 54 |  |
| 128 | `L4-domain/codec/document/toml.bs` | L4-domain/codec | 318 | 8 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 6 | 0/3 | 102 |  |
| 129 | `L4-domain/codec/document/web_formats.bs` | L4-domain/codec | 449 | 19 | used | 8/8 | D4 F4 P2 T2 3.00 A | 3 | 14 | 0/3 | 83 |  |
| 130 | `L4-domain/codec/document/xml.bs` | L4-domain/codec | 762 | 26 | used | 8/8 | D4 F4 P3 T3 3.50 A | 1 | 19 | 0/3 | 149 |  |
| 131 | `L4-domain/codec/document/yaml.bs` | L4-domain/codec | 772 | 31 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 19 | 0/3 | 91 |  |
| 132 | `L4-domain/codec/image/bmp.bs` | L4-domain/codec | 275 | 7 | used | 8/8 | D4 F4 P3 T3 3.50 A | 1 | 4 | 0/1 | 80 |  |
| 133 | `L4-domain/codec/image/gif.bs` | L4-domain/codec | 734 | 15 | used | 8/8 | D4 F4 P3 T3 3.50 A | 1 | 12 | 0/3 | 197 |  |
| 134 | `L4-domain/codec/image/ico.bs` | L4-domain/codec | 234 | 6 | used | 8/8 | D4 F4 P3 T3 3.50 A | 1 | 4 | 0/1 | 65 |  |
| 135 | `L4-domain/codec/image/jpeg.bs` | L4-domain/codec | 7029 | 117 | used | 8/8 | D4 F2 P3 T4 3.25 A | 5 | 91 | 0/7 | 769 | TODO1 大文件 长函数769 |
| 136 | `L4-domain/codec/image/png.bs` | L4-domain/codec | 1044 | 20 | used | 8/8 | D4 F4 P3 T4 3.75 S | 2 | 13 | 0/1 | 406 | 长函数406 |
| 137 | `L4-domain/codec/image/pnm.bs` | L4-domain/codec | 315 | 10 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 6 | 0/0 | 61 |  |
| 138 | `L4-domain/codec/image/tiff.bs` | L4-domain/codec | 781 | 20 | used | 8/8 | D4 F4 P3 T3 3.50 A | 1 | 16 | 0/3 | 208 |  |
| 139 | `L4-domain/codec/video/anim_gif.bs` | L4-domain/codec | 614 | 9 | used | 8/8 | D4 F4 P3 T4 3.75 S | 1 | 7 | 0/1 | 162 |  |
| 140 | `L4-domain/codec/video/apng.bs` | L4-domain/codec | 776 | 10 | used | 8/8 | D4 F4 P3 T3 3.50 A | 1 | 7 | 0/1 | 160 |  |
| 141 | `L4-domain/codec/video/ass.bs` | L4-domain/codec | 517 | 12 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 10 | 0/1 | 97 |  |
| 142 | `L4-domain/codec/video/avi.bs` | L4-domain/codec | 1107 | 35 | used | 8/8 | D4 F4 P3 T4 3.75 S | 2 | 30 | 0/3 | 295 |  |
| 143 | `L4-domain/codec/video/mkv.bs` | L4-domain/codec | 2167 | 70 | used | 8/8 | D4 F4 P3 T4 3.75 S | 3 | 60 | 0/7 | 368 | 大文件 长函数368 |
| 144 | `L4-domain/codec/video/mp4.bs` | L4-domain/codec | 2202 | 65 | used | 8/8 | D4 F4 P3 T4 3.75 S | 3 | 61 | 0/4 | 403 | 大文件 长函数403 |
| 145 | `L4-domain/codec/video/srt.bs` | L4-domain/codec | 314 | 8 | used | 8/8 | D4 F4 P2 T4 3.50 A | 1 | 6 | 0/2 | 89 |  |
| 146 | `L4-domain/codec/video/timed_text.bs` | L4-domain/codec | 583 | 17 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 16 | 0/0 | 121 |  |
| 147 | `L4-domain/codec/video/ttml.bs` | L4-domain/codec | 664 | 17 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 14 | 0/1 | 99 |  |
| 148 | `L4-domain/codec/video/vtt.bs` | L4-domain/codec | 348 | 8 | used | 8/8 | D4 F4 P2 T4 3.50 A | 1 | 6 | 0/2 | 84 |  |
| 149 | `L4-domain/compiler/codegen.bs` | L4-domain/compiler | 23 | 1 | entry | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 0 | 0/0 | 2 | 零引用100% |
| 150 | `L4-domain/compiler/codegencore.bs` | L4-domain/compiler | 2688 | 83 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 29 | 0/1 | 240 | 大文件 |
| 151 | `L4-domain/compiler/lexcore.bs` | L4-domain/compiler | 852 | 33 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 4 | 0/1 | 201 |  |
| 152 | `L4-domain/compiler/lexer.bs` | L4-domain/compiler | 183 | 3 | entry | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 2 | 0/0 | 121 |  |
| 153 | `L4-domain/compiler/parser.bs` | L4-domain/compiler | 76 | 3 | entry | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 2 | 0/0 | 34 |  |
| 154 | `L4-domain/compiler/parsercore.bs` | L4-domain/compiler | 2274 | 112 | used | 8/8 | D4 F2 P2 T2 2.50 B | 4 | 55 | 0/2 | 122 | TODO2 大文件 |
| 155 | `L4-domain/compiler/sema.bs` | L4-domain/compiler | 16 | 1 | entry | 8/8 | D4 F4 P2 T4 3.50 A | 1 | 0 | 0/0 | 2 | 零引用100% |
| 156 | `L4-domain/compiler/semacore.bs` | L4-domain/compiler | 4438 | 125 | used | 8/8 | D4 F3 P2 T0 2.25 B | 8 | 76 | 0/6 | 900 | 大文件 长函数900 |
| 157 | `L4-domain/compression/hub_bzip2.bs` | L4-domain/compression | 645 | 5 | used | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 4 | 0/0 | 512 | 长函数512 |
| 158 | `L4-domain/compression/hub_bzip2_enc.bs` | L4-domain/compression | 488 | 9 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 5 | 0/0 | 267 |  |
| 159 | `L4-domain/compression/hub_gzip.bs` | L4-domain/compression | 269 | 7 | test-only | 8/8 | D4 F4 P3 T2 3.25 A | 2 | 5 | 0/2 | 61 |  |
| 160 | `L4-domain/compression/hub_lz4_frame.bs` | L4-domain/compression | 412 | 9 | test-only | 8/8 | D4 F4 P3 T2 3.25 A | 2 | 7 | 0/0 | 138 |  |
| 161 | `L4-domain/compression/hub_zip.bs` | L4-domain/compression | 764 | 21 | used | 8/8 | D4 F4 P3 T2 3.25 A | 2 | 14 | 0/2 | 156 |  |
| 162 | `L4-domain/crypto/hub_aes.bs` | L4-domain/crypto | 375 | 19 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 17 | 0/0 | 45 |  |
| 163 | `L4-domain/crypto/hub_asn1.bs` | L4-domain/crypto | 440 | 21 | used | 8/8 | D4 F4 P2 T2 3.00 A | 5 | 19 | 0/0 | 77 |  |
| 164 | `L4-domain/crypto/hub_bn.bs` | L4-domain/crypto | 645 | 33 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 31 | 0/1 | 67 |  |
| 165 | `L4-domain/crypto/hub_chain.bs` | L4-domain/crypto | 551 | 16 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 16 | 1/2 | 121 |  |
| 166 | `L4-domain/crypto/hub_crerr.bs` | L4-domain/crypto | 54 | 1 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 1 | 0/0 | 4 |  |
| 167 | `L4-domain/crypto/hub_gcm.bs` | L4-domain/crypto | 489 | 26 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 26 | 0/0 | 52 |  |
| 168 | `L4-domain/crypto/hub_hash.bs` | L4-domain/crypto | 186 | 10 | used | 8/8 | D4 F3 P2 T0 2.25 B | 7 | 5 | 0/0 | 22 | 零引用70% |
| 169 | `L4-domain/crypto/hub_hkdf.bs` | L4-domain/crypto | 103 | 2 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 2 | 0/0 | 56 |  |
| 170 | `L4-domain/crypto/hub_hmac.bs` | L4-domain/crypto | 210 | 9 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 8 | 0/0 | 28 |  |
| 171 | `L4-domain/crypto/hub_host.bs` | L4-domain/crypto | 352 | 13 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 11 | 0/2 | 60 |  |
| 172 | `L4-domain/crypto/hub_md5.bs` | L4-domain/crypto | 190 | 6 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 4 | 0/0 | 116 |  |
| 173 | `L4-domain/crypto/hub_p256.bs` | L4-domain/crypto | 492 | 13 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 13 | 0/0 | 111 |  |
| 174 | `L4-domain/crypto/hub_rc4.bs` | L4-domain/crypto | 53 | 1 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 1 | 0/0 | 37 |  |
| 175 | `L4-domain/crypto/hub_rsa.bs` | L4-domain/crypto | 290 | 12 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 12 | 0/2 | 55 |  |
| 176 | `L4-domain/crypto/hub_rsapss.bs` | L4-domain/crypto | 161 | 3 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 3 | 0/0 | 94 |  |
| 177 | `L4-domain/crypto/hub_sha2.bs` | L4-domain/crypto | 539 | 23 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 19 | 0/1 | 54 |  |
| 178 | `L4-domain/crypto/hub_tls_session.bs` | L4-domain/crypto | 63 | 2 | used | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 1 | 0/0 | 13 | 零引用100% |
| 179 | `L4-domain/crypto/hub_trust.bs` | L4-domain/crypto | 566 | 24 | used | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 23 | 0/2 | 84 |  |
| 180 | `L4-domain/crypto/hub_x509.bs` | L4-domain/crypto | 594 | 10 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 10 | 0/0 | 207 |  |
| 181 | `L4-domain/crypto/sha1.bs` | L4-domain/crypto | 134 | 1 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 1 | 0/0 | 120 |  |
| 182 | `L4-domain/crypto/tls13_certverify.bs` | L4-domain/crypto | 295 | 9 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 9 | 0/0 | 52 |  |
| 183 | `L4-domain/crypto/tls13_clientauth.bs` | L4-domain/crypto | 190 | 5 | test-only | 8/8 | D4 F4 P2 T3 3.25 A | 3 | 5 | 0/0 | 64 | 零引用60% |
| 184 | `L4-domain/crypto/tls13_clienthello.bs` | L4-domain/crypto | 143 | 4 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 4 | 0/0 | 101 |  |
| 185 | `L4-domain/crypto/tls13_finished.bs` | L4-domain/crypto | 98 | 4 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 4 | 0/0 | 28 |  |
| 186 | `L4-domain/crypto/tls13_handshake.bs` | L4-domain/crypto | 295 | 10 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 10 | 0/0 | 92 |  |
| 187 | `L4-domain/crypto/tls13_hrr.bs` | L4-domain/crypto | 193 | 4 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 4 | 0/0 | 70 |  |
| 188 | `L4-domain/crypto/tls13_keys.bs` | L4-domain/crypto | 71 | 3 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 2 | 0/0 | 35 |  |
| 189 | `L4-domain/crypto/tls13_record.bs` | L4-domain/crypto | 130 | 5 | used | 8/8 | D4 F4 P2 T3 3.25 A | 2 | 5 | 0/0 | 43 |  |
| 190 | `L4-domain/crypto/tls13_serverhello.bs` | L4-domain/crypto | 167 | 3 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 3 | 0/0 | 110 |  |
| 191 | `L4-domain/crypto/tls13_ticket.bs` | L4-domain/crypto | 82 | 3 | test-only | 8/8 | D4 F4 P2 T3 3.25 A | 3 | 2 | 0/0 | 38 | 零引用100% |
| 192 | `L4-domain/crypto/tls_consts.bs` | L4-domain/crypto | 71 | 0 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 0 | 0/0 | 0 |  |
| 193 | `L4-domain/crypto/tls_entropy.bs` | L4-domain/crypto | 49 | 2 | used | 8/8 | D4 F4 P2 T4 3.50 A | 0 | 2 | 0/0 | 8 |  |
| 194 | `L4-domain/crypto/tls_handshake.bs` | L4-domain/crypto | 1448 | 67 | used | 8/8 | D4 F4 P2 T4 3.50 A | 12 | 67 | 0/2 | 94 |  |
| 195 | `L4-domain/crypto/tls_prf.bs` | L4-domain/crypto | 115 | 3 | used | 8/8 | D4 F4 P2 T4 3.50 A | 0 | 3 | 0/0 | 54 |  |
| 196 | `L4-domain/crypto/tls_record.bs` | L4-domain/crypto | 276 | 15 | used | 8/8 | D4 F4 P2 T4 3.50 A | 3 | 15 | 0/1 | 35 |  |
| 197 | `L4-domain/document/doc_layout.bs` | L4-domain/document | 880 | 22 | used | 8/8 | D4 F4 P2 T3 3.25 A | 4 | 16 | 0/2 | 289 |  |
| 198 | `L4-domain/document/doc_normalize.bs` | L4-domain/document | 645 | 21 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 20 | 0/1 | 118 |  |
| 199 | `L4-domain/document/doc_vector.bs` | L4-domain/document | 814 | 43 | used | 8/8 | D4 F4 P2 T3 3.25 A | 2 | 39 | 0/2 | 89 |  |
| 200 | `L4-domain/document/hub_document.bs` | L4-domain/document | 384 | 32 | used | 8/8 | D4 F4 P2 T2 3.00 A | 12 | 20 | 0/2 | 34 |  |
| 201 | `L4-domain/document/hub_kv.bs` | L4-domain/document | 109 | 14 | used | 8/8 | D4 F4 P2 T2 3.00 A | 9 | 11 | 0/1 | 8 | 零引用64% |
| 202 | `L4-domain/font/hub_font.bs` | L4-domain/font | 161 | 14 | used | 8/8 | D4 F4 P2 T3 3.25 A | 2 | 8 | 0/0 | 20 |  |
| 203 | `L4-domain/font/hub_font_bake.bs` | L4-domain/font | 308 | 18 | used | 8/8 | D4 F4 P3 T3 3.50 A | 7 | 16 | 0/2 | 54 |  |
| 204 | `L4-domain/font/hub_font_colr.bs` | L4-domain/font | 440 | 11 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 6 | 0/0 | 92 |  |
| 205 | `L4-domain/font/hub_font_draw.bs` | L4-domain/font | 136 | 2 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 2 | 0/0 | 51 |  |
| 206 | `L4-domain/font/hub_font_render.bs` | L4-domain/font | 672 | 33 | used | 8/8 | D4 F4 P3 T3 3.50 A | 8 | 29 | 0/13 | 74 |  |
| 207 | `L4-domain/font/hub_text_wrap.bs` | L4-domain/font | 506 | 24 | used | 8/8 | D4 F4 P2 T2 3.00 A | 4 | 17 | 0/1 | 100 |  |
| 208 | `L4-domain/font/hub_truetype.bs` | L4-domain/font | 752 | 39 | used | 8/8 | D4 F4 P2 T2 3.00 A | 11 | 3 | 0/3 | 136 |  |
| 209 | `L4-domain/gis/hub_geo.bs` | L4-domain/gis | 959 | 89 | used | 8/8 | D4 F4 P2 T4 3.50 A | 23 | 21 | 0/0 | 26 |  |
| 210 | `L4-domain/gis/hub_route.bs` | L4-domain/gis | 319 | 14 | used | 8/8 | D4 F4 P2 T4 3.50 A | 4 | 4 | 0/0 | 111 |  |
| 211 | `L4-domain/gui/gui_backend.bs` | L4-domain/gui | 642 | 42 | used | 8/8 | D4 F4 P2 T3 3.25 A | 11 | 31 | 0/8 | 68 |  |
| 212 | `L4-domain/gui/gui_doc_view.bs` | L4-domain/gui | 87 | 4 | test-only | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 4 | 0/0 | 31 |  |
| 213 | `L4-domain/gui/gui_fontset.bs` | L4-domain/gui | 1077 | 45 | used | 8/8 | D4 F4 P2 T3 3.25 A | 17 | 42 | 0/13 | 73 |  |
| 214 | `L4-domain/gui/gui_frame.bs` | L4-domain/gui | 1396 | 60 | used | 8/8 | D4 F4 P2 T3 3.25 A | 15 | 40 | 0/2 | 194 |  |
| 215 | `L4-domain/gui/gui_icon.bs` | L4-domain/gui | 812 | 25 | used | 8/8 | D4 F4 P2 T4 3.50 A | 1 | 25 | 0/2 | 91 |  |
| 216 | `L4-domain/gui/gui_interact.bs` | L4-domain/gui | 2605 | 98 | used | 8/8 | D4 F4 P2 T4 3.50 A | 1 | 94 | 0/2 | 214 | 大文件 |
| 217 | `L4-domain/gui/gui_layout.bs` | L4-domain/gui | 888 | 44 | used | 8/8 | D4 F4 P2 T4 3.50 A | 10 | 43 | 0/12 | 410 | 长函数410 |
| 218 | `L4-domain/gui/gui_surface.bs` | L4-domain/gui | 4022 | 129 | used | 8/8 | D4 F4 P2 T2 3.00 A | 5 | 105 | 0/6 | 183 | 大文件 |
| 219 | `L4-domain/gui/gui_svg.bs` | L4-domain/gui | 1674 | 36 | used | 8/8 | D4 F4 P2 T4 3.50 A | 1 | 20 | 0/0 | 380 | 长函数380 |
| 220 | `L4-domain/gui/gui_text.bs` | L4-domain/gui | 331 | 19 | used | 8/8 | D4 F4 P2 T4 3.50 A | 7 | 16 | 0/8 | 86 |  |
| 221 | `L4-domain/gui/gui_theme.bs` | L4-domain/gui | 733 | 29 | used | 8/8 | D4 F4 P2 T4 3.50 A | 3 | 26 | 0/3 | 95 |  |
| 222 | `L4-domain/gui/gui_view3d.bs` | L4-domain/gui | 185 | 6 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 4 | 0/0 | 64 |  |
| 223 | `L4-domain/gui/gui_widget.bs` | L4-domain/gui | 1080 | 66 | used | 8/8 | D4 F2 P2 T3 2.75 B | 16 | 59 | 0/8 | 84 | TODO3 |
| 224 | `L4-domain/gui/hub_font_color.bs` | L4-domain/gui | 188 | 4 | used | 8/8 | D4 F4 P3 T3 3.50 A | 1 | 0 | 0/0 | 103 |  |
| 225 | `L4-domain/gui/hub_imagedoc.bs` | L4-domain/gui | 3302 | 181 | used | 8/8 | D4 F4 P2 T2 3.00 A | 5 | 156 | 0/17 | 162 | 大文件 |
| 226 | `L4-domain/gui/hub_timeline_render.bs` | L4-domain/gui | 383 | 14 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 11 | 0/0 | 93 |  |
| 227 | `L4-domain/media/hub_audio.bs` | L4-domain/media | 485 | 28 | used | 8/8 | D4 F4 P3 T4 3.75 S | 5 | 3 | 0/2 | 45 |  |
| 228 | `L4-domain/media/hub_camera.bs` | L4-domain/media | 194 | 14 | used | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 14 | 2/2 | 35 |  |
| 229 | `L4-domain/media/hub_color.bs` | L4-domain/media | 277 | 31 | used | 8/8 | D4 F4 P3 T2 3.25 A | 19 | 11 | 0/0 | 21 | 零引用61% |
| 230 | `L4-domain/media/hub_gfx.bs` | L4-domain/media | 1345 | 63 | used | 8/8 | D4 F4 P3 T2 3.25 A | 5 | 22 | 0/1 | 152 |  |
| 231 | `L4-domain/media/hub_gpath.bs` | L4-domain/media | 299 | 23 | used | 8/8 | D4 F4 P3 T2 3.25 A | 4 | 1 | 0/2 | 37 |  |
| 232 | `L4-domain/media/hub_image.bs` | L4-domain/media | 425 | 18 | used | 8/8 | D4 F4 P2 T2 3.00 A | 9 | 1 | 0/0 | 109 | 零引用50% |
| 233 | `L4-domain/media/hub_image_fx.bs` | L4-domain/media | 499 | 21 | used | 8/8 | D4 F4 P2 T2 3.00 A | 11 | 2 | 0/0 | 53 | 零引用52% |
| 234 | `L4-domain/media/hub_layer.bs` | L4-domain/media | 298 | 23 | used | 8/8 | D4 F4 P2 T2 3.00 A | 18 | 17 | 0/8 | 47 | 零引用78% |
| 235 | `L4-domain/media/hub_mat4.bs` | L4-domain/media | 216 | 15 | used | 8/8 | D4 F4 P2 T2 3.00 A | 3 | 15 | 0/2 | 32 |  |
| 236 | `L4-domain/media/hub_mesh.bs` | L4-domain/media | 182 | 12 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 12 | 0/0 | 41 |  |
| 237 | `L4-domain/media/hub_mesh_render.bs` | L4-domain/media | 104 | 1 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 1 | 0/0 | 79 |  |
| 238 | `L4-domain/media/hub_render.bs` | L4-domain/media | 940 | 20 | used | 8/8 | D4 F4 P2 T2 3.00 A | 9 | 7 | 0/0 | 235 |  |
| 239 | `L4-domain/media/hub_scene2d.bs` | L4-domain/media | 135 | 4 | test-only | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 3 | 0/1 | 80 |  |
| 240 | `L4-domain/media/hub_scene3d.bs` | L4-domain/media | 198 | 13 | used | 8/8 | D4 F4 P2 T3 3.25 A | 2 | 13 | 0/0 | 29 |  |
| 241 | `L4-domain/media/hub_scene_render.bs` | L4-domain/media | 214 | 3 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 3 | 0/1 | 165 |  |
| 242 | `L4-domain/media/hub_shape.bs` | L4-domain/media | 251 | 9 | used | 8/8 | D4 F4 P2 T2 3.00 A | 8 | 0 | 0/1 | 58 | 零引用89% |
| 243 | `L4-domain/media/hub_subtitle.bs` | L4-domain/media | 497 | 22 | used | 8/8 | D4 F4 P2 T4 3.50 A | 5 | 21 | 0/0 | 44 |  |
| 244 | `L4-domain/media/hub_timeline.bs` | L4-domain/media | 345 | 17 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 17 | 0/2 | 49 |  |
| 245 | `L4-domain/media/hub_video.bs` | L4-domain/media | 713 | 36 | used | 8/8 | D4 F4 P2 T4 3.50 A | 15 | 7 | 0/0 | 79 |  |
| 246 | `L4-domain/media/hub_video_fx.bs` | L4-domain/media | 503 | 10 | used | 8/8 | D4 F4 P2 T3 3.25 A | 4 | 1 | 0/0 | 128 |  |
| 247 | `L4-domain/network/hub_dns.bs` | L4-domain/network | 298 | 8 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 4 | 0/0 | 54 |  |
| 248 | `L4-domain/network/hub_ftp.bs` | L4-domain/network | 713 | 28 | used | 8/8 | D4 F4 P2 T2 3.00 A | 8 | 28 | 0/5 | 118 |  |
| 249 | `L4-domain/network/hub_hpack.bs` | L4-domain/network | 684 | 14 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 12 | 0/0 | 240 |  |
| 250 | `L4-domain/network/hub_http.bs` | L4-domain/network | 625 | 29 | used | 8/8 | D4 F4 P2 T2 3.00 A | 10 | 26 | 0/2 | 74 |  |
| 251 | `L4-domain/network/hub_http2.bs` | L4-domain/network | 605 | 41 | test-only | 8/8 | D4 F4 P2 T2 3.00 A | 18 | 18 | 0/0 | 66 |  |
| 252 | `L4-domain/network/hub_imap.bs` | L4-domain/network | 614 | 20 | used | 8/8 | D4 F4 P2 T2 3.00 A | 4 | 19 | 0/2 | 70 |  |
| 253 | `L4-domain/network/hub_jsonrpc.bs` | L4-domain/network | 410 | 8 | test-only | 8/8 | D4 F4 P2 T2 3.00 A | 5 | 8 | 0/0 | 125 | 零引用62% |
| 254 | `L4-domain/network/hub_mqtt.bs` | L4-domain/network | 745 | 38 | used | 8/8 | D4 F4 P2 T2 3.00 A | 9 | 37 | 0/1 | 56 |  |
| 255 | `L4-domain/network/hub_notify.bs` | L4-domain/network | 190 | 4 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 2 | 0/0 | 85 |  |
| 256 | `L4-domain/network/hub_pop3.bs` | L4-domain/network | 520 | 22 | used | 8/8 | D4 F4 P2 T2 3.00 A | 7 | 22 | 0/6 | 92 |  |
| 257 | `L4-domain/network/hub_redis.bs` | L4-domain/network | 686 | 33 | used | 8/8 | D4 F4 P2 T2 3.00 A | 5 | 32 | 0/3 | 108 |  |
| 258 | `L4-domain/network/hub_smtp.bs` | L4-domain/network | 716 | 24 | used | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 21 | 0/0 | 50 |  |
| 259 | `L4-domain/network/hub_sse.bs` | L4-domain/network | 559 | 8 | test-only | 8/8 | D4 F4 P2 T2 3.00 A | 6 | 8 | 0/1 | 203 | 零引用75% |
| 260 | `L4-domain/network/hub_ssh.bs` | L4-domain/network | 331 | 16 | used | 8/8 | D4 F4 P2 T2 3.00 A | 7 | 15 | 0/0 | 34 |  |
| 261 | `L4-domain/network/hub_ssh_auth.bs` | L4-domain/network | 233 | 10 | test-only | 8/8 | D4 F4 P2 T3 3.25 A | 7 | 10 | 0/0 | 36 | 零引用70% |
| 262 | `L4-domain/network/hub_ssh_cipher.bs` | L4-domain/network | 192 | 6 | test-only | 8/8 | D4 F4 P2 T3 3.25 A | 2 | 6 | 0/0 | 50 |  |
| 263 | `L4-domain/network/hub_ssh_crypto.bs` | L4-domain/network | 155 | 8 | used | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 8 | 0/0 | 82 |  |
| 264 | `L4-domain/network/hub_ssh_hostkey.bs` | L4-domain/network | 199 | 5 | test-only | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 5 | 0/0 | 57 |  |
| 265 | `L4-domain/network/hub_ssh_kex.bs` | L4-domain/network | 170 | 7 | test-only | 8/8 | D4 F4 P2 T3 3.25 A | 4 | 7 | 0/0 | 38 | 零引用57% |
| 266 | `L4-domain/network/hub_ssh_proto.bs` | L4-domain/network | 1049 | 27 | draft | 8/8 | D4 F2 P2 T0 2.00 B | 11 | 27 | 0/0 | 158 | TODO1 |
| 267 | `L4-domain/network/hub_ssh_transport.bs` | L4-domain/network | 344 | 14 | used | 8/8 | D4 F4 P2 T4 3.50 A | 4 | 14 | 1/3 | 39 |  |
| 268 | `L4-domain/network/hub_tcp_socket.bs` | L4-domain/network | 152 | 12 | used | 8/8 | D4 F4 P2 T2 3.00 A | 6 | 7 | 2/2 | 29 | 零引用50% |
| 269 | `L4-domain/network/hub_tls13_con.bs` | L4-domain/network | 849 | 22 | used | 8/8 | D4 F3 P2 T0 2.25 B | 1 | 21 | 0/2 | 334 | 长函数334 |
| 270 | `L4-domain/network/hub_tls_con.bs` | L4-domain/network | 466 | 16 | used | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 14 | 0/1 | 66 |  |
| 271 | `L4-domain/network/hub_tls_recv_http.bs` | L4-domain/network | 127 | 5 | used | 8/8 | D4 F3 P2 T0 2.25 B | 0 | 4 | 0/0 | 50 |  |
| 272 | `L4-domain/network/hub_url.bs` | L4-domain/network | 272 | 5 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 2 | 0/0 | 161 |  |
| 273 | `L4-domain/network/hub_web_socket.bs` | L4-domain/network | 304 | 9 | used | 8/8 | D4 F4 P2 T2 3.00 A | 3 | 9 | 0/3 | 101 |  |
| 274 | `L4-domain/network/hub_ws_server.bs` | L4-domain/network | 460 | 11 | used | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 9 | 0/1 | 138 |  |
| 275 | `L4-domain/network/net_common.bs` | L4-domain/network | 200 | 9 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 4 | 0/0 | 28 |  |
| 276 | `L4-domain/network/ssh_crypto_adapt.bs` | L4-domain/network | 281 | 17 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 15 | 0/0 | 40 |  |
| 277 | `L4-domain/network/tls_session_ops.bs` | L4-domain/network | 109 | 15 | test-only | 8/8 | D4 F4 P2 T2 3.00 A | 15 | 9 | 2/2 | 21 | 零引用100% |
| 278 | `L4-domain/system/hub_cli.bs` | L4-domain/system | 244 | 8 | used | 8/8 | D4 F3 P2 T0 2.25 B | 0 | 8 | 0/0 | 59 |  |
| 279 | `L4-domain/system/hub_datetime.bs` | L4-domain/system | 70 | 10 | used | 8/8 | D4 F4 P2 T2 3.00 A | 9 | 2 | 0/0 | 9 | 零引用90% |
| 280 | `L4-domain/system/hub_file.bs` | L4-domain/system | 273 | 17 | used | 8/8 | D4 F4 P3 T2 3.25 A | 6 | 13 | 0/1 | 46 |  |
| 281 | `L4-domain/system/hub_linebuf.bs` | L4-domain/system | 119 | 7 | used | 8/8 | D4 F3 P2 T0 2.25 B | 1 | 7 | 0/1 | 32 |  |
| 282 | `L4-domain/system/hub_process.bs` | L4-domain/system | 535 | 19 | used | 8/8 | D4 F4 P2 T2 3.00 A | 7 | 14 | 0/0 | 91 |  |
| 283 | `L4-domain/system/hub_thread.bs` | L4-domain/system | 103 | 13 | used | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 13 | 0/0 | 21 |  |
| 284 | `L5-pipe/compile_pipe.bs` | L5-pipe | 544 | 26 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 21 | 0/1 | 38 |  |
| 285 | `L5-pipe/doc_pipe.bs` | L5-pipe | 449 | 18 | used | 8/8 | D4 F4 P2 T3 3.25 A | 9 | 12 | 0/1 | 52 | 零引用50% |
| 286 | `L5-pipe/lsp_pipe.bs` | L5-pipe | 968 | 51 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 48 | 0/2 | 72 |  |
| 287 | `L5-pipe/net_pipe.bs` | L5-pipe | 1227 | 74 | test-only | 8/8 | D4 F2 P2 T4 3.00 A | 7 | 67 | 0/4 | 50 | TODO5 |
| 288 | `L5-pipe/render_pipe.bs` | L5-pipe | 531 | 16 | used | 8/8 | D4 F2 P2 T3 2.75 B | 1 | 15 | 0/1 | 63 | TODO1 |
| 289 | `L5-pipe/renderdocpipe.bs` | L5-pipe | 2194 | 74 | used | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 69 | 0/0 | 147 | 大文件 |
| 290 | `L6-app/agent/acp.bs` | L6-app/agent | 229 | 10 | used | 8/8 | D4 F2 P2 T3 2.75 B | 7 | 6 | 0/0 | 28 | 零引用70% |
| 291 | `L6-app/agent/acp_agent.bs` | L6-app/agent | 144 | 5 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 5 | 0/0 | 39 |  |
| 292 | `L6-app/agent/acp_peer.bs` | L6-app/agent | 126 | 5 | test-only | 8/8 | D4 F4 P2 T3 3.25 A | 5 | 5 | 0/0 | 31 | 零引用100% |
| 293 | `L6-app/agent/acp_wire.bs` | L6-app/agent | 127 | 7 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 7 | 0/4 | 42 |  |
| 294 | `L6-app/agent/agent_host.bs` | L6-app/agent | 3138 | 113 | used | 8/8 | D4 F4 P2 T4 3.50 A | 12 | 112 | 0/10 | 306 | 大文件 长函数306 |
| 295 | `L6-app/agent/agent_tool.bs` | L6-app/agent | 383 | 27 | used | 8/8 | D4 F4 P2 T2 3.00 A | 8 | 24 | 0/15 | 43 |  |
| 296 | `L6-app/agent/approve_list.bs` | L6-app/agent | 102 | 3 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 3 | 0/0 | 38 |  |
| 297 | `L6-app/agent/audit.bs` | L6-app/agent | 232 | 11 | used | 8/8 | D4 F4 P2 T3 3.25 A | 4 | 11 | 0/5 | 59 |  |
| 298 | `L6-app/agent/autonomy.bs` | L6-app/agent | 148 | 9 | used | 8/8 | D4 F4 P2 T3 3.25 A | 7 | 7 | 0/2 | 35 | 零引用78% |
| 299 | `L6-app/agent/backup.bs` | L6-app/agent | 291 | 7 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 7 | 0/0 | 100 |  |
| 300 | `L6-app/agent/backup_enc.bs` | L6-app/agent | 175 | 4 | test-only | 8/8 | D4 F4 P2 T3 3.25 A | 2 | 4 | 0/0 | 62 | 零引用50% |
| 301 | `L6-app/agent/bs_agent.bs` | L6-app/agent | 1134 | 53 | entry | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 50 | 0/0 | 298 |  |
| 302 | `L6-app/agent/bs_cli.bs` | L6-app/agent | 1240 | 38 | entry | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 36 | 0/1 | 132 |  |
| 303 | `L6-app/agent/catalog.bs` | L6-app/agent | 98 | 3 | used | 8/8 | D4 F3 P2 T0 2.25 B | 0 | 3 | 0/0 | 37 |  |
| 304 | `L6-app/agent/ckb/index.bs` | L6-app/agent | 2063 | 99 | used | 8/8 | D4 F4 P2 T3 3.25 A | 2 | 91 | 0/11 | 126 | 大文件 |
| 305 | `L6-app/agent/fix_ledger.bs` | L6-app/agent | 238 | 10 | used | 8/8 | D4 F4 P2 T3 3.25 A | 2 | 10 | 0/5 | 40 |  |
| 306 | `L6-app/agent/hub_agent.bs` | L6-app/agent | 177 | 9 | used | 8/8 | D4 F4 P2 T2 3.00 A | 6 | 6 | 0/0 | 22 | 零引用67% |
| 307 | `L6-app/agent/hub_plugin.bs` | L6-app/agent | 165 | 6 | used | 8/8 | D4 F4 P3 T3 3.50 A | 1 | 6 | 0/0 | 32 |  |
| 308 | `L6-app/agent/hub_plugin_conformance.bs` | L6-app/agent | 79 | 2 | test-only | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 2 | 0/0 | 32 | 零引用50% |
| 309 | `L6-app/agent/hub_plugin_registry.bs` | L6-app/agent | 217 | 9 | test-only | 8/8 | D4 F4 P2 T3 3.25 A | 6 | 9 | 0/5 | 46 | 零引用67% |
| 310 | `L6-app/agent/idle.bs` | L6-app/agent | 392 | 17 | used | 8/8 | D4 F4 P2 T3 3.25 A | 2 | 17 | 0/5 | 50 |  |
| 311 | `L6-app/agent/journal.bs` | L6-app/agent | 470 | 23 | used | 8/8 | D4 F4 P2 T3 3.25 A | 4 | 23 | 0/4 | 63 |  |
| 312 | `L6-app/agent/llm/llm_provider.bs` | L6-app/agent | 1182 | 51 | used | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 49 | 0/15 | 168 |  |
| 313 | `L6-app/agent/llm/llm_transport.bs` | L6-app/agent | 220 | 12 | used | 8/8 | D4 F4 P2 T2 3.00 A | 7 | 10 | 0/3 | 24 | 零引用58% |
| 314 | `L6-app/agent/llm/llm_wire.bs` | L6-app/agent | 795 | 40 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 31 | 0/5 | 81 |  |
| 315 | `L6-app/agent/llm/transport_http.bs` | L6-app/agent | 200 | 6 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 5 | 0/1 | 59 |  |
| 316 | `L6-app/agent/llm/transport_https.bs` | L6-app/agent | 462 | 16 | used | 8/8 | D4 F4 P2 T2 3.00 A | 3 | 10 | 0/1 | 87 |  |
| 317 | `L6-app/agent/manifest_util.bs` | L6-app/agent | 214 | 10 | used | 8/8 | D4 F3 P2 T0 2.25 B | 0 | 10 | 0/0 | 28 |  |
| 318 | `L6-app/agent/mcp/audiomcp.bs` | L6-app/agent | 53 | 1 | entry | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 0 | 0/0 | 39 | 零引用100% |
| 319 | `L6-app/agent/mcp/audiomcp_lib.bs` | L6-app/agent | 5039 | 178 | used | 8/8 | D4 F4 P2 T2 3.00 A | 3 | 110 | 0/24 | 194 | 大文件 |
| 320 | `L6-app/agent/mcp/binmcp.bs` | L6-app/agent | 56 | 1 | entry | 8/8 | D4 F4 P2 T4 3.50 A | 1 | 0 | 0/0 | 41 | 零引用100% |
| 321 | `L6-app/agent/mcp/binmcp_lib.bs` | L6-app/agent | 610 | 20 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 18 | 0/2 | 85 |  |
| 322 | `L6-app/agent/mcp/broker.bs` | L6-app/agent | 622 | 31 | used | 8/8 | D4 F4 P2 T3 3.25 A | 4 | 31 | 0/12 | 74 |  |
| 323 | `L6-app/agent/mcp/caduni_lib.bs` | L6-app/agent | 170 | 5 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 4 | 0/0 | 56 |  |
| 324 | `L6-app/agent/mcp/client.bs` | L6-app/agent | 496 | 27 | used | 8/8 | D4 F4 P2 T3 3.25 A | 2 | 25 | 0/2 | 69 |  |
| 325 | `L6-app/agent/mcp/docmcp.bs` | L6-app/agent | 55 | 1 | entry | 8/8 | D4 F4 P2 T4 3.50 A | 1 | 0 | 0/0 | 39 | 零引用100% |
| 326 | `L6-app/agent/mcp/docmcp_lib.bs` | L6-app/agent | 597 | 14 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 14 | 0/2 | 109 |  |
| 327 | `L6-app/agent/mcp/gbcadmcp.bs` | L6-app/agent | 76 | 1 | entry | 8/8 | D4 F4 P2 T4 3.50 A | 1 | 0 | 0/0 | 57 | 零引用100% |
| 328 | `L6-app/agent/mcp/gbcadmcp_lib.bs` | L6-app/agent | 1806 | 60 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 51 | 0/2 | 104 |  |
| 329 | `L6-app/agent/mcp/gismcp.bs` | L6-app/agent | 56 | 1 | entry | 8/8 | D4 F4 P2 T4 3.50 A | 1 | 0 | 0/0 | 41 | 零引用100% |
| 330 | `L6-app/agent/mcp/gismcp_lib.bs` | L6-app/agent | 1919 | 64 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 45 | 0/2 | 312 | 长函数312 |
| 331 | `L6-app/agent/mcp/guimcp.bs` | L6-app/agent | 113 | 3 | entry | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 2 | 0/0 | 43 |  |
| 332 | `L6-app/agent/mcp/guimcp_lib.bs` | L6-app/agent | 1633 | 57 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 56 | 0/5 | 100 |  |
| 333 | `L6-app/agent/mcp/imagemcp.bs` | L6-app/agent | 54 | 1 | entry | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 0 | 0/0 | 40 | 零引用100% |
| 334 | `L6-app/agent/mcp/imagemcp_lib.bs` | L6-app/agent | 2872 | 101 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 68 | 0/13 | 96 | 大文件 |
| 335 | `L6-app/agent/mcp/mcp_common.bs` | L6-app/agent | 710 | 41 | used | 8/8 | D4 F3 P2 T0 2.25 B | 0 | 36 | 0/2 | 75 |  |
| 336 | `L6-app/agent/mcp/sdfmcp_lib.bs` | L6-app/agent | 5619 | 187 | used | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 137 | 0/26 | 356 | 大文件 长函数356 |
| 337 | `L6-app/agent/mcp/server_lib.bs` | L6-app/agent | 310 | 10 | used | 8/8 | D4 F2 P2 T2 2.50 B | 0 | 9 | 0/2 | 57 | TODO1 |
| 338 | `L6-app/agent/mcp/server_main.bs` | L6-app/agent | 30 | 1 | entry | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 0 | 0/0 | 16 | 零引用100% |
| 339 | `L6-app/agent/mcp/stepmcp_lib.bs` | L6-app/agent | 2182 | 29 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 29 | 0/2 | 212 | 大文件 |
| 340 | `L6-app/agent/mcp/videomcp.bs` | L6-app/agent | 52 | 1 | entry | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 0 | 0/0 | 40 | 零引用100% |
| 341 | `L6-app/agent/mcp/videomcp_core.bs` | L6-app/agent | 273 | 20 | used | 8/8 | D4 F3 P2 T0 2.25 B | 1 | 16 | 0/2 | 33 |  |
| 342 | `L6-app/agent/mcp/videomcp_lib.bs` | L6-app/agent | 110 | 4 | used | 6/8 | D4 F4 P2 T2 3.00 A | 0 | 4 | 0/0 | 49 | 头注-layer,related |
| 343 | `L6-app/agent/mcp/videomcp_plan.bs` | L6-app/agent | 927 | 40 | used | 8/8 | D4 F3 P2 T0 2.25 B | 0 | 39 | 0/4 | 94 |  |
| 344 | `L6-app/agent/mcp/videomcp_render.bs` | L6-app/agent | 1172 | 37 | used | 8/8 | D4 F3 P2 T0 2.25 B | 1 | 29 | 0/3 | 111 |  |
| 345 | `L6-app/agent/mcp/videomcp_tools.bs` | L6-app/agent | 975 | 17 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 15 | 0/1 | 248 |  |
| 346 | `L6-app/agent/media/image_gen.bs` | L6-app/agent | 170 | 6 | used | 8/8 | D4 F4 P2 T3 3.25 A | 0 | 6 | 0/0 | 54 |  |
| 347 | `L6-app/agent/memory/store.bs` | L6-app/agent | 929 | 48 | used | 8/8 | D4 F4 P2 T4 3.50 A | 9 | 44 | 0/13 | 72 |  |
| 348 | `L6-app/agent/memory/wire.bs` | L6-app/agent | 94 | 2 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 2 | 0/0 | 40 | 零引用50% |
| 349 | `L6-app/agent/msg_log.bs` | L6-app/agent | 265 | 19 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 19 | 0/10 | 23 |  |
| 350 | `L6-app/agent/notify_queue.bs` | L6-app/agent | 387 | 20 | used | 8/8 | D4 F4 P2 T3 3.25 A | 2 | 20 | 0/4 | 37 |  |
| 351 | `L6-app/agent/orchestrator.bs` | L6-app/agent | 1875 | 74 | used | 8/8 | D4 F4 P2 T2 3.00 A | 9 | 69 | 0/19 | 139 |  |
| 352 | `L6-app/agent/prompt_build.bs` | L6-app/agent | 946 | 39 | used | 8/8 | D4 F4 P2 T4 3.50 A | 7 | 37 | 0/5 | 70 |  |
| 353 | `L6-app/agent/repair_plan.bs` | L6-app/agent | 170 | 11 | used | 8/8 | D4 F4 P2 T3 3.25 A | 4 | 11 | 0/3 | 21 |  |
| 354 | `L6-app/agent/router.bs` | L6-app/agent | 60 | 2 | used | 8/8 | D4 F4 P2 T4 3.50 A | 0 | 2 | 0/0 | 36 |  |
| 355 | `L6-app/agent/rpc_frame.bs` | L6-app/agent | 544 | 30 | used | 8/8 | D4 F4 P2 T2 3.00 A | 3 | 30 | 0/13 | 115 |  |
| 356 | `L6-app/agent/session.bs` | L6-app/agent | 846 | 33 | used | 8/8 | D4 F4 P2 T4 3.50 A | 4 | 32 | 0/10 | 143 |  |
| 357 | `L6-app/agent/skill.bs` | L6-app/agent | 245 | 10 | used | 8/8 | D4 F4 P2 T4 3.50 A | 1 | 9 | 0/0 | 78 |  |
| 358 | `L6-app/agent/subagent.bs` | L6-app/agent | 1194 | 58 | used | 8/8 | D4 F4 P2 T3 3.25 A | 5 | 58 | 0/13 | 93 |  |
| 359 | `L6-app/agent/task_tree.bs` | L6-app/agent | 1413 | 80 | used | 8/8 | D4 F4 P2 T4 3.50 A | 13 | 76 | 0/9 | 75 |  |
| 360 | `L6-app/agent/tool_args.bs` | L6-app/agent | 142 | 7 | used | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 7 | 0/1 | 27 |  |
| 361 | `L6-app/agent/tool_ctx.bs` | L6-app/agent | 618 | 45 | used | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 45 | 0/24 | 31 |  |
| 362 | `L6-app/agent/tool_guard.bs` | L6-app/agent | 790 | 25 | used | 8/8 | D4 F4 P2 T2 3.00 A | 3 | 20 | 0/0 | 131 |  |
| 363 | `L6-app/agent/tool_package.bs` | L6-app/agent | 153 | 8 | used | 8/8 | D4 F4 P3 T3 3.50 A | 2 | 8 | 0/4 | 42 |  |
| 364 | `L6-app/agent/tool_package_canary.bs` | L6-app/agent | 224 | 11 | test-only | 8/8 | D4 F4 P2 T3 3.25 A | 7 | 11 | 0/8 | 40 | 零引用64% |
| 365 | `L6-app/agent/tool_package_check.bs` | L6-app/agent | 119 | 4 | test-only | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 4 | 0/0 | 26 |  |
| 366 | `L6-app/agent/tool_package_registry.bs` | L6-app/agent | 153 | 6 | test-only | 8/8 | D4 F4 P2 T3 3.25 A | 4 | 6 | 0/5 | 41 | 零引用67% |
| 367 | `L6-app/agent/tool_path.bs` | L6-app/agent | 415 | 8 | used | 8/8 | D4 F4 P2 T4 3.50 A | 1 | 7 | 0/0 | 118 |  |
| 368 | `L6-app/agent/tools/api_detail.bs` | L6-app/agent | 44 | 1 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 1 | 0/0 | 25 |  |
| 369 | `L6-app/agent/tools/api_lookup.bs` | L6-app/agent | 73 | 2 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 2 | 0/0 | 43 |  |
| 370 | `L6-app/agent/tools/registry.bs` | L6-app/agent | 194 | 3 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 2 | 0/0 | 80 |  |
| 371 | `L6-app/agent/tools/tool_anim.bs` | L6-app/agent | 123 | 2 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 2 | 0/0 | 91 |  |
| 372 | `L6-app/agent/tools/tool_bash.bs` | L6-app/agent | 90 | 1 | used | 8/8 | D4 F3 P2 T0 2.25 B | 0 | 1 | 0/0 | 59 |  |
| 373 | `L6-app/agent/tools/tool_common.bs` | L6-app/agent | 230 | 7 | used | 8/8 | D4 F3 P2 T0 2.25 B | 1 | 7 | 0/0 | 46 |  |
| 374 | `L6-app/agent/tools/tool_compile.bs` | L6-app/agent | 422 | 11 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 11 | 0/0 | 74 |  |
| 375 | `L6-app/agent/tools/tool_context.bs` | L6-app/agent | 127 | 5 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 5 | 0/0 | 30 |  |
| 376 | `L6-app/agent/tools/tool_doc.bs` | L6-app/agent | 171 | 3 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 3 | 0/0 | 66 |  |
| 377 | `L6-app/agent/tools/tool_edit.bs` | L6-app/agent | 71 | 1 | used | 8/8 | D4 F3 P2 T0 2.25 B | 0 | 1 | 0/0 | 48 |  |
| 378 | `L6-app/agent/tools/tool_image.bs` | L6-app/agent | 179 | 3 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 3 | 0/0 | 129 |  |
| 379 | `L6-app/agent/tools/tool_mail_read.bs` | L6-app/agent | 60 | 1 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 1 | 0/0 | 39 |  |
| 380 | `L6-app/agent/tools/tool_mail_send.bs` | L6-app/agent | 63 | 1 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 1 | 0/0 | 42 |  |
| 381 | `L6-app/agent/tools/tool_mcp.bs` | L6-app/agent | 90 | 1 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 1 | 0/0 | 67 |  |
| 382 | `L6-app/agent/tools/tool_memory.bs` | L6-app/agent | 138 | 2 | used | 8/8 | D4 F3 P2 T0 2.25 B | 0 | 2 | 0/0 | 88 |  |
| 383 | `L6-app/agent/tools/tool_notify.bs` | L6-app/agent | 109 | 2 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 2 | 0/0 | 58 |  |
| 384 | `L6-app/agent/tools/tool_plan.bs` | L6-app/agent | 292 | 11 | used | 8/8 | D4 F4 P2 T4 3.50 A | 0 | 11 | 0/0 | 51 |  |
| 385 | `L6-app/agent/tools/tool_read.bs` | L6-app/agent | 121 | 3 | used | 8/8 | D4 F3 P2 T0 2.25 B | 0 | 3 | 0/0 | 37 |  |
| 386 | `L6-app/agent/tools/tool_run.bs` | L6-app/agent | 126 | 2 | used | 8/8 | D4 F3 P2 T0 2.25 B | 0 | 2 | 0/0 | 55 |  |
| 387 | `L6-app/agent/tools/tool_task.bs` | L6-app/agent | 326 | 7 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 7 | 0/0 | 137 |  |
| 388 | `L6-app/agent/tools/tool_write.bs` | L6-app/agent | 67 | 1 | used | 8/8 | D4 F3 P2 T0 2.25 B | 0 | 1 | 0/0 | 43 |  |
| 389 | `L6-app/agent/ui_chat.bs` | L6-app/agent | 166 | 3 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 3 | 0/0 | 97 |  |
| 390 | `L6-app/agent/ui_page.bs` | L6-app/agent | 667 | 38 | used | 8/8 | D4 F4 P2 T3 3.25 A | 10 | 34 | 0/8 | 81 |  |
| 391 | `L6-app/agent/ui_stream.bs` | L6-app/agent | 288 | 11 | used | 8/8 | D4 F4 P2 T4 3.50 A | 3 | 9 | 0/3 | 104 |  |
| 392 | `L6-app/agent/ui_template.bs` | L6-app/agent | 858 | 43 | used | 8/8 | D4 F4 P2 T2 3.00 A | 6 | 41 | 0/8 | 164 |  |
| 393 | `L6-app/agent/verifier.bs` | L6-app/agent | 1613 | 41 | used | 8/8 | D4 F4 P2 T3 3.25 A | 1 | 41 | 0/0 | 170 |  |
| 394 | `L6-app/compiler/bs_host.bs` | L6-app/compiler | 469 | 15 | entry | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 11 | 0/1 | 103 |  |
| 395 | `L6-app/compiler/bs_lsp.bs` | L6-app/compiler | 80 | 2 | entry | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 1 | 0/0 | 29 | 零引用50% |
| 396 | `L6-app/gui/agent_channel.bs` | L6-app/gui | 288 | 9 | used | 8/8 | D4 F4 P2 T2 3.00 A | 0 | 9 | 0/2 | 73 |  |
| 397 | `L6-app/gui/bs_client.bs` | L6-app/gui | 582 | 7 | entry | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 6 | 0/1 | 288 |  |
| 398 | `L6-app/gui/bsagent_client.bs` | L6-app/gui | 484 | 21 | entry | 8/8 | D4 F3 P2 T0 2.25 B | 2 | 16 | 0/1 | 124 |  |
| 399 | `L6-app/gui/bsclient.bs` | L6-app/gui | 3127 | 99 | entry | 8/8 | D4 F4 P2 T3 3.25 A | 2 | 70 | 0/4 | 280 | 大文件 |
| 400 | `L6-app/gui/gui_app.bs` | L6-app/gui | 2064 | 100 | used | 8/8 | D4 F4 P2 T2 3.00 A | 5 | 44 | 0/2 | 322 | 大文件 长函数322 |
| 401 | `L6-app/gui/gui_demo_tabs.bs` | L6-app/gui | 2052 | 38 | entry | 8/8 | D4 F3 P2 T0 2.25 B | 1 | 25 | 0/1 | 755 | 大文件 长函数755 |
| 402 | `L6-app/gui/gui_window.bs` | L6-app/gui | 381 | 21 | used | 8/8 | D4 F4 P2 T2 3.00 A | 9 | 17 | 0/9 | 80 |  |
| 403 | `L6-app/gui/ui_event.bs` | L6-app/gui | 132 | 5 | used | 8/8 | D4 F3 P2 T0 2.25 B | 1 | 4 | 0/1 | 26 |  |
| 404 | `L6-app/sfx/sfx_pack.bs` | L6-app/sfx | 220 | 7 | entry | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 5 | 0/0 | 95 |  |
| 405 | `L6-app/sfx/sfx_stub.bs` | L6-app/sfx | 270 | 8 | entry | 8/8 | D4 F4 P2 T2 3.00 A | 1 | 7 | 0/0 | 103 |  |
| 406 | `core.bs` | core | 446 | 4 | used | 8/8 | D4 F4 P2 T2 3.00 A | 2 | 1 | 0/0 | 139 | 零引用50% |
