# 自治闭环 TODO：任务模式 / 空闲模式 / 部署模式

> 目标（用户 2026-12-28 口径）：
> 1. **任务模式**：用户给输入，agent 交付文档 / 代码 / 图片 / 视频 / 3D 等常规工作任务。
> 2. **空闲模式**：没人用时，自己完善、自己扩展；hub 作为可挂载一切的内核。
> 3. **部署模式**：本地单机、服务器、长期运行都能落地。
>
> 本文是施工图，不是完成声明。状态口径：
> `[ ]` 未开始 · `[~]` 进行中/部分 · `[x]` 完成且有门禁 · `[!]` 被阻塞（写明原因）。
>
> 基线（2026-12-28）：
> - `tests/run.sh`：`PASS=436 FAIL=0 SKIP=29 SCOPE=465`（Linux）。
> - agent 门禁：`agent_control_plane` / `mcp_*` / `ws_control_gate` / `stream_incremental_gate` /
>   `acp_gate` / `cli_gate` / `agent_llm_wired_stdio` / `agent_reason_frame` / `agent_pure_text` 全 PASS。
> - 已知开放：D-27 / D-30 / D-31 / D-36 / D-44 / D-46 / D-48 / D-50 / D-53 / D-64 / D-65。
>
> 完成定义（整项目标）：
> - **任务模式**：五类任务各有一条“输入 → 交付物 → verifier”的端到端门禁。
> - **空闲模式**：调度器连续运行 7 天，能自动修复低风险问题、沉淀回归测试与知识，且不新增回归。
> - **部署模式**：本地与服务器各有一套可复现部署；服务器具备守护、健康、多会话、授权、沙箱、备份。

---

## 0. 使用规则

1. 每项必须有**可判验收**（命令、读数、门禁），不许写“感觉好了”。
2. 每项改动必须跑受影响门禁；跨层改动跑 `tests/run.sh`。
3. 新增能力必须同时补：实现 + 门禁 + 金标 + 文档 + DEBT 状态。
4. 高风险项（改编译器/测试/安全边界）必须走隔离 worktree + 人工审批 + 可回滚。
5. 优先级：P0（交付阻断）→ P1（任务模式）→ P2（空闲模式）→ P3（服务器）→ P4（人机/自治）。

---

## 一、P0：交付前必须修（阻断级）

### [ ] AUTO-P0-01 `bs serve` 在 Windows 上可用

- **现状**：`L6-app/agent/bs_cli.bs:1013` 用 `hub_execvp`；`bootcompiler/bscc_runtime.h:1980` 的
  `_WIN32` 分支恒回 `-1`。Windows 上 `bs serve` 必回 5；`bs ask` 不受影响（走
  `subagent_open` → `hub_spawn_io_err`）。
- **任务**：
  - [ ] 给 Windows 增加“起子进程 + 继承 stdio + 等待退出”的 `hub_execvp` 等价实现
        （或新增 `hub_spawn_wait_inherit`，不改 POSIX 语义）。
  - [ ] `bs_cmd_serve` 区分“起不来”（5）与“子进程正常退出”（透传/0）。
  - [ ] 补 `tests/cli_gate.sh` 的 `serve` 真起进程档（Linux 先落，Windows 在
        `run.ps1`/CI 补）。
- **验收**：
  - Linux：`bs serve --acp` 真起 `bsagent --acp`，CONNECT→ACK 通过。
  - Windows：`bs serve --acp` 同上；`bs serve --listen` 能起 WS 并接受一次连接。
- **依赖**：Windows 实机或 CI。
- **关联**：D-61 的 Windows 子进程修复未覆盖 `hub_execvp`。

### [x] AUTO-P0-02 README 交付形态与实现对齐（D-65）

- **现状**：`README.md:17,25` 仍把真窗口客户端写成 `bin/bsclientgui`；真窗口是
  `bin/bsclient`。`README.md:74` 写“六个交付件”漏 `bin/bs`；`README.md:199` 写
  “49 道门禁”，现算 61 道。Windows Quick Start 未写 `SHELL=cmd.exe`。
- **任务**：
  - [x] 交付形态图/表：`bin/bsclient` = 真窗口统一客户端；`bin/bsclientgui` = 无头
        stdin 帧渲染；`bin/bs` = CLI 门面。
  - [x] `make bootstrap` 列 7 件（含 `bin/bs`）。
  - [x] 门禁道数改为“以 `GATES` 现算为准”（README 现写 69 道）。
  - [x] Windows Quick Start 补 `mingw32-make SHELL=cmd.exe bootstrap`。
- **验收**：`grep` 不再出现旧说法；`ci_entry_sync` / `doc_index_sync` 仍绿。
- **完成（2026-12-28）**：README 图/表改为 `bin/bsclient`，`bin/bsclientgui` 单列旧无头；
  bootstrap 七件；门禁 61 道；Windows `SHELL=cmd.exe` 说明已补。
  `bash tests/ci_entry_sync.sh` / `bash tests/doc_index_sync.sh` / `bash tests/debt_ledger.sh` 全 PASS。
- **关联**：D-65。

### [x] AUTO-P0-03 `l46_consumers.sh` 接进 `all_gates`（D-64）

- **现状**：22 条基线外零引用已补登，`bash tests/l46_consumers.sh` 现在 PASS；
  但它仍不在 `tests/all_gates.sh` 的 `GATES` 数组里，全量绿可能掩盖它。
- **任务**：
  - [x] 把 `l46_consumers.sh` 加进 `GATES`（上限 60 秒）。
  - [x] 头部清单/道数同步；`Makefile test` 注释同步。
  - [x] 若决定不接，必须在 `Makefile test` 写明人工触发入口与理由。（已接，无需）
- **验收**：`bash tests/all_gates.sh --gate=l46_consumers.sh` PASS；道数自检通过。
- **完成（2026-12-28）**：`l46_consumers.sh` 已进 `GATES`（第 61 道，上限 60 秒），
  头部清单同步；实测 `PASS 1.602s`。22 条基线补登已在上一轮完成。
- **关联**：D-64。

### [x] AUTO-P0-04 运行时健康与指标

- **现状**：agent 只有 stderr 日志；没有 `system/health` / `system/metrics`。
- **任务**：
  - [x] `agent_host` 增加 `system/health`（pid/uptime/version/commit/会话数/队列深度）。
  - [x] 增加 `system/metrics`（turns/tokens/tools/errors/latency/memory/fd/连接数）。
  - [x] stdio/WS/ACP 三入口都能读到；`bs serve` 透传。
  - [x] 指标计数点单点化，不散落。
- **验收**：`tests/cases/agent_host.bs`（health/metrics 形状判线）+ `tests/agent_control_plane.sh`；
  JSON 形状稳定、可解析。
- **完成（2026-12-28）**：`agent_host.bs` 新增 `system/health` / `system/metrics`
  （`needs_init=0`，initialize 前可探活）；`AgentHost` 增加 started/requests/prompts/
  turns/calls/tokens/errors/last_latency 遥测；`subagent.bs` 增加 `task_table_count`。
  门禁：`tests/cases/agent_host.bs` 增 12 条判线（health 形状 + metrics 键），
  `bash tests/run.sh =agent_host` PASS；`agent_ui_page_roundtrip` / `agent_multi` /
  `subagent_relay` / `agent_project` / `agent_control_plane` / `cli_gate` 全 PASS。
  端到端：`printf health/metrics | bin/bsagent` 两行 JSON 均 `status:ok`。
- **关联**：P3 服务器模式的基础。

### [x] AUTO-P0-05 行为验收门（D-30）

- **现状**：收尾门只认“编译过”，不认“产物运行结果对”；live 任务曾出现编译通过但
  `bytes=-1`。
- **任务**：
  - [x] 定义 `Task Contract` 的 `accept` 字段：文件可解码/尺寸/时长/页数/代码运行输出。
  - [x] `verifier.bs` 增加按 mime/类型的验收（doc/image/video/3d/code）。
  - [x] `orch_closing_gate` 在 produce 类任务上要求 `verifier` 通过；默认策略可配
        （`ORCH_REQUIRE_RUN` 已有雏形）。
  - [x] 迁移既有 mock 用例，补 run/verify 档。
- **验收**：`tests/cases/verifier.bs` + `tests/cases/agent_artifact_gate.bs` +
  `tests/agent_control_plane.sh`（accept 端到端）；缺工件/运行错必须判负。
- **完成（2026-12-28）**：`verifier.bs` 新增 `verifier_probe` / `verifier_run_auto`：
  图片/视频/文档/音频/网格按魔数做最小验收（PNG/JPEG/GIF/BMP/TIFF/ICO/PNM、
  MP4/MKV/AVI/GIF/APNG、PDF/ZIP/HTML/XML/JSON/文本、WAV/AIFF、PLY/GLB/STL/OBJ），
  不再只判“存在且非空”；`artifact.probe` 作为按扩展名自动分派的 verifier。
  `orch_closing_gate` 的 GOAL_GENERATE 从“工件数 > 0”改为“至少一个工件通过
  `verifier_run_auto`”，失败时提示“工件没有通过验收”。
  门禁：`verifier` 案从 7 条扩到 19 条（含坏魔数负例）；`agent_artifact_gate`
  从 10 条扩到 11 条（坏工件 ORCH_AGAIN / 好工件 OK）；两案 `run.sh` PASS。
  仍缺：按任务声明断言具体输出（如 `bytes=24`），留 AUTO-P1-01 Task Contract。
- **关联**：D-30、`plans/self_repair.md`。

### [x] AUTO-P0-06 沙箱 Tier 1（D-46 第一档）

- **现状**：`tool_guard` 只挡路径越界/红线/审批/预算；`bash` 能读区外、起任意进程、
  出网；`run` 区内免审即可执行任意代码。
- **任务**：
  - [x] `bash` 默认 `APPROVE_ALWAYS` + 只读白名单免审。
  - [x] `run` 提 `APPROVE_ALWAYS`。
  - [x] 出网命令（curl/wget/nc/ssh/scp/rsync）默认拒，除非 `--allow-net`。
  - [x] `--allow-bash` / `--allow-run` 显式开关（缺省关）。
  - [x] 负例门禁：读区外/写区外/出网/unshare。
- **验收**：`tests/cases/guard_exec_policy.bs`（含包装器链/重定向目标负例）+
  `tests/cases/autonomy_guard.bs`；正常 compile/run 不回归。
- **完成（2026-12-28，Tier 1）**：`bash`/`run` 均 `APPROVE_ALWAYS`；新增
  `--allow-bash` / `--allow-run`；`tool_guard_bash_net` 对命令段首词命中
  curl/wget/nc/ncat/netcat/ssh/scp/sftp/rsync/socat/telnet/ftp 时默认拒，
  `--allow-net` 才放行；`echo curl` 不误伤。`guard_exec_policy` 增 3 条
  （`bash.echo_curl.ok` / `bash.net.deny` / `bash.net.allow`），PASS。
  **Tier 2/3 仍缺**：读区外/写区外/任意进程/MCP/子代理权限未收，留 P3-08。
- **关联**：D-46、`docs/agent_sandbox.md`。

### [ ] AUTO-P0-07 Windows CI 转硬 + 外部依赖

- **现状**：`windows-smoke` 仍 `continue-on-error`；`lz4` 等外部依赖缺失会红。
- **任务**：
  - [ ] CI 安装 `lz4` / `cryptography` 等测试依赖。
  - [ ] Windows smoke 跑 `run.ps1 -TempRedirect` + 关键门禁。
  - [ ] 出现一次全绿后转硬性。
- **验收**：GitHub Actions 一次全绿日志；`ci_entry_sync` 绿。
- **关联**：D-36。

### [x] AUTO-P0-08 运行时依赖台账（封闭系统/最小运行时）

- **原则**：项目是封闭系统；能 BS 实现就不加 C 运行时；新增 extern 必须先回答
  「为什么 BS 做不到」。
- **完成（2026-12-29）**：新增 `docs/RUNTIME_DEPS.md`（220 个 extern 的分类/
  可 BS 化候选/使用方式）、`tests/data/runtime_externs.txt` 基线、
  `tests/runtime_deps.sh`（新增 extern 判红、移除 INFO、分类计数）；已接进
  `tests/ci.sh --fast`。
- **验收**：`bash tests/runtime_deps.sh` PASS；`ci_entry_sync` PASS。

---

## 二、P1：任务模式（用户输入 → 交付物）

### [x] AUTO-P1-01 Task Contract 统一入口

- **任务**：
  - [x] 定义任务合同：输入类型、交付物、验收、预算、风险、审批。
  - [x] `session/prompt` 接受 `accept`/`artifacts`/`risk` 字段（向后兼容）。
  - [x] `tool_plan` / `task_tree` 能表达 produce/verify 节点。
- **验收**：`tests/cases/agent_artifact_gate.bs` + `tests/agent_control_plane.sh`
  覆盖 read/edit/generate 三档。
- **完成（2026-12-28）**：`session/prompt` 新增 `accept` 字段（`<verifier>:<target>`，
  无冒号按 command 处理）；`OrchCfg.accept` 持有 Tier-2 副本；`orch_closing_gate`
  优先执行 `orch_accept_run`，失败按 gate 重试两次后判负。`agent_artifact_gate`
  增 4 档（command ok/bad、artifact.probe ok/bad），10→15 条；`agent_control_plane`
  的 approval 场景带 `accept=artifact.probe:<tmp>` 端到端 PASS。D-30 因此消账。
  仍缺：`task_tree` 的 produce/verify 节点自动带出 accept（留 P1 后续）。

### [x] AUTO-P1-02 文档任务验收

- **现状**：`doc_pipe` 支持 PDF/DOCX/XLSX/PPTX/EPUB/HTML/Markdown/LaTeX/RST/RTF 等；
  `doc` 工具与 `verifier` 已有。
- **任务**：
  - [x] 文档验收：页数/可解码/关键文本/表格/图片数量。
  - [ ] 复杂版式（页眉页脚、修订、公式、图表）单列能力矩阵，不假装全保真。
  - [ ] 模板化批量生成（输入数据 → N 份文档）。
- **验收**：`tests/cases/verifier.bs`（`doc.accept` 部分）；至少 PDF/DOCX/Markdown 三向。
- **完成（2026-12-28）**：`verifier.bs` 新增 `verifier_doc_accept`：用 `doc_pipe`
  把文档转成 `docjson`，统计块数并检查关键文本；`doc.parse` 从“魔数”升级为
  “真解码且至少一个块”；`doc.accept:<path>?text=...&tables=N&images=N&pages=N&
  paras=N&headings=N` 支持按声明验收。`verifier` 案增 4 条（PDF 关键文本/坏文本/
  图片数/页数），19→23 条，PASS。仍缺：DOCX/XLSX/PPTX 的独立夹具验收（留 P1 后续）。

### [x] AUTO-P1-03 图片任务验收

- **现状**：`imagemcp` 分层 SVG + PNG/JPEG/GIF/TIFF/BMP/ICO；`image` 文生图；
  `guimcp`；字体渲染。
- **任务**：
  - [x] 图片验收：尺寸/格式/可解码/图层数/包围盒。
  - [ ] 真实文生图端点 live 往返（需外部服务与密钥，仓内不落）。
  - [ ] 位图编辑能力矩阵：抠图/蒙版/滤镜/超分（缺的明确记名）。
- **验收**：`tests/cases/verifier.bs`（`image.accept` / `svg.accept` 部分）；
  `agent_image_roundtrip` 保持绿。
- **完成（2026-12-28，raster 部分）**：`verifier.bs` 新增 `verifier_image_accept`：
  真解码 PNG/JPEG/GIF/BMP/TIFF/ICO/PNM，按 `format/width/height/min_width/
  min_height/channels` 验收；`image.accept:<path>?...` 可用。`verifier` 案增 5 条
  （格式/尺寸/最小尺寸/坏宽度/坏格式/缺失），23→28 条，PASS。
- **完成（2026-12-28，SVG 部分）**：`verifier_svg_accept` 用 `hub_imagedoc`
  真导入 SVG，验收 `layers/elements/min_layers/min_elements/canvas_w/canvas_h/
  ink/bounds`；`svg.accept:<path>?min_layers=1&min_elements=2&canvas_w=32&
  canvas_h=24&ink=1&bounds=1` 可用。`verifier` 案增 3 条（39→42），PASS。

### [x] AUTO-P1-04 视频任务验收

- **现状**：`videomcp` 脚本 → 帧 → MP4/MKV/APNG/GIF/PNG；字幕/音频/运镜/裁切；
  `anim` 工具。**编码是 MJPEG，不是 H.264/HEVC/AV1**；长视频受内存限制。
- **任务**：
  - [x] 视频验收：时长/帧数/可解码/字幕轨/音轨。
  - [x] 明确 H.264/HEVC/AV1 缺口（当前 MP4/MKV/AVI 为 MJPEG，见完成注）。
  - [ ] 长视频分段导出/内存上限。
  - [ ] 复杂剪辑/特效/转场/配音克隆能力矩阵。
- **验收**：`tests/cases/verifier.bs`（`video.accept` 部分）；MP4/MKV 可被外部裁判读回。
- **完成（2026-12-28）**：`verifier.bs` 新增 `verifier_video_format` /
  `verifier_video_decode` / `verifier_video_accept`：真解码 MP4/MKV/AVI/APNG/GIF，
  按 `format/width/height/frames/min_frames/duration_ms/min_duration_ms/audio/subs`
  验收；`video.accept:<path>?...` 可用。`verifier` 案增 6 条（28→34），PASS。
  仍缺：H.264/HEVC/AV1 编码（当前 MP4/MKV/AVI 是 MJPEG），留视频编码专项。

### [x] AUTO-P1-05 3D 任务验收

- **现状**：`hub_sdf` 16 种图元、CSG、变换、网格化、OBJ/STL/PLY/GLB、BVH、渲染；
  `sdfmcp`。**不是通用网格编辑/骨骼/动画/PBR 全套**。
- **任务**：
  - [x] 3D 验收：网格可解析/顶点面数/GLB 可加载/材质。
  - [x] 通用网格导入（OBJ/STL/PLY → HubMesh，见 P1-05b）。
  - [ ] 动画/骨骼/物理明确记名（做或不做）。
- **验收**：`tests/cases/verifier.bs`（`mesh.accept` 部分）；`sdf` 全量保持绿。
- **完成（2026-12-28）**：`verifier.bs` 新增 `verifier_mesh_format` /
  `verifier_line_prefix_count` / `verifier_line_int_after` / `verifier_stl_tris` /
  `verifier_glb_meshes` / `verifier_mesh_accept`：OBJ/STL/PLY/GLB 解析与
  顶点/面/网格数验收；`mesh.accept:<path>?format=obj&min_verts=3&min_tris=1` 可用。
  `verifier` 案增 5 条（34→39），PASS。仍缺：通用网格导入到 `HubMesh` 的完整
  解析（当前只做验收计数）、材质/UV 验收，留 P1-05b。

### [x] AUTO-P1-05b 网格导入（OBJ/STL/PLY → HubMesh）

- **现状**：`verifier.bs` 新增 `verifier_atof` / `verifier_scan_float` /
  `verifier_scan_int` / `verifier_obj_import` / `verifier_stl_import` /
  `verifier_ply_import` / `verifier_mesh_import`：OBJ/STL（ASCII+二进制）/PLY
  （ASCII）真解析进 `HubMesh`，按 `min_verts/min_tris` 验收。
- **任务**：
  - [x] OBJ 顶点/面导入。
  - [x] STL ASCII + 二进制导入。
  - [x] PLY ASCII 导入。
  - [x] GLB 完整解析进 `HubMesh`（JSON chunk + BIN chunk，POSITION/indices）。
  - [x] 材质/UV/法线验收（GLB `materials`/`TEXCOORD_0`/`NORMAL` 存在性与计数）。
- **验收**：`mesh.import:<path>?format=obj&min_verts=3&min_tris=1` 可用；
  `verifier` 案增 5 条（42→47），PASS。GLB/材质/UV 留 P1-05c。
- **完成（2026-12-28，GLB 部分）**：`verifier_glb_import` 解析 GLB JSON chunk +
  BIN chunk，支持 POSITION(FLOAT VEC3) + indices(U16/U32) + 多 mesh/primitive；
  `mesh.import:cube.glb?format=glb&min_verts=1&min_tris=1` 通过。仍缺材质/UV/
  法线验收，留 P1-05d。
- **完成（2026-12-28，材质/UV/法线）**：`verifier_glb_import` 统计 `materials`
  数量，并检查 `TEXCOORD_0`/`NORMAL` accessor 的 count 是否与 POSITION 一致；
  `mesh.import:cube.glb?format=glb&min_materials=1` 通过，`uv=1`/`normal=1`
  在无 UV/法线的 cube 上正确回 -2。`verifier` 案 47→50 条，PASS。

### [~] AUTO-P1-06 长任务断点续跑

- **现状**：session 落盘、task tree 部分持久化；跨进程断点续跑未做。
- **任务**：
  - [x] 任务状态机 + journal（开始/每轮/每工具/结束）。
  - [x] 幂等工具键；崩溃后从 journal 恢复。
  - [~] 长任务心跳与超时（心跳/停滞读数已做；单次工具硬超时仍靠 bash 自带 timeout）。
- **验收**：注入 kill -9，重启后从最近检查点继续；不重复副作用。
- **完成（2026-12-28，journal 底座）**：新增 `L6-app/agent/journal.bs`：
  每会话 `<store>/<account>/journal_<session>.jsonl` 追加式事件日志，
  `journal_new/append/read/last_line/free`；`agent_host.m_session_prompt`
  每轮追加 `turn_start`/`turn_end`。`journal` 案 8 条 PASS。
- **完成（2026-12-28，状态机底座）**：`journal_open_turn` 判断上一轮是否未闭合；
  `journal_append_turn_start/turn_end/resume` 辅助；`agent_host` 在
  `journal_open_turn != 0` 时先写 `resume` 再开新轮。`journal` 案 8→10 条 PASS。
- **完成（2026-12-28，恢复提示）**：`agent_host` 检测到未闭合轮时，向会话
  追加一条 system 提示「上次任务中断，请从上次停下的地方继续；先检查已有产物」，
  让模型下一轮先检查产物再决定下一步。`journal` 案 10 条 PASS。
- **完成（2026-12-28，工具事件 + 幂等键）**：`journal_tool_key` =
  `<tool>:<crc32(tool 0x1f args)>`；编排层每次**真正执行**工具前后各写一条
  `tool_start`/`tool_end`（收敛守卫/计划强制拦下的不算）。`journal_open_turn`
  改为「最后一个 turn_start 在最后一个 turn_end 之后」，崩溃在 tool_start 之后
  也能判出未闭合。`journal_last_turn_keys` 列出崩溃轮**成功完成**的键；
  恢复提示按这些键提醒模型「不要重复执行」。`journal` 案 10→17 条 PASS。
  **仍缺**：自动重跑（当前是提示模型续跑，不自动重放）。
- **完成（2026-12-28，心跳/停滞读数）**：`journal_append_heartbeat` 带墙钟毫秒；
  `journal_last_heartbeat_ms` / `journal_stale_ms` 给看门狗与恢复提示用；编排层
  每个工具批次写一条心跳；恢复提示追加「上次心跳距今 N 秒」。`journal` 案
  17→21 条 PASS。**仍缺**：单次工具硬超时（`bash` 自带 `timeout_ms`，任务级
  墙钟 10 分钟在预算里）。

### [x] AUTO-P1-07 多模态输入 `image_url`（D-27）

- **现状**：`image_url` 已由 `tool_read.bs:tr_attach` 落地：图片读成
  `data:<mime>;base64,...` 的 `USER_RAW` 内容数组，`llm_provider` 对
  `MSG_ROLE_USER_RAW` 走 `__llm_put_raw` 原样嵌入。
- **任务**：
  - [x] `MsgLog` / `LlmRequest` / wire / transport 支持 `image_url`（base64/URL）。
  - [x] `read` 图片回灌、`doc` 渲染 PNG 回灌。
  - [ ] live 端点验证（需外部服务，仓内不落）。
- **验收**：`agent_llm_min` t4b 钉住 `raw_content=1 raw_quoted=0 role_user=1`；
  `bash tests/run.sh =agent_llm_min` PASS。D-27 已消。

---

## 三、P2：空闲模式（自我完善 / 自我扩展）

### [~] AUTO-P2-01 空闲调度器

- **任务**：
  - [x] 工作队列：测试红、崩溃、DEBT、性能回归、文档漂移、用户反馈。
  - [x] 选题评分：风险 × 收益 × 预算；低风险自动，中风险通知，高风险阻塞。
  - [~] 空闲检测：用户活跃时暂停；预算配额已做，CPU/token 配额仍缺。
  - [~] 每日摘要：`idle_summary` 给 open/low/mid/high/done 计数；「改了什么/要人看」仍缺。
- **验收**：`tests/cases/idle_scheduler.bs`；模拟 7 天队列，低风险项自动完成、高风险项挂起。
- **完成（2026-12-28）**：新增 `L6-app/agent/idle.bs`：JSONL 工作队列
  （id/kind/risk/benefit/budget/status/note）、`idle_pick`（用户活跃不取、只取
  low、预算不够跳过、同分按文件序）、`idle_summary`（open_low/open_mid/open_high/done）、
  `idle_mark`/`idle_save`（原子 tmp+rename）。`idle_scheduler` 案 32 条 PASS，
  含 7 天模拟：5 个低风险项逐日完成，中/高风险始终挂起。
- **完成（2026-12-28，RPC 接线）**：`agent_host` 新增 `idle/pick` / `idle/done`
  （pick 回 `item` 或 null；budget 收数字/字符串；done 原子落盘并回 `marked`）。
  `agent_control_plane` 端到端增第 5 档：pick→t1、user_active 不取、done 后不再取；
  `RESULT: PASS`。
- **完成（2026-12-28，--idle-once）**：`bsagent --idle-once` 取一个低风险项，
  合成 `initialize` → `session/new` → `session/prompt` 跑一次，status=0 记
  `done`，否则 `blocked:auto:<status>`；`agent_control_plane` 第 6 档实测
  mock LLM 收到 1 次 prompt、t1=done、高风险 t2 仍 open。
- **完成（2026-12-28，--idle-loop）**：`bsagent --idle-loop` + `--idle-interval SEC`
  （缺省 30）：反复取低风险项跑，没有可选项时睡 interval 再试；
  `agent_control_plane` 第 7 档实测 2 次 prompt、t1/t2=done、高风险 t3=open。
- **完成（2026-12-28，--idle-max）**：`--idle-max N` 处理满 N 项后正常退出
  （0/缺省=不限）；第 7 档改为 3 个低风险 + 1 个高风险，实测 2 次 prompt、
  t1/t2=done、t3/t4=open，进程自行退出。
- **完成（2026-12-28，--idle-max-tokens）**：`--idle-max-tokens N` 累计
  `tokens_total` 达到 N 即退出；第 11 档实测 1 次 prompt、t1=done、t2=open。
- **完成（2026-12-28，空闲摘要行）**：`idle_summary_line` 输出
  `idle: open_low=.. open_mid=.. open_high=.. done=..`；`--idle-loop` 在
  `--idle-max`/`--idle-max-tokens` 退出时打一行到 stderr；`idle_scheduler`
  案 32→33 条 PASS。
- **完成（2026-12-28，工具计数摘要）**：`journal_tool_count` 按 key 前缀统计
  journal 里某工具的 tool_start 次数；`--idle-loop` 退出时另打一行
  `tools: write=.. edit=.. compile=.. run=.. bash=..`；`journal` 案 23→26 条 PASS。
- **完成（2026-12-29，摘要正文）**：`journal_summary` 汇总五个工具的计数为
  一行；`--idle-loop` 改用它；`journal` 案 26→27 条 PASS。
  **仍缺**：CPU 配额、更细的「改了什么」正文、信号优雅退出。

### [~] AUTO-P2-02 自修复闭环（D-31）

- **任务**：
  - [ ] 隔离 worktree + 沙箱 + 超时（Tier 2/3 仍缺）。
  - [x] 复现 → 最小失败点 → 定位 → 最小 edit → 复验（四阶段序已在 `PB_SKEL_5`）。
  - [~] 自动生成回归测试；写 fix ledger（症状/根因/补丁/验证）。
  - [ ] 失败回滚，带证据收手；最多两轮。
- **验收**：连续 10 个不同注入，200k 内成功率/ token/ MTTR 有读数；`tests/` 零改动
  （除非新增回归测试）；全量 `run.sh` 不新增 FAIL。
- **完成（2026-12-28，fix ledger 底座）**：新增 `L6-app/agent/fix_ledger.bs`：
  每账户 `<store>/<account>/fix_ledger.jsonl` 追加式修复账本，四段
  （症状/根因/补丁/验证）+ 墙钟毫秒；`fix_find` 从后往前按关键词回查最近一次
  同类修复；`fix_count`/`fix_last`；引号/换行走 JSON 转义。
  `fix_ledger` 案 13 条 PASS。**仍缺**：隔离 worktree/沙箱 Tier 2-3、
  自动复现→定位→最小 edit→复验闭环、自动回归测试、失败回滚。
- **完成（2026-12-28，失败签名）**：`fix_sig` 把症状归一化（小写 ASCII、
  数字→`#`、其它标点/空白→单空格、UTF-8 原样），`fix_append` 存 `sig`，
  `fix_find_sig` 按签名回查最近同类修复。`fix_ledger` 案 13→18 条 PASS。
- **完成（2026-12-28，四阶段状态机）**：新增 `L6-app/agent/repair_plan.bs`：
  `rp_new(sig, symptom, gate, max_rounds)` → `rp_advance`（reproduce→locate→
  patch→verify）→ `rp_verify(rc)`（0=done；非 0 回 locate 并累计轮次，
  到上限 stopped）；`rp_set_prior` 挂 fix_ledger 历史修复；`rp_render` 输出
  可直接进系统提示的阶段序。`repair_plan` 案 15 条 PASS。
- **完成（2026-12-28，fix RPC）**：`agent_host` 新增 `fix/record`
  （symptom/root/patch/verify 四段必填，落 `<store>/<account>/fix_ledger.jsonl`）
  与 `fix/find`（关键词回查，未命中回 null）；`agent_control_plane` 第 10 档
  实测两条记录落盘、`hub_text` 命中、`nope` 回 null。
- **完成（2026-12-28，repair/start RPC）**：`agent_host` 新增 `repair/start`
  （symptom + gate，可选 sig/max_rounds）：`fix_sig` 归一化症状 → `fix_find_sig`
  取同签名先验 → `rp_new` + `rp_set_prior` + `rp_render`，回 plan/stage/rounds；
  `agent_control_plane` 第 14 档实测 stage=reproduce、计划含四段推进与「历史修复」。
  **仍缺**：真正跑命令/最小 edit/自动回归/回滚。
- **关联**：D-31、`plans/self_repair.md`。

### [~] AUTO-P2-03 自扩展流水线

- **任务**：
  - [~] 工具包格式：schema + risk + 实现 + 测试 + 沙箱 + 版本（manifest/校验已做；沙箱仍缺）。
  - [ ] 生成 → 编译 → 测试 → 注册 → 灰度 → 回滚。
  - [ ] MCP/skill 同形。
- **验收**：agent 自动生成一个只读工具并通过门禁；注册后可被模型调用；回滚干净。
- **完成（2026-12-28，manifest 校验）**：新增 `L6-app/agent/tool_package.bs`：
  `tool_package_validate(root, json, n)` 校验 name/version/description/entry/test/
  risk/approval/effects/progress，路径必须相对、无 `..`/盘符/反斜杠且文件真实存在；
  专属错误码 + `tp_err_text`。`tool_package` 案 13 条 PASS。
- **完成（2026-12-29，注册前取字段）**：`tool_package_name` / `tool_package_risk`
  从 manifest 取名字/风险级（Tier-2，调用方 free），坏 JSON 回 0；`tool_package`
  案 13→16 条 PASS。
- **完成（2026-12-29，登记）**：新增 `tool_package_registry.bs`：
  `tpr_add` 先过 `tool_package_validate` 再写 `<store>/<account>/tool_packages.jsonl`；
  重名回 -2；`tpr_find` 按 name 查最近一条；`tool_package_registry` 案 8 条 PASS。
- **完成（2026-12-29，编译/测试）**：新增 `tool_package_check.bs`：
  validate 后对 entry/test 各跑一次 `--check --quiet`（`proc_capture` +
  timeout/mem），两步都 0 才过；`tool_package_check` 案 5 条 PASS（好包、
  坏 entry、坏 test、坏 manifest、无 cc）。
- **完成（2026-12-29，灰度/回滚状态）**：新增 `tool_package_canary.bs`：
  每账户 `<store>/<account>/tool_canary.jsonl`，记录 name→canary/stable/
  rolled_back 的最近状态；`tpc_set` 追加、`tpc_get` 从后往前取、`tpc_count`；
  `tool_package_canary` 案 10 条 PASS。
- **完成（2026-12-29，回滚/晋级状态）**：`tpc_rollback` / `tpc_promote` 把状态
  写成 rolled_back/stable；`tool_package_canary` 案 10→14 条 PASS。
- **完成（2026-12-29，灰度报告）**：`tpc_report` 输出每行 `name=state`；
  `tool_package_canary` 案 14→15 条 PASS。
  **仍缺**：实际切流/回滚执行、MCP/skill 同形。

### [~] AUTO-P2-04 hub 插件合同

- **现状**：hub 是编译期模块；没有动态插件 ABI/版本/沙箱/热加载。
- **任务**：
  - [x] 定义插件 manifest：能力、数据契约、版本、风险、入口。
  - [ ] 动态加载/卸载/热更新/回滚（BS 模块或 MCP 子进程）。
  - [ ] 插件沙箱与资源配额。
  - [ ] 能力发现与 conformance 测试。
- **验收**：新增一个 hub 模块不重启主进程即可挂载/卸载；插件崩溃不影响主 agent。
- **完成（2026-12-28，manifest 合同）**：新增 `L6-app/agent/hub_plugin.bs`：
  `hub_plugin_validate(root, json, n)` 校验 name/version/abi（"1.0" 或整数 1）/
  entry（相对、真实存在）/capabilities（doc/image/video/mesh/codec/net/agent
  的非空数组）/risk；与 `tool_package` 共用 `manifest_util.bs` 的名字/版本/
  路径判据。`hub_plugin` 案 12 条 PASS。
- **完成（2026-12-28，能力发现）**：`hub_plugin_caps(data, n)` 从 manifest 取
  capabilities，换行分隔返回；坏 JSON/缺字段回 0。`hub_plugin` 案 12→14 条 PASS。
- **完成（2026-12-28，登记/按能力发现）**：新增 `hub_plugin_registry.bs`：
  `hpr_add` 先过 `hub_plugin_validate` 再写 `<store>/<account>/hub_plugins.jsonl`；
  重名回 -2；`hpr_find` 按 name、`hpr_find_cap` 按 capability 查最近一条；
  `hub_plugin_registry` 案 9 条 PASS。
- **完成（2026-12-29，conformance）**：新增 `hub_plugin_conformance.bs`：
  `hub_plugin_conformance(json, n, "doc,codec")` 检查 capabilities 是否逐项
  包含必需能力；`hub_plugin_conformance` 案 5 条 PASS（全含/单项/缺项/坏
  manifest/空需求）。
- **完成（2026-12-29，卸载）**：`hpr_remove(r, name)` 删掉 name 对应行并原子
  替换；`hub_plugin_registry` 案 9→11 条 PASS（remove 后 count=0）。
  **仍缺**：实际动态加载/热更新/回滚、插件沙箱/配额。

### [~] AUTO-P2-05 学习闭环

- **任务**：
  - [ ] 每次修复沉淀：regression test + memory/CKB/skill + 文档/DEBT。
  - [~] 失败模式聚类；重复问题自动命中已有 fix。
  - [ ] 画像/教训接线（`model_profile` 从 attic 取回或替代）。
- **验收**：同一类 bug 第二次出现时，agent 直接命中 fix；门禁有判线。
- **完成（2026-12-28，失败签名）**：`fix_sig` 归一化 + `fix_find_sig` 回查，
  `fix_ledger` 案 18 条 PASS。
- **完成（2026-12-28，fix RPC）**：`agent_host` 新增 `fix/record` / `fix/find`；
  `agent_control_plane` 第 10 档实测记录/回查/未命中 null。仍缺自动沉淀
  regression test、memory/CKB/skill 接线、画像/教训接线。

### [~] AUTO-P2-06 自治等级与风险策略

- **任务**：
  - [x] L0 只建议 / L1 低风险自动+人审 / L2 自动合并隔离分支 / L3 自动部署 canary /
        L4 全自治 + kill switch。
  - [~] 风险分级、预算、审批、回滚（策略表/风险参数/审批接线已做；预算/回滚仍缺）。
- **验收**：每级有策略表 + 门禁；越级操作必须被拒。
- **完成（2026-12-28，策略表）**：新增 `L6-app/agent/autonomy.bs`：L0–L4 对
  读/写/执行/出网/合并/部署给出 allow/ask/deny；越级一律 deny；kill switch
  打开时除只读外全 deny；非法等级/动作/风险回 deny。`autonomy` 案 31 条 PASS。
- **完成（2026-12-28，接进 tool_guard）**：`GUARD_AUTONOMY_LEVEL/KILL` 默认 L4；
  降级时按 `AgentTool.risk` 映射动作：DENY 直接拒、ASK 强制走审批回调（不认
  `APPROVE_NONE`/区内免审捷径）。`autonomy_guard` 案 14 条 PASS（L0 写=拒且不落盘、
  L1 写=放行、L2 执行=放行、kill switch 写=拒/读=放行）。
  **仍缺**：预算/回滚接线。
- **完成（2026-12-28，CLI）**：`bsagent --autonomy 0..4` / `--kill-switch` 已接；
  都不给时保持 L4 默认（旧行为不变）。`--help` 已列出两旗。

---

## 四、P3：服务器模式（长期运行）

### [~] AUTO-P3-01 守护与恢复

- **任务**：systemd/supervisord、崩溃重启、优雅退出、看门狗、僵尸回收。
- **验收**：kill -9 后 5 秒内恢复；会话/任务从 journal 继续。
- **完成（2026-12-28，watchdog + systemd 单元）**：新增
  `scripts/bsagent_watchdog.sh`（非 0/信号退出后按 `--restart-delay` 重启，
  `--max-restarts` 上限，正常退出 0 收手）与 `deploy/bsagent.service`
  （`Restart=always` + `RestartSec=1` + `KillMode=control-group`）。
  `tests/bsagent_watchdog.sh` 7 条 PASS：非 0 重启 4 次后放弃、正常退出不重启、
  `kill -9` 子进程后重新拉起、单元两行。已接进 `tests/ci.sh --fast`。
- **完成（2026-12-28，supervisord）**：新增 `deploy/bsagent.supervisord.conf`
  （autostart/autorestart/startretries/stopwaitsecs/killasgroup/日志轮转）；
  `tests/bsagent_watchdog.sh` 7→9 条 PASS（autostart/autorestart）。
- **完成（2026-12-28，open turns 读数）**：`journal_open_path` / `journal_scan_open`
  扫描 `<store>/<account>/journal_*.jsonl`，`system/health` 新增 `open_turns`；
  `journal` 案 21→23 条 PASS，`agent_host` health 增判线。
- **完成（2026-12-28，session/resume）**：`journal_open_list` 回换行分隔的
  未闭合会话 id；`agent_host` 新增 `session/resume`（count + sessions 数组）；
  `agent_control_plane` 第 12 档实测 s1 open / s2 closed → count=1、sessions=[s1]。
- **完成（2026-12-28，--resume-once）**：`bsagent --resume-once` 启动时对每个
  未闭合 journal 会话跑一轮 `initialize` → `session/new` → `session/prompt`
  （host 会注入恢复提示），然后退出；第 13 档实测 mock 收到 1 次 prompt、
  journal 留 `resume` + `turn_end`。
- **完成（2026-12-28，僵尸回收）**：watchdog 的 TERM/INT trap 里 kill 后补
  `wait`；`tests/bsagent_watchdog.sh` 增 `wd.no_zombie`（守护退出后子进程
  不在），9→10 条 PASS。
  **仍缺**：信号优雅退出（当前 trap 只收子进程，不刷 journal/落盘）。

### [ ] AUTO-P3-02 多会话/多连接

- **现状**：WS 单连接；全局 arena 每帧 reset。
- **任务**：per-session/per-connection arena；连接池；并发调度；背压。
- **验收**：两个客户端同时 prompt，互不串会话；`ws_control_gate` 扩多连接档。

### [ ] AUTO-P3-03 多账户与授权（D-50）

- **任务**：token→account 路由；session 隔离；B 账户读不到 A 的 session；
  `bs sessions --project p` 只列该项目。
- **验收**：`agent_multi` 扩跨账户读 session 被拒；`cli_gate` 扩 project 过滤。

### [ ] AUTO-P3-04 资源配额与可观测

- **任务**：每会话 token/轮次/墙钟/内存/连接数；结构化日志/轮转；metrics/告警。
- **验收**：超配额被拒且不崩；指标可读；日志可轮转。

### [~] AUTO-P3-05 状态 journal 与幂等

- **任务**：任务/工具/副作用 journal；幂等键；崩溃恢复；重放。
- **验收**：kill -9 后重放不重复副作用；任务状态可回放。
- **完成（2026-12-28，由 AUTO-P1-06 覆盖）**：`journal.bs` 已有
  turn/tool 事件、`journal_tool_key` 幂等键、`journal_open_turn` 未闭合判据、
  `journal_last_turn_keys` 已完成清单、心跳/停滞读数。**仍缺**：崩溃后自动重放
  （当前是提示模型续跑，不自动重放）。

### [x] AUTO-P3-06 备份/恢复

- **任务**：store/user/session 备份；恢复演练；加密/权限。
- **验收**：备份 → 清空 → 恢复 → 会话可读、任务可续。
- **完成（2026-12-28，zip 备份/恢复）**：新增 `L6-app/agent/backup.bs`：
  `backup_store(store, out)` 递归把 store 打进 stored zip（二进制读写，
  单文件上限 256MB）；`restore_store(zip, store)` 按条目恢复，条目名过
  `mf_rel_ok` 拒绝 `..`/绝对路径/盘符/反斜杠（防 zip-slip）。
  `backup` 案 7 条 PASS（备份→删源→恢复内容一致；坏 zip/不存在源报错）。
- **完成（2026-12-28，备份加密）**：新增 `L6-app/agent/backup_enc.bs`：
  HKDF-SHA256（随机 salt + 口令）→ 32B key；AES-256-GCM（随机 12B IV）密封；
  文件格式 magic `BSENC001` + salt16 + iv12 + tag16 + ciphertext。
  `backup_enc` 案 7 条 PASS（备份→删源→解密恢复内容一致；错口令失败；
  改 tag 一个字节失败）。
- **完成（2026-12-28，user/session 级选择）**：`backup_store`/`restore_store`
  的入参就是任意子目录，传 `<store>/<account>` 或 `<store>/<account>/<session>`
  即只备份该用户/会话；`backup` 案 7→11 条 PASS（只备份 sub/、恢复到另一根、
  a.txt 不出现）。
- **完成（2026-12-28，任务续跑演练）**：新增 `backup_drill` 案 11 条：
  落一份 session + 一条未闭合 journal → 加密备份 → 删 store → 解密恢复 →
  `session_open` 读回、`session_count>=1`、id=s1、`journal_scan_open=1`；
  PASS。
- **完成（2026-12-28，权限保留）**：备份时 stat 每个文件，mode & 0777 写进
  zip 内的 `MODES` 条目（`rel\tmode\n`）；恢复时逐条 `hub_chmod`（best-effort）。
  `backup` 案 11→12 条 PASS（0600 恢复后仍是 0600）。P3-06 的备份/恢复/
  加密/子目录选择/续跑演练/权限齐了。

### [ ] AUTO-P3-07 自更新/灰度/kill switch

- **任务**：自更新、canary、回滚、kill switch、版本签名。
- **验收**：坏版本自动回滚；kill switch 一键停任务。

### [ ] AUTO-P3-08 沙箱 Tier 2/3（D-46）

- **任务**：Landlock/seccomp/容器；网络 deny；写限制；MCP/子代理 spawn 口。
- **验收**：`sandbox_exec` 四条负例；正常 compile/run/MCP 不回归。

---

## 五、P4：人机回路（必要时互通）

### [ ] AUTO-P4-01 `ask_user` 工具

- **任务**：问题/选项/超时/紧急度；pending 状态；回答后继续；超时升级/放弃。
- **验收**：`tests/cases/ask_user.bs`；CLI/GUI/WS 三通道都能答。

### [x] AUTO-P4-02 通知/摘要/审计

- **任务**：通知队列；分级（决策/授权/失败）；digest；审计（问了什么/谁答/何时）。
- **验收**：通知不丢、不重复；摘要可读；审计可查。
- **完成（2026-12-28，队列/摘要底座）**：新增 `L6-app/agent/notify_queue.bs`：
  每账户 `<store>/<account>/notify_queue.jsonl`；`nq_add`（id 去重）、
  `nq_ack`、`nq_count_ack`、`nq_digest(since)`（只列未确认，按
  decision→approval→failure 分组，支持 since）、原子落盘、坏行跳过。
  `notify_queue` 案 18 条 PASS。
- **完成（2026-12-28，RPC 接线）**：`agent_host` 新增 `notify/digest`
  （回 `digest`/`unacked`，可按 `since_ms` 过滤）与 `notify/ack`（标记已读并
  原子落盘，回 `acked`）；`agent_control_plane` 第 8 档实测 unacked=3 → ack →
  unacked=2 且摘要不再含该项。
- **完成（2026-12-28，工具接线 + D-66 修复）**：`ToolCtx` 新增借用字段 `store`，
  `tool_notify` 推送成功后写一条本地 `notify_queue`（decision/action/notify）。
  D-66 已消：`hub_notify_post_json` 改为自拼 raw（真正带 body）走新增的
  `hub_http_send_raw_secure`；`hub_notify_body_ok` 从错误的 HubKV 强转改为 IR
  取 status/errcode/retcode。`agent_control_plane` 第 9 档实测
  webhook=True、本地 `notify_queue` unacked=1。
- **完成（2026-12-28，审批审计）**：新增 `L6-app/agent/audit.bs`：
  每账户 `<store>/<account>/approval_audit.jsonl`；`host_approve` 发帧前记
  `ask`（request 号 + 问句），`m_session_permission` 记 `answer`（allow/deny），
  都带毫秒时间戳。`agent_control_plane` 的 approval 档实测审计恰好
  `["ask","answer"]`，ask 含 `tool=mcp`、answer 为 `allow`。
- **完成（2026-12-28，通知去重）**：`nq_add_unique(q, ..., window_ms)`：
  同 level/title/body 且未确认、时间在 now-window 内的项视为重复，回 1 不写；
  `tool_notify` 用 60 秒窗口避免重试刷屏。`notify_queue` 案 18→25 条 PASS
  （窗口内重复、超窗新增、不同标题新增）。
- **完成（2026-12-28，审计检索/轮转）**：`audit_find`（从后往前关键词回查）与
  `audit_trim`（只留最后 N 行，原子替换）；`agent_host` 新增 `audit/find` RPC；
  新增 `audit` 案 14 条 PASS；`agent_control_plane` approval 档实测
  `audit/find` 命中 ask、未命中 null。
- **完成（2026-12-28，持久化去重）**：`nq_dup_within` 改为**已 ack 也算**，
  窗口内同 level/title/body 仍视为重复；`notify_queue` 案 25→27 条 PASS
  （ack 后窗口内再补仍回 1、计数不变；超窗才允许新一条）。
- **完成（2026-12-28，审计按时间检索）**：`audit_find_since` 按行内 `ts` 过滤；
  `audit/find` RPC 收 `since_ms`（数字/字符串）；`audit` 案 14→16 条 PASS
  （未来时间不命中、0 命中）；approval 档实测未来 since 回 null。
- **完成（2026-12-28，审计按等级检索）**：`audit_find_kind` 按 `kind`
  （ask/answer）过滤；`audit/find` RPC 收 `kind`；`audit` 案 16→18 条 PASS
  （ask 命中、answer 不命中）；approval 档实测 kind=answer 回 null。
- **完成（2026-12-28，跨账户去重）**：`nq_dup_global` 扫描 `<store>/*/notify_queue.jsonl`，
  `nq_add_unique_global` 先查全局再写；`tool_notify` 改用全局版；
  `notify_queue` 案 27→34 条 PASS（alice 有、bob 窗口内补同一条回 1 不写；
  不同标题可写）。
- **完成（2026-12-28，审计 actor）**：`audit_append` 增加 actor 字段，host 传
  账户名；`audit` 案 18→19 条 PASS（find "alice" 命中 ask）；approval 档
  实测审计仍 ask+answer。P4-02 的「问了什么/谁答/何时」齐了。

### [~] AUTO-P4-03 CLI 交互审批/多轮

- **现状（2026-12-29）**：`bs ask --ask` 在本机 stdin 上一问一答
  （`y`/`n`/`a`=本次会话全部）；`--approve all|run,bash` 静态白名单；
  两者都不给仍默认拒。多轮靠 `--session ID` 跨调用续接。
- **完成**：`cli_gate` ③之十 扩了 allow/deny/EOF/a 四档；`approve_list` 18 条。
  真模型实测 `--approve all` 下 write→compile→run 7 轮收敛（见 `docs/live_bench.md` §5.3）。
- **仍缺**：单进程内多轮 REPL（当前每次 `bs ask` 起一个 bsagent，靠 `--session` 续）。

### [ ] AUTO-P4-04 GUI agent 通道门禁

- **现状**：`gui_real_click_gate` 测 UI，不测 `bsclient --agent` 的 agent 通道；
  Linux 真窗口臂未落。
- **任务**：Windows 补 `bsclient --agent` 端到端；Linux Xvfb 对照臂。
- **验收**：发送 prompt → agent 回执 → UI 更新；断线重连。

### [x] AUTO-P4-05 自治策略与 kill switch

- **任务**：何时自动、何时问人、何时停；预算/风险/审批；一键停。
- **验收**：策略表 + 门禁；越权操作被拒；kill switch 生效。
- **完成（2026-12-28，由 AUTO-P2-06 覆盖）**：`autonomy.bs` 策略表 +
  `tool_guard` 的 `GUARD_AUTONOMY_LEVEL/KILL`：越级动作 DENY、ASK 强制审批、
  kill switch 只放只读；`bsagent --autonomy/--kill-switch` 已接。
  `autonomy` 31 条 + `autonomy_guard` 14 条 PASS。**仍缺**：预算/回滚接线。

### [x] AUTO-P4-06 CLI 与 agent 功能对齐

- **任务**：CLI 不能把 agent 已有能力挡在门外；新 agent flag / JSON-RPC 方法
  必须能从 CLI 走到。
- **完成（2026-12-29，live 实测）**：
  - `bs rpc <method> [params_json]`：真起 `bsagent`、走同一条 ACP 通道、
    原样打印响应；缺方法回 2，方法失败（如 `-32601`）回 3。覆盖 `idle/pick`、
    `session/resume`、`system/health` 等此前只能手写 stdio 帧的方法。
  - `bs <cmd> ... -- <bsagent 参数>`：`--` 之后原样进 argv，新 flag 不必再在
    `bs_cli.bs` 抄一遍（`--autonomy`/`--kill-switch`/`--idle-max` 已验）。
  - 修 `--ws`/`--store` 相对路径：`bsagent` 启动时 `hub_path_abs` 归一化，
    否则 `read`/`write` 报「工作区未配置（需绝对路径）」（live 实测模型烧 3 轮后放弃）。
  - `bs ask --approve all|run,bash`：给非交互会话挂审批回调（新增
    `approve_list.bs` 纯判定 + `bs_cli` 接线）。此前 `run`/`bash` 是
    APPROVE_ALWAYS，CLI 没回调 ⇒ 一律拒，live 实测 `run` 连失 3 次、15 轮撞顶。
- **验收**：`tests/cli_gate.sh` ③之八（rpc 三例 + 缺方法 rc）、③之九（`--` 透传
  三项 + 带值参数）、③之十（`--approve` 五例：all/未给/bash/run/runner 边界）
  全 PASS；`tests/cases/approve_list.bs` 18 条 PASS；真 LongCat 读数见
  `docs/live_bench.md` §五。
- **关联**：`docs/live_bench.md`。

---

## 六、建议执行顺序（第一轮）

1. **AUTO-P0-02**（README 交付形态）—— 低成本、用户可见。
2. **AUTO-P0-03**（l46 进 GATES）—— 低成本、防回归。
3. **AUTO-P0-04**（health/metrics）—— 服务器与空闲调度的地基。
4. **AUTO-P0-05**（行为验收）—— 任务模式与自修复的裁判。
5. **AUTO-P0-06**（沙箱 Tier 1）—— 安全边界。
6. **AUTO-P0-01**（Windows `bs serve`）—— 需要 Windows 实机/CI。
7. **AUTO-P1-01**（Task Contract）—— 五类任务的统一入口。
8. **AUTO-P2-01/02**（空闲调度 + 自修复）—— 真正的闭环起点。

---

## 七、当前状态

- [x] 基线全量：`PASS=436 FAIL=0 SKIP=29 SCOPE=465`
- [x] agent 门禁全绿（见头部）
- [x] 22 条 L4–L6 零引用已补登（D-64）
- [x] `l46_consumers.sh` 接进 GATES（第 61 道，D-64）
- [x] README 交付形态对齐（D-65）
- [x] `system/health` / `system/metrics`（AUTO-P0-04）
- [x] 运行时依赖台账（AUTO-P0-08；220 extern 基线，新增判红）
- [x] CLI 与 agent 功能对齐（AUTO-P4-06；`bs rpc` + `--` 透传 + 相对 ws 归一化 + `--approve`/`--ask`）
- [x] 行为验收门（AUTO-P0-05，魔数级；具体输出断言留 P1-01）
- [x] 沙箱 Tier 1（AUTO-P0-06；Tier 2/3 留 P3-08）
- [x] Task Contract `accept`（AUTO-P1-01；D-30 消账）
- [x] 文档任务验收（AUTO-P1-02，PDF 关键文本/图片/页数）
- [x] 图片任务验收（AUTO-P1-03，raster + SVG 图层/元素/包围盒）
- [x] 视频任务验收（AUTO-P1-04，MP4/MKV/AVI/APNG/GIF 真解码 + 帧/时长/音视频）
- [x] 3D 任务验收（AUTO-P1-05，OBJ/STL/PLY/GLB 解析 + 顶点/面/网格数）
- [x] 网格导入（AUTO-P1-05b，OBJ/STL/PLY → HubMesh）
- [x] GLB 导入（AUTO-P1-05c，JSON+BIN → HubMesh）
- [x] 材质/UV/法线验收（AUTO-P1-05d）
- [x] 多模态 `image_url`（AUTO-P1-07，D-27 消账）
- [~] 长任务 journal + 状态机 + 幂等键 + 心跳（AUTO-P1-06；硬超时/自动重放仍缺）
- [~] 空闲调度器队列/选题/7 天模拟 + idle RPC + --idle-once/--idle-loop/--idle-max/--idle-max-tokens + 摘要行/工具计数/摘要正文（AUTO-P2-01；CPU 配额/更细摘要仍缺）
- [~] 修复账本 + 四阶段状态机 + repair/start RPC（AUTO-P2-02；worktree/沙箱/自动闭环/回滚仍缺）
- [~] 失败签名聚类/回查 + fix RPC（AUTO-P2-05；自动沉淀/画像接线仍缺）
- [~] 自治等级策略表 + tool_guard 接线（AUTO-P2-06；预算/回滚/CLI 仍缺）
- [~] 状态 journal 与幂等（AUTO-P3-05，由 P1-06 覆盖；自动重放仍缺）
- [x] 自治策略与 kill switch（AUTO-P4-05，由 P2-06 覆盖；预算/回滚仍缺）
- [~] 自扩展工具包 manifest 校验 + 注册前取字段 + 登记 + 编译/测试 + 灰度/回滚状态/回滚晋级/报告（AUTO-P2-03；实际切流/回滚执行仍缺）
- [~] hub 插件 manifest 合同 + 能力发现 + 登记 + conformance + 卸载（AUTO-P2-04；实际动态加载/沙箱仍缺）
- [x] 通知队列/摘要 + notify RPC + tool 接线 + 审批审计 + 去重（含跨账户）+ 审计检索/轮转/按时间/按等级/actor（AUTO-P4-02；D-66 已消）
- [~] watchdog + systemd/supervisord 单元 + open turns 读数 + session/resume + --resume-once + 僵尸回收（AUTO-P3-01；信号优雅退出仍缺）
- [x] store zip 备份/恢复 + AES-GCM 加密 + 子目录选择 + 续跑演练 + 权限保留（AUTO-P3-06）
- [ ] 本文剩余 P0/P1/P2/P3/P4 项

### 剩余项与阻塞原因（2026-12-29）

| 项 | 为什么现在不能标完成 |
|---|---|
| P0-01 / P0-07 | 需要 Windows 实机或 Windows CI；本机只有 Linux，`hub_execvp` 的 `_WIN32` 分支无法验证 |
| P1-06 | 自动重放需要编排器按 journal 重放工具调用；当前只做恢复提示 + 已完成键清单 |
| P2-01 | CPU 配额需要 OS 级采样；「改了什么」需要 diff 采集；信号优雅退出需要 runtime signal API |
| P2-02 | 实际复现→定位→最小 edit→复验需要在隔离 worktree 里跑模型并回滚；当前有 plan/ledger/repair-start |
| P2-03 | 实际切流/回滚需要包管理器/加载器；当前有状态与报告 |
| P2-04 | 动态加载/热更新需要插件 ABI 与沙箱；当前只做 manifest/登记/conformance/卸载 |
| P3-01 | 信号优雅退出需要 runtime signal API（当前只有 watchdog trap） |
| P3-02 | per-session arena/多连接是宿主架构改动 |
| P3-03 | token→account 路由与授权需要新的认证层 |
| P3-04 | 资源配额需要 OS 级 CPU/内存采样 |
| P3-07 | 自更新/签名/灰度需要发布通道与签名密钥 |
| P3-08 | Landlock/seccomp/容器需要内核与 root 权限 |
| P4-01 | `ask_user` 需要新的反向问答协议/待答表（现有审批只有 allow/deny） |
| P4-03 | 交互审批/`--session` 多轮已通；单进程 REPL 仍缺 |
| P4-04 | GUI agent 通道需要 Windows 客户端或 Xvfb 真窗口 |

## 八、进度记录

- **2026-12-28**：建立本 TODO；完成 AUTO-P0-02（README 交付形态，D-65）与
  AUTO-P0-03（`l46_consumers.sh` 进 GATES，D-64）。验证：
  `bash tests/all_gates.sh --gate=l46_consumers.sh` PASS（1.602s）；
  `bash tests/ci_entry_sync.sh` / `bash tests/doc_index_sync.sh` /
  `bash tests/debt_ledger.sh` 全 PASS。
- **2026-12-28**：完成 AUTO-P0-04（health/metrics）。`agent_host.bs` 新增
  `system/health` / `system/metrics` 与遥测字段；`agent_host` 案增 12 条判线；
  `run.sh =agent_host` / `agent_ui_page_roundtrip` / `agent_multi` /
  `subagent_relay` / `agent_project` / `agent_control_plane` / `cli_gate` 全 PASS；
  `bin/bsagent` 端到端两行 JSON 均 `status:ok`。
- **2026-12-28**：完成 AUTO-P0-05（行为验收门，魔数级）。`verifier.bs` 新增
  `verifier_probe` / `verifier_run_auto`，`artifact.probe` 按扩展名分派；
  `orch_closing_gate` 的 GOAL_GENERATE 要求至少一个工件过魔数验收。
  `verifier` 案 7→19 条、`agent_artifact_gate` 10→11 条，两案 `run.sh` PASS。
- **2026-12-28**：完成 AUTO-P0-06（沙箱 Tier 1）。`bash`/`run` 均
  `APPROVE_ALWAYS`；新增 `--allow-bash` / `--allow-run`；`tool_guard_bash_net`
  默认拒 curl/wget/nc/ssh/scp/rsync 等出网命令，`--allow-net` 才放行；
  `guard_exec_policy` 增 3 条并 PASS。Tier 2/3 仍缺，留 P3-08。
- **2026-12-28**：完成 AUTO-P1-01（Task Contract `accept`）。`session/prompt`
  新增 `accept`；`OrchCfg.accept` + `orch_accept_run`；收尾门优先执行声明验收。
  `agent_artifact_gate` 10→15 条；`agent_control_plane` approval 场景带
  `accept=artifact.probe:<tmp>` 端到端 PASS；D-30 消账。
- **2026-12-28**：完成 AUTO-P1-02（文档任务验收）。`verifier_doc_accept` 用
  `doc_pipe` 转 `docjson`，统计块数 + 关键文本；`doc.parse` 升级为真解码；
  `doc.accept:<path>?text=...&tables=N&images=N&pages=N` 可用。
  `verifier` 案 19→23 条，PASS。
- **2026-12-28**：完成 AUTO-P1-03 raster 部分。`verifier_image_accept` 真解码
  PNG/JPEG/GIF/BMP/TIFF/ICO/PNM，按 format/width/height/min_width/min_height/
  channels 验收；`verifier` 案 23→28 条，PASS。SVG 图层/包围盒留 P1-03b。
- **2026-12-28**：完成 AUTO-P1-04（视频任务验收）。`verifier_video_accept` 真解码
  MP4/MKV/AVI/APNG/GIF，按 format/width/height/frames/duration/audio/subs 验收；
  `verifier` 案 28→34 条，PASS。H.264/HEVC/AV1 编码仍缺（当前 MJPEG）。
- **2026-12-28**：完成 AUTO-P1-05（3D 任务验收）。`verifier_mesh_accept` 解析
  OBJ/STL/PLY/GLB，按 min_verts/min_tris/min_meshes 验收；`verifier` 案 34→39 条，
  PASS。通用网格导入/材质/UV 验收留 P1-05b。
- **2026-12-28**：完成 AUTO-P1-03b（分层 SVG 验收）。`verifier_svg_accept` 用
  `hub_imagedoc` 真导入，验收 layers/elements/canvas/ink/bounds；`verifier` 案
  39→42 条，PASS。图片任务验收全部完成。
- **2026-12-28**：完成 AUTO-P1-07（多模态 `image_url`）。复核发现
  `tool_read.bs:tr_attach` 已实现图片 `USER_RAW` 回灌，`llm_provider` 原样嵌入；
  `agent_llm_min` t4b PASS。D-27 消账。
- **2026-12-28**：完成 AUTO-P1-05b（网格导入）。`verifier_mesh_import` 真解析
  OBJ/STL（ASCII+二进制）/PLY（ASCII）进 `HubMesh`，按 min_verts/min_tris 验收；
  `verifier` 案 42→47 条，PASS。GLB 完整解析/材质/UV 留 P1-05c。
- **2026-12-28**：完成 AUTO-P1-05c（GLB 导入）。`verifier_glb_import` 解析
  JSON+BIN chunk，支持 POSITION/indices/多 mesh；`mesh.import:cube.glb` 通过。
  材质/UV/法线验收留 P1-05d。
- **2026-12-28**：完成 AUTO-P1-05d（材质/UV/法线验收）。`verifier_glb_import`
  统计 materials 数量并检查 TEXCOORD_0/NORMAL 的 count 与 POSITION 一致；
  `verifier` 案 47→50 条，PASS。
- **2026-12-28**：完成 AUTO-P1-06 journal 底座。新增 `journal.bs`（每会话
  JSONL 追加日志）+ `agent_host` 每轮 turn_start/turn_end；`journal` 案 8 条
  PASS。状态机/幂等/自动恢复仍缺。
- **2026-12-28**：完成 AUTO-P1-06 状态机底座。`journal_open_turn` +
  `turn_start/turn_end/resume` 辅助；`agent_host` 检测到未闭合轮先写 resume。
  `journal` 案 8→10 条 PASS。幂等工具/自动恢复/心跳仍缺。
- **2026-12-28**：完成 AUTO-P1-06 工具事件 + 幂等键。`journal_tool_key` 按
  `工具名 + crc32(参数)` 生成稳定键；编排层每次真执行工具前后写
  `tool_start`/`tool_end`；`journal_last_turn_keys` 汇总崩溃轮已完成的键，
  恢复提示列出「不要重复执行」。`journal` 案 10→17 条 PASS；`agent_host`、
  `agent_artifact_gate`、`agent_loop_min` 等案全 PASS。心跳/超时仍缺。
- **2026-12-28**：完成 AUTO-P1-06 心跳/停滞读数。`journal_append_heartbeat` +
  `journal_last_heartbeat_ms` + `journal_stale_ms`；编排层每个工具批次写心跳；
  恢复提示带「上次心跳距今 N 秒」。`journal` 案 17→21 条 PASS。单次工具硬超时
  仍靠 `bash` 自带 `timeout_ms`，任务级墙钟在预算里。
- **2026-12-28**：修 `tests/scan.sh` 单文件上限 60→120 秒。`L6-app/agent/bs_agent.bs`
  实测 64.7 秒（本树）/ 65.3 秒（`git worktree` 的 HEAD 基线）——旧上限低于真实
  耗时，红的是「退出码 124 而无可数诊断」。120 ≈ 实测 1.8 倍余量；负对照仍 60 秒。
- **2026-12-28**：完成 AUTO-P2-01（空闲调度器）。新增 `idle.bs`：JSONL 队列、
  风险/预算选题（低风险自动、中风险通知、高风险阻塞）、7 天模拟、原子落盘；
  `idle_scheduler` 案 32 条 PASS。与 `bs_agent` 空闲主循环的接线仍缺。
- **2026-12-28**：`agent_host` 新增 `idle/pick` / `idle/done` RPC；`agent_control_plane`
  增第 5 档端到端（pick→t1、user_active 不取、done 后不再取），PASS。
- **2026-12-28**：`bsagent --idle-once`：取一个低风险项，合成 initialize →
  session/new → session/prompt 跑一次，status=0 记 done，否则 blocked；
  `agent_control_plane` 第 6 档实测 mock 收到 1 次 prompt、t1=done、t2=open。
- **2026-12-28**：`bsagent --idle-loop --idle-interval SEC`：反复取低风险项跑，
  无项时睡 interval 再试；`agent_control_plane` 第 7 档实测 2 次 prompt、
  t1/t2=done、高风险 t3=open。配额/每日摘要/优雅退出仍缺。
- **2026-12-28**：`bsagent --idle-max N`：处理满 N 项后自行退出（0=不限）；
  第 7 档改为 3 低 + 1 高，实测 2 次 prompt、t1/t2=done、t3/t4=open。
  跨项 token/CPU 配额、每日摘要正文、信号优雅退出仍缺。
- **2026-12-28**：新增 `repair_plan.bs` 四阶段状态机（reproduce→locate→patch→
  verify；复验失败回 locate、到上限 stopped；可挂 fix_ledger 先验）；
  `repair_plan` 案 15 条 PASS。真正跑命令/最小 edit/自动回归/回滚仍缺。
- **2026-12-28**：新增 `notify_queue.bs` 通知队列/摘要（decision/approval/failure；
  add/ack/count/digest/since；原子落盘、坏行跳过）；`notify_queue` 案 18 条 PASS。
- **2026-12-28**：`agent_host` 新增 `notify/digest` / `notify/ack` RPC；
  `agent_control_plane` 第 8 档实测 unacked=3 → ack → unacked=2 且摘要不再含
  该项。
- **2026-12-28**：`ToolCtx` 加借用 `store`；`tool_notify` 推送成功后写本地
  `notify_queue` 审计副本。
- **2026-12-28**：D-66 已消。`hub_notify_post_json` 自拼 raw（带 body）走
  `hub_http_send_raw_secure`；`hub_notify_body_ok` 改走 IR（旧代码把 IR model
  强转 HubKV 会崩）。`agent_control_plane` 第 9 档实测 webhook=True、
  本地 notify_queue unacked=1。
- **2026-12-28**：新增 `audit.bs` 审批审计：ask/answer 各一条（request 号 +
  问句/allow-deny + 毫秒时间戳）；`agent_control_plane` approval 档实测
  `["ask","answer"]`，ask 含 `tool=mcp`、answer 为 `allow`。通知去重/审计检索仍缺。
- **2026-12-28**：`agent_host` 新增 `fix/record` / `fix/find` RPC；`agent_control_plane`
  第 10 档实测两条修复落盘、关键词命中、未命中 null。自动回归/记忆沉淀仍缺。
- **2026-12-28**：新增 `scripts/bsagent_watchdog.sh` + `deploy/bsagent.service`；
  `tests/bsagent_watchdog.sh` 7 条 PASS（非 0 重启上限、正常退出不重启、
  kill -9 后重新拉起、单元 Restart=always/RestartSec=1），已接进 `ci.sh --fast`。
  supervisord/僵尸回收/优雅退出仍缺。
- **2026-12-28**：通知去重 `nq_add_unique`（level/title/body + 时间窗口），
  `tool_notify` 用 60 秒窗口；`notify_queue` 案 18→25 条 PASS。
  审计检索/轮转、持久化去重仍缺。
- **2026-12-28**：新增 `deploy/bsagent.supervisord.conf`（autostart/autorestart/
  startretries/stopwaitsecs/killasgroup/日志轮转）；watchdog 门禁 7→9 条 PASS。
  僵尸回收/优雅退出仍缺。
- **2026-12-28**：审批审计补检索/轮转：`audit_find` / `audit_trim` /
  `agent_host audit/find`；新增 `audit` 案 14 条 PASS；approval 档实测命中/
  未命中。持久化去重仍缺。
- **2026-12-28**：`bsagent --idle-max-tokens N` 累计 token 配额；第 11 档实测
  1 次 prompt 后退出、第二项不动。CPU 配额/每日摘要/信号优雅退出仍缺。
- **2026-12-28**：`idle_summary_line` + `--idle-loop` 退出时打摘要行；
  `idle_scheduler` 案 32→33 条 PASS。「做了什么/改了什么」的每日摘要正文仍缺。
- **2026-12-28**：`journal_scan_open` + `system/health open_turns`；`journal`
  案 21→23 条 PASS。
- **2026-12-28**：`journal_open_list` + `agent_host session/resume`；第 12 档
  实测 s1 open / s2 closed → count=1、sessions=[s1]。
- **2026-12-28**：`bsagent --resume-once` 对未闭合 journal 跑一轮续跑提示；
  第 13 档实测 mock 收到 1 次 prompt、journal 留 `resume` + `turn_end`。
  僵尸回收/信号优雅退出仍缺。
- **2026-12-28**：`audit_find_since` + `audit/find since_ms`；`audit` 案
  14→16 条 PASS，approval 档实测未来 since 回 null。按等级检索/跨队列去重仍缺。
- **2026-12-28**：`journal_tool_count` + `--idle-loop` 退出打
  `tools: write/edit/compile/run/bash` 计数；`journal` 案 23→26 条 PASS。
  更细的「改了什么」正文/CPU 配额仍缺。
- **2026-12-28**：`audit_find_kind` + `audit/find kind`；`audit` 案 16→18 条 PASS，
  approval 档实测 kind=answer 回 null。
- **2026-12-28**：`agent_host repair/start`（symptom+gate → 四阶段计划 + fix_ledger
  先验）；第 14 档实测 stage=reproduce、计划含四段推进与历史修复。真正跑命令/
  最小 edit/自动回归/回滚仍缺。
- **2026-12-28**：`hub_plugin_caps` 能力发现；`hub_plugin` 案 12→14 条 PASS。
  动态加载/卸载/热更新/回滚、沙箱/conformance 仍缺。
- **2026-12-28**：watchdog TERM/INT trap 补 `wait`；`bsagent_watchdog` 增
  `wd.no_zombie`，9→10 条 PASS。信号优雅退出仍缺。
- **2026-12-29**：`tool_package_name` / `tool_package_risk` 注册前取字段；
  `tool_package` 案 13→16 条 PASS。
- **2026-12-29**：`tool_package_registry` 登记/按 name 查找/重名拒绝；
  `tool_package_registry` 案 8 条 PASS。
- **2026-12-29**：`tool_package_check` 对 entry/test 各跑一次 `--check`；
  `tool_package_check` 案 5 条 PASS。
- **2026-12-29**：`tool_package_canary` 灰度/回滚状态；案 10 条 PASS。
  实际切流/回滚执行仍缺。
- **2026-12-29**：`hub_plugin_registry` 登记/按 name/capability 查找/重名拒绝；
  `hub_plugin_registry` 案 9 条 PASS。动态加载/沙箱/conformance 仍缺。
- **2026-12-29**：`tpc_rollback` / `tpc_promote` 状态；`tool_package_canary`
  案 10→14 条 PASS。
- **2026-12-29**：`tpc_report` 全量 `name=state` 报告；`tool_package_canary`
  案 14→15 条 PASS。实际切流/回滚执行仍缺。
- **2026-12-29**：运行时依赖台账：220 个 extern 基线 + `runtime_deps.sh` 门禁
  （新增判红/移除 INFO/分类计数）+ `docs/RUNTIME_DEPS.md`；接进 `ci.sh --fast`。
- **2026-12-29**：`bs ask --ask` 本机交互审批（y/N/a=本次会话全部）；
  不给 `--approve`/`--ask` 仍默认拒。`cli_gate` ③之十 扩到 10 条（含 EOF）。
  P4-03 标 `[~]`：交互审批/`--session` 多轮已通，单进程 REPL 仍缺。
- **2026-12-29**：CLI 与 agent 对齐（AUTO-P4-06）。真 LongCat 实测发现：
  相对 `--ws/--store` 会让 `read`/`write` 报「工作区未配置（需绝对路径）」，
  模型烧 3 轮后放弃 ⇒ `bsagent` 启动时 `hub_path_abs` 归一化；agent 的
  JSON-RPC 方法（idle/fix/audit/repair/session.resume）CLI 打不到 ⇒ 新增
  `bs rpc <method> [params]`；新 flag 逐个抄 CLI 必漏 ⇒ 新增 `--` 原样转交；
  `run`/`bash` 是 APPROVE_ALWAYS 而 CLI 没审批回调 ⇒ 一律拒（`run` 连失 3 次、
  15 轮撞顶）⇒ 新增 `--approve all|run,bash` + `approve_list.bs` 纯判定。
  系统提示补 `PB_SKEL_3B` 最小 BS 骨架（顶层语句曾让 compile 连失 6 次）。
  `cli_gate.sh` ③之八/③之九/③之十 共 14 条 + `approve_list` 18 条 PASS；
  读数见 `docs/live_bench.md` §五。
- **2026-12-29**：`hub_plugin_conformance` 能力包含检查；案 5 条 PASS。
- **2026-12-29**：`hpr_remove` 卸载；`hub_plugin_registry` 案 9→11 条 PASS。
  实际动态加载/沙箱仍缺。
- **2026-12-28**：`nq_dup_global` / `nq_add_unique_global` 跨账户去重；
  `tool_notify` 改用全局版；`notify_queue` 案 27→34 条 PASS。
- **2026-12-28**：`audit_append` 加 actor；host 传账户名；`audit` 案 18→19 条
  PASS。P4-02 的队列/分级/digest/审计（什么/谁/何时）齐了，标记完成。
- **2026-12-28**：`nq_dup_within` 改为已 ack 也算，窗口内同通知不重复入队；
  `notify_queue` 案 25→27 条 PASS。跨队列/跨账户持久化去重仍缺。
- **2026-12-28**：新增 `backup_enc.bs`（HKDF-SHA256 + AES-256-GCM）；`backup_enc`
  案 7 条 PASS（roundtrip、错口令、改 tag）。
- **2026-12-28**：`backup_store`/`restore_store` 传子目录即按用户/会话选择；
  `backup` 案 7→11 条 PASS（只备份 sub/、a.txt 不出现）。
- **2026-12-28**：`backup_drill` 案 11 条 PASS：加密备份→删 store→解密恢复→
  `session_open` 读回、`journal_scan_open=1`。
- **2026-12-28**：备份保留权限：zip 内 `MODES`（`rel\tmode`）+ 恢复 `hub_chmod`；
  `backup` 案 11→12 条 PASS（0600 仍是 0600）。P3-06 标记完成。
- **2026-12-28**：新增 `backup.bs` store zip 备份/恢复（stored；二进制读写；
  `mf_rel_ok` 防 zip-slip）；`backup` 案 7 条 PASS（备份→删源→恢复内容一致）。
  加密/权限/任务续跑演练仍缺。
- **2026-12-28**：完成 AUTO-P2-02 的 fix ledger 底座。新增 `fix_ledger.bs`：
  每账户 JSONL 修复账本（症状/根因/补丁/验证 + 毫秒时间戳），关键词从后往前
  回查最近一次同类修复；`fix_ledger` 案 13 条 PASS。隔离 worktree/沙箱、
  自动闭环、自动回归测试、回滚仍缺。
- **2026-12-28**：完成 AUTO-P2-05 的失败签名聚类。`fix_sig` 归一化症状
  （小写/数字→#/标点空白归一/UTF-8 保留），`fix_append` 存 `sig`，
  `fix_find_sig` 按签名回查最近同类；`fix_ledger` 案 13→18 条 PASS。
  自动沉淀 regression test、memory/CKB/skill 与画像接线仍缺。
- **2026-12-28**：完成 AUTO-P2-06 的自治等级策略表。新增 `autonomy.bs`：
  L0–L4 对读/写/执行/出网/合并/部署给 allow/ask/deny；越级一律 deny；
  kill switch 只放只读；`autonomy` 案 31 条 PASS。宿主审批/预算/回滚接线仍缺。
- **2026-12-28**：自治等级接进 `tool_guard`：`GUARD_AUTONOMY_LEVEL/KILL` 默认 L4；
  DENY 直接拒、ASK 强制审批回调；新增 `autonomy_guard` 案 14 条 PASS
  （L0 写=拒且不落盘、L1 写=放行、L2 执行=放行、kill switch 写=拒/读=放行）。
  `bsagent --autonomy 0..4` / `--kill-switch` 已接（默认 L4 不变）；预算/回滚仍缺。
- **2026-12-28**：P3-05 标记部分完成（journal/工具事件/幂等键/心跳由 P1-06 覆盖，
  自动重放仍缺）；P4-05 标记完成（策略表/tool_guard/kill switch 由 P2-06 覆盖，
  CLI 参数仍缺）。
- **2026-12-28**：完成 AUTO-P2-03 的 manifest 校验。新增 `tool_package.bs`：
  工具包格式（name/version/description/entry/test/risk/approval/effects/progress）
  + 相对路径/文件存在性校验 + 专属错误码；`tool_package` 案 13 条 PASS。
  编译/测试/注册/灰度/回滚与 MCP/skill 同形仍缺。
- **2026-12-28**：完成 AUTO-P2-04 的插件 manifest 合同。新增 `hub_plugin.bs`
  （name/version/abi/entry/capabilities/risk）+ 共用 `manifest_util.bs`；
  `hub_plugin` 案 12 条 PASS。动态加载/卸载/热更新/回滚、沙箱/配额、
  能力发现与 conformance 仍缺。
- **2026-12-28**：修 `agent_ui_stream` 的 `OrchCfg` 字面量（补 `accept`/
  `journal_fn`/`journal_uctx`）——P1-01/P1-06 加字段后该栈上视图构造没跟上，
  全量 `run.sh` 唯一一红；单案复跑 PASS。全量套件在本机 30 分钟未跑完
  （超时被杀），agent 子集另跑。

> 每完成一项，把 `[ ]` 改 `[x]`，并在项下补“完成读数 + 门禁命令 + 日期”。
