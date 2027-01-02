# @bshubit/dsh-bin-inspect

Read-only **PE / ELF / Mach-O / COFF / archive** inspector for DeepSeek Harness: headers, sections, imports/exports, symbols, dynamic dependencies, version info, icons, embedded manifests, strings and hex dumps — in a sidebar viewer plus eleven model tools.

> Keywords: `binary`, `PE`, `ELF`, `Mach-O`, `executable`, `reverse engineering`, `imports`, `exports`, `symbols`, `sections`, `entropy`, `version info`, `icon`, `manifest`, `strings`, `hexdump`, `dependencies`, `signature`, `overlay`.

![Section layout](docs/visuals/sections.png)

![Entropy heatmap](docs/visuals/entropy.png)

## Contact and repositories

- Contact: **h3bing@163.com**
- Main repository: <https://github.com/h3bing/bshubit>
- China mirror: <https://gitee.com/h3bing/bshubit>

The plugin lives in `dsh/bin-inspect/` of the bshubit repository.

## Why use it

- See what a binary is before running it: PE32/PE32+, ELF32/64 (LE/BE), Mach-O 32/64 and Fat/Universal.
- Answer dependency questions without `dumpbin`/`objdump`: PE import modules, ELF `DT_NEEDED`/`RPATH`/`RUNPATH`, Mach-O dylibs.
- Check release facts: version strings, company, original filename, icon groups, embedded manifest execution level/DPI/supportedOS, signature presence, overlay size.
- Analyzed binaries are never executed and no network requests are made. `bin_render` writes PNG files only under `renderDir` (default `.temp/dsh-bin/render`, inside the workspace); `bin_disasm` and `bin_verify` run local external tools on the selected file. Files outside `projectRoot` are rejected.

## Install

No npm account is required. Use a checkout or the release tarball.

### From a checkout (recommended)

```text
Plugins → Add plugin → <bshubit-root>\dsh\bin-inspect
# or: plugin_manager({ action: 'install_bundle', target: 'E:\\bshubit\\dsh\\bin-inspect' })
# CLI:
dsh plugin --profile <profile> add <bshubit-root>\dsh\bin-inspect
```

### From the release tarball

```text
dsh plugin --profile <profile> add <path>\release\bshubit-dsh-bin-inspect-0.1.0.tgz
```

In the bshubit repository checkout, the prebuilt tarball and its checksum are under `release/` (`bshubit-dsh-bin-inspect-0.1.0.tgz` and `README.md`).

After install, open the right-sidebar guide and pick **Binary inspector**, or press `Ctrl+Alt+B` (`Command+Alt+B` on macOS). The viewer starts with an empty path prompt: enter a workspace-relative path or click **Scan project** to find binaries.

## What it adds

- **Sidebar viewer**: Overview, Sections, Imports, Exports, Symbols, Strings, Resources, Anomalies, Visual, Hex. The overview shows certificate-table summary and a one-click Windows **Verify signature** button; click a section/string to jump to its file offset.
- **Visual mode**: pure-JS PNGs for section layout, entropy heatmap and icon/bitmap rendering; `bin_render` saves the image and returns its path so a multimodal model can open it with `read_image`.
- **Deep model view**: platform/OSABI, PE checksum verification, security flags (ASLR/DEP/CFG/SEH), per-module import counts, delay imports, relocation counts, ELF symbol versions/relocation types, .NET metadata streams plus type/method table counts, toolchain/Rich-header hints, resource table, overlay and structured anomalies.
- **GUI resources**: dialogs, menus, accelerators and string tables decode to JSON (controls, menu items, key/command tables, string IDs); icons, cursors, bitmaps, fonts and RC data can be returned as Base64.
- **Model tools**: `bin_scan`, `bin_info`, `bin_sections`, `bin_symbols`, `bin_deps`, `bin_strings`, `bin_hexdump`, `bin_resources`, `bin_render`, `bin_disasm`, `bin_verify`.
- **Human command**: `/bin info|sections|symbols|deps|strings|hexdump|resources|render|disasm|verify <path>`, `/bin scan [root]`.
- **Project scan** by header probe (`MZ`, ELF class/endian, Mach-O magic/fat count, COFF, `!<arch>`) and executable/object extensions; labels include PE32/PE64, ELF32/ELF64, Mach-O32/64/fat, COFF32/64, Archive, truncated/invalid status. Clicks inspect the file.
- **Structured scan output**: `bin_scan` supports `output: "json" | "csv" | "text"` and `include_unknown: false`; JSON carries summary stats and `by_format`, each file carries machine/endian/kind/status fields.

### Tool cheat sheet

| Tool | Use when | Key parameters |
|---|---|---|
| `bin_scan` | You do not know which files exist | `root`, `timeout_ms`, `output`, `include_unknown` |
| `bin_info` | One file, full profile | `path` |
| `bin_sections` | You need section addresses/offsets | `path` |
| `bin_symbols` | Find a symbol/import/export by name | `path`, `query`, `limit` |
| `bin_deps` | Only dependencies matter | `path` |
| `bin_strings` | URLs, paths, error text, debug leftovers | `path`, `min_length`, `limit` |
| `bin_hexdump` | Inspect exact bytes at an offset | `path`, `offset`, `length` |
| `bin_resources` | List/decode GUI resources | `path`, `type`, `name`, `include_base64`, `max_bytes` |
| `bin_render` | Render PNG visualisation | `path`, `mode`, `include_base64` |
| `bin_disasm` | Entry-point instruction view (external `objdump`) | `path`, `limit`, `timeout_ms` |
| `bin_verify` | Windows Authenticode status (external OS verifier) | `path` |

Paths are relative to the configured project root (or absolute inside it). `offset` is 0-based bytes; `limit` is row count; `length` is bytes (hexdump caps at 65536). Full conventions are in `docs/GUIDE.md`.

## Configuration

| Field | Default | Meaning |
|---|---|---|
| `projectRoot` | session working directory | Optional read-root override; omit to use the Session workspace |
| `maxFileBytes` | `134217728` | Reject files larger than this (128 MiB) |
| `maxScanFiles` | `2000` | Maximum files returned by `bin_scan` |
| `renderDir` | `.temp/dsh-bin/render` | PNG output directory; must stay inside `projectRoot` |
| `cacheEntries` | `4` | Parsed-file cache entries (0 disables) |
| `cacheMaxBytes` | `16777216` | Maximum file size admitted to the cache |
| `objdump` | `objdump` | External disassembler executable used by `bin_disasm` |
| `signatureVerifier` | `powershell.exe` | PowerShell executable used by `bin_verify` |

```yaml
- id: bshubit-bin-inspect
  name: '@bshubit/dsh-bin-inspect'
  config:
    maxFileBytes: 134217728
    maxScanFiles: 2000
    renderDir: .temp/dsh-bin/render
    cacheEntries: 4
    cacheMaxBytes: 16777216
    objdump: objdump
    signatureVerifier: powershell.exe
```

## Limits

- PE signatures are parsed from the PKCS#7 certificate table (subject/issuer/serial/validity), but the certificate chain, timestamp and revocation are **not verified**.
- No built-in disassembler/decompiler; `bin_disasm` shells out to `objdump` when available, and `bin_verify` requires Windows.
- PE resources parse version info (including multiple language tables), icon groups, manifests, dialogs, menus with submenus, accelerators and string tables; binary resources can be returned as Base64.
- Fat Mach-O lists every architecture and parses each slice's detail fields.
- Parsed results are cached by path + size + mtime (4 entries / 16 MiB by default, configurable) with LRU refresh and stale-key cleanup.
- `bin_disasm` streams and stops after enough lines; it never returns the full disassembly in the API payload.

## Development

```text
node --check index.js
node --check client.js
node --check lib/formats.js
```

Tests live in `test/`: run `npm test` (or `node test/run.mjs`). In the repository the suites cover parser fixtures (PE32/PE64, ELF, Mach-O/Fat, COFF/archive), host tool/route/cache/security tests, render tests and client registration tests. The published npm package ships a self-contained synthetic smoke suite plus client registration tests, so `npm test` works in both layouts. See `test/README.md`.

## License and contact

MIT License. See [LICENSE](LICENSE) or the bshubit repository. Contact: **h3bing@163.com**.
