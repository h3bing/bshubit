# imagemcp — 给大模型用的分层 SVG 图像 MCP

> 仓库：<https://gitee.com/h3bing/bshubit>
> 落点：`L6-app/agent/mcp/imagemcp.bs`（stdio 入口）+ `imagemcp_lib.bs`（协议与全部工具）
> 内核：`L4-domain/gui/hub_imagedoc.bs`（分层文档、元素、符号表、SVG 输出、光栅化、历史、存取）
> 门禁：`tests/cases/imagemcp.bs` → `tests/expected/imagemcp.out`（`bash tests/run.sh =imagemcp`，87 条判线）
> 兄弟件：`docs/sdfmcp.md`（同一套 eval / inspect / tx / export 交互，SDF 几何内核，已并入 `gbcadmcp` 的 `sdf_*` 工具）

一句话：**大模型负责构图决策，imagemcp 只做图像内核**。模型写一张扁平的 JSON
操作表，内核把它变成图层栈上的矢量元素、文本与位图，出 SVG、出 PNG、把读数原样
交回去；一批操作要么全成、要么全退。

---

## 一、怎么跑

```bash
# 直接起服务（stdio，一行一条 JSON-RPC）
bin/bshost L6-app/agent/mcp/imagemcp.bs --run

# 用请求文件喂一遍
bin/bshost L6-app/agent/mcp/imagemcp.bs --run < requests.jsonl

# 任意 MCP 客户端里挂（命令 + 参数）
# { "mcpServers": { "imagemcp": { "command": "bin/bshost",
#     "args": ["L6-app/agent/mcp/imagemcp.bs", "--run"] } } }
```

协议：MCP `2024-11-05`，提供 **tools / resources / prompts**，一行一条 JSON-RPC，
`id` 支持整数与字符串，通知不回包。`initialize` 的 `instructions` 里带了最短用法。

---

## 二、交互设计：为什么是「操作表 + 回执」

大模型最容易写对的是**扁平列表 + 字符串引用**，不是嵌套括号或带状态的命令序列：

```json
{"ops": [
  {"op": "canvas", "w": 640, "h": 360, "bg": "#101820"},
  {"op": "layer_add", "id": "sky", "name": "sky"},
  {"op": "rect", "layer": "sky", "x": 0, "y": 0, "w": 640, "h": 360, "fill": "#1d3557"},
  {"op": "circle", "layer": "sky", "id": "sun", "cx": 480, "cy": 90, "r": 48, "fill": "#ffd166"},
  {"op": "layer_add", "id": "fg"},
  {"op": "path", "layer": "fg", "d": "M0,360 L320,180 L640,360 Z", "fill": "#2a9d8f"}
]}
```

规则：

- 每个操作一个对象，`op` 是名字；图层与元素都可以写 `id`，后面的操作按 id 引用。
- 不写 id 也有自动名：图层 **`L<下标>`**、元素 **`e<下标>`**（回执里逐条列出）。
- `layer` 收 **id 字符串**或**图层下标**；`style` / `delete` / `update` 的 `id` 收元素 id
  或元素下标。图层的 `name` 在空闲时也会登记成 id 别名（`layer_add{name:"water"}` 之后
  可以直接 `layer:"water"`）。
- id **写一次就不能重定义**（目标还活着的时候）；目标删掉之后同名可以再用。
- 图层按 z 序叠放（`0` = 最底），层内元素按操作顺序绘制。

**颜色**统一是 `"#rrggbb"` / `"#rgb"` / `"#rrggbbaa"` / `"#rgba"` / 命名色（`red`、
`blue`、`orange`……）/ `none` / `[r,g,b(,a)]`。数组里只要有任何一个分量 > 1 就按
0..255 解释，否则按 0..1。

---

## 三、六个工具

| 工具 | 作用 | 关键参数 |
|---|---|---|
| `help` | 手册：流程、全部操作与字段、约定、示例 | `topic=all\|quick\|workflow\|ops\|schema\|example`、`op=<名字>` |
| `build` | **整批应用**操作表；回执带版本、made id、计数、墨迹包围盒、警告 | `ops`（必填）、`mode=append\|replace`、`dry_run`、`verbose`、`measure` |
| `inspect` | 只读反馈 | `what=summary\|layers\|elements\|element\|bounds\|svg\|history\|stats\|tree\|pixel`、`id`、`x`、`y` |
| `tx` | 时间旅行与持久化 | `action=status\|checkpoint\|undo\|redo\|rollback\|clear\|reset\|save\|load`、`path` |
| `export` | 写文件 + 读数 | `path`（必填）、`format=svg\|png`、`w`、`h` |
| `render` | 出 PNG（MCP image content），可选存盘 | `w`、`h`、`path` |

`inspect` 的细节：

- `summary`：画布尺寸、背景色、图层/元素/id 数、字节池、版本、撤销/重做深度。
- `layers`：每个存活图层的下标、名字、**全部 id**、可见性、不透明度、z 序、混合模式、
  模糊/亮度、渐变、元素数。
- `elements`：每个存活元素的下标、种类、所属图层、全部 id。
- `element id=<id|下标>`：几何字段 + 样式（填充/描边/线宽/不透明度/仿射矩阵）；
  `image` 元素另有目标框与 PNG 字节数，`text` 元素带内容与字号。
- `bounds`：渲染整份文档，给出**墨迹包围盒**与像素数（`ink:null` 表示全透明）。
- `svg`：整份文档的 SVG 文本（导出格式，可直接喂给别的工具）。
- `history` / `stats`：栈深度；逐层墨迹像素数。
- `tree`：一行式的文档树（画布 → 图层 → 元素），长会话里最省上下文的全局视图。
- `pixel x=.. y=..`：渲染后采样一个像素的 RGBA/十六进制（「这里到底是什么颜色」）。

---

## 四、操作目录（22 个）

**文档**

```
canvas{w?, h?, bg?}          # 画布 16..4096，bg 是背景色
import{path?|data?, layer?, name?, resize?}
                             # 解析任意 SVG：顶层 <g> 各成一层（id 变成图层 id，
                             # data-name 变成图层名），给了 layer 就全并进那一层。
                             # 文档为空时默认采纳 SVG 的 width/height（或 viewBox）。
                             # 样式继承、transform（含 matrix/skew）、百分比长度都按
                             # SVG 语义走；文本/渐变/滤镜等不支持的子树跳过并报数。
```

**图层**（公共可选字段：`id`、`name`、`opacity=0..1`、`visible`、`blend`、`blur`、
`brightness`、渐变组）

```
layer_add{name?, opacity?, visible?, at?, blend?, blur?, brightness?, gradient?}
layer_set{layer, name?, opacity?, visible?, blend?, blur?, brightness?, gradient?}
layer_del{layer}             # 连它的元素一起删
layer_move{layer, to}        # to = z 位（0 = 最底）
layer_clear{layer}           # 只删层里的元素
```

- `blend=normal|multiply|screen|overlay|add|subtract|darken|lighten|difference`
- `blur=0..64` 高斯近似；`brightness=-255..255`
- `gradient=<色>`、`gradient_to=<色>`（默认全透明）、`gradient_angle=度`（默认 90 = 上→下）、
  `gradient_radial=true`、`gradient_at=[x,y]`、`gradient_r=<半径>`；`gradient:"none"` 清除。
- 渐变图层铺满整层（不裁到层里的形状），所以它既能当背景，也能当蒙版/光晕：
  `gradient + blend=multiply` 渐暗，`gradient_radial + blend=screen` 光晕。

**图元**（公共可选字段：`id`、`fill`、`stroke`、`width`、`opacity`、
`at=[dx,dy]`、`rot=deg`、`scale=[sx,sy]`、`matrix=[a,b,c,d,e,f]`、
`fill2`、`fill_angle=deg`、`fill_radial`、`fill_at=[x,y]`、`fill_r`）

```
rect{layer, x, y, w, h, rx?, ry?}       circle{layer, cx, cy, r}
ellipse{layer, cx, cy, rx, ry}          line{layer, x1, y1, x2, y2}
polyline{layer, points}                polygon{layer, points}
path{layer, d}
image{layer, path?|base64?, x?, y?, w?, h?, opacity?}
                                       # 嵌入一张 PNG（= 任意 hub 渲染结果的像素）
text{layer, text, x?, y?, size?, fill?, id?, opacity?}
                                       # 真文本：TTF 字形渲染，y 是基线
paste{layer, path, format?, width?, max_height?, font?, bg?, x?, y?, w?, h?}
                                       # 文档文件 → 排版光栅化 → 位图元素
```

- `points` 两种写法都收：`[[x,y],...]` 或扁平的 `[x0,y0,x1,y1,...]`，最多 256 点。
- `path d` 支持 SVG 路径语法（M/L/H/V/C/Q/S/T/A/Z 及相对命令），建成时做一次廉价语法体检。
- `line` / `polyline` 没有填充：不给 stroke 时默认黑色描边，否则什么也画不出来。
- `polygon` / `path` 默认黑色填充，给了 `fill` 就覆盖。
- **元素渐变**：`fill` 起点色 + `fill2` 终点色。实现是「形状渲成蒙版 → 渐变逐像素
  乘蒙版 → 贴回图层」，所以仍按 z 位参与层内顺序，描边保持自身颜色；导出 SVG 写成
  `<defs><linearGradient/radialGradient>` + `url(#g<下标>)`。`fill2:"none"` 清除渐变
  （透明收尾用 `#rrggbb00`）。

**位图与文档**：`image` / `paste` / `import` 把「能渲成图的一切」接进文档
（详见下一节）。

**编辑**

```
style{id, fill?, stroke?, width?, opacity?, at?, rot?, scale?, matrix?}
delete{id}
duplicate{id, layer?, as?, at?, rot?, scale?}   # 复制到新槽位（新 id 用 as）
move{id, layer}                                # 把元素挪到另一层
update{id, x?, y?, w?, h?, cx?, cy?, r?, rx?, ry?, size?, text?, d?, points?, + 样式字段}
                                               # 原地改几何/文本/样式（种类不变）
```

元素只有一个 SVG 仿射矩阵 `[a,b,c,d,e,f]`：`at/rot/scale` 依次把 `T·R·S` 叠在
现有变换之前（与 SVG transform 列表同序），`matrix` 直接替换。导入的元素保留
完整的仿射（包括 skew）。

---

## 五、hub 数据 → 图片

| 数据 | 渲染路径 |
|---|---|
| 文档（markdown / html / json / csv / yaml / rst / latex …） | `paste`：L5 文档管道排版 → 光栅化 |
| 矢量文档（SVG / DXF / 图形块） | `import`：SVG 语义解析进图层结构 |
| 图像（PNG） | `image`：解码进图层；`export format=png` 反向出す |
| 任意 hub 渲染出的像素 | `image`（PNG 字节）或 `paste`（文档） |

纯数据结构（切片、映射、IR 树、协议消息）本身没有画面，得先经过某个渲染器
（文档管道、SVG、GUI 布局……）才有图。位图元素在层内按自己的 z 位参与顺序合成
（矢量段合并渲染、位图与文本逐个贴入），并继续吃图层的混合模式/模糊/渐变。

- `paste` 字体默认 `resource/LXGWWenKai-Regular.ttf`，可用 `font` 字段或
  `IMAGEMCP_FONT` 环境变量覆盖；页底色 `bg` 缺省白。
- `text` 与 `paste` 共用同一字体设置。

---

## 六、闭环反馈：每次调用都有读数

`build` 成功回执（数字全部来自内核）：

```json
{"ok":true,"version":2,"committed":true,"mode":"append","applied":6,
 "outcome":{"canvas":[640,360],"layers":2,"elements":4,"symbols":11,
            "ink":{"box":[[0,0],[639,359]],"pixels":230400}},
 "state":{"layers":2,"elements":4,"undo":1,"redo":0},
 "made":[["sky","layer",0],["e0","elem",0],["sun","elem",1],["fg","layer",1],["e2","elem",2]],
 "warnings":["3 layer(s) are hidden (visible:false): title, vignette - they will not show up in render"],
 "hint":"next: inspect what=summary|layers|bounds, render for a PNG, export for SVG/PNG files"}
```

- `ink` 是渲染后非透明像素的包围盒与计数：`measure=false` 或画布超过 1M 像素时
  默认不算（`"ink":null`），要算就显式 `measure=true`。
- `warnings` 不致命但值得看一眼：隐藏的图层、缺字体的文本、图层渐变盖满画布、
  导入时跳过的元素。
- `dry_run` 走完整条应用与度量，然后还原：回执里 `committed=false`，made 里的 id
  **不是活的**。
- `render` 的返回是 MCP `image` content；多模态客户端（如 LongCat）可以把这张图
  作为下一条消息回灌给模型，形成「画 → 看 → 改」的视觉闭环。这一步在客户端。
- `export` 回执（文件是真写出去的）：

```json
{"ok":true,"path":"/tmp/out.png","format":"png","w":640,"h":360,
 "ink":{"box":[[0,0],[639,359]],"pixels":230400},"bytes":4821,"written":true}
```

- `render` / `export png` 给 `w`/`h` 时先按画布尺寸光栅化，再做双线性缩放。

---

## 七、出错回退：三层

1. **整批原子**：每批操作前先做整份快照，任何一条失败就整体还原，原文档一个字节
   都没动，`version` 不变。回执点名 `op`（第几条）、`op_name`、`code`、`field`、
   `message` 和 `hint`。
2. **显式历史**：成功批次本身是一个还原点（撤销栈），`tx action=undo|redo|rollback`
   走栈；`tx action=checkpoint` 可手动加还原点，`rollback` 回到最近的还原点但不丢弃它，
   `clear` 清历史，`reset` 换全新文档。
3. **id 不骗人**：撤销/重做会把符号表与文档状态一起恢复，所以跨状态的 id 要么解析到
   同一个对象，要么明确报 `stale`（`unknown or stale ... id`），不会悄悄指到复用的
   下标上。槽位只追加、从不复用；失效的 id 在目标删除后可以重新定义。

`tx save` 把整份文档（画布 + 图层表 + 元素表 + 符号表 + 字节池）写成自描述二进制
blob，`tx load` 读回；加载之后历史从零开始，旧 id 全部作废（新表里的 id 才有效）。
想把一个会话接回来：`tx load` 旧文档，或者把历史里成功的 build 逐条重放。

---

## 八、边界与上限

- 一行请求上限 1 MiB；一批最多 **512** 个操作；图层最多 **64**、元素最多 **8192**、
  id 最多 **8192**。
- 画布与渲染尺寸 16..4096（默认 512×512）；`measure` 默认只在画布 ≤ 1M 像素时打开。
- 元素点列最多 256 点；路径文本与 PNG 字节进字节池，池只追加不回收（撤销后的旧内容
  留在池里）。
- 一个进程 = 一份文档（要并行就起多个进程）；历史最多 64 个快照，大画布要留意内存。
- 光栅化成本 ∝ 宽×高×图层数：迭代用 320×240，定稿再上 1024+。
- 半透明用元素 `opacity`（逐元素）或图层 `opacity`（整层拍平后乘）。
- 图层特效在**拍平之后、合成之前**作用：`blur` 先模糊、`brightness` 再调亮度、
  最后按 `blend` 与画布混合（W3C 合成公式）。
- 导出 SVG 时渐变图层落成 48 条色带（线性）或 32 个同心圆（径向）+ 底色：
  SVG 编解码本身不支持渐变，条带在任何渲染器里都与内核结果同形。位图导出为
  `<image href="data:image/png;base64,...">`，文本导出为 `<text>`。
- 文本字形的光栅化按字号缓存；字号特别多时内存随字号数增长。

---

## 九、怎么测

```bash
bash tests/run.sh =imagemcp       # 87 条判线：协议、回退、样式、图层、特效、文本、位图、粘贴、undo/redo、save/load、导出、渲染
bash tests/run.sh =imagemcp_fuzz  # 3 个种子 × 60 个畸形操作表 + 13 条畸形协议行：总有响应、不崩溃
bash tests/scan.sh               # 全库静态扫描（新文件也在其中）
bin/bshost L6-app/agent/mcp/imagemcp.bs --check
```

---

## 十、作为独立 MCP 交付

```bash
make imagemcp                # → bin/imagemcp（make mcp 造齐八个 MCP 交付件）
make install                 # → /usr/local/bin/imagemcp；可 PREFIX=/opt DESTDIR=/tmp/pkg
bin/imagemcp --version       # imagemcp 0.1.0 (https://gitee.com/h3bing/bshubit)
bin/imagemcp --help
```

客户端里挂：

```json
{ "mcpServers": { "imagemcp": { "command": "/usr/local/bin/imagemcp" } } }
```

命令行只有 `--version` / `--help`；运行期开关走环境变量：

| 变量 | 作用 |
|---|---|
| `IMAGEMCP_LOG=1` | 每个请求往 **stderr** 打一行 `method/tool/毫秒`（stdout 只留协议） |
| `IMAGEMCP_AUTOSAVE=<path>` | 每次成功提交后把文档写盘（默认关） |
| `IMAGEMCP_FONT=<path>` | 文本/文档粘贴用的 TTF（默认 `resource/LXGWWenKai-Regular.ttf`） |

协议能力：**tools / resources / prompts**。

- resources：`imagemcp://help`、`imagemcp://doc/summary`、`imagemcp://doc/svg`。
- prompts：`make_image{idea}`。
- 请求带 `params._meta.progressToken` 时，`build` 每 16 条操作发
  `notifications/progress`。
- 通知不回包；`ping` 回 `{}`；未知方法回 `-32601`，未知工具回 `-32602`，
  坏 JSON 回 `-32700`，坏请求回 `-32600`。

常驻部署建议用**真堆**构建（每个请求的分配会真正归还，而不是留在 arena 里）：

```bash
bin/bshost L6-app/agent/mcp/imagemcp.bs --no-arena -o bin/imagemcp
```

实测 `--no-arena` 下 87 条判线同样全过。
