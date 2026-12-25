# 文档统一 IR 的路由与渲染缺口（2026-12-18 审查）

> 目标口径（用户 2026-12-18）：**每一种文档格式都能经统一内部表示路由到另一种
> 数据格式，必要的话能渲染出来**。本文件是这条目标的缺口账，不是完成声明。
> 读数都在 2026-12-18 的树上实测；改动过的门禁见文末「已修」。

## 一、现状读数（可复算）

| 项 | 读数 | 复算 |
|---|---|---|
| 文档格式注册数 | **55 行** | `grep -c 'DocFormatOps {' L5-pipe/doc_pipe.bs` |
| 文档 codec 文件 | **32 支** | `ls L4-domain/codec/document/*.bs \| wc -l` |
| 四种子可配对（DOC/MAP/表格/序列） | **50 支** | `doc_hub_matrix` 金标：`ok=50 empty=5 bad=0`（DOC 单种子时为 33） |
| 四种子都编不出 | **5 支** | svg/dxf/mermaid/ics/vcf（专属 schema，经 doc_pipe 投影仍可达） |
| 跨族转换 | **55/55 可达**（语义投影，2026-12-18） | `doc_route_safety`：json 源与 markdown 源各 `ok=55 exp=0 other=0`；五支专属壳 svg/dxf/mermaid/ics/vcf 已落地 |
| 任意根 kind 出图 | **已通** | `render_doc_pipe`：MAP / SEQ / TEXT / DXF / DOC 五种根 |

### 真实文件审查（2026-12-18）

在系统目录（`/usr/share`、`/usr/lib`、`/etc`、`/opt`、`/var/lib` + 仓库夹具）里按扩展名取样 44 份真文档，逐份喂给 `doc_pipe` 解码器（探针 `.scratch/doc_file_probe.bs`，未入库）：

- **42 份解出，2 份失败，且两份都是已记名的边界**：
  - `/usr/share/X11/xkb/rules/evdev.xml` 带 `<!DOCTYPE … SYSTEM "xkb.dtd">` ⇒ XML 支按设计整份明拒；
  - `tests/data/pdf/rich_locked.pdf` 需要口令 ⇒ PDF 支无口令回 0。
- 覆盖到的格式：markdown、rst、toml、yaml、ini、xml、json、csv、txt、pdf、docx、xlsx、pptx、odt、odp、html、svg（多数各 3 份）。
- ★**一处真缺口（已修，2026-12-18）**：三份 `/usr/share/doc/kbd/font-formats/*.html` 原先都解出 **0 个块** —— 它们是 1990 年代的 HTML 3.2 页面，标签是**大写**（`<HTML>`、`<P>`、`<H1>`），而解码器按字节比较小写标签。现在标签匹配走小写镜像、正文保留原大小写，三份分别解出 **2 / 3 / 11** 块（`html_inline` 另有 `hi.upper` 判据）。
- 2026-12-18 用入库工具 `tests/tools/doc_real_files.sh` 在 `/usr /etc /opt /var/lib` 上复跑（`DOC_PROBE_N=4`）：**ok=48 fail=1**，唯一失败是另一份带 `<!DOCTYPE … SYSTEM …>` 的 XML（`jeepney/tests/secrets_introspect.xml`），仍属已记名边界；没有新的真实文件缺陷。
- JSON 根放宽为任意值（RFC 8259）后，`/usr/share` 下 5 份**数组根**的真实 JSON（cmake 的 MSBuild FlagTables）由拒转收；
- XML 的 DOCTYPE 策略 2026-12-18 收紧为两档后，`/usr /etc /opt /var/lib` 复跑 **ok=49 fail=0**（此前两份带外部 DTD 的 XML 均被整份拒收）。
- 再扩到 `/root /snap /var /opt`（`DOC_PROBE_N=4`）：**ok=91 fail=3**，三条失败分别是 `.temp` 里自产的序号错 SRT、带 STYLE 块的 VTT（VTT 支已记名明拒 STYLE）、以及带口令的 PDF —— 没有新的外部文件缺陷。
- 密度提到 `DOC_PROBE_N=12`：`/usr /etc /opt /var/lib` **ok=119 fail=0**；`/root /snap /var /opt` **ok=214 fail=11**，11 条全是自产字幕边界件（双 BOM、序号错、VTT 的 STYLE/META/REGION/XTIMESTAMP）与两份带口令 PDF，无外部文件的新缺陷。
- 300 份系统 `.json` 逐份过严格 `json`：**270 解出、30 拒**。抽查被拒的都是 JSONC（tsconfig 一族，带尾逗号/注释）—— 同一个文件换 `jsonc` 行**立即解出**（实测 `has-symbols/tsconfig.json`，143 字节、3 个顶层键）。这是格式分派的预期行为，不是 json 的缺陷。
- 79 份系统 YAML 全数解出（无空文档）。
- 300 份系统 XML：初测 **23 ok / 277 fail**，根因是 `xml:lang` 的 `xml` 前缀被当未声明；补上规范预定义绑定后 **300/300 全解**（`xml_ns` 增 `ns.xmlpre` 判据）。
- 网络不稳定时的替代：让模型自己按各格式规范手写样本（36 份：md/rst/adoc/org/tex/json/jsonc/json5/yaml/toml/xml/plist/csv/tsv/ini/env/properties/srt/vtt/mmd/dxf/svg/html/xhtml/txt/ndjson/jsonl/table_md/docjson/man/ipynb/mhtml/eml 等），36/36 全解。它不是独立实现，但也不是本仓编码器的产物。
- LongCat 端点可用时（`api.longcat.chat/openai/v1`，模型 `LongCat-2.6-Flash-Preview`）另让它独立生成 30 份样本：初测 28/30，两处失败都是真缺口（尾逗号后跟注释；JSON5 的 Unicode 无引号键与 `.5`），修后 **30/30**。
- 结论：解出的都是真实外部文件（含 112 KB 的系统 XML、57 KB 的 JSON、140 KB 的 PDF），没有出现「夹具友好、真实文件就崩」的形状；已知拒档与文档一致。下一步修 HTML 标签大小写不敏感，再扩样本。

`doc_hub_matrix` 的种子是 11 块的 DOC 树；各格式回读后的块数（保真度读数）：
docjson/markdown/mdx/txt/json/asciidoc/org **11** · docx 10 · roff/man/rtf 10 ·
pptx/odt/odp/fodt/fodp/epub 9 · commonmark/gfm 8 · rst/pdf 7 · html/xhtml/mhtml 6。
**有 8 支能原样保 11 块，其余在容器/样式/图形上丢块。**

## 二、根形状：统一 IR 目前不是一个形状

55 支格式实际落在三种根（内部还有各自的 schema）：

| 族 | 根 | 格式 |
|---|---|---|
| 文稿块族 | `DOC` | markdown/html/latex/rst/txt/commonmark/gfm/mdx/docx/pptx/pdf/docjson/xhtml/mhtml/roff/man/rtf/odt/odp/fodt/fodp/epub/asciidoc/org（**25 支**） |
| 键值/对象族 | `MAP` | json/yaml/toml/ini/xml/env/properties/rss/atom/ics/vcf/svg/mermaid/dxf（及表格族的 csv/xlsx/ods/fods，根同为 MAP 但 schema 是 `{columns,rows}`） |
| 序列族 | `SEQ` | table_md（SEQ-of-MAP）、ndjson、jsonl |

`doc_pipe_convert` 只做 `decode → IR → encode`，没有归一化。编码器各自校验根
kind/schema，不符就交回空切片。**同 kind 也不够**：`json → csv` 两边都是 MAP，
但 csv 要 `{columns,rows}`，实测同样失败。

### 缺口 A（路由，P0）

**2026-12-18 进展（语义层）**：`DocFormatOps` 增 `core`（`DOC_CORE_*` 语义形状声明）
与 `project_in`（返回根句柄的投影入口），48 行全部声明；`doc_pipe_convert` 变为三级：
原生 → 语义投影 → 结构兜底，`doc_last_route()` 可回读走了哪级。`doc_route_stage`
钉住各投影路径，`doc_route_safety` 对两个源 × 48 目标做安全矩阵（现 `ok=48 exp=0`）。
通用投影 `doc_project_{prose,tree,list,table}` 在 `doc_normalize.bs`；五支专属壳
`dxf_project_in` / `mermaid_project_in` / `ics_project_in` / `vcf_project_in` /
`svg_project_in` 各在所属 codec 里。

**2026-12-18 进展（形状层）**：`doc_pipe_convert` 先试原模型，失败后按
`DOC → MAP → TABLE → SEQ` 四种规范形状重试（投影在 `L4-domain/document/doc_normalize.bs`）。
实测已打通：json→markdown、csv→markdown、markdown→yaml、markdown→csv、
table_md→csv、dxf→markdown、markdown→ndjson（`doc_convert_matrix` 钉住非空）。

仍缺：
- **A1 语义保真**：投影保形状优先（如 markdown→yaml 是扁平的
  `blockN.type/level/text` 键值）。**表格抽取与元数据映射已做**（2026-12-18）：DOC 里的
  `DOC_BLOCK_TABLE` 投影到 TABLE 时还原真实列/行；已知元数据键在 TREE→PROSE 落 META，
  markdown 编码把它们写成可见的粗体键值段。图形 facet 仍未做。
- **A2/A3 已通（2026-12-18）**：48 支目标从 JSON 与 Markdown 两个源全部可达；
  `svg`/`dxf`/`mermaid`/`ics`/`vcf` 由各自 codec 的 `project_in` 建专属根。
- **A4 表族互转已通**（table_md→csv 实测；csv/xlsx/ods/fods 经 TABLE 投影）。
- **A5 同 kind 不同 schema**：靠 TABLE/SEQ 候选绕过，仍无通用 schema 协商。
- **A6 静默空成功（已修，2026-12-18）**：`doc_pipe_convert` 曾在编码器交回空切片时
  返回 `DOC_ERR_OK` + 空串；现在返回 `DOC_ERR_EXPORT`（`doc_convert_matrix` 钉住）。

## 三、配对：解码和编码不是每支都成对

### 缺口 B（配对，P1）

- **B1 单边格式**：21 支不能从 DOC 种子编码（上表）；反向也各有单边：
  - `xlsx` 图形写侧 2026-12-18 已还原（`xdr:sp` + `custGeom` 回写 drawing 部件、
    工作表关系与内容类型；解码 1 → 编码 → 再解码仍是 1）；
  - `pdf` 不做字形轮廓（图像写侧 2026-12-18 复核**已在树上并有门禁**：JPEG 原样 + PPM 原始像素，`doc_formats_pdf_rich` 三张图写回再读）；`epub` 的图像与多章写侧 2026-12-18 已收
    （一级标题切章、IMAGE 文件进 OPF/ZIP）；
  - `csv` 未收 BOM/注释行/列对齐；`xml` 的 `xmlns` 编码侧不重现。
- **B2 行内样式（2026-12-18 收口）**：DOC 树有 run 样式位，markdown / html /
  latex / rst 四支解码侧都已产 run（markdown 的 `**bold**` / `*italic*` /
  `` `code` `` / `~~strike~~`；HTML 的 b/strong/i/em/code/u/s/sub/sup；LaTeX 的
  textbf/emph/textit/texttt/underline；reST 复用 rst_inline tokenizer 的
  literal/strong/em）。均只做一层不嵌套；渲染侧已画粗体/下划线/删除线（C2），
  斜体仍未做。
- **B3 往返非逐字节（有意规范形）**：xml（命名空间声明）、latex/rst（定界行）、
  mermaid（缩进/注释/链式写法）、dxf（组码空白/行尾）、pdf/docx/pptx（版面重排）。
- **B4 配对判据只覆盖 DOC 种子**：`doc_hub_matrix` 现在对非空编码强制「必须可解码」，
  但 21 支没有 DOC 路径，只能靠各自的 `tests/cases/<格式>.bs`；2026-12-18 补了
  `yaml_codec` / `toml_codec` / `ods_roundtrip`（ODS+FODS）三支专属案。

## 四、渲染：能出像素，但语义还不全

`renderdocpipe` 2026-12-18 新增通用树排版：DOC 根走块级布局，mermaid 走流程图，
其余根按缩进树展开 ⇒ **任何格式的模型都能出图**。`render_doc_matrix` 进一步对**四种种子**（DOC / 通用 MAP / 表格 / 记录序列）
逐格式 encode→decode→出图：**49 支出图、0 失败**；只剩 5 支专属 schema 目标
（svg/dxf/mermaid/ics/vcf）没有原生种子，由根 kind 的通用性判据覆盖。但：

### 缺口 C（渲染，P1）

- **C1 图形块光栅化（2026-12-18 已修）**：`DOC_BLOCK_FIGURE` 经 `dv_to_svg` →
  `svg_render` 光栅到 256×256 RGBA，再按内容宽缩放贴进画布（`render_doc_pipe`
  断言高度 > 500）；`doc_layout_to_svg` 的导出也改为内嵌真实矢量（盒的 runs 槽
  存 IR 句柄，`doc_layout` 判据钉住路径文本）。`EMBED` 仍只有可见占位 `[embed]`。
- **C2 富文本样式（2026-12-18 收口）**：run 链按区间表拆分进排版，粗体双描、
  斜体按行剪切、下划线与删除线画横线（`render_doc_pipe` 用墨量差与像素签名钉住）。
- **C3 非 DOC 根现在按语义分档（2026-12-18 部分收口）**：`{columns,rows}` 与
  SEQ-of-MAP 画真表格（CSV/XLSX/ODS/NDJSON/table_md），`SVG` 根按 width/height
  纵横比直接光栅化（`svg_render_ir`），`DXF` 根把实体语义（LINE/CIRCLE/ARC/ELLIPSE/
  LWPOLYLINE/SPLINE/TEXT/MTEXT/SOLID/3DFACE/INSERT/HATCH/DIMENSION/LEADER/XLINE/RAY/
  网格/MESH 等，含图层色/线型/线宽、LTYPE 自定义虚线与块内样式继承）转 SVG 后光栅化，`FIGURE` 真光栅化，`EMBED` 的 `image/*` 资产按图像块绘制；
  其余（JSON/XML）仍按缩进树展开
  （标量同行显示 `key: value`、序列项带 `- ` 前缀）。
- **C4 画布上限**：高度上限 20000 px（配置 `max_height`），超长文档截断；无分页。
- **C5 图像来源（2026-12-18 部分收口）**：`DOC_BLOCK_IMAGE` 支持 `data:` base64 内联图
  （HTML/MHTML 常见形状，不读磁盘）；仍依赖文件路径的图在文件缺失时画【缺图】提示。

## 五、格式覆盖：项目与日常

已在 `G_DOC_OPS` 的：txt/md 全家/html/xhtml/mhtml/xml/json/jsonc/yaml/toml/ini/csv/tsv/
pdf/docx/xlsx/pptx/odt/ods/odp/fod*/rtf/epub/rss/atom/ics/vcf/asciidoc/org/latex/
rst/svg/dxf/mermaid/docjson/ipynb/json5/roff/man/env/properties/ndjson/jsonl/eml。

日常/项目常遇到而**没有**的（按用途分档）：

| 档 | 格式 | 说明 |
|---|---|---|
| **每天都会撞上** | `.msg` 邮件、`.webp` / `.heic` 图片 | `.eml`、`.ipynb`、`.jsonc`、`.json5` 已收；`.msg` 与图片域仍缺（图片只有 png/jpeg/gif/bmp/tiff/ico/pnm） |
| **旧工作流** | `.doc` / `.xls` / `.ppt`（OLE）、`.pages` / `.numbers` / `.key` | 二进制复合容器，需单独立项 |
| **媒体** | `.mp4` / `.mkv` / `.mp3` / `.flac` | 视频/音频域已有部分 IR，但没进文档管道 |
| **电子书/图形** | `.mobi` / `.azw3`、`.odg`、`.djvu`、`.chm` | |
| **数据/开发者** | `.parquet`、`.arrow`、`.proto`、`.sql`、`.graphql`、`.drawio`、`.vsdx` | parquet/arrow/proto 在 data codec 已有实现，但没注册进文档管道 |
| **扫描件** | 扫描 PDF/图片的 OCR | 全仓无 OCR；扫描件只能落 IMAGE 块 |

## 六、建议路线（按「不修会怎样」排序；2026-12-18 状态）

1. **P0 归一化层**（A1–A5）：**已落地**。`DocFormatOps` 增 `core`/`project_in`，
   通用投影四支 + 五支专属壳（svg/dxf/mermaid/ics/vcf），`doc_route_safety`
   两个源各 **49/49** 可达。剩余是语义保真（A1）。
2. **P1 渲染样式**（C2）：**已完成**。run 的粗/斜/下划线/删除线都进绘制；
   图形真光栅化已接（见第七节）。
3. **P1 配对收口**（B1–B4）：**已收口（2026-12-18）**。epub 图像与多章、xlsx 图形
   写侧、pdf 图像写侧都已还原；yaml/toml/ods/fods 已有专属案。PDF 字形轮廓按裁决不做。
4. **P2 日常格式**（五）：**部分**。`.eml`、`.ipynb`、`.jsonc` 已收；
   `.webp`/`.heic`、旧 Office、媒体、电子书、OCR 仍缺。
5. **P2 渲染语义**（C3）：**部分**。表格族、SVG、Mermaid、FIGURE 已语义化；
   JSON/DXF/XML 仍是树视图，`doc_layout_to_svg` 的图形导出仍是占位框。

## 七、本次已修（都有定向门禁）

- **跨族归一化重试**（`L4-domain/document/doc_normalize.bs` + `doc_pipe`）：
  直接编码失败后按 DOC → MAP → TABLE → SEQ 重试；`doc_convert_matrix` 新增
  json→markdown、csv→markdown、markdown→yaml、markdown→csv、table_md→csv、
  dxf→markdown 六条非空判据。
- `doc_pipe_convert` 空输出不再报成功（`DOC_ERR_EXPORT`；`doc_convert_matrix`）。
- `yaml` 的 SEQ 读写两侧已配对：写侧补 SEQ（数组此前被静默丢掉），读侧重写为
  MAP/SEQ 双块递归（含 `- key: v` 续行、序列套映射）；顶层序列仍以 MAP 根为契约，
  已记名。
- `json` 的 DOC 投影可解码回 DOC 根（`doc_hub_matrix`：`json 1 0` → `json 2 11`，
  `bad=1` → `bad=0`），并新增「非空编码必须可解码 + 三档守恒」两条断言。
- `renderdocpipe` 通用树排版（任意根 kind 出图）、富 run 聚合、
  `DOC_BLOCK_FIGURE` 真光栅化（`dv_to_svg` → `svg_render` → 缩放贴图）、`EMBED` 占位、
  表格族语义渲染（`{columns,rows}` 与 SEQ-of-MAP 画真表格，不再拆成键值树）
  （`render_doc_pipe`）。
- 新增 `yaml_codec` / `toml_codec` 两支专属案（映射、嵌套、序列套映射、标量类型、
  规范形往返与幂等、CRLF/注释归一、退化形状）；顺带修 `toml_encode` 在文档以节
  开头时多写的前导空行。
- 28 支文档 codec 头注补 `@support`（收/产/已记名未收项），DXF 另有完整的
  「支持范围 / ★暂不支持」块。

不在本文件声明的：上述缺口**都还没修**；已修的只有第七节。

## 八、TODO（逐项改进；完成一项把 `[ ]` 改 `[x]` 并记读数）

### P0 语义与真实文件

- [x] HTML 标签大小写不敏感（2026-12-18 已修：匹配用小写镜像、正文保留原大小写；系统三份大写页面 0 → 2/3/11 块）
- [~] facet 级语义核心：元数据 / 表格 / 图形按字段映射。**元数据与表格已通**（2026-12-18）：DOC→TREE 时 META 块另投影成 `meta.<key>`，TREE→PROSE 时已知元数据键落 META 且 markdown 不再丢弃它；表格块 ↔ columns/rows 双向；元素树里 `#text` 直接成段、`#name` 不进正文。**图形 facet 未做**
- [x] 嵌套 run 样式（2026-12-18）：markdown 组合位、HTML 样式栈、LaTeX 递归、reST 递归，四支文本格式都能把外层样式并进内层（如 `BOLD|ITALIC`）。独立 run 树仍未做，但语义已可达
- [~] 真实文件语料门禁：扫描器、探针与下载清单都已入库（`tests/tools/doc_real_files.sh`、`tests/tools/fetch_doc_samples.sh`、`tests/tools/doc_samples.tsv`、`tests/probe/doc_file_probe.bs`）；门禁化未做（外部 URL 可达性不该决定 CI 红绿）

### P1 IR 与渲染

- [x] `ir_validate`（2026-12-18 复核：`hub_ir.bs` 已有，`ir_gaps` 已钉「好树 0 错 / 坏树报错」；各格式根的专属 schema 仍未建）
- [x] 跨 arena 复制（2026-12-18：`hub_ir.bs` 已有 `ir_clone_subtree`；ipynb 的 markdown 格复制改用它，保留 tag / 富 run / 嵌套结构）
- [ ] MAP 键索引（A8）
- [x] 截断可观测（2026-12-18：超过 max_height 时画布底部画红线；`measure` 仍回真实总高）；**分页**仍未做
- [~] JSON / XML 的语义渲染：类型着色已做（2026-12-18：字符串绿/数字蓝/布尔紫/空值灰，`rdp.color.typed` 钉住）；折叠与交互式结构视图未做
- [x] 上下标渲染（2026-12-18：sub/sup 只做基线位移 ±4px，像素签名判据钉住）
- [x] run 颜色（2026-12-18：tag 的 8-11 位存 4 位调色板档，`hub_document` 的 `doc_run_style/color/tag` 统一位段；渲染器按档取 RGB，`rdp.run.color` 用 docjson 的 `s=257` 钉住）
- [~] HTML / LaTeX 行内链接与实体：HTML 实体已还原（2026-12-18，复用 `ox_unescape`）；LaTeX 的 `\& \_ \# \$ \{ \}` 已双向转义（`\%` 不收：注释行作为内容透传是既有语义）；行内链接未做

### P2 格式覆盖

- [ ] WEBP / HEIC 图像
- [ ] 旧 Office：.doc / .xls / .ppt
- [ ] 电子书：MOBI / AZW3 / DJVU / CHM
- [ ] MSG 与邮件附件
- [ ] OCR（扫描件）
- [ ] 媒体容器（mp4 / mkv / mp3 / flac）
- [ ] 流式 / 分块解析

### P3 编译器与工具链

- [ ] §432：C 保留字作变量名时声明/引用不一致
- [ ] 函数指针返回 view 的 codegen 限制
- [ ] view 参数写回与返回值赋值的交互（缓冲复用）
