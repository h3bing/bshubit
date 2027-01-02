# Doc2Canvas — Documents to Infinite Canvas Images

**58 document/content formats → unified IR → infinite-canvas long image → PNG / JPEG / GIF / BMP / TIFF / PNM, plus multi-page PDF export.**

Doc2Canvas is an **image-rendering engine for AI agents** exposed as an MCP server. It is not a format converter and not a single Markdown card template: hand it a PDF, Word, PowerPoint, Excel, EPUB, Markdown, HTML, CSV, DXF, Mermaid, SVG or similar input, and it lays the content out on a **fixed-width infinite-canvas page whose height grows with the content**, then returns the picture as MCP image content.

- **Fully offline, single engine**: no browser (no Puppeteer/Chromium), no Office / LibreOffice / Pandoc, no API key, and no upload to a third-party card service.
- **Wide input surface**: 58 formats share one `doc_pipe` unified IR — not just Markdown.
- **Wide output surface**: six bitmap formats per render, plus a multi-page PDF exporter.
- **Controllable layout**: canvas size, page margin, body size, line height, heading sizes, code typography, spacing, list/quote indents and four colors; four built-in presets (`doc`, `wechat`, `xhs`, `dark`).
- **Deterministic**: identical input and parameters produce byte-identical images.

## Server configuration

Stdio (`uvx`, Python ≥ 3.8, Linux x86_64 / Windows x64):

```json
{ "mcpServers": { "doc2canvas": { "command": "uvx", "args": ["bshubit-doc2canvas"] } } }
```

Build from source (without PyPI):

```bash
make docmcp
```

```json
{ "mcpServers": { "doc2canvas": { "command": "<repo>/bin/docmcp" } } }
```

## Components

### Tools

| Tool | Purpose | Key parameters |
|---|---|---|
| `render` | **Main tool**: any document → infinite-canvas long image / knowledge card, returned as MCP `image` content | `from`, `content` or `content_b64`, `format`, `preset`, `w`, `h`, `font`, 17 typography/color params |
| `convert` | Convert between 58 formats; `to=pdf` exports multi-page PDF | `from`, `to`, `content`/`content_b64`, `out?`, `max_chars?` |
| `extract` | Any format → plain text / Markdown | `from`, `to?`, `content`/`content_b64`, `max_chars?` |
| `formats` | List 58 input formats, 6 image outputs, PDF support and presets | — |
| `help` | Manual (workflow, parameters, presets, limits) | `topic?` |

### Resources & prompts

- Resources: `bshubit://doc2canvas/manual`, `bshubit://doc2canvas/tools`, `bshubit://doc2canvas/examples`.
- Prompt: `doc_review` (guides the model through format → render → look → adjust).

## Quick start

Add the server configuration above to any MCP client (Cherry Studio, Claude Desktop, Cursor, Tongyi Lingma, DSH, etc.). The first `uvx` run downloads `bshubit-doc2canvas` from PyPI (~12 MB, engine plus the bundled LXGW WenKai CJK font).

Local checks:

```bash
uvx bshubit-doc2canvas --version
# doc2canvas 0.2.0 (docmcp engine; https://github.com/h3bing/bshubit)
```

## Examples

All payloads travel inside the request (`content` for UTF-8 text, `content_b64` for binary formats such as docx/xlsx/pptx/pdf); no local file paths are required, so the server works in stateless hosted environments.

1. Markdown → Xiaohongshu-style knowledge card (1080 wide, warm paper palette):

```json
{
  "name": "render",
  "arguments": {
    "from": "markdown",
    "preset": "xhs",
    "content": "# Three habits that save hours\n\n- Ship the smallest runnable version first\n- Write decisions into documents\n- Clear your todo list once a day"
  }
}
```

2. Word/PDF/PPT → 1080-wide WeChat-style long image (base64 input):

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

3. Export a multi-page PDF:

```json
{ "name": "convert", "arguments": { "from": "markdown", "to": "pdf", "content": "# Title\n\nBody" } }
```

### `render` parameters

| Parameter | Range / values | Notes |
|---|---|---|
| `from` | one of 58 registered formats | required, e.g. `markdown` / `html` / `docx` / `pdf` / `pptx` / `xlsx` / `epub` / `csv` / `dxf` / `mermaid` / `svg` |
| `content` / `content_b64` | UTF-8 text / base64 | choose one; use `content_b64` for binary inputs |
| `format` | `png` (default) / `jpeg` / `gif` / `bmp` / `tiff` / `pnm` | output image format |
| `preset` | `doc` (default) / `wechat` / `xhs` / `dark` | layout preset; explicit params override preset defaults |
| `w` / `h` | 64–4096 / 64–20000 | canvas width; maximum height (SVG caps at 4096; other formats grow with content up to `h`) |
| `font` | `.ttf` / `.otf` / `.ttc` | defaults to the bundled LXGW WenKai |
| `margin` | 0–400 | page margin in px |
| `body_size` / `line_height` | 8–96 / 80–300 | body text size (px) / line height (%) |
| `h1` / `h2` / `h3` | 8–128 | heading sizes in px |
| `code_size` / `code_line_height` | 8–96 / 80–300 | code text size (px) / line height (%) |
| `heading_space_before` / `heading_space_after` | 0–200 | heading spacing in px |
| `paragraph_space` | 0–200 | paragraph spacing in px |
| `list_indent` / `quote_indent` | 0–200 | list / quote indent in px |
| `text_color` / `page_bg` / `code_bg` / `quote_bar` | `0xRRGGBB` or `#RRGGBB` | text / page background / code background / quote bar colors |

Presets:

| Preset | Canvas | Best for |
|---|---|---|
| `doc` | 800 px wide, neutral white | General document long images / previews |
| `wechat` | 1080 px wide, long-form typography | WeChat Official Account long articles |
| `xhs` | 1080 × 1440 (adjustable `h`), warm paper + terracotta quote bar | Xiaohongshu / knowledge cards |
| `dark` | 800 px wide, dark palette | Dark-theme articles and code notes |

## Supported formats

- **Inputs (58)**: `pdf`, `docx`, `xlsx`, `pptx`, `epub`, `rtf`, `odt`, `ods`, `odp`, `odg`, `markdown`, `html`, `txt`, `rst`, `latex`, `org`, `asciidoc`, `csv`, `tsv`, `json`, `yaml`, `toml`, `xml`, `svg`, `dxf`, `mermaid`, `ics`, `vcf`, `srt`, `vtt`, and more (see the `formats` tool).
- **Image outputs**: `png`, `jpeg`, `gif`, `bmp`, `tiff`, `pnm`.
- **PDF**: `convert {from, to: "pdf"}` (multi-page).

## Limitations (honest boundaries)

- One document renders to **one canvas image**; no page splitting and no free-form whiteboard. PDF export uses a multi-page PDF encoder, separate from the long-image canvas.
- Not supported: WebP output, legacy binary `.doc` / `.xls` / `.ppt`, OCR for scanned/image PDFs.
- The SVG rasterizer draws geometry only (`<text>` is not rasterized); DXF TEXT/MTEXT does not appear in bitmaps; inline Markdown/HTML images are not embedded.
- BMP/TIFF/PNM are uncompressed and can exceed client/gateway response limits; prefer PNG/JPEG and width ≤ 1200 for long images.
- Limits: decoded input up to 32 MiB; inline binary output up to 8 MiB base64.
- Protocol: MCP `2024-11-05`, negotiates `2025-03-26` and `2025-06-18`; stdio with line-delimited JSON-RPC.
- Privacy: fully offline, no network requests, no document uploads — suitable for private documents locally or self-hosted.

## License

- Service: MIT License (bshubit project).
- Bundled font: LXGW WenKai Regular, SIL Open Font License 1.1 (`resource/OFL.txt`).

## Links

- Repository: <https://github.com/h3bing/bshubit>
- Documentation: [`docs/docmcp.md`](https://github.com/h3bing/bshubit/blob/master/docs/docmcp.md)
- Issues: <https://github.com/h3bing/bshubit/issues>
- Contact: h3bing@163.com
