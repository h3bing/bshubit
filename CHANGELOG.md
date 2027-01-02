# 变更记录（CHANGELOG）

本文件记**对外发布**的变更。版本号的单一真相在 `bootcompiler/compiler.h` 的
`BSCC_VERSION`（口径见 `plans/release_readiness.md` S2.3 与 `DEPENDENCIES.md` §4）；
条目不重复写版本号，改版本时上表列出的各处一起改。

格式参照 Keep a Changelog；条目标注的是**实测日期**，不是「本轮」。
凡是本文件写下的读数，都应当能在当前树上就地复算（命令见 `README.md` §12.1b）。

---

## [Unreleased] — 0.1.0

**状态：尚未打 tag。** 发布就绪度以 `plans/release_readiness.md` 的
Definition of Done 为准。DoD 第 5 条要求「有 CHANGELOG、有 tag」——
本文件是前半句；tag 排在 S1.2（首次提交）之后。

### 交付物

- `bin/bscc` —— C 引导编译器（`make` 产出）
- `bin/bshost` / `bin/bslsp` / `bin/bsagent` / `bin/bsclientgui` / `bin/bsagentgui` /
  `bin/bsclient` —— 由 `bscc` 编译 BS 源码产出，**不入库**，必须经 `make bootstrap` 生成

### 语言与编译器

- 自举定点：`bshost` 产出的 C 与 `bscc` 产出的 C 逐字节一致
  （`tests/bshost_fixed_point.sh`）
- 与 C 引导器的三道交叉差分：词法 token 流、语法 IR 序列化、语义诊断文本
  （`tests/lexer_cross.sh` / `parser_cross.sh` / `sema_cross.sh`）
- 顶层函数同名遮蔽检测：同一 import 闭包内两个同名同类型 `fn` 会让「先 import
  的那份赢」；2026-10-31 先由门禁指名到文件:行（`tests/name_uniq.sh`），
  2026-11-01 起**编译器自己也会报** `[E0003]`（`compiler.c` 与 `semacore.bs` 同改，
  bug.md §284）。两道闸覆盖面不同：编译器管「被编到的」，门禁管「没被编到的」
- `static_assert` 的非字符串 message 诊断由 `(E0011)` 改为 `[E0011]` —— 圆括号
  形状不匹配规范 §18.2 的「输出含 `[E` 前缀即失败」消费约定，会让这条诊断在
  工具链眼里**等于没报错**（2026-11-01，release_readiness S8.1）
- **view 布局的编译期断言**（2026-11-01，S7.1）：`gen_view` 为每个 view 在产物 C 里生成
  `typedef char __bsl_<View>[(sizeof(<View>) == <total>) ? 1 : -1];`，C 的实际布局与
  BS 的 `@偏移` 声明不一致时编译直接失败 —— 规范 §7.1 的「字节级一致」从「设计上成立」
  变成「编不过就发现」。配套 `tests/view_layout_gate.py`（第十五道门禁）用探针交叉核对

### 运行时与域库

- L1–L4 分层：base / structure / 领域 codec / 应用层
- 图像：PNG（含 Adam7 解交织）、JPEG（基线 / 渐进 / 算术 / 无损 SOF0·1·2·3·9·10，
  8-bit 与 12-bit，CMYK/YCCK）、GIF、BMP、PNM、ICO、TIFF、APNG
- 音视频：WAV、AIFF、AV 同步、GIF/APNG 动画、视频编辑原语（裁切/裁剪）、视频编码与 XIMG、动效导出 APNG/GIF/MKV/MP4/AVI（`timeline_export`，容器格式要求帧全不透明）、
  容器编解码（2026-12-19）：Matroska/WebM（MJPEG + PCM + 文本字幕，读写两侧；
  zlib/bzip2/header stripping 与写侧 zlib 都走 hub 压缩模块）、AVI（RIFF/MJPEG/PCM，
  读写两侧，ffmpeg 可读可 seek）、MP4/MOV（ISO BMFF 样本表 + tx3g 字幕 +
  cmov 压缩 moov；写侧未收）
- 字幕：SRT、WebVTT、ASS/SSA（覆盖块与转义、画图模式明拒）、TTML/IMSC（实体、时钟与偏移时间；读写两侧）
- 文档：XML（命名空间作用域 / CDATA / DOCTYPE 明拒）、CSV 方言、LaTeX、
  reStructuredText、protobuf（wire 层 + 描述符驱动解码）
- 二进制细粒度（2026-12-30）：ELF 动态依赖（DT_NEEDED/SONAME/RPATH/RUNPATH）、
  note/build-id、符号 bind/visibility/defined、`.comment`；PE 16 个数据目录、
  资源叶节点数、重定位块数、debug 项数与 CodeView PDB 路径。
- 地理信息（2026-12-30）：WGS84 点/包围盒/折线、球面距离/方位角/目的地/中点、
  球面环面积、点在多边形内（含洞、跨 180° 经线）、Web Mercator 与 XYZ 瓦片、
  GCJ-02/BD-09 与 WGS84 互转；`hub_route.bs` 点图 + Dijkstra 最短路（吸附/有向/自定义边权）；
  GeoJSON（RFC 7946 九种形状）校验并挂 `doc_pipe`
- 结构：JSON、FlatBuffers 只读层、Arrow IPC Stream、BSON
- 机器学习（2026-12-21）：张量 / 稀疏（含 N 维 COO）/ 算子（卷积、池化、广播）、模型容器与 BML1、
  GGUF 读写（常见量化全收）与权重缓存、safetensors 读写、ONNX 权重导入、字节级 BPE、
  Qwen2 推理（前向 / prefill / 会话 / 生成 / 评测 / ChatML / 多轮）、HTTP 推理端点（JSON + SSE）、
  Jinja 模板子集、数据管道与指标、SGD / 动量 / Adam（裁剪 / 调度 / 早停）、
  LoRA（训练 / 持久化 / 合并导出）、反向模式自动微分（注意力 / RoPE / 批 mask / SwiGLU / 卷积 / 池化）
- 网络：HTTP/TLS、SMTP/POP3/IMAP/FTP/MQTT/Redis、SSH（含 X25519，2026-11-17 落地，
  `_unimplemented/` 已清空）、SSE、JSON-RPC


### 2026-12-30 sfx：自解压可执行文件工具链

- **交付件**：`bin/sfxstub`（原生外壳）+ `bin/sfxpack`（打包器），`make sfx` /
  `make sfxstub` / `make sfxpack`；实现 `L6-app/sfx/`（`sfx_stub` / `sfx_pack`），
  尾部格式 `L4-domain/binary/hub_sfx.bs`（同时被 `hub_binary` 识别），内核复用
  `L4-domain/compression/hub_zip.bs`。
- **产物**：`[原生 stub][ZIP 载荷][128B trailer]` 的单文件；ELF/PE 加载器忽略尾部 overlay，
  运行即解包到 `$TMPDIR/bsfx-<crc>`、`chdir` 进去再 `exec` 内层程序，参数/退出码透传。
- **标识/接入**：128B 尾部（magic `BSSFX002` + version/method/payload_len/crc32/desc/entry）
  由 `L4-domain/binary/hub_sfx.bs` 定义；`hub_binary_sfx_probe` 在格式解析成功后识别，
  `HubBinary` 新增 `sfx_*` 字段；`binmcp info` 回 `sfx` 对象；外壳支持 `--bsfx-info`，
  并带稳定 banner `"BSFX self-extracting binary v2 (zip payload)"`（`strings` 可见）。
- **共享**：`hub_file_write_all` 收进 `L4-domain/system/hub_file.bs`，backup 与 sfx 共用
  同一份「整写文件」实现；sfx 不新增结构重复簇。
- **门禁**：`tests/sfx_gate.sh`（编译内层 → 打包 → 解包/参数/退出码/资源落盘/--bsfx-info/
  裸 stub 拒绝）；`tests/cases/binary_detail.bs` 增 SFX 尾部识别 7 条判线。

### 2026-12-31 stepmcp：STEP（ISO 10303-21）查看 MCP

- 新增 `L4-domain/cad/` 子域：`hub_step21.bs`（Part 21 解析 → `HubIrModel`）与
  `hub_step_query.bs`（类型计数/取实体/单位提示）。
- 新增 `L4-domain/cad/hub_step_query.bs`（类型计数/取实体/单位提示）与
  `L6-app/agent/mcp/stepmcp.bs` + `stepmcp_lib.bs`（`bin/stepmcp`，stdio MCP）：
  `help` / `inspect`，返回实体计数、产品名、单位提示、原始 `CARTESIAN_POINT`
  包围盒；只读，Phase 0 不做几何内核/三角化/布尔。
- 样本 `tests/data/step/`；门禁 `tests/cases/step21.bs`（35 判线）与 `tests/cases/stepmcp.bs`（16 判线）。
- 大文件修复：字符串/二进制按实际长度分配；容忍 `END-ISO` 后尾水印；`hub_ir` 追加尾指针与顺序遍历消除 O(N²)（9.7/11.8 MB 真实 STEP 约 4.6–5.4 s 可查）。
- Phase 1：`L4-domain/cad/hub_step_mesh.bs` 表面感知三角化：平面（直边/圆弧/B-spline/复合理性曲线 + 多环孔洞桥接）、圆柱/圆锥曲面（(θ,z) UV 展开）、B-spline/复合理性曲面（pcurve 2D UV 边界 + 张量 De Boor 求值）与网格顶点焊接/水密检查（`hub_step_mesh_check`）；`L4-domain/cad/hub_step_view.bs` PNG 预览 + STL/ASCII STL/OBJ/GLB 导出；`hub_step_query.bs` 增加 id 索引/引用完整性校验/装配名解析；`stepmcp` 新增 `tessellate` / `measure` / `render` / `export` / `tree` / `validate`（`mesh:true` 水密检查）；新增 SPHERICAL_SURFACE (θ,φ) 与 TOROIDAL_SURFACE (θ,v) UV 展开及球面/环面样例；新增 `tests/cad_gate.sh`（step21/step_mesh/step_view/stepmcp）并接入 all_gates（69 道）；解析曲面支持多边界孔洞 UV 桥接、B-spline 曲面 pcurve 增加 LINE 支持（B2 覆盖 1,707/1,707 面，H2 1,950/1,954 面）；单位换算（SI/INCH/FOOT 等）接入 inspect/measure，measure 输出统一 mm；网格水密检查增加并查集连通分量 `components`（measure/validate 均输出）；新增 `hub_step_mesh_transform` 与 `stepmcp transform`（平移/旋转/缩放 + 可选导出）；新增 `hub_step_write_step`（AP203 FACETED_BREP 写回，支持 POLY_LOOP 读回）与 `export format=step`；新增 `hub_step_mesh_centroid` 与 `measure`/`transform` 的质心、bbox `size` 输出；新增 `hub_step_mesh_inertia`（关于质心 3x3 惯性张量）并输出到 `measure`/`transform`；`hub_step_mesh_check` 增加退化三角形 `degenerate` 与翻向边 `flipped` 统计并输出到 `validate`/`measure`/`transform`；B-spline 曲面新增多边界孔洞 UV 桥接三角化；`export`/`transform` 写盘统一按 `unit_scale_mm` 换算为毫米；`inspect` 新增 `surfaces` 曲面类型计数；`render` 新增可选相机参数 `yaw`/`pitch`/`zoom`；新增 `hub_step_mesh_principal_inertia` 与 `measure`/`transform` 的 `principal_inertia`（主惯性矩）；`transform` 新增 `weld:true` 选项；`parts` 逐分量统计新增 `flipped_edges`；新增 `SURFACE_OF_LINEAR_EXTRUSION`（LINE / B-spline 母线）三角化、2D 整椭圆 `ELLIPSE` pcurve 支持与 `MAPPED_ITEM` 装配实例化；`inspect surfaces` 新增 `linear_extrusion` 计数，`inspect` 新增 `breps`/`shape_reps`/`occurrences`/`transforms`/`mapped_items`、`curves` 曲线计数与 `bbox.size`，`tessellate` 的 `bbox` 也补 `size`，`validate mesh:true` 增加 `faces_ok/faces_skipped`，`validate` 新增 B-rep 拓扑统计 `brep`（含环闭合/壳内边流形与翻向检查）、外部 CC0 STEP 样本回归扩到 17 个（圆柱单位/放置/重复/接缝/远距离/NURBS、圆锥顶点扇形与 VERTEX_LOOP 顶点、球冠/半球/NURBS、有槽轴 753 面、100 孔板多孔桥接、垫圈、薄销、NURBS 环）；修复平面多孔洞外环法线覆盖与桥接排序/射线可见性、B-spline 自适应条带与无 pcurve 投影、VERTEX_LOOP 归并；新增网格自交粗略检测、开放式平面轮廓挤出/旋转（stepmcp extrude/revolve 两工具，11 工具）；Phase 2 补齐索引式 B-rep 模型（顶点/边/环/面/壳/体+朝向/容差+索引表）、缝合 `hub_step_mesh_sew`、B-rep 空/退化面检查、解析质量属性（圆柱/中空圆柱/圆锥/球/半球，stepmcp measure `exact`）、STEP 写回保留产品名/颜色/毫米单位；修复 H2 双缝线 pcurve 选择、零 UV 面积投影回退和高密度 B-spline 修剪环抽稀（H2 1954/1954 面）；新增 55 件 STEP 语料回归 `step_corpus` 与 B-rep/缝合门禁 `step_brep`；Phase 3 起步：新增 `L4-domain/cad/hub_step_boolean.bs` BSP CSG 布尔（union/difference/intersection，共面/分裂/裁剪/T 形接缝修复）与 `stepmcp boolean` 工具；追加 mesh 偏移 `hub_step_mesh_offset` 与薄壁 `hub_step_mesh_shell`、`stepmcp offset`/`stepmcp shell` 工具；新增 `stepmcp repair` 缝合/焊接统计工具；`stepmcp boolean` 支持可选第三操作数 path_c（左到右链式布尔）；新增 `stepmcp chamfer` 轴对齐盒倒角（6 方形 + 12 棱面 + 8 角面）；新增 `stepmcp section` 平面截面分段（支持 SVG 输出）；新增 `hub_step_feature` 特征树基础（装配/零件/实体/特征，拉伸/旋转/扫掠/抽壳/倒角）及 `BSH_FT_NODE/BSH_FT_POINT` 自定义 STEP 实体导入/导出 roundtrip；`hub_step_mesh_sweep` 扫掠与 `hub_step_mesh_fillet_box` 轴对齐盒圆角（特征树支持 FILLET）；新增 `gbcadmcp`（`L6-app/agent/mcp/gbcadmcp.bs` + `gbcadmcp_lib.bs`，15 工具：build/tree_create/tree_import/tree/tree_json/assembly_add/part_add/body_add/add_feature/update_feature/set_part_transform/evaluate/render/export）与门禁 `tests/cases/gbcadmcp.bs`（49 判线）；gbcadmcp 采用与 sdfmcp 一致的 JSON 特征树闭环（大模型生成 JSON 树 → gbcadmcp 建模/PNG 渲染/统计回执 → 修改树再提交 → export step/stl/obj/glb）；特征树新增布尔特征（hub_ft_add_boolean/hub_ft_set_boolean，支持嵌套 a/b 与 operands 链式 union/difference/intersection），复杂零件由简单特征经 n 元布尔组合；真机 LongCat-2.6 跑通带槽+凸台安装板（体积 13800/面积 6200/水密）；解析质量属性新增完整圆环（torus）覆盖，各 `bbox` 统一增加 `center`，`parts` 包围盒也含 `center`；新增 `hub_step_mesh_component_stats` 与 `measure parts:true` 逐连通分量统计；新增 `hub_step_mesh_weld` 与 `export weld:true` 顶点焊接；`inspect` 新增 `file_name`/`schema`/`description` HEADER 字段与 `color_count`/`colors`（COLOUR_RGB）颜色统计；新增 `ELLIPSE` 边采样与 2D 整圆 `CIRCLE` pcurve 支持，修复开放网格退化时 `inertia` JSON 少一个右括号；新增 SURFACE_OF_REVOLUTION（母线 B-spline + 轴旋转 UV 映射）与旋转面样例；门禁 `tests/cases/step_mesh.bs`（50 判线）、`tests/cases/step_view.bs`（17 判线），`stepmcp` 扩到 36 判线；B-spline 曲面求值复用行/工作缓冲区，解析曲面增加一级曲率细分与面内 UV 顶点缓存。
- 计划：`plans/step_cad_kernel.md`；Phase 0 现状：`docs/step_cad.md`。

### 2026-12-31 docmcp：文档处理 MCP

- **交付件**：`bin/docmcp`（`make docmcp` / `make mcp` / `make install`），stdio 一行一条
  JSON-RPC；入口 `L6-app/agent/mcp/docmcp.bs`，协议/工具在 `docmcp_lib.bs`。
- **五个工具**：`help` / `formats`（doc_pipe 58 格式清单 + 核心计数）/ `convert`（任意注册
  格式互转；`content_b64` 二进制入参、`out` 落盘、二进制输出 base64 ≤8 MiB）/
  `extract`（任意格式 → 纯文本/Markdown）/ `render`（文档 → PNG image content；SVG 走
  `svg_render_ir`，其余走 `renderdocpipe`）。
- **边界**：不执行宏/不联网；入参解码后 32 MiB；解析失败/格式对不支持回 `isError:true`。
- **门禁**：`tests/cases/docmcp.bs`（25 条判线），覆盖 convert/extract/render/错误路径。

### 2026-12-30 binmcp：二进制结构查询 MCP

- **交付件**：`bin/binmcp`（`make binmcp` / `make mcp` / `make install`），stdio 一行一条
  JSON-RPC；入口 `L6-app/agent/mcp/binmcp.bs`，协议/工具在 `binmcp_lib.bs`。
- **五个工具**：`help` / `info`（格式/位宽/入口/依赖与符号计数/build-id/PDB）、
  `sections`（节表）、`symbols`（符号/导入/导出/动态依赖筛选）、`deps`（ELF 动态依赖 + PE 导入模块）。
- **只读**：不执行、不加载、不反汇编、不反编译、不验签；文件上限 256 MiB。
- **门禁**：`tests/cases/binmcp.bs`（28 条判线），夹具 `elf_detail.bin` / `pe_detail.exe`。

### 2026-12-30 gismcp：GIS 量算与 GeoJSON 的 MCP

参考 sdfmcp 的 stdio / JSON-RPC 骨架，把 `hub_geo` 与 GeoJSON 暴露成第六个 MCP 交付件：

- **交付件**：`bin/gismcp`（`make gismcp` / `make mcp` / `make install`），stdio 一行一条
  JSON-RPC；`--no-arena` 构建。入口 `L6-app/agent/mcp/gismcp.bs`，协议/工具在 `gismcp_lib.bs`。
- **四个工具**：`help`（手册/操作目录）、`calc`（无状态扁平 op 表：point/path/distance/
  bearing/destination/midpoint/bbox/length/area/contains/transform/mercator/tile，逐条回执）、
  `geojson`（stats/validate/normalize）、`render`（GeoJSON → PNG/SVG 地图 + image content）、
  `route`（节点 + 边 Dijkstra 最短路，返回路径/距离/可直接渲染的 GeoJSON）。
- **回执**：`calc` 每条 result 带 index/op/id/value；坏 op 给 index/op/code/field/message；
  `render` 回 PNG base64 + 尺寸/要素/位置/字节读数，`path` 可选落盘。
- **门禁**：`tests/cases/gismcp.bs`（46 条判线）覆盖协议、schema、量算、边界 -1、
  CRS/瓦片、自动 id、无状态、GeoJSON 正负例、PNG 尺寸/落盘/墨迹、resources/prompts。
- **文档**：`docs/gismcp.md`；`README.md` 的 MCP 清单、`L6-app/agent/mcp/README.md`、
  `Makefile` 的 `make mcp` 行同步。

### 2026-12-24 guimcp：A2UI GUI 渲染 MCP（写帧 → 出图 → 改帧）

按「GUI 是独立应用、客户端/服务端经 A2UI 通讯、参考 sdfmcp 写一个 guimcp」的要求，
把 GUI 渲染管线暴露成第五个 MCP 交付件：

- **交付件**：`bin/guimcp`（`make guimcp` / `make mcp` / `make install`），stdio 一行一条
  JSON-RPC；`--no-arena` 构建（长驻进程必须真还内存）。入口 `L6-app/agent/mcp/guimcp.bs`，
  协议/渲染/工具在 `guimcp_lib.bs`。
- **交互格式**：大模型写一帧 A2UI JSON（`page/rev/tpl/tree`，节点 `t/i/v/l/s/k/x`），
  `render` 回 **MCP image content（PNG）+ JSON 回执**（`png_bytes`、`page/rev`、
  `nodes/painted/skipped/clipped/frames`、`zero_rows{tall,short}`、可选 `boxes`）。
  模型看图和回执改帧，形成「写 → 看 → 改」闭环。
- **八个工具**：`help`（手册）、`render`（渲染）、`validate`（只解帧，报
  ok/error/offset/nodes/depth）、`inspect`（回布局盒子与遥测，不要 PNG）、`themes`
  （主题基线）、`icons`（图标门牌/尺寸/src）、`save`（帧落盘）、`hot`（落盘 + 回
  `--src/--follow` 命令）。
- **热加载**：`save`/`hot` 写一行 JSON 帧文件；`bin/gui_demo_tabs --window --src <file>
  --follow`（或旧 `bin/bsclientgui`）跟随，`rev` 递增即重画。实测 `guimcp hot` 写出的
  帧被 `gui_demo_tabs --src --follow` 读入并生效（帧=3 生效=2）。
- **资源定位**：`GUIMCP_ROOT` / `--root` 指资源根；默认 `hub_exe_dir()/..`（仓库形态
  `bin/../resource`）。字体/图标/主题都可按请求切换（`theme` 参数）。
- **预检（precheck）**：`render`/`validate`/`inspect` 在 `gui_frame_parse` 之前逐节点检查
  `l`/`s` 的键与值，回具体错误而不是 `rc=-204`。实测模型常见错误都能点名：
  `node root: l.valign unknown layout key (valign belongs in s)`、
  `node forgot: s.variant unknown style key`、`node: t=icon unknown kind`、
  `node body: l.grow not a string (grow: "fix"|"fit"|"fill")`。
- **门禁**：`tests/cases/guimcp.bs`（19 条判线）钉住协议握手/工具清单/help、themes/icons、
  validate 正负路、render 的对象/JSON 串/文件路径三形态、PNG 魔数、inspect 盒子、
  save/hot 落盘与 follow 命令、通知不回包；`tests/cases/guimcp_fuzz.bs`（22 条）喂
  12 个畸形帧 + 10 条畸形协议行，要求每条请求都有响应、通知不回包、不崩。
  `bash tests/run.sh =guimcp` / `=guimcp_fuzz` 均 PASS（`bshost` 与 `bscc` 两侧）。
- **LongCat 真 API 实测**（`LongCat-2.6-Flash-Preview`，`api.longcat.chat/openai/v1`）：
  模型写帧 → `guimcp render` 出图 → 回执/预检错误回灌 → 模型改帧，登录卡 4 轮收敛、
  任务看板 6 轮收敛；最终帧经 `guimcp hot` 落盘后被 `gui_demo_tabs --src --follow`
  读入并生效（帧=2 生效=1）。关键参数：`enable_thinking:false` —— 该模型默认先跑
  reasoning，8000/16000 token 全烧在 reasoning 上、`content` 为空；关掉后才能稳定出 JSON。
- **文档**：`docs/guimcp.md`（怎么跑、交互设计、八个工具、帧 schema、热加载、边界）；
  `README.md` 的 MCP 清单与 `make mcp` 行同步。

### 2026-12-24 GUI 外观现代化：四条静默哑路 + 演示/单页壳版式

按「外观尽量现代、能不自绘的尽量不自绘（SVG/emoji）」复查控件陈列与 `bsclient` 单页壳，
逐件填充内容后无头出图目视，修掉四条**屏上看不见但回码全绿**的绘制缺陷，并把两处版式
从「能用」推到「现代」：

- **占位提示与输入框底同色（真 bug）**：`gui_input_line_draw` / `gui_input_multi_draw`
  的提示色写成 `hub_color_blend(bg, fg)`。`bg` 的 alpha 是 255，OVER 运算把 `fg` 整份
  吃掉、回的就是 `bg` 自己 —— 占位提示与字段底同色，屏上一格墨都没有（账号页、模型页、
  聊天输入框全部如此）。改为先把 `fg` 的 alpha 压到 110 再叠在 `bg` 上。
- **禁用按钮/输入框的正文洗成脸同色**：旧式把 `fg` 向**原始底色**洗 140，而脸已经洗淡成
  浅色，文字与脸同色 —— 禁用件是一块空脸。改为向**禁用后的脸**取相反端（浅脸深灰、
  深脸浅灰）再压 96/255。
- **盒高不足一行时正文静默消失**：`label` / `button` / `checkbox` 的可绘区高小于
  `line_px` 时，`gui_text_layout` 的 `max_lines = ib.h / line_px` 取整成 0，正文一个字
  都不画、也不出声。三处统一「撑到一行再排」（与 `input_line` 同一条口径）。实测
  `gui_demo_tabs` 的 B7 按钮行 basis=40、checkbox basis=26，修前三只按钮与勾选标签
  全是空的；`select` 的选项行（basis=22、pad 上下 2）修前也整行无字。
- **展开的折叠件固有高少算标题行**：`gi_measure_collapse` 展开态只返回
  `gi_measure_children`（子树 + pad），漏掉标题行本身；`grow:"fit"` 的折叠件因此比
  实际内容矮一行，正文被自己的盒裁掉。补 `gi_line_px(sty)`，与布局侧 `inset_t` 同源。
- **下拉箭头改成「收 ▼ / 开 ▲」**：旧版收起是 ▶、展开是 ▼（树形展开的语义），与
  collapse 的 ▼/▶ 混用；select 是弹层开合，收起应向下、展开应向上。矢量腿同步换
  `chevron-down` / `chevron-up`。
- **演示版式**：`gui_demo_tabs` 根容器补 `grow:fill` + `margin:24`（旧版 960 宽窗口
  只用左边 488），页签栏 `align:center` 居中，页体 `cross:-75` 收成 75% 内容列；
  页签与页内按钮改用主题档位名（`accent` / `surface` / `surface_soft` / `text` /
  `muted` / `border`），不再写死旧蓝 `#3366CC`。
- **单页壳版式**：`pages/app.json` 加品牌行（logo + ByteStream + 版本徽标）与页脚，
  工作区加标题行（对话 / 本地工作区 / 模型徽标），空态卡改白底 + 会话图标 + 明确文案，
  输入区白底，模态详情留两行；侧栏 300→260、段标题行高 20→24（24px 矢量图标不再被
  标题行裁掉）。手风琴仍保持「开局六段全收」的既有契约。
- **`webadmin` 主题换 slate/indigo 调色板**：底色 `#E9EEF7`→`#F1F5F9`、边框
  `#D6DEEA`→`#E2E8F0`、`surface_soft`→`#F8FAFC`，输入/下拉描边保留 `#CBD5E1`
  以维持对比度；`modern` / `classic` / `light` 三套留档不动，换主题仍可对照。
- **视频件居中 + 同宽进度条**：`gui_video_draw` 旧版把帧贴左上角、进度条横贯整盒，
  盒比帧大时像「一条蓝线 + 一块红块」；改为帧在盒内居中、轨道与帧同宽（border 色
  轨道 + accent 已播）。`gui_demo_tabs` 的合成素材从 64×18 纯红/青换成 160×36
  深石板渐变，读起来才像播放器。
- **金标同步**：`gui_interact_graded` 只动 dirty 计数（12→11 / 73→74）；`gui_render_headless`
  动两处 —— select 选项行现在真有字（色合计变化）与下拉箭头换向。两案断言全过。
- **回归**：`bash tests/run.sh gui_` 21/21；`gui_selfplay_gate` 43/43（含第 43 项零行
  tall=0）；`bsclient_pages_gate` 四主题 × 三尺寸全渲染、零行计数为零；
  `bsclient_user_fill_gate` 正/对照/灵敏度/负臂全过；`gui_hot_reload_gate`、
  `gui_x11_key_gate`、`gui_x11_clip_gate` 全 PASS。

### 2026-12-10 / 12-11 增补（实测）

- **PNG / APNG 写侧接真压缩**：`png_encode` 与 `apng_encode` 改走 `png_zlib_best`
  （`hub_zlib_encode` 三档取最小，失败退回直存）。同一张渲染样例 **16516 → 2198 字节
  （-86.7%）**，Pillow 外部裁判照常读回；APNG 夹具同步重落（T-IMG-PNGZLIB 收口）
- **APNG 调色板动画**（色型 3 + tRNS）：PLTE/tRNS 由块流捕获，索引展开成 RGBA 面；
  夹具 `vp_2f_4x3_pal` 由 Pillow 写出、像素真值由构造表给出并经 Pillow 读回复核
- **AES-128**：`hub_aes` 的轮密钥编排参数化为通用 Nk/Nr，新增 `hub_aes128_new`；
  FIPS 197 附录 B/C.1 与全零向量经 openssl 复核。`hub_gcm` 增加 128 位入口
- **TLS 1.3 客户端**：`L4-domain/network/hub_tls13_con.bs`（`0x1301`，
  RSA-PSS 与 ECDSA P-256 证书、多张证书的链、HelloRetryRequest 的 P-256 重试、
  服务端请求客户端证书时回空 Certificate、应用数据收发）；
  `hub_tls_con` 默认 `BS_TLS13=auto`（同连接协商：发双版本 CH，服务端选 1.2 就交给
  1.2 状态机，不重连），`BS_TLS13=0/1` 可强制版本。
  与 `openssl s_server -tls1_3` / `-tls1_2` 端到端互通，新门禁 `tests/tls13_con_gate.sh` 9 臂
- **ECDSA P-256**：`hub_p256_ecdsa_verify` + `hub_x509_pubkey_ec`
- **HEAPGUARD 确定性档**：`BS_HEAPGUARD_GUARD=1` 时 Tier-2 每块带 guard page，
  越界写当场 SIGSEGV（门禁新增 D 档）
- **LSP 能力**：definition（含跨文档）/ completion / hover / documentSymbol /
  references / workspace/symbol / rename；新门禁 `tests/bslsp_features.sh`（25 条判据）
- **Windows 头撞名判据**：`tests/name_uniq.sh` 增扫 winapi 宏/typedef 与 BS 顶层名的交集
- **摘除 `hub_cert.bs`**（被 `hub_x509` 取代、零引用）

### 2026-12-14 对账与修补（实测）

这一轮以文档对账为主，另修了构建依赖、`run.sh` 组级超时与一处测试双重释放三处缺陷；每个数都在当日树上复算过。

- **规模**：六层 `L1-base`～`L6-app` 共 **305 只 / 160,256 行**（L1 14/4,544 · L2 16/4,615 ·
  L3 11/1,972 · L4 204/116,706 · L5 6/4,867 · L6 54/27,552）；全树已入库 `.bs`
  **930 只 / 303,062 行**。根 `README.md` 的 §六 表与 §一 交付形态表同步。
- **文档管道**：`L5-pipe/doc_pipe.bs` 的 `G_DOC_OPS` 实测 **45 支格式**（此前文档写 28/29 支）；
  根 README、`docs/总纲.md`、`L5-pipe/README.md` 同步。
- **门禁**：`tests/all_gates.sh` 的 `GATES` 数组 **41 道**（不是 15/22/39 道）；
  `tests/ci.sh`、`.github/workflows/ci.yml`、`docs/总纲.md` 的现行口径同步，
  历史快照原样保留并标注「当时读数」。
- **回归资产**：`tests/cases/*.bs` **351 案**、`tests/expected/` **363 份金标**、
  `tests/L1..L3` **25 件**；`tests/scan.sh` 实测 **305/305/0**（不是 288 或 310 案那一档）。
- **模块清单**：`L1-base/README.md` 总计 4519 → **4544 行**；`L2-structure/README.md`
  的 `hub_ir` / `hub_path` / `hub_slice` 三行与总计（302/4091 → **326/4615**）重算；
  `hub.md`（GUI 领域现 13 支 / 21 件控件 / 后端已落地；codec 目录现 16+28 支；
  `codec_registry` 不再写「零调用者」）、`L4-domain/README.md`（`apng` 案与金标已入库且
  SIGSEGV 已修、TLS 客户端现状与 SAN 校验）、`L5-pipe/README.md`（LSP 已实现方法补全）、
  `L6-app/README.md` 与 `L6-app/gui/README.md`（21 件控件、measure 已装、`WIDGET_MAX=23`）
  一并按 2026-12-14 实测改正；`bootcompiler/README.md` 的 `compiler.c` 行数改 7,558。
- **构建**：`Makefile` 的 `.bs` 交付件依赖从「只挂主源」改为「主源 + 全树库源」
  （`BS_LIB_SRCS`，`$(wildcard …)`）。此前改库模块后 `make` 认为产物是新的，`bin/`
  与源码静默漂移且默认门禁不红（2026-12-14 实测 `bshost_only_rebuild` → `ok=3 fail=4`）；
  改后 touch 一只库源即触发六个交付件整批重编（实测 6 道编译、6.9 秒）。
- **`tests/run.sh` 单案超时改为进程组级**（D-13）：此前裸 `timeout` 只杀直接子进程，
  实测 `bshost tests/cases/redis_tls.bs` 的孙进程会被 PID 1 收养后继续存活。
  现复用 `tests/lib/cross_timeouts.sh` 的 `cross_pg_timeout`（setsid + 整组 TERM→KILL，
  退出码归一 124）；helper 同时补了「正常退出也收尸」和「进程已退出不空等」两处
  （快路径 1.3 秒 → 0.01 秒）。合成挂死实测 rc=124 / 3 秒 / 无残留。
- **`tests/run.sh` 跳过成分分组**：`field_fnptr_repro` 的原因短语（负例诊断件）此前落进
  「其它」那一格，现单列为「负例诊断件：由 errors.sh 判」（单案实测分组输出）。
- **量具的量具复跑**：`bash tests/gatebite_gate.sh` → **PASS（31/31 档全落期望位）**，
  `real 12 分 20.1 秒`（此前的红项是 `inject_base_sync` 基线落后，已在上一条修掉）。
- **`sema_cross` 的 OOM 隔离档**：第一遍全量 `all_gates` 实测 **40/41 PASS**（35 分 27 秒），
  唯一红是 `agent_budget` 读成「退出码 137 vs 0」；`dmesg` 证实 OOM killer 杀掉了
  `bscc`（本机 3.3 GB，`JOBS=nproc=4`，单份 `--check` 峰值实测约 1.4 GB）。
  同一道门单跑 **PASS 1012/1012**（13 分 19 秒）⇒ 是掷硬币式假红。修法：任一侧
  rc=137 的结果在全部并发结束后**串行重跑该文件一次**，仍 137 才算红；重跑份数打印。
  分片验证 `CROSS_SHARD=0/100` → 11/11 PASS。**第二遍全量复取：41/41 PASS**
  （`real 36 分 32 秒`，`rc_all=0`）；**最终树**（含 ws/net_pipe 改动与基线重落后）
  再取一遍：**41/41 PASS，`real 34 分 0.3 秒`，`rc_all=0`**；mqtt 接线后的最终树再取：**41/41 PASS，`real 33 分 40 秒`，`rc_all=0`**；收口遍（agent 压缩/收敛守卫/路径修复后）：**41/41 PASS，`real` 33 分 16.9 秒，`rc_all=0`**。
- **net_pipe 的 mqtt 行接通**：connect 现在消费 CONNACK（此前它留在流里，第一次
  `recv` 永远读到 CONNACK 而不是调用方等的东西），send 接 `hub_mqtt_write`，
  recv 把 `hub_mqtt_read_packet` 渲染成文本（PUBLISH 交 payload；CONNACK / PUBACK /
  SUBACK / UNSUBACK / PINGRESP / DISCONNECT 各有固定文本）。新门禁 `net_mqtt_pipe`
  （`tests/tools/mqtt_echo_broker.py` 最小回显 broker），金标
  `tests/expected/net_mqtt_pipe.out`；`net_pipe_implicit_tls` 的 mqtt 夹具补回 CONNACK。
- **net_pipe 的 ws 行接通**（D-26 收口）：connect 改用客户端 `hub_ws_connect`
  （TCP + Upgrade 一次完成），handshake 改为校验，send/recv 接 `hub_ws_send_binary` /
  `hub_ws_recv`。同轮修了帧层三处：`hub_ws_recv` 返回**载荷长度**（原返回 opcode）、
  遵守 `out_cap`、用 `net_recv_all` 读满整帧（TCP 分段不再错位）；
  `hub_ws_send_frame` 的扩展长度改**大端**（200 原被对端读成 51200）、补 64 位长度档、
  部分写判失败。新门禁 `net_ws_pipe`（本地 `tests/tools/ws_echo_server.py` 回显服务
  + 126 扩展长度档 200 字节），金标 `tests/expected/net_ws_pipe.out`。
- **宿主指针校验改用活登记表**：`host_is_host` 原先直接读 `h` 的头部，`host_free` 之后
  就是 use-after-free；HEAPGUARD guard 档下 `agent_host` / `agent_multi` 当场 SIGSEGV。
  新增 `HostLive` 登记链（`host_new` 登记、`host_free` 摘除、**命中之前只比指针**），
  两案 guard 档现 **rc=0**（`agent_host`「失败 0 项」、`agent_multi` `P=85 F=0`）；
  guard 档 agent 全族 25 件 **PASS=24 FAIL=0 SKIPPED=1**（6 分 11.8 秒，与普通档同读数）；
  `heapguard_gate` 6/6 PASS。
  同轮把 `AgentHost` 的尺寸注释对齐到代码的 224（`agent_host.bs` 原注 216、形状文档原写 176）。
- **JSON ⇄ IR 的 DOC 投影**：`json_enc_node` 原先把 DOC 落到 `null` 兜底 ⇒ 文档树投影成
  JSON 时整棵消失。现定义 `["$doc", {"t":块类型,"l":级别,"v":载荷}, …]`，编码/解码对称
  （块 tag = `t + l*256`）。新案 `json_doc_ir`（12 判线），`bshost` 与 `bscc` 输出逐字节相同。
- **`anim` 工具（第十八件工具）**：时间轴脚本 → 校验 → 逐帧渲染 `HubVideo` → APNG 落盘，
  回路径/帧数/字节数。门禁 `agent_anim` 5 判线，agent 全族 30/0/1。
- **多模态内容通道（第一半）**：`MsgLog` 新增 `MSG_ROLE_USER_RAW`（内容已是 JSON 原文），
  wire 对这类 user 行原样嵌入 `content` 而不加引号转义 ⇒ 可以携带
  `[{"type":"text",…},{"type":"image_url","image_url":{"url":"data:image/png;base64,…"}}]`。
  `agent_llm_min` 新增一格：`raw_content=1 raw_quoted=0 role_user=1`，两侧一致。
- **`doc` 渲染成图片**：`to=png|bmp` 时把 `from` 文本解成统一 IR、经 `renderdocpipe`
  光栅化并以二进制落盘到工作区 `out`，回「路径 + 字节数」（模型据此修正再重试）。
  `doc_convert_tool` 4 → **10 判线**，产物用 Pillow 独立读回是 800×138 RGB 真图。
- **文档 IR 接入视频/音频/3D 嵌入**：HTML 解码把 `<video>` / `<audio>` / `<embed>` /
  `<object>` 解成 `DOC_BLOCK_EMBED`（`mime\tname\tpath`；mime 优先取 `type` 属性，
  否则按扩展名 mp4/webm/mp3/wav/png/gif/glb/gltf/obj/stl…），编码按 mime 回
  `<video>` / `<audio>` / `<embed type>`。新增 `doc_embed` 门禁（10 判线）与
  `html_roundtrip` 门禁（9 判线：七个块级元素 + 编码标签 + 再解码块数守恒），
  `bin.bshost` 与 `bin.bscc` 输出逐字节相同。IR 只存引用，媒体本体仍归
  `HubImage` / `HubVideo` / `HubScene3D`。
- **最简单的代码生产探针**（LongCat-2.5 直连；脚本落 `/tmp`、不入库）：A 平方表 **1 轮**、
  B 求和 **1 轮**、C 大写计数 **2 轮**（E1008 带改法，一次修好）、D view 布局 **4 轮**、
  E 库 API **4 轮仍未过**（连续四次幻觉 `doc_pipe*` 名字）。结论：纯逻辑一次过；类型错误
  靠诊断可自修；view / 运行时 API 要 3–4 轮；**库 API 没有检索就修不动**（agent 的
  `api_lookup` / `api_detail` 正是补这一格的机制）。顺带发现 D-28。
- **轮内动态压缩**（D-29 ① 的一半）：`orch_compact_log` 在 token 预算过半后，把较早的
  TOOL 正文换成一行标记（保留最近 6 条全文；USER/SYSTEM/ASSISTANT 不动；幂等）。
  新案 `agent_compact`，两侧逐字节相同。65k live 复跑仍烧尽（9 轮 / 21 工具 / 0 写），
  说明还要做 ② 收敛策略。
- **CKB 索引过期**：`--ckb-scan` 现在总是丢弃旧索引并按源树重扫（此前先装载旧索引，库改了也照用）。实测第二次启动打印「丢弃旧索引，按源树重扫」，索引随即重建。
- **MCP 接入 agent**：服务器登记表 + `bsagent --mcp "<command>"` 启动即拉起并登记，
  退出统一关停；网关工具 `mcp` 默认 `RISK_EXEC + APPROVE_ALWAYS`。
- **修 Tier-2 所有权 bug**：MCP 客户端、缓冲与 `HubSubproc` 壳曾用 arena 分配，
  而 agent 每轮 `hub_arena_reset` ⇒ 退出释放时段错误。改成 Tier-2（`HubSubproc` 结构拷入真堆），
  `--mcp` 启动+EOF 退出实测 **rc=0**。
- **MCP 网关工具 `mcp`（第十六件工具）**：`list` 列服务器与 `tools/list` 原文；`call` 转发
  `tools/call`（`arguments` 先验合法 JSON）。`RISK_EXEC + APPROVE_ALWAYS`，需要
  `--allow-net` 或审批通道。新门禁 `agent_mcp`（7 判线：list 含 echo、call 回显、
  未知服务器 `-1`、非 JSON 参数 `-3`、空文本结果算成功）。
- **MCP 客户端协议层**：`L6-app/agent/mcp/client.bs`（`mcp_open` / `mcp_tools` / `mcp_call` /
  `mcp_close`；逐行 JSON-RPC、半行缓冲、按 id 匹配响应、error.message 与
  result.content[0].text 两路）。新门禁 `mcp_client`（本地 mock 服务器），两侧逐字节一致；
  Windows 分支据实跳过。下一步是把 MCP 工具接进 agent 注册表（网关工具或动态行）。
- **子进程取消级联**：`HubSubproc` 子进程 `setsid` 自成组，`subproc_close` 有界回收
  （WNOHANG 轮询 2 秒 → `kill(-pgid, 9)` → 再收）；`hub_setsid` 重新登记进 runtime 面。
  门禁 `subproc` 增 `sp.kill.bounded`（`sleep 30` 不理 stdin EOF，关停实测 2.27 秒）。
- **子智能体 `task` 工具（第 17 件）**：宿主经 `ToolCtx.subcfg` 挂 `SubCfg{exe,argv}`，
  工具起进程外子会话并完成 ACP 三跳，结果行交回父模型；凭据不进 argv。
  门禁 `agent_task` 4 判线，agent 全族 29/0/1。
- **双向 stdio 子进程抽象 `HubSubproc`**：把 `agent_channel` 的父子管道形状抽到
  `L4-domain/system/hub_process.bs`（spawn / send / read / close / free；读端非阻塞、
  stderr 不并入协议通道）。新案 `subproc`（`cat` 回显 14 字节逐字节相等），
  `bshost` 与 `bscc` 输出一致；Windows 分支据实跳过（`execvp` 未实现）。
- **MCP 模板与 Sculta 实测**：新增通用 stdio 探针 `tests/tools/mcp_stdio_probe.py`
  （initialize → tools/list → 可选 tools/call）；对 Sculta 的 MCP server 实测通过：
  4 个工具（eval/inspect/tx/export），`eval` 返回真实几何（V=8 F=6 WT=ok vol=1.0）。
  配置样例与接入边界写进 `plans/mcp_integration.md` §六。
- **计划节点强制**：下一个可做节点是 `produce` 时，只放行 `write`/`edit`（落盘）与
  `plan`（重报）；继续检索/读取被拒，并把节点 id 与目标路径交回模型。
  `agent_compact` **38 判线**（action 在前放行；produce 就绪后 read 拒 / write 放 / plan 放）。
- **任务级 API 预取**：首轮从任务文本抽 ASCII 片段检索 CKB，带层级标签渲染 top-6（≤900B）
  成「候选 API（未核实；落笔前用 api_detail 确认）」，纯中文任务不硬凑查询。
  `prompt_build` 三格判据：有候选 / 命中 `main_work` / 纯中文无候选。
- **`context` 工具（第十五个工具）**：模型主动看上下文用量（行 / 工具行 / 工具字节 / token），
  或丢弃较早的工具结果正文（保留最近 K 条、幂等）。`agent_compact` **33 判线**覆盖核心，
  `bshost` 与 `bscc` 输出逐字节相同。
- **按工具名的精确放行**：`--allow-tool a,b`（逗号分隔）登记进 `tool_guard` 的放行名单，
  `APPROVE_ALWAYS` 一档里只放这些工具；`agent_tools` 两格判据（在名单 → 放行，
  不在名单 → `-12`）。这是 MCP 服务器/工具风险策略的落点。
- **静默权限策略（第一档）**：`bsagent --allow-net` 打开 `tool_guard` 对 `APPROVE_ALWAYS`
  一档的自动放行（默认关 ⇒「无通道即拒」的规矩不变）。`agent_tools` 加两格：
  策略关 → `code=-12`；开 → 执行成功（`ok=1 code=0`）。区外写仍由路径围栏拒绝，不在本档。
- **计划完整状态持久化（P0-3 收口）**：计划档现在是
  `{"nodes": <申报原文>, "state": [{id,st,at,vd,err?}, …]}`，恢复时用
  `tree_node_restore` 写回 state/attempts/verdict/err；旧纯文本档兼容。
  `agent_host` t31 判「done + attempts 原样恢复」，agent 全族 29/0/1。
- **计划结构持久化（P0-3 MVP）**：`tool_plan_install_text` 在安装成功时记住申报原文；
  `agent_host` 轮末把**未完成**的计划写到 `<store>/<account>/plan_<session>.txt`，
  下一轮入口重放安装，计划完成后删除。`agent_compact` **30 判线**
  （安装 → 原文 → 清树 → 重放，计数一致；两侧逐字节相同）。
  边界：只恢复结构，节点 state/verdict/attempts 由本轮证据重判。
- **预算档位 `--profile`**：`quick` 64k token / 24 轮 / 10 分 · `standard` 256k / 48 轮 / 30 分 ·
  `long` 1M / 100 轮 / 1 小时；显式 `--max-*` 按命令行顺序覆盖档位。依据是本日 live 读数：
  简单生成 103k、多文件 358k、复杂单文件约 400k、定点自修复 509k。
- **CKB 引导复测（新索引，65k）**：9 轮 / 10 工具 / 1 写 / 1 编译 / 66,804 token 用尽；
  产物仍有 `&n`（已废止）、`hub_print(n as string)`（用法错）、从工作区 import 不到 L4 模块三处错。
  ⇒ 引导把探索成本压下来了（工具 20 → 10），但 **65k 仍不够**。
- **CKB 引导复测（新索引，128k）**：17 轮 / 26 工具 / 2 写 / 2 编译 / 133,736 token 用尽；
  产物 `work.bs` 自己声明了 `extern fn hub_file_read_all / ptr_calloc / ptr_read_i32 / ptr_free`
  （用 extern 声明把 E1005 压掉），最终链接报四条 `undefined symbol`。⇒ 仍不正确：
  模型会用**自造 extern** 绕过「未定义函数」诊断，这是下一道要补的判据。
- **CKB 用层标签与提示**：每条检索结果带 `[L1]…[L6]` / `[RT]` / `[TEST]` 层级标签；
  `api_lookup` 在结果前印一行「优先复用 Hub 现有类型/模块；裸指针与 `hub_*` 运行时调用
  只在 L1/FFI 边界，L2 及以上禁止直接调 `hub_ptr_*`/`hub_mem*`/`hub_alloc`」；
  系统提示（`PB_SKEL_3`）同步同一条。金标：`ckb_index` / `ckb_tools` / `prompt_build` / `agent_host`。
- **CKB 用法示例**：整树扫描的第二遍给每个函数单元挂一条**真实调用点**（`example`，
  上限 200 字节），`ckb_render` 在签名后印「用法: …」。实测 L4–L6 共 **8,753 单元、
  1.5 秒**；`hub_file_read_all` / `doc_pipe_convert` / `tool_guard_invoke` 都返回了正确用法。
  `ckb_index` 门禁更新，两侧逐字节相同。
- **CKB 索引补 runtime `extern fn`**：`ckb_scan_source` 此前只收 `fn`，不收 `extern fn`
  ⇒ 模型查 `hub_print*` 这类最常用的运行时函数时零命中或错命中。现两类都入库；
  `ckb_index` 门禁加两格（`t2.scan_extern` / `t2.extern_detail`），两侧逐字节一致。
  实测 `hub_print` 0 → **5 条**，`hub_print_newline hub_print_int` 0 → **2 条**。
- **真实 agent 探针**：LongCat-2.5 真端点 + `bin/bsagent`，同一简单任务在 65k（有/无 CKB、
  含明确指令）与 200k 四种配置下都烧尽预算、写入 0–1 次 ⇒ 记 **D-29**
  （轮内无上下文压缩 + 检索不收敛）。
- **收敛守卫（D-29 ②）**：预算过半且零写入时只放行 `write`/`edit`/`compile`/`plan`，
  其余调用回一行「先落最小版本」的拒绝；`agent_compact` 15 判线。
- **write 自建父目录 + 路径围栏逐层上退**：模型写 `a/b/c.bs` 时父目录可能不存在，原先直接
  `PATH_ERR_NOPARENT`；同一轮它想 `bash mkdir` 又被收敛守卫挡住（live 实测死锁）。
  现 `tool_path_real_ok` 从最近存在的祖先 realpath 起判整条，`tool_write` 负责 `mkdir -p`；
  `symlink_fence` 的「深层新建」期望随之从 NOPARENT 改为放行（软链逃逸档仍全拒，
  端到端 `escaped_file=0`）。
- **128k live 读数**：同一任务在 128k 下完成（15 轮 / 16 调用 / 2 写 / 1 编译，`status=0`），
  但产物只保证编译、行为是错的（没有 import、在仓库根运行回 `bytes=-1`）⇒ 新登记 **D-30**。
- **简单生成端到端成功（第一次行为正确）**：补上「import 根 = 工作区」的提示后，1M 档
  12 轮 / 14 调用 / 2 写 / 1 编译、`status=0`，产物运行输出 `bytes=24`；实际只用
  **103,333 token**（默认 65k 只差一点，128k 档足够）。
- **自修复 1M 档成功**：同一注入 bug 在 1M 预算下修好（509,937 token / 34 轮 / 40 调用，
  1 次最小 `edit`），`run.sh hub_text` 复绿、`tests/` 零改动 ⇒ 200k 的失败是预算先耗尽。
- **长程任务探针**（LongCat-2.5，400k token / 60 轮 / 30 分钟）：任务 = 递归下降计算器
  `calc.bs` + 20 条内置断言，要求 compile 与 run 都通过。实测 **30 轮 / 42 工具
  （bash 35 · write 3 · compile 4 · edit 2 · api_lookup 1 · plan 1）/ 0 次运行**，token 用尽；
  但交付的 `calc.bs`（256 行）用 `bin/bscc --run` 实测**自断言全 PASS、exit 0**。
  ⇒ 长程产出能力成立，瓶颈是探索成本与收尾确认。
- **SVG 渲染路径**：`doc to=png` 对 `from=svg` 改走矢量渲染器 `svg_render_ir`
  （文档排版器只排 DOC 文本块，对纯图形必然 `RDP_ERR_LINES`）；画布由可选 `w/h` 指定（缺省 512）。
  `doc_convert_tool` 加三格：32×16 SVG → 32×16 RGBA PNG。
- **Markdown 表格**：解码器把连续 `|` 行落成 `DOC_BLOCK_TABLE`（跳过 `---` 分隔行），
  HTML 编码器补上首行 `<tr><td>`；`doc_formats_md` 加两格（`<table>` 与 `<tr><td>` 都在）。
  五模态测试里 `report.md` 的表格此前整段落成 `<p>| … |</p>`。
- **`long` 预算上调**：1M → **2M token**、100 → 200 轮、1 → 2 小时（五模态实测两次撞顶）。
- **单轮输出默认上限**：客户端没给 `max_tokens` 时编排层取 **16384**。不设上限时
  reasoning 型模型能把一轮拖到一小时（2026-12-17 实测 `session/prompt` 一小时无进展帧），
  这是延迟刹车而非能力限制；显式给了就照用。
- **`sema_cross` 上限重估**：旧上限 1470 秒是按约 490 秒的旧样本 ×3 定的；2026-12-17 单跑
  实测 **993 秒 PASS**（语料涨到 1052 文件 + 机器当日偏慢），按 3× 取整到 **3000 秒**。
  样本有保鲜期，这一格按本仓规则随读数更新，不是「把上限调大交差」。
- **修 D-32（编译器双实现分歧）**：`sm_exprtype` 量浮点字面量长度时用了 `hub_strlen`，
  而 `TP` 词素池里的 token 首尾相接、NUL 会被下一个 token 覆盖 ⇒ 实际读的是池尾字符；
  闭包越大越容易把 `0.0` 判成 F32（C 引导器判 F64）。`bs_agent.bs` 因此扫描出 66 条红。
  改用节点自带的 `ND_X`。最小探针与 `bin/bshost L6-app/agent/bs_agent.bs --check` 均 rc=0。
- **run 收尾默认开**（D-30 路线 2）：默认要求改动类任务在
  「写过 → 编译过 → 计划跑完」之后还要求一次成功的 `run`（无 `main` 的库文件由 D-28 的
  专属诊断算确认）。`BS_ORCH_REQUIRE_RUN=0` 可关。迁移了五个 mock 用例
  （agent_bench / agent_loop_min / agent_sched / agent_tree_prompt / agent_compact），
  agent 全族 **26 PASS / 0 FAIL / 1 SKIP**。
  65k live 复测：9 轮 / 14 工具 / 0 写 / 0 编译 / 67,370 token 用尽 —— 收尾门
  管不到「从未走到收尾」的轨迹，说明预算与探索效率才是主约束。
- **`bshost --run` 对无 `main` 的程序不再递归进宿主 CLI**（D-28）：JIT 前判生成物有无
  `main` 定义，没有就回专属码并打印「缺少入口 fn main：--run/--jit 只能执行可执行程序；
  库文件请用 --check」。`bshost_failmodes` 第 4 节新增判据（不许出现「用法: bshost」）。
- **`bsagent --max-wall` 从未生效**：`G_BSAG_FLAGS` 有 18 条而 `spec.flag_count` 写死 **17**
  ⇒ 解析器看不见第 18 条，传 `--max-wall` 直接报「未知选项」。改成
  `countof(G_BSAG_FLAGS)`（单一来源）。长程任务测试时撞出，属「清单与实现对不上」那一族。
- **验证面补跑**：`compiler_robustness` **PASS=7 FAIL=0 SKIP=1**；ASan 版（`make asan CC=gcc`）
  **PASS=8 FAIL=0**，`detect_leaks=1` 同样 8/0；`spec.sh` **21/21**（两侧）；`inject_restore_gate`
  4 支工具 / 83 对 PASS；`bench.sh` 的 **mock / socket 两档三档全收敛**（live 档仍欠，D-01）。
- **全量回归**（2026-12-14，重建后的 `bin/`）：`bash tests/run.sh` → `rc=0`、
  **PASS=348 FAIL=0 SKIPPED=29（欠金标 0）**、守恒行 `SCOPE=377 ✓`、
  `real 27 分 36.6 秒`（最终树；日志 `/tmp/final_chain11.log`）。
- **七份注入基线同步**：`inject_base_sync` 先实测 `pairs=150 diff=11`（`arrow_stream` / `csv` /
  `latex` / `rst` / `orc` / `xml` 六份），重落后归零；net_pipe 接通 ws 时又改了
  `L5-pipe/net_pipe.bs`，其基线 `tests/data/net_pipe_inject_base.bs` 同步重落
  （再测 `pairs=150 diff=0`、`RESULT: PASS`）。根因是源件的修复只改了源、没同步
  `tests/data/*_inject_base.bs`；不同步时注入会先把修复回滚，而注入结果仍可能全绿。
- **`tests/name_uniq.sh` 只扫仓库源**：`.scratch` / `.temp` / `tmp` 三个被 `.gitignore`
  排除的目录此前也被读进来；`.scratch/aesdec.bs` 里一份 `hub_aes` 草稿副本使本闸对一棵
  **不属于仓库的树**报红。排除后实测 `files=904`、`closures_with_dup=0`、`RESULT: PASS`
  （winapi 撞名 0）。
- **缺口登记**（见 `DEBT.md` / `plans/gap_todo.bs` 与各 README 的 ⏳ 标记）：
  `L6-app/gui` 的 `gui_eventq.bs` / `gui_frame_loop.bs` / `bin/bsgui` **在树上不存在**（此前 README 把它们画进目录树）；
  `net_pipe` 的 ws 行半成品（16 字节 fd 持有者被当 `HubWsConn` 读，越界）→ 本轮已接通并收口 **D-26**；
  `plans/release_readiness.md` 的 0.5.0 / `v0.5.0` tag 与现状不符（现行版本 **0.1.0**、`git tag -l` 为空）；
  LSP 的 hover/definition/completion 等已于 2026-12-10 落地；本轮把 `docs/总纲.md` 里残留的「待建」改正。

### 2026-12-18 增补（实测）

- **文档管道新增 DXF**（ASCII 组码流 ⇄ IR）：`L4-domain/codec/document/dxf.bs`
  把两行一对的组码流按节/记录收敛为 `HubIrModel`（`section{name,items}` +
  `item{#name,lead,pairs}` + `pair{code,value}`），HEADER 变量按组码 9 独立成记录，
  重复组码（LWPOLYLINE 顶点 10/20、字典 3/350）按原序保留；编码按插入序写回、统一
  LF 行尾并补 `0/EOF`，二进制 DXF 哨兵明拒。`G_DOC_OPS` 加一行 ⇒ **46 支格式**；
  头注「暂不支持」逐条列出边界（二进制 DXF、DWG、实体语义、字符集转码、编码保真）；
  新金标 `tests/cases/dxf_codec.bs` / `tests/expected/dxf_codec.out`，
  `doc_pipe_coverage` 金标同步为 46 行体检。
- **新增 JSON5 入口**（`json5_codec`）：预处理成严格 JSON 再交解析器 —— 收注释、
  单引号串、无引号键、`0x` 十六进制、正号与尾逗号，字符串内的注释样式/单引号原样
  保留；编码回严格 JSON。`G_DOC_OPS` 加一行 ⇒ **50 支格式**；未收构造
  （Infinity/NaN、多行串）明拒回空指针。
- **新增 ODG 图形文档**（`odf_formats`）：与 ODP 共用 `draw:page` 解码/编码，只把包的
  mimetype 换成 `application/vnd.oasis.opendocument.graphics`；`G_DOC_OPS` 加一行
  ⇒ **51 支格式**。`doc_hub_matrix`（`odg 2 9`）/ `doc_pipe_coverage` /
  `doc_route_safety`（51/51）同步。
- **新增 XML plist**（`plist_codec`）：`plist` 行复用 xml 编解码（外部 DTD 的
  DOCTYPE 已可跳过），元素树原样进 IR；二进制 plist（`bplist00`）如实拒。
  `G_DOC_OPS` 加一行 ⇒ **55 支格式**；`doc_hub_matrix`（`plist 2 2`）/
  `doc_pipe_coverage` / `doc_route_safety`（55/55）同步。
- **新增平铺 ODG（FODG）**（`odf_formats`）：单文件 XML 形态，与 fodp 同族，
  内容走 ODG。`G_DOC_OPS` 加一行 ⇒ **52 支格式**；`doc_hub_matrix`
  （`fodg 2 9`）/ `doc_pipe_coverage` / `doc_route_safety`（52/52）同步。
- **XLSX 图形写侧**（`doc_formats_xlsx_multi`）：`drawings` SEQ 经 `of_xdr_drawings`
  写成 `xdr:sp` + `custGeom` 的 drawing 部件，同时生成工作表关系与内容类型；
  实测解码 1 个图形 → 编码 → 再解码仍是 1。`--no-arena` 档另抓出一处条目名/内容
  提前释放（zip 会借用条目名；内容当场复制），已改为活到 `ox_pack` 之后。
- **新增 JSONC 入口**（`jsonc_codec`）：`jsonc_decode` 剥 `//`、`/* */` 注释与尾逗号
  后交严格 JSON 解析器（按引号/转义状态走，字符串内的注释样式原样保留），
  `G_DOC_OPS` 加 `jsonc` 一行（编码仍是严格 JSON）⇒ **47 支格式**；
  新金标 `tests/cases/jsonc_codec.bs`，`doc_hub_matrix` / `doc_pipe_coverage` 同步。
- **新增 EML 邮件格式**（`eml_roundtrip`）：`eml_decode` 先复用 MHTML 的多 part
  走法（text/html 载荷），单 part 时按 Content-Type 选 html/txt、按
  Content-Transfer-Encoding 还原（base64 / quoted-printable / 其余原样）；
  `eml_encode` 产单 part 纯文本邮件（非 DOC 根退化为 IR 文本聚合）。
  `G_DOC_OPS` 加一行 ⇒ **48 支格式**；新金标 `tests/cases/eml_roundtrip.bs`，
  `doc_hub_matrix`（`eml 2 11`）/ `doc_pipe_coverage` 同步。
- **新增 Jupyter notebook 格式**（`ipynb_roundtrip`）：解码把 markdown 格交
  markdown 解码器（块级结构进 DOC）、code 格与 `text` / `data.text/plain` 输出落
  CODE、raw 等落 PARA；编码按块回写 markdown/code 格（nbformat 4.5），图形/富
  MIME 输出只留占位。`G_DOC_OPS` 加一行 ⇒ **49 支格式**；`doc_hub_matrix`
  （`ipynb 2 11`）/ `doc_pipe_coverage` / `doc_route_safety`（49/49）同步。
- **通用 IR 渲染兜底**（`L5-pipe/renderdocpipe.bs`）：非 DOC 根不再画空白画布 ——
  MAP/SEQ/TEXT/PAIR 按缩进树逐层展开（MAP 的每个 PAIR 先画「键:」再下探值），
  深度上限 20。于是 `G_DOC_OPS` 里每个格式的解码产物都能上无限画布；DOC 与
  mermaid 仍走各自的专用布局。金标 `render_doc_pipe` 新增 MAP/SEQ/TEXT/真实 DXF
  四种根形状与「记录越多越高」一格。
- **JSON 编解码配对修复**：`json_encode` 把 DOC 根投影成 `["$doc",…]`，而 `json_decode`
  原先只收对象根 ⇒ 自家编码产物解不回来（`doc_hub_matrix` 里 json 恒为 bad）。现在
  根数组只在能提升成 DOC 时放行，其余数组仍拒；`doc_hub_matrix` 的 json 转 ok
  （bad=1→0），并新增「非空编码必须可解码 + 三档之和 = 注册表行数」两条断言。
- **文档 codec 头注补 `@support`**（28 支）：逐支写明清什么、产什么，以及已记名的
  未收项（如 CSV 的 BOM/注释/列对齐、XML 的 xmlns 不重现、PDF 的表单裁剪与竖排、
  XLSX 图形写侧）；没有逐条登记的边界明确指向 `tests/cases/<格式>.bs`，不替实现
  发明拒档。
- **跨族文档路由**（`L4-domain/document/doc_normalize.bs` + `doc_pipe`）：直接编码
  失败后按 DOC → MAP → TABLE → SEQ 四种规范形状重试，打通
  json→markdown、csv→markdown、markdown→yaml、markdown→csv、table_md→csv、
  dxf→markdown、markdown→ndjson；目标要求专属 schema 时（svg/mermaid/dxf/feed/ics/vcf）
  仍如实回 `DOC_ERR_EXPORT`。`doc_convert_matrix` 新增六条非空判据。
- **语义核心声明**（`DocFormatOps.core` / `project_in`）：48 行各声明目标接受的语义
  形状（PROSE/TREE/LIST/TABLE/GRAPHIC），转换变三级（原生 → 语义投影 → 结构兜底），
  `doc_last_route()` 可观测。新门禁 `doc_route_stage`（十条投影路径）
  与 `doc_route_safety`（两个源 × 48 目标的安全矩阵：现 `ok=48 exp=0 other=0`）。
- **五支专属目标接通**：`dxf`（文档文本 → TEXT 实体）、`mermaid`（树 → flowchart 节点）、
  `ics` / `vcf`（文档 → 最小 VEVENT/VCard）、`svg`（文档块 → `<text>` 元素树）。
  归一化路由从 43/48 到 **48/48**（两个源各一遍）。
- **YAML 的 SEQ 读写配对**：`yaml_encode` 此前遇到序列只写「键:」就换行，数组内容被
  静默丢掉；现在 `a:\n  - 1\n  - 2` 正常写出。解码侧由单块映射解析重写为 MAP/SEQ
  双块递归（`- 标量`、`-` + 子块、`- key: v` 续行），回退游标改为保存原值，
  CRLF 下不再差一字节。`doc_convert_matrix` 新增 json→yaml→json 恒等与
  序列套映射两条判据。
- **DOC 渲染补全**（`L5-pipe/renderdocpipe.bs`）：富块的 run 链先聚合成纯文本再排版
  （此前 `ir_text_of` 取不到 DOC 节点载荷，整块消失）；`FIGURE` 真正光栅化
  （`dv_to_svg` → `svg_render` → 缩放贴图），`EMBED` 无正文时画可见占位。
  `render_doc_pipe` 金标同步。
- **run 样式进光栅化**（`L5-pipe/renderdocpipe.bs`）：富块的样式区间随文本一起进
  行表（`RDP_L_STYLE`），粗体双描、斜体按行剪切位图、下划线/删除线画横线；
  `render_doc_pipe` 用同一段文字的墨量差（解码 PNG 数暗像素）与像素签名钉住
  「样式真的画出来了」，四档样式各有判据。
- **EPUB 图像与多章写侧**（`epub_roundtrip`）：编码时 IMAGE 块引用的文件读进内存，
  登记 OPF manifest 并作为 `OEBPS/imgN.ext` 打进 ZIP；一级标题切章，每章一个
  XHTML，manifest/spine/nav 同步（单章输出与旧行为一致）。顺带修掉一处
  use-after-free：`ox_add` 只借用内容指针，章节/opf/nav 必须活到 `ox_pack` 之后
  —— 普通 arena 档看不出来，`--no-arena` 下解回 0 块，正是那道门禁的用途。
- **内联图片**（`L5-pipe/renderdocpipe.bs`）：`DOC_BLOCK_IMAGE` 的 `data:` base64 URI
  直接解码成图像上画布（HTML/MHTML 里常见的内嵌图），不再只认磁盘路径；
  `render_doc_pipe` 用现编的 PNG 转 data URI 钉住整条链。
- **DXF 矢量渲染**（`render_doc_pipe`）：`dxf_to_svg` 把 ENTITIES 里的
  LINE/CIRCLE/ARC/POLYLINE/POINT/TEXT 写成 SVG（y 轴翻转、文本转义、固定 800×600
  画布），画布对 `#name=dxf` 的根走这条语义路径并按比例缩放；不再是纯组码树。
- **EMBED 图像资产上画布**（`render_doc_pipe`）：`EMBED` 的 `media-type` 是
  `image/*` 且有路径时，按图像块加载并绘制（DOCX/PPTX/PDF 提取出的图片资产
  直接可见）；其余媒体类型仍显示 `【嵌入】name (type)` 文本。
- **排版 SVG 导出图形**（`doc_layout`）：排版盒的 runs 槽为图形块保存 IR 句柄，
  `doc_layout_to_svg` 用 `dv_to_svg` 内嵌真实矢量（平移进盒位），不再画灰框。
- **Markdown 行内样式进 IR**（`markdown_inline`）：解码侧把 `**bold**`、`*italic*`、
  `` `code` ``、`~~strike~~` 切成带 `DOC_RUN_*` 样式位的 run（代码块/表格块不解析，
  不成对标记保持纯 TEXT，嵌套标记整体落一个 run）；与既有 `md_run_open/close`
  编码侧配对，再解码 run 数不变。
- **HTML 行内样式进 IR**（`html_inline`）：`<b>/<strong>/<i>/<em>/<code>/<u>/<s>/
  <sub>/<sup>` 解成一层带样式的 run，未知标签原样留在正文，代码块不解析；
  与 `html_run_open/close` 编码侧配对（再解码 8 个 run 不变）。
- **LaTeX 行内命令进 IR**（`latex_inline`）：`\textbf{}` / `\emph{}` / `\textit{}` /
  `\texttt{}` / `\underline{}` 解成一层 run（花括号配对、嵌套花括号按深度收），
  编码侧写回同一组命令；`latex` 原案的行内判据改为结构断言。
- **LaTeX 转义字符**：`\& \_ \# \$ \{ \}` 解码还原、编码再转义（`\%` 故意不收，
  注释行作为内容透传是既有语义）；`latex_inline` 增两格。
- **reST 行内标记进 IR**：`r_add_block` 接 `rst_inline` tokenizer（docutils 规约），
  `literal` / `strong` / `em` 落成带样式的 run，编码侧写回 ``` ``literal`` ``` /
  `**strong**` / `*em*`；`rst` 原案的行内判据改为四条结构断言。
- **表格语义投影**（`doc_normalize`）：目标为 TABLE 时，若源 DOC 里有
  `DOC_BLOCK_TABLE`，按其正文 `c1 | c2` 还原 columns/rows，而不是把每个块压成
  `type/level/text` 三列；`doc_convert_matrix` 新增 markdown 管道表 → CSV 精确判据。
- **新增专属案** `yaml_codec` / `toml_codec` / `ods_roundtrip`：覆盖映射、嵌套、
  序列套映射、标量类型、规范形往返与幂等、CRLF/行内注释归一、退化形状，以及
  ODS/FODS 的表格模型双向回读；顺带修 `toml_encode` 在文档以节开头时多写的
  前导空行。
- **文档对账**：`pdf.bs` 头注与路由账原写「不做图像编码」，实树已有 IMAGE →
  图像 XObject 写侧（JPEG 原样 / PPM 原始像素）且 `doc_formats_pdf_rich` 钉住
  三张图写回再读；两处已改正。
- **长行内存安全**（`markdown` / `latex` / `rst` / `toml` / `xml`）：五个读者原先用
  512/1024/128 字节固定块 + 无界写入，超长行/键名/元素名是堆溢出写。现全部改成
  动态 `HubSlice`；新增 `tests/cases/long_lines.bs`（5000 字节行/键/元素名各一判据）。
  同一形状此前已在 `yaml` 修过（2000 字节长键判据）。

- **新增字幕文档格式 SRT / VTT**（`subtitle_doc`）：`HubSubtitle` 的 cue 摊平成
  DOC 块（`HH:MM:SS.mmm --> HH:MM:SS.mmm<TAB>台词`，格式名进 META），编码按块写回
  SRT（序号 + 逗号毫秒）或 VTT（WEBVTT 头 + 点毫秒）；无时间轴的块按 2 秒顺排。
  `G_DOC_OPS` 加两行 ⇒ **54 支格式**；`doc_hub_matrix`（`srt 2 11` / `vtt 2 11`，
  `ok=33`）/ `doc_pipe_coverage` / `doc_route_safety`（54/54）同步。

- **真实文件语料工具**（`tests/tools/doc_real_files.sh` + `tests/probe/doc_file_probe.bs`）：
  按扩展名扫描系统目录（或任意给定根），生成「格式<TAB>路径」清单并逐份调用
  `doc_pipe` 解码器；不是门禁（语料随机器而变），但把「真实文件解不解得动」变成
  可重跑的一步。本机默认根实测 **ok=32 fail=1**，唯一失败是带 DOCTYPE 的 XML。
- **树视图类型着色**（`render_doc_pipe`）：通用 IR 树排版按节点类型上色（字符串
  绿、数字蓝、布尔紫、空值灰，容器保持前景色）；`rdp.color.typed` 解码 PNG 数绿色
  像素，钉住「颜色真的进了光栅化」。
- **YAML 锚点/别名**：`&name` 登记子树、`*name` 克隆引用（IR 是树，不允许同一
  节点两个父）；`yaml_codec` 增映射与标量两格。
- **YAML 文档标记**：`---` / `...` 已识别；首个 `---` 跳过，第二份文档起只收
  第一份（此前 `---` 会被当成键，把整篇吞进它的子块）。
- **YAML 流式集合**（`yaml_codec`）：`[1, 2]` 解成 SEQ、`{x: 3, y: z}` 解成 MAP，
  嵌套括号与引号内的逗号/冒号不误切；`on: [push, pull_request]` 这类真实写法
  不再是一整段文本。
- **YAML 引号标量**（`yaml_codec`）：`"…"` / `'…'` 去引号并按字符串落 IR（`"123"`
  不再被猜成整数），双引号还原 `\n \t \r \" \\`，单引号 `''` 还原为 `'`。
- **JSONC / JSON5 尾逗号前瞻跳过注释**：`, // 注\n}` 这种尾逗号此前被保留，严格解析
  器当场拒；两个预处理器现在都跳过空白与注释再判。
- **JSON5 更宽的无引号键与数字**：UTF-8 多字节键（中文）与 `.5` 前导小数点已收。
  这些是 LongCat 生成的样本跑出来的真实缺口。
- **YAML 块标量**（`yaml_codec`）：`key: |` / `key: >` 收后续更深缩进的行，
  `|` 保留换行、`>` 折叠成空格；chomping 指示符与块内空行按简化口径处理。
  真实 workflow YAML 不再把块内容误读成键。
- **JSON 根放宽**（`json`）：按 RFC 8259 接受任意根值（对象/数组/字符串/数字/
  布尔/null），`["$doc",…]` 仍提升成 DOC；真实系统里 5 份数组根 JSON 由拒转收。
- **XML 预定义 `xml` 前缀**：`xml:lang` 等属性此前被当未声明前缀而整份拒收；现按规范
  隐式绑定 `http://www.w3.org/XML/1998/namespace`。系统 300 份真实 XML 从 23/300
  到 **300/300** 全解（`xml_ns` 增 `ns.xmlpre`）。
- **XML DOCTYPE 两档**（`xml_ns`）：没有内部子集的 DOCTYPE（外部 DTD）跳过并继续解析，
  带 `[ … ]` 内部子集的仍整份明拒（可能定义/递归展开实体）。真实语料里 xkb、D-Bus
  introspection 等 XML 因此可读；`/usr /etc /opt /var/lib` 复跑 **ok=49 fail=0**。
- **reST 嵌套样式**：带样式的段再交给 tokenizer 递归，外层样式按位或进内层
  （`**a *b* c**` → BOLD / BOLD|ITALIC / BOLD）；`rst` 增 `rst.nest` 判据。
- **LaTeX 嵌套样式**（`latex_inline`）：命令内容递归解析、外层样式按位或进内层
  （`\textbf{a \emph{b} c}` 得三个 run，中间是 `BOLD|ITALIC`）。
- **HTML 行内样式栈**（`html_inline`）：开/闭标签不再用 XOR 翻位，而是压栈/清栈再
  重算掩码 —— `<b>x<b>y</b>z</b>w` 里 z 保持粗体、w 回到普通（XOR 版恰好相反）。
- **HTML 实体还原**（`html_inline`）：解码时五个预定义实体与数值引用经
  `ox_unescape` 还原（代码块除外），编码侧照旧转义；`hi.entity` 判据钉住
  `&amp;` → `&` 的往返。
- **Markdown 嵌套行内样式**（`markdown_inline`）：run 切分改为按区间递归，外层样式
  按位或进内层 —— `**a *b* c**` 得三个 run（中间 `BOLD|ITALIC`），`***x***` 解成
  一个组合 run。同轮修掉递归覆盖全局标记长度导致的尾字符残留。
- **配对矩阵扩成四种子**（`doc_hub_matrix`）：除 DOC 块树外再试通用 MAP、表格、
  记录序列，`ok=49 empty=5 bad=0`（此前 `ok=29 empty=21`）—— 只剩 5 支专属
  schema 格式没有原生种子，配对结论不再只依赖 DOC 一条路。
- **run 颜色**（`hub_document` + `renderdocpipe`）：样式 tag 的高位 8-11 位存 4 位
  调色板档（0 = 文档前景色），新增 `doc_run_style/color/tag` 三个访问函数统一位段；
  渲染器按档取 RGB。`render_doc_pipe` 用 docjson 的 `s=257`（粗体+红色）数红色像素。
- **跨 arena 克隆的文本所有权**（`hub_ir`）：`ir_clone_subtree` 复制的文本此前只
  写进节点、不登记目标 arena 的文本池，arena 释放时无人归还。新增
  `ir_take_ownership`（`ir_text_take` 也改为复用它），克隆现在登记所有权；
  `ir_gaps` 断言目标池计数 > 0，普通与 `--no-arena` 双档通过。
- **全格式渲染矩阵**（`render_doc_matrix`）：四种种子（DOC / 通用 MAP / 表格 /
  记录序列）逐支 encode→decode→`renderdoc_pipe_export`，**49 支出图、0 失败**，
  只剩 5 支专属 schema 目标没有原生种子；守恒行 `ok + empty = 注册格式数`。
- **ODS 写侧形状校验**（`odf_formats`）：非表格 MAP 不再产出「空电子表格」
  （与 `xlsx_encode` 同口径回空切片）—— 渲染矩阵用它抓出：空表能解码却没有一行。
- **元素树 facet**（`doc_normalize`）：TREE→PROSE 时 `#text` 直接成段、`#name`
  不再作为正文键（XML/SVG 树转文稿更可读）；`doc_convert_matrix` 新增
  xml→markdown 判据（含「不得出现 #name」）。
- **元数据 facet 补齐**（`meta_facet`）：TREE→PROSE 时已知元数据键（title/author/
  subject/keywords/creator/producer/date/description/language）落 `META` 块，不再
  混进正文段落；Markdown 编码把 META 写成 `**key**: value`（不再丢弃）⇒ 元数据在
  文稿目标上不消失。`doc_hub_matrix` 的 markdown/commonmark/gfm/mdx 各 +1 块。
- **元数据 facet（半个方向）**（`doc_normalize`）：DOC→TREE 投影时 `META` 块除
  `blockN.*` 外另出结构化 `meta.<key>` 字段；`doc_convert_matrix` 新增
  docjson→yaml 判据。TREE→PROSE 方向未做（markdown 编码不承载 META）。

### 2026-12-20 Windows 构建链修复与门禁加固（实测）

合并 `origin/master`（`49877d2..b4185b0`，17 提交）后在本机（Win10 + MinGW-w64 + 仓内 tcc/）实测得到的修复项；
本地未提交改动与远程重叠的按「远程为准」恢复，备份留在 `.temp/pre-merge-backup/`（不入库）。

- **Windows 构建阻断：生成 C 的形参名撞 Windows 头宏**（D-35）：远程新入库的
  `L4-domain/media/hub_mat4.bs:hub_m4_perspective` 形参叫 `near`/`far`，
  `tcc/include/winapi/windef.h:66-67` 把这两个词 `#define` 成空 ⇒ 生成的 `double near`
  被预处理成 `double`，tcc 报 `<string>:136509: error: identifier expected`，
  `mingw32-make bootstrap` 停在 `bin/bsagent`。形参改名 `nn`/`ff`，view 字段
  `hub_camera` 的 `near`/`far` 改 `znear`/`zfar`；`tests/cases/scene3d.bs` 的同名测试函数
  `near` 改 `near_f`（`PASS=1`）。六件交付物重建成功。
- **`tests/deps_preflight.sh` 补 Windows 分支**：认 `mingw32-make`（或 GNU make）/
  `python3` 或 `python` / `nm` / `ar`，libtcc 走仓内 `tcc/libtcc/libtcc.h`、
  `tcc/libtcc/libtcc.a`（导入库符号 `I __imp_tcc_new`）、`tcc/include/stddef.h`、
  `tcc/lib/libtcc1-64.a`、`tcc/libtcc.dll`。修前 `mingw32-make` 默认目标 `all: deps …`
  第一步就红（脚本只认 Linux 布局）。实测 `mingw32-make deps` ⇒ `ERROR=0 WARN=1` / `RESULT: PASS`。
- **Makefile（Windows）选 Git Bash 而不是 WSL 转发器**（D-23）：`BSH` 优先用 8.3 短路径
  `C:/PROGRA~1/Git/bin/bash.exe`（无空格，cmd 可直接执行；引号会被 mingw32-make 剥掉、
  把 Git/bin 塞进 PATH 又会让 make 改用 sh 跑 cmd 语法配方 ⇒ 两次实测都失败后定稿）。
  `make test` 的 ASan 档在缺 `bin/bscc-asan.exe` 时显式跳过；`clean` 补删 `bsclient`。
- **`tests/name_uniq.sh` 第二判据扩面**：Windows 撞名从「顶层 `fn`/`let`/`const`」扩到
  **形参、局部 `let`/`const`、view 字段**（生成 C 里它们同样进普通标识符命名空间）；
  宏分对象式/函数式（`max`/`min` 不再误报）；typedef 只取被声明的名字并能处理
  `typedef struct {…} A, *LPB` 与函数指针形参表；路径归一成正斜杠（修 Windows 原生
  python 下前缀判据失明、`bs_top_names` 掉到 143）；Python 输出转 UTF-8（防 GBK 崩溃）。
  改后实测 `bs_identifiers=16643 | collisions=0`；临时注入 `near`/`far` ⇒ `collisions=2`/
  `RESULT: FAIL`，还原 ⇒ PASS。
- **注入基线补齐**（`tests/inject_base_sync.sh` 由红转绿）：远程改了 `csv.bs`/`latex.bs`/
  `rst.bs`/`xml.bs` 与 `tests/cases/latex.bs`/`rst.bs`/`xml_ns.bs` 而未同步 6+1 份
  `tests/data/*_base.bs`；按「基线 = 被验对象逐字节副本」补齐 → `pairs=150 diff=0`。
- **`tests/l123_consumers.py` 输出转 UTF-8**：Windows 管道默认 GBK，台账里的 `★`/`⚠`
  触发 `UnicodeEncodeError` 把工具 rc 变成 1（门禁假红）；实测转码后 `RESULT: PASS`。
- **D-34 进展（待 Linux 实跑验证）**：`all_gates.sh` 在 `setsid` 可用时改用
  `cross_pg_timeout` 组级杀（TERM → 3 秒宽限 → KILL）；`inject_gate_bite.py` 安装
  SIGTERM/SIGINT/SIGHUP 处理转 `SystemExit`，让 finally 逐条还原。Windows Git Bash
  无 `setsid`，该路径仍退回 plain `timeout`。
- **已知残留**：仓内 `tcc/libtcc.dll`（0.9.27）在 `tcc_compile_string` 报 C 错误后
  在 DLL 内 0xC0000005 崩溃（不是 bscc 返回路径），本轮用「门禁拦住非法标识符」前置
  规避，未修 DLL。

### 2026-12-20 Windows 全量回归（第二轮，实测）

`powershell -File tests/run.ps1 -TempRedirect`（Windows 原生驱动器，396 案）收尾
**PASS=351 FAIL=1 SKIPPED=44（SCOPE=396 ✓）**；唯一 FAIL 是 `lz4_bzip2_roundtrip`
（本机 `python3` 缺 `lz4` 包，外部依赖红）。逐项修复如下：

- **LSP 跨文件定义在 Windows 恒 null**（`tests/bslsp_features.sh` 26 项红 1 项）：
  `L5-pipe/lsp_pipe.bs` 的 `lp_dir_of` 只认 `/`，Windows `file://C:\...` 去前缀后目录解析
  退回整条路径；同时 `lp_import_decl` 把含 `\` 的路径直接塞进 JSON 未转义（响应非法
  JSON，客户端读不到）。改：分隔符认 `/` 与 `\`；URI 路径走 `lp_jesc`。`bslsp_features`
  **26/26 PASS**。
- **`/tmp` 工作区的工具调用全失败**（`agent_anim`/`agent_run`/`agent_sched`/
  `agent_tree_prompt` 等）：`hub_realpath` 没走 `bscc_w_path`，`_fullpath("/tmp/ws")`
  与真实落盘 `%TEMP%\ws` 不可比 ⇒ 围栏判 `NOROOT`/越界。改 `hub_realpath` 先经
  `bscc_w_path`（与 fopen/mkdir 同口径）。同族修复：`agent_bench`/`agent_loop_min`/
  `agent_host`/`agent_tools` 等全部转绿。
- **UTF-8 中文路径打不开**（`doc_formats_pdf_manual` 12 格全 0）：Windows 窄字符 API
  按活动代码页解释路径，BS 源码文件名是 UTF-8 ⇒ `_wfopen` 等宽字符 API + 
  `MultiByteToWideChar(CP_UTF8)`（`bscc_runtime.h` 新增 `bscc_w_wpath/bscc_w_fopen`，
  覆盖 fopen/readfile/writefile/exists/size/remove/chmod/mkdir/rmdir/rename）。实测
  `doc_formats_pdf_manual` **12/12 PASS**。
- **Windows DNS 解析降级 + ws2_32 懒载入**（`tls13_con_gate` 3 档红）：tcc 分支的
  `hub_gethostbyname` 只认点分十进制，`localhost` 恒失败；且 `GetModuleHandleA` 在
  `ws2_32` 尚未载入时回 0。改：`hub_wsa_ensure` 补 `LoadLibraryA("ws2_32.dll")`；
  fallback 走 `GetProcAddress("gethostbyname")` 并格式化 IPv4 点分串。`tls13_con_gate`
  **9/9 PASS**。
- **注入题/门禁的 Windows 适配**：
  - `tests/tools/hl_limit_check.py` 小结显式 UTF-8 写出（`deflate_roundtrip` 整行
    乱码转绿）；
  - `tests/cases/agent_tools.bs` 平台分支把 `true` 换成 `exit 0`（cmd 无 true），
    `tests/expected/agent_tools.windows.out` 同步（工具数 18、t8 两行、Windows t9-bash）；
  - `tests/cases/net_ws_pipe.bs` / `net_mqtt_pipe.bs`：Windows 无 fork（`hub_fork=-1`），
    服务端改用 cmd `start /b` 起后台 python；此前分别崩溃/假红；
  - `tests/tls13_con_gate.sh`：MSYS/Git Bash 把 `-subj "/CN=..."` 改写成
    `C:/Program Files/Git/CN=...`，改为 MSYS 下 `//CN=...`（其他平台保持 `/CN=`）；
  - `tests/cases/scene3d.bs` 测试函数 `near` → `near_f`（同 D-35）。
- **`.gitattributes` 钉 `*.json eol=lf`**：`resource/icons.json` 等被 `core.autocrlf=true`
  检出成 CRLF（45363→45364 字节），`gui_icon` 金标红；补规则并把已 CRLF 化的 16 份
  跟踪 JSON 还原为 LF。
- **自举编译器大闭包注解表溢出（C ≡ bscc 差分）**：`bshost` 重建 `bsagent` 失败
  （`too few arguments`）且 `bor_gate` 红 `bor.bsagent`。根因：`semacore.bs` 的
  `SM_ANNCAP=262144` 在 bsagent 闭包写满后**静默丢弃**后续类型标注，codegen 看不到
  实参/返回是 view（`buffer_ensure(b,n)`、`b.header = hub_header_create(...)`、
  `cli_parse((char*)(spec))`）。改：`SM_ANNCAP=1048576`；`codegencore.bs` 的调用实参/
  调用返回/赋值 RHS/类型转换统一 `cg_tya`（标注缺失时回退 `sm_exprtype`）。实测
  `bshost --emit-c` 与 `bscc --emit-c` 的 bsagent 产物 **0 字节差异**；`bor_gate`
  **7/7 PASS**；`bshost_fixed_point` PASS。
- **门禁（Windows 上已实跑通过）**：`name_uniq` `debt_ledger` `utf8_out` `runtime_sync`
  `no_line_continuation` `errors` `parser_diag_gate` `view_layout_gate` `l123_consumers`
  `runtime_unused_gate` `inject_base_sync` `lexer_cross` `parser_cross` `bshost_failmodes`
  `diag_utf8` `diag_bytesync` `xref_ledger` `qr_png_ref` `memory_wired` `doc_index_sync`
  `http2_frames_gate` `gui_hot_reload_gate` `bsclient_pages_gate` `heapguard_gate`
  `crypto_crosssign` `tls13_con_gate` `bslsp_features` `bshost_fixed_point` `bscc_ident`
  `agent_llm_wired_stdio` `agent_reason_frame` `agent_pure_text` `bor_gate`
  `gui_selfplay_gate` `tool_count_sync` `hygiene_scan`；仅 `subtitle_aref_gate` 因缺
  `pysrt/webvtt-py` 红、X11 两道与 `compression_gates` 等重型门未在本轮跑。
- **环境边界**：本机 `TEMP=%TEMP%` 被安全软件拦——不传 `-TempRedirect` 时写 `/tmp`
  （映射 %TEMP%）的案假红（docx 提取/图片/agent 工具等）；`run.ps1` 已有该开关。

### 2026-12-20 缺口补齐（评价轮）

- **T-DOC-05 CSV 余下四格落地**：`L4-domain/codec/document/csv.bs` 新增
  `csv_decode_opts2(opt, data, n, flags)`（旧 `csv_decode` / `csv_decode_opts`
  等值 flags=0，行为不变）：`CSV_FLAG_BOM=1` 剥 UTF-8 BOM、`COMMENT=2` 行首 `#`
  整行注释（引号字段内不生效）、`BLANK=4` 跳过完全空行、`ALIGN=8` 短行补空到
  columns 数（长行不截断）。门禁 `tests/cases/csv_dialect.bs` 75→97 判线全绿；
  `inject_csv.py` 13/13 承重（修 `引号写死 34` 注入命中第一处 bound 分支而非
  parse 分支的老问题）；`inject_csv.py` 读写改显式 UTF-8（Windows CP936 下
  读 UTF-8 源直接 UnicodeDecodeError）；`tests/data/csv_inject_base.bs` 同步。
  余下「按方言注册具名 codec」仍在 gap 表记名（未收）。
- **Windows CI 入口补齐**：`.github/workflows/ci.yml` 新增 `windows-smoke`
  job（MSYS2/MinGW-w64 + setup-python + python3 shim + `mingw32-make deps/bootstrap`
  + `run.ps1 -TempRedirect`；首次上 CI 先 `continue-on-error: true`，等 GitHub 上
  一次全绿日志再转硬性）；Makefile 新增 `test-win` 目标。
- **文档对账**：README §八 改正平台状态（Windows 全量实测读数）、去掉
  「gui_eventq/gui_frame_loop 未落地」与 §12.1 自相矛盾的说法（改为未单独成模块：
  路由在 `gui_app_route/gui_interact`，帧循环在 `gui_app_run()`）、DEBT 条数 25→36；
  `DEBT.md` D-27 补 2026-12-20 进度（① image_url / ④ reasoning_content 代码已落，
  余 ② stream / ③ response_format）、D-36 补 CI job 进展。

### 2026-12-20 LLM 通道 stream / response_format 落地（实测）

DEBT D-27 余下两格（② `stream` / ③ `response_format`）代码落地，门禁与联机门双钉：

- **请求侧**：`LlmRequest` 新增 `stream: U8 @72`（原恒 false）与 `fmt_raw: Ptr @80`
  （RAW JSON 对象文本），`LLM_REQUEST_SIZE` 80→88；配套 `llm_request_set_stream`
  与 `llm_request_set_response_format`（复制调用方原文，空 = 不设该字段）。
  `llm_req_serialize` 仅在两格非默认时才多写字段 ⇒ **默认请求体逐字节不变**。
  `response_format` 走 RAW 注入而非拆字段，与 `parameters`/`tool_calls` 回填同一手法，
  原样嵌入、不被二次转义。
- **响应侧**：新增 `llm_resp_parse_sse(body)`——逐 `data:` 帧解码（容忍一个前导空格、
  CRLF/LF、`data: [DONE]` 收尾），`delta.content` 分片累加、`delta.reasoning_content`
  累长、`delta.tool_calls` 按 `index` 归位（id/name 取首现、arguments 逐段拼接）、
  finish/usage 取末帧，最后**合成一条等价 chat.completion 再交给既有 `llm_resp_parse`**，
  读侧判决仍只有一处（不复制第二套语义）。无 `data:` 或空体自动回落定长解析。
- **门禁**：`tests/cases/agent_llm_min.bs` 新增 t7/t8（默认形状不变 / `stream:true` /
  `response_format` 原样嵌入且未被二次转义 / SSE 合成出 content+tool_calls+usage /
  端点无视 stream 时回落定长解析）与 CRLF 行尾单测；`tests/agent_http_roundtrip.sh`
  新增 h9（mock 回 `text/event-stream`+chunked）⇒ 实测 `PASS=1 FAIL=0` 与
  `OK (10/10)`。**反向注入**：把 `llm_request_set_stream` 改成空实现，金标立刻转红
  （t7 判线 mismatch）后回滚复绿——新判线确实在承重。
- **边界（未做）**：EOF 型 SSE（无 Content-Length 且连接不断）会等满一次交换总时限才收手，
  故流式要求上游用 chunked 或发完即关；逐 token 推给界面需另立回调通道，本层没有，不做半截。

### 2026-12-20 GUI 真窗口实测（Windows · bsclient）

在 Windows 桌面真窗口跑 `bin/bsclient.exe --window --size 1000x700`，用真实鼠标/键盘事件逐步
点测（手风琴六段 / 输入框 / 主题 / 滑块 / 复选框 / 页签 / 会话行 / 发送），修复以下实测缺陷：

- **`agent_channel` 在 Windows 无法拉起 bsagent**（真窗口顶栏永远「连接 agent 中…」）：
  `hub_sys_pipe`/`hub_fork`/`hub_fdopen`/`hub_fd_read` 在 Windows 全为 `-1/0` 桩。新增
  runtime `hub_spawn_io`（Windows：`CreatePipe` + 可继承句柄 `CreateProcessA` +
  `_open_osfhandle` 转 CRT fd + PID→HANDLE 表；POSIX：`pipe+fork+dup2+execvp`），并补齐
  `hub_waitpid`/`hub_kill`/`hub_pipe_ready`/`hub_fd_read`/`hub_fdopen`/`hub_fd_set_nonblock`
  的 Windows 分支；`agent_channel.bs:agent_spawn` 统一走它。实测 `已拉起 bsagent pid=…`、
  `会话已建立 sid=s1`、`发送 prompt rc=3`（无模型配置时 agent 回 method failed，客户端记账）
  真窗口链路跑通。
- **空输入框/多行输入框整件隐形**：`gui_input_line_draw` / `gui_input_multi_draw` 在树文本
  缺席（`gui_input_src` 回 0）时直接 `return GUI_ERR_OK` —— 字段脸与 placeholder 都不画，
  账号页「用户名/密码」、模型页「端点 URL」、聊天输入框全部不可见。改为空串继续走字段脸 +
  占位提示（无 placeholder 的空件保持旧契约，`gui_render_headless` 1622/1623 不变）。
- **点击被隐藏子树吞掉**：`gui_widget.bs:widget_hit_deep` 只靠叶子 hit 判 `visible`，却先
  递归进不可见子树；折叠段隐藏的 `sb.acct.user` 等仍留在树里，真窗口点「模型」标题被吞成
  `点击 sb.acct.user`。改为入口先判自身 `visible==0` 直接回 0。
- **手风琴默认展开账户**：`hub_getenv` 未设置时回空串而非 NULL，`bc_accordion_init`
  只判 `ov != 0`，空串经 `bc_parse_int` 得 0 → 默认展开第 0 段，违反「六段全收」契约。
  改为 `ov != 0 && hub_strlen(ov) > 0`；无头/真窗口默认现在六段全收。
- **会话行点击不回填输入框**：`gi_event_scroll` 对非滚动条的 DEV_UP 回 0，`gui_app_route`
  不调应用处理器；列表行（label/table 格子）点击永远到不了 `bc_on_event`。改为列表消化
  非滚动条抬手（返回 1，上层拿 hit 的 id）。真窗口实测「第二轮 · SVG 平滑」回填输入框；
  `gui_interact_graded` 金标 routed 62→64 同步。
- **实测复核（真窗口）**：六段全收 → 点设置展开/点高级切换文案/复选框勾选消失/滑块移动；
  账户输入 `alice` 可键入、登录切到对话；会话行回填；发送清空输入框并收到 agent 失败回执
  日志。`gui_selfplay_gate` / `bsclient_pages_gate` / `gui_hot_reload_gate` 复跑 PASS；
  `run.ps1 gui_` 19 PASS（含 `gui_render_headless` 在按占位口径收窄后 PASS）。
- **`hub_getenv` 空串口径审计（同族缺口补齐）**：runtime `hub_getenv` 未设置回**空串**而非
  NULL，只判 `ptr != 0` 会把「未设置」当「已设置」——本轮修掉三处：`bs_agent.bs` 的
  `BSAGENT_AUTH`（空串会经 `llm_wire_build` 发出空 `Authorization:` 头）、`gui_demo_tabs.bs`
  的 `BS_GUI_TIMING`（分段计时探针默认恒开，违背「默认静默」）、`bsclient.bs` 的 `BS_SLOW_MS`
  补 `hub_strlen>0` 守卫；`hub_process.bs:proc_env_get` 按契约把未设置/空值统一回 NULL；
  `bscc_runtime.h` 的 `hub_getenv` 加口径注释。`gui_backend.bs` 删掉重复的 IME
  `when t == 11 || t == 12` 死块。
- **新增回归案 `tests/cases/gui_bsclient_hit.bs`**（6 判线）：钉住 `widget_hit_deep` 不进
  不可见子树、`proc_env_get` 未设置回 NULL 两格（Windows `run.ps1 =gui_bsclient_hit` PASS）。

### 2026-12-20 D-20 libtcc 报错即崩：Windows 实测复现 + 子进程隔离

`bscc` 在 Windows 上编译失败时不是干净报错而是 SIGSEGV（rc=139），把 tcc 的真错误
埋在崩溃后面。此前只在 Linux 验过（不崩），Windows 触发路径一直挂账未复验；本次
本机 MSYS/MinGW gcc 13.1 构建后**当场复现**并修掉。

- **证据**：`tests/compiler_robustness.sh` 第 7 条修复前 rc=139；最小探针 + gdb 回溯
  定死在 `tcc/libtcc.dll` 内 `tcc_error → _setjmpex → RtlRaiseStatus` —— 是
  **libtcc 0.9.27 自己在报错路径上崩**，内存串与文件两种调用同崩、静态归档同崩。
  MinGW GCC 13 不支持 `__try/__except`，进程内拦不住 ⇒ 只能**子进程隔离**。
- **修法**（`bootcompiler/compiler.c`）：新增 `compile_via_tcc_child()` 与隐藏档
  `--tcc-child-c <c文件> <out>`；Windows 下 `compile_c_to_exe` 一律走子进程，
  父进程只收退出码——崩溃码（≥128 / 高位）额外印「libtcc 在编译失败路径上崩溃
  （已知缺陷 D-20）；上面 tcc 的原文才是真错误」。临时 C 另经新函数
  `create_temp_at()` 落到**输出文件所在目录**，绕开本机杀软对原生进程写 `%TEMP%`
  的 EACCES=13（§320）；门禁侧同步把 TEMP/TMP 指向仓库 `.temp/` 并用
  `cygpath -w` 导出给原生子进程。
- **读数**：坏档 `--run` 现在 **rc=1**，stderr 出 `<string>:8: error: identifier expected`
  与崩溃码 `3221225477`；好档 `-o`/`--run` 正常。`bash tests/compiler_robustness.sh`
  ⇒ **PASS=7 FAIL=0 SKIP=1**。反向注入证判线承重：关掉隔离重跑同一坏档，
  当场 **rc=139**。`make bootstrap` 六件经子进程路径重建成功，
  `gui_real_click_gate` / `bsclient_pages_gate` / `run.ps1 =gui_` 复绿。

### 2026-12-20 D-37 bsclient 真窗口自动门禁（Windows 臂落地，实测）

把上一节的「人工点测」变成可复跑的门禁。核心难点是**点击坐标不能写死像素**：手风琴切换
即时置子件 `visible`、布局盒却要等下一遍 repaint 才更新，处理中的 dump 还是旧盒。

- **产品侧量具（env 门控、默认静默）**：`L6-app/gui/bsclient.bs` 新增 `BS_GUI_BOXES`——
  开启后每份「按帧 dump」打印 `box <node_id> x y w h`（`visible` 且非容器节点），
  折叠段读 impl@0 的展开位决定子件是否计入；`bc_on_event` 顶部与 `bc_run_window` 首帧也各打一份。
  两处输出都补 `hub_fflush(hub_stderr())`——C 运行库 stderr 重定向到文件是**块缓冲**，
  进程存活时日志根本落不了盘（这是探测期「结构盒全缺席」的真因）。逐帧触发用
  `gui_app_presents()` 计数变化（`gui_app_frames()` 实测恒 1，不能用）。
- **驱动**：`tests/tools/gui_win_drive.py`（ctypes `user32`）——`find/info/origin/click/key/type/
  diffcrop/shot`；click 发 `WM_LBUTTONDOWN(MK_LBUTTON)`+`UP`，type 逐字 `WM_CHAR`；
  `diffcrop` 用 `GetWindowRect`+`ClientToScreen` 现算客户区原点在图像里的像素位再裁剪比对。
- **门禁**：`tests/gui_real_click_gate.sh`（已进 `tests/all_gates.sh`，上限 240 秒）启动
  `bin/bsclient --window --size 1000x700`，经真 WNDPROC→route 链断言六件事：
  ①结构盒 ct.in/ct.send + 六个折叠头齐现；②逆序循环点开六段、各自子件盒出现
  （chat 锚放宽为宽>0）；③点用户框键入 `alice` 前后同盒 `diffcrop` >20；④建议「发送」
  出 `发送 prompt rc=`；⑤先展开 chat 再点会话行、输入盒 `diffcrop` >20；⑥`WM_CLOSE`
  收口 `窗口退出 rc=0`。**内置对照臂**：往首份 dump 塞一个残值盒，同一判据必须判红。
- **实测读数**（2026-12-20 本机 Windows）：`hwnd=16647136`、首份 dump **45 行**、
  结构盒 `ct.in=330 516 646 96 ct.send=880 652 96 40`、初始 dump 无收起子件残留、
  六段折叠逐一出盒（如 `sb.chat.r1=8 80 300 26`）、对照臂判红、`alice diffcrop=193`、
  `bsclient: 发送 prompt rc=3`、会话行回填 `diffcrop=754`、
  `窗口退出 rc=0 帧=1 present=21 事件=28` ⇒ `RESULT: PASS`。
  回归：`bsclient_pages_gate`（四主题×三尺寸 + 负臂）与 `run.ps1 =gui_bsclient_hit`
  均 PASS。
- **平台边界（诚实挂账）**：本臂只覆盖 Win32。D-37 判据要求的 Linux Xvfb(xdotool) 对照
  **未落**（CI 未装 xdotool、本机无 DISPLAY，无法验证）；非 Windows 上该门直接 FAIL
  并明说「Linux/Xvfb 臂未落」，不 SKIP。像素快照以「同一控件盒前后裁剪 diffcrop」替代
  整图金标（更抗主题/时序噪声）。

### 测试与门禁

- **X11 两道按平台显式 SKIP**（2026-12-20，D-36 半边）：`gui_x11_clip_gate.sh` / `gui_x11_key_gate.sh`
  顶部加平台边界——非 Linux 且既无 `DISPLAY` 又无 `xvfb-run` 时印明原因并回 `RESULT: SKIP`（exit 0），
  不再静默照跑（无 X 服务必然红在连接处，读起来像实现坏了）。本机 `uname=MINGW64_NT-10.0-19045`
  实测两道均 SKIP；Linux 侧行为一字未改。聚合器把 SKIP 单记一档「今天没看这一格」。
- 一键门禁 **42 道**（2026-12-20 D-37 起，此前 41）：`bash tests/all_gates.sh`（每道自判 `RESULT: PASS/FAIL`，
  道数以 `GATES` 数组现算；头部清单与数组由脚本自带自检核对）
- 全量回归 `bash tests/run.sh`：金标逐字节比对 + 收尾 `SCOPE=` 守恒行
  （`PASS + FAIL + SKIPPED` 必须等于发现总数）
- 反向注入体系：42 支 `tests/tools/inject_*.py`（另有 16 支 `tests/mutate_*.py`）。每支跑前强制
  「基线件 ≡ 被测源」逐字节相同，且基线必须全绿；每条注入登记
  「承重 / 声明缺口 / 崩溃」三档红集
- **还原写回自检（2026-11-01）**：所有注入工具的还原写回都带**字节级**读回比对
  （不是文本比对 —— 文本读回会把 `\r\n` 规范化成 `\n`，恰好漏掉行尾污染这一
  事故类型）。`:finally` / `atexit` / 信号处理三条兜底路径上的 `_restore()` 一并覆盖
- `tests/inject_restore_gate.py`（2026-11-01）：真跑四支代表性注入工具（各覆盖
  一种写回形态），并在**前后各审计一次**「源件 ≡ 基线」—— 事后那次不依赖工具自证
- 注入基线同步：`tests/inject_base_sync.sh`，2026-12-11 实测 **150 对 diff=0**

### 构建与 CI

- `make`（C 引导编译器）/ `make bootstrap`（六个 BS 交付物）/ `make test`
  （= 一键门禁）/ `make dist`（按版本号打包）
- GitHub Actions：`build-and-smoke`（硬性）+ `gates`（`all_gates`，在 CI 上看到一次
  整集全绿的落盘日志之前保留 `continue-on-error`）

### 许可

- 主项目：MIT（`LICENSE`）
- 内嵌 TCC 运行时：LGPL-2.1（`tcc/COPYING` 全文与 `tcc/THIRD_PARTY_LICENSES.md`，
  其中写明**源码获取途径** —— 分发时这是义务，不是可选项）

> AI生成

### 2026-12-20 bsclient `--user` 档案填充修复 + 第 43/44 道门禁（实测）

**缺陷**：`bin/bsclient --user <uid>` 时账户 / 模型 / 会话 / 记忆四块**完全不上屏**，
面板上永远是页面自带的示例文案。根因在 `L6-app/gui/bsclient.bs` 的 `bc_user_fill`：
它按**页下标**分派到 `lg.* / ss.* / md.* / mm.*` 这些只存在于 `pages/archive/*.json`
的控件 id，而客户端实际只加载 `pages/app.json`（`page=app.main`，id 全是 `sb.*` / `work.*`）
⇒ 填的节点一个都不存在，而日志照样印「已填充 1 页用户数据」（统计的是**重新编码写回的页数**，
不是真正改动的节点数 —— 这个计数口径本身也是误导）。

**修法**：
- 新增 `bc_page_ident`（读帧根 map 的 `page` 文本）并按**页名**分派（`bc_fill_page`）；
- 新增 `bc_put_txt`：`sb.acct.user` / `sb.model.ep` 这两个输入框在帧里**没有 `v` 键**，
  用 `ir_text + ir_pair + ir_append_child` 补键后再写；
- 顺带修**真假混排**：用户会话 / 记忆不足 4 / 2 条时，余下的行原本留着页面示例文案
  （「第二轮 · SVG 平滑」），现在按实际条数**清空**；
- `--dump` 增加不截断的 `--dump-full`（原版只打前 8192 字节，人看够用、机器判据没法解析），
  且 dump 不再挂在「有没有 `--user`」下面 —— 不带 `--user` 的对照臂也要能读数。

**新增门禁 `tests/bsclient_user_fill_gate.sh`（第 43 道）**：整帧 JSON 按控件 id 取 `v` 值。
正臂 demo / default 各验 5 个字段；不足行必须为空；对照臂（不带 `--user`）必须是页面原文案；
灵敏度臂两份帧必须不同且互不含对方模型名；负臂（未知用户）必须照常渲染且不泄漏任何真实用户数据。
裁判 `python3` 不在场即红。实测 `RESULT: PASS`（7.0 秒），`bsclient_pages_gate` 复绿。

**CI 入口漂移修复 + 第 44 道 `tests/ci_entry_sync.sh`**：
- `.github/workflows/ci.yml` **此前从不调用 `tests/ci.sh`** —— ci.sh 头注写着「判定逻辑收在一处，
  yml 只负责调它」，而三个 job 各自重写一套命令；ci.sh 里的依赖预检 / 入仓卫生 / 工具数 /
  欠账账本 / 引导器健壮性在 CI 上从未跑过。现 `gates` job 改为 `bash tests/ci.sh --gates`
  （该 job 本就 `continue-on-error`，不会把必须绿的 `build-and-smoke` 带红）；
- ci.sh 的产物自检写死「五个二进制」，而 `make bootstrap` 交付**六件** —— `bsagentgui` 与
  `bsclient`（正是本节修的那个交付件）没人验。现清单从 Makefile 的 `bootstrap:` 行**现算**；
- ci.sh 头注写死「全部 42 道门禁」，加门后即成错句 —— 改为「道数以 GATES 数组现算」；
- 新门禁三条判据均做过反向注入：只删 yml 的 run 行（留注释与 step 标题）时，第一版判据
  （`grep tests/ci.sh`）**照样绿** —— 已收紧为「必须有一条 run 行真的执行 tests/ci.sh」。
  实测 `RESULT: PASS`（0.35 秒）。

一键门禁自此 **44 道**（`tests/all_gates.sh`，道数以 `GATES` 数组现算）。

### 2026-12-20 — 文生图模型通道（`image` 工具）+ 动效 GIF 导出

**新增 `image` 工具（第 19 件）**，补上此前「文生图只有 SVG/PNG 渲染、没有模型通道」那一格：

- `L6-app/agent/media/image_gen.bs`（新增，纯函数半边）：`img_req_serialize`（`response_format`
  恒 `b64_json`；缺省 `size=1024x1024`、`n=1`）、`img_resp_parse`（b64_json / url / 各种坏形状
  各说各的，端点 `error.message` 原文带上）、`img_decode_b64`。
- `L6-app/agent/tools/tool_image.bs`（新增）：端点配置全走环境变量
  （`BSAGENT_IMAGE_HOST/_PORT/_PATH/_KEY/_MODEL/_TLS`），缺哪一项就说缺哪一项；
  **密钥永不进任何返回文本或日志**；出参路径先过路径围栏再发请求；
  b64 分支落盘回「路径 + 字节数」，**端点只回 url 时如实回地址、不下载**（不假装支持）。
- 离线用例 `tests/cases/agent_image_gen.bs`（33 判线，覆盖转义、JSON 往返、11 种响应形状、
  PNG 魔数、非法 base64）；端到端门禁 `tests/agent_image_roundtrip.sh`（**第 45 道**）：
  本地 mock 往返，验请求体形状、b64 落出真 PNG（69 字节）、url 分支不落盘、端点 error 原文、
  缺 prompt/out 当场 schema 错、密钥进得了线但进不了输出。实测 `RESULT: PASS`。
- 工具数 18 → 19：`tests/cases/ckb_tools.bs` 与两份 `agent_tools` 金标同步，`tool_count_sync` 复绿。

**`anim` 工具补 GIF 导出**：`out` 后缀定编码器（`.apng`/`.png` → APNG，`.gif` → GIF），
**未知后缀当场拒绝**（不猜编码器）；`agent_anim` 判线 5 → 9（Pillow 核验 `gif frames=2`、`apng frames=2 RGBA`）。

一键门禁自此 **45 道**（`tests/all_gates.sh`，道数以 `GATES` 数组现算）。
**未验**：真实图片端点的 live 往返（需外部服务与密钥，仓内不落）。

### 2026-12-20（补记）— 工具数漂移的第二课：量具要对它要抓的形状都看得见

上面那一节把工具数 18 改 19 时，**五个用例的硬编码断言没有同步**（`agent_bench` /
`agent_cancel` / `agent_plan` / `agent_sched` 的 `agent_tool_count() == 18`，以及
`tc_tool_mail` 的 `chk(n == 18, 1)`），全量回归当场红 7 案。两件事一并修：

- **系统提示词骨架 `PB_SKEL_2` 补宣告 `image`**（`prompt_tool_align` 抓的就是
  「注册了但骨架没宣告 = 模型看不见这件工具」）；骨架变长 ⇒ `prompt_build` 里
  `t3.bytes`（3200→3345）与 `t14.floor-pinned`（2912→3057）**连着原因一起改**，
  两份金标同步。`agent_loop_min` 首行 `tools=18`→`19`。
- **`tests/tool_count_sync.sh` 此前只认一种写法**（`tool_registry_init(), <数>`），
  对 `agent_tool_count() == <数>` 与「变量接 init 返回值再比」**完全失明** ——
  也就是说，§346 那一族漂移它只防住了三分之一。现三类写法都算断言点，
  **任一类为零即判红**（不许靠另一类凑数读成绿）；反向注入逐类验过会红。
  实测 `实际=19 断言点=6（init 1 + count 4 + 变量 1）不符=0`。

教训与 §207 的 `[a-z_]` 漏数字同源：**量具的静默通过比量具的报错更危险**。

**全量回归读数（2026-12-20 本轮）**：`tests/run.ps1 -TempRedirect`
`SCOPE=398`（比上一轮 397 多 1 = 新增 `agent_image_gen`）、`SKIPPED=44`。
两遍的差别如实记在这里：
- 第一遍（工具数 18→19 刚改完）`PASS=347 FAIL=7` —— 工具数字面量 5 处 + `prompt_tool_align` + `tc_tool_mail`；
- 第二遍（修完上面 7 案后）`PASS=353 FAIL=1` —— 只剩 `agent_host` 的 `t29.row-is-render`
  （提示词字节数 3360→3505，随骨架变长）；该金标修完后**单案复跑 PASS**，
  第三遍整集复跑（修完该金标之后）：**`PASS=354 FAIL=0 SKIPPED=44 SCOPE=398`**。

### 2026-12-22 — hub_sdf 几何内核补全：新变换、文档与门禁（实测）

`L4-domain/media/hub_sdf.bs` 原先只有一支提交、无门禁、无文档。本轮按「完整 SDF 内核」
的九项要求收口：

- **变换补两种**：`SDF_MIRROR`（任意平面镜像，等距、距值精确）与 `SDF_SCALE3`
  （三轴独立缩放，距值按 `min(|s|)` 乘回成保守下界）。各配 `sdf_world_*` /
  `sdf_world_model_*` 包装，可与平移/旋转/等比缩放任意嵌套组合成 n 层树。
- **文档**：新增 `docs/hub_sdf.md`（数据模型、节点布局、API 分组、序列化格式、
  回退语义、边界条件、完整示例），README「深入阅读」表加一行。
- **门禁**：新增 `tests/cases/sdf.bs` → `tests/expected/sdf.out`，**102 条判据**（第二轮扩到 464 条）
  覆盖九项：场景/材质/模型/构造树、五种变换、正交/透视/BVH 投影、渲染、
  转网格与 OBJ/STL 导出、序列化往返、复制/导入/压缩、checkpoint/undo/redo/rollback。
  `bash tests/run.sh =sdf` 实测 `PASS=1 FAIL=0`；`--no-arena`（真实 malloc/free）同样全绿。
- **顺带修掉的实缺陷**：
  - `sdf_render` 在采样内层循环 `ptr_free(rd)`，下一像素继续写已释放内存（悬空写 + 重复释放）；
  - `sdf_render_bvh` 每个样本分配 `rd` 却不释放；
  - `sdf_material_remove` 删除后材质整体前移，但节点里的材质下标没有重映射；
  - `sdf_world_prune` 后模型表里的根下标全部失效（现在保留所有模型树并重映射根）；
  - 带节点身份的求值按 64 层 scratch 递归却允许 256 层深度（越界写）；现在每层 16 B、
    按 `SDF_MAX_DEPTH + 1` 层分配；
  - 负缩放的包围盒 min/max 未交换；组合节点遇到无效子节点时包围盒读数未定义。

### 2026-12-22（第二轮）— hub_sdf 向工业级推进 M1–M4（实测）

- **M1 地基**：BVH 遍历改为零堆分配（`HubSdfRange` 按值返回，删除每节点 `ptr_calloc`）；
  相机基向量逐像素复用（`sdf_camera_ray_basis`）；图元构造参数防护（负半径、零缩放、
  盒圆角大于半长、零椭球轴一律拒绝）；新增**随机树属性测试**：非 NaN、1-Lipschitz、
  包围盒必须包住内部点、序列化往返。
- **M2 表达力**：新增 `SDF_SMOOTH_SUBTRACT` / `SDF_SMOOTH_INTERSECT` / `SDF_XOR` /
  `SDF_OFFSET` / `SDF_SHELL` / `SDF_REPEAT` / `SDF_EXTRUDE` / `SDF_REVOLVE` 与
  2D 图元 `SDF_CIRCLE2` / `SDF_BOX2`；2D 轮廓可挤出成柱体、绕 Y 轴转成旋转体。
- **M3 网格化**：`sdf_to_mesh` 改为 8³ 分块窄带（块中心距离 > 半对角即整块跳过，
  远处块只花一次求值），`res` 上限 64 → 256；新增 `sdf_mesh_check`（顶点/三角形/
  退化三角形/边界边/非流形边）；每三角形法线的堆分配改为按值向量；焊接哈希改 I64。
- **M4 场景工程**：模型表项 12 → 64 字节，新增模型名字（`sdf_world_model_name` /
  `sdf_world_set_model_name`）；blob 升到 v2，读侧仍接受 v1 并在读入时迁移；
  新增射线拾取 `sdf_world_pick` 与最近点 `sdf_world_closest`；`begin/commit/rollback`
  支持嵌套（深度存在 `reserved4`，随快照回退）。
- **门禁读数**：`tests/cases/sdf.bs` 判据 102 → **464**，`bash tests/run.sh =sdf`
  `PASS=1 FAIL=0`；`bin/bscc --no-arena` 与 `bin/bscc-asan --no-arena` 全绿；
  `bash tests/scan.sh L4-domain` `files=229 clean=229 total_errors=0`。

### 2026-12-22（第三轮）— hub_sdf：对偶网格化 + 性能基准（实测）

- **新出口 `sdf_to_mesh_dual`**（surface nets / 对偶轮廓）：每个表面单元一个顶点
  （12 条边交点均值再投影到表面），每条符号变化边一个四边形；单元→顶点用开放寻址哈希，
  输出天然共享索引、水密。同一 `res` 下三角形约为 marching tetrahedra 的 1/3。
- **BVH 包围盒 F32 外扩**：模型/节点 BVH 的 AABB 写入 F32 前按 1e-5 相对量外扩，
  避免舍入把盒子收得比表面还紧。门禁新增 BVH 与直接追踪的逐射线一致性判据。
- **性能基准（非门禁）**：`tests/bench/sdf_bench.bs` + `tests/sdf_bench.sh`，
  固定工作量计时。本机一次读数（不作为判据）：`eval_1M` 517 ms、`trace_40k` 467 ms、
  `trace_bvh_40k` 235 ms、`mesh_mtet_128` 7088 ms / 544180 三角形、
  `mesh_dual_128` 2997 ms / 163048 三角形。步数给足时 BVH 与直接追踪命中数一致。
- **门禁读数**：`tests/cases/sdf.bs` 判据 **475**，`bash tests/run.sh =sdf`
  `PASS=1 FAIL=0`；`bin/bscc-asan --no-arena` 全绿；`bash tests/scan.sh L4-domain`
  `files=229 clean=229 total_errors=0`。

### 2026-12-22（第四轮）— hub_sdf：仿射矩阵、网格材质与 PLY（实测）

- **`SDF_MATRIX` 一般仿射变换**：节点存 3×4 逆矩阵（12 个 F64 槽），求值时把点变到子空间，
  距离乘保守因子 `1/||A⁻¹||_F`（因子存 `reserved` U16）；支持剪切、镜像、任意朝向。
  奇异矩阵在构造时拒绝。配套 `sdf_world_matrix`。
- **网格材质属性**：`sdf_mesh_colorize` 按最近图元的材质给 HubMesh 顶点写 RGBA；
  **PLY 导出**：`sdf_mesh_to_ply`（顶点位置 + 可选颜色）与场景级 `sdf_to_ply`。
- **修掉一个真缺陷**：`__sdf_rot_bounds`（以及镜像/矩阵包围盒）取 8 个角点时把包围盒
  分量索引读错了（x 读到 miny、y 读到 maxx、z 读到 maxy/maxz），旋转后的 AABB 一直是错的；
  现有门禁只查过对称图形，没暴露。现已按 `minx/miny/minz/maxx/maxy/maxz` 正确取点，
  并加了「盒 (1,2,3) 绕 Z 转 90° → x∈[-2,2] y∈[-1,1] z∈[-3,3]」的逐分量判据。
- **门禁读数**：`tests/cases/sdf.bs` 判据 **499**，`bash tests/run.sh =sdf`
  `PASS=1 FAIL=0`；ASan/无 arena 全绿；`bash tests/scan.sh L4-domain`
  `files=229 clean=229 total_errors=0`。

### 2026-12-22（第五轮）— hub_sdf：坏树防护与 BVH 拾取（实测）

- **深度上限落到求值/包围盒**：`sdf_eval` / `sdf_bounds` 拆出内部带 `depth` 的
  `__sdf_eval_d` / `__sdf_bounds_d`（公共签名不变），超过 `SDF_MAX_DEPTH` 时分别返回
  `SDF_FAR` / -1，不再可能把栈打爆。
- **成环防护**：`sdf_tree_set_children` 检查目标子树，成环返回 -2 且不写入；
  `sdf_world_load` 对根与每个模型根跑一遍树校验，带环/越界子引用的 blob 整份拒绝。
- **BVH 拾取**：新增 `sdf_world_pick_bvh`（模型 BVH 加速，out = t/模型/场景节点）。
- **门禁读数**：`tests/cases/sdf.bs` 判据 **509**，`bash tests/run.sh =sdf`
  `PASS=1 FAIL=0`；ASan/无 arena 全绿；`bash tests/scan.sh L4-domain`
  `files=229 clean=229 total_errors=0`。

### 2026-12-22（第六轮）— hub_sdf：GLB 导出（实测）

- **GLB（glTF 2.0 二进制）导出**：`sdf_mesh_to_glb` 写 `POSITION`（F32 VEC3，带 min/max）、
  `COLOR_0`（U8 VEC4 normalized）与 U32 索引；JSON 块按 glTF 规范用空格补齐、BIN 块零补齐，
  原子替换落盘。场景级入口 `sdf_to_glb` 先焊接+上色再导出。
- **往返验证**：门禁用仓自己的 `gltf_decode` 读回导出的 GLB，逐项比对顶点数与三角形数
  必须与源网格相等（不是「大于 0」）。
- **门禁读数**：`tests/cases/sdf.bs` 判据 **516**，`bash tests/run.sh =sdf`
  `PASS=1 FAIL=0`。

### 2026-12-22（第七轮）— hub_sdf：材质覆盖与三个新图元（实测）

- **子树材质覆盖** `SDF_MATERIAL`：几何完全透传，带节点身份的求值把命中身份换成覆盖节点，
  着色/网格上色因此统一取覆盖材质；配套 `sdf_material_override`、
  `sdf_world_material_override`、`sdf_world_model_set_material` / `sdf_world_model_material`。
- **新图元**：圆台 `SDF_CONE`（底/顶半径 + 半高）、六棱柱 `SDF_HEX_PRISM`（边心距 + 半高）、
  链环 `SDF_LINK`（直线段半长 + 主半径 + 管半径），各配求值/包围盒/打印/世界包装，
  并加入随机树属性测试的图元池。
- **门禁读数**：`tests/cases/sdf.bs` 判据 **527**，`bash tests/run.sh =sdf`
  `PASS=1 FAIL=0`。

### 2026-12-22（第八轮）— hub_sdf：实例化、2D 图元、法线属性（实测）

- **模型实例化** `sdf_world_model_instance`：新模型条目与源模型共享同一棵子树（不复制节点），
  之后两个模型可各自套变换；配套判据验证「节点数不变、根相同、变换后根分离」。
- **三个 2D 图元**：线段 `SDF_SEG2`、正多边形 `SDF_NGON2`、圆环 `SDF_RING2`，
  都可配合 `SDF_EXTRUDE` / `SDF_REVOLVE` 变成 3D；已加入随机树属性测试的图元池。
- **法线属性导出**：`sdf_mesh_to_ply` 与 `sdf_mesh_to_glb` 接受逐顶点法线切片，
  PLY 写 `nx/ny/nz`、GLB 写 `NORMAL` accessor；场景级 `sdf_to_ply` / `sdf_to_glb` 自动计算。
- **门禁读数**：`tests/cases/sdf.bs` 判据 **544**，`bash tests/run.sh =sdf`
  `PASS=1 FAIL=0`。

### 2026-12-22（第九轮）— hub_sdf：旋转节点 sin/cos 预计算（实测）

- `SDF_ROTATE` 构造时把逆旋转的六个 sin/cos 存进节点的空闲 F64 槽
  （`p0..p3` / `k` / `104`），求值只做乘加，不再每步调三角函数。
  旧 blob 的缓存全 0，求值时自动回退到按角度现算，**blob 格式不变**。
- **基准读数**（同一场景、含一个旋转节点，本机一次读数）：
  `eval_1M` 772→668 ms、`trace_40k` 618→555 ms、`trace_bvh_40k` 377→352 ms。
- **门禁读数**：`tests/cases/sdf.bs` 判据 **544**，`bash tests/run.sh =sdf`
  `PASS=1 FAIL=0`。

### 2026-12-22（第十轮）— hub_sdf：材质高光与 SVG 矢量输出（实测）

- **材质参与着色**：`__sdf_shade` 接收视线方向；`rough` 决定高光指数（8..128），
  `metal` 决定 F0（0.04..1.0）与高光染色；六处渲染/投影调用同步传入单位视线。
  门禁新增「同场景只改粗糙度，渲染结果必须逐像素不同」的判据。
- **SVG 矢量轮廓**：`sdf_project_svg`（正交）与 `sdf_project_persp_svg`（透视）先把剪影
  渲进掩码，再用 marching squares 输出路径（含鞍点消歧），原子写盘。
- **门禁读数**：`tests/cases/sdf.bs` 判据 **554**，`bash tests/run.sh =sdf`
  `PASS=1 FAIL=0`。

### 2026-12-22（第十一轮）— hub_sdf：剖切面渲染/投影（实测）

- **`SDF_CLIP` 剖切节点**：`max(child, n·x - d)`，保留平面一侧；求值时几何与平面求交，
  截面自动被封成平面（着色取最近图元的材质）。配套 `sdf_clip` / `sdf_world_clip`。
- **剖切渲染/投影**：`sdf_render_section`、`sdf_render_bvh_section`、
  `sdf_project_section`、`sdf_project_persp_section` 临时换根、完成后还原。
- **门禁读数**：`tests/cases/sdf.bs` 判据 **562**，`bash tests/run.sh =sdf`
  `PASS=1 FAIL=0`。

### 2026-12-22（第十二轮）— hub_sdf：模型层级与层（实测）

- **模型表升级**：64 字节项内 `name` 缩到 40 字节，新增 `parent@52`、`layer@56`。
  新增 `sdf_world_add_group`（空组）、`sdf_world_model_parent` / `set_model_parent`
  （成环返回 -2）、`sdf_world_model_layer` / `set_model_layer`、
  `sdf_world_model_effective_visible`（祖先隐藏则后代隐藏）。
- **构建与包围盒**：`sdf_world_build` / `model_bounds` 改用有效可见性；模型签名含 parent。
- **删除模型**：`sdf_world_remove_model` 同步重映射父引用（被删的子变根、后续前移）。
- **格式迁移**：blob 升到 v3；读侧接受 v1/v2/v3。v2 项迁移为 `parent=-1 / layer=0`，
  v1 仍按 12 字节项展开。
- **门禁读数**：`tests/cases/sdf.bs` 判据 **582**，`bash tests/run.sh =sdf`
  `PASS=1 FAIL=0`。

### 2026-12-22（第十三轮）— hub_sdf：历史随场景持久化（实测）

- **blob v4**：在模型表之后追加 `hd/rd` 与全部撤销/重做快照（每个快照 = 计数 + 224B 状态 +
  三张表）。`sdf_world_save` / `sdf_world_load` 完整往返历史；v1/v2/v3 仍可读（无历史段）。
- **快照校验**：`undo`/`redo` 恢复前校验快照的根、模型根与构造树，坏快照被丢弃并返回 -1。
- **模型表 v4 读取修正**：v4 与 v3 共用 64 字节模型项，读入分支改为 `ver >= 3`。
- **门禁读数**：`tests/cases/sdf.bs` 判据 **593**，`bash tests/run.sh =sdf`
  `PASS=1 FAIL=0`。

### 2026-12-22（第十四轮）— hub_sdf：软阴影与质量属性（实测）

- **软阴影**：`__sdf_shadow` 从硬 0/1 改成沿光线累积最小可见度（半影），步长自适应。
- **质量属性**：`sdf_mesh_mass` 由封闭网格算 `[体积, 质心, 表面积]`；`sdf_world_mass`
  对偶网格化后调用。单位球 `res=32` 实测体积落在 (3.8, 4.5)、质心≈原点、表面积落在
  (11, 14)（理论 4π/3、0、4π）。
- **场景包围盒**：`sdf_world_bounds` 取所有有效可见模型包围盒的并集（1 有界 / 0 空或无界）。
- **门禁读数**：`tests/cases/sdf.bs` 判据 **600**，`bash tests/run.sh =sdf`
  `PASS=1 FAIL=0`。

### 2026-12-22（第十五轮）— hub_sdf：blob 模糊门禁（实测）

- 新增 `tests/cases/sdf_fuzz.bs`：造一个带历史栈的合法 v4 blob，做固定种子的
  确定性变异（1–8 处翻字节、四分之一概率截断）200 次 + 50 份纯随机输入，
  逐个 `sdf_world_load`；接受或拒绝都行，**不得崩溃**。被接受的世界再跑
  `model_count` / `world_bounds` / `world_validate` 后释放。
- 读数（金标）：`ok accepts=130 rejects=120`。
- `bash tests/run.sh =sdf_fuzz` `PASS=1 FAIL=0`；`bin/bscc-asan --no-arena` 跑同一件
  无 Sanitizer 报告。

### 2026-12-22（第十六轮）— hub_sdf：HubGPath 描边成 SDF（实测）

- 新增 `sdf_world_add_path2`：遍历 `HubGPath` 的 MOVE/LINE/CLOSE 节点（8.8 固定点，
  /256 后乘 scale），每段生成 `SDF_SEG2` 胶囊并做并集；配合挤出/旋转体即可把矢量路径
  变成 3D。空路径返回 -1。
- 判据：闭合三角形路径在边上的点为 -半宽、边外沿为 0；挤出后 z=半高处仍为 0。
- **门禁读数**：`tests/cases/sdf.bs` 判据 **604**，`bash tests/run.sh =sdf`
  `PASS=1 FAIL=0`。

### 2026-12-22（第十七轮）— hub_sdf：金属环境反射与三棱柱（实测）

- **金属环境反射**：`__sdf_shade` 由视线关于法线反射后采样环境天光
  （地平线灰 → 天顶蓝 + 太阳光斑），按 `metal` 与 Fresnel 混合；非金属路径不变。
  门禁新增「同场景只改金属度，渲染结果必须逐像素不同」的判据。
- **新图元** `SDF_TRI_PRISM` 三棱柱（沿 Y，三角形参数 + 半高），配求值/包围盒/打印/
  世界包装；判据取三条棱上的零点。
- **门禁读数**：`tests/cases/sdf.bs` 判据 **609**，`bash tests/run.sh =sdf`
  `PASS=1 FAIL=0`。

### 2026-12-22（第十八轮）— hub_sdf：自动取景与更多交换格式（实测）

- **自动取景** `sdf_world_focus`：按场景包围盒与相机当前朝向/视场角，只改位置与注视点。
- **自动投影范围** `sdf_project_auto`：由包围盒对角长推出正交视野半径。
- **模型查找**：`sdf_world_model_find_tag` / `sdf_world_model_find_name`。
- **ASCII STL**：`sdf_to_stl_ascii`（顶点 + 面法线）；抽出 `__sdf_buffer_to_file`
  统一原子写盘。
- **门禁读数**：`tests/cases/sdf.bs` 判据 **621**，`bash tests/run.sh =sdf`
  `PASS=1 FAIL=0`。

### 2026-12-22（第十九轮）— hub_sdf：节点透明度与 alpha 合成（实测）

- **节点不透明度**：存在节点的 `flags` 字节里，编码为 `1 - flags/255`，所以旧 blob
  （flags=0）自动保持不透明，**格式不变**。API：`sdf_set_node_alpha` / `sdf_node_alpha` /
  `sdf_world_set_alpha`。
- **alpha 合成**：`__sdf_ray_color` 沿射线做前向合成（预乘 RGB + 剩余透射率，最多 6 层，
  命中后推进到物体外再继续）。接入 `sdf_render` 与 `sdf_project` / `sdf_project_persp`
  的着色模式；BVH 渲染路径仍按不透明处理。
- **顺带修掉 4 字节堆越界**：`__sdf_trace` 内部的 `tmp` 以及 `sdf_render` / `sdf_project_persp`
  的 `ro` 只分配了 2 个 F64，但命中节点写在偏移 16（需要 3 个）。
- **门禁读数**：`tests/cases/sdf.bs` 判据 **629**，`bash tests/run.sh =sdf`
  `PASS=1 FAIL=0`。透明度判据：前球不透明→像素偏绿；alpha=0→偏红；alpha=0.5→两色都有。

### 2026-12-22（第二十轮）— hub_sdf：自适应八叉树对偶轮廓（实测）

- 新增 `sdf_to_mesh_dc(w, maxdepth)`（maxdepth 4..10）：
  - 八叉树节点 48B（level/signs/children/vertex），按「与线性场的偏差 < 2% 单元尺寸」提前收叶；
  - 每条符号变化边由最小的相邻单元认领，用点定位找边周围 4 个叶子，去重后输出对偶多边形；
  - 顶点仍用边交点均值 + 投影到表面。
- **读数**（球+盒+环平滑并再旋转，depth 6）：v=6279 t=12554，边界边 0、退化 0、非流形边 0；
  depth 7：v=20360；depth 5：v=1712。与均匀对偶网格相比同精度下顶点更少。
- 已知边界：极少数配置下可能出现非流形边（水密性仍保持），导出前用 `sdf_mesh_check` 查。
- **门禁读数**：`tests/cases/sdf.bs` 判据 **636**，`bash tests/run.sh =sdf`
  `PASS=1 FAIL=0`。

### 2026-12-23 — imagemcp：以 SVG 为基础的分层图像 MCP（实测）

- **新交付件 `bin/imagemcp`**（`make imagemcp`，或 `make mcp` 两件 MCP 一起造）：
  与 sdfmcp 同形的 stdio MCP 服务端（协议 `2024-11-05`，tools / resources / prompts）。
- **内核 `L4-domain/media/hub_imagedoc.bs`**（1427 行）：分层 SVG 文档。
  - 图层栈：每层有名字、可见性、不透明度、z 序；元素有种类（rect/circle/ellipse/line/
    polyline/polygon/path）、样式（fill/stroke/width/opacity）、仿射（平移/旋转/缩放）。
  - id 符号表：图层自动 `L<下标>`、元素自动 `e<下标>`，用户 id 写一次；槽位只追加、
    从不复用，删除只清 alive 标志。
  - 渲染：逐层生成 SVG 片段喂给既有 `svg_render`，再用 `hub_layer_blend_onto` 做 OVER
    合成（整层不透明度在合成时乘）。导出：文档级 SVG 文本，或 PNG。
  - 历史：整份快照（图层表 + 元素表 + 符号表 + 画布），撤销/重做两栈，上限 64；
    保存/加载是自描述二进制 blob（画布 + 三表 + 字节池）。
- **服务端 `L6-app/agent/mcp/imagemcp_lib.bs`**（2115 行）：六个工具
  `help / build / inspect / tx / export / render`；build 收扁平 JSON 操作表（15 个操作），
  每批原子（失败整批回退，版本不动），成功即还原点；inspect 给摘要、图层表、元素表、
  元素详情、墨迹包围盒、SVG 文本、历史、逐层统计；render 回 MCP image content。
- **门禁**：`tests/cases/imagemcp.bs` 判据 **48**，`bash tests/run.sh =imagemcp`
  `PASS=1 FAIL=0`；`--no-arena` 下同样全过。`tests/cases/imagemcp_fuzz.bs`：3 个种子 ×
  60 个畸形操作表 + 13 条畸形协议行，`fuzz.responded=180`、`fuzz.protocol=13`、
  `bash tests/run.sh =imagemcp_fuzz` `PASS=1 FAIL=0`（实测 3.2 秒）。另用 31 条手工
  畸形请求（坏 JSON、错类型、越界引用、坏颜色/点列/路径、写不出的路径）实测：
  每条都有合法 JSON 回包、进程不崩。
- **文档**：`docs/imagemcp.md`（操作目录、闭环反馈、三层回退、边界上限）。

### 2026-12-23（第二轮）— imagemcp：仿射矩阵、SVG 导入与像素/树反馈（实测）

- **元素变换升级为完整仿射**：固定 `T·R·S` 五槽 → 一个 SVG 矩阵 `[a,b,c,d,e,f]`
  （元素 176→184 字节，blob 版本随布局走）。`at/rot/scale` 仍按 `T·R·S` 叠加，
  `matrix` 直接替换；导入的 SVG 保留完整仿射（含 skew）。
- **新增 `import` 操作**：走既有 svg 编解码的 IR，样式继承、transform 组合、
  百分比长度都按 SVG 语义；顶层 `<g>` 各成一层（`id`/`data-name` 一起带回来），
  文本/渐变/滤镜等不支持的子树跳过并在 warnings 里报数。
- **新增 `duplicate` / `move` 操作**；`inspect` 增 `what=tree`（一行式文档树）与
  `what=pixel`（渲染后采样单像素）。
- **SVG 往返**：导出再导入，图层名、元素 id、画布背景都还原（背景矩形带 `data-bg` 标记）。
- **门禁读数**：`tests/cases/imagemcp.bs` 判据 48 → **62**，`bash tests/run.sh =imagemcp`
  `PASS=1 FAIL=0`；`imagemcp_fuzz` 不变（`fuzz.responded=180`、`fuzz.protocol=13`）。

### 2026-12-23（第三轮）— imagemcp：图层混合模式、模糊/亮度与渐变图层（实测）

- **图层混合模式**：normal / multiply / screen / overlay / add / subtract / darken /
  lighten / difference，合成走 W3C 公式的整数版（`imd_composite`），整层不透明度
  在合成时乘。
- **图层特效**：`blur`（0..64，两轮盒式模糊 ≈ 平滑核，前缀和实现）与
  `brightness`（-255..255），在拍平之后、合成之前作用。
- **渐变图层**：线性/径向渐变直接铺在图层上（元素画在渐变之上），
  `gradient/gradient_to/gradient_angle/gradient_radial/gradient_at/gradient_r`；
  配合混合模式可做光晕、渐暗蒙版、天空底色。
- **颜色**：补上 `#rrggbbaa` / `#rgba` 八/四位十六进制（带 alpha）。
- **导出**：渐变图层落成 48 条色带（线性）或 32 同心圆 + 底色（径向），
  任意 SVG 渲染器里与内核结果同形。
- **顺带修掉 svg.bs 的两个真缺口**：① `fill-opacity` / `stroke-opacity` 此前被
  静默忽略（`fill="#000" fill-opacity="0"` 画出来是实心黑），现按 SVG 1.1 §11.4
  乘在画笔 alpha 上；② 导出数字不再用 `%.6g`（`6.12e-17` 这种指数写法 svg 的
  数字扫描器不认，整段属性变语法错），改为定点小数再去尾零。
- **门禁读数**：`tests/cases/imagemcp.bs` 判据 62 → **70**，`PASS=1 FAIL=0`；
  `imagemcp_fuzz` `PASS=1 FAIL=0`（读数不变）；受 svg.bs 影响的
  `svg_codec` / `svg_render_flow` / `doc_vector` / `render_doc_pipe` / `render_media` 全绿。

### 2026-12-23（第四轮）— imagemcp：位图元素与文档粘贴（实测）

- **位图元素**（`IMGD_IMAGE`）：PNG 字节进字节池，渲染时解码、按目标框缩放、贴进图层；
  层内混合矢量与位图时按元素顺序分段渲染（矢量段合并光栅化、位图在它自己的 z 位贴入），
  图层特效照常叠加。导出 SVG 写成 `<image href="data:image/png;base64,...">`。
- **`image` 操作**：`path=<png 文件>` 或 `base64=<png 数据>`，`x/y/w/h/at/opacity` 定框。
- **`paste` 操作**：任意文档格式经 L5 文档渲染管道（`renderdoc_pipe_convert`）排版成位图再
  作为元素贴入：`format` 缺省按扩展名，`width` 控排版宽度，`font`/`IMAGEMCP_FONT` 指定字体，
  `bg` 控页底色。
- **修掉一个真陷阱**：`codec_register(X_codec())` 把注册表链头指到临时值的栈帧，函数返回后
  就是野指针（paste 实测段错误）——改为先拷进堆单元再注册。
- **门禁读数**：`tests/cases/imagemcp.bs` 判据 70 → **76**，`PASS=1 FAIL=0`；
  `imagemcp_fuzz` 读数不变、`PASS=1`。

### 2026-12-23（第五轮）— imagemcp：元素渐变与文本元素（实测）

- **元素级渐变填充**：`fill` 起点色 + `fill2` 终点色，`fill_angle` / `fill_radial` /
  `fill_at` / `fill_r` 控几何。渲染是「蒙版 → 渐变 → 乘蒙版贴回」，保持层内 z 序，
  描边仍用自身颜色；导出 SVG 出 `<defs>` 真渐变 + `url(#g<元素下标>)`。
- **文本元素**（`IMGD_TEXT`）：TTF 字形直接画进图层（字体缓存按字号复用渲染器），
  `text{layer, text, x, y, size, fill}`；导出 SVG 写成 `<text>`。
- **门禁读数**：`tests/cases/imagemcp.bs` 判据 76 → **83**，`PASS=1 FAIL=0`；
  `imagemcp_fuzz` `PASS=1`（读数不变）。

### 2026-12-23（第六轮）— imagemcp：图层名字别名 + 24 轮 LongCat 实测

- `layer_add{name:"water"}` 的 `name` 在没有 `id` 时也登记成 id 别名（空闲才登记，
  重名不报错）：实测 LongCat 两轮都在拿名字当 id 引用、白跑回退，这一格补上。
- **LongCat 实测**（LongCat-2.6-Flash-Preview，24 轮，640×480 城堡夜景）：
  13 个图层、101 个元素，版本 11；过程中用了图层渐变、screen/multiply 混合、blur、
  文本与位图，遇到并自行修复了缺字段、stale id、越界 z 位等 4 次回执错误。
- **门禁读数**：`tests/cases/imagemcp.bs` 判据 84 → **85**，`PASS=1 FAIL=0`。

### 2026-12-23（第七轮）— imagemcp：文档重整 + 字体路径 use-after-free（实测）

- `docs/imagemcp.md` 按最终能力面重写（22 个操作、10 种 inspect、特效/文本/位图/粘贴、
  hub 数据 → 图片的那张表、三层回退、交付与客户端挂载），作为独立 MCP 的说明书。
- **修掉 renderdocpipe 的一处 use-after-free**：`rdp_cfg_load` 把字体路径指针直接
  存进配置结构，紧接着就释放 JSON 模型 —— arena 下那块内存侥幸还在，真堆
  （`--no-arena`）下 `im.paste` 当场报 missing font。改为抄进进程级缓冲（一次分配）。
- **实测**：`bash tests/run.sh =imagemcp` `PASS=1`（87 条判线）；
  `bin/bshost tests/cases/imagemcp.bs --run --no-arena` 连跑 3 次全过；
  `imagemcp_fuzz`、`render_doc_pipe`、`scan.sh L5-pipe` 全绿。
- 记一笔（与本次改动无关的既有问题）：`render_doc_pipe` 在 `--no-arena` 下会间歇性
  报 1–2 条签名不一致（不同轮次命中的判据不同，stash 掉本轮改动后同样复现），
  疑似字体光栅化里读未初始化内存，arena 的清零把它盖住了。

### 2026-12-23 — audiomcp：音频创作内核 MCP（实测）

- **新交付件 `bin/audiomcp`**（`make audiomcp`，或 `make mcp` 三件 MCP 一起造）：
  与 sdfmcp / imagemcp 同形的 stdio MCP 服务端（协议 `2024-11-05`，
  tools / resources / prompts）。
- **服务端 `L6-app/agent/mcp/audiomcp_lib.bs`**：六个工具
  `help / build / inspect / tx / export / render`；build 收扁平 JSON 操作表，
  一批要么全成要么全退（失败零改动，成功即撤销点，undo 之后旧 id 明确报 stale）。
  - 52 个操作：源（tone / noise / silence / load WAV），片段编辑（trim / pad /
    reverse / repeat / gain / normalize / fade / pan / speed / pitch 变声），
    音效（echo / reverb / chorus / flanger / tremolo / vibrato / distortion /
    bitcrush / lowpass / highpass / bandpass / notch / lowshelf / highshelf /
    peak / eq / compressor / limiter / gate），变声族（ringmod / phaser /
    autowah / vocoder），立体声与动态（autopan / width / swap / mono / duck），
    创意（stutter / tape / envelope / loop / offset），时间轴
    （concat / mix / timeline / crossfade / master）。
  - **闭环反馈**：大模型听不见声音 ⇒ 回执给时长/峰值/RMS/削波/静音比，
    `inspect` 给统计、FFT 频谱峰、静音区间与校验；`render` 把 STFT 画成
    频谱图 / 波形图 / 两者 / 频谱曲线，以 MCP image content 返回；
    `export` 写 WAV / AIFF（8/16/24/32-bit）或裸 f32 并回电平读数。
  - 内部总线立体声 48 kHz；`load` 做采样率换算与 BS.775 下混；
    会话上限 120 秒/片段、2048 片段、256 MiB 样本；`tx save/load` 持久化整个会话。
- **门禁** `tests/cases/audiomcp.bs`（102 条判线）与 `audiomcp_fuzz`
  （180 个畸形操作表 + 13 条畸形协议行，固定种子）；
  `bash tests/run.sh =audiomcp` / `=audiomcp_fuzz` 全绿。
- 说明书 `docs/audiomcp.md`（含「为什么频谱图是给大模型的声音」那一节）；
  `make install` 也装 `bin/audiomcp`。

### 2026-12-24 — 全面复查：文档渲染 UAF 修复、MCP 空行泄漏与 videomcp 文档补齐（实测）

- **修掉 `L5-pipe/renderdocpipe.bs` 的一处真 use-after-free（跨两遍渲染）**：
  排版（第一遍）把富块摊平串、`link`/`meta`/`footnote`/`caption`/`page`/`header`/
  `footer`/`olist` 的展示串、表格文本与通用树的标量/键值行**按指针存进行条目**，
  却在同一遍里就 `hub_free` 掉；光栅化（第二遍）再读已是悬空指针。arena 下分配器
  不真还内存所以侥幸，`--no-arena` 下被后续排版复用后表现为**文字缺色/缺字**——
  实测 `tests/cases/render_doc_pipe.bs` 的 `rdp.run.color` / `rdp.color.typed`
  在无 arena 下**间歇红**（同一输入 5 次里 2 次红）。修法：新增 `RDP_OWNED`
  登记这些缓冲，随 `rdp_lines_free()` 统一释放（与行表同生命周期）。
  修后 `bin/bshost tests/cases/render_doc_pipe.bs --run --no-arena` **连跑 15 次全绿**。
- **MCP 服务端空行/EOF 路径的切片泄漏**：`sdfmcp` / `imagemcp` / `audiomcp` /
  `videomcp` / `server_lib` 的 `handle(line)` 在 `line==0 || 空行` 时直接
  `return 0`，漏掉刚 `slice_create(1,1024)` 的输出切片（audiomcp 本就已释放，
  其余四份补齐）。长驻 MCP 进程下每次空行都漏 1 KiB。
- **模型信封单元的成批泄漏**：`ir_model_free(m)` 只还 IR arena，不还
  `ir_model_create` 的 56 字节信封。全仓 101 处只调前者、不 `ptr_free`；已在
  这些函数补齐（`doc_free_ir` 是注册表回调、由 `doc_pipe_close` 负责还单元，
  保持原样以免双 free）。arena 模式下无感，`--no-arena` 下每次解析漏 56 字节。
- **agent / bsclient 的「借 arena 文本、先放模型再用」UAF**：
  `prompt_build.pb_arg_path` 在 `pb_norm` 之前就释放模型（`raw` 借自 arena），
  已把释放移到使用后；`pb_row_paths` 的 `wrapped` 泄漏一并补上。
  `bsclient.bc_user_profile` 把档案字段指针存进全局后释放模型，已复制到
  进程级堆；`bc_set_txt`/`bc_put_txt` 改为把文本复制进目标 arena 并登记所有权
  （`ir_set_text` 只存指针，原实现会把另一模型 arena 的串塞进帧里）。
- **`text_formats.tf_clone_ir` 跨 arena 克隆不复制文本**：`ir_set_text` 直接存
  `src` 的借用串，`src` 释放后 `dst` 悬空；改为抄进 `dst` 并 `ir_take_ownership`。
  `doc_vector.dv_set_text_take` 在已有节点分支补上 `ir_take_ownership`。
- **videomcp 交付件文档补齐**：`README.md` 的 `make mcp` 与 MCP 清单补上
  `bin/videomcp`（此前只有 `docs/videomcp.md` 与 Makefile 提到它）。
- **门禁道数口径同步**：`README.md` / `Makefile` 的「42 道」改为按
  `tests/all_gates.sh` 的 `GATES` 数组现算的 **49 道**（该数组与头部清单
  自检一致）。
- **两处陈旧的量具读数**：`docs/trust_boundaries.md` 的 extern 清点
  （214→215、print 4→5）与反向注入基线 `hub_audio_inject_base.bs` /
  `gap_todo_inject_base.bs` 均落后于被验对象；已用仓库自带工具/目标文件同步，
  `trust_boundaries.sh`、`inject_base_sync.sh` 转绿。
- 回归：`tests/cases/render_doc_pipe.bs`（含 `--no-arena`，连跑 15 次）/
  `render_media` / `doc_vector` / `render_doc_image` / `render_doc_matrix` /
  `videomcp`、四个 MCP 金标与三个 fuzz 案全绿；`scan.sh` 354 件零错；
  `errors.sh` / `parser_diag_gate.sh` / `bshost_failmodes.sh` /
  `compiler_robustness.sh` / `name_uniq.sh` / `l46_consumers.sh` /
  `trust_boundaries.sh` / `inject_base_sync.sh` 全绿。

### 2026-12-24 — sdfmcp 发布前复查：网格翻面（真 bug，含 DC 根号混用）

- **修掉 `sdf_to_mesh_dc` 的「八叉树根号当 SDF 根号」**：`__sdf_dc_emit` 原来只有
  一个 `root` 形参，既当八叉树根（`__sdf_dc_locate`）又当 SDF 根（`__sdf_dc_poly`
  求梯度）。两者不是同一编号空间 —— 传给梯度的是八叉树节点号，`sdf_eval` 越界回
  `SDF_FAR`，梯度恒 `(0,0,0)`，`dot=0` 使 `flip` 恒 false，多边形只能按环序
  随机朝内。实测球体 DC 网格 **50% 三角形翻面、有符号体积≈0**。新增 `sroot`
  形参并贯穿递归；修后 DC 体积与普通/对偶网格一致（球 4.181 / 4.177 / 4.173）。
- **修掉 `union`/`subtract` 尖角处的少量翻面（对偶/DC/四面体三处）**：原定向用
  「三角形法线 · 单点梯度」，而 `min(d1,d2)` 在尖角处梯度是单侧的，跨棱三角形
  会被判反（实测约 0.1%，更复杂的模型可达 ~1%）。改为 `__sdf_add_tri_oriented`
  —— 沿几何法线两侧各走 `1e-3`，比较两侧 SDF 值，外面（SDF 更大）必须在法线
  正方向；`__sdf_emit_tri`（四面体路径）同改。三个生成器在所有测试场景上
  翻面数 **0**。
- **回归门禁**：`tests/cases/sdf.bs` 新增 `sdf_flip_count()`（逐面问 SDF 值），
  对 weld / dual / dc 三种网格各判一次，并把 DC 的深度档也纳入；金标同步
  （只多三行 `1`，无 `0`）。`bash tests/run.sh =sdf` / `=sdfmcp` /
  `=sdf_fuzz` / `=sdfmcp_fuzz` 全绿。
- **产品口径**：DC 的朝向已一致，`sdfmcp` 的 `export` 不再对 `mesh=dc` 默认关
  `mass`；`docs/sdfmcp.md` 的「层级过渡处朝向可能不一致」改为「逐面按 SDF 值定向，
  所有模式默认可算质量属性」。

### 2026-12-24 — sdfmcp 发布前审计（功能 / 产物 / 健壮性）

**功能完备性**：7 个工具（help/build/inspect/tx/export/render/dxf）、46 个建模
操作、12 种 inspect、10 种 tx、6 种 render、2 种 dxf 与文档逐项对齐；帮助目录里
每个 op 都有实现（脚本比对 `help ops` 与 `apply_one` 分支，差集为空）。

**产物合规性**：
- `make mcp` 的四个 MCP 交付件改为 `--no-arena` 构建（见下）；`make dist` 现在把
  四个 MCP 都打进去（此前只保证 `bin/sdfmcp`）；`make install` 四个都装。
- `tests/ci.sh` 干净构建后现在会 `make mcp` 并逐个验 `-x`：此前 CI 只建六个 CLI，
  MCP 的编译回归要等人工打包才发现。
- `docs/sdfmcp.md` 的「怎么跑」改为以交付件 `bin/sdfmcp` 为主（此前只写
  `bshost --run` 开发态），补 `make sdfmcp` / `make install` / 客户端配置，
  并记下长驻进程为什么必须 `--no-arena`。

**代码健壮性**：
- **长驻进程内存泄漏（发布阻断级）**：MCP 交付件原先用 arena 构建，`hub_free`
  是 no-op；`hub_file_read_line` 每行还按 1 MiB 起分配。实测 3000 条
  `tools/list` 让 `bin/sdfmcp` 涨到 **2.48 GB**。修法：MCP 交付件 `--no-arena`、
  初始行缓冲 64 KiB、`hub_file_read_line` 扩容时释放旧缓冲。同负载实测 **3.9 MB**。
- **`.ids` 计数溢出**：`tx load` 把文件里的 `count` 当 I32 再 `cnt*80`，恶意/损坏
  档可溢出成小正数后越界读。改为 U32 读、I64 算跨度、上限 2×表容量；新增金标
  断言「世界照载、坏 id 表安全丢弃（`ids_restored:0`）」。
- **JSON-RPC 通知**：没有 `id` 键的消息现在可以有副作用（`tools/call`）但**不回包**
  （此前会回一个 `id:null`）。`id:null` 仍按显式请求回包。
- **写盘原子性**：`.ids` 与 `render`/`dxf` 的 PNG/DXF 改为「临时文件 + rename」，
  写一半被中断不留半截文件；`export` 本就原子。
- **泄漏收尾**：`sdfm_get_prompt` 的 `hub_format`、`tx save/load` 的 `.ids` 路径、
  `export` 缺省路径在 `--no-arena` 下的泄漏已补 `hub_free`。
- **OOM 兜底**：`sdfm_session_reset`/`sdfm_init` 检查分配失败，`main` 回非零退出，
  不再把 0 传给 `sdf_world_mats`/`sdfm_sym_find` 解引用。
- **JSON 数字解析（影响全仓）**：`json_parse_number` 的小数分支提前 `return`，
  指数段既没被消费也没参与数值 —— `3.0e-16` 被当语法错，`1e-6` 被读成 `1`。
  改为完整解析符号/整数/小数/指数并应用指数；指数封顶 400（覆盖 F64 范围，
  又避免 `1e999999` 的十万次循环）。这是 `sdfmcp` 坐标/缩放读错、以及所有
  JSON 消费者共用的根因。
- **渲染加速与质感（sdfmcp 大图）**：`render bvh=true` 改用节点级 root BVH
  （平坦化 union 树），并把 BVH 叶命中的**真实节点**写回材质解析；新增
  `fast=true` 跳过软阴影/AO。实测 240×240×24 从 80s 降到 36s，1000×1250 封面
  可在十几分钟内出图。`__sdf_material_deep` 兜住「命中变换/布尔包装节点」的材质。
  着色器新增**冷色边缘光（rim）**、太阳反向**补光**、随法线 Y 渐变的**天光**，
  暗部不再死黑、剪影更立体；后期可再叠 bloom/调色/暗角。
- 回归：`tests/cases/sdfmcp.bs` 71 判线（新增坏 `.ids`）、`sdfmcp_fuzz` 13 条协议
  行（改为分别断言「通知不回包」与「请求回包」）、`sdf`/`sdf_fuzz` 全绿；
  `scan.sh` 静态扫描通过。

### 2026-12-25 — DXF 模块补齐：二进制解码 + 实体语义矢量渲染（实测）

- **二进制 DXF 解码**（`L4-domain/codec/document/dxf.bs`）：原实现只比对 18 字节前缀并直接回 0；
  现按完整 22 字节哨兵（`AutoCAD Binary DXF` + CR LF SUB NUL）识别，哨兵后逐个读「1 字节组码
  + 按组码区间类型化的值」：0..9 / 100..109 / 300..309 / 320..369 / 390..399 / 410..419 /
  430..439 / 470..481 / 999 / 1000..1009 字符串，10..59 / 110..149 / 210..239 / 460..469 /
  1010..1059 double，60..79 / 170..179 / 270..289 / 370..389 / 400..409 / 1060..1070 i16，
  90..99 / 420..429 / 440..459 / 1071 i32，160..169 i64，290..299 bool，310..319 二进制块
  （1 字节长度 + 字节 → 小写十六进制文本）；组码首字节 255 时再读 2 字节小端扩展组码。
  解出后落同一套组码对 IR（double 用 `%.15g` 转十进制文本），编码仍输出规范 ASCII；
  截断/畸形值流回空指针。
- **实体语义渲染重写**（`dxf_to_svg`）：两遍法（先量世界包围盒，再按 800×600 留边等比映射、
  y 轴翻转、带 `viewBox`）。支持 LINE / CIRCLE / ARC / ELLIPSE / LWPOLYLINE（42 bulge 圆弧）/
  POLYLINE+VERTEX（bulge，多面网格位 16/64 跳过）/ POINT / SOLID / TRACE / 3DFACE / TEXT /
  ATTRIB / MTEXT（去格式码、多行 1.45 行距）/ SPLINE（拟合点优先）/ INSERT / MINSERT
  （块基点、比例、旋转、行列阵列、8 层矩阵栈；均匀相似变换下圆/弧输出真圆弧，非均匀退化采样）；
  读 TABLES/LAYER（名称/62 ACI 色/6 线型/370 线宽，图层关闭 62<0 跳过）与实体级 62/420 真彩色/
  6/370 覆盖，输出 `stroke`/`fill`/`stroke-width`/`stroke-dasharray`/`data-layer`；TEXT 对齐
  72/73（用 11/21 锚点）与旋转 50；`$DWGCODEPAGE` 含 1252 时文本 CP1252→UTF-8 并转义
  XML 特殊字符。
- **测试**：`tests/cases/dxf_codec.bs` 判线 26 → 42（新增 `dx.rejBinTrunc`、`dx.bin.*` 6 条
  二进制解码/转义/往返、`dx.svg.*` 9 条计数/样式/颜色/图层关闭/文本/MTEXT/几何/CP1252/退化），
  金标 `tests/expected/dxf_codec.out` 同步。回归：`dxf_codec`、`render_doc_pipe`、
  `render_doc_matrix`、`doc_convert_matrix`、`doc_route_stage`、`doc_hub_matrix`、
  `doc_pipe_coverage`、`doc_route_safety`、`doc_binary_fuzz`、`sdfmcp` 全部 PASS；
  `tests/scan.sh` → `files=354 clean=354 total_errors=0`。
- **文档**：`dxf.bs` 头注改为「ASCII / 二进制编解码与实体语义渲染」并补 `@support`；
  `L4-domain/document/README.md` 已知边界、`docs/sdfmcp.md` 与 `plans/doc-ir-routing.md` 同步。

### 2026-12-26 — DXF 模块继续补齐：HATCH/DIMENSION/LEADER/XLINE·RAY/网格/MESH + 线型表与块样式继承（实测）

- **HATCH**（`dxf_emit_hatch`）：实体填充（70&1 或图案名 SOLID）按 `fill-rule='evenodd'`
  合成多环孔洞（外环+内孔）；解析 92 边界路径——多段线边界（72 有凸度/93 顶点数/10·20·42，
  bulge 经 `dxf_pk_bulge` 采样）与边边界（93 边数 + 72 类型：1 线 / 2 圆弧 / 3 椭圆弧 /
  4 样条按控制/拟合点折线近似）；量框/发射双态汇集器 `dxf_pk_*` 统一处理多子路径。
  非 SOLID 图案填充画边界轮廓（`fill='none'`），不生成图案线。
- **DIMENSION**：按 2 号匿名块展开（块内容按 WCS，叠加 12/22 平移）；无块时退化画
  13/23→14/24 尺寸线与 11/21 处文字（1 覆盖或 42 实测值 `%.3f`，字高取 `$DIMTXT`）。
- **LEADER / XLINE / RAY**：LEADER 依序取 10/20 顶点画折线，71 开启时在首顶点按 `$DIMASZ`
  画实心三角箭头；XLINE/RAY 不入包围盒，发射态将基点与方向按当前矩阵/映射变换后
  裁剪到 800×600 视口（RAY 仅 t≥0）。
- **3D 网格与 MESH**：POLYLINE 70&16 三维多边形网格按 71(M)×72(N) 画行列网格线（闭合位
  1/32 生效）；70&64 多面网格区分坐标顶点（70&64）与面记录（70&128），71..74 为 1 基索引，
  负索引隐去该顶点起始边；MESH 实体解析 92 顶点 + 93 面表（90 计数与索引，0 基）画面边线。
- **LTYPE / 图层真彩色 / 块样式继承**：读 TABLES/LTYPE 的 49 虚线段（最多 12 段）→
  `stroke-dasharray`（0 点按 0.6px、随 DX_SC 缩放），不在表内回退内建名称前缀；LAYER
  记录扩为 32 字节并读 420 真彩色（实体 62 覆盖优先于层真彩色）；新增块样式继承栈
  `DX_BSTK`：块内 0 层继承外层图层属性，62=0(BYBLOCK) 继承外层颜色，6=BYBLOCK 继承
  线型，370=-2 继承线宽。
- **测试**：`tests/cases/dxf_codec.bs` 判线 42 → 53（新增 `dx.n.*` 11 条：解码、图元计数、
  HATCH evenodd/bulge 采样、图案边界、LTYPE 自定义与回退虚线、图层 420、DIMENSION 块继承/退化、
  LEADER 箭头、XLINE/RAY 视口裁剪、网格/多面网格/MESH 子路径计数、块 BYBLOCK/0 层继承），
  金标 `tests/expected/dxf_codec.out` 同步。回归：`dxf_codec`、`render_doc_pipe`、
  `render_doc_matrix`、`doc_convert_matrix`、`doc_route_stage`、`doc_hub_matrix`、
  `doc_pipe_coverage`、`doc_route_safety`、`doc_binary_fuzz`、`sdfmcp`、`sdfmcp_fuzz`、
  `scan.sh`、`name_uniq.sh`、`doc_index_sync.sh` 全部 PASS。
- **文档**：`dxf.bs` 头注更新支持范围与剩余边界（OCS/挤出忽略、图案线不生成、样条折线近似、
  表上限等）；`L4-domain/document/README.md`、`docs/sdfmcp.md`、`plans/doc-ir-routing.md` 同步。
