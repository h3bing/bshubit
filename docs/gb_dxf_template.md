# GB/T 制图模板与 DXF 导出（gbcadmcp）

`gbcadmcp` 的 `export format=dxf`（以及 `hub_scene_export(s, path, "dxf")` /
`hub_cad_dxf_export(m, path, axis)`）不再输出只有 0 层的裸线框，而是统一套用内置的
**GB/T 制图模板**：图层、线型、线宽、颜色、文字样式、图框和标题栏都按中国国家制图标准组织。

模板文件在仓库内：`resource/gb_dxf_template.json`；`L4-domain/cad/hub_cad_dxf.bs` 同时内嵌一份
同内容 JSON 作为回退，所以脱离仓库资源的独立二进制（`bin/gbcadmcp` / 分发件）同样可用。
运行期不依赖 Python、ezdxf 或外部字体文件；模板里的 `gbenor.shx` / `gbeitc.shx` / `gbcbig.shx`
是 DXF `STYLE` 记录声明的标准字体名，由打开的 CAD 软件按自身字体映射解析。

## 依据的国家标准

| 标准 | 采用要点 |
|---|---|
| GB/T 14689-2008《技术制图 图纸幅面和格式》 | 图纸幅面 A0 1189×841、A1 841×594、A2 594×420、A3 420×297、A4 297×210 mm；留装订边：a=25，c=10（A0/A1）/5（A2–A4） |
| GB/T 14690-1993《技术制图 比例》 | 标题栏比例栏预留；默认按 1:1 出图 |
| GB/T 14691-1993《技术制图 字体》 | 字体高度 1.8/2.5/3.5/5/7/10/14/20 mm；汉字用长仿宋体，字宽约 0.7h，汉字最小 3.5 mm；拉丁字母/数字用 A/B 型直体或 75° 斜体 |
| GB/T 14665-2012《机械工程 CAD 制图规则》 | 图线组别 2.0/1.0、1.4/0.7、1.0/0.5、0.7/0.35、0.5/0.25 mm，优先组 0.7/0.35；CAD 中数字/字母用直体 |
| GB/T 18229-2000《CAD 工程制图规则》 | 01–16 图层表、层色、线型、线宽；CAD 图层名用两位数字；尺寸文字/符号默认 3.5 mm、汉字 5 mm |
| GB/T 17450-1998 / GB/T 4457.4-2002《图线》 | 粗实线/细实线/细虚线/粗虚线/细点画线/粗点画线/细双点画线的基本线型与线素比例（12d/3d、24d/3d 等） |
| GB/T 10609.1-2008《技术制图 标题栏》 | 标题栏 180×56 mm（7 行×8 mm），含更改区、签字区、其他区、名称及代号区；粗、细实线分格，位于图框右下角 |

## 模板内容

### 1. 图层（GB/T 18229 01–16 + 系统 0 层）

| 图层 | 名称/用途 | 颜色 ACI | 线型 | 线宽 |
|---|---|---|---|---|
| 0 | 系统默认层 | 7 白/黑 | CONTINUOUS | 0.25 |
| 01 | 粗实线；剖切面的粗剖切线（模型剪影默认层） | 7 白/黑 | CONTINUOUS | 0.70 |
| 02 | 细实线；细波浪线；细折断线；图框细线与标题栏细线 | 3 绿 | CONTINUOUS | 0.35 |
| 03 | 粗虚线 | 2 黄 | GB_DASHED_THICK | 0.70 |
| 04 | 细虚线 | 2 黄 | GB_DASHED | 0.35 |
| 05 | 细点画线；剖切面的剖切线 | 1 红 | GB_CENTER | 0.35 |
| 06 | 粗点画线 | 32 棕 | GB_CENTER_THICK | 0.70 |
| 07 | 细双点画线 | 6 洋红 | GB_PHANTOM | 0.35 |
| 08 | 尺寸线、投影连线、尺寸终端与符号（细实线） | 7 | CONTINUOUS | 0.35 |
| 09 | 参考圆、引出线和终端（如箭头） | 7 | CONTINUOUS | 0.35 |
| 10 | 剖面符号 | 3 | CONTINUOUS | 0.35 |
| 11 | 文本（细实线） | 3 | CONTINUOUS | 0.35 |
| 12 | 尺寸值和公差 | 2 | CONTINUOUS | 0.35 |
| 13 | 文本（粗实线） | 7 | CONTINUOUS | 0.70 |
| 14–16 | 用户选用 | 7 | CONTINUOUS | 0.35 |

### 2. 线型（GB/T 17450）

模板声明 `CONTINUOUS` 与按线宽 `d` 计算的线素序列：

- `GB_DASHED`：细虚线 12d / 3d（d=0.35 → 4.2 / -1.05 mm）；
- `GB_DASHED_THICK`：粗虚线 12d / 3d（d=0.70 → 8.4 / -2.1 mm）；
- `GB_CENTER`：细点画线 24d / 3d / d / 3d；
- `GB_CENTER_THICK`：粗点画线 24d / 3d / d / 3d（d=0.70）；
- `GB_PHANTOM`：细双点画线长段 + 双短段。

线型名用可读的 `GB_*`，每个 LTYPE 记录带 `72=65`（A 对齐）与各自的 49 线素长度。

### 3. 文字样式（GB/T 14691 / 长仿宋）

| STYLE | 字体 | 大字体 | 宽度因子 | 用途 |
|---|---|---|---|---|
| `GB` | `gbenor.shx` | `gbcbig.shx` | 0.7 | 直体长仿宋（默认，`$TEXTSTYLE`） |
| `GB_ITALIC` | `gbeitc.shx` | `gbcbig.shx` | 0.7 | 75° 斜体长仿宋（需要斜体时选用） |

标题栏汉字字高 3.5 mm、图样名称字高 5 mm；模型剪影 TEXT 不强制字高，由调用方按 GB/T 14691
序列选择（1.8/2.5/3.5/5/7/10/14/20）。

### 4. 图框与标题栏（GB/T 14689 + GB/T 10609.1）

- 默认出 A3 横放图纸（420×297，装订边 a=25、其余 c=5）；模型包围盒超出 A3 内框时按
  A3 → A2 → A1 → A0 自动升幅（A0/A1 的 c=10），并保留 5 mm 图形留边；
- 图框位于图纸坐标系 `(0,0)–(w,h)`；模型剪影平移到内框中居中放置（不改变模型本身尺寸），
  `$EXTMIN`/`$EXTMAX` 覆盖整张图框；
- 图框：外框细实线（02 层），内框粗实线（01 层）；
- 标题栏固定在右下角内框处，180×56 mm，外框粗实线（01），内部分格细实线（02），
  文字在 11 层（文本细实线）：
  - 左 80 mm：更改区（标记/处数/分区/更改文件号/签名/年月日 + 3 行空白）与签字区
    （设计/审核/批准、标准化/工艺及签名、年月日），列宽 10、10、16、16、12、16，行高 8；
  - 中部 50 mm：材料标记区、阶段标记/重量/比例区、共张第张区、投影符号区；
  - 右部 50 mm：单位名称、图样名称、图样代号。
- 投影默认第一角画法（GB/T 14692，可省略符号）。

### 5. DXF 输出结构

输出为 R12（`AC1009`）ASCII DXF，内容包括：

- 开头 `999` 注释：模板名称/版本和所依据国家标准列表；
- `HEADER`：`$ACADVER=AC1009`、`$INSUNITS=4`（mm）、`$MEASUREMENT=1`（公制）、
  `$LTSCALE=1.0`、`$TEXTSTYLE=GB`、`$DIMTXT=3.5`、`$DIMASZ=3.5`、`$EXTMIN/$EXTMAX`；
- `TABLES`：`LTYPE`、`LAYER`（含 370 线宽）、`STYLE`；
- `ENTITIES`：图框/标题栏实体 + 模型剪影 `LINE` 实体（默认落 `01` 粗实线层），
  标题栏文字为 `TEXT` 实体（样式 `GB`，层 `11`）。模型剪影平移居中到内框，图框和标题栏
  固定在图纸坐标 `(0,0)–(w,h)`。

投影视图（`axis`）：`0` = YZ 侧视，`1` = XZ 正视，`2` = XY 俯视（默认）。只输出轮廓
**剪影边**（相邻面在投影方向一正一反）与网格边界边，不输出平面内部边。

## 模板文件格式与覆盖方式

`resource/gb_dxf_template.json` 是纯 JSON，可修改后重新运行导出即生效（优先读当前工作目录的
`resource/gb_dxf_template.json`，其次 `<exe>/../resource/...`、`<exe>/resource/...`，都找不到时
使用 `hub_cad_dxf.bs` 内嵌的同内容回退）。主要键：

- `acadver` / `insunits` / `measurement` / `ltscale` / `textstyle` / `dimtxt` / `dimasz`；
- `default_layer`：模型剪影落层（默认 `01`）；
- `linetypes[]`：`name` / `description` / `pattern`（正段为画、负段为空）；
- `layers[]`：`name` / `description` / `color`（ACI）/ `linetype` / `lineweight`（mm×100）；
- `styles[]`：`name` / `font` / `bigfont` / `width` / `oblique` / `height`；
- `frame`：`enabled`、`outer_layer`、`border_layer`、`pad`、`sheets.order/sizes`（`code/w/h/a/c`）、
  `title_block`（`width` / `height` / `text_style` / `text_layer` / `lines` / `texts`）。

代码接口：`hub_cad_dxf_write(path, segs)`、`hub_cad_dxf_export(mesh, path, axis)`；
`hub_cad_dxf_set_template(path)` 可在测试或上层工具中临时指定另一份模板 JSON。

## 边界（明说）

- DXF 仍是剪影线框，不做隐藏线消除、剖切、尺寸标注/公差/粗糙度标注；
- R12 格式不支持现代 DXF 的完整对象模型；模板中的 `370` 线宽与 `STYLE` 字体名是给支持
  这些扩展组码的 CAD 软件读取的，老旧 R12 阅读器会忽略未知组码但不影响打开；
- `sdf_dxf` 工具仍是独立的 ray-march 投影，尚未迁移到本模板；
- 中文字符以 UTF-8 写入，现代 CAD 与 `hub_cad_dxf` 自身可读；若使用只认 ANSI_936 的旧版
  CAD，请在导入时选择 GBK/UTF-8 代码页。
