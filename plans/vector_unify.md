# 2D 矢量内核统一 —— 分析结论与实施计划（2026-12-27）

> 状态：**分析完成，待批准实施**。
> 缘起：重复模块系统性盘点（TTF/SVG/DXF/PDF 各自"一套 2d 矢量"），用户提议
> 「在统一内部表示里做一套 2d 矢量」。
> 结论先行：**统一表示已经存在，且天然是两套分工**——不需要新建第三套，需要做的是
> 把两处没接完的线接上（dxf 未接 doc_vector；svg 有 3 个小入口未接 hub_gpath；
> pdf 有 4 处内联小重复）。本计划按此分三批，批 1/2 零行为变化，批 3 有金标面。

## 一、盘点结论（五处"矢量数学"现场定性）

| 现场 | 数值域 | 定性 | 证据 |
|---|---|---|---|
| `L4-domain/media/hub_gpath.bs` | I32 像素定点（1/256） | **统一定点表示（已存在）** | `gpath_ellipse_segs`(197) κ=141 四段椭圆；`gpath_quad_rec`(112) 中点细分；`hub_gpath_add_round_rect`(221) |
| `L4-domain/document/doc_vector.bs` | F64 世界坐标 | **统一 F64 表示（已存在）** | `dv_mat_mul`(481)、`dv_segments`(402)、`dv_bounds`(515)、`dv_to_svg`(722) |
| `L4-domain/codec/document/svg.bs` | 定点 | hub_gpath 的**使用者**，3 个入口未接 | `svg_ellipse_f`(1150)/`svg_rrect`(1125) 与 hub_gpath 同构逐句，KAPPA 同值 141（svg.bs:146 vs hub_gpath.bs:194）；`svg_transform`(744) 自解析 |
| `L4-domain/codec/document/pdf.bs` | F64 | doc_vector 的**使用者**，非独立实现；4 处小重复 | import 见 pdf.bs:27；`cm` 算子内联 6×F64 合成(2776-2796) ≡ `dv_mat_mul` 公式；`pdf_num_slice`(2289) 头注自认「与 doc_vector 的 dv_fmt 同一口径」；两处手写 y-flip 矩阵(2413-2417、5312-5316) |
| `L4-domain/codec/document/dxf.bs` | F64 | **唯一真正的独立实现** | `dxf_mat_mul`(1744-1762) 与 `dv_mat_mul`(481-499) 逐字节一致（仅形参名不同）；`dxf_det`(1764)/`dxf_uniform_scale`(1773)；`dxf_to_svg`(3676) 手写第二个 SVG 文本生成器 |

**不是重复的**（防再盘点）：
- TTF `HubXform`/`hub_glyph_flatten`（font 单位语义归一化，`hub_font_render` 头注自证理由）；
- `gui_svg.svg_arc_to`（SVG F.6.5 端点→圆心参数化，全库唯一定点弧实现，最严谨的一份）；
- `hub_imagedoc` IMGE_MA..MF（元素内嵌字段布局，与 6×F64 块同构但容器不同）；
- `mermaid.bs`（文本↔文本，无矢量数学，import 清单里没有也不需要 hub_gpath/doc_vector）；
- `hub_trust` base64（§433 判例：自含重写的成本是真实的）；
- COLR/SDF 管线（`_colr_quad` 固定 K 采样是色彩管线语义，非通用曲线内核）。

**文本原语族另计**（hex ×12、UTF-8 编码 ×6、XML 属性扫描 ×12+）：与矢量内核无关，
另立计划，本计划不掺和。

## 二、架构判断：为什么不是「新建一套」

两套表示的差异是**分工，不是冗余**：

| | doc_vector（F64 层） | hub_gpath（定点层） |
|---|---|---|
| 单位 | 世界坐标 F64（英寸/pt/用户单位） | 1/256 像素 I32 |
| 容器 | IR 树（hub_ir arena） | 扁平节点数组（stride 12B） |
| 误差模型 | 保真往返（pdf/office/odf 双向） | 构造即展平，无浮点无超越函数 |
| 消费者 | pdf、office_formats、odf_formats | svg、gui_svg、hub_font_render、hub_gfx、hub_imagedoc |

合并成一套是负收益：F64 世界坐标要保往返精度，定点层要的是无浮点直达渲染，
单位/容器/误差模型三者都不同（§433 判例：自含的成本是真实的，但这里的"自含"
其实是**分层**）。

真正缺失的只有接线：
1. **F64 层**：dxf 是唯一没接 doc_vector 的（矩阵内核逐字节重复 + 手写 SVG 生成器）；
2. **定点层**：svg 的椭圆/圆角两个入口、font_render 的二次细分没走 hub_gpath；
3. **两处小重复**：pdf 的内联矩阵合成与数格式化。

数值内核归属：affine 乘/行列式/均匀缩放/数格式化收进 **doc_vector**（F64 层单一
内核）；椭圆/圆角/曲线细分收进 **hub_gpath**（定点层单一内核）。不建新模块。

## 三、分批变更

### 批 1 —— pdf.bs 内联去重（零行为变化）

1. `cm` 算子内联 6×F64 合成（pdf.bs:2776-2796）→ `dv_mat_mul`（pdf 已 import doc_vector）。
2. `pdf_num_slice`(2289) → `dv_fmt` + `dv_sput`（同口径，头注自认；注意 dv_fmt 返回
   Ptr 需释放，或加 dv 侧写 slice 的薄封装）。
3. 两处手写 y-flip 矩阵（2413-2417、5312-5316）→ doc_vector 新增便捷构造
   `dv_mat_flip_y(m)`（防第三处手写再冒出来）。

验证：`doc_formats_pdf_manual`、`doc_formats_pdf_rich`、`doc_formats_pdf_unicode`、
`doc_formats_pdf_web`、`doc_formats_pdf_encrypted` 全绿 + 同一输入字节 diff 为空。

### 批 2 —— 定点层小换（字节级不变）

1. **椭圆**：hub_gpath 抽 `hub_gpath_ellipse_f(p, cxp, cyp, rxp, ryp)`（1/256 定点直入，
   即现 `gpath_ellipse_segs` 去掉 px 换算的核）；`gpath_ellipse_segs` 改为换算后转调；
   `svg_ellipse_f` 删除换调。KAPPA 同值 141、算式同构 ⇒ 输出逐字节一致。
2. **圆角矩形**：`svg_rrect`(1125) 与 `hub_gpath_add_round_rect`(221) 算法同构，唯一
   差异是 svg 版多「负宽高钳制」(1131-1135)。处置：钳制留在 svg 调用侧，或 hub_gpath
   新增含钳制的定点版；**保持 svg 输出逐字节不变**为硬约束。
3. **二次细分**：`hub_font_render._ffr_quad_to/_ffr_quad_flat`(330-359) → `gpath_quad_rec`
   参数化（tol/depth 入参）。判定式 `max(dx,dy)<=tol` 与 `dx<TOL && dy<TOL` 等价
   （边界差 1 单位，以 ffr 现语义 `<=` 为准）。`_ffr` 头注「展平深度由超采样分辨率决定，
   正好该由字号侧来定」改为参数语义后保留。

验证：`svg_codec`、`svg_render_flow`、`font_render`、`font_bake`、`gui_svg` 全绿 +
字节 diff 为空。

### 批 3 —— dxf 迁 doc_vector（F64 层收口，有金标面）

1. `dxf_mat_mul`(1744，唯一调用点 3664) → `dv_mat_mul`。
2. `dxf_det`/`dxf_uniform_scale`/`dxf_abs` 的数学体上移 doc_vector
   （`dv_mat_det`/`dv_mat_uniform_scale`），dxf 侧保留读 `DX_CURM` 的薄包装
   （1795/2130/2192/2253/2349/2368 共 6 个读点）。
3. ~~`dxf_to_svg`(3676) 重写为 dv 图层次（`dv_path_owned` + `dv_to_svg`）~~
   ——**已否决，不实施**。落地前通读 `tests/cases/dxf_codec.bs` 金标断言，发现
   dxf 的 SVG 输出是**渲染器**（800×600 画布、line/circle/path/text 语义元素、
   data-layer/dasharray/text-anchor/rotate 属性、A 弧命令、%.3f 格式），而
   dv_to_svg 是**序列化器**（DV_CANVAS=256、无 y-flip、节点形状装不下上述属性、
   dv_segments/dv_bounds 静默丢 A 弧段）。字面迁移会改变元素计数与坐标值——
   属行为差异，违反本计划硬约束「格式化差异允许、行为差异禁止」。否决证据
   五类已归档 bug.md §434。真正统一需把 dv 扩成富场景图（新计划，另立）。

验证：`dxf_codec` 全绿 + 金标审查记录在案（本批落地 = 矩阵内核去重，零金标字节
变化；金标 diff 为空，无需逐案审查）。批 3 单独 commit。

## 四、明确不做（写进计划防止再盘点）

- hub_trust base64：§433 判例。
- COLR/SDF/hub_glyph_flatten：字体管线语义归一化，非重复。
- gui_svg `svg_arc_to`：F.6.5 定点弧唯一实现，保留（hub_gpath 目前无弧入口，
  若未来要加，应以 svg_arc_to 为蓝本而非另写）。
- hub_imagedoc IMGE_MA..MF：元素内嵌布局。
- hex ×12 / UTF-8 ×6 / XML 属性扫描 ×12+：文本原语族，另立计划。

## 五、风险与回归策略

- 每批独立 commit，先相关子集（`bash tests/run.sh <filter>`）后全量
  （`bash tests/run.sh`，全量约 47min）。
- 金标：`tests/expected/` 下字节变化必须逐案审查；批 1/2 硬要求 diff 为空，
  批 3 允许格式化差异但逐案过目。
- 字节级判据：改动前后对同一输入跑 `doc_pipe_convert`，diff 输出。
- 回滚：每批一个 commit，revert 即回滚。

## 六、验收清单

- [x] 批 1：pdf 相关子集全绿，输出字节 diff 为空（eb3d086）
- [x] 批 2：svg/font 相关子集全绿，输出字节 diff 为空（deec733）
- [x] 批 3：dxf_codec 绿（矩阵内核去重落地，金标 diff 为空；批3.3 图层次迁移
      否决，证据 bug.md §434）
- [x] 全量 `tests/run.sh` 绿（2026-12-27：SCOPE=465，PASS 421 + FAIL 0 + SKIPPED 44，
      与 §433 基线守恒）
- [x] 若批 3 发现行为差异（非格式化），按 bug.md § 编号归档证据（§434 已归档）
