# Linux 上还能做的 GUI TODO（按「价值 × 本机可完整验证」排序）

> 2026-12-10。平台受限的项（Win32 IME、Wayland/macOS/移动后端、高 DPI 真机读数、
> 触摸/笔输入）不在本表，见 `plans/gui_review_todo.md` 第 1 组。

- [x] **1. 形状 AA 全量启用**（大，2026-12-10 完成）
      已实现 4 子样覆盖率，默认关。解锁顺序：
      - [x] 1a hover 像素补丁在 AA 下幂等（先按底图恢复该件盒区再补画）；
      - [x] 1b 重订「精确配色」像素判据（gfx/theme/headless 一批）；
      - [x] 1c 默认翻 1 并全量门禁。
- [~] **2. table_view 契约**（大，2026-12-10：表头已落，行线按裁决归 list_rows）
      - [x] 表头：`v` 整数 = 表头带高（像素，0 = 没有），带底一条 border 线；
            列宽来自每个列子件的布局 basis（不再需要 impl 数组）。
            证据：`tests/probe/table_probe.bs`（`hdr=1 out=1 cl=1`），已接入页门禁。
      - [ ] 行线：按既有裁决归 list_rows（table 挂进 list 各画一轴）。
- [~] **3. 常用控件补齐**（大，可拆，2026-12-10：progress 不确定态与 tabs 组合已落）
      tabs（可用 pages+选页键组合）、toast、tooltip、menu/popover、tree、audio、
      datetime 日历弹层。
      - [x] progress 不确定态（`v<0`：中间 1/3 带、不画百分比；静态可复现）。
            证据：`gui_render_headless` 案 5 改判并更新金标。
- [~] **4. 字体增强**（大，可拆，2026-12-10：COLR 上屏已落；余 shaping/字重/BiDi）
      shaping/kerning（GSUB/GPOS）、COLR 矢量彩字上屏、字重/斜体、BiDi。
- [~] **5. 布局余项**（中，2026-12-10：宽高比已落）
      - [x] 宽高比：`l.ratio`（×100，0 = 不限），主轴由交叉轴反推；规格行 32→40。
            证据：`lay_modes_probe` 的 `ratio=0 0 100 50;`。
      - [ ] baseline 对齐（需要 measure 交基线）。
- [x] **6. 右键菜单**（中，2026-12-10：输入框右键弹编辑卡，执行同一编辑口）
      输入件的 复制/粘贴/剪切/撤销/重做；需要弹出层与指针定位。
- [ ] **7. 草稿式增量帧**（大）
      现在整帧替换；OpenUI 式流式 UI 需要节点级补丁协议。
- [ ] **8. 客户页面像素级金标**（小，但与本仓「版式微调是常态」的立场冲突，需重议）。

### 4a. COLR 上屏落地步骤（读代码后的具体计划）—— 2026-12-10 已落地

已接：彩腿第二来源（`FS_COLR_SLOT`）、三处调用点同判、绘制分支直调 `hub_colr_render`、
无 strike ppem 也可 attach（矢量）。考卷：`hub_font_colr_render` 追加链式四格
（attach / pick 档号与 advance / draw 像素 / detach）。以下为当时的计划原文。

链尾彩腿现在只认 CBDT/CBLC（`fs_color_glyph` → `hub_color_glyph` → `FS_COLOR_SLOT`）。
COLRv0 的分层栅格化已在字体层落地（`hub_colr_render`，门禁 `hub_font_colr_render`），接法：

1. `gui_fontset.bs`：彩腿判据加第二来源 —— `hub_colr_present(ttf)` 且
   `hub_colr_glyph(ttf, cp)` 有层时，记 `FS_COLR_SLOT = 4097` 与基础字形的 advance
   （TTF 单位 × px / upem）。
2. `fs_walk` / `pick` / `settle` / `wrap_font` 四处都要认这个新档号（同一码点在
   measure 与 draw 两侧必须同判，否则换行按缺字算）。
3. 绘制：`gui_fontset_draw_text` 的分支里对 `FS_COLR_SLOT` 直接调
   `hub_colr_render(ttf, cp, px, dst, pen, baseline, fg, cx0, cy0, cx1, cy1)`
   （pal 0xFFFF 的层用 `fg`，其余用调色板色）。
4. 考卷：照 `hub_font_colr_render` 的 mini TTF 配方造一份，走 `gui_fontset_draw`
   判像素（三块色各 64 格、夹缝是底色）；另判 measure 与 draw 同宽。
