# GUI 系统 TODO（逐项推进）

> 规则：每项只有三种状态：`[x]` 已落地且有读数、`[~]` 部分落地（写清缺哪半）、`[ ]` 未动。
> 完成一项必须带证据（门禁名 / 命令 / 读数），不许只写「已优化」。
> 顺序按「用户可感 × 风险」排：先补不碰金标的，再动需要新考卷的。

## A. 外观与页面结构

- [x] **统一客户端外壳**：旧五页改成「顶栏 + 侧栏 + 内容区」；2026-12-08 又迁到
      **单页壳** `pages/app.json`（六段手风琴侧栏 + 工作区），旧页归档在 `pages/archive/`。
      证据：`bin/bsclient --pages L6-app/gui/pages` 四主题 × 三尺寸单页全渲染。
- [x] **去掉文本 emoji**：🔐/🗂/🧩 不在 WenKai 里，`-251` 让整帧作废（曾 3/5 页失败）。
      改成 SVG 图标 / 纯文本。
- [x] **四套主题语义色补齐**：`accent / accent_soft / success / warning / danger /
      danger_soft / border / surface / surface_soft / text / muted` 在
      webadmin / modern / classic / light 里同名同义。
- [x] **响应式页边距**：布局新增 `margin`（四边内缩，`GuiLayoutSpec` 16→24 字节），
      内容容器用 `margin:24` + 子件 `cross:0`，窗口 800×600 / 960×680 / 1280×800 都不裁。
      证据：`tests/bsclient_pages_gate.sh` 三尺寸全绿 + `tests/probe/margin_probe.bs`
      直判子盒 `20 20 60 10`（四边内缩真的进了盒代数）。
- [x] **SVG 标记替换**：radio/check 组标记、checkbox、collapse/select 箭头全部改矢量
      （有图标库优先、随字号缩放并裁进父盒；无库退回字形）。
      `gui_render_headless` / `gui_svg` / `gui_icon` 金标已按新读数更新并逐段核对；
      两条随实现失真的考卷断言同步改写。
- [x] **bsclient 新壳（单页）**：`pages/app.json` =「侧栏 6 段手风琴
      （账户/模型/对话/记忆/设置/关于，**开局六段全收、互斥展开**；折叠段只占标题行、
      展开段 grow:fill 吃掉剩余高度）+ 工作区（动态展示区 / 三行输入 / 工具条发送）」，
      统一 14px 字号，图标全走 `s.icon`。互斥逻辑在 `bc_accordion_sync`，
      开局状态在 `bc_accordion_init`（无头与真窗口两条路都走）。
      证据：`bsclient_pages_gate.sh` 四主题 × 三尺寸全渲染、`tall=0 short=0`；PNG 目检。
      手风琴的**空间重分配**已落地：收起的段在布局里只占标题行（`inset_t`），其余
      `grow:fill` 兄弟分走空间（`tests/probe/accordion_probe.bs` 两档读数接入页门禁）。
      旧五页已归档，客户端只装载 `app.json`。
- [x] **`collapse` 消费 `s.icon` 且箭头靠右**：图标走 `gui_style_icon_paint`，
      chevron 画在标题行右端、不再推标题；`gui_render_headless` 案 19 判据随设计改写。
- [x] **背景归布局、控件只画前景的试验**：新页全部控件 `bg:"#00000000"`，
      底色由 `side`/`work` 容器给；`gui_face_paint` 本来就有「透明脸跳过」快腿。
- [x] **发送即清空输入框**：`gui_input_clear`（一步清缓冲/归零光标/撤选区），
      发送成功才清、失败保留原文。证据：`input_sel_probe` 的 `input-clear`（33/33）。
- [x] **键盘也能互斥展开**：`gui_app` 的键盘激活回调扩到 `collapse`（Enter/Space）。
- [x] **分隔条拖动改侧栏宽**：`gui_app_basis_override` 在规格表出表后按前序改
      `basis`，换帧即清；装配层把未消费的 MOTION 交给应用处理器，分隔条是透明
      `button`。证据：`tests/probe/split_probe.bs`（`w0=200 w1=260 w2=260 w3=200`，
      接入 `bsclient_pages_gate.sh`）。
- [x] **无控件阴影**：`webadmin` 主题 `shadow` 4 → 0（modern/light/classic 本就不写）。
- [x] **SVG 超采样抗锯齿 + 小数线宽**：小图标 4× 超采样后按块平均覆盖率混回（`GSVG_AA=4`、
      `GSVG_AA_MAX=512`；超上限退回 1×）。两腿共用 `gui_svg_draw_segs`，描边宽度只有一份公式。
      描边宽不再取整：`HubCtx` 补 `width_frac@68`（1/256 px），`gfx_set_width_fx` 收定点，
      整数调用方 `gfx_set_width` 行为逐字节不变（`gfx` 6/6）。
      证据：`gui_svg`/`gui_icon`/`gui_render_headless` 金标按新读数更新；突变表 29 靶
      仍是 **19 CAUGHT + 9 等价 + 1 ABORT**（S20/E7 锚点已随实现重写）。
- [x] **字号槽上限**：6 → **16** 槽（一槽一整套字面，16 槽 ≈ 4 MiB 图集）。
      `gui_render_headless` 案 25 E 档改成「灌满 16 槽、第 17 个回 0」，金标输出不变
      （E 档不打印成功读数）。

## B. 控件逻辑

- [x] **`button` / `input_line` / `input_multi` 消费 `s.icon`**：此前只有 `image` 读它，
      样式里写了图标一个像素都不出。统一成 `gui_style_icon_paint` 一条落墨腿，
      纯图标按钮居中，带文字按钮「图标 + 间距 + 正文」整体居中。
- [x] **`placeholder`**：输入件的可选帧键，空且未聚焦时 muted 填位；它不是正文，
      编辑 / 光标 / 命中永远读 `v` / 编辑缓冲（`impl@24`）。
- [x] **`input_multi` 光标**：与正文同一条排版腿算行盒与列位，聚焦才画。
- [x] **回车语义**：多行件把 CR(13) 收成 LF(10)；单行件与 Tab 不当正文插入。
- [x] **代理区码点**：`gi_input_insert` 拒 `0xD800..0xDFFF`。
- [x] **`check_group` 第 33–64 项点不亮**：`(1 << idx) as I64` 是 I32 移位，改 I64。
- [x] **`checkbox` 禁用洗淡**：结构体重赋值（两编译器同坏）改成标量路径。
- [x] **`switch` 负半径**：补 `-216`。
- [x] **图标让位三条腿同源**：绘制 / 命中 / 光标共用 `gui_input_lead`。
- [x] **`input_line` 横向滚动**：聚焦时按「光标可见」定水平窗口
      （`gui_input_skip`，无状态，不另存滚动位）；绘制、光标、点击命中三条腿共用。
      未聚焦恒 0 ⇒ 与旧像素逐字节相同（`gui_render_headless` 案 16 G 档不设焦点）。
      证据：探针 30×'a' / 盒宽 60 / 光标 30 → skip=24、窗内余宽 54≤60；未聚焦 skip=0。
- [x] **选区与剪贴板**：进程内全部落地 —— Ctrl+A/C/V/X、Shift+←/→/Home/End、
      Ctrl+←/→ 词移动、Ctrl+Backspace/Delete 删词、鼠标拖动选区、键入/退格/删除替换选区；
      `G_CLIP` 处处可用；控制字符 CHAR 不进正文；真实 X11 按键的 VK 归一化与修饰位
      已由第 38 道门 `gui_x11_key_gate.sh` 钉住（XSendEvent 注入 + 金标 12 行 + 两条负臂）。
      输入件 impl 从 32 字节扩到 40（drag@32 单立一格 —— 原先借用 @28，那是 placeholder
      指针的高半格，拖动会把提示指针写坏；探针补了「拖动后 placeholder 原值不变」）。
      证据：`tests/probe/input_sel_probe.bs` 33/33（接入 `bsclient_pages_gate.sh`）。
      跨进程系统剪贴板：Windows 与 X11 都是真实现（用户授权改 `bootcompiler/**`），
      第 39 道门 `gui_x11_clip_gate.sh` 用 owner/reader 两个真进程钉住；
      无 libX11 的平台仍是显式空操作（边界写在 `runtime.bs`）。
- [x] **隐藏项键盘跳过**：radio/check 的 ↑↓/←→/Home/End 走 `gi_visible_next`，
      只落在可见项上（无金标冲突；`tests/run.sh gui_` 33/33 仍绿）。

## C. 渲染与性能

- [x] **`HubSlice` 尾部对齐**：视图字段只到 `@49`，`sizeof` 实为 50，而全仓按
      `HUB_SLICE_SIZE=56` 的网格排布并整块拷贝 → ASan 在 GUI 最小复现上抓到
      6 字节栈越界读（`png_decode` 的 `memcpy(HUB_IMAGE_SIZE)`）。显式补
      `reserved/reserved2` 到 56（字段偏移不变，网格对齐）。
- [x] **帧夹具 JSON 全量修复（2026-12-07）**：`gui_interact_graded.bs` 里 8 个帧字面量
      本来不是合法 JSON（`F_DTI`/`F_VIDEO` 多一个 `]`；`F_SBM`/`F_MDL0`/`F_MDL1`/`F_MDLK`/
      `F_MDLN`/`F_CACHE` 少最后一个 `}`）。宽容解析器一直收下它们，测试靠旧树通过。
      逐行修正后该文件 61 个 JSON 字面量全部经独立解析器验证合法，且该案输出与金标
      **逐字节一致**。
      （早前记的「像素补丁 SIGSEGV / 状态相关建树失败」是一次全局替换误伤合法的
      `F_RDG` 造成的假象，已撤销。）

- [x] **字形缓存 LRU**：256 槽表满淘汰最久未用（代码早已落地，README 三处过时说「无淘汰」已改正）。
- [x] **脏矩形**：已在装配层落地（两张 512 槽逐节点签名、脏区并集、scratch 面重画后逐行拷回；G50–G52 逐字节对表）。README §3.1/§九 的「全库无」是过时断言，已改正。
- [ ] **离屏面与 `present`**（A1）：除 `GuiSurface` 外的离屏合成。**已裁决暂不落地**（理由记入 `L6-app/gui/README.md` §十四 G11）：单共享面 + 各件自裁已满足；逐控件离屏会改变混合次序并重订全部像素金标，用户可见收益为零。真要分组透明/圆角裁剪时再单独立案。
- [x] **控件底板去重（第 7 点方案的实测）**：容器脸改成透明（只留边框），控件仍只画前景/边框。
      实测（xvfb 真窗口，两帧累计）：`face 135ms → 31ms`，`paint 256ms → 154ms`，
      重排那一帧 `95ms → 42ms`。结论：背景归布局确实省掉大半脸绘制；但主成本随后落到
      文字（42ms）与烘字（51ms，首帧一次性）。
- [x] **启动计时与慢帧日志**：窗口路径启动打 `init/首帧/重排/agent` 四段毫秒 +
      `text/face/svg` 分项；`BS_SLOW_MS=N` 打开逐慢帧日志（paint/present/bake/layout）。
      本机读数：init=29ms 首帧=145ms 重排=42ms agent=1ms（agent 不是启动慢的主因）。
- [x] **可变行高列表**：滚动窗口在同高时走原快速路径，行高不齐时按真实累计高判窗
      （整行入窗才显示）。证据：`tests/probe/list_varh_probe.bs` 三档滚动逐格对表，
      已接进 `bsclient_pages_gate.sh`。回收窗口在本架构不适用：子件由服务端树给定，本层做的是窗口化布局（窗外行落零盒）。

## D. 文档与回归网

- [x] **第 37 道门 `bsclient_pages_gate.sh`**：四主题 × 三尺寸 + 缺字负臂，自判无金标。
- [x] **第 38 道门 `gui_x11_key_gate.sh`**
- [x] **第 39 道门 `gui_x11_clip_gate.sh`**：跨进程系统剪贴板（X11 CLIPBOARD）。
      证据：`bash tests/all_gates.sh --gate=gui_x11_clip_gate.sh` → RESULT: PASS（6.4 秒 / 上限 60）；
      金标 `tests/expected/gui_x11_clip.out`；负臂两条（无主有界回空、比较器有灵敏度）。：真实 X11 按键 → VK 归一化/修饰位。
      证据：`bash tests/all_gates.sh --gate=gui_x11_key_gate.sh` → RESULT: PASS（7.7 秒 / 上限 60）；
      金标 `tests/expected/gui_x11_key.out` 12 行；两条负臂（不存在窗口必失败、比较器有灵敏度）。
- [x] **README 过时断言清理（第一批）**：`progress` 0..100、`impl` / `measure` 现状、
      `l` 六键 → 七键、控件件数 12/15 → 20。
- [x] **标记突变表**：重写锚点/窗口定位与变异靶以匹配 SVG 标记实现并实跑。
      证据：`python3 tests/mutate_gui_group.py` → 16/16 预检通过，15 CAUGHT / 1 ABORT(G20，`>>64` 语言陷阱，同 §55.6) / 0 MISSED，sha256 还原一致；账记入 `bug.md` §55.9。
- [x] **README 过时断言清理（其余）**：逐节对照后修正 —— §5.6（list_rows 可变高/滚动、collapse 箭头、
      table_view 滚动、select 箭头）、§8.1（18 件 kind 基线）、§十 2f / 第 4 行（gui_backend 已落地）、
      §十二（模块清单、二十件 draw、`landed == WIDGET_N`）、§十三（20 件闭集、35 案、新门禁行）、
      `docs/总纲.md`（窗口层/剪贴板、22→35 案、十一→二十件、缓存与回退链已落地）。
      证据：`doc_index_sync.sh` + `scan.sh` 两道门 PASS。
- [x] **`D-18` JSON 解析错误码（主要部分）**：`json_decode` 先做结构配对预检，
      闭括号错配 / 多余闭括号当场回 0；帧层因此报 `-221` 而不是 `-204`，并带
      **字节位置**（`json_error_offset` → `gui_frame_err_offset`，`bsclient` 印 `off=N`；
      坏页实测 `rc=-221 off=936`）。截断输入保持原分层报错（缺 `tree` → `-211`，
      `gui_frame_tree` 金标语义不变）。
- [x] **`D-18` 余下**：缺冒号 / 缺逗号 / 尾逗号 / 尾随垃圾现在都判死
      （探针：`{"a":1 "b":2}` / `{"a" 1}` / `[1 2]` / `{"a":1,}` / `{"a":1} junk` → 0；
      合法帧 → 1；截断 `{"a":` 与 `{"a":[1,2` → 1，按分层语义交回半棵树）。

## E. 当前验证基线（2026-12-08，本轮后）

```
tests/run.sh gui_    PASS=18 FAIL=0
tests/run.sh json    PASS=6  FAIL=0（3 探针跳过）
bsclient_pages_gate  PASS（input_sel 33/33 + margin / list_varh 探针 + 缺字负臂）
gui_x11_key_gate     PASS（Xvfb 真窗口 + XSendEvent 注入，12 行金标，7.7 秒）
gui_x11_clip_gate    PASS（owner/reader 两个真进程跨进程读回，6.4 秒）
doc_index_sync       PASS（bug-index 与 bug.md 逐条对齐）
scan                 全树 .bs 干净
```

未闭合：离屏 present 已裁决不做（README §十四 G11）；grid/abs 形状未定稿。
B10 已收口（跨进程剪贴板在 X11 与 Windows 都落地并有门禁）。
