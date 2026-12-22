# 契约断言（VER-03）设计草案

> 目标：让 hub 与运行时函数的前置/后置条件从「注释里的约定」变成「可执行的判据」，
> 成本远低于依赖类型/证明助手。借鉴 Rattle 的 `requires/ensures` 形状，不借它的证明栈。

## 一、语言现实（先约束方案）

- BS 没有预处理宏，也没有泛型；`static_assert` 只收编译期常量。
- 可用的运行时原语：`when`、`trap`（关键字）、`hub_println`、`hub_getenv`。
- `core.bs` 被所有层 import，是唯一适合放公共 helper 的位置；但它是热路径依赖，
  helper 自身必须极薄。

## 二、候选 API

```bs
# core.bs
fn contract_require(ok: Bool, what: string) -> Void:
    when ok:
        return
    hub_print("CONTRACT require: ")
    hub_println(what)
    trap

fn contract_ensure(ok: Bool, what: string) -> Void:
    when ok:
        return
    hub_print("CONTRACT ensure: ")
    hub_println(what)
    trap
```

调用方：

```bs
fn hub_slice_get(s: HubSlice, i: I32) -> U8:
    contract_require(i >= 0 && i < (s.len as I32), "hub_slice_get: i in [0, len)")
    ...
```

## 三、开关（唯一还没定的一格）

三个选项，各有代价：

| 方案 | 做法 | 代价 |
|---|---|---|
| A 常量开关 | `const CONTRACTS_ON: Bool = true`，release 改 false | 改代码才能关；DCE 能整段消掉 |
| B 环境变量 | `hub_getenv("BS_CONTRACTS")` 每次判（或缓存进全局） | 永远有调用开销；不用改代码 |
| C 测试专用 | 只在 `tests/` 的驱动里 import 契约版 hub | 生产代码无契约，覆盖面窄 |

建议：**A + 一条门禁**。默认 true；release 构建用 Makefile 传入的生成文件把它置 false
（或由 `bin/bscc` 的 `-D` 等价物，若将来有）。门禁必须能证明「关掉后产物里没有这条调用」。

## 四、第一批 10 条契约（候选）

| 模块 | 函数 | 前置 / 后置 |
|---|---|---|
| hub_slice | `slice_get` | 前置：`0 <= i < len` |
| hub_slice | `slice_sub` | 前置：`0 <= off && off + n <= len` |
| hub_ptr | `ptr_add` | 前置：`p != 0`（offset 可为负） |
| hub_ptr | `ptr_read_i32` | 前置：`p != 0` |
| hub_ir | `ir_append_child` | 前置：父、子句柄都非 0 且同 arena |
| hub_ir | `ir_serialize` | 后置：返回的 slice 长度 > 0 或 data == 0（空模型） |
| hub_text | `hub_text_find` | 后置：返回值 >= -1 |
| hub_file | `hub_fread` | 后置：返回值 <= count * size |
| hub_arena | 分配/复位 | 复位后活跃块数为 0（后置） |
| hub_deflate | 解压 | 后置：输出长度 <= out_cap |

★ 每条都要写「违反时哪个测试会红」；没有测试的契约先不写（休眠证人）。

## 五、判据

1. 故意违反的一条契约在 debug 档下 `trap`（测试案必须红），在 release 档下**零代码**
   （`--emit-c` 里搜不到 `contract_` 调用）。
2. 现有 404 件全量回归金标不变（契约在正确输入上不发声）。
3. 契约档的耗时增幅可测：全量回归墙钟前后各一份读数，超过 5% 要说明。

## 六、顺序

先 A 方案 + 3 条 hub_slice/hub_ptr 契约 → 跑单案 → 全量；再扩到 10 条。
不先做「后置条件自动推导」这类事。
