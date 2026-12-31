# L6-app — 应用层

> 最新逐模块读数见 [`docs/hub_audit_modules.md`](../docs/hub_audit_modules.md)（自动生成）。

> 层级：L6（应用层，最高层）
> 职责：把「模型是主体、程序是模型的执行环境」这条范式判断落成三个可运行的子系统
> 当前载体：`agent/`（智能体 + `agent/mcp/` 十个 MCP 交付件：sdfmcp / imagemcp / audiomcp / videomcp / guimcp / gismcp / binmcp / docmcp / cadmcp（特征树建模）/ stepmcp（STEP 底层内核），**已落地**）· `compiler/`（编译器宿主 bshost / 语言服务 bslsp，**已落地**）· `gui/`（投影壳：app / 窗口 / 无头客户端**已落地** `gui_app.bs` / `gui_window.bs` / `bs_client.bs`；真窗口后端在 `L4-domain/gui/gui_backend.bs`）· `sfx/`（自解压工具链 sfxstub / sfxpack，**已落地**）

---

## 一、应用层的定位

前五层回答的是「数据如何被表示」，L6 回答的是「**谁在用它**」。范式文档第二部分
给出的主体转移，在本层的形态是：

```
传统范式    人 ──操作──▶ 程序 ──读写──▶ 数据            程序是主体
AI  范式    人 ──发起──▶ agent ──读写──▶ Hub ──投影──▶ GUI    模型是主体，其余是环境
```

于是本层三个子系统各有其范式身份，**没有一个是"应用主体"**：

| 子系统 | 范式身份 | 判据 |
|--------|----------|------|
| `agent/` | **主体** | 它决定下一步做什么、产出什么；其余全部为它服务 |
| `compiler/` | 辅助工具（校验器 + 执行器） | 核心指标是「生成代码一次通过」与「失败信息能让模型自改」 |
| `gui/` | 辅助工具（状态的投影） | 无状态、无业务真相，界面由 agent 选模板 + 填充 |

**三条不变式**（本层任何改动都要守住）：

1. **不定义新的基础数据表示**——一切数据仍是 L1～L5 的 Hub；L6 只组合，不另立通货。
2. **只向下依赖**——L1～L5 任何模块禁止 import L6；子系统之间允许显式组合，但必须在文件头 `@depends` / `@related` 声明。
3. **红线写在代码里，不写在提示词里**——权限、预算、围栏、计划校验一律是可执行、可门禁判定的函数（`hub.md` §九点五 A3/A4/A5）。

---

## 二、三个子系统一览（段位与形状权威）

| 子系统 | 目录 | 类型段位 | 形状权威 | 状态 |
|--------|------|----------|----------|------|
| 智能体 | `L6-app/agent/` | 1200 ～ 1240 | [`agent/README.md`](agent/README.md) | **已落地**（§十三 A2UI 投影契约**也已落地**：`agent_show` 在 `agent_verbs.bs:115`、`agent_progress` 在 `ui_stream.bs:184`，渲染管道目标 `"a2ui"` 在册于 `render_pipe.bs:484`；门禁 `agent_ui_show` / `agent_ui_stream` / `agent_ui_tpl` / `agent_ui_event` 四道。★此前本行写「未落地」，是 §118 那一族：契约、实现、门禁三件都在，只有清单没跟上，2026-10-31 改正） |
| 编译器 | `L6-app/compiler/` | 1100 ～ 1130 | 各 `.bs` 文件头 + `README.md` §六 | **已落地**（bshost / bslsp） |
| 界面壳 | `L6-app/gui/` | 1300 ～ 1320 | [`gui/README.md`](gui/README.md) | app / 窗口 / 无头客户端已落地（`gui_app.bs` / `gui_window.bs` / `bs_client.bs`，8 只 / 7,965 行）；真窗口后端（Win32 / X11）在 `L4-domain/gui/gui_backend.bs`；★`gui_eventq.bs` / `gui_frame_loop.bs` **未单独成模块**（事件路由在 `gui_app_route` 与 `gui_interact.bs`，帧循环在 `gui_app_run`；`core.bs` 已登记 `HUB_GUI_EVENTQ=1303`） |

注意两处易混：

- `HUB_IR`（1110）是**编译期**中间表示，与运行时的统一内部表示 `HUB_IR_NODE/ARENA/MODEL`（22/23/24，L2 `hub_ir.bs`）**不同名不同物**。
- GUI 的**领域能力**（控件、排版、主题、图标、后端）落 `L4-domain/gui/`（1000～1020），本层只放**壳**（app / 窗口 / 帧循环 / 事件队列）。理由见 `gui/README.md` §十四 G1。

---

## 三、agent —— 主体

对外只有动词，Agent 不接触裸文本与裸 socket：

| 动词 | 走向 | 状态 |
|------|------|------|
| `agent_read(a, src, fmt)` | 文档管道入 → `HubIrModel` 句柄入会话上下文 | 已落地 |
| `agent_edit(model, handle, text)` | IR 原语（自动记编辑日志） | 已落地 |
| `agent_render(model, target, out)` | 渲染管道出 | 已落地 |
| `agent_send_model(model, proto, conn)` | json 编码 → 网络管道出 | 已落地 |
| `agent_show(...)` / `agent_progress(...)` | 渲染管道 target `"a2ui"` → UI 树帧下发 | **已落地**（`agent_verbs.bs:115` / `ui_stream.bs:184`；管道目标注册在 `render_pipe.bs:462`+`:484`；契约见 `agent/README.md` §十三；门禁 `agent_ui_show` / `agent_ui_stream` / `agent_ui_tpl` / `agent_ui_event`。★此前写「未落地」，2026-10-31 实测改正） |

内部四条纪律，每条都有门禁对号：

- **唯一调用路径**：`tool_guard_invoke` 一条链走完 查表 → enabled → 预算 → 红线 → 审批 → `call_fn` → 截断。十一件工具（read / write / edit / bash / compile / api_lookup / api_detail / plan / mail_send / mail_read / notify）没有第二条入口，绕开这条链 = 门禁直接红。
- **预算与审批**：`LoopBudget` 六格、唯一削减点 `budget_charge`；审批**超时即拒**（不允许 fail-open）。
- **计划校验是代码**：`tree_validate_plan` 先 re-plan 一次，仍失败降级扁平并记 `plan_rejected`，禁止静默继续。
- **收尾门**：改动类目标「写过却没编译通过」不放行，两次提醒即判负；只读类目标不受此门约束。

API 供给走检索式四层注入（裁决 A1：否决微调）：L0 能力地图 / L1 `api_lookup` / L2 import 图预取 / L3 编译器兜底。

## 四、compiler —— 校验器与执行器

编译器在范式里降级为工具，但它的两项职责直接决定生成成功率，所以纪律反而最硬：

| 可执行 | 入口 | 说明 |
|--------|------|------|
| `bshost` | `L6-app/compiler/bs_host.bs` | 经 L5 `compile_pipe` 提供 check / c / exe（内部 libtcc）/ jit 四阶段；`--serve` 为 Content-Length 帧 + JSON 的长驻模式 |
| `bslsp` | `L6-app/compiler/bs_lsp.bs` | 经 L5 `lsp_pipe` 提供 stdio JSON-RPC 语言服务长驻循环 |

- 配置一律是**与可执行文件同目录的 JSON**（`bshost.json` / `bslsp.json`），不读 env、不用平台专有目录；缺键取内置默认。
- 长跑零泄漏是契约不是愿望：单请求 = 单编译周期，周期末 arena 整体回收，跨周期状态走真堆；`bslsp_corpus.py` 以三轮 RSS 收敛判定。
- 诊断必须给改法（`tests/errors.sh` 10/10），因为它的读者是模型。
- `bin/bscc` 只作引导种子与**差分基准**；交付二进制一律由 `bshost` 构建（`tests/bshost_only_rebuild.sh` 证明不调 bscc 也能逐字节重建全部产物）。

## 五、gui —— 投影

本层只承诺三行职责（app 加载与派发 / mainwindow 建树与转发 / widget 全自绘）与一个模型：**单树替换**——客户端永远只持有一棵当前树，切页 = 整树替换，**没有路由、没有页面栈、没有导航器**（页面栈归服务端）。

三张表沿用全库同一条注册表惯用法：`WidgetOps`（21 件控件闭集，2026-12-14 复核；`WIDGET_SCROLL = 21`）· `TemplateOps`（模板选择 + 填充）· `BackendOps`（host_api 一层：开窗口 / 给表面 / 转事件 / 提交帧）。

**支点**：`"headless"` 是 `BackendOps` 的**正式一行**，不是测试分支——它让「帧文本 → 像素」能进逐字节门禁，从而「GUI 是投影」第一次可被机器判定（`gui/README.md` §十三）。

---

## 六、子系统之间的唯一接缝

三个子系统彼此不共享状态，真相只在 Hub/IR 里；两条接缝都经 L5 管道，不是直调：

```
              ┌─────────────────────────┐
              │  agent（主体）           │
              └───┬─────────────────┬───┘
   改完要裁判      │                 │      要让人看见
       ┌──────────▼───┐       ┌─────▼──────────────┐
       │ compile_pipe │       │ render_pipe        │
       │ → bshost     │       │  target "a2ui"     │
       │ 诊断原文回灌  │       │  → A2UI 帧文本      │
       └──────────────┘       └─────┬──────────────┘
                                    │ 帧（换行分帧 + JSON，复用 rpc_frame）
                              ┌─────▼──────────────┐
                              │  gui（投影壳）      │
                              │  解帧→主题定档→建树→自绘→present
                              └─────┬──────────────┘
                                    │ ui/event（语义事件，带 node_id）
                                    └──────▶ 回灌为 agent 的一条 user 消息
```

两份 README 各写帧契约的一半（`agent/README.md` §十三 / `gui/README.md` §六），**同一帧文本逐字节比对**就是它们的一致性判点。GUI 不 import agent，agent 也不 import GUI 壳；两者只共认帧 Schema。

---

## 七、扩展指引

| 想做的事 | 动作 | 详情 |
|----------|------|------|
| 新 Agent 动词 | 组合三支柱入口，动词层只做守卫 + 错误码映射 | `agent_verbs.bs`；总纲 §十一 |
| 新工具 | `tools/` 加实现 + `tools/registry.bs` 加一行（JSON schema + risk + approval），**不需要第二条调用路径** | `agent/README.md` §三、§四 |
| 新页面模板 | 模板目录可数据化为 `.agent/ui/templates/*.json` 覆盖层（冲突时以代码内目录为准并记 `TPL_ERR_DUP`）；`build_fn` 仍在 .bs | `agent/README.md` §13.8 |
| 新控件 | 实现 `WidgetOps` 五槽（measure/layout/draw/hit/on_event），表加一行 | `gui/README.md` §五 |
| 新平台后端 | `BackendOps` 表加一行；生成的 C 不 include 平台头 | `gui/README.md` §4.3 |
| 新编译阶段 | L5 `compile_pipe` 注册表加行，宿主不改阶段代码 | `L5-pipe/compile_pipe.bs` 文件头 |

GUI 侧的两条（新控件、新平台后端）本表**不重复**：它们的槽位契约与登记表在
`gui/README.md` §五 / §4.3，总纲 §十一 各有一行指路。四处（doc 格式 / 渲染目标 / 网络协议 / 控件与后端）
同一条口径：**表加一行，阶段代码零改动**——反过来，任何要求改分派代码的「扩展」就是走错了门。

全部改动**不需要新语法**：显式偏移视图、typed `fn` 字段、`when/loop`、全字段 brace-init，就是本层唯一的语言地基。

---

## 八、注意事项

- **扫描范围**：`tests/scan.sh` 的目录含 `L6-app`（旧名 `agent` 已不存在，那一度是脱扫缺口），但 `L5-pipe` 不在其内；本层任何改动仍要逐文件 `bin/bshost --check` 全绿（`bscc --check --quiet` 为差分基准，两者 stderr 逐字节一致），并跑 `bash tests/run.sh`。
- **门禁必须断网可重放**：联机路径（LLM 传输、TLS）单列于 `run.sh` 之外，见总纲 §十。
- **磁盘只有一份**：agent 状态在 `.agent/**`（可重建资产不进红线、不做备份），GUI 侧**不持有任何用户数据**（只有仓库根的 `resource/` 一类只读素材：`resource/icons.json`、`resource/icons.png`、`resource/LXGWWenKai-Regular.ttf`、`resource/OFL.txt`、`resource/themes/modern.json`（`classic.json` 与 `light.json` 为同构旧配色留档）。★此前那句并列的 `config/gui.json` **在仓里不存在**（2026-10-31 实测 `find . -name gui.json` = 0），主题的实际装载路径写死在 `bs_client.bs` 的 `CL_THEME_DEF`（2026-11-23 §416 起为 `"resource/themes/modern.json"`，切换主题只需改这一行常量）。
- **后一阶段发现前一阶段的缺陷：回到那一层修复**，不许在下游打补丁——排版缺口回 L4 font 域（`gui/README.md` §十），不在壳里自建。
- 全库门禁基线：**PASS=235 FAIL=1 SKIPPED=33（探针/活服务 33，欠金标 0）**（2026-10-31 实测 `bash tests/run.sh > log 2>&1; echo rc=$?` → `rc=1`；范围 243 案 + 25 单元件 + 1 份计划档 = **269 件**，减去 33 跳过 = 236 = 235 绿 + 1 红。唯一一条红是图像域**既存**的 `apng` SIGSEGV `exit 139`；`long_string` 那格**已补上金标**（`tests/expected/long_string.out` 在册），故「欠金标」归零。★此前本行写 **PASS=83 FAIL=0** —— 那是好几周前的读数，且**没有标注日期**，读者无法判断它是历史还是现状；★本行一度按 §282 的记述写过 **241**，两次落盘的全量跑都是 **235**，241 凑不回 269 件这个范围，改正见总纲 README 顶部「离线门禁」那一行与 bug.md §283。本仓口径是**每个读数带自己的实测日期、且带复算命令**，见总纲 README §十）。
