# 代码标记扫描

在项目树里扫描代码注释中的 **TODO / FIXME / HACK / XXX / NOTE / BUG / OPTIMIZE** 标记，按标签与路径过滤，点击跳到文件行。适合日常维护、交接和「把欠账翻出来」的场景。

## 用法

- 右侧边栏的引导页选择「代码标记」，或按 `Ctrl+Alt+K`（macOS 为 `Command+Alt+K`）打开标签页。
- 顶部切换标签、输入「路径包含 / 排除路径」，点 **扫描**。
- 点击任意结果，会在右侧预览中打开对应文件并定位到行。
- 会话输入框输入 `/markers [tag] [path]`，例如 `/markers FIXME tests`。

## 智能体工具

`scan_markers`：扫描配置的项目根，返回按标签统计的数量与 `文件:行:列` 列表。参数：

| 参数 | 说明 |
|---|---|
| `root` | 项目根内的子目录，默认项目根 |
| `tags` | 标签数组，默认全部 |
| `include` | 路径包含的子串（不区分大小写） |
| `exclude` | 逗号分隔的排除子串 |
| `max_results` | 返回上限（1..5000，默认 500） |
| `timeout_ms` | 扫描截止（默认 60000） |

## 配置

| 字段 | 默认 | 含义 |
|---|---|---|
| `projectRoot` | 当前 Session 工作区 | 可选的扫描根覆盖；省略时使用会话工作目录 |
| `maxFiles` | `20000` | 单次最多检查的文件数 |
| `maxFileSize` | `1048576` | 跳过的单文件大小（字节） |
| `maxResults` | `500` | 默认结果上限 |

## 边界

- 只读扫描，不修改文件；不执行被扫描的代码。
- 跳过常见依赖与产物目录（`node_modules`、`.git`、`dist`、`build`、`out`、`bin`、`attic`、`resource`、`tcc` 等）以及隐藏目录。
- 只扫描代码扩展名（`.bs`、`.c`、`.py`、`.js`、`.ts`、`.rs`、`.go`、`.java`、`.sh` 等），不扫描 Markdown/JSON。
- 文件过大、超过数量上限或扫描超时时，结果标记为 `truncated`。
- HTTP 路由仅允许宿主 owner；所有路径限制在 `projectRoot` 内。
