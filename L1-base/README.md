# L1 基础层

> 最新逐模块读数见 [`docs/hub_audit_modules.md`](../docs/hub_audit_modules.md)（自动生成）。

## 定位

L1 是 ByteStream 项目的最底层，负责提供所有上层模块共用的基础能力。本层是唯一允许直接操作裸指针和运行时函数的层级，L2 及以上层级必须通过本层提供的抽象接口来操作内存和数据。

**核心原则**：
- L1 封装运行时裸函数，提供类型安全的 bs 接口
- L2 及以上层级禁止直接调用 `hub_ptr_*`、`hub_mem*`、`hub_alloc` 等运行时函数
- 所有指针操作统一通过 `hub_ptr.bs` 模块完成

## 模块清单

| 模块 | 文件 | 函数数 | 职责 |
|------|------|--------|------|
| HubHeader | `hub_header.bs` | 11 | 统一头部：类型标识、版本、标志位、引用计数、序列化 |
| HubValue | `hub_value.bs` | 19 | 类型擦除容器：创建、读取、转换、比较、哈希、拷贝 |
| HubMeta | `hub_meta.bs` | 12 | 元信息链表：键值对存储、查找、遍历、更新、批量获取键/值 |
| HubRef | `hub_ref.bs` | 12 | 引用计数管理：增减引用、有效性校验、类型/大小查询、同构比较 |
| HubHandle | `hub_handle.bs` | 12 | 句柄表：指针到句柄的映射、存取、遍历、缩容 |
| HubText | `hub_text.bs` | 39 | UTF-8 文本：创建/切片/拼接/查找/替换/分割/大小写/换行符/数值解析/字符判断/十六进制转换 |
| HubPtr | `hub_ptr.bs` | 28 | 指针操作封装：偏移、多宽度读写、内存分配/拷贝/释放/填充、时间获取 |
| HubFn | `hub_fn.bs` | 0（纯视图） | 回调**载体视图族**：`HubReleaseFn`/`HubCmpFn`/`HubEqFn`/`HubEachFn`/`HubHandleEachFn`/`HubDisposeFn`/`HubTreeEachFn`——typed `fn` 字段只能存在于视图中（规范 §6.6.1） |
| HubSlot | `hub_slot.bs` | 6 | 裸对象（只以 `Ptr` 面世）按公布偏移读写具名字段：`hub_slot_read_{u8,i32,ptr}` / `hub_slot_write_{u8,i32,ptr}` |
| HubCell | `hub_cell.bs` | 10 | 规范 §19.3「堆 out 单元」模式的薄封装：跨帧安全回传一个 I32/I64/Ptr（`cell_new_*` / `cell_get_*` / `cell_set_*` / `cell_free`） |
| HubCrc32 | `hub_crc32.bs` | 1 | 标准 CRC-32（多项式 `0xEDB88320` 反射写法、初值与末异或 `0xFFFFFFFF`）：`hub_crc32(data, n)` —— gzip 与 ZIP 两个容器共用这一份，不再各自抄表 |
| HubLz4 | `hub_lz4.bs` | 10 | LZ4 块格式（LZ4 block format）双向：`hub_lz4_block_encode`（贪心 LZ77）/ `hub_lz4_block_decode`，外加帧头校验用的 `hub_xxh32`（帧容器在 L4 `hub_lz4_frame.bs`） |
| HubInflate | `hub_deflate.bs` | 28 | DEFLATE **全集解压**：stored / 固定 Huffman / 动态 Huffman 三档全收（`hub_inflate`）+ zlib 容器入口（`hub_zlib_inflate`）+ `hub_adler32` + `hub_inflate_consumed`；其余多为内部件 |
| HubDeflateEnc | `hub_deflate_enc.bs` | 38 | DEFLATE **编码侧**：LZ77 贪心匹配（窗口 32768 / 链长 32）+ **同一输入把 fixed / dynamic / stored 三档各真发一遍取最小**（`hub_deflate_best`，单档 `hub_deflate_fixed` / `hub_deflate_dynamic` / `hub_deflate_stored` 也对外）+ zlib 容器 `hub_zlib_encode` 与其容量上界 `hub_zlib_enc_cap` |

**总计：14 个模块，226 个函数，4544 行代码**（2026-12-14 实测 `wc -l L1-base/*.bs`）

★上表后五行（`hub_cell` / `hub_crc32` / `hub_lz4` / `hub_deflate` / `hub_deflate_enc`）是 2026-10-31 补登记：
本 README 的模块清单曾长期停在 9 只（总计写作「9 个模块，139 个函数，1886 行」），而函数数恰好一直对得上
—— 即**漏登记的不是新改动，是清单本身没跟着长**（bug.md §118「清单与实现对不上」那一族）。

## 依赖关系

```
core.bs (类型常量、校验函数)
  ├── hub_fn.bs (回调载体视图族：纯视图，零 import)
  └── hub_header.bs (统一头部)
        ├── hub_value.bs (类型擦除容器)
        ├── hub_meta.bs (元信息链表)
        ├── hub_ref.bs (引用计数)
        └── hub_handle.bs (句柄表)
  └── hub_ptr.bs (指针操作封装，仅依赖 core.bs)
        └── hub_slot.bs (裸对象具名字段读写 = ptr_add + ptr_read_*/write_*)
```

## 各模块说明

### 1. HubHeader — 统一头部

所有 Hub 数据结构的标准头部，位于偏移 0 处，固定 32 字节。

**布局**：
```
type:      U16 @ 0    # Hub 类型标识
version:   U16 @ 2    # 版本号 (major<<8 | minor)
flags:     U8  @ 4    # 标志位 (READONLY/PERSIST/STREAM/COMPRESS)
reserved:  U8  @ 5    # 保留字节
size:      U32 @ 8    # 结构体总字节数
ref_count: U32 @ 12   # 引用计数
timestamp: U64 @ 16   # 创建时间戳
```

**主要 API**：
- `hub_header_create(type, size)` — 创建头部
- `hub_header_is_valid(h)` — 校验头部合法性
- `hub_header_retain(p)` / `hub_header_release(p)` — 引用计数增减
- `hub_header_has_flag/set_flag/clear_flag` — 标志位操作
- `hub_header_to_bytes/from_bytes` — 序列化/反序列化

### 2. HubValue — 类型擦除容器

统一的动态类型值容器，支持 I64/F64/Bool/String/Ptr 五种基础类型。

**主要 API**：
- `hub_value_create_int/float/bool/string/ptr` — 创建带类型和值的容器
- `hub_value_create_null()` — 创建空值
- `hub_value_type(v)` — 获取值类型
- `hub_value_get_int/float/bool/ptr(v)` — 按类型读取值
- `hub_value_to_int/float/bool(v)` — 类型转换
- `hub_value_equals(a, b)` — 比较两个值
- `hub_value_hash(v)` — 计算哈希
- `hub_value_copy(v)` — 深拷贝
- `hub_value_dispose(v)` — 释放资源

### 3. HubMeta — 元信息链表

键值对形式的元信息存储，基于链表实现，支持增删改查和遍历。

**主要 API**：
- `hub_meta_create(key, value)` — 创建元信息节点
- `hub_meta_set(head, m)` — 插入节点到链表头部
- `hub_meta_get(head, key)` — 按键查找值
- `hub_meta_has_key(head, key)` — 判断键是否存在
- `hub_meta_count(head)` — 节点计数
- `hub_meta_remove(head, key)` — 删除节点
- `hub_meta_foreach(head, callback, user_data)` — 遍历
- `hub_meta_update(head, key, value)` — 更新值
- `hub_meta_clear(head)` — 清空链表
- `hub_meta_keys(head, out_arr)` — 获取全部键列表
- `hub_meta_values(head, out_arr)` — 获取全部值列表

### 4. HubRef — 引用计数管理

基于 HubHeader 的引用计数机制，提供线程安全的增减操作和有效性校验。

**主要 API**：
- `hub_ref(p)` — 增加引用计数
- `hub_unref(p, free_fn)` — 减少引用计数，归零时调用释放回调
- `hub_ref_count(p)` — 查询当前计数
- `hub_ref_is_valid(p)` — 校验指针是否为有效 Hub
- `hub_ref_type(p)` / `hub_ref_size(p)` — 查询类型和大小
- `hub_ref_flags/set_flags/clear_flags` — 标志位操作
- `hub_ref_value(v)` / `hub_unref_value(v, free_fn)` — 值引用管理
- `hub_ref_compare(a, b)` — 比较两个引用的类型和大小是否相同

### 5. HubHandle — 句柄表

指针到 U32 句柄的映射表，支持快速存取和遍历。

**主要 API**：
- `hub_handle_table_create(cap)` — 创建句柄表
- `hub_handle_put(t, p)` — 存入指针，返回句柄
- `hub_handle_get(t, h)` — 按句柄取回指针
- `hub_handle_remove(t, h)` — 删除句柄
- `hub_handle_count/capacity/full/empty` — 状态查询
- `hub_handle_foreach(t, callback, user_data)` — 遍历
- `hub_handle_table_clear(t)` — 清空
- `hub_handle_table_free(t)` — 释放
- `hub_handle_table_shrink(t)` — 缩容

### 6. HubText — UTF-8 文本

UTF-8 文本的 Hub 表示，提供完整的字符串算法集。全部用 B 实现，仅依赖运行时基础原语。

**布局**：
```
header: HubHeader @ 0    # type = HUB_TEXT；size = 本值拥有的那块内容区字节数（含结尾 0）
bytes:  U32 @ 32         # 字节长度（不含结尾 0）
chars:  U32 @ 36         # 字符数（按 UTF-8 码点计）
data:   Ptr @ 40         # -> 内容区（bytes + 1 字节）；0 = 没有这段文本
```

内容区**不挂在结构体尾部**（`HUB_TEXT_SIZE = 48`）：`view` 值是按 sizeof 内联的量，`t as Ptr` 交出的
是内联槽而不是当初那块分配，挂在尾部的内容只要这个值经过一次 `return` 就读不到了 —— 旧实现在这一格
坏得**安静**（长度永远对，只有内容是栈上别人的字节），见 `bug.md §六十二`。与 `L2-structure/hub_path.bs`
同构同病，同一刀一起修。

**两个空态**：`data == 0` 是「没有这段文本」，`data` 指向只装结尾 0 的一字节是「一段空文本」；
`hub_text_eq` 对前者一律回 false（「没有」不与 `""` 相等），`slice`/`concat` **先分家后钳制**，
否则两个态会在钳制那一步并掉。

**主要 API**：
- 生命周期：`hub_text_create` / `hub_text_free(&t as Ptr)` —— free 收的是**地址**而不是值
- 只读操作：`hub_text_len` / `hub_text_count` / `hub_text_body` / `hub_text_eq`
- 文本操作：`hub_text_slice` / `hub_text_concat` / `hub_text_find` / `hub_text_replace`
- 字符串算法：`hub_text_split` / `hub_text_join` / `hub_text_reverse` / `hub_text_trim`
- 子串操作：`hub_text_count_sub` / `hub_text_find_all` / `hub_text_replace_all` / `hub_text_rfind`
- 字符统计：`hub_text_count_char`
- 大小写：`hub_text_upper` / `hub_text_lower`
- 格式化拼接：`hub_text_cat2` / `hub_text_cat_int` / `hub_text_cat_float` / `hub_text_cat_bool`
- 换行符：`hub_text_detect_eol` / `hub_text_to_crlf` / `hub_text_to_lf` / `hub_text_to_cr`
- 数值解析：`hub_text_parse_int` / `hub_text_parse_i64`
- 字符判断：`hub_text_isalpha` / `hub_text_isdigit` / `hub_text_isspace` / `hub_text_isalnum`
- 十六进制转换：`__hub_text_hexval`（内部辅助）/ `hub_text_hex_to_bin`

**门禁**：`tests/cases/hub_text.bs`（七案，L1-base 的第一张 —— 这一层此前从来没有门禁，而它坏得最安静）。
突变验证 8 靶在 `tests/mutate_icon_path.py`（`HT1`~`HT8`）；其中 `HT6` 第一遍是 MISSED：
门面函数 `hub_text_len`/`hub_text_count` 在卷里没有一处被问过 —— 审了字段不等于审了名字，
补案 2 的 223 与案 5 的 507 之后才有声音（`bug.md §六十二`）。

### 7. HubPtr — 指针操作封装

封装运行时裸指针函数为类型安全的 B 接口，是 L2 及以上层级操作内存的唯一入口。

**主要 API**：
- `ptr_add(p, offset)` — 指针偏移
- 有符号读取/写入：`ptr_read_i8/i16/i32/i64/ptr(p)` / `ptr_write_i8/i16/i32/i64/ptr(p, v)`
- 无符号读取/写入：`ptr_read_u8/u16/u32/u64(p)` / `ptr_write_u8/u16/u32/u64(p, v)`
- 布尔读取/写入：`ptr_read_bool(p)` / `ptr_write_bool(p, v)`
- `ptr_memcpy(dst, src, n)` — 内存拷贝
- `ptr_memmove(dst, src, n)` — 内存移动（支持重叠）
- `ptr_alloc(size)` — 内存分配
- `ptr_calloc(count, size)` — 内存分配并清零
- `ptr_free(p)` — 内存释放
- `ptr_memset(p, v, n)` — 内存填充
- 时间获取：`ptr_time_now()`

**没有回调调用**：遗留的 `ptr_call1` / `ptr_call_i32_ptr`（把裸 `Ptr` 当函数指针调）已全库清零、
禁止回流——回调的唯一形态见下一节 HubFn。

### 8. HubFn — 回调载体视图族

语言内**不存在 `Ptr → fn` 转换**（E1046），typed `fn` 字段只能作为视图字段存在。
本模块集中定义各签名形态的**载体视图**（无 HubHeader，不参与引用计数），
让全库以"传视图的值"的方式携带回调：

| 载体视图 | 槽位签名 | 典型使用者 |
|----------|----------|-----------|
| `HubReleaseFn` | `release: fn(Ptr) -> I32` | `hub_unref` 归零时的领域层释放器（返回释放后计数） |
| `HubDisposeFn` | `dispose: fn(Ptr) -> Void` | 容器销毁时回收载荷 |
| `HubCmpFn` | `compare: fn(Ptr, Ptr) -> I32` | 排序 / 二分 / 去重（返回 `<0 / 0 / >0`） |
| `HubEqFn` | `eq: fn(Ptr, Ptr) -> Bool` | 判等、集合成员 |
| `HubEachFn` | `each: fn(Ptr, Ptr) -> I32` | 容器遍历（返回非零 = 提前停止） |
| `HubHandleEachFn` | `each: fn(Ptr, U32, Ptr) -> I32` | 句柄表遍历（指针 + 句柄 + 用户数据） |
| `HubTreeEachFn` | `each: fn(I64, Ptr, Ptr) -> Void` | BST 中序遍历（按 key 升序） |

**约定三条**（模块头原文）：载体是**无头**（无 `HubHeader`）的纯函数槽打包，按值传递，
不参与引用计数与序列化，故**不占 `core.bs` 类型段位**；空回调以"字段为零"表达，
调用方先判 `ops.f != 0` 再调；缺省载体用零初始化 `let none: HubReleaseFn` 构造。

```
fn cmp_u64(a: Ptr, b: Ptr) -> I32:
    ...

fn main() -> I32:
    let o: HubCmpFn              # 零初始化 = 空回调
    o.compare = cmp_u64          # 逐字段赋值（也可 brace-init 全字段）
    slice_sort_quick(s, o)       # 接收方收的是载体视图的**值**
    return 0
```

- **注册表行的回调不走本模块**：`DocFormatOps.decode` 一类是视图内的直接 `fn` 字段，
  本模块装的是"没有注册表行可挂"的通用回调（排序、遍历、释放）。
- 回调一律返回 `Ptr` 或标量，**永不返回视图结构体**（`bug.md` §3.4）。
- 完整覆盖见门禁 `tests/cases/fn_ops_flow.bs`（三种 O(n log n) 排序与冒泡同序 + 中序求和 + 空回调）。

### 9. HubSlot — 裸对象槽位

体系里两类对象：**带视图的**（HubImage / HubSlice / HubCtx，字段名即接口）与
**只以 `Ptr` 面世的裸对象**（图层、句柄、IR 节点、协议私有 ctx）——后者所有权在外部表里，
不随视图拷贝漂移，也就没有可用字段名。本模块给它一条按名取值的通路与具名字段：

```
# 图层只以 Ptr 面世：偏移常量 HL_* 由公布它的 L4-domain/media/hub_layer.bs 定义
let opacity: U8 = hub_slot_read_u8(layer, HL_OPACITY)
hub_slot_write_i32(layer, HL_OFFSET_X, 120)
```

- 六个函数：`hub_slot_read_u8/i32/ptr` 与 `hub_slot_write_u8/i32/ptr`（写函数无返回值），
  偏移一律 `off: I32`（不是 `U64`——`ptr_add` 收 I32），实现就是 `ptr_add` + 对应宽度的
  `ptr_read_*`/`ptr_write_*`，**零额外状态**。
- **偏移常量由公布该对象的模块定义**（现存唯一一组是 `L4-domain/media/hub_layer.bs` 的 `HL_*`），并与自家 view 逐字段对齐——
  常量与布局同模块，检查一处即可（`hub.md` §2.4）。本模块**不**定义任何偏移常量。
- 有 view 却绕道 slot 取字段 = 双份真相，评审直接拒。

## 使用示例

### 创建一个带引用计数的 Hub 结构

```
import "core.bs"
import "L1-base/hub_header.bs"
import "L1-base/hub_ref.bs"

fn main() -> I32:
    # 分配内存并初始化头部
    let p: Ptr = hub_alloc(128 as U64)
    hub_memset(p, 0 as I32, 128 as U64)
    
    # 增加引用
    let r: Ptr = hub_ref(p)
    hub_print_int(hub_ref_count(p) as I32)  # 输出: 1
    
    # 校验有效性
    hub_print_int(hub_ref_is_valid(p) as I32)  # 输出: 0 (未初始化头部)
    return 0
```

### 使用 HubValue 存储和读取不同类型

```
import "core.bs"
import "L1-base/hub_header.bs"
import "L1-base/hub_value.bs"

fn main() -> I32:
    let v: HubValue = hub_value_create_int(42 as I64)
    hub_print_int(hub_value_type(v) as I32)     # 输出: 1 (HUB_V_INT)
    hub_print_int(hub_value_get_int(v) as I32)  # 输出: 42
    return 0
```

### 使用 HubPtr 封装操作内存（L2 层推荐方式）

```
import "core.bs"
import "L1-base/hub_ptr.bs"

fn main() -> I32:
    let p: Ptr = ptr_calloc(4 as U64, 8 as U64)  # 分配 4×8 字节并清零
    ptr_write_i64(ptr_add(p, 0), 100 as I64)      # 写入第一个元素
    ptr_write_i64(ptr_add(p, 8), 200 as I64)      # 写入第二个元素
    hub_print_int(ptr_read_i64(ptr_add(p, 0)) as I32)  # 输出: 100
    ptr_free(p)
    return 0
```

## 注意事项

1. **分层边界**：L1 是唯一允许直接调用运行时 `hub_ptr_*`、`hub_mem*`、`hub_alloc` 等函数的层级。L2 及以上必须通过 `hub_ptr.bs` 的 `ptr_*` 系列函数操作内存。

2. **头部规范**：所有 Hub 结构体必须以 `HubHeader` 作为第一个字段（偏移 0），类型常量在 `core.bs` 中定义，新增类型需同步更新 `hub_type_is_valid` 校验函数。

3. **引用计数**：通过 `hub_ref`/`hub_unref` 管理生命周期，`hub_unref` 归零时会调用传入的释放回调。注意回调签名必须与 `Ptr32` 兼容。

4. **内存管理**：L1 层函数内部通过 `hub_alloc`/`hub_calloc` 分配的内存，调用方负责通过 `hub_free` 或引用计数机制释放。

5. **类型安全**：所有跨类型转换必须使用 `as` 显式转换，遵循三零定律（零隐式、零冗余、零歧义）。

6. **扩展新模块**：新增 L1 模块应遵循：依赖最小化（优先仅依赖 `core.bs`）、头部统一（使用 `HubHeader`）、API 命名一致（`hub_<模块名>_<动作>`）。
