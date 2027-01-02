# artifact-packer tests

Run from the bundle directory:

```sh
node test/run.mjs
# or: npm test
```

Suites:

| Suite | What it covers |
|---|---|
| `parser.test.mjs` / `host.test.mjs` | ZIP writer/parser, CRC32, `artifact_pack` ZIP + SFX, `artifact_info`, overwrite/excludes/path limits, route owner/405, `/pack` command, dynamic workspace, Windows SFX end-to-end |
| `client.test.mjs` | client factory registration, locale, sidebar tab/body slot, render fields and keyboard/ARIA wiring |
| `package.test.mjs` | published-package smoke: ZIP pack/info on a temporary workspace, optional SFX pack/info with bundled Windows tools, client registration |

Full repository tests use `test/fixtures/hello.exe` (compiled from `hello.bs`) to run an SFX package end-to-end on Windows. The published tarball omits that Windows binary fixture and only runs the self-contained synthetic smoke tests (`package.test.mjs` + `client.test.mjs`).

## SFX fixture

`test/fixtures/hello.bs` is compiled with bshubit:

```sh
bshost.exe test/fixtures/hello.bs -o test/fixtures/hello.exe
```

It reads `data.txt` from its current directory and prints arguments; the SFX test uses it to verify extraction and argument forwarding.
