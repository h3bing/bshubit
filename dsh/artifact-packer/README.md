# @bshubit/dsh-artifact-packer

**Artifact packer for DeepSeek Harness** — package a workspace directory into a standard `.zip` archive or a native self-extracting executable (bshubit **BSFX v2**), from chat tools or a right-sidebar panel.

## What it does

- **ZIP mode**: pure-JS ZIP writer (deflate/store), safe relative names, deterministic order, bounded sizes.
- **SFX mode**: uses bshubit `sfxpack` + `sfxstub` to build `[native stub][ZIP payload][128-byte BSFX trailer]`. The result runs, extracts to a fresh temp directory, and launches the chosen entry with arguments and exit code forwarded.
- **Inspection**: `artifact_info` reads ZIP/BSFX metadata without unpacking: entry, description, payload length, CRC32, file list, SHA-256.
- **Sidebar viewer**: source directory, format, output, SFX entry/description, extra excludes, overwrite, pack and inspect.
- **Bounded and atomic**: file/total/entry/depth limits, workspace confinement, output temp file + rename, overwrite opt-in.

The plugin **never executes the packed entry itself**. If you run an SFX executable later, the bshubit stub extracts it under `%TEMP%`/`TMPDIR` (`bsfx-<crc>-<pid>-<rnd>-<attempt>`) and starts the entry. Temp dirs are not removed automatically by the stub.

Full usage, format details and limits: [docs/GUIDE.md](docs/GUIDE.md).

## Tools

| Tool | Use when | Key parameters |
|---|---|---|
| `artifact_pack` | Package a directory into ZIP or SFX | `path`, `format` (`zip`/`sfx`), `output`, `entry` (SFX), `description`, `exclude`, `overwrite`, `timeout_ms` |
| `artifact_info` | Inspect a ZIP/BSFX result | `path`, `limit` |

Example prompts:

```text
把 dist/site 打成 dist/site.zip
把 dist/app 打成自解压程序 dist/app.exe，入口 app.exe，描述“portable demo”
查看 dist/app.exe 的 SFX 信息和文件列表
```

Example calls:

```js
artifact_pack({ path: 'dist/site', format: 'zip' })
artifact_pack({ path: 'dist/app', format: 'sfx', entry: 'app.exe', description: 'portable demo' })
artifact_info({ path: 'dist/app.exe' })
```

### Human command

```text
/pack zip <dir> [output]
/pack sfx <dir> <entry> [output]
/pack info <file>
```

## Install

From a checkout:

```text
dsh plugin --profile <profile> add <bshubit-root>\dsh\artifact-packer
```

Or in DSH Desktop: **Plugins → Add plugin** → choose `dsh/artifact-packer`.

## Configuration

| Field | Default | Meaning |
|---|---|---|
| `projectRoot` | session workspace | Optional read/write root override |
| `maxFileBytes` | `67108864` | Per-file limit (64 MiB) |
| `maxTotalBytes` | `134217728` | Packed source limit (128 MiB) |
| `maxEntries` | `2000` | Maximum files in one package |
| `maxDepth` | `32` | Maximum source directory depth |
| `timeoutMs` | `120000` | `sfxpack` timeout |
| `bshubitRoot` | unset | Alternative bshubit checkout (`bin/sfxpack[.exe]`, `bin/sfxstub[.exe]`) |
| `sfxPack` / `sfxStub` | bundled win32 tools on Windows | Explicit SFX tool paths |

Default excludes: `.git`, `.hg`, `.svn`, `node_modules`, `.temp`, `.cache`, `__pycache__`, `.venv`, `venv`, `.DS_Store`, `Thumbs.db`. Extra excludes are comma-separated names or relative paths. Symbolic links are skipped.

## Limits and notes

- **SFX platform**: bundled `tools/win32/sfxpack.exe` + `sfxstub.exe` are Windows PE64 tools (validated end-to-end on Windows). Linux/macOS SFX requires configured `sfxPack`/`sfxStub` built from bshubit. ZIP mode is cross-platform.
- **BSFX trailer limits**: entry path ≤ 27 UTF-8 bytes; description ≤ 63 UTF-8 bytes.
- **Output location**: must stay inside `projectRoot`; default is a sibling file (`<dir>.zip`/`<dir>.exe`, or `artifact.zip`/`artifact.exe` for the workspace root). Existing output is rejected unless `overwrite=true`.
- **Source exclusions**: `.git`, `node_modules`, `.temp`, caches and OS junk are skipped by default; output file is excluded from its own input.
- **Security**: SFX extracts into a unique temp dir and validates zip entry names (zip-slip protection); the bshubit stub is a native executable, so virus false positives are possible — sign it for public distribution.
- **Temp cleanup**: bshubit SFX v2 stub leaves its extraction directory; clean `%TEMP%/bsfx-*` if needed.
- **License**: MIT (see `LICENSE`). SFX tools come from the bshubit repository (MIT).

## Development

```text
node test/run.mjs
# or: npm test
```

In the repository the full suite runs. The published tarball ships only synthetic tests (`test/package.test.mjs` + `test/client.test.mjs`) so `npm test` works without repository-only fixtures.
