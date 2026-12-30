# Hub 可达性台账（test-only / orphan / draft，2026-12-29）

> 数据来源：`python3 tests/tools/hub_audit.py --json`；口径见 [`docs/hub_audit.md`](hub_audit.md) §2.4。

> 本表是**处置建议**；已执行的接线/归档在 §3 标注。

## 0. 读数

| 可达性 | 模块 | 行数 | 含义 |
|---|---:|---:|---|
| used | 303 | 206,892 | 至少被一个生产模块 import |
| entry | 18 | 9,363 | Makefile/MCP 主件 + 门禁/文档入口 |
| test-only | 59 | 18,671 | 只被 `tests/**/*.bs` import |
| orphan | 0 | 0 | 生产、测试都不 import |
| draft | 1 | 1,034 | 有测试/文档引用，无 import 者 |

## 1. 处置口径

- **归档**：0 测试/0 生产，且没有文档/门禁依赖；移到 `attic/`（可逆）。
- **保留草稿**：有测试/文档引用但未接线；留在原层，标「未落地」。
- **接线候选**：有明确生产消费者路径，接线成本低；接线后从 test-only 转 used。
- **保留预览**：完整、有测试，但当前产品没有需求；保留并在台账里记账，不删。

## 2. 逐模块台账（60 条）

| # | 模块 | 层/子域 | 行 | 函数 | 零引用 | 现状 | 建议 | 理由/下一步 |
|---:|---|---|---:|---:|---:|---|---|---|
| 1 | `L4-domain/network/hub_ssh_proto.bs` | L4-domain/network | 1034 | 27 | 11 | draft | 保留草稿 | ssh_transport 测试/文档引用；X25519 未收，先别归档 |
| 2 | `L1-base/hub_handle.bs` | L1-base | 214 | 12 | 12 | test-only | 保留预览 | 通用容器；测试完整，生产暂无需求 |
| 3 | `L2-structure/hub_list.bs` | L2-structure | 290 | 23 | 18 | test-only | 保留预览 | 通用容器；测试完整，生产暂无需求 |
| 4 | `L2-structure/hub_tree.bs` | L2-structure | 205 | 15 | 10 | test-only | 保留预览 | 通用容器；测试完整，生产暂无需求 |
| 5 | `L2-structure/hub_array.bs` | L2-structure | 177 | 16 | 12 | test-only | 保留预览 | 通用容器；测试完整，生产暂无需求 |
| 6 | `L2-structure/hub_set.bs` | L2-structure | 113 | 14 | 7 | test-only | 保留预览 | 通用容器；测试完整，生产暂无需求 |
| 7 | `L2-structure/hub_heap.bs` | L2-structure | 111 | 11 | 7 | test-only | 保留预览 | 通用容器；测试完整，生产暂无需求 |
| 8 | `L2-structure/hub_deque.bs` | L2-structure | 101 | 12 | 11 | test-only | 保留预览 | 通用容器；测试完整，生产暂无需求 |
| 9 | `L2-structure/hub_stack.bs` | L2-structure | 68 | 8 | 7 | test-only | 保留预览 | 通用容器；测试完整，生产暂无需求 |
| 10 | `L3-interaction/hub_rpc.bs` | L3-interaction | 360 | 24 | 18 | test-only | 保留预览 | L3 框架预览；接线或归档需产品决策 |
| 11 | `L3-interaction/hub_event.bs` | L3-interaction | 211 | 12 | 11 | test-only | 保留预览 | L3 框架预览；接线或归档需产品决策 |
| 12 | `L3-interaction/hub_command.bs` | L3-interaction | 181 | 10 | 8 | test-only | 保留预览 | L3 框架预览；接线或归档需产品决策 |
| 13 | `L3-interaction/hub_scheduler.bs` | L3-interaction | 170 | 9 | 9 | test-only | 保留预览 | L3 框架预览；接线或归档需产品决策 |
| 14 | `L3-interaction/hub_config.bs` | L3-interaction | 130 | 14 | 9 | test-only | 保留预览 | L3 框架预览；接线或归档需产品决策 |
| 15 | `L3-interaction/hub_statemachine.bs` | L3-interaction | 98 | 6 | 6 | test-only | 保留预览 | L3 框架预览；接线或归档需产品决策 |
| 16 | `L3-interaction/hub_pipeline.bs` | L3-interaction | 84 | 4 | 4 | test-only | 保留预览 | L3 框架预览；接线或归档需产品决策 |
| 17 | `L4-domain/ai-ml/hub_autograd.bs` | L4-domain/ai-ml | 1309 | 37 | 28 | test-only | 保留预览 | ML 展示层；无生产消费者 |
| 18 | `L4-domain/codec/data/proto_schema.bs` | L4-domain/codec | 1121 | 61 | 12 | test-only | 保留预览 | 数据/容器格式；需 data pipe 才能进产品 |
| 19 | `L4-domain/codec/data/hub_orc.bs` | L4-domain/codec | 941 | 20 | 1 | test-only | 保留预览 | 数据/容器格式；需 data pipe 才能进产品 |
| 20 | `L4-domain/ai-ml/hub_ml_train.bs` | L4-domain/ai-ml | 815 | 46 | 31 | test-only | 保留预览 | ML 展示层；无生产消费者 |
| 21 | `L4-domain/codec/data/arrow_encode2.bs` | L4-domain/codec | 786 | 34 | 7 | test-only | 保留预览 | 数据/容器格式；需 data pipe 才能进产品 |
| 22 | `L4-domain/codec/data/arrow_stream.bs` | L4-domain/codec | 786 | 9 | 2 | test-only | 保留预览 | 数据/容器格式；需 data pipe 才能进产品 |
| 23 | `L4-domain/ai-ml/hub_ml_serve.bs` | L4-domain/ai-ml | 587 | 19 | 1 | test-only | 保留预览 | ML 展示层；无生产消费者 |
| 24 | `L4-domain/network/hub_http2.bs` | L4-domain/network | 580 | 40 | 17 | test-only | 接线候选 | HTTP/2 客户端；当前 HTTP/1.1 够用 |
| 25 | `L4-domain/network/hub_sse.bs` | L4-domain/network | 550 | 8 | 6 | test-only | 接线候选 | SSE 流；agent 流式目前走 HTTP/1.1 |
| 26 | `L4-domain/codec/data/hub_feather2.bs` | L4-domain/codec | 497 | 26 | 5 | test-only | 保留预览 | 数据/容器格式；需 data pipe 才能进产品 |
| 27 | `L4-domain/codec/data/msgpack.bs` | L4-domain/codec | 418 | 25 | 1 | test-only | 保留预览 | 数据/容器格式；需 data pipe 才能进产品 |
| 28 | `L4-domain/codec/data/cbor.bs` | L4-domain/codec | 417 | 22 | 1 | test-only | 保留预览 | 数据/容器格式；需 data pipe 才能进产品 |
| 29 | `L4-domain/ai-ml/hub_ml_onnx.bs` | L4-domain/ai-ml | 397 | 5 | 1 | test-only | 保留预览 | ML 展示层；无生产消费者 |
| 30 | `L4-domain/network/hub_jsonrpc.bs` | L4-domain/network | 397 | 8 | 5 | test-only | 接线候选 | JSON-RPC；agent 有自己的 rpc_frame |
| 31 | `L4-domain/codec/data/bson.bs` | L4-domain/codec | 395 | 23 | 1 | test-only | 保留预览 | 数据/容器格式；需 data pipe 才能进产品 |
| 32 | `L4-domain/compression/hub_lz4_frame.bs` | L4-domain/compression | 371 | 8 | 2 | test-only | 接线候选 | lz4 块在用，帧格式可补 |
| 33 | `L4-domain/codec/data/protobuf.bs` | L4-domain/codec | 351 | 18 | 1 | test-only | 保留预览 | 数据/容器格式；需 data pipe 才能进产品 |
| 34 | `L4-domain/codec/data/arrow_encode.bs` | L4-domain/codec | 277 | 10 | 3 | test-only | 保留预览 | 数据/容器格式；需 data pipe 才能进产品 |
| 35 | `L4-domain/ai-ml/hub_ml_runtime.bs` | L4-domain/ai-ml | 263 | 17 | 11 | test-only | 保留预览 | ML 展示层；无生产消费者 |
| 36 | `L4-domain/ai-ml/hub_ml_data.bs` | L4-domain/ai-ml | 261 | 10 | 6 | test-only | 保留预览 | ML 展示层；无生产消费者 |
| 37 | `L4-domain/compression/hub_gzip.bs` | L4-domain/compression | 258 | 7 | 2 | test-only | 接线候选 | 压缩族已有 deflate/zip；gzip 可作独立格式入口 |
| 38 | `L4-domain/codec/data/avro.bs` | L4-domain/codec | 238 | 11 | 1 | test-only | 保留预览 | 数据/容器格式；需 data pipe 才能进产品 |
| 39 | `L4-domain/network/hub_ssh_auth.bs` | L4-domain/network | 209 | 10 | 7 | test-only | 保留预览 | 有测试、无生产消费者 |
| 40 | `L4-domain/crypto/tls13_clientauth.bs` | L4-domain/crypto | 184 | 5 | 3 | test-only | 保留预览 | 有测试、无生产消费者 |
| 41 | `L4-domain/network/hub_ssh_cipher.bs` | L4-domain/network | 180 | 6 | 2 | test-only | 保留预览 | 有测试、无生产消费者 |
| 42 | `L4-domain/network/hub_ssh_hostkey.bs` | L4-domain/network | 179 | 4 | 1 | test-only | 保留预览 | 有测试、无生产消费者 |
| 43 | `L4-domain/codec/data/table_csv.bs` | L4-domain/codec | 174 | 6 | 1 | test-only | 保留预览 | 数据/容器格式；需 data pipe 才能进产品 |
| 44 | `L4-domain/codec/barcode/qr_render.bs` | L4-domain/codec | 161 | 6 | 3 | test-only | 保留预览 | 数据/容器格式；需 data pipe 才能进产品 |
| 45 | `L4-domain/codec/data/parquet.bs` | L4-domain/codec | 149 | 7 | 1 | test-only | 保留预览 | 数据/容器格式；需 data pipe 才能进产品 |
| 46 | `L4-domain/network/hub_ssh_kex.bs` | L4-domain/network | 144 | 6 | 4 | test-only | 保留预览 | 有测试、无生产消费者 |
| 47 | `L4-domain/media/hub_scene2d.bs` | L4-domain/media | 134 | 4 | 1 | test-only | 接线候选 | 3D→2D 图块；GUI/文档可消费 |
| 48 | `L4-domain/network/tls_session_ops.bs` | L4-domain/network | 108 | 15 | 15 | test-only | 保留预览 | 有测试、无生产消费者 |
| 49 | `L4-domain/ai-ml/hub_ml_convert.bs` | L4-domain/ai-ml | 104 | 2 | 2 | test-only | 保留预览 | ML 展示层；无生产消费者 |
| 50 | `L4-domain/gui/gui_doc_view.bs` | L4-domain/gui | 86 | 4 | 1 | test-only | 接线候选 | 文档视图；当前 GUI 未接 |
| 51 | `L4-domain/crypto/tls13_ticket.bs` | L4-domain/crypto | 79 | 3 | 3 | test-only | 保留预览 | 有测试、无生产消费者 |
| 52 | `L4-domain/binary/hub_binfmt.bs` | L4-domain/binary | 66 | 2 | 1 | test-only | 接线候选 | 二进制格式统一入口；当前各格式直调 |
| 53 | `L5-pipe/net_pipe.bs` | L5-pipe | 1226 | 74 | 7 | test-only | 保留预览 | net_pipe 预览；产线走 hub_http/ws |
| 54 | `L6-app/agent/tool_package_canary.bs` | L6-app/agent | 235 | 12 | 7 | test-only | 保留预览 | 功能预览；接线前不删 |
| 55 | `L6-app/agent/hub_plugin_registry.bs` | L6-app/agent | 218 | 10 | 6 | test-only | 保留预览 | 功能预览；接线前不删 |
| 56 | `L6-app/agent/backup_enc.bs` | L6-app/agent | 166 | 4 | 2 | test-only | 保留预览 | 功能预览；接线前不删 |
| 57 | `L6-app/agent/tool_package_registry.bs` | L6-app/agent | 160 | 7 | 4 | test-only | 保留预览 | 功能预览；接线前不删 |
| 58 | `L6-app/agent/acp_peer.bs` | L6-app/agent | 125 | 5 | 5 | test-only | 保留预览 | 功能预览；接线前不删 |
| 59 | `L6-app/agent/hub_plugin_conformance.bs` | L6-app/agent | 78 | 2 | 1 | test-only | 保留预览 | 功能预览；接线前不删 |
| 60 | `L6-app/agent/tool_package_check.bs` | L6-app/agent | 62 | 2 | 1 | test-only | 保留预览 | 功能预览；接线前不删 |

## 3. 已执行

1. **已接线：`hub_dns`**（2026-12-29）。`net_common.net_resolve_sockaddr` 在 `hub_gethostbyname` 失败时兜底调用 `hub_dns_resolve_first_ip`；`hub_dns` 从 test-only 转 used（importers=1）。**已补超时**：2026-12-29 新增 `hub_recv_timeout`（POSIX/Windows 都用 `select` 等可读，超时回 -1），`hub_dns` 的 UDP 收包改为 2 秒超时，不再无限阻塞。默认读 `/etc/resolv.conf` 第一个 nameserver，读不到回退 `8.8.8.8`。
2. **已接线：`hub_bzip2_enc`**（2026-12-29）。`hub_bzip2.bs` import 同域编码腿，调用方只 import `hub_bzip2.bs` 即可同时拿到 `hub_bzip2_encode`/`hub_bzip2_decode`；测试 `bzip2_roundtrip` 已改为只 import 本模块。
3. **已接线：`ttml` / `ass`**（2026-12-29）。`subtitle.bs` 新增 `ttml_doc_decode/encode`、`ass_doc_decode/encode`（DOC↔HubSubtitle，µs 精度），`doc_pipe` 的 `G_DOC_OPS` 增加两行；`ttml`/`ass` 从 test-only 转 used。金标 `render_doc_matrix`（ok=52/empty=5）与 `doc_route_safety`（ok=57）已同步。
4. **已归档 4 个真孤儿**（880 行，2026-12-29）：`hub_protocol`、`hub_result_set`、`hub_scraper`、`hub_random` → `attic/`。
   - 连带：`hub_result_set` 是 `hub_array` 唯一的生产 importer；归档后 `hub_array` 从 used 转 test-only（L2 容器，保留预览）。
   - `hub_scraper`/`hub_protocol`/`hub_random` 没有连带。

## 4. 不建议现在做的

- **L3 框架 7 件**：command/config/event/pipeline/rpc/scheduler/statemachine 是设计存档，接线成本高；先保留预览，等真实消费者。
- **ai-ml 7 件 / data codec 13 件**：没有生产需求；接线要先有 data pipe / ML runtime 的产品场景。
- **L1/L2 通用容器 7 件 + hub_array**：测试完整但生产无需求；删了会失去「库预览」，建议保留。

## 5. 复算

```bash
python3 tests/tools/hub_audit.py --json /tmp/hub.json
python3 - <<'PY'
import json,collections
d=json.load(open("/tmp/hub.json"))
print(collections.Counter(m["reach"] for m in d["modules"]))
PY
```
