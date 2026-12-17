# 增量树应用（Incremental Tree Apply）设计方案

> 目标：消除每帧 `gui_win_apply → gui_frame_build` 全量重建 Widget 树的成本。
> 量测基线（20 件 / 200 帧 / 900×700 headless，BS 侧）：
> `wall≈915ms paint=270 bake=20 layout=101 apply=670ms`，其中 `gui_frame_build≈592ms`，
> `json_decode≈78ms`，`gui_frame_head(校验)≈0`，`widget_tree_free+gui_frame_free_model≈0`。
> 渲染侧已经靠保留式脏矩阵（G50/G51/G52）+ 烘字覆盖缓存（G53）省下绝大部分；
> **剩余大头在树构建，不在落墨。**

---

## 1. 病根

`gui_win_apply`（`L6-app/gui/gui_window.bs`）对任何 `rev` 升高的帧执行：

```
gui_frame_head(text)          → json_decode(text) → ir_model（新模型）
gui_frame_build(fr)           → a2ui_lay_check + a2ui_build(递归) + widget_tree_count
                              → 新模型 G_A2UI_MODEL = new；旧树先 widget_tree_free 后 old_model 释放
widget_tree_free(old root)
gui_frame_free_model(old_model)
```

每帧每个节点都 `widget_new`（`ptr_calloc` + `hub_header_create` + impl 分配）、
`a2ui_bind_evts`、`a2ui_style`（读当前主题 kind 基线 + 应用 `s` 覆盖 + `WIDGET_STYLE_OWNED`）、
`widget_append_child`。**结构、样式、事件绑定未变的节点被反复重建。**

附带发现：每帧 `a2ui_lay_walk` 走 **3 遍**——`a2ui_lay_check`（校验 `l`）+
`gui_frame_specs`（第一遍数、第二遍写 `LaySpec` 表）。`gui_frame_specs` 在 `a2ui_lay_check`
已通过后仍重复校验。这是一个比全量 rebuild 更小、更可证明的减负点（见 §5 第 0 步）。

---

## 2. 核心所有权障碍（必须先解决）

1. **`node_id` 借用模型。** `widget_new(kind, nid)` 把 `nid = a2ui_text_of(...)` 直接存入
   `v.node_id`，**不复制**；`widget_free` 不释放 `node_id`。`w.root` 的每个 `node_id` 指向当前模型 arena。
2. **`text` 借用模型。** `v.text` 指向 `ir_text_of`（模型 arena）；`widget_tree_free` 明确「text/surface 都是借用」。
   `gui_win_apply` 的拆旧次序是硬约束：**先断 focus → 后序释放旧树 → 最后放旧模型**，
   否则文本先于读者消失。
3. **`style` 自有或借用。** `a2ui_style` 产出 `WIDGET_STYLE_OWNED` 的 `GuiStyle`；`widget_free`
   只在该位置 1 时 `ptr_free(v.style)`；`widget_set_style` 是唯一写口。
4. **`impl` 每 kind 私有。** 输入件 `buf/len/cap/cursor`、list/table scroll、collapse/select 状态、
   媒体句柄等保存**交互态**，不是纯函数输出；增量 rebuild **绝不能**丢 `impl`（否则输入内容、滚动、
   折叠、下拉、焦点态清零）。`widget_free` 走 `WidgetOps.free` 释放 `impl`。
5. **全局借用指针。** `GA_FOCUSED` / `GA_DOWN_HIT` / `widget_hover_get()` / `widget_pressed_get()` /
   `GA_MODAL_OPENER` 指向树内节点；**任何释放旧子树的动作前必须先把它们断掉**，否则 use-after-free（§300/§308）。
   脏签名 `GdSig` 按 `node_id` 的 `ga_hash_str` 记身份，重建后 id 相同即可对上，但**地址**会变。
6. **`GdSig` 顺序。** `ga_dirty_begin` 检测「两边共有节点的前后次序变了」→ 整帧退回；
   增量树应用若改变**不变节点的遍历序**会误触整帧。必须保持前序（pre-order）与 `next_draw` 后序链一致重建。
7. **`gui_layout` 全树重解。** 布局每次 `gui_frame_specs` + `gui_layout_solve` 全树；
   增量 rebuild 本身不省布局（`GA_LAY_VALID=0`），属于后续独立项。

---

## 3. 设计：两模型 + 结构比较 + 叶到根的外科更新

### 3.1 两模型生命周期（先把所有权理清，不改像素）

- `gui_frame_head` 产出 `new_model`；**保留 `old_model`，不立即释放**。
- 增量比较期间，**old 树与 new 树共存**，各自的 `node_id/text` 借用各自模型。
- 决策完成后按引用关系释放：未被复用的 old 子树 `widget_tree_free`，
  `old_model` 仅在**没有任何保留 Widget 仍借用它**时 `ir_model_free`。
- 复用的 `Widget` 必须**改指到 new_model 的 `node_id/text`**，或 new_model 需保留 old 引用。
  最简单且安全的做法：**未变节点的 `node_id/text` 字节全等 ⇒ 复用后仍指向 old_model；
  此时 old_model 不能释放。** 故 old_model 保留到下一帧与新帧一样（双缓冲模型）。

### 3.2 结构比较（纯函数，可单测）

```
a2ui_subtree_equal(old_a, old_h, new_a, new_h) -> Bool
```
逐字段比较 IR 子树：kind `t`、`i`、`v`(text/int)、`label`、`enabled`、`x`(事件 map)、
`s`(style map)、`k`(子数 + 逐子递归)、`l`(layout map)。**不比 rev/page/tpl。**
比较直接在两个 `ir_model` arena 上做，不构建任何临时 Widget。

### 3.3 外科更新策略（分两档，先做安全档）

- **档 A（安全，先落地）：子树级 reuse。** 自顶向下递归；若 `a2ui_subtree_equal(old,new)` 为真，
  **整棵 old 子树移植**到新树对应位置（摘下重挂，不 free，不重建），孩子不再下钻。
  否则重建该节点自身（`widget_new` + `a2ui_bind_evts` + `a2ui_style`），孩子继续递归比较。
  移植的 old 子树其 `node_id/text` 仍借用 old_model ⇒ 启用 §3.1 双缓冲。
- **档 B（后续，可选）：叶级就地改。** 不移植，而是对未变结构只改变了 `v`/`s`/`enabled` 的节点
  就地改字段、重算 style、标 layout dirty，不重建 impl。需要更细的 `Widget` diff 与 layout 失效，
  **本轮不做**，留作下一步。

### 3.4 增量 apply 仍要维持的不变量（与现 `gui_win_apply` 同款）

- **解全成才建**：新树在影子位置完整建好、校验过（`a2ui_lay_check` + reuse 检查），
  任何一步失败 → 新树就地 `widget_tree_free`、**old 树原样保留**，`old_model` 不释放，返回错误码。
- **先断悬空指针再释放/移植**：focus/hover/pressed/modal-opener 指向将被释放或移植的节点时，
  在动树前 `widget_pointer_state_clear` + `GA_FOCUSED=0` + `GA_MODAL_OPENER=0`（移植保留地址则可按 id 重连，
  但仍先断再连，见 §300 注释）。
- **拆旧次序**：断 focus → 处理/释放子树 → 释放 old_model（仅当无保留引用）。
- **GdSig 身份**：保持 `node_id` 与**前序顺序**不变；未变子树顺序不得改，否则 `ga_dirty_begin`
  判「次序变」整帧退回（仍正确，只是回退到全量渲染，不破坏像素）。
- **impl 保留**：档 A 移植的 old 子树 `impl` 原样保留；重建节点从 new IR 重建 `impl`（与现一致）。

---

## 4. 已否决的「更简单」做法（记录避免重走）

- **仅 rev 升但跳过 rebuild**：`rev` 升高是 payload 可能变的唯一信号；不比内容不安全。
- **按裸字节比 `tree` 子串**：`json_decode` 产 `ir_model`，原始子串边界不可靠；必须在 `ir_model` 上结构比较。
- **不保留 old_model**：被复用 Widget 的 `node_id/text` 会悬空；必须双缓冲或复制字符串。
- **复用时直接保留 old `text/node_id` 指针而不保留 old_model**：同上，悬空。
- **直接就地改 `Widget`（档 B）先于所有权理清**：`impl`/style/focus 风险最高，排最后。

---

## 5. 分步、每步可证明提交

**第 0 步（小，先做，独立）：消 `a2ui_lay_walk` 第三遍/重复校验。**
`gui_frame_build` 已 `a2ui_lay_check`；`gui_frame_specs` 两遍中第一遍的校验在已知合法输入上冗余。
需先审 `gui_frame_specs` 所有调用方是否依赖「失败不消费 out」。**门禁**：现有 lay/frame 金标 +
新增「合法树单遍产表逐字节等于两遍」对表。**不触像素**。

**第 1 步：两模型生命周期 + `a2ui_subtree_equal` 纯函数。** 不改 `gui_win_apply` 行为，只加函数与
保留 old_model（暂不释放，先验证不泄漏/不悬空）。**门禁**：`hub_ir`/frame 金标 + 内存计数 + 
新增 equal 案例（同树真、改 v/s/l/x/k/i 任一假）。

**第 2 步：档 A 子树移植 + `gui_win_apply` 改走增量。** **门禁 G54**：
- 关增量 vs 开增量两版，对同一内容序列**逐字节像素相同**（G50 同款关/开对表）；
- 新增可证伪读数 `apply_inc_reused` / `apply_inc_rebuilt` / `apply_ms`，要求**未变子树 reused 真涨、
  rebuilt 真降、apply 真降**；
- `GdSig` 顺序不变、`dirty_full` 不因增量升高；
- 41 道 `all_gates.sh` 全绿（2026-12-14 复核；当时 33） + `codegen_cross.sh` + `ckb_index` repo_units 同步。

**第 3 步：错误路径与指针清零验证。** 坏帧不动 old 树、不释放 old_model；
hover/focus 指向被移植/释放节点时不 UAF；`widget_tree_free` 计数与 alloc/free 配平。

**第 4 步（可选）：档 B 叶级就地改。**

---

## 6. 验证要求（继承本仓纪律）

- **逐字节金标**：headless `gui_interact_graded` + `gui_demo_tabs` 7 PNG + resize 四尺同源 + hover 按下态；
- **命中/退回读数**：新增 `apply_inc_reused` / `apply_inc_rebuilt` / `apply_ms`，命中/未中/退回分开记账；
- **不放松判据、不删金标**；每步都要先有可证伪读数再改实现；
- **内存**：alloc/free 配平，`widget_tree_free` 不漏、`ir_model_free` 不双释、不释放仍被借用模型。

---

## 执行进度

- **第 0 步（消第 3 遍 `a2ui_lay_walk`）：完成。** `gui_frame_specs` 产表模式
  `a2ui_lay_walk` **两遍→一遍**——写临时 `tmp`，成功才 `memcpy` 到 `out`；
  失败 `tmp` 释放 + `out` 不动（保留"失败不消费出参"契约）；计数模式 `out==0` 原单遍不变。
  已审全部 `gui_frame_specs` 调用方（`ga_layout`/demo/`bs_client`/`gui_frame_tree`/`gui_render_*`，
  含"先计数再产表"与 `cap` 不足/junk/fr-全零负路）；`gui_frame_build` 的 `a2ui_lay_check`
  **仍保留**（"`l` 判在建树之前"+ 错误顺序 pinned，不动）。**41 道 + pre-push + 7 PNG + ckb 全绿。**（2026-12-14 复核；当时 33）
  布局 `a2ui_lay_walk` 总遍数 3→2。
- **旁路（G55，量后新增，不动所有权）：基线样式缓存。** 定点量测发现 `gui_frame_build`
  的 83% 花在 `a2ui_style` 的 `gui_theme_kind_style` 两趟 IR 遍历（438ms→短路后 75ms），
  与树搬运无关。新增 32 槽缓存，键 =(主题代际, 主题指针, kind 原串逐字节)，只在节点无 `s`
  时命中；GuiStyle 仍每节点独立分配 + owned，失败/错误码/`s` 校验全走原路。
  20 件 200 帧 `build=438→77ms`。G55 关/开逐字节对表 + `style_hit` 真涨；全量门禁绿。
  **A1 仍未落地**：本条不替代 §3.3 档 A，只是把原本最大的 build 开销先拿掉。
- **旁路（G56，量后新增）：树判等快否证。** 500 次 `a2ui_tree_equal_models`
  定点 **88→59ms**。IR 轻量哈希只提前否掉「必不等」，相同仍走
  `a2ui_subtree_equal` 逐字节判等；G56 关/开逐字节对表 + 换正文真否证 +
  同内容仍 pass 且 G54 跳过还在。A1 仍未落地，本条不替代档 A。
- 第 1 步 `a2ui_subtree_equal`：**完成**（`458ca4d`，`tests/cases/gui_subtree_equal.bs`）。
- **第 2a 步（本轮落地，比原档 A 更窄的安全子集）：同内容整树快路。**
  `gui_win_apply` 在 `rev` 升高 + 同页 + `tpl` 不变 + 旧树在场 + `a2ui_tree_equal_models(old,new)`
  （对 `tree` 子树调 `a2ui_subtree_equal`）全真时：**跳过 `gui_frame_build`、不 `widget_tree_free`、
  不换 `G_A2UI_MODEL`、不释放 old_model**，仅断 `w.focus` + `widget_pointer_state_clear`、
  `w.revision` 更新、`needs_draw=1`、`gui_frame_free_model(G_A2UI_HEAD_MODEL)` 释放新解出的重复模型、
  `gui_frame_discard()`。旧 Widget 地址不变，`GA_FOCUSED` 等由 `gui_app_show_frame` 照旧清零。
  **门禁 G54**（`gui_interact_graded`）：关快路拿全量参照 vs 开快路同序重走，**逐字节相同** +
  `gui_win_apply_unchanged_skipped` 真涨 + 全量腿不涨；`gui_win_apply_set_unchanged_enabled` 可关。
  **41 道门禁 + pre-push + 7 PNG 逐字节全绿。**（2026-12-14 复核；当时 33）
- **原档 A（未变子树局部移植）/ 第 3 步 / 第 4 步仍待做**：本轮只做**整树**快路；
  「树里只改一个叶子」仍走 `gui_frame_build` 全量重建——那才是 `apply≈592ms` 的真正削减点，
  需要 `a2ui_build` 改造 + 双模型所有权（见 §3.1）。本轮实测**同内容 rev-bump 帧 `apply→≈0`**。
- **档 A 已量后撤销（2026-11-28，bug.md §429；取代上一段「仍待做」的旧口径）：不再是欠账。** 按第 2 步做了完整实现
  （`widget_detach` + 双模型平行扫描 + 占位壳/graft + `node_id/text` 改指新模型 +
  独立读口 + G61 关/开对表），正确性全过（逐字节同图、`reused 0→2`、`built 38→6`、
  G54 两腿都不命中、负对照真不同），但时序失败：关腿 build `956µs/38 节点≈25µs/节点`，
  开腿 `2546µs`，其中判等扫描 `1947µs≈51µs/节点`。`ir_serialize` 逐字节版与
  无分配直接字段版实测同为 ~1.9ms/2 帧，放大树不会翻正（两者都线性）。
  根因：§357 的 G55 缓存已把 build 从 592ms/200 帧降到 77ms/200 帧，**判等成本
  已高于省下的重建**，§1 的病根读数在 G55 之后失效。未改判据/金标，五处实现
  全量回退到 HEAD，工作树干净。重开条件：跨模型 IR 判等稳定 <25µs/节点。
