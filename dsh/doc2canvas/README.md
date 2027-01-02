# @bshubit/dsh-doc2canvas

**Doc2Canvas for DeepSeek Harness** — one pipeline:

```text
58 document formats → bshubit unified IR → infinite canvas bitmap
  (fixed width, height grows with content) → PNG / JPEG / GIF / BMP / TIFF / PNM
                                   └→ PDF via doc_pipe's PDF encoder
```

Offline, local, no Office/WPS/LibreOffice dependency, no API key.

## Tools

| Tool | Purpose | Key parameters |
|---|---|---|
| `doc2canvas_render` | Document → image on the infinite canvas | `path`, `to`, `width`, `height`, `output`, `format`, `overwrite`, `font`, `margin`, `body_size`, `line_height`, `h1`/`h2`/`h3`, `code_size`, `code_line_height`, `heading_space_before`, `heading_space_after`, `paragraph_space`, `list_indent`, `quote_indent`, `text_color`, `page_bg`, `code_bg`, `quote_bar` |
| `doc2canvas_pdf` | Document → multi-page PDF | `path`, `output`, `format`, `overwrite` |
| `doc2canvas_formats` | List doc formats (58), image formats/aliases, PDF support | — |

Example prompts:

```text
把 report.pdf 渲染成 JPEG 画布图，宽度 1200
把 slides.pptx 渲染成 PNG，再导出 PDF
列出 Doc2Canvas 支持的所有格式
```

Tool examples:

```js
doc2canvas_render({ path: 'report.pdf', to: 'jpeg', width: 1200 })
doc2canvas_render({ path: 'docs/spec.docx', to: 'png', output: 'out/spec.png' })
doc2canvas_render({ path: 'docs/spec.docx', to: 'png', width: 1000, font: 'fonts/SourceHanSans.otf', margin: 48, body_size: 18, line_height: 170, text_color: '#202124', page_bg: '#FAFAFA' })
doc2canvas_pdf({ path: 'report.pdf', output: 'out/report.pdf' })
doc2canvas_formats({})
```

### Human command

```text
/doc2canvas render <path> [png|jpeg|gif|bmp|tiff|pnm] [output] [key=value ...]
/doc2canvas pdf <path> [output]
/doc2canvas formats
```

Style options are positional and accept `key=value` (for example
`width=1200 margin=48 body_size=18 font=fonts/SourceHanSans.otf text_color=#202124`).

### Sidebar

Open **Doc2Canvas (IR → images / PDF)**. Choose a document, image format, canvas width/height, optional output paths, then **Render image** or **Export PDF**. **Advanced settings** exposes font, page margin, body/heading/code sizes, line heights, spacing, list/quote indents and colors, with a **Reset to defaults** button. Defaults and ranges come from the host settings endpoint, not client constants. The rendered result shows a zoomable canvas preview (Fit / 50% / 100%), path, dimensions, bytes and SHA-256.

## Image formats

| `to` | Aliases | Extension | MIME |
|---|---|---|---|
| `png` | — | `.png` | `image/png` |
| `jpeg` | `jpg` | `.jpg` / `.jpeg` | `image/jpeg` |
| `gif` | — | `.gif` | `image/gif` |
| `bmp` | — | `.bmp` | `image/bmp` |
| `tiff` | `tif` | `.tif` / `.tiff` | `image/tiff` |
| `pnm` | `ppm`, `pgm`, `pbm` | `.pnm` / `.ppm` / `.pgm` / `.pbm` | `image/x-portable-anymap` |

WebP is **not** implemented (no WebP codec in bshubit yet).

## Document formats

Call `doc2canvas_formats` for the authoritative 58-format list. Highlights: `pdf`, `docx`, `xlsx`, `pptx`, `epub`, `rtf`, `odt`, `ods`, `odp`, `odg`, `markdown`, `html`, `txt`, `rst`, `latex`, `org`, `asciidoc`, `csv`, `json`, `yaml`, `toml`, `xml`, `svg`, `dxf`, `mermaid`, `ics`, `vcf`, `srt`, `vtt`.

Legacy `.doc` / `.xls` / `.ppt` and image OCR (`.png` / `.jpg`) are not handled by this engine. Encrypted PDFs and unsupported conversion pairs return explicit errors.

## Why Doc2Canvas

- **Core reuse**: bshubit `renderdocpipe` already performs IR → infinite canvas bitmap; bshubit image codecs already cover PNG/JPEG/GIF/BMP/TIFF/PNM; `pdf_encode` already produces multi-page PDF from IR.
- **We wired the exits**: the plugin (and updated docmcp engine) exposes format, width/height, font, page margin, typography sizes/spacing and colors, and maps them to the layout renderer and image/PDF codecs.
- **Model + human**: tools, `/doc2canvas` command and sidebar panel share one implementation.
- **Workspace-safe**: input/output confined to `projectRoot`; atomic output with backup restore; render previews are deterministic and overwrite-safe under `renderDir`; custom outputs and PDFs require `overwrite=true`.

## Install

From a checkout:

```text
dsh plugin --profile <profile> add <bshubit-root>\dsh\doc2canvas
```

Or **Plugins → Add plugin** → `dsh/doc2canvas`.

## Configuration

| Field | Default | Meaning |
|---|---|---|
| `projectRoot` | session workspace | Optional workspace root override |
| `maxFileBytes` | `25165824` | Source size limit (24 MiB; docmcp decoded input cap 32 MiB) |
| `renderDir` | `.temp/dsh-doc2canvas/render` | Default image output directory (must stay inside `projectRoot`) |
| `timeoutMs` | `120000` | docmcp call timeout |
| `bshubitRoot` | unset | Use `bin/docmcp[.exe]` from a bshubit checkout |
| `docmcp` | bundled win32 tool | Explicit docmcp executable path |
| `font` | bundled LXGWWenKai | Render font path (relative to workspace/plugin bundle; absolute paths stay inside those roots by default) |
| `allowExternalFonts` | `false` | Allow absolute font paths outside the workspace/plugin bundle (for example system fonts) |
| `defaultImageFormat` | `png` | Default `to` when omitted |
| `width` / `height` | `800` / `6000` | Default canvas width / maximum height |
| `maxWidth` / `maxHeight` | `4096` / `20000` | Configurable upper bounds (clamped to renderer limits) |
| `margin` | `32` | Page margin in pixels (0..400) |
| `bodySize` | `16` | Body text size (8..96) |
| `lineHeight` | `160` | Body line height percentage (80..300) |
| `h1` / `h2` / `h3` | `32` / `24` / `20` | Heading sizes (8..128) |
| `codeSize` / `codeLineHeight` | `14` / `150` | Code text size / line height percentage |
| `headingSpaceBefore` / `headingSpaceAfter` | `18` / `10` | Heading spacing (0..200) |
| `paragraphSpace` | `12` | Paragraph spacing (0..200) |
| `listIndent` / `quoteIndent` | `24` / `20` | List / quote indent (0..200) |
| `textColor` / `pageBg` / `codeBg` / `quoteBar` | `#1F2328` / `#FFFFFF` / `#F2F3F5` / `#C9CDD4` | Rendering colors (`#RRGGBB` or `0xRRGGBB`) |

## Limits and notes

- One document → one canvas bitmap. Multi-page/slide/sheet splitting is not implemented yet; PDF output preserves multiple pages via doc_pipe.
- Canvas dimensions are configurable: defaults `800 × max 6000`, per-call or plugin-configured bounds up to the renderer limits `4096 × 20000`. Very large uncompressed formats (BMP/TIFF/PNM) can exceed the MCP response cap; lower width/height or use PNG/JPEG for large canvases.
- Output names under `renderDir` hash the font and all layout settings, so changing a setting produces a new deterministic filename instead of silently overwriting a different look.
- The default render font is bundled at `tools/resource/LXGWWenKai-Regular.ttf` (OFL), so rendering does not depend on the host process's working directory.
- Font paths passed by tools must resolve inside the workspace or plugin bundle unless `allowExternalFonts: true` is configured.
- Scanned/image PDFs are not OCR'd; render the page image and use a vision model.
- Bundled `tools/win32/docmcp.exe` is Windows PE64; non-Windows users configure `docmcp` / `bshubitRoot`.
- License: MIT (see `LICENSE`). docmcp engine comes from bshubit (MIT).

## Development

```text
node test/run.mjs
# or: npm test
```

Full repository tests: `formats.test.mjs` + `host.test.mjs` + `client.test.mjs` (real DOCX/PDF/XLSX/PPTX fixtures, all 6 image formats, configurable width/height/font/margin/typography/colors, PDF export, settings/style routes, command options). The published tarball runs `package.test.mjs` + `client.test.mjs`.

Full guide: [docs/GUIDE.md](docs/GUIDE.md).
Deep test report (58 formats × 6 images, PDF, layout/style, known limits): [docs/DEEP-TEST.md](docs/DEEP-TEST.md).
