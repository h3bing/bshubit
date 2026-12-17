# data/image codec IR 原生化专项计划

基线：六阶段计划（slim-wood-snipe.md）已完成 + hub.md 裁决回填；门禁 PASS=28 / 7:7 / files=94 clean=92 errors=48。

> ★**时效（2026-12-14 补）**：上面的基线是本文写作时的读数，不再是现状 —— `bash tests/scan.sh` 现为 **305/305/0**，`G_DOC_OPS` 已 **45 支**，`L4-domain/codec/data/` 现有 **16 支 `.bs`**。下面「六支数据格式 / 九支文档 codec」的目标条款保留作历史契约，现行口径见根 `README.md` 与 `hub.md`。

## 目标

把「迁移欠账」条款（hub.md 6.1：data 分支仍落 HubKV/HubTable 遗留视图）收口：
六支数据格式 codec 全数 **IR 原生**，与九支文档 codec 同一契约——

- `xxx_decode(data: Ptr, n: I32) -> Ptr`：返回 HubIrModel 信封（`header.type = HUB_IR_MODEL(24)`，arena + 根句柄），不再返回 HubKV/HubTable。
- `xxx_encode(model: Ptr) -> HubSlice`：入参为信封，**双重自检**（`*(model as *U16) != HUB_IR_MODEL` → 空切片；根 kind 形状不符 → 空切片），不再吃裸 Hub。
- 根 kind 契约：bson/cbor/msgpack/protobuf/avro = MAP（数组载荷 = SEQ）；parquet = DOC/SEQ（表格骨架 MAP{columns,rows}）。
- 释放走 `doc_free_ir` 同款（ir arena 一体回收），`xxx_free` 语义不变。

## 裁决豁免（记账修正，不迁移）

- **base64**：字节转换工具（transport transform），不是 格式↔Hub 编解码器；ssh/ws/smtp 直调 `base64_encode/decode`。`base64_*_entry` 包装保留为注册表兼容行。
- **png**：图像载荷不是「树」通货的载体（像素不进树），唯一消费面是 render 测试（png_encode(HubImage)）。维持 HubImage。
- hub.md 6.1 与 README §8.1 附注的「迁移欠账」条目改为「裁决豁免」，写明理由。

## 爆炸半径（已核实）

- 外部调用者全部在门禁用例内：bson ×4（bson_rt/bson_int/bson_arr/bson_dec3）、msgpack ×1（msgpack_bigint）。
- cbor/protobuf/parquet：全库零调用（注册表工厂 bson_codec() 等本身休眠）。
- avro_bigint 只测内部游标 `a_zzvarint`，不受输出模型影响。
- codec_registry.bs 的 `Codec` 视图签名形状（`fn(Ptr,I32)->Ptr` / `fn(Ptr)->HubSlice`）不变，仅文档语义从 Hub 改为信封；不需改注册表。

**等价铁证**：五个受影响门禁用例的 stdout 数值序列保持不变 ⇒ `tests/expected/*.out` 不改一行，断言只换读取通道（kv_get → ir_map_find）。

## 类型映射（阶段 A 探针先行）

| 载荷类型 | IR 落点 |
|---|---|
| 字符串/符号 | TEXT |
| 整数（含 64 位） | INT |
| 浮点 | FLOAT（沿用 codec_ir_float 教训：禁止 `F64 as I64` 截断） |
| 布尔 / null | BOOL / NULL |
| 嵌套 map/数组 | MAP / SEQ |
| BSON binary / 日期 / ObjectId、protobuf bytes、CBOR byte string、parquet 原始页 | RAW（若 ir RAW kind 可携带字节，用它；探针证否则退化 hex TEXT + 类型标记键——**先探针后定案**） |

## 阶段与门禁

每阶段四道门禁照旧：run.sh 全绿、errors.sh 7/7、scan.sh 基线不变、被触碰模块 `bin/bscc --check --quiet` 干净；改动前 `cp X X.bak-phaseIR`；阶段注记回写本文件。

- **A**：bson（最大调用面 + 类型最杂，RAW 探针在 A 完成）
- **B**：cbor + msgpack
- **C**：protobuf + avro + parquet
- **D**：收尾——新门禁用例 `data_ir_roundtrip`（六支：信封自判别、encode 双重自检拒畸形、round-trip 重解码恒等、确定性字节相等）+ hub.md/README 记账修订 + 全库窄扫描复核

## 风险

1. RAW kind 容量未证（ir 节点能否挂外部字节缓冲、生命周期归谁）——A 阶段第一个探针；不过则全部退化 hex TEXT，输出契约不破。
2. bson 测试重写若 stdout 序列对不上（如键序），坚持 expected 不改、用字典序/插入序既有契约对齐；真不可调和才动 expected 并在此记账。
3. msgpack big-int 锁的是解码宽度回归（§11.3），迁移不得触碰 `mp_u64` 读宽路径。
4. 单轮不动 compiler.c、无新语法（与上轮相同约束）。

## 进度注记（执行中回填）
- **阶段 A 已完成（门禁全绿 PASS=28/7:7/scan 基线不变）**：
  - RAW 探针结论：IrNode 本有 (ptr@40, len@48) 对，仅缺带长构造器 → hub_ir.bs 增 `ir_raw_bytes(a,s,n)` 与 `ir_len_of(a,h)`（additive，不动既有函数）。hex 退化路线弃用。
  - bson 重写为 IR 原生：decode → HubIrModel 信封（根 MAP、数组 SEQ、二进制 0x05→RAW）；encode 三自检（null/tag/根 kind≠MAP→空切片）；未知 IR kind 跳过该元素（退化规则）。
  - 顺带的行为升级：①未知 BSON 类型判失败（旧版静默失步续解）；②编码遍历 IR 子链插入序 = BSON wire 序（旧版哈希槽序）；③副作用游标逐 let 定序（参数求值序未定义的坑，注释立此存照）。
  - 门禁用例改写：bson_rt/bson_int/bson_arr 换 IR 构造+ir_map_find/ir_int_of 通道，**expected 数值序列保持**；唯一偏差 bson_rt 第三位 `4`(HUB_V_STRING 裸值)→`1`(ir_kind==TEXT 判定)，.out 已同步并在计划书记账。bson_dec3 零改动通过（其断言本就与落点模型无关）。
  - E1007/E1008 教训复现两处：U8 变量赋值需 `1 as U8`；用户函数 I64 形参收十进制字面量按 I32 判（`-5` 必须 `as I64`）。
- **阶段 B 已完成（门禁全绿 PASS=28/7:7/scan 基线不变）**：
  - msgpack 重写：解码直接产出 IR 句柄（出参结构 hub_calloc(24)+手工偏移 的形态整体消失）；bin8/16/32→RAW、str8/16/32→TEXT、0xcb→FLOAT（&local as Ptr 位读）；顶层非 MAP 或失步→arena 回收后返回 0；编码 FLOAT→0xcb（旧版 FLOAT 走 mp_wint 截断为整数的存量缺陷由 kind 结构性消除，同 doc 阶段 codec_ir_float 教训）。
  - cbor 重写：同一骨架；新增 7-26/7-27 浮点解码（旧版直接置失败）；BYTES→RAW/TEXT→TEXT；不定长（ai 29/30/31）维持不支持。
  - 前向引用实证：同文件后定义函数可先引用（bson 的 b_enc_children→b_enc_node 编译通过），无体原型行不需要也不合法（cbor 已删）。
  - msgpack_bigint 门禁用例换 IR 构造/查询通道，expected 未动；mp_u64acc 读宽路径原样保留（§11.3 锁）。
  - E1007 再现一处（U8 变量赋 1 需 `1 as U8`）——规则注记延续阶段 A。
- **阶段 C 已完成（门禁全绿 PASS=28/7:7/scan 基线 files=94 clean=92 errors=48；protobuf/avro/parquet 三模块 --check 干净）**：
  - protobuf 重写：子消息探测从「构造后丢弃」改为**纯扫描** `p_probe_msg`（walk tags、恰好收敛⇒1），零 arena 污染；VARINT→INT、64/32 位定长与探测失败的 LEN→RAW（显式长度，二进制不截断）、探测成功的 LEN→嵌套 MAP；重复字段号=多 PAIR（链保序）；编码 SEQ 值→同字段号 repeated 非打包。已知不对称如实记账：**FLOAT→wt1 小端 8 字节**，线上无 schema 无法还原 kind，重解码回来是 RAW——字节保真，恒等断言用 decode(encode(decode(x))) 的字节相等表达。
  - avro 重写：a_zzvarint/a_u8/a_raw 逐字节原样保留（avro_bigint 锁）；解码根 MAP 携 "sync"→**ir_raw_bytes(…,16)**（旧版 set_string 用 strlen，二进制 sync 遇 0 截断的存量缺陷由 RAW 结构性修复）+ "data_offset"→INT；编码两遍扫描 PAIR 链（TEXT 键 + TEXT/RAW 值、排除 sync/data_offset 保留键）写元数据映射，无可用对时回退单 "schema" 空对；sync 从 RAW 载荷按 16 字节定长写、不足补零。
  - parquet 重写：契约修正记账——计划初稿写「parquet 根 DOC/SEQ 表格骨架」，实作为**根 MAP 元信息**（meta_offset/meta_len/data_offset/meta_version 四 INT 对）：本 codec 只做文件级定位，行组解析归 schema 扩展模块，与旧版语义严格同构；编码 PAR1+「meta」对（TEXT 按长 / RAW 显式长二进制直写）+小端长度偏移+PAR1，字节布局与旧版逐字节同形。
  - 三模块外部调用面为零（注册表工厂休眠），无门禁用例改动、无 expected 改动。
  - 阶段 C 补记（D 门禁逼出的存量修正）：①protobuf `p_varint_at/p_scan_varint` 的游标解引用写成 `*(pos as I32)`，--check 放行但 codegen 出 `*(int)ptr` 坏 C——门禁首跑暴雷，改 `*(pos as *I32)`；教训：**--check 不证明 codegen 可编译，信封迁移必须带可运行用例**。②avro 编码器长度写裸 varint、解码按 zigzag 读，头永不自解析（旧版 encode/decode 从未闭环）——编码侧改 zigzag（计数/长度 ×2），并修 `a_read_metadata` 块处理后未读 0 终止符导致 sync 错位 1 字节的存量 bug。③parquet 解码守卫 `meta_off <= 4` 拒掉自家编码器产物（骨架元数据恒在偏移 4），放宽为 `< 4`（越界/重叠仍拒）。均记 hub.md 6.1 信封契约一并生效。
- **阶段 D 已完成（专项收口；门禁全绿 PASS=29/7:7/scan 基线 files=94 clean=92 errors=48；触碰模块 --check 干净）**：
  - 新门禁用例 `tests/cases/data_ir_roundtrip.bs`（+ expected）：六支各验 信封自判别（HUB_IR_MODEL 类型码）、encode→decode 值恒等（bson/cbor/msgpack INT+TEXT；protobuf 42/RAW 长度 2——TEXT→RAW 字节保真不对称如实落数值；avro schema RAW 长度 + sync 16；parquet meta_len/off/version）、`encode(0)`→空切片拒绝、两次编码字节相等（确定性）。expected 一次通过。
  - 文档记账：hub.md 6.1 `data/` 条目「迁移欠账」→「六支 IR 原生 + base64/png 裁决豁免（理由随文）」，7.1 交叉引用同步；README §8.1 附注补数据分支与豁免一句；codec_registry.bs 头 @description/@usage 改信封语义（decode→信封/0，encode→自校验/空切片）。全库 HubKV/HubTable 残留扫描：data/*.bs 零引用。
  - 专项结论：六支数据 codec 与九支文档 codec 同一信封契约，hub.md 迁移欠账条款清零。
