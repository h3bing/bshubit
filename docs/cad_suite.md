# STEP/CAD 几何内核基准（cad_suite）

> 目的：把「逐特征 + 退化输入 + 布尔矩阵 + STEP 语料 + 可编辑 roundtrip + 尺度」
> 固化成一份**配置驱动、跨平台、可复核**的基准，给后续改进提供回归红线与能力边界。
> 不是「全绿声明」：基线里的非 pass 用例就是当前能力边界，改动后 `--gate` 会把
> 「基线 pass → 当前非 pass」判回归，把「基线非 pass → 当前 pass」报 FIXED。

## 组成

| 文件 | 作用 |
|---|---|
| `tests/tools/cad_suite.py` | 驱动：build/evaluate/export/STL 诊断/7 视角渲染/STEP 语料/roundtrip/baseline |
| `tests/tools/cad_mesh_diag.py` | 纯标准库网格诊断（悬垂边/非流形/翻转/重复/退化/分量/自交/共面重叠） |
| `config/cad_suite.json` | 服务、语料 glob、分组开关、视角、诊断上限、输出目录 |
| `tests/data/cad_suite_baseline.json` | 逐用例基线（状态 + 三角数/体积/面积/分量/水密/翻转/退化/标志） |
| `tests/cad_suite_gate.sh` | 门禁入口（source `tests/paths.sh`，无 env、无绝对路径，产物落 `.temp`） |
| `tests/tools/cad_suite_report.py` | 把 `report.json` 汇总成按类别的能力边界表 |

## 运行

```bash
# 全量（fast：build/evaluate/STL 诊断；输出 .temp/cad_suite/）
python3 tests/tools/cad_suite.py --fast

# 额外渲染 7 视角 PNG（front/right/back/left/top/bottom/iso）
python3 tests/tools/cad_suite.py --render

# 只跑匹配用例
python3 tests/tools/cad_suite.py --fast --only bool,step.cube

# 重写基线 / 从已有报告生成基线
python3 tests/tools/cad_suite.py --update-baseline
python3 tests/tools/cad_suite.py --update-baseline --from-report .temp/cad_suite/report.json

# 门禁：与基线比对
python3 tests/tools/cad_suite.py --gate --fast
bash tests/cad_suite_gate.sh
```

规则：项目根由脚本位置向上找 `config/paths.conf`；不使用环境变量；
不硬编码绝对路径；输出落 `TEMP_DIR`（默认 `.temp`）；二进制后缀按 `os.name` 判定；
服务/语料/开关来自 `config/cad_suite.json`（`--config` 可覆盖）。

## 判据

- **cad 特征用例**：build 成功（或按预期拒绝）、`evaluate` 三角数>0、水密、分量>0；
  STL 诊断的 `boundary_edges/nonmanifold_edges/flipped_edges/duplicate_tris/
  degenerate_tris/self_intersections/coplanar_overlaps` 必须为 0（自交对大网格按
  `tri_limit` 跳过并记 `skipped`）。
- **STEP 语料**：`inspect` 先判声明面数；0 面（只有曲面/曲线/样式）记 `empty`；
  有面但 `measure` 0 面/失败记 fail。`watertight/flipped_edges/degenerate_triangles`
  作为基线字段比对：水密 true→false、翻转 0→正数判回归。
- **roundtrip**：导出 STEP → `tree_import` → `evaluate`，要求水密且体积漂移 ≤1%。
- **gate**：基线 pass 当前非 pass = REGRESS（红）；基线非 pass 当前 pass = FIXED（黄）；
  体积漂移 >1% = DRIFT（黄）。崩溃若基线已有同状态不算新回归。

## 覆盖（config/cad_suite.json 的 groups）

- `extrude`：凸/凹/圆/椭圆/星形/剪切/负深度/退化轮廓；
- `revolve`：整周/半/1/4/270°/圆锥/圆环/X/Y 轴/3 段/跨轴/扁平平面的拒绝；
- `sweep`：直/45°/90°/U/斜/螺旋/闭合/凹轮廓/180° 回折/单点/重复点；
- `shell`：盒/柱/L/圆角盒/过厚；
- `chamfer_fillet`：盒 1/2/近极限 + 非盒拒绝；
- `boolean_matrix`：4 独立特征两两 × union/difference/intersection；
- `boolean_edges`：重叠/共面/面相切/棱相切/不相交/包含/嵌套/n 元/自布尔；
- `curved_boolean`：柱−盒、柱∪盒、双柱并/差、管∪盒、同轴回转并；
- `transforms`：X/Y/Z 旋转、缩放、负缩放、平移、双件/嵌套装配；
- `sequences`：挤出+圆角+壳、挤出+壳+圆角、挤出+倒角、布尔+壳；
- `mechanical`：**常见规则机械件 17 件**（板带孔/长圆孔/矩形槽、L/U 支架、法兰、垫圈、
  隔套、带法兰衬套、V 滑轮、齿轮、六角螺母、六角螺栓、V 块、T 槽板、沉孔盘、空心弯管）；
  优先单轮廓挤出/旋转轮廓，体积与解析值一致、水密、零自交/共面重叠；
- `scale`：mm/m/µm 三档的盒/壳/布尔；
- `validation`：未知特征/空树/NaN/Inf/负半径/空 bodies/超大 segments；
- `step_corpus`：`tests/data/step/*.step` 50+ 语料逐个 inspect/measure；
- `roundtrip`：盒+圆角、嵌套布尔、变换的可编辑 STEP 往返。

## 常见规则机械零部件（准确表达目标）

内核对**规则机械件**的推荐口径：平板/支架/齿轮/螺母等用 `extrude` + `holes`（单轮廓，
孔在 build 时桥接进外轮廓）或单条 `revolve` 轮廓（法兰/垫圈/隔套/衬套/滑轮/沉孔盘/阶梯轴）；
L/U/V/T 槽件把凹槽画进截面轮廓。这样绕开「平面×柱面」布尔残差，体积/水密/自交均可精确复核。
复杂自由曲面（B-spline/修剪曲面、多曲面相贯）暂按简化处理，不作为首版精确目标。

## 首版基线读数（2027-01-02）

- 175 个用例：**pass 140 / reject 24 / boundary 3 / empty 8 / fail 0**；
- 全量 `--fast` 实测 **77 秒**，`--gate` 回读 `regress=0 fixed=0 drift=0 restarts=0`；
- 45/45 两两布尔（`tests/cases/step_deep.bs` 口径）与 54 组矩阵拓扑全绿；
- `bash tests/cad_gate.sh` 9/9（8 个金标 + `cad.suite`）。

## 当前能力边界（基线非 pass 的类别）

> 读数随代码变化；以 `tests/data/cad_suite_baseline.json` 与
> `python3 tests/tools/cad_suite_report.py` 的现算为准。以下是首版基线的结论。

- **平面×柱面相贯的布尔残差**：`bool.extrude.revolve.union/difference/intersection`
  在盒顶/底平面与圆柱外侧相贯处可能出现 1 对自交（三角数与体积正确、水密/非流形/翻转均 0）。
  这是 BSP 在「共面/近共面 + 曲面细分」下的已知稳健性边界；耳切三角化已消除 union 的一例，
  difference/intersection 仍有残留。后续改进方向：平面-曲面相贯的精确排列/绕数分类，
  或在布尔后做一次自交清理（拆分/吸附）。
- **复杂 OCC 装配 STEP**：`step.B2HH6-14-A-84-CW`（14 实体、10 万三角）可解析/三角化，
  但 `flipped_edges≈4.2k`、`degenerate≈40`、`watertight=false`；作为曲面/装配朝向与退化面的
  量化目标。
- **非盒 chamfer/fillet**：明确拒绝（`axis-aligned box solids only`），不是静默坏网格。
- **空差集/空交集**：原子 `build` 保留旧树并报错（设计口径）；`evaluate` 前需先 `build` 成功。
- **零面 STEP 语料**：`cyl_ap214`/`dangling_ref` 只有曲面/曲线、无 `ADVANCED_FACE`，
  `measure` 记 `empty`（不是内核失败）；引用完整性用 `step_validate` 判。
  STEP 语料经 `gbcadmcp` 的 `step_inspect` / `step_measure` 执行（原独立 `stepmcp` 已退役）。

> AI生成
