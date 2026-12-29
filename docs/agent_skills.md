# Agent 技能索引（`.agent/skills/`）

> 这些是**过程性技能**，不是任务模式。它们放在 `<ws>/.agent/skills/*.md`，由 `skill_load_dir` 热加载；
> 首行 `allowed_tools:` 由 `tool_guard` **硬执行**（不是提示词）。
> 与 `docs/agent_skill_bs.md`（写 BS 的语言速查）互补：那份讲「怎么写」，这几份讲「怎么审计 / 扩展 / 进化」。

| 技能 | 何时用 | 核心判据 |
|---|---|---|
| `audit` | 审查一段代码 / 模块 / 扩展 | 六条不变式 + 证据格式 + 红线 |
| `runtime-ext` | 新增运行时能力 | BS 优先；只有 OS 边界才 C；新增 extern 五步 |
| `cross-platform` | 新增平台能力 / 排查平台差异 | BS 侧一致；差异进 C `#ifdef`；统一名字 |
| `closed-system` | 新增配置 / 状态 / 密钥 / 临时文件 | 数据不出项目目录；env 不做状态；配置用 JSON |
| `lang-ext` | 考虑新增语法 | 默认不加；两侧同改 + 规范 + 判据 |
| `hub-mount` | 新增 hub 能力 | 选挂载点 + 通用化 + 不用裸指针 |
| `module-style` | 写 / 改 `.bs` | 头注 + 一行一条 + 命名 + 确定性 |
| `evolve` | 自修复 / 自扩展 | 复现 → 定位 → 最小改 → 复验 → 记账 |

## 装载与路由
`bin/bsagent --ws <repo>` 会扫描 `<ws>/.agent/skills/*.md`。`router.bs` 已把过程性关键词映射到这些技能
（`audit` / `lang-ext` / `runtime-ext` / `cross-platform` / `closed-system` / `hub-mount` / `module-style` / `evolve`），
路由命中后由 `prompt_build` 注入；未命中时仍走 `code/doc/image/video/audio/mesh/research/chat`。
关键词取**短语**（如「挂载点」「环境变量」），避免「bshubit」命中 `hub` 这类子串误伤。

## 门禁
`tests/skill_docs_gate.sh`（已进 `tests/all_gates.sh`）：基线 `tests/data/skill_docs.txt` 与磁盘双向一致、
首行 `allowed_tools` 合法、工具名在注册表里、正文非空、索引提到它。

## 红线
技能不能替代 `tool_guard` 的能力边界；`allowed_tools` 是硬上限，不是建议。
