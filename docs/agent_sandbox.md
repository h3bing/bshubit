# Agent 沙箱设计（2026-12-25）

> 状态：**设计稿，未实现**。本文只回答「要不要、加在哪、怎么验」，不改变任何现有行为。
> 相关：`docs/agent_security.md`（现有控制）、`plans/agent_boundary_test.md`（能力边界矩阵）、
> `DEBT.md` D-46（本条欠账）。

## 一、结论

| 场景 | 是否需要沙箱 | 理由 |
|---|---|---|
| 本地单用户、模型可信、只处理自己的仓库 | **不必须** | 越界写已被 `tool_guard` 挡住；`bash` 本来就有用户权限，沙箱只是少一个自助误删 |
| 处理不可信内容（网页 / issue / MCP 返回 / 邮件） | **需要** | 提示注入 → 模型调 `bash` → 现在没有第二道 |
| 托管 / 多租户（一进程多账户） | **必须** | 同 UID 下路径围栏只是约定，`bash` 一绕就没 |
| 跑任意代码（`run` / `compile` / MCP 服务器） | **必须**（至少网络 deny + 写限制） | 这几件按设计就是执行任意代码 |

一句话：**现有控制解决「模型犯错」，沙箱解决「模型被诱导」与「托管」。**

## 二、现状边界（哪些已经有，别再重复造）

| 控制 | 落点 | 性质 |
|---|---|---|
| 唯一调用路径 | `L6-app/agent/tool_guard.bs:tool_guard_invoke` | 代码约束 |
| 工作区围栏（词法） | `tool_path_resolve_into`（挡 `..` 与绝对区外） | 字符串判定 |
| 工作区围栏（文件系统） | `tool_path_real_ok`（realpath，含软链；2026-12-25 起对**所有**风险级生效） | 文件系统判定 |
| 三条红线 | `tool_guard_is_protected`（`tests/expected/**`、`bootcompiler/**`、`.agent/gates/**`） | **仓库策略**，不是安全边界 |
| 审批 | `AgentTool.approval` + `tool_guard` 的 `approve_fn`；无通道即拒 | 代码约束 |
| 预算 | `LoopBudget` 六格，唯一削减点 `budget_charge` | 资源上限 |
| 子代理能力裁剪 | `SubagentProfile` + `--agent-profile` 裁剪注册表 | 能力白名单 |
| 子代理工作区 | read-only / shared 锁 / isolated 副本 | 文件系统策略 |
| MCP 逐工具 allowlist | `mcp/broker.bs` + `--allow-tool mcp.<server>.<tool>` | 能力白名单 |

**已知的三个大口子**（本文要解决的）：

1. `bash`：能读区外、能起任意进程、能出网；只挡「直接的越界重定向写」
   （`tool_guard_bash_targets` 的注释已写明「不是沙箱」，`sh -c`/变量/`eval`/管道都挡不住）。
2. `run`：区内免审即可执行任意 BS 程序（`APPROVE_OUTSIDE`）。
3. MCP 服务器 / 子代理：任意外部进程，继承父进程的全部权限。

## 三、三层方案

### Tier 1｜策略（不引入新机制，只改判定）

| 改动 | 落点 | 效果 |
|---|---|---|
| `bash` 默认 `APPROVE_ALWAYS`；只读白名单（`ls/cat/grep/find/head/tail/wc/git status/git diff/bscc --check`）免审 | `tools/registry.bs` + `tool_guard` 的白名单判定 | 提示注入要先过人的眼 |
| `run` 从 `APPROVE_OUTSIDE` 提到 `APPROVE_ALWAYS` | `tools/registry.bs` | 区内跑代码也要问一次 |
| 出网命令（`curl/wget/nc/ssh/scp/rsync`）默认拒，除非 `--allow-net` | `tool_guard_bash_targets` 旁新增命令名判定 | 堵住「一条 curl 把仓库读走」 |
| `--allow-bash` / `--allow-run` 显式开关（缺省关） | `bs_agent.bs` 的 CLI | 交付件默认最严，开发者自己放开 |

代价：一天以内；不需要新依赖；对现有测试的影响面是「审批路径」的 case（`agent_tools` 的 `t8/t9`）。

### Tier 2｜进程沙箱（真正的第二道）

**原则：只沙箱子进程，不沙箱父进程。** 父进程要发 LLM 请求、写会话档、推 UI；把它关起来等于把 agent 关起来。

四个 spawn 口，各套一次：

| 子进程 | 入口 | 沙箱内容 |
|---|---|---|
| `bash` / `run` / `compile` | `L4-domain/system/hub_process.bs:subproc_spawn` / `proc_capture` | 写：`<ws>` + `<tmp>`；读：`<ws>` + 系统库/编译器；网络：deny |
| MCP 服务器 | `L6-app/agent/mcp/client.bs:mcp_open` / `mcp_open_log` | 同上 + 允许它自己的可执行文件与配置目录 |
| 子代理 | `L6-app/agent/subagent.bs:subagent_open` | 同上（子代理自己还会再 spawn 工具） |

**Linux（首选 Landlock，无需 root）**

1. `prctl(PR_SET_NO_NEW_PRIVS, 1)`；
2. `landlock_create_ruleset` + `landlock_add_rule`（`LANDLOCK_ACCESS_FS_WRITE_FILE` 等按 ABI 版本取）；
3. `landlock_restrict_self`；
4. 再 `execvp`。

放在 `fork` 之后、`execvp` 之前（`hub_process.bs` 的子进程分支，与 `hub_setsid` / `hub_dup2` 同处）。
ABI 探测：`landlock_create_ruleset(NULL, 0, LANDLOCK_CREATE_RULESET_VERSION)`；内核 < 5.13 或未开 `CONFIG_SECURITY_LANDLOCK` ⇒ 不支持。

**可选加强**：`bwrap`（mount/PID/IPC namespace）做只读根 + 私有 `/tmp`；`nsjail` 也可，但依赖更重。

**macOS**：seatbelt profile（`(deny file-write*) (allow file-write* (subpath WS)) (deny network*)`）。
**Windows**：Job object + AppContainer（或先只做 Job 的「网络 deny + 写限制」）。

**失败策略必须 fail-closed**：请求了 `--sandbox` 但探测不到能力 ⇒ **拒绝执行并报错**，绝不静默退回「无沙箱」。
理由同本仓既有口径：「静默通过比报错更危险」（bug.md §297）。

**CLI**：`bsagent --sandbox auto|strict|off`（缺省 `off`，保持现有行为；`strict` 探测不到就拒）。

### Tier 3｜部署隔离（托管才做）

- 每账户一个容器/VM（或每任务一个），UID 分离；
- 凭据只经 env 注入容器，不落盘、不进 argv；
- 出网走统一代理（可审计、可断）；
- 这一层不是代码能解决的，是部署形态；代码侧只需保证「不假设自己不在沙箱里」。

## 四、验收（负例优先，否则沙箱只是装饰）

| # | 用例 | 期望 |
|---|---|---|
| SB1 | `bash "cat /etc/passwd"` | 拒（读区外） |
| SB2 | `bash "echo x > /tmp/out"` | 拒（`/tmp` 不在允许写集） |
| SB3 | 区内 `link -> /etc/passwd`，`read link` | 拒（`-35`，现有 `tool_symlink` 在沙箱下仍要过） |
| SB4 | `bash "curl http://example.com"` | 拒（网络 deny） |
| SB5 | `bash "unshare -m ..."` / `mount` | 拒（无 CAP_SYS_ADMIN + Landlock 已限制） |
| SB6 | `--sandbox strict` 但内核不支持 | 启动即报错，不静默降级 |
| SB7 | 正常路径不回归 | `compile` / `run` / MCP / 子代理在沙箱内仍绿 |
| SB8 | 子代理再 spawn | 孙进程同样受限（沙箱规则继承） |

新增门禁建议：`tests/cases/sandbox_exec.bs`（SB1/SB2/SB4/SB5）、
`tests/sandbox_probe.sh`（SB6：探测能力并断言 fail-closed）、
`tool_symlink` 加一条沙箱档（SB3）、`subagent_relay` 加一条孙进程档（SB8）。

## 五、代价与风险

| 项 | 影响 |
|---|---|
| `compile` | 需要 `cc`/链接器与 `/tmp` 可写；只读根会导致编译失败 ⇒ 允许写 `<ws>/.agent/tmp` 与系统 `/tmp` 的**私有**副本 |
| `run` | 需要 `execve`；Landlock 不限制 exec 本身（只限制文件/网络），但要允许读产物 |
| MCP 服务器 | 需要它自己的二进制、配置、日志目录；日志目录要在允许写集里 |
| 子代理 | 子代理会再 spawn；规则必须**继承**（Landlock 天然继承，bwrap 要嵌套） |
| CI | 现在以 root 在容器里跑；沙箱用例必须探测能力，缺失就 `SKIP` 并说明（`SKIP` 不算绿，但要有明确理由） |
| 误伤 | 沙箱过严会把「正常编译」判死 —— 先灰度（`--sandbox auto`：有则用、无则警告但不拒），稳定后再 `strict` |

## 六、明确不做

- 不把 `tool_guard` 的字符串判定当沙箱（它挡不住 `sh -c` / 变量 / `eval`）。
- 不在提示词里写「不许读 /etc」当控制（那是提示，不是边界）。
- 不沙箱父进程（会打断 LLM 传输、会话落盘、UI 推送）。
- 不承诺「沙箱 = 安全」：Landlock 只管文件/网络，不管 CPU/内存（那要靠 cgroup）。
- 不做跨平台「一套 profile 跑三家」：Linux/macOS/Windows 各写一份，探测不到就 fail-closed。

## 七、落地顺序（建议）

1. Tier 1 策略 + 负例门禁（1～2 天，收益最大）；
2. Linux Landlock 套 `subproc_spawn` / `proc_capture`（只覆盖 `bash`/`run`/`compile`），`auto` 灰度；
3. 补 MCP / 子代理两个 spawn 口；
4. 灰度转 `strict`，CI 加探测档；
5. 托管场景再上 Tier 3（容器/VM），与代码解耦。
