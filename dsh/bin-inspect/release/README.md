# @bshubit/dsh-bin-inspect 0.1.0

DSH binary inspector release for local/tarball distribution. No npm account is required.

## Download

- Package: `bshubit-dsh-bin-inspect-0.1.0.tgz` (80,181 bytes)
- SHA-256: `EA46DE353D6A62EFEA7F2E072940870FA289CA24D209F7E511EC2017160CBC17`
- DSH compatibility: `>=0.4.0-rc.2 <0.5.0-0`

## Install

From the repository checkout:

```text
dsh plugin --profile <profile> add <bshubit-root>\dsh\bin-inspect
```

From this tarball:

```text
dsh plugin --profile <profile> add <bshubit-root>\dsh\bin-inspect\release\bshubit-dsh-bin-inspect-0.1.0.tgz
```

In DSH Desktop, open **Plugins → Add plugin** and choose the `dsh/bin-inspect` directory when using the checkout.

## Verify

```sh
node dsh/bin-inspect/test/run.mjs
```

From the unpacked tarball, the same command runs the self-contained package smoke tests plus client tests. Repository-only Windows-fixture tests stay in the bshubit repository.

## Notes

- Analysis is read-only: binaries are never executed and no network requests are made.
- `bin_render` writes PNG files only under `renderDir` (default `.temp/dsh-bin/render` inside the workspace).
- `bin_disasm` needs `objdump` on PATH or configured; `bin_verify` requires Windows.
- License: MIT (see `LICENSE` inside the tarball).
- Source: <https://github.com/h3bing/bshubit/tree/master/dsh/bin-inspect>

## Publish to a registry later

The npm registry was not used for this release because no npm account was available. The package manifest is already prepared for a future `pnpm publish --access public` after configuring a registry account/token and scope permissions.
