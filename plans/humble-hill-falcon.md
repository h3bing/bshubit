# 主题这一格的像素证人：`gui_render_theme` 落地收尾

## 已完成（本轮已发生的事实）

- 新建考卷 `tests/cases/gui_render_theme.bs`（六案，16 imports，120×44 面）：
  - 案 1 正例 + 整面逐格快照当基线；案 2 帧点名不合 → -205，且出参指针仍是 0 /
    `GuiFrame` 缓冲 0xAA 一字未动 / `gui_frame_model()` 还是上一篇，再用「点名对上的那一篇
    逐格等于基线」当救法证人；案 3 没装载主题 + 不点名的帧照收且逐格等于基线；
    案 4 `s` 要基线（档名版与**全裸值版**同码 -205），装上 light 后同一篇收下、
    `cmpsnap>0` 且 `muted` 那个数在面上数得出、默认色一格都没有；
    案 5 `theme` 写成整数 → -204，**有主题与没主题两刻都是这一个号**；
    案 6 一字未改的案 2 那一篇在 dark 下收下、画的正是 dark 的 `muted`、
    与 light 那幅逐格不同（pixdiff>0），反向点名 light 的此刻 -205。
- 两宿主实测：`bshost` 17.71 s（`timeout 30` 余 12 s，符合 §58.6「新证人另立新文件」那条），
  `bscc` 0.35 s，**输出逐字节相同**，退出码 0，`G_BAD=0`。
- 按 §57.1 纪律登记 `tests/expected/gui_render_theme.out`（**新文件**，从那一跑 stdout 直接
  拷贝，没有动任何一张旧期望；三条红线一字未动）。
- 三条红线（`tests/expected/**` 的说明纪律、`tool_guard.bs`、`bootcompiler/**`）一字未动；
  `timeout 30` 一字未动。

## 待办

1. **重跑全量 `bash tests/run.sh`**（上一跑以后台方式启动，退出码 0 但日志是空的 0 行 ——
   这一跑**不算证据**，按「没有声音就是没测」重跑一遍，前台写文件），确认 `PASS=101 FAIL=0`；
   再跑 `BSCC=bin/bscc bash tests/run.sh` 确认两宿主各自全绿（一次跑完，不并发 —— §56.8）。
   若新案在 bscc 下输出与 bshost 不同，按实测改考卷（不改期望）。
2. **给主题门禁配突变表**：在 `tests/mutate_icon_path.py` 里加一个 gate
   `theme_gate = (L4-domain/gui/gui_frame.bs, tests/cases/gui_render_theme.bs, 对应期望)`
   和四条已预检过「锚点全文件唯一」的突变：
   - TG1 `when th != 0 as U64:` → `when true:`（缺席不查改成缺席也查）
   - TG2 形状那格的 `return GUI_ERR_SHAPE` → `GUI_ERR_THEME`（把 -204 并进 -205）
   - TG3 `when tn == 0 || hub_str_eq(...) == false:` → `when tn == 0:`（只判有没有名字，不判对不对上）
   - TG4 `a2ui_style` 的 `when cur == 0: return GUI_ERR_THEME` → `when false:`（没基线也给默认）
   跑法 `python3 tests/mutate_icon_path.py`，账（CAUGHT/MISSED/ABORT）如实记进 bug.md，
   等价突变不许冒充「杀了」；`grep "MUT:"` 必须为空（树里不留突变残留）。
3. **文档**：`L6-app/gui/README.md` 把「主题缺失回 -205 且不画任何像素」从「未落地」挪到
   落地，§八 门禁表加一行 `gui_render_theme`（六案 / 靶数 / 每条负路的救法证人），
   靶数总账按实测递增写清（不要在旧数字上含糊）。
4. **bug.md §五十九**：记这张考卷的六案各判哪一把扳手、三个同码不同产的 -205 为什么必须
   各带救法、17.7 s 的按份成本实测（印证 §58.6 的成本模型：新文件只有体是新的）、
   以及突变账与「三格现场（指针/缓冲/模型）一起判才判得住半幅界面」这条新钉。
5. `bash tests/run.sh gui_` 两宿主各绿 + `python3 tests/mutate_icon_path.py` 的数一并进 §59 成绩段。

## 不做

- 不动 `timeout 30`，不动三条红线，不改 `bin/`（工具链自己）。
- 建 commit 仍需明示授权，暂不做。
