# 零引用函数分诊（D-08 的第一步，2026-12-12）

> 数据来源：`tests/tools/l46_idle.baseline`（324 条；★2026-12-14 复核已 350 条，下表仍是 2026-12-12 的分诊快照）+ 全仓 import 图。
> 口径：模块**没有任何 import 者** ⇒ 整块死代码；否则逐个函数另行判定。
> ★构建根不算死代码：`L6-app/gui/bsagent_client.bs` 是 `bin/bsagentgui` 的程序入口
> （Makefile 的 BS_PROG_RULE 直接编译它），没有 import 者是正确形状，已从下表剔除。
> ★`L6-app/agent/acp.bs` 自己的头注就写着「全仓 grep 只命中本文件定义行」—— 不是假阳性。

## 一、整模块零消费者（6 个模块 / 55 个函数）

| 函数数 | 模块 | 候选处置 |
|---:|---|---|
| 13 | `L4-domain/system/hub_thread.bs` | 先确认是否对外 API；无人 import 则删除或归档 |
| 11 | `L4-domain/network/hub_ssh_proto.bs` | 先确认是否对外 API；无人 import 则删除或归档 |
| 10 | `L4-domain/database/hub_result_set.bs` | 先确认是否对外 API；无人 import 则删除或归档 |
| 8 | `L4-domain/network/hub_scraper.bs` | 先确认是否对外 API；无人 import 则删除或归档 |
| 7 | `L6-app/agent/acp.bs` | 先确认是否对外 API；无人 import 则删除或归档 |
| 6 | `L4-domain/system/hub_random.bs` | 先确认是否对外 API；无人 import 则删除或归档 |

## 二、模块仍被使用、函数零引用（91 个模块 / 268 个函数）

| 函数数 | 模块 |
|---:|---|
| 13 | `L4-domain/ai-ml/hub_tensor.bs` |
| 10 | `L4-domain/gui/gui_widget.bs` |
| 10 | `L4-domain/document/hub_document.bs` |
| 10 | `L4-domain/crypto/tls_session_ops.bs` |
| 9 | `L4-domain/system/hub_datetime.bs` |
| 9 | `L4-domain/gui/gui_backend.bs` |
| 9 | `L4-domain/ai-ml/hub_ml_train.bs` |
| 8 | `L4-domain/media/hub_shape.bs` |
| 8 | `L4-domain/compiler/semacore.bs` |
| 7 | `L4-domain/network/hub_ssh.bs` |
| 7 | `L4-domain/media/hub_image.bs` |
| 7 | `L4-domain/document/hub_kv.bs` |
| 7 | `L4-domain/crypto/hub_hash.bs` |
| 6 | `L4-domain/system/hub_file.bs` |
| 6 | `L4-domain/media/hub_render.bs` |
| 6 | `L4-domain/media/hub_layer.bs` |
| 6 | `L4-domain/font/hub_truetype.bs` |
| 6 | `L4-domain/ai-ml/hub_tensor_ops.bs` |
| 5 | `L4-domain/network/hub_http.bs` |
| 4 | `L6-app/agent/orchestrator.bs` |
| 4 | `L4-domain/network/hub_tcp_socket.bs` |
| 4 | `L4-domain/network/hub_ftp.bs` |
| 4 | `L4-domain/gui/gui_frame.bs` |
| 4 | `L4-domain/font/hub_text_wrap.bs` |
| 4 | `L4-domain/compiler/parsercore.bs` |
| 4 | `L4-domain/ai-ml/hub_ml_runtime.bs` |
| 3 | `L6-app/agent/agent_tool.bs` |
| 3 | `L4-domain/network/hub_web_socket.bs` |
| 3 | `L4-domain/codec/data/hub_feather2.bs` |
| 3 | `L4-domain/binary/hub_binary.bs` |
| 2 | `L6-app/gui/gui_window.bs` |
| 2 | `L6-app/agent/ui_page.bs` |
| 2 | `L6-app/agent/llm/transport_https.bs` |
| 2 | `L6-app/agent/llm/llm_transport.bs` |
| 2 | `L6-app/agent/hub_agent.bs` |
| 2 | `L4-domain/system/hub_process.bs` |
| 2 | `L4-domain/network/hub_ws_server.bs` |
| 2 | `L4-domain/network/hub_ssh_crypto.bs` |
| 2 | `L4-domain/network/hub_smtp.bs` |
| 2 | `L4-domain/network/hub_pop3.bs` |
| 2 | `L4-domain/network/hub_jsonrpc.bs` |
| 2 | `L4-domain/media/hub_color.bs` |
| 2 | `L4-domain/font/hub_font_render.bs` |
| 2 | `L4-domain/compression/hub_bzip2.bs` |
| 2 | `L4-domain/codec/document/yaml.bs` |
| 2 | `L4-domain/codec/document/table_md.bs` |
| 2 | `L4-domain/codec/document/ini.bs` |
| 2 | `L4-domain/codec/data/proto_schema.bs` |
| 1 | `L6-app/gui/ui_event.bs` |
| 1 | `L6-app/gui/gui_app.bs` |
| 1 | `L6-app/agent/tools/tool_common.bs` |
| 1 | `L6-app/agent/tool_guard.bs` |
| 1 | `L6-app/agent/tool_ctx.bs` |
| 1 | `L6-app/agent/tool_args.bs` |
| 1 | `L6-app/agent/rpc_frame.bs` |
| 1 | `L6-app/agent/memory/store.bs` |
| 1 | `L6-app/agent/ckb/index.bs` |
| 1 | `L5-pipe/renderdocpipe.bs` |
| 1 | `L5-pipe/lsp_pipe.bs` |
| 1 | `L5-pipe/compile_pipe.bs` |
| 1 | `L4-domain/network/net_common.bs` |
| 1 | `L4-domain/network/hub_url.bs` |
| 1 | `L4-domain/network/hub_tls_con.bs` |
| 1 | `L4-domain/network/hub_redis.bs` |
| 1 | `L4-domain/network/hub_imap.bs` |
| 1 | `L4-domain/network/hub_dns.bs` |
| 1 | `L4-domain/gui/gui_theme.bs` |
| 1 | `L4-domain/gui/gui_svg.bs` |
| 1 | `L4-domain/gui/gui_surface.bs` |
| 1 | `L4-domain/crypto/tls13_ticket.bs` |
| 1 | `L4-domain/crypto/tls13_certverify.bs` |
| 1 | `L4-domain/crypto/hub_hmac.bs` |
| 1 | `L4-domain/crypto/hub_asn1.bs` |
| 1 | `L4-domain/compression/hub_zip.bs` |
| 1 | `L4-domain/codec/image/tiff.bs` |
| 1 | `L4-domain/codec/image/pnm.bs` |
| 1 | `L4-domain/codec/image/ico.bs` |
| 1 | `L4-domain/codec/image/gif.bs` |
| 1 | `L4-domain/codec/image/bmp.bs` |
| 1 | `L4-domain/codec/document/toml.bs` |
| 1 | `L4-domain/codec/data/table_csv.bs` |
| 1 | `L4-domain/codec/data/protobuf.bs` |
| 1 | `L4-domain/codec/data/parquet.bs` |
| 1 | `L4-domain/codec/data/msgpack.bs` |
| 1 | `L4-domain/codec/data/cbor.bs` |
| 1 | `L4-domain/codec/data/bson.bs` |
| 1 | `L4-domain/codec/data/base64.bs` |
| 1 | `L4-domain/codec/data/avro.bs` |
| 1 | `L4-domain/codec/codec_registry.bs` |
| 1 | `L4-domain/ai-ml/hub_sparse_tensor.bs` |
| 1 | `L4-domain/ai-ml/hub_ml_model.bs` |

## 三、下一步

- 第一组（整模块死）先处置：每个模块要么接进某个消费者，要么删除/移入归档；
- 第二组逐个看：对外读口（登记理由）与真死代码要分开；
- 每处置一批就重跑 `bash tests/l46_consumers.sh` 并从基线摘除对应行。
