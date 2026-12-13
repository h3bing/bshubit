# L4-domain/document — 文档域

结构化文档的统一表示，以及文档 IR 的块词汇。编解码器在 `L4-domain/codec/document/`，
本目录只管「文档长什么样」这一层。

## 模块

| 文件 | 职责 |
|---|---|
| `hub_document.bs` | `HubDocument` 结构化文档；`DOC_BLOCK_*` 块类型；块 tag 布局；两段式块文本（图像/元数据/链接/脚注）的拼拆 |
| `doc_vector.bs` | `DOC_BLOCK_FIGURE` 的载荷代数：组/路径节点、仿射变换、包围盒、路径规范化（M/L/C/Z）、SVG 序列化 |
| `doc_layout.bs` | 无限画布排版：固定宽度下的块流 → 绝对坐标盒表（DocBox）；高度、视口切片、SVG 导出 |
| `hub_kv.bs` | 键值配置 |

## 块类型与文本约定

`DOC_BLOCK_*` 是 DOC 子节点 tag 的低 8 位：

| 块 | 值 | 文本载荷 |
|---|---|---|
| HEADING | 1 | 正文；级别在 tag 高位 |
| PARA | 2 | 正文 |
| CODE | 3 | 代码正文 |
| QUOTE | 4 | 引用正文 |
| LIST | 5 | 列表项正文；级别在 tag 高位 |
| HR | 6 | 无 |
| TABLE | 7 | 每行 `c1 \| c2`，行间 `\n` |
| IMAGE | 8 | `src\talt`（src 为路径或 URL） |
| META | 9 | `key\tvalue` |
| PAGE | 10 | 页号（可空） |
| LINK | 11 | `href\tlabel` |
| HEADER | 12 | 页眉正文 |
| FOOTER | 13 | 页脚正文 |
| FOOTNOTE | 14 | `id\ttext` |
| CAPTION | 15 | 题注正文 |
| OLIST | 16 | 有序列表项；级别在 tag 高位 |
| FIGURE | 17 | 无文本：子节点是矢量图形子树 |
| EMBED | 18 | `media-type\tpath`（3D 模型等二进制资产） |

两段式文本统一用 `hub_doc_pair_text / first / second` 拼拆，段内不含制表符。

## tag 布局

```
tag = 块类型(低 8 位) | 标题/列表级别(8-15 位)
DOC_IR_TAG_HLEVEL = 256
DOC_IR_TAG_TITLE  = 255   # 文档标题节点（markdown 按一级标题呈现）
```

## 富块（行内样式）

块级样式无法塞进一个 TEXT 节点，于是：

- 一个 **DOC 节点**的 tag 仍是「块类型 + 级别」；
- 子节点是 TEXT run，run 的 tag 是样式位：

```
DOC_RUN_BOLD=1 ITALIC=2 UNDERLINE=4 STRIKE=8 CODE=16 SUB=32 SUP=64
```

没有样式的块保持原形（单个 TEXT），旧消费者不受影响。不能承载样式的格式用
`hub_ir.bs` 的 `ir_text_flatten` 聚合纯文本，不丢字。

## 图形块（2D 矢量）

`DOC_BLOCK_FIGURE` 是 DOC 节点，子节点为 MAP：

```
"t":  TEXT  "g"(组) | "p"(路径)
"tf": SEQ   6 个 FLOAT 仿射矩阵 [a b c d e f]（可选）
"d":  TEXT  路径数据 M/L/C/Q/Z
"fill"/"stroke": TEXT "#rrggbb" 或 "none"
"sw": FLOAT 线宽
"rule": INT 0=nonzero 1=evenodd
"kids": SEQ 子节点（仅组）
```

坐标统一为**点**、y 轴向下（与 SVG / DrawingML 一致；PDF 侧在进出口各翻一次）。
渲染通路：`dv_to_svg` → 既有 `svg_decode` / `svg_render_ir` → `HubGfx`。

## 嵌入资产（3D 等）

`DOC_BLOCK_EMBED` 只承载「有这件资产、在哪、是什么类型」，几何不进 IrNode 树：

- DOCX/PPTX：关系目标按扩展名识别（`.glb/.gltf/.obj/.stl/.3mf/.u3d/.prc/.fbx`），提取到临时目录；
- PDF：`/Subtype /U3D` 或 `/PRC` 的流对象。

大网格应走类型化缓冲区（预留 `HUB_MESH=130`），而不是几十万个 IR 节点。

## 转换中心

`L5-pipe/doc_pipe.bs` 的 `doc_pipe_convert(in_fmt, out_fmt, src, n, out)` 是格式转换
的唯一入口：内部只走 `decode → HubIrModel → encode`，不为格式对写分支；格式差异
全部由 `G_DOC_OPS` 注册表里的 codec 承担。Agent 侧对应工具 `doc`
（`L6-app/agent/tools/tool_doc.bs`，入参 `{from,to,content}`），是模型产出文档的
统一 API。

## 排版与展示

- `doc_layout_build(a, root, width, font_px)`：按宽度排版，盒表带 `x/y/w/h/lines/size`，
  高度即内容高（画布竖直无限）。
- `doc_layout_to_svg(a, l)`：布局导出成可渲染的 SVG（导出到文件的通路）。
- `L4-domain/gui/gui_doc_view.bs`：把布局视口 `[y0,y1)` 转成 A2UI 帧 IR
  （`scroll` + `label`/`divider`），经 `render_pipe` 的 `a2ui` 目标交给 GUI。
  帧文本借自布局，布局须比帧活得久。

## 生产 / 消费

| 方向 | 格式 |
|---|---|
| 产出富块 | DOCX、PPTX、ODT、ODP、PDF |
| 产出图形块 | DOCX、PPTX、PDF、ODT、ODP |
| 渲染富文本 | markdown、HTML |
| 渲染图形 | markdown（内联 SVG）、HTML（`<figure>`）、EPUB（内联 SVG） |
| 聚合降级 | LaTeX、reST、RTF、roff、TXT、AsciiDoc、Org、ODF 文本等 |

## 已知边界（2026-12-13）

- **XLSX**：根是第一张表的 `MAP{columns, rows}`（兼容旧形状），其余工作表挂 `sheets`，图形挂 `drawings`；图形的**写侧**尚未还原（解码保真，编码丢弃）。
- **PDF**：加密支持 RC4 / AES-128 / AES-256（R5/R6），用户/属主口令经 `pdf_set_password` 传入；XMP 元数据只在 `/Info` 缺键时补充；Type3 字体按 `/FontMatrix` 归一化。未做：表单 BBox 裁剪（渲染语义）、垂直书写模式。
- **3D**：`DOC_BLOCK_EMBED` 只承载资产字节；网格几何（`HUB_MESH`）尚无实现，等真实消费方。
- **行内样式**：DOCX / PPTX / ODT / ODP / PDF 可解码；DOCX / PPTX / ODT / ODP 可写回；其余格式聚合为纯文本。

## IR 待办：A4 / A8 的设计口径（2026-12-13）

**A4 文本所有权**：现状是 `ir_text` 借用、`ir_model_free` 只放 arena，解码器交出的文本无人回收。要收它必须同时定三件事：
1. 一个新的「接管」入口（如 `ir_text_take`）把所有权记在 arena 的文本池里，arena 释放时统一归还；
2. **解码器与编码器分开迁移**：解码器交出的是自己分配的新串，可以接管；编码器建临时树时借用的是输入模型的文本，**绝不能**接管（否则释放临时 arena 会放掉别人的串）；
3. MAP 键、静态字面量（`"none"`、`""`、资源键）保持借用。
迁移必须配一份 `--no-arena`（真实 malloc/free）的门禁，否则 arena 模式下 free 是空操作，误接管字面量在测试里看不出来。

**进度**：arena 文本池 + `ir_text_take` + `ir_text_pool_count` 已落地；`docjson`、Office（docx/xlsx/pptx 的块文本与富 run）、PDF（块文本 + 图形属性）、ODF（富 run）、markdown/html/latex/rst/rtf/lightweight、JSON/XML/YAML/TOML/CSV/INI 已迁移。十份文档门禁以 `--no-arena`（真实 malloc/free）运行，迁移过程中据此修掉了 ZIP 条目名悬空、字面量被 free、工作表名/节点 id 悬空等四处真实内存错误。门禁：`ir_ownership` + 带 `.args` 的文档用例。

**A8 MAP 索引**：`HubIrArena` 160 字节已满，`IrNode` 也没有放索引指针的位置；在现有布局下只能维持 `ir_map_find` 的线性扫描。要做必须先把 MAP 的子链换成「链 + 可选数组」或在 arena 外挂索引表，属于布局级改动，等有真实性能读数再立项。
