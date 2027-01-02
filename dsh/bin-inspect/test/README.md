# bin-inspect tests

Run from the bundle directory:

```sh
node test/run.mjs
# or: npm test
```

`run.mjs` runs the available suites serially and fails if any suite fails. In the repository it runs the three Windows-fixture suites plus `client.test.mjs`; the published npm package ships only the synthetic fixtures, so `run.mjs` automatically falls back to `package.test.mjs` plus `client.test.mjs`. This keeps `npm test` working in both layouts without redistributing Windows system binaries.

| Suite | What it covers |
|---|---|
| `parser.test.mjs` | PE32/PE64, DLL exports, .NET metadata streams + type/method table counts, Authenticode certificates, version/manifest, dialogs/menus/string tables/accelerators, ELF64/ELF32-BE, Mach-O/Fat, COFF object + symbols, `.lib` archive, truncated/unknown inputs, strings, hexdump |
| `host.test.mjs` | eleven `bin_*` tools, resources, PNG render, bounded streaming objdump disassembly, Windows Authenticode verify (signed/unsigned + timestamp fields), parse cache hit/LRU, symbols query beyond the default output limit, scan text/JSON/CSV output, PE/ELF/Mach-O/COFF header precision, truncated/invalid/unknown status, include_unknown filtering, COFF false-positive gate, COFF/archive info, `renderDir` escape rejection, route owner/405/400/symbols/scan, `/bin` command, dynamic Session workspace |
| `render.test.mjs` | PNG signature/dimensions, section layout, entropy heatmap, ICO/DIB decode, icon PNG |
| `client.test.mjs` | client plugin registration, locale, tab/body slots, shortcut, header/tab render |

## Fixtures

- `fixtures/synthetic/elf64.elf`, `elf32be.elf`, `macho64.bin`, `fatmacho.bin`, `truncated-*`, `text.txt` are synthetic checked-in fixtures.
- `fixtures/pe/pe64.exe` is `bshost.exe`; `pe32.exe` is the SysWOW64 Notepad (32-bit); `libtcc.dll` is the bshubit TCC runtime.
- `fixtures/resources/*` are copied from Windows system binaries for real PE resource, .NET and Authenticode coverage: Notepad (version/manifest), `cliconfg.exe` (icons/dialog), `fsquirt.exe` (dialogs/strings), `appverifUI.dll` (menus), `AddInUtil.exe` (.NET + signed).

The Windows system fixtures make the suite Windows-only; the parser itself is cross-platform and can be tested with the synthetic set plus any local PE/ELF/Mach-O.

## Updating fixtures

```sh
node test/make-fixtures.mjs
```

This regenerates `coff.obj` and `archive.lib`. Keep the copied Windows binaries small and under the repository size policy; do not add large installers.

## Published package

The npm tarball includes `test/run.mjs`, `test/package.test.mjs`, `test/client.test.mjs`, `test/fixtures/synthetic/` and this README. The full parser/host/render suites and `fixtures/pe/` + `fixtures/resources/` remain repository-only.
