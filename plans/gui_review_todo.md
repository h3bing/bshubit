# GUI 系统审查 TODO（逐项完善）

> 来源：2026-12-08 的系统性审查（用户要求「生成 todo 列表，逐项完善」）。
> 规则同 `plans/gui_todo.md`：`[x]` 已落地且有读数 / `[~]` 部分 / `[ ]` 未动。
> 顺序 = 「用户可感 × 可验证性」：先在当前机器上能完整证明的，再平台项。

## 1. 平台与输入

- [~] **P0 IME（输入法）**：全库无 IME/XIM/ImmGetContext。中文输入打不出来。
      拆两半：
      - [x] UI 半：输入件的 preedit 缓冲（带下划线的预编辑串 + 光标）与提交；
            `input_sel_probe` 的 preedit 四格。
      - [x] 消费链：`GuiEvent.text@32` + `DEV_PREEDIT`/`DEV_COMMIT` 两种事件，
            `gui_app` 只交给焦点件，`gi_event_input` 落进预编辑/提交口。
            证据：`tests/probe/ime_probe.bs`（`pre=2/1 clamp=2 buflen=3 after=6 pafter=0`）。
      - [ ] 平台半：Win32 IMM32 / X11 XIM-XIC 事件桥 + 候选窗定位。
            **本机阻塞**：没有 Windows、也没有 MinGW，Win32 分支连编译都验不了；
            X11 侧没有 IME 服务（ibus/fcitx）可测。需要一台 Windows 机器或装 MinGW 之后再做。
- [ ] **P1 高 DPI**：没有 DPI 查询/缩放。
- [ ] **P1 后端**：只有 Win32 / X11；Wayland、macOS、移动端未做。
- [ ] **P2 剪贴板**：X11 只请求 UTF8_STRING（不回退 STRING、不支持 INCR 大文本）；
      非 X11/Windows 平台空操作。
- [x] **P2 光标形状**：运行时 `hub_cursor_set`（X11 XCreateFontCursor/XDefineCursor
      按形状懒建；Win32 SetCursor/LoadCursor），gui_app 在悬停变化时按 kind 映射
      （输入/I 形、可点/手形、分隔条按盒形状给水平或垂直拖拽）。分隔条改用
      `divider`（竖长盒画竖线）并因此拿到拖拽光标。
      证据：`gui_x11_key_gate` 在 Xvfb 下真调 XCreateFontCursor（不崩），
      页门禁四主题三尺寸全渲染。

## 2. 绘制与合成

- [~] **P1 继承裁剪**：
      - [x] 盒级剔除：完全在父盒外、且子树里没有覆盖层（open select / modal）的件整棵跳过。
            证据：`tests/probe/clip_probe.bs` `in=1600 out=0 part=1600`（已接入页门禁）；
            `gui_render_headless` 案 18 的 painted 由 5 改判为 4（列表外那行不再画）。
      - [x] 视口继承：绘制入口带祖先盒交集；部分相交的节点存盒区 → 画 → 把交集外贴回
            （RGBA8、面积 ≤ 2M 才做，否则计数退回不裁）。覆盖层子树不裁。
            证据：`clip_probe` `part=1600 → 800`（20×40），`gui_ 18/18` 金标零变化。
- [x] **P1 通用滚动容器**：新增 `WIDGET_SCROLL`（A2UI 名 `scroll`，第 21 件）——
      布局 scroller 判据、绘制（滚动条/悬停，复用 list_rows 那条腿、不画行线）、
      事件（`gi_event_scroll`）、measure/free 全接线；主题 kinds 不设基线。
      证据：`tests/probe/scroll_probe.bs` 三档窗口读数（同 list_rows），已接入页门禁；
      `gui_widget_shape` / `agent_gui_roundtrip` / `gui_render_headless` 金标按 21 件更新。
- [~] **P2 形状抗锯齿**：4 子样垂直 × 水平解析分数的覆盖率缓冲已实现
      （`gfx_raster_aa` / `gfx_emit_cov` / `gfx_pix_a`），由 `gfx_set_aa` 开关控制，
      **默认关**。证据：`tests/probe/aa_probe.bs`（半像素偏移方框的边缘实测
      63/127/127…/63，与面积手算一致）。
      - [ ] 全量启用：先把「精确配色」像素判据重订一遍（gfx 2 案、theme 2 格、
            headless 十余格），再把默认值翻成 1。
- [ ] **P3 离屏面 + 整体 present**：已裁决不做（L6-app/gui/README §十四 G11）。

## 3. 布局

- [x] **P1 grid / abs**：`dir:"grid"`（`cols` 列、gap 横竖同值、单元格平分内容区）
      与 `dir:"abs"`（子件 `x`/`y` 偏移，尺寸 `basis`×`cross`，0 = 撑满）。
      规格行不涨（复用 @18/@20 的保留字节），`l` 键 7→10。
      证据：`tests/probe/lay_modes_probe.bs`（grid 三盒 / abs 两盒 / 帧键读数），
      已接入页门禁；`gui_layout` 闭集负路改用 `LAY_DIR_N`（不再写死 2）。
- [x] **P2 margin 四边独立**：`l.margin` 收整数（四边同值，旧帧不变）或
      `[l,t,r,b]` 四元数组（与 `pad` 同序；负值 -207、不是四格 -204）。
      证据：`margin_probe` 两行读数 `20 20 60 10` / `5 6 88 10`，已接入页门禁。
- [x] **P2 百分比尺寸**：`basis`/`cross` 取负 = 父内容轴的百分比（-50 = 50%，
      上限 1000%），就地写回规格表。证据：`lay_modes_probe` 的 `pct=0 0 50 100;`。
- [x] **P2 RTL 排法**：`dir:"rtl"` 与 h 同一套主轴/交叉轴代数，落点从右往左
      （滚动窗口的落点同样镜像）。证据：`lay_modes_probe` 的 `rtl=170 0 30 60;120 0 50 60;`。
- [x] **P2 权重**：`grow:"fill"` 行的 `basis>0` 当权重（0 = 1），全 1 时与旧
      平均分逐字节相同。证据：`lay_modes_probe` 的 `weight=0 0 50 60;50 0 100 60;150 0 50 60;`。
- [x] **P2 min/max**：`l.min/max/min_cross/max_cross`（I16，0 = 不限，负数或 min>max
      当场 -207），夹在 v/h 流的主/交叉轴尺寸上；规格行 24→32 字节。
      证据：`lay_modes_probe` 的 `minmax=0 0 200 60;0 60 200 100;0 160 80 100;`
      与 `frame2=5/9/3`。
- [ ] **P2 宽高比、baseline 对齐**。
- [ ] **P2 grow:fit 的 measure**：部分控件仍是近似口径。

## 4. 控件册

- [ ] **P1 table_view**：列宽数组 / 表头 / 行线没有帧产地。
- [x] **P1 pages 选页键**：`v` 整数 = 只画/只命中第几个孩子，缺席 = -1 全画；
      `widget_new` 给默认 -1（0 是合法页号），绘制与命中同一条判。
      证据：`tests/probe/pages_probe.bs`（`all=1600/1600/1600 sel=0/1600/0
      hit0=r hit1=b1 frame=-1/1/-1`），已接入页门禁。
- [ ] **P2 常用件**：audio、toast、tooltip、menu/popover、tabs、tree、spinner、
      breadcrumb、pagination、日历、rich text。
- [ ] **P2 progress indeterminate / slider 刻度**。
- [ ] **P3 datetime 日历弹层 / video 真播放**。

## 5. 文字与字体

- [ ] **P1 shaping / kerning**（GSUB/GPOS 未用）：阿拉伯、印度语系会散开。
- [ ] **P1 COLR 矢量彩字接 GUI**（CBDT 已接）。
- [ ] **P2 字重/字形**：无粗体、斜体。
- [ ] **P2 BiDi 与竖排**。

## 6. 编辑与交互

- [~] **P1 输入件**（整组读数：`input_sel_probe` 现 36/36）：
      - [x] 双击选词、三击全选（同一点 400ms 内；拖动不算连击）。
      - [x] IME 预编辑 UI 半格：`preedit@40/len@48/cur@52` 与
            `gui_input_set_preedit/clear_preedit/commit_preedit`；两件输入都画预编辑
            （下划线 + 串内光标）。平台桥见上面 P0。
      - [x] 撤销/重做：双栈快照（正文 + 光标/锚点），Ctrl+Z / Ctrl+Y / Ctrl+Shift+Z。
      - [x] 拖动选区搬家（未拖动 = 普通点击）。
      - [x] 多行竖向滚动到光标：`IM_TOP@84`，从窗口首行的行首画（贪心换行从同一行首
            出发得到同一串行），光标行随之偏移。
- [ ] **P2 右键菜单**。
- [ ] **P3 触摸 / 笔事件**。

## 7. 性能

- [x] **P1 输入件的脏签名**：正文在 impl 里签到看不见 ⇒ 每次键入整帧重画。
      做法：签名里折入 impl 的 len/cursor/anchor，`ga_has_dynamic` 不再对输入件一刀切
      （DTI/video 仍整帧）。证据：`tests/probe/dirty_probe.bs`
      修后 `text=abcX hits=+1 fulls=+0`，撤掉折入后 `hits=+0 fulls=+1`；
      已接入 `bsclient_pages_gate.sh`。
- [x] **P2 SVG 小图标像素瓦片缓存**：缩放标记按（几何身份 × 尺寸 × 颜色）缓存
      RGBA 瓦片，16 槽覆盖式；换库即换 g 指针自然不命中，不构成第二份真相。
      证据：`gui_` 18/18 全过（像素与直描逐字节同），窗口启动读数 svg 24→19ms。
- [x] **P2 布局复用**：规格表逐字节 + 可用尺寸 + 动态格指纹（collapse 展开位、
      scroller 滚动位、有 grow=fit 行时的文本）全同就复用上一张盒数组；换树即作废。
      证据：`tests/probe/split_probe.bs` 的 `hits=+1 missHits=+0`
      （不改盒的点击命中、改了分隔条宽度必不命中）。

## 8. 测试与文档

- [ ] **P2 客户页面像素级金标**：现在只判计数与非空。
- [x] **P3 帧 JSON 模糊测试**：固定种子的 300 轮字节变异/截断，判「不崩、回码在
      闭集、成功必带根」。证据：`tests/probe/frame_fuzz_probe.bs`
      （`fuzz runs=300 ok=37 neg=263 bad=0`），已接入页门禁。
- [ ] **P3 README 历史段落清理 / bug.md 拆分（DEBT D-06）**。

## 9. OpenUI 对照（openui.com / thesysdev/openui，2026-12-09）

OpenUI 是「生成式 UI」的另一套开放标准：组件库 → 自动生成提示词 → 模型输出紧凑的
OpenUI Lang → 渲染器边到边渲染。与我们（A2UI 整帧 JSON + 自绘像素）对照：

- [ ] **流式 UI**：OpenUI 边生成边渲染；我们是整帧 `ui/show` + rev 替换。
      要做得让帧支持增量补丁（节点增删改）而不是整树。
- [ ] **表单与校验**：OpenUI 有 `Form` / `FormControl` / 输入规则（required、minLength、
      email…）与错误展示；我们只有输入件，没有表单语义、没有校验、没有聚合提交。
- [ ] **Markdown / 富文本**：agent 的回答常是 markdown，我们的 `label` 只画纯文本。
      需要「一段文本多种样式」的载体（现在是单 style 一整件）。
- [ ] **图表控件**：OpenUI 的仪表盘组合里有 chart；我们没有 chart kind。
- [ ] **Tabs 一等件**：我们有 `pages` + 选页键，可以组合，但没有内置 tabs。
- [ ] **Toast / Alert 反馈件**：没有瞬态提示件。
- [ ] **Devtools / Inspect**：OpenUI 有可观测面板；我们只有计数器与慢帧日志。
- [ ] **多渲染目标**：OpenUI 有 React/Vue/Svelte/Angular/SwiftUI/Compose；
      我们只有 Win32/X11（移动端未做）。
- [ ] **紧凑语言 / 令牌效率**：OpenUI Lang 是行式紧凑语法；我们是 JSON。
      要不要为 agent 省 token 另立一种编码，是协议级决定。
- [ ] **渠道输出**（Slack/Teams/Discord/Telegram/WhatsApp）：不在本层职责内。

我们已有而 OpenUI 不强调的：自绘像素级金标、全程定点确定性、严格错误码家族、
焦点圈禁/手风琴这类细节语义、以及 39 道可复现门禁。
