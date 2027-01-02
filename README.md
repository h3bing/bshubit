# bshubit — bsAgentClient ⇄ bsAgent

> 仓库：主仓库 <https://github.com/h3bing/bshubit>（GitHub）· 国内镜像 <https://gitee.com/h3bing/bshubit>（Gitee）· 版本 **0.1.0**（预发布）· 许可 **MIT + 内嵌 TCC（LGPL-2.1）**

**一句话：本仓库最终交付一个智能体产品——客户端 `bsAgentClient` 经一条 ACP 通道对接智能体 `bsAgent`；语言、编译器、支持库 hub 全部是为它铺的地基。**

bshubit 没有给现有语言挂一个 AI 插件，而是反过来问：如果「编程」的主体从人变成大模型，承载它的语言、编译器、界面与工作流该长什么样？为此它选择把整套地基自己手搓。设计依据见 [`AI编程范式.md`](AI编程范式.md)，完整体系总纲（1400+ 行，即原 README）见 [`docs/总纲.md`](docs/总纲.md)。

**仓库与镜像**：**GitHub 是主仓库**（提交、Issue、发布以它为准）；**Gitee 是国内镜像**，供国内环境克隆与下载。两边内容应保持一致；同步时先推主仓库、再推镜像（本地 remote 名分别为 `github` / `gitee`）：

```bash
git clone git@github.com:h3bing/bshubit.git       # 主仓库
git clone https://gitee.com/h3bing/bshubit.git     # 国内镜像
git push github master && git push gitee master    # 同步两端
```

---

## 一、交付形态：bsAgentClient 与 bsAgent

```
┌────────────────────────────┐   ACP / JSON-RPC（stdio，一行进一行出）   ┌─────────────────────────────┐
│       bsAgentClient         │  ←───── A2UI 帧（下发界面）─────         │           bsAgent            │
│       完整而简单的 GUI       │  ──────→ 事件 / 审批（上行）─────        │  文档解析 · 网络通讯 · 机器学习 │
│        bin/bsclient          │                                        │        bin/bsagent           │
└────────────────────────────┘                                        └─────────────────────────────┘
```

两端各司其职，严格分层：

| 主体 | 产物 | 职责 | 代码规模（实测） |
|---|---|---|---|
| **bsAgentClient** | `bin/bsclient` | 真窗口/无头统一客户端：只做「解树 → 算布局 → 画 → 回事件」四件事；`--window` 开真窗口，缺省无头出 PNG | `L6-app/gui` 8 只 / 8,456 行 |
| **bsAgentClient（旧无头）** | `bin/bsclientgui` | 旧的无头 stdin 帧渲染工具，不开真窗口；保留给既有脚本 | `L6-app/gui` 1 只 |
| **bsAgent** | `bin/bsagent` | 体系核心：系统提示、会话、工具调用、记忆、任务树、审批、LLM 端点 | `L6-app/agent` 103 只 / 56,923 行 |
| **bs CLI** | `bin/bs` | 命令行门面：`ask` / `sessions` / `show` / `project` / `config` / `serve` / `rpc`（直调任意 agent JSON-RPC 方法）/ `-- <agent 参数>`（原样转交）/ `--approve all\|run,bash`（非交互审批白名单）/ `--ask`（本机交互审批），复用 ACP 客户端，退出码固定 | `L6-app/agent` 1 只 |

三条不可协商的接缝：

- **客户端不持有业务真相**：界面由智能体动态决定（模板选择 + 填充），客户端不认识「业务」二字，只按控件表绘制并回传事件。
- **只有一条通道**：两端仅经 ACP / JSON-RPC（stdio）通信，不共享内存、不共享状态。
- **GUI 只服务七件事**：登录、选工作目录、输入需求、确认任务、选方案、看进度、收产物——把人放在「发起者 + 验收者」的位置，其余一概不做。

---

## 二、为什么手搓 hub（而不是引第三方库）

bsAgent 需要文档解析、网络通讯、机器学习三块能力。按常规做法，引第三方库最省事，但本项目**刻意不用**，原因只有一句话：

> **大模型编译、调试自己的产物时，需要「明明白白看见」每一行；第三方库是黑盒，出了问题只能隔着接口猜——而接口以下发生的事，恰恰是调试最需要的。**

于是选择把支持库（`hub`）手搓成六层，让每个格式、每条协议、每个算法都摊开在源码里：

- **可读即可调试**：模型生成的代码一旦出错，可顺着调用一路读到底层，而不是撞在 `.so` 边界上。
- **统一内部表示**：一切数据收敛为一棵 IR 树，格式差异只留在最边缘的编解码器里——新增格式只写编解码器，不动核心。
- **诊断带改法**：编译器不只说「哪里错」，还直接说「改成什么」。审查者是模型，模型比人更需要直接给改法。
- **零隐式转换、显式偏移**：BS 语言去掉 `if / while / for`（只剩 `when` / `loop`）、结构体显式 `@偏移`、**数值零隐式转换**（整数 / 浮点 / 布尔之间一律显式 `as`，浮点→整数溢出按 UB 处理），每一条都在降低模型写错的概率。

---

## 三、快速开始

### 1. 装依赖

Debian / Ubuntu：

```bash
sudo apt install libtcc-dev tcc
```

- 引导编译器**默认用 `tcc` 编译**（整条构建链只需 tcc + python，不再依赖 gcc）；要换回 gcc：`make CC=gcc`，此时再装 `build-essential`。
- `libtcc` **必须 0.9.27**（内嵌 C 后端，行为锚定此版本）；`tcc` 包提供 TCC 自带的 `<stddef.h>` 等系统头，缺一即构建失败。
- 装了 `libtcc-dev` 却没装 `tcc`，构建时会报 `include file 'stddef.h' not found`。
- 自建 tcc 装在**非标准前缀**（`~/.local`、`/opt`、conda、nix）时，用 `make LIBTCC_DIR=<prefix>`（约定 `include/libtcc.h`、`lib/libtcc.a`）。
- Windows 用 MinGW-w64 + Git Bash；内嵌 TCC 运行时随仓库提供（`tcc/`），不必单独装。
- Windows 下若 `mingw32-make` 默认走 `/usr/bin/sh` 导致 `copy: command not found`，用
  `mingw32-make SHELL=cmd.exe bootstrap`（Makefile 的 Windows 配方是 cmd 语法）。

完整依赖与平台矩阵见 [`DEPENDENCIES.md`](DEPENDENCIES.md)。

### 2. 构建

```bash
make            # ① 编译引导器 → bin/bscc（默认用 tcc；实测约 3 秒）
make bootstrap  # ② 自举出七个交付件：bshost / bslsp / bsagent / bs / bsclientgui / bsagentgui / bsclient（实测约 4.5 秒）
make mcp        # ③ 可选：MCP 交付件 bin/imagemcp + bin/audiomcp + bin/videomcp + bin/guimcp + bin/gismcp + bin/binmcp + bin/docmcp + bin/gbcadmcp（同 make imagemcp / audiomcp / videomcp / guimcp / gismcp / binmcp / docmcp / gbcadmcp）
make sfx        # ④ 可选：自解压工具链 bin/sfxstub + bin/sfxpack（程序 + 资源打成一个单文件）
```

`bin/` 下的可执行产物**不入库**（见 `.gitignore`），必须自己构建。

SDF 几何内核已并入 `bin/gbcadmcp` 的 `sdf_*` 工具（`sdf_help`/`sdf_build`/`sdf_inspect`/
`sdf_tx`/`sdf_export`/`sdf_render`/`sdf_dxf`），不再单独交付独立的 SDF MCP；操作表与交互设计见
[`docs/sdfmcp.md`](docs/sdfmcp.md)。

`bin/imagemcp` 是同一协议下的图像侧 MCP：以 SVG 为底的分层图像文档（图层 + 矢量元素进，SVG / PNG 出）：

```json
{ "mcpServers": { "imagemcp": { "command": "<repo>/bin/imagemcp" } } }
```

操作表、工具目录与闭环反馈见 [`docs/imagemcp.md`](docs/imagemcp.md)。

`bin/audiomcp` 是音频侧 MCP：按时间轴拼接、混音、变声与音效，回执给数字读数，
`render` 回频谱图/波形图 PNG（模型听不见声音，但看得见图），`export` 落 WAV：

```json
{ "mcpServers": { "audiomcp": { "command": "<repo>/bin/audiomcp" } } }
```

操作表、工具目录与反馈闭环见 [`docs/audiomcp.md`](docs/audiomcp.md)。

`bin/videomcp` 是视频侧 MCP：大模型写剧本（canvas / scenes / shots / captions / audio），
服务端分帧渲染、裁切运镜、字幕烧录、多音轨混音与编码出片，并把读数回执给大模型；
`render` 回单帧 PNG（视觉闭环），`export` 落 MP4 / MKV / APNG / GIF：

```json
{ "mcpServers": { "videomcp": { "command": "<repo>/bin/videomcp" } } }
```

剧本格式、工具目录与反馈闭环见 [`docs/videomcp.md`](docs/videomcp.md)。

`bin/guimcp` 是 GUI 侧 MCP：大模型写一帧 A2UI JSON（控件树 + 布局 + 样式），服务端
解帧、算布局、画成 PNG 回给模型，并附布局回执（盒子、`zero_rows`、painted/skipped）；
模型看图改帧，形成「写 → 看 → 改」的视觉闭环。`save`/`hot` 把帧落盘，GUI 客户端用
`--src/--follow` 热加载：

```json
{ "mcpServers": { "guimcp": { "command": "<repo>/bin/guimcp" } } }
```

帧 schema、工具目录与回执读法见 [`docs/guimcp.md`](docs/guimcp.md)。

`bin/gismcp` 是 GIS 侧 MCP：`calc` 收一张扁平 op 表（点/线 + 距离/方位角/包围盒/
面积/包含/CRS/瓦片），逐条回执数值；`route` 在节点 + 边的小图上做 Dijkstra 最短路
（可吸附经纬度、可直接拿回渲染用 GeoJSON）；`geojson` 校验并统计 RFC 7946 文档；
`render` 把 GeoJSON 画成 PNG/SVG 地图（PNG 回 MCP image content）。`calc` 无状态，
每次请求自带点线：

```json
{ "mcpServers": { "gismcp": { "command": "<repo>/bin/gismcp" } } }
```

op 目录、回执读法与边界见 [`docs/gismcp.md`](docs/gismcp.md)。

`binmcp` 是二进制结构查询 MCP：只读地给出 ELF/PE/Mach-O 的格式、位宽、依赖、符号、
节表、导入导出、PE 资源/重定位/PDB、ELF 动态依赖/build-id。适合让工作台在
“跑一个二进制 / 部署一个 DLL / 排查崩溃”之前先看结构：

```json
{ "mcpServers": { "binmcp": { "command": "<repo>/bin/binmcp" } } }
```

工具与边界见 [`docs/binmcp.md`](docs/binmcp.md)。

**`bin/docmcp` 是对外品牌 `Doc2Canvas`（文档出图画布）的 MCP**（0.2.0）：把 `doc_pipe` 的 58 种文档格式
（markdown/html/json/docx/xlsx/pptx/pdf/epub/csv/dxf/mermaid/svg…）经统一 IR **渲染到无限画布长图**
（固定宽度、高度随内容增长，输出 PNG/JPEG/GIF/BMP/TIFF/PNM image content；内置 `doc`/`wechat`/`xhs`/`dark`
预设与 17 项版式/配色参数），并保留 `convert`（格式互转 / 多页 PDF 导出）、`extract`（抽纯文本）、`formats`、`help`。
离线单引擎：无浏览器、无 Office/LibreOffice、无 API Key；输入全走 `content`/`content_b64`，无状态可托管：

```json
{ "mcpServers": { "doc2canvas": { "command": "<repo>/bin/docmcp" } } }
```

魔搭 MCP 广场（可托管部署 / uvx，wheel 构建脚本 `scripts/build_doc2canvas_wheel.py`）：

```json
{ "mcpServers": { "doc2canvas": { "command": "uvx", "args": ["bshubit-doc2canvas"] } } }
```

格式清单、回执读法与边界见 [`docs/docmcp.md`](docs/docmcp.md)；魔搭上架材料见
[`docs/modelscope/doc2canvas/`](docs/modelscope/doc2canvas/README.zh.md)。

`gbcadmcp` 是 JSON 特征树驱动的 CAD 建模 MCP：大模型生成 JSON 特征树，`build` 建树，
`render` 返回 PNG 预览与体积/面积/水密统计，`export` 通过特征树求值写出模型文件（`format=step`
写出内嵌 `BSH_FT_*` 元数据的可编辑 STEP），`tree_import`/`tree_json` 回读后继续修改，形成建模闭环。
`export format=dxf` 内置 GB/T 制图模板（GB/T 14689/14691/17450/18229/10609.1：01–16 图层、
国标线型/线宽/颜色、长仿宋字体样式、A3–A0 图框与 180×56 标题栏），模板见
`resource/gb_dxf_template.json`，说明见 [`docs/gb_dxf_template.md`](docs/gb_dxf_template.md)。
`bin/gbcadmcp` 同时是统一 CAD MCP 入口：一个进程共 40 个工具 —— 16 个主工具保持原名，
STEP 底层内核的 17 个工具加 `step_` 前缀、SDF 内核的 7 个工具加 `sdf_` 前缀（独立服务已退役）：

```json
{ "mcpServers": { "gbcadmcp": { "command": "bin/gbcadmcp" } } }
```

用法、JSON 特征树 schema、实施例与边界见 [`docs/gbcadmcp.md`](docs/gbcadmcp.md)。
`extrude`/`sweep` 支持 `holes`，配合单轮廓旋转可精确表达板/法兰/齿轮/螺母/L 支架等常见规则机械件；
扩展基准与能力边界见 [`docs/cad_suite.md`](docs/cad_suite.md)。

STEP 底层内核以 `step_*` 工具并入同一个 `bin/gbcadmcp`：解析任意 `.step` 文件并做
`step_inspect`/`step_tessellate`/`step_measure`/`step_validate`/`step_render`/`step_export`，
以及网格级 `step_transform`/`step_boolean`/`step_offset`/`step_shell`/`step_repair`/
`step_chamfer`/`step_section` 等运算。底层 STEP 工具手册见 [`docs/stepmcp.md`](docs/stepmcp.md)；内核路线图见
[`plans/step_cad_kernel.md`](plans/step_cad_kernel.md)。
STEP 规则件与 SDF 复杂形可组合为**统一双内核**：同一棵特征树（SDF 为 `typ=9` 节点）、
统一材质/场景/相机/PBR 渲染，统一导出 STL/OBJ/GLB/STEP/DXF；见
[`docs/dual_kernel.md`](docs/dual_kernel.md)。

`sfx` 是「自解压可执行文件」工具链：`bin/sfxstub` 是原生外壳，`bin/sfxpack` 把一棵目录
（内层程序 + 资源）打成 ZIP 追加到外壳后面。运行产物时，外壳解包到临时目录、`chdir`
进去再 `exec` 内层程序，参数与退出码原样透传——交付时只有一个文件：

```bash
make sfx
bin/bshost hello.bs -o payload/hello
bin/sfxpack bin/sfxstub payload app hello
./app arg1 arg2
```

格式（`外壳 + ZIP + 128B trailer`）、平台差异与边界见 [`docs/sfx.md`](docs/sfx.md)。

### 3. 起一次智能体

```bash
printf '{"jsonrpc":"2.0","id":1,"method":"initialize"}\n' | bin/bsagent --account alice --ws ~/ws/alice
# → {"jsonrpc":"2.0","id":1,"result":{"protocol":"acp-1","methods":"initialize,session/new,..."}}
```

没配 LLM 端点时，`session/prompt` 如实回 `HOST_ERR_NO_LLM`（-104），不假装能答。

### 4. 看界面怎么渲染

```bash
make demo       # 渲染示例界面 → out/gui_demo/*.png（8 页，headless 出图）
```

界面是智能体状态的投影：服务端下发一棵控件树，客户端只负责画与回传事件，不持有状态。

### 5. 看它怎么报错

诊断带改法是本项目的核心卖点——它直接告诉模型「为什么不能这么写」，而不是只说「错了」：

```
$ bin/bscc tests/errors/mutability.bs --check
编译错误 (3):
  tests/errors/mutability.bs:6:9: [E1010] 不能修改 'p' 的字段 'x': 参数声明为 const (不可变)
  tests/errors/mutability.bs:10:7: [E1010] 不能赋值给常量 'b' (const 不可变)
```

### 6. 部署为常驻服务（Linux）

`deploy/bsagent.service` 是 systemd 单元（`Restart=always` + `RestartSec=1`）；
`scripts/bsagent_watchdog.sh` 是不依赖 systemd 的兜底：

```bash
# 兜底：非 0/信号退出后 1 秒重启；--max-restarts 0 = 不限
scripts/bsagent_watchdog.sh --max-restarts 0 --restart-delay 1 -- \
  bin/bsagent --store /var/lib/bshubit/store --account alice --ws /var/lib/bshubit/ws

# systemd
sudo install -m 0644 deploy/bsagent.service /etc/systemd/system/bsagent.service
sudo systemctl daemon-reload && sudo systemctl enable --now bsagent

# 或 supervisord
sudo cp deploy/bsagent.supervisord.conf /etc/supervisor/conf.d/bsagent.conf
sudo supervisorctl reread && sudo supervisorctl update
```

门禁：`bash tests/bsagent_watchdog.sh`（非 0 重启上限、正常退出不重启、
`kill -9` 后重新拉起、单元两行），已接进 `tests/ci.sh --fast`。

---

## 四、三条能力线的现状

三条能力线都落在 hub 的 `L4-domain/`，是智能体对外干活的手：

| 能力线 | 现状 | 代表实现 | 尚缺 |
|---|---|---|---|
| **文档解析** | 文本 / 结构化 / 二进制文档均已覆盖（58 支格式注册在 `L5-pipe/doc_pipe.bs:G_DOC_OPS`，统一 `HubIrModel`） | XML、PLIST、JSON、JSONC、JSON5、GeoJSON、IPYNB、YAML、TOML、CSV、Markdown、LaTeX、reST、Mermaid、SVG、DXF、HTML、INI、TXT、TSV、NDJSON、Env、Properties、CommonMark、GFM、MDX、DOCX、XLSX、PPTX、PDF、XHTML、MHTML、EML、ODT/ODS/ODP/ODG、RTF、EPUB、man/roff、RSS/Atom、iCalendar/vCard、SRT/VTT、TTML、ASS、AsciiDoc、Org… | PDF/DOCX 已按结构解析：标题/列表/表格/图像/链接/页眉页脚/脚注/元数据/分页；2D 矢量图形落 `DOC_BLOCK_FIGURE`（规范矢量子树 → SVG 光栅）；PDF 字体走 ToUnicode。行内样式已建模（markdown/html/latex/rst/docx/pptx/odt/odp/pdf 可读写；渲染侧粗/斜/下划线/删除线，其余格式聚合纯文本） |
| **网络通讯** | 最厚的一块 | HTTP/1.1、HTTP/2、TLS、WebSocket、SSE、MQTT、Redis、SMTP/IMAP/POP3、FTP、DNS、SSH | SSH 密钥族已闭环（X25519 落地，`_unimplemented/` 已清空，2026-11-19）；服务端 TLS 仍缺 |
| **机器学习** | 推理闭环 + 训练引擎 | 张量/稀疏/算子（含卷积与池化）、GGUF 读写（全常见量化）、字节级 BPE、Qwen2 前向/prefill/会话/生成/评测/ChatML、数据管道、反向模式 autograd（多头注意力/RoPE/批 mask）、LoRA 与合并导出 | 无 GPU 与服务化；真实规模训练仍待补 |

三者之上还覆盖了图像（PNG / JPEG / GIF / BMP / TIFF…）、音视频、3D 网格（OBJ / STL / GLB / glTF / PLY，含场景图、相机与线框/光栅渲染）、压缩、可执行容器（ELF / PE / Mach-O，含动态依赖、build-id、PE 数据目录/资源/PDB）等格式——它们同样服务于「智能体要看懂、要产出各类材料」。

---

## 五、地基：语言 / 编译器 / hub

产品之下是三层地基，也是全仓代码量最大的部分：

- **BS 语言**：为「生成成功率」而非「程序员体验」设计——语法唯一、特性最少、无隐式转换。**有浮点**（`F32` / `F64`，IEEE 754，见 `bootcompiler/lang_spec.md:164-165,182`），但浮点与整数/布尔之间**必须显式 `as`**，且浮点→整数溢出是 UB —— 收窄的是「隐式」，不是「浮点本身」。规范见 `bootcompiler/lang_spec.md`。
- **编译器**：把自己定位成模型产出的**校验器与执行器**。两套实现互相差分验证：C 引导器 `bootcompiler/`（`compiler.c` 7,769 行 + `bscc_runtime.h` 5,634 行，2026-12-31 现算）+ BS 自举版（`L4-domain/compiler/` 10,516 行）——产物**逐字节一致**，这是「真自举」的判据，不是口号。
- **hub 六层**：`L1-base` → `L6-app` 的支持库，统一 IR，格式即插件。

---

## 六、项目结构

| 层 | 目录 | 职责 | 规模（2026-12-31 审计实测） |
|---|---|---|---|
| L1 基础 | `L1-base/` | cell / ptr / ref / slot / text / value | 15 只 · 4,932 行 |
| L2 结构 | `L2-structure/` | array / map / tree / table / buffer + 统一 IR | 17 · 5,091 |
| L3 交互 | `L3-interaction/` | message / event / command / rpc / 状态机 / 调度 | 10 · 1,885 |
| L4 领域 | `L4-domain/` | codec / network / crypto / media / font / gui / ai-ml … | 233 · 157,985 |
| L5 管道 | `L5-pipe/` | compile / doc / lsp / net / render 五条管道 | 6 · 5,843 |
| L6 应用 | `L6-app/` | **agent / compiler / gui / sfx** 四个子系统 | 113 · 66,042 |

六层 + `core.bs` 共 **404 只 / 259,591 行 / 9,578 个顶层 `fn`**（审计口径，逐模块见 [`docs/hub_audit_modules.md`](docs/hub_audit_modules.md)）；全树 `.bs`（含测试与夹具）以 `git ls-files '*.bs'` 现算为准。

---

## 七、测试与门禁

```bash
make test   # 卫生扫描 + 静态扫描 + 金标回归 + 健壮性（含全量金标，长跑）
make gates  # 一键门禁 69 道（bash tests/all_gates.sh，道数以 GATES 数组现算）
make ci     # CI 入口，默认快档约 1 分钟；CI_MODE=--full 切全量
# Windows 原生驱动器（GitHub 的 windows job 同一条）：
powershell -File tests\run.ps1 -TempRedirect
```

- **金标回归**（`tests/run.sh`）：**468 支用例**（`tests/cases/*.bs`；另有 25 件 L1–L3 单元件与 1 份计划档，范围共 494 件）逐字节比对，收尾用 `SCOPE=` 守恒行自检「跑过的 + 通过的 + 跳过的 = 发现的」；当前 `tests/expected/` 共 488 份金标。全量 PASS/SKIPPED 读数随树变化，以当次 `run.sh` 收尾的 `SCOPE=` 行为准。
- **差分自举**：C 引导器与 BS 自复刻的产物**逐字节一致**——这是「我们真自举了」的判据。
- **反向注入**：`tests/tools/inject_*.py` 48 支脚本主动改坏实现，验证门禁**真能变红**（改不红 = 门没在管事；早期独立的 `tests/mutate_*.py` 已并入 `inject_*`）。
- **外部裁判**：图像 / 字幕 / 压缩等域另用 `Pillow` / `pysrt` / 系统 `gzip` 等外部实现逐字节对表，防止「自己验自己」。

### 大模型代码生成评测（2026-12-21 试点）

本仓的主张是「BS 面向大模型设计」。协议、假设与全部读数见 [`docs/llm_eval_protocol.md`](docs/llm_eval_protocol.md)，这里只放结论与优劣对比。

**设置**：LongCat-2.6-Flash-Preview 直连；两批共 21 个自包含任务（算数、循环、字符串/指针、view、文件 IO、带优先级表达式解析）；「修复」= 把编译器诊断原文回给模型重试（≤2 轮，另有加码档注明）；区间为 Wilson 95%。

| 臂（第 1 批 11 题） | n | 通过率 |
|---|---|---|
| BS 完整手册 + 修复 | 55 | **96%（88–99）** |
| BS 最小提示 + 修复 | 55 | **82%（70–90）** |
| Python + 修复 | 55 | **100%（93–100）** |
| BS 完整手册，**单发** | 33 | **64%（47–78）** |

| 臂（第 2 批 10 题） | n | 通过率 |
|---|---|---|
| BS 完整手册 + 修复 | 30 | **90%（74–97）** |
| Python + 修复 | 30 | **100%（89–100）** |
| BS 完整手册，单发 | 30 | **77%（59–88）** |

**优势（有读数支持）**
1. **修复闭环是最大单项收益**：单发 64% → 96%、77% → 90%，区间不重叠。
2. **可执行诊断够用**：最难一题（表达式解析）加码到 5 轮修复后 **4/5**。
3. **语法本身不是门槛**：另一个模型（Qwen3.8-Flash-Next）只给语法提示，纯算法题 3/3。
4. **API 手册有明确边际收益**：82% → 96%。

**劣势 / 风险（同样有读数）**
1. **零样本仍低于 Python**（96 vs 100、90 vs 100）—— 符合「BS 是分布外」的预期，差距主要在修复轮数。
2. **依赖修复轮**：轮数实测 0–5，成本方差大；单发读数显著更低。
3. **API 可发现性是主要瓶颈**：同名不同型（如打印字节要显式转换）最常绊倒模型。
4. **静默错误**（编译过、结果错）约 2%，比编译错更危险，已单列统计。
5. **缩进敏感**：个别样本把代码拍平；同一提示复跑不复现（网关非确定）。
6. **限制**：任务都是小型自包含程序，n 有限，同一任务内采样不独立；不能外推到大型工程。

**结论**：证据支持「BS 语法对零样本模型友好、诊断闭环是主要价值来源、API 可检索性是关键变量」；**不支持**「零样本下 BS 优于 Python」。复杂任务的成败更多取决于 agent 的分解与修复预算。

---

## 八、当前状态与边界

- **版本 0.1.0，预发布**：语言与 API 仍会变，暂不建议用于生产。
- **平台**：Linux x86-64 是主开发环境；Windows（MinGW-w64）构建链已闭合（原生回归入口 `tests/run.ps1 -TempRedirect`，读数随树变化）；macOS / Android 未验证。
- **距最终交付的差距**：
  - 客户端 GUI：21 件控件、手风琴/选页/滚动/裁剪/光标形状/布局复用已落地；`GuiSurface` 之外的离屏面与 `present` 已裁决不做（`L6-app/gui/README.md` §十四 G11）；事件队列/帧循环未单独成模块（路由在 `gui_app_route` / `gui_interact.bs`，帧循环在 `gui_app_run()`，见 `L6-app/gui/README.md` §12.1）；中文 IME 的平台桥仍缺（UI 与事件链已就绪）。
  - 智能体三线：文档解析已注册 **58 支格式**（含 PDF / DOCX / XLSX / PPTX 文本子集，2026-12-30 实测 `G_DOC_OPS`）；SSH 加密族已闭环（X25519，2026-11-19）；机器学习已能在真实 GGUF 权重上推理（0.5B Qwen2 实测）并在图上训练/导出，真实规模任务仍待补。
- **内部材料**：`bug.md`（3.7 MB / 38,307 行的缺陷账）、`DEBT.md`（68 条已知欠账）、`ARCH_REVIEW.md`（架构自审）、`plans/release_readiness.md` 与 `plans/gap_todo.bs` 是作者的过程记录，不是入门读物。

---

## 九、深入阅读

| 想了解 | 去读 |
|---|---|
| 范式判断与设计依据（为什么以模型为主体） | [`AI编程范式.md`](AI编程范式.md) |
| 完整体系总纲（六层、类型段位、裁决记录） | [`docs/总纲.md`](docs/总纲.md) |
| 客户端形状权威 | `L6-app/gui/README.md` |
| 智能体形状权威 | `L6-app/agent/README.md` |
| SDF 几何内核（场景/模型/构造树/投影/网格/渲染/回退） | [`docs/hub_sdf.md`](docs/hub_sdf.md) |
| 语言规范与惯用法 | `bootcompiler/lang_spec.md` |
| 依赖与平台矩阵 | [`DEPENDENCIES.md`](DEPENDENCIES.md) |
| 发布计划与验收标准 | [`plans/release_readiness.md`](plans/release_readiness.md) |
| 缺口清单（可编译的 TODO 表） | `plans/gap_todo.bs` |
| 已知欠账（有登记、消账路径与门禁） | [`DEBT.md`](DEBT.md) |
| 已发现的缺陷与修法 | `bug.md` |
| 量化审计目标与全项目现状 | [`docs/audit_target.md`](docs/audit_target.md) |
| 模块四维评分（`@score`） | [`docs/module_score.md`](docs/module_score.md) |
| 外部依赖盘点与消除清单 | [`docs/external_deps_audit.md`](docs/external_deps_audit.md) |
| BS 语法特性使用审计 | [`docs/bs_syntax_audit.md`](docs/bs_syntax_audit.md) |
| 运行时全量审计 | [`docs/runtime_audit.md`](docs/runtime_audit.md) |
| 跨平台桩清单（Windows） | [`docs/platform_stubs.md`](docs/platform_stubs.md) |
| **Hub 库分层与逐模块审计** | [`docs/hub_audit.md`](docs/hub_audit.md) |
| **STEP CAD 内核计划（Phase 0 解析器）** | [`plans/step_cad_kernel.md`](plans/step_cad_kernel.md) · [`docs/step_cad.md`](docs/step_cad.md) |
| **Hub 逐模块审计附录（404 模块）** | [`docs/hub_audit_modules.md`](docs/hub_audit_modules.md) |
| **Hub 可达性台账（处置建议）** | [`docs/hub_reachability.md`](docs/hub_reachability.md) |
| **Hub 结构重复清单** | [`docs/hub_structural_dupes.md`](docs/hub_structural_dupes.md) |
| agent 技能索引（审计/扩展/进化） | [`docs/agent_skills.md`](docs/agent_skills.md) |

---

## 十、许可

- 主项目：**MIT**（[`LICENSE`](LICENSE)）
- 内嵌 TCC 运行时：**LGPL-2.1**（[`tcc/COPYING`](tcc/COPYING)，源码获取途径见 [`tcc/THIRD_PARTY_LICENSES.md`](tcc/THIRD_PARTY_LICENSES.md)）

> AI生成
