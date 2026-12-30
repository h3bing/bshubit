# Hub 结构重复清单（2026-12-30）

> 依据：`docs/hub_audit.md` §3.2 的 276 个结构重复簇（标识符归一化后 token 全等）。
> 目的：把"217 簇"拆成可执行的类别，避免再靠人肉翻 `struct_clusters`。
> 复算：`python3 tests/tools/hub_audit.py --json /tmp/hub.json`，读 `struct_clusters`。

---

## 0. 读数

| 指标 | 读数 |
|---|---:|
| 结构重复簇 | 217 |
| 涉及函数 | 862 |
| 可省行数（每簇保留一份） | 4,421 |
| 精确重复簇（对照） | 5 |

> 2026-12-30 读数（L6 push/finish 并入 hub_slice 后）；Top 20 为初版快照。
>
> 结构重复 = 标识符归一化后函数体 token 全等；同一函数名/不同局部变量名都会落进来。
> 它比精确重复宽，包含大量"同形访问器/注册函数"——这是本文件的重点。

---

## 1. 类别

按函数名/文件聚类粗分（一个簇只归一类）：

| 类别 | 簇数 | 典型 | 说明 |
|---|---:|---|---|
| 访问器/accessor | 50 | `agent_tool_row_*`、`gui_layout_*`、`gguf_*`、`acp_frame_*` | 显式偏移的 getter/setter；规范要求 `@ offset`，所以"同形"是设计的一部分 |
| 写入/writer | 39 | `*_push`、`*_puts`、`*_sput`、`*_finish` | JSON/帧/切片追加；部分已由 `hub_slice_puts`/`hub_slice_finish` 收口 |
| 查找/谓词 | 22 | `*_is`、`*_has`、`*_find` | 类型/行/字段判定；不少是 1–3 行 |
| 注册/registration | 6 | `*_codec` | 70 个 `xxx_codec()` 返回 `Codec { name, decode, encode }` |
| 其他/业务 | 159 | 混排 | 需要逐簇看，不能一刀切 |

> 类别是启发式；`accessor`/`writer` 有重叠（如 `msg_record_set_*` 既是 accessor 也是 writer）。

---

## 2. Top 20 簇（按可省行数）

| 行 | 函数数 | 类别 | 代表函数 | 文件 |
|---:|---:|---|---|---|
| 163 | 70 | registration | `aiff_codec` / `wav_codec` / `avro_codec` … | `codec/audio/*`、`codec/data/*` |
| 162 | 13 | writer | `imd_sput` / `acp_ag_push` / `acp_wire_push` / `bs_push_delta` | `gui/hub_imagedoc`、`agent/acp_*`、`agent/bs_cli` |
| 156 | 25 | accessor | `agent_tool_row_next/name/description/schema` | `agent/agent_tool.bs`、`llm_provider.bs`、`llm_transport.bs` |
| 129 | 25 | accessor | `gui_layout_count/content_w/content_h/deep` | `gui/gui_layout.bs`、`gui_surface.bs`、`gui_text.bs` |
| 127 | 24 | accessor | `gui_icon_atlas` / `gui_layout_draw_head` / `widget_node_id` | `gui/gui_icon.bs`、`gui_layout.bs`、`gui_widget.bs` |
| 121 | 16 | lookup/predicate | `fs_font_is` / `gui_fontset_is` / `gui_icon_is` / `gui_layout_is` | `gui/gui_fontset.bs`、`gui_icon.bs`、`gui_layout.bs` |
| 119 | 20 | accessor | `gguf_weight_cache_used` / `hub_infer_model` / `qwen_session_logits` | `ai-ml/hub_gguf.bs`、`hub_ml_runtime.bs`、`hub_qwen.bs` |
| 118 | 5 | accessor | `audit_count` / `fix_count` / `hpr_count` / `tpc_count` | `agent/audit.bs`、`fix_ledger.bs`、`hub_plugin_registry.bs` |
| 108 | 21 | accessor | `ag_count` / `gguf_version` / `gguf_align` / `gguf_key_count` | `ai-ml/hub_autograd.bs`、`hub_gguf.bs`、`hub_ml_model.bs` |
| 106 | 3 | other | `cl_layout` / `bc_layout` / `dm_layout` | `gui/bs_client.bs`、`bsclient.bs`、`gui_demo_tabs.bs` |
| 106 | 2 | other | `aumcp_handle` / `im_mcp_handle` | `mcp/audiomcp_lib.bs`、`imagemcp_lib.bs` |
| 96 | 11 | accessor | `msg_record_set_tokens` / `orch_cfg_set_plan_auto` / `tool_ctx_set_subcfg` | `agent/msg_log.bs`、`orchestrator.bs`、`tool_ctx.bs` |
| 94 | 18 | accessor | `acp_frame_type` / `acp_frame_agent` / `acp_frame_body` | `agent/acp_wire.bs`、`mcp/broker.bs`、`subagent.bs` |
| 89 | 14 | writer | `msg_log_count` / `orch_turns` / `orch_compiles` / `orch_writes` | `agent/msg_log.bs`、`orchestrator.bs`、`prompt_build.bs` |
| 87 | 6 | writer | `aum_push_id` / `gm_pid` / `im_m_push_id` / `sdfm_push_id` | `mcp/audiomcp_lib.bs`、`guimcp_lib.bs`、`imagemcp_lib.bs` |
| 85 | 5 | other | `audit_new` / `fix_new` / `hpr_new` / `tpc_new` | `agent/audit.bs`、`fix_ledger.bs`、`hub_plugin_registry.bs` |
| 81 | 6 | other | `aum_tool_text` / `gm_tool_text` / `im_m_tool_text` | `mcp/audiomcp_lib.bs`、`guimcp_lib.bs`、`imagemcp_lib.bs` |
| 75 | 3 | accessor | `aum_code_name` / `im_m_code_name` / `sdfm_code_name` | `mcp/audiomcp_lib.bs`、`imagemcp_lib.bs`、`sdfmcp_lib.bs` |
| 71 | 2 | other | `gg_f16_to_f32` / `sft_f16` | `ai-ml/hub_gguf.bs`、`hub_ml_safetensors.bs` |
| 65 | 13 | lookup/predicate | `hub_font_render_size/aa/cache_count/cache_hits` | `font/hub_font_render.bs`、`media/hub_layer.bs` |

---

## 3. 三类主模式与建议

### 3.1 注册函数（70 个 `*_codec()`，163 行）

每个 codec 文件都有一个：

```bs
fn xxx_codec() -> Codec:
    return Codec { name: "...", decode: xxx_decode, encode: xxx_encode }
```

- **为什么重复**：BS 没有宏/泛型，注册项必须逐文件写；`codec_registry` 只能按名查。
- **建议**：不要逐个抽函数（抽完仍是 70 个 1 行函数）。要么：
  1. 生成器从 `codec/*` 的 `@codec` 头注生成一张 `G_CODECS` 表；或
  2. 接受这 70 个 1 行注册函数，把"注册"从重复指标里豁免（它们不是业务逻辑）。
- **风险**：`doc_pipe` 的 `G_DOC_OPS` 已经是一张表，但 `codec_registry` 是另一套；统一两张表会动 `doc_pipe`/`render_pipe`。

### 3.2 访问器家族（agent_tool_row / gui_layout / gui_icon / gguf / acp_frame）

每个字段一个 `fn row_xxx(h) -> T: return ptr_read_*(ptr_add(h, N))`。

- **为什么重复**：规范要求 `view` 字段显式 `@ offset`，getter 必须知道偏移；没有宏，只能手写。
- **建议**：
  1. 给 `hub_ptr` 加 `hub_ptr_read_i32_at(p, idx)` / `hub_ptr_read_f64_at` 等按元素下标的读口，减少 `ptr_add` 样板；
  2. 对**稳定的 view**，用 `view` + 偏移表生成访问器（需要一个小生成器，或把访问器写进 `hub_ir` 的通用 `hub_ir_int_at`）；
  3. 不要把 getter 改成"按字段名查表"——那是运行时 map，比显式偏移慢且失去类型。
- **风险**：访问器是公开 API，改名/改签名会波及大量调用点；只做"同形替换"，不改名字。

### 3.3 写入/推送（39 簇）

`*_push` / `*_puts` / `*_sput` / `*_finish` 大多是把字节/行追加到 `HubSlice` 或输出缓冲。

- **已做**：`hub_slice_puts`、`hub_slice_wbytes`、`hub_slice_finish`、`hub_slice_i32_at`。
- **剩余**：JSON/帧构造器里的 `*_push` 往往还带转义/长度前缀，不能一刀切；优先看 `acp_*`/`mcp/*` 的 `push`（13 簇 162 行）。
- **建议**：把"追加 N 字节 + 更新长度"收成 `hub_slice_append(s, p, n)`，转义/前缀留在调用方。

---

## 3·五、MCP 请求构造器为什么不再合并

三套 MCP 库（audio/image/sdf）的 `tool_build` / `apply_one` / `tx_*` 仍有
结构性相似，但**不是同一份逻辑**：

- `tool_build`（194/79/203 行）是各域的工具表与参数 schema，工具名/描述/
  必填字段都不同；
- `apply_one` 的分派目标是各域的 op 表（audio clips / image layers /
  sdf nodes），没有共同的中间表示；
- `tx_state`/`tx_fail` 已复用 `mcp_code_name`/`mcp_code_hint`，剩余差异
  只是各域的 version/undo/redo/clips 字段。

已经收口的是**通用骨架**：push/result/err/tool_text/tool_image/progress/
hash/code_name/code_hint。继续合并 `tool_build` 只会得到一个三倍大的
分支函数，把“三份数据”变成“一份难读的数据”，不是去重。

若以后要统一，正确方向是**表驱动 + codegen**：为每域声明工具 schema，
由生成器产出 `tool_build`，而不是手写三份再合并。

## 4. 不建议做的

- **不要为了指标把 getter 改成 map 查找**：显式偏移是确定性/性能契约的一部分。
- **不要合并 `hub_tcp_send`/`hub_tls_send` 这类同名不同语义的包装**：它们只是碰巧同形。
- **不要动 `hub_sdf` 的 524 处 `__sdf_f64` / 332 处 `__sdf_set`**：热路径，换运行时调用会退化。
- **不要用"结构重复数"当唯一 KPI**：它把设计上的同形（访问器/注册）也算进来；精确重复簇（69）更能代表可省行数。

---

## 5. 复算

```bash
python3 tests/tools/hub_audit.py --json /tmp/hub.json
python3 - <<'PY'
import json
d=json.load(open('/tmp/hub.json'))
print(len(d['struct_clusters']), 'clusters')
PY
```

> 本文件是 `docs/hub_audit.md` §3.2 的展开；精确重复的逐簇处置见 `docs/hub_audit.md` §3.1。
