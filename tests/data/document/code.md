# videomcp doc channel

Markdown 经 hub_ir 解码为 IR，再由 renderdocpipe 排版光栅化为 HubImage。

## 能力

- 文本与段落排版
- 有序与无序列表
- 代码块等宽渲染

```bs
let s: HubSlice = renderdoc_pipe_convert(hub_ir_parse(codec_markdown_decode(src)))
```

## 表格

| 项 | 值 |
| --- | --- |
| 宽度 | 1024 |
| 通道 | image |

结束段落。
