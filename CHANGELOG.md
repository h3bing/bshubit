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
- `bin/bshost` / `bin/bslsp` / `bin/bsagent` / `bin/bsclientgui` —— 由 `bscc`
  编译 BS 源码产出，**不入库**，必须经 `make bootstrap` 生成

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
- 音视频：WAV、AIFF、AV 同步、GIF/APNG 动画、视频编码与 XIMG
- 文档：XML（命名空间作用域 / CDATA / DOCTYPE 明拒）、CSV 方言、LaTeX、
  reStructuredText、protobuf（wire 层 + 描述符驱动解码）
- 结构：JSON、FlatBuffers 只读层、Arrow IPC Stream、BSON
- 网络：HTTP/TLS、SMTP/POP3/IMAP/FTP/MQTT/Redis、SSH 传输层结构面、SSE、JSON-RPC
  （SSH 的 X25519 一族仍在 `_unimplemented/`，见 DoD 之外的「刻意不做的事」）

### 测试与门禁

- 一键门禁 **13 道**：`bash tests/all_gates.sh`（每道自判 `RESULT: PASS/FAIL`，
  头部清单与 `GATES` 数组由脚本自带自检核对）
- 全量回归 `bash tests/run.sh`：金标逐字节比对 + 收尾 `SCOPE=` 守恒行
  （`PASS + FAIL + SKIPPED` 必须等于发现总数）
- 反向注入体系：35 支 `tests/tools/inject_*.py`。每支跑前强制
  「基线件 ≡ 被测源」逐字节相同，且基线必须全绿；每条注入登记
  「承重 / 声明缺口 / 崩溃」三档红集
- **还原写回自检（2026-11-01）**：所有注入工具的还原写回都带**字节级**读回比对
  （不是文本比对 —— 文本读回会把 `\r\n` 规范化成 `\n`，恰好漏掉行尾污染这一
  事故类型）。`:finally` / `atexit` / 信号处理三条兜底路径上的 `_restore()` 一并覆盖
- `tests/inject_restore_gate.py`（2026-11-01）：真跑四支代表性注入工具（各覆盖
  一种写回形态），并在**前后各审计一次**「源件 ≡ 基线」—— 事后那次不依赖工具自证
- 注入基线同步：`tests/inject_base_sync.py`，2026-11-01 实测 **68 对 diff=0**

### 构建与 CI

- `make`（C 引导编译器）/ `make bootstrap`（四个 BS 交付物）/ `make test`
  （= 一键门禁）/ `make dist`（按版本号打包）
- GitHub Actions：`build-and-smoke`（硬性）+ `gates`（`all_gates`，在看到一次
  13/13 全绿的落盘日志之前保留 `continue-on-error`）

### 许可

- 主项目：MIT（`LICENSE`）
- 内嵌 TCC 运行时：LGPL-2.1（`tcc/COPYING` 全文与 `tcc/THIRD_PARTY_LICENSES.md`，
  其中写明**源码获取途径** —— 分发时这是义务，不是可选项）
