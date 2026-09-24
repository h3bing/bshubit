# L1 基础层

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
| HubText | `hub_text.bs` | 38 | UTF-8 文本：创建/切片/拼接/查找/替换/分割/大小写/换行符/数值解析/字符判断/十六进制转换 |
| HubPtr | `hub_ptr.bs` | 30 | 指针操作封装：偏移、多宽度读写、内存分配/拷贝/释放/填充、回调调用、时间获取 |

**总计：7 个模块，134 个函数，1788 行代码**

## 依赖关系

```
core.bs (类型常量、校验函数)
  └── hub_header.bs (统一头部)
        ├── hub_value.bs (类型擦除容器)
        ├── hub_meta.bs (元信息链表)
        ├── hub_ref.bs (引用计数)
        └── hub_handle.bs (句柄表)
  └── hub_ptr.bs (指针操作封装，仅依赖 core.bs)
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
header: HubHeader @ 0    # type = HUB_TEXT
bytes:  U32 @ 32         # 字节长度
chars:  U32 @ 36         # 字符数
# 内容区 @ 40
```

**主要 API**：
- 生命周期：`hub_text_create` / `hub_text_free`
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
- 回调调用：`ptr_call1(fn, arg)` / `ptr_call_i32_ptr(fn, arg)`
- 时间获取：`ptr_time_now()`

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
