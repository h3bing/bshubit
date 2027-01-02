# audiomcp — 给大模型用的音频创作 MCP

> 仓库：<https://gitee.com/h3bing/bshubit>
> 落点：`L6-app/agent/mcp/audiomcp.bs`（stdio 入口）+ `audiomcp_lib.bs`（协议、DSP 与全部工具）
> 基础：`L4-domain/media/hub_audio.bs`（f32 PCM 内部表示）+ `L4-domain/codec/audio/wav.bs`（WAV 编解码）+ `L4-domain/codec/image/png.bs`（频谱图）
> 门禁：`tests/cases/audiomcp.bs` → `tests/expected/audiomcp.out`（`bash tests/run.sh =audiomcp`，81 条判线）；`tests/cases/audiomcp_fuzz.bs`（180 个畸形操作表 + 13 条畸形协议行）
> 兄弟件：`docs/sdfmcp.md`（几何，已并入 `gbcadmcp` 的 `sdf_*` 工具）、`docs/imagemcp.md`（图像）—— 同一套 eval / inspect / tx / export 交互

一句话：**大模型负责声音设计，audiomcp 只做音频内核**。模型写一张扁平的 JSON
操作表，内核把它变成采样缓冲区、做时间轴拼接与混音、加音效、变声，再把**读数、
频谱图和 WAV** 交回去；一批操作要么全成、要么全退。

---

## 一、怎么跑

```bash
# 直接起服务（stdio，一行一条 JSON-RPC）
bin/bshost L6-app/agent/mcp/audiomcp.bs --run

# 用请求文件喂一遍
bin/bshost L6-app/agent/mcp/audiomcp.bs --run < requests.jsonl

# 任意 MCP 客户端里挂（命令 + 参数）
# { "mcpServers": { "audiomcp": { "command": "bin/bshost",
#     "args": ["L6-app/agent/mcp/audiomcp.bs", "--run"] } } }
```

协议：MCP `2024-11-05`，提供 **tools / resources / prompts**，一行一条 JSON-RPC，
`id` 支持整数与字符串，通知不回包。`initialize` 的 `instructions` 里带了最短用法。

---

## 二、交互设计：为什么是「操作表 + 回执」

大模型最容易写对的是**扁平列表 + 字符串引用**，不是嵌套括号或带状态的命令序列：

```json
{"ops": [
  {"op": "tone", "id": "n1", "freq": 440, "dur": 0.4, "amp": 0.3},
  {"op": "tone", "id": "n2", "freq": 660, "dur": 0.4, "amp": 0.3},
  {"op": "echo", "id": "n2e", "a": "n2", "delay": 0.18, "mix": 0.4},
  {"op": "timeline", "id": "cue", "parts": [{"a": "n1", "at": 0}, {"a": "n2e", "at": 0.3}]},
  {"op": "normalize", "id": "out", "a": "cue"},
  {"op": "master", "a": "out"}
]}
```

规则：

- 每个操作一个对象，`op` 是名字；可以写 `id`，后面的操作按 id 引用。
- 不写 id 也有自动名 **`c<下标>`**（回执里逐条列出）。
- `a` / `b` 收 **id 字符串**或**片段下标**；`timeline.parts[].a` 同理。
- id **写一次就不能重定义**（要重来就 `tx undo` 或 `build mode=replace`）。
- 内部总线恒为**立体声 48 kHz**：单声道 WAV 读进来复制到两口，多声道有布局时按
  BS.775 下混、没布局时取前两条。
- 时间字段一律是**秒**（浮点）；增益字段默认是线性倍数，带 `db` 的字段走分贝。

---

## 三、六个工具

| 工具 | 作用 | 关键参数 |
|---|---|---|
| `help` | 手册：流程、全部操作与字段、约定、示例 | `topic=all\|quick\|workflow\|ops\|schema\|example`、`op=<名字>` |
| `build` | **整批应用**操作表；回执带版本、made id、master 的时长/峰值/RMS/削波/静音 | `ops`（必填）、`mode=append\|replace`、`dry_run`、`verbose` |
| `inspect` | 只读反馈 | `what=summary\|clips\|clip\|stats\|spectrum\|silence\|history\|validate`、`id`、`n`、`top`、`at`、`threshold`、`min`、`stats` |
| `tx` | 时间旅行与持久化 | `action=status\|checkpoint\|undo\|redo\|rollback\|clear\|reset\|compact\|save\|load`、`path` |
| `export` | 写文件 + 电平读数 | `path`、`id`、`format=wav\|aiff\|f32`、`bits=8\|16\|24\|32` |
| `render` | 频谱图 / 波形图 / 两者 / 频谱曲线（MCP image content + 元数据） | `id`、`mode`、`w`、`h`、`fft`、`fmax`、`floor_db`、`log`、`cmap`、`at`、`path` |

`inspect` 的细节：

- `summary`：采样率、声道、片段数、名字数、master 及其时长/峰值/RMS、版本、撤销/重做深度、内存。
- `clips`：每个存活片段的下标、名字、帧数、秒数；`stats=true` 时再逐个算峰值/RMS。
- `clip id=<id|下标>` / `stats`：峰值、RMS、波峰因数、直流、削波样本数、静音比例、
  过零数、**频谱质心**与**主频**，另有 `peak_l`/`peak_r`（判断声像）。
- `spectrum id=<id> n=<256..8192> top=<1..32> at=<秒>`：幅度谱里最响的若干**峰**（Hz、幅度、dB）。
- `silence id=<id> threshold=<-60 dBFS> min=<0.05 秒>`：静音区间列表（起止秒）。
- `validate`：逐片段查样本区/声道/采样率/长度和非有限值，并核对内存记账。
- `history`：版本、撤销/重做深度、已分配/存活片段、内存。

---

## 四、操作目录（52 个）

**源**（创建一个片段；`dur` 是秒）

```
tone{freq?=440, dur, wave?=sine|square|saw|tri, amp?=0.25}
noise{dur, amp?=0.2, color?=white|pink, seed?}
silence{dur}
load{path}            # WAV 8/16/24/32 → 立体声/48k
```

**片段编辑**（`a` 是源片段）

```
trim{a, start?=0, end?=片段末}
pad{a, start?=0, end?=0}          # 两端补静音
reverse{a}
repeat{a, n?=2}                  # 1..64
gain{a, db? | gain?=1}            # 两个都给时 db 优先
normalize{a, peak?=0.891}         # 默认 -1 dBFS
fade{a, in?=0.01, out?=0.01}
pan{a, pan=-1..1}                 # 平衡律：中置两只都不衰减
speed{a, factor}                 # 音高与时长一起变
pitch{a, semitones?=12}           # 变声：音高变、时长不变（重采样 + OLA）
```

**音效**

```
echo{a, delay?=0.25, feedback?=0.4, mix?=0.35}
reverb{a, room?=0.5, decay?=0.7, mix?=0.35}
chorus{a, rate?=1.5, depth?=0.005, mix?=0.5}
flanger{a, rate?=0.5, depth?=0.002, feedback?=0.5, mix?=0.5}
tremolo{a, rate?=5, depth?=0.5}
vibrato{a, rate?=5, depth?=0.003}
distortion{a, drive?=4, mix?=1}    # tanh
bitcrush{a, bits?=8, hold?=1}
lowpass{a, cutoff?=1000, q?=0.707}   # RBJ biquad
highpass{a, cutoff?=1000, q?=0.707}
bandpass{a, cutoff?=1000, q?=0.707}
compressor{a, threshold?=-18, ratio?=4, attack?=0.01, release?=0.1, makeup?=0}
notch{a, cutoff?=1000, q?=0.707}
lowshelf{a, cutoff?=1000, q?=0.707, gain_db?=6}
highshelf{a, cutoff?=1000, q?=0.707, gain_db?=6}
peak{a, cutoff?=1000, q?=0.707, gain_db?=6}
eq{a, low? mid? high?}              # 三段 dB：200 Hz 低架 / 1 kHz 峰 / 4 kHz 高架
```

**变声族**（把音色改成机器人、哇音、声码器……）

```
ringmod{a, freq?=300, mix?=0.5}     # 环形调制：机器人/金属
phaser{a, rate?=0.5, depth?=1, feedback?=0.4, mix?=0.5, stages?=4}
autowah{a, base?=400, depth?=0.8, mix?=0.7}   # 包络驱动的带通扫频
vocoder{a, b, bands?=8, attack?=0.005, release?=0.05, mix?=1, makeup?=4}
                                   # a = 调制源（人声），b = 载波；输出偏轻，接 normalize
```

**立体声 / 动态 / 创意**

```
autopan{a, rate?=0.5, depth?=1}
width{a, width?=1.5}               # M/S：0 单声道、1 原样、2 超宽
swap{a}                            # 左右互换
mono{a}                            # 平均后两边相同
limiter{a, ceiling_db?=-0.3, attack?=0.001, release?=0.05}
gate{a, threshold?=-45, attack?=0.005, release?=0.08}
duck{a, b, depth?=0.7, attack?=0.01, release?=0.2}   # b 触发，把 a 压下去
stutter{a, rate?=8, duty?=0.5, mix?=1}               # 节奏门/结巴
tape{a, wow?=0.3, flutter?=0.2, drive?=1.5, tone?=6000}
envelope{a, points}                # [[t, gain], ...]，2..64 个点，时间升序
loop{a, dur}                       # 重复铺满 dur 秒
offset{a, at}                      # at>0 补静音，at<0 切头
```

**时间轴与总控**

```
concat{a, b, gap?=0}                    # a 之后接 b
mix{a, b, at?=0, gain_a?=1, gain_b?=1}   # b 从 at 秒叠上去
timeline{parts:[{a, at?=0, gain?=1, db?}], dur?}
                                        # 多段按时间轴摆放、混声；总长取最长者（dur 可强制）
crossfade{a, b, dur?=0.5}               # 等功率交叉淡化
master{a, id?}                         # 指定输出片段；id 给同一片段加别名
```

`timeline` 就是「各段音频按时间轴拼接 + 混音」的统一形式：`at` 递增就是拼接，
`at` 重叠就是混声，`gain`/`db` 是每段的推子。`concat` / `mix` 是它的两段特例。

---

## 五、闭环反馈：大模型听不见声音，怎么让它「看见」

**大模型本身不能识别音频。** 文本模型没有听觉通道；多模态模型里能直接吃音频的也
是少数，而 MCP `2024-11-05` 的内容类型只有 text / image / resource（音频内容类型
是更晚的协议版本才加的）。所以 audiomcp 不把「听」当交互前提，而是把声音换成
**模型已经会读的三种信号**：

| 通道 | 工具 | 给谁 | 回答什么问题 |
|---|---|---|---|
| **数字读数** | `build`/`inspect`/`export` 回执 | 所有模型（纯文本） | 多长、多响、有没有削波、哪里是静音、主频多少、±1 dB 内对不对 |
| **频谱图 / 波形图** | `render` → MCP image content | 多模态模型 | 音色长什么样：谐波、包络、噪声带、随时间的变化 |
| **WAV 文件** | `export` | 人、播放器、下游工具 | 真正听一遍；也能 `load` 回来继续处理 |

为什么是**频谱图**而不是别的手段：

- **时间 × 频率 × 响度** 正好是声音的全部可听信息，而图像是现成的、模型看得懂的表示。
  正弦是横线，和弦是叠起来的横线，噪声是宽带纹理，鼓点是竖条，颤音是抖动的线。
- 对数频率轴（`log=true`，默认）让低音区的结构也看得清；`floor_db` 控制动态范围
  （默认 -80 dB）；`cmap=viridis|gray|hot` 换配色。
- `mode=waveform` 补包络（削波、静音、起音），`mode=spectrum` 给单帧的 dB 曲线，
  `mode=both` 一张图里上半频谱、下半波形。
- 数字面与图像面**互补**：图像适合判断「像不像」，读数适合判断「准不准」。
  时间/频率的刻度数值在响应文本里（`fmax`、`fft`、`seconds`、`floor_db`），
  更细的读数走 `inspect`。

闭环长这样：`build → render（图回灌） → inspect（数） → 改 → render`。
`render` 的返回是 MCP `image` content，客户端把这张图作为下一条消息喂回模型即可；
这一步在客户端，不在 audiomcp。

---

## 六、回执与读数

`build` 成功回执（数字都来自内核）：

```json
{"ok":true,"version":2,"committed":true,"mode":"append","applied":4,
 "outcome":{"master":"cue","index":2,"seconds":0.75,"frames":36000,
            "peak_dbfs":-4.85534,"rms_dbfs":-12.2185,"clipped":0,"silent_ratio":0.00222222},
 "state":{"clips":3,"names":6,"undo":1,"redo":0,"mem_mb":0.640869},
 "made":[["n1","clip",0],["n2","clip",1],["cue","clip",2],["cue","master",2]],
 "hint":"next: inspect what=summary|clip|stats|spectrum, render mode=spectrogram|waveform|both, export wav"}
```

`export` 回执（电平是交付前的硬读数）：

```json
{"ok":true,"path":"/tmp/opencode/audiomcp_out.wav","format":"wav","bits":16,
 "bytes":192044,"seconds":1,"frames":48000,"sample_rate":48000,"channels":2,
 "peak_dbfs":-1.00245,"rms_dbfs":-12.8537,"clipped":0}
```

怎么用这些读数：

- `clipped > 0` ⇒ 已经过载：先 `gain db=-6` 或 `normalize`，再导出。
- `peak_dbfs` 贴着 0 而 `rms_dbfs` 很低 ⇒ 动态大：`compressor` 或 `limiter` 思路的 `distortion`。
- `silent_ratio` 高 ⇒ 时间轴有空隙：检查 `timeline` 的 `at` 与片段时长。
- 回执里的 `id` / `index` 是**实际被导出/渲染的那个片段**：`export`/`render` 缺省用
  master（`master{a}` 指过谁就是谁，否则取最后一个片段）。做完一长串效果之后，
  记得把 `master` 指到链尾，否则导出的还是早先的那一段。
- `dominant_hz` 与设计不符 ⇒ 变声/滤波过头，或采样率换算的读数。
- `peak_l` / `peak_r` 不对称 ⇒ 声像或混音失衡。
- `validate` 的 `mem_ok=false` ⇒ 会话记账有问题（这是内核自身的缺陷读数）。

---

## 七、出错回退：三层

1. **整批原子**：一批操作要么全成、要么全退。失败时这一批新建的片段被释放、符号表与
   master 回到批前，`version` 不变，回执点名 `op`（第几条）、`op_name`、`code`、`field`、
   `message` 和 `hint`。`dry_run` 走完整条应用与读数，然后同样还原：
   回执里 `committed=false`，`made` 里的 id **不是活的**。
2. **显式历史**：每次成功 `build` 就是一个撤销点；`tx action=undo|redo|checkpoint`
   在计数上前后走动（undo 之后片段被「停放」，redo 还能拿回来；新的一批会丢弃它们）。
   `tx action=clear` 清历史、`reset` 换全新会话、`compact` 压缩符号表。
3. **id 不被历史骗**：每个 id 存创建时片段的指纹（FNV-1a）。undo 之后旧 id 要么越界、
   要么指向被复用的下标，查询时明确回 `stale_ref`（提示 `tx redo` 或换新 id），
   而不是悄悄指到另一段音频上。失效的 id **可以重新定义**（新条目遮蔽旧条目）。

`tx save` 把整个会话（片段样本、符号表、master）写成一个文件；`tx load` 之后从新会话
开始（历史栈不进文件）。`mode=replace` 用一只全新的会话应用这一批，失败时旧会话原样装回。

---

## 八、边界与上限

- 一行请求上限 1 MiB；一批最多 **512** 个操作；会话符号表 **8192** 个名字。
- 片段表 **2048** 条；单个片段最长 **120 秒**；样本内存上限 **256 MiB**；单个 WAV 读入上限 64 MiB。
- 内部恒为立体声 48 kHz；`load` 会把其它采样率线性重采样到 48k，多声道下混成两条。
- `render` 尺寸 64..1024，`fft` 256..4096；频谱图成本 ∝ 宽 × FFT 大小，先用 `w=480,h=270,fft=512` 迭代，定稿再上 `1024`。
- 效果器是**够用的实现**，不是母带级：混响是梳状/全通网络，变速/变声是线性插值 + OLA，
  滤波器是 RBJ biquad。听感问题靠读数与频谱图迭代，别指望一次到位。
- 一个进程 = 一个会话（要并行就起多个进程）。
- `notifications/cancelled` 中断不了正在跑的长任务：只能在两次调用之间取消。
- MCP `2024-11-05` 没有音频内容类型：WAV 走文件（`export`）而不是内联回给模型。

---

## 九、怎么测

```bash
bash tests/run.sh =audiomcp       # 81 条判线：协议、全部操作、读数、渲染、导出、undo/redo、stale、回退、replace、load
bash tests/run.sh =audiomcp_fuzz  # 3 个种子 × 60 个畸形操作表 + 13 条畸形协议行：总有响应、不崩溃
bin/bshost tests/cases/audiomcp.bs --check
bash tests/scan.sh               # 全库静态扫描（新文件也在其中）
```

## 十、作为独立产品交付

```bash
make mcp                     # → bin/imagemcp bin/audiomcp 等八个 MCP 交付件
make install                 # → /usr/local/bin/audiomcp；可 PREFIX=/opt DESTDIR=/tmp/pkg
bin/audiomcp --version        # audiomcp 0.1.0 (https://gitee.com/h3bing/bshubit)
bin/audiomcp --help
```

命令行只有 `--version` / `--help`；运行期开关走环境变量：

| 变量 | 作用 |
|---|---|
| `AUDMCP_LOG=1` | 每个请求往 **stderr** 打一行 `method/tool/毫秒`（stdout 只留协议） |
| `AUDMCP_AUTOSAVE=<path>` | 每次提交后把会话写盘（默认关） |

协议能力：**tools / resources / prompts**。

- resources：`audiomcp://help`、`audiomcp://session/summary`、`audiomcp://session/clips`。
- prompts：`sound_design{idea}`。
- 请求带 `params._meta.progressToken` 时，`build` 每 16 条操作发 `notifications/progress`。

常驻部署建议用**真堆**构建（每个请求的分配会真正归还，而不是留在 arena 里）：

```bash
bin/bshost L6-app/agent/mcp/audiomcp.bs --no-arena -o bin/audiomcp
```
