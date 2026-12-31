allowed_tools: read,write,edit,compile,bash,api_lookup,api_detail
# 模块书写规范

## 文件头（每个 `.bs` 必须有）
```
# ================================================================
# @title: <一句话>
# @layer: L1-base | L2-structure | L3-interaction | L4-domain/<域> | L5-pipe | L6-app/<子系统>
# @category: <base | structure | codec | network | agent | ...>
# @description: <职责；边界；不做什么>
# @related: <相关文件，逗号分隔>
# @ai_keywords: <中文/英文关键词，给 api_lookup 用>
# @usage: <最小调用示例>
# @complexity: low | medium | high
# @score: doc=4 fn=4 perf=2 test=4 avg=3.50 grade=A trust=yes
# ================================================================
```
头注是给模型读的：`@description` 写清「不做什么」，`@ai_keywords` 决定 `api_lookup` 能不能搜到。
`@score` 是四维评分（文档/功能/性能/测试），rubric 与信任档见 [`docs/module_score.md`](../../docs/module_score.md)；
未评分的模块按 C 处理，不进"可信任"名单。

## 一行一条表达式
- 行尾不得以 `+ - * / && ||` 结束再换行；**没有续行语法**。
- 长表达式拆中间 `let`，每一步单独命名。
- 语句不以分号结尾；分号只用于一行内分隔多条语句。
- 缩进只用 4 空格，禁止制表符。

## 语言纪律
- 20 关键字；无 `if/while/for/enum/match/mut`；条件 `when/else`，循环 `loop`。
- 无隐式转换；跨类型必须 `as`；浮点→整数溢出是 UB。
- 取地址唯一拼法 `p as Ptr`；`&p` 已废止。
- view 字段显式 `@ 偏移`；重叠只用 `union` 组；全字段 brace-init。
- `let` 可变，`const` 不可变；无 `mut`。
- 字符串只认 `\n \t \r \\ \" \0`。
- 回调只住 typed `fn` 字段；`Ptr32` 不是调用路径；`hub_ptr_call*` 仅存量。

## 命名
- view：`PascalCase`；函数/变量：`snake_case`；常量：`SCREAMING_SNAKE`；运行时：`hub_` 前缀。
- 顶层名不许重名（同闭包）；标识符 ≤ 127 字节。
- 错误码：专属负码，段位互斥；新增前查全库占用。

## 确定性
- MAP 序列化按键字典序；子链按挂载序；编辑日志 append-only。
- 不引入迭代器随机性（哈希桶序等）。

## 验证
- `bin/bshost <file>.bs --check --quiet`；`--run` 真跑。
- `bash tests/no_line_continuation.sh`（续行）。
- `bash tests/name_uniq.sh`（顶层重名）。
- `bash tests/bscc_ident.sh`（标识符上限）。
- `bash tests/spec.sh` / `bash tests/scan.sh`。
