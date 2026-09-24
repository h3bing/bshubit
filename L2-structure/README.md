# L2 结构层

## 定位

L2 是 ByteStream 项目的数据结构层，提供所有上层模块共用的通用数据结构和算法。本层基于 L1 层的基础能力（HubHeader、HubPtr、HubValue 等）构建，禁止直接调用运行时裸指针函数，所有内存操作统一通过 `L1-base/hub_ptr.bs` 的 `ptr_*` 系列函数完成。

**核心原则**：
- 所有结构体以 `HubHeader @ 0` 作为第一个字段，符合 Hub 规范
- 字段使用确定性布局（固定大小、显式偏移），遵循三零定律
- 禁止直接调用 `hub_ptr_*`、`hub_mem*`、`hub_alloc` 等运行时函数
- 内部节点结构（如 HubListNode、HubTreeNode）可不带 HubHeader，生命周期由所属容器管理

## 模块清单

| 模块 | 文件 | 函数数 | 行数 | 职责 |
|------|------|--------|------|------|
| HubSlice | `hub_slice.bs` | 31 | 517 | 动态切片：追加/插入/删除/排序/查找/去重/翻转/填充/堆排序 |
| HubPath | `hub_path.bs` | 17 | 333 | 路径操作：解析/拼接/规范化/跨平台转换 |
| HubMap | `hub_map.bs` | 18 | 239 | 哈希映射：开放寻址+线性探测，支持迭代器、批量键/值。**键是字符串指针**（哈希与比较都要解引用），整数不可当键传 |
| HubIntMap | `hub_intmap.bs` | 18 | 285 | 整数键映射：I32 键 / I64 载荷，开放寻址 + 墓碑，载荷 0 由 `found` 出参与未命中区分 |
| HubList | `hub_list.bs` | 22 | 268 | 双向链表：头尾插入/删除/遍历/查找/排序/翻转 |
| HubTree | `hub_tree.bs` | 15 | 195 | 二叉搜索树：插入/查找/删除/中序遍历/极值 |
| HubArray | `hub_array.bs` | 16 | 177 | 动态数组：基于 HubValue 的类型安全数组，支持弹出 |
| HubTable | `hub_table.bs` | 14 | 156 | 表格：列定义+行数据存储 |
| HubHeap | `hub_heap.bs` | 11 | 111 | 二叉最小堆：优先队列，push/pop 均为 O(log n) |
| HubDeque | `hub_deque.bs` | 12 | 101 | 双端队列：环形缓冲，头尾 O(1) 进出 |
| HubBuffer | `hub_buffer.bs` | 8 | 105 | 字节缓冲区：累积写入/顺序读取/重置/查看 |
| HubSet | `hub_set.bs` | 14 | 113 | 集合：基于 HubMap 的去重容器，支持交/并/差/子集运算 |
| HubStack | `hub_stack.bs` | 8 | 68 | 栈：基于 HubSlice 的 LIFO 容器 |

**总计：12 个模块，186 个函数，2383 行代码**

## 依赖关系

```
L1-base (hub_header.bs, hub_ptr.bs, hub_value.bs)
  │
  ├── hub_slice.bs ─────────────────────────────────────────┐
  │   (动态切片，排序/查找/去重/翻转)                        │
  │                                                          │
  ├── hub_list.bs                                            │
  │   (双向链表)                                             │
  │                                                          │
  ├── hub_map.bs ─── hub_set.bs                              │
  │   (哈希映射)       (集合，内嵌 HubMap)                    │
  │                                                          │
  ├── hub_tree.bs                                            │
  │   (二叉搜索树)                                           │
  │                                                          │
  ├── hub_heap.bs                                            │
  │   (二叉最小堆)                                           │
  │                                                          │
  ├── hub_deque.bs                                           │
  │   (双端队列)                                             │
  │                                                          │
  ├── hub_buffer.bs                                          │
  │   (字节缓冲区)                                           │
  │                                                          │
  ├── hub_path.bs                                            │
  │   (路径操作)                                             │
  │                                                          │
  ├── hub_array.bs                                           │
  │   (动态数组，依赖 HubValue)                               │
  │                                                          │
  ├── hub_slice.bs ─── hub_stack.bs                          │
  │                     (栈，内嵌 HubSlice)                   │
  │                                                          │
  └── hub_slice.bs ─── hub_table.bs                          │
                        (表格，列存储基于 HubSlice)           │
```

## 各模块说明

### 1. HubSlice — 动态切片

所有动态数据的统一表示，是数组/缓冲区/字符串的基础。元素为 8 字节载荷指针，支持完整的排序、查找、去重、翻转等算法。

**布局**：
```
header:    HubHeader @ 0    # type = HUB_SLICE
data:      Ptr @ 32         # 数据存储区
len:       U32 @ 40         # 当前元素数
cap:       U32 @ 44         # 容量
elem_size: U8  @ 48         # 单元素字节数
elem_type: U8  @ 49         # 元素 Hub 类型
```

**主要 API**：
- 生命周期：`slice_create` / `slice_free` / `slice_copy` / `slice_clear`
- 元素操作：`slice_get` / `slice_push` / `slice_pop` / `slice_insert` / `slice_remove`
- 排序算法：`slice_sort_bubble` / `slice_sort_insertion` / `slice_sort_quick` / `slice_sort_merge` / `slice_sort_heap`
- 查找算法：`slice_binary_search` / `slice_linear_search` / `slice_search`
- 工具算法：`slice_reverse` / `slice_unique` / `slice_min_index` / `slice_max_index` / `slice_swap` / `slice_fill`
- 前缀匹配：`slice_startswith` / `slice_endswith`

### 2. HubPath — 路径操作

跨平台路径解析和操作，支持 Unix/Windows 分隔符转换。

**布局**：
```
header: HubHeader @ 0    # type = HUB_PATH
bytes:  U32 @ 32         # 路径字节长度
chars:  U32 @ 36         # 字符数
# 内容区 @ 40
```

**主要 API**：
- 生命周期：`hub_path_create` / `hub_path_free`
- 解析：`hub_path_scan` / `hub_path_dir` / `hub_path_name` / `hub_path_ext` / `hub_path_body`
- 操作：`hub_path_join` / `hub_path_resolve` / `hub_path_normalize` / `hub_path_slice_bytes`
- 跨平台：`hub_path_to_unix` / `hub_path_to_win` / `hub_path_normalize_sep`
- 系统：`hub_path_cwd` / `hub_path_chdir` / `hub_path_abs`

### 3. HubMap — 哈希映射

字符串键到 I64 值的哈希映射，开放寻址 + 线性探测，支持自动扩容和迭代器。

**布局**：
```
header:  HubHeader @ 0    # type = HUB_MAP
entries: Ptr @ 32         # 槽位数组
cap:     U32 @ 40         # 槽位总数
used:    U32 @ 44         # 存活键值对数
```

**主要 API**：
- 生命周期：`hub_map_create` / `hub_map_free`
- 核心操作：`hub_map_set_int` / `hub_map_set_string` / `hub_map_get` / `hub_map_del` / `hub_map_size`
- 迭代器：`hub_map_iter_first` / `hub_map_iter_next` / `hub_map_iter_key` / `hub_map_iter_value` / `hub_map_iter_vtype`
- 批量：`hub_map_keys` / `hub_map_values`
- 内部：`hub_map_hash` / `hub_map_probe` / `hub_map_put` / `hub_map_rebuild`

### 4. HubList — 双向链表

通用双向链表，节点含 data 载荷指针与前驱/后继指针。

**布局**：
```
# 节点 (HubListNode, 24 字节)
prev: Ptr @ 0             # 前驱节点
next: Ptr @ 8             # 后继节点
data: Ptr @ 16            # 载荷数据

# 链表 (HubList, 56 字节)
header: HubHeader @ 0     # type = HUB_LIST
head:   Ptr @ 32          # 头节点
tail:   Ptr @ 40          # 尾节点
count:  U32 @ 48          # 节点数
```

**主要 API**：
- 生命周期：`hub_list_create` / `hub_list_free`
- 插入：`hub_list_push_back` / `hub_list_push_front` / `hub_list_insert_after`
- 删除：`hub_list_remove` / `hub_list_pop_front` / `hub_list_pop_back`
- 遍历：`hub_list_head` / `hub_list_tail` / `hub_list_next` / `hub_list_prev` / `hub_list_foreach`
- 查找：`hub_list_find` / `hub_list_data`
- 算法：`hub_list_sort` / `hub_list_reverse`
- 状态：`hub_list_count` / `hub_list_empty`

### 5. HubTree — 二叉搜索树

按键（I64）有序存储的二叉搜索树，支持插入/查找/删除/中序遍历。

**布局**：
```
# 节点 (HubTreeNode, 32 字节)
key:   I64 @ 0            # 排序键
data:  Ptr @ 8            # 载荷数据
left:  Ptr @ 16           # 左子树
right: Ptr @ 24           # 右子树

# 树 (HubTree, 48 字节)
header: HubHeader @ 0     # type = HUB_TREE
root:   Ptr @ 32          # 根节点
count:  I32 @ 40          # 节点数
```

**主要 API**：
- 生命周期：`hub_tree_create` / `hub_tree_free`
- 核心操作：`hub_tree_insert` / `hub_tree_find` / `hub_tree_delete`
- 遍历：`hub_tree_foreach` / `hub_tree_min_key`
- 极值：`hub_tree_min` / `hub_tree_max`
- 状态：`hub_tree_count`

### 6. HubArray — 动态数组

基于 HubValue 的类型安全动态数组，支持多种类型的值存取。

**布局**：
```
header: HubHeader @ 0     # type = HUB_ARRAY
items:  Ptr @ 32          # HubValue 槽位数组
len:    U32 @ 40          # 当前元素数
cap:    U32 @ 44          # 容量
```

**主要 API**：
- 生命周期：`hub_array_create` / `hub_array_free` / `hub_array_clear`
- 追加：`hub_array_push_int` / `hub_array_push_float` / `hub_array_push_string` / `hub_array_push_value`
- 读取：`hub_array_get_int` / `hub_array_get_float` / `hub_array_get_ptr` / `hub_array_type_at`
- 修改：`hub_array_set` / `hub_array_remove` / `hub_array_pop`
- 状态：`hub_array_len` / `hub_array_grow`

### 7. HubTable — 表格

列定义 + 行数据存储的表格结构，列存储基于 HubSlice。

**布局**：
```
header: HubHeader @ 0     # type = HUB_TABLE
columns: Ptr @ 32         # 列定义数组
rows:    Ptr @ 40         # 行数据（HubSlice 数组）
col_n:   U32 @ 48         # 列数
row_n:   U32 @ 52         # 行数
```

**主要 API**：
- 生命周期：`hub_table_create` / `hub_table_free`
- 列操作：`hub_table_add_col` / `hub_table_col_count` / `hub_table_col_name` / `hub_table_col_type`
- 行操作：`hub_table_add_row` / `hub_table_row_count` / `hub_table_grow_rows`
- 单元格：`hub_table_cell` / `hub_table_set_int` / `hub_table_set_string` / `hub_table_get_int` / `hub_table_get_string`

### 8. HubHeap — 二叉最小堆

基于数组实现的优先队列，push/pop 均为 O(log n)。

**布局**：
```
header: HubHeader @ 0     # type = HUB_HEAP
buf:    Ptr @ 32          # 堆数组
count:  I32 @ 40          # 当前元素数
cap:    I32 @ 44          # 容量
```

**主要 API**：
- 生命周期：`heap_create` / `heap_free`
- 核心操作：`heap_push` / `heap_pop` / `heap_peek`
- 状态：`heap_count` / `heap_empty`
- 内部：`heap_sift_up` / `heap_sift_down` / `heap_swap` / `heap_prio`

### 9. HubDeque — 双端队列

基于环形缓冲实现，头尾均可 O(1) 进出。

**布局**：
```
header: HubHeader @ 0     # type = HUB_DEQUE
buf:    Ptr @ 32          # 环形缓冲区
cap:    I32 @ 40          # 容量
head:   I32 @ 44          # 头下标
count:  I32 @ 48          # 当前元素数
```

**主要 API**：
- 生命周期：`deque_create` / `deque_free`
- 入队：`deque_push_back` / `deque_push_front`
- 出队：`deque_pop_back` / `deque_pop_front`
- 查看：`deque_peek_back` / `deque_peek_front`
- 状态：`deque_count` / `deque_empty`

### 10. HubBuffer — 字节缓冲区

累积写入、顺序读取的字节缓冲区，支持自动扩容。

**布局**：
```
header: HubHeader @ 0     # type = HUB_BUFFER
data:   Ptr @ 32          # 字节存储区
len:    U32 @ 40          # 已写入字节数
cap:    U32 @ 44          # 容量
pos:    U32 @ 48          # 读指针位置
```

**主要 API**：
- 生命周期：`buffer_create` / `buffer_free`
- 写入：`buffer_write` / `buffer_ensure`
- 读取：`buffer_read` / `buffer_readable` / `buffer_peek`
- 重置：`buffer_reset`

### 11. HubSet — 集合

基于 HubMap 的去重容器，键为字符串、自动去重。

**布局**：
```
header: HubHeader @ 0     # type = HUB_SET
map:    HubMap @ 32       # 内嵌哈希映射
```

**主要 API**：
- 生命周期：`hub_set_create` / `hub_set_free`
- 核心操作：`hub_set_add` / `hub_set_del` / `hub_set_has`
- 集合运算：`hub_set_subset` / `hub_set_union` / `hub_set_intersect` / `hub_set_diff`
- 迭代器：`hub_set_iter_first` / `hub_set_iter_next` / `hub_set_iter_key`
- 状态：`hub_set_count` / `hub_set_empty`

### 12. HubStack — 栈

基于 HubSlice 的 LIFO 容器，元素为 8 字节载荷指针。

**布局**：
```
header: HubHeader @ 0     # type = HUB_STACK
slice:  HubSlice @ 32     # 内嵌切片
```

**主要 API**：
- 生命周期：`hub_stack_create` / `hub_stack_free`
- 核心操作：`hub_stack_push` / `hub_stack_pop` / `hub_stack_peek`
- 状态：`hub_stack_count` / `hub_stack_empty` / `hub_stack_clear`

## 使用示例

### 切片排序与查找

```
import "core.bs"
import "L1-base/hub_header.bs"
import "L1-base/hub_ptr.bs"
import "L2-structure/hub_slice.bs"

fn cmp_i32(a: Ptr, b: Ptr) -> I32:
    return (a as I32) - (b as I32)

fn main() -> I32:
    let mut sl: HubSlice = slice_create(8, 8)
    slice_push(sl, 5 as Ptr)
    slice_push(sl, 3 as Ptr)
    slice_push(sl, 4 as Ptr)
    slice_sort_quick(sl, cmp_i32 as Ptr)
    hub_print_int(slice_binary_search(sl, 4 as Ptr, cmp_i32 as Ptr))
    return 0
```

### 哈希映射存取

```
import "core.bs"
import "L1-base/hub_header.bs"
import "L1-base/hub_ptr.bs"
import "L2-structure/hub_map.bs"

fn main() -> I32:
    let mut m: HubMap = hub_map_create(8)
    hub_map_set_int(m, "key1", 42 as I64)
    hub_print_int(hub_map_get(m, "key1", 0 as Ptr) as I32)  # 输出: 42
    return 0
```

### 文本分割与拼接

```
import "core.bs"
import "L1-base/hub_header.bs"
import "L1-base/hub_ptr.bs"
import "L1-base/hub_text.bs"

fn main() -> I32:
    let arr: Ptr = ptr_alloc(3 * 8)
    let cnt: I32 = hub_text_split("a,b,c", 44 as U8, arr, 0)
    hub_print_int(cnt)  # 输出: 3
    let joined: string = hub_text_join(arr, cnt, "-")
    hub_print_int(hub_strlen(joined))  # 输出: 5 ("a-b-c")
    return 0
```

## 已识别缺口（已全部补齐 ✅）

以下功能已在当前版本中实现：

| 状态 | 模块 | 函数 | 说明 |
|------|------|------|------|
| ✅ | hub_list | `hub_list_sort` | 链表归并排序，O(n log n) |
| ✅ | hub_list | `hub_list_reverse` | 链表原地翻转，O(n) |
| ✅ | hub_set | `hub_set_intersect` | 交集运算 |
| ✅ | hub_set | `hub_set_diff` | 差集运算 |
| ✅ | hub_map | `hub_map_keys` / `hub_map_values` | 批量获取键/值列表 |
| ✅ | hub_tree | `hub_tree_min` / `hub_tree_max` | 公开的极值接口 |
| ✅ | hub_buffer | `buffer_peek` | 不移动读指针的查看 |
| ✅ | hub_array | `hub_array_pop` | 弹出尾部元素 |
| ✅ | hub_slice | `slice_fill` | 批量填充 |
| ✅ | hub_slice | `slice_sort_heap` | 堆排序，O(n log n) |

## 注意事项

1. **分层边界**：L2 层禁止直接调用 `hub_ptr_*`、`hub_mem*`、`hub_alloc` 等运行时函数，所有内存操作必须通过 `L1-base/hub_ptr.bs` 的 `ptr_*` 系列函数完成。

2. **头部规范**：所有主结构体必须以 `HubHeader @ 0` 作为第一个字段，类型常量在 `core.bs` 中定义。内部节点结构（如 HubListNode、HubTreeNode）可不带 HubHeader。

3. **确定性布局**：所有字段必须标注固定偏移（`@ 0`、`@ 32` 等），禁止依赖编译器自动排列。

4. **类型安全**：所有跨类型转换必须使用 `as` 显式转换，遵循三零定律。

5. **内存管理**：载荷数据由调用方通过 `free_fn` 回调管理，传 0 则不释放。容器本身的内存由各模块的 `_free` 函数负责。

6. **命名规范**：
   - 模块内函数：`<模块名>_<动作>`（如 `hub_list_push_back`）
   - 内部函数：`<模块名>_<动作>` 或简短私有名（如 `tree_min`、`heap_swap`）
   - 回调签名：`fn callback(data: Ptr, user_data: Ptr) -> I32`

7. **扩展新模块**：新增 L2 模块应遵循：
   - 依赖最小化（优先仅依赖 `core.bs` + `L1-base/hub_header.bs` + `L1-base/hub_ptr.bs`）
   - 头部统一（使用 `HubHeader`）
   - 文件头注释完整（@title/@layer/@category/@description/@related/@ai_keywords/@usage/@complexity）
