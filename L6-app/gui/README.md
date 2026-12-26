# L6-app/gui —— 投影壳子系统

> **状态**：P0 形状 + 帧解码 + 热加载回环**已落地**（`L4-domain/gui/gui_widget.bs`、`gui_frame.bs`、`L6-app/gui/gui_window.bs`；门禁 `gui_widget_shape`、`gui_frame_tree`、`agent_gui_roundtrip` 三张已登记期望）；P1 的排版与布局已落地（`L4-domain/font/hub_text_wrap.bs` 断行 + `L4-domain/gui/gui_text.bs` 组装 + `L4-domain/gui/gui_layout.bs` 盒求解 + `L4-domain/gui/gui_fontset.bs` 字体回退链，门禁 `gui_text_wrap`、`gui_text_layout`、`gui_layout`、`gui_fontset`）；**P2 的像素侧已落地**（`L4-domain/font/hub_font_bake.bs` 把真 TTF 覆盖度烘进图集 + `L4-domain/font/hub_font_draw.bs` 按图集落色 + `L4-domain/gui/gui_surface.bs`(1001) 走树前序合成 + `label`/`progress`/`button`/`pages`/`input_line`/`input_multi`/`list_rows`/`collapse`/`table_view`/`radio_group`/`check_group`/`image` 等二十一件自绘（容器第一次自己铺底，父子同树的**前序**因此从「自陈无输入」变成可判；`input_line` 交出的是另一件事：**「单行」在帧里没有产地，只能由绘制层兑现**；`input_multi` 交出的又是另一件事：**行数那一格有产地（`s.rows`），但它赢不过盒** —— 两把尺取小，谁单独赢都是错；`list_rows` 交出的是第三件事：**容器不只铺底 —— 行分隔线的三格（子盒顶 / 可绘区 / `border_w`+`border`）全有产地，而行高数组与回收窗口仍留在 `impl`；「可变高度」与「滚动」后来已落地（§295/§305）；`collapse` 交出的是第四件事：**容器画的标题只占盒顶一行，不占整盒** —— 分组这个 kind 的盒天生比字大（盒里要放子），照 button 把字排进整个可绘区，标题就落到盒腰、与子的墨叠在一起，而「父的字在上、子的墨在下」这条不重叠正是这一件唯一的结构承诺；收成 `line_px` 一行之后它才第一次可判（valign 三档同一幅图、三档的墨都不进子的带），且**父不代子画一个字**（「只调父的 draw」与「整棵树走一遍」必须是两幅图，幅数差就是子的墨）；展开位图后来在 `impl@0` 有了产地，箭头按展开位画；`table_view` 交出的是第五件事：**这一表里唯一一件二维的容器只画列线，不画行线** —— 行线那条腿 `list_rows` 已经有了且判得更全，表要行线的正确画法是挂进一个 `list_rows`、两件各画自己那一轴（门禁案 20 的 F 档就是证人：同一帧里横线来自父、竖线来自子）；列线的**位置取子盒 `box_x`、高取这张子盒自己的高**（一张比别的矮的格子，它下面那一段必须没有线），而**列宽数组 + 滚动 + 表头**后来已有产地（列宽取列子件 `basis`、滚动与指示条 §303/§305、表头由 `v` 带高，见 §五） —— 所以既不按 `w / 子数` 等分，也不按可绘区缩进（改 pad 整幅图一格不许动），贯通全表那一格更不画；**`image`（第 12 件）交出的是第七件事：样式那一格存的是问题（门牌），不是答案（矩形）** —— `wide: 4` 加上 `sizeof(GuiStyle) == 44` 从结构上就不让一块矩形进门，而绘制每帧回**当前库**再查一次，热换素材因此第一次在像素上看得见），门禁 `gui_render_headless`、`font_bake` 已登记期望，113 靶（112 灭 + 1 靶的落点是语言自己的移位陷阱，见 bug.md §55.6）**+ 本轮 `image` 那 7 靶 7 灭**（`tests/mutate_icon_path.py`））；**素材这一侧也已落地**（`tests/tools/icons_bake.bs` 确定性烘出 `resource/icons.png`(8292 B, 64×32 RGBA8) + `resource/icons.json`(8 条) —— **一张表同时产像素与文档**；`L4-domain/gui/gui_icon.bs`(1004) 装载 + 「id → 图集矩形」唯一解析点，-206 与 -218 两位码从此有了消费者；`png_decode` 的第一张考卷一次抓出三处（行错位 / 块长不判 / 解多解少都放行）；`L2-structure/hub_path.bs` 因装载真素材当场段错误而被查出**柔性尾在内联值语言里静默失效**（长度那一格还是对的，只有内容是垃圾），改成 `data: Ptr` 并补上它的第一张门禁）—— 新登记 `gui_icon`（十三案）、`hub_path`（七案）、`png_roundtrip`（四案）三张期望，突变表 `tests/mutate_icon_path.py` **69 靶全杀**（图标 15 + 路径 **9** + 主题 7 + 绘制 7 + **主题门禁 4** + **png 19** + **文本 8**；含一条先 MISSED、补了两格反向输入才翻成判点的 I12，以及同样先 MISSED 的 HT6 —— 门面函数没人问过，见 bug.md §56.6、§57、§五十八、§五十九、§六十、§六十一、§六十二）；**本轮另立第六张期望 `hub_text`（七案）**：L1-base 的第一张门禁，钉的是与 `hub_path` 同构同病的那一份柔性尾（`hub_text_body` 读的是栈，而**长度那一格永远是对的** —— 同一份探针旧版 body 前五格两次运行不同值），顺带拆掉 `hub_path_resolve` 那条第二条腿（15 行走下来 11 行与 `normalize` 不同答案，二者择一见 §六十二）；**本轮另立第五张像素期望 `png_filter`（十一案）**，把 §59.8 ① 那笔三度顺延的账结掉 —— 四条滤波腿各要自己的输入、三处 Paeth 平局各有产地（其中一处稠密档数不出来，另立手算档）、三条长度判据两条补上产地一条按构造测不出来；紧接的一刀又给 **IHDR 定长那一判**造了输入（案 11：删掉尾部四格而框自洽 → 撤判后解出一张看着正常的 3×2 灰度），`out_cap` 那一判按 §60.9 的要求重估过一遍，结论不变而有读数（bug.md §六十一）——**这一刀 `png.bs` 一个字都没改**，缺的从来是输入与靶；这张新考卷**第一跑就抓出一处真缺陷**（`ft=5` 被当成 `None`，回一张非空的错图），也带出两笔事故账（`git checkout` 毁掉未提交的加固 + 一行相对 import 让同一份 `codec_registry.bs` 装两遍，见 bug.md §60.6、§60.7）；**本轮另立第四张像素期望 `gui_render_theme`（六案）**，把 README 挂了很久的那一格「主题缺失 → -205 且不画任何像素」补上 —— 三个同码不同产的 -205 各带自己的救法证人；这张新考卷也是 §58.6 那条成本规矩的第一次执行：**新的像素证人一律另立新文件**，不再往 4251 行那张上长；`gui_theme.bs`(1002) 也已落地（主题文档装载 + 档位名 → 裸值唯一解析点，门禁 `gui_theme` 已登记期望（含案 6 那五篇 `icon` 文档），25 靶 25 灭）；**帧里的 `s` 已接到绘制路径**（`gui_frame.bs` 解 `s` → 在当前主题的基线上覆盖 → 一份堆上 `GuiStyle`，归属记在 `Widget.reserved` 的 `WIDGET_STYLE_OWNED` 位上、由 `widget_free` 单点释放；键名不在册 = `A2UI_ERR_STYLEKEY` -227，没有当前主题 = -205，**不拿全零当默认**；判点见 `gui_frame_tree` 案 11「解出来对不对」与 `gui_render_headless` 案 14「画的时候用的是不是它」）。`image` 那一件等的两格本轮都补上了：词表加了第 15 个键 `icon`（`kind: ICON`、`hi = GUI_ICON_NUM_MAX`、`off: 40`、**`wide: 4` 存的是一格整数门牌**），载体从 48 字节改成 44（`icon` 占到最后一格，不留哑尾），装载/查表那侧 `gui_icon.bs` 早已落地，于是 `draw` 有活可干 —— 且它等的**不是**「一个指针」：`icon_id: Ptr` 那条路在本语言里活不过解帧（见 bug.md §57）。`radio_group`/`check_group` 也已于前一轮接上产地并落地（选项文本走的正是子链这条腿 —— 这一 kind 进了 `widget_kind_is_container`，选中态早有产地：帧里的 `v` 整数进 `Widget.value`；见 §5.6 与门禁案 21、案 22）。**本轮补上的正是上一轮留白的那一格**：换一座库里同一门牌指向不同矩形 —— 第二座库真的造出来了（在内存里，不新落素材），`gui_icon` 案 9 判「门牌 → 矩形」这张表的换库语义，`gui_render_headless` 案 24 判它一路走到像素（见 bug.md §57.7 ①、§五十八）。**未落地（且 §十四 G11 已裁决不做）**：`GuiSurface` 之外的逐控件离屏面与整体 `present` 合成（「把回退链接进换行与盒求解」已由 §315 闭环、§425 补齐光标与折叠预排的最后三处量宽现场，见 bug.md §425）；用户报告的四个行为缺陷（输入零行、hover 二次落墨、下拉推挤兄弟、折叠展开无内容）已按 §426 修入同源路径，补丁/缓存/全量仍逐字节同图；非 Windows 的 `hub_win_*` 已落到 X11 真窗口（§427），`gui_selfplay_gate` 在 `xvfb-run -a` 下 43/43 全过；A1 与本段离屏面/整体 `present` 合成仍未落地（G11 裁决不做；后端逐帧提交的 `present` 已有）。本文件仍是 GUI 侧形状的唯一权威来源。
> **上游**：`AI编程范式.md` §2.4 / §六（GUI 是辅助工具、agent 状态的投影）；`README.md` 总纲 §五；`hub.md` §六·§八（段位）
> **对偶**：`L6-app/agent/README.md`（agent 侧形状权威）—— 两文件的接缝只在 §六 A2UI 契约一处
> **约束来源**：`bootcompiler/lang_spec.clean.md`（语言规范）、`bug.md`（已知能力边界）

本目录把范式里那句「GUI 退化为一个展示壳」落成**可判的形状**：视图布局、三张注册表、
A2UI 帧契约、错误码家族、磁盘 schema、内存纪律、离线门禁。
形状的落地次序沿用 agent 侧的成规：**先出视图 + 注册表行 + 空实现 + 门禁桩，再填函数体**。

---

## 一、定位：投影，不是产品

四条不可协商的口径，全部来自 `AI编程范式.md`，在本层写成判据：

| 范式原文 | 本层的判据 |
|---|---|
| GUI 是 agent 状态的投影，不是应用主体 | 客户端**不持有任何业务真相**；一切状态变更只能经 A2UI 帧从服务端到达 |
| 客户端无状态，只持有当前可见的树 | 客户端永远只有**一棵 UI 树**；没有路由、页面栈、导航器（§5.7） |
| 界面由 agent 动态决定（模板选择 + 填充） | 客户端**不认识**「业务」二字：它只解 JSON Schema、只按 `WidgetOps` 表画（§四、§五） |
| 复杂的东西上移到服务器 | 布局求解、文本换行以外的策略、主题切换决策、图标语义选择，全部在服务端 |

**一句话分工**：客户端只做「解树 → 算布局 → 画 → 转事件」，四件事之外的一律拒绝实现。
任何一条判据在代码里做不到，就写进 §十「向底层请求单」，不许在客户端加逻辑凑过去。

**解耦边界（2026-12-26 明写）**：生产路径只有 A2UI 解树；`--template/--fill` 是**通用槽填充**
（按节点 id 改 `v`/`placeholder`，不认识业务）。`bc_fill_*` 只服务 `--user` 的本地 demo 页
`pages/app.json`（档案/会话/模型/记忆的示例投影），**不参与 agent 下发**；不给 `--user` 时
这条腿完全不执行。要彻底去掉业务名，把 `app.json` 换成 `--template` 页即可。

**为什么还要 GUI**：agent 是主体，但人是**发起者与验收者**（范式 §1.3）。
登录、选工作目录、输入需求、确认任务、选方案、看进度、收产物——这七件事需要一个低摩擦的入口，
GUI 的存在价值就是把这七件事做到最薄，其余一概不做。

---

## 二、类型段位（须写入 `core.bs` 双表）

三段，互不相交。**§2.1 / §2.2 两段不碰 agent 的 1200～1240**；§2.3 那四个号**就在 agent 段里**——
页面栈/模板/槽填充/投影节流的真相在服务端，所以段位归 `agent/README.md` §一 统一登记，
本文只复述形状，**不另开一份登记表**（两处登记 = 两处真相）。

### 2.1 L4-domain/gui —— 领域能力（1001 ～ 1020）

`HUB_WIDGET = 1000` 已在 `core.bs` 登记，但**全库零实现**（只有 `acp.bs` 一句注释提到它）。
本层把它当**控件节点**的唯一类型段位，其余按用途续编：

| 段位 | 常量 | 承载视图 | 归属模块 |
|---|---|---|---|
| 1000 | `HUB_WIDGET` | `Widget`（已存在常量，本层首次落地其布局） | `L4-domain/gui/gui_widget.bs` |
| 1001 | `HUB_GUI_SURFACE` | `GuiSurface`（**已落地**：一块自有 `HubImage` 像素 + 本帧现场 + 遥测三格；**不设脏标记**，见 §3.1 落地口径） | `L4-domain/gui/gui_surface.bs` |
| 1002 | `HUB_GUI_THEME` | `GuiTheme`（**已落地**：装的是文档模型指针 + 两个 handle，**不是第二份色值表**；要样式就 `gui_theme_style` 现铺，见 §八 落地口径） | `gui_theme.bs` |
| 1003 | `HUB_GUI_TEXT` | `GuiTextLayout`（换行/对齐后的行盒数组） | `gui_text.bs` |
| 1004 | `HUB_GUI_ICON` | `GuiIconStore`（resource 图标库解码后的图集索引） | `gui_icon.bs` |
| 1005 | `HUB_GUI_LAYOUT` | `GuiLayout`（一次布局求解的结果：盒数组 + 基线） | `gui_layout.bs` |
| 1006 | `HUB_GUI_BACKEND` | `GuiBackend`（host_api 实例：窗口/事件/帧） | `gui_backend.bs` |
| 1007 | `HUB_GUI_FONTSET` | `GuiFontSet`（多字体回退链 + 字号档） | `gui_fontset.bs` |
| 1008～1020 | 预留 | —— | —— |

### 2.2 L6-app/gui —— 应用壳（1300 ～ 1320）

| 段位 | 常量 | 承载视图 | 归属模块 |
|---|---|---|---|
| 1300 | `HUB_GUI_APP` | `GuiApp`（app 层：字体/配置/主窗口生命周期） | `L6-app/gui/gui_app.bs` |
| 1301 | `HUB_GUI_WINDOW` | `GuiWindow`（mainwindow 层：当前树 + 焦点 + 消息派发） | `gui_window.bs` |
| 1302 | `HUB_GUI_FRAME` | `GuiFrame`（一帧的装配状态：树 → 表面 → 提交） | `gui_frame.bs` |
| 1303 | `HUB_GUI_EVENTQ` | `GuiEventQ`（设备事件 → 语义事件的转换与排队） | 未单独成模块：路由在 `gui_app_route` / `gui_interact.bs`（`core.bs` 已登记常量） |
| 1304～1320 | 预留 | —— | —— |

### 2.3 agent 侧的投影位（1237 ～ 1240）

A2UI 在 **agent 侧**的类型（模板目录、槽填充、页面栈节点）**归 agent 段**，因为真相在服务端：

| 段位 | 常量 | 承载视图 |
|---|---|---|
| 1237 | `HUB_UI_PAGE` | `UiPage`（服务端页面栈的一个节点：树文本 + 页 id + 待回传事件表） |
| 1238 | `HUB_UI_TEMPLATE` | `UiTemplate`（模板行：id/version/slots 目录项） |
| 1239 | `HUB_UI_FILL` | `UiFill`（一次槽填充的载荷） |
| 1240 | `HUB_UI_STREAM` | `UiStream`（agent 动态 → progress 帧的节流游标） |

**登记纪律**（agent README §一 的同一条教训）：新段位必须在 `core.bs` 的
`hub_type_is_valid` 与 `hub_type_name` **两处**登记。当前 1000 段是逐常量白名单
（`when t == HUB_WIDGET:`），**新增一个常量改一个 `||`，就是下一次「1231 式漏登记」**——
所以本层落地时把 1001～1020 一次性收成**区间**
`when t >= HUB_WIDGET && t <= HUB_GUI_FONTSET: return true`，
1300～1320 与 1237～1240 同理收成区间；**上限常量本身仍是那条线**，越界照旧拒。

---

## 三、架构：app – mainwindow – widget

```
                    ┌───────────────────────────────────────────┐
   A2UI 帧（JSON）─▶│  gui_window（mainwindow 层）              │
                    │  解树 → 布局求解 → 投递重绘；转发消息      │
                    └───────────────────┬───────────────────────┘
                                        │ 持有
                                        ▼
                    ┌───────────────────────────────────────────┐
                    │  Widget 树（L4 gui_widget）                │
                    │  每节点：kind + style + layout + 自绘 image │
                    └───────────────────┬───────────────────────┘
                                        │ 镶嵌于
                                        ▼
                    ┌───────────────────────────────────────────┐
                    │  gui_app（app 层）                        │
                    │  字体链 · 主题 · 图标库 · 配置 · 后端窗口   │
                    └───────────────────┬───────────────────────┘
                                        │ host_api（§五之3 表）
                                        ▼
                              X11 / Win32 / Android / 鸿蒙
```

| 层级 | 职责（唯一） | 不许做的事 |
|---|---|---|
| **app** | 字体加载与三级缓存、主题装载、图标库装载、配置读取、主窗口创建/销毁、消息总派发 | 任何业务语义、任何页面概念 |
| **mainwindow** | 动态创建控件树（JSON 解码 → Widget 树）、整树替换、焦点与命中、消息转发 | 页面栈、路由、缓存上一棵树 |
| **widget** | 全部自绘（**零原生控件**） | 反向持有窗口、直接读写磁盘、直接发网络包 |

**运行时只负责创建主窗口和消息转发**（范式 §6.2）。`gui_app` 的 `main()` 之外不再有任何常驻逻辑。

### 3.1 渲染模型

```
每个 widget 在自己的 image 上自绘（脏区才重绘）
        │  bitblt（hub_image_blit）
        ▼
   合成到父 widget 的 image
        │  bitblt
        ▼
   合成到 GuiSurface（主窗口表面）
        │  提交帧（host_api.present）
        ▼
   平台后端（X11 blit_rgb / Win32 DC）
```

三条口径：

1. **镶嵌关系由布局决定**：widget 不自主决定位置与尺寸；`GuiLayout` 一次求解出全部盒，绘制只读盒。
2. **外观不硬编码**：颜色/间距/圆角/字号一律取自 `GuiTheme`；widget 源码里出现字面量颜色即破规。
3. **图标不自绘**：一律从 `GuiIconStore`（`resource/icons.json`，范式 §6.3）按图标 id 取图集矩形，
   `hub_image_blit` 贴；查不到 id → 显式回 `GUI_ERR_ICON`，不许画个占位方块糊过去。

> **P2 落地的是这条链的下半段，不是全部**（读代码前先看清哪半已接上）：`gui_surface_paint(s, root)`
> 让**所有**控件画进同一块 `GuiSurface` 像素，按**前序**逐件调 `WidgetOps.draw`——父先铺底、子后叠上。
> 上图那套「各自一块离屏面 + bitblt 上行」用的是 `gui_layout` 产出的**后序** `next_draw` 链，
> 两套次序不混用；`Widget.surface` / `surface_dirty` / `next_draw` 三格今天是**只写不读的空格**
> （`gui_layout` 串链、无人消费；`gui_widget_shape` 逐格钉住偏移，为的是离屏那刀落地时不漂）。
> 于是 `surface_paint` 的判据是「一帧一面、全帧重绘」：帧级脏在 `GuiWindow.needs_draw`（已判），
> 区域级脏矩形**已在装配层（`gui_app`）落地**：两张 512 槽逐节点签名 + 脏区并集 + scratch 面按前序重画后逐行拷回（G50–G52，见下文「保留式脏矩阵」）；本层（控件/表面）不另设第二个 dirty 真相，这是分工不是缺口。离屏那刀落地时再接 `next_draw`。

### 3.2 已具备的底座 / 缺的东西（事实清单）

**已存在，直接复用**（不许另写一份）：

| 需要 | 现成的 | 位置 |
|---|---|---|
| 可绘像素面 | `hub_image_create(w,h,ch,depth,fmt)` / `hub_image_pixel_color` / `hub_image_set_pixel_color` / `hub_image_blend(base,overlay)` | `L4-domain/media/hub_image.bs` |
| bitblt | `hub_image_blit(dst,dx,dy,src,sx,sy,sw,sh)`、`hub_image_blit_copy`、`hub_image_opacity`、`hub_image_scale_{nearest,bilinear,alpha}` | `hub_image_fx.bs` |
| 裁剪栈 | `gfx_clip_push(img,ctx,…)` / `gfx_clip_pop` / `gfx_clip_depth`；视口 `gfx_set_viewport` / `gfx_clamp_viewport` / `gfx_disable_viewport`；变换 `gfx_set_transform` + `gfx_tfx_*` / `gfx_tdev_*` | `hub_gfx.bs` |
| 矢量图元 | `hub_gpath_add_round_rect/add_circle/add_polygon`、`hub_shape_*`（`round_rect`/`sector`/`ring`/`ellipse`/`regular`） | `hub_gpath.bs`、`hub_shape.bs` |
| 填充/描边 | `gfx_fill_rect` / `gfx_fill_path` / `gfx_stroke_path` / `gfx_stroke_thin` / `gfx_line` / `gfx_fill_tri`（笔色笔宽走 `gfx_set_pen` / `gfx_set_width` / `gfx_set_cap_join`） | `hub_gfx.bs` |
| 图层 z 序 | `hub_layers_push/pop/flatten/set_active`、`HubLayer{img, offset_x/offset_y, opacity, visible}` | `hub_layer.bs` |
| 颜色代数 | `hub_color_rgba` / `hub_color_blend` / `hub_color_blend_premul` / `hub_color_premultiply` / `hub_color_pack_bgra` / `hub_color_to_rgb565` / `hub_color_to_gray` | `hub_color.bs` |
| 字形度量与光栅 | `hub_font_render_text`（返回宽度）、`hub_font_render_measure`、256 槽字形缓存、`hub_font_render_bake` | `L4-domain/font/hub_font_render.bs` |
| TrueType 轮廓 | `hub_ttf_load/char_to_gid/advance/glyph` + `hub_glyph_flatten(g, xf, nseg) -> HubPath` | `hub_truetype.bs` |
| 位图字体图集 | `hub_font_create(atlas,...)` / `hub_font_add_glyph` / `hub_font_glyph`；**填充它的生产者**：`hub_font_baker_create(font, rend, out)` + `hub_font_bake_glyph/bake_text` | `hub_font.bs`、`hub_font_bake.bs` |
| 消息路由表 | `hub_message_router_create(cap)` / `hub_message_route_add(r, mtype, handler)` / `hub_message_route_find` / `hub_message_route_dispatch(r, mtype, msg)` | `L3-interaction/hub_message.bs` |
| 事件发布订阅 | `hub_event_on/emit`、`hub_event_register_system/emit_system`、`hub_event_emit_async` | `hub_event.bs` |
| 命令注册表 | `hub_command_register/find/execute`、`hub_command_pipe(t, name, msg, middlewares, mw_count)`（带中间件） | `hub_command.bs` |
| 定时轮询 | `hub_scheduler_add(s, interval_ms, callback, user_data, repeat)` / `hub_scheduler_tick` | `hub_scheduler.bs` |
| 页面状态机 | `hub_sm_add_transition(sm, from, event, to, guard, action)` / `hub_sm_fire` | `hub_statemachine.bs` |
| 树 / 表 / 键值 | `HubTree`、`HubTable`、`HubMap`、`HubIntMap`（**码点→字形专用**） | `L2-structure/` |
| 统一 IR | `ir_*` 全套（`hub_ir.bs`）：A2UI 树**解码后的真相** | `L2-structure/hub_ir.bs` |
| 光栅后端空位 | `render_pipe` 的 `"media"` 目标当前是**显式未支持桩**（`RENDER_ERR_UNSUPPORTED`） | `L5-pipe/render_pipe.bs` |

**容器选型裁决：gui 的三张表为什么不用 `hub_slice`**（2026-11-01 审计落账）：

横向对照发现 L4 其他域共 73 处 `HubSlice`/`slice_push` 实际使用、gui 目录 0 处，概览疑似
「gui 绕开 L2 容器手搓」。逐处实读后**裁决：三处都不换**，各有一格刻意设计：

1. **fontset 档表**（`GuiFontSet.fonts`，`cap = FS_MAX_SLOTS = 16`）：cap 是**设计哨兵**
   不是容量不足 —— 「一屏字要走十几档找，那是覆盖率塌陷，不是灵活」（gui_fontset.bs 判断①）；
   `gui_fontset_cap` 是公开读口、超限回 `TEXT_ERR_ARG`。`slice_push` 的翻倍扩容会把
   哨兵静默改成活门，覆盖率塌陷从此没人报。
2. **text 行数组**（`GuiTextLayout.lines`）：行数由 `hub_text_wrap_count` **精确预计算**，
   缓冲按裸指针交给 `hub_text_wrap(font, text, box_w, lines, max)` 填 —— 容量口径与
   填充方式都是 **callee 的 API 契约**。换 slice 要改 `hub_text_wrap` 签名、波及 font 域
   全部消费者，而 gui 侧根本没有 grow 需求（行数在分配前就是精确值）。
3. **layout 盒数组**（`GuiLayout.boxes`）：`n_spec` 是**调用方声明的行数**；
   `lay_count` 预扫描不是配容手段，是**验表 + 环检测**（`total != n_spec → GUI_ERR_ARG`；
   `LAY_ERR_CYCLE -243` 的唯一产地）。盒数组按 `n_spec` 精确分配，天然无 grow。

复用清单里如实的部分照旧成立：键值查找走 `ir_map_find`（theme/icon/frame 三处）、
`GuiIconStore` 直接用 hub_ir 的 arena+句柄、像素面走 `hub_image`/`hub_gfx`。
gui 真正零手搓的是 grow/哈希/链表机制 —— grep `grow|capacity|realloc|hash` 在
gui 八个文件里只命中 `LAY_GROW_*` 档位常量与注释。
另记一格模式内重复：「名字→值静态词表」在 `gui_frame.bs`（A2UI 词表）、`gui_theme.bs`
（样式键词表）、`gui_frame.bs` `a2ui_evt_name` 重复 3+ 处，将来可提取共享——
这是 gui 内部去重项，与容器选型无关。

**不存在，本层要写或向底层要**（§十给请求单）：

- 窗口/表面/事件/提交帧的 **.bs 封装**：`hub_x11_*` / `hub_win_*` 目前只是 `bootcompiler/runtime.bs`
  里的裸 extern（`hub_x11_create_window` / `hub_x11_blit_rgb` / `hub_x11_poll_event` /
  `hub_x11_message_loop(idle_fn)` / `hub_win_get_dc` / `hub_win_invalidate` …），
  **没有任何 .bs 模块包过一层**。`host_api` 也**不是代码里的名字**——它只出现在
  `AI编程范式.md`（§5.3 C 子集纪律第 5 条 / §6.8 平台适配边界）与本文，落地时它就是 `gui_backend.bs` 的 `BackendOps` 表。
- ~~文本换行与行盒布局~~ **换行、组装、盒求解、多字体回退都已落地**：`L4-domain/font/hub_text_wrap.bs`（断行，门禁 `gui_text_wrap`）+ `L4-domain/gui/gui_text.bs`（对齐、按框高裁行、省略号，门禁 `gui_text_layout`）+ `L4-domain/gui/gui_fontset.bs`（回退链，定义 -252，门禁 `gui_fontset`）。排版这一侧的字形缓存淘汰**已落地**（`hub_font_render.bs` 的 256 槽按 clock 淘汰 LRU，§九那一格随之销账），以及 ~~「把链交给换行与盒求解去用」~~ **接链已落地**（§315/§425）：`hub_text_wrap`/`gui_text_layout` 的签名仍收单层 `HubFont`，但消费侧（`gui_glyph_text`/`gi_measure_wrap`/自绘落墨腿）在挂链时改用链物化的**排版视图字体**——回退被折进一张视图字体，调用方不必知道链的存在；§425 再把光标×2 与 collapse 标题预排的量宽现场接到同一把尺（bug.md §425）。
- ~~盒求解（v/h + gap + align + grow）~~ **已落地**：`L4-domain/gui/gui_layout.bs`（门禁 `gui_layout`）。**grid/abs 已设档**（`dir:"grid"` 均匀网格 + `cols`；`dir:"abs"` 按子件 `x`/`y` 偏移落盒），`LAY_ERR_NOFIT -241` 仍**登记而不发出**；`grow=fit` 要固有尺寸，而 measure 槽已由 `gui_interact_install` 逐件装上真实现（2026-12-14 复核；此处当时记「12 件控件的 measure 槽今日全是桩」）→ 不再一律 `-242`。
- ~~**字形缓存淘汰**~~ **已落地**：`hub_font_render.bs` 的 256 槽开放寻址在表满时按 clock 淘汰最久未用的一格（LRU），占用计数区分「新槽」与「淘汰复用」—— 长跑不再无界增长（§九那一格销账）。
- ~~绘制侧字形懒烘 + 字号槽~~ **已落地（§298）**：`gui_surface_set_font_source(ttf)` 注册
  字体源后，样式 `font_px` 与帧字面不同尺不再一律 -216 —— `gui_surface_font_for(px)` 按
  px 现建整套字面（render + 图集 + baker）并缓存（十六槽上限，槽满出声）；绘制侧
  `gui_glyph_text` 画前经**验绑**的 baker 把正文烘一遍再画（应用忘了预烘不再是哑图）；
  选择组/多选组的标记在有图标库时走矢量图标（`radio`/`radio-checked`/`checkbox`/`checkbox-checked`，按名字解析、随字号缩放），没库时退回字形；折叠/下拉箭头仍走字形。首次画即自愈。
  门禁 `gui_render_headless` 案 25（字号槽全路径）+ 案 19/21/22（字形标记与箭头，AA 判据）。
- ~~**脏矩形**~~：**已在装配层落地**（`gui_app` 的保留式脏矩阵，G50–G52）。控件层与表面层没有第二份 dirty 标记 —— 唯一真相留在装配层。
- ~~图标资源~~ **已落地**：`resource/icons.json` + `resource/icons.png` 由 `tests/tools/icons_bake.bs`
  烘出（一张表同时产像素与文档），装载与查表在 `gui_icon.bs`(1004)，门禁 `gui_icon`。
  ~~样式里的 `icon` 还没有产地~~ **也已落地**：`icon` 进了 `gui_theme` 词表（第十五键，小整数门牌），
  `image` 的 `draw` 因此不再是 -212 —— 门禁 `gui_render_headless` 案 23 逐格比像素，案 24 逐格比**换了一座库之后**的像素。§304 之后这一扇门有两条腿：门牌在图集册 → blit 那一块；门牌在 `vec` 册 → 几何现描、颜色跟样式 fg（案 31 判的就是后者那一段）。
- **剪贴板**：进程内剪贴板已落地（输入件 Ctrl+A/C/V/X、Shift+选区、Ctrl+←/→ 词移动、Ctrl+Backspace/Delete 删词、拖选）；系统剪贴板在 Windows 与 X11 都有真实现（门 `gui_x11_clip_gate.sh` 钉跨进程），无 libX11 的平台仍为显式空操作。
- ~~字体回退链（一个码点在当前字体没有字形时找下一个字体）~~ **已落地**：`L4-domain/gui/gui_fontset.bs`（1007，门禁 `gui_fontset`）。它只解决「归哪一档、这段自不自足、宽度还是不是同一只尺」，**画图另说** —— 接链已落地：§315 的排版视图字体 + 落墨腿，§425 补齐量宽现场（光标/折叠预排）同源（§十之3 已销）。

### 3.3 示例件：`make demo`（`L6-app/gui/gui_demo_tabs.bs`）

主窗口 tab 条 + 八页（含第 8 页「陈列」）的活样本：**默认开真窗口**；
显式 `--out` 才直出 PNG（`out/gui_demo/`，`out/` 已进 .gitignore，
产物可随时重跑）：

```
make demo        # = 构建 bin/gui_demo_tabs + 无头渲染八页
# 或不经 make：
bin/bshost L6-app/gui/gui_demo_tabs.bs -o bin/gui_demo_tabs
bin/gui_demo_tabs --out out/gui_demo [--size 960x680]
```

八页：① 总览（label / progress / button / 带图标的 button）② 输入（input_line /
input_multi / button）③ 选择（radio_group / check_group / collapse）④ 数据
（list_rows 带行分隔线 / table_view 出列线 / image 走图标门牌）⑤ 全量（12 类控件
**同屏两列**，验「都在一页上也摆得开」）⑥ 多例（同页两只输入 + 14 行可滚列表，
验「多实例互不串」）⑦ **agent 拼表单（§300/§301）**：select / slider / switch /
checkbox 四件输入件、divider 分节、按钮的禁用件与可用件同屏对比 —— 件间间距与
字号挂钩（§十五.2），禁用洗淡同一条腿。⑧ **陈列**：20 种控件各一件、四列同屏（selfplay 第 38 项
逐件 `sp_find` 计数 36/36）。

★页签栏**只有一份**：帧不是四只写死的字符串常量，而是 `dm_frame(i)` 现拼
（页签表在 `DM_FRAME_FMT`，当前页那份加 accent 底色）。加一页只改三处：
页体 `B<n>`、`dm_page_name`、`dm_png_name`——不会出现「某页少一个页签」。

★版式（§299，2026-12-07 修订）：**边距有两条腿** —— `align:center + cross`（定宽居中）与
`margin`（四边内缩，随父盒自适应）—— 布局的 `l` 在册十五键
（`dir/align/grow/gap/basis/cross/margin`），自造 `pad` 会被 -207 拒、样式 `pad` 不参与布局。
根容器把页签栏与页体钉成 `cross:488`（520-16×2），页体再把子件钉成 456 —— 16/32
两级边距由此成立。页签 6×78 + 5×4 = 488 铺满、未选中浅灰/选中主色；页体 `grow:fill`
吃余高；表格列对齐靠「每行一个 `dir:h` 容器 + 固定列宽 140/120/120 + 数值列 `align:end`」，
不靠空格。列表高度取行高整倍数（半行露头比「看不到第 6 行」更像画坏了）。
★运行期覆盖（2026-12-08）：分隔条拖动**不改页面 JSON**，而是给 `gui_app` 一条
`gui_app_basis_override(id, basis)` —— 每帧 `gui_frame_specs` 出表之后按**前序**
把同名节点那一行的 `basis` 改掉，换树（`gui_app_show_frame`）即清。拖动事件由
装配层把「按下链没消费的 MOTION」交给应用处理器（`gui_app_current_event()` 给出
当前事件），所以分隔条就是一枚透明样式的 `button`，也能收到拖动；侧栏宽度落在
`tests/probe/split_probe.bs` 的四行读数（200 → 拖到 260 → 抬起后 260 → 换帧 200）。

### 3.4 真窗口与自交互：默认开窗 / `--selfplay`

示例件**默认就是**一个完整的 Windows 程序（空参数 / 双击即开窗）；
无头出图收在显式 `--out` 后面（`make demo` 走的就是这条）：

```
bin/gui_demo_tabs                          # 默认：真窗口（点得动、滚得动、随窗变）
bin/gui_demo_tabs --autoclose 1500         # 真窗口 + 1.5s 后自己退（冒烟用）
bin/gui_demo_tabs --selfplay               # 真窗口 + 43 项自交互断言，退出码 = 失败项数
bin/gui_demo_tabs --out out/gui_demo       # 显式无头：八页 PNG → out/gui_demo/*.png
```

- `--selfplay` 不是「调函数假装点击」：它由 idle tick 驱动状态机，用
  `hub_win_post` 往**自己的窗口**投真 Win32 消息（点击 / 键入 / Tab / 滚轮 / resize），
  走 `WndProc → 事件桥 → gui_app_route` 全链路，所以它验的是真窗口那条腿。
- 门的**对照臂**：正常臂全绿后再跑一遍 `--selfplay --expect-fail 43`（把第 43 项
  的期望取反，只翻期望不碰状态机），断言它 rc=1 且 `selfplay 43 ok=0` ——
  证明「断言坏了自己会红」（D-17，§423）。同一负档另经 **env 旋钮**
  `GUI_SP_EXPECT_FAIL`（默认不设 ⇒ 正常臂命令逐字节不变）接进 gatebite 的
  「注入—落档—还原」登记表：`gui-selfplay-negfail` 设 43 ⇒ 自交互 43 项掉到 42、
  退出码 0→1 ⇒ 金标对表不符 ⇒ 门必须 FAIL（§424）。
- 断言覆盖：页签切换、输入聚焦与键入、Home/Delete 编辑、Tab 焦点环（含回绕）、
  单选、折叠收展、列表滚轮（真消息 → 命中 → scroll>0）、**全量页 12 类同屏且各有盒**、
  **多例页两输入缓冲互不串**、窗口 resize 重排；滚动态与 resize 后各落一张 PNG 作证据。
  §300 扩到 **23 项**（第 18–23 项）：select 展开收合与选中、slider 拖到右端取值、
  switch 翻转、禁用件点击不出声（命中腿拒收 `enabled==0`）。
  §301 补 **24/25**（checkbox 初始态与点击翻转）。§302 再补 **26/27**：聚焦按钮的
  **Enter 触发**（键盘=点击，handler 同一落点）、单选**键盘快选**（← 成 value 2→1）。
  §304 补 **28**：矢量图标真帧消费（B4 imrow 同行「图集一枚 + 矢量一枚」，
  imv 有盒 + 门牌 40 指 vec 册 `src=1`）。§305 补 **29/30**：滚动条**拇指拖拽**
  （真消息 DOWN + 带掩码 MOVE × 4 + UP → scroll 跟随；带位与拇指几何用
  `gui_scrollbar_geom` 现算 —— 主题 pad 各件不同，右缘死值猜带位会猜错）、
  **轨道点击跳页**（滑块下方 DOWN+UP → 下翻一屏）。
  §306 补 **31/32**：**modal 开合**（点「确认框」钮 → 卡片居中在场）与**遮罩关闭**
  （点卡外 → hit 拦截归 modal → UP 盒外关）；modal 两腿必须排在 resize 之前 ——
  七片页签 486 宽，440 的客户区放不下，tab6 点不到（首轮实测败因，入账 §306）。
  §310 补 **33**：**datetime 聚焦 + 键入**（点 dt7 聚焦 → WM_CHAR '7' 进年字段，
  左移 2026→267；B7 同页加 datetime 件 —— 页高由删 h8 说明行找平，首轮实测
  「超高挤没 select 盒」的败因入账 §310）。
  §311 补 **34**：**video 点击 toggle**（点 vd7 → DOWN 聚焦 + UP toggle 播放态翻 1；
  B7 同页加 video 件 —— 素材由页切换的 attach 逻辑挂上（模块级缓存懒造，控件
  借用不拥有）；页高找平走 gap 10→8 + 五处 basis 微调；首轮实测两个败因入账
  §311：帧高 36 > 盒内高 26 → draw -209 → B7 页 present 全冻结（resize 判据
  因此误红），与 v="paused" 的拉丁字形不在 demo 烘焙字面 —— 帧高降 18、v 改
  可选（播放态在 impl）后全净）。
  §417 补 **35/36/37**：**真窗口绘制零负码**、**全量页字面落墨**、**多例页字面落墨**。
  前 34 项全是状态/盒/命中，它们全过也可能一帧都没画出去 —— 实测 34 项 ok、fail=0，
  而同一进程里 `-251`（TEXT_ERR_NOGLYPH）了 8 次：B6 文案里的 ❤ 不在烘焙字体里，
  整帧被放弃（回负码那条哑路）。修法两条：文案换已验证有字形的 ★；gui_app 加
  `GA_DRAW_FAIL` 计数与 `gui_app_draw_fails()`（状态断言看不见「画失败了」，必须单独数）。
  另两条是**像素级**探针 `sp_ink`：数盒内与样式 bg 通道绝对差之和 >90 的像素，
  按钮/单行/多行都要有字 —— 专治另一条哑路「排版零行、静默无字」（demo 曾把
  tab5/tab6 的 basis 手写小于固有高：button 36<40 / input 34<38 / multi 54<60，
  可绘区容不下一行 ⇒ gui_text_layout 返回零行 ⇒ 不报错、只是没字）。现 basis
  全部按度量腿取值（含 row1 312、left gap 6），六处墨迹读数 198~896，阈值 60 留 3 倍余量。
  §422 补 **43**：**零行·tall 格**——把「想排却零行」从状态变成读数。第 35/36/37
  项是像素级探针，专治「画失败了/没落墨」，而这条哑路在它们全绿时依然存在：
  `gui_text_layout` 对 `full>0`（想排行数>0）却 `line_count==0` 的调用**不报错**。
  量具必须做在排版层而不是装配层：装配层遍历全树做「盒高 < pad_t+pad_b+line_px」
  的事前公式预检试过、**否定**（误报 21 处——各件型可绘区算法不同，且全树遍历读到
  非当前页的残留盒）；只有排版自己知道 full 与 line_count。于是 `gui_text.bs` 加
  双格计数 `G_TEXT_ZERO_ROWS_TALL/SHORT`：tall = `box_h >= line_px` 却零行（纯排版层
  矛盾），short = 盒太矮/滚动出窗行；`gui_app` 转发两格，selfplay 第 43 项断言
  tall==0 并印 `selfplay zero-rows: tall=0 short=112`。short 格今天 112 是预期
  （多行件按可视高截断），它只读不判。同日的 `sp_thresh(id)` 把**阈值本身**也读
  出来：按钮 box_h=48 need=44(pad 10+10 line 24)、单行 box_h=38 need=40 ——
  **38<40 却墨迹 1582**：这条读数同时是「事前公式预检必误报」的活证据
  （input_line 的可绘区不是整盒减双 pad）；只读不判，件型算法差异决定它不能当判据。
- 资源自定位：按 `<exe>/resource` → `<exe>/../resource` → 原相对路径找；
  **发布包 = exe + resource/ 目录**，拷到任意目录都能跑（已在仓库根与独立目录两处实测）。

TAB 焦点环的顺序由树层给（`widget_focus_next`：前序 = 文档序、环形回绕，候选须
`focusable && visible && enabled`），装配层只把 `Tab`/`Shift+Tab` 翻成 `±1`；
`Shift` 状态由 C 侧 `GetKeyState` 装进事件缓冲 `button@12` 的 bit0（键事件里该格空闲）。

**§307 modal 焦点圈禁**：浮层打开时键盘三条腿全部圈到浮层子树里（浏览器口径：
浮层挡得住鼠标也挡得住键盘）。① Tab 环根从整树换成打开的 modal 子树
（`widget_modal_open_of` 找环根；焦点在圈外时 Tab 从圈首进 = 吸焦点入浮层，
Shift+Tab 从圈尾进；modal 无可聚焦件则不动焦点）；② 意义键派发前判焦点件
是否在打开 modal 子树内（`widget_in_subtree` 沿 parent 爬链），圈外则不派发
——计数口径分层：Tab/圈禁意义键是「装配层吸收路由」（+1），Esc 关浮层是
「状态语义」不计数（§306 口径不变）；③ Esc 关浮层时焦点若在圈内，跟着还原 opener（§308：浏览器 `dialog.close()`
口径 —— 焦点回先前持有的元素；§307 的「清焦点」是保守版，升级后 opener
不可见才清兜底。opener 的两个产地：`ga_focus_enter_modal` 显式入口与 Tab
圈禁吸入，都在「移入前焦点不在圈内」时记账；圈内环转不覆盖 —— opener
永远是「进浮层前」那个。还原点三条腿对称：Esc、遮罩 UP（rc==2）、浮层
关闭后 opener 账结清；show_frame/shutdown 同步清防旧树指针悬空）；
④ 应用侧显式入口 `ga_focus_enter_modal(m)`：开浮层后把焦点移入子树首个可聚焦件
（`<dialog>.showModal()` 口径），无可聚焦件回 0 不动焦点 —— demo B7 的
「确认框」钮已走此入口。**已知视觉残留**：圈外件的焦点环仍会画（被遮罩半透明压暗，
浏览器口径是不画）——修它要让件 paint 感知「浮层开着且我不在圈内」，分层代价记账缓做。

**§302 键盘与焦点整全**：① `focusable` 闭集 = input×2 + select/slider/switch/
checkbox + **button** + **radio_group**（check_group 不进环：多选的键盘操作需要
「组内第几项持有焦点」模型，没有它按不出任何东西，比不进更显缺）；② 聚焦
可见：全库唯一一份 `gui_focus_ring`（accent、1 格宽、内缩 max(1,u/8)，§十五.2
的那把尺），button/slider/switch/checkbox/radio_group 与 input/select 字段环同源；
③ 聚焦按钮的 **Enter/Space = 点击**（on_event 吞下 → 装配层同一 handler 落点，
只认 KEYDOWN 那只，WM_CHAR 重复不重发）；④ 点击即聚焦：命中件向上找最近
focusable 祖先（点单选选项/下拉选项行，聚焦的是组本身，浏览器口径）；
⑤ radio_group 键盘快选 ←/↑/→/↓（端点钳位不回绕，与 select 同口径）。

**§303 滚动指示条与行悬停**：① `list_rows`/`table_view`（同一族 scroller）在
内容高（`impl@4`，布局第三遍写）超可绘区时右缘画滚动条 —— 滑块长按可视/内容
比例、y 按 scroll（`impl@0`，WHEEL 腿写的同一格）比例，宽 `max(3,u/8)`、色 =
脸色 tint(45)，**可滚常显**（桌面口径，非 overlay）；② **行悬停**：hover 中的
直接子行盒铺 tint(26)（与按钮 hover 同档），list_rows/table_view/select 展开
选项行三处共用 `gui_row_hover_paint`（行归属 = hover 件沿 parent 链爬到直接子，
裁剪按容器自己的盒 —— 滚出窗的半行不刷穿）；③ select 头带悬停需要鼠标 y 的
产地，§303 未做（记账）。两件事零新颜色格、零新样式键 —— 状态视觉全走
`gui_state_tint` 的底色对比度裁决。

**§305 滚动条交互化 + select 头带悬停**：§303 两个记账项的收口。① **轨道点击
跳页**：UP 落在滚动条带内且不在滑块上 → ± 一屏（钳位 + 对齐整行，与滚轮腿同一
把钳）；抓取中松手不跳页（拖过头松在轨道上不许误触翻页 —— 「松手在滑块上」与
「抓取过」两道闸，后者是总闸）。② **拇指拖拽**：DOWN 位置由装配层记
（`widget_down_pos_set`，DOWN 不进 on_event 是既有口径、位置由装配层代存）；
MOTION（pressed）带内 = 抓取开始 —— 首拍只定格抓点偏移（按下 y − 拇指顶，
滑块不动，**相对跟随无跳变**），后续拍拇指顶跟指针（连续量不整行对齐 —— 滚轮
腿的对齐纪律是「露半行像画坏」，拖拽跟手露半行是网页常态，不外溢）；抓取中
**拖出带内仍跟随**、拖出盒则命中别件这条腿收不到（与 slider 无捕获口径相同）。
抓取状态在 impl（@8 抓点偏移 / @12 抓取中 / @16 按下 y 快照 —— 快照 ≠ 当前
down_y = 新的一次按下，兜住拖出盒松手收不到 UP 的残留）；抓取中滑块色
tint(70)（持续按压比静态指示重一档）。③ 几何算法抽成 `gui_scrollbar_geom`
—— 命中带、拖拽映射、paint 三处**同一把尺**，复算两套迟早各漂各的；顺带把
滚轮腿的钳位口径从 `content − 盒高` 统一到 `content − 可绘区高`（原两把尺差
pads 一圈：滚轮滚到底滑块到不了底）。④ **select 头带悬停**：命中件==select
本身 ⟺ 指针在头带（收起时整盒=头带高、展开时选项区命中子 label）—— hover
那一格就是鼠标 y 的间接产地，铺 tint(26)，与行悬停同档。

**tab 语义用多帧整树替换**（同 `page`、`rev` 递增）——这是 A2UI 单树模型下的正解，
不是「没实现 tab 控件」；`pages` 只铺底，「只下发当前页」在 layout 层还没有产地（§3.2）。

★这一页曾是两处**引擎缺口**的证人（bug.md §289）：选择组的标记画在「子盒左端之外」、
折叠区的标题占盒顶一行，而布局按「贴容器内容原点」摆子 —— 标记被父裁剪挡掉、标题与子叠字。
**缺口已由引擎按 kind 让位闭合**（帧层出表按 kind 填 `inset_l/inset_t`、布局照数字让位，
见 `gui_frame` `a2ui_lay_row` / `gui_layout` `lay_node`，bug.md §291）—— 页 3 现在是
「选择组有标记列、折叠区标题与正文分层」的正样本，曾经的占位子绕法已从帧里撤掉。

### 3.5 统一客户端 `bsclient` 的页面目录（`L6-app/gui/pages/*.json`）

`bin/bsclient` 的无头落点与真窗口落点读同一份页面目录。2026-12-08 起是**单页壳**：`pages/app.json` 一页（六段手风琴侧栏 + 工作区），旧的五页目录在 `pages/archive/`。
每页是一棵完整的 A2UI 树，外壳统一为「顶栏 + 侧栏 + 内容区」：顶栏 56 格（品牌、状态、头像），
侧栏 208 格（五项导航，当前页 `accent_soft` 底 + `accent` 字），内容区按 688 格居中。
节点 id 是客户端填充逻辑的接口（`bc_fill_*` 按 id 改 `v`）：`lg.acct`/`lg.o0`/`lg.ep`/`lg.remember`/`lg.st`、
`ss.title`/`ss.r0..r4`、`md.name`/`md.r0`/`md.ep`/`md.r1`/`md.temp`/`md.stream`/`md.r2`、
`mm.title`/`mm.r0..r5`、`ct.title`/`ct.m0`。改版式必须留住这些 id，否则填进去的值没有落点（静默不生效）。

输入件的可选 `placeholder` 键：正文为空且未聚焦时由绘制层用它填位（与底、字之间的中间色），
**它不是正文** —— 编辑、光标、命中读的仍是 `v`/编辑缓冲，第一次编辑也不从提示拷贝。
`"v":""` 与整格不给在像素上同形（空串进排版腿、空指针不进），占位只在真的零长度时出现。

#### 3.5.1 热加载与客户端页面库（2026-12-26）

统一客户端不再只有 `--pages` 目录：

- `--src <帧文件> [--follow] [--poll N]`：一帧文件就是唯一页；无头腿与真窗口 idle 腿
  都按**内容变化**整树替换（`gui_app_show_frame` 同一条路径），`--follow` 必须配 `--src`
  或 `--template`。与 `--watch`（盯页面目录）是两条源。
- `--template <名>`：读 `pages/templates/<名>.json`；页面库提供 agent 常用七页：
  `login`（登录）、`project`（项目/会话）、`sessions`（会话列表）、`input`（需求输入）、
  `work`（工作进度）、`confirm`（用户确认，modal）、`artifact`（产物）。
  模板仍是完整 A2UI 树，客户端不认识业务；`--fill id=value`（可重复）按节点 id 填
  `v`/`placeholder`，数字串在节点 `v` 原为 int 时落成 int。
- 门禁：`tests/bsclient_src_gate.sh`（单次/跟随/对照/无源）、
  `tests/bsclient_template_gate.sh`（七模板渲染、文本/placeholder/int 填充、负路）。

---

## 四、视图布局总表

`HubHeader` 占 0～31，带头部视图字段一律从 32 起，偏移全部显式声明。
**回调永不返回视图结构体**（agent README §二 第 1 条，bug.md §3.4 未修复）：
本层每一个 `render` / `hit` / `present` 槽返回 `Ptr`（堆 out 单元）或标量。

### 4.1 控件节点

```bs
view Widget:                                       # HUB_WIDGET = 1000，SIZE 152
    header:     HubHeader @ 0
    kind:       U16 @ 32                            # 判别键，进 WidgetOps 表（WIDGET_* 枚举）
    reserved:   U16 @ 34
    node_id:    Ptr @ 40                            # 稳定节点 ID（A2UI 事件路由靠它，§六）
    parent:     Ptr @ 48
    first_child:Ptr @ 56
    next:       Ptr @ 64                            # 兄弟链（子链保序 = A2UI 文档序）
    box_x:      I32 @ 72  box_y: I32 @ 76            # 布局求解结果（只读，widget 不改）
    box_w:      I32 @ 80  box_h: I32 @ 84
    surface:    Ptr @ 88                            # 自有 HubImage（自绘落处）
    surface_dirty: U8 @ 96                           # 脏标记（本层唯一脏判定，粗粒度）
    focusable:  U8 @ 97   focused: U8 @ 98   visible: U8 @ 99   enabled: U8 @ 100
    style:      Ptr @ 104                           # -> GuiStyle（裸值，§4.1 口径）。**两种来源两种寿命**：帧里带 `s` 的由解帧新建、归树所有（`Widget.reserved` 的 `WIDGET_STYLE_OWNED` 位）；没带的借本帧默认，不拥有。唯一写口 `widget_set_style(w, sty, owned)`，唯一释放点 `widget_free`
    text:       Ptr @ 112                           # 显示/输入类正文（借用自树文本，不拥有）
    value:      I64 @ 120                           # 进度/选择类载荷（8 字节对齐位）
    event_mask: U32 @ 128                           # 订阅位（CLICK/TEXT/CHANGE/…，§六之2）
    impl:       Ptr @ 136                           # 该控件的私有状态（字节布局的唯一真相在 gui_interact.bs §一）：输入两件 32B、list/table 24B、collapse/select/check_group 8B、datetime/video 各自一块；`WidgetOps.free` 槽逐件释放，`widget_tree_free` 是唯一收口
    next_draw:  Ptr @ 144                           # 绘制顺序链（后序 → bitblt 上行序）
```

> 单行长度纪律：`view` 字段每行一格，**函数签名一律单行**（bug.md §12.1.3）。

```bs
view GuiStyle:                                     # 载体视图，SIZE 44（最后一格 `icon` 占到 44，不留哑尾）
    fg: U32 @ 0      bg: U32 @ 4      accent: U32 @ 8      border: U32 @ 12
    radius: I32 @ 16  pad_l: I16 @ 20  pad_r: I16 @ 22
    pad_t: I16 @ 24  pad_b: I16 @ 26  font_px: I16 @ 28  line_px: I16 @ 30
    align: U8 @ 32   valign: U8 @ 33  overflow: U8 @ 34   border_w: U8 @ 35
    opacity: U16 @ 36   rows: U16 @ 38                        # rows = A2UI 的 `s.rows`（多行控件给几行）
    icon: I32 @ 40                                              # 图标：**一格门牌**（0 = 不用图标）；image 贴它、button/input 作前导标记
```

> **`icon` 这一格为什么是整数而不是 `Ptr`**（原形状记的是 `icon_id: Ptr @ 40`，SIZE 48）：
> 指针活不过解帧 —— 帧文本里没有一个字节能造出指针，而样式一旦进树就被逐帧复用，
> 那块内存归谁没有任何一处说得清（bug.md §57）。门牌是「问题」，矩形是「答案」：
> 载体存问题，绘制每帧回**当前库**要一次答案（`gui_icon_rect_code`），热换素材因此可从像素上看见。
> `wide: 4` 是这一格在词表里的宽度，`sizeof(GuiStyle) == 44` 让「塞一块矩形进去」写不出来 ——
> **口径钉在载体上，不靠自觉**。

**样式字段一律是「索引到主题」的语义值还是裸值**：本层裁决——**裸值**（`hub_color_pack_rgba`
那一格，r 在最低字节）。理由：主题的解析在 `gui_theme.bs` 一处完成（基线走
`gui_theme_base_of`、`s` 里的一格走 `gui_theme_s_color`），解析完就是确定的数；
把「语义档」带进绘制路径会让每个 widget 都去查一遍表，两处真相。
**文档里的颜色只写串、不写整数**：整数没有长度，`0xFF1E1E24` 读成 A 在前还是 A 在后
取决于实现，而两处实现都会说「我这边是标准的」；串有显式的 6/8 位，字节序当场可查（§八）。

### 4.2 控件分派表（第一张表）

```bs
view WidgetOps:                                    # 注册表行（载体视图），SIZE 56
    kind:        U16 @ 0                            # 判别键，全表唯一
    reserved:    U16 @ 2
    name:        Ptr @ 8                            # A2UI 里的类型名串（"button"…）
    measure:     fn(Ptr, Ptr, Ptr) -> I32 @ 16      # (w, avail_w, out盒) -> 期望高度
    layout:      fn(Ptr, Ptr, Ptr) -> I32 @ 24      # (w, 父盒, out子盒数组)
    draw:        fn(Ptr, Ptr) -> I32 @ 32           # (w, 目标 HubImage) —— 只读 box/style/theme
    hit:         fn(Ptr, I32, I32) -> I32 @ 40      # (w, x, y) -> 1 命中（含圆角/内边距判定）
    on_event:    fn(Ptr, Ptr) -> I32 @ 48           # (w, GuiEvent) -> 0/正=吞掉，负=专属失败
```

**容器类（多页面、折叠容器、可变高度列表）的 `layout` 槽负责下发子盒**；
叶子控件的 `layout` 只回自己的盒。**「谁的位置谁算」这条唯一例外都不留**，否则布局求解
无法离线逐字节重放（§十三）。

> **落地口径（`gui_layout.bs` 已落地，这一条与它如何分工）**：通用的 v/h + `gap` + `align` +
> `grow` 求解由 **`gui_layout_solve` 一处集中做**，参数走调用方按前序给的 `GuiLayoutSpec[]`
> （一行一节点，见 §十二 模块清单与 `gui_layout` 门禁）。`WidgetOps.layout` 不是被绕过，
> 它是**只剩「本层不知道的那部分」的扩展点**：`pages` 只下发当前页、`collapse` 折叠时
> 下发零子盒、`table_view` 的表头/表体分栏——这些是**语义**，不是通用盒代数，
> 所以它们必须落在各自行里，而通用代数绝不重复实现第二遍。
> `measure` 槽则是 `grow=fit` 的唯一供给方：`gui_interact_install` 已为在册各件装上（文本件按行、组按子、select 恒一头带、video 按素材…），量不出的件仍如实出声，
> 所以 `gui_layout` 对 `grow=fit` 直接回 **-242 LAY_ERR_UNMEASURED** 出声，
> 不拿 `basis=0` 凑一张画出来全塌的盒数组（P0 那条「桩要出声」）。
> 两个后果写在明处：① 第一个真实现 `measure` 的控件落地时，-242 就地改成量宽；
> ② `layout` 槽开始下发子盒时，`gui_layout` 的递归要在**那一格**问行、而不是在别处猜。

### 4.3 后端表（第三张表，host_api）

```bs
view BackendOps:                                   # 注册表行（载体视图），SIZE 64
    name:        Ptr @ 0                             # "x11" / "win32" / "headless" / "android" / "harmony"
    init:        fn(Ptr) -> I32 @ 8                  # (uctx) -> 0
    open:        fn(Ptr, Ptr, I32, I32) -> Ptr @ 16  # (uctx, title, w, h) -> 后端实例句柄
    surface:     fn(Ptr, Ptr) -> I32 @ 24            # (实例, out GuiSurface) —— 交出可提交帧缓冲
    present:     fn(Ptr, Ptr, I32, I32) -> I32 @ 32  # (实例, 帧缓冲, w, h) -> 0 提交一帧
    poll:        fn(Ptr, Ptr) -> I32 @ 40            # (实例, out GuiEvent) -> 1 有事件 / 0 空闲
    resize_cb:   fn(Ptr, I32, I32) -> I32 @ 48       # (实例, w, h)
    close:       fn(Ptr) -> I32 @ 56
```

**host_api 三条硬纪律**（范式 §5.3/§9.1，写成判据）：

1. 生成的 C **不 include 平台头文件**——平台细节全在 `BackendOps` 实现体所在的那一个 .c/extern 边界内。
2. 槽位签名只用**纯 C 类型**（`Ptr` / `I32` / `U8`），不出现任何平台句柄类型名。
3. `"headless"` 是**表里的正式一行**，不是测试的临时分支：它 `open` 一块内存表面、`poll` 从注入的事件文件读、
   `present` 把帧缓冲落到期望文件。有了这一行，GUI 全流程能进门禁（§十三），
   这一条是本设计最重要的形状决定（理由见 §十二 阶段 P0）。

### 4.4 事件与帧

```bs
view GuiEvent:                                     # 载体视图，SIZE 48
    kind:     U8  @ 0      # DEV_DOWN/UP/MOTION/KEY/WHEEL/RESIZE/QUIT + DEV_PREEDIT/DEV_COMMIT
    btn:      U8  @ 1      pressed: U8 @ 2   reserved: U8 @ 3
    node_id:  Ptr @ 8      # 命中求解后回填（语义事件才带；设备事件为 0）
    x: I32 @ 16   y: I32 @ 20   key: I32 @ 24   wheel: I32 @ 28
    text:     Ptr @ 32     # IME 预编辑/提交串（借用，随事件有效；@32..39 与 ts_ms 不重叠）
    ts_ms: I64 @ 40
```

`DEV_PREEDIT` 带「串 + 串内光标（字节位，在 `x`）」，`DEV_COMMIT` 带整段提交串；
两者只交给焦点件（`gui_app` 的 IME 分支），`gi_event_input` 落进预编辑/提交口。

**逐格查重的规矩**（本视图第一次起草时就踩过）：`ts_ms` 是 8 字节，写在 32 会与 `wheel`@28 重叠。
**同址且不声明 union 即跨模块漂移**（总纲 §9.2），所以偏移表要逐格比对，
落地时由 `gui_widget_shape` 门禁把「字段区间不重叠」钉成断言（§十三）。

```bs
view GuiApp:                                       # HUB_GUI_APP = 1300，SIZE 120
    header: HubHeader @ 0
    cfg: Ptr @ 32          # config/gui.json 解出的 HubMap（借用表，app 持有）
    fontset: Ptr @ 40      # -> GuiFontSet
    theme: Ptr @ 48        # -> GuiTheme
    icons: Ptr @ 56        # -> GuiIconStore
    backend: Ptr @ 64      # -> BackendOps 行指针（借用注册表）
    backend_ctx: Ptr @ 72  # 后端实例句柄
    windows: Ptr @ 80      # -> GuiWindow 链（常态只有一个；多窗口预留）
    evq: Ptr @ 88          # -> GuiEventQ
    sched: Ptr @ 96        # -> HubScheduler（帧节拍与定时器唯一来源）
    frame_budget_ms: I32 @ 104    # 一帧时间预算（默认 16）
    drawn_frames: I32 @ 108
    dropped_frames: I32 @ 112     # 超预算丢帧计数（遥测，必须能读出来）
```

> **`icons: Ptr @ 56` 指向的那个类型本轮已落地**：`GuiIconStore` 就是 `L4-domain/gui/gui_icon.bs`
> (1004) 的装载产出（`gui_icon_load` 交出它、`gui_icon_rect` 从它查矩形、`gui_icon_free` 放掉它）。
> **落地的是被指向者，不是这一格**：`gui_app.bs` 本身还没写，所以 `GuiApp.icons` 目前只是这份
> 形状文档里的一行 —— 它从今天起有了可指的东西，而「谁在什么时候装它」仍归 app 层那一刀。

```bs
view GuiWindow:                                    # HUB_GUI_WINDOW = 1301，SIZE 88
    header: HubHeader @ 0
    root: Ptr @ 32         # -> Widget（当前树；整树替换只改这一格）
    surface: Ptr @ 40      # -> GuiSurface
    focus: Ptr @ 48        # -> Widget（借用，绝不超过 root 的生命周期）
    page_id: Ptr @ 56      # 服务端给的页标识，回传事件时原样带回
    tree_len: I32 @ 64     # 当前树文本字节数（诊断与预算）
    state: U8 @ 68         # WIN_NEW / WIN_SHOWN / WIN_CLOSED
    needs_draw: U8 @ 69
    revision: U32 @ 72     # 该页的树版本号，只在同一 page_id 内比（服务端每页各起 rev）
```

**焦点格的生命周期是判点**：整树替换时 `root` 换新，`focus` 必须当场作废（置 0）——
留着一个指旧树的指针，下一次按键就在已释放的 Tier-1 内存上读字段（§九 之 3）。

---

## 五、三张注册表：一个查找点，未命中不落兜底

沿用总纲 §9.5 与 agent README §四 的同一条形状：

| 表 | 键 | 唯一查找点 | 未命中专属码 | 行的读法 |
|---|---|---|---|---|
| `WidgetOps` | `kind`（U16）+ `name`（串） | `widget_find_ops(kind)` / `widget_find_ops_by_name(name)` | `GUI_ERR_KIND` | 访问器 `widget_row_*()` |
| `TemplateOps` | 模板 id（串） | `tpl_find_ops(id)` | `TPL_ERR_NOTFOUND` | 访问器 `tpl_row_*()` |
| `BackendOps` | 后端名（串） | `backend_find(name)` | `GUI_ERR_BACKEND` | 访问器 `backend_row_*()` |

三条纪律：

1. **每表一个查找点**。分派处不许复制 `when name == "button" || ...` 字符串级联——
   范式要的「新增控件 = 表加一行」只有在分派收敛成唯一查找点时才成立。
2. **未命中即失败**，返回专属负码并由调用方决定退化形状；**绝不落 default 实现**。
   一个「什么都画得出来」的兜底控件会掩盖 A2UI Schema 漂移（客户端画了，服务端以为对了）。
3. **行必须全字段 brace-init**（缺字段即 E1046/E1008）；跨轮/跨帧存活的表用
   `hub_heap_alloc`（**不是 `ptr_calloc`**——arena 每轮复位即失效）。
   编译期定死的变体集用静态表字面量 `[Ops; _]` + `countof`，行距 `sizeof(Ops) as I32`（**不是 `as U64`**）。
4. **`(row as *View).field` 一律不可写**（bug.md §12.1.1）：读写只经整体拷贝的访问器。
   这条逼出的形状与 agent 侧一致，不是本层独创的麻烦。

### 5.6 控件目录（WIDGET_* 枚举，范式 §6.5 的落地）

| kind | A2UI 名 | 主要用途 | 需要的私有状态（`impl`） |
|---|---|---|---|
| 1 | `input_line` | 登录、单行输入需求 | 光标位、选区、进程内剪贴板、缓冲；可选 `placeholder` 键（空且未聚焦时填位，**不是正文**） |
| 2 | `input_multi` | 长需求、多行编辑 | 行盒数组 + `GuiTextLayout`；同上 `placeholder` |
| 3 | `image` | logo、结果缩略 | 图标 id 或解码后的 HubImage |
| 4 | `pages` | 页面控制（**容器，不自主切页**） | 当前子索引（由服务端帧决定） |
| 5 | `label` | 文本展示 | 换行后的行盒 |
| 6 | `radio_group` | 方案单选 | 选项文本数组 + 选中索引 |
| 7 | `check_group` | 方案多选 | 选项文本数组 + 位图 |
| 8 | `button` | 触发动作 | 按压态 |
| 9 | `list_rows` | 会话历史（**可变高度自绘项目列表**） | 行高数组 + 滚动偏移 + 回收窗口；**滚动指示条 + 行悬停 + 轨道跳页/拇指拖拽**（§303/§305，与 table_view 同一份 `gui_scrollbar_geom`/`gui_row_hover_paint`） |
| 10 | `collapse` | 分组收纳 | 展开位图 |
| 11 | `progress` | 展示 agent 动态 | `v` = 0..100（>100 钳到端点；**负数 = 不确定态**：画中间 1/3 宽的带、不画百分比，`gui_progress_draw` 同一把钳）+ 可选百分比文案 |
| 12 | `table_view` | 展示结果（二维表） | 列宽数组 + 滚动；**滚动指示条 + 行悬停 + 轨道跳页/拇指拖拽**（§303/§305，与 list_rows 同一份） |
| 13 | `select` | agent 拼表单的单选下拉 | `impl@0` = open（开合唯一写口在 `gi_select_set_open`） |
| 14 | `slider` | agent 拼表单的连续取值 | `v` = 0..100（与 progress 同一把钳） |
| 15 | `switch` | agent 拼表单的布尔开关 | `v` = 0/1 |
| 16 | `checkbox` | 单件布尔勾选（A2UI CheckBox 对应件） | `v` = 0/1；文本走帧的 `label` 键（v 整数/文本两形态兼容） |
| 17 | `divider` | 分组分隔线（A2UI Divider 对应件） | 无状态无事件；border 色细线，粗细 = max(1, u/16) |
| 18 | `modal` | 确认框/对话浮层（A2UI Modal 对应件） | `v` = 0/1 开合（唯一写口 `gi_modal_set_open`，children 可见性跟着翻）；**树序约定必须是最后一个孩子**（遮罩盖兄弟靠前序绘制序）；open：遮罩 = 沿 parent 爬根盒逐格压暗（alpha 115 → dst×140/255 floor），卡片 = 基线样式脸、布局 fit 居中于父内容区（children inset = 基线 pad，帧层立出生可见性与 inset）；关闭 = 点遮罩 / Esc（§306）；**焦点圈禁（§307）**：open 时 Tab 环根换 modal 子树（圈外焦点被吸入、圈内不出圈）、圈外焦点件收不到意义键、显式入口 `ga_focus_enter_modal`（无可聚焦件回 0）；**opener 还原（§308）**：Esc / 遮罩关时焦点还原到进浮层前的件（opener 不可见才清兜底；三条关闭腿同口径） |
| 19 | `datetime` | 日期时间输入（§310，A2UI DateTimeInput 对应件） | `v` = "YYYY-MM-DD HH:MM" 文本（帧带）；impl 懒出生（input 同款纪律）：五字段（年/月/日/时/分）+ 编辑字段游标 + 格式化缓冲；解析 = **宽松数字收集**（扫 text 收集前 12 个数字位按 4/2/2/2/2 从右往左切段，I64 收集 —— 12 位超 I32 上界；空格与 'T' 分隔天然都认、缺段补 0）；编辑 = ←/→ 切字段、数字**左移键入**（f = (f % 10^(w-1)) * 10 + d，年宽 4 其余 2）、↑/↓ 增减 1，月/日/时/分键入与增减后都钳进合法域（年 0..9999 不钳上，0 = 「未设」合法显示）；渲染与 input 同一条腿（字段脸/聚焦态 + 正文 + 光标竖条），**光标停在编辑字段尾**（前缀字符数由 cur 决定，量的尺 = hub_text_measure 对同一串同一段，与排版同源） |
| 20 | `video` | 视频帧预览（§311，A2UI Video 对应件） | 素材不进帧文档（帧文本不可能带视频字节）：应用侧 `gi_video_attach` 挂一块堆 HubVideo，控件**借用不拥有**（free 只放 impl，与 gi_free_plain 同形）；impl 16 字节 = vp@0 / frame@8 / playing@12；draw = 当前帧别名视图 blit（1:1 不缩放，image 同口径）+ 底部进度条（比例 (f+1)/n，accent 色）—— 播放态的可见呈现不依赖彩色字形（▶⏸ 不在 WenKai 在册，§295 探针）；交互 = 点击/空格/Enter toggle 播放态（与 switch 同一腿）、←/→ 步帧（钳 [0,n-1]；未 attach = 无事发生不吞键 —— 没有画面的件不冒充播放器）；未 attach = 合法空态回 0 不落墨（census 同 image 的缺席口径）；measure 在 surface（帧高+条带+pads；无素材 = 一行高），分层同 DTI 的 impl 归位；`v` 可选（播放态在 impl，帧层文案仅描述） |
| 21 | `scroll` | 通用滚动容器（长内容/任意子树） | `impl` 24 字节：滚动偏移@0 + 内容主轴总尺@4（布局写）；布局按真实累计行高判窗，绘制/事件复用 `list_rows` 的滚动条与 `gi_event_scroll`，**不画行分隔线**（那是 `list_rows` 的语义） |

21 件是当前闭集，`WIDGET_MAX = 23`（2026-12-14 按 `gui_widget.bs` 复算；此前写 22），`WIDGET_N = 22`，1 格留扩展。判据：**表外控件不存在**——
A2UI 帧里出现未注册 kind 名即 `GUI_ERR_KIND`，整帧拒收（§六之4）。
**改清单是四处联动的最小集**（§301 实证）：kind 常量、ops 表、`WIDGET_N`（
`widget_ops_load` 的表行数校验，漏改全件 draw 留在桩上）、门禁「逐件点名」断言
（现随 `WIDGET_N` 单一真相走，不再手写数字）。

**这张表里「需要的私有状态」一栏今天有两种处境**，而绘制层的落地顺序只由这一区分决定：
`impl` 那一格若**在帧里没有产地**（`gui_frame` 不写它、也没有别的模块写它），那么自绘就**不读它** ——
读一个没人写的字段等于把「等产地」这件未做的事，伪装成「已经画对了」。所以：
- `list_rows`（9）的行分隔线：线的位置（子盒顶）、长度（可绘区）、粗细与颜色
  （`border_w` / `border`）三格全有产地。行高数组与滚动偏移后来由布局层消费
  （`gui_layout` 按真实累计行高判窗；`tests/probe/list_varh_probe.bs` 三档滚动逐格对表），
  滚动指示条 + 行悬停 + 轨道跳页/拇指拖拽也已在 §303/§305 落地（与 `table_view` 同一份实现）。
  绘制层只读布局算好的子盒，不另存一份行高，也就不会与布局漂。
- `collapse`（10）落地的只有**盒顶那一行标题** —— 标题的文本（帧里的 `v`）、起笔（可绘区）、占多高
  （`s.line_px`）三格全有产地；~~展开位图至今无产地，所以这一件不画三角~~ **§298 起展开位
  在 `impl@0` 有产地了**（`gui_interact` 的点击翻位写它、默认 1），于是箭头照产地画：
  展开 ▼、收起 ▶；有图标库时走矢量 `chevron-down/right`（随字号缩放并裁进本件盒），
  无库/缺素材退回字形；标题让出图标宽与间距，基线与标题同一条排版腿。
  它落地靠的是另一格有产地的东西：这一 kind 的盒比字大得多（盒里要放子），
  于是「父的字在上、子的墨在下」这条不重叠是它唯一的结构承诺（见门禁案 19）。
  **收起时布局只给它标题行高**（`inset_t`，见 §四 / `gui_layout`）：手风琴里收起一段，
  其余 `grow:fill` 兄弟自动分走空出来的空间（`accordion_probe` 钉住两档盒）。
- `table_view`（12）落地的只有**列线**那一半 —— 它跟 `list_rows` 用同一把尺（子盒的 `box_x` 与子盒自己的
  `box_h` 都由布局写进控件），位置与高度两格都有产地；**列宽**来自每个列子件的布局 `basis`（不需要 impl 数组），
  **表头**由 `v` 整数给表头带高（0 = 没有；带底画一条 border 线，表头文字由列子件叠上）（滚动偏移与指示条已在 §303/§305 落地，与
  `list_rows` 同一份），于是这一件今天**不按等分分列**（等分就是现造一格没有产地的状态，门禁案 20 的 T1 正是这一句的靶）、**不画行线**
  （那条腿在 `list_rows`，两件各画自己那一轴）、**不贯通全表**（矮一格下面那一段就该断）。
  行线与贯通全表不是被裁掉的特性：行线那条腿在 `list_rows`；列宽与表头已在上两行落地。
- `image`（3）**已落地**（门禁案 23、案 24）。它等的两格都补上了，且补的不是同一刀：
  **载体**（`GuiStyle.icon_id: Ptr` → `icon: I32 @ 40`，样式因此从 48 字节缩到 44 —— 一块矩形要四格，
  一个门牌只要一格；`wide: 4` 就是「这一格存不下答案」的物证），和**产地**（词表第十五键 `icon`，
  类别 `GUI_SK_ICON`：解出来先问当前库「有没有这一条」，没素材 -218、号不在册 -206 —— 两个号两个救法，
  0 是「不指任何图标」因此不查库也不出声）。于是绘制读的那一个数是**问题**不是答案：每一画都现查
  `gui_icon_rect_code(gui_icon_current(), …)`，换一座库里同一个门牌指向不同矩形，下一帧自然跟着换 ——
  这正是 G10 那条裁决（样式里不许盖章）的落地，且**它今天有证人**：`gui_icon` 案 9 在内存里另造一座库
  （同一门牌、另一块矩形、另一张图集），`gui_render_headless` 案 24 判它一路走到像素 —— 热加载是一次换，
  不是单向改写（见 bug.md §五十八）。装载与查表那一侧的形状见 `gui_icon.bs` 与门禁 `gui_icon`，
  「为什么不能单独换载体」见 §十四 的 G10 与「图标这一轮定下的两条」。§304 之后绘制读出的矩形带一格 `src`：`0` = 图集腿（blit，坐标/尺寸来自 `icons.png` 那张表）、`1` = 矢量腿（`gui_icon_svg_geom` 取几何 → `gui_svg_paint` 现描，墨色 = 样式 `fg`，viewport 钉在可绘区左上起 `w×h` —— 墨不出格、不缩放）；门禁案 31 判后一条走到像素。
- `radio_group`（6）/`check_group`（7）**已接上产地并落地**（门禁案 21、案 22）。接的**不是新格键**：
  选中态早有产地（帧里的 `v` 整数 → `Widget.value`，字段那句注释写的就是「进度/选择类载荷」），
  缺的只有选项文本 —— 而全库只有**子链**这一个载体，所以这一刀的产地侧改动就是 `widget_kind_is_container`
  那两行（帧带 `k` 从此不被 -204 拒收）。本轮**没有**给 `GuiStyle` 添一格、也没有给词表添一个键：
  画的每一格（位置=子盒、大小=`line_px`、环=`border`+`border_w`、心=`accent`）都是别的件已经在读的产地。
  两件的标记是同一条腿，只有「哪一项算选中」分岔，且**分岔取自 `kind` 这一格本身**、不开布尔参数
  （参数能传错，闭集判别键传不错）。多选超过 64 项出 `GUI_ERR_OPTION`（-217）：位图只有 64 位，
  第 65 项那一格在帧里没有载体 —— 而且**放行它连一幅有缺的图都留不下**：画到第 65 项就是
  `sel >> 64`，落在这门语言没有定义的地方（codegen 把移位编成「越界即 abort」的陷阱，见 bug.md §55.6），
  所以这一判同时是位谓词的**定义域边界**。它**数在铺脸之前**，且**数的是文档序而不是可见序**
  （藏一项不许把容量挪空一格，案 22 的 I 档就是这一句的证人）。
- 与之相对，`input_multi`（2）的**行数**有产地（样式那一格 `s.rows`，`gui_theme` 词表在册），
  所以它落地；`pages`（4）的**当前子索引**现在有产地了（`v` 整数 = 选第几个孩子，缺席 = -1 全画；绘制与命中同一条判）—— 把子摘出这一帧的仍可以是
  `visible`（而 `visible` 在帧里也没有产地，只有 `gui_frame` 之外摆得出来，故门禁自己摆它）。
- `select`（13）/ `slider`（14）/ `switch`（15）**§300 落地**（门禁案 26，demo 第七页，
  selfplay 第 18–23 项）。三件的产地全是**已有格**：select 的开合在 `impl@0`（与 collapse
  同格同义）、选中序号在 `value`（与 radio_group 同源）、选项文本在**子链**（与选择组同载体）；
  slider/switch 的取值在 `value`（帧里的 `v` 整数）。选中标记复用 `gui_group_marks_paint`
  （有图标库走矢量 `radio`/`radio-checked`，没库退回字形；分岔取自 `kind` 格，select 走 radio 分支）；箭头有图标库时走矢量 `chevron-down/right`（无库退回字形）。三件的禁用
  洗淡与按钮三态同一条腿（`gui_state_tint`）。帧层 `a2ui_build` 给 select 的孩子默认
  `visible=0`（「出生收起」，与案 26 A 段手工构造同尺）。

### 5.7 单树替换（客户端唯一的页面概念）

```
GUI_WIN_NEW ──帧(page/tree)──▶ GUI_WIN_SHOWN ──整树替换──▶ GUI_WIN_SHOWN(revision+1)
                                    │
                                 close ──▶ GUI_WIN_CLOSED
```

- **切页 / 热加载 / 推送**三件事在客户端是**同一条代码路径**：解新树 → 建控件 → 释放旧树 → 重绘。
- 客户端**没有**路由、页面栈、导航器；`page_id` 只是一个原样带回的串，不参与任何判定。
- 状态机**当前**走 `L6-app/gui/gui_window.bs` 里的 `G_WIN_EDGES` 四行表 + `gui_win_edge(from,event)`，
  **不在 widget 里写 if/else 版本**。范式 §1.2 那句「逻辑不由模型动态决定，而是 if/else 编译期固定」
  在客户端的对应物就是这条：客户端唯一允许的固定逻辑是这张转移表。
  不接 `hub_statemachine` 的原因是 L3 现状的硬伤：`hub_sm_add_transition` **按值**收
  `HubStateMachine`，链表头写不回调用方那一份，转移根本装不进去。这一处不是设计选择，
  是被审者的实测结论，记在这里；P3 接回原生状态机时**这张表整块删掉**，不留两份「同一个状态机」。
- **帧源有三种，读行腿只有一条**（2026-11-23 §416）：默认 **stdin**（一行一帧，管道同 EOF 语义）；
  `--src <文件>` 把同一条 `cl_read_line` 换到文件上（读完即止）；
  `--follow` 再进一步 —— EOF **不是结束而是「等」**：按 `--poll` 毫秒重开文件，
  并 `hub_fseek(f, src_off, SEEK_SET)` 回到 `hub_ftell` 逐帧记下的**已读字节数**。
  ★只记偏移、**不重放旧行**：重放会让同一帧把 rev 反复顶回去，「动态展示」退化成闪烁。
  这条路径由门 `tests/gui_hot_reload_gate.sh` 钉住（跟随追加必出 r2、
  不跟随追加**不得**出 r2 —— 后者是前者的对照臂）。

---

## 六、A2UI：UI 树帧契约（与 agent 的唯一接缝）

A2UI 是 agent ↔ GUI 之间**传递 UI 树**的协议（范式 §7.2）；ACP 是**会话与事件**协议。
本层裁决二者关系：

| | ACP（既有，`acp.bs`） | A2UI（本层新立） |
|---|---|---|
| 载体 | HubMessage 进程内消息，7 个子类型 | 一行一帧 JSON，**复用 `rpc_frame.bs` 的换行分帧** |
| 载荷 | `HubACPData{acp_type, agent, body: HubSlice}` | `body` 里放 UI 树 JSON 文本（**不另立第二套帧层**） |
| 用途 | 会话建立/请求/响应/取消/进度/日志 | 只此一件事：**下发 UI 树、回传语义事件** |

`acp.bs` 的 `AcpRenderHandler`（按 `widget_type` 分发的进程内渲染回调链）**保留**为
「agent 与 GUI 同进程」的快路径；跨进程形态一律走 A2UI 帧。两条路的**渲染实现同一个**（`WidgetOps.draw`），
否则同进程与跨进程会画出两种界面——这是必须进门禁的否定断言（§十三）。

### 6.1 JSON Schema（控件树）

```json
{
  "page":  "req",                       // 页标识，客户端原样带回
  "rev":   3,                           // 版本号；与当前不同才替换（同则忽略整帧）
  "tpl":   "requirement@2",             // 来源模板 id@version（诊断用，不参与渲染）
  "theme": "modern",                    // 点名本篇树按哪一基线画：缺席 = 不查；写了就必须与 --theme 装入的那篇同名（默认 modern.json 的名字是 modern），不合 → -205 整帧不收
  "tree": {
    "t": "pages", "i": "root",          // t = 控件类型名（进 WidgetOps 表），i = 稳定节点 ID
    "s": { "fg": "text", "bg": "panel", "pad": [12, 8, 12, 8] },
    "l": { "dir": "v", "gap": 8, "align": "start", "grow": "fill", "basis": 120, "cross": 24 },
    "k": [ /* 子节点，顺序即文档序 */ ]
  }
}
```

| 字段 | 含义 | 未识别时 |
|---|---|---|
| `t` | 控件类型名，`WidgetOps.name` | 整帧拒收 `GUI_ERR_KIND` |
| `i` | 稳定节点 ID，事件路由的唯一键 | 缺失即 `GUI_ERR_NODEID`（**不许自造 ID**） |
| `s` | 样式：**当前主题的基线 + 这一格的覆盖**，解成一份堆上的 `GuiStyle`（归属位记在节点上，`widget_free` 随节点释放）；值可以是 `theme` 的**档位名**或裸值串 `#RRGGBBAA`（`pad` 只认四元 `[l, t, r, b]`） | 键名不在册 → `A2UI_ERR_STYLEKEY`（-227）；档位名查不到 / **没有当前主题** → `GUI_ERR_THEME`（-205，**不许拿全零当默认**）；串语法坏 / 装不进那一格 → `GUI_ERR_STYLE`（-216）；形状不符 → `GUI_ERR_SHAPE`（-204） |
| `l` | 布局：**在册十五键** `dir`(v/h/grid/abs/rtl) `align`(start/center/end) `grow`(fix/fill/fit) `gap`(I16) `basis`(I32) `cross`(I32) `margin`(整数 = 四边同值，或 `[l,t,r,b]` 四元数组) `cols`(grid 列数) `x`/`y`(abs 子件偏移，I16)；`basis`/`cross` 取负 = 父内容轴的百分比（-50 = 50%，量级上限 1000%）；`grow:"fill"` 行的 `basis>0` = 权重（0 = 1，全 1 时与旧式逐字节同），解成 `gui_layout_solve` 读的前序规格表（`gui_frame_specs`） | 键名不在册 → `A2UI_ERR_LAYKEY`（-226）；档位名不在册 / `gap` 装不进 I16 → `GUI_ERR_LAYOUT`（-207）；形状不符 → `GUI_ERR_SHAPE`（-204）；**判在建树之前**，坏 `l` 的帧不留树 |
| `k` | 子节点数组；顺序 = 绘制顺序 = 事件语义序 | 叶子带 `k` → `GUI_ERR_SHAPE` |
| `x` | 事件绑定表：`{ "click": "evt_id" }` | 未注册事件名 → `GUI_ERR_EVENT` |
| `v` | 控件载荷值（文本、进度、选项数组） | 形状与 kind 不符 → `GUI_ERR_SHAPE` |

**样式字段（`s`）里允许档位名的唯一理由**：主题的**解析**发生在解帧一处
（每格走 `gui_theme_s_color`：先当裸值串读，读了不是串才去查档位表），
解完写进 `GuiStyle` 的就是裸值。绘制路径永远看不到名字。
`s` 的键名闭集**只有一份**：`gui_frame.bs` 逐键问 `gui_theme_style_key_n/_at`，
也就是问主题那张词表 —— 在帧解码器里再列一份合法键名，换主题时两边各改一半（§8.1 第三条口径的同一条腿）。
两份真相对齐的判点是 `gui_render_headless` 案 14：三棵树只差 label 的 `s`（档位名 / 同色字面量 / 不给），
①② 解出的 44 字节逐字节同、画出的像素逐字节同，①③ 差满整片墨 —— 这才叫「样式走到了像素」，
而不是「挂在树上、画的仍是本帧默认」。

**`l` 里的 `grid`/`abs`/`wrap` 今天不在册**，写了就是 -226 —— 这不是遗漏而是选择：
`gui_layout` 的 `GuiLayoutSpec` 只有 16 字节三档（dir/align/grow），先把闭合的档位表钉住，
再多一档就得先在 `lay_spec_ok` 那唯一的判点上多一站。缺席的 `l` **不是「没设」**：它解成全零行，
而全零就是默认档（v / start / fix / 0 / 0 / 0），`basis=0` 让这一格在父亲主轴上占 0，
所以一棵谁都不写 `l` 的树会塌平。要高度就写 `basis`，或交给 `grow=fit`（`gui_interact` 已为各件装上 `measure`；量不出的件才 -242）。

### 6.2 节点 ID 与事件路由

- ID 由**服务端**分配（模板 slot 名 + 页 id 派生），客户端**从不**生成或改写。
- 命中求解自根向下后序回传：`widget.hit(x,y)` 命中最深者 → 查该节点 `x` 表 → 发对应语义事件。
- 回传帧（客户端 → 服务端）：

```json
{"method":"ui/event","params":{"session":"s-1","page":"req","i":"send","e":"click","v":"把这段需求实现"}}
```

  —— 载荷字段 `v` 由控件的 `on_event` 交出（输入框给正文、单选给选中索引、多选给位图十进制串）。
  **传输归 `net_pipe`/stdio，载荷 JSON 归编解码器**（沿用总纲 §7.3 那句分工）。
- **`ui/event` 是 JSON-RPC 2.0 通知**（无 id、不回话），复用 `rpc_frame.bs` 已有的通知通道语义；
  服务端回给客户端的新树是一条**反向请求 `ui/show`**（与 `session/permission` 同一形状：
  服务端发起、带 id、客户端可回一行确认），因此客户端**不阻塞等待**。
  两个方法名与「谁发起」的表见 [`../agent/README.md`](../agent/README.md) §十一 末与 §13.5。
  审批那条上行通道仍是 `session/permission`（agent README §3.7），**不由 ui/event 兼任**：
  两者混起来，「点了确认按钮」与「批准了一次越界写」就在同一个码上分不开了。
- **`bsclientgui` 的 stdin 解复用已落地**（2026-11-01，S6.1 收口）：含 `"jsonrpc"` 的一行按
  JSON-RPC 解（`ui/show` → 取 `params.tree` 走**同一条** `gui_win_apply`，带 id 的回一行
  确认到 stdout：`{"jsonrpc":"2.0","id":N,"result":{"applied":<rc>,"page":"…"}}`——
  `applied` 就是 apply 的判决，`A2UI_ERR_REV_STALE=1` 也照实写，过期不是故障但不冒充成功）；
  其余一行仍按直出树文本。判据只有一条字节特征（A2UI 树上没有 `jsonrpc` 这个键）；
  其它方法如实忽略并出声，不装懂。三种形状的联调输入由 `tests/probe/ui_show_line_probe.bs`
  一条管道给出（直出 rev1 / ui/show rev1=过期 / ui/show rev2=真画）；
  端到端门禁在 `tests/cases/agent_ui_page_roundtrip.bs`（S6.1）。

### 6.3 帧的尺寸与截断

- 换行分帧 ⇒ **载荷不许含裸换行**：`rpc_frame.render` 已在出口扫一遍并**拒发**（agent README §十一），
  A2UI 树文本走同一个出口，因此本层**免费继承**这一保护，不再写第二份扫描。
- 树文本上限 `A2UI_TREE_MAX = 256 KiB`：超限即 `A2UI_ERR_TOO_BIG`，
  服务端**必须**改成「换树 + 分页」而不是把帧切小——客户端不重组分片。
  这条写进契约是因为切帧会让半棵树合法地画出来（`json_decode` 宽容，agent 侧同类缺陷见其 README）。

### 6.4 模板机制（范式 §6.7）

```
预置模板库（TemplateOps 表）──agent 选择──▶ 模板 id + slots 填充
        │                                          │
        └── 客户端不感知 ◀── 解出具体 UI 树 ◀───────┘
```

- 模板住在**服务端**（agent 段 1238 `HUB_UI_TEMPLATE`），客户端只收到解出来的树。
  本层因此**没有**模板代码——这一条要写成判据：**客户端出现任何模板解析逻辑即破规**。
  （agent 侧的模板目录、slots schema、填充与校验，见 `L6-app/agent/README.md` §十三。）
- 「结构由模板保证，避免生成畸形树」这句范式原文的**验收落点在 agent 侧**：
  畸形树根本不该出得了服务端，客户端只兜底（`GUI_ERR_SHAPE` 整帧拒收）。
- **模板可以组合、可以嵌套子模板**，嵌套深度上限 `TPL_DEPTH_MAX = 6`，
  超出即 `TPL_ERR_DEEP`（服务端判，客户端不知道这件事）。

---

## 七、错误码家族

沿用总纲 §八 的符号语义（**0 成功 / 正 特殊非错 / 负 专属失败**）与 -1..-7 阶段语义。
**段位互斥是硬要求**（agent README §五 的同一课）：`ToolResult.code`、ACP 回执、GUI 回执
都只有一个整数、不带族字段，两个族共用 -1 就让对端无法区分「控件类型不认」与「参数为空」。

| 家族 | 定义处 | 段位 | 成员 |
|---|---|---|---|
| `GUI_ERR_*` | `L4-domain/gui/gui_widget.bs` | **-201..-219** | `ARG -201 / KIND -202 / NODEID -203 / SHAPE -204 / THEME -205 / ICON -206 / LAYOUT -207 / EVENT -208 / SURFACE -209 / BACKEND -210 / FRAME -211 / NOOPS -212 / ROW -213 / NOMEM -214 / CLOSED -215 / STYLE -216 / OPTION -217 / RESOURCE -218`；**-206 与 -218 已由 `gui_icon.bs` 启用**（前者是「库里没这一张门牌」—— 样式那一格 `icon` 与帧里的 `s.icon` 问的就是它，后者是「素材根本没装载 / 文件本身不在」；两个号两个救法：改文档 vs 装素材），**-219 仍空** |
| `A2UI_ERR_*` | `L4-domain/gui/gui_frame.bs` | **-221..-229** | `PARSE -221` / `VERSION -222`（登记未启用，帧版本判等尚无输入可达）/ `TOO_BIG -223`（帧的节点预算 **与** `gui_frame_specs` 的表容量，同一把尺）/ `DEPTH -225` / `LAYKEY -226`（`l` 里的键不在册）/ `STYLEKEY -227`（`s` 里的键不在册 —— 名单只有一份，问 `gui_theme` 那张词表）；`REV_STALE` 是**正数 1**：忽略整帧不算错 |
| `TPL_ERR_*` | `L6-app/agent/ui_template.bs`（**服务端**） | **-231..-239** | `NOTFOUND -231 / SLOT -232 / DEEP -233 / FULL -234 / BADFILL -235 / EVENT -236 / DUP -237` |
| `LAY_ERR_*` | `L4-domain/gui/gui_layout.bs` | **-241..-249** | `UNMEASURED -242 / CYCLE -243 / DEEP -244` —— **已落地**；`NOFIT -241` 只登记不发出（「放不下」在本层是 `overflowed=1` 这个状态，不是失败），等 grid/abs 真出现「非解不可而无处可解」再启用 |
| `TEXT_ERR_*` | `L4-domain/font/hub_text_wrap.bs`（-251/-253/-254）+ `L4-domain/gui/gui_fontset.bs`（**-252 的唯一产地**） | **-251..-259** | `NOGLYPH -251 / FALLBACK -252 / CAP -253 / ARG -254`；**-252 已登记并启用**：只由 `gui_fontset_settle` 发出（文本成立、但宽度里有回退档补出来的），任何别的函数都不发这个码 —— 门禁 `gui_fontset` 案 11 钉住三条腿 0 / -252 / -251 |
| `UI_ERR_*` | `L6-app/agent/ui_page.bs`（**服务端**） | **-261..-269** | `STALE -261`（过时回传 / 非等待页）/ `NOPAGE -262` / `BUSY -263` |

四条口径：

- **`A2UI_ERR_REV_STALE` 是正数**：`rev` 不比当前新，客户端**忽略整帧**并回 1。
  把它编成负数会让「一帧过期推送」在遥测里长得像故障，而它是常态（§6.1 的 `rev` 定义决定它必然发生）。
- **`*_ERR_ROW` 表示「表行本身不对」**（全字段 brace-init 缺失、行距错、访问器拿到 0），
  与「键未命中」（`KIND` / `NOTFOUND`）分开——前者是实现缺陷，后者是契约问题，处置完全不同。
- **`GUI_ERR_BACKEND` 只由表分派产生**，后端内部失败一律在 `BackendOps` 实现体里翻成这一码，
  不许把平台的 errno 透上来（透平台细节 = 范式 §9.1 第 3 条破规）。
- **「画不出来」这四码按救法分，不按现场分**：`-205` 根本没有那档样式（救法：装主题）、
  `-216` 样式在但这一格不成像（救法：改那份 json）、`-209` 文件在但那不是一张能贴的图
  （救法：重烘素材）、`-218` 文件不在（救法：把 `resource/` 里那一份补回来）。
  压平成两码，运维看到的就是一句「画不出来」，两把扳手分不清。
- **新增码前先查全库占用**（agent 十族 + doc/net/render + 本层五族，见两份 README 的表）。
  `HOST_ERR_*` 已被 agent 宿主占了 -101..-108，本层的窗口宿主**改用 `GUI_ERR_*`**，不复用该名字。

每个负码在出口必须经一句**人话理由**（照 `tool_take_reason` 的样子：
`gui_take_reason(rc)`），客户端把它渲进日志行而不是弹模态——`GUI` 是投影壳，不是报错器。

---

## 八、磁盘 schema

| 文件 | 内容 | 预算 / 契约 |
|---|---|---|
| `resource/fonts/*.ttf` | 字体本体（现有 `LXGWWenKai-Regular.ttf`，18 MB，**OFL 许可随附**） | 只读装载；`OFL.txt` 必须与字体同目录交付 |
| `resource/icons.json`（**已建**，由 `tests/tools/icons_bake.bs` 烘出） | 图标库：`{"version":1,"atlas":"icons.png","icons":[{"icon":10,"id":"send","x":16,"y":0,"w":16,"h":16,"advance":16}]}` —— 每条目**两把号**：`icon` 是**门牌**（帧与主题里 `icon` 那一格引用的就是它），`id` 是给人和工具读的名字 | **JSON 文本，不硬编码进 C**（范式 §6.3「resource 目录下 JSON 格式的图标库，不要自绘」）；`icon` 与 `id` 各自全库唯一（撞门牌 = 帧里那个数同时指两块像素），键序即文件序（确定性契约）；未注册门牌 → `GUI_ERR_ICON`；`version` 只认 1；`atlas` 只准是**一个文件名**（带 `/` 直接 -204，「图集在哪」只有一种拼法） |
| `resource/icons.png`（**已建**，8292 B，64×32 RGBA8） | 图集本体；八格图标：六个 16×16（`stop/send/up/pause/menu/caret`… 见 `G_ICON_TBL`）+ 一个 8×16（`ok`）+ 一个 16×8（`rule`） | 与 `icons.json` **同一次工具产出**（一张表同时产像素与文档，不存在「改了表没改图」）；运行期**只贴不画** —— 本层没有任何画一笔的腿；矩形越出图集 → -216（`hub_image_blit` 在边上静默裁剪，装载时不拦就看不出来） |
| `resource/themes/<name>.json`（**已建**：classic / light / modern / webadmin） | 主题参数（下面那份 schema）。四套各有身份：webadmin = 冷灰蓝底 + 靛蓝主色 + 大圆角(12)；modern = 近白蓝底 + 亮蓝(9)；classic = 暖纸底 + 藏青 + 方角(4)；light = 纯白高对比 + 黑主色 + 直角(2) | 档位名是 `s` 字段可引用的符号；**装载失败整篇不收，不许内置默认主题兜底**（兜底会掩盖主题文件缺失，画出「看起来对」的界面）；坏在哪一格就报那一格的码 |
| `config/gui.json` | 交付配置：后端选择（`x11`/`win32`/`headless`）、窗口尺寸、帧预算 ms、缩放 | 照 `bin/bshost.json` 的既有惯例：**密钥永不入配置文件**（agent 侧 `providers.json` 同规） |
| `.gui/cache/glyph/`（可关） | 字形烘焙位图落盘缓存（可选，P3 再决定） | 默认**不落盘**：内存 256 槽 + 淘汰已够（§九），落盘会引入版本失效问题 |

**客户端没有「用户数据」文件**。会话历史、任务树、产物一律在 agent 侧的 `.agent/**`
（agent README §八）。磁盘 schema 里出现任何业务数据即违反「状态在服务器/会话」。

### 8.1 主题文档（`gui_theme.bs` 已落地的口径）

```jsonc
{
  "name": "light",              // 必需、非空；帧里的 `theme` 按这个名字点名
  "fg": "#1E1E24",             // 必需 —— 0 也是一个颜色，缺席不许兜底
  "bg": "#EEEEEEff",           // 必需；同上
  "accent": "#3366CC",         // 可缺席（用不用由 widget 说话）
  "border": "#88888880",       // 可缺席；`#RRGGBB` 补满 alpha，`#RRGGBBAA` 显式给
  "radius": 6,                 // 非负，装不进 I32 那格 → -216（不绕回）
  "pad": [4, 6, 4, 6],         // 缺席 = [0,0,0,0]；给出必须四元 [l, t, r, b]、非负、各 ≤ 32767
  "font_px": 14, "line_px": 20,
  "align": "center",           // start / center / end（缺席 = start）
  "valign": "middle",          // top / middle / bottom（缺席 = top）
  "overflow": "ellipsis",      // clip / ellipsis（缺席 = clip）
  "border_w": 2,               // 非负，≤ 255
  "opacity": 65535,            // 非负，≤ 65535；缺席 = 65535（全不透明是唯一的默认，不是 0）
  "rows": 3,                   // 多行控件给几行；其余控件不读这一格（≤ 65535）
  "icon": 10,                  // 图标门牌（`gui_icon` 那张库里的一条）；0 = 不指任何图标
  "shadow": 3,                 // 主题级层次：0..8 像素，缺省 0；不是 GuiStyle 的键
  "tones": {                   // 档位表：名字 → 颜色串；≤ 64 档，同篇不许撞名
    "text": "#1E1E24", "muted": "#7A7A7A", "danger": "#D32F2F"
  },
  "kinds": {                   // §297：每件控件的外观基线（可选段）。键 = 控件类型名
    "button": { "bg": "#3366CCff", "fg": "#FFFFFFFF", "border_w": 0,
                "radius": 6, "pad": [18, 7, 18, 7], "align": "center", "valign": "middle" },
    "input_line": { "bg": "#FFFFFFFF", "border": "#C9CDD4ff", "border_w": 1,
                    "radius": 6, "pad": [12, 7, 12, 7], "valign": "middle" }
    // …二十一件里设基线的 18 件各一条（datetime/video/scroll 不设）；键名必须在控件册里（写错装载即拒），值与基线同一张词表
  }
}
```

**`shadow` 是整篇文档的调子，不是样式的一格**：它落在 `GuiTheme` 的空格里，
`gui_face_paint` 一处读 `gui_theme_shadow()` 画两圈错位圆角矩形；`GuiStyle` 的
44 字节闭集和帧 `s` 的十五键词表都不为它开口。`modern` / `light` / `classic`
不写这一格 ⇒ 0 ⇒ 绘制腿一行不走，像素与改造前逐字节相同。

**`kinds`（每件控件的外观基线，§297）**：节点最终长什么样 =
**该 kind 的主题基线**（`kinds` 里那一件）+ 本节点 `s` 覆盖。三条口径：

- **主题没写这一件**：节点没写 `s` 就一行不挂（沿帧默认样式，与 §297 之前逐字节同义）；
  节点写了 `s` 才挂「基线 + 覆盖」。`kinds` 是可选段，缺席不是错。
- **键名必须在控件册里**（`widget_find_ops_by_name`）：打错字的条目永远匹配不上，
  等于作者改了却一点没变 —— 所以装载时就拒（-202），不收一篇自欺的主题。
- **颜色仍然只有文档一个出处**：绘制层源码里依旧零个颜色字面量；「按钮长什么样」
  是数据，不是十二条 if。`light.json` 现在带 18 件基线（20 件控件里 `datetime`/`video` 不设；§299 调过一轮、§300 加三件、
  §301 加 checkbox/divider 并统一字段件同尺）：主色按钮
  白字（`bg:#3366CC`、`border_w:0`、`pad:[18,7]`）、输入框与下拉白底细边框 `pad:[12,7]`
  （同尺，见 §十五.2）、进度条浅灰轨道 `pad:[0,4]`、列表/表格白卡 `pad:[12,8]`、
  选择组/折叠白卡 `border:#D5D9DF`、checkbox 无脸（标记即全部）、divider 只拿 border 色 ——
  即「常用的网页控件」的默认长相。

**progress 的数值文字（§299）**：样式给了 `font_px`（非 0）就在条上叠「NN%」，
是**增益不是骨架** —— 无字面/缺字形不画也不出声，条本身一格不减。字色跟底走：
文字中心落在已进度条内、且条灰度 `< 140` → 白字，否则样式 `fg`（不为进度开第二个配色格）。
画在描边之后、裁剪按控件盒；数字与条同源（钳进 0..100 的那一格）。

**在册十五键**：`fg / bg / accent / border / radius / pad / font_px / line_px / align / valign /
overflow / border_w / opacity / rows / icon` —— 名单只有一份，就是 `gui_theme.bs` 的 `G_STYLE_KEYS`
（每行记着「哪一格、几字节、上限多少、什么类别」）。帧里 `s` 的每一个键名都来问这张表
（`gui_theme_style_key_n/_at`），问不到就是 -227；主题基线也照这张表铺。
在解帧器里再列一份合法键名 = 第二份真相，换主题时两边各改一半。

三条落地口径（都是判点，不是风格）：

- **颜色只认串**：合法形状只有 `#RRGGBB` 与 `#RRGGBBAA` 两种，**整数写法一律不收**。
  整数没有长度，`0xFF1E1E24` 读成 A 在前还是 A 在后取决于实现，两处实现都会说
  「我这边是标准的」；串有显式长度，字节序当场可查。存的顺序就是串的顺序：
  `hub_color_pack_rgba`（r 在最低字节、a 在最高）。
- **`pad` 只认四元**：两元写法（`[12, 16]`）今天不在册 —— 「哪个是横哪个是纵」在文档里
  能各说一套，落成代码就是两处漂移。缺席是四边 0，与「全零就是默认档」同一条裁决。
- **档位表的内容来自文档，代码里没有第二份名单**：主题的整个意义就是「这篇文档说了算」，
  在代码里再存一份合法档名，换主题时两边各改一半。于是本层对档名唯一的判点是
  「同一篇里不许撞名（撞了后一格永远查不到，前一个替它说话）+ 每格颜色解得开」。
- **解全成才收，坏在哪一格就报那一格的码**：-204 这一格根本不是那个形状（或缺席）、
  -216 形状对但值不成像、-205 排版档位名不在册、-214 档位表见底；整篇不收时
  `GuiTheme` 出参一个字节不消费（旧主题继续站在原位，热加载进一篇坏文档不会换掉一半颜色）。

---

## 九、内存纪律（长跑服务的生死线，照抄 agent 那三条再加两条）

1. **瞬态（Tier-1 arena）**：解帧中间态、单次布局盒数组、一帧的临时图元。
   **每一帧收尾 `hub_arena_reset()`**——帧是 GUI 的「轮」，不复位就是每帧漏一块。
2. **跨帧存活（Tier-2 真堆）**：当前树、`GuiStyle`、图标图集、主题、字形缓存、注册表行。
   错放进 arena 的树，第二帧就是一片乱码，这类 bug 在 agent 侧被记为「最难查的一类」。
3. **整树替换的释放次序**：先断 `focus` → 后序遍历 `first_child/next` 释放 →
   调 `WidgetOps` 行的 `free`（`impl` 私有状态归该控件家族） → 换 `root`。
   中途任何一步失败都必须停在**旧树完整**的状态；「新树建了一半」在本层不可存在
   ——解树与建树分离：**解码全成才建**，`GUI_ERR_SHAPE` 在建之前，旧树一字节未动。
4. **一个单元、一种所有权**（bug.md §12.2.1 实测 abort）：`BackendOps.surface/present`
   交的帧缓冲归**后端**所有，客户端只借不释；`out` 单元 8 字节，禁止先装借用串再改指堆块。
5. **RSS 三轮收敛进门禁**（借用 `tests/bslsp_corpus.py` 的判据）：`gui_frame_loop` 连续跑
   200 帧注入流，RSS 增量必须收敛。**字形缓存的淘汰是这条的正面判据**——
   `hub_font_render` 的 256 槽已在表满时按 clock 淘汰最久未用的一格（LRU），
   占用计数区分「新槽」与「淘汰复用」；`tests/cases/font_render.bs` 案 8 灌 300 个不同键，
   判 `cache_count == 256` 且最早那格已被换出（§十 请求单第 1 项已销）。

---

## 十、向底层请求单（范式 §6.9：难点不在渲染，在字体排版）

渲染那一层底座**已经够**：表面、bitblt、裁剪栈、圆角、描边、图层、定点光栅全在
（§3.2 清单）。真正不够的是排版。缺口按「谁补」分两列，**不许在 GUI 层绕过自己的下层**
（总纲 §十 末句：回到那一层修复）：

| # | 缺口 | 归谁补 | 判据（怎么算补上了） |
|---|---|---|---|
| 1 ✅ | **字形缓存淘汰** | **已落地：`L4-domain/font/hub_font_render.bs`** | 表满按 clock 淘汰 LRU、复用旧槽不涨占用计数；`tests/cases/font_render.bs` 案 8 灌 300 个不同键：`cache_count() == 256` 且最早那格再取是 miss；RSS 门禁绿 |
| 2 ✅ | **文本换行 + 行盒**（原只有 `measure` 的单串宽度） | **已落地：`L4-domain/font/hub_text_wrap.bs`** | `hub_text_wrap(font, txt, max_w, out 行盒, cap) -> 行数` + `hub_text_wrap_count`（两遍走同一条腿）；CJK 逐字断、ASCII 按词断、行首行尾禁则、行尾空白悬挂；三条负路 -251/-253/-254 且回码时 `out` 一字不动；门禁 `gui_text_wrap` 逐字节 + 四条不变量 |
| 2b ✅ | **把行盒装进框**（对齐 / 按框高裁行 / 省略号回退） | **已落地：`L4-domain/gui/gui_text.bs`** | `gui_text_layout(font, txt, box_w, box_h, line_px, align, valign, overflow, &h) -> 0`；`max_lines` 向下取整（半行不算一行）、`clipped` 与 `full_count` 分开落账、BOTTOM 贴可见块下沿；省略号四条腿（退码点 / 退到悬掉的空白就让位 / 整行让位 / 连省略号都放不下→ 0 行仍是成功）；量宽只经 `hub_text_measure` 一只尺，不在本层重算 advance；档位越界 -207、参数与句柄类型 -254、缺 `…` 字形 -251；门禁 `gui_text_layout` 逐字节 + 三条不变量 |
| 2c ✅ | **把一棵树装进框**（盒求解 + 绘制序） | **已落地：`L4-domain/gui/gui_layout.bs`** | `gui_layout_solve(root, specs, n_spec, avail_w, avail_h, &h) -> 0` 产出**前序盒数组**（`GuiLayout` 1005）+ 写回 `Widget.box_*` + 串起**后序绘制链**；放不下只落 `overflowed=1` 与越界的 `content_*`（状态，不是错误），尺寸一律非负；`grow=fit` → -242（本层不量东西，等 `measure` 供给）；环 → -243 且只有一个产地；超 64 层 → -244；grid/abs **已设档**：grid 用 `cols` 均匀分格（gap 横竖同值），abs 按子件的 `x`/`y` 偏移落盒、尺寸取 `basis`×`cross`（0 = 撑满内容区） | FILL 平均分不派余数；容器不下发（孩子的行自己算位）；`box_*` 与数组漂一格；后序链改成容器先入链 |
| 2d ✅ | **`HubFont` 没有生产者**（`hub_font_add_glyph` 只收调用方手填的矩形，量宽用记录里的 U8 advance、画图用缓存字形自己的 I32 advance —— 同一只字体两把尺） | **已落地：`L4-domain/font/hub_font_bake.bs`** | `hub_font_baker_create(&f, r, &bk)` → `hub_font_bake_text(bk, txt, n)`：把 `HubCachedGlyph` 的覆盖图搬进 `HubFont.atlas`，并把同一个字形的矩形/前进量/基线偏移登记成 `HubGlyphInfo`（**量的尺与画的尺第一次是同一个数**，门禁里逐格相等）。**同尺唯一判点在 create**（字号不合 → -254 且烘焙器一字不写）；**缺字由字面回答**（cmap 查回 gid 0 → -251，一图一记录都不留；形状判不出 —— .notdef 与空格都是零墨有前进），空格类照样登记、不占架位；**失败不消费图集**（-253 字段装不下 / -255 见底，都判在写像素与动游标之前）；架式排布只由「烘焙顺序 + 图集尺寸」决定（同序重放逐字节相同、乱序不同）；搬运只取 `.r` 一格、写入三通道同值（喂一张三格不等的源钉住「上色不在搬运里」）；门禁 `font_bake` 逐字节 9 案 / 21 张突变靶 |
| 2e ✅ | **图集里的覆盖度落不成像素**（`HubFont` 图集存的是覆盖度不是颜色，「画一个字」没有实现处） | **已落地：`L4-domain/font/hub_font_draw.bs`** | `hub_font_draw_cp(f, dst, cp, pen_x, baseline, fore, 裁剪四边) -> 前进量` + `hub_font_draw_text(..., from, to, ...)`：取记录 → 读 `.r` 覆盖度 → 只经 `hub_font_mix` 一点混色。**量的尺与画的尺同一个数**（前进量只从 `HubGlyphInfo.advance` 取，与 `hub_text_measure` 读同一格）；**不代绘豆腐块**（记录里没有 → -251 并停在原地，占位是回退链的概念）；**顶沿由 bearing 反推**（`gy0 = baseline - bearing_y - h`，与烘焙侧的 `bearing_y = off_y - h` 互逆）；参数口径与 `measure` 逐字对齐（`[from,to)` 是字节区间，不是「偏移+长度」）；门禁 `gui_render_headless` 案 12 用**窄字**钉住这条腿：把笔位写成常数 16 在汉字上看不出来（LXGW 的 advance 全是 16），换一串 `i` 就让墨越过量出的宽 |
| 2f ✅ | **一棵树画到一块像素上**（谁先画、未落地的控件怎么办、外观从哪来） | **已落地：`L4-domain/gui/gui_surface.bs`**（1001） | `gui_surface_create/fill/paint` + `set_frame(font, style)` 一写口；**前序**走树（父先铺底、子后叠上），`visible=0` 连子一起不算在这一帧里；未落地回 -212 **只记 `skipped` 不中断**（paint 回正数=几件没画，回负=真坏了）；**表面不设脏标记**（帧级脏已在 `GuiWindow.needs_draw`，两处并存就有两种「要不要重绘」）；颜色只有 `GuiStyle` 四个 U32 一个来源，缺样式 -205 / 样式值不成像 -216 / 没字面与盒被吃没 -209，各指一把扳手；`label`/`progress`/`button`/`pages`/`input_line`/`input_multi`/`list_rows`/`collapse`/`table_view`/`radio_group`/`check_group`/`image` 等二十一件自绘经 `widget_set_draw` 这一个写口登记（正文那条腿只有一份：`gui_glyph_text`，label / button / input_line / input_multi 四件共用；脸与描边那一对也只有一份：`gui_face_paint`，button、pages、list_rows、collapse、table_view 五件共用 —— progress 不共用，它的条夹在脸与描边中间），**认对象包含认 kind**（拿 label 调 progress 的槽回 -201，不回 0 冒充成功）；`pages` 的选页键是 `v` 整数（缺席 = -1 全画，绘制/命中同一判；`visible` 仍是另一条正交的摘除）；`input_line` **只落字、不铺脸**（字段的底归容器那张脸 —— 叶子各内联一份，同一盒上就有两层「谁铺底」），而它的单行是把可绘区高收成一行后交给**同一条**排版腿，于是 `valign` 三档画出同一幅图、盒本来只容一行时它与 `label` 画出同一幅图）；`input_multi` 的可绘区高取 `min(rows × line_px, 盒给出的容量)` —— **两把尺取小**：`rows=1` 时它与 `input_line` 画出**同一幅图**（两条路不许各写一遍），`rows=5` 而盒只容三行时**盒赢**（样式那格不许把墨推到盒外），`rows == 0` 出 -216 而不许漏成排版腿的 -254；`list_rows` 是**第一件不只铺底的容器** —— 它在每张子盒顶（第一个可见子除外）画一条 `border_w` 厚的横线，线取可绘区的宽（`pad` 那一圈不许有线），且这条线的三格全有产地（子盒顶来自布局、可绘区来自样式、`border_w`+`border` 来自 `GuiStyle`），所以今天画；行高数组 / 滚动偏移后来由布局层消费（`gui_layout` 按真实累计行高判窗），「可变高度」与「滚动」已落地（见 §5.6）；`collapse` 的展开位图在 `impl@0` 有产地，箭头按展开位画。线不许出这个盒：裁剪取控件自己的盒，与 `gui_glyph_text` 同一条尺 —— 贴盒底那一行被盒边刀开，出界那一行被裁掉且**不出声**（它是这一帧里真实存在的一件，只是不在这一屏上）；`collapse` 是**第三件会画的容器**，它多画的那件事是**盒顶那一行标题**（§298 起连折叠箭头一起画：`expanded` 在 `impl@0` 有产地了，展开 ▼/收起 ▶；有图标库走矢量 chevron、无库退回字形、标题让出图标宽、基线与标题同一条排版腿）：可绘区的高收成 `line_px`（`s.line_px` 有产地），于是 `valign` 三档画出同一幅图、三档的墨都停在标题带里，而子的带在一整趟「只调父的 draw」之后**一格非脸都没有** —— 父代子画的那一刻这两幅图并成一幅，判据当场失去证人；标题以下那一整带脸数得出整数 `80×112`，**多画一枚恒定的展开三角它就少一格**（展开位图现在在 `impl@0` 有产地，箭头只占标题带、不进子的带）；`table_view` 是**第四件会画的容器，也是这一表里唯一一件二维的** —— 它多画的那件事是**列线**：位置取子盒的 `box_x`、高取这张子盒自己的 `box_h`（布局写进控件的那两格），粗细与颜色与行线同取 `border_w`/`border`；**只画列线、不画行线**（行线那条腿在 `list_rows`，判得更全 —— 表要行线就挂进一个 `list_rows`，两件各画一轴，案 20 的 F 档就是这条的证人），也不按 `w / 子数` 等分、不按可绘区缩进（列宽来自列子件自己的 basis，等分就是现造一格；改 pad 从 10 到 30 整幅图一格不许动，由 2005/2011/2027 三格钉住 —— 其中 2027 是补的：`same_dig` 那八格账对「整片墨换了位置」免疫，见 bug.md §54.2）；门禁 `gui_render_headless` 逐字节 35 案 / 113 靶（112 灭 + 1 靶的落点是语言自己的移位陷阱，见 bug.md §55.6）**+ `image` 那 7 靶 7 灭**（`tests/mutate_icon_path.py`：不认 kind / 门牌 0 也落墨 / -218 并回 -206 / 「装不下」（E 档 -209）那一判没了 / 落点不认 pad（A 档）/ 把图集那一格拉满可绘盒 = **发明缩放** / 源坐标写死图集左上 = **只有换库之后才看得见**） |
| 2g ✅ | **`gui_layout_solve` 那张规格表没有产地**（2c 的判据写的是「一行一节点的 spec 表」，表由谁从帧里解出来没人建 —— 手搭的表能过门禁，真帧照样排不出来） | **已落地：`L4-domain/gui/gui_frame.bs` §七** | `gui_frame_specs(frame, out, cap) -> 行数`：现走一遍模型、按**前序**铺出 `gui_layout_solve` 读的那张表（**表不是第二份真相**，不新增 `GuiFrame` 字段、不新增寿命归属）；`out=0` 是只数行的探针，与出表**同一条腿**（`a2ui_lay_walk`），所以「校验过了」与「出表时另一套规则」不可能同时成立；在册十五键 `dir/align/grow/gap/basis/cross/margin/cols/x/y`（margin 负值 -207、cols 出 U16 -207），自造键 -226、档位名不在册与 `gap` 装不进 I16 各 -207、形状不符 -204；**判在交付之前**（`gui_frame_build` 空跑一遍才建树），坏 `l` 的帧不留树；失败不消费出参（先判后写两遍走，`cap` 小了哨兵一字不动）；缺席的 `l` = 全零行 = 默认档，一棵不写 `l` 的树会塌平（显式后果，要高度就写 `basis`）；门禁 `gui_frame_tree` 案 10 逐字节 14 靶 / 13 灭，存活的那条与原因写在 §十三；**像素侧另有一证**：门禁 `gui_render_headless` 案 13 拿同一棵树解两次帧（一次手搭表、一次帧 `l`），12 格盒 + 布局总账 + 两张像素账全部相同 |
| 3 ✅ | **字体回退链**（码点在当前字体无字形） | **已落地：`L4-domain/gui/gui_fontset.bs`**（1007） | `gui_fontset_pick(h, cp, out, out_slot) -> 0 \| -251`（唯一的记账口，`*out_slot` 给档号）+ 不记账的探针 `gui_fontset_slot` + 与 `hub_font_glyph` 同形的读口 `gui_fontset_glyph`；**回退的前提是同尺度**：字号、行高、图集通道/位深/像素口径五项逐项相等，不合 → -254 且链一字不改；缺字形**只回 -251 并留空 out**，占位符必须由调用方 `set_placeholder` 显式登记且**登记前就存在于某一档**，本层永不代绘方块；**占位算命中不算覆盖**（`glyph` 画得出，`slot/pick/measure` 仍 -251）；整段量宽先交回 `hub_text_measure`（同一只尺），只有它报缺的那段才逐码点补量；`settle` 为唯一的 **-252** 产地且**不动遥测**；门禁 `gui_fontset` 逐字节 16 案 / 28 张突变靶 |
| 4 ⚠ | **host_api 的 .bs 封装** | **已落地 `L4-domain/gui/gui_backend.bs`** | `BackendOps` 两行表（win32/headless）+ X11 薄封装（`hub_x11_*` FFI）；x11 未单列一行（`hub_win_*` 在 X11 平台映射）；生成的 C 不 include 平台头（范式 §9.1 第 2 条） |
| 5 | **提交帧节流 vs `hub_x11_blit_rgb(rgb,w,h)`**（裸 extern，无脏矩形） | L4 封装层内 | 一帧一次 `present`；无脏矩形时用「全帧重绘 + 帧预算」兜，**客户端不假装做增量** |
| 6 ✅ | 剪贴板 | L4 system 域 + 后端 extern | 进程内剪贴板 + Windows/X11 系统剪贴板（X11 走独立连接与隐藏窗口，门禁 `gui_x11_clip_gate`）；无 libX11 的平台读写为空操作（不误报成功） |
| 7 | `lstat`/`realpath`（agent README §六 已记同一条） | `bootcompiler/bscc_runtime.h` | 与本层无关，但图标/字体路径解析用同一套围栏时依赖它 |

**排版是 GUI 的第一号风险**，因此阶段 P0 里「文本布局形状」先于「任何真窗口」落地（§十二）。
`resource/LXGWWenKai-Regular.ttf` 是中文语料，`measure` 的定点精度与 `hub_glyph_flatten` 的
`nseg` 段数都直接影响换行结果——这两处一旦改，逐字节门禁必红，改动要连带重订期望文件并写明理由。

---

## 十一、需要提前定好的契约（范式 §6.10 逐条落点）

| 范式列的契约 | 本文件的落点 | 定稿状态 |
|---|---|---|
| JSON Schema（控件类型/样式/布局/事件 ID） | §6.1 + §5.6 二十一件闭集 | **本文件定稿** |
| 节点 ID 与事件路由 | §6.2：ID 服务端分配、最深命中、通知无 id | **本文件定稿** |
| 布局规则（v/h/abs/grid + 对齐/间距/换行/溢出） | §6.1 `l` 字段 + §4.2 `measure/layout` 两槽；`GuiLayout` 1005 | 形状定稿，求解算法归 P1 |
| 字体与文本渲染选型 | 已有 `hub_truetype` + `hub_font_render`（超采样定点）；不引入 FreeType/stb（复用现成，范式第八部分第 9 条） | **本文件定稿** |
| 图片与资源 | §八：图标一律 `icons.json` + 图集矩形；图片资源走 `HubImage` + `codec/image` | **本文件定稿** |
| 主题 | §八 themes/*.json；§4.1 裸值口径；未装载即拒 | **本文件定稿** |
| 模板描述语言（id/version/slots/组合规则） | agent 侧 `ui_template.bs`（§6.4 客户端不感知；深度 ≤6） | 归 agent README §十三 |
| agent 接口（输入模板目录 + slots 描述；输出模板 id + 填充值） | agent 侧 `agent_show` 动词（同上） | 归 agent README §十三 |

---

## 十二、模块清单与落地阶段

### 12.1 模块清单（`gui_widget.bs` / `gui_frame.bs` / `gui_window.bs` / `font/hub_text_wrap.bs` / `font/hub_font_bake.bs` / `font/hub_font_draw.bs` / `gui_text.bs` / `gui_layout.bs` / `gui_fontset.bs` / `gui_surface.bs` / `gui_icon.bs` / `gui_theme.bs` / `gui_svg.bs` / `gui_interact.bs` / `gui_backend.bs` 已落地；★`gui_eventq.bs` / `gui_frame_loop.bs` **在树上不存在**（2026-12-14 实测 `ls` 无此二件），见下方树里的 ⏳ 标记）

```
L4-domain/gui/                       # 领域能力（复用 media/font 底座，不落业务）
  gui_widget.bs        # Widget 布局 + WIDGET_* 枚举 + WidgetOps 表 + 访问器      （§四、§五）
  gui_surface.bs       # ✅ 已落地：GuiSurface = 自有 HubImage + 本帧现场（字面/默认样式）+ 前序走树合成；**不设脏标记**（§3.1 落地口径）
  gui_layout.bs        # ✅ 已落地：一次求解出前序盒数组 + 后序绘制链（v/h/grid/abs + gap/align/grow/cols/x/y）（§四）
  gui_text.bs          # ✅ 已落地：对齐/多行组装/省略：GuiTextLayout（换行在下层，不重做） （§十之2）
  gui_theme.bs         # ✅ 已落地：themes/*.json 装载（解全成才收）+ 基线样式现铺 + 档位名/`#RRGGBBAA` → 裸值（只在此处解）+ 在册十五键里 `icon` 那一格**存门牌不存矩形**（问的是当前库：没素材 -218、库里没这张 -206）（§八、§8.1）
  gui_icon.bs          # ✅ 已落地：icons.json 装载（解全成才收，负路不吞图集）+ 「id/门牌 → 图集矩形」两条腿一个解析点（未命中 -206，不画占位）+ 素材不在 -218 + 当前库这一格（`set_current` 只收已装载的壳，`free` 连它一起抹）（§八、§七）
  gui_fontset.bs       # ✅ 已落地：多字体回退链（同尺度收档 / 首中即止 / 占位不算覆盖 / settle 发 -252）（§十之3）
  gui_backend.bs       # ✅ 已落地：X11 薄封装（hub_x11_* FFI）+ BackendOps 两行（win32/headless）（§4.3）
  gui_frame.bs         # ✅ 已落地：A2UI 帧 → 树 → Widget（解全成才建）+ GUI/A2UI 错误码 + 帧里的 `l` → 前序规格表（§六、§十之2g）
L4-domain/font/                        # 换行地基（已落地；本层调用它，不在这里重做）
  hub_text_wrap.bs     # ✅ 已落地：断点求解：逐字断/按词断/禁则/悬挂 → 行盒数组    （§十之2）
  hub_font_bake.bs     # ✅ 已落地：真 TTF 覆盖度 → HubFont.atlas + HubGlyphInfo 登记（§十之2d）
  hub_font_draw.bs     # ✅ 已落地：图集覆盖度 × 前景色 → 目标像素，回前进量（§十之2e）
  hub_font_color.bs    # ✅ 已落地：彩色位图数据腿（CBDT/CBLC 白名单解析，format 17 → PNG → RGBA）（§313）
  hub_font_colr.bs     # ✅ 已落地：彩色矢量分层（COLRv0/CPALv0 白名单解析 + 层栅格化：TT 轮廓展平→非零环绕填充→前景/调色板色落墨）（§319/§320）
L6-app/gui/                          # 展示壳（三行职责）
  gui_app.bs           # app 层：字体/主题/图标/配置/后端窗口/消息总派发          （§四）
  gui_window.bs        # mainwindow 层：整树替换 + 焦点 + 命中 + 状态机           （§5.7）
  gui_frame_loop.bs    # 未单独成模块：帧循环实现在 gui_app.bs 的 gui_app_run()（§3.1）
  gui_eventq.bs        # 未单独成模块：设备事件 → 语义事件（node_id 路由）在 gui_app_route / gui_interact  （§6.2）
  bin/bsgui            # ⏳ 待落地：交付入口（--config config/gui.json；headless 供门禁）；当前交付件是 bin/bsclientgui
tests/cases/
  gui_widget_shape.bs   gui_layout.bs        gui_text_wrap.bs   gui_frame_tree.bs
  gui_text_layout.bs   gui_icon_theme.bs    gui_render_headless.bs  gui_event_route.bs
  gui_rss_frames.bs    gui_theme.bs         gui_fontset.bs     gui_icon.bs
  hub_path.bs          png_roundtrip.bs     png_filter.bs      hub_text.bs
  gui_render_theme.bs   gui_widget_shape.bs   gui_layout.bs   ...（`bash tests/run.sh` 跑全部）
```

### 12.2 阶段

| 阶段 | 交付 | 判据（离线，不碰窗口） |
|---|---|---|
| **P0 形状** | 视图布局 + 三张表 + `WIDGET_*` 枚举 + 错误码 + 门禁桩 | `bshost --check` 全绿；`core.bs` 双表登记（区间式，§二）；空实现全部回专属码，**不出现 0 冒充成功** |
| **P1 排版与布局** | ✅ `font/hub_text_wrap`（换行地基）+ ✅ `gui_text`（对齐/裁行/省略）+ ✅ `gui_layout`（盒求解 + 后序绘制链）+ ✅ `gui_fontset`（回退链，**定义并发出 -252**） | 逐字节：一段中文需求 + 一个框 → 行盒数组文本（`gui_text_wrap` 判断行、`gui_text_layout` 判原点与裁行）；一棵树 + 一行一节点的 spec 表 + 一个框 → **前序盒数组**（`gui_layout` 判装进框）；三档同尺度的字体 + 一句混排 → **档号、覆盖率报告与两条腿同值的宽度**（`gui_fontset` 判「归谁、自不自足」）。这一关先于任何像素（§十首句） |
| **P2 自绘 + headless** | **已落地**：`gui_surface` 合成 + `label`/`progress`/`button`/`pages`/`input_line`/`input_multi`/`list_rows`/`collapse`/`table_view`/`radio_group`/`check_group`/`image` 二十一件 `draw`（第 12 件 `image` 是**唯一一条不经过排版的落墨腿**：门牌 → 图集那一格 → 可绘区，取证也从库里回读，见案 23）+ `hub_font_bake`/`hub_font_draw` 字体层桥 + **帧里的 `s` 接到绘制**（案 14）；**没有一件留在 NOOPS**（案 7 的 `landed == WIDGET_N` / `stubbed == 0` 就是这一句的账） | **门禁 `gui_render_headless` 已登记期望**：A2UI 帧 → 320×240 表面 → 逐字节像素摘要（三十五案；案 23 = 门牌走到像素那七档 A～G，案 24 = **换一座库**走到像素那五档 A～E，其突变靶在 `tests/mutate_icon_path.py`，S1～S7 全灭）。这是本设计能进门禁的唯一原因 |
| **P3 真后端** | `x11` / `win32` 两行表 + 事件回传 + 单树替换闭环 | 手工验收：登录 → 输入需求 → 看进度 → 收结果，四页跑通；`poll` 与 `present` 各一次 |
| **P4 与 agent 合流** | ✅ 2026-11-01：服务端模板目录 + `agent_show` + `ui/show` 下行（`host_show_frame`/`host_show`）+ `ui/event` 通知接线（键名 `session/page/i/e/v`，agent README §十三）+ `bsclientgui` stdin 解复用（§6.2 末） | 门禁 `agent_ui_page_roundtrip`（不再是纸面的 `agent_ui`）：一个剧本「服务端选模板 → 填槽 → 下发树 → 客户端解帧抄节点 id → 点击回灌 → 落账清 waits → 换页再下发」在 `tests/cases/agent_ui_page_roundtrip.bs` 逐字节可重放（headless，47 断言）；联调管道 `tests/probe/ui_show_line_probe.bs`。**点按钮的命中求解（`widget.hit` → 语义事件）仍归 P3 真后端**——门禁里的「点击」是装配层直接给出事件，输入源还没有 |
| **P5 移动薄适配** | Android / 鸿蒙各一套薄适配（范式 §6.8），仅 `BackendOps` 加行 | 双路径验证：libtcc JIT + 目标工具链 AOT；任何一边失败都是 bug（总纲 §十） |

**阶段 P2 的 headless 后端不是「临时糊的测试分支」，是 `BackendOps` 的正式一行**（§4.3 第 3 条）。
它是这份设计的支点：有了它，范式里那句「GUI 是投影」第一次可以**被机器判定**——
同一棵树的字节就是投影的全部真相，人眼看界面只用来验收「好不好看」，不用来验收「对不对」。

---

## 十三、门禁清单（判点先于代码）

| 门禁 | 钉什么 | 突变靶（改坏哪一句必须红） |
|---|---|---|
| `gui_widget_shape` | 20 件闭集、表查找两个入口一致、行访问器、brace-init 全字段、未注册 kind → -202 | 表加行不改 `WIDGET_MAX`；`widget_find_ops_by_name` 与 by-kind 分派到不同行 |
| `gui_text_wrap`（**已落地**） | 行盒数组逐字节（`start len hang width cps hard ends_nl` 七格一行）：CJK 逐字断 / ASCII 按词断 / 中英混排 / 显式换行与 CRLF 同构 / 空行是行 / 词内硬切 / 禁则**移动断点** / 行尾空白悬挂 / -251 -253 -254 三条负路回码时 `out` 一字不动。每案另套四条不变量：字节全覆盖、行首尾相接、不越框、断点两侧无违禁标点 | 禁则表删一条（`，`被顶到行首）；断点记录挪到溢出判定之后（每行白丢一个字）；`TW_SC_END` 退回 `bp`（悬挂被算进内容）；LF 不进位（原地不动跑到行数上限）；缺字形回 0 宽；`cap` 判成 `>=`（恰好装满被当溢出）；词表把汉字也算成词字符（逐字断被并成词）；**注**：省略号与裁行不在本门禁 —— 那是下面一行的 `gui_text_layout` |
| `gui_text_layout`（**已落地**） | 行盒装进框之后的三件事：① 原点——`align` 三档 / `valign` 三档，逐行印 `x y`，且**只换档位不换排版**（案 1/案 2 同一段文本），使「原点算错」与「行盒算错」分成两个红点；② 裁行——`max_lines` 向下取整（案 13 的 `45/20` 钉住它不许向上取整）、`clipped` 与 `full_count` 分开落账、BOTTOM 贴的是**可见块**下沿而不是全款；③ 省略号四条腿——退码点（案 5）、退到悬掉的空白就让位（案 12：`len` 只到最后一个非空白字节）、整行腾不出就再少留一行（案 5/6）、连「一个字 + …」都放不下就 0 行**仍然是成功**。另钉 -207 档位越界 / -254 参数与句柄类型非法 / -251 缺 `…` 字形三条负路，且每条都在调用前把 `out` 槽填成非零旧值、回码后必须为空 | `max_lines` 改向上取整；`clipped` 不落账；`align=END` 不做负位移收拢（同一棵树在两个后端画出两个左边界）；`valign` 拿 `full_count` 算 `used`；省略号一步都不退码点；让位时不减 `keep`；截断不扣悬字节（`len` 把行尾空格算回内容）；截断不收 `hang`；缺 `…` 字形时回 0 假装成功；句柄类型守卫形同虚设 |
| `gui_frame_tree` | 解全成才建（坏帧后旧树完整）；**同页**`rev` 不新 → **+1 忽略**（换页一律收下：服务端每页各起版本号）；close 后 -215；深度 >6 拒；256 KiB 超限拒。**案 10（已落地）：帧里的 `l` → 前序规格表**——① 谁都不写 `l` ⇒ 三行全零，**全零就是默认档**（v/start/fix/0/0/0，不写 `l` 的树会塌平，显式后果）；② 三行各写一部分，逐格回读（dir/align/grow/gap/basis/cross）；③ 探针（`out=0` 只数行）与出表**必须是同一个数**，且等于树上的节点数，`cap` 小了先出声、哨兵 0xAA 一格不动；④ 坏 `l` 整帧不收：自造键 -226、档位名不在册 -207、`gap=65536` 装不进 I16 -207（不绕回 0）、`basis` 写成文本 -204、`l` 不是 map -204；⑤ 两处都坏的帧报 **-226 而不是建树那条 -204**，把「`l` 判在交付前」这个次序钉死，并验坏帧既没种上树也没换掉当前模型；⑥ 四种坏入参各 -201。**案 11（已落地）：帧里的 `s` → 一份 `GuiStyle`**——① 没有当前主题时带 `s` 的帧整帧不收（-205，**不拿全零当默认**：全零的 fg/bg 同为黑色，画出来是一篇「刚装好主题」的正常界面）；② `set_current` 只认已装载的那一篇（塞垃圾 -201，且当前格一字不动）；③ 档位名覆盖与字面量覆盖解出**同一份 48 字节**（`diffm`=0），且 `s.fg` 恰等于 `gui_theme_tone` 那一格；④ 缺席的格子继承基线（bg 保持基线色，只有 fg 被换）；⑤ 五种拒绝各报自己的码：自造键 -227、档名不在册 -205、数格里写文本 -204、`radius=65536` -216（不绕回）、`"s":5` -204，每条之后**旧树那一格指针不变、指向的 48 字节一字未动**；⑥ 帧级 `theme` 点名：与当前主题不合 -205、不是文本 -204、缺席不查；⑦ `gui_theme_free` 之后当前格归零，同一篇帧文本从此 -205（热加载放掉主题后**拿垃圾画**是这条判点唯一针对的事） | 建到一半即换 `root`；`REV_STALE` 编成负数；rev 跨页比（每次切页都被判过期，界面卡死在第一页）。案 10 的 14 张突变靶实测 **13 灭**：键名关删掉 / `gap` 的 I16 界放宽 / 交付前那次空跑拆掉 / 缺席 `l` 的默认值挪一档 / `basis` 的类型关删掉 / `dir` 的类型关改判 INT / `cap` 判成 `>` / 探针看不见 `cap` / 键名单里 `cross` 写错 / `dir` 与 `align` 字典各挪一档 / 整个 `l` 读丢 / `l` 不是 map 也照读 / 行槽位挪一格。**存活一条（诚实记账）**：`a2ui_lay_walk` 自己的限深 —— 它与 `a2ui_build` 那半**同值**（都回 -225），输出里没有「谁先出声」；两条一起删才红（实测）。它不是冗余：`json_decode` 不限深，而这条腿跑在交付之前 |
| `gui_theme`（**已落地**） | 一篇主题文档的装载 = 「档位名 → 裸值」的唯一解析点，167 行逐字节：① 正例逐格回读（四色经 `unpack_rgba` 拆回 r/g/b/a、radius、`pad` 四格顺序、font_px/line_px、三个档位名各落 1、**不写 `opacity` 是 65535 而不是 0**）；② 23 篇坏文档各报**坏掉那一格自己的码**（-204 形状 / -216 值不成像 / -205 档名不在册 / -214 见底），且每篇之后当场再铺一次样式并与快照逐字节比 —— **旧主题一格未动**（`cmpm`=0 既进基线也被 chk 认）；③ 必需色：缺 `fg`/`bg` → -204，不兜底成黑（0 也是一个颜色，兜底的后果是「字和底同色」而不是报错）；④ 颜色只认 `#RRGGBB`/`#RRGGBBAA`：整数写法、`0x…` 前缀、长度 6、坏位落在**任意一对**（含最后一对与 alpha 那一对）各 -216；⑤ `pad` 两元写法 -204、含负数 -216；⑥ 档名撞号整篇不收——实测 `ir_map_find` 只回第一条，收了就是后一格永远查不到；⑦ 档位表 64 档收下、65 档 -214 **而不是「留下前 64 档」**；文档 65537 字节 -204，且拿一篇**本来合法**的长文档验它（去掉长度关就会收下——截断与见底的差别在此可分）；⑧ `free` 抹平整格（留一个 `type=1002` 的空壳会替下一篇主题说话），此后 `style`/`tone`/`tone_count`/`name` 一律 -201/空指针，同一块内存还能再装一次；⑨ `s_color` 四路：裸值直接进、档名去查、**写了 `#` 就语法错到底**（不许回落到档名）、都不中才 -205，且失败时出参还是上一格那个数；⑩ **案 6 `icon` 那一格**：先**探库**再判文档（`iconprobe(10)` 回 10、`iconprobe(999)` 回 -206 —— 「库里到底有没有」由库自己说一次，不让文档那条腿自证），五篇文档各回自己那一格的码（在册 → 0 且样式里存的是**门牌 10 不是矩形**；范围内没这张 → -206；负号与超上界 → -216；整数格写成名字 → -204，**不回落去查档名**），再 `set_current(0)` 把素材整个撤走：`0` 不查库也不出声，而同一个 `10` 回 **-218 而不是 -206**（两个号、两种救法），撤走之前那次失败**旧主题一格未动**，素材回来同一个号又回 0（**这一格问的是当下**） | 25 靶 25 灭：句柄守卫倒转 / 颜色只验前两对 / 半字节换位 / 整数不判上界（65536 绕回 0）/ `pad` 不判负 / 档名表末位不可达（`ellipsis` 查不到）/ 必需色守卫倒转 / **档名撞号判点失效** / 档位表上限放宽 / 文档长度上限放宽 / 默认不透明改全透明 / 裸值语法错回落到档名 / 缺省 alpha 改 0 / radius 上界改 0（合法值读不到）/ `line_px` 差一格 / alpha 那一对不判语法。**两条先存活、补判点后重跑的账记在 bug.md §46**：撞号那条比的是「项」而不是「项的键」（判点一直空转，是产品缺陷不是门禁松）；而「只钉基线不被退出码认」的 pint 那批也补成了真判。**本轮另加 7 靶 7 灭，全部落在 `icon` 这一格**（`python3 tests/mutate_icon_path.py`）：T1 整条跳过查库（收下不存在的门牌）/ T2 `x != 0` 改成 `x >= 0`（**0 也去查库**，「不指任何图标」从此必须要求素材在场）/ T3 查库失败改回 -204（两码并一码）/ T4 没素材的 -218 并回 -206 / T5 下界放宽到 -4096（负门牌绕回成一个大整数）/ **T6 删掉词表里 `icon` 那一行** / T7 `style_key_n` 回 `countof-1`（帧层交付前判「`s` 里有没有不在册的键」就少判一格）。T6 这一条值得单记：**「不认得的键」与「缺席的键」在结构体里同形**（装载照词表逐格去文档里取，删掉那一行就等于这一键从未存在），所以红法是「`pint(sty6.icon)` 从 10 变 0 + 那五篇负路文档统统回 0」六格齐响，而不是某一格替这一键报了名 —— 唯一读得出因果的一格仍是「**收下之后那一格印不回那个数**」。 |
| `png_roundtrip`（**已落地**，四案 —— 严格说不是 GUI 的门禁，是图标这一刀的**地基**） | `png_decode` 此前**一条判据都没有**（`png_encode` 被 `render_png` 用过，解码器却从没被读过：编码器的正确性不能替解码器作证）。图案由 `x/y` 直接算出（`R=x*8+y, G=200-x, B=y*3+7`），**行、列、通道三个方向都不同**，所以任何「右移一格」「通道序换掉」都会改动不止一格；四通道**逐字节比每一个通道值**而不是比哈希（这一条腿输的正是「每一格都错一点」），三通道与单通道各走一遍（通道映射那三行才有产地），四条负路都必须回 0（空指针 / 长度装不下魔数 / 截断的流 / IDAT 长度改成超大 —— 最后那条在动手前先钉住偏移 37 那四格确实是 IDAT，否则改的是别人的长度，白判），另钉同一张图两次编码逐字节相同（**素材可复现**这件事的产地就在这）。落地这一跑一次抓出三处：行错位（没跳过每行开头那个滤波标记）、块长不判（越界读**还回一张非空的图**）、解多解少都放行（半张图算成功，后半张是 `calloc` 的零）。详见 bug.md §56.1 | 四案全绿（两宿主逐字节相同，`bash tests/run.sh png_` → **PASS=2**）；**滤波还原那四条腿（Sub/Up/Average/Paeth）不判** —— 编码器只写 `ft=0`，要有非零滤波的字节才喂得进去，得手工拼一条 zlib 直存流：**那是下一轮另立的那一张**（`png_filter`，见下一行）。**本轮订正一格**：这张考卷曾被告知「`when raw_len != raw_cap` 那一判的产地在案 3 的截断流里」，实测是错的 —— 案 3 那种截断死在外层 `clen`（`idat_len == 0` 就返回了），从没走到那一判（撤判后 `png_roundtrip` 输出逐字节相同；见 bug.md §60.5） |
| `png_filter`（**已落地**，十一案 —— §59.8 ① 那笔三度顺延的账结掉，§60.9 ① 紧跟着也结） | 四条滤波腿的独立考卷，`png.bs` 只 import 四份、**bshost 0.85 s / bscc 0.09 s**（§58.6「新像素证人另立新文件」的第二次执行）。判点不是「参照实现 == 被测者」，而是**「解出来的每一格 == `pat(x,y,通道)`」**：参照实现只用来造输入（把图案正滤波成字节流，手工拼 zlib 直存块 + 三个块 + CRC），两边错不到一块去。十一案：① **案 1 手算字面档**（3×2 灰度、六个滤波字节全是纸算常数，测试侧一个算法都没有；Paeth 的 a/b/c 三分支各点名一次，两处 mod 256 绕回）；② 案 2 `ft=0` 对照组（搬进搬出那两趟循环本身不许赖给别人）；③~⑥ 案 3~6 四条腿各一张流，每腿三格判点（**有输入** `neff>0` / **逐格解出图案** / **与上一腿的字节流不同**），案 5 另带 Average 的两格输入证人（`nsum>0` 打死「不除 2」、`nodd>0` 才打死「取整方向」），案 6 数出 Paeth 三分支命中各 >0；⑦ **案 7 没有第五条腿**：标记字节 0→5 必须整张不收，救法是改回 0 立刻解出图案（顺带钉住解码器**根本不验 CRC**，这条负路只可能由那一格标记挡下）；⑧ 案 8 第二张手算档，专为 `pb == pc` 那处平局（稠密档四个通道的梯度一条都不满足 `b-c = -2(a-c)`，数不出来）；⑨⑩ 案 9/案 10 是同一条流的两个方向 —— 外层框自洽而块头把 `LEN` **说大**（只有 inflate 源侧那一判拦得住）/ **说小**（三条全放行，只剩最终长度那一判红着）；⑪ **案 11 给「定长」二字造输入**：删掉 IHDR 尾部四格（`color`/压缩/滤波/隔行）、长度 13→9、后面整段前移 —— 外层 `clen` 算的是 `9 > 72-8-12 = 52`，**放行**，而 `depth`/`color` 按**固定偏移**读，于是站在 `color` 位置上的是 IHDR 自己那四个 CRC 字节的第一格；那一格**刻意写成 0 = 灰度**（本解码器不验 CRC，案 7 已钉），是给撤判那条路最宽容的元信息 —— 撤掉 `when clen != 13` 之后解出的是一张 **3×2、1 通道**且像素是真图案的图（本文件把它自己那三格印出来），拦在这张图与「整张不收」之间的只剩那一判定长。反方向（`clen > 13`）不另立案：`break` 是同一处；`@description` 里那条**按构造测不出来**的诚实留白：`when written + len > out_cap` 撤掉后两张考卷都逐字节相同 —— 任何「写多了」都让 `written != raw_cap`，最终长度判据先替它把答案说了，而「没有越界写」这件事输出型突变测不到，所以它不进突变表（bug.md §60.4） | 落地这一跑**第一跑就红在一处真缺陷**：`ft=5` 被当成 `None` 放行、回一张非空的错图（`png_unfilter` 改回码 + `png_decode` 收成整张不收）。突变表新增 19 靶全杀（PG1~PG18 + PR1）：四条腿各一条「整腿不可达」、两处 `<=` 平局各一条、`left`/`up`/`ul` 三处偏移各一条、行基址与搬回不跳标记各一条、调用点 `bpp` 写成 1、三条数据长判据里可测的两条、**IHDR 定长那一判一条**（PG18，案 11 是它唯一的产地）—— 墙钟 **6 m 22 s**，`CAUGHT=59 MISSED=0 ABORT=0`，跑完 `png.bs` sha 与跑前同值（**`48a3f0ae…`，PG18 那一刀源码一字未动**）。另按 §60.9 的要求把 `out_cap` 那一判**重估**了一遍：撤掉后两张考卷输出与各自期望逐字节相同、退出码 0 —— 理由从「我以为」换成了读数，照旧不进突变表 |
| `png_dims`（**已落地**，十四案两族 —— `png.bs` 里唯一一处会越界写的地方，§72） | 尺寸上限考卷。A 族（十二案，走 `png_decode`）判「回空指针」与「不崩」：**修之前案 1 当场 SIGSEGV**，所以这一族不是「红一格」而是「进程死」—— 而这正是修好之后它该有的形状（上限判在**分配之前**，于是 8 GiB 那一档也是瞬时返回，一个字节都不分）。IDAT 里的字节数**与 `w*h*ch` 无关**（`mk` 的 `dlen` 是独立参数），案 1/6/8 让 IDAT 恰好装**绕回之后**那个数，于是「解出来的 == `raw_cap`」那一格是绿的，尺寸是**唯一**拦得住的东西（与 `png_filter` 案 9/10 同一族：外层自洽、内层说谎）。十二案的分布：`w=2^30,h=4,ch=1`（积 `2^32+4` → I32 里 4）／`w=2^30,h=1`（不绕，真值 1 GiB —— **上限判那一格的产地**，与案 1 分家）／`ch=4,w=2^28,h=4`（同一个 `2^32+4`，钉「绕不绕由**积**决定不由 `w` 决定」）/`w=-1`（两档都算出 0，而 `hub_calloc` 把负数当天文数字的 size）／`w=4,h=2^30`／`h=8`（绕回 8）／`w=2^30+1`（绕回值改一格）／`w=2^30,ch=4`（**`stride` 自身就绕**：`2^32 ≡ 0`，于是 `h*(stride+1)=h`）／`w=0` 与 `h=0` 两档零尺寸；再加**上界之内解得出来**的 4×4 灰度与 4×4 RGBA 逐格比对（图案按**裸缓冲里的位置**定义，`i == 0` 那一格是滤波标记、钉成 0，真被拷进像素区时它与图案那一格不同）。B 族（两案，走 `png_raw_cap`）问边界的两侧，**零分配**：单通道 `cap(PNG_RAW_MAX-1,1,1) == PNG_RAW_MAX`（放行）而 `cap(PNG_RAW_MAX,1,1) == -1`（判死）；四通道 `cap((m-1)/4,1,4) == 4w+1` 放行、`w+1` 判死（`4w+1` 是奇数而 `2^26` 是偶数，四通道这一侧没有恰好等于上限的 `w`；边界落在 `4w+1` 上，与单通道的 `w+1` 不同一侧）；负数与零尺寸两档也在 B 族。**B 族为什么单独成案**：A 族要问「放行侧真的解出来了」就得让 IDAT 里真有 64 MiB 字节（`raw_len == raw_cap` 要求），一张 64 MB 的门禁输入换不来更准的读数；而 B 族问的是判据本身，**两个数、零分配**。**第一版把边界写在 A 族、判据取「不崩」，实测 `>=` 写成 `>` 时它照绿** —— 判据是空的；改法是让判据问得到那个数，于是把那一格提成具名函数（B 族的由来） | 4 刀未红/漂移 0 + 2 组等价各自确认不红 + 2 条结构型如实记为「量不出」（`python3 tests/mutate_png_dims.py`，与 `mutate_icon_path.py` 那 19 刀 png 靶**不重叠** —— 那些刀打在「流里的字节」，这一组打在「IHDR 里的两个数乘起来」）：**P1** 乘法的位宽退回 I32 → A 族红且**进程死**（SIGSEGV）／**P2** 上限判 `<` 写成 `>=` → **只有 B 族**红（单通道边界那一格）／**P3** 撤掉上限判 → A 族红且**进程死**（1 GiB 那一档照分）／**P4** 撤掉 `w <= 0 || h <= 0` → B 族四格红。**E1/E2 改 `PNG_RAW_MAX` 的值（128 MiB / 1 MiB）不该红** —— 这是有意的：上限是**政策**（写在 `png.bs` 那句注释里），B 族的判据写成 `PNG_RAW_MAX` 本身（`const` 对导入方可见）而不是它的字面值，于是「上限这个数改大改小」在门禁里**没有判点**，判点是「有没有上限」（P3）与「上限比不等号」（P2）。第一版把 B 族写死字面值，于是 E1/E2 都红了 —— 记在这里是因为那两条红是「判据钉住了政策」而不是「判据塌了」（`raw == 0` 与 `img.pixels.data == null` 两条要真的分配失败才红得出来，输出型突变测不到「没有越界」，与 `png_filter` 对 `written + len > out_cap` 的记账同源） |
| `agent_gui_roundtrip` | **三份真相逐字节对得上**：agent 词表 ⇄ 客户端 `G_WIDGET_OPS` ⇄ 帧文本；解出的树与模板意图同构（类型名/节点 ID/载荷/事件掩码/样式档/子链序） | 词表删一行；`x` 掩码归零；载荷键 `v` ⇄ `s` 互换 |
| `gui_event_route` | ID 服务端分配、最深命中、通知无 id 不回话、`ui/event` ≠ `session/permission` | 命中改前序（点外层吞掉内层）；客户端自造 ID |
| `gui_layout`（**已落地**） | 前序盒数组逐字节（一行 `x y w h`，另有一行 `n avail_w avail_h content_w content_h deep overflowed` 的账）：① 主轴——v/h 两档 + `gap` 推进 + `grow=fix/fill`，FILL 的余数**归靠前的孩子**（案 2 的 67/68 就是这条规则本身，案 6 用两次求解钉它不许随机平分）；② 交叉轴——三档贴边逐案对印（案 3 只换 align 不换主轴，让「交叉轴错」与「主轴错」各红各的），`cross=0` 是撑满而不是零宽；③ 溢出是状态——主轴 demand 超框、交叉轴超框各落 `overflowed=1` 与越界的 `content_*`，尺寸一律非负、位移钳零；④ 两处不漂——前序再走一遍树，逐节点比数组那一格与 `Widget.box_*` 那四格；⑤ 谁的孩子谁排——案 14 同一棵树同一只框，只把**儿子那一行**的 dir 从 h 换成 v，孙子就从横排变纵排（这一格之差就是本判据）；⑥ 后序绘制链——案 13 印字顺序 `CDBFEA` + 链长。负路：`grow=fit` → -242（本层不量东西）；兄弟环 / 父子环 / 声明比树小 → -243；65 层深链 → -244；参数与句柄八条 → -201；dir/align/grow/gap/basis/cross 七条闭集 → -207，每条都在调用前把出参槽填成**另一个对象的地址**、回码后必须为 0 | 容器 `layout` 不下发（孩子的行自己算位，案 14 红）；后序链改成容器先入链（案 13 的字顺序红）；`Widget.box_w` 不写回（案 5 漂 5 票）；FILL 平均分不派余数；主轴/交叉轴溢出不记 `overflowed`；交叉轴位移不钳负；深度预算不设防；`grow=fit` 不出声（拿 basis=0 凑）；spec 首格按 4 字节读（读 `dir` 却把 `grow` 也读了进去）；`cross=0` 不撑满；盒数组倒着填；`lay_count` 的预算拆掉（案 8 挂到超时）；声明数不等于树数也照解；`gap` 不参与主轴推进；根行不校验档位。**注**：本层没有哈希表，§十三 原写的「子链保序改成哈希序」在这里没有可对应的突变——链序的唯一可见产物是后序绘制链，就用它当靶 |
| `gui_fontset`（**已落地**） | 18 案逐字节（每案先印案号，再印档号 / 宽度 / 报告字段）：① 尺度五项各换一项（案 2 字号与行高、案 3 通道 / 位深 / 像素口径）→ -254，而**印的是链长不变**，不是「链被检查过」；② 97 同登两档（宽 16 与宽 6）→ 案 6 因此分得开「首中即止」与「挑后面那档」，案 13 再量一次同一串；③ 案 4 四只坏指针：空 / 一只活着的 HubImage / 一张码点表 / **尺度全对但 `header.type` 被改写成图像的字体**（这一只才是 `fs_font_is` 只判身份的靶）；④ 案 7 先把 12 字节出参填满哨兵，再要求失败路径一字不动（`sum12`=924、`*out_slot`=4444）；⑤ 案 8 钉遥测 = **Σ档号**（65 先单独量一次：主字体命中记 0 而不是记 1，「涨档号」与「涨次数」在此分开），且 5 圈 slot 探针跑完计数器一字不动；⑥ 案 9/10 钉「**占位不是覆盖**」：`glyph` 画得出、`slot/pick/measure/settle` 一律 -251，登记必须那档**真有**这个码点、撤销必须两个数一起归零；⑦ 案 11 钉 `settle` 三条腿 0 / -252 / -251、报告**总是写满**、且**不动遥测**；⑧ 案 13 钉「一尺两腿」：主字体全覆盖时链宽与 `hub_text_measure` **逐字节同值**（36/36），含回退时链给 48 而单层给 -251，空格塞在回退字中间仍不计宽；⑨ 案 15 形状自检（视图字段与注释写的偏移逐格同址，另有 `72%8=0` 与 `12%8=4` 那格算术 —— 它是「几何暂存与档号暂存不能共用一块」的证据）；⑩ 案 16 全体读口对垃圾指针哑掉（回 -1/-254，**不回 0**）+ **借用不拥有**：放了链，字体还在原处认得 A。负路：尺度五项 / 身份改写 / 坏指针 / 链满 / cap 越界 → -254；全链不覆盖 → -251；**-252 只在 settle「成立但不自足」那一腿** | 28 靶逐条实测全红。尺度关口各删一行（`size_px`/`line_height`/`channels`/`depth`/`format` → chk 20/21/30/31/32 红）；`fs_font_is` 类型关删掉 → 案 4 那只身份改写的字体被收下、链长红一格；`fs_cp_ok` 上界 / 下界各删；`gui_fontset_is` 类型关删掉 → 案 16 直接段错误（exit -11，出声）；走链改成**从后往前**（挑后面那档）；`pick` 未命中也写出参 / 漏记 `missed` / **记的是次数不是档号**；`slot` 探针改为记账 / 把占位当覆盖 / 档号判反（回退档当缺字）；`glyph` 未登记也回非空；`advance` 改用 `glyph`（占位算宽）/ 把负码压成 -251；`settle` 不再发 -252 / 自己动账 / 把 `n_pri` 当 `n_fb` 报；`create` 回绝时不归零出参；`add` 不看容量 / 不 declare 标尺；`measure` 单层尺改判口径（-251 也整段回）/ 补量腿把空格算进宽；`set_placeholder` 不验那档真有此字 / 不看档号上界 / 撤销只认 slot；`free` 顺手释放借来的字体。**注（诚实记账）**：把 `measure` 的「整段先交回 `hub_text_measure`」删成「一律逐码点补量」是**等价突变**——全覆盖的串两条腿本来同值，且编译器会先以 `E0015 不可达代码` 挡回这种删法；所以这条判据取反方向当靶（-251 也整段回，案 13 的 48 立刻红），「同一只尺」由 36/36 那一格钉住而不是由删除线钉住。**§314 彩色腿（案 17，视图 72→88）**：链尾的最后一档（§八）——灰度全链不覆盖才问 CBDT/CBLC 位图（`hub_color_glyph`），attach 三条同尺度负路（空链无标尺 / strike ppem ≠ 链标称字号 / ttf 解析坏）+ null 指针 + **显式换腿**（已挂再挂 -254，先 detach）；命中记 **FS_COLOR_SLOT=4096** 虚拟档号与**合成记录**（x=y=0——像素不在任何图集里，凭档号分辨、经 `gui_fontset_color_image` 取像素，拿合成坐标当图集矩形抄 = 画别人的像素；w/h 取解出的位图尺寸、advance/bearing 取 CBDT smallGlyphMetrics，字节类型天然落在记录格域内）；measure 走既有补量腿零改动（A❤中 = 8+12+16）；settle 彩腿覆盖记**自己的格**（SR_R2 覆盖数 / SR_R3 宽度，不混进 SR_FB/SR_FBW）且回 -252（真覆盖但不自足）；**遥测分工**照旧（col_hit 只由 pick 记，settle/slot/glyph/color_image 都不记账）；占位次序：真像素优先于兜底（彩腿在挂时 glyph w=8，撤腿后同一码点落占位 w=16，pick 仍报缺）；素材程序内构造（mini TTF ppem=16 对齐链标尺，照 hub_font_color 门禁配方）。金标 65→83 行（案 15 的 SIZE 一格 + 案 17 十八行），diff 先核后录逐字节复核。**§315 管线接链（视图 88→96）**：链的 advance **物化成排版视图字体**（wrap_font，§九）—— wrap / measure / 省略号全部走原有单真相腿，没有第二套断行逻辑（①只登记链覆盖的码点，缺字从 -251 原样透传；②视图字体不是拿来画的，atlas 1×1 哑格；③链结构一变 add/attach/detach 作废重建）。**绘制只有一条墨腿**（gui_fontset_draw_text）：灰度档出那只档自己的图集（hub_font_draw_cp）、彩腿出解出的 RGBA 位图逐像素过 hub_font_mix —— 不写第二条乘加公式；彩腿基线按 CBDT 约定（顶沿 = baseline - bearing_y），与灰度的 off_y - h 差一个 h，由档号分辨口径。消费者：gui_glyph_text 的链分支（surface 挂链 `gui_surface_set_fontset`，同尺度链字号 ≠ 样式 font_px 回退单字体腿（§316 修订：缺字在那里 -251 出声，硬拒收会让非标尺字号整页废图）；链未挂旧路径逐字节不变）。**§317 彩腿查询缓存（案 18，视图 96→112）**：§八五——解出的位图钉在彩腿生命周期里（FS_CACHE_N=4 槽环形，满了覆盖 cursor 槽、旧图先还），三口共用同一缓存：读口 `gui_fontset_color_image` 交**克隆**（所有权随图交出的契约不变，调用方照旧两步 free）、探测腿与落墨腿拿**借用**（一律不放）；detach/free 逐槽归还（显式换腿纪律的另一半——缓存永不跨腿）；**col_decodes 只在真现解时走数**（png_decode 真跑几回，缓存命中不数——缓存有没有用、命中有没有发生，读这一个数就走样不了）；码点不在不进缓存不计数；缓存建不出来退旧语义现解现放（正确性与无缓存时相同）。案 18 素材五个 4×4 纯色 PNG 彩字码点（0x2764..0x2768→gid 1..5，CBDT metrics 各格不同），col_decodes 0→7 逐格对上：首问现解 1、克隆不涨、pick 命中不涨、装填 2/3/4、第 5 个挤出最老（TP 重问 6）、未逐出者不涨、跨口命中不涨、detach 再挂真现解 7、码点不在不涨；克隆两份同活必不同址且像素逐格同。**同文件记录值回（sret）是雷区**：案 18 首版 `c18_png` 回 HubSlice 当场段错误，改「PNG 字节直接写进缓冲、只回 I32」绕开（sret 真修仍在遗留清单）。**§318 突变靶登记（A/K 族，同一张表）**：**17 靶 = 12 CAUGHT + 5 等价** —— A1 null 放行（崩 0xC0000005 = 出声）/ A2 显式换腿（1712）/ A3 同尺度（1707）/ A6 登记不写 ppem（1710+1803 跨案）/ K1 撤腿不清缓存（1837+1839）/ K4 cursor 不取模（第 5 次 put 越界写，崩 = 出声）/ K5 命中读格错位（六格）/ K6 命中写格互换（三格）/ K8 读口计数缺（十二格红）/ K9 探测口计数缺（1751——证人就是本轮补的 1750/1751）/ K10 缓存建不出来（十二格红：每问都现解）/ K11 克隆自抄（六格红）逐条有格发言；A4 坏 ttf 收下（**被 ppem<=0 二道闸兜住**——首跑预期 CAUGHT 翻案为等价）/ A5 无 CBLC 也收（语料无此类字体）/ K2 撤腿不还图 / K3 逐出不还旧图（泄漏类无行为证人）/ K7 clone 交借用（悬垂读在「free 不复用不擦除」的运行时不可观测——契约仍在，登记为运行时语义边界）五条等价。**案 17 补两条证人 chk 1750/1751，金标逐字节不变** |
| `gui_render_headless`（**已落地**） | 真帧 → 320×240 表面 → 像素**逐区取证**（`n minx miny maxx maxy sr sg sb sa`，空区印四个 `-1`）：卅五案 = 建面全零 / 全链与遥测三格 / align 三档各钉「镶嵌由布局决定」/ clip 与 ellipsis 各钉「墨不越盒」/ progress 六档钉钳位与 floor（`pct=7` 那一档才可分 floor 与 round）/ border 取的是 `style.border` 那一格 / **二十一件逐件点名**（二十一件全回 0，`stubbed` 必须数得出 0；本帧默认样式必须给成合格入参 `rows=3` **且带上在册的那张门牌**，否则 `image` 只会走「icon=0 → 不落墨」那条腿，它的 0 与「画出了东西」的 0 在案 7 里分不开 —— 像素证据在案 23，不在这里）/ 负路清单（-205、-216 字号与字面不合、-216 负内边距、-209 无字面、-209 内边距吃盒、-216 负半径、0 空文本、装错现场留着旧指针、表外 kind → -202）/ 现场一写两口 + 样式「自带 > 默认 > 无」三档 / 两帧逐字节相同 / 父子同树**判前序**（案 11 改判：父这张脸被整张盖满、子的墨**格数与最右列**与它单独画时全等 —— 把 `gui_paint_node` 的下钻改成先子后父，父就把子擦掉，而两件照样各回 0、`painted` 照样是 2；这一格判的正是「件数对、像素错」那类）/ **窄字**钉「量的尺与画的尺同一个数」；⑬ **案 13：帧里的 `l` 走到像素** —— 同一棵树解两次帧（一次不写 `l` + 手搭的表，一次把同一份意图写进 `l` + `gui_frame_specs` 现铺），12 格盒逐格比（差值之和为 0）、布局五格总账逐格比、两张像素账并排逐字节相同，钉的是「换了产地不许换结果」；⑭ **案 14：帧里的 `s` 走到像素** —— 三棵树只差 label 的 `s`（档位名 `muted` / 同色字面量 `#7A7A7Aff` / 不给），各解各画：①② 那 44 字节逐字节同、盒与两格账目逐格同、**画出的像素逐字节同**（档位名不是装饰，它解出来就是那个数）；①③ 差满整片墨（`s` 真的驱动绘制，而不是「挂着样式、画的是本帧默认」）；归属位 1/1/0（帧里带的归树所有，没带的就没有）；⑮ **案 15：button 的三层各取自样式哪一格** —— 同一个盒上第一次叠脸（`bg`）、边（`border`）、字（`fg`），四档各只动一格：**A** 直角无 pad，字到不了的右侧带里脸数恰为 `100×40`（「脸铺满盒」要数得出整数，就得避开正文落过的那一片 —— 在整盒上数脸，量的是「脸减字」，抗锯齿每糊一格它就少一格）、整张面上只有这一块脸色、不越盒左界一格、`border_w=0` 就一格描边都没有、正文在场；**B** 只加 `pad=8`：右侧带脸数与包围盒与 A **全等**（pad 是把字推进去的，不是把脸缩小的）、pad 那一圈无墨而总墨数不变（推的是位置，不是字数）；**C** 描边+圆角：中心仍是脸、盒角那一格交还底色、描边与字两层同时在场（绘制顺序错了字就没了）；**E** 只给圆角不给描边 —— 把「半径进了几何」从「描边盖住了角」里分出来；**D/F** 空正文两档：`v:""`（空串，进排版腿但不落墨）与**整格不给 `v`**（空指针，压根不进排版）—— 两条腿各自回 0、脸照画。**尚未覆盖**（原计划里的另一条）：同进程 ACP 与跨进程 A2UI 画出同一像素；**§306 案 33：modal 遮罩+卡片+关闭语义** —— A closed（唯一写口翻 0）：modal 零墨 + children 可见性跟着翻（ghost 判据：遮罩色/卡片脸/正文墨全表面一格没有，正名控制 = 只剩 pages 脸）；B open：遮罩 = 爬根盒逐格压暗（pages 脸 60,60,70 × 140/255 floor → 32,32,38 可复算，卡外总数 = 全表面−卡片盒 精确数）、卡片脸在场、遮罩色进不来、children 墨不出卡片盒；C 关闭语义走 gi_event_modal 真事件腿（UP 盒外回 2 且 children 可见性翻、盒内回 0 不关不吞）；**§310 案 34：datetime 渲染** —— 文本墨真落（格式化串 "2026-11-20 10:30" 的字形全在烘制字面里）、墨不出盒、光标竖条只在聚焦态在册（不聚焦一格 accent 没有）、负路认对象（拿 label 调 DTI 的槽回 -201）；**§311 案 35：video 渲染** —— 素材程序内造（4 帧 64×36 RGBA：红/绿/蓝/白，不落盘）：帧像素真落（红墨>0 且切帧后红退蓝进）、进度条 accent 在册（比例随 seek 走）、未 attach = 合法空态回 0 不落墨（census 同 image 缺席口径）、帧 > 可绘区 -209（本层不缩放）、坏素材 attach 拒 -201、attach 0 = 清空回空态、free 只放 impl 视频归调用方（帧还能读）、负路认对象 -201 | 14 靶全杀：可见性判反、`skipped` 记进 `painted`、字号判据取反、钳位上界抬到 2^20、floor 改四舍五入、`frames` 改减、label/progress 的 kind 判据各换一档、默认样式读成字面指针、基线不减 bearing、advance 改成 `+1`、不下钻、丢兄弟、像素地址回空。案 13 另加 6 靶：`basis` 写成 `cross` 那一格 / `gap` 的键名打错 / 记盒记错对象 / 画错对象（区域与控件身份错配）/ 探针回 0 / 记录的宽度加一 —— 全灭。**案 14 另加 4 靶**：`gui_style_for` 永远回本帧默认（绘制不读自带样式）→ ①③ 逐像素同，红；`widget_set_style(w, sty, 1)` 的归属位改成 0 → 红（且那 44 字节当场泄漏，这是唯一能看见它的地方）；`gui_theme_style_of` 不走基线只覆盖 → `font_px` 掉回 0，三趟全 -216，红；**第四条记在另一张门禁上**（`gui_theme_free` 不清当前格）：案 14 里没有输入能碰到它（实测 MUT-NOOP），`gui_frame_tree` 案 11 收尾那一格才是它的靶。**另有两条设计上证伪不了的靶**（不冒充成绩）：图集三通道同值 → 读 `.r` 与 `.g` 同解；帧级脏已在 `GuiWindow.needs_draw` → 表面这一格本来不设。**案 13 的一条等价突变**（记在 bug.md §45.5）：`cmp13` 里删掉「宽」这一格的比较 → 存活，因为两趟盒本就逐格相等，没有输入能让四格里只有一格分开；把方向反过来（**记录**时给宽 +1）立刻红 —— 所以这一格判的是「记下来再比」这条腿活着。**案 15 另加 7 靶**（全部 CAUGHT）：脸铺在可绘区而不是盒（`pad` 一加脸就缩）/ 描边取 `accent` 而不是 `border` / 按钮不画正文（三层少一层却回 0）/ 半径不进几何（样式里有、画出来是直角）/ 空正文当故障出声（无事可画回 -201）/ `pad` 不推字（正文按外盒起笔）/ 脸取 `accent` 而不是 `bg`。第五条第一次跑出 MUT-NOOP：`v:""` 是**空串**不是**空指针**，走的是排版腿，碰不到 `text==0` 那一格 —— 补了 F 档（整格不给 `v`）才是它的靶（bug.md §48.2）。**`pages` 落地另加 7 靶（P1..P7 全部 CAUGHT）**：P1 走树改成后序（先子后父 → 父这张脸把子擦掉，1106 红）／ P2 容器回 0 但不铺底（回 0 冒充画过）／ P3 脸取 `accent` 而不是 `bg` ／ P4 不认 kind（拿 progress 调 pages 的槽也照画）／ P5 零宽高盒静默成功（坏盒不出声）／ P6 负半径不当不成像 ／ P7 脸铺在可绘区（`pad` 一加，容器缩一圈）；P1 这一靶在 `pages` 落地前是**设计上证伪不了**的（父不铺底，后序与前序画出的像素逐字节相同），所以它先记在 bug.md 里当「已知无输入的靶」，等容器真的铺底了才翻成判点 —— 抽取 `gui_face_paint` 那一刀先与旧基线**逐字节相同**才允许改期望（纯改形的证明与落地的证明分成两次），见 bug.md §49。**案 16 另加 9 靶（Q1..Q9 全部 CAUGHT）**：Q1 `input_line` 也内联一张脸（盒内 bg 数不为 0）／ Q2 不收成一行（「单行」这句承诺没人兑现 —— 第二行长出墨来，且 `valign` 三档不再同图）／ Q3 收成「一行减 4」（第一行自己被裁掉下半，与 `label` 的第一行不再同一批墨）／ Q4 不认 kind（拿 label 调这一格照画）／ Q5 空正文回 -201（无事可画被当故障）／ Q6 不校验字号与本帧字面同尺 ／ Q7 内边距吃盒不出声（坏入参照样落下墨，且落的是排版腿的 -254 —— 码族当场走偏）／ Q8 没字面回 0（一幅空图冒充画过）／ **Q9 裁剪按可绘区而不是盒** —— pad 那一圈里的墨被一并裁掉。Q9 这一靶在写 G 档之前是**没有输入**的（pad 传 0 时可绘区与盒同值，改哪条都画得出同一张图）：补了「pad=18 逼字越出可绘区」那一档，它才第一次可判，与 §48.3 是同一条读法的第二次应用（补输入，而不是记一句「证伪不了」）。**`input_multi` 落地另加 9 靶（R1..R9 全部 CAUGHT）**：R1 盒那把尺不作数（`ib.h = fit` 无条件，样式说几行就几行）／ R2 样式那把尺不作数（钳永远不成立，`rows` 白给）／ R3 行数 off-by-one（多算一行）／ R4 删 `rows<=0` 守卫（坏样式漏成排版腿的 -254）／ R5 钳错尺（只用 `line_px`，`rows=2` 也只画一行）／ R6 不认 kind（拿 label 调这一格照画）／ R7 空正文回 -201（无事可画被叫成故障）／ R8 不校验字号与本帧字面同尺／ R9 给字段脸（「底归容器」那条负口径被破）。**两把尺取小的那一格，第一次跑出的不是 MUT-NOOP 而是 MISSED**（退出码 0、输出却变了）：R1 让第四行越出盒底，被盒边刀开的那几格像素是**半覆盖**、颜色不等于纯 `fg`，「精确配色数墨」那把尺看不见它 —— 于是本案换第二把尺 `nink`（横带内「与底不同」的格数，即 `region` 的数法）并把「第三行以下连一格半行都不许有」写成判据；R8 第一次是 MUT-NOOP：`styoff` 那格的 `rows` 是 0，-216 由 `rows<=0` 喊出，字号那条有没有人一样 —— 把 `rows` 给到 1，让**只剩这一把扳手在发言**，它才翻成判点（同一条读法见 §48.3、§50.3，这是第三次应用；见 bug.md §51）。**`list_rows` 落地另加 11 靶（S1..S11 全部 CAUGHT）**：S1 第一行也画线（`seen > 0` 改成无条件 —— 「第一条线在子盒之前」这条口径没了）／ S2 线长取自盒而不是可绘区（`ib.x`/`ib.w` 换成 `v.box_x`/`v.box_w`，D 档那两格端点立刻错位）／ S3 线位取自序号不取子盒顶（`cv.box_y` 换成 `ib.y + seen * TH18`，C 档隐藏第二行时第三行的线挪到 70）／ S4 `border_w == 0` 那一格永不成立（改成 `== 255`）—— B 档当场从 `0 0 16000` 变成 `0 640 15360`：零厚度那一格**不是「画不出东西」**，它落成了别的东西（多 640 格 border 色、脸被啃掉同样 640 格），判据 `b_edge == 0` 与 `b_face == 16000` 两头同时红／ S5 可见性判反（`cv.visible != 0` 取反，隐藏件留线、可见件不留）／ S6 裁剪出盒（`gfx_set_viewport` 挪到整面，出界那一行在列表下面长出墨来 —— A 档 `a_out` 就是这一格的靶）／ S7 颜色取 `accent` 而不是 `border`（与 button 那条同一族）／ S8 不认 kind（拿 label 调这一格照画）／ S9 负半径不当不成像 ／ S10 `seen` 永不推进（每一行都当成第一行，全盒零条线而回 0）／ S11 线的右端多画一列（`ib.x + ib.w - 1` 改成 `ib.x + ib.w`）—— 只有端点尺 `cmaxx` 量得到：A 档（pad=0）那一列正压在视口右界上、被裁成同一幅图，D 档（pad=30）里它落进可绘区右侧那圈空地，`d_max` 才红。**一档量不到不等于判据弱，是那一档的输入分不开这两幅图**（同一条读法见 §52.3）。**本案另有一处「先补输入才谈得上判」的记录**：分隔线与脸的外描边**同色**（都取 `style.border`），于是「第一行贴着列表顶」这一档在设计上证伪不了 —— 量窗两侧必须让开一圈描边（`WX18=60`、`PX18=50`），且第一行子盒故意不贴着列表顶（`RYA18=40` 而列表顶在 30），否则「线」与「边」是同一批像素、S1 那一靶根本翻不出来。这是 §48.3 那条读法的**第四次应用**（补输入，而不是记一句「证伪不了」；见 bug.md §52）。**`collapse` 落地另加 10 靶（T1..T10 全部 CAUGHT）**：T1 可绘区不收成一行（`ib.h > one` 那条永不成立）—— 红 1905/1906/1909：TOP 档照样对，MIDDLE 把标题推到 y≈70、BOTTOM 推到 y≈110，两档的标题带零墨、子的带长出 206 格非脸；**这一条正是「收成一行」只在 valign 非 TOP 时有像素后果**，所以三档必须都摆；T2 标题排到盒底（`ib.y = box_y + box_h - 30`）—— 红 1905/1906/1925/1924（连 E 档那一次「给对了就画得出来」也不在标题带落墨了）；T3 父代子画（在父的 draw 里循环调子的 `gui_label_draw`）—— 红 1906/1925/1914/1917：「只调父」那幅不再是空的，两幅并成一幅，且**空标题那一档代子画、空串那一档不代**（子的循环挂在 `text == 0` 的早退之后），两种「没有字」当场不是同一幅图；T4 脸缩成零面积（容器不铺底）—— 红 1906/1907/1925/1914：右侧带 8960 格脸一格不剩，「与脸不同」那把尺于是把整盒都数成墨；T5 空标题当故障出声 —— 只红 1915（一处一票，干净）；T6 槽不认 kind（`kind != COLLAPSE` 那一支从 -201 改成回 0）—— 只红 1920：拿 label 走这一条槽，拒了也不出声；T7 负半径不拦 —— 红 1921/1923（坏入参照样落下 22204 格）；T8 没字面回 0 —— 只红 1918；T9 字号与本帧字面不合不拦 —— 红 1918/1919；T10 `valign` 在这一件里另起一笔（MIDDLE 时 `ib.y += 20`）—— 红 1905/1906/1909。**T10 第一次跑的时候 1909 没红**：A 档那三张账当时用的是 `region` 的数法（比参考底色、四通道合计含窗口每一格），脸一铺满之后整片墨上下挪 20 行，`n`、包围盒、四个合计**一个都不变**（三条账逐字节同）—— 于是另立 `digink`：只数与**这一件自己的脸**不同的格、合计也只加这些格，把脸从账里减掉，墨的位移才露出来（同一靶现在红 1909）。**这是「一把尺对哪一格发言」必须逐条指名的一次**（§48.3 的第五次应用；见 bug.md §53.1）**`table_view` 落地另加 12 靶（T1..T12 全部 CAUGHT，案 20 的 28 格判据 2000..2027）**：T1 列线按表盒三等分而不是按子盒（`cv.box_x` 换成 `ib.x + ib.w / 3 * seen`）—— 红 2005/2011/2027，外加 D/E 档那几张间接的；**这一靶第一跑只红了 D/E 档**，因为三张子盒我当时摆在 50/110/170 —— 正好是可绘区 180 的三等分，等分那一种错误画法与真实现同解，尺⑴当场没有证人（把两张挪到 112/176 之后它才出声，bug.md §54.1）；T2 列线贯通全表（高取表盒）—— 红 2006/2007/2008；T3 线上端从可绘区顶起 —— 红 2007/2008/2010/2027；T4 顺手把行线也画了（子循环里补一条横线 = 同一件事的第二条腿）—— 红 2008（全盒 border 总数被推高）与 2021（表那一横带里多出线）；T5 第一张子盒左边也画线 —— 红 2004/2008/2015/2021；T6 隐藏的子不跳过 —— 红 2014/2015；T7 `seen` 的推进挪到可见性之外（「第一张」跟遍历序）—— **只红 2015**；T8 `border_w == 0` 时连脸也不铺 —— 只红 2013；T9 去掉 `gfx_set_viewport`（出盒那一段没人裁）—— **只红 2017**，因为 A/B/C/D 四档的子盒全在盒内，裁不裁是同一幅图（§54.5）；T10 线厚写常数 1 而不取 `border_w` —— 红 13 格（全局口径，一处红不完才对）；T11 槽不认 kind 且不吭声 —— 只红 2022；T12 没样式出 -209 而不是 -205 —— 只红 2023。**两条本轮改到的判据自身**（门禁不是被审者，但判据说错话同样要记）：① B 档那句「改 pad 整幅图不许动」原先只由 `same_dig`（全表面八格账）发言，而它对**左右平移**免疫 —— 条数、包围盒（由脸给）、四通道合计三重不变，于是补了 2027 这把钉在列上的 `vln`（bug.md §54.2）；② F 档那句「横线长度取自父的可绘区」旧写法 `TH20 * (CC20 + CW20 - CA20)` 量的其实是**量窗的宽度** —— 子盒一挪，那条线根本没动而数字从 356 变成 360；改成 `TH20 * (BW20 - 2 * PAD20)` 才与 `gui_list_rows_draw` 里 `ib.x .. ib.x + ib.w - 1` 同一产地（bug.md §54.3）。**`image` 落地另加 7 靶 7 灭**（`python3 tests/mutate_icon_path.py` 里那七条绘制靶；编号也叫 S1–S7，与上面 `list_rows` 那批 S1..S11 不是同一张表）：S1 `draw` 不认 kind（拿 label 调这一格照画）—— F 档／ S2 去掉 `s.icon == 0` 那一判（**门牌 0 不再等于「不落墨」** —— 案 23 的 D 档就是它的证人：0 那一片一格都不该涂）／ S3 没素材回 -206 而不是 -218（B、C 两档同码 —— 两个号、两种救法在绘制这一侧也并成一码）／ S4 去掉「图比可绘盒大就不画」那一条（E 档那条 -209 出口没了，越界那段交给 blit 静默裁掉一角）／ S5 落点写死 `0,0` 不加 `pad`（画到表面原点 —— A 档那句「落点 = 可绘区左上」与墨包围盒就是证人）／ S6 铺 `ib.w × ib.h` 而不是图集里那 `w × h`（**自造缩放** —— A 档逐格比色与 E 档那句「一格都不许多」同时红；像素是从图集里搬的，不是重新画的）／ S7 blit 的**源**坐标写死图集左上 `0,0`（`ib.x, ib.y, a, r.x, r.y` → `ib.x, ib.y, a, 0, 0`；A 座真素材那一块恰在图集左上，所以案 23 全绿 —— 只有案 24 换了库，那块不在 0,0 了，逐格比色才第一次出声。**这条是本轮新造的第二座库才让一枚老突变变得可判的**）；**案 31（§304）：矢量腿走到像素** —— 门牌 40（`vec` 册首格）画真帧：墨真落了（fg 色像素 > 0）、墨不出格（盒内墨全在可绘区左上起的 24×24 视口里，`paint` 的 viewport 契约在生产面上的证词）、墨单色且就是样式 `fg`（几何是白模，颜色在绘制时给：全盒非底色数 == fg 色数）；**案 32（§305）：滚动条抓取视觉 + select 头带悬停** —— 抓取中（impl@12，真事件腿由拖拽腿写同一格）滑块色从 tint(45) 提深到 tint(70)（复算 (113,113,120)，与 26→79 / 45→94 同一条 floor 式）；select 收起态 hover 上/摘下两向：头带铺 tint(26) 精确 bg 一格不剩（案 27 口径）、摘掉后精确 bg 恢复 |
| `gui_render_theme`（**已落地**，六案，120×44 面） | README 挂了很久的那一格「主题缺失 → -205 **且不画任何像素**」的落地。**另立新文件**而不是往 `gui_render_headless` 上长：bug.md §58.6 量明那张 27 s 里 16 s 是 import 闭包，长一行体也要按整份闭包付；这张只带 16 个 import、bshost 实测 **17.7 s**（`timeout 30` 余 12 s），`bscc` 同案 **0.35 s** 且**逐字节同解**。三个 -205 的**产地不同而码相同**（① 外壳点名：帧写 `"theme":"dark"` 而当前是 light；② 当前格为空；③ 铺样式那一步 `gui_theme_style_of` 要基线），所以**每条负路都带着自己的救法证人出场** —— 否则「回 -205」可以只是「谁也画不出」：① 案 1 正例收下、有墨、模型留在现场，并把这一幅**整面逐格快照**（一格一个 packed RGBA），后面每一格负路都比它一次；② 案 2 名字不合 → -205 且**三格现场一起判**：出参表面指针仍是 0（半幅界面没有产地）、`GuiFrame` 缓冲 0xAA **一字未动**（拒绝不消费出参）、`gui_frame_model()` 还是上一篇（现场没换掉一半）；再于同一刻推入点名对上的那一篇 → 收下且 `cmpsnap == 0` **逐格等于基线**，最后钉「收下才换现场」；③ 案 3 当前格清空后**先推点名的帧**：-205 且三格现场齐（产地① 的另一端 —— 「没装载」与「装载的不是那一篇」是同一把扳手的两个位置），**再不点名的帧照收**，画出与基线逐格相同的一幅（`theme` 那一键只判收不收，不参与绘制；**缺席不查**）；④ 案 4 带 `s` 的帧在无基线时 -205、一格不画，且**每一格都写成 `#RRGGBBAA` 的裸值版同码**（不拿全零当默认 —— 全零的 `fg`/`bg` 同为黑色，画出来像「刚刚装好主题」），同刻不带的帧照旧收下，装上 light 后同一篇的墨**就是 `muted` 那个数**（`cmpsnap>0`、数得出 122 那一格、默认色 240 一格都没有）；⑤ 案 5 `theme` 写成整数 → **-204**，且**有主题与没主题两刻都是这一个号**（类型判在「哪一篇」之前，不许并进 -205）；⑥ 案 6 一字未改的案 2 那一篇在当前换 dark 后**被救回**：画的正是 dark 的 `muted`(32)，light 那个数(122)一身都不是，与 light 那幅 `pixdiff>0`；反过来点名 light 的那一篇此刻 -205 —— **一次换，双向都判**（与 §58 那条「热加载是一次换，不是单向改写」同一条纪律，这一格落在主题侧）。两篇主题除 `name`/`fg`/`muted` 外**基线逐格相同**，否则案 6 那一次「换了色」说不清是档位换的还是基线换的 | TG1 「缺席不查」改成「缺席也回 -205」→ 六格红（305/306 案 3 不点名那篇、407/408 案 4 的救法证人、409/410 案 4 装上 light 那一趟；**案 4 三格用的帧全都不点名**）／ TG2 那一键的形状码并进 -205 → 案 5／ TG3 只问「当前有没有一篇」不问「点名的是不是这一篇」→ 案 2 与案 6 的反向／ TG4 撤掉 `a2ui_style` 里「没有基线就出声」→ 案 4 两档（`python3 tests/mutate_icon_path.py`，四条全 CAUGHT） |
| `gui_rss_frames` | 200 帧注入流 RSS 收敛；字形缓存有界；每帧 `hub_arena_reset` | 缓存不淘汰；树替换漏放 `impl` |
| `bsclient_pages_gate`（**已落地**，自判无金标） | 四主题 × 三尺寸单页全渲染（页=1 渲染=1 失败=0；tall=0 short=0）+ 三条直判探针：`margin_probe` 子盒 `20 20 60 10`、`list_varh_probe` 三档滚动逐格对表、`input_sel_probe` 选区/剪贴板/词编辑/控制字符 36/36、`accordion_probe` 收起段让位逐盒对表 + 缺字负臂（少一档字面则整页必须出声失败，`rendered=0 failed=1`） | 页面 JSON 坏一页 / 主题缺一色 / 字号槽溢出 / 负臂不再失败（缺字被静默吞成空页） |
| `gui_x11_key_gate`（**已落地**，2026-12-08 加） | 真实 X11 窗口（xvfb）上由 `XSendEvent` 注入 11 种按键，事件表与金标逐行对表：方向键/编辑键归一化成 VK 码（Left=37 而不是 keysym 低 8 位的 'Q'）、Shift/Ctrl/Alt 进 `btn` 位（含 Ctrl+Shift 同时按下）、Ctrl+字母抬成大写字且**不再另发 CHAR**、普通字母 KEY+CHAR 成对。负臂两条：对不存在的窗口注入必须失败、金标删一行比较器必须红 | 不做 keysym 归一化（方向键与字母同值）/ 修饰位丢失 / Ctrl+字母另发 CHAR / 注入器静默 no-op / 比较器无灵敏度 |
| `gui_x11_clip_gate`（**已落地**，2026-12-08 加） | 跨进程剪贴板：owner 进程把文本写进 X11 CLIPBOARD 并持有 6 秒，reader 在另一个进程读回并与金标逐行对表；owner 侧另判 `set=1` 与同进程读回。X11 侧是独立 X 连接 + 隐藏窗口（不抢主事件队列） | 无主读取挂死（同步等待无上限）/ 属性字段偏移写错 / 不服务 SelectionRequest / 跨进程读到空 / 比较器无灵敏度 |
| `gui_icon_theme`（**前半已并案**） | ~~`icons.json` 未注册门牌 → -206~~ **这一格已由 `gui_theme` 案 6 判**（五篇文档各回自己那一格的码，含「库里没这张」-206 与「素材整个撤走」-218 两个号分开的当场证人），绘制那一侧由 `gui_render_headless` 案 23 判；**后半本轮落地**：主题缺失 → -205 **且不画任何像素** —— 这一格单独立了一张考卷 `gui_render_theme`（六案，见下一行），三个同码不同产的 -205 各带自己的救法证人 | 内置默认主题兜底（会掩盖文件缺失） |
| `gui_icon`（**已落地**，13 案） | 一篇 `icons.json` + 一张 RGBA 图集 = 一个只读图标库，**且真素材走真路**：① `gui_icon_load("resource/icons.json")` 回 0、`gui_icon_count`=8、图集账 `64 32 4 8 3`（宽/高/通道/位深/格式）、**图集像素 FNV 指纹 `-1223524726`** —— 这一格就是 G9 那句「真正的钉不在门禁在指纹」的落地：改了 `G_ICON_TBL` 没重烘，红在这里；② 八个 id 的矩形 `x y w h advance` 逐格点名，其中 `ok` 是 8×16、`rule` 是 16×8 —— **两枚非正方形**就是「`w`/`h`/`advance` 各是各的格、不是同一个数抄三遍」的证人；②b **案 2.5 门牌这一条腿**：八个图标按门牌再查一遍，与按名查**逐格同解**（含 `code` 那一格），反过来再判「1..8 之外一个都不在册」——**门牌不是行号**：条目顺序改了，号还跟着那一行走；③ 未命中 -206，且 96 字节哨兵出参**一字不动**（不画占位方块）；④ 文档侧 18 条负路各回**坏掉那一格自己的码**（缺格/形状/撞名/零条目 → -204，负数与 `w<1` 与出图集 → -216，257 条 → -214 **而不是留下前 256 条**），每条都在调用前填满哨兵；其中门牌自己那五条里 **0 与负数同一码**（样式里 0 的意思是「不指任何图标」，把它登记成一张真门牌就是「没有图标」与「有一个 0 号图标」同码 —— 两个扳手一把尺）；⑤ 图集侧四条 -209（`header.type` 改写 / 通道 / 位深 / 零宽高）**与文档侧分开**，且**负路不吞图集**：同一张图集指针紧跟着就能 parse 成功；⑥ **两条门同一个号**——`gui_icon_atlas_of` 与 `gui_icon_load` 对同一篇坏文档报同一码（头部三格只有 `gui_icon_head` 一处判点），而 `atlas_of` **只判头部三格**：表坏成零条目它照样交出文件名，这不是漏判，把全表判点抄进前者就有第二处判点；⑦ 素材文件本身不在 = **-218 而不是 -204**（救法是补文件，不是改文档）；⑧ **案 6.6：`atlas` 那一格真的被拿出去开了文件** —— 给方向相反的两格输入（文档点一张不存在的图 → -218；文档点一张**改了名**的真图集 → 0 且表照旧），临时文档与临时图集写在 `tests/` 下、跑完各删各的；⑨ `parse` 与 `load` 对八个 id 解出**逐格同值**的两张表（真路假路不许分家）；⑩ `gui_icon_free` 抹平整格且幂等（留着 `type=1004` 的空壳，`gui_icon_is` 会替一个不存在的矩形说话）；⑩b **案 8.5 当前库那一格**（`gui_icon_set_current`）：开局为空、传 0 = 清空、一块没有 header 的壳回 -201（塞一块没装载成功的壳进来，下一帧的 `s.icon` 就照它查，坏的是像素而不是这个调用），而 `free` 连这一格一起抹 —— 放掉的库留在 `G_ICON_CUR` 里就是**照着垃圾画**，那不是「没素材」（-218 会出声）；⑾ **案 9：换一座库里同一门牌指向不同矩形**（查表侧的证人；像素侧见 `gui_render_headless` 案 24）—— **第二座库全在内存里**（本案自己写的文档 + 自己填的一张 8×8 实心色图集，不新落素材：取证不许抄素材，A 座只印不抄，于是「这一格来自哪一座库」有一个不来自素材的答案）。六档判点：一座从盘上装载、一座现 parse，`count` 各为 8 / 2；**同一张门牌 10 在两库里解出两块不同矩形**，而 `id` 与 `code` 照旧相等 —— 换的是答案不是身份；**图集跟着库走**（`gui_icon_atlas(current())` 换了座，A 的像素不等于 B 的实心色），而 `gui_icon_atlas(a9)` 仍是 A 那一座（**问的是谁就答谁的**）；**号没换、库换了**：门牌 12 在 A 在册、当期为 B 时回 **-206 且 96 字节哨兵一字不动**（-206 与 -218 两种救法在这一格分家 —— 这一格的救法是换库，不是改样式）；换回 A **逐格同解**（热加载是一次换，不是单向改写）；`free` 只放自己那一座 —— 放掉**非当前**的 B，当前格与 A 的图集都不许动，而放掉的那块壳再 `set_current` 回 -201 且**拒了就不写**，最后 `free(a9)` 才把当前格抹平。另钉 `hub_file_read_all(..., 0 as Ptr)` 拒收（`chk(3)`）：**要长度就给我一个格子** | 15 靶全杀（`python3 tests/mutate_icon_path.py`，退出码即红；**这张表现在管的是「门牌 → 样式格 → 像素」这一整条链，再加 L1/L2 那两份同构的柔性尾**：图标 15 + 路径 9 + 主题 7 + 绘制 7 + **主题门禁 4**（`gui_frame` 的两处 -205 产地与那一键的形状码，见 `gui_render_theme` 一行）+ **png 19** + **文本 8** = 69 靶，另六栏见 `gui_theme` / `hub_path` / `hub_text` / `gui_render_headless` / `gui_render_theme` / `png_filter` 六行）：图集名分隔符那一判删掉 / 零宽高放行 / 出图集放行 / id 撞名的内循环改成不可达 / 零条目收下 / 条目上限放宽 / RGBA8 那一判删掉 / 未命中回 0 / 版本号不判值只判类型 / `free` 不抹平 / -218 并回 -204 / **`load` 里把图集名硬写成 `icons.png`** / **`free` 不抹 `G_ICON_CUR`**（案 8.5 那一格：`gui_icon_free(c2)` 之后 `gui_icon_current()` 必须已经不是 `c2` —— 留着一块已释放的内存当当前库，下一帧是**照着垃圾画而不回码**，比「没素材」难看得多）。最后这一条**第一跑是 MISSED**：案 6 只判「`atlas_of` 交出文档里那个名字」，而 `load` 可以读完名字再去开另一张文件，判点在 A 处、消费者在 B 处，A 的断言永远看不见 B —— 补了案 6.6 那两格反向输入它才翻成判点（§48.3 那条读法的又一次应用：**补输入，而不是记一句「证伪不了」**）／ **I14 `set_current` 只认第一次那一座**（`G_ICON_CUR = s` 前面加一道 `when G_ICON_CUR == 0:` —— 换库这件事根本没发生，案 9 的 911/913 与案 24 的 B 档各红一处。**诚实记录**：I14 的第一版改的是「读 `G_ICON_CUR`」那条腿，实测在案 8 就 SIGSEGV（-11），崩在案 9 之前，功劳不该记给案 9，于是换成写在 `set_current` 里的这一刀）／ **I15 `free` 把不是当前那一座也把当前格抹了**（`when G_ICON_CUR == s:` 改成 `when gui_icon_is(s) == 1:` —— 换库之后再放旧库 = 现场没素材，案 9 的 950/955 红）；**案 10（§304）：`vec` 注册表** —— 全内存 parse 路径，正路一篇 + 负路十六格逐码点名：撞图集码/撞图集名/vec 自撞/名字不在 `bscode.icons`/缺 `bscode`/缺 `viewBox`/缺 `bscode.icons`/空册/icon 是文本 → -204；坏片段/stroke 红/`viewBox` 非整数/`strokeWidth` 负/cap 非 round → -209；门牌 0 → -216；257 条注册 → -214（上限判在逐条验之前，与图集 big_doc 同构同靶）；每格哨兵一字未动 + 同篇同图集再走一遍不吞图集；正路判 count 只算图集、码 40 回 `src=1` 且 24×24、几何读点 40 有 10 无、store 的 `vec_n` 格、free 后同格重装几何重新解析（放得干净、装得幂等）。STORE_SIZE 96→128（store 加 vec/svg 三格后 104 字节，旧哨兵缓冲越界写 —— 崩成 exit=-1073741819 且 stdout 缓冲丢失零输出，这一条入 bug.md §304） |
| `gui_svg`（**已落地**，§304 新增，八案） | `L4-domain/gui/gui_svg.bs` 的第一张考卷：① 案 1 CORDIC 数学腿（atan2 象限/预放大/极端比例 + sincos 全角归约，逐格印值登记；(1000,1) 那格钉住 1/256 量化 + 10 轮 CORDIC 的 ±1 LSB 残差）；② 案 2 数值扫描器（含 `1e3` 拒之门外、前导点小数在册）；③ 案 3 元素矩阵十五格（line/polyline/polygon/circle 环与盘/rect 圆角/ellipse/五弧 path/半圆/S·T 平滑/Z/H·V/混合）逐格印「rc/墨数/bbox」；④ 案 4 同一几何两种前景色墨数逐格同、色不同 —— 颜色不是烘死的；⑤ 案 5 白名单负路 26 条逐码 -209 且出参哨兵一字不动；⑥ 案 6 出参不消费 + free 幂等 + 同槽重装同解；⑦ 案 7 真库端到端：`resource/icons.json` 装载回 0、32 条 vec 全解析、门牌 40 回 `src=1` 24×24、按名与按码同解、几何读点 40 有 10 无；⑧ 案 8 视口契约：同一 r=12 圆画 24 格与 40 格两画布 —— 视口由几何 w/h 钉制、两版同为 24×24（只平移）故墨量必同，两版 bbox 各自贴视口缘不越缘（A 版 (0,0)-(23,23)、B 版 (8,8)-(31,31) 实测 126 格）；**§311 补格**：案 1 另有轴向 y<0 格（say + chk 112，S4 的证人）、案 7 装载失败守卫（后续查询包 when l7==OK，否则级联崩不产证词）、案 8 另钉贴缘断言 chk(806/807)（S20 的证人） | **突变靶已登记**（§311，`tests/mutate_gui_svg.py`）：29 靶 = **19 CAUGHT + 9 等价 + 1 ABORT + 0 RAW**，每条跑完按字节还原 + sha256 对账 —— S1-S7 CORDIC 数学（预放封死/象限还原两支/轴向/增益 160/象限折叠/归约上界）、S8-S13 扫描器（负号/"5."/全无数字/COORD_MAX/小数截断/尾判）、S14-S17 白名单与负路（circle 条目/Z/属性名数字段/属性不在册）、S18-S21 paint（fill/stroke 旗反/视口内收/free 清零）。**翻案五条**：S1 首跑 MISSED 是锚点设计错（下限抬 2^31-1 被 s>=15 上限兜住，预放照样发生）→ 改 m>=0 恒真翻 3 格（108/109/111）；S4 无证人 → 案 1 补轴向 y<0 格翻 1 格（112）；S12/S14/S16 首跑 ABORT —— 案 7 级联崩（chk 700 记数不中断，load 挂后查询在未初始化 store 上解引用零指针；诊断六轮定位：最小调用案例不崩、裁剪 1..6 不崩、+案 7 才崩，失败路径本身干净）→ 案 7 加守卫（金标不动）三靶翻 CAUGHT（S14 十七格）；S20 首跑 CAUGHT-RAW（墨越缘只裁不报）→ 案 8 补贴缘断言翻 2 格（806/807）。**等价 9 条**：E1-E8 预登记（I64 cap 防溢出/装载侧 w≤0 契约/gfx bad 汇总/四处纵深防御拒路/sw 四舍五入语料恒 2px/stroke-width 条目正面无证人）+ S7 未预登记（归约上界 2π→π，两环组合终点 mod 2π 同余，数学等价）。**ABORT 1 条（S10）**：先报号后崩 —— chk(207) 在案 2 报号，随后案 5 d 串负路死循环（parse_d 数字腿对 idx=0 不前进无纵深守卫）引爆分配闸（Fatal alloc 0x60000000）；防线本身在位，纵深不足入账不修（29 处调用逐处加守卫不值）。金标 79→80 行（唯一新增 say 行 -402） |
| `gui_interact_graded`（**已落地**，G1–G30） | 交互分级门禁：十二类控件各一级 + resize + 焦点环（G13 Tab/Shift+Tab、G14 焦点件进字）+ **G15–G18 滚动条交互（§305，真路由腿）** —— headless 注入走 backend_inject_event → gui_app_pump → gui_app_route，与真窗口同一条腿只差事件来源：G15 轨道点击跳页（DOWN+UP 真路由 → scroll + 一屏钳位对齐整行）；G16 拇指拖拽（DOWN 在拇指 → 首拍 MOTION 不动（相对跟随无跳变）→ 二拍精确增量 `+40*maxsc/(ibh-bh)` → 抓取中拖出带内仍跟（再 +20）→ UP 停且不误触跳页）；G17 点滑块纯点不动；G18 非抓取带外拖动不吞不滚；**G19–G22 modal（§306，真路由腿）**：G19 closed 零盒 + open 居中（帧层出生可见性跟 v；居中公式与 lay_node 同一把尺，pages/modal 的 spec inset 各有产地）；G20 点遮罩关（hit 拦截归 modal → UP 盒外 rc=2、routed 计数、handler 抓到 modal、repaint 后零盒回填）；G21 Esc 关（装配层 KEY 拦截、浮层优先于焦点件、不计数）；G22 点卡片内空白不关不吞（routed 不动、开合不变）；**G23–G27 modal 焦点圈禁（§307）**：G23 圈外意义键被吞（'A' 先合法进字建 buf 基准（input buf 懒初始化，没有交互就不出生），'X' 在圈外被拦 → len 不变 + routed+1）；G24 圈外 Tab 吸入浮层（环根换 modal 子树，at=-1 从圈首进）；G25 圈内 Tab 正反不出圈（圈内唯一件环形自证）；G26 Esc 还原 opener + 全树恢复（§308 语义：焦点回 Tab 吸入前的 oi，再 Tab 到 ob —— 「还原不是重置」的可区分证据）；G27 enter 路径还原（与 G26 两腿对称，opener 两个产地各验一次）；**G28–G30 opener 还原补腿（§308）**：G28 opener 不可见（手摆 visible=0）→ Esc 还原失败清兜底（挂牌留在不可见件上会继续收意义键，§307 缺口本源）；G29 遮罩关还原（UP 盒外 rc==2 → 与 Esc 腿同口径，DOWN 落遮罩焦点不动所以 opener 保持）；G30 无候选回 0（F_MDLN label-only modal，enter 回 0 不动焦点 —— Esc/遮罩仍能关）；**G31–G34 datetime 编辑（§310）**：G31 点击聚焦（DOWN 焦点跟按下走，UP 不吞 routed 不动）；G32 数字左移键入（'5' 进年字段 2026→265，impl 直读）；G33 →/↑ 切字段 + 增减（11→12，cur 读数同步）；G34 月域钳位两向（↑ 到顶 12、↓ 回 11、键入 19→钳 12 —— 编辑后统一钳进合法域的那一格）；**G35–G37 video（§311）**：G35 点击（DOWN 聚焦 + UP toggle，playing 0→1，routed+1）；G36 步帧双态（未 attach：→ 不吞不计数 —— 无素材不冒充播放器，键不消费；attach 程序内素材后：→ 步到 1、← 回 0，routed+2）；G37 钳位到头（连 → 到 n-1 再 → 不动仍吞）+ 空格 toggle。**注意 G36 的不吞快照必须当下取**（判据在全部事件后评估，读的已是终值 —— 首轮实测败因入账 §311） | 突变靶**已登记**（§309，`tests/mutate_gui_route.py`）：26 靶 = **24 CAUGHT + 2 等价 + 0 ABORT**，sha256 逐条还原对账 —— R1–R3 Esc 腿（键码/写口/还原退化）、R4–R7 Tab 圈禁（环根/开关/记账/守卫）、R8–R11 意义键圈禁（拦/计数/守卫/开关）、R12–R14 遮罩还原（rc 语义值/退化/kind）、R15 读序颠倒复刻（§308 自纠那条的真实突变，3 格红）、R16–R18 restore 守卫/可见判/还原变清、R19–R21 enter（不记/守卫反/不移焦点）、R22–R23 UP 基础（配对反 7 格、吞不计数）；E1/E2 预登记等价（show 清 opener、restore 结账 —— 防线不设判据：下次 enter 无条件覆盖，无独立读点）；**E3（Esc 不置重画旗）首跑等价 → 补格翻 CAUGHT**：g_key_ret 直调 route 拿返回值 + ga_idle 走真窗口重画消费链（GA_NEEDS 消费点只在 idle，headless 平时不跑 —— 先 idle 清残留旗再 Esc 再 idle 消费，双格断言）；门禁自己抓出的教训：拖拽注入的 MOVE 必须带 `wParam=MK_LBUTTON`（PostMessage 不改系统按键状态，C 侧桥的 pressed 位读的就是这个掩码）；**§306 抓出两处实现缺陷**：居中特判判错对象（判父 kind 应判孩子 kind）与帧解码 closed modal 的 ghost children（见 bug.md §306）；**§307 判据三条教训**：input 的 buf 懒初始化（判「字符没进」得先合法交互让 buf 出生）、routed 两次读夹事件得用 Tab 前快照（断言链求值在事件后）、show 帧的 rev 单调协议（rev 20 在 22 之后 show 直接 fail，G30 换 rev 23 新帧）——见 bug.md §307；**§308 实现一处自纠**：还原助手先把 opener 清零再读，op 恒 0 —— 读序颠倒，写后即查（见 bug.md §308）；**§309 一处编辑事故当场恢复**：multiedit 异常吞掉 g_click/g_drag 定义，判据就是复原验证器（重建后依赖它们的 G3/G6-G8/G15-G18 全绿 = 行为逐格一致），见 bug.md §309 |
| `hub_path`（**已落地**，L2 的门禁，被图标装载逼出来） | `L2-structure/hub_path.bs` 的第一张门禁（这一层此前**从来没有**门禁，也确实从来没有消费者）。钉的是**语言自己那一格**：`view` 值是**按 `sizeof` 整块拷贝的内联结构**，`p as Ptr` 交出的是**栈上那一份副本的地址**——所以「结构体后面挂内容区」这种柔性尾写法在本语言里**静默失效**（长度那一格还是对的，它就在头 48 字节里；只有内容读出来是垃圾）。落地的形状是 `data: Ptr @ 40` + `hub_path_free(&p as Ptr)`（**传地址**，按值放出去只会抹掉一份副本，真 `free` 的那个栈地址当场段错误）。正例：`create`/`body`/`dir`/`ext`/`join` 逐格回读（`resource/icons.png` → 目录 `resource`、扩展名 `png`、`dir` 无分隔符时是 `.`），且**必过一次函数传参**（案 1 那条 `body_through_call` —— 不传这一次的案，柔性尾那版也能绿）；负例：`join` 两条空入参、`normalize` 一行一案点 13 根路径（`a/./b→a/b`、`a//b→a/b`、`a/b/../c→a/c`、`a/../../b→b`、`/a/..→/`、`/../a→/a`、`""→.` —— **一格独红才读得出是谁的账**）；另钉三个边界态分得开：绝对 `is_abs=1`、空串是「一条空路径」（`data != 0`、`bytes = 0`）、传 0 才是「没有路径」（`data == 0`），以及 `free` 之后调用方那一格 `data` 归 0。另拆掉一处地雷：`L4-domain/media/hub_shape.bs` 里有**第二个** `view HubPath` 与**第二个** `const HUB_PATH_SIZE`（一个是文件路径、一个是字形轮廓），同名同符号表 —— 字形那一族已改名 `HubStroke`。**「二者择一」那一刀本轮已落**：`hub_path_resolve` 退成 `normalize` 的一道门（`create`→`normalize`→`strdup`，`0` 交回 `0`），旧那 32 行自带扫描删掉 —— 它和 `normalize` **15 行走下来 11 行两个答案**（`/a/../b→/a/b`、`a//b` 整条不折叠、传 `0` 交回 `/`），对照表实测在 bug.md §六十二；案 5 因此改成一行印两列（`输入 -> normalize | resolve`，第三列判「两条门不许有第二个答案」），案 7 另钉门自己的契约（`0→0`、交出的是新块不是入参偏移、`/a/..` 保住根、无 `.`/`..` 时逐字节同解） | 9 靶全杀（`python3 tests/mutate_icon_path.py`）：P1 内容退回柔性尾（案 1 那次传参红）／ P2 `free` 只抹副本不抹 `data`／ P3「空路径」与「没有路径」并成一态／ P4 绝对性去看结构体自己那一字节（**原缺陷**：`is_abs` 读的是 header 首字节，退出码 -11 —— 段错误就是它的出声）／ P5 根弹光之后不回落到 `/`（`/a/..` 红）／ P6 弹出留着上一段那个分隔符（`a/b/../c → a//c` 红，这一格就是本次查出的缺陷本身）／ P7 「补分隔符」那条唯一规则判反（案 5 全表红）／ **P8 门把「没有路径」猜成根**（案 7 的 700 一格红 —— 全卷只此一格，门里其余三条腿都还在）／ **P9 门交出没过 `normalize` 的那条**（归一化白做：实测 14 格红 = 案 5 第三列 12 行 + 案 7 的 701/703，这一格就是「两条腿」那件事的可判形式）。**P6 与 P5 两张就是回归案**：把修好的两条各改回去，红的正是当场看到的那两个错值 |
| `hub_text`（**已落地，本轮新增**，七案 —— 与 `hub_path` 同构同病的那一份，L1-base 的第一张门禁） | `L1-base/hub_text.bs` 的柔性尾病是**安静**的：`hub_text_body` 写的是 `ptr_add(t as Ptr, 40)`（内联槽往后数 40 字节 = 栈），`create` 末尾 `return base as HubText` 只搬走前 40 字节。同一份探针的实测：旧 `5 5 1 0`（`eq(t,"hello")` 回 false）+ body 前五格**两次运行不同值**（`0 0 0 0 248` / `0 0 0 0 104`），新 `5 5 5 1` + `104 101 108 108 111`；`hub_text_free(t)` 归还的是栈地址，`rc=0` 不崩而堆上那块从头到尾没人放（`bug.md §六十二`）。落地形状与兄弟同构：`data: Ptr @ 40` + `HUB_TEXT_SIZE` 40→48 + `hub_text_free(&t as Ptr)`。七案：①`create` 三格与结尾 0（含「必过一次函数传参」那格 —— `body_through_call(t) == t.data`）；②码点四档 + 首字节边界表 11 行 + 「容错不是校验」两档（落单延续字节、非法首字节）**外加一条 10 字节 4 码点的手写字节串**与字面量同解互证 —— 只有字节数 ≠ 码点数，`len` 与 `count` 两个名字才分得开；③三个态分开（有内容 / 空文本 `data!=0,bytes==0` / 没有文本 `data==0`）与 `slice`·`concat` 两条**先分家后钳制**的 guard；④`slice` 五档 + `a1.data != s.data` + 放掉源仍读得出（不 alias）；⑤`concat` 两向 + 独立存活（**这一格我纸算错过：`c4.chars` 写 5、实测 6** —— 只比字节的话这一处错误浮不出来）；⑥`free` 抹平整格 + 幂等 + 传 0 + 全零格子读出来就是「没有文本」；⑦两份同解互不污染（往第二块写字节，第一块不许动）。助手 `same()` 逐字节自己数，**不交给 `hub_text_eq`** —— 被测者不能自己当自己的证人 | 8 靶全杀（HT1~HT8）：内容退回柔性尾（全卷 25 格红，长度那一格还是 11）／ `free` 只抹头 32 字节（案 6 的 610）／ `slice` 不分家（案 3 的 320）／ `concat` 不分家（案 3 的 322）／ 首字节 127 那一格归给两字节（案 2 表里 `127 -> 2`）／ `count` 读成 `bytes`／ `len` 读成 `chars`／ 头里那格记成不含结尾 0 的长度（案 1 的 103）。**HT6 第一遍是 MISSED** —— 全卷只读 `u.chars` 那一格、没问过门面函数：门禁当时审了字段、没审名字；补上案 2 的 223 与案 5 的 507（`hub_text_len`/`hub_text_count` 各问一遍）之后才有声音，反方向那条 `HT8` 同时收口。**加判据不等于改期望**：这两格绿的时候不出声，`tests/expected/hub_text.out` 与登记那次逐字节相同 |
| `hub_font_color`（**已落地**，§313 新增，一案 17 格） | 彩色位图字形数据腿（CBDT/CBLC，Noto Color Emoji 系）的第一张考卷，素材**程序内构造不落盘**（`hub_ttf_from_memory` 收 mini TTF 九张表：head/maxp/hhea/hmtx/cmap fmt4/loca/glyf/CBLC/CBDT；8×8 RGBA PNG 由 `png_encode` 现产，图案 `pat(x,y)` 是像素判据的独立锚 —— 编码器与解码器各自过过自己的考卷，判据同源）：① 正路全度量（TP=0x2764→gid 1；width/height/advance=9/bearing_x=0/bearing_y=2）+ **像素逐格 = pat**（8×8 四通道 64 格逐一）；② ppem 读口（第一个 strike 的 ppemX=9）；③ 白名单负路七条逐条回空且每条只坏一格（就地改 `t.bytes` 拷贝缓冲、格子互不重叠）：码点不在 / CBLC version 改 0x00020000 / strike 不覆盖 gid（endGlyph 改 0）/ indexFormat 改 3（Noto 用 1/3，3 的变长 codeOffset 不在第一版）/ imageFormat 改 1（raw bitplane 不解）/ PNG dataLen 抬过记录尾 / CBDT 目录项整个撤走；④ free 幂等（再放一次无害）。**首跑红四格抓出真缺陷**：indexSubTable 的 `additionalOffset` 被当成相对 CBLC 头（规范是**相对 indexSubTableArray 起点**），`sub = cblc + 12` 读到 sfnt 表目录字节 → indexFormat≠1 把正路拒掉，chk 120-123 四格齐红而 110/111/112/140 全绿（mini TTF 解析本身无恙）—— 一处改 `sub = arr + …` 全绿，金标 `1/0/0` 三行（bug.md §313） | 白名单口径写在被测腿注释里：CBLC 只收 version 0x00030000、indexSubTable 只收 format 1、图像只收 format 17；多条 strike / 多段撞 gid **第一条命中者说话**（查表只回第一条，与 gui_icon 的撞门牌同句）；`img==0` = 无（灰度字体全员无 CBDT 是常态不是故障，调用方按 img 判，回码只有一个形状）；表内偏移全走 truetype 公开读口包装（越界读回 0 = 查不到而非崩）。**突变靶已登记**（§318，`tests/mutate_font_color.py`）：**13 靶 = 7 CAUGHT + 6 等价 + 0 ABORT + 0 RAW** —— C1 version 白名单（报号 151）/ C2 indexFormat（153）/ C3 imageFormat（154）/ C4 strike 覆盖不看 endGlyph（152）/ C5 dataLen 越过记录尾（155）/ C6 bearing_y 接线错（123）/ C7 ppem 读口交 0（140）逐条有格发言；E1 gid=0 放行（gid0 平台零长空手回）/ E2 零长记录（plen 闸在下游）/ E3 numSizes=0（strike 扫空）/ E4 坏 ttf（attach 关口已拒）/ E5 零尺寸位图（语料无，解码器侧另有 png_dims 突变表）/ E6 解码失败腿（C5 在场时不可达）六条纵深防御预登记等价。**挂链与缓存的靶见 gui_fontset / gui_fontset_draw 两行（同一张表）**；COLR 矢量分层记账后续 |
| `hub_font_colr`（**已落地**，§319 新增，一案 40 格） | 矢量彩色分层腿（COLR/CPAL，COLRv0 系）的第一张考卷，素材**程序内构造不落盘**（mini TTF 九张表：COLR/CPAL 换掉 CBDT/CBLC 的同款配方；cmap 4 段 TP→gid1 / TQ→gid5 / TR→gid6 / 哨兵，numGlyphs=7）：① 正路：TP → base glyph record（查表只回第一条）→ 3 层逐格——gid / pal / **RGBA（表字节序 BGRA 转 RGBA，四向不同防错格）**；pal 0xFFFF 的层 rgba 四格为 0（前景色留绘制侧，本层不猜）；② 白名单负路十四条逐条回空且每条只坏一格（就地改 t.bytes 缓冲一格一词改完还原）：COLR 表缺席 / COLR version=1（v1 的 var 变换不在第一版）/ CPAL 表缺席 / CPAL version=1 / numBaseGlyphRecords=0 / base 记录层数 0 / firstLayerIndex 越出 layerRecords / 层字形号越出 maxp / 调色板位号越界 / 色记录越界，外加三条零突变负路（码点不在→gid 0 / TQ 的 base 记录层数 0 / TR 映射了但不在 base 记录里）与坏 ttf；③ present 读口（双表齐且版本白名单过）与 free 幂等。**一处不合法整码点如实回空**（与 CBDT 的 plen 越界同句）；层栅格化已落地（§320，考卷见下行） | 首跑一次全绿 EXIT=0；金标 `1/0/0` 三行复跑逐字节一致、CR=0；hub_font 族 2/2 |
| `hub_font_colr_render`（**已落地**，§320 新增，一案 28 格） | `hub_font_colr` §三栅格化腿的像素级考卷，素材**程序内构造不落盘**（mini TTF 九张表，glyf 这回带**真轮廓**——三个全 on-curve 四点方块字形（400 单位边长，px=20 恰 8px）、base 与 .notdef 空轮廓只带前进量；COLR 三层 (gid2,pal0)/(gid3,pal1)/(gid4,0xFFFF) 三块互不重叠——每块的色都有独立产地）：① 像素逐格三块各 8×8=64 格、色 = pal0 (60,40,200) / pal1 (90,220,30) / 前景色 (250,10,10)（hub_font_mix 覆盖度 255 → 恰为前景色）；周围与夹缝必是底色；② 前进量与尺同格：advance 16（px=20）→ 32（px=40 时方块 16×16 ink 256）——**矢量腿天然可缩放，CBDT 的同尺度约束不适用**（差别就在这一格）；③ 确定性：同参数两遍逐字节同（固定段数展平无随机源）；④ 裁剪腿：cx1=15 左块/上块各剩 40 格、越界块一格不落；⑤ 负路五条：px<=0×2 / 坏表面 / 坏 ttf → -254、非 COLR 码点 → -251。**首跑红四格抓出考卷素材自己的 bug**：`wsquare` 把「闭合回起点」编进了第 4 点增量（X 写 `0-x1`、Y 写 `0-y1`），方块解成三角形——色图+轮廓点探针两件定位器当场实锤（gid2 第 4 点 (0,0) 而非 (0,400)），栅格化器本身正确（三角形如实画出=展平/填充/落墨三腿全活着）；两行增量修正（`x0-x1` / `0`）后全绿（bug.md §320） | 首跑（修素材后）EXIT=0 零红格；金标 12 行复跑逐字节一致、CR=0；hub_font 族 3/3、font 族 9/9（truetype 薄壳化回归——`hub_ttf_glyph` 改薄壳、解析腿移 `hub_ttf_glyph_by_gid`，旧考卷零行为变化）。栅格化口径：浮点直线 + 二次曲线固定段数（HUB_COLR_FLAT_K=4）展平、逐像素中心采样非零环绕、覆盖度二元 255（AA 记账后续）；上屏管线接链（gui_fontset 矢量腿挂链）记账后续 |
| `gui_fontset_draw`（**已落地**，§315 新增，一案 27 格） | gui_glyph_text 链路径的像素级端到端：灰度档（A 左半覆盖 / B 上半覆盖，覆盖函数是独立锚）着前景色、另半格必须是底色；彩腿位图 8×8 图案 a=255 → 逐格 = pat（混色即原色）；**裁剪腿**（彩腿最下一行被裁剪盒吃掉必是底色 —— 墨不出盒与灰度同句）；**推进量与尺同格**（直接调 gui_fontset_draw_text 回值 = 8+12+8 = 28）；两条腿分工（链未挂旧路径同像素自证；尺度不合 -254 不猜）；遥测逐次对上（wrap_font 登记 ❤ +1、绘制 +1 → col_hit=3、缺字 missed=1、审计不记账）。负路：AZ 缺字 -251（不按 0 宽算）/ 非链指针 -201 / draw_text 坏参 -254 | 首跑一次全绿 EXIT=0；金标 11 行重录复跑逐字节一致、CR=0；gui 族 14/14；重建后全量回归收口。**§318 突变靶登记（B 族，同一张表）**：**6 靶 = 3 CAUGHT + 3 等价** —— B1 基线号反 / B2 落点右移一格（各五格红：114/115/140/141/214）/ B3 彩腿分支撤（十三格红，4096 档号去问灰度图集）逐条像素发言；B4 alpha=0 过混色（mix 零贡献）/ B5 现解现放不还图（泄漏 + transient 不可达）/ B6 落墨计数缺（「pick 必先装填」纪律下 blit miss 腿语料不可达）三条预登记等价 |

每条门禁都要**正反两侧**（该红的红、该绿的绿），沿用 agent 侧的写法：
否定断言与正断言同表列出，缺一条另一条就是空证（agent README §七 反复用到这条）。

---

## 十四、裁决记录（GUI 侧）

| # | 议题 | 裁决 | 理由 |
|---|---|---|---|
| G1 | 控件树/主题/排版的落层：L4 还是 L6 | **领域能力落 `L4-domain/gui/`，壳落 `L6-app/gui/`** | 依赖铁律：L6 才能 import L5/L4，反之不可；排版与主题是被复用的能力（未来的 IDE、录屏、单测渲染都要），壳只服务这一交付物。`hub.md` §六 早已把 GUI 记为 L4 领域（段位 1000 段），本层只是把 1001～1020 续上并另立 L6 壳段 1300 |
| G2 | A2UI 是否新立一套帧层 | **不立**，复用 `rpc_frame.bs` 换行分帧 + `net_pipe` 传输 | 已有「半条 JSON」的教训与出口扫描（agent README §十一）；两套分帧 = 两条要各自修截断的状态机 |
| G3 | 客户端要不要缓存上一棵树 | **不要** | 「页面栈由服务器维护」是范式 §6.4 的原话；缓存旧树会让一次回退变成两处真相（旧树焦点、旧 revision） |
| G4 | 主题解析放哪 | **只放解帧一处**，绘制只见裸值 | 带语义档进绘制 = 每个 widget 各查一遍表；两处真相迟早互相代答 |
| G5 | 未注册控件是否画兜底 | **不画**，整帧拒收 -202 | 兜底会掩盖 Schema 漂移：客户端画了，服务端以为对了，人看到的是错的东西 |
| G6 | headless 后端的身份 | **`BackendOps` 的正式一行**，不是测试分支 | 这是 GUI 全流程能进逐字节门禁的唯一支点（范式 §8 第 6 条「界面正确性由 agent 保证」需要机器裁判） |
| G7 | 排版缺口是否由 GUI 层自建 | **不建**，回 L4 font 域补 | 总纲 §十 末句：回到那一层修复，不在下游打补丁 |
| G8 | 是否引入 FreeType / stb_truetype | **不引入**，复用 `hub_truetype` + `hub_font_render` | 范式第八部分第 9 条「充分使用 hub 现有的数据结构和模块」；新依赖还要过 C 子集纪律与双路径 CI |
| G9 | `resource/**` 的可写性 | **生成物可写（只由工具产）、运行期只读**；**不进 `tool_guard.bs` 红线** | 素材与代码同性质：改它要走「重烘 → 全绿 → 登记」，不是手改。守卫红线的三条是「禁改 `tests/expected/**`、禁放宽入库门禁与守卫自身、禁改 `bootcompiler/**`」，都是**裁判**；`resource/` 是被审者的产出物，把它列进红线等于让守卫去保护像素。真正的钉不在门禁而在**案 1 的图集像素指纹**：改了 `G_ICON_TBL` 没重烘，红在指纹那一格。**§304 修订**：矢量素材（`bscode.icons` 的 SVG 片段与 `vec` 注册表）**在文档里、运行期现描** —— 「工具产」的是那份文档本身（烘表/注册走同一份纪律），「只贴」的是图集那一半；描画在 `gui_svg.bs`，`gui_icon` 仍零产像素，纪律不破 |
| G10 | 图标 id 在样式里的载体 | **小整数格 `icon`**，不是 `icon_id: Ptr` | 见下面「图标这一轮定下的两条」第 1 条：指针在两个热重载点都会悬空，整数在两个热重载点都只是查不到（有码），失败形状完全不同 |
| G11 | 是否落地「每控件离屏面 + 整体 `present`」 | **不落地**：维持单共享面 + 每件按自己的盒裁剪；`GuiLayout.next_draw` 的后序链只作为「离屏模型」的上行序保留，不接线 | 逐控件离屏再 blit 会改变混合次序（中间面是未预乘的半透明缓冲），现有全部像素金标都要重订，而用户可见收益为零：容器不裁子件不是今天的缺陷（子盒越界是布局状态，各件已按自己的盒裁剪）。真要分组透明/圆角裁剪时再单独立案 |

### 开放问题（诚实记账，范式 §9.2 对应）

1. **换行的正确性由谁判**：行盒数组能逐字节判定，「好不好看」不能。人眼验收要不要自动化（连字、标点悬挂）？暂列开放。
2. **256 KiB 树上限对长会话历史（`list_rows`）够不够**：虚拟滚动是服务端裁剪 + 分页下发，还是客户端回收窗口？两者都改契约。
3. **多窗口**：`GuiApp.windows` 预留了链，但范式只承诺「一棵当前树」。多窗口意味着焦点跨窗转移与页面栈归属重议，**本期不做**。
4. **移动端薄适配的边界**：`hub_x11_*` / `hub_win_*` 已是裸 extern，Android/鸿蒙要各写一套；
   提交帧与生命周期的差异会不会撑破 `BackendOps` 六槽？P5 前不裁决。
5. **图标库谁来产**：**已定**（见上面 G9 与「图标这一轮定下的两条」）—— 图集素材工具产、运行期只贴；**§304 落了矢量那一半**：`resource/icons.json` 的 `bscode.icons`（253 条片段）+ `vec` 注册表（32 条）由装载期解析成定点几何缓存、绘制期现描，颜色跟样式 `fg`。
   `resource/icons.json` + `resource/icons.png` 已由 `tests/tools/icons_bake.bs` 烘出并入库；矢量那一半的门禁是 `gui_svg`（八案）与 `gui_icon` 案 10。

### 图标这一轮定下的三条

1. **帧里的图标以整数点名，不以指针点名**。原 `GuiStyle.icon_id: Ptr` 记的是「一份字符串的地址」，
   而这份字符串的两个可能产地都会先于使用而死：指向帧内 IR → `gui_frame.bs` 建完树就 `ir_model_free`；
   指向图标库 → 库热重载即换。索引（第几格）也不行：文档热重载会把它挪位。
   所以样式里那一格是**图标 id 本身**（`icon`，走 `G_STYLE_KEYS` 已有的 int 腿），
   并在**装载/铺样式那一步**就查一次表：查不到 -206，整帧不收 ——
   「画的时候才发现没这个图标」会把一帧已经建好的树留在半幅界面上，
   而「建之前就知道没这个图标」只是回一个码。判点仍然只有一个：**按门牌查那一条腿**
   （`gui_icon_rect_code`）—— 样式与绘制都不走按名查的那一条（`gui_icon_rect` 只服务工具与门禁）。
   **这一条已落地**（载体 + 词表 + 绘制三格同来，就在 `image` 的 `draw` 那一刀）：样式里那一格是
   `icon: I32 @ 40`，词表里 `icon` 是第十五键（类别 `GUI_SK_ICON`，`wide: 4`），绘制每一画现查
   `gui_icon_rect_code(gui_icon_current(), …)`。载体改动量了一次 `sizeof(GuiStyle)` —— 48 变 44，
   `gui_widget_shape` 的 `chk(5, eqv(48))` 因此**跟着改成 44 并重登记**：走的是「从一次 bshost≡bscc
   逐字节相同的绿跑里抄 stdout」那条登记路，不是手改期望（守卫红线禁的是**改考卷来通过测试**，
   而这一格红的是「载体真的变了」—— 登记前逐行 diff 过，变的只有那一行）。
   素材那一格也已定：`icons.json` 每条目**两把号**（`icon` 整数门牌 + `id` 文本名，名字给人和工具读，
   整数才是帧里走的那张门牌），两条腿逐格同解由 `gui_icon` 案 2.5 钉着。
2. **`icon` 这一格是承重的，不是装饰的**。它与 `font_px`/`radius` 同进 `G_STYLE_KEYS` 那张词表，
   于是帧里的 `s: {"icon": 5}` 与主题 json 里的 `"icon": 5` 走的是**同一条**样式腿
   （`gui_theme_overlay`），不开第二条解析。词表里没有这一键之前，`image` 的 `draw` 不许翻成 0 ——
   产地没到就画，只能画占位方块，那是 §5.6 明令禁止的那件事。
3. **矢量那一半（§304）：几何在文档里、颜色在绘制时给、墨不出视口**。`icons.json` 顶层可选 `vec`
   注册数组（`icon` 门牌 + `id` 名）指名 `bscode.icons` 里的 SVG 片段；装载期把片段解析成 1/256 定点
   已平坦化节点段缓存（归 store 拥有，free 跟着放），绘制期 `gui_svg_paint` 现描 —— 前景色从样式
   `fg` 来（与文字同一条上色路），viewport 钉在落点起几何 `w×h`（墨不出格、不缩放，与图集腿同一条
   「装不下出声」的契约）。`GuiIconRect` 因此添一格 `src`（0=图集 / 1=矢量），查找两条腿只在
   「比哪一格」上分岔，查出来的东西不许分岔；注册名与图集同一名册（撞码/撞名同码 -204，
   查表只回第一条）。单一注册命名空间那条纪律是案 10 钉出来的：`menu` 同时在图集与 vec 里
   会让其中一个从此查不到 —— 真素材里它已让位。
   小图标另走 **4× 超采样**：先画进一张 RGBA 临时面，再按 4×4 块平均覆盖率混回目标
   （`GSVG_AA` / `GSVG_AA_MAX`；临时面超上限退回 1× 直描）。两腿共用同一个段循环
   `gui_svg_draw_segs`，描边宽度公式也只有一份，且**不取整**：`HubCtx.width_frac@68`
   存 1/256 px 的余数（`gfx_set_width_fx`），超采样下有效分辨率到 1/1024 目标像素。
   边缘因此是灰阶过渡而不是 1-bit 锯齿；`gui_svg` 的墨数判据随之从「纯白才算墨」
   改成「非底色即墨」。

---

## 十五、设计令牌与尺寸标尺（§301）

> 参阅两份材料提炼：《APP UI 设计风格手册 46 款》（晴能，2026.10）与 **A2UI 1.0**
> 协议规范（a2ui.org / github.com/a2ui-project/a2ui，2026-11-11 稳定版）。
> 这一章是本仓 GUI 的**视觉单一真相**：颜色、间距、尺寸、符号四类令牌的定义与派生公式。
> 引擎里不允许出现这一章之外的魔法数。

### 15.0 默认主题 = `resource/themes/modern.json`（2026-11-23 §416，历史基线）

- **它是文件不是代码**：默认值就是 `bs_client.bs` 的一行常量
  `CL_THEME_DEF = "resource/themes/modern.json"`，换主题改这一行即可 ——
  装载腿只有一条，`--theme` 覆盖同一条腿，「它从哪来」始终可追。
- **基线读数**（u = `font_px` = 15）：`fg #171A20` / `bg #F4F6F8ff` /
  `accent #2E6BFF` / `border #E4E8EE`；`line_px` 22（≈1.47u）；圆角**三档**
  8（控件）/ 10（列表类容器）/ 14（模态）；`tones` 五档 = text / muted `#6B7480` /
  danger `#E5484Dff` / accent_soft `#EAF0FFff` / surface `#FFFFFFff`。
- **`classic.json` 与 `light.json` 是同构旧配色留档**（前者是后者的复制），
  不删：切换前后可对照，且「外观一律取自样式」的纪律不禁留档。
- **页面底色也走主题**：三处壳（`bs_client` 的 `CL_FRAME_STYLE`、`gui_app` 的
  `ga_page_color()`、demo 的 `fsty`）都以主题基线 `bg` 铺底 ——
  早先是字面量米白 `(247,246,243)`，改主题 `bg` 时**底色不动**，那是一格漏洞。

**当前演示入口默认 `resource/themes/webadmin.json`**（`gui_demo_tabs.bs` 的
`DM_THEME_DEF`，`--theme` 仍可覆盖）：现代 Web 后台配色 —— 靛蓝强调 `#4F46E5`、
石板底 `#F5F7FA`、白卡 + `#E2E8F0` 细边、12px 圆角、`font_px` 16 / `line_px` 24。
`font_px` 刻意与帧字面 16px 同尺，彩色字形链（CBDT/COLR 彩色腿）才服务
默认字号的正文 —— 此前 15px 与字面 16px 错档，`❤` 在单字体腿上报 -251 整页不出图。

**层次（D-16）现在是主题级的一格**：`GuiTheme.shadow`（文档顶层整数 0..8，缺省 0），
不是 `GuiStyle` 的第十个键 —— 44 字节样式视图与帧 `s` 词表一个字没动。
`gui_face_paint` 是唯一绘制腿：在有脸（`bg` alpha>0）的件下面画两圈错位的圆角矩形，
脸随后盖住内部，只留右下两道浅边。`shadow=0` 时一行路径都不走，现存
`modern/light/classic` 三篇与全部像素金标逐字节不变；`gui_theme_shadow` 是唯一读点，
门禁 `gui_theme_shadow` 用盒外一点的实测 RGB 钉住「有档就有影、无档就是纯白底」。

**卡顿治理的两个大头（可复测）**：① `gfx_clear` 经 `hub_image_fill_color` 按行直写，
取代每像素两道函数调用的逐格慢腿；`cl_ppmsave` 一次转换整幅、一次落盘。两者字节同型，
`bin/gui_demo_tabs --out <dir>` 原来能产出的六张 PNG 与改造前逐字节相同
（第七张 `tab6_multi` 此前因 16px 字面与 15px 主题字号错档、彩色链不服务而报 -251，
本轮一并修复）。80 帧 600×480、
16 张卡片的实测从 4.65s 降到 2.87s（1×1 卡 3.81s→2.03s，面积缩小同样受益）。
② 真窗口 `gui_app_repaint` 只在树换了 / 非 MOTION 事件 / 尺寸变了 / 拖动改盒时重烘重排；
纯 hover 切换复用缓存布局，`gui_app_cache_hits()` / `gui_app_cache_miss()` 分开落账，
窗口退出统计行印出两者，避免只报比例看不出分母。**「谁触发的重画」是一次性旗**：
装配层外的调用方直接改 widget 状态再直调 `gui_app_repaint()`（modal 开合就是这一路）
一律真重算，否则拿旧盒判命中会把「点卡片空白」判成「点遮罩」——
`gui_interact_graded` 的 G22/G38 分别钉住这两条腿（G38 读命中增 / 重算不增）。

**像素补丁：layout 缓存之后还有一层**（可复测）：真重算那一帧先把全局 hover 清零，
画一整张「无 hover」底图存进 `GA_BASE`，再把当前 hover 补回去；后续纯 MOTION
只 `memcpy` 底图 + 补画当前那一件，`gui_app_cache_patch()` / `gui_app_patch_fallback()`
分开记账。补画会在盒外再叠一次投影，所以 `ga_patch_restore_outside` 逐行把盒外从底图
贴回；只有「前序里目标之后没有实盒相交的件」才准走补丁，否则老实整帧重画 ——
2px 间隙的密集按钮也能吃上补丁，但真重叠不退会让后画件被压在下面。
`gui_interact_graded` 的 G39（单按钮）/ G40（2px 密集按钮）各自把补丁产物与
绕开缓存的全量绘制**逐字节对表**，并要求补丁计数真涨；只数 hit 不算证据。
两条收口腿也钉住了：`list_rows` / `table_view` / `select` 的行底是父沿 hover 子的
parent 链画的（`gui_hover_row_of`），只补画子会漏色 —— 这类帧父链一命中就退回
整帧（G41 逐字节同图 + 退回计数涨）；指针离开所有件则底图本来就是无 hover 那帧，
直接贴回并计入 patch（G42）。真重算那一帧若 hover 正落在行子身上，也必须恢复
hover 后再整帧画一遍，不能拿「清 hover 的底图 + 补子」当最终像素。
同一棵树上 80 帧 16 按钮 hover 探针：绘制 **1422ms → 129ms**（82 帧均摊
17ms → 1.6ms，`patch=80 full=0`）；底图多占一幅 RGBA（600×480 约 1.15 MB）。

**「画」与「搬」分开量，别再把 blit 当替罪羊**：`gui_app_repaint` 现在分别累计
`gui_app_ms_paint()` / `gui_app_ms_present()`，窗口退出行只在 `BS_GUI_TIMING`
非空时加印「计时 帧=… 绘制=…ms 呈现=…ms」，默认一行都不多印（金标逐字节不受影响）。
同一棵树上用 80 帧 hover 探针实测：像素补丁前 `frames=82 paint=1422ms
present=0ms avg_paint=17ms avg_present=0ms hit=80 miss=2`，补丁后
`frames=82 paint=129ms present=0ms avg_paint=1ms avg_present=0ms hit=80 miss=2
patch=80 full=0` —— 绘制从约 17ms/帧降到约 1.6ms/帧；headless 的
`present` 只记影子口径、本来就不搬像素；Win32 的 `be_win32_present` 现在要逐行拷一份
后端自有快照再 `InvalidateRect`（旧版只存表面指针，resize 时会读到已释放的像素），
真正的 `BitBlt` 在 `WM_PAINT` 里，所以这个 0ms **不是「窗口搬运免费」**，
而是「提交动作免费；搬像素的那一段还没单独计时」。能说的是：整帧 CPU 生成仍是主要成本。

**「画」再细分一层，别再猜是谁慢**（当前态）：`gui_app_ms_bake()` / `gui_app_ms_layout()`
量烘字和布局；`gui_surface_ms_text()` / `gui_surface_ms_face()` 量正文整条落墨腿与
七件共用的铺脸/描边；`gui_svg_ms()` / `gui_fontset_ms_emoji()` 量 SVG 现描与 CBDT
彩腿落墨，各自附调用次数。全部默认静默，`BS_GUI_TIMING` 才由 demo 加印，毫秒数不进金标。
200 帧 headless 探针（每帧一 label + 一 24×24 矢量图标）实测：
`paint=871ms bake=52ms layout=15ms face=357ms/200次 text=65ms/200次 svg=3ms/200次`。
按均摊看，铺脸约 1.79ms/帧、正文约 0.33ms/帧、烘字约 0.26ms/帧、布局约 0.08ms/帧，
**SVG 现描只有约 0.015ms/帧**。因此「把 SVG/emoji 预烘成 PPM 再直接 BitBlt」在这份读数上
不成立：PPM 解出来是 RGB（与 RGBA8 表面格式不合，`hub_image_blit` 会拒），而且现描
本身只占绘制的零头；真正的大头是铺脸与其余整帧填充。后续提速先走静态层 + 脏矩形，
再走整段文字 sprite/mask 缓存；每一步仍要逐像素金标与命中/退回读数。

**静态铺脸层（当前态，`gui_interact_graded` G47）**：铺脸的一大头是每帧重新栅化圆角脸与
描边，所以把**不透明**的脸/描边烘成相对坐标 RGBA sprite（16 槽直接映射，键含宽高、
半径、边宽、底色、边色、脸色、格式），命中后按行拷贝连续的不透明段。两条硬约束：
① 投影仍是两层半透明圆角现画 —— 先合到透明面再贴会因 `hub_color_blend` 的整数取整
漂移，不拿「看着一样」冒充逐字节同图；② 脸/边任一非全不透明、半径负、尺寸超限、
非 RGBA8 表面一律退回原绘制腿。命中/未中/退回分别记账，默认静默，`BS_GUI_TIMING`
才由 demo 加印。200 帧 label+button 探针：禁缓存 `paint=1153ms face=578ms`，
开缓存 `paint=894ms face=350ms`（`hit=200 miss=1 fallback=200`；退回的 200 次是透明
`pages` 底，本来就不该入缓存）。G47 用同一棵树换 rev 两次，先禁缓存取参照帧，再开
缓存逐字节对表，并要求退回/命中/未中三格计数都真发生。

**透明脸空转跳过（当前态，`gui_interact_graded` G48）**：复量发现开缓存后 `face` 仍占
绘制约 42%，而其中几乎全是透明 `pages` 脸：每帧对整张 900×700 面跑一遍圆角路径栅格，
`pen.a==0` 的 `gfx_pix` 却在写像素前就返回，纯属空转。因此脸全透明且描边不存在（或
也全透明）时直接跳过本体 —— `hub_color_blend(src.a=0,dst)` 逐字节回 dst，不碰任何像素；
单独记 `noop`，关掉这一层仍走原绘制腿。G48 用同一棵树换 rev 两次逐字节对表并要求
`noop>0`。200 帧 label + 2 buttons 探针：`paint=5880→3399ms`、`face=2488→24ms`
（`noop=200`），文字/SVG/emoji 未动。随后由下面的保留式脏矩阵层接手零脏跳过。

**整面铺色快腿（当前态，`gui_interact_graded` G49）**：再量发现剩余 paint 里约 14.35ms/帧
是 `hub_image_fill_color` 的逐像素写 —— 900×700 每帧铺一次底色，200 帧单量就是 2870ms。
现在先落一个像素，再倍增 `ptr_memcpy` 铺满首行、按行 `ptr_memcpy` 复制整面；步长小于
行宽（各行重叠、覆盖次序不同）时仍走旧逐格腿。G49 用六种格式/尺寸/颜色加 0×5a 哨兵
尾区，与旧逐格腿逐字节对表。单量 `2870→12ms/200帧`；同一 200 帧 GUI 探针
`paint=3399→485ms`（相对未优化的 5880ms 约 12×）。

**保留式脏矩阵（当前态，`gui_interact_graded` G50/G51/G52）**：不复用只写不读的
`Widget.surface_dirty`，也不给 `GuiSurface` 加第二个 dirty 真相。装配层存两张
512 槽的逐节点签名（上一帧已呈现的 + 本帧布局后的），身份取 `node_id` 的哈希，
另比 kind / box / visible / enabled / focused / text / value / GuiStyle 内容；
hover / pressed / focus 指针也折成 id 哈希一起签到。增删节点用 id 匹配各自把旧盒
和新盒并进脏区，只剩「两边共有节点的前后次序」变了才整帧退回。输入件、video / DTI
的正文在 `impl` 里签到看不见，一律强制整帧；resize / shutdown 清影子。
绘制**不靠给各 draw 塞 clip**（文字吃显式裁盒、SVG/blit/scrim 自建 ctx、脸快腿直接
memcpy，外层 ctx 管不到），改为在全尺寸 scratch 面上按前序重画受影响子树，再只把
脏矩形逐行拷回真面：面外一个字节不碰，面内与全量重画同序同源。
**只落墨相交自件（`gui_surface_paint_self`，G52）**：最初按「父盒相交就
`paint_one` 递归整棵子树」选件，容器盒横跨全树 → 改一件照样把几十个没变的兄弟
全画一遍（20 件帧正文落墨 20 次/帧）。改为前序逐件拿自己的盒（含 GD_PAD 外扩）
与脏区求交，只画相交的那一件本身、孩子由遍历独立判；draw 出错即退回整帧。
20 件交替改字探针：`paint=928→521ms`、`text=338→41ms`（落墨 4000→617 次），
`wall=1604→1172ms`。
**烘字跳过（`ga_bake_tree` + G53）**：relayout 帧仍按全树走，但每个文本件先查
512 槽表；键取 `(node_id hash, 正文源 hash, baker ptr, fontset ptr)`，正文源对输入件
读 `impl.buf`。字形图集是「覆盖而非颜色」且同一 baker 下只增不减，烘成功过就恒成功；
烘失败的件不记成功，下帧照旧重试，失败位置与次数不被缓存吞掉。fontset 指针作失效键：
装配层在 init 挂链、shutdown 撤链，中途不换。命中/未中分开记账。
20 件交替改字探针 `bake=298→15ms`、`wall=1172→856ms`（`hits=3781 miss=219`），
layout 仍按全树走，是下一段要量的。
`hit/clean/full` 分开记账；G50 关/开脏矩阵逐字节对表 + 零脏跳过真涨，
G51 验节点增删，G52 验三件间距 60px 时只落墨相交那一件且逐字节同全量
（全量落墨 3 次、脏区 1 次），G53 关/开烘字缓存逐字节对表并要求 miss 真降、
hit 真涨。分级金标当前读数
`dirty_hit=8 dirty_clean=4 dirty_full=49 dirty_last=1206402 bake_hit=1 bake_miss=3`
（末次 120×64 / 2 件）。

**尺寸改变时的「内容整体偏移」：病根与四把尺**（当前态，`gui_interact_graded` G43–G46）：
旧腿把表面像素**裸指针**存进 `BackendInst.pixels`，`DEV_RESIZE` 却又
`gui_surface_free` 掉这张表面再建新的；`WM_SIZE → WM_PAINT` 先于下一帧 present 到达，
PAINT 拿旧指针 + 旧 `px_w/px_h` 按旧几何去读新缓冲（或被复用的已释放块），
于是拖边角时整张内容错位。修法不是「重画一次碰运气」，而是三件事同时立：
① `be_win32_present` 按 `row_stride` 逐行拷进后端自有 `db`，`WM_SIZE` 当即将
`db_valid=0`，PAINT 只按当前客户区铺主题底色 + blit 快照，尺寸只认 `db_w/db_h`；
② `hub_gdi_blit_rgba` 多收一个源行距，R/B 交换 + alpha 压满抽成跨平台的
`hub_gdi_pack_bgra`（Win32 blit 与 headless 驱动门共用同一份口径），并修掉
`BitBlt` 源点误用目标点那一格；③ 装配层在 present 前后各跑一次
`gui_app_present_check`（表面尺寸/行距/容量、后端影子尺寸/行距/快照所有权同源），
失败才往 stderr 打一条全口径诊断并拒绝上屏，默认静默，`gui_app_diag_bad()` 记账。
判据不靠目视：`gui_demo_tabs --window --selfplay` 的第 11 项现在要求
**客户区 / 表面 / 影子 / 快照四把尺同时同源**；headless 侧 G43 钉健康腿不误报、
G44 用坏尺寸验证诊断逐字出声、G45 把真实表面过 `hub_gdi_pack_bgra` 逐字节对表并
拒绝坏 stride、G46 用 3×2 / 行距 16 字节的合成源证明「按 stride 逐行取」而不是
假设 `w*4`。7 张 demo PNG 与修复前逐字节相同。

**SVG / emoji 不是口号，有读数**：演示页签复用 28 个 `viewBox="0 0 24 24"` 的矢量门牌
（`resource/icons.json` 的 vec 40–67），总览页新挂一枚 `icon:57`（home）矢量图；
同一 900×700 出图前后逐像素比对，差异 bbox = `(222,202)-(542,247)`、8123 像素，
证明「贴的是矢量腿」而不是只改了主题配色。彩色字形在 `font_px` 与帧字面同尺时
才服务正文（B6 的 `❤` 此前因 15px/16px 错档整页 -251，现已 7/7 出图、出错 0）。

### 15.1 标准来源与选型裁决

- **A2UI 1.0 的哲学与本仓既有纪律同构**：v1.0 把协议层的 `theme` 属性**整个移除**
  （"Removes rigid theme properties … to defer visual styling entirely to the target
  framework's native theme"）—— 样式完全归渲染器的原生主题。本仓自 §297 起就是
  「引擎零颜色字面量、主题文档单一出处」，方向早已对齐；扩展令牌的正式载体是
  `metadata.extensions`（本仓对应主题文档的 `tones` 档位与 `kinds` 基线段）。
- **风格基底选「原生极简 + 紧凑专业」**（手册 01/15 号）：本 GUI 是 agent 工作台，
  属「日程、待办、工具类」的**基础与效率**场景 —— 中性色背景、单一品牌强调色、
  细分隔线建层级、一致间距与圆角、禁用态可辨认、**密度不能以缩小正文和触控区换取**。
  其余 44 款是 `tones`/`kinds` 可换皮的扩展方向，不进默认主题。
- **组件集合对齐 A2UI 1.0 Basic Catalog（18 件）**：本仓 18 件的对应关系见 15.3。

### 15.2 尺寸标尺：一切派生自字号

设 **u = 字号**（`font_px`）。唯一读点是 `gui_unit_px(s, fallback)`：
`font_px → line_px → 盒高` 三级回退，三个产地全是文档/布局给的 —— 引擎不备第二把尺，
换字号整件跟着缩放。主题 `kinds` 里的显式 `pad`/`radius` **优先于**派生值（显式值是作者的意志）。

| 量 | 派生公式 | u=16 时 | 产地 |
|---|---|---|---|
| 行高 `line_px` | ≈ 1.375u，主题显式给 | 22 | 主题键 |
| 控件间离（标记↔文本） | max(2, u/4) | 4 | 派生 |
| 分组分隔线粗 | max(1, u/16) | 1 | 派生 |
| 滑块轨道高 | max(4, u/3)，钳盒高 | 5 | 派生 |
| 开关钮边距 | max(1, u/8) | 2 | 派生 |
| 输入光标宽 | max(1, u/16) | 1 | 派生 |
| 聚焦环内缩 | max(1, u/8) | 2 | 派生 |
| 勾选/滑块钮径 | 可绘区高（≈ line_px） | 22 | 布局 |
| 圆角 `radius` | 主题显式（默认 6 ≈ 0.375u） | 6 | 主题键 |
| **触控下限** | 可点件高 ≥ `line_px` | 22 | 布局裁决 |

间距统一：同类件的 `pad` 取**同一组 u 的倍数**（字段件 `[u*3/4, u/2]`＝[12,7]@16、
卡片件 `[12,8]`＝[u*3/4, u/2]、小件 `[u/4, u/8]`）—— `modern.json` 全表按此核对，
select 与 input 同为字段件故同尺。

### 15.3 与 A2UI 1.0 Basic Catalog 的组件对照

| 本仓（18） | A2UI 1.0（18） | 备注 |
|---|---|---|
| label | Text | text/variant→样式档位 |
| input_line / input_multi | TextField（shortText/longText 两 variant） | 本仓拆两件 |
| radio_group | ChoicePicker（mutuallyExclusive） | 单选组 |
| check_group | ChoicePicker（multiple） | 多选组 |
| **checkbox** | **CheckBox** | §301 补件：单件布尔 + `label` 键 |
| select | ChoicePicker（下拉形态） | §300 |
| slider | Slider | §300 |
| switch | （1.0 无独立件；Material 系 Switch） | §300 |
| button | Button | variant→kinds |
| pages | Tabs（整树替换语义） | 单树模型 |
| list_rows | List | 语义近似 |
| table_view / collapse / progress | （1.0 无） | 本仓自有，agent 动态展示需要 |
| **divider** | **Divider** | §301 补件 |
| **modal** | **Modal** | §306 补件：`v` 开合 + 遮罩卡片；关闭 = 点遮罩 / Esc；§307 焦点圈禁（Tab 环/意义键/enter 入口）；§308 opener 还原（Esc/遮罩关 → 焦点回先前持有的元素）——与浏览器 focus trap + dialog.close 同口径 |
| **datetime** | **DateTimeInput** | §310 补件：`v` = "YYYY-MM-DD HH:MM" 串；五字段 impl（年/月/日/时/分 + 编辑游标 + 格式化缓冲）；←→ 切字段、数字左移键入、↑↓ 增减钳位；渲染与 input 同一条腿（字段脸/正文/光标停在编辑字段尾） |
| **video** | **Video** | §311 补件：素材不进帧文档（应用侧 attach 堆 HubVideo，借用不拥有）；draw = 当前帧别名视图 blit 1:1 + 底部进度条（不依赖彩色字形）；点击/空格 toggle、←→ 步帧；未 attach = 合法空态回 0 不落墨 |
| image + `icon` 样式键 | Image / Icon | 门牌合一 |
| —— | AudioPlayer | **缺口记账**：音频呈现面（进度/播放态）已由 video 件的 impl 口径覆盖一半，真音频回放后端（waveOut 等）与波形控件仍低频 —— 留后续立项，不在本轮凑数 |

### 15.4 符号纪律

- 选择组/多选组的标记**优先走 `GuiIconStore` 的矢量图标**（`radio`/`radio-checked`/`checkbox`/`checkbox-checked`，2026-12-07），没有图标库时退回字体字形 ○●□✓；箭头 ▼/▶ 仍走字形（§298 按 WenKai cmap 实测在册选定）。颜色产地不变（未选中=border、选中=accent）。
- 彩色 emoji 在当前 8-bit 灰度管线之外，是独立的一刀（§298 记账）：**§313 CBDT 位图数据腿已落地**
  （`L4-domain/font/hub_font_color.bs`，门禁 `hub_font_color` 一案 17 格；白名单 = CBLC 只收
  version 0x00030000、indexSubTable 只收 format 1、图像只收 format 17；素材程序内构造不落盘）；
  **§314 链层挂链已落地**（gui_fontset §八彩色腿：灰度全链不覆盖才问、同尺度 ppem == 链标称字号
  才收——Noto 的 ppem 128 对 16px 链如实拒收，缩放是另一刀；门禁 gui_fontset 案 17）；
  **§315 生产管线已接链**（gui_glyph_text 链路径 + gui_fontset_draw_text 落墨腿，门禁
  `gui_fontset_draw` 像素级端到端）；**§316 已在 demo 上屏**（帧字体 16px 标尺 + 程序内
  构造的心形 CBDT 字体同尺度 attach，B6「多实例」标签尾缀 ❤ 实测落墨 132 像素；
  链路径懒烘补齐——灰度档命中的码点逐个进那只档自己的 baker；尺度不合回单字体腿）；
  **§317 彩腿查询缓存已落地**（gui_fontset §八五：解出的位图钉在彩腿生命周期里，三口共用、
  环形 4 槽逐出最老、读口交克隆契约不变、col_decodes 只在真现解时走数——重复排版与
  逐帧重绘不再反复 zlib 解压）；**§319 COLR/CPAL 数据腿已落地**（hub_font_colr：
  COLRv0/CPALv0 白名单解析 + 层序列读口——gid/pal/RGBA、0xFFFF=前景色留绘制侧）；
  **§320 层栅格化已落地**（hub_font_colr §三：TT 轮廓展平——直线浮点、二次曲线固定
  段数 HUB_COLR_FLAT_K=4、隐式锚中点句法——→ 逐像素中心采样非零环绕填充 →
  hub_font_mix 覆盖度 255 落墨（前景/调色板色），advance = round(hmtx×px/upem)
  矢量腿天然可缩放；门禁 hub_font_colr_render 一案 28 格像素级全判）
  —— **链挂上且彩腿字体同尺度时，emoji 真上屏**。
  运行时现状：demo 已装配真链，「emoji 化」从单色符号升级为**彩腿真像素**（限标尺尺度；
  其余字号回退单色）；COLR 矢量栅格化已落地、上屏管线接链（gui_fontset 矢量腿挂链）记账后续。

> AI生成


### 15.5 解帧侧基线样式缓存（G55，2026-11-27）

- `a2ui_style` 对**没写 `s`** 的节点做 32 槽基线缓存，键 =
  (主题代际, 主题指针, kind 原串逐字节)；主题 `set_current`/`free` 换代际即整表失效。
  写 `s` 的节点仍走原路（`s` 键名闭集校验不跳过）。GuiStyle 仍每节点独立分配 +
  `WIDGET_STYLE_OWNED`，归属/释放/失败出参口径不变。
- 实测 20 件 / 200 帧：`gui_frame_build 438→77ms`（`a2ui_style` 占原 build 的 83%）。
  G55 关/开缓存逐字节同图 + `style_hit` 真涨；读口
  `a2ui_style_cache_hits/miss/reset/set_enabled/enabled`。
- 这不等于增量树应用：未变子树的 Widget 移植（A1 档 A）已按第 2 步完整实现并
  实测后**撤销**——G55 之后 build 降到 ≈25µs/节点，逐子树判等却要 ≈51µs/节点，
  省下的重建抵不过判等开销；正确性（逐字节同图、复用真涨、重建真降）全过，
  唯独 `apply` 真降不成立。过程与读数见 bug.md §429、
  `plans/gui-incremental-tree-apply.md`。

### 15.6 树判等快否证（G56，2026-11-27）

- `a2ui_tree_equal_models` 在 G54 快路与 G55 之后的负载里每帧把两棵树各序列化一遍；
  换正文帧（20 件交替改首件）这段白花约 53ms/200帧。新增 **只用于提前否证** 的
  IR 轻量哈希：哈希不同 ⇒ 两棵必不等，直接回 false；哈希相同 ⇒ 仍走原
  `a2ui_subtree_equal` 逐字节判等，判据一字未改。哈希按 child 顺序混
  kind/tag/子数/文本/整数；map 插入序不同可能白走一趟全量判等（正确、只是慢），
  浮点跳过也只会漏否证，不会把不等的树判成相等。
- 定点量测（500 次判等，重复三轮一致）：**88→59ms**。端到端 20 件 / 200 帧
  wall 在噪声区间内（约 300ms），不夸大。读口
  `a2ui_tree_qh_rejects/passes/reset/set_enabled/enabled`；
  G56 关腿拿两张全量参照、开腿逐字节对表，要求换正文真否证、同内容仍 pass 且
  G54 的整树跳过还在（只比像素抓不到等价树被误否的性能回退）。
