# guimcp — 给大模型用的 A2UI GUI 渲染 MCP

> 仓库：<https://gitee.com/h3bing/bshubit>
> 落点：`L6-app/agent/mcp/guimcp.bs`（stdio 入口）+ `guimcp_lib.bs`（协议、渲染管线与全部工具）
> 内核：`L4-domain/gui/gui_frame.bs`（A2UI 解帧）→ `gui_layout.bs`（盒求解）→ `gui_surface.bs`（前序合成）→ `png.bs`（PNG）
> 门禁：`tests/cases/guimcp.bs` → `tests/expected/guimcp.out`（`bash tests/run.sh =guimcp`，19 条判线）+ `tests/cases/guimcp_fuzz.bs`（畸形帧 / 协议行）
> 参考：SDF 内核（`gbcadmcp` 的 `sdf_*` 工具）的「操作表 + 回执」闭环；本仓 `L6-app/agent/mcp/README.md` §四

一句话：**大模型负责界面决策，guimcp 只做渲染**。模型写一帧 A2UI JSON，服务端把它
解成控件树、算布局、画成 PNG 回给模型；模型看图和回执，发现不对就改帧再渲染。

---

## 一、怎么跑

```bash
# ① 构建交付件（独立产品；make mcp 一次建九个 MCP）
make guimcp            # → bin/guimcp

# ② 直接起服务（stdio，一行一条 JSON-RPC）
bin/guimcp

# ③ 用请求文件喂一遍
bin/guimcp < requests.jsonl

# ④ 任意 MCP 客户端里挂（命令 + 参数）
# { "mcpServers": { "guimcp": { "command": "<repo>/bin/guimcp" } } }

# ⑤ 装到 PATH（PREFIX/DESTDIR 可覆盖）
make install           # → $(PREFIX)/bin/guimcp（连同另外七个 MCP）
```

开发期也可以不建二进制，直接用解释器跑同一份源码：

```bash
bin/bshost L6-app/agent/mcp/guimcp.bs --run
```

`bin/guimcp` 用 `--no-arena` 构建：它是**长驻进程**，arena 模式下 `hub_free` 是
no-op，逐行请求的缓冲会永久堆积。环境变量：

- `GUIMCP_ROOT=<repo root>`：资源根目录。默认取 `hub_exe_dir()/..`（仓库形态
  `bin/../resource`）；发布包把 `resource/` 放在 exe 旁边时不用设。
- `GUIMCP_LOG=1`：把每条请求的方法/耗时打到 stderr。

启动参数：`--root DIR`、`--theme NAME`、`--font TTF`、`--icons JSON`、`--w N`、
`--h N`。不传时用 `webadmin` 主题、`resource/LXGWWenKai-Regular.ttf`、
`resource/icons.json`、960×680。

协议：MCP `2024-11-05`，提供 tools / resources / prompts，一行一条 JSON-RPC，
`id` 支持整数与字符串，通知（没有 `id` 键）不回包。

挂到本仓的 `bsagent`：

```bash
bin/bsagent --mcp 'bin/guimcp' --store <ws> --account <acct> --ws <ws>
# 不在仓库根运行时，给资源根：
GUIMCP_ROOT=/path/to/bshubit bin/bsagent --mcp 'bin/guimcp' ...
```

---

## 二、交互设计：为什么是「一帧 JSON + 图片回执」

大模型最容易写对的是**一棵树 + 扁平字段**，不是命令序列或带状态的 API：

```json
{
  "page": "demo.main",
  "rev": 1,
  "tpl": "app@1",
  "tree": {
    "t": "pages", "i": "root",
    "l": {"dir": "v", "gap": 12, "grow": "fill", "cross": 0, "margin": 24},
    "k": [
      {"t": "label", "i": "h", "v": "Hello guimcp", "l": {"basis": 32}, "s": {"font_px": 22}},
      {"t": "input_line", "i": "in", "placeholder": "Type here", "l": {"basis": 44, "cross": 0}},
      {"t": "pages", "i": "row", "l": {"dir": "h", "gap": 8, "basis": 44, "cross": 0},
       "k": [
         {"t": "button", "i": "b1", "v": "Cancel", "l": {"basis": 110},
          "s": {"bg": "surface_soft", "fg": "text", "border": "border", "border_w": 1, "radius": 10}},
         {"t": "button", "i": "b2", "v": "Confirm", "l": {"basis": 110}}
       ]}
    ]
  }
}
```

规则：

- `t` 是控件类型，`i` 是稳定 id，`v` 是文本或整数载荷，`l` 是布局，`s` 是样式覆盖，
  `k` 是子链，`x` 是事件，`label` / `placeholder` / `enabled` 是少数件专属键。
- `l` 缺席 = 全零档（`dir=v`、`grow=fix`、`basis=0`）—— 一棵谁都不写 `l` 的树会塌平，
  这是显式后果，不是缺口。
- `s` 的颜色可以是 `#RRGGBB` / `#RRGGBBAA` 或主题档位名（`text` / `muted` / `accent` /
  `surface` / `surface_soft` / `border` / `danger` / `success` / `warning` …）。
- 图标走 `s.icon` 的**门牌**（`icons` 工具列出的 `code`），不是名字也不是行号。

---

## 三、九个工具

| 工具 | 作用 | 关键参数 |
|---|---|---|
| `help` | 手册：流程、帧/节点 schema、全部 kind、布局/样式键、档位、示例、回执读法 | 无 |
| `render` | **渲染一帧**：PNG 图片内容 + JSON 回执 | `frame`（必填，对象/JSON 串/文件路径）、`w`、`h`、`theme`、`out`、`boxes`、`text` |
| `validate` | 只解帧，报 `ok/error/offset/nodes/depth/page/rev/tpl` | `frame` |
| `inspect` | 渲染并回布局读数（不要 PNG）：每个节点的 id/kind/x/y/w/h/visible/enabled/value/text + 遥测 | `frame`、`w`、`h`、`theme` |
| `themes` | 列出主题与基线色/圆角/字号，以及 17 个 kind 的默认样式（bg/fg/border/radius/pad/…） | 无 |
| `icons` | 列出图标门牌、id、尺寸、`src`（0=图集位图，1=矢量 SVG） | 无 |
| `simulate` | **消息模拟**：按 node id 派发 click/type/toggle，回 seen/applied + 更新后的节点状态回执 | `frame`（必填）、`events`（必填，数组）、`w`、`h`、`theme`、`out`、`boxes`、`text` |
| `save` | 把帧写成 JSON 文件 | `frame`、`path` |
| `hot` | 同 `save`，并回 `--src/--follow` 命令 | `frame`、`path` |

`render` 的回执长这样：

```json
{"ok":true,"w":640,"h":480,"png_bytes":5089,"page":"demo.main","rev":1,
 "nodes":6,"painted":6,"skipped":0,"clipped":0,"frames":1,
 "zero_rows":{"tall":0,"short":0},"saved":null,
 "boxes":[{"id":"root","kind":"pages","x":0,"y":0,"w":640,"h":480,"visible":1,"enabled":1,"value":-1}, ...]}
```

- `painted` / `skipped` / `clipped` / `frames` 是表面遥测：画成了几件、几件未落地、
  几件被裁空、第几帧。
- `zero_rows.tall > 0`：盒高够一行却排不出字（通常 `line_px > box_h - pad`）——
  加 `basis` 或降 `line_px`。
- `zero_rows.short > 0`：盒高小于 `line_px`（折叠段、滚出窗口的行）——结合件型看。
- `boxes` 默认开；`text` 默认关（开了会把每个节点的文本也列出来）。

---

## 四、帧 schema

### 节点

```json
{"t":"pages","i":"root","v":"text or int","l":{...},"s":{...},"k":[...],
 "x":{"click":"id"},"label":"...","placeholder":"...","enabled":0}
```

| 键 | 含义 |
|---|---|
| `t` | 控件类型（见下） |
| `i` | 稳定 id；事件路由靠它 |
| `v` | 文本（label/button/…）或整数（progress/select/slider/switch/checkbox/…） |
| `l` | 布局档 |
| `s` | 样式覆盖（基线 + 覆盖） |
| `k` | 子链（文档序） |
| `x` | 事件订阅，如 `{"click":"id"}` |
| `label` | checkbox 的标记旁文本 |
| `placeholder` | input_line / input_multi 的占位提示 |
| `enabled` | `0` = 禁用 |

### 控件

`pages`、`label`、`button`、`input_line`、`input_multi`、`progress`、`list_rows`、
`table_view`、`collapse`、`radio_group`、`check_group`、`select`、`slider`、`switch`、
`checkbox`、`divider`、`image`、`modal`、`datetime`、`video`、`view3d`。

### 布局（`l`）

| 键 | 取值 | 说明 |
|---|---|---|
| `dir` | `v` / `h` / `rtl` | 主轴方向，默认 `v` |
| `align` | `start` / `center` / `end` | 交叉轴对齐 |
| `grow` | `fix` / `fit` / `fill` | 主轴尺寸来源，默认 `fix` |
| `gap` | 整数 | 子件间隔 |
| `basis` | 整数 | 主轴尺寸；负数 = 父内容轴的百分比 |
| `cross` | 整数 | 交叉轴尺寸；负数 = 百分比；`0` = 撑满 |
| `margin` | 整数或 `[l,t,r,b]` | 四边内缩 |
| `cols` | 整数 | 网格列数 |
| `x` / `y` | 整数 | 网格位置 |

### 样式（`s`）

| 键 | 取值 |
|---|---|
| `bg` / `fg` / `border` / `accent` | `#RRGGBB`、`#RRGGBBAA` 或档位名 |
| `border_w` / `radius` / `font_px` / `line_px` / `rows` / `icon` | 整数 |
| `pad` | `[l,t,r,b]` |
| `align` / `valign` | `start/center/end` / `top/middle/bottom` |
| `overflow` | `clip` / `ellipsis` |

### 档位（`webadmin`）

`text #0F172A`、`muted #64748B`、`danger #E11D48`、`danger_soft #FFF1F2`、
`accent #4F46E5`、`accent_soft #EEF2FF`、`success #16A34A`、`warning #D97706`、
`border #E2E8F0`、`surface #FFFFFF`、`surface_soft #F8FAFC`。

---

## 五、热加载

`save` / `hot` 把帧写成一行 JSON 文件。GUI 客户端用 `--src` 读它、`--follow` 尾随：

```bash
# 统一客户端（推荐；无头/真窗口同一条 --src 腿）
bin/bsclient --src /tmp/guimcp-frame.json --follow --poll 200
# 或 gui_demo_tabs / 旧客户端
bin/gui_demo_tabs --window --src /tmp/guimcp-frame.json --follow --poll 200
bin/bsclientgui --src /tmp/guimcp-frame.json --follow
```

每次改帧把 `rev` 加一，客户端判 `rev` 变新就重画；`rev` 不比当前新会被判过期忽略。
不带 `--follow` 时只读一遍就停。

## 五之二、消息模拟（不启动真窗口）

`simulate` 给一帧 + 一组事件，在无头树里按 **node id** 派发语义事件，回 `seen`/`applied` 和
更新后的 `boxes`/`text`。事件三种：

```json
{"click":"node_id"}
{"type":"node_id","text":"要输入的字"}
{"toggle":"node_id"}
```

派发走真控件表（`widget_ops_row_for(...).on_event`，与客户端同一份实现），差别只有
**不做像素命中**：模型给的是 id，不是坐标。未知 id 不回错，只记 `applied` 不加 ——
一次模拟里可以混着写「点了但没生效」的尝试。

典型用法：`render` 看图 → `simulate` 点按钮/填输入/切开关 → 看回执里的 `value`/`text`
是否如预期 → 改帧再 `render`。

---

## 六、设计边界

- **只做渲染，不做业务**：guimcp 不认识「登录」「会话」这些词，只按控件表画；业务语义
  在服务端（bsagent）或模型自己的提示里。
- **不缩放素材**：`image` 的图集块比可绘区大就回 `-209`，不偷偷缩放；视频帧同理。
- **不兜底主题**：主题缺失/坏掉就出声（`-205`），不拿全零当默认（全零的 fg/bg 同为黑色，
  画出来像「刚装好主题」）。
- **不把「看不见」当「画坏了」**：盒被裁空的件记 `clipped`，不中断整帧。
- **长驻进程用 `--no-arena`**：`hub_free` 必须真还内存，否则逐行请求会堆积。

---

## 七、长模型实测（LongCat）

用 `LongCat-2.6-Flash-Preview`（`https://api.longcat.chat/openai/v1`，OpenAI 兼容）实测
「模型写帧 → guimcp 出图 → 回执回灌 → 模型改帧」：

- **必须关 thinking**：该模型默认先跑 reasoning。`max_tokens=8000/16000` 时
  `reasoning_tokens` 占满、`content` 为空；请求体加 `"enable_thinking": false` 后
  直接出 JSON（实测 900~2700 completion tokens）。
- **预检把错误说人话**：模型常见错误是 `l.valign`（valign 属于 s）、`l.grow:1`
  （grow 是字符串）、`t:"icon"`（没有这个 kind）、`s.variant`（没有这个样式键）。
  `render`/`validate` 的预检会回 `node <id>: <where>.<key> ... hint`，模型据此改帧。
- **实测轮数**：登录卡 4 轮收敛（unknown kind → unknown style key → 布局重叠 → 干净）；
  任务看板 6 轮收敛（含多轮布局重叠修正）。最终帧 `guimcp hot` 落盘后，
  `bin/gui_demo_tabs --window --src <file> --follow` 读入并生效（帧=2 生效=1）。
- **布局自检**：测试脚本从回执的 `boxes` 计算父子越界与兄弟重叠，把问题回给模型；
  这是「视觉闭环」之外的一层结构闭环，模型不需要看图也能修布局。

测试脚本是临时工具（`/tmp/opencode/longcat_guimcp/`，不入库）；API key 从
`~/.config/opencode/opencode.jsonc` 读取，仓库内不落盘。

---

## 八、门禁

```bash
bash tests/run.sh =guimcp       # 19 条判线：协议、目录、validate 正负路、render 三形态、inspect、save/hot
bash tests/run.sh =guimcp_fuzz  # 畸形帧 / 畸形协议行：每条请求都有响应、通知不回包、不崩
bash tests/guimcp_simulate_gate.sh  # click/type/toggle 按 id 注入、输入回显、switch 翻转、未知 id
bin/bshost L6-app/agent/mcp/guimcp.bs --check
```

`tests/cases/guimcp.bs` 会真的解一帧、画一张 PNG、解 base64 验 PNG 魔数，并检查
`boxes` / `zero_rows` / `save` / `hot` 的落盘与 `--src/--follow` 命令。