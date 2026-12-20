# 静默完成复杂任务：TODO（2026-12-14）

> 口径：先准确性、后 token（用户 2026-12-14 决定；token 成本留给本地部署 + 微调）。
> 每条都要有判据；`[x]` = 有落盘读数，`[~]` = 部分，`[ ]` = 未做。

## P0

- [x] **预算档位 `--profile quick|standard|long`**
  quick 64k / 24 轮 / 10 分 · standard 256k / 48 轮 / 30 分 · long 1M / 100 轮 / 1 小时；
  后出现的 `--max-*` 覆盖档位。读数依据：简单生成 103k、多文件 358k、复杂单文件约 400k、自修复 509k。
  ★2026-12-14 实测：`--profile long` 下任务完成（19 轮 / 26 调用 / `status=0`，产物 `bytes=24`）；
  `--profile quick` 在 `tokens=67231/65536` 处用尽（与默认同档，故以 long 为决定性读数）。
- [x] **行为收尾默认开**：`run` 工具 + `BS_ORCH_REQUIRE_RUN` opt-in 已落地（22 判线）；
  默认仍关，因为直接开会击中所有「只写+编译」的既有用例，需先补 mock 剧本。
  ★2026-12-14 量程结果：`BS_ORCH_REQUIRE_RUN=1` 下 agent 全族 21 PASS / 5 FAIL / 1 SKIP，
  被击中 = `agent_bench` / `agent_compact` / `agent_loop_min` / `agent_sched` / `agent_tree_prompt`。
  其中 `agent_compact` 是继承环境变量的测试假象，其余四个要补 mock 剧本与金标 ⇒
  这是一次迁移批次，不是一行开关。
  ★2026-12-14 已开工：策略改由 `ORCH_REQUIRE_RUN` 模块变量控制（默认开，
  `BS_ORCH_REQUIRE_RUN=0` 关闭），测试用 `orch_set_require_run` 控制、不依赖进程环境；
  `agent_compact` 已改为 setter 口径（24 判线）。被击中的 mock 用例迁移形状 =
  在剧本末档补一条 `run` 调用（`{"path":"<已写文件>"}`，执行刚编译过的程序）后重落金标。
  ★2026-12-14 迁移完成并复验（agent 全族 26 PASS / 0 FAIL / 1 SKIP）：`agent_compact`（setter 口径 24 判线）、
  `agent_loop_min`、`agent_sched`、`agent_tree_prompt`、`agent_bench` 都补了 run 档并重落金标；
  另修 `run` 工具只捕 stdout 的问题（脚本追加 `2>&1`），无 main 的两种诊断
  （`缺少入口 fn main` / `undefined symbol 'main'`）都算「确认不可运行」。
- [x] **持久任务树 / 断点续跑**：计划申报原文在轮末落 `<store>/<account>/plan_<session>.txt`，
  下一轮入口重放安装（**结构与节点状态都恢复**：state/attempts/verdict/err），计划跑完即删。
  原语有门禁：`agent_compact` 30 判线（安装 → 原文保存 → 清树 → 重放，计数一致，两侧逐字节相同）。
  ★2026-12-16 收口：计划档升级为 JSON（申报原文 + 每节点 state/attempts/verdict/err），恢复用 `tree_node_restore`；旧纯文本档兼容。`agent_host` t31 判「done + attempts 原样恢复」，agent 全族 **29/0/1**。
  宿主文件生命周期的独立门禁仍欠；完整状态（节点 state/verdict/attempts）持久化未做。

## P1

- [~] **静默权限策略**：第一档已落 —— `bsagent --allow-net` 自动放行 `APPROVE_ALWAYS`
  （出网类工具），默认关；`agent_tools` 两格判据。区外写仍由路径围栏拒绝（要放开得先重设计围栏，
  属安全决策）；「无人值守跑完且没有发出审批请求」的端到端判据未做。
- [x] **上下文管理**：动态压缩 + `context` 工具（模型主动丢弃旧工具结果）+ 任务级 API 预取（ASCII 片段 → CKB 候选，≤900B）。
  预取设计：首轮 `fill` 从任务文本抽 ASCII 标识符片段 → `ckb_search` → 带层级标签渲染 top-N（≤1KB）
  作为「候选 API（未核实）」注入系统行；纯中文任务抽不出片段就整段不注入（不硬凑）。
  判据：`prompt_build` 用夹具索引断言「有候选 / 无候选」两形状且不超预算。
- [x] **修复策略**：四段修复序提示 + 计划节点强制（produce 就绪后只放行落盘/重报）都已落地；
  `agent_compact` 38 判线。自修复 1M 成功、200k 四档失败（D-31），新策略的 live 复测未做。

## P2

- [~] reasoning_content 记账：解析并记录最近一次 reasoning 的**长度**（`llm_last_reasoning_len`，agent_llm_min 判据），正文仍不回灌；把它接进遥测/成本报表未做。
- [~] 多模态输入 / 流式（D-27）：图像回灌闭环（`USER_RAW` wire + `read` 附图）、`doc` 渲染 PNG、
  文生视频 v1（`anim` 工具：时间轴脚本 → 四类素材 → APNG）已落地；视频 URL 输入、SSE 流式未做。
- [~] 文生视频：v1 完成（`timeline` 25 判线）；**GIF 导出已落**（2026-12-20，`anim` 按 `out` 后缀选编码器，未知后缀当场拒绝，`agent_anim` 扩到 9 判线）；剩 `rot/scale`、音轨、**MP4/H.264 容器与编码器（仍缺）**、素材缓存。
- [x] 文生图模型通道（2026-12-20）：`image` 工具（第 19 件）—— 提示词 → OpenAI 兼容 `images/generations` → `b64_json` 解码落盘；端点只回 url 时如实回地址、不下载。纯函数半边 `L6-app/agent/media/image_gen.bs` 有 33 条离线判线（`agent_image_gen`），端到端有第 45 道门 `tests/agent_image_roundtrip.sh`（本地 mock 往返 + 请求体形状 + 密钥不外泄）。**未验**：真实端点 live 往返（需外部服务与密钥，仓内不落）。
- [x] MCP 工具来源：`HubSubproc`、客户端协议层、`mcp` 网关工具（第 16 件）+ 服务器登记表 + `bsagent --mcp` 启动配置、Sculta 实测全部完成；按服务器/工具的风险放宽未做（默认最严）。
- [~] 子智能体：进程外驱动器 + 预算切分 + `task` 工具（第 17 件，`agent_task` 门禁）已落地；只读硬隔离、取消级联、并行分支未做。
- [~] 评测：简单生成 n=3 → **3/3 成功**（102k/213k/320k token，方差约 3 倍）；其余档仍 n=1；`agent_bench_live` 仍应挂 CKB。

## 已收口（2026-12-14）

- [x] CKB 索引 `extern fn` + 函数用法示例 + 层级标签 + 用层提示 + `api_detail` 显示用法 + `--ckb-scan` 强制重扫。
- [x] `run` 工具（RISK_EXEC）与 `agent_run` 门禁。
- [x] `bsagent --max-wall` 真正生效（flag_count 写死 17 的 bug）。
- [x] `bshost --run` 无 main 回专属诊断（D-28）。
