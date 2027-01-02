# bshubit B 工作台

这个插件把 DeepSeek Harness 变成 [bshubit](https://gitee.com/h3bing/bshubit) 的工作台：打开任意 `.bs` 文件即可高亮阅读、诊断、查看大纲和生成的 C，并在同一面板里检查、编译、运行；另有一个测试浏览器标签页、文件右键菜单、快捷键和一份 B 语言技能。智能体则获得 12 个对应的原生工具。

## 界面

- 在右侧文件预览中打开 `.bs` 文件，默认使用 **B 工作台** 渲染器（也可在预览下拉中切回 Plain text）。
- 只读词法高亮覆盖：关键字、类型、字符串、数字、注释、函数名、属性（`@title` 等）和运算符；支持行号、换行开关、文件内行定位与跟随宿主明暗主题。
- 面板工具栏的动作：
  - **检查**：`bin/bshost.exe <source> --check`
  - **编译**：`bin/bshost.exe <source> -o <output>`
  - **运行**：`bin/bshost.exe <source> --run`
- **诊断**：调用 `bin/bslsp.exe` 刷新 `publishDiagnostics`，错误行在行号栏标红并显示消息；面板下方列出问题，点击跳到对应行。
- **大纲**：列出 `bslsp` 的顶层 `fn`/`let`/`const`，点击跳转。
- **C 视图**：调用 `bshost --emit-c` 生成 C99，在 B 源码与生成 C 之间切换；生成 C 也做词法高亮。
- **B 测试**：打开右侧「B 测试」标签页，列出 `tests/cases`、`tests/L1-L3`、`plans` 的用例与金标，支持过滤、运行选中/可见用例、对比 `tests/expected` 并显示首个差异；也可一键运行 `tests/errors` 负例。
- 编译默认输出到 `.temp/dsh-workbench/<源文件名>.exe`；结果面板显示退出码、耗时、输出路径与字节数以及编译器输出。编译的是磁盘上最后一次保存的源文件；运行有超时限制，输出最长 64 KiB。
- 所有路径必须位于当前 Session 工作区内（可用 `projectRoot` 覆盖），HTTP 路由仅允许宿主 owner。

## 入口

- `.bs` 文件右键菜单：用 B 检查 / 编译 / 运行 / 诊断（结果通过宿主 Toast 反馈）。
- 快捷键：`F7` 检查、`F5` 运行、`F8` 诊断当前活动 `.bs` 标签页，`F9` 打开 B 测试页。
- 预览工具栏的「B 测试」按钮打开测试页；也可在右侧边栏的引导页选择「B 测试」。
- 会话输入框的 `/bs` 命令见下。

## 智能体工具

| 工具 | 作用 |
|---|---|
| `bs_check` | 用 `bshost --check` 检查 `.bs` 源文件 |
| `bs_compile` | 用 `bshost -o` 编译到项目根内路径，可选 `--no-arena` |
| `bs_run` | 用 `bshost --run` 编译并运行 |
| `bs_test` | 直接运行 `tests/cases/<name>.bs` 测试用例 |
| `bs_diagnose` | 用 `bin/bslsp.exe` 走 LSP `didOpen`，返回带行列、严重级别的 `publishDiagnostics` |
| `bs_symbols` | 用 `bslsp` 的 `documentSymbol` 列出顶层 `fn` / `let` / `const` 及位置 |
| `bs_emit_c` | 用 `bshost --emit-c -o` 产出 C99，默认写到 `.temp/dsh-workbench/<name>.c` |
| `bs_hover` | 指定行列调用 `bslsp` 的 `textDocument/hover` |
| `bs_definition` | 指定行列调用 `bslsp` 的 `textDocument/definition` |
| `bs_test_list` | 枚举 `tests/cases`、`tests/L1-L3`、`plans` 的用例及金标 |
| `bs_test_errors` | 运行 `tests/errors` 负例，按 `.codes` 校验 E 码 |
| `bs_repl` | 用 `bshost --jit --string` 运行一段 B 源码 |

`source` 可以是相对项目根的路径或项目根内的绝对路径；每次返回退出码、耗时、截断标记与输出。

## 人类斜杠命令

在会话输入框使用 `/bs check|compile|run|diagnose|symbols|emit-c <file.bs>`，不经过模型即可直接执行同一套动作并查看结果。另有：

- `/bs test <name>` 运行一个测试用例并与金标比对
- `/bs test-errors [name]` 运行负例（省略名字则全部）
- `/bs repl <code>` 直接运行一段 B 源码

## B 语言技能

仓库内新增 `dsh/skills/bshubit-b/SKILL.md`，描述 B 语法要点、`bshost`/`bslsp` 命令、测试布局和常见错误。DSH 通过 `.dsh/skills/bshubit-b` junction 发现它，智能体在处理 `.bs` 任务时可加载。

## 配置

在 `cordis.patch.yml` 的 `bshubit-workbench` 行或 Connectors/补丁层调整：

| 字段 | 默认 | 含义 |
|---|---|---|
| `projectRoot` | 当前 Session 工作区 | 可选的读取/写入根覆盖 |
| `bshost` | `bin/bshost.exe` | bshubit 编译器路径；相对路径按 `projectRoot` 解析 |
| `bslsp` | `bin/bslsp.exe` | bshubit 语言服务器路径；相对路径按 `projectRoot` 解析 |
| `defaultTimeoutMs` | `30000` | 检查/编译默认超时（毫秒） |
| `maxOutputBytes` | `65536` | 单次输出保留上限 |

## 边界

- 这是只读高亮预览与编译操作台，不是在线编辑器；保存源文件后点击按钮编译。
- 仅支持本机项目根内的 `.bs` 源文件；不负责 MCP 工具连接（由 `@bshubit/dsh-mcp` 提供），也不自动重构 B 语法解析器。
- 运行/编译的超时会终止子进程树，但编译器或测试自身派生的外部进程若脱离进程组，不由本插件管理。
