# HubSdf — SDF 几何内核

> 模块：`L4-domain/media/hub_sdf.bs`（2026-12-22 现状，约 4.5k 行）
> 门禁：`tests/cases/sdf.bs` → `tests/expected/sdf.out`（`bash tests/run.sh =sdf`）
>
> 一句话：**用节点树描述有符号距离场，场景里放 n 个模型，每个模型是一棵 n 层构造树；
> 同一套树既能求值/追踪，也能投影成图、转成网格、存盘和回退。**

---

## 一、九项能力对照

| # | 能力 | 落点（函数/结构） |
|---|---|---|
| 1 | 场景管理 | `sdf_world_*`、`HubSdfScene`、材质表、环境光、统计、校验 |
| 2 | 一场景 n 模型 | 模型表 `sdf_world_add_model` / `remove_model` / 可见位 / 标签 |
| 3 | n 层构造树 | 节点下标引用 + 并/平滑并/差/交 + 变换，深度上限 `SDF_MAX_DEPTH`=256 |
| 4 | 常用几何变换 | 平移、欧拉旋转、等比缩放、**镜像**、**非等比缩放**（可任意嵌套组合） |
| 5 | 任意方向投影 | `sdf_project`（正交）、`sdf_project_persp`（透视），各有 BVH 加速版 |
| 6 | 转 HubMesh | `sdf_to_mesh`（marching tetrahedra）、`sdf_to_mesh_weld`、`sdf_mesh_normals`、UV、OBJ/STL 导出 |
| 7 | 渲染为 HubImage | `sdf_render`、`sdf_render_bvh`，以及投影模式 2（着色） |
| 8 | 文档支持 | 本文件 + 模块头注释 + 每个函数的就地注释 |
| 9 | 回退 | `sdf_world_checkpoint` / `undo` / `redo` / `begin` / `commit` / `rollback` / `history_clear` |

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
| 20 | 并 `SDF_UNION` | a, b |
| 21 | 平滑并 `SDF_SMOOTH_UNION` | a, b, `k` |
| 22 | 差 `SDF_SUBTRACT` | a − b |
| 23 | 交 `SDF_INTERSECT` | a ∩ b |
| 24 | 平移 `SDF_TRANSLATE` | a, t |
| 25 | 等比缩放 `SDF_SCALE` | a, `p0`=s |
| 26 | 旋转 `SDF_ROTATE` | a, 欧拉角 |
| 27 | 镜像 `SDF_MIRROR` | a, 平面 `p0..p2` 法线 + `p3` 偏移 |
| 28 | 非等比缩放 `SDF_SCALE3` | a, `p0..p2`=sx/sy/sz |

约定：距离为正 = 点在体外，为负 = 在体内，单位与坐标一致。

### 2.2 场景（336 字节）

`HubSdfScene` 前 224 字节是**可快照状态**：节点切片、材质切片、根下标、背景色、
环境光、太阳方向/强度、模型表、build 缓存。后 112 字节是**历史**：撤销栈与重做栈
（每项存一个场景快照指针，上限 64 步）。

模型表每项 12 字节：`root@0`、`flags@4`（bit0 = 可见）、`tag@8`。
一个模型就是一棵构造树的根；`sdf_world_build` 把可见模型并成场景总根并缓存签名。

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

图元：`sdf_add_sphere/box/torus/capsule/plane/cylinder/ellipsoid`。
组合：`sdf_union/smooth_union/subtract/intersect`。
变换：`sdf_translate/rotate/scale/mirror/scale3`。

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

- 构造：`sdf_world_add_*`、`sdf_world_union/smooth_union/subtract/intersect`、
  `sdf_world_translate/rotate/scale/mirror/scale3`。
- 材质：`sdf_material_add/set/clone/remove/count/albedo_*/emissive`。
  删除材质会**重映射**所有节点里的材质下标。
- 模型：`sdf_world_add_model`、`model_count/root/tag/visible`、`set_model_*`、
  `remove_model`、`clear_models`、`model_bounds`、`model_translate/rotate/scale/mirror/scale3`、
  `model_duplicate`。
- 组合：`sdf_world_clone`、`sdf_world_import`、`sdf_world_duplicate`、`sdf_world_prune`。
- 环境：`sdf_world_env`。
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
| `sdf_render` | 针孔相机逐像素着色 | 无（可 2×2/4×4 超采样） |
| `sdf_render_bvh` | 同上 | 模型级 BVH |

投影 `mode`：`0` = 剪影（白/黑），`1` = 深度（近白远黑），`2` = 着色。
`steps` 是每线最多步数；`extent` 是正交视野半径。

BVH 有两种：`sdf_bvh_build` 是**模型级** AABB 树（叶 = 模型），
`sdf_bvh_build_root` 是**节点级**树（只把 `SDF_UNION` 摊平）。
无界模型（含平面）会让模型级 BVH 退化为直接追踪。

### 3.5 转网格与导出

```bs
let m: Ptr = sdf_to_mesh_weld(w, 16)        # res 4..64，顶点焊接
let nrm: HubSlice = sdf_mesh_normals(w, m)  # 逐顶点 SDF 梯度
let uv: HubSlice = sdf_mesh_uv_ex(m, 1, 0)  # 0 平面 / 1 球面 / 2 柱面
hub_mesh_free(m)

sdf_to_obj(w, 16, "/tmp/a.obj" as Ptr)
sdf_to_obj_uv_ex(w, 16, "/tmp/a.obj" as Ptr, 2, 1)
sdf_to_stl_binary(w, 16, "/tmp/a.stl" as Ptr)
```

管线：`sdf_to_mesh`（每个立方体拆 6 个四面体、按符号插值、用 SDF 梯度定外法线）
→ `sdf_to_mesh_weld`（位置哈希焊接、去退化三角形）→ 法线/UV → 文本或二进制输出。
导出走「临时文件 + rename」，失败不留半截文件。

### 3.6 序列化

- `sdf_world_save(w) -> HubSlice` / `sdf_world_load(blob) -> Ptr`：内存 blob。
- `sdf_world_save_file(w, path)` / `sdf_world_load_file(path, cap)`：文件，尾部带
  CRC32，读侧先校验再解析，写侧原子替换。

blob 布局（小端）：

```
u32 magic = 1397048881 (0x53454631)   u32 version = 1
u32 state_len = 224              u32 n（节点数）
u32 m（材质数）                   u32 k（模型数）
i32 root
8 × F32 环境（背景 r/g/b、环境光、太阳 x/y/z/强度）
n × 112B 节点 | m × 24B 材质 | k × 12B 模型
```

读侧有上限：节点 ≤ 1,000,000、材质 ≤ 100,000、模型 ≤ 100,000，且总长度必须与计数吻合。

### 3.7 构造树工具

```bs
let st: Ptr = ptr_calloc(3, 4)
let rc: I32 = sdf_tree_validate(ns, root, st)  # 0 正常；-1 越界；-2 有环；-3 太深
# st[0]=可达节点数，st[1]=最大深度，st[2]=孤儿节点数
let arity: I32 = sdf_tree_arity(ns, idx)       # 图元 0 / 变换 1 / 组合 2
sdf_tree_set_children(ns, idx, a, b)
let nr: I32 = sdf_tree_replace(ns, root, target, repl)  # 返回（可能更新后的）根
let buf: Ptr = ptr_calloc(1024, 1)
let len: I32 = sdf_tree_print(ns, root, buf, 1024)      # 嵌套 S 表达式，参数 1/1000 量化
```

### 3.8 回退（事务）

```bs
sdf_world_begin(w)        # == checkpoint：压入快照，清空重做栈
... 修改 ...
sdf_world_rollback(w)     # == undo：回到 begin 时
# 或
sdf_world_commit(w)       # 保留快照（它仍是一个撤销点），不额外做什么

sdf_world_undo(w)         # 1 成功 / 0 无历史 / -1 失败
sdf_world_redo(w)
sdf_world_history_depth(w)
sdf_world_redo_depth(w)
sdf_world_history_clear(w)
```

快照是**深拷贝**（节点、材质、模型三张表），最多保留 64 步；新快照会清空重做栈。
历史栈本身不在快照里，所以撤销/重做不会把历史一起滚回去。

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
  但读数会小于真实距离；等比缩放和刚体变换是精确的。
- **平面无界**：`sdf_bounds` 对含平面的树返回 `0`（并给 ±`SDF_FAR`）；模型级 BVH 会因此退化。
- **树深上限** `SDF_MAX_DEPTH = 256`：求值、打印、克隆、导入、校验共用同一上限。
- **网格分辨率** `res ∈ [4, 64]`：`res` 是每轴格数，采样点是 `(res+1)^3`；64 已很慢。
- **追踪参数**：`steps` 和 `tmax` 要按场景尺度给；距离场不精确（非等比缩放、平滑并）时要更多步。
- **共享子树**：克隆/导入按下标映射去重，两个模型可能共享同一棵子树；SDF 求值是只读的，安全。
- **节点只增不删**：`sdf_world_prune` 会保留世界根与**所有模型根**可达的节点并重映射模型根，
  删除节点后旧的节点下标即失效。
- 材质删除后旧下标失效；历史快照与当前场景互不共享节点存储。
