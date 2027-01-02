# @bshubit/dsh-workbench

DeepSeek Harness workbench bundle for [bshubit](https://gitee.com/h3bing/bshubit).

## What it adds

- **`.bs` document workbench** in the right Sidebar: read-only syntax highlighting, line numbers, wrap, source-line navigation, inline diagnostics with a Problems list, an outline, a generated-C view, and Check / Build / Run / Diagnose buttons with an output panel.
- **B tests tab**: case browser over `tests/cases`, `tests/L1-L3` and `plans`, baseline comparison against `tests/expected`, and one-click negative-test runs.
- **Entry points**: `.bs` file context-menu actions, shortcuts (`F7` check, `F5` run, `F8` diagnose, `F9` tests), and a guide-page entry for the tests tab.
- **Native Host tools** for the agent: `bs_check`, `bs_compile`, `bs_run`, `bs_test`, `bs_diagnose`, `bs_symbols`, `bs_emit_c`, `bs_hover`, `bs_definition`, `bs_test_list`, `bs_test_errors`, `bs_repl`.
- **Human slash command**: `/bs check|compile|run|diagnose|symbols|emit-c <file.bs>`, `/bs test <name>`, `/bs test-errors [name]`, `/bs repl <code>`.
- **B language skill**: `dsh/skills/bshubit-b/SKILL.md` documents syntax, commands and the test layout for agents (`.dsh/skills/bshubit-b` is a junction to it for DSH discovery).
- **Owner-only workbench action route** `/api/bshubit/workbench` used by the preview buttons.

All paths are confined to the Session working directory (or the optional `projectRoot` override); `bshost`/`bslsp` default to `bin/` under it. Compile/run have bounded time and bounded output. Compilation works on the saved source file.

## Install

The bundle is installed into the current profile as a local linked package (see `cordis.patch.yml` for paths):

```text
Plugins → Add plugin → <bshubit-root>\dsh\bshubit-workbench
# or let the agent call plugin_manager install_bundle with the same directory
```

After install, open any `.bs` file from the workspace files sidebar; the preview automatically uses **B workbench** (also selectable from the preview renderer menu).

## Configuration

Edit the `bshubit-workbench` row in the profile patch:

```yaml
- id: bshubit-workbench
  name: '@bshubit/dsh-workbench'
  config:
    defaultTimeoutMs: 30000
    maxOutputBytes: 65536
```

## Verify

Host module tests (tools, route permissions/boundaries, slash command) and Client module tests (registration, tokenizer, path parsing, component tree) live under `.temp/dsh-integration/` in the workbench checkout. Runtime verification uses the live DSH `Slots` and `Tools` inspectors; browser screenshot verification requires desktop access.

See `docs/DETAIL.md` for the user-facing detail document shown in Plugins.
