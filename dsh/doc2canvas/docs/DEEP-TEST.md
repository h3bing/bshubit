# Doc2Canvas 深度测试报告（2027-01-02）

范围：58 种文档格式 × 真实渲染 / 6 种图片输出 / PDF 导出 / 复杂版式 / 排版设置 / 错误路径。
引擎：仓库当前 `bin/docmcp`（含本轮修复）；插件：`dsh/doc2canvas` 0.2.0。

## 结果总览

| 测试 | 结果 |
|---|---|
| 58 种格式 → PNG（宽 800，最大高 20000） | **58 / 58** |
| 58 种格式 × 6 种图片输出（png/jpeg/gif/bmp/tiff/pnm，宽 500，最大高 5000） | **348 / 348** |
| 58 种格式 → PDF（`convert` 到 pdf，校验 `%PDF-` / `%%EOF`） | **58 / 58** |
| 插件 runtime：58 格式 render + 58 格式 PDF | **116 / 116** |
| 插件测试：formats / host / client / package | 17/17、61/61、10/10、6/6 |
| 核心回归：docmcp、renderdocpipe、ods/fods/epub/dxf/mermaid | 全部通过 |
| 同类参数重复渲染 | 7 种代表格式 SHA-256 完全一致（确定性） |
| 长文本表格窄画布回归（320px，列内换行，右边界无墨迹） | 通过 |

新增回归用例：`dx.proj.multi`（DXF 多行投影可回读）、`rdpmm.proj.dec`（Mermaid 多行/方括号标签投影可回读）、`rdp.title.h1` / `rdp.title.h1small`（首行 H1 字号生效）。
表格回归用例：`rdp.tab.wrap.grow` / `rdp.tab.wrap.png` / `rdp.tab.wrap.dec` / `rdp.tab.wrap.w` / `rdp.tab.wrap.margin`。

同源 HEAD 对照：`doc_formats_docx_rich`、`doc_formats_pdf_rich`、`doc_formats_pdf_manual`、`doc_formats_pdf_encrypted` 在未修改的 HEAD 工作树中同样失败，属于与本轮 Doc2Canvas 改动无关的既有 golden 失败，未在本轮处理。

格式样本覆盖：Markdown 系列、HTML/XHTML/MHTML/EML、JSON/JSONC/JSON5/GeoJSON/NDJSON/JSONL、CSV/TSV/XLSX、INI/TOML/YAML/XML/plist、DOCX/PDF/PPTX/ODT/ODS/ODP/ODG/FODT/FODS/FODP/FODG/EPUB/RTF、LaTeX/RST/Org/AsciiDoc、TXT/roff/man/RSS/Atom、ICS/VCF/SRT/VTT/TTML/ASS、SVG/DXF/Mermaid/table_md/docjson 等。

## 版式与设置测试

- 宽度 320 / 500 / 800 / 1200 / 1600：宽度精确生效，窄画布换行更多、画布更高；高度随宽度单调下降。
- 高度上限 400 / 800 / 1200：输出高度被正确截断；4000 / 20000 时输出内容自然高度。
- 以下 18 项设置均实测改变输出：`margin`、`body_size`、`line_height`、`h1`、`h2`、`h3`、`code_size`、`code_line_height`、`heading_space_before`、`heading_space_after`、`paragraph_space`、`list_indent`、`quote_indent`、`text_color`、`page_bg`、`code_bg`、`quote_bar`、`font`（LXGWWenKai vs Arial）。
- 字体路径错误、扩展名错误、文件不存在均返回明确错误，不再一律显示 layout/raster failed。
- 参数非法时：WebP、非法 base64、空内容、未知源格式均显式报错；docmcp 对越界宽高做钳制，插件侧对越界输入直接报错。

## 本轮发现并修复的 bug

1. **DXF 多行文本破坏文件**：`dxf_emit_text` 把含换行的文本写进组码 1，导致 encode 后无法 decode/render。修复为按 `\r`/`\n` 拆成多个 TEXT 实体。
2. **Mermaid 投影标签非法**：文档投影到 Mermaid 时，换行和 `]` 会破坏节点语法，且 `flowchart` 缺方向时 decoder 拒绝。修复为标签压成单行、替换 `]`、截断到 1024 字节，并默认 `flowchart TD`。
3. **ODS/FODS/EPUB 文本 use-after-free**：`ods_decode` 与 `epub_decode` 在 `ir_text` 后立即 `hub_free`，文本指针进入 arena 但内存已归还，MCP（`--no-arena`）下被后续配置/分配覆盖，表现为表格/正文乱码。修复为 `ir_text_take` 并移除提前释放；同时修正 ODT/ODG 图像与链接块的文本所有权。
4. **首行 H1 标题不吃 H1 字号**：Markdown 首个 `#` 落成 `DOC_IR_TAG_TITLE`，`renderdocpipe` 直接按 `(tag & 255)` 当普通段落处理。修复为使用 `hub_doc_ir_block_type/level`，标题块按 HEADING/1 级排版。
5. **表格长文本越界**：`rdp_layout_table` 原先按自然宽度等比例缩放列宽，长文本直接超出列/画布且不换行；窄画布下短列还会被压到几个像素。修复为：每列先保留最小可读宽度（56px，空间不足时按列数均分），剩余宽度按自然宽度分配；单元格内容按列宽折行，行高取该行最高单元格行数，长单词也会在列内断开。

## 已确认的布局边界（非崩溃，暂未实现）

- **SVG / DXF 文本不进入光栅化**：SVG 光栅器只画矩形/圆/椭圆/线/折线/多边形/路径，`<text>` 被跳过；DXF 的几何实体可画，TEXT/MTEXT 也不会出现在位图里。SVG 使用传入的画布宽高（默认高可能被钳到 4096），可能出现较大空白区域。
- **Markdown / HTML 行内图片**：`![...](data:...)` 和 `<img src=...>` 不会转成图片块；HTML 行内 `<a>`、嵌套 `<p>` 可能以字面标签出现在文本里。HTML 解析是子集，不是完整浏览器排版。
- **PPTX/ODT/ODP/ODG/EPUB 的语义投影**：复杂表格、形状内文字可能被展开为“图形块 + 后续文本块”，表格可能显示为竖线分隔文本；真实 DOCX/PDF 表格、DOCX/ODT/ODP 形状渲染正常。
- **单文档单张长图**：一页文档/幻灯片/工作表不做页级拆分；PDF 导出走 doc_pipe 的多页 PDF 编码器，与长图画布是两条出口。
- **未实现**：WebP 输出、旧二进制 `.doc`/`.xls`/`.ppt`、图片 OCR。
