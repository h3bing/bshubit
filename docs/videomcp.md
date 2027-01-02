# videomcp — 视频制作 MCP

大模型负责**写剧本**与**准备素材**，videomcp 只做**执行与读数**：校验剧本、探测素材、分帧渲染、多轨混音、烧录字幕、编码出片，并把每一帧/每一轨的真实读数回执给大模型。

与 SDF 内核（`gbcadmcp` 的 `sdf_*` 工具）同形：`help / script / assets / render / export / inspect / tx`，一行一条 JSON-RPC，协议版本 `2024-11-05`。

```
make videomcp      # 或 make mcp
bin/videomcp       # stdio 服务器：stdin 读请求，stdout 写响应
```

环境变量：`VIDEOMCP_LOG=1` 把每条请求打到 stderr（形如 `videomcp method=... ms=...`）；`VIDEOMCP_FONT=<ttf path>` 覆盖字幕字体。

## 一、分工与闭环

```
剧本 script (JSON)          素材 assets (磁盘文件)        渲染 render (逐帧)
  canvas 画布           →    图片 / 视频 / 音频      →     镜头求值 → 裁切 → 合成
  scenes[] 场景              由其它 MCP 或人工产出         字幕烧录 → 音轨混音 → 编码
    shots[] 镜头
  captions[] 字幕
  audio[] 音轨
```

- **大模型**：写剧本、选素材、调其它 MCP 生成图片/配音/音乐，把**文件路径**写进剧本。跨 MCP 之间只通过文件路径交付，不传内存对象。
- **videomcp**：不猜创作意图，只把剧本确定性地变成帧与音轨，并回传可核验的数字（帧数、时长、裁切框、混音采样率、字幕条数）。
- **闭环**：`render` 出单帧 PNG 让大模型看 → 改剧本 → `export` 出片 → `inspect what=check` 核对。

渲染是**无状态**的：每次 `render` 都按当前剧本从头求值该帧，因此任意时刻都能抽查任意帧，不需要「先播到那里」。

## 二、时间轴（唯一真相）

所有时间都用**毫秒整数**，全片**单一绝对时间轴**，从 0 开始。

- 镜头 `dur` 之和 == 所在场景 `dur`；场景 `dur` 之和 == 全片时长（校验不过就拒载）
- 字幕 `t0/t1`、音轨 `start` 都用全片绝对毫秒
- 帧号 `i = floor(t_ms * fps / 1000)`；第 `i` 帧的起始时刻按整数运算 `(i * 1000) / fps` 得到，不做浮点累加，避免长片漂移
- 视频帧、字幕、音轨共用这一套毫秒基准，同步不靠播放器补偿

## 三、剧本 JSON

顶层只有这六个键：

| 字段 | 类型 | 必填 | 约束 |
| --- | --- | --- | --- |
| canvas | object | 是 | w 16..3840、h 16..2160、fps 1..60、bg 为 #RRGGBB |
| assets | array | 否 | 最多 256 条，`{id, path}`；剧本里也可直接写路径 |
| scenes | array | 是 | 最多 64 个场景，每场景 1..32 个镜头，全片镜头合计最多 2048 |
| captions | array | 否 | 最多 2000 条 |
| audio | array | 否 | 最多 8 条 |
| output | object | 否 | format=mp4/mkv/apng/gif/png、quality=preview/standard/high |

全片总时长上限 **600000 ms**（10 分钟）。

### 3.1 canvas

```json
{ "w": 1280, "h": 720, "fps": 30, "bg": "#101418" }
```

### 3.2 scenes[]

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | string | 场景名，可省略 |
| dur | int | 场景时长 ms，必须等于其镜头 dur 之和 |
| transition | object | 与**下一场景**之间的切换：`{type: cut|fade|slide, dur}` |
| shots | array | 1..32 个镜头，按顺序排在该场景时间轴上 |

### 3.3 shots[]

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| asset | string | 素材 id 或路径；图片或视频 |
| dur | int | 镜头时长 ms，下限 **100** |
| motion | object | 运镜（3.4） |
| crop | object | 裁切策略（3.5） |
| transition | object | 与下一个镜头的切换，缺省 cut |

### 3.4 motion 运镜

坐标与画布分辨率无关，便于大模型直接推理。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| type | string | static / pan / zoom / rotate / kenburns |
| from | object | 起点：`scale`（1 = 素材恰好铺满画布）、`x`/`y`（落进画面中心的归一化点 0..1）、`rot`（度） |
| to | object | 终点，字段同 from；缺省等于 from |
| easing | string | linear / smooth / ease_in / ease_out，默认 smooth |

镜头内进度 `p = (t - start) / dur`，经 easing 得 `e`，每个参数按 `from + (to - from) * e` 插值。`scale > 1` 是推近；`x`/`y` 说的是「素材上的哪一点放在画面中心」。

### 3.5 crop 裁切（素材溢出时的唯一裁决处）

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| fit | string | cover（默认，铺满并裁掉溢出）/ contain（完整显示，留 bg 边）/ stretch（拉伸，会变形） |
| anchor | string | center / top / bottom / left / right，裁切时保留哪一侧主体 |
| safe | float | 0..0.3，按目标框比例内缩的安全边距 |

`cover` 下目标框比素材小，必然裁切——**这就是「素材尺寸不合」的官方处理方式**，不需要大模型自己先算缩放。`contain` 会露出 canvas.bg 的边条。

实际生效的裁切框由 `inspect what=shots` 原样回执（`fit`/`anchor`/`safe` 都在里面），大模型可以据此判断主体有没有被切掉。

### 3.6 captions[] 字幕

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| t0 / t1 | int | 出现 / 消失的绝对毫秒 |
| text | string | 最多 512 字节，反斜杠 n 转义分行 |
| pos | array | **归一化** `[x, y]`，默认 `[0.5, 0.88]`；写像素值会被夹到 0..1，位置会失真 |
| size | int | 字号 px，8..200，默认 32 |
| color | string | #RRGGBB，默认 #FFFFFF |
| stroke | string | 描边色 #RRGGBB，默认 #000000 |
| align | string | left / center / right，默认 center |
| max_width | float | **占画布宽度的比例**，0.1..1.0，默认 0.86；越界直接拒载 |

字幕两条路径同时生效：**烧录进像素**（任何播放器都能看到，不依赖软字幕支持）+ **软字幕轨**写入 MP4/MKV。导出回执里的 `subtitles` 是软轨条数。

字段口径与实现一致：`pos`、`max_width` 都是**比例**，不是像素；`size` 才是像素。越界值（如把 560 这个像素值写进 `max_width`）会带回字段名的错误，不会静默改写。

### 3.7 audio[] 多音轨

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| src | string | 音频文件路径（wav/aiff），或素材 id |
| start | int | 从全片第几毫秒开始 |
| gain | float | 0..2，默认 1 |
| fade_in / fade_out | int | 淡入 / 淡出毫秒 |
| loop | bool | 短于片长时是否循环铺满 |

**混音规则**：每条轨先按时间轴铺成与全片等长的 f32 交错缓冲（未覆盖处为 0），逐样本求和后整体限幅到 [-1, 1]；母版采样率取第一条轨，声道数取各轨最大值（上限 2），单声道自动铺到双声道。

导出时是**整片混好再按 range 切片**，所以分段导出的各段音频在接缝处不会重复或丢失样本。回执里的 `audio` 给出 `mixed`、`sample_rate`、`channels`、`frames`，是核对音画同步的直接依据。

## 四、七个工具

| 工具 | 参数 | 作用 |
| --- | --- | --- |
| help | 无 | 手册：工作流、完整 schema、motion/crop 约定、工具表、硬上限。先调它 |
| script | `script` 或 `path`，可选 `dry_run` | 校验并装载整个剧本（可撤销）。`dry_run=true` 只校验并回报计划，**不改当前状态** |
| assets | `action`: list 或 probe，`path` | `probe` 读一个文件报真实 kind/w/h/frames/duration_ms/sample_rate/channels/exists；默认 `list` 列剧本素材表 |
| render | `t` 或 `frame`，可选 `path` | 渲染**单帧** PNG，作为 MCP image content 返回，同时可落盘 |
| export | `path`、`format`、可选 `range:[t0,t1]` | 编码一段并写文件，回执字节数 / 帧数 / 时长 / 混音 / 字幕条数 |
| inspect | `what`: timeline、shots、captions、audio、check | 只读核对：时间轴、镜头裁切框与运镜起止、字幕样式、音轨、素材存在性与字幕越界 |
| tx | `action`: status、undo、redo、reset、save、load，`path` | 状态与历史：`status` 是默认动作；每次成功装载都是一个撤销点 |

### 4.1 script 的失败语义

校验是**全有或全无**：任何一处不合规都不会改动已装载的剧本，回执里的 error 直接点名出错的字段（如 `captions[0].max_width 越界（0.1..1.0，按画布宽度比例）`）。所以大模型可以放心试写，失败不影响下一步。

### 4.2 assets probe 为什么必须先用

剧本里写的是**路径**，路径背后到底是 800x903 的 PNG 还是 200x1347 的长图，只有 probe 知道。`fit=cover` 的裁切量、`motion.scale` 该给多少、视频素材有几帧，全部依赖这个读数。凭文件名猜尺寸是本类任务最常见的翻车点。

### 4.3 export 的分段

一次 export 的像素总量受 `HUB_VIDEO_MAX`（256 MiB）限制，帧数受 `HUB_VIDEO_MAX_FRAMES`（65536）限制。超了就回 `too many frames for one take: N > M, export in ranges and join`。长片按 `range` 分段导出，再在外部拼接——这是设计内的用法，不是失败。

导出回执示例：

```json
{
  "ok": true,
  "path": "out/movie.mp4",
  "format": "mp4",
  "bytes": 1507160,
  "written": true,
  "frames": 72,
  "fps": 24,
  "duration_ms": 3000,
  "range_ms": [0, 3000],
  "audio": { "mixed": true, "sample_rate": 8000, "channels": 2, "frames": 24000 },
  "subtitles": 2
}
```

`audio.mixed=false` 表示这条片子里**没有挂上音轨**（要么剧本没有 audio，要么混音没有产出样本），不是「音量很小」。

## 五、上限（政策数，不是协议数）

| 项 | 上限 |
| --- | --- |
| 单行请求 | 1 MiB（超了拒这一条，服务继续） |
| 剧本文件 | 4 MiB |
| 画布 | 16..3840 x 16..2160 |
| fps | 1..60 |
| 全片时长 | 600000 ms |
| 场景 | 64 |
| 镜头 / 场景 | 32 |
| 镜头合计 | 2048 |
| 单镜头时长 | 不小于 100 ms |
| 字幕 | 2000 条，单条文本不超过 512 字节 |
| 音轨 | 8 条 |
| 素材 | 256 条 |
| 撤销深度 | 8 |
| 单次导出像素 | 256 MiB（HUB_VIDEO_MAX） |
| 单次导出帧数 | 65536（HUB_VIDEO_MAX_FRAMES） |

## 六、示例剧本

```json
{
  "canvas": { "w": 640, "h": 360, "fps": 24, "bg": "#101018" },
  "assets": [
    { "id": "a1", "path": "resource/icons.png" },
    { "id": "a2", "path": "resource/wide.png" }
  ],
  "scenes": [
    {
      "id": "s1",
      "dur": 2000,
      "transition": { "type": "fade", "dur": 300 },
      "shots": [
        {
          "asset": "a1", "dur": 1200,
          "motion": {
            "type": "kenburns",
            "from": { "scale": 1.0, "x": 0.5, "y": 0.5, "rot": 0 },
            "to":   { "scale": 1.6, "x": 0.5, "y": 0.5, "rot": 0 },
            "easing": "smooth"
          },
          "crop": { "fit": "cover", "anchor": "center", "safe": 0.05 }
        },
        { "asset": "a2", "dur": 800, "crop": { "fit": "cover", "anchor": "top", "safe": 0.0 } }
      ]
    },
    {
      "id": "s2",
      "dur": 1000,
      "transition": { "type": "cut", "dur": 0 },
      "shots": [
        {
          "asset": "a2", "dur": 1000,
          "motion": {
            "type": "pan",
            "from": { "scale": 1.2, "x": 0.3, "y": 0.5, "rot": 0 },
            "to":   { "scale": 1.2, "x": 0.7, "y": 0.5, "rot": 0 },
            "easing": "linear"
          },
          "crop": { "fit": "cover", "anchor": "center", "safe": 0.0 }
        }
      ]
    }
  ],
  "captions": [
    {
      "t0": 0, "t1": 2000, "text": "first scene",
      "pos": [0.5, 0.88], "size": 26,
      "color": "#FFFFFF", "stroke": "#000000",
      "align": "center", "max_width": 0.86
    },
    {
      "t0": 2000, "t1": 3000, "text": "second scene / pan",
      "pos": [0.5, 0.2], "size": 26,
      "color": "#FFE873", "stroke": "#000000",
      "align": "center", "max_width": 0.86
    }
  ],
  "audio": [
    { "src": "voice.wav", "start": 0, "gain": 1.0, "fade_in": 100, "fade_out": 200, "loop": false },
    { "src": "music.wav", "start": 500, "gain": 0.5, "fade_in": 200, "fade_out": 300, "loop": false }
  ],
  "output": { "format": "mp4", "quality": "standard" }
}
```

## 七、推荐执行顺序

1. `help` 拿手册
2. `assets action=probe` 逐个确认真实尺寸与时长
3. `script` 带 `dry_run=true` 校验，看 `plan` 回的 total_ms / frames / shots / captions / audio_tracks 是否符合预期
4. `script` 正式装载
5. `render t=<关键毫秒>` 抽查开头、转场、字幕边界，看返回的 PNG
6. 不满意就改剧本重新 `script`（可行，前一次是撤销点），或 `tx action=undo` 回退
7. `export` 出片；长片按 `range` 分段
8. `inspect what=check` 收尾核对：素材存在、字幕不越界、帧数正确

## 八、常见坑

- **`max_width` 写成像素**（560）：会报越界。它是比例，0.86 表示占画布宽 86%。
- **`pos` 写成像素**（`[320, 320]`）：会被夹到 0..1，等于把字幕钉到角落。
- **场景 dur 与镜头 dur 之和对不上**：直接拒载，不猜谁对。
- **以为 `render` 会推进状态**：它不会，渲染是纯求值，任意帧随时可抽查。
- **把 `audio.mixed=false` 当成混音失败**：先看剧本里有没有 audio，再看 `inspect what=audio` 的轨表。
- **用文件名猜素材尺寸**：先 `assets action=probe`。

## 九、素材的多态：文档格式与动图

`assets action=probe` 认得的不止位图与视频。素材按扩展名分派到四条通道，回执仍是一个 probe 对象：

| 通道 | 扩展名 | 走法 | kind |
| --- | --- | --- | --- |
| 位图 | png / jpeg / bmp / tiff / pnm / ico | hub 图像解码器直接出 HubImage | image |
| 视频 | mp4 / mkv | hub 视频解码，帧数 > 1 | video |
| 动图 | gif | 先按视频解码；帧数 > 1 留在 video，单帧回退 image | video / image |
| 文档 | md / html / svg / dxf / json | 解码成 hub_ir → 排版光栅化 → HubImage | image |

文档通道的要点：

- 版式由渲染管线决定：画布宽度固定 1024，高度随内容回流（本仓 `tests/data/document/code.md` 出来是 1024x578）。**不要**按源文件行数猜高度，probe 给什么就用什么。
- 文档素材在剧本里与图片完全同构：写进 `assets`、在 shot 里按 id 引用，`crop` 与 `motion` 照常生效。
- 中文字形来自 `VIDEOMCP_FONT`，缺省是 `resource/LXGWWenKai-Regular.ttf`；换字体只需改这个环境变量，不必改剧本。

动图通道的要点：

- 多帧 GIF 必须落到 video 通道（`kind=video`、`frames>1`），否则运镜只会反复作用在同一帧上，成片看起来像静帧。
- 单帧 GIF 自动回退成 image（`frames=1`），可以和普通图片混用。
- 动图每帧时长取自 GIF 自身的 delay，导出时按剧本 fps 重新采样，不做变速。

一句话：**probe 回执里的 kind 与 w / h / frames 就是剧本能引用的全部事实**，不要从文件名反推。
