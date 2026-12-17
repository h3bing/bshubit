# 真实 API 端到端测试报告（五模态）

> 日期：2026-12-17 · 模型：LongCat-2.5（OpenAI 兼容端点）· 运行形态：`bin/bsagent`
> （ACP stdio），每项一个独立会话，`--profile long`（1M token / 100 轮 / 1 小时墙钟），
> CKB 已挂（`--ckb-scan /root/bshubit`），`--cc bin/bscc`。
> 判据：**产物存在且能被独立工具读回/运行**，不看 agent 自己怎么说。
> 说明：每项只有 1 次读数（n=1），温度未设。

## 一、结果总表

| # | 模态 | 任务 | agent 收口 | 轮 / 调用 | token | 产物 | 独立核验 | 结论 |
|---|---|---|---|---|---|---|---|---|
| 1 | 文生代码 | 写 `sum.bs`（`sum_to(10)`）并 compile | `status=0` | 17 / 16 | 128,724 | `sum.bs` | `bscc --run` → `55`，rc=0 | ✅ 通过 |
| 2 | 文生文档 | `report.md` → `doc` → `report.html` | `status=0` | 44 / 48 | 631,073 | `report.md` `report.html` | HTML 含 `h1/h3/li`；表格行落成 `<p>` 而非 `<table>` | ✅ 通过（附注） |
| 3 | 文生图 | `logo.svg` → `doc` 渲染 `logo.png` | **额度用尽** | 66 / 50 工具 | 1,049,109 | 只有 `logo.svg` | SVG 本身有效：`svg_render_ir` → 320×200 RGBA、PNG 1,552 B；`doc to=png` → `rc=-3` | ❌ agent 未产出 PNG |
| 4 | 文生 3D | Sculta MCP `eval` → `part.glb` | `status=0` | 31 / 29 | 523,612 | `part.glb`（5,328 B） | `gltf_decode` → `HubMesh` 152 顶点 / 144 三角形 | ✅ 通过 |
| 5 | 文生视频 | `anim.json` → `anim` → `anim.apng` | **额度用尽** | 77 / 62 工具 | 1,065,645 | `anim.apng` `anim.json` | Pillow 读回 APNG 320×120 RGBA、**10 帧** | ✅ 产物通过（预算耗尽后仍有交付） |

**合计**：五个模态都至少产出了可核验的产物 4/5（图片缺 PNG），产物核验 4/4 通过；
两次撞上 1M 上限。

## 二、逐项细节

### 1. 文生代码 ✅

- agent 写了 `sum.bs`（223 B），引用 `compile` 工具校验。
- 独立核验（不看 agent 的话）：`cd ws && bin/bscc sum.bs --run --quiet` → `55`，rc=0。

### 2. 文生文档 ✅（附注）

- 产物 `report.md` 447 B、`report.html` 560 B。
- `doc` 工具走统一 IR（markdown → HubIrModel → html）。
- 核验：`report.html` 有 `<h1>`、`<h3>`、`<li>`；**Markdown 管道表格被渲染成段落
  `<p>| 项目 | 状态 | …</p>`，不是 `<table>`** —— 表格语义在这一对格式的编码器里没接上，
  内容不丢，但结构丢了。记为后续项。

### 3. 文生图 ❌（agent 侧未完成）

- agent 写下了 `logo.svg`（320×200：圆角深色底 + 居中 HUB），另写了 `probe.bs` 探针；
  在 1,049,109 token 处耗尽额度，**没有产出 `logo.png`**。
- 独立核验 SVG 本身：用矢量渲染器 `svg_render_ir` 直接渲染 → **rc=0**，
  320×200 RGBA，非背景像素 55,338，PNG 1,552 B ⇒ **素材是好的**。
- 同一份 SVG 走 `doc` 工具的 `to=png` 分支 → **`doc: 渲染失败 rc=-3`**
  （`RDP_ERR_LINES`：文档排版器只排 DOC 文本块，不处理 SVG 图形子树）。
- 结论：这一格有两层问题 —— ① agent 在 1M 内没收口；② `doc to=png` 对「纯图形 SVG」
  不是正确的渲染路径（应走 `svg_render_ir` / `render_pipe` 的 media 目标）。

### 4. 文生 3D ✅

- agent 通过 `mcp` 网关调用 Sculta 的 `eval`，导出 `part.glb`（5,328 B）。
- 核验：`file` 认作 glTF binary v2；hub 的 `gltf_decode` 解出 `HubMesh`
  **152 顶点 / 144 三角形**（`mesh=1`）。

### 5. 文生视频 ✅（预算耗尽但产物通过）

- agent 写了 `anim.json`（画布 320×120、10 fps、1 s、text 素材、x 0→200 关键帧），
  调 `anim` 工具生成 `anim.apng`（7,243 B），随后在 1,065,645 token 处耗尽。
- 核验：Pillow 读回 **APNG 320×120 RGBA、10 帧**（1 s × 10 fps 正好 10 帧）。

## 三、发现与建议

1. **1M 预算仍偏小（n=1 的读数）**：图片与视频两次撞顶。视频有产物，图片没有。
   若继续走长任务，建议 `long` 档上调，或按模态给不同预算。
2. **`doc to=png` 的适用面被高估**：它排的是文档块；纯矢量 SVG 应走 `svg_render_ir`。
   建议 `doc` 的 png 分支按根节点分派（有 FIGURE/VEC 子树走矢量渲染器），
   或另立一个明确的 `render` 工具。
3. **Markdown 表格 → HTML 丢了表格结构**（内容还在）。属编码器能力缺口，可判可修。
4. **agent 自述与事实的差距**：图片那次 agent 没有报完成，但也没有在耗尽前收手给出结论；
   视频那次预算耗尽却有正确产物。判据必须以产物为准（本报告就是这么做的）。

## 四、复现

```bash
# 依赖：真端点 + 本机 bin/ 已构建
export BSAGENT_AUTH='Bearer <key>'
curl -s http://127.0.0.1:18793/hook >/dev/null 2>&1 || true   # 仅用于权限实验，本报告不需要

# 每个模态一个工作区；任务文本见 /tmp/rt5/*/req（单行 JSON-RPC）
for k in code doc image 3d video; do
  bin/bsagent --store /tmp/rt5/$k/store --account a --ws /tmp/rt5/$k/ws \
    --cc bin/bscc --config <端点配置>.json --profile long --ckb-scan /root/bshubit \
    < /tmp/rt5/$k/req > /tmp/rt5/$k/out 2>&1
done
# 3D 那项另加: --mcp 'npx -y -p sculta-3d sculta-mcp' --allow-tool mcp
```

核验命令：

```bash
cd /tmp/rt5/code/ws && /root/bshubit/bin/bscc sum.bs --run -q           # 55
head -12 /tmp/rt5/doc/ws/report.html                                   # h1/h3/li
python3 -c "from PIL import Image; im=Image.open('/tmp/rt5/video/ws/anim.apng'); print(im.size, im.n_frames)"
file /tmp/rt5/3d/ws/part.glb                                            # glTF binary v2
# 图片：svg_render_ir 可渲，doc to=png 不可（见 §二.3）
```
