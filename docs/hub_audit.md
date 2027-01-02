# Hub 库分层与逐模块审计（2026-12-29）

> 范围：`core.bs` + `L1-base` / `L2-structure` / `L3-interaction` / `L4-domain` / `L5-pipe` / `L6-app`，共 **406 个 `.bs`、265,217 行、9,737 个顶层 `fn`**。
> 目的：回答三个问题 —— ① 分层架构是否合理；② 模块之间重复多少、通用性如何；③ 完整度与风格差在哪。
> 复算：`python3 tests/tools/hub_audit.py`（摘要）、`--modules docs/hub_audit_modules.md`（411 行逐模块表）、`--json`（机器可读）。
> 2026-12-30 增量：新增 `L4-domain/gis/hub_geo.bs`（944 行 / 88 函数）与 `L4-domain/codec/document/geojson.bs`（311 行 / 21 函数）；另加 `L6-app/agent/mcp/gismcp.bs`（56 行）、`gismcp_lib.bs`（1931 行 / 64 函数）与 `L4-domain/gis/hub_route.bs`（319 行 / 14 函数）；另把 `hub_binary.bs` / `hub_elf.bs` / `hub_pe.bs` 扩到 645 / 840 / 825 行（ELF 动态依赖/note/符号三格，PE 数据目录/资源/重定位/debug/PDB）。前两只被 `doc_pipe` 生产可达，后三只构成 MCP 入口/实现与路径规划；模块 382→387、行数 235,317→239,416、函数 8,915→9,119。再叠加 `L6-app/agent/mcp/binmcp.bs`（56 行）与 `binmcp_lib.bs`（616 行 / 20 函数）后：模块 389、行数 240,115、函数 9,144；binmcp 复用 `mcp_common` 的信封/推送原语，不新增结构重复簇。再加 `L6-app/sfx/` 两只（`sfx_stub`/`sfx_pack`，411 行 / 13 函数）、`L4-domain/binary/hub_sfx.bs`（尾部格式与识别）、`hub_file_write_all` 与 `hub_binary_sfx_probe` 后：模块 392、行数 240,735、函数 9,170。再加 `L6-app/agent/mcp/docmcp.bs`（55 行 / 1 函数）与 `docmcp_lib.bs`（617 行 / 14 函数），并把 MCP 错误回执/资源回执/请求句柄收进 `mcp_common` 后：模块 394、行数 241,421、函数 9,188；再加 `L4-domain/cad/hub_step21.bs`（824 行 / 33 函数，Phase 0 解析器）后：模块 395、行数 242,221、函数 9,220；再加 `L4-domain/cad/hub_step_query.bs`（138 行 / 5 函数）、`L6-app/agent/mcp/stepmcp.bs`（55 行 / 1 函数）与 `stepmcp_lib.bs`（578 行 / 12 函数）后，再加 `L4-domain/cad/hub_step_mesh.bs`（7,434 行 / 115 函数，表面感知三角化含 FACE/POLY_LOOP + ELLIPSE 边 + B-spline 多边界孔洞（含整圆/整椭圆 pcurve）+ 线性拉伸面 + B-spline 无 pcurve 投影/条带/球冠回退 + 曲率细分 + 装配关系变换（关系 + MAPPED_ITEM 实例化）+ 网格水密/连通分量/退化/翻向/自交粗略检查 + 变换/挤出/旋转 + 质心/惯性/主惯性矩 + 逐分量统计 + 顶点焊接/缝合 + 双缝线 pcurve/高密度修剪环）与 `L4-domain/cad/hub_step_view.bs`（395 行 / 6 函数，PNG 渲染（含 yaw/pitch/zoom 相机视角）+ STL/OBJ/GLB/STEP 导出）并扩 `stepmcp` `tessellate`/`measure`/`render`/`export`/`tree`/`validate`（`hub_step_query.bs` 扩到 1,781 行 / 52 函数（含单位换算、HEADER/颜色、B-rep 索引模型与解析质量属性），`stepmcp_lib.bs` 2,153 行 / 27 函数，新增 `offset`/`shell`/`repair` 工具与 boolean 第三操作数，新增 `hub_step_boolean.bs`（1,093 行 / 31 函数，BSP CSG 布尔），含 `transform`/`extrude`/`revolve` 工具、STEP 导出（含 `weld`）、质心/惯性/尺寸输出、`measure parts` 逐分量统计与 `render` 相机视角）：模块 404、行数 259,591、函数 9,578；新增 `hub_step_feature.bs`（835 行 / 35 函数，特征树+布尔特征+可编辑 STEP 自定义实体）与 `gbcadmcp.bs`/`gbcadmcp_lib.bs`（55+1,230 行 / 1+48 函数，JSON 特征树 build/boolean/render/export 闭环 MCP），`hub_step_boolean.bs` 扩到 1,337 行 / 34 函数（含轴对齐盒圆角）（含 `hub_ir` 追加尾指针 + 顺序子遍历，支撑 10 万+ 实体大 STEP），`cad` 查询层只留被 stepmcp 用到的接口，解析器/查询/网格层经 stepmcp 转 used，test-only 58。下文分表保留 2026-12-29 基线读数，逐模块附录已重生成。
> 2026-12-31 退役独立 `stepmcp.bs` / `sdfmcp.bs` 入口（只保留 `stepmcp_lib.bs` / `sdfmcp_lib.bs` 共享库供 `gbcadmcp` 复用），并纳入统一路由 `caduni_lib.bs`、统一场景 `hub_scene.bs` 与 GB/T DXF `hub_cad_dxf.bs`：模块 406、行数 265,217、函数 9,737；精确重复簇 5、结构重复簇 220、近重复 9、6 行块 202；orphan 0，头注/评分 100%。`hub_audit.py` 的 entry 识别已覆盖 `gbcadmcp.bs`。
> 口径：模块 = 一个 `.bs`；函数 = 顶层 `fn`（`extern fn` 不计）；可达性 = 生产 `.bs` 的 import 图（入口件单列）；重复 = 归一化 token 指纹 + 5-gram Jaccard + 6 行窗口；零引用 = 全仓标识符计数减定义数。**词法近似，不替代语义分析**。

---

## 0. 一句话结论

**hub 库不是"一个分层库"，而是"一个薄底座 + 一个巨型域集群 + 一个巨型应用层"；层间 DAG 是干净的，L4 内部的生产子域环已在 2026-12-29 断掉，但 L3 基本是死框架，58 个模块只有测试没有生产消费者，另有 1 个未接线草稿（4 个真孤儿已归档）。**

| 维度 | 读数 | 判定 |
|---|---|---|
| H1 层间依赖 | 0 条上层→下层反向边；0 个模块级环 | ✅ |
| H2 L4 子域无环 | **已修**：`hub_imagedoc`/`hub_timeline_render`/`hub_font_color` 移到 `gui`，`tls_session_ops` 移到 `network`；全量与 used-only 子域 SCC 均为空 | ✅ |
| H3 可达性 | 317 used / 58 test-only / 24 entry / 0 orphan / 1 draft；test-only 行数见附录，draft 1,035 行 | ⚠️ |
| H4 精确重复 | 5 簇 / 10 函数 / 20 行；6 个模块涉及 | ⚠️ |
| H5 结构重复 | 217 簇 / 865 函数 / 6,471 行（getter/注册样板为主） | ⚠️ |
| H6 头注 8/8 | 400/400 = **100%** | ✅ |
| H7 `@score` | **400/400 = 100%** | ✅ |
| H8 规模 | 24 个模块 >2000 行；112 个函数 >150 行；最长 900 行 | ⚠️ |
| H9 风格 | 0 个 `@layer` 非规范；0 个文件用 `//`；5 个模块前缀族 ≥6 | ⚠️ |
| H10 零引用 | L3 **79%**、L1 32%、L2 34%、L4 15%、L6 9% | ⚠️ |

> 记分卡不是"总分"，是 10 条独立判据；✅ 2 条、❌ 1 条、⚠️ 7 条。

---

## 1. 总体规模：薄底座、巨域、巨应用

| 层 | 文件 | 行数 | 占比 | 函数 | 平均行/文件 | 最大文件 |
|---|---:|---:|---:|---:|---:|---:|
| `core.bs` | 1 | 446 | 0.2% | 4 | 446 | 446 |
| L1-base | 15 | 4,934 | 2.1% | 253 | 329 | 1,289 |
| L2-structure | 17 | 5,153 | 2.1% | 367 | 302 | 1,362 |
| L3-interaction | 10 | 1,885 | 0.8% | 125 | 188 | 361 |
| **L4-domain** | **238** | **171,717** | **66.2%** | **5,994** | **677** | **8,608** |
| L5-pipe | 6 | 5,843 | 2.4% | 259 | 974 | 2,127 |
| **L6-app** | **117** | **69,613** | **26.8%** | **2,576** | **580** | **5,665** |

- **L1–L3 合计 5.1%**，L4+L6 合计 **92.9%**。
- L4 一个域就占 66.2%；其中 `L4-domain/codec` 60,710 行，占全库 **23.4%**、占 L4 **35.4%**。
- L6 的 `agent` 60,169 行，占全库 **23.2%**。

**判断**：这不是"层与层不均衡"那么简单。L4 已经大到内部必须再分层，但它的子域之间没有清晰的分层契约（见 §3.2）。L3 只有 0.8%，却承担了"交互框架"的名字，实际基本没被生产使用（见 §3.3）。

### L4 子域

| 子域 | 文件 | 行数 | 函数 | 生产可达 | 测试专用 | 入口 | 孤儿/草稿 |
|---|---:|---:|---:|---:|---:|---:|---:|
| codec | 73 | 60,754 | 1,870 | 59 | 14 | 0 | 0 |
| gui | 16 | 19,451 | 802 | 15 | 1 | 0 | 0 |
| media | 21 | 16,712 | 721 | 20 | 1 | 0 | 0 |
| ai-ml | 17 | 13,461 | 494 | 10 | 7 | 0 | 0 |
| network | 31 | 12,505 | 476 | 22 | 8 | 0 | 0 + 1 draft |
| compiler | 8 | 10,516 | 360 | 4 | 0 | 4 | 0 |
| crypto | 35 | 10,072 | 381 | 33 | 2 | 0 | 0 |
| font | 7 | 2,975 | 141 | 7 | 0 | 0 | 0 |
| document | 5 | 2,832 | 132 | 5 | 0 | 0 | 0 |
| compression | 5 | 2,486 | 49 | 3 | 2 | 0 | 0 |
| binary | 6 | 2,933 | 88 | 6 | 0 | 0 | 0 |
| system | 6 | 1,322 | 73 | 6 | 0 | 0 | 0 |
| gis | 2 | 1,278 | 103 | 2 | 0 | 0 | 0 |
| cad | 6 | 13,051 | 280 | 6 | 0 | 0 | 0 |

### L6 子域

| 子域 | 文件 | 行数 | 函数 | 入口 | 生产可达 | 测试专用 | 孤儿 |
|---|---:|---:|---:|---:|---:|---:|---:|
| agent | 105 | 60,169 | 2,258 | 13 | 86 | 7 | 0 |
| gui | 8 | 8,456 | 287 | 4 | 4 | 0 | 0 |
| compiler | 2 | 546 | 17 | 2 | 0 | 0 | 0 |
| sfx | 2 | 442 | 14 | 2 | 0 | 0 | 0 |

---

## 2. 架构诊断

### 2.1 层间：干净

```
edges=2518  upward=0  module-SCC=0
```

- 2,518 条 import 边，**0 条上层→下层反向边**，**0 个模块级环**。
- 扇入最高：`core.bs`(352)、`hub_ptr.bs`(333)、`hub_slice.bs`(148)、`hub_header.bs`(134)、`hub_text.bs`(117)、`hub_ir.bs`(97)。
- 结论：**六层铁律在模块级是成立的**，`scan.sh` 不是摆设。

### 2.2 L4 子域：环已断（2026-12-29）

**修前**：只看生产可达模块，子域 SCC = `{L4/codec, L4/font, L4/media}`；全量（含 test-only）还会把 `crypto`、`network` 卷进来。根因是 `media`/`font` 同时扮演**类型提供方**（`HubImage`/`HubVideo`/`HubAudio`/`HubSubtitle`/`HubMesh`/`HubColor`/`HubGfx`）和**逻辑消费者**（`hub_imagedoc`/`hub_timeline_render`/字体渲染）。

**修法（已落地）**：把 3 个"逻辑消费者"从 `media`/`font` 移到 `gui`，把 `tls_session_ops` 从 `crypto` 移到 `network`：

| 原路径 | 新路径 |
|---|---|
| `L4-domain/media/hub_imagedoc.bs` | `L4-domain/gui/hub_imagedoc.bs` |
| `L4-domain/media/hub_timeline_render.bs` | `L4-domain/gui/hub_timeline_render.bs` |
| `L4-domain/font/hub_font_color.bs` | `L4-domain/gui/hub_font_color.bs` |
| `L4-domain/crypto/tls_session_ops.bs` | `L4-domain/network/tls_session_ops.bs` |

结果：`media`/`font` 不再 import `codec`；`crypto` 不再 import `network`；`gui` 成为唯一同时依赖 `codec` + `font` + `media` 的逻辑层。`python3 tests/tools/hub_audit.py` 复算：**全量与 used-only 子域 SCC 均为空**。

**仍建议（非环）**：把 `media` 的纯类型（`hub_image`/`hub_video`/`hub_audio`/`hub_subtitle`/`hub_mesh`/`hub_color`/`hub_gfx`/`hub_gpath`/`hub_shape`/`hub_mat4`）下移到 L2/L3，进一步降低 `gui` 的横向依赖；这是后续优化，不是断环的必要条件。

### 2.3 L3：死框架层

| 指标 | 读数 |
|---|---|
| 文件 / 行 / 函数 | 10 / 1,876 / 125 |
| 生产可达 | **3**（`hub_message` 12 个 importer、`hub_log` 1、`hub_queue` 1） |
| 测试专用 | 7（command/config/event/pipeline/rpc/scheduler/statemachine） |
| 孤儿 | 0（`hub_protocol` 已归档） |
| 零引用函数 | **99/125 = 79%** |
| 含 hub 规范结构参数 | **0/130** |

`hub_message` 是唯一有真实生产 import 的模块，但它 23 个函数里 **18 个零引用** —— 生产只用它的类型和少数构造/读取函数。其余 10 个模块（命令注册、事件总线、管道、协议适配、RPC、调度器、状态机）是**一套平行的框架 API，从未接进产线**。

**判断**：L3 现在不是"交互层"，是**设计存档层**。它占 0.8% 的代码，却让"六层"看起来比实际更完整。两条路：① 接线（选 1–2 个真实消费者，把 API 收敛）；② 归档到 `attic/` 或标"未落地"，别让新代码 import 它。

### 2.4 可达性：58 个模块只有测试，没有生产消费者

| 可达性 | 模块 | 行数 | 含义 |
|---|---:|---:|---|
| used | 317 | 214,734 | 至少被一个生产模块 import |
| entry | 24 | 9,804 | Makefile/MCP 主件 + 门禁/文档入口 |
| **test-only** | **58** | **18,668（7.7%）** | 只被 `tests/**/*.bs` import |
| **orphan** | **0** | **0** | 生产、测试都不 import |
| **draft** | **1** | **1,035** | 有测试/文档引用，但没有 import 者（未接线草稿） |

**已归档 4 个真孤儿（2026-12-29）**：

```
attic/L3-interaction/hub_protocol.bs               97 行
attic/L4-domain/database/hub_result_set.bs        199 行
attic/L4-domain/network/hub_scraper.bs            531 行
attic/L4-domain/system/hub_random.bs               53 行
```

> 归档后 `hub_result_set` 唯一的下游 `hub_array` 从 used 转 test-only（L2 容器，保留预览）；`hub_scraper`/`hub_protocol`/`hub_random` 没有连带。

**1 个未接线草稿**：

```
L4-domain/network/hub_ssh_proto.bs         1034 行
```

**不是孤儿的“无 import 者”**（之前会被误判）：

- `L4-domain/compiler/{lexer,parser,sema,codegen}.bs`：由 `tests/lexer_cross.sh` / `parser_cross.sh` / `sema_cross.sh` / `codegen_cross.sh` 直接 `bin/bshost <file>.bs` 当可执行件跑；
- `L6-app/agent/mcp/server_main.bs`：MCP stdio 主循环，README 有 `bin/bshost ... --run` 用法。

**test-only 的重灾区**（完整 58 个见 `docs/hub_audit_modules.md`）：

| 子域 | test-only 模块 | 行数 | 代表 |
|---|---:|---:|---|
| L4/codec | 14 | 6,659 | avro/bson/cbor/msgpack/parquet/protobuf/arrow/orc/feather（ttml/ass 已接入 doc_pipe） |
| L4/ai-ml | 7 | 3,735 | autograd、ml_train、ml_runtime、ml_data、ml_onnx、ml_convert、ml_serve |
| L4/network | 8 | 2,380 | http2、sse、jsonrpc、ssh_auth/cipher/hostkey/kex、tls_session_ops |
| L4/compression | 2 | 631 | gzip、lz4_frame（bzip2_enc 已并入 hub_bzip2） |
| L4/crypto | 2 | 268 | tls13_clientauth、tls13_ticket |
| L4/media | 1 | 135 | hub_scene2d |
| L4/gui | 1 | 87 | gui_doc_view |
| L3 | 7 | 1,241 | command/config/event/pipeline/rpc/scheduler/statemachine |
| L2 | 7 | 1,072 | deque/heap/list/set/stack/tree + hub_array |
| L1 | 1 | 215 | handle |
| L5 | 1 | 1,227 | net_pipe |
| L6/agent | 7 | 1,018 | tool_package_*、hub_plugin_*、backup_enc、acp_peer |

> 59 条逐模块处置建议（归档 / 保留草稿 / 接线候选 / 保留预览）见 [`docs/hub_reachability.md`](hub_reachability.md)。

> **"test-only" 不等于"没测试"**：它们有金标、有回归，很多还测得很细。它只说明**产品二进制不会走到它们**。按 `hub-mount.md` 的"L4 新域仅当 ≥2 个 L5/L6 消费者"，这 35 个 L4 test-only 模块**按现行准入规则都不合格** —— 它们不是 L4 域，是"带测试的样例/预览"。

### 2.5 规模：24 个模块 >2000 行，最长函数 900 行

| 模块 | 行 | 函数 | 最长函数 | 备注 |
|---|---:|---:|---:|---|
| `L4-domain/cad/hub_sdf.bs` | 8,607 | 339 | 428 | 单文件 SDF 全栈 |
| `L4-domain/codec/image/jpeg.bs` | 6,994 | 117 | **753** | 基线+渐进+算术编码 |
| `L6-app/agent/mcp/sdfmcp_lib.bs` | 5,830 | 202 | 356 | MCP 大库 |
| `L4-domain/codec/document/pdf.bs` | 5,785 | 161 | 388 | PDF 全栈 |
| `L6-app/agent/mcp/audiomcp_lib.bs` | 5,273 | 196 | 194 | MCP 大库 |
| `L4-domain/compiler/semacore.bs` | 4,449 | 126 | **900** | 语义检查单函数 |
| `L4-domain/codec/document/office_formats.bs` | 4,045 | 114 | 220 | OOXML 全族 |
| `L4-domain/gui/gui_surface.bs` | 4,037 | 130 | 183 | 表面/裁剪 |
| `L4-domain/codec/document/dxf.bs` | 3,743 | 151 | 129 | DXF 全栈 |
| `L4-domain/gui/hub_imagedoc.bs` | 3,315 | 183 | 162 | 图像文档 |

函数长度分布：中位数 **12**，p90 **48**，p99 **160**，max **900**；>50 行 856 个，>100 行 243 个，>150 行 112 个，>300 行 26 个，>500 行 7 个。

---

## 3. 重复性审计

> 结构重复的类别/Top 20/处置建议见 [`docs/hub_structural_dupes.md`](hub_structural_dupes.md)。

### 3.1 精确重复（归一化 token 全等）

```
5 簇 / 10 个函数 / 20 行（保留一份可省）
6 个模块至少涉及 1 个精确重复函数
```

按层对分布：L4-L4 10。

| 重复簇 | 函数数 | 单份行数 | 涉及模块 |
|---|---:|---:|---|
| `*_attr`（HTML 属性查找） | 4 | **68** | epub / html / odf_formats / office_formats |
| `*_line_has` | 6 | 11 | audit / fix_ledger / hub_plugin_registry / journal / tool_package_canary / tool_package_registry |
| `*_puts`（写字节） | 6 | 10–12 | parquet / svg / toml / xml / yaml / hub_http（已并入 `hub_slice_puts`） |
| `*_wbytes` | 5 | — | avro / cbor / msgpack / parquet / protobuf |
| `*_or_empty` | 4 | — | agent_host / llm_provider / rpc_frame / session |
| `*_errln` | 4 | — | bs_agent / bs_host / bs_lsp / bs_client |
| `*_field` | 4 | 3 | audiomcp_lib / imagemcp_lib / sdfmcp_lib / videomcp_core |
| `*_u8` / `*_ws` | 3 / 3 | — | mesh_formats / pdf / mermaid / ttml |
| `*_col_name` | 2 | 22 | odf_formats / office_formats |

> 2026-12-30：L6 的 9 个 `*_push` / 8 个 `*_finish` 局部包装已并入 `hub_slice_puts` / `hub_slice_finish`；上表 `*_push` 行随之移除。
>
> 2026-12-30：MCP 三套的 `code_name`/`code_hint` 收口为 `mcp_code_name(domain,c)` / `mcp_code_hint(domain,c)`（0=audio, 1=image, 2=sdf；文案按域保留）。
>
> 2026-12-30：`elf_section_ptr`/`pe_section_ptr` 收口为 `hub_binary_section_ptr`。
>
> 2026-12-30：`lsp_write_frame`/`bh_write_frame` 收口为 `compile_pipe_write_frame`；`mv_block`/`tf_doc_block` 收口为 `hub_ir_add_block_borrow`。
>
> 2026-12-30：mkv/mp4 `w16be` → `ptr_write_u16be_at`；ico/tiff `w16le` → `hub_slice_w16le`；anim_gif/apng `put` → `ptr_write_i32_at`；dxf/trust 空白判断 → `hub_text_is_space`。
>
> 2026-12-30：`avi_i32le`/`mp4_i32le` 收口为 `ptr_read_i32le`；`mem_int_of`/`sess_int_of` 收口为 `tool_ir_map_int`；`__llm_put_text`/`__img_put_text` 收口为 `hub_ir_map_set_text`；`m_get_int`/`rdp_mm_int` 收口为 `hub_ir_map_int`。
>
> 2026-12-30：`c_key_str`/`mp_key_str` 收口为 `hub_ir_key_text`；odf/office 的 block type/level 收口为 `hub_doc_ir_block_type`/`_level`。
>
> 2026-12-30：`a2_strlen`/`f2b_strlen` 收口为 `hub_text_strlen0`；`_ffr_u8`/`gfx_clamp255` 收口为 `hub_math_clamp_u8`。
>
> 2026-12-30：`avi_free_encoded`/`mp4_free_frames` 收口为 `hub_slice_free_array`；`rv_esc`/`od_puts_esc` 收口为 `ox_puts_esc`；`rs_indent`/`y_ws` 收口为 `hub_slice_spaces`。
>
> 2026-12-30：`mem_text_of`/`sess_text_of` 收口为 `tool_ir_map_text_dup`。
>
> 2026-12-30：dxf/mermaid/doc_normalize 的 `*_set*` 收口为 `hub_ir_map_set*`；llm/image_gen 的 `*_put_int` 收口为 `hub_ir_map_set_int`。
>
> 2026-12-30：`od_pt`/`of_put_pt` 收口为 `dv_put_pt`；avi/mkv/mp4 的 `cset/csetp` 内联为 `ptr_write_i32/ptr_write_ptr`。
>
> 2026-12-30：`lw_add_block`/`rtf_add_block` 收口为 `hub_ir_add_block`；`lw_puts`/`r_puts` 并入 `hub_slice_puts`。
>
> 2026-12-30：`dx_get_text`/`m_get_text`/`rdp_mm_text` 收口为 `hub_ir_map_text_or_empty`。
>
> 2026-12-30：MCP 的 `ps/pi/pid/result/err/tool_text/tool_image` 全部并入 `mcp_common`；`svgc/x_find_child` 与 `svgc/x_put_child` 收口为 `hub_ir_find_child` / `hub_ir_put_child`。
>
> 2026-12-30：`md_find_ch`/`rdp_find_ch` 收口为 `hub_text_find_ch`；`ml_strlen`/`ml_rt_strlen` 收口为 `hub_text_strlen0`。
>
> 2026-12-30：MCP 的 `progress` 也收口为 `mcp_progress`（三份同形，参数化 PROG_ON/A/H）。
>
> 2026-12-30：`dn_scalar_text`/`rdp_gen_scalar_copy` 收口为 `hub_ir_scalar_text`（精确簇 -1）。
>
> 2026-12-30：`pdf_find`/`web_find` 收口为 `hub_text_find_in`（精确簇 -1）。
>
> 2026-12-30：GUI 交付件的 `cl_layout`/`dm_layout` 收口为 `gui_win_layout`，`bc_pngsave`/`dm_pngsave` 收口为 `gui_win_png_save`（L6 精确簇 -2、6 行块 189→179）。
>
> 2026-12-30：`dxf_lower`/`html_lc`/`host_lc` 收口为 `hub_text_lower_c`；`l_indent`/`r_indent` 收口为 `hub_text_indent_len`。
>
> 2026-12-30：`gi_select_options`/`gi_select_children_n` 收口为 `widget_child_count`；`tr_ends`/`ckb_suffix` 收口为 `hub_text_ends_with`。
>
> 2026-12-30：`tm_puts`/`rp_puts`/`dl_put`/`dv_sput` 也并入 `hub_slice_puts`（pdf 的 101 处 `dv_sput` 同步改名）。
>
> 2026-12-30：`t13c_read_full` / `tls_read_exact` 收口为 `hub_fd_recv_full`，`hub_tcp_recv_full` 改为薄包装。
>
> 2026-12-30：`hp_text`/`nq_text`/`tp_text` 与 `ag/bh/ls_cfg_str` 收口为 `hub_ir_map_text`；`ag/bh/ls_cfg_int` 收口为 `hub_ir_map_int`。
>
> 2026-12-30：LSP 与 bs_host 的 Content-Length 帧头解析（`lp_read_int`/`bh_read_int`、`lp_cl_off`/`bh_cl_prefix`）收口为 `hub_text_int_at` / `hub_text_prefix_ci`。
>
> 2026-12-30：`j5_hex`/`pdf_hexval`/`r_hexval` 收口为 `hub_text_hexval`；`ox_put_utf8`/`pdf_write_utf8` 收口为 `hub_text_put_utf8`。
>
> 2026-12-30：AVI/MKV/MP4 的 `*_i16le` / `*_i24le` 六份收口为 `ptr_read_i16le` / `ptr_read_i24le`。
>
> 2026-12-30：`yes_bytes`/`pb_prefix` 收口为 `hub_text_mem_eq`；`bmp/ico/tiff` 的 `*_wu32le` 收口为 `hub_slice_wu32le`。
>
> 2026-12-30：`proc_tmpdir` 并入 `hub_path_tmpdir`；`__hub_text_hexval` 公开为 `hub_text_hexval`，`semacore.sm_dig` / `hub_x509.x509_hexv` 改用同一份。
>
> 同日：文档编解码器的 14 个 `*_put(s)`（dxf/doc_normalize/renderdocpipe/md_variants/ooxml/text_formats/web_formats/calendar_vcard/feed/roff/latex/markdown/rst）也并入 `hub_slice_puts`。

`*_clamp` 的 9 份已抽到 `L1-base/hub_math.bs`（2026-12-29），精确簇 92→91。

最典型的是 `html_attr`：**67 行 ×4 份**（epub/html/odf/office），逐字节同构。它做的事就是"在 `[start,end)` 里找 `name=`，跳过空白，处理单/双引号，返回新分配的值"。这应该是 L1/L2 的一个 `hub_attr_find(src,start,end,name)`，四处各留一行调用。

### 3.2 结构重复（标识符归一化后全等）

```
217 簇 / 862 个函数 / 6,459 行
```

结构重复的主流不是"复制粘贴业务逻辑"，而是三类**样板**：

1. **getter/setter**：`return ptr_read_i32(ptr_add(h, N))` 换偏移；
2. **注册函数**：`xxx_codec()` 返回一个 `Codec { name, decode, encode }`；
3. **行/字段读取**：`ir_map_find(a, h, key)` 的 3 行包装。

这些不一定都该消（访问器的显式偏移是规范要求；注册表需要具名函数），但 **6,459 行**说明"同一形状手写 N 遍"是常态。可收敛的方向：
- 访问器：用 `hub_ir_int_at(model, h, offset)` + 一个偏移表，替代 100+ 个同形 getter；
- 注册：用 `Codec { ... }` 的静态表 + 一个 `codec_row(name)`，替代 70+ 个 `xxx_codec()`；
- 字段：用 `hub_ir_map_get(a,h,key)` 直接调用，删掉 `aum_field` 这类 3 行包装。

### 3.3 近重复（5-gram Jaccard ≥ 0.70）

```
9 对
```

| J | 两侧 | 规模（token） |
|---:|---|---|
| 1.00 | `parsercore.kwident` ↔ `hub_document.doc_block_two_part` | 60 / 20（小函数巧合） |
| 0.87 | `mkv.mkv_is_level1` ↔ `hub_sdf.__sdf_is_group` | 47 / 36 |
| 0.83 | `hub_text.hub_text_isalpha` ↔ `hub_bpe.bpe_alpha` | 20 / 20 |
| 0.82 | `gui_widget.widget_kind_is_container` ↔ `orchestrator.orch_no_answer` | 41 / 33 |

最值得处理的是 `aum_code_hint` / `sdfm_code_hint`：**近 300 token 的错误码→提示文案映射，两份几乎一样**。应该抽成一张 `MCP_CODE_HINT` 表 + 一个 `mcp_code_hint(code)`，两个 MCP 库共用。

### 3.4 6 行块重复

```
204 个跨文件块（6 行窗口）
```

高频块不是 import，而是：

- `store/account` 路径拼接（7 个文件）：`return 0 as Ptr` + `hub_format("%s/%s", store, account)`；
- 行读取循环（6 个文件）：`slice_create(1, 1024)` + `when line == 0 ...`；
- `GuiFrame` 初始化（4 个文件）：`ptr_calloc(1, sizeof(GuiFrame))` + `hub_header_create(HUB_GUI_FRAME, ...)`；
- IR pair 遍历（4 个文件）：`ir_child_at` + `IR_KIND_PAIR`。

这些是"同一个样板抄了 4–7 遍"，比单函数重复更难发现，因为每个函数名不同。

---

## 4. 完整度与风格

### 4.1 头注：100%

按**8 个必需字段**逐个查：**400/400 = 100%**。旧读数 94.5% 偏高，因为它数的是"任意 8 个 `@` 字段"，`@support` 可以顶替一个必需字段。

- **没有模块缺字段**：19 个缺 `usage`/`complexity`/`ai_keywords`/`related` 的模块已全部补齐（2026-12-30）。
- `@score` 的 `doc` 维因此全部为 4。

### 4.2 `@score`：100%

| 层 | 已评分 / 总数 |
|---|---:|
| core | 1/1 |
| L1 | 15/15 |
| L2 | 17/17 |
| L3 | 10/10 |
| L4 | 236/236 |
| L5 | 6/6 |
| L6 | 115/115 |
| **合计** | **400/400 = 100%** |

分布（2026-12-30 批量初始化 + 头注/专属案修正 + 59 个 perf 基准 + GIS/MCP 五只）：**S 15、A 342、B 43、C 0、D 0**，S/A = **89.3%**。
四维分布：`doc` 4/3/2/0 = 400/0/0/0；`fn` 4/3/2 = 355/37/8；`perf` 3/2 = 59/341；`test` 4/3/2/0 = 60/122/180/38。

初始分是 `module_score.py` 的复算值（`doc` 头注字段、`test` 测试引用、`perf` 基准/`@complexity`），不是质量结论；`perf` 仍缺按模块基准，`fn` 仍需人工复核。

### 4.3 零引用：L3 79%

| 层 | 零引用 / 函数 | 比例 |
|---|---:|---:|
| core | 2/4 | 50% |
| L1 | 80/253 | 31.6% |
| L2 | 122/363 | 33.6% |
| **L3** | **99/125** | **79.2%** |
| L4 | 863/5,994 | 14.4% |
| L5 | 21/259 | 8.1% |
| L6 | 234/2,576 | 9.1% |

零引用不等于该删（可能是待接线 API），但 **L3 的 79%** 和 **L1/L2 的 35%** 说明"库先行、消费者后补"的缺口很大。L4 的 15% 主要是大模块里的导出读口；L6 的 9% 主要是 MCP/工具注册。

### 4.4 命名与前缀：同一概念多套写法

- **前缀族碎片化**（同模块内 ≥6 个不同前缀）：
  - `parsercore.bs`：**21 族**，`tk/parse/nd/cur/tp/lex/...`；
  - `lexcore.bs`：**13 族**，`ls/is/buf/lex/read/tok/...`；
  - `hub_jinja.bs`：11 族，`jv/je/jt/jreg/jj/scope/...`；
  - `odf_formats.bs`：9 族（od/odt/ods/odp/odg/fodt...，多格式可解释）；
  - `text_formats.bs`：7 族（tf/txt/tsv/ndjson/jsonl/env...，多格式可解释）。
- **L2 容器前缀不统一**：`hub_list_*` / `hub_set_*` / `hub_stack_*` / `hub_tree_*`，但 `deque_*`、`heap_*` 没有 `hub_`。本轮**不改名**（会与 `hub_heap_alloc/dup/free` 分配器撞名、并波及 49 处调用）；改为在 `hub_heap.bs` 头注明确区分两套 API，并修正 `@usage` 里误写的 `hub_heap_create`/`hub_deque_create`。
- **L4/system 前缀不统一**：`hub_thread.bs` 用 `cond_/mutex_/thread_`，`hub_process.bs` 用 `proc_/subproc_`，`hub_random.bs` 用 `random_*`，`hub_file.bs` 用 `hub_*`。
- **`@layer` 已统一**（2026-12-30）：84 个模块改为 `L4-domain/<sub>` / `L5-pipe` / `L6-app/<sub>`；非规范 0 个。

### 4.5 注释与格式

- **`//` 注释已清零**（2026-12-30）：`hub_ssh_auth.bs`（18 行）与 `hub_ssh_cipher.bs`（17 行）全部改为 `#`。
- **TODO/FIXME/未实现/待实现/stub**：14 处 / 7 模块；`net_pipe`(5)、`gui_widget`(3)、`parsercore`(2)，`jpeg`/`render_pipe`/`server_lib`/`hub_ssh_proto` 各 1。多为边界说明（如“未实现阶段返回错误码”）或草稿，不是待办队列。
- **占位/设计存档**：85 处 / 35 模块，均为有意标注（占位字形、占位文本、设计存档），不计入待办。
- **长行 >120**：1,594 行，分布在 262 个文件（68% 的文件至少有一行）。规范没有硬上限，但和"一行一条表达式"的初衷有张力。
- **制表符**：0（好）。
- **行尾空白**：16 行，11 个文件（轻微）。

---

## 5. 逐层结论

### core.bs（1 / 426 / 4）

类型段位与全局常量的唯一真相。0 头注问题、0 重复。**问题**：2/4 函数零引用（多为类型查询）；`HUB_GUI_EVENTQ` 已显式标"未落地"，`HUB_SSH_CRYPTO` 由 `hub_ssh_proto` 草稿承载（D6 ✅）。**判定**：✅ 稳定。

### L1-base（15 / 4,932 / 253）

指针、头、文本、CRC/压缩底座 + `hub_math`（clamp）。头注 15/15，15 个 `@score`。**问题**：
- 80/236（34%）零引用；
- `hub_handle.bs` 只被测试 import（214 行，12 函数）；
- 140/236（59%）函数签名含裸 `Ptr`，hub 结构只有 26；
- `hub_heap` 容器与 `hub_heap_alloc` 分配器同名。

**判定**：⚠️ 底座可用，但"库先行"痕迹明显；裸 Ptr 比例高是历史成本。

### L2-structure（17 / 5,091 / 363）

切片、IR、Map/Array/Text/Fmt。头注 17/17，17 个 `@score`。**问题**：
- 122/345（35%）零引用；
- **6 个容器只被测试 import**：`deque`(101)、`heap`(111)、`list`(290)、`set`(113)、`stack`(68)、`tree`(205)，合计 888 行；
- 221/345（64%）裸 `Ptr`，hub 结构 164（`HubSlice`/`HubIrModel` 是主力）；
- 容器前缀不统一（见 §4.4）。

**判定**：⚠️ 核心结构（slice/ir/map/array/text）是生产主力；7 个通用容器（含 `hub_array`）是"完整但未接线"的平行 API，需要"接线或归档"的决定。

### L3-interaction（10 / 1,876 / 125）

**判定**：❌ 最弱的一层。79% 零引用、0 个 hub 结构参数、7 个 test-only + 0 个 orphan（`hub_protocol` 已归档）；只有 `hub_message` 有真实生产 import，`hub_log`/`hub_queue` 各 1 个。**建议**：把 L3 缩成 `hub_message` + `hub_log` + `hub_queue` 三个真在用的模块，其余归档或标"未落地"；不要把新代码再挂到 command/event/pipeline/rpc/scheduler/statemachine 上。

### L4-domain（230 / 156,169 / 5,646）

**判定**：⚠️ 体量最大、问题最集中。
- 子域环已断（§2.2）；
- 36 个 test-only（13,972 行）+ 0 个 orphan + 1 个 draft（1,034 行）；4 个真孤儿已归档；
- 头注 230/230（100%），230 个 `@score`；
- 838/5,598（15%）零引用；4,206/5,598（75%）裸 `Ptr`；
- 24 个 >2000 行模块里 13 个在 L4；最长函数 900 行（`semacore`）。

**按子域**：
- `codec`：最大（61k），文档/图像/视频三支是生产主力；codec 共 **16 个 test-only**，其中 data 族 13 个（avro/bson/cbor/msgpack/parquet/protobuf/arrow×3/orc/feather/proto_schema/table_csv），另有 `ttml`/`ass`/`qr_render`；`doc_pipe` 不 import 它们，`codec_register` 也没有为它们注册；重复热点（attr/puts/wbytes/col_name）。
- `media`：纯类型/几何/处理层（`hub_sdf` 8,607 行是最大单文件）；`hub_imagedoc`/`hub_timeline_render` 已移到 `gui`，media 不再 import codec/font。
- `gui`：生产主力（15/16 used），`gui_surface` 4,037 行、`hub_imagedoc` 3,315 行；`gui_doc_view` test-only。
- `ai-ml`：**7/17 test-only**（autograd/ml_train/ml_runtime/ml_data/ml_onnx/ml_convert/ml_serve），整个 ML 层没有生产消费者。
- `network`：22 used、8 test-only（http2/sse/jsonrpc/ssh_*/tls_session_ops）、1 draft（ssh_proto）；`hub_dns` 已由 `net_common` 接线（系统 resolver 失败时兜底；UDP 收包 2 秒超时；server 读 `/etc/resolv.conf` 第一个 nameserver，读不到回退 8.8.8.8）；`hub_scraper` 已归档。
- `compiler`：4 used（semacore/codegencore/parsercore/lexcore），4 个门禁入口（lexer/parser/sema/codegen，由 `*_cross.sh` 直接跑，不是 orphan）；`semacore` 900 行函数。
- `crypto`：33 used、2 test-only（tls13_clientauth/tls13_ticket）；`tls_session_ops` 已移到 network。
- `font`：7/7 used；`hub_font_color` 已移到 gui，font 不再 import codec。
- `document`：5/5 used，是 codec 的类型提供方（lateral dependency）。
- `compression`：3 used、2 test-only（gzip/lz4_frame）；`hub_bzip2_enc` 已并入 `hub_bzip2`（import 后 encode/decode 同域导出）。
- `binary`：4 used、1 test-only（`hub_binfmt`）。
- `system`：6 used；`hub_random` 已归档。
- `database`：`hub_result_set` 已归档；当前无承载者。

### L5-pipe（6 / 5,840 / 259）

**判定**：⚠️ 小而被广泛使用，但"裸指针 + 单文件大管道"。
- 5/6 used；`net_pipe` test-only（1,226 行，74 函数）；
- 240/267（90%）函数签名含裸 `Ptr`，hub 结构只有 16；
- `renderdocpipe` 2,180 行、`doc_pipe` 56 格式表；`@layer` 已统一为 `L5-pipe`；
- 1 个头注缺 `ai_keywords`（`renderdocpipe`）。

### L6-app（115 / 67,465 / 2,520）

**判定**：⚠️ 应用层，生产主力，但 MCP 三件套重复严重。
- 88 used、20 entry、7 test-only、0 orphan；
- 头注 115/115（100%），115 个 `@score`；
- 234/2,520（9.3%）零引用；2,127/2,520（84%）裸 `Ptr`；
- `agent` 54k 行，MCP 库（`sdfmcp_lib` 5,732、`audiomcp_lib` 5,157、`imagemcp_lib` 3,001）已把 push/result/err/tool_text/tool_image/hash/code_name/code_hint 收进 `mcp_common.bs`；剩余请求构造仍各自一份；
- `agent_host.bs` 3,094 行、114 函数，12 个零引用。

---

## 6. 修复优先级

### P0（架构性，先做）

1. ~~**断 L4 三环**~~：**已修**（`hub_imagedoc`/`hub_timeline_render`/`hub_font_color` → gui，`tls_session_ops` → network；全量/used-only SCC 均为空）。
2. ~~**处置 4 个 orphan + 1 个 draft + 62 个 test-only**~~：**4 个真孤儿已归档**（880 行，2026-12-29）；剩余 62 个 test-only + 1 个 draft 按 [`docs/hub_reachability.md`](hub_reachability.md) 逐条处置（接线 / 降级 / 保留预览）。`hub_ssh_proto`(1,034) 保留草稿；`lexer/parser/sema/codegen` 是 `*_cross.sh` 的门禁入口，**不要归档**。
3. ~~**补 3 个无头注模块**~~：**已做（2026-12-30）**：`hub_orc`/`hub_ssh_auth`/`hub_ssh_cipher` 已补；19 个缺字段模块全部补齐，头注 382/382 = 100%（2026-12-30 新增 GIS/MCP 五只后 387/387；再加 binmcp 后 389/389；再加 sfx 三只后 392/392；再加 docmcp 两只后 394/394；再加 cad 解析器后 395/395；再加 cad 查询层 + stepmcp 三只后 398/398；再加 cad 网格层后 399/399；再加 cad 视图/导出层后 400/400）。

### P1（通用化，收益大）

4. **抽公共原语**（每项都能从 2–9 份变 1 份）：
   - `clamp`（9 份）→ L1 `hub_math_clamp`；
   - `puts`/`wbytes`（6/5 份）→ L2 `HubSlice` 追加/写字节；
   - `line_has`（6 份）→ L1 `hub_text_line_has`；
   - `or_empty`（4 份）→ L1 `hub_text_or_empty`；
   - `errln`（4 份）→ L6 `hub_errln`；
   - `field`（4 份）→ `ir_map_find` 直接调用；
   - `attr`（4 份，68 行）→ L1/L2 `hub_attr_find`；
   - `col_name`（2 份，22 行）→ codec 公共表；
   - `aum_code_hint`/`sdfm_code_hint`（≈300 token ×2）→ 一张 `MCP_CODE_HINT` 表。
5. **合并 MCP 三件套的公共层**：`field/finish/push/code_hint/row_*` 抽到 `mcp_common.bs`；三件套只留格式相关部分。
6. **拆 god modules**：`hub_sdf`(8,613)、`jpeg`(6,994)、`semacore`(4,449)、`pdf`(5,785)、`sdfmcp_lib`(5,830)、`audiomcp_lib`(5,287)。先拆"访问器/注册/错误码"这类可机械分离的部分，不动算法主体。
7. ~~**`@score` 批量落盘**~~：**已做（2026-12-30）**：`module_score.py --init` 给 371 个未评分模块落复算值，覆盖 382/382（新增 GIS/MCP 五只后 387/387；再加 binmcp 后 389/389；再加 sfx 三只后 392/392；再加 docmcp 两只后 394/394；再加 cad 解析器后 395/395；再加 cad 查询层 + stepmcp 三只后 398/398；再加 cad 网格层后 399/399；再加 cad 视图/导出层后 400/400）；`--check` 改为 100% 覆盖基线。下一步是 `perf` 分层（按模块补 bench + 上限），以及人工复核 `fn`。

### P2（风格与账本）

8. **风格统一**：~~`//`→`#`（2 文件 35 行）~~ 已做；~~`@layer` 统一（67 个）~~ 已做；`deque_*`/`heap_*` 原名保留、`hub_heap` 头注已区分分配器；剩余：无（TODO 已分类）。
9. **TODO 分类**：~~99 处 / 40 模块~~ 已分类：实际 TODO 14 处 / 7 模块，占位/设计存档 85 处 / 35 模块；剩余只有 `hub_ssh_proto` 草稿需要接线或归档。
10. ~~**加 `hub_audit` 门禁**~~：**已加**（`tests/hub_audit_gate.sh`，2026-12-29）：子域 SCC 空、反向边 0、orphan 0、test-only ≤59、头注 ≥356、@score 100%、精确/结构重复 ≤92/292、近重复 ≤15、块 ≤200（line_has 与 L6 push/finish 合并后调用点同构 +2）；只许变好。

---

## 7. 复算

```bash
bash tests/hub_audit_gate.sh                      # 基线门禁（只许变好）
python3 tests/tools/hub_audit.py                  # 摘要（层/子域/可达/重复/风格）
python3 tests/tools/hub_audit.py --json /tmp/hub.json
python3 tests/tools/hub_audit.py --modules docs/hub_audit_modules.md
python3 tests/tools/module_score.py --report      # @score 覆盖率
python3 tests/tools/l46_idle.py --report          # L4–L6 零引用
bash tests/scan.sh                                # 层间依赖铁律
```

> 逐模块 411 行见 [`docs/hub_audit_modules.md`](hub_audit_modules.md)。
> 本文件是 `docs/audit_target.md` D 面的展开；D 面的 5/8 是高层指标，本文的 H1–H10 是逐模块读数。

---

> AI 生成 · 读数可用 `tests/tools/hub_audit.py` 复算
