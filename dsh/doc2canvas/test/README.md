# doc2canvas tests

Run from the bundle directory:

```sh
node test/run.mjs
# or: npm test
```

Suites:

| Suite | Coverage |
|---|---|
| `formats.test.mjs` | source format detection/aliases, image format aliases/extensions/magic, image dimensions parsing, settings/color/range normalization |
| `host.test.mjs` | real DOCX/PDF/XLSX/PPTX/Markdown → all six image formats, settings defaults/bounds, configurable width/height/font/margin/typography/colors, validation errors, custom output/overwrite, PDF export, formats/settings routes, command options, dynamic workspace |
| `client.test.mjs` | client registration, locale, sidebar tab/body slot, settings-driven format options, advanced settings controls, canvas preview/zoom wiring, ARIA |
| `package.test.mjs` | self-contained published-package smoke: PNG + JPEG render, PDF export, formats, settings |

Repository fixtures are small documents from bshubit `tests/data`: `rich.docx`, `rich.pdf`, `multi.xlsx`, `shapes.pptx`. The published tarball omits these fixtures and runs `package.test.mjs` + `client.test.mjs`.

The bundled `tools/win32/docmcp.exe` is the rebuilt engine with multi-format render output (`png/jpeg/gif/bmp/tiff/pnm`) and working canvas width/height/font config.
