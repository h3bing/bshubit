# Doc2Canvas 文档出图画布

**58 种文档/内容格式 → 统一 IR → 无限画布长图 → PNG / JPEG / GIF / BMP / TIFF / PNM，并可导出多页 PDF。**

Doc2Canvas 是一个给 AI 助手用的**文档出图引擎**（MCP 服务）：不是文档转换器，也不是单一的 Markdown 卡片模板。你把 PDF、Word、PPT、Excel、EPUB、Markdown、HTML、CSV、DXF、Mermaid、SVG 等任意内容交给它，它按可配置的版式排到一张**固定宽度、高度随内容增长的无限画布**上，直接返回图片给模型看、给用户下载。

- **完全离线、单引擎**：没有浏览器（不依赖 Puppeteer/Chromium）、没有 Office / LibreOffice / Pandoc、没有 API Key，也不需要把文档上传到第三方卡片站。
- **输入面广**：58 种格式走同一套 `doc_pipe` 统一 IR，不只是 Markdown。
- **输出面广**：一次渲染可选 6 种位图格式，另可导出多页 PDF。
- **版式可控**：画布宽高、页边距、正文字号、行高、各级标题字号、代码字号/行高、间距、列表/引用缩进、4 种配色均可调；内置 `doc` / `wechat` / `xhs` / `dark` 四个预设。
- **确定性**：同一输入与同一组参数产出完全一致的图像。

## 服务配置（Server configuration）

Stdio（`uvx` 拉起，Python ≥ 3.8，Linux x86_64 / Windows x64）：

```json
{ "mcpServers": { "doc2canvas": { "command": "uvx", "args": ["bshubit-doc2canvas"] } } }
```

本地源码构建（不使用 PyPI 时）：

```bash
make docmcp
```

```json
{ "mcpServers": { "doc2canvas": { "command": "<repo>/bin/docmcp" } } }
```

## 组件

### 工具

| 工具 | 作用 | 关键参数 |
|---|---|---|
| `render` | **主工具**：任意文档 → 无限画布长图 / 知识卡片，返回 MCP `image` content | `from`、`content` 或 `content_b64`、`format`、`preset`、`w`、`h`、`font`、17 项版式/配色参数 |
| `convert` | 58 种格式互转；`to=pdf` 导出多页 PDF | `from`、`to`、`content`/`content_b64`、`out?`、`max_chars?` |
| `extract` | 任意格式 → 纯文本 / Markdown | `from`、`to?`、`content`/`content_b64`、`max_chars?` |
| `formats` | 列出 58 个输入格式、6 个图片输出格式、PDF 支持与预设 | 无 |
| `help` | 使用手册（流程、参数、预设、限制） | `topic?` |

### 资源与提示词

- 资源：`bshubit://doc2canvas/manual`（手册）、`bshubit://doc2canvas/tools`（工具 schema）、`bshubit://doc2canvas/examples`（可复制示例）。
- 提示词：`doc_review`（引导模型按"选格式 → 出图 → 看图 → 改参数"的闭环工作）。

## 快速开始

在任意 MCP 客户端（Cherry Studio、Claude Desktop、Cursor、通义灵码、DSH 等）加入上面的服务配置即可。首次运行 `uvx` 会从 PyPI 拉取 `bshubit-doc2canvas`（约 12 MB，内含引擎与默认中文字体 LXGW WenKai）。

也可以本地验证：

```bash
uvx bshubit-doc2canvas --version
# doc2canvas 0.2.0 (docmcp engine; https://github.com/h3bing/bshubit)
```

## 使用示例

所有输入都随请求传入（文本用 `content`，二进制如 docx/xlsx/pptx/pdf 用 `content_b64`），不依赖本地文件路径，适合托管 / 无状态环境。

1. 把一段 Markdown 渲染成小红书风格知识卡片（1080 宽、暖色纸感）：

```json
{
  "name": "render",
  "arguments": {
    "from": "markdown",
    "preset": "xhs",
    "content": "# 三个提高效率的习惯\n\n- 先写最小可运行版本\n- 把决策写进文档\n- 每天清理一次待办"
  }
}
```

2. 把 Word/PDF/PPT 渲染成 1080 宽公众号长图（二进制先 base64）：

```json
{
  "name": "render",
  "arguments": {
    "from": "docx",
    "content_b64": "<base64 of the .docx>",
    "preset": "wechat",
    "format": "jpeg"
  }
}
```

3. 导出多页 PDF：

```json
{ "name": "convert", "arguments": { "from": "markdown", "to": "pdf", "content": "# 标题\n\n正文" } }
```

### `render` 参数

| 参数 | 范围 / 取值 | 说明 |
|---|---|---|
| `from` | 58 个注册格式之一 | 必填，如 `markdown` / `html` / `docx` / `pdf` / `pptx` / `xlsx` / `epub` / `csv` / `dxf` / `mermaid` / `svg` |
| `content` / `content_b64` | UTF-8 文本 / base64 | 二选一；二进制格式用 `content_b64` |
| `format` | `png`（默认）/ `jpeg` / `gif` / `bmp` / `tiff` / `pnm` | 输出图片格式 |
| `preset` | `doc`（默认）/ `wechat` / `xhs` / `dark` | 版式预设；显式参数覆盖预设默认值 |
| `w` / `h` | 64–4096 / 64–20000 | 画布宽度；最大高度（SVG 上限 4096，其余高度随内容增长，到 `h` 截断） |
| `font` | `.ttf` / `.otf` / `.ttc` | 默认使用内置 LXGW WenKai |
| `margin` | 0–400 | 页边距（px） |
| `body_size` / `line_height` | 8–96 / 80–300 | 正文字号（px）/ 行高（%） |
| `h1` / `h2` / `h3` | 8–128 | 各级标题字号（px） |
| `code_size` / `code_line_height` | 8–96 / 80–300 | 代码字号（px）/ 行高（%） |
| `heading_space_before` / `heading_space_after` | 0–200 | 标题上/下间距（px） |
| `paragraph_space` | 0–200 | 段落间距（px） |
| `list_indent` / `quote_indent` | 0–200 | 列表 / 引用缩进（px） |
| `text_color` / `page_bg` / `code_bg` / `quote_bar` | `0xRRGGBB` 或 `#RRGGBB` | 文字 / 页面背景 / 代码块背景 / 引用竖线颜色 |

预设一览：

| 预设 | 画布 | 适用场景 |
|---|---|---|
| `doc` | 800 宽，中性白底 | 通用文档长图 / 预览 |
| `wechat` | 1080 宽，长文排版 | 公众号 / 长文章长图 |
| `xhs` | 1080 × 1440（可调 `h`），暖纸色 + 陶土色引用条 | 小红书 / 知识卡片 |
| `dark` | 800 宽，深色配色 | 暗色主题文章、代码笔记 |

## 支持的格式

- **输入（58 种）**：`pdf`、`docx`、`xlsx`、`pptx`、`epub`、`rtf`、`odt`、`ods`、`odp`、`odg`、`markdown`、`html`、`txt`、`rst`、`latex`、`org`、`asciidoc`、`csv`、`tsv`、`json`、`yaml`、`toml`、`xml`、`svg`、`dxf`、`mermaid`、`ics`、`vcf`、`srt`、`vtt` 等（以 `formats` 工具返回为准）。
- **输出图片**：`png`、`jpeg`、`gif`、`bmp`、`tiff`、`pnm`。
- **PDF 导出**：`convert {from, to: "pdf"}`（多页）。

## 限制与说明（诚实边界）

- 单篇文档渲染为**一张画布长图**；不做页级拆分/自由白板。PDF 导出走多页 PDF 编码器，与长图画布是两条出口。
- 不支持：WebP 输出、旧二进制 `.doc` / `.xls` / `.ppt`、扫描件/图片 PDF 的 OCR。
- SVG 光栅器只画几何图形，`<text>` 不进位图；DXF 的 TEXT/MTEXT 同样不出现在位图中；Markdown/HTML 行内图片不嵌入。
- 大尺寸 BMP/TIFF/PNM 是无压缩格式，容易触达客户端/网关响应上限；长图优先用 PNG / JPEG，并控制宽度（建议 ≤ 1200）。
- 输入解码后上限 32 MiB（二进制 base64 前）；输出二进制 base64 直回上限 8 MiB。
- 协议：MCP `2024-11-05`，兼容协商 `2025-03-26`、`2025-06-18`；stdio 逐行 JSON-RPC。
- 机密/合规：全程离线计算，不联网、不上传文档；适合隐私文档本地或自托管出图。

## 许可

- 本服务：MIT License（bshubit 项目）。
- 内置字体：LXGW WenKai Regular，SIL Open Font License 1.1（`resource/OFL.txt`）。

## 链接

- 源码仓库：<https://github.com/h3bing/bshubit>
- 使用文档：[`docs/docmcp.md`](https://github.com/h3bing/bshubit/blob/master/docs/docmcp.md)
- 问题与反馈：<https://github.com/h3bing/bshubit/issues>
- 联系：h3bing@163.com
