# L2 结构层

> 最新逐模块读数见 [`docs/hub_audit_modules.md`](../docs/hub_audit_modules.md)（自动生成）。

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
| **HubIr** | `hub_ir.bs` | 79 | 1186 | **统一内部表示（本层的通货）**：不可变句柄树 + arena + append-only 编辑日志 + 规范化序列化 |
| HubSlice | `hub_slice.bs` | 32 | 540 | 动态切片：追加/插入/删除/排序/查找/去重/翻转/填充/堆排序 |
| HubPath | `hub_path.bs` | 21 | 452 | 路径操作：解析/拼接/规范化/跨平台转换 |
| **HubFlatbuf** | `hub_flatbuf.bs` | 23 | 256 | FlatBuffers 只读层：vtable / soffset / uoffset / vector，**struct 向量元素是内联的**（`fb_vector_struct`，不可再逐个解引用）；对照 flatbuffers 25.12.19 官方参考实现逐项验证（bug.md §148），门禁 `flatbuf` 60 格 |
| **HubEbml** | `hub_ebml.bs` | 11 | 239 | EBML 只读原语：vint 长度、元素 ID（保 marker）/ 大小（去 marker，全 1 = 未知大小）、元素头、`[start,end)` 子元素扫描、大端整数/IEEE 浮点/定长字符串比较。**不含任何 Matroska 语义**（那在 L4 `codec/video/mkv.bs`）；门禁 `mkv` 299 格 |
| HubMap | `hub_map.bs` | 20 | 323 | 哈希映射：开放寻址+线性探测，支持迭代器、批量键/值。**键是字符串指针**（哈希与比较都要解引用），整数不可当键传 |
| HubIntMap | `hub_intmap.bs` | 18 | 282 | 整数键映射：I32 键 / I64 载荷，开放寻址 + 墓碑，载荷 0 由 `found` 出参与未命中区分 |
| HubList | `hub_list.bs` | 23 | 290 | 双向链表：头尾插入/删除/遍历/查找/排序/翻转 |
| HubTree | `hub_tree.bs` | 15 | 205 | 二叉搜索树：插入/查找/删除/中序遍历/极值 |
| HubArray | `hub_array.bs` | 16 | 177 | 动态数组：基于 HubValue 的类型安全数组，支持弹出 |
| **HubFmt** | `hub_fmt.bs` | 11 | 243 | 数字/文本格式化（**双遍式**：先测量后写入）：定容缓冲写整数/十六进制/字符串/JSON 转义 + HubBuffer 自动增长追加。编译前端的输出底座——语言内无 variadic printf |
| HubTable | `hub_table.bs` | 15 | 163 | 表格：列定义+行数据存储 |
| HubHeap | `hub_heap.bs` | 11 | 111 | 二叉最小堆：优先队列，push/pop 均为 O(log n) |
| HubDeque | `hub_deque.bs` | 12 | 101 | 双端队列：环形缓冲，头尾 O(1) 进出 |
| HubBuffer | `hub_buffer.bs` | 8 | 105 | 字节缓冲区：累积写入/顺序读取/重置/查看 |
| HubSet | `hub_set.bs` | 14 | 113 | 集合：基于 HubMap 的去重容器，支持交/并/差/子集运算 |
| HubStack | `hub_stack.bs` | 8 | 68 | 栈：基于 HubSlice 的 LIFO 容器 |

**总计：17 个模块，338 个函数（含模块内私有），4862 行代码**（2026-12-19 实测；上一读数 16 / 326 / 4615，差额含本轮的 `hub_ebml.bs` 11 函数 / 239 行）

> ★**2026-11-01 重算（本表此前 6 行的后两列已滞后，且 `hub_flatbuf.bs` 整支不在表里）**：
> 复算命令是 `wc -l L2-structure/*.bs` 与逐文件 `grep -c '^fn '`，口径与 README 顶部
> 「L2 **4,615**（16）」那行**对得上**。★**2026-12-14 再复核**：`hub_ir`（59/774 → 79/1186）、
> `hub_path`（17/344 → 21/452）、`hub_slice`（32/536 → 540）三行又滞后了，总计 302/4091 → 326/4615；
> 同一族的教训重复出现：**一张自己写着『改代码就改这张表』的表，恰恰是最后被改的那一处**。

> 后两列随代码走，改函数就改这张表——它是本层的对账口径，不是注释。

## 依赖关系

```
L1-base (hub_header.bs, hub_ptr.bs, hub_value.bs)
  │
  ├── hub_ir.bs ★ 本层通货
  │   (统一内部表示：IrNode arena + U64 句柄 + 编辑日志 + 规范化序列化)
  │   (不依赖本层任何其他模块——上层的三张表都往这棵树上接)
  │
  ├── hub_slice.bs ─────────────────────────────────────────┐
  │   (动态切片，排序/查找/去重/翻转)                        │
  │                                                          │
  ├── hub_buffer.bs ─── hub_fmt.bs                           │
  │   (字节缓冲区)       (双遍式格式化，追加写原语)           │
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
header: HubHeader @ 0    # type = HUB_PATH；size = 本值拥有的那块内容区字节数（含结尾 0）
bytes:  U32 @ 32         # 路径字节长度（不含结尾 0）
is_abs: U8 @ 36          # 是否绝对路径：1=以 / 开头
data:   Ptr @ 40         # -> 内容区（bytes + 1 字节）；0 = 没有这条路径
```

内容区不挂在尾部（`HUB_PATH_SIZE = 48`）：`view` 值按 sizeof 内联，`p as Ptr` 交出的是内联槽，
挂在尾部的内容经过一次 `return` 就读不到；`hub_path_free` 因此收**地址**（`&hp as Ptr`）。
`data == 0`（没有路径）与 `bytes == 0`（一条空路径 → `.`）是两个态，`hub_path_join`/`slice` 先分家后钳制。

**主要 API**：
- 生命周期：`hub_path_create` / `hub_path_free(&hp as Ptr)`
- 解析：`hub_path_scan` / `hub_path_dir` / `hub_path_name` / `hub_path_ext` / `hub_path_body`
- 操作：`hub_path_join` / `hub_path_resolve` / `hub_path_normalize` / `hub_path_slice_bytes`
  —— **折叠语义只在 `hub_path_normalize` 里解一次**；`hub_path_resolve` 是它的一道门
  （`create` → `normalize` → `strdup`），不再自带第二条扫描。旧那份 32 行扫描与 `normalize`
  **15 行走下来 11 行两个答案**（`/a/../b`→`/a/b`、`a//b` 整条不折叠、传 `0` 交回 `/`），
  对照表与判词在 `bug.md §六十二`；门禁 `tests/cases/hub_path.bs` 案 5 一行印两列
  （`输入 -> normalize | resolve`）就是为了让「两条门不许有第二个答案」这一格可判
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

### 13. HubIr — 统一内部表示（本层的通货）

整个体系只有一棵语法/语义树：L4 的所有编解码器、L5 的三条管道、L6 的 agent 动词，
操作的都是本模块的节点。它提供三件事——**不可变句柄树**、**append-only 编辑日志**、
**规范化序列化**——三者合起来才是"确定性契约"能被逐字节门禁判定的原因。

**三个 Hub 类型**：`HUB_IR_NODE = 22` / `HUB_IR_ARENA = 23` / `HUB_IR_MODEL = 24`。
（26～49 为节点代数预留；`hub.md` 第八章。）

**节点（`IrNode`，`IR_NODE_SIZE = 64`）**：

```
header: HubHeader @ 0     # type = HUB_IR_NODE
kind:   U8  @ 32          # IR_KIND_*（下表十种）
state:  U8  @ 33          # 0=free 1=live
tag:    U16 @ 34          # 域子类型，由上层注册（如 L4 文档块种类）
gen:    U32 @ 36          # 世代号 —— 句柄校验，防 ABA
union @ 40:               # 同址四选一（规范 §7.6）
    as_int:   I64         # INT/BOOL 载荷；free 态复用为空闲链 next
    as_float: F64         # FLOAT 载荷
    as_text:  Ptr         # TEXT/RAW 载荷（SAL 字符串）
    as_first: U32         # SEQ/MAP/DOC/PAIR 首子下标
len:    U32 @ 48          # TEXT/RAW 字节长；复合节点子代数
next:   U32 @ 52          # 父链中的下一兄弟（0=尾）
parent: U32 @ 56          # 父节点下标（0=未挂载）
```

| kind | 值 | 含义 | kind | 值 | 含义 |
|------|----|------|------|----|------|
| NULL | 0 | 空 | DOC | 7 | 有序块链（块语义看 `tag`） |
| TEXT | 1 | 借用字符串 | RAW | 8 | 原文兜底（无损保留未知构造） |
| INT | 2 | 整数 | PAIR | 9 | 键值对（first=键，键.next=值） |
| FLOAT | 3 | 浮点 | | | |
| BOOL | 4 | 布尔 | 信封 | | `HubIrModel{arena, root}`，`header.type = 24` 自判别 |
| SEQ | 5 | 有序序列 | MAP | 6 | 映射（**子须为 PAIR**；序列化按键字典序） |

**句柄即身份**：节点句柄是 `U64 = (idx:U32 << 32) | gen:U32`，`ir_h_idx` / `ir_h_gen` /
`ir_mk_handle` 三个函数编解码它。`ir_free` 只把槽位挂进空闲链（借用 `as_first` 当 next，
且**有父或有子即拒绝**），下一次从空闲链取出该槽位时世代号才 `+1` ——
所以旧句柄再也 `ir_get` 不到东西，**不可能拿到"看起来还在、其实已换人"的节点**（ABA）。

**主要 API**（按文件内编号章节分组）：

- arena 与句柄：`ir_arena_create(cap)` / `ir_arena_free(a)` / `ir_get(a, h)`
- 建点：`ir_null` / `ir_bool` / `ir_int` / `ir_float` / `ir_text` / `ir_raw` / `ir_raw_bytes` / `ir_seq` / `ir_map` / `ir_doc` / `ir_doc_tagged` / `ir_pair`；泛型入口 `ir_new(a, kind)` / `ir_new_tag(a, kind, tag)`；`ir_free(a, h)`
- 类型化读取：`ir_kind` / `ir_tag` / `ir_child_count` / `ir_len_of` / `ir_text_of` / `ir_int_of` / `ir_float_of` / `ir_bool_of`
- 树结构：`ir_child_at` / `ir_parent` / `ir_map_find(a, h, key)`（线性扫 PAIR 子链取句柄）
- **写（全部自动记日志）**：`ir_append_child` / `ir_insert_child` / `ir_remove_child` / `ir_set_text` / `ir_set_int` / `ir_set_float` / `ir_set_tag` / `ir_set_root` / `ir_get_root`
- 编辑日志：`ir_edit_count(a)` / `ir_edit_at(a, i)` → `IrEdit`（24 字节无头视图，`op ∈ IR_OP_*` 七种）
- 模型信封：`ir_model_create(a)` / `ir_model_arena(m)` / `ir_model_root(m)` / `ir_model_free(m)`
- 序列化：`ir_serialize(a, root, out_len)`（逐字节确定）/ `ir_serialize_eq(a, h1, h2)`

**三条契约**（下游全部依赖它们，改动前先想清楚门禁会红在哪）：

1. **写记于树**：任何 `ir_set_*` / `*_child` 都自动进 `log`，日志 append-only ⇒ 可回放审计；上层动词（如 `agent_edit`）只做守卫与返回语义包装，不另记一份。
2. **确定性**：MAP 子链序列化时按键字典序、其余子链保序 ⇒ 相同输入树 + 相同注册表状态 ⇒ 相同输出字节。`doc_convert_matrix` / `render_pipe_flow` 两条门禁即以此断言逐字节恒等。
3. **退化不崩溃**：编码器自检根节点 `kind`，形状不符输出空切片——树是通货，"形状不对"是数据问题，不是错误路径的例外。

### 14. HubFmt — 数字/文本格式化（双遍式）

语言里没有 variadic `printf`，所以一切格式化都是**先测量后写入**的两遍：

```
第一遍  fmt_int_len(v)              → 需要几字节
第二遍  fmt_write_int(dst, cap, v)  → 定容写入，返回实际字节数
```

**主要 API**：

- 定容写入（调用方持有缓冲，越界不可能）：`fmt_int_len` / `fmt_write_int` / `fmt_write_hex` / `fmt_write_str` / `fmt_write_json_str`（JSON 字符串转义）
- 自动增长追加（`HubBuffer` 上）：`fmt_buf_putc` / `fmt_buf_puts` / `fmt_buf_puti` / `fmt_buf_put_json`

编译前端（词法 token 表、AST JSON 导出）与 L3/L5 的诊断输出都以此为底座；
`fmt_*` 只做字节变换，**不分配 Hub 对象**，所以 L1 以上任何层都能直接用。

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

### IR 建树 → 查询 → 编辑 → 规范序列化

```
import "core.bs"
import "L1-base/hub_ptr.bs"
import "L2-structure/hub_ir.bs"

fn main() -> I32:
    let a: Ptr = ir_arena_create(64)
    let m: U64 = ir_map(a)                                  # 键值族格式的通用形状：根 = MAP
    ir_set_root(a, m)
    ir_append_child(a, m, ir_pair(a, "ver" as Ptr, ir_int(a, 2 as I64)))
    ir_append_child(a, m, ir_pair(a, "name" as Ptr, ir_text(a, "ByteStream" as Ptr)))

    let vh: U64 = ir_map_find(a, m, "ver" as Ptr)           # 查询：线性扫 PAIR 子链取句柄
    when vh == 0:
        return 1
    ir_set_int(a, vh, 3 as I64)                             # 写 = 自动进编辑日志
    when ir_edit_count(a) != 3:                             # 两次 append + 一次 set
        return 2
    when ir_int_of(a, ir_map_find(a, m, "ver" as Ptr)) != 3:
        return 3

    let n: U32 = 0
    let buf: Ptr = ir_serialize(a, m, &n as Ptr)            # 规范化：MAP 按键字典序
    return 0
```

完整契约（含世代防 ABA、摘除/挂载守卫、不同插入序 → 逐字节相等）见门禁用例
`tests/cases/hub_ir_flow.bs` + `tests/expected/hub_ir_flow.out`。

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
