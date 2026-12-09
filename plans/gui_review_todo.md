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
- [ ] **P2 光标形状**：输入 I 形、分隔条拖拽形、可点手形没有设置口。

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
- [ ] **P2 形状抗锯齿**：通用 fill/stroke 是像素中心二值覆盖（SVG 图标例外）。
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

- [~] **P1 输入件**：
      - [x] 双击选词、三击全选（连击记账：同一点 400ms 内；拖动不算连击）。
            证据：`input_sel_probe` 的 `dblclick-word` / `triple-all`（现 21/21）。
      - [x] IME 预编辑的 UI 半格：impl 扩到 56（preedit@40/len@48/cur@52），
            `gui_input_set_preedit/clear_preedit/commit_preedit`；输入两件画预编辑串
            （下划线 + 光标在串内）。证据：`input_sel_probe` 的
            `preedit-set/commit/clear/draw`（现 25/25）。
            平台桥（Win32 IMM32 / X11 XIM）仍未做，见上面 P0。
      - [x] 撤销/重做：堆上的双栈（每条 = 正文拷贝 + 光标/锚点），
            Ctrl+Z / Ctrl+Y / Ctrl+Shift+Z；新编辑清空重做栈。
            证据：`input_sel_probe` 的 `undo-1/2/3`、`undo-empty`、`redo`（现 30/30）。
      - [x] 拖动选区：按在选区内开始携带，抬起时把选区搬到落点
            （未拖动则等同普通点击、收起选区）。证据：`input_sel_probe` 的
            `drag-move` / `drag-click-collapse`（现 32/32）。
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
- [ ] **P2 布局复用**：非 hover 事件每帧重解规格表，可先比较表是否真变了。

## 8. 测试与文档

- [ ] **P2 客户页面像素级金标**：现在只判计数与非空。
- [ ] **P3 帧 JSON 模糊测试**。
- [ ] **P3 README 历史段落清理 / bug.md 拆分（DEBT D-06）**。
