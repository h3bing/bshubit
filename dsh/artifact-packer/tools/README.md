# Bundled SFX tools

`tools/win32/sfxpack.exe` and `tools/win32/sfxstub.exe` are the bshubit SFX toolchain
built from the repository:

- `L6-app/sfx/sfx_pack.bs` — directory -> ZIP payload + BSFX v2 trailer
- `L6-app/sfx/sfx_stub.bs` — native self-extracting launcher
- `L4-domain/binary/hub_sfx.bs` — trailer format
- `L4-domain/compression/hub_zip.bs` — ZIP codec

They are MIT-licensed as part of the bshubit repository:
<https://github.com/h3bing/bshubit/tree/master/L6-app/sfx>

Use `bshubitRoot` (expects `bin/sfxpack[.exe]` and `bin/sfxstub[.exe]`) or set
`sfxPack` / `sfxStub` in the plugin config to use other platform builds. The bundled
files are Windows PE64 executables; ZIP mode works on every platform without them.
