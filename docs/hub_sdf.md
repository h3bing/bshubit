# HubSdf — SDF 几何内核

> 模块：`L4-domain/media/hub_sdf.bs`（2026-12-22 现状，约 5.3k 行）
> 门禁：`tests/cases/sdf.bs` → `tests/expected/sdf.out`（`bash tests/run.sh =sdf`）
> 性能基准：`bash tests/sdf_bench.sh`（非门禁，读数随机器变化）
>
> 一句话：**用节点树描述有符号距离场，场景里放 n 个模型，每个模型是一棵 n 层构造树；
> 同一套树既能求值/追踪，也能投影成图、转成网格、存盘和回退。**

---

## 一、九项能力对照

| # | 能力 | 落点（函数/结构） |
|---|---|---|
| 1 | 场景管理 | `sdf_world_*`、`HubSdfScene`、材质表、环境光、统计、校验 |
| 2 | 一场景 n 模型 | 模型表 `sdf_world_add_model` / `remove_model` / 可见位 / 标签 / 名字 / 父子层级 / 层号 |
| 3 | n 层构造树 | 节点下标引用 + 七种组合 + 十一种变换/域操作，深度上限 `SDF_MAX_DEPTH`=256，成环拒绝 |
| 4 | 常用几何变换 | 平移、欧拉旋转、等比缩放、镜像、非等比缩放（可任意嵌套组合） |
| 5 | 任意方向投影 | `sdf_project`（正交）、`sdf_project_persp`（透视），各有 BVH 加速版 |
| 6 | 转 HubMesh | `sdf_to_mesh`（分块窄带 marching tetrahedra，res 4..256）、`sdf_to_mesh_dual`（对偶轮廓/surface nets）、`sdf_to_mesh_dc`（自适应八叉树对偶轮廓）、`sdf_to_mesh_weld`、`sdf_mesh_normals`、UV、质量检查、OBJ/STL/PLY/GLB 导出 |
| 7 | 渲染为 HubImage | `sdf_render`、`sdf_render_bvh`、投影模式 2（着色）、节点透明度合成，以及 SVG 矢量轮廓 `sdf_project_svg` / `sdf_project_persp_svg` |
| 8 | 文档支持 | 本文件 + 模块头注释 + 每个函数的就地注释 |
| 9 | 回退 | `sdf_world_checkpoint` / `undo` / `redo` / `begin` / `commit` / `rollback` / `history_clear`（事务可嵌套） |

---

## 二、数据模型

### 2.1 节点（112 字节，显式偏移）

所有几何都用**同一种节点**表示，存在一个 `HubSlice` 里（56 字节切片头 + 112 B/节点）。
组合与变换只存**子节点下标**；切片扩容只搬数据，下标语义不变，所以树可以任意深、
节点可以共享。

| 偏移 | 字段 | 用途 |
|---|---|---|
| 0 | `kind: U8` | 节点类型（见下表） |
| 1 | `flags: U8` | 保留 |
| 4 | `a: I32` | 组合/变换：第一子节点（-1 = 无） |
| 8 | `b: I32` | 组合：第二子节点（-1 = 无） |
| 12 | `mat: I32` | 材质下标（默认 0 = 场景默认材质） |
| 16/24/32 | `tx/ty/tz: F64` | 图元中心、平移量、胶囊端点 A |
| 40..64 | `p0..p3: F64` | 图元参数（半径/半长/端点 B/法线与偏移/缩放/镜像面） |
| 72/80/88 | `rx/ry/rz: F64` | 欧拉角（弧度，X→Y→Z） |
| 96 | `k: F64` | 平滑并的过渡半径 |
| 104 | 保留 | |

节点类型：

| 值 | 类型 | 参数 |
|---|---|---|
| 1 | 球 `SDF_SPHERE` | 中心, `p0`=半径 |
| 2 | 圆角盒 `SDF_BOX` | 中心, `p0..p2`=含圆角的半长, `p3`=圆角 |
| 3 | 环 `SDF_TORUS` | 中心, `p0`=主半径, `p1`=管半径（绕 Y） |
| 4 | 胶囊 `SDF_CAPSULE` | 端点 A/B, `p3`=半径 |
| 5 | 平面 `SDF_PLANE` | `p0..p2`=归一化法线, `p3`=偏移 |
| 6 | 圆柱 `SDF_CYLINDER` | 中心, `p0`=半径, `p1`=半高（绕 Y） |
| 7 | 椭球 `SDF_ELLIPSOID` | 中心, `p0..p2`=三轴半径 |
| 8 | 2D 圆 `SDF_CIRCLE2` | 中心（XY）, `p0`=半径，Z 方向无限 |
| 9 | 2D 圆角矩形 `SDF_BOX2` | 中心（XY）, `p0/p1`=含圆角半长, `p2`=圆角，Z 方向无限 |
| 10 | 圆台 `SDF_CONE` | 中心, `p0`=底半径, `p1`=顶半径, `p2`=半高（沿 Y） |
| 11 | 六棱柱 `SDF_HEX_PRISM` | 中心, `p0`=边心距, `p1`=半高（沿 Y） |
| 12 | 链环 `SDF_LINK` | 中心, `p0`=直线段半长, `p1`=主半径, `p2`=管半径（XY 平面） |
| 13 | 2D 线段 `SDF_SEG2` | 端点 A(tx,ty) / B(p0,p1), `p2`=半径，Z 方向无限 |
| 14 | 2D 正多边形 `SDF_NGON2` | 中心, `p0`=半径, `p1`=边数, `p2`=旋转，Z 方向无限 |
| 15 | 2D 圆环 `SDF_RING2` | 中心, `p0`=外半径, `p1`=内半径，Z 方向无限 |
| 16 | 三棱柱 `SDF_TRI_PRISM` | 中心, `p0`=三角形参数, `p1`=半高（沿 Y） |
| 20 | 并 `SDF_UNION` | a, b |
| 21 | 平滑并 `SDF_SMOOTH_UNION` | a, b, `k` |
| 22 | 差 `SDF_SUBTRACT` | a − b |
| 23 | 交 `SDF_INTERSECT` | a ∩ b |
| 24 | 平移 `SDF_TRANSLATE` | a, t |
| 25 | 等比缩放 `SDF_SCALE` | a, `p0`=s |
| 26 | 旋转 `SDF_ROTATE` | a, 欧拉角 |
| 27 | 镜像 `SDF_MIRROR` | a, 平面 `p0..p2` 法线 + `p3` 偏移 |
| 28 | 非等比缩放 `SDF_SCALE3` | a, `p0..p2`=sx/sy/sz |
| 29 | 平滑差 `SDF_SMOOTH_SUBTRACT` | a, b, `k` |
| 30 | 平滑交 `SDF_SMOOTH_INTERSECT` | a, b, `k` |
| 31 | 异或 `SDF_XOR` | a, b（恰好在一个体内） |
| 32 | 偏移 `SDF_OFFSET` | a, `p0`=r（正外扩、负内缩） |
| 33 | 壳 `SDF_SHELL` | a, `p0`=厚度（`abs(d) - t`） |
| 34 | 重复 `SDF_REPEAT` | a, `p0..p2`=三轴周期（无限平铺） |
| 35 | 挤出 `SDF_EXTRUDE` | a（XY 轮廓）, `p0`=半高 |
| 36 | 旋转体 `SDF_REVOLVE` | a（XY 轮廓，x=半径 y=高度），绕 Y 轴 |
| 37 | 仿射矩阵 `SDF_MATRIX` | a, 3×4 矩阵（12 个 F64 槽；含剪切/镜像/任意朝向） |
| 38 | 材质覆盖 `SDF_MATERIAL` | a, `mat`=覆盖材质（几何透传，着色用覆盖材质） |
| 39 | 剖切 `SDF_CLIP` | a, `p0..p2`=归一化平面法线, `p3`=偏移；保留 n·x ≤ d 一侧 |

约定：距离为正 = 点在体外，为负 = 在体内，单位与坐标一致。

### 2.2 场景（336 字节）

`HubSdfScene` 前 224 字节是**可快照状态**：节点切片、材质切片、根下标、背景色、
环境光、太阳方向/强度、模型表、build 缓存。后 112 字节是**历史**：撤销栈与重做栈
（每项存一个场景快照指针，上限 64 步）。

模型表每项 64 字节：`root@0`、`flags@4`（bit0 = 可见）、`tag@8`、`name@12`（40 字节，
NUL 结尾）、`parent@52`（-1 = 根）、`layer@56`。一个模型就是一棵构造树的根；`sdf_world_build` 把可见模型并成场景总根并缓存签名。

材质每条 24 字节：`r/g/b/rough/metal/emissive`（F32）。

### 2.3 相机（88 字节）

针孔相机：位置、注视点、上方向、垂直视场角（弧度）、宽高比。`sdf_camera_init`
负责填默认上方向 `(0,1,0)`，`sdf_camera_fit` 按图像宽高比更新。

---

## 三、API 分组

### 3.1 裸场景（只有节点切片）

```bs
let sc: HubSlice = sdf_scene_new(16)
let s: I32 = sdf_add_sphere(sc, 0.0, 0.0, 0.0, 1.0)
let b: I32 = sdf_add_box(sc, 2.0, 0.0, 0.0, 0.5, 0.5, 0.5, 0.0)
let u: I32 = sdf_union(sc, s, b)
let t: I32 = sdf_translate(sc, u, 0.0, 1.0, 0.0)
let d: F64 = sdf_eval(sc, t, 1.0, 0.0, 0.0)
sdf_scene_free(sc)
```

图元：`sdf_add_sphere/box/torus/capsule/plane/cylinder/ellipsoid/circle2/box2/cone/hex_prism/link/segment2/ngon2/ring2/tri_prism`。
组合：`sdf_union/smooth_union/subtract/intersect/smooth_subtract/smooth_intersect/xor`。
变换：`sdf_translate/rotate/scale/mirror/scale3/offset/shell/repeat/extrude/revolve/matrix`；
属性：`sdf_material_override`（子树材质覆盖）、`sdf_clip`（剖切）。

### 3.2 世界（场景 = 节点 + 材质 + 模型 + 历史）

```bs
let w: Ptr = sdf_world_new(64)
let mat: I32 = sdf_material_add(w, 1.0 as F32, 0.2 as F32, 0.2 as F32, 0.5 as F32, 0.0 as F32, 0.0 as F32)
let s: I32 = sdf_world_add_sphere(w, 0.0, 0.0, 0.0, 1.0, mat)
let b: I32 = sdf_world_add_box(w, 3.0, 0.0, 0.0, 0.5, 0.5, 0.5, 0.0, mat)
sdf_world_add_model(w, s)
sdf_world_add_model(w, b)
let root: I32 = sdf_world_build(w)      # 之后 sdf_world_root(w) == root
sdf_world_free(w)
```

- 2D 轮廓来源：`sdf_world_add_path2` 把 `HubGPath`（8.8 固定点折线）按半线宽描边成
  胶囊并集，再配合 `sdf_world_extrude` / `sdf_world_revolve` 变成 3D。
- 构造：`sdf_world_add_*`、
  `sdf_world_union/smooth_union/subtract/intersect/smooth_subtract/smooth_intersect/xor`、
  `sdf_world_translate/rotate/scale/mirror/scale3/offset/shell/repeat/extrude/revolve/matrix`、
  `sdf_world_material_override`、`sdf_world_clip`。
- 材质：`sdf_material_add/set/clone/remove/count/albedo_*/emissive/rough/metal`。
- 不透明度：`sdf_set_node_alpha` / `sdf_node_alpha` / `sdf_world_set_alpha`。
  flags 字节编码为 `1 - flags/255`，所以旧 blob（flags=0）默认不透明。
  删除材质会**重映射**所有节点里的材质下标。
- 模型：`sdf_world_add_model`、`sdf_world_add_group`（空组）、`model_count/root/tag/name/visible`、
  `model_find_tag` / `model_find_name`、
  `model_parent/layer/effective_visible`、`set_model_*`、
  `remove_model`、`clear_models`、`model_bounds`、`model_translate/rotate/scale/mirror/scale3`、
  `model_duplicate`、`model_instance`（共享子树实例）、`model_set_material` / `model_material`（模型级材质覆盖）。
- 查询：`sdf_world_pick`（逐模型射线拾取）、`sdf_world_pick_bvh`（模型 BVH 加速，
  out 均为 t/模型/场景节点）、`sdf_world_closest`（梯度下降最近点，out = 点/距离）。
- 组合：`sdf_world_clone`、`sdf_world_import`、`sdf_world_duplicate`、`sdf_world_prune`。
- 环境：`sdf_world_env`。
- 查询/度量：`sdf_world_bounds`（可见模型并集包围盒）、`sdf_world_mass`（对偶网格化后算质量属性）、
  `sdf_world_focus`（相机自动框住场景）、`sdf_project_auto`（按包围盒自动定视野）。
- 统计/校验：`sdf_world_stats`（8 个 I32：节点/材质/模型/撤销/重做/根/build 有效/估算字节）、
  `sdf_world_validate`（根、材质下标、模型根、构造树、build 缓存）。

### 3.3 求值与追踪

```bs
let d: F64 = sdf_eval(ns, root, x, y, z)              # 距离
sdf_normal(ns, root, x, y, z, out)                    # 归一化梯度 → out[0..2]
sdf_raymarch(ns, root, ox,oy,oz, dx,dy,dz, tmax, steps, out)  # out[0]=t, out[8]=步数
sdf_trace(ns, root, ox,oy,oz, dx,dy,dz, tmax, steps, out)     # 额外 out[16]=命中节点
sdf_bounds(ns, root, out)                             # 1=有界（out 6×F64），0=无界/含平面
```

### 3.4 投影与渲染（都写进 `HubImage`）

| 函数 | 投影 | 加速 |
|---|---|---|
| `sdf_project` | 正交，任意视方向 + 上方向 | 无 |
| `sdf_project_persp` | 针孔透视（`HubSdfCamera`） | 无 |
| `sdf_project_bvh` | 正交 | 节点级 BVH |
| `sdf_project_persp_bvh` | 透视 | 节点级 BVH |
| `sdf_render_section` / `sdf_render_bvh_section` | 针孔相机 + 剖切面 | 后者用模型级 BVH |
| `sdf_project_section` / `sdf_project_persp_section` | 正交/透视 + 剖切面 | 无 |
| `sdf_project_svg` | 正交剪影 → SVG 轮廓 | 无 |
| `sdf_project_persp_svg` | 透视剪影 → SVG 轮廓 | 无 |
| `sdf_render` | 针孔相机逐像素着色 | 无（可 2×2/4×4 超采样） |
| `sdf_render_bvh` | 同上 | 模型级 BVH |

投影 `mode`：`0` = 剪影（白/黑），`1` = 深度（近白远黑），`2` = 着色。
阴影是软阴影（沿光线累积最小可见度得到半影）。
`alpha < 1` 的节点在 `sdf_render` 与投影/透视的着色模式（mode 2）里沿射线做前向 alpha 合成
（最多 6 层，`__sdf_ray_color`）；BVH 渲染路径仍按不透明处理。
着色材质用 `rough`（高光指数）与 `metal`（F0、高光染色与环境反射）；SVG 用 marching squares
把剪影掩码转成路径，每条线段一个子路径。
`steps` 是每线最多步数；`extent` 是正交视野半径。

BVH 有两种：`sdf_bvh_build` 是**模型级** AABB 树（叶 = 模型），
`sdf_bvh_build_root` 是**节点级**树（只把 `SDF_UNION` 摊平）。
无界模型（含平面）会让模型级 BVH 退化为直接追踪。

### 3.5 转网格与导出

```bs
let m: Ptr = sdf_to_mesh_weld(w, 16)        # res 4..256，顶点焊接
let dm: Ptr = sdf_to_mesh_dual(w, 16)       # 对偶轮廓：共享索引、水密、三角形更少
let am: Ptr = sdf_to_mesh_dc(w, 8)          # 自适应八叉树 DC：maxdepth 4..10
sdf_mesh_colorize(w, m)                    # 按最近图元的材质给顶点上色
let nrm: HubSlice = sdf_mesh_normals(w, m)  # 逐顶点 SDF 梯度（写进 PLY/GLB 的 NORMAL）
let uv: HubSlice = sdf_mesh_uv_ex(m, 1, 0)  # 0 平面 / 1 球面 / 2 柱面
let q: Ptr = ptr_calloc(5, 4)
sdf_mesh_check(m, q)                       # 顶点/三角形/退化/边界边/非流形边
let mp: Ptr = ptr_calloc(5, 8)
sdf_mesh_mass(m, mp)                       # 体积/质心/表面积
hub_mesh_free(m)
hub_mesh_free(dm)

sdf_to_obj(w, 16, "/tmp/a.obj" as Ptr)
sdf_to_obj_uv_ex(w, 16, "/tmp/a.obj" as Ptr, 2, 1)
sdf_to_stl_binary(w, 16, "/tmp/a.stl" as Ptr)
sdf_to_stl_ascii(w, 16, "/tmp/a_ascii.stl" as Ptr)
sdf_to_ply(w, 16, "/tmp/a.ply" as Ptr)       # 带顶点颜色的 ASCII PLY
sdf_to_glb(w, 16, "/tmp/a.glb" as Ptr)       # glTF 2.0 二进制（POSITION/COLOR_0/索引）
```

管线：`sdf_to_mesh`（按 8³ 块窄带跳过远离表面的块；每个立方体拆 6 个四面体、
按符号插值、用 SDF 梯度定外法线）→ `sdf_to_mesh_weld`（位置哈希焊接、去退化三角形）
→ 法线/UV → 文本或二进制输出。导出走「临时文件 + rename」，失败不留半截文件。

`sdf_to_mesh_dual` 是另一条出口（对偶轮廓/surface nets）：每个表面单元一个顶点
（12 条边交点的平均，再投影到表面），每条符号变化边一个四边形；单元→顶点用开放寻址
哈希，输出天然共享索引、水密，三角形数通常只有 marching tetrahedra 的三分之一左右。
同一单元里有两个分离表面片时它可能出现非流形顶点（`sdf_mesh_check` 查的是边级问题）。

`sdf_to_mesh_dc` 是自适应版本：八叉树按「与线性场的偏差」提前收叶，平坦区域用大单元、
特征处自动细分；每条符号变化边由最小的相邻单元认领，用点定位找边周围的叶子并去重。
输出是水密的（边界边 0），但在极少数单元含多片表面/层级过渡处可能出现非流形边，
导出前用 `sdf_mesh_check` 查看。

`res` 是每轴格数，采样点是 `(res+1)³` 的网格但只为表面附近的块求值；
`res=256` 在内存上仍是常数级（每块一个 729 点的缓存）。

### 3.6 序列化

- `sdf_world_save(w) -> HubSlice` / `sdf_world_load(blob) -> Ptr`：内存 blob。
- `sdf_world_save_file(w, path)` / `sdf_world_load_file(path, cap)`：文件，尾部带
  CRC32，读侧先校验再解析，写侧原子替换。

blob 布局（小端）：

```
u32 magic = 1397048881 (0x53454631)   u32 version = 4（读侧接受 v1/v2/v3/v4）
u32 state_len = 224              u32 n（节点数）
u32 m（材质数）                   u32 k（模型数）
i32 root
8 × F32 环境（背景 r/g/b、环境光、太阳 x/y/z/强度）
n × 112B 节点 | m × 24B 材质 | k × 64B 模型（v1 为 12B；v1/v2 读入时迁移）
u32 hd（撤销深度） u32 rd（重做深度）
hd 个撤销快照 | rd 个重做快照
```

每个历史快照：`u32 n m k` + 224B 场景状态 + 三张表（与主体同布局）。
v4 起撤销/重做历史随文件持久化；读入后 undo/redo 与保存前一致。

读侧有上限：节点 ≤ 1,000,000、材质 ≤ 100,000、模型 ≤ 100,000，且总长度必须与计数吻合；
根或任一模型根的树若有环/越界子引用，整份 blob 被拒绝。
v1 的模型表项只有 12 字节；v2 有名字但还没有层级字段。迁移时统一成 v3 布局：
v1 复制前 12 字节；v2 复制整项后把 `parent` 置 -1、`layer` 置 0（旧名字尾部被截断）。

### 3.7 构造树工具

```bs
let st: Ptr = ptr_calloc(3, 4)
let rc: I32 = sdf_tree_validate(ns, root, st)  # 0 正常；-1 越界；-2 有环；-3 太深
# st[0]=可达节点数，st[1]=最大深度，st[2]=孤儿节点数
let arity: I32 = sdf_tree_arity(ns, idx)       # 图元 0 / 变换 1 / 组合 2
sdf_tree_set_children(ns, idx, a, b)            # 成环返回 -2 且不写入
let nr: I32 = sdf_tree_replace(ns, root, target, repl)  # 返回（可能更新后的）根
let buf: Ptr = ptr_calloc(1024, 1)
let len: I32 = sdf_tree_print(ns, root, buf, 1024)      # 嵌套 S 表达式，参数 1/1000 量化
```

### 3.8 性能设计

- **旋转节点预计算 sin/cos**：构造时把逆旋转的六个三角函数值存进节点的空闲 F64 槽，
  求值只做乘加；旧 blob 缓存全 0 时自动回退到按角度现算（格式不变）。
- **BVH 遍历零堆分配**：射线-盒区间按值返回（`HubSdfRange`），不再每个节点 `calloc`。
- **网格化窄带**：8³ 分块先测块中心距离，整块跳过；高 `res` 内存仍是常数级。
- **基准**：`bash tests/sdf_bench.sh`（非门禁）给固定工作量的读数，用于同日同机对比。

### 3.9 回退（事务）

```bs
sdf_world_begin(w)        # checkpoint + 事务深度 +1（可嵌套）
... 修改 ...
sdf_world_rollback(w)     # == undo 一层：回到最近一次 begin
# 或
sdf_world_commit(w)       # 深度 -1；快照保留为撤销点

sdf_world_undo(w)         # 1 成功 / 0 无历史 / -1 失败
sdf_world_redo(w)
sdf_world_history_depth(w)
sdf_world_redo_depth(w)
sdf_world_history_clear(w)
```

快照是**深拷贝**（节点、材质、模型三张表），最多保留 64 步；新快照会清空重做栈。
`sdf_world_save` / `sdf_world_save_file` 会把撤销与重做栈一起写进 blob（v4），
`sdf_world_load` 原样恢复；恢复前会校验快照的根/模型根与构造树，坏快照被丢弃并返回 -1。
历史栈本身不在快照里，所以撤销/重做不会把历史一起滚回去。
事务深度存在场景的 `reserved4` 字段里，并随快照一起回退：内层 rollback 只回到内层
begin，外层仍然打开。

---

## 四、使用示例：一个完整的小场景

```bs
import "core.bs"
import "L4-domain/media/hub_sdf.bs"

fn main() -> I32:
    let w: Ptr = sdf_world_new(64)
    let red: I32 = sdf_material_add(w, 1.0 as F32, 0.2 as F32, 0.2 as F32, 0.5 as F32, 0.0 as F32, 0.0 as F32)

    # 一个球 + 一个盒，盒被旋转后平移
    let ball: I32 = sdf_world_add_sphere(w, 0.0, 0.0, 0.0, 1.0, red)
    let cube: I32 = sdf_world_add_box(w, 0.0, 0.0, 0.0, 0.6, 0.6, 0.6, 0.1, red)
    let spun: I32 = sdf_world_rotate(w, cube, 0.0, 0.6, 0.0)
    let moved: I32 = sdf_world_translate(w, spun, 2.5, 0.5, 0.0)

    sdf_world_add_model(w, ball)
    sdf_world_add_model(w, moved)
    let root: I32 = sdf_world_build(w)

    # 渲染
    let cam: Ptr = ptr_calloc(11, 8)
    sdf_camera_init(cam, 1.0, 1.0, 7.0, 1.0, 0.5, 0.0, 45.0, 1.0)
    let img: HubImage = hub_image_create(256 as U32, 256 as U32, 3 as U8, 8 as U8, HUB_IMG_FMT_RGB as U8)
    sdf_render(w, cam, img, 96, 1)
    hub_image_free(img)

    # 转网格并导出
    sdf_to_obj(w, 32, "/tmp/scene.obj" as Ptr)

    # 回退：加一个模型再撤回
    sdf_world_begin(w)
    sdf_world_add_model(w, sdf_world_mirror(w, ball, 1.0, 0.0, 0.0, 0.0))
    sdf_world_rollback(w)

    sdf_world_free(w)
    ptr_free(cam)
    return 0
```

---

## 五、边界与注意事项

- **非等比缩放的距值是保守下界**：按各轴 `min(|s|)` 乘回，保证球体追踪不会越过表面，
  但读数会小于真实距离；等比缩放和刚体变换是精确的。偏移/壳/重复/挤出同样是保守或近似的距离场。
- **平面与重复无界**：`sdf_bounds` 对含平面的树返回 `0`（并给 ±`SDF_FAR`）；
  `SDF_REPEAT` 是无限平铺，包围盒恒为无界。模型级 BVH 会因此退化。
- **树深上限** `SDF_MAX_DEPTH = 256`：求值、包围盒、打印、克隆、导入、校验共用同一上限；
  超过上限时求值返回 `SDF_FAR`、包围盒返回 -1、校验返回 -3，不会爆栈。
- **环**：`sdf_tree_set_children` 拒绝写成环，`sdf_world_load` 拒绝带环的 blob；
  直接改裸内存仍可能造出环，先过一遍 `sdf_tree_validate`。
- **网格分辨率** `res ∈ [4, 256]`：块窄带让远处块只花一次求值，但表面附近的工作量仍随
  `res²` 增长；高分辨率下三角形数会很大，导出前先看 `sdf_mesh_check` 的读数。
- **追踪参数**：`steps` 和 `tmax` 要按场景尺度给；距离场不精确（非等比缩放、平滑并）时要更多步。
- **共享子树**：克隆/导入按下标映射去重，两个模型可能共享同一棵子树；SDF 求值是只读的，安全。
- **模型层级**：`parent` 只影响**有效可见性**（祖先隐藏则后代隐藏）与组织/层号；每模型的变换
  仍各自烘焙在自己的根上，不会从父模型继承。`sdf_world_set_model_parent` 拒绝成环。
- **节点只增不删**：`sdf_world_prune` 会保留世界根与**所有模型根**可达的节点并重映射模型根，
  删除节点后旧的节点下标即失效。
- 材质删除后旧下标失效；历史快照与当前场景互不共享节点存储。
- **坏输入**：`tests/cases/sdf_fuzz.bs` 对合法 blob 做固定种子的确定性变异（翻字节/截断）
  与纯随机输入，逐个喂给 `sdf_world_load`：接受或拒绝都可以，但**不得崩溃**；
  被接受的世界还要过一遍查询 API 再释放。`bash tests/run.sh =sdf_fuzz`。
