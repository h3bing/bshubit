# Doc2Canvas 使用指南

## 一句话

**58 种文档格式 → bshubit 统一 IR → 无限画布位图 → 多种图片格式 / PDF。**

这里的“无限画布”是 bshubit `renderdocpipe` 的渲染概念：画布宽度固定可配，高度随文档内容增长；不是浏览器里的自由白板 UI。画布宽高、字体、页面边距、各级字号/行距/间距、列表/引用缩进和配色都可以自由配置。侧边栏提供缩放预览，但文档页级拆分/自由排布尚未实现。

## 能力链路

- 文档解析：`doc_pipe` 注册 58 种格式，统一进入 `HubIrModel`
- 渲染：`renderdocpipe` 做块级排版 + 光栅化，输出画布位图
- 图片编码：PNG、JPEG、GIF、BMP、TIFF、PNM
- PDF：`doc_pipe` 的 PDF 编码器（多页、Unicode 文本、图片 XObject）
- DSH：3 个模型工具 + `/doc2canvas` 命令 + 侧边栏面板

## 模型工具

| 工具 | 用途 |
|---|---|
| `doc2canvas_render` | 文档 → 图片（`to`: png/jpeg/gif/bmp/tiff/pnm；可配 `width`/`height`/`font`/`margin`/排版字号与行距/间距/配色） |
| `doc2canvas_pdf` | 文档 → PDF |
| `doc2canvas_formats` | 文档格式、图片格式、别名、PDF 支持 |

示例：

```js
doc2canvas_render({ path: 'report.pdf', to: 'png', width: 1200 })
doc2canvas_render({ path: 'docs/spec.docx', to: 'jpeg', output: 'out/spec.jpg' })
doc2canvas_render({ path: 'docs/spec.docx', to: 'png', width: 1000, font: 'fonts/SourceHanSans.otf', margin: 48, body_size: 18, line_height: 170, text_color: '#202124', page_bg: '#FAFAFA' })
doc2canvas_render({ path: 'slides.pptx', to: 'webp' })  // 报错：不支持 webp
doc2canvas_pdf({ path: 'report.pdf', output: 'out/report.pdf' })
doc2canvas_formats({})
```

## 人工命令

```text
/doc2canvas render <path> [png|jpeg|gif|bmp|tiff|pnm] [output] [key=value ...]
/doc2canvas pdf <path> [output]
/doc2canvas formats
```

支持 `/doc2canvas render report.pdf png out/report.png width=1200 margin=48 body_size=18 font=fonts/SourceHanSans.otf text_color=#202124`。

`doc2canvas_render` 的排版参数：

| 参数 | 含义 | 范围 |
|---|---|---|
| `font` | 字体文件路径（`.ttf`/`.otf`/`.ttc`，绝对路径或工作区/插件包相对路径） | 文件须存在且 ≤64 MiB |
| `margin` | 页面边距（px） | 0..400 |
| `body_size` | 正文字号（px） | 8..96 |
| `line_height` | 正文行高（%） | 80..300 |
| `h1` / `h2` / `h3` | 各级标题字号（px） | 8..128 |
| `code_size` / `code_line_height` | 代码字号（px）/ 行高（%） | 8..96 / 80..300 |
| `heading_space_before` / `heading_space_after` | 标题上/下间距（px） | 0..200 |
| `paragraph_space` | 段落间距（px） | 0..200 |
| `list_indent` / `quote_indent` | 列表 / 引用缩进（px） | 0..200 |
| `text_color` / `page_bg` / `code_bg` / `quote_bar` | 文字/页面/代码/引用竖线颜色 | `#RRGGBB` 或 `0xRRGGBB` |

## 侧边栏

打开 **Doc2Canvas（统一 IR → 图片 / PDF）**：

- 文档路径 + 可选源格式覆盖
- 图片格式下拉（由服务端返回支持列表）
- 画布宽度、高度上限（默认值与范围来自服务端设置接口）
- 可选图片输出 / PDF 输出 + 覆盖开关
- **高级设置**：字体路径、页面边距、正文/标题/代码字号、正文/代码行高、标题上下间距、段落间距、列表/引用缩进、四种颜色；提供“恢复默认值”
- 设置加载失败时仍可渲染，使用宿主配置中的默认值
- 渲染图片后显示缩放预览（Fit / 50% / 100%）、路径、尺寸、字节数、SHA-256
- 导出 PDF 后显示 PDF 路径、字节数、SHA-256

## 输出路径规则

- 默认图片：`renderDir`（`.temp/dsh-doc2canvas/render`）下 `<文件名>-<hash>.<ext>`，确定性命名，可安全重复渲染
- 自定义图片：路径必须在工作区内，扩展名需匹配格式；已存在时默认拒绝，`overwrite: true` 才覆盖
- 默认 PDF：源文档同级的 `<同名>.pdf`；已存在时默认拒绝
- 所有输出采用临时文件 + 备份替换，失败时恢复旧文件

## 输入格式

以 `doc2canvas_formats` 为准，共 58 个。重点：

- Office/PDF：`pdf`、`docx`、`xlsx`、`pptx`、`epub`、`rtf`、`odt`、`ods`、`odp`、`odg`
- 文本/标记：`markdown`、`html`、`xhtml`、`txt`、`rst`、`latex`、`org`、`asciidoc`
- 数据：`json`、`jsonc`、`json5`、`geojson`、`yaml`、`toml`、`xml`、`csv`、`tsv`、`ini`、`properties`、`env`、`ndjson`、`jsonl`、`plist`
- 图形：`svg`、`dxf`、`mermaid`
- 其它：`ics`、`vcf`、`srt`、`vtt`、`ttml`、`ass`、`eml`、`ipynb`、`rss`、`atom`、`man`、`roff`

不支持的输入：旧二进制 `.doc`/`.xls`/`.ppt`、图片 OCR（png/jpg 作为源）、加密 PDF 的密码输入。

## 限制

- 单篇文档一次渲染为一张画布长图；分页/幻灯片/工作表拆分尚未实现
- PDF 是多页输出（由 doc_pipe 直接编码），不是把画布长图嵌入 PDF
- 画布默认 800 × 最大 6000；可在插件配置中修改默认值，并把上限扩到渲染核心的 4096 × 20000。超大 BMP/TIFF/PNM 可能超过 MCP 响应上限，此时请降低尺寸或改用 PNG/JPEG
- 默认字体随包内置 `tools/resource/LXGWWenKai-Regular.ttf`（OFL），不再依赖宿主 cwd；可用插件配置 `font`、工具参数 `font` 或侧边栏指定 TTF/OTF/TTC 字体
- 工具参数传入的绝对字体路径默认必须位于工作区或插件包内；确需用系统字体时在配置中设 `allowExternalFonts: true`
- 文档默认上限 24 MiB（docmcp 解码硬上限 32 MiB）
- 网页/PPT 的字体依赖：渲染配置已修正为真正传 JSON 给 renderdocpipe；可在插件配置中指定 `font`
- 未实现 WebP（bshubit 当前没有 WebP codec）
- 自解压/打包不属于本插件；需要交付文件请用 `artifact-packer`

## 安全

- 输入/输出都限制在 `projectRoot`，realpath 解析后校验
- 不执行宏、不联网、不调用外部办公软件
- 路由 owner-only、POST-only、`auth: required`，请求体上限 64 KiB
- 输出原子替换，失败恢复旧产物

## 配置

| 字段 | 默认 | 说明 |
|---|---|---|
| `projectRoot` | 当前 Session 工作区 | 可选根覆盖 |
| `maxFileBytes` | `25165824` | 源文档大小上限（24 MiB） |
| `renderDir` | `.temp/dsh-doc2canvas/render` | 默认图片输出目录（必须在工作区内） |
| `timeoutMs` | `120000` | docmcp 超时 |
| `bshubitRoot` | 未设置 | 使用该 checkout 的 `bin/docmcp[.exe]` |
| `docmcp` | Windows 使用内置工具 | 显式 docmcp 路径 |
| `font` | 内置 LXGWWenKai | 渲染字体路径（相对工作区/插件包；绝对路径默认须位于这两个根内） |
| `allowExternalFonts` | `false` | 允许使用工作区/插件包之外的绝对字体路径（如系统字体） |
| `defaultImageFormat` | `png` | 未指定 `to` 时的默认图片格式 |
| `width` / `height` | `800` / `6000` | 默认画布宽度 / 高度上限 |
| `maxWidth` / `maxHeight` | `4096` / `20000` | 可配置上限（受核心上限约束） |
| `margin` | `32` | 页面边距（0..400） |
| `bodySize` | `16` | 正文字号（8..96） |
| `lineHeight` | `160` | 正文行高百分比（80..300） |
| `h1` / `h2` / `h3` | `32` / `24` / `20` | 各级标题字号（8..128） |
| `codeSize` / `codeLineHeight` | `14` / `150` | 代码字号 / 行高百分比 |
| `headingSpaceBefore` / `headingSpaceAfter` | `18` / `10` | 标题上下间距（0..200） |
| `paragraphSpace` | `12` | 段落间距（0..200） |
| `listIndent` / `quoteIndent` | `24` / `20` | 列表 / 引用缩进（0..200） |
| `textColor` / `pageBg` / `codeBg` / `quoteBar` | `#1F2328` / `#FFFFFF` / `#F2F3F5` / `#C9CDD4` | 渲染颜色 |

## 仓库

- 许可证：MIT（见 `LICENSE`）
- 仓库：<https://github.com/h3bing/bshubit/tree/master/dsh/doc2canvas>
- 联系：h3bing@163.com
- 深度测试报告：见 `docs/DEEP-TEST.md`（58 格式 × 6 图片矩阵、PDF 全格式、复杂版式与已知布局边界）
