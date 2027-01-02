# Bundled docmcp engine (Doc2Canvas build)

`tools/win32/docmcp.exe` is the bshubit document engine rebuilt with Doc2Canvas support:

- `render` accepts `format`: `png` (default), `jpeg`, `gif`, `bmp`, `tiff`, `pnm` and returns the matching MIME type
- `render` forwards canvas width/height/font as a JSON config to `renderdocpipe` (fixes the previous struct/config mismatch where options were ignored)
- `render` also accepts `margin`, `body_size`, `line_height`, `h1`/`h2`/`h3`, `code_size`, `code_line_height`, `heading_space_before`, `heading_space_after`, `paragraph_space`, `list_indent`, `quote_indent`, `text_color`, `page_bg`, `code_bg` and `quote_bar`, all mapped into the same JSON config
- `convert` can write PDF through `doc_pipe`'s PDF encoder

Built from `L6-app/agent/mcp/docmcp.bs` (with `docmcp_lib.bs`), `L5-pipe/doc_pipe.bs`, `L5-pipe/renderdocpipe.bs`, and the image codecs in `L4-domain/codec/image/`.

`tools/resource/LXGWWenKai-Regular.ttf` is the bundled default render font (from bshubit `resource/`, with its OFL license in `tools/resource/OFL.txt`). The plugin passes it explicitly as the docmcp `font` option, so rendering does not depend on the host process's current working directory. Override with the plugin `font` config if needed.

MIT-licensed as part of bshubit: <https://github.com/h3bing/bshubit>
