# @bshubit/dsh-marker-scan

Code marker scanner for DeepSeek Harness: find TODO / FIXME / HACK / XXX / NOTE / BUG / OPTIMIZE comments across a project, filter them, and jump to the file line.

## What it adds

- A right-sidebar **Code markers** tab: tag chips, path include/exclude, scan button, click-to-open results.
- A model tool `scan_markers` with `tags`, `include`, `exclude`, `max_results` and `timeout_ms`.
- A human command `/markers [tag] [path-substring]`.
- An optional shortcut (`Ctrl+Alt+K` / `Command+Alt+K`) to open the tab.

## Install

```text
Plugins → Add plugin → <bshubit-root>\dsh\marker-scan
# or: plugin_manager install_bundle with the same directory
```

The scanner uses the Session working directory by default. Set `projectRoot` only when you need a different read root.

## Configuration

```yaml
- id: bshubit-marker-scan
  name: '@bshubit/dsh-marker-scan'
  config:
    maxFiles: 20000
    maxFileSize: 1048576
    maxResults: 500
```

## Verify

- `node --check` on `index.js` and `client.js`.
- Host tests: fixture scan, tag filter, path filter, boundary and route permissions.
- Client tests: tab registration, body render, result rows.
- Live DSH: `Tool.listTools` contains `scan_markers`; `sidebar.right.pane.tab` contains `@bshubit/dsh-marker-scan/markers`.

## Scope

Read-only. It skips dependency/build directories and hidden directories, only scans code extensions, and marks results `truncated` when file count, size or the deadline is reached.
