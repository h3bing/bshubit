# sdfmcp — SDF 几何内核（gbcadmcp 的 sdf_* 工具）

> 仓库：<https://gitee.com/h3bing/bshubit>
> 落点：`L6-app/agent/mcp/sdfmcp_lib.bs`（协议与全部工具；共享库，由 `gbcadmcp` 经 `caduni_lib.bs` 统一路由）
> 内核：`L4-domain/cad/hub_sdf.bs`（节点树、求值、投影/渲染、网格化、导出、历史）
> 门禁：`tests/cases/sdfmcp.bs` → `tests/expected/sdfmcp.out`（`bash tests/run.sh =sdfmcp`，93 条判线）+ `tests/cases/sdfmcp_fuzz.bs`（畸形操作表 / 协议行）
> 参考：sculta 的 `eval / inspect / tx / export` 四件套（本仓 `L6-app/agent/mcp/README.md` §四）

一句话：**大模型负责建模决策，SDF 内核只做几何求值与反馈**。模型写一张扁平的 JSON 操作表，
内核把它变成 SDF 树、求值、出图、出网格，并把读数原样交回去；一批操作要么全成、要么全退。

> 合并入口：独立 `sdfmcp` 服务端已退役，不再产出 `bin/sdfmcp`。本库的 7 个工具全部以 `sdf_` 前缀
> 并入 `bin/gbcadmcp`（`sdf_help`/`sdf_build`/`sdf_inspect`/`sdf_tx`/`sdf_export`/`sdf_render`/
> `sdf_dxf`），与 gbcadmcp 主工具、`step_*` 工具共用同一个 stdio 进程；共享库 `sdfmcp_lib.bs`
> 继续由 `gbcadmcp` 复用，库级测试直接调用 `sdfmcp_handle`。

---

## 一、怎么跑

```bash
# ① 构建统一入口（make mcp 一次建八个 MCP）
make gbcadmcp          # → bin/gbcadmcp（含 sdf_* 工具）

# ② 直接起服务（stdio，一行一条 JSON-RPC）
bin/gbcadmcp

# ③ 用请求文件喂一遍
bin/gbcadmcp < requests.jsonl

# ④ 任意 MCP 客户端里挂（命令 + 参数）
# { "mcpServers": { "gbcadmcp": { "command": "<repo>/bin/gbcadmcp" } } }
```

开发期也可以不建二进制，直接用解释器跑同一份源码（统一入口自 `caduni_lib` 路由）：

```bash
bin/bshost L6-app/agent/mcp/gbcadmcp.bs --run
```

`bin/gbcadmcp` 用 `--no-arena` 构建：它是**长驻进程**，arena 模式下 `hub_free` 是
no-op，逐行请求的缓冲会永久堆积（实测 3000 条 `tools/list` 从 4.9 MB 涨到 2.48 GB；
`--no-arena` 下同负载 3.9 MB）。运行期开关走 `config/mcp.json`：`log_gbcadmcp=1` 把
每条请求的方法/工具/耗时打到 stderr；`autosave_gbcadmcp=<path>` 在每次提交后把世界与
id 表写盘（默认关）。`sdfmcp_lib` 的库级日志/自动落盘读取同一组 `gbcadmcp` 配置键。

协议：MCP `2024-11-05`，提供 tools / resources / prompts，一行一条 JSON-RPC，
`id` 支持整数与字符串，通知（没有 `id` 键）不回包。`initialize` 的 `instructions` 里带了最短用法。

---

## 二、交互设计：为什么是「操作表 + 回执」

大模型最容易写对的是**扁平列表 + 字符串引用**，不是嵌套括号或带状态的命令序列：

```json
{"ops": [
  {"op": "sphere", "id": "ball", "r": 1},
  {"op": "box", "id": "cube", "h": [0.6, 0.6, 0.6], "round": 0.1},
  {"op": "union", "id": "body", "a": "ball", "b": "cube"},
  {"op": "translate", "id": "moved", "a": "body", "v": [2, 0.5, 0]},
  {"op": "material_add", "id": "red", "color": [0.9, 0.2, 0.2]},
  {"op": "material", "id": "shown", "a": "moved", "mat": "red"},
  {"op": "model", "root": "shown", "name": "part"}
]}
```

规则：

- 每个操作一个对象，`op` 是名字；节点操作可以写 `id`，后面的操作按 id 引用。
- 不写 id 也有自动名 **`n<节点下标>`**（回执里逐条列出）。
- `a` / `b` / `root` 同时收 **id 字符串**或**节点下标**；`mat` 收材质 id 或下标。
- id **写一次就不能重定义**（要重来就 `tx undo` 或 `build mode=replace`）。
- 2D 图元（`circle2` / `box2` / `segment2` / `ngon2` / `ring2`）无限长于 Z，
  用 `extrude` / `revolve` 变 3D。

---

## 三、七个工具

| 工具 | 作用 | 关键参数 |
|---|---|---|
| `help` | 手册：流程、全部操作与字段、约定、示例 | `topic=all\|workflow\|ops\|schema\|example`、`op=<名字>` |
| `build` | **整批应用**操作表；回执带版本、made id、计数、包围盒 | `ops`（必填）、`mode=append\|replace`、`dry_run`、`verbose` |
| `inspect` | 只读反馈 | `what=summary\|tree\|bounds\|models\|materials\|node\|distance\|closest\|ray\|validate\|history\|stats` |
| `tx` | 时间旅行与持久化 | `action=status\|checkpoint\|undo\|redo\|rollback\|clear\|reset\|compact\|save\|load`、`path` |
| `export` | 网格化 + 写文件 + 质量读数 | `path`、`format=obj\|stl\|stl_ascii\|ply\|glb\|svg\|hubsdf`、`res=4..256\|auto`、`mesh=auto\|weld\|tet\|dual\|dc`、`depth`、`normals`、`color`、`uv`、`check`、`mass` |
| `render` | 一帧 PNG / 多视图 / 环绕动图（MCP image content + 文件） | `w`、`h`（32..2048）、`mode=shaded\|silhouette\|depth\|section\|views\|orbit`、`quality=preview\|standard\|high\|ultra`、`env=studio\|outdoor\|night\|white`、`camera={eye,target,fov}`、`clip={n,d}`、`zoom`、`bvh`、`fast`（跳过软阴影/AO，预览用）、`path`；`views` 另有 `views=[...]`、`views_mode`、`invert`、`extent`；`orbit` 另有 `frames`、`fps`、`start_deg`、`sweep`、`direction`、`pingpong`、`easing`、`elevation(_end)`、`zoom(_end)` |
| `dxf` | 投影线条 → DXF（CAD） | `path`、`mode=silhouette\|section`、`views`、`res`、`steps`、`extent`、`margin`、`plane={n,d}` |

`inspect` 的细节：

- `tree`：`sdf_tree_print` 的 S 表达式 + `sdf_tree_validate` 的可达数/深度/孤儿数。
- `distance`：给 `point`，返回距离、内外、可选法线；`model` 可只测某个模型。
- `ray`：给 `from` + `dir`，返回命中、t、模型、节点、交点。
- `closest`：梯度下降最近点，返回表面点、**到查询点的欧氏距离**与表面处的 SDF 值。
- `node`：给 `id`，返回下标、元数、材质、alpha 与子树表达式。
- `validate`：`sdf_world_validate` 的 rc 和对象/值，附 rc 含义。
- `bounds id=<id>`：只量子树，用来定位「是谁飘在外面」；不给 id 就量整个世界与每个模型。

---

## 四、操作目录（51 个）

**图元**（可选公共字段：`c=[x,y,z]`、`mat`、`id`、`alpha`）：

```
sphere{r}                    box{h=[hx,hy,hz], round?}
torus{R, r}                  capsule{a=[x,y,z], b=[x,y,z], r}
plane{n?, d?}                cylinder{r, h}
ellipsoid{r=[rx,ry,rz]}       circle2{r}
box2{h=[hx,hy], round?}      cone{r1, r2, h}
hex_prism{r, h}              link{le, r1, r2}
segment2{a=[x,y], b=[x,y], r} ngon2{r, sides?, rot?}
ring2{outer, inner}          tri_prism{r, h}
```

**布尔**：`union{a,b}`、`smooth_union{a,b,k?}`、`subtract{a,b}`、`intersect{a,b}`、
`smooth_subtract{a,b,k?}`、`smooth_intersect{a,b,k?}`、`xor{a,b}`。

**变换**：`translate{a,v}`、`rotate{a,deg=[x,y,z],pivot?}` 或 `{a,rad=[x,y,z],pivot?}`、`scale{a,s,pivot?}`、`scale3{a,s=[sx,sy,sz],pivot?}`、
`mirror{a,n,d?}`、`matrix{a,m=[12 个数，行主序 3×4]}`、`offset{a,r}`、`shell{a,t}`、
`repeat{a,p}`、`extrude{a,h}`、`revolve{a}`。

**曲线**（采样成点列后展开为平滑胶囊链，只有最终并集登记 id）：
`polyline{points,r,closed?,k?}`（≤256 点）、`bezier{p0,p1,p2,p3?,r,segments?}`（无 `p3` 是二次，有是三次）、
`helix{radius,r,pitch?,turns?,segments?}`（绕 Y）。

**属性**：`material{a,mat}`、`clip{a,n,d?}`、`alpha{a,alpha}`。

**场景**：`model{root,name?,tag?,visible?,parent?,layer?}`、
`model{model,root?,...属性}`（改根/属性）、`delete_model{model}`、
`model_duplicate{model,name?}`、`model_instance{model,name?}`（共享子树）、
`material_add{color?,rough?,metal?,emissive?,id?}`、
`env{bg?,ambient?,sun?,sun_intensity?}`。

**参数化变量与数值表达式**：

- `let{id|name,v}`：定义批次级命名标量（`v` 本身也可引用已有变量或用表达式）；不产生几何节点，同名可覆盖。
- 所有数值字段（含向量元素、`array` 的 `count`/`step`/`start`）都可写成字符串表达式：`"$R"`、`"$R*2+1"`、`"($R+$H)/2"`、`"sqrt(16)+1"`；支持 `+ - * /`、括号、一元负号、常量 `pi` / `e` 与单参数函数 `sin` / `cos` / `sqrt` / `abs` / `deg` / `rad`。
- 变量只在单次 `build` 批次内存活，失败回退时一并丢弃；除零、未定义变量、非法表达式均在 `error.field` 点名字段。

**参数化宏**（展开为内核节点，布尔归约走 O(log N) 平衡树，不新增节点类型）：

- `array{a,count=N|[nx,ny,nz],step?,start?,mode=linear|radial,combine=union|smooth_union|intersect|subtract|none,target?,center?,axis=x|y|z,radius?,start_deg?,sweep?,k?,id?}`：
  `linear` 按 `step` 做一维或三维有限网格；`radial` 绕 `axis` 在 `count` 个等分角度上复制（`radius` 是相对 `center` 的径向偏移，`sweep` 默认 360°）。
  `combine=subtract` 时要求 `target`，计算 `target - union(instances)`；`combine=none` 且给了 `id` 时把实例命名为 `id_0..id_{N-1}`。
- `union_all{a=[...],b?=[...],id?}` / `intersect_all{a=[...],b?=[...],id?}`：平衡并 / 交，深度 O(log N)。
- `subtract_all{a,b=[...],id?}`：`a` 减去 `b` 的平衡并集，与串行 `subtract` 等价但深度从 O(N) 降为 O(log N)。

把尺寸收敛到 `let` 后，改一处 `R` 即可联动盘径、孔位分布与孔数：
`{"op":"let","id":"R","v":30}`、`{"op":"let","id":"D","v":"$R*0.76"}`、
`{"op":"cylinder","id":"disc","r":"$R","h":6}`、
`{"op":"cylinder","id":"bolt","r":3,"h":8,"c":["$D",0,0]}`、
`{"op":"array","a":"bolt","count":8,"mode":"radial","combine":"subtract","target":"disc"}`。

一个 8 孔法兰盘（固定分布半径）只需 3 条建模操作（中心孔 + 8 螺栓孔一次成型）：
`{"op":"cylinder","id":"disc","r":30,"h":6}`、
`{"op":"cylinder","id":"bolt","r":3,"h":8,"c":[23,0,0]}`、
`{"op":"array","a":"bolt","count":8,"mode":"radial","combine":"subtract","target":"disc","id":"flange"}`。

约定：Y 朝上；长度单位任意但全模型统一；`box h`、`cylinder/cone/hex h` 等是**半长/半高**；
`rotate` 的 `deg` / `rad` 都是**三轴分量的数组 `[x,y,z]`**（`deg` 用角度、`rad` 用弧度，二选一，`deg` 优先），
按 X→Y→Z 欧拉角旋转，不给 `pivot` 时绕**世界原点**（`help` 会回 warning）；平面与 `repeat` 让场景无界。

---

> `export` 的 `mesh=auto` 先试 `dual`：水密、无退化三角形、单壳时直接采用并跳过 `weld`；
> 否则再试 `weld` 并按「水密 → 无退化 → 单壳 → 面数少」比较两者，回执的 `tried` 逐条给出
> 实际候选的 `res`/`mesh`/`boundary`/`nonmanifold`/`shells`/`tris` 读数。
> `res=auto`（字符串）先从包围盒对角线估一个保守起点（`clamp(diag*0.4, 24, 64)`），
> 若 `check` 显示开放边、非流形边或多壳则自动升一档（×1.5，上限 96）重跑一次，回执带
> `"res_mode":"auto"` 与升档后的候选读数。
> `format=svg` 直接投影 SDF 输出矢量轮廓，不经过网格化；所有格式共用同一份已构建网格，`check`/`mass`/`bounds` 与写出文件严格一致，`res` 上限统一为 256。
> `render` 的回执元数据如实标注实际追踪路径（`"bvh":true|false`），默认走节点级 BVH。

## 五、闭环反馈：每次调用都有读数

`build` 成功回执（数字全部来自内核）：

```json
{"ok":true,"version":2,"committed":true,"mode":"append","applied":4,
 "outcome":{"nodes":2,"materials":2,"models":1,"root":1,"bounds":[[-1,-1,-1],[1,1,1]]},
 "state":{"nodes":2,"models":1,"undo":1,"redo":0},
 "made":[["ball","node",0],["red","material",1],["shown","node",1],["part","model",0]],
 "hint":"next: inspect what=tree|bounds|distance, render for a PNG, export for mesh numbers"}
```

`build` 回执里还可能有 `warnings`（不致命但值得看一眼）：例如 `rotate` 没给 `pivot`、
`alpha` 加在组合节点上；`unreachable` 不为 0 时 `unreachable_ids` 会点名。

`export` 回执（网格质量是调参的硬读数）：

```json
{"ok":true,"path":"/tmp/x.ply","format":"ply","mesh":"dual","res":12,"bytes":192586,
 "verts":608,"tris":1212,
 "check":{"degenerate":0,"boundary":0,"nonmanifold":0},
 "shells":1,
 "mass":{"volume":4.14203,"area":12.4937,"centroid":[...]},
 "bounds":[[-2.5,-0.5,-2.5],[2.5,0.5,2.5]]}
```

怎么用这张网：

- `boundary > 0` ⇒ 网格不水密：`weld`/`dual` 比 `tet` 好；`tet` 是三角形汤，边界边=边数。
- `nonmanifold > 0` ⇒ 层级过渡或多片表面：换 `res` 或简化布尔。
- `volume` 与包围盒对不上 ⇒ 朝向/自交有问题，先 `inspect what=validate`。
- `shells > 1` ⇒ 网格是闭合的，但由多个互不相连的壳组成（看起来就是「有空隙」）：
  需要一整块实体就用 `union` / `smooth_union` 把部件接起来。`notes` 会把这类读数翻译成一句话。
- `mesh` 字段是**实际写文件用的**网格：`obj`/`stl` 写出器固定 `weld`，要别的模式请用 `ply`/`glb`。
- `render` 给图，`inspect distance/ray` 给点线读数，`export mass` 给积分读数：三种反馈互补。
- `render` 的返回是 MCP `image` content；多模态客户端（如 LongCat）可以把这张图作为下一条
  消息回灌给模型，形成「建 → 看 → 改」的视觉闭环。这一步在客户端，不在 gbcadmcp sdf_* 工具。
- `render mode=views` 把 **front / top / side / iso** 四个正交视图拼进一张图（2×2；
  `views=[...]` 可换、`views_mode=silhouette|depth|shaded`）。`invert` 缺省按画法走：
  剪影反成白底黑形，`depth/shaded` 保持原色。`shaded` 会为**每个视图单独打一盏来自观察者一侧的灯**
  （渲染前后快照/恢复场景环境），否则背面视图全黑。
- `render mode=orbit`：相机轨迹动画，逐帧渲进 `HubVideo`，再编码成 **APNG 动图**，同时把第一帧当封面
  以 image content 返回。参数：
  - `frames` 2..240、`fps` 1..60（帧数越多越顺；整圈时末帧与首帧无缝相接）；
  - `start_deg` 起始方位、`sweep` 有符号扫角（默认 360）、`direction=ccw|cw` 定方向；
  - `pingpong` 往返、`easing=smooth` 缓入缓出；
  - `elevation` → `elevation_end`（仰角插值，可做螺旋）、`zoom` → `zoom_end`（距离插值，可做推拉）。
  `path` 必须是 .png/.apng。GIF/MP4 未接。
- `quality` 只填空：显式给了 `steps`/`samples` 就不覆盖；`env` 在渲染前后快照并恢复场景环境，
  `views` 模式自带走视图打光、忽略 `env`。
- `dxf` 是给 CAD 的矢量出口：`silhouette` 沿每个视图做正交投影，逐像素自己 trace，
  同时拿到**命中掩码、命中节点、精确深度** —— 外轮廓走行进方块，内部线取
  「相邻像素命中节点不同或深度跳变」；`section` 在给定平面上采样距离场并取零等值线。
  线段先按端点串成链、做三轮邻点平滑，再写成 R12 图元（长链 `POLYLINE/VERTEX`，两点链 `LINE`），
  所以不再是像素台阶；坐标是 `%.6f` 的浮点，不是整数。每个视图一层（`FRONT/TOP/SIDE/ISO`，剖切为 `SECTION`），
  文件里带 LAYER 表定义和 `$EXTMIN/$EXTMAX` 视图范围，CAD 打开即可用。
  本仓的 DXF 解码器可原样读回（ASCII 与二进制 DXF 均可），并可经 `dxf_to_svg` 按图层/颜色/线型/线宽渲染成 SVG（支持 LTYPE 自定义虚线与块内 BYBLOCK 继承）。
- 长会话里 `build` 加 `verbose=false` 可省掉全量 `made` 列表：自动 id 本来就是 `n<下标>`，
  显式 id 是模型自己写的。

---

## 六、出错回退：三层

1. **整批原子**：`append` 模式先在 `sdf_world_duplicate` 出来的影子世界里应用全部操作；
   `replace` 模式在一只全新世界里应用。任何一条失败就释放那份临时世界，原世界一个字节都没动，
   `version` 不变。回执点名 `op`（第几条）、`op_name`、`code`、`field`、`message` 和 `hint`。
2. **显式历史**：`append` 成功时 `sdf_world_checkpoint`（在旧世界上打点）再把历史栈搬进新世界；
   `tx action=undo|redo|rollback` 走 `sdf_world_undo/redo`。`tx action=checkpoint` 可手动加还原点，
   `tx action=clear` 清空历史，`tx action=reset` 换全新场景，`replace` 会重置历史。
3. **id 不被历史骗**：每个 id 存创建时节点的指纹（FNV-1a）。undo 之后旧 id 要么越界、
   要么指向被复用的下标，查询时都会明确回 `stale_ref`（提示 `tx redo` 或换新 id），
   而不是悄悄指到另一个形状上。失效的 id **可以重新定义**（新条目遮蔽旧条目），
   不必因为 undo 过就换名字。

`tx save` 会把会话 id 表写到 `<path>.ids` 旁挂文件，`tx load` 时只恢复在加载后的世界里
仍然有效的条目（指纹对得上）；`tx compact` 压缩不可达节点，**节点 id 全部作废**
（下标被重排），材质 id 仍有效，历史同时清空。

`dry_run` 走完整条应用与度量，然后还原：回执里 `committed=false`，`made` 里的 id **不是活的**。

---

## 七、边界与上限

- 一行请求上限 1 MiB；一批最多 **512** 个操作（宏 op 按 1 条计，展开后单条最多 **2048** 个实例/引用）；`let` 变量单批最多 **128** 个；会话符号表 **8192** 个 id。
- `res ∈ [4,256]`（或 `res="auto"`，见上）；`dc` 用 `depth ∈ [4,10]`。`render` 的 BVH 路径默认开启（`bvh=false` 可切回直接追踪做对照）。网格逐面按 SDF 值定向（`union`/`subtract` 的尖角、DC 的层级过渡处都按「沿法线两侧的 SDF 大小」判定），因此所有模式默认都算质量属性；`mass=false` 可显式关掉。
- `render` 尺寸 32..2048，`steps` 8..512，`samples` 1..4；`orbit` 2..240 帧、1..60 fps。
- `save/load` 是整个 SDF 世界的 blob（含撤销/重做历史），`load` 之后旧 id 全部作废。
- 一个进程 = 一个场景（要并行就起多个进程）；世界、符号表和 arena 常驻，大网格/大图会在回执里占一行的大 JSON。
- 渲染成本 ∝ 宽×高×steps：迭代用 `w=320,h=240,steps=64`，定稿再上 640+；导出成本 ∝ `res³` 的表面单元，
  调形用 `res=16..32`，交付再上 64+。实测本机 560×700、steps=144 的一帧约一分钟。
  节点级 BVH 已覆盖 `union` 与顶层 `subtract` 树（`subtract(union(A_i),B)` 等价展开为 `union_i(subtract(A_i,B))`），
  追踪热路径零堆分配、`union` 左子树命中即短路右子树；96×96 剪影在 20 齿齿轮上 739→21 ms、
  64 球阵列 1534→25 ms、64 孔通孔板 1203→365 ms（同机读数）。
  **着色阶段同样走 BVH**：法线只在命中的叶子子树上做中心差分，软阴影用 4 条绕太阳方向的
  偏移射线做 BVH 求交，AO 沿法线 4 个高度做「最近叶距离」查询（盒距下界剪枝）；`views`
  的着色投影也接入了 `sdf_project_bvh`。实测 446 操作 / 331 部件 / 975 节点 / 11 材质的
  机器人场景：560×720、steps=32 预览 259 s → 8 s（约 32×），1400×1750、steps=96 主视觉 78 s，
  1400×1400 四视图（steps=80）约 15 s。
- 每次成功 `build` 会复制一份世界再做还原点，超大场景要留意内存；`tx action=clear` 只清历史，不清场景。
- `build` 回执的 `outcome.unreachable` 是「从可见场景根到不了的节点数」，`unreachable_ids` 点名最多 8 个
  对应的 id：建了图元却忘了并进树时一眼就能看见。它**不是错误**（改模型根之后旧分支本来就会变孤儿），
  但值得看一眼。
- `alpha` 只对**被射线命中的叶子节点**可靠地参与合成；实测加在组合节点（union/subtract）上渲染无变化。
  要半透明，把 `alpha` 加在叶子图元上。
- 无界场景（平面/重复）没有包围盒，`bounds` 如实回 `null`；自动取景会退化，
  这时给显式 `camera`。

---

## 八、怎么测

```bash
bash tests/run.sh =sdfmcp       # 93 条判线：协议、回退、stale、dry-run、save/load、坏 .ids、全操作表、导出、渲染
bash tests/run.sh =sdfmcp_fuzz  # 3 个种子 × 60 个畸形操作表 + 13 条畸形协议行：请求必有响应、通知不回包、不崩溃
bash tests/run.sh =caduni       # 统一路由门禁（sdf_* 前缀与资源/提示词委托）
bash tests/scan.sh              # 全库静态扫描（新文件也在其中）
bin/bshost L6-app/agent/mcp/sdfmcp_lib.bs --check
```

## 九、共享库与交付

独立 `bin/sdfmcp` 已退役，`sdfmcp_lib.bs` 作为 `gbcadmcp` 的共享实现保留：

```bash
make gbcadmcp                # → bin/gbcadmcp（统一入口，含 sdf_* 工具）
make install                 # → /usr/local/bin/gbcadmcp；可 PREFIX=/opt DESTDIR=/tmp/pkg
bin/gbcadmcp --version       # gbcadmcp 0.1.0 (https://gitee.com/h3bing/bshubit)
bin/gbcadmcp --help
```

运行期配置（`config/mcp.json`）：

| 键 | 作用 |
|---|---|
| `log_gbcadmcp` | 非空/1 时每个请求往 **stderr** 打一行 `method/tool/毫秒`（stdout 只留协议） |
| `autosave_gbcadmcp` | 每次提交后把世界与 id 旁挂表写盘（默认关） |

协议能力：**tools / resources / prompts**。

- resources：`gbcadmcp://manual`、`gbcadmcp://tools`、`gbcadmcp://examples`（兼容 `gbcadmcp://help` 旧别名；统一入口 `gbcadmcp` 委派到主服务的资源列表）。
- prompts：`model_part{idea}`（`prompts/list` + `prompts/get`）。
- 请求带 `params._meta.progressToken` 时，`build` 每 16 条操作、`export`/`render` 的关键阶段会发
  `notifications/progress`。

**边界**：渲染与网格化是同步内核调用，单线程下收不到取消通知，`notifications/cancelled`
中断不了已经在跑的长任务；只能在两次调用之间取消。要真正可取消，需要线程或非阻塞传输层。

**`make gbcadmcp` 已用 `--no-arena`（真堆）构建交付件**：长驻进程必须让
每个请求的分配真正归还，而不是留在 arena 里。实测 3000 条 `tools/list`：arena 构建
2.48 GB，`--no-arena` 构建 3.9 MB。开发期手动重造同一条命令：

```bash
bin/bshost L6-app/agent/mcp/gbcadmcp.bs --no-arena -o bin/gbcadmcp
```

实测 `--no-arena` 下 93 条判线与 180 个坏输入同样通过。
