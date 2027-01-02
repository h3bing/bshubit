# docmcp — 给工作台用的文档处理 MCP

> 仓库：<https://gitee.com/h3bing/bshubit>
> 落点：`L6-app/agent/mcp/docmcp.bs`（stdio 入口）+ `docmcp_lib.bs`（协议与全部工具）
> 内核：`L5-pipe/doc_pipe.bs`（58 格式统一 IR）+ `L5-pipe/renderdocpipe.bs`
> 门禁：`tests/cases/docmcp.bs` → `tests/expected/docmcp.out`（`bash tests/run.sh =docmcp`，25 条判线）

一句话：**用同一套统一 IR 读任意文档、转格式、抽纯文本、渲染成 PNG/JPEG/GIF/BMP/TIFF/PNM（以及导出 PDF）。**
`doc_pipe` 已注册 58 种格式（json/markdown/html/docx/xlsx/pptx/pdf/epub/rtf/odt/ics/srt/…），
docmcp 把它们按 MCP 工具暴露给 Claude Code / Cursor / Codex 等任意工作台。

不执行外部程序、不做宏展开、不联网；解析失败/格式对不支持一律 `isError:true`。

---

## 一、怎么跑

```bash
make docmcp            # → bin/docmcp
bin/docmcp             # stdio，一行一条 JSON-RPC
bin/docmcp < req.jsonl
```

MCP 客户端配置：

```json
{ "mcpServers": { "docmcp": { "command": "<repo>/bin/docmcp" } } }
```

开发期也可以：

```bash
bin/bshost L6-app/agent/mcp/docmcp.bs --run
```

`DOCMCP_LOG=1` 把每条请求的方法/工具/耗时打到 stderr。协议：MCP `2024-11-05`。

---

## 二、五个工具

| 工具 | 作用 | 参数 |
|---|---|---|
| `help` | 手册 | `topic?` |
| `formats` | 列出 doc_pipe 注册的 58 个格式名 + 语义核心计数（prose/tree/list/table/graphic） | 无 |
| `convert` | 任意注册格式 → 任意注册格式 | `from`、`to`、`content` 或 `content_b64`、`out?`、`max_chars?` |
| `extract` | 任意格式 → 纯文本/Markdown（返回纯文本，给模型直接读） | `from`、`to?`（默认 `markdown`）、`content`/`content_b64`、`max_chars?` |
| `render` | 文档 → image content（`format` 支持 png/jpeg/gif/bmp/tiff/pnm，布局可配） | `from`、`content`/`content_b64`、`w?`、`h?`、`font?`、`format?`、`margin?`、`body_size?`、`line_height?`、`h1?`/`h2?`/`h3?`、`code_size?`、`code_line_height?`、`heading_space_before?`、`heading_space_after?`、`paragraph_space?`、`list_indent?`、`quote_indent?`、`text_color?`、`page_bg?`、`code_bg?`、`quote_bar?` |

`content` 是 UTF-8 文本；二进制输入（docx/xlsx/pptx/pdf/epub…）用 `content_b64`。
解码后入参上限 **32 MiB**；请求行上限 64 MiB。

---

## 三、`convert` 回执

- **文本输出**：`{"ok":true,"from":...,"to":...,"bytes":N,"truncated":bool,"text":"..."}`
  （默认截到 20 万字符，`max_chars` 可调，硬上限 200 万字符；按 UTF-8 字符边界切断）
- **二进制输出**：`{"ok":true,"from":...,"to":...,"bytes":N,"encoding":"base64","base64":"..."}`
  （直回上限 8 MiB；更大请传 `out`）
- **落盘**：给了 `out` 路径就写文件，回 `{"ok":true,...,"bytes":N,"out":"..."}`，不塞 base64。

```json
// convert markdown -> html
{"ok":true,"from":"markdown","to":"html","bytes":62,"truncated":false,
 "text":"<html><body>\n<h1>Hi</h1>\n<li>a</li>\n<li>b</li>\n</body></html>\n"}

// convert markdown -> docx
{"ok":true,"from":"markdown","to":"docx","bytes":7834,"encoding":"base64","base64":"UEsDBBQ..."}
```

`extract` 直接返回转换后的纯文本（Markdown 默认），不套 JSON。

---

## 四、`render` 回执

MCP 标准 image content：

```
result.content[0] = {"type":"text","text":"rendered PNG"}
result.content[1] = {"type":"image","data":"<base64>","mimeType":"image/png|image/jpeg|image/gif|image/bmp|image/tiff|image/x-portable-anymap"}
```

- `from=svg`：走 `svg_render_ir`（矢量渲染），`w`/`h` 上限 4096。
- 其它格式：走 `renderdocpipe` 的语义排版，`w` 上限 4096、`h`（高度上限）缺省 20000，
  字体缺省 `<exe_dir>/../resource/LXGWWenKai-Regular.ttf`，可用 `font` 覆盖。
- 文本类文档先按 `DOC` 排版；DXF/表格/图形/Mermaid 走对应语义排版；SVG 例外走矢量。
- `format` 缺省 `png`；可选 `png`、`jpeg`（`jpg`）、`gif`、`bmp`、`tiff`（`tif`）、`pnm`（`ppm`/`pgm`/`pbm`）。输出字节由对应 bshubit 图像 codec 编码，MCP image content 的 `mimeType` 同步变化；尚未支持 WebP。
- `w`/`h`/`font` 以 JSON 配置传给 `renderdocpipe`（修复了结构体被误当成配置 JSON、导致宽度/字体被忽略的问题）。
- 排版参数同样映射到 `renderdocpipe` 的 JSON 配置：`margin` 0..400、`body_size` 8..96、`line_height` 80..300（%）、`h1`/`h2`/`h3` 8..128、`code_size` 8..96、`code_line_height` 80..300（%）、`heading_space_before`/`heading_space_after`/`paragraph_space`/`list_indent`/`quote_indent` 0..200，颜色用 `0xRRGGBB` 整数或 `#RRGGBB` 字符串。
- 文档 ↔ PDF：`convert` 的 `to=pdf`（或 `from=pdf`）走 `doc_pipe` 的 PDF 编解码器，支持多页、Type0/Identity-H 与图片 XObject。

```json
// render markdown -> png（实测）
{"jsonrpc":"2.0","id":1,"result":{"content":[
  {"type":"text","text":"rendered PNG"},
  {"type":"image","data":"iVBORw0KGgo...","mimeType":"image/png"}],
  "isError":false}}
```

---

## 五、`formats` 与格式边界

`formats` 返回 `{"ok":true,"count":58,"formats":[...],"cores":{"prose":..,"tree":..,"list":..,"table":..,"graphic":..}}`。
58 个名字里既有 `json/markdown/html/docx/xlsx/pptx/pdf/odt/ods/odp/odg/epub/rtf/rst/latex/ics/vcf/srt/vtt/…`，
也有 `txt/tsv/ndjson/jsonl/env/properties` 这类纯文本；`svg/dxf/mermaid` 是图形族。

`convert` 只做注册表中已有的编解码与投影；格式对不支持时回 `isError:true`，不静默降级。
`extract` 若目标选定二进制格式会拒绝并提示改用 `convert` + `out`。

---

## 六、边界

- **只读/转换**：不执行宏、不联网、不加载插件；解析器与渲染器都是仓内 `doc_pipe` / `renderdocpipe`。
- **不处理超大文档**：入参解码后 32 MiB、二进制直回 8 MiB；更大请传 `out` 或拆分。
- **`render` 依赖随仓字体**：`resource/LXGWWenKai-Regular.ttf` 不存在时排版返回
  `RDP_ERR_FONT`；可用 `font` 指到其它 TTF。
- **`out` 路径**由调用方给（与 `read`/`write` 同一信任口径）；本服务不限制在工作区。
- **长驻**：与其它 MCP 交付件一样用 `--no-arena` 构建，避免请求缓冲累积。

---

## 七、测试

```bash
bash tests/run.sh =docmcp
```

25 条判线覆盖：协议握手、工具 schema、help、formats（count=58 + 名字 + cores）、
convert（markdown→html、content_b64 入参、markdown→docx 二进制 base64）、extract（html→markdown）、
render（markdown→PNG、svg→PNG）、错误路径（未知格式 / 缺参 / 非法 base64 / extract 二进制目标）、
resources 与 prompts。
