# L3 交互层

## 定位

L3 是 ByteStream 项目的交互层，提供模块间通信和系统交互的基础设施。本层基于 L1 层的基础能力（HubHeader、HubPtr、HubMeta、HubText 等）和 L2 层的数据结构（HubSlice 等）构建，为 L4 领域层提供消息传递、事件驱动、命令分发、日志记录、配置管理等交互能力。

**核心原则**：
- 所有结构体以 `HubHeader @ 0` 作为第一个字段，符合 Hub 规范
- 字段使用确定性布局（固定大小、显式偏移），遵循三零定律
- 禁止直接调用运行时裸指针函数，所有内存操作统一通过 `L1-base/hub_ptr.bs` 的 `ptr_*` 系列函数完成
- 模块间依赖使用完整路径（如 `import "L3-interaction/hub_message.bs"`）

## 模块清单

| 模块 | 文件 | 函数数 | 行数 | 职责 |
|------|------|--------|------|------|
| HubMessage | `hub_message.bs` | 23 | 297 | 消息：创建/校验/优先级/关联ID/载荷/对象池/路由/过滤/转换/序列化 |
| HubRpc | `hub_rpc.bs` | 24 | 360 | RPC：远程调用/通道/超时/批量/错误处理/服务发现/断线重连 |
| HubEvent | `hub_event.bs` | 12 | 211 | 事件：订阅/取消/发送/系统事件/拦截/异步 |
| HubQueue | `hub_queue.bs` | 10 | 179 | 队列：消息入队/出队/查看/容量管理/优先级入队 |
| HubCommand | `hub_command.bs` | 10 | 181 | 命令：注册/查找/执行/帮助/中间件管道 |
| HubLog | `hub_log.bs` | 13 | 165 | 日志：分级记录/追加/转储/级别过滤/轮转/结构化 |
| HubConfig | `hub_config.bs` | 14 | 130 | 配置：键值存取/遍历/批量操作/热更新/校验 |
| HubScheduler | `hub_scheduler.bs` | 9 | 170 | 调度器：定时任务/周期任务/任务取消 + 定时器（原 L4 system 的 HubTimer 并入）：启动/到期检测/重置/剩余时间 |
| HubStateMachine | `hub_statemachine.bs` | 6 | 98 | 状态机：状态转移/守卫条件/动作回调/历史状态 |
| HubProtocol | `hub_protocol.bs` | 5 | 97 | 协议适配：协议注册/协商/编解码 |
| HubPipeline | `hub_pipeline.bs` | 4 | 84 | 中间件管道：链式处理/短路终止/动态组装 |

**总计：11 个模块，130 个函数，1972 行代码**

## 依赖关系

```
L1-base (hub_header.bs, hub_ptr.bs, hub_meta.bs, hub_ref.bs)
  │
  ├── hub_message.bs ──────────────────────────────────────┐
  │   (消息：L3 层核心依赖，被其余模块引用)                  │
  │                                                          │
  ├── hub_config.bs ── 依赖 hub_meta.bs                     │
  │   (配置：基于 HubMeta 链表存储)                          │
  │                                                          │
  ├── hub_message.bs ─── hub_log.bs                         │
  │                        (日志：记录消息内容)              │
  │                                                          │
  ├── hub_message.bs ─── hub_queue.bs                       │
  │                        (队列：消息排队)                  │
  │                                                          │
  ├── hub_message.bs ─── hub_command.bs                     │
  │                        (命令：消息驱动)                  │
  │                                                          │
  ├── hub_message.bs ─── hub_event.bs                       │
  │                        (事件：消息通知)                  │
  │                                                          │
  ├── hub_message.bs ─── hub_rpc.bs                         │
  │                        (RPC：消息调用)                   │
  │                                                          │
  ├── hub_scheduler.bs (调度器：仅依赖 L1)                   │
  │                                                          │
  ├── hub_statemachine.bs (状态机：仅依赖 L1)                │
  │                                                          │
  ├── hub_pipeline.bs (管道：仅依赖 L1)                      │
  │                                                          │
  └── hub_protocol.bs (协议：仅依赖 L1)                   │
```

## 各模块说明

### 1. HubMessage — 消息

L3 层的核心数据类型，被其余五个模块共同依赖。提供消息的创建、校验、优先级、关联ID、载荷管理和对象池。

**布局**：
```
header:  HubHeader @ 0    # type = HUB_MESSAGE
id:      U32 @ 32         # 消息唯一标识
mtype:   U16 @ 36         # 消息类型
priority: U8 @ 38         # 优先级
corr_id: U32 @ 40         # 关联ID（请求-响应配对）
payload: Ptr @ 48         # 载荷数据
```

**主要 API**：
- 生命周期：`hub_message_create` / `hub_message_free` / `hub_message_clear`
- 属性操作：`hub_message_priority` / `hub_message_set_priority` / `hub_message_corr_id` / `hub_message_set_corr_id`
- 载荷管理：`hub_message_payload` / `hub_message_set_payload` / `hub_message_push`
- 校验与查找：`hub_message_is_valid` / `hub_message_find_type`
- 回复：`hub_message_reply`
- 对象池：`hub_message_pool_get` / `hub_message_pool_put`

### 2. HubRpc — 远程调用

基于消息的 RPC 机制，支持同步调用、异步批量、超时控制、错误处理、服务发现和断线重连。

**主要 API**：
- 生命周期：`hub_rpc_channel_create` / `hub_rpc_channel_free`
- 调用：`hub_rpc_call` / `hub_rpc_batch_call` / `hub_rpc_batch_wait`
- 服务：`hub_rpc_serve` / `hub_rpc_on_reply`
- 控制：`hub_rpc_cancel` / `hub_rpc_detach` / `hub_rpc_set_timeout`
- 结果：`hub_rpc_result` / `hub_rpc_get_error` / `hub_rpc_set_error`
- 发现与恢复：`hub_rpc_discover` / `hub_rpc_reconnect`
- 状态：`hub_rpc_pending_count`

### 3. HubEvent — 事件

发布-订阅模式的事件系统，支持事件注册、发送、取消订阅、系统事件、拦截器和异步发送。

**布局**：
```
# 事件表 (HubEventTable)
header: HubHeader @ 0     # type = HUB_EVENT
nodes:  Ptr @ 32          # 事件节点数组
count:  U32 @ 40          # 已注册事件数

# 事件节点 (HubEventNode)
header:  HubHeader @ 0    # type = HUB_EVENT
name:    Ptr @ 32         # 事件名
handler: Ptr @ 40         # 回调函数
```

**主要 API**：
- 生命周期：`hub_event_table_create` / `hub_event_node_create`
- 订阅管理：`hub_event_on` / `hub_event_off` / `hub_event_off_node`
- 发送：`hub_event_emit` / `hub_event_emit_system` / `hub_event_emit_async`
- 拦截：`hub_event_intercept`
- 系统事件：`hub_event_register_system`
- 状态：`hub_event_count` / `hub_event_clear`

### 4. HubQueue — 队列

基于链表的消息队列，支持入队、出队、查看、容量管理和优先级入队。

**主要 API**：
- 生命周期：`hub_queue_create` / `hub_queue_free` / `hub_queue_node_create`
- 核心操作：`hub_queue_push` / `hub_queue_push_priority` / `hub_queue_pop` / `hub_queue_peek`
- 状态：`hub_queue_count` / `hub_queue_full` / `hub_queue_clear`

### 5. HubCommand — 命令

命令注册与分发系统，支持命令查找、执行、帮助信息和中间件管道。

**布局**：
```
# 命令表 (HubCommandTable)
header: HubHeader @ 0     # type = HUB_COMMAND
nodes:  Ptr @ 32          # 命令节点数组
count:  U32 @ 40          # 已注册命令数

# 命令节点 (HubCommandNode)
header:  HubHeader @ 0    # type = HUB_COMMAND
name:    Ptr @ 32         # 命令名
handler: Ptr @ 40         # 处理函数
```

**主要 API**：
- 生命周期：`hub_command_table_create` / `hub_command_node_create`
- 注册管理：`hub_command_register` / `hub_command_unregister`
- 执行：`hub_command_execute` / `hub_command_find`
- 管道：`hub_command_pipe`
- 帮助：`hub_command_help`
- 状态：`hub_command_count` / `hub_command_clear`

### 6. HubLog — 日志

分级日志系统，支持调试/信息/警告/错误四级记录，以及追加写入、内容转储、日志轮转和结构化日志。

**布局**：
```
# 日志表 (HubLogTable)
header:  HubHeader @ 0    # type = HUB_LOG
entries: Ptr @ 32         # 日志条目数组
count:   U32 @ 40         # 当前条目数
cap:     U32 @ 44         # 容量
level:   U8  @ 48         # 当前日志级别

# 日志条目 (HubLogEntry)
header:   HubHeader @ 0   # type = HUB_LOG
level:    U8  @ 32        # 级别
timestamp: I64 @ 40       # 时间戳
text:     Ptr @ 48        # 日志文本
```

**主要 API**：
- 生命周期：`hub_log_create` / `hub_log_entry_create`
- 分级记录：`hub_log_debug` / `hub_log_info` / `hub_log_warn` / `hub_log_error`
- 操作：`hub_log_write` / `hub_log_append` / `hub_log_dump`
- 管理：`hub_log_set_level` / `hub_log_rotate` / `hub_log_structured`
- 状态：`hub_log_count`

### 7. HubConfig — 配置

键值配置管理系统，基于 L1 层的 HubMeta 链表存储，支持读取、设置、遍历、批量操作、热更新合并和必填校验。

**布局**：
```
header: HubHeader @ 0     # type = HUB_CONFIG
items:  Ptr @ 32          # HubMeta 链表头
count:  U32 @ 40          # 配置项数量
```

**主要 API**：
- 生命周期：`hub_config_create` / `hub_config_free`
- 核心操作：`hub_config_set` / `hub_config_get` / `hub_config_del` / `hub_config_has`
- 批量操作：`hub_config_keys` / `hub_config_values` / `hub_config_foreach`
- 高级：`hub_config_merge` / `hub_config_validate`
- 状态：`hub_config_count` / `hub_config_empty` / `hub_config_clear`

### 8. HubScheduler — 调度器

定时任务调度器，支持一次性任务、周期任务和任务取消，基于时间轮算法。

**主要 API**：
- 生命周期：`hub_scheduler_create`
- 任务管理：`hub_scheduler_add` / `hub_scheduler_cancel`
- 驱动：`hub_scheduler_tick`
- 状态：`hub_scheduler_count`

### 9. HubStateMachine — 状态机

有限状态机，支持状态转移、守卫条件、动作回调和历史状态查询。

**主要 API**：
- 生命周期：`hub_sm_create` / `hub_sm_reset`
- 转移管理：`hub_sm_add_transition`
- 事件驱动：`hub_sm_fire`
- 状态查询：`hub_sm_current` / `hub_sm_previous`

### 10. HubProtocol — 协议适配

协议适配层，支持协议注册、版本协商和编解码。

**主要 API**：
- 生命周期：`hub_protocol_create`
- 注册：`hub_protocol_register`
- 协商：`hub_protocol_negotiate`
- 编解码：`hub_protocol_encode` / `hub_protocol_decode`

### 11. HubPipeline — 中间件管道

中间件管道，支持链式处理、短路终止和动态组装。

**主要 API**：
- 生命周期：`hub_pipeline_create` / `hub_pipeline_clear`
- 组装：`hub_pipeline_use`
- 执行：`hub_pipeline_exec`

## 使用示例

### 消息创建与属性设置

```
import "core.bs"
import "L1-base/hub_header.bs"
import "L1-base/hub_ptr.bs"
import "L3-interaction/hub_message.bs"

fn main() -> I32:
    let msg: HubMessage = hub_message_create(1 as U16, 0 as Ptr)
    hub_message_set_priority(msg, 5 as U8)
    hub_print_int(hub_message_priority(msg) as I32)  # 输出: 5
    return 0
```

### 配置存取

```
import "core.bs"
import "L1-base/hub_header.bs"
import "L1-base/hub_ptr.bs"
import "L1-base/hub_meta.bs"
import "L3-interaction/hub_config.bs"

fn main() -> I32:
    let mut c: HubConfig = hub_config_create()
    hub_config_set(c, "host", "localhost")
    hub_config_set(c, "port", "8080")
    hub_print_int(hub_config_count(c))  # 输出: 2
    return 0
```

### 日志记录

```
import "core.bs"
import "L1-base/hub_header.bs"
import "L1-base/hub_ptr.bs"
import "L3-interaction/hub_message.bs"
import "L3-interaction/hub_log.bs"

fn main() -> I32:
    let mut t: HubLogTable = hub_log_create(64)
    hub_log_info(t, "system started")
    hub_log_warn(t, "memory usage high")
    hub_print_int(hub_log_count(t))  # 输出: 2
    return 0
```

## 注意事项

1. **分层边界**：L3 层禁止直接调用运行时裸指针函数，所有内存操作必须通过 `L1-base/hub_ptr.bs` 的 `ptr_*` 系列函数完成。

2. **核心依赖**：`hub_message.bs` 是 L3 层的核心模块，被其余六个模块共同依赖。修改消息结构时需评估对所有依赖模块的影响。调度器、状态机、管道、协议四个模块仅依赖 L1 层，可独立使用。

3. **头部规范**：所有主结构体必须以 `HubHeader @ 0` 作为第一个字段，类型常量在 `core.bs` 中定义。内部节点结构（如 HubEventNode、HubCommandNode）同样需要 HubHeader。

4. **确定性布局**：所有字段必须标注固定偏移（`@ 0`、`@ 32` 等），禁止依赖编译器自动排列。

5. **类型安全**：所有跨类型转换必须使用 `as` 显式转换，遵循三零定律。

6. **模块间引用**：L3 层内部模块间引用使用完整路径（如 `import "L3-interaction/hub_message.bs"`），不使用相对路径。

7. **命名规范**：
   - 模块内函数：`hub_<模块名>_<动作>`（如 `hub_config_set`、`hub_event_emit`）
   - 内部函数：`hub_<模块名>_<动作>` 或简短私有名
   - 回调签名：`fn callback(msg: HubMessage) -> Void` 或 `fn callback(key: Ptr, value: Ptr, user_data: Ptr) -> I32`

8. **扩展新模块**：新增 L3 模块应遵循：
   - 依赖最小化（优先仅依赖 `core.bs` + `L1-base/hub_header.bs` + `L1-base/hub_ptr.bs`）
   - 如需消息传递能力，依赖 `L3-interaction/hub_message.bs`
   - 头部统一（使用 `HubHeader`）
   - 文件头注释完整（@title/@layer/@category/@description/@related/@ai_keywords/@usage/@complexity）
