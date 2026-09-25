# ByteStream 已知 Bug 与解决办法

> 本文档记录项目开发与融合过程中发现、修复的缺陷，以及遗留未修项。每条记录包含：现象、根源、解决办法三要素。
>
> 最后更新：2026-09-18

---

## 一、L2 数据结构层缺陷

### 1.1 slice_insert 扩容分支数据拷贝错误 【已修复】【高危】

- **现象**：切片扩容时在中间位置插入元素，插入点之后的元素全部错位丢失
- **根源**：扩容分支第二段 memcpy 的源地址写死为 `s.data`（切片首址），应从插入点 `s.data + index * elem_size` 开始拷贝
- **解决**：第二段拷贝源地址改为 `ptr_add(s.data, s.elem_size * index)`
- **位置**：`L2-structure/hub_slice.bs` → `slice_insert`

### 1.2 slice_push / slice_insert 元素写入宽度错误 【已修复】【高危】

- **现象**：向切片写入元素时固定写 8 字节（指针宽度），elem_size < 8 时越界覆写相邻内存；elem_size 非指针宽度时数据损坏
- **根源**：使用了 `ptr_write_ptr` 而非按元素实际大小拷贝
- **解决**：改为 `ptr_memcpy(dst, value, s.elem_size)`，与 `slice_pop` 的按 elem_size 读出保持对称
- **位置**：`L2-structure/hub_slice.bs` → `slice_push` / `slice_insert`

### 1.3 排序算法被 remove+insert 拖累 【已修复】【性能】

- **现象**：冒泡/插入排序用 remove+insert 做元素交换，单次交换 O(n)，整体从 O(n²) 恶化到 O(n³)
- **根源**：未复用已有的 O(1) `slice_swap`
- **解决**：排序中的元素交换改用 `slice_swap`
- **位置**：`L2-structure/hub_slice.bs` → 排序函数组

---

## 二、core.bs 类型常量缺陷

### 2.1 L2 扩展容器与 L3 常量编号冲突 【已修复】【严重】

- **现象**：`HUB_HEAP = 22` 与 `HUB_COMMAND = 22` 冲突、`HUB_TREE = 23` 与 `HUB_RPC = 23` 冲突，一个数字两种语义
- **根源**：L2 扩展容器抢占了 L3 交互层的 20~30 编号段
- **解决**：按用户决策，L3 交互层整体迁移到 50 段（MESSAGE=50 ~ PROTOCOL=60，TIMER=61），L2 扩展容器补齐为连续段（LIST=16 ~ TREE=21）；`hub_type_is_valid` 校验范围与 `hub_type_name` 名称映射同步更新
- **位置**：`core.bs`

### 2.2 网络段新常量与既有常量撞号 【已修复】【严重】

- **现象**：注册网络对象常量时，Ws 帧与既有 HTTP 撞号（410）、HTTP2 连接与既有 URL 撞号（411）
- **根源**：注册新常量前未核实既有占用
- **解决**：HTTP 迁移到 413、URL 迁移到 414；最终网络段 400~414 共 15 个常量编号唯一
- **教训**：**注册新常量前必须先 grep 核实编号未被占用**
- **位置**：`core.bs`

---

## 三、编译器能力边界（重要——写新代码时必读）

以下写法在**语义分析阶段通过**（`--check` 零错误），但在**生成 C 代码后编译或运行时失败**。写新代码时必须规避：

### 3.1 视图类型禁止与空值比较 【已修复】【高危】

- **现象**：对视图（view）类型参数做 `r == 0` 判断，生成的 C 代码产生结构体与整数比较，报 `invalid operand types` 或 `invalid aggregate type`
- **根源**：视图是值拷贝的结构体，与空指针比较无意义且编译器无法生成合法代码
- **解决**：只对真正的指针参数做空检查，去掉对视图参数的空比较
- **位置**：`L4-domain/network/hub_http.bs` → `hub_http_send` / `hub_http_parse_response`

### 3.2 泛型指针（Ptr）直调函数 【已修复】【高危】

- **现象**：把 Ptr 读出后直接 `cb(args)` 调用，生成的 C 代码报 `function pointer expected`
- **根源**：编译器无法对 void* 形态的指针生成函数调用
- **解决**：先转为函数指针类型再调用：`let cb: Ptr32 = fn_ptr as Ptr32` 后 `cb(args)`（参考 `hub_scheduler`、`hub_list` 的成熟写法）
- **位置**：`codec/codec_registry.bs` → 解码分发（3 处）

### 3.3 视图结构体直接强转指针返回 【已修复】【高危】

- **现象**：函数内创建视图结构体后 `kv as Ptr` 直接返回，生成的 C 代码在编译或运行时失败
- **根源**：『结构体返回值转指针』超出编译器代码生成能力
- **解决**：堆拷贝安全模式——`ptr_calloc` 分配结构体大小的堆内存，`ptr_memcpy` 拷入视图内容，返回堆指针（参考连接对象初始化的成熟写法）
- **位置**：`codec/document/json.bs` → `json_decode`

### 3.4 经泛型函数指针返回结构体 【已知限制】【未修复】

- **现象**：编码分发函数经函数指针中转返回 HubSlice 结构体，编译失败
- **根源**：函数指针调用返回聚合类型超出编译器能力
- **处置**：该函数（codec_encode）全项目无调用者，已改为直接返回空切片并注明限制；需要编码时直调具体编解码器的编码函数（如 `json_encode`）
- **位置**：`codec/codec_registry.bs` → `codec_encode`

### 3.5 数值字面量直接当指针使用 【已修复】【高危】

- **现象**：`slice_push(s, 65 as Ptr)` 把 65 当作内存地址，切片内部从该『地址』拷贝数据导致段错误
- **根源**：把值语义误用为指针语义
- **解决**：分配堆内存写入值后推入该指针（`ptr_alloc` + `ptr_write_i32` + 推入指针）
- **位置**：`tests/cases/net_basic.bs`（测试用例示范了正确用法）

---

## 四、幻影调用（引用了不存在的函数/字段）

旧代码移植过程中产生了多处『幻觉代码』——引用当前体系中不存在的函数或字段。共同特征：**语义分析报 E1005/E1007，且全项目检索不到定义**。

### 4.1 HTTP 模块 TLS 函数名漂移 【已修复】

- **现象**：调用 `tls_connect / tls_handshake / tls_close / tls_write / tls_read`，全项目无定义
- **根源**：旧代码按记忆中的 API 编写，未核对实际模块
- **解决**：对齐 TLS 会话模块实际 API：`tls_session_new + tls_session_connect`（连接）、`tls_session_close`（关闭）、`tls_send / tls_recv`（收发）；补入 `tls_session_ops.bs` 引入
- **位置**：`L4-domain/network/hub_smtp.bs`

### 4.2 SMTP 邮件组装函数按幻觉 API 编写 【已修复】

- **现象**：调用不存在的 `msg_set_method / msg_set_header / msg_set_body / msg_new`，访问不存在的消息字段 `host / port / headers / body / header_count`
- **根源**：按旧版消息模型编写，未随消息结构演进更新
- **解决**：按当前消息模型重写——收发件人用 `source / target` 字段，头部与正文在构建阶段拼入载荷（RFC 5322 格式），内容构建改为载荷副本
- **位置**：`L4-domain/network/hub_smtp.bs` → `smtp_send / smtp_build_content / smtp_build_message`

### 4.3 通知推送模块引用幻影 JSON/日志接口 【已修复】

- **现象**：调用不存在的 `JSON_OBJECT / json_parse / json_get_string / json_get_int / json_free / log_warn / log_info`，访问不存在的消息字段 `body`
- **解决**：JSON 校验改用真实链路（`json_decode` 解析为 KV → `hub_kv_get_string / hub_kv_get_int` 按键取值）；状态判断改用 HTTP 响应的 `status` 字段；删除无调用者的死代码辅助函数
- **位置**：`L4-domain/network/hub_notify.bs`

### 4.4 Ws 服务端幻影完整读取函数 【已修复】

- **现象**：调用全项目不存在的 `ws_read_full(sock, buf, n)`
- **解决**：在网络公共层补充对偶能力 `net_recv_all`（完整接收循环），服务端改为复用——幻影调用转化为共享资产
- **位置**：`L4-domain/network/net_common.bs` + `hub_ws_server.bs`

### 4.5 SSH 传输层 AES 幻影调用 【未修复→独立专项】

- **现象**：调用全项目不存在的 `cryp_aes_set_key / rng_crypaesencblk`（8 处）
- **现状**：运行时无 AES-256-GCM 原语，需完整实现密码学算法
- **处置**：属独立密码学工程，不宜拼凑；已在 L4 文档标注，编译时表现为 8 个既有报错
- **位置**：`L4-domain/network/hub_ssh_proto.bs`

### 4.6 死代码视图定义（从未实例化）【已清理】

- **清单**：JsonRPC 的 Request/Response/Error 三视图、HTTP2 的 Frame 视图、SSH 传输的 WireSession 视图
- **共同特征**：只有定义、零实例化、零引用
- **处置**：全部删除。注意：SSH WireSession 的删除同时根治了与 `hub_ssh.bs` 会话结构的同名冲突
- **教训**：**删除前必须全项目检索确认零引用**

---

## 五、显式类型转换缺失（严格类型规范）

编译器不做任何隐式数值转换，跨类型赋值/传参/返回必须显式 `as`。此类错误在历史模块中大量存在，已修复的清单：

| 模块 | 数量 | 典型形态 |
|---|---|---|
| `codec/document/json.bs` | 13 处 | 全局指针初始化、字节写入、浮点标志、符号、数组推入参数、返回值、首个标志 |
| `L4-domain/crypto/hub_tls_session.bs` | 7 处 | 头部尺寸、状态常量、指针零值 |
| `L4-domain/crypto/tls_session_ops.bs` | 2 处 | 状态常量 |
| `L4-domain/crypto/hub_cert.bs` | 1 处 | 头部尺寸 |
| `L4-domain/crypto/hub_hash.bs` | 2 处 | 头部尺寸 |
| `L4-domain/crypto/tls_handshake.bs` | 1 处 | 位运算返回值 |
| `L4-domain/network/hub_http.bs` | 16 处 | 字段初始化零值、失败分支返回值 |
| `L4-domain/network/hub_url.bs` | 1 处 | 头部尺寸 |
| `L4-domain/network/hub_tcp_socket.bs` | 1 处 | 头部尺寸 |
| `L4-domain/network/hub_web_socket.bs` | 12 处 | 字段初始化、位运算结果、常量标注 |
| `L4-domain/network/hub_hpack.bs` | 4 处 | 位运算写入、类型宽度 |

**修复模式**：`0` → `0 as Ptr/U8/U16/U32`，常量参数 → `XXX as U32`，位运算结果 → `(...) as U8/U16`

---

## 六、运行时接口误用

### 6.1 hub_parse_int 返回值误用 【已修复】【隐蔽】

- **现象**：URL 显式端口 8443 解析结果为 0（测试打印的 4 是 8443 的字符数）
- **根源**：运行时 `hub_parse_int` 的返回值是**解析的字符数**而非数值本身，解析出的数值写入第二参数指向的输出缓冲区；URL 解析传了空指针导致数值丢失
- **解决**：分配 4 字节输出缓冲区，调用后 `ptr_read_i32(pout)` 从缓冲区读取端口值
- **教训**：**使用运行时外部函数前必须查看 `bscc_runtime.h` 中的准确签名与行为注释**
- **位置**：`L4-domain/network/hub_url.bs` → `hub_url_parse`

### 6.2 运行时数学函数名 【已确认排除】

- **要点**：运行时提供的是带 `hub_` 前缀的封装名（`hub_tan / hub_cos / hub_sin / hub_sqrt`），直接调用标准名（`tan` 等）会导致链接失败
- **现状**：全项目源码已无直接调用标准名的残留

---

## 七、批量替换的二次匹配陷阱（操作经验）

### 7.1 sed 顺序替换的中间态撞车 【已修复×多次】

- **现象**：批量偏移迁移时，规则 A 的输出恰好命中规则 B 的输入（如套接字先改到 32 又被 32→64 吞并），导致字段错位
- **解决（根治方案）**：**两段式占位替换**——第一段把全部旧值替换为互不冲突的占位标记（如 `SC_8_TMP`），核对占位分布无遗漏后，第二段统一映射到目标值。SSH/IMAP/SSE 模块用此方法实现了一次通过零修复
- **补充**：替换后必须做分布核对（统计各值出现次数与预期对比）+ 逐点上下文抽查

### 7.2 引入路径字符串被误替换 【已修复】

- **现象**：TLS 函数前缀改名时波及了引入路径字符串中的文件名（`tls_session_ops.bs` → `hub_tls_session_ops.bs`），导致导入失败
- **解决**：修正全部被误改的引入路径（3 处），并全项目检索同类误改
- **教训**：**批量前缀替换必须排除 import 行与文件名字符串**

### 7.3 函数改名导致重名覆盖 【已修复】

- **现象**：HTTP 模块改名时，4 参数的 `http_request` 被改为与既有 2 参数 `hub_http_request` 同名，后者被覆盖
- **解决**：传输函数更名为 `hub_http_send`（更贴合职责）
- **教训**：**改名前必须检索目标前缀下是否已有同名函数**

### 7.4 即时编译不解析传递依赖 【已知行为】

- **现象**：测试用例运行时报 `undefined symbol: hub_text_cat2`——模块内部用了文本拼接函数但用例未显式引入文本模块（批量扫描模式能通过，即时编译模式不能）
- **解决**：测试用例显式引入全部直接使用的模块
- **教训**：**编写测试用例时必须显式引入直接依赖**

---

## 八、遗留未修项（需独立专项）

| 项目 | 说明 | 优先级 |
|---|---|---|
| SSH AES-256-GCM 原语 | SSH 传输层的 8 处幻影调用，需实现完整加解密算法 | 高（SSH 加密通道依赖） |
| URL 端口解析对非默认端口的兼容 | 已修复 8443 类显式端口，其他极端格式（如超长端口、前导零）未穷举测试 | 低 |
| MQTT/HTTP2/WebSocket 帧封包收敛 | 三模块各自实现封帧逻辑，可提取公共帧读写 | 中 |
| SMTP TLS 与明文双路径统一 | 可统一为公共层带 TLS 参数的变体 | 中 |
| 生成代码的指针宽度告警 | 编译产生的 cast between pointer and integer 警告为既有现象，不影响功能 | 低 |

---

## 九、缺陷预防清单（新代码自查）

写新模块时逐项自查：

1. ☐ 领域结构首字段是 `header: HubHeader @ 0`？创建时调用了 `hub_header_create(常量, 尺寸 as U32)`？
2. ☐ 类型常量在 core.bs 注册且编号未被占用？校验与名称映射同步更新？
3. ☐ 全部内存操作走 `ptr_*` 封装？无 `hub_ptr_*` / `hub_alloc` 等裸调用？
4. ☐ 视图参数没有与空值比较？
5. ☐ 函数指针调用用了 `Ptr32` 类型直调而非泛型 Ptr？
6. ☐ 返回结构体指针用了堆拷贝模式而非 `视图 as Ptr`？
7. ☐ 跨类型赋值/传参/返回全部显式 `as`？
8. ☐ 调用的运行时函数签名已在 `bscc_runtime.h` 核实？
9. ☐ 行协议收发复用了 `net_common.bs` 而非重复实现？
10. ☐ 动态数据用 L2 切片/缓冲（自动扩容）而非固定裸缓冲？
11. ☐ 文件头有标准八项元数据？函数命名带 `hub_` 前缀？
12. ☐ 编译检查 + 运行验证双通过？
---
## 三、L4 网络模块缺陷（真实网络测试发现）
### 3.1 json.bs 类型转换错误 【已修复】【严重】
- **现象**：编译时报错 hub_map_put 第 4 参数类型不匹配（期望 I64，传入 char*/Ptr）、hub_header_create 第 2 参数类型不匹配（期望 U32，传入 int）
- **根源**：`codec/document/json.bs` 中调用 `hub_map_put` 和 `hub_header_create` 时未做显式类型转换
- **解决**：对指针参数添加 `as I64` 转换，嵌套对象使用 `as Ptr as I64` 双重转换，对 int 参数添加 `as U32` 转换
- **位置**：`codec/document/json.bs`
### 3.2 hub_dns.bs 调用不存在的 sl_new 函数 【已修复】【严重】
- **现象**：编译时报错 `sl_new` 隐式声明，链接时 undefined symbol
- **根源**：`hub_dns.bs` 中 5 处调用了项目中不存在的 `sl_new()` 函数
- **解决**：全部替换为正确的 `slice_create(16, 4)`
- **位置**：`L4-domain/network/hub_dns.bs`
### 3.3 hub_http.bs 缺失 hub_http_connect 函数 【已修复】【严重】
- **现象**：编译时 `undefined symbol 'hub_http_connect'`，导致 hub_sse.bs 和 hub_jsonrpc.bs 无法链接
- **根源**：`hub_http_connect` 被多个模块引用但从未定义
- **解决**：在 hub_http.bs 文件末尾补充实现，封装 `net_connect_tcp` 建立 TCP 连接，并添加 `net_common.bs` 导入
- **位置**：`L4-domain/network/hub_http.bs`
### 3.4 hub_ssh.bs base64 函数名引用错误 【已修复】【严重】
- **现象**：链接错误 `undefined symbol 'b64_encode'` / `b64_decode`
- **根源**：hub_ssh.bs 引用了不存在的 `b64_encode`/`b64_decode`，实际函数名为 `base64_encode`/`base64_decode`；且 decode 返回类型为 HubSlice 而非 Ptr
- **解决**：函数名修正为 `base64_encode`/`base64_decode`，decode 调用改为从返回的 HubSlice 中取 `.data` 指针
- **位置**：`L4-domain/network/hub_ssh.bs`
### 3.5 DNS UDP 发送前未关联对端地址 【已修复】【严重】
- **现象**：DNS 查询发出后无法收到响应，程序阻塞在 recvfrom
- **根源**：UDP 是无连接协议，`hub_send` 前必须先用 `hub_connect` 关联对端地址，而 `hub_dns_resolve_type` 中直接调用了 `hub_send`
- **解决**：在 `hub_send` 前添加 `hub_connect(sock, addr, 16)` 建立 UDP 关联连接
- **位置**：`L4-domain/network/hub_dns.bs`
### 3.6 DNS UDP 端口字节序错误 【已修复】【严重】
- **现象**：strace 显示连接到 `sin_port=htons(13568)`（应为 53），DNS 查询无法到达服务器
- **根源**：`((DNS_PORT * 256) | ((DNS_PORT >> 8) & 0xFF))` 字节序转换公式错误
- **解决**：改用正确的 `hub_htons(DNS_PORT)` 进行端口网络字节序转换
- **位置**：`L4-domain/network/hub_dns.bs`
### 3.7 DNS 查询包字段全部字节序错误 【已修复】【严重】
- **现象**：DNS 查询包发送成功但服务器未响应（strace 确认 ID/flags 字段被错误编码）
- **根源**：DNS 协议要求网络字节序（big-endian），但 `ptr_write_u16` 以主机字节序（little-endian）写入，导致头部的 ID、flags、QDCOUNT 等字段全部错误
- **解决**：所有 DNS 查询包头字段改用 `hub_htons()` 进行网络字节序转换后再写入
- **位置**：`L4-domain/network/hub_dns.bs` → `hub_dns_build_query`
### 3.8 DNS 响应解析字节序错误及 return 位置错误 【已修复】【严重】
- **现象**：DNS 响应正确收到但仍返回 0.0.0.0
- **根源**：`hub_dns_parse_response` 中 three 处字段读取（ancount/ans_type/rdlength）未做字节序转换；且 `return HubSlice {...}` 被错误放在循环内部只处理首条记录
- **解决**：字段读取改用 `hub_htons()` 转换（与 ntohs 等价），return 移到循环外
- **位置**：`L4-domain/network/hub_dns.bs` → `hub_dns_parse_response`
### 3.9 hub_ntohs 函数不存在 【已修复】【编译错误】
- **现象**：编译报错 `undefined symbol 'hub_ntohs'`
- **根源**：运行时中未定义 hub_ntohs
- **解决**：改用等价的 `hub_htons()`（同一平台 htons/ntohs 功能相同）
- **位置**：`L4-domain/network/hub_dns.bs`
### 3.10 hub_tcp_connect 协议族错误及地址构造错误 【已修复】【严重】
- **现象**：TCP 连接始终失败（strace 确认 socket 创建和 connect 调用异常）
- **根源**：`hub_socket(0, 1, 0)` 使用了错误的协议族 `AF_UNSPEC(0)` 而非 `AF_INET(2)`；且 connect 时将 host 字符串指针直接作为 sockaddr_in 使用，未正确构造 sockaddr 结构
- **解决**：改用 `hub_socket(2, 1, 0)`；参照 net_common.bs 正确构造 sockaddr_in（AF_INET + 网络序端口 + hub_gethostbyname 解析 IP + hub_connect_timeout）
- **位置**：`L4-domain/network/hub_tcp_socket.bs` → `hub_tcp_connect`
### 3.11 net_connect_tcp IP 填充错误 【已修复】【严重】
- **现象**：通过 net_connect_tcp 建立连接的所有协议（SMTP/FTP/POP3/IMAP）全部失败
- **根源**：`hub_gethostbyname` 返回的是 IP **字符串**（如 "104.20.23.154"），但被直接赋值 sockaddr_in.sin_addr（应填二进制 IP），导致 IP 字段填充错误
- **解决**：先获取 IP 字符串，再用 `hub_inet_addr()` 将字符串转换为二进制网络序 IP 后写入
- **位置**：`L4-domain/network/net_common.bs` → `net_connect_tcp`
### 3.12 hub_smtp.bs 编译错误（5 处） 【已修复】【编译错误】
- **现象**：SMTP 测试编译失败，报 `b64_encode`/`msg_get_header`/`hub_text_cat2` 未定义
- **根源**：函数名错误（b64_encode → base64_encode）；引用了不存在的 msg_get_header；缺少 hub_text.bs 导入
- **解决**：函数名改为 base64_encode；从 HubMessage 的 source/target 字段直接提取收发件人地址；添加 hub_text.bs 导入
- **位置**：`L4-domain/network/hub_smtp.bs`
### 3.13 hub_pop3.bs / hub_imap.bs msg_new 和 sl_from_ptr 不存在 【已修复】【编译错误】
- **现象**：POP3/IMAP 测试编译失败，报 `msg_new`/`sl_from_ptr` 未定义
- **根源**：两个模块引用了不存在的函数
- **解决**：`msg_new()` → `hub_message_create(0, null)`；`sl_from_ptr(...)` → 直接使用数据缓冲区指针
- **位置**：`L4-domain/network/hub_pop3.bs`、`L4-domain/network/hub_imap.bs`
### 3.14 hub_imap.bs connect socket 写入偏移错误 【已修复】【严重】
- **现象**：IMAP 测试连接后所有操作失败（strace 确认 socket fd 未正确写入）
- **根源**：`hub_imap_connect` 中 `ptr_write_i32(c, sock)` 将 socket fd 写入 offset 0（HubHeader 起始位置），应写入 offset 32（sock 字段位置）
- **解决**：修正为 `ptr_write_i32(ptr_add(c, 32), sock)`
- **位置**：`L4-domain/network/hub_imap.bs` → `hub_imap_connect`
### 3.15 hub_imap.bs NOOP 未处理未标记响应行 【已修复】【严重】
- **现象**：IMAP 登录后 NOOP 命令返回失败
- **根源**：IMAP 服务器在标记响应前会发送未标记响应行（`* EXISTS`、`* RECENT`），原实现只读取一行就调用 parse_status，得到 IMAP_BAD
- **解决**：循环读取响应行，先跳过 `* `（未标记）和 `+ `（续行）开头的行，直到解析到最终标记状态行
- **位置**：`L4-domain/network/hub_imap.bs` → `hub_imap_noop`
### 3.16 hub_tcp_recv_full 阻塞等待完整缓冲 【已修复】【严重】
- **现象**：SSH 版本协商时，使用 hub_tcp_recv_full 读取 255 字节但服务器只发送版本行（39 字节）后等待客户端响应，程序阻塞在 recvfrom
- **根源**：hub_tcp_recv_full 循环接收直到读满 len 字节才返回，不适用于行协议读取场景
- **解决**：改用 net_common.bs 的 net_recv_line 只读取一行版本标识，避免阻塞
- **位置**：真实网络测试用例 net_ssh_realtime.bs
### 3.17 hub_web_socket.bs 连接逻辑引用未定义函数 【已修复】【严重】
- **现象**：WebSocket 连接本地测试服务器失败
- **根源**：`hub_ws_connect` 中使用了 `hub_connect_host`（未定义）且 `hub_socket(0, 1, 0)` 使用了错误的 AF_UNSPEC 协议族
- **解决**：改用 `net_connect_tcp(host, port)` 建立 TCP 连接，复用已修复的网络公共连接逻辑
- **位置**：`L4-domain/network/hub_web_socket.bs` → `hub_ws_connect`
### 3.18 hub_sse.bs 事件解析末尾换行符处理错误 【已修复】【严重】
- **现象**：SSE 事件数据解析时，末尾的 \n\n 中第二个换行符被解析为长度为 1 的普通行而不是空行，导致事件边界无法识别，函数返回 0（不完整）
- **根源**：`hub_sse_parse_event` 的末尾处理中，当缓冲区末尾是换行符时，line_len=1 且 real_len=1，无法触发空行事件边界判定逻辑
- **解决**：添加特殊处理，当 real_len == 1 且唯一字符为换行符（\n）时，强制设为空行（real_len = 0），从而正确触发事件边界
- **位置**：`L4-domain/network/hub_sse.bs` → `hub_sse_parse_event`
### 3.19 TLS 会话连接函数存在协议族和地址构造错误【已修复】【严重】
- **现象**：TLS 连接本地 OpenSSL 服务失败
- **根源**：`hub_tls_session_connect` 使用了错误协议族 AF_UNSPEC(0) 且 host 字符串被直接作为 sockaddr 使用
- **解决**：参照 hub_tcp_connect 修复逻辑，改用 AF_INET 协议族，正确构造 sockaddr_in（hub_gethostbyname 解析 + hub_inet_addr 转二进制）
- **位置**：`L4-domain/crypto/tls_session_ops.bs` → `hub_tls_session_connect`

---

## 十、文档管道（doc_pipe）与统一编解码器缺陷（2026-09-18 会话）

本轮修复聚焦 `L5-pipe/doc_pipe.bs` 与 `L4-domain/codec/document/*` 九个编解码器从「`--check` 零错误」到「9 格式管道路径全部跑通」的过程。共定位 6 大类共 12 项缺陷，含 3 条编译器能力边界的**新增**发现。

### 10.1 编译器能力边界（新增发现）

#### 10.1.1 Ptr32 函数指针调用完全不可用 【已规避】【高危】

- **现象**：doc_pipe 按 net_pipe 的 Ptr32 虚表模式实现 9 格式阶段回调，任何 Ptr32 调用（最简复现：`let b: Ptr32 = one_arg as Ptr32; b(41)`）运行即段错误，且无任何输出
- **根源**：bscc 对 `Ptr32`（`typedef char *(*)()`）生成的间接调用代码不可用（寄存器/参数约定错乱）；net_pipe 各测试**从不真正执行**其阶段函数，掩盖了该缺陷
- **解决**：doc_pipe 入口改为按 `p.format` 格式名字符串 else-when 分派（与 `net_pipe_load` 的装载方式同构），彻底移除函数指针字段与调用
- **位置**：`L5-pipe/doc_pipe.bs`（整文件重写，删除 open/parse/export 函数指针槽）
- **教训**：**参考既有模块时，必须确认其被测试真实执行过的路径，而非照抄未被验证的形态**

#### 10.1.2 结构体字段裸偏移写入跨帧不回传 【已规避】【高危】

- **现象**：阶段函数内经 `*(ptr_add(p, 96) as *Ptr) = ...` 直写视图字段，调用方读到的字段仍是旧值（如 doc 指针恒 0，导出报 -5）
- **根源**：编译器对视图按值拷贝生成代码，裸偏移写不触发 copy-out，字段更新不回传调用方结构
- **解决**：阶段内跨帧数据一律经**堆 out 单元**回传——入口分配 8 字节堆单元，实现写好指针后入口读回并赋 `p.doc`（copy-out 生效）
- **位置**：doc_pipe 全阶段；另见临时实验结论「view 标注偏移与编译后布局可能不一致」，**一律不要依赖裸偏移读写结构体**

#### 10.1.3 全程序聚合检查比单文件检查更严 【经验】

- **现象**：csv/xml 的 `hub_header_create(..., )` 第二参、html 的 `DOC_BLOCK_*` 常量、table_md 的 `HUB_COL_STRING`——单文件 `--check` 全零错误，doc_pipe 聚合 import 后全程序编译才报「参数类型不匹配」
- **解决**：按报错补 `as U32` / `as U8`
- **教训**：**验证必须做"全程序聚合编译"，单文件 --check 零错误不代表可用**

### 10.2 字面量字符经 slice_push 误用（值语义与指针语义混用）

#### 10.2.1 slice_push(out, 0x22 as Ptr) 崩溃 【已修复】【高危】【8 文件共犯】

- **现象**：任一编码器首次输出即段错误；valgrind 定位 memmove 从地址 `0x7b` 读 1 字节
- **根源**：`slice_push` 语义是「从参数指针拷贝 elem_size 字节」（指针语义），把数值字面量当指针传入 → 从 0x22 等低地址解引用
- **解决**：`hub_slice.bs` 新增值语义 `slice_wbyte(s, c)`（尾部写数值字节）；9 个编解码器全部字面量字符输出点改用它；字符串内容仍走 `slice_push(out, ptr_add(s, i))`
- **位置**：`L2-structure/hub_slice.bs` → `slice_wbyte`；json / csv / xml / table_md / markdown / toml / yaml 编码器

#### 10.2.2 ini 整行写入被当单字节 【已修复】

- **现象**：`slice_push(rs, line)` 期望追加整行字符串，实际仅写入首个字节
- **根源**：byte 切片 elem_size=1，slice_push 只拷贝 1 字节
- **解决**：逐字节推入 `slice_push(rs, hub_ptr_add(line, i))`
- **位置**：`L4-domain/codec/document/ini.bs` → `ini_encode_entry`

### 10.3 空指针出参（out 单元传 0）

#### 10.3.1 toml/yaml/markdown `*_read_line(0)` 经空指针写 【已修复】【高危】

- **现象**：toml_decode 等运行即段错误；valgrind：`Invalid write of size 8 @ 0x0`（`t_read_line(linep as Ptr)` 传 0）
- **根源**：out 参数应传真实 8 字节堆单元，误传裸 0
- **解决**：调用侧 `let linep: Ptr = hub_calloc(8, 1)` → 传入 → 读回 → `hub_free(linep)`；修复 3 处
- **位置**：`toml.bs` / `yaml.bs` / `markdown.bs` → `*_decode`

### 10.4 悬垂 / 栈地址跨帧存活

#### 10.4.1 yaml_decode 返回栈结构体指针 【已修复】【高危】

- **现象**：yaml 解码成功但编码输出为空（模型数据是栈上残留）
- **根源**：`return kv as Ptr` 指向函数栈帧内结构体，帧销毁后内容被覆写（json.bs 早已改堆拷贝模式，yaml 漏改）
- **解决**：`return hub_kv_clone(kv)`
- **位置**：`yaml.bs` → `yaml_decode`

#### 10.4.2 doc_pipe 关闭双重释放 【已修复】

- **现象**：重构残留 `ptr_free(pipe.doc)` 后又 `hub_free(pipe.doc)`（非 json 分支），同一指针二次释放
- **解决**：删除残留分支，统一 `hub_kv_free(m)` + `ptr_free(doc)`
- **位置**：`doc_pipe.bs` → `doc_kv_close_impl`

### 10.5 解析器逻辑缺陷

#### 10.5.1 toml 键名扫描死循环 【已修复】【高危】

- **现象**：`k = v`（键与 `=` 之间有空格）进入无限循环；`k=v` 正常
- **根源**：键名扫描的空格分支不推进扫描下标（只有非空格分支 `kw = kw + 1`）
- **解决**：改为「非空格才写入、每次都 `kw = kw + 1`」
- **位置**：`toml.bs` → `toml_decode`

#### 10.5.2 table_md 首格永远取不到 【已修复】

- **现象**：表格解码出 0 列（编码只剩孤立的 `|` 与换行）
- **根源**：单元格提取用 `ci == cell_idx - 1` 触发 start，cell_idx=0 时目标值 -1 永不匹配
- **解决**：按「第 n 个管道符」定位——第 cell_idx 根管道符后记 start，第 cell_idx+1 根记 end
- **位置**：`table_md.bs` → `tm_extract_cell`

#### 10.5.3 table_md 复用缓冲区未复位 【已修复】

- **现象**：数据行首格多出上一行（分隔行）残留，如 `| 1 - | --- |`
- **根源**：`tm_read_line` 复用同一 buf 而不写终止符，`hub_strlen` 读到旧行残留
- **解决**：行末写 `buf[w] = 0`
- **位置**：`table_md.bs` → `tm_read_line`

### 10.6 编码语义偏差

#### 10.6.1 yaml 缩进 1 空格/层 【已修复】

- **现象**：round-trip 不稳定：期望 `db:\n  host: x\n`，输出 `db:\n host: x\n`
- **根源**：`y_ws(out, depth)` 按层号输出空格数，应为 2 倍
- **解决**：`y_ws(out, depth * 2)`
- **位置**：`yaml.bs` → `y_enc`

### 10.7 排查记录（非缺陷真相，供复盘）

- **表格数据「丢失」实为测试输入长度截断**：table_md 空单元格曾误疑为 hub_table / 克隆缺陷（独立最小复现全部通过），真因是测试传 `n=28` 而源串实为 34 字节，数据行被截断只剩 `| 1 `。**复现前先核对 n 与源串长度一致**

### 10.8 已知限制（文档化）

- hub_map 容量 8 触发 rebuild（used≥6），本轮「填后克隆」浅克隆仅对每层 ≤5 键安全（既有限制）
- `codec_encode` 经函数指针返回结构体不可用（见 3.4）；编码一律直调具体 `*_encode`
- markdown / toml 编码做规范化（尾部补空行 / 节前空行），身份性断言以规范化文本为准

### 10.9 修复成果

- 9 格式 open/parse/export 全 `0 0 0`，导出长度正确：json 13 / csv 14 / ini 4 / toml 29 / yaml 13 / xml 21 / html 38 / markdown 9 / table_md 34
- `tests/cases/doc_pipe_flow.bs` 24 项断言全过，期望固化于 `tests/expected/doc_pipe_flow.out`
- `tests/run.sh` → `PASS=8 FAIL=0`；L1-base / L2-structure / L5-pipe / L4 编解码器全目录扫描 0 错误

## 十一、二进制编解码器目录专项（2026-09-20 会话）

### 11.1 mut 关键字移除后的全库回归 【已修复】【严重】

- **现象**：`tests/run.sh` PASS=1 FAIL=7，大量「let 语句缺少类型注解 / 意外的 token ':'」
- **根源**：编译器（bootcompiler/compiler.c）删除 `TOK_MUT`/`TOK_MATCH` 解析，但全库仍有 `let mut` 旧语法
- **解决**：机械迁移 `let mut x` → `let x`、`mut)` → `)`，约 240 处，覆盖 L1–L5 与测试

### 11.2 base64 编解码逻辑缺失（隐藏运行时缺陷） 【已修复】【严重】

- **现象**：`base64_encode` 输出空串；`base64_decode` 返回 len=1；`--check` 全部通过
- **根源**：encode 中 4 处字符写出分支被掏空成空 `when`；decode 用 `slice_push(result, out)` 按指针语义只拷 1 字节（10.2.1 同源）
- **解决**：恢复 4 组 `b64_char` 查表写出；decode/`base64_encode_entry` 改为逐字节循环写入；新增回归用例 `tests/cases/b64_roundtrip.bs`（期望 `TWFu/TWE=/TQ==` 等）固化于 `tests/expected/`

### 11.3 数值字面量经 slice_push 写出（10.2.1 模式在 7 个数据编解码器中复发） 【已修复】【严重】

- **现象**：avro/bson/cbor/msgpack/parquet/protobuf/table_csv 编码运行时 segfault
- **根源**：`slice_push(out, 0x4F as Ptr)` 等把数值当指针，越界拷贝
- **解决**：统一改 `slice_wbyte(out, v as I32)`

### 11.4 bson 嵌套数组解码 segfault：NULL 视图参数入口解引用 【已修复】【严重】

- **现象**：`bson_decode` 解析 `{a:[42]}`（含数组元素）必 segfault，且 stdout 缓冲丢失无任何输出；`--check` 与扁平文档全通过
- **根源**：`b_parse_body` / `b_enc_body` 以视图类型 `kv: HubKV` 收参，数组模式传 `0 as HubKV`；codegen 在函数序言按值物化视图（`HubKV kv = *kv__p`），入口即解引用 NULL —— 即使数组分支从不触碰 kv 字段。另 encode 数组模式把每个元素硬编码为 `BSON_TYPE_STRING` + 空键名，指针载荷按字符串写出
- **解决**：
  - `b_parse_body(entries: Ptr, ...)`、`b_enc_body(out, entries: Ptr, arr: Ptr)`：改传 `kv.entries as Ptr`（codegen 为 `(char*)&(kv.entries)`，即内嵌 HubMap 视图结构体地址）；数组模式传 `0 as Ptr`，无解引用
  - **勘误（同会话后证）**：曾疑 `entries as HubMap` 为「把 map 底层指针重interpreted 成视图」的 UB；经 `--emit-c` 核实，`kv.entries as Ptr` 携带的正是内嵌 HubMap 视图结构体的地址，`(&((HubMap*)entries)[0])` 还原合法，非 UB。真正的返回值缺陷见 11.5
  - 新增 `b_arr_key(i)` 序号键（"0","1",…）；数组模式逐槽 HUB_V_* → BSON 类型映射
  - `b_enc_element` 对 `HUB_V_PTR` 载荷按实际头 `*(p as *U16)` 分派 DOC/ARRAY（tt 局部位），修复「数组挂在 KV 键下被当文档编码」
- **验证**：手工字节 `{a:[42]}` 解码 len=1 payload=42；构造 `HubKV{a: HubArray[42,"hi"]}` encode→decode 往返全对

### 11.5 七个解码器返回悬垂栈视图指针 【已修复】【严重】

- **现象**：bson 解码结果查键的值/数组元素载荷随机（同一程序多次运行输出漂移或全零）；msgpack/cbor/avro/protobuf/base64/parquet/table_csv 解码结果同属悬垂风险
- **根源**：解码入口 `return kv as Ptr` —— codegen 为 `(char*)&(kv)`，即返回**栈上视图局部变量**地址。视图是值类型，HubKV/HubTable 堆上根本没有对应对象（`hub_kv_create` 只把状态写进出参视图），函数返回即悬垂。此前「偶发能读对」纯属栈帧未覆写的运气
- **解决**：统一改为 `return hub_kv_clone(kv)`（hub_kv.bs 已有：分配 HUB_KV_SIZE 堆块并整视图拷入）；table_csv 用 `hub_table_clone(t)`。共 7 文件 8 处
- **验证**：`/tmp/mdbg.bs` 类随机漂移消失；`tests/cases/bson_arr.bs` 连续多次输出稳定 `0 42 0 42`

### 11.6 编译器视图同址字段布局错误（union 语义缺失） 【已修复】【严重】

- **现象**：`hub_array_push_string(a, "hi")` 后，a.items 槽位 `vtype=4` 写入成功但 `payload=0`，甚至溢出破坏相邻槽位；与后端（libtcc/gcc）无关
- **根源**：`bootcompiler/compiler.c gen_view()` 对 `@偏移` 相同的字段（HubValue 的 `as_int/as_float/as_ptr` 均 @40，bs 视图规范明确「同址」）不做重叠处理，按声明顺序连排到 40/48/56：结构体实际 64 字节 > `HUB_VALUE_SIZE=48`，`v.as_ptr = s` 写到字节 56，槽内 @40 仍是 0
- **解决**：`gen_view` 两段式重写：先收集字段（**类型串必须拷贝**，`type_ast_to_canon` 返回共享静态缓冲），再把连续同显式偏移的普通字段发射为匿名 `union { ... }`；函数指针字段不参与分组
- **连带修复**：`hub_sse.bs` 视图 `HubSseClient` 中 `hub_url_len: I32 @ 40` 与 `buf: Ptr @ 40` 冲突（系复制粘贴笔误，全库无任何 `.hub_url_len` 字段访问，旧布局恰好掩盖）——删除该行；头部声明 size=72 与截尾布局一致
- **验证**：`2 42 0 4 hi`→`2 42 0 4`/`hi` 正确打印；全量 `tests/run.sh`、`scan.sh`、codec 冒烟通过

### 11.7 bson 编码器 64 位写出用 int 移位（平台 UB）与有符号性缺陷 【已修复】

- **现象**：`{a:42}` 编码出 `42 0 0 0 42 0 0 0`（高 32 位重复低字节）；`4294967338`、`2^63-1`、`-1000000000000` 等往返值损坏
- **根源**：三处叠加——
  - `b_enc_element` 逐字节写 I64 用 `v / (unit * (1 << sh))`，`1 << 32` 在 C int 上是 UB，x86 `shl` 按 count&31 计，得 `1` → 第 5 字节重复写 42
  - `b_wi32` 对负数逐字节 `x - x/256*256` 无借位传播，负值高字节全 0
  - `b_i32le` 补符号扩展后，原 `b_i64le = lo + hi*2^32` 的无符号低位假设被破坏
- **解决**：8 字节写出改为「除 256 取带符号修正余数、商回写」循环；`b_wi32` 同法修正；`b_i64le` 改为 `b_raw(8)` 后按本机小端 `*(raw as *I64)` 直读（与 DOUBLE 分支同构）
- **验证**：新增 `tests/cases/bson_int.bs`（-10¹²、-5、2³²+42、INT64_MAX 四键往返），期望 `727379968 -5 42 1`（低 32 位截断打印，逐值核算）

### 11.8 全库显式 as 转换补齐（约 18 文件） 【已修复】

- **现象/根源/解决**：§5 既有模式（`0` → `0 as Ptr/U8/U32/I64` 等、返回值 E1009、U32 头长度、`cb: Ptr32` 间接调用于 agent 层）；逐文件机械补齐
- **保留项**：hub_ssh_proto 8 处 AES 幻名调用按 §4.5 归独立密码学项目，未拼接

### 11.9 修复成果

- `tests/run.sh` → `PASS=13 FAIL=0`（新增 b64_roundtrip、bson_arr、bson_dec3、bson_rt、bson_int 用例）
- `tests/scan.sh` → files=92 clean=91，仅存 hub_ssh_proto 的 8 处文档化 AES 错误
- `tests/errors.sh` → `PASS=1 FAIL=0`；聚合编译 codec 冒烟输出 `30 15 6 6 17 2` 稳定
- 全库 `0 as Hub*` NULL 视图传参扫描为 0；`return <视图值> as Ptr` 悬垂返回扫描为 0；同址视图字段全库仅 HubValue（预期 union 语义）与 HubSseClient（笔误，已删）两处

## 十二、agent 工具层（read/write/edit/bash + 围栏）（2026-09-22 会话）

本轮把 `L6-app/agent` 从四动词骨架升级为「可注册 / 可围栏 / 可预算」的工具层（9 个新模块 + 2 个门禁）。过程中定位 **3 条编译器能力边界的新增发现**与 4 项自有缺陷。

### 12.1 编译器能力边界（新增发现）

#### 12.1.1 泛型指针取视图字段生成 `.` 而非 `->` 【未修复】【高危】

- **现象**：`hub_println(hub_format("direct-n=%d" as Ptr, *(p as *Box).n))` 一切合法 BS 源码，jit 即 abort：`<string>:1183: error: struct or union expected`
- **根源**：`bootcompiler/compiler.c` 对 `*(expr as *View).field` 发射 `*(((Box*)(p)).n)` —— 括号内是 **指针**，却用了成员直取运算符；正确形状是 `*((Box*)(p))->n`。凡 `Ptr` 解引用取字段（含 `(row as *AgentTool).name` 遍历式写法）全部命中，与字段类型无关（`AgentTool.name` 同报错）
- **解决**：**不改编译器**（本层裁判只读）。全库统一改「整体拷贝 → 读字段」两步式：`let v: AgentTool = *(row as *AgentTool)` 后取 `v.name`；写回同理 `v.enabled = on; *(row as *AgentTool) = v`。注册表所有 `agent_tool_row_*` 访问器即为此形状
- **位置**：`L6-app/agent/agent_tool.bs` → 第三节访问器；`tool_guard.bs` → `tool_guard_invoke`
- **教训**：**失败是硬的（libtcc 报错）而非静默错值，但报错点在 C 阶段、离 BS 源码三行远，定位成本高。写视图字段的指针访问前先跑一次 `--emit-c | grep '\.)'`**

#### 12.1.2 `fn` 类型形参不可进 brace-init（类型退化为 unknown） 【已规避】

- **现象**：`agent_tool_register` 内 `*(row as *AgentTool) = AgentTool { ..., call_fn: call_fn, ... }` 报「传入 unknown」；而 `call_fn: 0` 正常
- **根源**：注册参数类型时未记录 `fn` 形参的签名，字段初始化处无从核对
- **解决**：brace-init 填 `call_fn: 0`，随后走 12.1.1 的「拷贝→`v.call_fn = call_fn`→写回」。`fn` 形参与普通变量的**赋值、与 0 的比较**均正常，仅 brace-init 不可用
- **位置**：`agent_tool_register`

#### 12.1.3 函数签名换行即解析失败 【已知限制】

- **现象**：把 6 参数的 `agent_tool_register` 参数表拆成三行书写 → 「期望 恰好 4 个参数」，参数数被截断
- **解决**：函数签名一律单行。头注释里可以折行，`fn` 行不行
- **教训**：**长签名是形状问题的信号，先想是不是参数该收进视图**

### 12.2 工具层自有缺陷

#### 12.2.1 出参单元内混入 args 自有串 → 双重释放 【已修复】【高危】

- **现象**：门禁跑到 read 工具即 glibc abort（`free(): double free` / `unaligned fastbin chunk`），5 个探针二分定位到 `tool_take_path`
- **根源**：`tool_take_path` 把绝对路径解析进**局部** 8 字节单元，再赋给出参单元 —— 出参里留下的仍是 `ToolArgs` 自有的 Tier-2 串。工具出口 free 一次、`tool_args_free` 再 free 一次
- **解决**：`return tool_path_resolve_into(ws, raw, out)` 直接解析进出参单元，中间不留第二种所有权
- **教训**：**跨模块传路径必须「一个单元、一种所有权」；任何 `out` 单元都禁止先装借用串再改指堆块**

#### 12.2.2 红线前缀比对误传工作区长度 → 保护路径静默失效 【已修复】【严重】

- **现象**：探针真在 `tests/expected/` 下写出了文件（当场删除）。`tool_guard_is_protected` 恒返回「不保护」
- **根源**：三连——① `tool_guard_startswith(abs, wn, ws, wn, pre)` 把工作区长度当作绝对路径长度传入，`alen < wlen + plen` 恒成立；② 前缀是**工作区相对**的，拼 `ws + "/" + pre` 时漏了分隔符（`ws == "/"` 时分隔符须为 0，否则出现 `//`）；③ 大小写敏感的挂载可让 `TESTS/expected/` 绕过
- **解决**：改传 `hub_strlen(abs)`；补 `sep` 逻辑；新增 `tool_guard_same_byte` 做 ASCII 大小写无关比对
- **连带裁决**：红线**只拦写**——判定收窄为 `v.risk != RISK_READ`，agent 仍可读 `bootcompiler` 源码做代码审查（需求 12）
- **教训**：**围栏的默认值必须是「不通过」。每条红线都要有一条「文件确实没被创建」的否定断言，光断言返回码 -9 不足以证明拦截生效**

#### 12.2.3 bash 工具退出码与 proc_capture 的 `set -e` 撞车 【已修复】

- **现象**：工作区不存在时 rc=9，被误读成工具自身失败
- **根源**：脚本 `cd ws || exit 9`，而捕获器的 `sh -c` 带 `set -e`
- **解决**：专用码 `TOOL_BASH_RC_NOCWD = 70`，出口映射为 `TOOL_ERR_ARG`

#### 12.2.4 错误码跨族撞号 【已修复】

- **现象**：`ToolResult.code` 只带一个整数，无族字段。预算 `BUDGET_ERR_EXHAUST` 原为 `-1`，与 `TOOL_ERR_NOTFOUND` 同值，模型收到 -1 无法区分「工具不存在」与「额度耗尽」
- **解决**：重划为互不相交的段——`TOOL_ERR_* -1..-9`、`GUARD_ERR_* -11/-12`、`BUDGET_ERR_* -21/-22`、`PATH_ERR_* -31..-36`、`REPLACE_ERR_COUNT -41`、`EDIT_ERR_* -42/-43`
- **教训**：**无族字段的返回码，段位就是文档；新族开工前先查全库占用**

### 12.3 修复成果

- `tests/run.sh` → `PASS=42 FAIL=0`（新增 `tool_path` 26 断言、`agent_tools` 42 断言，三连跑 md5 一致）
- `tests/errors.sh` → `PASS=10 FAIL=0`；`tests/scan.sh` → `files=124 clean=122 total_errors=48`
- `tests/scan.sh` 默认目录末尾原为 `agent`（该路径不存在），**整个 `L6-app` 长期脱扫** → 改为 `L6-app`，新增 17 文件全 OK，基线错误数不变

## 十三、LLM 传输接缝与请求装配（P1c：provider + transport_http + msg_log）（2026-09-22 会话）

本轮把「问模型」从字面量拼串升级为**注册表接缝 + IR 装配 + 读环收发**。定位 1 条 L4 编解码器的真实缺陷、1 项自伤缺陷，另记 2 处刻意的形状偏差。

### 13.1 上游 JSON 的 `\uXXXX` 被解成单个 `?` —— L4 编解码器真实缺陷 【已修复】【严重】

- **现象**：HTTP 联机门禁里模型回的中文正文打成 `[???]`（`已完成` 三字塌成三字节）
- **根因**：`L4-domain/codec/document/json.bs` 的 `json_parse_string` 对 `\u` 只写一个 `63` 再跳过 4 字符，源码注释自陈「`\uXXXX` 简化为占位符（Unicode 还原由扩展模块处理）」——扩展模块从未存在
- **影响面**：凡按 `ensure_ascii` 风格送达非 ASCII 的端点（中文供应商的常见默认），agent 读到的模型输出、再写进工作区的文件内容**全部静默失真**。这是损坏类而非崩溃类，靠自检最难发现
- **解决**：`\u` 解码为 UTF-8（1/2/3/4 字节全档）+ UTF-16 代理对合并；落单高位代理降级 `?`；无法识别的转义按字面量输出（不因一处坏转义毁掉整份文档）。门禁 `json_uesc_flow.bs` 11 断言，含「转义段不得搅乱游标、其后兄弟字段照常解出」
- **教训**：**「简化为占位符」的注释就是没还的债**。编解码器只要允许有损路径，就必须被上层真实数据打过一次——本次是联机门禁暴露的，不是任何单测

### 13.2 重构转义分支时漏推进游标 → 无限写穿 arena 【自伤，已修】

- **现象**：改完 `json.bs` 后连 `{"v":"ab"}` 都 segfault，gdb 显示 `json_put_char(buf=…, w=16788936, c=118)`
- **走过的弯路（记下防重犯）**：先判定为「形参名与调用方局部同名导致槽位别名」的**编译器缺陷**，改掉形参名后"确实好了"——因为同一次编辑里顺手补上了 `JSON_POS = JSON_POS + 1`。同名形参不是缺陷，这个结论作废
- **根因**：把「推进游标」从转义分支的公共出口搬进各分支时，字面量分支漏了一条 → 循环条件永不满足，每轮写一格并 `w+1`，直到写出 arena 边界
- **判据**：从 `when` 各支搬走公共后置动作时，逐支核对副作用；能放一处就不放三处
- **教训**：崩溃比静默写穿好，但 `hub_calloc` 出来的 arena 缓冲**越界写无人看守**（此处按「剩余源长 + 1」分配，输出恒不超过它才有安全性，而这条上界推理必须写进注释——已写）

### 13.3 刻意的形状偏差（相对设计稿 §四）

- `LlmTransportOps.open` 不收 `(host, port)` 两标量，改收 `-> LlmEndpoint` 视图：路径 / 鉴权头 / TLS 开关都是端点事实，塞进标量参数只会变成字符串化配置。一处构造，四处可读
- 温度以百分度整数 `temperature_centi=70` 表达（序列化成 RAW 文本 `0.70`）：I32→F64 的视图字段转换未经检验，不为一个小数开未知路径
- `tool_calls_raw` 的承诺是**语义保真而非字节保真**：解析层重编码一次定稿（`arguments` 作为不透明字符串逐字节保留），回填层一律 RAW 嵌入不再重编码。设计稿写的「原样回填」按此澄清
- 段位：`HUB_LLM_TRANSPORT = 1231`（1225 在 P0 已派给 ModelProfile，传输行顺延而非抢号）
- `LLM_ERR_*` 独占 -51..-58，接 §12.2.4 的段位纪律

### 13.4 本轮成果

- 新模块 4 个：`llm/llm_transport.bs`、`llm/transport_http.bs`（不用 `hub_http_send`：其 recv 缓冲硬编码 8192，`hub_http.bs:298`，半条 JSON 会被解成形状错误）、`llm/llm_provider.bs`、`msg_log.bs`
- 门禁 3 处：`agent_llm_min`（离线 18 断言：注册表查重/缺槽拒登、六种响应形状、装配确定性与转义、回填 RAW、密钥不入错误消息、移交与清理）、`json_uesc_flow`（11 断言）、`tests/agent_http_roundtrip.sh`（127.0.0.1 mock，6 断言：读环、两轮回填、非 2xx→-53、端口未监听→-52）
- `tests/run.sh` → `PASS=44 FAIL=0`；`tests/errors.sh` → `10/10`；`tests/scan.sh` → `files=128 clean=126 total_errors=48`（基线不增）
- `tests/expected/agent_tools.out` 随 §工具 schema 重写为真 JSON Schema 而刷新（OpenAI 兼容端点拒收扁平 `{"path":"必填…"}`）——是**预期变更的记账**，不是回归


---

## 十四、编译裁判与外循环（P1d + P1e：tool_compile + orchestrator）（2026-09-22 会话）

本轮把「模型写完就自报通过」换成代码可判的两件事：一个真跑 `bin/bscc` 的编译裁判，和一个带收尾门的外循环。过程中定位 2 条自有缺陷、1 条两编译器严格度分歧，另记 1 条**不自己动的底层请求**与 6 项刻意偏差。

### 14.1 单轮把「继续」和「收工」都回 0 → 外循环永不退出 【已修复】

- **现象**：P1e 门禁首跑，`t1 verdict=-21 turns=24`（回合额度耗尽），mock 连续 18 轮收到**同一份**请求 —— 模型已经收口了，循环却还在问
- **根因**：`orch_ask` 跑完工具回 `TOOL_ERR_OK`，收尾门放行也回 `TOOL_ERR_OK`；`orch_run` 只分「0 = 继续 / 非 0 = 退出」。收口这一支永远走不到出口
- **解决**：三态三值。`ORCH_AGAIN = 1`（提醒过，继续）、`ORCH_DONE = 2`（放行，收工）、`0`（跑完工具，继续），`orch_run` 显式认 `ORCH_DONE` 出口
- **教训**：「正数 = 跳过/继续」这条库惯例在**需要三种结局**的地方不够用 —— 正数段要按结局逐个编号，不能笼统当成「非失败」。这类缺陷 `--check` 全绿也拦不住，只有跑到额度耗尽才暴露：**闭环门禁必须跑到「自然结束」而不是「跑了几轮没炸」**

### 14.2 `hub_format` 的产物喂给 `tool_heap_free` → `free(): invalid pointer` 【已修复】

- **现象**：compile 工具首跑即在 `free()` abort（§九 的 arena/Tier-2 纪律早就写明，仍然重犯）
- **根因**：一个函数里同时躺着两类串 —— `hub_format(...)` 的 arena 串与 `tool_heap_dup_text` / `tool_sh_quote` / `proc_capture` 出参的堆串，收尾时按「局部变量逐个 free」一把梭
- **解决**：归属写在各自的声明行上（`ws/cc/tg` 堆、本函数释放；`mode/sweep/body` arena、不动）。跨调用要活的那一份**必须**过 `tool_heap_dup_text`
- **判据**：`let x: Ptr = hub_format(...)` 之后绝不出现 `tool_heap_free(x)`；出现即为越界 free，真堆会当场 abort

### 14.3 同一条 const→I64 赋值，bshost 放行、bscc 报错 【本层已规避，底层待统一】

- **现象**：`ToolCtx` 构造里 `wall_ms: BUDGET_DEF_WALL_MS,`（I64 字段接 I32 常量）`bshost --check` 全绿，`bscc --check` 报 E1008「请使用 as 显式转换」；这一行让交叉门禁红了 59 行
- **解决**：改 `wall_ms: BUDGET_DEF_WALL_MS as I64,` —— 按更严的那台编译器写，两门禁同时绿
- **请求**：两编译器对「无显式 `as` 的常量 → 更宽类型字段」应同严同松（总纲 A6：本层只提单，不改编译器）

### 14.4 底层请求（**不改**）：`semacore.bs` 的多行 `when` 使 bscc 无法重建当前编译栈

- **现象**：交叉门禁 10 个文件红 —— `L4-domain/compiler/{semacore,sema,codegen,codegencore}.bs`、`L5-pipe/{compile_pipe,lsp_pipe}.bs`、`L6-app/compiler/{bs_host,bs_lsp}.bs`、`tests/cases/{compile_pipe_drv,pipe_exe_tool}.bs`
- **根因**：`L4-domain/compiler/semacore.bs:205` 把 `when` 的条件续行写成下一行以 `&&` 开头；bshost 前端接受，bscc 词法拒绝
- **连带后果**：`bin/bscc`（09-21 15:45）比 `semacore.bs`（23:11）旧，即**当前 bscc 无法从现有源码重建自身**，这条红不会自愈
- **为什么不动它**：编译器与底座对 agent 层只读（总纲 A6），且改动要重跑逐字节基线，属独立一轮工作
- **本层的绕开方式**：`compile` 工具走子进程调 `bin/bscc`，不 in-process 复用 `compile_pipe`（见 14.5）；因此本门禁**只依赖 bscc 能编自包含的 BS 源**，不依赖它能编 L4 闭包

### 14.5 刻意的形状偏差（相对设计稿）

- **编译走子进程**：三条理由，缺一不可 —— ① 长跑服务不能被模型给的源码打死（`proc_capture` 带 `ulimit -v` + `timeout`，崩了只损失一轮）；② `CompilePipe` 的 import `root` 没有 `..` 逃逸保证，而 `tool_path` 有，进程内编译等于绕过围栏；③ L4 import 闭包当前 bscc 不可构建（14.4）
- **`compile_pipe_cycle_reset()` 不在工具里调**：那是宿主侧**回合边界**的动作（bshost 在响应写完之后才 reset），工具中途 reset 会掐掉同轮其他模块还活着的 arena
- **只开 `check` 与 `c`，明确拒 `exe/jit`**：「跑起来」归 bash 工具 —— 命令正文、限额、cwd 同一条路径，不必再造一个只能跑到结束的产物执行器
- **`emit-c` 的 C 产物一律自造名 `o<seq>.c` 落 `.agent/tmp/` 并扫掉**：盘上模式若把 `.c` 甩在被编文件旁边，「只读工具」就偷偷写了工作区
- **content 模式的诊断前挂一行头**：说明诊断里的 `.agent/tmp/cN.bs` 只是这份内存文本的一次性副本，否则模型会去改一个它从没写过的路径
- **段位**：`CMP_ERR_*` -61..-65、`ORCH_*` -71..-75。L5 的 `COMPILE_ERR_*`（-1..-9）与 `TOOL_ERR_*` 数值重叠，而 `ToolResult.code` 不带家族字段 —— 子进程退出码一律**翻译后**再回，绝不透传

### 14.6 本轮成果

- 新模块 2 个：`L6-app/agent/tools/tool_compile.bs`、`L6-app/agent/orchestrator.bs`；`ToolCtx` 增 `cc @ 80`（SIZE 80 → 88，宿主注入编译器绝对路径），注册表挂载五件
- 门禁 1 新 1 记账：`agent_loop_min`（**真编译**的 6 轮轨迹：内存草稿→编译失败→落盘→文件编译失败→edit 修复→`emit-c` 通过→收口，加 7 类判定 -72/-51/-21/-73/-74/坏参数回灌/配置残缺；含「一次性副本与 C 产物零残留」的否定断言）；`agent_tools.out` 随第 5 个工具刷新（`registered=5` + catalog 一行）
- 收尾门的两条判据各自成闸：改动类目标只叙述 → 两次提醒 → `-72`；只读目标一句结论即放行。前件是 `writes`/`open_writes`，与「编译失败过几次」无关
- `tests/run.sh` → `PASS=45 FAIL=0`；`tests/errors.sh` → `10/10`；`tests/scan.sh` → `files=130 clean=128 total_errors=48`（基线不增）；`tests/agent_http_roundtrip.sh` → `6/6`；交叉门禁 `运行 pass=45 fail=0`，**agent 层与新增用例零红**

## 十五、TLS/加密移植探测（P2a：先摸清坑位，再动手）（2026-09-22 会话）

### 15.1 目标端点实测（`openssl s_client`，只测握手，不发消息）

- **端点**：`https://api.deepseek.com/v1`（`/root/ByteStream/.env` 的 `BYTESTREAM_API_URL`；本轮只读**键名**与 URL，`BYTESTREAM_API_KEY` 的值不外泄、不进代码、不进日志）
- **TLS 1.2 默认即成**：`ECDHE-RSA-AES256-GCM-SHA384`；`-tls1_3` 亦通（`TLS_AES_256_GCM_SHA384`，"No ALPN negotiated"）
- **关键**：`-tls1_2 -cipher AES256-GCM-SHA384` **成功** → 即 `TLS_RSA_WITH_AES_256_GCM_SHA384`（0x009D，G1 里唯一实现的套件）被服务端接受 —— 计划里「先做 RSA-KX，不做 ECDHE」的顺序成立
- `-alpn http/1.1` → `ALPN protocol: http/1.1`（**能协商**，故请求必须带 ALPN；现有 `hub_hs_build_client_hello` 不带）
- 证书链深度 3：leaf `CN=api.deepseek.com` → `TrustAsia DV TLS RSA CA 2025` → `DigiCert Global Root G2`；`Verify return code: 0`；`Secure Renegotiation IS supported`（⇒ 重协商必须**在代码里拒**，不能指望服务端关）

### 15.2 现有 `L4-domain/crypto/` 的真实成分（逐文件核对结论）

**一句话**：这是一副**只有形状的骨架** —— 视图、偏移、注册位齐全，能算的只有 SHA-1（且输出截断）与 FNV/CRC32（非密码学）。**P2 不是「移植 G1 的实现」，是从零建原语 + 复用现成的外壳**。

- **实**：`sha1.bs:14 hub_sha1_hash` 主体（填充/扩展/80 轮）完整 —— 但 `:128-131` 序列化只写到第 17 字节就 `return`，**第 18–19 字节是未初始化内存**（现成的 SHA-1 向量门禁会当场抓住它）；`hub_hash.bs` 的 FNV-1a/CRC32/`hub_key_eq`；`tls_handshake.bs:51 hub_hs_build_client_hello` 的 SNI/named_groups/sig_algs 编码正确；`:157 hub_hs_parse_server_hello`（但只回 `(version<<16)|suite`，`server_random`/`session_id` 丢弃）；`tls_session_ops.bs:98 hub_tls_recv_full` 是真累加读（但 `:106 when rn<=0: break` 把**关连接与出错混为一谈**）；`hub_cert.bs:92 hub_cert_verify_hostname`（**只看 CN**，精确 + 通配后缀）
- **假**（看着能用、算出来无意义）：`tls_handshake.bs:36-37` 随机数是 LCG（`*1103515245+12345`），**client_random 可预测**；`:194 hub_hs_build_finished` 注释即写「固定 12 字节，简化实现」—— 把调用方字节抄一遍；`:178 hub_hs_build_cke` 只 memcpy（**没有 RSA**）；`:190 hub_hs_build_ccs` 只发 1 个载荷字节（**没有 5 字节记录头**）；`hub_cert.bs:56 hub_cert_extract_cn` 在 DER 里裸扫 `85,4,3` 取**最后一次**命中（会命中扩展/属性里的同串字节）；`hub_tls_session.bs:55 hub_tls_session_free` 往**按值拷贝的视图**里写 `s.fd=-1`（改了个副本）
- **幻影**：`hub_ssh_crypto.bs:53 x25519_scalarmult` 阶梯本身完整，但它调的 `fe_*` 全无定义（`util/cryptoext.bs` 不存在）；`hub_ssh_proto.bs` 调 `cryp_aes_set_key`/`rng_crypaesencblk`/`gcm_ghash`/`hash_sha256`/`cryp_random_bytes` 共 8 处（= `tests/scan.sh` 现存的 8 条错，`bug.md:514` 已记）—— 即 **SSH 那条链从来没能编过真密码学**
- **缺**（一样没有，都得新写）：SHA-256/SHA-384、HMAC-SHA256/384、TLS1.2 PRF（`P_SHA384`）+ master_secret + key_block 拆分、AES-256 核心与密钥扩展、GHASH/GCM、RSA PKCS#1 v1.5 加密、大整数与 modexp、ASN.1/DER 解码、X.509 解析（有效期/SPKI/issuer/扩展）+ 签名验证 + 信任库 + 链走、Certificate 消息解析、记录层封包/拆包（AEAD、序列号 nonce、5 字节头读）、alert/close_notify、ALPN 扩展、CSPRNG、服务端 Finished 校验与握手转录哈希
- **网管接缝**：`net_pipe.bs` 有 `NetPipe.handshake_fn@64` / `use_tls@72` 与 `NetProtocolOps` 注册表，但 **`"tls"` 根本不是一个已注册行**；`hub_smtp.bs:64,77` 已经拿 `hub_tls_send/hub_tls_recv` 当**明文**用 → 记录层一旦真起来，SMTP 必须同时改接线，否则它是最先炸的那个

### 15.3 复用的形状与要新增的位（不改已有偏移）

- 直接复用：`HubHeader`（`L1-base/hub_header.bs:28`，32B）、`HubSlice`（`L2-structure/hub_slice.bs:21`，56B）、`HubKey`（`hub_hash.bs:41`，120B，`bits@32 + material HubSlice@64` —— 天生就是 AES 轮密钥的载体）、`HubTlsSession`（`hub_tls_session.bs:27`，72B）、`HubCert`（`hub_cert.bs:19`，120B）
- 必须新增：`HubHashResult.digest` 是 **U32**，装不下 384 位 ⇒ SHA-2/HMAC/PRF 用**新视图**（定长摘要缓冲），不往 `alg` 里塞新 id 冒充 4 字节摘要
- 类型 id 续 `core.bs` 的 8xx 段（现 `HUB_HASH=800 … HUB_TLS_SESSION=803`），并补 `hub_is_*` 谓词与名字表 —— 只加不改
- `HubTlsSession` 没有转录哈希 / 双端随机数 / key_block / 序列号字段 ⇒ 扩在尾部并显式写偏移，SIZE 同步刷新（`ToolCtx` 80→88 的同法）

### 15.4 钉死的最小可行子集（P2 只做这些，多了算失控）

TLS **1.2** + `0x009D TLS_RSA_WITH_AES_256_GCM_SHA384` + `P_SHA384` PRF + ALPN `http/1.1` + 服务端 X.509 链验证（信任库 = `/etc/ssl/certs`）。
**明确不做**：TLS 1.3、会话恢复、客户端证书、重协商（遇到即失败）、ECDSA/ECDHE、压缩、记录层之外的任何扩展。

### 15.5 纪律（沿用 §九，加三条本专项专属）

1. **向量先行**：逐原语一条 `tests/cases/*.bs` + 逐字节 `.out`（NIST/RFC 官方向量），**先红后绿**，不许先写实现再补测试
2. **对拍在中段**：原语绿 → 与本机 `openssl s_server -tls1_2` 握手对拍（消息级可定位）→ 才允许公网冒烟
3. **止损阀**：真做不动就注册 `"relay"` 传输行（本地明文转发到 `openssl s_client`），**绝不为省事放宽 `tool_guard` 或期望文件**
4. 跨模块调用前**全项目检索签名**（幻影 API 是本项目历史第一大坑，§四 的 8 条 SSH 幻影即为此而留）
5. `LlmEndpoint.auth` 与 `Authorization` 值不得进任何诊断、日志、遥测（P1c 的判据在 TLS 层同样成立：握手失败信息里也不能带）

---

## 十六、P2b 摘要层落地记录（2026-09-22 会话）

原语集：SHA-256 / SHA-384（`hub_sha2.bs`）、HMAC（`hub_hmac.bs`）、TLS 1.2 `P_SHA384` PRF（`tls_prf.bs`）、SHA-1 收尾（`sha1.bs`）。四条门禁全部登记且绿。

### 16.1 摘出来的两个真缺陷（都在 `hub_sha2.bs`）

1. **compress 漏了 FIPS 180-4 §6.2.2 步 6**：块尾没把入口状态逐字加回。症状最具欺骗性——**每一条消息都错，且错得完全稳定**，round-0 探针与 python 逐字节一致（证明 K 表、IV、W 扩展、rot、ch/maj 全对），只有整块折叠结束才露馅。修法：池子多开一块 `save` 区（`SHA2_SAVE_OFF = 1120` / 96 字节），compress 进来先 `ptr_memcpy(save, state, 真状态字节)`，末尾 8 字循环 `state[i] = save[i] + state[i]`。
2. **`hub_sha2_final` 的位长高 8 字节没补零**：SHA-384 用 128 位长度字段，旧代码只把零写到 `head`，于是 `zl..zl+8` 留着**上一块的残值**当成位长高位。因此单块消息全对、多块消息全错——最难定位的一类分叉。修法：补零循环下界改成 `zl`，再把 8 字节位长写进 `zl..`。
3. 顺带：`sha2_compress512` 的快照长度一度写成 `SHA384_SIZE`(48)，真状态是 8×8=64 字节 ⇒ 新增 `SHA2_STATE384_BYTES/SHA2_STATE256_BYTES` 两个显式常量，别再拿摘要长当状态长。

### 16.2 `sha1.bs`：输出被截尾

只写到第 18 字节之前，**bytes 18/19 是未初始化内存**（老代码一直没被任何向量压过）。补两行 `ptr_write_u8(..., (h4 >> 8) as U8)` / `(..., h4 as U8)`。唯一调用方 `L4-domain/network/hub_ws_server.bs:151` 已正确 `ptr_free`。教训：**「有实现」≠「有测试」**，一个没进过任何门禁的 .bs 文件按不存在对待。

### 16.3 门禁侧（我自己的错，不是模块的错）

- **期望值凭记忆写了两次**：① 上一轮把 SHA-1 的 RFC 6455 常量记错；② 本轮 HMAC c3 串记错。自此定死规矩（已写进 `L4-domain/README.md`）：**期望十六进制只允许取自 openssl `dgst` / python `hmac` 的实际输出**，一个字符都不许手写。
- `MSG_M896` 写成 98 字符却按 112 校验 ⇒ 读越字符串字面量；`fill_pat(1000)` 应为 `fill_pat(128)`。都是「常量与长度参数分家」的老毛病，改成同一段里成对出现。
- `codes()` 里对同一个 ctx 调了两次 `hub_hmac_free` ⇒ `free(): invalid pointer` / `double free`。**先在模块里加 DBG 打印**，两行相同的 `DBG ctx=…` 直接证明是调用方重复释放，而不是模块内存在管理有问题；修测试、把 DBG 撤掉。判据：**看到崩溃先在两侧都插桩，别默认是自己写的那份实现**。

### 16.4 本轮验证过的 BS 语言事实

| 事实 | 后果/写法 |
|---|---|
| `ptr_add(p, off)` 的 off 要 **I32** | `ptr_add(w, 2 as U64)` 编译失败；`ptr_add(w, 2)` 才对 |
| `hub_format` 的 `%x` **无前导零且把 U64 截到 32 位** | 摘要一律按字节 `%02x` 渲染；`%016x` 打表值看着「像坏了」其实是截断 |
| **没有 `if`** | 表达式型三目不存在，改成 `one_split()` + `when rc == 0 && ... : rc = ...` 一行式 |
| 单行 `when cond: stmt` 合法 | `when i >= total: break` 可以直接写，不必开块 |
| `hub_*` 与 `ptr_*` 同一个 arena | `L1-base/hub_ptr.bs:75-86` 只是薄封装，混用不会双释放，但**释放必须一次** |
| E1018 拒绝编译期移位 ≥ 位宽 | 循环移位一律走变量移位：`(v >> a) \| (v << b)`，`a`/`b` 是运行时算出的 I32 |

### 16.5 回归计数

`tests/run.sh` **PASS=49 FAIL=0**（基线 45，+4 条新门禁）；`tests/errors.sh` 10/10；`tests/scan.sh` files=133 clean=131 total_errors=48（与基线一致，2 个脏文件仍是 §四 那对 SSH 幻影）；`tests/agent_http_roundtrip.sh` 6/6。错误码带新增 `-84 CR_ERR_KEY`（未设密钥就喂/出）。

### 16.6 交叉门禁抓到的自伤：`"\x00"` 字面量

`tests/run.sh` 的默认主力是 `bin/bshost`（`BSCC=${BSCC:-bin/bshost}`），四条新门禁我全部按 bshost 生成与校验，**没在 bscc 侧验过**。`tests/bshost_cross.sh` 立刻抓到：`crypto_sha2.bs:40` / `crypto_sha1.bs:37` 里的 `"\x00"`（本意「空消息」）在 bscc 判 `[E0001] 非法转义序列 '\x'`，bshost 却**静默接受**——同一份语料两套词法器结果不同。改成 `""` 后，两主力的 `--check` 与 `--run` 输出逐字节一致，且与已存期望文件一致。

新增纪律：**`.bs` 用例除了跑 `tests/run.sh`，还要 `bin/bscc <file> --check` 与 `bin/bshost --check <file>` 双双为 0**；bshost 宽容不等于合法。

### 16.7 交叉门禁既有差值（与 P2b 无关，登记不修）

全量 `tests/bshost_cross.sh`：check fail=12 / 运行 fail=2。除去 §16.6 的两条自伤，其余 **10 个文件**是编译器与 LSP 层的既有 bscc/bshost 差值，全部与本轮无关（文件时间戳 2026-09-21，本轮未改）：
`L4-domain/compiler/{codegen,codegencore,sema,semacore}.bs`、`L5-pipe/{compile_pipe,lsp_pipe}.bs`、`L6-app/compiler/{bs_host,bs_lsp}.bs`、`tests/cases/{pipe_exe_tool,compile_pipe_drv}.bs`。
按「本层只提单，不改编译器」记为待提单项，不进 P2 的止损线。

---

## 十七、P2c 分组密码层落地记录（2026-09-22 会话）

原语集：AES-256 单块加密（`hub_aes.bs`）、GHASH + AES-256-GCM（`hub_gcm.bs`）、密码学错误码段收口（`hub_crerr.bs`）。两条新门禁 `tests/cases/crypto_aes.bs` / `crypto_gcm.bs` 登记且绿，两主力逐字节一致。

### 17.1 为什么先把错误码抽出来

`-81 ARG` / `-83 TABLE` 定义在 `hub_sha2.bs`、`-84 KEY` 定义在 `hub_hmac.bs`，AES 又要新增 `-85 AUTH`。三个模块各持一段同带常量，撞号只是时间问题（`-82` 与 `-83` 只差一位，肉眼对不出来）。抽成 `hub_crerr.bs` 单点持有 `-81..-85`，其余模块只 import。`-85 AUTH` 不能并进 `-81 ARG`：**调用方对二者的处理相反** —— 认证失败要丢记录继续走，参数错是编程错误必须响。这条判据写进了 `hub_crerr.bs` 的头部，否则下一个人一定会「简化」。

### 17.2 AES 模块自身的两个缺陷（都是编辑时丢行 / 索引写错）

1. **`hub_aes256_encrypt_block` 丢了 `ptr_memcpy(st, input, 16)`**：改函数时把状态装载那行删掉了，症状是**任何明文都得到同一条密文**（工作区留着上一块的残值）。这类错不需要向量就能看出来，但只有向量能定位到「装载」而不是「轮函数」。
2. **密钥编排的内层循环把四个字节全写到 `ptr_add(rk, i)`**：正确写法是 `ptr_add(rk, i + j)`，错写后「最后一笔覆盖前三笔」，`w[8]` 读回 `9f000000`（只剩最高字节的 `9f`）。**每个字只有最低位留痕**是这个错的指纹。
3. 期望值又凭记忆抄错两处（`67e1c3fc` / `e73a78a8`，真值 `a573c29f` / `6d68de36`）。这是同一失败模式的第三次，处置方式也定死了：**打表类常量一律由脚本打印后整段粘贴**，人只核对长度。S 盒本身是算出来的（GF(2^8) 求逆 + 仿射），且用 python 侧两次自伤验证了这份推导可信——仿射位移写成 1..7（真值 1,2,3,4）→ 表里只剩 `0x63/0x9c`；最后一轮误做 MixColumns → KAT 对不上。

### 17.3 GCM 的三个缺陷全是设计级的，不是笔误

1. **慢通道多补一块零**：`hub_gcm_set_iv` 里手写 `pad = (16 - ivlen%16)%16` 再吞一块全零，可 `gcm_ghash_bytes` 本来就把末块补零了 ⇒ 8 字节 IV 的 `J0` 被 GHASH 了两次补零。修法是删掉显式 pad，补零只归「残块通道」一处管。
2. **每次调用各自补零**（最要紧的一条）：旧 `gcm_crypt`/AAD 路径把「这一次调用的尾巴」当「整个段的尾巴」补零，于是**分段喂入 ≠ 一次性喂入**，且单看每一步都自洽。`stream()` 门禁（AAD 切 7+13、明文切 5+23+32，必须复现一次性 seal 的 ct/tag）就是为钉这个而存在的。修法：`apart`/`dpart` 两块残块缓冲跨调用携带，**只有段尾切换与出标签时 `gcm_part_flush` 才补零**。
3. **长度域写成 `ivlen * 64` 而不是比特数 `ivlen * 8`**：消息侧写的是 `alen * 8`（对的），IV 侧写成 ×64，症状是**只有慢通道两条向量散掉、快通道六条全绿** —— 因为快通道根本不经过这段代码。分叉只出现在某个分支上时，先把那一条分支的代码单独读一遍，别去怀疑公共路径（GHASH/域乘当时都是绿的）。
4. 顺带的口径统一：计数器不再维护游标 `cb`，而是**由已喂字节数现推**（第 g 组低 32 位 = `be32(J0,12) + 1 + g`）。游标写法把「块边界」记在自己身上，一旦允许分段喂入就会把同一段密钥流重发一次 —— 那正是 GCM 最致命的失效模式，而且它上面的 2、3 两条错都是它的同族。上限用 `((1 as U64) << 32) - 1` 表达，因为 BS 的整型字面量按 I32 解析，`4294967295` 写不出来。

### 17.4 门禁登记前的一次「差点改错期望值」

`g8` 的标签当时看着与 pycryptodome 不符，我准备重钉。实际是**我复核脚本里把 16 字节明文写成了 `'00'*32`（32 字节）**，前 16 字节密文恰好相同（密钥流与长度无关），只有依赖长度的标签不同。用 `cryptography`（OpenSSL 后端）二次复算，与已登记常量逐字节一致 ⇒ 期望值本来就是对的。新增纪律：**复核脚本必须打印明文长度并与门禁里的 `plen` 对上**；两独立实现一致时，错的一定是第三个口径（也就是我的临时脚本）。

### 17.5 本轮验证过的 BS 语言事实（接 §16.4）

| 事实 | 后果/写法 |
|---|---|
| **`fn` 参数列表不能跨行** | 换行续写时解析器对每个后续形参报 E1005「未定义的标识符」，看着像少 import；一律单行 |
| **布尔表达式不能跨行** | bscc 报「语法错误: 意外的 token 换行」，bshost 报「cannot use local functions」——两主力错误完全不同，同一根因；条件一律单行，长了拆中间 `let` |
| E1018 还管字面量移位 | `225 << 56` 拒编（I32 只 32 位），写 `(225 as U64) << 56` |
| 视图字段赋值要显式 cast | `v.fin = 0` 编不过，`v.fin = 0 as U8` / `v.alen = 0 as U64` |
| `ptr_read_u8(p)` 只接一个指针 | 取第 i 字节一律 `ptr_read_u8(ptr_add(p, i))`；返回值是 U8，字节运算先转 I32 再 `as U8` 写回 |
| 计数可以挂在缓冲尾巴上 | 残块缓冲开 20 字节：`[0..16)` 数据 + `[16..20)` 计数，`gcm_absorb` 只认一个指针参数，避免「两份状态各说各话」（`ptr_read_u32/ptr_write_u32` 直接可用） |

### 17.6 本轮不给 AES/GCM 上下文挂 8xx 类型 id 的理由

`core.bs` 的 800..803 服务的是**带 Hub 统一头部的对象**（`HubHashResult`、`HubKey`、`HubCert`、`HubTlsSession`），要进 `hub_is_*` 与名字表，跨模块传递时靠 id 认脸。`HubAesCtx` / `HubGcmCtx` 与 `HubSha2Ctx` / `HubHmacCtx` 同族：只在 crypto 层内部流转、生命周期由 `*_new/_free` 钉死、没有头部也没有跨层身份需求。硬塞 id 只会得到「有 id 但没人校验」的第二份影子登记。§十五 里那句「类型 id 续 8xx 段」留给真的 Hub 对象（记录层/会话）落地时执行。

### 17.7 回归计数

- `tests/run.sh` 全量 **PASS=51 FAIL=0**（基线 49，+`crypto_aes` +`crypto_gcm`）；`BSCC=bin/bscc tests/run.sh crypto_` **PASS=5 FAIL=0**（五条摘要/分组门禁在 C 侧引导器上输出与 bshost 逐字节一致）。
- `tests/errors.sh` 10/10；`tests/scan.sh` files=136 clean=134 total_errors=48 —— 脏文件仍是 §四 那对 SSH 幻影，错误总数与基线相同（未新增结构违例）。
- `tests/bshost_cross.sh`：check pass=279 fail=10 / emit-c pass=279 fail=10 / **运行 pass=51 fail=0**。10 个 fail 全部落在 §16.7 登记的那 10 个编译器/LSP 文件上（每个贡献 check + emit-c 两行），本轮三个新文件与两条新门禁三轴全绿。
- 错误码带：`-81..-85` 单点收口在 `hub_crerr.bs`，本轮新增 `-85 CR_ERR_AUTH`；`hub_sha2/hub_hmac` 的本地定义已删（行为与输出未变，四条旧门禁期望文件一字未改即通过）。
- `L4-domain/README.md` 密码学表已加 `hub_crerr.bs` / `hub_aes.bs` / `hub_gcm.bs` 三行，并把「已按此落位」的范围从摘要扩到摘要 + AEAD。

---

## 十八、P2d 大数层落地记录（2026-09-22 会话）

原语集：无符号大数算术（`hub_bn.bs`）—— 字节↔limb 装卸、比较、加减、乘法、Knuth D 带余除法、模乘、模幂。门禁 `tests/cases/crypto_bn.bs` 已登记且绿（35 行输出，含 240 例恒等式扫描），两主力 `--check` 干净、`--run` 逐字节一致。**RSA（`hub_rsa.bs`）本轮未落地。**

### 18.1 编译器缺陷提单（**只提单，不改**）：除数为运行时表达式时，U64 的 `/` 与 `%` 编成有符号除法

三行探针，两主力同结果（python 为 `2^63+100`）：

| BS 表达式 | 除数形态 | 期望 | bshost | bscc |
|---|---|---|---|---|
| `num / 3` | 字面量 | `3074457345618258636` | ✅ | ✅ |
| `num / d` | 运行时 U64 = 3 | `3074457345618258636` | ❌ `15372286728091293047` | ❌ 同左 |
| `num % d` | 运行时 U64 = 3 | `0` | ❌ `18446744073709551615` | ❌ 同左 |

`--emit-c` 里两条通路长得不同，这就是分界：

```c
/* 字面量除数：无守卫、原类型，正确 */
unsigned long long q = (BIG / 3);

/* 运行时除数：除零守卫把两个操作数都降到 long long */
unsigned long long __bs_ret_0 = (({ long long __bs_dv1 = (long long)d;
    __bs_dv1 == 0 ? (abort(), (long long)0) : ((long long)(num) / __bs_dv1); }));
```

**缺陷不在「无符号除法」，在那个为了做除零判断而插入的类型降级**：`(long long)` 对 < 2^63 的值保值 ⇒ 只有被除数 ≥ 2^63 才露馅，余数那一条则是 `-1` 的补码形态。移位不受影响（`<<` / `>>` 实测按无符号降级）。既有代码里 U64 除法本来就稀少，`hub_gcm.bs:358` 的 `v.dlen / GCM_BLOCK` 被除数是长度（远小于 2^63），属 benign —— 所以这个坑一直没人踩到。

为什么必须提单而不能当噪音：Knuth D 的 `q̂ = (un[j+nd]<<32 | un[j+nd-1]) / d[nd-1]` **一定**撞得到被除数 ≥ 2^63 —— 归一化把除数最高 limb 顶到 bit31，正是为了让「商估计最多修正两次」那条正确性证明成立。换句话说，这一层最核心的那个除法与这条降级是正面冲突的，调参数绕不开。

请求：除零守卫保持操作数的原类型（无符号就走无符号 `/`，只保留 `d == 0` 分支），并让 `/` 与 `%` 共用同一个守卫；两侧（libtcc jit 与 C 引导器）词法/语义口径一致。

本层规避：`hub_bn.bs` 新增 `bn_divrem64(num, d)`（逐位恢复，64 轮只用加减/移位/比较），只服务「除数恒为一个 32 位 limb」这一种输入（`bn_div_small` 与 `bn_div_knuth` 两处调用）。提单落实后删掉它，恢复直接写 `/`。

### 18.2 `hub_bn` 的四个缺陷 —— 一次写完五百行的代价

1. **`bn_addback` 少了 `i = i + 1`** ⇒ 商修正分支一进就是死循环。定位法：`ps -o pid,etime,pcpu,rss,args -C bshost` 看到 99.5% CPU；但**输出一行都没有**，因为 stdout 接管道时是全缓冲 —— 挂住的运行必须把输出重定向到文件，才看得见「已经跑到哪」。
2. **`bn_shiftr` 的跨 limb 进位取错了半边**：写成 `carry = v >> inv`（本 limb 的高位），应是低 `bits` 位 ⇒ `lowmask = (1 << bits) - 1`、`carry = v & lowmask`。为何只错一半：`bits == 0` 时两种写法同值，而归一化的 `sbits = 32 - bn_top_bits(d)` 恰好在「除数最高 limb 本来就顶满」时取 0 —— 于是只有一部分除数露馅。**这类「只在一部分输入上错」的缺陷，钉死向量盖不住**（见 18.3）。
3. **`hub_bn_to_be` 静默截断**：容量判据写成 `bn_len(p) > (n + 3) / 4`，于是 15 字节缓冲装 16 字节的值被判「够」，最高字节悄悄丢掉。改成按值判：`hub_bn_bits(p) > n * 8` → `-86`。这正是 `hub_bn.bs` 判断 4 要防的那一类 —— 截断过的 RSA 密文就是一条长度正常的密文，比报错难查一百倍。
4. **`bn_submul` 的借位没并进乘积**：旧式 `prod = qh*d[i]`、`t = u - (prod & LO32) - borrow`、`borrow = prod >> 32`。当 `prod & LO32` 与 `borrow` 同时接近 β-1 时，`t` 需要两次 `+β` 才归正，而代码只加一次 ⇒ 借位丢失。症状是**商的高位全对、尾巴偏大**（`q̂` 偏小到需要 addback 却没能补回来）。正确式：先 `prod = qh * d[i] + borrow` 再拆高低半，于是 `t ≥ -(β-1)` 一次 `+β` 可证够用、`borrow = (prod >> 32) + (t < 0) ≤ β-1` 也可证。改后拿 4784 组随机 `(qh, d[i], borrow)` 与 python 对拍，0 失配。

第 1、4 两条在 python 里预演的那份 Knuth 模型上**都复现不出来**（模型是先写对、再翻译成 BS 的，翻译本身才是新缺陷源）。所以「先在 python 里跑通再翻」绝不等价于省掉 BS 侧门禁。

### 18.3 门禁形态：恒等式扫描补钉死向量的盲区

钉死的五条除法用例全绿之后 `modexp` 依然错 —— 挑的向量太规矩。补一层**不依赖第三方基准的恒等式扫描**：240 组确定性伪随机（glibc LCG 常量、模 2^31-1、seed 固定）`a`（1..9 limb）与 `d`（1..min(len(a),5) limb），逐组测 `rc == 0` ∧ `q*d + r == a` ∧ `r < d`。「期望值只能取自第三方」那条纪律管的是十六进制常量，恒等式自洽不需要基准，因此这一层不违纪律，且**恰好抓到 18.2 的第 2 条**：钉死向量里没有一条是「商很长、错在尾巴」的形状。输出只打印 `sweep n=240 bad=0 ok=1`，失败最多回显三例详情 —— 期望文件不能被随机性写花，所以随机只在**用例内部**成立，落进期望文件的只有汇总。

### 18.4 期望值：又是我的手误（本专项累计第六、七例）

- `e.big`（`base >= m` 那条）的期望值是上一轮**凭记忆编的**，从没喂过 python。本轮换成 python 实算的 `1f15d00e9f3c5593bc3ebe6c0e8aa2e5` 才登记。
- `V_DR3` 抄错（写成 `6000…181d`，真值 `c000…3039`）。这一次是**门禁先红、python 复核证明错的是常量**；§17.4 那次方向相反（门禁其实对、我复核错）。两条合起来的规矩：门禁红字与复核脚本必须有一方打印**完整的输入与输出**，否则「谁错」根本判不了。
- 复核脚本自己也贡献过两条假警报（把 `V_MUL` 的模数误写成 `MM` 自身、`R3` 手推错），所以脚本要打印中间量，不能只 print 一个 `ok/mismatch`。

### 18.5 本轮验证过的 BS 语言事实（接 §16.4、§17.5）

| 事实 | 后果/写法 |
|---|---|
| **BS 函数名直进 C 符号表** | 门禁辅助函数叫 `div` → bshost 报 `<string>:37: error: incompatible types for redefinition of 'div'`、`jit 失败 (rc=-6)`。C 标准库名（`div` / `exit` / …）一律避开；本轮改名 `dv` |
| 运行时除数的 U64 `/`、`%` 有符号降级 | 见 18.1；本层走 `bn_divrem64` |
| `4294967295` 写不出字面量 | β-1 只能 `const BN_LO32: U64 = ((1 as U64) << 32) - 1` |
| `&&` 的短路性未定 + 乘积会回绕 | Knuth 的 `qh < β` 与 `qh*d2 <= est` 不能合成一个条件表达式，拆成两条 `when` 一次只测一件事 |
| 挂住时管道全缓冲 | `... | tail` 看不到任何已打印行；重定向到文件才能定位卡点 |

### 18.6 回归计数

- `tests/run.sh` 全量 **PASS=52 FAIL=0**（基线 51，+`crypto_bn`）；`BSCC=bin/bscc tests/run.sh crypto_` 六条密码学门禁输出与 bshost 逐字节一致。
- `tests/errors.sh` 10/10；`tests/scan.sh` files=137 clean=135 total_errors=48 —— 与基线同（2 个脏文件仍是 §四 那对 SSH 幻影），未新增结构违例。
- `tests/bshost_cross.sh`：**check pass=281 fail=10 / emit-c pass=281 fail=10 / 运行 pass=52 fail=0**。三个数各比基线（279/279/51）多出本轮的两个新文件与一条新门禁，且**三轴零新增失败**；10 个 fail 仍全部落在 §16.7 登记的那 10 个编译器/LSP 文件上。`hub_bn.bs` 与 `crypto_bn.bs` 在两主力的 `--check`、`--emit-c`、运行时输出上完全一致 —— 18.1 那条缺陷是**两主力共有**，交叉门禁对这类「两侧同错」无能为力，只有对拍第三方能抓到。
- 错误码带：`-81..-86` 单点收口在 `hub_crerr.bs`，本轮新增 **`-86 CR_ERR_SIZE`（容量不足，绝不静默截断）**；`hub_bn.bs` 里所有「装不下」都回它，所有「形状不合法/除零/a<b」回 `-81`。
- `L4-domain/README.md`：密码学表加了 `hub_bn.bs` 一行、`hub_crerr` 的码段改成 `-81..-86`、「真实现」范围从摘要 + AEAD 扩到摘要 + AEAD + 大数，并把 18.1（禁写运行时 U64 `/`）与 18.3（含除/移位/进位的模块默认配恒等式扫描）两条写进门禁纪律段。

### 18.7 RSA 落地（同轮之后半）：三个坑，其中一个又是「只有第三方能抓」

模块 `L4-domain/crypto/hub_rsa.bs`（公钥模幂 + EME/EMSA-PKCS1-v1_5），门禁 `tests/cases/crypto_rsa.bs`。

1. **EM 少写最前面那个 `0x00` 字节 ⇒ 全层错，而自己验自己全绿。** 按 `02 || PS || 00 || M` 手搭 EM，PS 就多一字节（206 而非 205）、EM 最高字节成了 `02`。这条错误 EM 公钥运算后**仍然得到一条 256 字节的正常密文**，python 的 `pow(c, d, n)` 往返也"对" —— 因为往返两边用的是同一条错 EM。抓它的是 `cryptography` 与 pycryptodome **同时**拒绝解密。所以门禁里三条并存：`ec.ct`（第三方口径实算的密文，钉**口径**）、`ec.em`（`encrypt` 输出 == 对同一 EM 直接做公钥运算，钉**构造一致性**）、`ec.emhex`（EM 逐字节钉死，钉**布局**）。单留 `ec.em` 那种自证恒等式，坑 1 一定溜过去。
2. **`openssl pkeyutl` 不认 PKCS#1 v1.5 填充**：3.0.2 上 `-pkeyopt rsa_padding_mode:pkcs` 直接 `unknown padding type`（加、解密两侧都是）。要原始公钥运算用 `rsa_padding_mode:none`；要 v1.5 的第三方口径只能退回**已弃用但仍可用**的 `openssl rsautl -encrypt/-decrypt -pkcs`。别把某个子命令的沉默当成协议事实，也不要因为 CLI 报错就去找"更新的写法"当基准。
3. **想从密文反推 EM 来核对布局是死路**：那一步需要私钥指数 `d`。我拿 `pow(ct, e, n)` 找零分隔字节，找了一圈才意识到自己走的是加密方向。核对布局的正路是**正着搭一条 EM 并把它 hex 钉进门禁**（就是 `ec.emhex`）。

顺带顶回一条错误怀疑：`hub_bn` 的 2048 位模幂在门禁里整跑 0.6 秒，RSA 门禁 0.87 秒跑完 6 次模幂 —— 「这个复杂度在 jit 上怕是要跑几分钟」是感觉，`time` 一下就是事实。慢的判断要用数字顶回去，否则会在不需要优化的地方动刀。

**新验证的 BS 语言事实（接 18.5）**：`loop:` 的出口**只有 `break`**。写成

```bs
loop:
    when i < n:
        body
        i = i + 1
```

条件变假后并不退出，只是不再执行 body，于是原地永久转圈。我在 `hub_rsa_pub_bits`（跳前导零）与 `hub_rsa_verify`（两个累加异或循环）里各踩一次，症状都是**零输出 + 100% CPU**：每行输出上千字符，4KB 缓冲一次都没刷，所以连"跑到哪了"都看不到，只能靠 `ps -C bshost` 确认还活着。正确形状一律写成先测越界再 `break`：

```bs
loop:
    when i >= n:
        break
    body
    i = i + 1
```

另：`hub_format` 的 `%.48s` 精度写法未经验证，本层不用 —— 红字一律打印**完整**实算与期望值，与 18.4 那条规矩同向。

### 18.8 回归计数（RSA 之后）

- `tests/run.sh` 全量 **PASS=53 FAIL=0**（基线 52，+`crypto_rsa`）；`BSCC=bin/bscc tests/run.sh crypto_` 七条密码学门禁全绿，输出与 bshost 逐字节一致。
- `tests/errors.sh` 10/10；`tests/scan.sh` **files=138 clean=136 total_errors=48** —— 只多了 `hub_rsa.bs` 一行，未新增结构违例。
- `tests/bshost_cross.sh`：**check pass=283 fail=10 / emit-c pass=283 fail=10 / 运行 pass=53 fail=0**，三个数分别比 18.6 的基线多出本轮的 `hub_rsa.bs` + `crypto_rsa.bs` 与那条新门禁，**三轴零新增失败**；10 个 fail 仍全部落在 §16.7 登记的那 10 个编译器/LSP 文件上。
- 新增错误码：**无**。RSA 层只复用 `-81 CR_ERR_ARG`（调用方递错东西、PS 含 0x00）、`-85 CR_ERR_AUTH`（内容类失败全合并）、`-86 CR_ERR_SIZE`（输出缓冲差一字节）。
- `L4-domain/README.md`：密码学表加 `hub_rsa.bs` 一行，「真实现」范围从「摘要 + AEAD + 大数」扩到再加 **RSA 公钥侧**，坑清单从两条升到三条（新增 ③「自证恒等式钉不住两边同错的构造」），并把 `loop:` 只认 `break` 这条语言事实记在段末。


### 18.9 P2e-1 DER 读取器（`hub_asn1.bs`）：基准太宽、口径不对齐、以及两条只有第三方能抓的缺陷

模块 `L4-domain/crypto/hub_asn1.bs`（严格 DER：TLV 走法 + OID/小整数/时间取值，只回偏移不复制字节），门禁 `tests/cases/crypto_asn1.bs`，期望文件 `tests/expected/crypto_asn1.out`。

1. **长形长度的头部少算 `nb` 字节** —— `p` 停在长度字段**中间**就开始算 `hdr/voff`，于是 `30 82 01 33 …` 报 `hdr=2`（真值 4）、`voff=2`（真值 4），值域整体前移两个字节。短形（`nb=0` 路径）完全正确，所以「一条 2 字节的 `04 00`」和「五棵 openssl 推出来的树」全绿。露馅的是 python 新造的那棵 **311 字节**树：两字节长度字段才把「少算 `nb`」放大到可见。修法是在累加循环之后 `p = p + nb`，让短形与长形共用同一条「值域上界 = `end - p`」判据；回归位是 `FB_HEX`/`FB_WALK` 与 `NF_HEX`（声明 512 只有 3 字节可读）。**这条与 §18.3 同型：只有把基准的输入范围推到「多字节字段真的多位」那一档，缺陷才存在。**
2. **`hub_asn1_uint` 的前导零判据过严**：写成「`n > 1` 且首字节 `00` 就拒」，于是 `00 80`（= 128）与 `00 ff ff`（= 65535）被拒。DER INTEGER 的规矩是**次字节符号位为 1 时那个 `00` 是必需的**，其余才是多余填充。正确判据 `b0 == 0 && (b1 & 128) == 0 → 拒`；顺手删掉一根永不成立的 `b0 == 255` 分支（它与「首字节符号位为 1 → 负数」那条互斥）。抓它的还是 openssl：`00 80` 是它自己给 128 编出来的形状。
3. **表的口径：`join(';')` 与「逐节点 `;` 结尾」不是一种东西。** 11 条走法全报 `ok=0`，而红字里两串肉眼**完全一样**。加了一段 `FIRSTDIFF@%d got=%d want=%d` + 两条长度，才看到 68 对 67、多出的那个字节是 59。这类差一在 `%s` 打印下不可能靠看发现 —— **比对字符串的门禁必须同时打印两侧长度**。
4. **「openssl 能读」不是合法 DER 的证据**（详见 `L4-domain/README.md` 门禁纪律段末）。十六个负例里有六条 `asn1parse -inform DER` 与 `x509 -inform DER` 都 rc=0：不定长、`30 81 03` 非最小编码、`30 83 00 00 03` 前导零、尾部多余字节、`30 81 00`、裸 `00 00`。这六条是本层**独立主张的严格性**，门禁里以 `st.selfclaim n=6 want=6` 显式登记为绊线：以后谁以「openssl 也接受」为理由放宽判据，这一条先红。同理，工具比判据宽的时候，期望值只能取自**更严**的那一侧。
5. **扫描器自己的构造器也有 bug**：`sweep()` 的长度编码器对 `wantlen >= 256` 仍写 `81 XX`（262 → 6），于是报 bad=1119。改三段式（短形 / `81` / `82`）后 5687 例全过。**恒等式扫描不自带正确性**，它只是把「实现 vs 构造」这两侧的自洽钉住，构造器错了它就是错的一致。

**新验证的 BS 语言事实（接 18.5、18.7）**

| 事实 | 写法/后果 |
|---|---|
| `let x: Ptr = 0` 被拒 | `[E1008] 类型不匹配 … 表达式 as Ptr`；零指针一律写 `null` |
| 递归可用 | `walk()` 自递归下降子树，bshost 与 bscc 两侧都正常 |
| 别名 + 字段访问的借用检查比想象中宽 | `let tp: Ptr = &t as Ptr` 之后继续 `t.hdr` 读、以及一次调用里同时递 `&x as Ptr` 与 `&y as Ptr`，两主力都接受（未验证是否"应该"接受，别把它当契约） |
| `view` 变量给真栈存储 | `let t: Asn1Tlv` + `&t as Ptr`，按**声明偏移**读回每个字段成立（这也是判据「只回偏移」敢用栈上节点的实测前提） |

**回归计数与一处必须纠正的旧数**：`tests/run.sh crypto_asn1` PASS=1；`hub_asn1.bs` 与 `crypto_asn1.bs` 在两主力 `--check` 干净、`--run` 输出逐字节一致（bscc 侧多一段编译日志，取运行时输出要按 `--- 运行输出 ---` 切）。**但本轮顺带跑全量时数到的是 PASS=46 FAIL=8，与 §18.6/§18.8 登记的 52/0、53/0 对不上，`scan.sh` 也变成 files=136 clean=127 total_errors=2012（原 138/136/48）。** 差的 8 条全在 media/font/png 家族（`T mut` 语法迁移遗留，见 §11.1），文件 mtime 与门禁二进制都证明与 crypto 无关；8 个失败按用户明确指示**本轮不处理**。因此 18.6 / 18.8 的那三个基线数**此后不可再被继承**，后续回归以 **46/8 与 136/127/2012** 为新基线（含新密码学门禁），并在 media/font 那批补完 `mut` 迁移后重测。（这条新基线本身也已被 §二十七之后的 G1–G5 批次推翻：`mut` 迁移补完之后全量重新回到 FAIL=0，本轮末的实测数见 18.10。）

### 18.10 P2e-2 证书字段定位（`hub_x509.bs`）：一个「值域起点 ≠ 节点起点」的口径，连着吃掉两个函数

模块 `L4-domain/crypto/hub_x509.bs`（把一张 DER 证书走成 128 字节栈上视图，十一判据见该文件头），门禁 `tests/cases/crypto_x509.bs`（127 行输出），取证字节与**全部考卷**由 `tests/pki_gen.py --emit` 生成为 `tests/pki_fx.bs`，期望文件 `tests/expected/crypto_x509.out`。

1. **`hub_x509_name_attr` 对每一张真证书都回 -87。** 视图里 `iss_off/iss_len` 存的是 Name 的**值域**（第一个 RDN 的 `SET` 所在），而函数把它当 Name 节点：`hub_asn1_read(der, off+len, off, &top)` 于是读出那个 SET，再拿 `top.tag != SEQUENCE` 一判，全部证书当场死亡。修法是删掉那一层假想的包装，直接在 `[name_off, name_off+name_len)` 上迭代 RDN。
2. **`hub_x509_pubkey_rsa` 对每一张真证书都静默回 `null`。** 同一处口径错的第二个受害者：从 `spki_off` 重走一遍读到的其实是 `AlgorithmIdentifier`，于是 `child_at(...,0)` 拿到 OID、`tag != SEQUENCE` 判据失败、函数返回 0 —— 调用方看到的只是「这证书没有 RSA 公钥」。这条尤其阴：**它连错误码都不给**，链验证阶段的症状会是「验签失败」，指回来的怀疑方向是签名而不是公钥。
3. 两条同因，所以合并成**判据 11**写进模块头：视图字段一律是值域，凡是只想拿某个 `*_off/*_len` 做比对的场合走新的**按值域**接口 `hub_x509_oid_at(buf, off, len, hexs)`，不去合成 `Asn1Tlv`（`hub_x509_oid_is` 改成它的一层皮，nibble 循环只有一份）。`pubkey_rsa` 顺势整个搬到视图字段上：`key_off` 已经跳过 unused-bits 那一字节，`[key_off, key_off+key_len)` 正好是 `RSAPublicKey` 那串 DER，不再从 `spki_off` 往下走。
4. **1 与 2 都是「早就存在、但 `--check` 那一关看不见」的缺陷** —— 语法干净、类型干净、`parse` 本身也一直是绿的，因为没有任何测试调用过取值路径。这轮能被抓住纯粹是因为考卷里除了 `parse` 还钉了**三条独立重新实现的走法**（扩展表 / SAN GeneralName / `find_ext` 命中表）与公钥的 `nbits/nlen`。判据写进 `L4-domain/README.md` 的门禁纪律：只测「解析成功」的证书门禁等于没测。
5. **顺手补的一条严格性**：`RSAPublicKey` 之后不得有尾巴（`next != key_off+key_len` 就回 0）。同一串字节能解析出两把不同的键就是可延展性，而它的症状是偶发验签失败。
6. **第三个发现不是缺陷，是「谁拥有这条严格性」**：`mbool01`（关键扩展的 `BOOLEAN = 0x01`）期望 -87，实测 `parse` 回 0。原因在判据 5/10 —— `parse` **不打开扩展体**，DER 的 BOOLEAN 只认 `00/FF` 那条住在 `find_ext` 里。所以门禁的判据不能是「parse 必须失败」，而是「这条畸形势必须被本层某处拦住」，与 §18.9 之 4 对 crypto_asn1 定的「整棵树必须被拒绝而非 read 必须失败」完全同型。落法：`pki_gen.py` 里加 `REJ_AT`（默认 1=parse，`mbool01`=2=find_ext(BC)），emit 出 `PKI_<M>_AT`，门禁按这个数分发探针。以后新增破坏样本必须先回答「拦住点在哪个函数」，而不是让考卷默认全都该 parse 拦。

**证据链（本轮把「改考卷」这条路收窄到只剩一个入口）**：`pki_fx.bs` 里 21 个 fixture 的字节与 8×7 张考卷（EXP 整行 / EXT / GN / FND / ISS / SUB / PUB）+ 13 组破坏样本元数据**同批生成**，门禁文件里一条期望字面量都没有手抄；生成它的那套 python walk 在 `--emit` 之前逐节点对过 `openssl asn1parse`（`verify_with_openssl`），口径不对脚本自己炸。13 个破坏样本里有 **11 个 openssl 自己收得下**，以 `xr.selfclaim n=11 want=11` 登记为本层独立主张的严格性绊线。代价是 `pki_fx.bs` 有 38 KB（38439 字节、151 条 const），但它一次生成、只读不改。

**新验证的 BS 语言/接口事实（接 18.5、18.7、18.9）**

| 事实 | 写法/后果 |
|---|---|
| `hub_asn1_read(buf, off+len, off, &t)` 读到的是**该区间的第一个孩子** | 不是「off 那个字段所属的节点」。任何存了值域偏移的结构体都会撞上这一条（本层两次），而且**不崩** |
| `hub_rsa` 没有暴露指数的取值函数 | 公钥考卷只能钉 `nbits/nlen`；`elen` 要进考卷得先给 `hub_rsa` 加接口，不在门禁里伸手进 DER 头部 |
| 一次 `hub_format` 递 29 个 `%d` 两主力都对 | 我原以为变参有上限、把 `vfmt` 拆成 4 段（6/8/7/8），当场拿一个 29 参数的探针问过 `bshost`/`bscc`：**没有上限**，拆段纯粹是为了让 BS 侧的字段分组和 python `exp_line` 的分组逐段对得上（对不上时红字能直接指出是哪一段），别把这条当语言限制写进别处 |

**回归计数**：`tests/run.sh crypto_` **PASS=9 FAIL=0**；全量 `tests/run.sh` **PASS=76 FAIL=0**（基线 75，+`crypto_x509`）；`BSCC=bin/bscc tests/run.sh` **PASS=76 FAIL=0** —— 两主力对全部 76 条逐字节一致，本轮首次在**新增**门禁上直接拿到 bscc 绿。同一二进制连跑两次输出 `cmp` 相同（无地址/时序泄漏进考卷）。
**改考卷声明**：只**新增** `tests/expected/crypto_x509.out`（127 行，由实跑绿输出落盘），未修改任何既有期望文件；`tests/pki_fx.bs` 是新生成的 fixture 而非期望。另登记一条：`L4-domain/crypto/hub_cert.bs` 是旧移植件（朴素 DER），`hub_x509.bs` 是它的替代者，P2f 之后的 TLS 代码**不得** import `hub_cert`。

---

### 18.11 P2e-3 主机名判决（`hub_host.bs`）：基准工具的「退出码不是判决」，外加一整套可判别格

模块 `L4-domain/crypto/hub_host.bs`（八判据见该文件头），门禁 `tests/cases/crypto_host.bs`（96 行输出），考卷仍由 `tests/pki_gen.py --emit` 生成，期望文件 `tests/expected/crypto_host.out`。

1. **`openssl x509 -checkhost` 无论配不配都返回 rc=0**，判决只写在 stdout：`Hostname X does match certificate` / `does NOT match certificate`。我按 `hub_asn1` 那层的经验（`asn1parse`/`x509` 确实用 rc 表态）写了 `return 1 if rc == 0 else 0`，于是**五张证书的全部格子一律被判成「匹配」**，考整张主机名表作废。这一条比它看起来严重：错的是**基准适配器**而不是实现，所以实现与考卷会一起绿，且绿得比真话更整齐（一张全 1 的表看不出任何事）。
2. **抓住它的是上一轮自己装的绊线**。`hn_gate` 会反查「登记了覆盖、实测却与 openssl 一致」的假登记并炸 —— 本轮它以 `leaf:127.0.0.1 标了覆盖却和 openssl 一致` 的形式开火，看症状像是我那条「IP 字面量该比 iPAddress」的主张失效了，真相是 oracle 恒真。**绊线不知道自己是坏的，但它拒绝让考卷悄悄变平**：没有它，这份 all-1 表会被当成新基线直接落盘。落法改成只认那两句原文，认不出就 `SystemExit`：openssl 改了措辞会卡住生成，而不是把基准翻成一边倒。
3. **对第三方工具行为的推测一律不算证据**，本轮逐条实测过：`-checkhost` **不**查 `iPAddress`（那是 `-checkip`）、**会**在没有 dNSName SAN 时回落 CN、**接受** `*oo.example.org` 这种前缀通配、**不剥**参考身份的尾随根点、也**不剥**证书名字里的尾随根点。据此 `HN_SPEC` 里一条登记（`wcpre:trailing.example.net`）被实测判成假差异并由脚本当场拒发。
4. **「两边都回 0」的格子没有区分力**，所以本轮特意造了**三对可判别格**（新证书 `hmm`）：`n253` 匹配 / `n253+"x"` 不匹配 —— 任何「超限就截断」的实现都会在 254 那条上判成匹配；`b*63.example.com` / `b*64.example.com` 同型，钉单标签 63 的上限；`10.0.0.1` 匹配 iPAddress / `010.0.0.1` 不匹配，钉八进制读法。另加一条硬要求：**每行位串里 1 的个数不为零且来源各异**（leaf 那 20 格里 8 个 1：全等、大小写折叠、通配、通配吃掉单字符、前缀通配 `*oo`、通配只换首字母、根点、iPAddress）—— 只测不匹配的门禁，一条把所有名字都判 0 的实现能整列骗过去。
5. **两处绊线用字面量而不是生成值**：`HN_SELFCOUNT: I32 = 11`（本层与 openssl 主张不同的格数）与 `units == 59`（无第三方基准的单元行数）。前者若跟着 `pki_gen.py` 的计数走，就等于让被约束的那一方自己报数 —— `crypto_x509` 的 `xr.selfclaim want=PKI_SELFCLAIM_N` 正是这种弱式，**已登记为不一致**：要么把 `crypto_asn1` 的字面量 6 也改成生成式，要么把 `crypto_x509` 的改成字面量；本轮按「新的从严」取了后者，`crypto_x509` 那条留到它下次被改动时顺手收。
6. **畸形 SAN 即拒，绝不当成「这张证书没有名字」**：`msander`（`GeneralNames` 的 tag 改成 OCTET STRING）与 `msantail`（体后多一字节）两条样本都**必须**让 `parse` 放行（判据 5：parse 不打开扩展体），拦住点落在 `hub_host_verify` 的 `-87`。把结构错误读成判决 0，等于让解析器报错变成放行 —— 这一类比「解析失败」更坏，因为它在调用方看来是一次**正当的不匹配**。两条样本各配一次「拒判时 `out` 不得留脏」的断言。

**突变表（每条都是「改坏源码 → 期望变红」，逐条实跑）**

| 改坏的地方 | 症状 | 结果 |
|---|---|---|
| `hub_host_ip4` 的前导零守卫拿掉（`digits > 1` → `digits > 9`） | `010.0.0.1` 被读成 `10.0.0.1` | **红**：`hmm.hn FIRSTDIFF@11 got=49 want=48` —— 可判别对里那一格真的在做事 |
| 参考身份的 `*` 放行（host 侧形状检查去掉 `wild == 1`） | `*oo.example.org` 匹配上证书里同形态那条 | **红**：leaf 与 wcpre 两行同时变（2 个 fail） |
| **证书侧的 `*` 位置限制放开**（`wild == 1 \|\| i != 0` → `i != 0`） | `example.*`、`a*.example.com`、`*.*` 变成合法名字 | **全绿 —— 这一条测不出来，且原理上测不出来** |

第三条不是「测试没写好」，是**两条主张不对称**：`hub_host_match` 只在名字以 `*.` 打头时才走通配分支，其余一律逐字面比，所以一张非最左位置的 `*` 只能匹配到「host 里也真写着那个 `*`」的参考身份 —— 而那种 host 已经被判据 2 的另一半挡在门外。于是证书侧的形状规则是**结构上被吸收的纵深防御**：它现在测不出差别，等它测得出差别的那一天是有人给 `match` 加了后缀通配。处理方式不是假装覆盖（把六行单元行说成「钉住了这条」），而是**在判据、门禁注释和这里各写一遍它是纵深防御**，并把那六行的用途改成「挡未来的语义扩张」。登记这一条的理由与 §18.10 之 4 同源：**门禁要能说清每一格的区分力在哪**，说不出来的格子就是以后误以为覆盖存在的地方。

**新验证的 BS 语言/接口事实（接 18.5、18.7、18.9、18.10）**

| 事实 | 写法/后果 |
|---|---|
| `&x as Ptr` 之后**不能**再对 `x` 赋值 | `let ok: I32 = 5; f(&ok as Ptr); ok = 9` → 编译期「不能赋值给 'ok': 已有活跃借用存在」。同函数里要二次出参就另起一个 `let ok2`，别指望重新赋值能过 `--check` |
| 门禁里 `loop:` 嵌 `loop:` 未验证 | 本轮把内层扫描提成 `sep_at()` 单函数（一行一格的外层循环更好读，红字也更好指），嵌套是否可用**没有问过**，别处别当成限制、也别当成许可 |

**回归计数**：`tests/run.sh crypto_` **PASS=10 FAIL=0**（基线 9，+`crypto_host`）；全量 `tests/run.sh` **PASS=77 FAIL=0**；`BSCC=bin/bscc tests/run.sh` **PASS=77 FAIL=0** —— 新门禁首次落盘就在两主力上逐字节一致。`tests/errors.sh` **10/0**；`tests/scan.sh` **files=155 clean=153 total_errors=48**（与上一轮同数，新增两文件零告警）。
**改考卷声明**：只**新增** `tests/expected/crypto_host.out`（96 行，绿输出落盘），未修改任何既有期望文件；`tests/pki_fx.bs` 与 `tests/pki_gen.py` 属取证侧（23 个 fixture、五张 HN 判决表、两张 SAN 畸形样本）。
**本轮登记的已知缺口**（都写进 `hub_host.bs` 判据 6/§一，此处收口）：**① IPv6 字面量恒不匹配** —— 认得出形态但不展开比对，`::` 缩写与内嵌 IPv4 混合形态的解析器是新坑位，结果是 fail-closed（宁可连不上也不放行）；**② 不做 IDN / punycode**，只做 ASCII 大小写折叠；**③ `010.0.0.1` 这类前导零形态不算 IP 字面量**，于是走 DNS 名字那条腿，只可能匹配一条字面写着 `010.0.0.1` 的 dNSName —— CA/B 禁止签发那种名字，所以这条在实践里是惰性的，但**它靠的是签发端的规矩而不是本层的判决**，记清楚归属。

### 18.12 P2e-4 信任锚装载（`hub_trust.bs`）：一条**静默截断**的编译器事实，把一条假绿考了半轮

模块 `L4-domain/crypto/hub_trust.bs`（九判据见该文件头），门禁 `tests/cases/crypto_trust.bs`（211 行输出），考卷仍由 `tests/pki_gen.py --emit` 生成，期望文件 `tests/expected/crypto_trust.out`。

1. **引导编译器读字符串字面量时会静默截断**：`bootcompiler/compiler.h:22` 的 `MAX_STRING_LEN` 是 4096，`compiler.c` 的 `read_string()` 写满了就**只是不再往后写**（`if (i < MAX_STRING_LEN - 1) buf[i++] = advance(ctx); else advance(ctx);`），既不报错也不警告。后果是一条 4504 字符的十六进制常量在 `bscc` 眼里只有 4095 字符。这是**编译器缺陷，只提单不改**（与 §18.1 同性质），但它对本仓库的实际影响比表面大：**取证常量是生成的**，谁都可能把样本越写越大而不自知。
2. **它的症状与它出现的层次毫无关系，所以链条要写下来**。截断之后 `hub_text_hex_to_bin` 收到一个**奇数长度**的 hex 串，按 `count = min(slen/2, out_len)` 解，末尾那半个字节被丢掉；`bin_of` 交回的缓冲因此比声明的 `_PN` 短，`hub_trust_add_pem` 扫不到完整的第二个 `-----END`，回 `-89 / why=5`（「一个块都没有」）。而 `load_file` 那一路更绕：`hub_writefile` 用 `strlen(data)` 判成功（`wr == len`），**0 长度写回 `true`**，于是 `/tmp/..._bad.pem` 是个空文件，`hub_trust_load_file` 读到空正文，报 `-81 / why=7`。**四条红字分布在三个模块上，没有一条指向那个 hex 字面量**。落法：`pki_gen.py:guard_literals` 在写出之前扫一遍每一条 `: Ptr = "…"`，越过 `MAX_STRING_LEN` 就拒绝生成 —— 考卷太长必须是**出题时炸**，不是答题时红。
3. **样本因此改形，改形要留下「少了什么」的账**：`pemdup` 原本是 root+int+root（2252 字节 → 4504 hex 字符，正好被上面那条吃掉），改成 root+root（块数 2 / 锚数 1，判据 6 的差仍在）；**「重复项落在第二槽、扫描不许在槽 0 提前收工」这一半挪到 add_der 侧的 `hs.dupmid` 三格**。`mpemlast` 的第三块从「一张正文首字符换成 `*` 的完整证书」换成「正文只有一个 `*`」—— 判据 5 要的性质（前两块已提交、第三块失败）一点没变，长度从 2252 掉到 1575 字节。这两处都写在样本说明里，因为**下一个人只会看到样本变弱了，看不到它为什么必须这样**。
4. **`openssl x509 -inform PEM` 只读文件里的第一张证书**，所以它当不了 bundle 级基准：多块样本里后面那块坏成什么样，它都照样回 0。拿它给 `mpemlast` 记一条「本层比基准严」是**虚增差异数**（本层主张的是「整文件都要对」，不是「比 openssl 严」）。落法是新登记 `PEM_NA_FIRST`（基准在此样本上不适用），并由 `check_pem_spec` 反查它**确实**是 ≥2 个 `BEGIN` 的多块样本、且期望码非 0、且不与「比基准严」的登记同时出现 —— 这个豁免位不能变成藏差异的后门。
5. **锚数这条期望值仍然没有手抄，但第三方读者的口径要挑对**：本机 `cryptography` 是 3.4.8，**没有** `load_pem_x509_certificates`（复数），只有单数版。原先打算「一次叫它解整个 bundle」的写法直接抛异常，被 `legal()` 的反查抓住（「独立读者解不开，这条法律样本不成立」）。改成 `py_blocks()`：按 `BEGIN/END CERTIFICATE` 做**文本分段**（不是 ASN.1 解析），每块交给单数加载器 —— 「这一段是不是一张证书」仍然由第三方库判，python 只做切分。锚数 = `len(set(块内 DER))`，且**块数 ≠ 锚数时说明里必须出现「去重」**，否则拒绝生成（防止有人拿一个去重样本冒充普通法律样本，或反过来在普通样本上悄悄多出重复块）。
6. **一条我自己打算写的断言在写之前被判定不成立，撤了**：`lm.derok` 本想钉「`dlen == TRUST_DER_MAX` 恰好合法」，但 `add_der` 只校验不读，真正的读发生在 `trust_put` 里，而门禁手里的缓冲远短于 32768 —— 这条断言会让 `hub_x509_parse` 越界读，**并且以「返回 0」的样子通过**。它不是弱测试，是**假测试**（红不红取决于堆的运气）。落法是登记为缺口（下条），而不是留一行绿字。
7. **系统 CA bundle 那条主张先被自己的探针冤枉过一次**。写门禁前我用一个小脚本问「bundle 里有多少段正文不是纯 base64 字母表」，报了 71 段 —— 差的是我的字母表：我用了 `string.ascii_letters`（它按 `a-zA-Z` 展开，**不含 `=`**，而我那段代码还把 `=` 之外的字符当非法）。真正的判据是**往返**：`b64encode(b64decode(j)) == j`，实测本机 `/etc/ssl/certs/ca-certificates.crt` **137 块、137 张互不相同、33 块带填充、0 块非标准填充、0 块含字母表外字符**。结论按门禁的口径复述：`hub_trust` 比 openssl 严的那半条（填充位余比特）**不会**让真信任库装不进来 —— 这一条值得单独说，因为它掉进的是「所有站点都连不上」那种最坏的症状里。

**突变表（每条都是「改坏源码 → 期望变红」，逐条实跑；源码每次跑完 `cmp` 回原状）**

| 改坏的地方 | 症状 | 结果 |
|---|---|---|
| `trust_dup` 的比较循环从槽 **1** 开始（首张锚永不被认成重复） | 去重只对项目 ≥2 的表生效 | **红 8 项**：`pemdup.n/add`、`hs.dupn/dupn2/dupmid2/one2/deroob/badn` 同时开火 |
| `trust_rollback` 释放新槽但**不把 `n` 退回去**（半截回退） | 表里报着两张不存在的锚 | **红 3 项**：`mpemlast.n`、`lf.n`、`lf.no2` —— 判据 5 的两条独立入口（内存装载 / 按路径装载）都咬住了它 |
| 判据 3 末条拿掉（`when (v1 & 15) != 0` → 恒假） | 填充位的非零余比特不再判死 | **红 4 项**：`mpemtail` 的 rc/why/n/add 一整行，且只有这一行 —— 那条样本正是为它造的 |
| 判据 1 的标签比较拿掉（`trust_label` 不再看 `CERTIFICATE`） | `BEGIN PRIVATE KEY` 被当成一张证书 | **红 2 项**：只有 `mpemkey` 开火；`mpemtrusted`、`mpemlabel` 仍由**别的**臂拦下（见下段） |

第四行的「只有 `mpemkey`」与 §18.11 第三条同源，但方向相反：那里是一条主张**原理上测不出**（被另一条结构吸收），这里是一条主张**只有一格独有区分力**，另外两格是纵深防御 —— `TRUSTED CERTIFICATE` 被「标签后必须紧跟 `-----`」拦、`-----x` 被「BEGIN 行尾只许空白」拦。三条都在 `pr()` 里各自期望 `why=1`，所以无论哪一臂被改坏，`why` 会先变（同一个码、不同的臂），只有整条判据 1 全拿掉才会看到 rc 从 `-89` 变成 `-87`。**这就是为什么每个坏样本钉的是 (rc, why, n, added) 四格而不是只钉 rc**：一格只能问「拒没拒」，四格能问「以什么身份拒的」。

**新验证的 BS 语言/接口事实（接 18.5、18.7、18.9–18.11）**

| 事实 | 写法/后果 |
|---|---|
| 算术结果的类型转换**不吃优先级** | `ptr_write_u8(p, (orig + 1) % 256 as U8)` 编不过；必须 `((orig + 1) % 256) as U8` |
| `Ptr` 返回值不能用整数 `want` 断言 | `u("x", hub_trust_der(...), 0)` → 类型错。一律 `yes(d == null)`；越界/参数非法的期望是「回 null」而不是「回 0」 |
| `hub_writefile` 对**空串**回 `true` | `wr == len` 且 `len == 0` 即真。写文件的门禁行不能只钉返回值，得钉**写完之后再读回来的长度**（本轮 `lf.write` 钉 `wr == n`，而 n 是被 `guard_literals` 保住的那个数） |
| `guard_literals` 拦的是**生成**，不拦人写死的 `.bs` | 谁手抄一条超长字面量仍然会被静默截断。约束是「生成的考卷」这一侧的，别把它当成编译器已经修好了 |

**回归计数**：`tests/run.sh crypto` **PASS=11 FAIL=0**（基线 10，+`crypto_trust`）；全量 `tests/run.sh` **PASS=78 FAIL=0**；`BSCC=bin/bscc tests/run.sh` **PASS=78 FAIL=0** —— 新门禁在两主力上逐字节一致（含系统 bundle 那几行派生布尔）。`tests/errors.sh` **10/0**；`tests/scan.sh` **files=156 clean=154 total_errors=48**（新增两文件零告警）。
**改考卷声明**：只**新增** `tests/expected/crypto_trust.out`（211 行，绿输出落盘），未修改任何既有期望文件；`tests/pki_fx.bs` 与 `tests/pki_gen.py` 属取证侧（PEM 样本 22 条 × 7 常量 + 槽号考卷 + 字面量长度守卫），因 `pemdup`/`mpemlast` 两条样本改形而**重新生成**，DER 侧常量逐字节未变。
**本轮登记的已知缺口**（前两条写进 `hub_trust.bs` 判据 7 与本门禁 §四，此处收口）：**① `TRUST_DER_MAX` 的边界（恰好 32768）无覆盖** —— 造一条合法到边界的锚意味着往考卷里塞 32 KB 字面量，撞上本节第 1 条，而用一张**短**缓冲冒充又会产生 §6 那条假绿，所以宁可空着；同理 `trust_put` 自己的两道上限（单张超限 / 槽位不足）从公开入口进不去，只有 `hub_trust_new` 之后直接改表头才测得到，本轮只用了「把 `n` 写成满表」这一种探针；**② 去重的「非相邻」一半只在 add_der 侧钉**（PEM 侧三份文本拼不出来，见第 3 条）；**③ 名字不做任何规范化**（大小写、UTF8/PrintableString/T61 一族一律按 DER 字节全等比），这条与 `hub_host.bs` 的归属一致 —— 「同一张表里两个名字算不算同一个」是做信任判断，做错的方向是放行，归链层；**④ `hub_trust_der` 交回的是表内指针**，表一 free 就失效，本轮只在「装载期间」用它，**跨 free 的生命周期没有任何一条断言保护**。

---

## 十九、P3 知识底座（`ckb/index.bs`：扫描 / 检索 / 存取）（2026-09-23 会话）

模块 `L6-app/agent/ckb/index.bs`（索引底座），门禁 `tests/cases/ckb_index.bs`，期望文件 `tests/expected/ckb_index.out`。

### 19.1 底座自己的三条真缺陷，全部由门禁抓出

1. **`ckb_insert_top` 在表满时把条数涨到 `cap+1`** —— 插入位置算完、元素搬移把最后一格挤掉之后，返回的仍是 `got + 1`，而 `got == cap` 时这条计数已经越过了缓冲区的实际行槽。`top_k=1` 的查询当场**段错误**（候选表按 `8 + cap*12` 分配，写第 2 格就越界）。补一条 `when w > cap` 的**钳取**而不是丢弃：计数只可能等于 `cap`。**这条的教训不是"记得夹边界"，而是"候选表的容量参数与返回计数必须是同一个 `cap` 的函数"** —— 只要返回处还留着 `+1` 的算术，任何一次早退分支都能把它顶出去。
2. **表满时"更差的候选"仍会挤掉已入选者** —— 满表只做「插到有序位置 + 覆盖末格」，没有先问「比最差那条好吗」，于是同分但名字靠后的一条能把已入选的一条踢出去，次序判据（分降 + 名升）在满表处失效。补前置判据：`score(last) > sc` 或（同分且 `last` 名 ≤ 新名）直接丢弃。**同分破平必须两侧都用 `hub_strcmp(名字)` 的同一方向**，否则「丢弃」与「插入」两处会互相矛盾。
3. **跳 `view` 块把行号计数器丢了** —— `i = be` 直接跳过整块，此后所有单元的行号整体偏小。修法是在赋值前按跳过区间里数 `\n` 补回 `ln`。回归位：`t2.after_block_line` 必须报 `beta @ :20`（不是 `:14`）。

### 19.2 两条判据形状的决定，登记以免被后人当缺陷"修掉"

- **命中却渲染成空**是不允许的：`ckb_render` 原本「整行进、装不下就整行弃」，`out_cap=40` 时三条命中渲染出**空串** —— 模型收到空正文会判定「查无此 API」，这比截断坏得多。改为：一条都没装下时交回**首行的截断前缀**（`cap-1` 字节，字节确定），已装下过至少一行才按整行截断。回归位 `t3.render_tiny_exact=39`、`t3.render_cap1=0`。
- **中文关键词查询原本一律落空**：打分以 ASCII token 为主，`扫描` 切不出 token 就整条链不加分。补一档 `ntok == 0 → 整串子串`（`sig` +300 / `example` +10），因为需求 11 的原始场景就是模型用中文问「哪里能扫描源文件」。它只走子串，不做分词——底座不内置任何语言假设。

### 19.3 本轮新验证的 BS 语言事实（接 §18.5、§18.7、§18.9）

| 事实 | 后果 / 正确写法 |
|---|---|
| **`fn` 参数表不能换行** | 两行签名直接破解析器，一个函数体级联出 ~30 个错（「期望 恰好 6 个参数」「未定义的标识符」）。一律单行 |
| **`p[i]` 索引在 `Ptr` 上两主力不一致** | `bshost` 接受、**`bscc` 报「语法错误: 期望 ':', 得到 [」**。凡 `Ptr` 取下标一律 `ptr_read_u8(ptr_add(p, i))`。**这是编译器一致性缺陷，已提单不改**（§18.1 同性质） |
| `const` 字符串字面量当 `string` 实参被拒 | `hub_writefile(hub_from_cstr(F1), …)` → 「期望 string, 传入 const char*」。写法是 `F1 as Ptr`：`Ptr` 形参位置接受 `as Ptr`，而 `hub_from_cstr` 只吃 `string` |
| `Bool` 不能当 `I32` 实参 | `code(tag, x == 0 as Ptr, 1)` → 类型不匹配。门禁统一用一个 `fn yes(v: Bool) -> I32` 过闸（`agent_loop_min.bs` 早已如此） |
| `hub_strncmp` 不存在 | 只有 `hub_strcmp` / `hub_strlen`；定长比较自己写循环 |
| U8 常量不能直接当 `I32` 期望值 | `code(..., ckb_unit_kind(u), CKB_UNIT_MODULE)` 需 `CKB_UNIT_MODULE as I32`（`ckb_unit_kind` 已回 `I32`） |
| `%-6s` 这类字段宽度在 `hub_format` 上未验证 | 不依赖对齐做判据；表格用空格分隔，逐字节比对才稳 |

### 19.4 L1 两件工具（`tools/api_lookup.bs` + `tools/api_detail.bs`）：一条自己写的判据把「截断」变成了「谎报」

挂载后进 `tool_registry_init`（注册表 5 件 → 7 件），门禁 `tests/cases/ckb_tools.bs` 端到端走 `tool_guard_invoke`。

1. **工具侧预夹 `ctx.out_cap` 会吞掉截断位**：`api_lookup` 最初按 `min(ctx.out_cap, CKB_RENDER_CAP)` 渲染，
   于是 `out_cap=24` 时正文正好 23 字节、守卫判定「没超」而 `truncated=0` —— 模型拿到半张清单却以为拿到了全量。
   改为工具一律按 `CKB_RENDER_CAP` 渲染，**截断只由 `tool_guard_trim` 这一处做**（README §六 第 5 条的推论）。
   回归位：`t6.truncated ok=1 trunc=1 bytes=24`。**判据一句话：凡是「谁截断」与「谁声明截断」分在两处实现的，
   前者必须比后者宽**，否则截断事实必然丢失。
2. **`-91` 负码必须带上「这是宿主没装载」的字样**：两件的未装载分支若只回 `CKB_ERR_NOTFOUND`，模型会把同一查询反复重试。
   同理 `t5.detail_miss` 回「先用 api_lookup 取得确切名字」、`t7.no_hit` 回「换更短的公共前缀」且 **ok=1**
   （无命中不是失败，把它编成失败会诱导模型把「查不到」理解成「工具坏了」）。
3. **`ckb_insert_top` 的容量修复（§19.1.1）由本例第一次暴露成可见失败**：底座门禁的 `top_k=1` 只查过一次，
   段错误恰好落在它没覆盖的那条分支上。凡「表满」这类只在容量边界成立的分支，**门禁必须真打满一次**才叫覆盖。

**两处期望文件的重登记（不是「改考卷」，是新增事实的必然结果，逐条 diff 验证过只动这些行）**：
`tests/expected/agent_tools.out` 第 1 行 `registered=5 → 7` 加末尾两行 catalog；
`tests/expected/agent_loop_min.out` 第 1 行 `tools=5 → 7`。
两例其余字节完全未变（`diff` 逐行确认），且在 bscc 与 bshost 两侧同样逐字节一致后才登记。
**登记前必须先把「为什么变」写在这里**：注册数是被测事实，工具挂载改变它是设计意图；
若哪天有第三个人以「让 `agent_tools` 变绿」为理由动这两行，那就是改考卷。

### 19.5 回归计数（本会话之后）

`bash tests/run.sh` → **PASS=48 FAIL=8**（本会话新增 `ckb_index`、`ckb_tools` 两条 PASS；
8 条 FAIL 仍是 §11.1 的 media/font/png `mut` 遗留，按用户明确指示未动）。
`ckb/index.bs` 与 `tools/{api_lookup,api_detail,registry}.bs`、`tests/cases/ckb_{index,tools}.bs`
在两主力上 `--check` 干净、`--run` 输出**逐字节一致**（`cmp` 判等）后才登记期望文件。
**基线自本会话起为 48/8**；§18.9 的 46/8 只覆盖到 `ckb_index` 登记之前，不可再被继承。

### 19.6 L0 能力地图（`ckb_capability_map`）：readdir 次序渗进 prompt 的两层

现象：门禁 `t7.repo_map_dir` 报 `ok=0 got=0 want=1` —— 真仓库地图里 `L1-base` 那一行没出现。

**第一层**：行按**遍历次序**输出。readdir 不保证字典序，于是同一棵仓库换台机器（或仅仅是
换一次目录创建次序）就得到另一张地图 —— 而地图是要进 prompt 的，prompt 必须逐字节可复现
（与 §10.6 JSON 确定性契约同一条理由）。修法看似一句话：出行前按目录名排一次。

**第二层（排完序才看见）**：分组表是**固定 64 槽的追加式表**。表满时「第 65 个目录进不进得了表」
仍由遍历次序决定，排序只排了「已进表」的那些 —— 集合本身没定下来，地图照样随机器变。
本仓库今天只有 31 个含 `.bs` 的目录，所以这层今天不发作；它是那种「仓库长到 65 个目录的那天
才红、且红了也不知道为什么红」的缺陷。修法：**有序插入的 top-K 表**（`ckb_l0_place`）——
表内始终按目录名有序，满了只挤掉最后一名，于是「进表集合 ≡ 字典序最小的 K 个」与遍历次序
彻底无关；顺带删掉那一趟选择排序（省一次 O(K²) 遍历，也少一处会写错的下标）。

**判据自己也要被证明能红**：把 `ckb_l0_place` 里的冒泡删掉（等价于退回追加序），
门禁一次报出 4 条红：`t7.sort_a_first`、`t7.sort_rows_ascending`、`t7.repo_map_dir`、
`t7.repo_map_sorted`。**断言不试红一次不算断言**（同 §19.4「触顶分支必须真被填到」）。

**被试目录必须反序创建**：新增的 `sroot` 用 `zz`、`mm`、`aa` 三个兄弟目录，创建次序与字典序
相反。原有的 `troot` 是 `a.bs`、`sub/`、`sub/deep/` —— 正序创建时 readdir 次序恰好等于字典序，
**把排序整段删掉它也不会红**。这是上一版门禁的真实盲区，不是假想盲区。

顺手一条坑：`map_rows_sorted` 第一版把末尾那行「(+N 域未列…)」也拉进比对，`'('` = 0x28 小于
任何路径字符，于是判据自己恒红。修法是指认「行」的特征（带 `例:`）而非位置 —— 标记行的职责是
告诉模型有东西没列，它本身不是一行能力。

### 19.7 回归计数（L0 落地之后）

`bash tests/run.sh` → **PASS=48 FAIL=8**，与 §19.5 同。`ckb_index` 期望文件因新增 `tree()` 与
`sroot` 两段输出重登记一次（bscc/bshost 两侧 `cmp` 判等后 cp），新增内容全部是本会话写下的
断言行，无既有用例变动。

### 19.8 L2 作用域预取（`ckb_scope_*`）：读函数被当写用，写进了 0 号地址

落地形状：扫描器在顶层认 `import "…"`，**只记边、不发单元**（§十二）；边表是索引里的第 8 个字段，
Tier-2 追加序数组 `[0]=n [4]=cap 自 8 起每项 {src,dst}`；`ckb_save_index` 多写一个 `edges` 序列，
`CKB_INDEX_VERSION` 因此升到 **2**（载入时缺 `edges` 键按「无边」处理，不是坏档 —— 老档本来就没有边）。
一跳、不去校验目标是否存在、`rows==0` 时交回 `0` 而非空串，这三条口径都写在了 §十二 的注释里。

**真缺陷（唯一一处，代价最大）**：`ckb_scope_add` 写边表用的是
`*(ckb_scope_item(t, n, 0) as *Ptr) = s` —— 而 `ckb_scope_item` 取的是**槽里的值**，
于是这行等于「把 0 号地址当指针写进去」。首轮扫到任何带 `import` 的文件即段错误。

两条过程教训，比缺陷本身更值钱：

1. **崩溃点会撒谎，因为 stdout 是块缓冲的**。门禁重定向到文件时，现场停在 `row fn beta @ /tmp/bsh_`
   这种半行上，看上去是 t4 的 `dump` 里第 4 行的路径串坏了 —— 全是假象：缓冲区满之前的一切输出
   根本还没落盘。加 `stdbuf -o0` 后现场立刻挪到真实位置（`realfile()` 的第一次打印都没出来）。
   **凡以「它崩在哪一行」定位，先确认输出是无缓冲的。**
2. **合成 fixture 测不到第一条真实消费者**。t2/t4 用的 `m1.bs`/`m2.bs` 没有 import 行，
   新分支一次都没走；绿的是它们。真正第一次喂数据的是 `realfile()` 扫 `L1-base/hub_ptr.bs`
   （它确实 import 了 `core.bs`）。所以本轮补的 `t8` 段里，**既有合成样本（口径可钉死），也保留
   `t8.repo_*` 这种「扫仓库自己」的范围断言** —— 后者才是那条分支的真实负载。
   另：先把 `main()` 一段段注释掉做二分，是这一步走弯路花掉的时间；有 `stdbuf` 就该先用它。

**判据能红（四条突变，逐条跑过）**：

| 突变 | 变红的断言 |
|---|---|
| 扫描器的 `"import "` 字面量改成永不匹配 | `t8.edges`、`t8.has_ab/ac`、`t8.api_*`（6 条）、`t8.tiny_mark`、`t8.reload_edges`、`t8.repo_edges`、`t8.repo_prefetch` —— 共 12+ 条 |
| 去掉自环丢弃 | `t8.edges`、`t8.self_dropped`、`t8.api_not_self`、`t8.reload_edges`（自己的 fn 漏进预取，正是这条判据存在的理由） |
| `printed = printed + 1` 挪出「装得下」分支 | **只有** `t8.tiny_mark` 一条 —— 与 §19.4.1 同一类「截断事实丢失」缺陷，同一条判据守住 |
| 去掉 `ckb_path_eq` 剥前导 `"./"` | `t8.path_eq_dot`、`t8.dot_dedup_src`、`t8.dot_dedup_dst`、`t8.new_edge_ok` |

顺带一条自己写错的判据（不是被测代码的错）：`t8.dot_dedup` 初版拿绝对路径 `GA` 与
`"./groot/b.bs"` 比 —— 剥掉 `"./"` 也还是两个不同路径，红的是测试。改成在**独立小索引**上直接
`ckb_scope_add` 相对路径，`"./"` 口径才被测到（`t8.rel_edges` → `dot_dedup_src/dst` → `new_edge_ok`
四连，既证去重也证「不同 dst 仍要新增」）。

### 19.9 回归计数（L2 落地之后）

`bash tests/run.sh` → **PASS=48 FAIL=8**，与 §19.5/§19.7 同一条基线；8 条 FAIL 仍是 §11.1 的
media/font/png `mut` 遗留，按用户指示未动。`ckb_index` 期望文件因 `edges` 键、`version:2` 与新增
`t8` 段重登记（bscc/bshost 两侧 `cmp` 判等后 cp），无既有用例变动。

---

## 二十、P4-1 会话持久化（`session.bs` + `agent_session` 门禁）（2026-09-23 会话）

### 20.1 落地形状与四处缺陷

新增 `L6-app/agent/session.bs`（九段：错误码 / 视图 / 白名单 / 读写 / 路径 / 落盘 / 读取 / 裁剪 / 打开），
`SESS_ERR_*` 占 -81..-85；`Session`（HUB_SESSION 1222，SIZE 104）持有 `MsgLog` 并作唯一释放者。
对 `msg_log.bs` 只提了一个新要求：**`msg_record_set_ts(node, ts_ms)`**。没有它，读回再落盘时
每行的 `ts` 会变成「读取那一刻」，`save→load→save 逐字节相同`这条契约直接不成立 —— 这是
「先设计数据结构」阶段没想到的、由确定性要求反向推出的一处缺口。除此之外一行没改，
尤其**没有**为「回填 tool_calls」新增 `msg_log_tail` getter：`msg_log_push` 本来就返回节点，
载入侧把返回值留着即可，多开一个入口只是多一处能被绕过的地方。

四处缺陷，前三处都在被测代码里：

1. **`sess_mkpath` 在循环外补了一次 `hub_mkdir(buf, 493)`** —— 循环走完全程时 `buf` 是**完整文件路径**，
   于是 `s1.json` 被建成一个目录，紧随其后的 `hub_writefile` 必失败，`sess_save` 回 `-4`
   （`TOOL_ERR_CALL`）。症状面很大：`t4.save/exists/disk_rows/loaded/count/…` 连着十余条一起红，
   而根因是一行多余的调用。**逐级建目录的循环已经把父目录建好了**，循环外什么都不该补。
   （这条突变没进下面的突变表 —— 它是真实踩过的，等价于免费做一次：去掉修复即红。）
2. **`session_trim` 的回写段是初稿留给自己的坑**：`lg.count = msg_log_count(v.log) - 0`（count 从未被减）、
   一个算了没人用的 `kept`、结尾 `return total - msg_log_count(v.log)`（恒为 0）外加一条不可达的
   `return 0`。四处合起来的错误是同一个：**返回量应当来自观察（释放了几格就报几格），
   而不是两个计数的差** —— 差值在计数没同步时恰好把「一条都没裁」伪装成正确。
   重写为 `dropped` 计数 + `lg.count -= dropped` + `return dropped`。
3. **两条不可达分支**：`keep_tail` 夹到 `room`、以及 `to_drop <= 0` 提前返回。
   既然 `keep_head + keep_tail <= max_nodes < total` 成立，两者恒不触发。
   发现方式是**门禁自己写的断言**：我按「夹住」的想象写了 `t5.clamp`（`trim(5, 2, 9)` 期望裁 5 条），
   跑出来是 `-84` —— 代码的契约是「头尾之和超上限即矛盾请求，一条都不动」，红的是断言。
   顺着这条矛盾往回读才看清那两个分支根本走不到，删掉；`when dropped == 0: return 0` 留着，
   它只在 `MsgLog.count` 与链长漂移时生效（此时一格没释放，若继续改写 `head` 就是整链失联），注释写明。
4. **语言层**：初稿通篇用了 `if` 与 `continue` —— BS 只有 `when`，`continue` 未验证。整文件重写。
   另一处小坑：`hub_format` 返回 `string`，接成 `Ptr` 要显式 `as Ptr`（两侧都要），
   这与 §18.7 记的同类。

过程教训一条（接 §19.8.1）：**门禁断言不许踩裸指针**。首版
`code("t4.row_ts", yes((*(sess_walk(msg_log_head(session_log(l4)), 0) as *MsgRecord)).ts_ms == …))`
在 `l4 == 0`（缺陷 1 引起）时段错误 —— 于是一条本该「变红」的断言把整个门禁打崩，
现场停在半行上，把排查从「哪条判据红」带偏成「哪儿崩了」。改为 `row_ts_is(log, k, want)`：
取不到行就报 0。同理 `row_text/row_i32` 一律越界回空，`same()` 两侧统一按空串处理。

判据能红（六条突变，逐条跑过，脚本 `.mut_session.sh` 用完即删）：

| 突变 | 变红的断言 |
|---|---|
| 白名单长度上限放宽一格（`> SESS_NAME_MAX + 1`） | `t1.over33` |
| `session_push` 的关闭态分支改回 0 | `t3.push_closed`、`t3.count_kept`（写进去了，计数真的涨了 —— 正是这条判据要防的） |
| 裁剪不回退 count | `t5.count` 起共 5 条（含 `t5.hl_count`、`t5.empty_count`） |
| 整链清空时 `tail` 指向已释放节点而非 0 | `t5.empty_tail`、`t5.empty_head` 之后 reuse 段连锁 |
| 退化阈值 `disk < MIN` 改成 `disk <= MIN` | `t6.g_edge_bad`（边界那一格挪动只红一条 —— 与 §19.4.1 同形） |
| 载入时不回退每行 `ts` | `t4.row_ts`、`t4.bytes_stable`（逐字节自洽同时崩，说明这条契约确实被钉住了） |

### 20.2 回归计数（P4-1 之后）

`bash tests/run.sh` → **PASS=49 FAIL=8**：PASS 从 48 增到 49（新增 `agent_session`，123 行判据），
FAIL 仍是 §11.1 那 8 条 media/font/png `mut` 遗留，按用户指示未动。
新门禁与 `session.bs` 均两侧 `--check` 干净（bshost 静默、bscc 走到「死代码消除」），
`bscc` 与 `bshost` 跑出的 123 行输出 `cmp` 判等后才 cp 进 `tests/expected/agent_session.out`。

---

## 二十一、P4-2 帧层（`rpc_frame.bs` + `agent_rpc` 门禁）（2026-09-23 会话）

### 21.1 落地的形状

`L6-app/agent/rpc_frame.bs`：一行一帧的 JSON-RPC 2.0 编解码，**不碰 fd、不碰线程、不碰会话**。
两个视图都住 arena（`ptr_calloc`）—— 它们包着 `json_decode` 产出的节点句柄，
而句柄不跨 arena，所以「不得跨 `hub_arena_reset` 存活」不是纪律而是内存模型本身；
要跨帧留下的东西只有 render 出来的那一行 Tier-2 文本。

`core.bs` 一次性补了三处登记：`HUB_RPC_REQ 1232` / `HUB_RPC_OUT 1233`（后又为宿主预留
`HUB_AGENT_HOST 1234` / `HUB_HOST_PERM 1235`）进常量块、类型校验谓词、类型名表。
**顺带发现 `HUB_LLM_TRANSPORT 1231` 当初只进了常量块**：谓词里没有它，
`hub_type_name` 也回 `HUB_UNKNOWN` —— 也就是任何走类型校验的传输注册行都会被当成未知类型。
本次一并补齐（`llm_transport.bs` 从建行之 day 1 就带着这个缺口，只是此前没人校验过它）。

### 21.2 三个设计决断（都写进了文件头）

1. **换行分帧而非长度前缀**。`transport_http.bs` 已经手写过一个读环收「半条 JSON」，
   那正是因为对端按块给、不按消息给。长度前缀要么在这里把那份状态机再写一遍，要么推给对端；
   行分帧只需「读到 `\n` 为止」，且 stdio 与 TCP 上同一条规则成立。
   代价是载荷不许含裸换行 —— 出口处扫一遍并**拒发**，不信任每个 setter 记得转义
   （IR 的 RAW 节点逐字节原样吐出，一条就能把整条流带偏）。
2. **协议码与业务码分处两个命名空间**。`RPC_*`（-32700..-32000）只在线上，含义由协议定死；
   各家族自己的码只进 `error.data.code`。`-32000` 只表示「方法跑完但业务失败」，
   实现内部缺陷一律 `-32603` —— 混起来客户端就没法判断该重试还是该报错。
3. **`id` 只有自己被拒时才丢**。null/bool/float/map/seq 四种 id 一律 `-32600` 且响应带 null id
   （一条发不回去的响应比一条报错更糟：客户端只能靠超时收尾，而超时在审批里等于拒）；
   `-32601` 与 params 非法那些帧的 id 可信，照带 —— 所以 `rpc_out_carry_id` **不看 `code`**。

### 21.3 门禁抓到的两个自身缺陷

`agent_rpc` 64 条断言写完首跑，红 3 条 —— 三条 `t4.params-*`。读代码定位：

- **缺陷 1（真缺陷）**：`rpc_req_parse` 把 `id_kind`/`id_s` 留到函数末尾与 `params`、`code`
  一起写回。于是任何**在 id 判定之后**发生的拒绝（params 那一档）都把已经判好的 id 丢了：
  帧被拒是因为 params，id 自己没错，宿主还得靠它回话。修法是 id 判完立刻落行，
  params 检查在其后，且拒绝分支不再自行 `tool_heap_free(idup)`（那时它已归这一行所有）。
  这条正是「断言写对了、代码错了」的正面样本，与 §20.1 里那条「断言写错了、代码对了」互补。
- **缺陷 2（同样是真缺陷，但在门禁之前）**：`method` 的写回只写在 OOM 分支里，
  成功路径整条走完后被末尾那次 `v4` 覆盖丢掉 —— 探测程序里所有帧的 `method` 都是空。
  若没有先写探测直接写门禁，这条会以「二十几个 ok=0」的形式回来。

### 21.4 突变表（14 条，逐条验证能红）

| 突变 | 变红的判据 |
|---|---|
| 去掉截断门（`t < 0 \|\| ... != 125` → `t < 0`） | 4 条（`t6.truncated`、`t6.trunc-comma` 及连锁） |
| 版本比较去掉 | `t3.bad-version` |
| 空方法名放过 | `t3.empty-method` |
| 坏 id 类型改成放过 | `t2.arr-id`、`t2.bool-id` |
| params 类型检查去掉 | 3 条（`t4.params-scalar/text/null`） |
| `id_kind` 不回写 | 16 条（含全部 `carry-*`） |
| 根键 `jsonrpc` 改名 | 20 条（所有出帧逐字节） |
| 裸换行扫描改判 0x0B | `t16.raw-newline` |
| 「一帧一次」守卫去掉 | 20 条（`render_is` 每次都断言第二次回 0） |
| 响应空体放过 | `t15.resp-empty` |
| 请求/通知缺 method 放过 | 2 条 |
| `data` 恒不挂 | `t12.err-with-data` |
| `carry_id` 丢 kind | 5 条 |
| 通知判据反向 | 7 条 |

### 21.5 回归计数

`bash tests/run.sh` → **PASS=50 FAIL=8**：PASS 49→50（新增 `agent_rpc`，65 行输出 / 64 条断言），
FAIL 仍是 §11.1 那 8 条 media/font/png 遗留，按用户指示未动。
新门禁与 `rpc_frame.bs` 两侧 `--check` 均干净（bshost 静默、bscc 走到「死代码消除」），
两编译器跑出的 65 行 `cmp` 判等后才 cp 进 `tests/expected/agent_rpc.out`。

---

## 二十二、P4-2b 宿主层（`agent_host.bs` + `agent_host` 门禁）（2026-09-23 会话）

### 22.1 落地的形状

`L6-app/agent/agent_host.bs`：把帧层接到真东西上。两个视图住 Tier-2（`AgentHost` 176 字节、
`HostPerm` 80 字节，登记为 `HUB_AGENT_HOST 1234` / `HUB_HOST_PERM 1235`），`core.bs` 里
`hub_type_is_valid` 那段 1221..1233 的 `||` 枚举收成一个区间 —— 每加一个类型就补一条 `||`，
迟早漏一个（`HUB_LLM_TRANSPORT` 就是这么漏的，见 §21.1）。

五个方法：`initialize` / `session/new` / `session/prompt` / `session/cancel` / `session/permission`。
四条写死在文件头而不是藏在实现里的判断：一进程一宿主（`ToolCtx.approve_fn` 没有用户上下文那一格，
而本层不许回头改 `tool_ctx.bs`）；先判能力再改状态；超时即拒且**拒有多个判点**；通知永不回话。

审批是宿主**反向**发一帧 `session/request_permission`，帧里点名「是哪份会话在问」（`HostPerm.sess`
是借用不是复制 —— 从链头猜会问错人）。等答复有两条限：泵到 `answered` 与墙上截止，另有泵帧额度；
除「宿主本身不在」外每条出口都进 `deny_count`，`ask_count` 只在帧真发出去之后才加。
`host_set_llm` 三件套是借用：endpoint 里带着 `auth`，dup 到 Tier-2 等于在宿主生命周期之外
多留一份密钥副本，`host_free` 之后没人保证抹干净。

跨模块只暴露 accessor（`host_sessions` / `host_perm_count` / `host_ask_count` / …）而不是视图本身 ——
门禁与别的模块拿不到 `AgentHost` 的字段布局，也不该拿。

### 22.2 门禁抓到的三处

1. **`session_open` 的语义错位（P4-1 带进来的真缺陷）**：它原本「有档即读，读不动就新建」，
   于是**盘上没这东西**与**读回来一条空的**在调用方看是同一个返回值。`m_session_new` 因此
   恒报 `mounted=1`，而那条新建的又是拿 `ws_root=0` 建的 —— 工作区丢了。改成只读盘、没有回 0
   （新建归调用方，它手上有 `ws_root`）。连带把 `agent_session` 的 `t7.open_new` 三条重写成
   open(缺)→save→open 的往返：`open` 的契约变了，钉它的断言必须跟着变，这是代码改引起的
   期望重订，不是把断言放宽。
2. **`rpc_req_parse` 里 id 的落行时机（§21.3 缺陷 1 的另一半）**：id 虽然判完就落行了，
   但版本与方法仍排在它前面，于是「版本写错」或「方法为空」的帧把已经判好的 id 丢掉 ——
   回音认不出主人，客户端那头的待答表只能靠超时收，而超时在审批里等于拒。把 id 块提到最前。
   `agent_rpc` 的 9 条期望随之重订（`t2.*-id` 三条、`t3.*-version/method` 四条、`t6.trunc-brace` 一条）。
3. **一行 `</content>` 混进了门禁文件尾巴**：`bscc` 报「syntax error: unexpected '<'」，
   `bshost` 却静默跑完 —— 两个宿主对尾部垃圾的态度不一样。这种只在差分里现形的东西，
   正是 §门禁规则里「两侧都要跑」的理由，而不只是「输出要一致」。

### 22.3 一处假覆盖（突变逼出来的）

`t15` 本意测「墙钟到点即拒」，却把 `pump_budget` 留成 64、每次 ask 睡 3ms：64 次要 192ms，
钟 30ms 先到 —— 收口的到底是哪一个，断言里读不出来。把额度抬到 40 并补一条
「停下时不足 20 次」，钟与额度才各钉各的：M8（去掉墙钟判点）只红 `t15`，
M9（去掉额度判点）只红 `t16`。**两条拒出口共用一条断言 = 一条都没测。**

### 22.4 stdio 主循环：一处 runtime 上限与一次差分假红

`host_serve_stdio` / `host_read_line` 补上「一行进一行出」那一圈。三点值得记：

1. **不用 runtime 的 `hub_readline`**。它 `fgets` 进一个 4096 的栈 buf，一行超 4095 字节就
   被拦腰断成两「行」，后半截根本不是 JSON —— 帧层回 `-32700`，那一条请求整个丢了。
   而「把一份文件塞进一句提示词」是本层日常。于是自读到 `'\n'`：`hub_getc` 逐字节、
   满则翻倍（4096→8192→16384，`tool_heap_zero` + `hub_memcpy` + 释放旧的 ——
   `hub_realloc` 走 `_bsa_realloc`，与 Tier-2 的 `hub_heap_alloc` 不是一套分配器，混用即坏）。
   尾随 `'\r'` 一并掉掉（对端可能是 CRLF）；末行没有换行也照样交出那一行 ——
   对端关掉写端那一刻正好说完最后一句，是合法收工，不是残帧。
2. **绝对计数器不许进逐字节期望**。`t17.never-pumped` 原本印 `G_ASK_N` 的绝对值，
   判据是「等于进入前的值」——bshost 印 17、bscc 印 16：那个绝对值里含着 `t15` 按墙钟
   泵出来的次数，两个宿主的秒表数本来就该不一样。改印差值，两侧立刻一致。
   **断言没错，印出来的数错**；这类差异只有差分跑看得见，单侧跑一百次都是绿的。
3. 同一条道理反过来用在限值上：`t15`/`t16` 现在各抬一头（墙钟紧、额度松 / 额度紧、墙钟松），
   两条拒出口才各自可判定，见 §22.3。

### 22.5 突变表（12 条，逐条验证能红）

| 突变 | 变红的判据 |
|---|---|
| `session/permission` 的 init 豁免去掉 | `t4.perm-exempt`（拿到 -106 而不是 -105） |
| `session/new` 的 DUP 判去掉 | `t7.dup` |
| prompt 的「无端点即拒」三条条件全去掉 | 4 条（`t8.no-llm`、历史与 turn 未动、`t9.history-grew` 连锁） |
| 审批收尾的默认值 `GUARD_ERR_DENY` 改成 0（fail-open） | 12 条（每种拒出口与计数） |
| `session/new` 从不读盘 | 2 条（`t7.reopen` 与 `t7.reopen-rows`） |
| `host_free` 里 `G_HOST = 0` 改成自赋值 | 2 条（`t2.singleton`、`t26.reborn`） |
| `is_notify` 恒 0（通知也回话） | 7 条（全部 `silent` 类） |
| 墙钟判点去掉 | `t15.stopwatch-not-quota` 一条 |
| 泵额度判点去掉 | `t16.spins` 一条 |
| `host_read_line` 的「读到东西」标记失效（`any = 1` → `any = any`） | 2 条 + 段错误（`t28.short`、`t28.long-*`） |
| CRLF 掉尾改成只认 `'\n'` | `t28.crlf-1` |
| 扩容上限钉死在 4095（等价于退回 `hub_readline`） | `t28.long-len` + 越界写崩 |

后三条的 `exit=139` 也算抓住：**门禁的判据是「跑不完」和「跑出来不一样」都算红**，
不只看 `ok=0`。

### 22.6 回归计数

`bash tests/run.sh` → **PASS=51 FAIL=8**：PASS 50→51（新增 `agent_host`，174 行输出 / 173 条断言），
FAIL 仍是 §11.1 那 8 条 media/font/png 遗留，按用户指示未动。
`agent_host.bs` / `rpc_frame.bs` / `session.bs` 与新门禁两侧 `--check` 均干净（bshost 静默、
bscc 走到「死代码消除」），两宿主跑出的 174 行 `cmp` 判等后才 cp 进 `tests/expected/agent_host.out`；
bshost 连跑 5 次、bscc 连跑 3 次，八份输出互相 `cmp` 全等（`hub_readline` 那条 4095 上限、
`t15` 的秒表数都是在这一步暴露成「两侧不一样」的，见 §22.4）。开局也 `sweep()`：
上一轮崩在半路留下的磁盘档会让 `session/new` 走「挂回旧会话」那条，`mounted` 就成了 1 ——
那时比的已经是上一轮的断言。`agent_rpc` 与 `agent_session` 各自重订后两侧仍 `cmp` 判等。

---

## 二十三、P5 系统提示构建器（`prompt_build.bs` + `prompt_build` 门禁）（2026-09-23 会话）

### 23.1 落地的形状

`prompt_build.bs` 是需求 11 那四层的**合流点**：骨架六行 + 账户工作区 + L0 能力地图 +
L2 作用域预取 + 画像分档规则，渲成一段有预算的 Tier-2 文本，再就地改写链首那条 system 行。
载体是 `PromptCtx`（`HUB_PROMPT_CTX = 1236`，SIZE 96，`core.bs` 双表与区间上限同时改到 1236），
进程单例 `G_PB` 的原因是 `OrchCfg.fill: fn(Ptr) -> Void @ 40` 没有回调用户上下文那一格
（与 `ToolCtx.approve_fn` 同形状同后果，见 §22.1）。码族 `PB_ERR_ARG -111` / `PB_ERR_ROW -112`，
外加一个**正数**结局 `PB_UNCHANGED = 1`（文本没变：不改链、不记 `installs`）。

三条判据的形状记在这里，免得后人当"缺陷"修掉：
「本轮点名了哪些文件」**从消息链反推**（链尾 `PB_WINDOW=16` 行里 assistant 的
`tool_calls.path`），不另立一份会漂移的状态；注入**不涨行数**（就地改写）；
任何没写进去的东西必须出现在 `(+N 段未注入…)` 里 —— 沉降会说话是这层的生死线。

### 23.2 门禁与突变逼出来的五处模块真缺陷

1. **截断标记把预算算在自己头上**。`pb_sink_put` 无条件为每段正文保留 `PB_SINK_MARK=128`，
   而标记本身也要走这条通道 —— 于是「快满了」的判据把标记自己的份额也当成已被占用，
   标记永远挤不掉、也永远写不进：正文丢了，话却没说。改成**只有正文写**（`tally == 1`）
   才保留，标记走 `pb_sink_quiet` 直接写进那份保留里。留着就是这条纪律的自毁。
2. **「说话」只数 focus 的账**。`dropped` 原先只含 focus 侧的丢弃，sink 侧（地图/预取整段
   没挤进去）另有一个计数器却没人汇总。新增 `pb_sink_dropped`，
   `total_drop = dropped + pb_sink_dropped(s)`。两处丢弃合起来才是「本轮少给了什么」。
3. **低于骨架下限的预算渲出一段只有标记没有骨架的提示词**。补 `pb_skel_floor()`
   （`PB_SINK_MARK + 1 + Σ 六行骨架`，本会话实测 **993**），`pb_set_budget` 在
   **设进去的那一刻**拒掉过小的 `total`（保持原值，不清零）—— 等渲染时才拒绝，
   调用方只拿到一个 0，查不到是自己填的数太小。
4. **`pb_focus` 在 `n <= focus_max` 时提前 return，跳过了字典序排序**。确定性正好在
   最常见的情形（本轮只点了两三个文件）下失效：实测 `ws/k/big.bs` 排在 `ws/a/tool.bs` 前面
   —— 段落次序变成日志次序，两台机器渲染出两份系统提示词。改成排序**恒跑**，
   `keep = min(focus_max, n)` 只决定剪不剪尾。门禁补 `t14c.sorted-first-is-tool`，
   突变 `m25-no-sort`（`let j: I32 = keep`）钉住它。
5. **`focus_max` 剪掉的文件不计数**。槽满、路径过长都记了 `dropped`，唯独「点名的比配额多」
   这一宗最大的没记 —— 模型看不见文件，也看不见自己该去 `api_lookup`。补
   `pb_count_drop(drop, n - keep)`，判据 `t8.speaks-focus-drop`（断言 `(+2 段未注入`）。

顺带两处形状收紧：`dropped` 的三处写入收进唯一落点 `pb_count_drop`（判空只写一遍，
不散在三条丢弃路径上）；focus 槽的索引界从「调用方保证」改成函数内可自查的字节跨度
（`when n * 8 + 8 > PB_FOCUS_RAW * 8`），`pb_focus` 里也补一道 `keep > PB_FOCUS_RAW` 的兜底夹。

### 23.3 门禁自己的三处假绿（比模块缺陷更贵）

1. **`count_of` 把相对偏移加在固定基址上** → 2,0,2,0 振荡，整条门禁挂死（`exit 124`）。
   判据不是「断言写错」那么轻：一条写错的辅助函数能把门禁吊死，而 `--quiet` 下只看到超时。
   修法是绝对游标 `pos = pos + at + nn`，注释记下为什么不能退回相对写法。
   定位全程靠 `stdbuf -o0 -e0` + 一条临时探针门禁，否则连停在哪个函数都不知道。
2. **公平性测不到，两轮白过**。`t14c` 用 184 字节那块测「每文件至少 256」，
   但 184 + 49 在 256 和「不夹的 400」下**都装得下** —— 把 `share = scope_cap / kept`
   改成人手一份全额，门禁照样全绿（`m21` 两轮存活）。补第二块预取正文 `SRC_HEAVY`/`SRC_FATH`
   （≈294 字节），把可用窗口钉在 `(207, 351]`：整块收得下的判据是 **`T + 49 <= cap`**
   （`ckb_scope_api` 每行先扣 `CKB_SCOPE_MARK=48`，收尾再留 1），不是 `T <= cap`。
   窗口本身由 `t21.block-in-window` 断言 pin 住 —— 改了被试正文，pin 先红，不会静默失去覆盖。
3. **一次误推、两条杂症**。第一次把 big.bs 的「块」量成 250 字节，是因为 §23.2 之 4 那个
   排序 bug 让块一直延伸到渲染末尾，把 tool.bs 那段也算进去了 —— 前提错在代码里，
   不只在断言里。另有：一条比较**已释放指针**的悬挂断言（`t14c.tight-total`）删掉；
   一段 tag 与 §十七 撞号，`t17.*` 改名 `t14c.*`。

### 23.4 本轮新验证的 runtime / 工具事实

- **`hub_strcmp` 是真 `strcmp`**。实测 `("ws/a/tool.bs","ws/k/big.bs") = -10`、反向 `+10`、
  相等 `0`、`"aa"/"ab" = -1`。排序、去重和「同文本不动链」三处都直接用它，不需要自写比较。
- **`hub_strlen` 回 `I32`**（`bootcompiler/bscc_runtime.h:404`）。安全预扫描报的
  「I64→I32 截断」是误报，不要照它加 cast 绕圈。
- **`json_decode` 只认对象根**（`L4-domain/codec/document/json.bs:380`：`json_cur() != '{'` 即回 0）。
  而 `tool_calls` 的根是**数组**，所以 `prompt_build` 包一层 `{"__calls":[…]}`（`PB_CALLS_KEY`）
  再解 —— 不改 codec，代价是多一次分配。这条限制要记着：任何想直接解数组的模块都会撞上。
- **`sed -E` 里 `(` 是分组**：变异模式要匹配字面左括号必须写 `\(`，否则整条模式静默 NOOP，
  报出来的「SURVIVED」其实是「没改成功」。本轮两条变异（m07/m24）就是这么白过了两轮。
- **安全预扫描的快照滞后 2～3 次编辑**：它报的行号常是上一版内容，同一处 `slots` 索引
  连着报了五轮。判据是读当前文件确认守卫在不在，不是照它再改一遍（照改会出事故：
  本轮就因此把 `pb_slot_has` 的判重那一行连带删掉了一次，靠 `--check` + 输出 md5 才没漏过去）。

### 23.5 突变表（26 条，25 条变红）

| 突变（一行改坏） | 变红的判据 |
|---|---|
| 标记也保留 128（`need = n`） | 12 条 |
| sink 的 floor 判去掉（`cap <= 0`） | 3 条 |
| 预算下限判成 `total > 0` | 2 条 |
| `total_drop` 不含 sink 侧 / 只含 sink 侧 | 各 4 条 / 2 条 |
| tool_calls 不包对象根（直解数组） | 38 条（整段预取消失） |
| 去重判去掉 / 判重键取反 | 4 条 / 38 条 |
| 排序比较符反向 / 排序整体不跑 | 6 条 / 6 条 |
| 窗口判去掉（全链都算） | 38 条 |
| 剪尾取「最前」而非「最后」 | 8 条 |
| 链首非 system 也追加（不头插） | 31 条 |
| 「同文本不动链」失效 | 7 条 |
| `./` 归一判去掉 / 路径过长判 4 倍宽 | 各 3 条 / 2 条 |
| `G_PB` 不复位 / `pb_is_prompt` 去掉 | 1 条 / 段错误 |
| 份额下限 256 去掉 / 份额不除 | 4 条 / 2 条 |
| `focus_max` 剪尾不计数 | 2 条 |
| `pb_skel_floor` 少加 1 | 2 条 |
| 骨架少一行 | 1 条 |
| 空预算判据少 1（写越界） | 4 条 |
| 索引未装载那句前面塞 "XX" | **SURVIVED（刻意）** |

最后一条按设计放过：它改的是 `(索引未装载…)` 的**文案前缀**，而门禁按子串判在。
散文不是契约 —— 为了红它去断言整句逐字节，下次改文案就要重订期望。
契约由「计数与去向」那几条守着（`t3.map-absent` / `t9.says-so` / `t11.speaks`）。

### 23.6 宿主接线（`agent_host.bs` + `agent_host` 门禁扩段）

构建器自己是接不上活的：`OrchCfg.fill` 那一格要有人设。P5 收尾把它接在宿主上：

- `AgentHost` 用**已有的填充位** `@168` 多挂一个 `prompt: Ptr`，`AGENT_HOST_SIZE` 仍是 176
  （不加长度就不动布局版本，也就不必动 `host_free` 之外任何一处）。
- `host_mount_prompt(h, index)`：建 `PromptCtx` 并 `pb_mount`。**挂两次回 `HOST_ERR_DUP`**
  —— 第二次会把前一份永远留在 `G_PB` 里（单例被覆盖，没人再能释放它）。
  索引可以是 0：那是「宿主还没装载」的常态，地图段自己会写「索引未装载」。
- `m_session_prompt` 在 `orch_cfg_new` 之后**无条件** `orch_cfg_set_fill(cfg, pb_fill)`。
  不判 `hv.prompt`：`pb_fill` 没挂载时一律不动链，判了就是多一处
  「接了但没生效」查不出来的分支（首版就是先写了 `when hv.prompt != 0`，
  于是 §六 的 `t9.history-grew` 与 §九又四分之三 的挂载段各测一半，合起来仍看不出漏判）。
- `host_free` 里构建器**先于**宿主自己的三份字符串释放，并复位 `G_PB`：
  宿主没了还留着它，`t26.reborn` 那条新宿主会在别人账户的链上注入本账户的地图。

门禁扩段（`t29.*`，18 条）钉住四件事：没挂时行为逐字节不变（既有 174 行期望一字未改就是证据）、
挂载 → 一回合链上多两条（system 头插 + 用户句）、`renders` 与 `installs` 是两个数、
拆宿主后 `pb_current()` 归 0。其中一条是**门禁先写错、被自己抓回来**的：
`t29.installs-second` 我按「第二回合也重写一次」写成 2，实测 1 ——
两轮之间只多了一句用户话，点名文件仍是空，系统文本逐字节相同 → 按纪律不动链。
**这条断言因此比 `+1` 值钱**：它同时测「同文本不动」和「两个计数器各数各的」。

### 23.7 回归计数

`bash tests/run.sh` → **PASS=52 FAIL=8**：PASS 51→52（新增 `prompt_build`，186 行输出 / 185 条断言），
FAIL 仍是 §11.1 那 8 条 media/font/png 遗留，按用户指示未动。
宿主接线之后重跑：仍 **PASS=52 FAIL=8**（`agent_host` 从 174 行 / 173 断言长到 **192 行 / 191 断言**，
是同一门禁扩段，不是新增门禁）。`tests/errors.sh` PASS=10 FAIL=0；`tests/scan.sh` 143 文件 134 clean，
`prompt_build.bs` 与其门禁均不在错误名单里。
两侧 `--check` 干净（bshost 静默、bscc 走到「死代码消除」），
bshost 连跑 5 次 + bscc 连跑 3 次八份输出互相 `cmp` 全等，
逐字节一致的 md5 为 `c201a1c53a1974b97fefa55f539ea1fc`，才 cp 进 `tests/expected/prompt_build.out`。
扩段后的 `agent_host` 同样先做到 bshost 五跑 + bscc 一跑六份 `cmp` 全等
（md5 `92cfdae74c006d7e89ccf9f168029ca7`）才重订 `tests/expected/agent_host.out` ——
它原本是 §22 那批期望的原样，**未挂载路径一字未改**就是这次接线的回归证据。
本层不新建 `.out` 以外的期望、不松任何既有门禁（重订的是本会话自己新建的那条）。

---

## 二十四、P6 分级记忆（`memory/store.bs` + `memory_store` 门禁）（2026-09-23 会话）

### 24.1 落地的形状

`memory/store.bs` 存的是**跨轮存活**的那三类东西：bug 库（`key=bug:E1007`，载荷是"上次怎么修好的"）、
事实（项目约定）、偏好（用户口味）。载体 `MemEntry`（SIZE 48，`kind` 后三个补齐位让 `count` 落在 4 的对齐位）
串成三条链，装在 `MemStore`（`HUB_MEM_STORE = 1228`，`core.bs` 早已注册，**SIZE 80**）。
码族 `MEM_ERR_ARG -121 / FULL -122 / NOMEM -123 / DEGRADED -124 / VERSION -125 / WRITE -126`。

六条写下来的决定（都各有一条判据守着，不是口味）：

1. **三张表而不是一张带 kind 的表** —— 溢出策略不同：bug 满了挤掉最差的一条，facts/prefs 满了直接拒收。
   一张表就得把策略做成 per-row 分支，而"满了怎么办"恰恰是这三类记忆唯一真正分歧的地方。
2. **链表恒按 key 升序**，且这个不变量立在**唯一的写入口** `mem_list_ins` 上，不是落盘时排一次序。
   落盘才排序 = 内存里是乱的，渲染与 `mem_lookup` 就跟文件不是一回事；立在写入口，字节确定性是顺带的结果。
   门禁 §八 用「同一批条目、两个 store、不同注入顺序、固定 ts ⇒ 文件逐字节相同」测它。
3. **key 短、可见、不含 Tab/换行/引号/反斜杠，超长拒收不截断**。key 是检索键，截断会把两条不同的
   记忆伪装成同一条；val/fix 才走 `mem_squeeze`（可截，因为它是给人读的正文）。
4. **新来者永不参与淘汰** —— 它恒为 `count=1` 且 ts 最新，让它参选等于「满表永远进不来新条目」。
   所以 `mem_list_worst` 只在**已存在**的条目里挑。
5. **坏档不当空档用**（承 §23 的 ckb 纪律）：version 不认识 / `entries` 不是数组 / 任一条 key 非法
   ⇒ 整表装载失败回负码。交出一张空表，下一次 `mem_save` 就把磁盘清零了。
6. **退化覆盖保护**三条判据在任何写盘之前判完（内存条数 < 磁盘一半、磁盘 < `MEM_MIN_ROWS`、
   读写不匹配），`force` 只放行第一条，后两条 force 也不给过。

### 24.2 门禁逼出来的七处模块真缺陷

1. **`mem_list_ins` 的中插路径把新节点丢了**：`vp.next = cur` 应为 `vp.next = node`。
   后果不是"顺序不对"而是**新节点根本没进链** —— 头之外的插入全凭空蒸发，19/21 条判据同时红
   （文件不按 key 序、渲染行数不对、merge 误报 `-122`、退化保护不触发、`mem_forget` 返 0）。
   一条赋值写错，症状散在五个不相干的判据上 —— 这就是为什么 §零 要先把链的形状钉死。
2. **`mem_forget` 先释放后摘链**：`tool_heap_free(node)` 之后才从 `node` 读 `next`，读的是已释放内存。
   改成先取 `next` 再释放。这类 bug 在本地跑得"对"，只在堆被复用时才咬人。
3. **`mem_note` 先淘汰再分配新人**：`mem_entry_new` 回 0（Tier-2 耗尽）时，旧条目已经被挤掉了，
   净效果是"记了一条新的、结果少了一条旧的"，且没人报错。改成**先造后挤**。
4. **`mem_entry_merge` 先释放旧文本再复制新文本**：中间那次 `tool_heap_dup_text` 失败时，
   记忆内容静默变空 —— 而空值与"这条记忆不存在"在 `mem_lookup` 上不可区分。改成**先复制后释放**。
5. **`mem_squeeze` 会把中文毁掉**：原写法把「所有 ≥127 的字节」一律压成空格，
   于是 `"修法"` 变成 `"    "`。记忆载荷本来就是中文的。现在只压控制字符（`c < 33 || c == 127`）。
   补判据 `t3.keep-chinese`，突变 `m30-squeeze-ctl`（只压 `<32`，放过 DEL）由 `t3` 与 `t2` 合力变红。
6. **`mem_save` / `mem_load` 用 U8 循环计数**（`k = k + 1` 不能回写 U8 变量）→ 换 I32 索引 + `mem_kind_at(i)`。
7. **I/O 失败被报成 `MEM_ERR_ARG`**：调用方参数没错，错的是磁盘；回 `-121` 等于把故障指向错的人。
   新增 `MEM_ERR_WRITE -126`。

### 24.3 门禁自己的两条错期望 + 两条变异后才补上的判据

- `t4.chain_last` 我按"`mem_list_worst` 就是最后一个 key"写，实测不稳：ts 粒度不足时并列条目谁先谁后
  不确定。改成 `chain_key_at` 对 `aa ab e1 mz q7` 六点顺序走查 —— 钉"链序"这个真不变量，
  别拿"淘汰挑谁"当排序证据。
- `t9.count_mismatch` 我当坏档写，其实只带 `key` 的一行是合法的 bump-only 条目，装载成功是**正确行为**。
  换成 `t9.bad_key_after_good`（第一条好、第二条 key 非法才算坏档）—— 这一条重要：
  它测的是"部分坏"必须整体拒收，而原期望测的是"字段少"，两回事。
- **m12（`mem_is_worse` 去掉 ts 比较）第一轮存活**：原 tie 用例两条候选 ts 相同，tiebreak 直接落到 key，
  等于没测 ts。补 `t5.tie_ts_beats_key`（count 相同、ts 与 key 顺序**相反**）才变红。
- **m17（尾标 `<` 改 `<=`）分析后判定为不可达**：写满 buffer 少一个终止符需要 `w + mn == out_cap`，
  而正文入取每行预留 `MEM_MARK=64` > 标记实测 35 字节 ⇒ `w + mn ≤ out_cap − 29`，永远差着一截。
  仍补 `t7.every_cap_terminates`（逐格扫 `cap ∈ [65,260)`，断言 `hub_strlen(res) < cap`）：
  把"最后一个字节必留终止符"当一般不变量钉住，而不是依赖"当前标记短"这个巧合。
- `m27-want-clamp`（去掉 `want > n` 夹取）与 `m29-mkpath-file`（去掉 `i > 0`）同判等价：
  前者被循环里 `e == 0 → dropped++` 正好补回，输出逐字节相同（夹取的真实价值是少分配临时数组）；
  后者只会对空串 `hub_mkdir`，其返回值本就被忽略。**等价突变不是门禁的失败，是它的边界** ——
  记下来免得后人拿它们当"已经覆盖到了"的证据。

### 24.4 本轮新验证的语言 / 工具事实

- **`sed -E` 里 `+` 是量词**：`s/v.count = v.count + 1/…/` 静默 NOOP（` +` 吃空格，然后要求 `1`，
  而正文那里是 `+`）。字面加号必须写 `[+]`。本轮 m16/m17/m24 三条因此白跑一轮 —— 与 §23.4 的 `(` 同族。
- **电池里的 sed 模式不得跨行**：m22/m25/m26/m27/m30 五条原样写的是带缩进的多行上下文，
  `sed` 逐行处理永远匹配不上。全部改成单行锚定（`s/^    v.count = 1$/…/`）后才生效。
- **`ptr_read_u8(...) -> U8` 传给 `code()` 要 `as I32`**（E1007 一族）。
- **`tool_heap_zero` 收 I32 不是 U64**；`hub_format` 结果进 `Ptr` 槽要 `as Ptr`。
- **E0003 重复符号**：两次 Edit 各加了一行 `MEM_ERR_WRITE`，编译器直接指出重复 —— 比人肉 diff 快。
- **确定性这类"顺序无关"的断言必须固定 ts**：否则两份文件的字节全等可能只是计时巧合。

### 24.5 突变表（30 条，27 变红，3 条等价）

| 突变 | 变红判据数 | | 突变 | 变红判据数 |
|---|---|---|---|---|
| 头插不接尾（`vn.next = 0`） | 8 | | 淘汰不看 ts | 1（补判据后） |
| 中插丢新节点（回归 §24.2 之 1） | 18 | | `is_better` count / key 反向 | 2 / 4 |
| key 升序判反向 | 11 | | 淘汰计数写死 0 | 2 |
| key 控制字符放行 | 9 | | 整行原子不预留标记 | 3 |
| 引号 / 反斜杠放行 | 1 / 2 | | 尾标 `<` 改 `<=` | **等价** |
| key 长度界 off-by-one | 1 | | 退化判据 `mem*2<disk` 改 `mem<disk` | 1 |
| 正文长度界 off-by-one | 1 | | 行数下限去掉 | 2 |
| facts 也允许淘汰 | 段错误（4 红） | | version 校验写死 `0 == 1` | 1 |
| cap 判 `>`（可为 +1） | 7 | | 部分装载不再整体拒收 | 2 |
| worst 的 count 比较反向 | 4 | | 落盘成功仍留 dirty | 2 |

（续）三表头写串字段 = 段错误 / 合并时 count 不自增 = 6 / `mem_note` 不判 `val != 0` = 1 /
新条目 count 初始化成 0 = 9 / `mem_bump` 带上 val+fix = 7 / `mkpath` 少 `i>0` = **等价** /
`squeeze` 放过 DEL = 0 红但 rc=1（长度判先红）/ `want > n` 夹取去掉 = **等价**。
电池脚本 `/tmp/mem_mut.sh`（+ 两个补跑），每轮起 `cp` 备份、结 `cmp` 确认还原（`restored: same`），
**全程前台跑**（§23 的教训：后台电池被杀会把突变留在源文件里）。

### 24.6 回归

`bash tests/run.sh memory_store` → **PASS=1 FAIL=0**；**194 条断言 / 195 行期望**。
bshost 五跑 + bscc 一跑输出互相全等（6115 字节），才 `cp` 进 `tests/expected/memory_store.out`
（本会话自己新建的期望，不是改别人的考卷）。
`bin/bshost --check` 与 `bin/bscc --check` 对 `memory/store.bs` 均干净。
全量 `tests/run.sh` 本轮未重跑（用户指示：8 条 media/font/png 遗留红先不管，专注 agent 系统）。

### 24.7 还欠的接线（不当已完成的假象）

- `ToolCtx` **没有 `mem` 槽**（`cc @ 80`，SIZE 88 已满），记忆表目前谁也拿不到它。
  挂载点要么扩 `ToolCtx`，要么走 `AgentHost`（§23.6 用 `@168` 空位挂 `prompt` 是同一条路）。
- `mem_mkpath` 与 `sess_mkpath` 是同一段代码的两份拷贝。上提需要一个明确的宿主级归属模块，
  现在动它等于在 P6 里顺手改 P4 —— 记在这里，不做。
- 提示词消费端（`prompt_build` 读 `mem_render` 拼进骨架）尚未接：接的时候"渲染装不下必说话"
  那条纪律要在两层各测一遍，因为预算是两层各自扣的。

---

## 二十五、P6 模型画像（`llm/model_profile.bs` + `model_profile` 门禁）（2026-09-23 会话）

### 25.1 落地的形状

`llm/model_profile.bs` 记的是**结构性**的一件事（这个模型要不要人喂语言规约）加一组教训
（它反复栽在哪）。载体 `PrfLesson`（SIZE 32：`hits@0 / 补齐@4 / last_ms@8 / text@16 / next@24`）
串成一条按**文本升序**的链，装在 `ModelProfile`（`HUB_MODEL_PROFILE = 1225`，**SIZE 104**：
`provider@32 / model@40 / verdict@48 / pass@52 / fail@56 / lessons@64 / lesson_n@72 /
probe_ms@80 / rules@88 / dirty@96`）。码族 `PRF_ERR_ARG -131 / NAME -132 / FULL -133 /
VERSION -134 / WRITE -135 / NOMEM -136 / DEGRADED -137`。文件名 `<provider>__<model>.json`，
`__` 是分隔符 ⇒ 两个名字各自都不得含 `__`，否则 ("a__b","c") 与 ("a","b__c") 共用一份档案。

前六条决定（档位只由对照探测决定、运行期成败只加一句话不改档、教训序立在唯一写入口、
名字白名单且拒收不消毒、三格全灭不结论、坏档不当空档 + 退化保护）写在模块头。本轮**补第七条**：

7. **装载认名** —— 文件名是键，档里 `provider`/`model` 是自报户口，两份对不上（或压根没自报、
   或类型不对）⇒ `PRF_ERR_NAME`，整档拒收、内存里那份原封不动。
   `prf_save` **故意不查**这条：坏档没有 self-report 可凭、已经拒写了；再让「位置对、自称不对」
   的档也锁死写路径，这个键就再也写不回去 —— 长驻进程里没有比这更难自愈的状态。

### 25.2 门禁逼出来的七处模块真缺陷

1. **`prf_name_ok` 的区间写成阶梯**：`when c >= 97: … when c >= 65: … return 0` 这种「先大后小」
   的落法，`_`(95) 会掉进 A–Z 那一格被拒 —— 带下划线的模型名（`qwen_max`、`gpt-4o_mini`）**整个
   进不了文件名**，而这正是本层最该被画像的那批模型。改成三段各判各的独立区间。
   钉它的判据 `t2.name_under` 只有一行，成本远低于在调用方发现"档案莫名其妙丢了"。
2. **`prf_l_del` 先毁链后摘链**：把受害者 `next` 清零的那句写在 `prev.next = vn` 之前，
   于是 `vn` 已经是 0 —— 后半条链凭空断掉。我第一次的"修法"（把清零提前）方向反了，
   仍是错的；正确次序是**先捕获 `vn = victim.next`、再 relink、最后才清受害者自己的字段**。
   与 §24.2 之 2（`mem_forget` 先释放后摘链）同族：**单节点释放永远不等于链释放**。
3. **抬头装得下字节、装不下串**：`when h1 + tn > cap` 放行 `h1 + tn == cap`，
   于是 `tool_heap_zero(cap)` 的最后一格被正文占满、终止符没有位置。改成 `>= cap`。
   「返回缓冲的最后一个字节必须是那个 0」在门禁里当**一般不变量**逐格扫（`t7`），
   不依赖"当前正文刚好短"。
4. **剪掉正文时没人说话**：预算不够就悄悄少列几条教训 —— 消费端看到的是一段"完整"的规则文本，
   而它不知道少了几条。补尾标 `(+N 条教训未列：画像正文预算 D 字节已满)`，
   并把 `PRF_MARK` 从 48 提到 **64**：标记自己的长度必须装得进为它预留的那一格，
   否则"说了"这句话本身会被剪掉（P5/P6 在同一处摔过，§23.2）。
   更硬的一半：**尾标写不下就整段不给**（回 0），而不是给一段没有说明的残文。
5. **`prf_digest` 违反了本模块头的所有权契约**：它直接 `return hub_format(...)` 的返回值，
   而那是编译器管的 `string`；门禁按契约 `tool_heap_free` 它 → 运行时 `free(): invalid pointer`
   **整个进程被 abort**（不是某条判据红，是后面几百条全不跑）。改为 `tool_heap_dup_text` 后再交出去。
   `prf_synth / prf_digest / prf_rules / prf_lesson_at / prf_provider / prf_model` 六个出口
   统一钉上 `*_copies` 判据：**连调两次必须拿到两个不同指针**（只比文本相等测不出归属，
   也测不出"返回了同一个内建缓冲"）。
6. **`prf_load_file` 会把别家模型的档案静默并进这份**（本轮最值钱的一条）：`t8.foreign_names`
   期望 0 实得 1 —— 载荷合法就能灌进任意画像。两个模型共用一份教训，症状要几十轮之后才以
   "提示词里出现了这台机器从没栽过的坑"的形式冒出来，届时没有任何手段能追回原因。
   修法是 25.1 的第 7 条决定；顺带补上 `cnt > PRF_LESSON_MAX` 早退路径漏掉的 `ir_model_free(m)`
   （IR 模型泄漏在长驻进程里就是那条"越跑越大"的曲线）。
7. **档内自我重复的教训照单全收**：`["a","a"]` 被装成两条。本层链约定文本两两不同（save 永远
   写不出重复），收下就等于替来路不明的文件消毒 —— 与 4) 的白名单同一条路，**拒收不消毒**。
   补 `t9.load_dupes`。为了把 `cnt > MAX` 与 `cnt >= MAX` 钉死，另加 16 条互不相同的边界用例
   （`t9.load_at_max`）—— 只做重复用例的话，边界判据的 off-by-one 仍然无人看守。

### 25.3 门禁自己的三处错期望

- `t4.below_half` 我按"3 成 3 败 = 不到一半"写，实际 `prf_conservative` 是 `pass*2 < total`，
  3/6 恰好**等于**一半 ⇒ 不触发。改成 3 成 4 败，并把"恰好一半"单独钉成
  `t4.exactly_half_stays`：边界值要有一条判据站在它**不触发**的那一侧，否则改成 `<=` 也没人发现。
- `t9.load_foreign_selfreport` 的 fixture 里写了 `"verdict":"FULL"` —— 不是合法档位名，
  于是它被 -134 更早拒掉，报的是错的原因（`got=-134 want=-132`）。坏档用例的每一格都得是
  **只错一处**的，否则测的不是那条判据。
- `t8` 原有的"自报不符"块实际测的是"路径里没有这个文件"（名字压根没进文件），
  换成真的拿 `P_MAIN` 那份自报为 `openai/gpt-x` 的档案往 `qwen/m2` 画像上灌。
  **一条判据红，先问它测的是不是我以为的那个东西**，再问模块。

### 25.4 本轮新验证的语言 / 工具事实

- **`hub_format` 的返回值是编译器管的 `string`**，任何跨模块交出"看起来像堆串"的返回值，
  都要在出口当场 `tool_heap_dup_text`（§24.4 记的是类型转换，这条是生命周期，更贵）。
- **U8 返回值进 `-> I32` 的函数要 `as I32`**：`prf_verdict` 直接 `return v.verdict` 报 E1007。
- **`ir_child_count` 回 U64**，比较之前统一收成 I32，别把两种宽度混进同一个判据。
- **`sed -E` 的 `(` `)` 是分组**：本轮第一版电池有 13 条模式因此静默 NOOP（跑完"存活"，
  其实是没改），全部改写成 `\(` `\)`、字面 `+` 写 `[+]` 才生效；一次改写甚至把 sed 自己
  弄出 `Unmatched (`。电池每一轮结 `cmp` 确认"源文件已还原"，就是为了暴露 NOOP。
- **等价突变要写下来，不要为了变红去改判据**：本轮四条判定为等价/不可观测（见 25.5），
  留名免得后人拿它们当"这块已经覆盖到了"的证据。

### 25.5 突变表（六轮电池 / `/tmp/mp_mut/battery{,2..6}.sh`）

| 轮 | 变红 | 存活 | 存活者 |
|---|---|---|---|
| R1 名字与键 | 17 | 13 | 全是我自己的 NOOP 转义问题（见 25.4），重跑后归零 |
| R2 链与淘汰 | 13 | 2 | `prf_l_text` 泄漏（本仓无 oracle）、`cap <= PRF_MARK`（等价：CJK 抬头恒 > 64B） |
| R3 预算与尾标 | 8 | 6 | `h1 <= 0` 不可达、存在性判据被 `ir_kind` 蕴含，等 4 条同为等价 |
| R4 装载契约 | 10 | 4 + 1 NOOP | 补出 `names_model_after`、非文本 self-report、`lessons` 为串、UNTESTED 当不可读 四条判据 |
| R5 所有权 | 5 | **0** | `return s`（§25.2 之 5）由 abort 变红 |
| R6 复验 | 2 | 4 | 均为 R2/R3 已登记的等价者，无新增 |

R4 是唯一"存活者反过来补门禁"的一轮：四个真洞（`prf_names_match` 第二个字段没被改过、
self-report 类型不对、`lessons` 是字符串、UNTESTED 被当成读不懂）都是**判据缺口**而非模块缺陷。

### 25.6 回归

`bash tests/run.sh model_profile` → **PASS=1 FAIL=0**；`BSCC=bin/bscc` 同 → **PASS=1 FAIL=0**。
门禁 **331 条断言 / 331 行**，"失败 0 项"，exit 0；两引擎输出逐字节全等，才 `cp` 进
`tests/expected/model_profile.out`（本会话新建的期望，不是改别人的考卷）。
`bin/bshost --check` 干净（无输出）、`bin/bscc --check` 走到 `🗑️ 死代码消除`。
`tests/scan.sh` → `model_profile.bs / memory/store.bs / prompt_build.bs` 均 OK；
`tests/errors.sh` → **PASS=10 FAIL=0**（PRF 段 -131..-137 落进预留带）。
全量 `tests/run.sh` → **PASS=54 FAIL=8**，8 条仍是 media/font/png 遗留（用户指示本轮不管）。
README §3.5（104 字节布局）/ §五（PRF 七码）/ §八（profiles 行 + 装载认名）/ §十一（P6 已落地）同步。

### 25.7 还欠的接线（不当已完成的假象）

- **没有运行时消费者**：`prf_load / prf_refresh / prf_save` 目前只被门禁调。
  接法与 §24.7 同一处 —— `ToolCtx` 无 `mem`/`prf` 槽，走 `AgentHost` 空位挂。
- **探测矩阵本身没跑**：bare/hint/rules 三格真生成一次需要 LLM 往返，属 P7 之后的事；
  本层只吃一个掩码（`prf_probe_settle(p, mask, ms)`），这层契约是完整的，上游还是空的。
- `prf_synth` 的预算今天由调用方给死；`prompt_build` 那层的总预算与它如何分配（谁先扣、
  谁让步）还没定，两条纪律各测各的 ⇒ 接的时候要在**两层各测一遍**（承 §24.7 最后一条）。
- `prf_mkpath` / `mem_mkpath` / `sess_mkpath` 现在是三份拷贝，需要一个明确的宿主级归属模块再上提。
- 代理可执行 `main`（加载索引并调 `host_mount_prompt`）仍未落地，见 README §十一。

---

## 二十六、任务树与计划硬校验（`task_tree.bs` + `task_tree` 门禁）（2026-09-23 会话）

README §七 那句「校验要么真跑、要么不存在」今天有了对应的代码与考卷。这一层是
外循环的骨架，所以它必须比别的层更**不许挂住** —— 本节七条模块缺陷里有三条正是挂死。

### 26.1 落地的形状

- 视图逐字段照 README §3.5：`TaskNode` SIZE 72（`id@0 title@8 deps@16 kind@24 state@25
  attempts@28 produced@32 verify_cmd@40 verdict@48 err@56 next@64`）、
  `TaskPlan` SIZE 56（`header@0 nodes@32 count@40 valid@44 reject_reason@48`）。门禁 t0 钉死。
- 码族 `TREE_ERR_*` = -141..-149（`core.bs` 里预留的 1226/`HUB_TASK_PLAN` 一并接上）。
  **没有** VERSION / WRITE / DEGRADED：本层不落盘（判断 5），少三个码正是这条决定的可见后果。
- 七个判断写进模块头：① 校验只判一次、结论写回计划；② `--check` 判词不判子串、
  且只扫 `verify_cmd`；③ 写类节点用 `kind=PRODUCE` 表达且必须声明 `produced`，
  路径逃逸不在本层判（归 `tool_path` + `tool_guard`，判两遍会漂移）；④ 树只增不删，
  作废走 `SKIPPED` 状态；⑤ 不落盘；⑥ deps 在唯一写入口解析成 id 指针数组
  （空白不是状态、重复 dep 当场拒）；⑦ 判环走带「已看过」表的走查。
- 常量：`TREE_ID_MAX 32`、title/path/cmd 各 256、`ERRTEXT 512`、`DEP_MAX 8`、`NODE_MAX 12`、
  `ATTEMPTS_MAX 3`、`RENDER_MAX 2048`、`MARK 64`。

### 26.2 模块缺陷（门禁先看见的七条）

1. **空串字段被当成内存耗尽**。`tool_heap_dup_text("")` 返回 0，与 OOM 同形，于是
   「没写 title」被报成 `-147 NOMEM`。修法是把判据立在唯一出口 `tree_copy_failed(src, dup)`：
   **dup 非 0 一律算成功**。症状：`t3.empty_title` 红。
2. **校验拒绝全部返回 0**。`return tree_verdict_set(...)` —— 那个函数只会回 0，
   于是「带结论码」这条路整个是断的，计划被拒了调用方却以为通过。改成先算 `rc`、
   落结论、再 `return rc`。症状一次出四条（`t4.validate_noverify`、`t5.change_needs_write`、
   `t5.again`、`t6.fwd_missing`）。**这是本轮最贵的一条**：它不影响任何 happy path，
   只影响失败路径，而失败路径正是这层存在的全部理由。
3. **`tree_plan_settle` 数的是趟数，不是条数**。调用方要回答「这一手砸了多少活」，
   加一个 `moved` 计数逐趟累加。症状：`t8.cascade got=1 want=3`。
4. **`tree_render` / `tree_ready` 里 free 了 `hub_format` 的返回值** → `free(): invalid pointer`
   当场 abort。与 §25.2 之 5 同族，同一个坑第二次踩：抬头 `head`、单行 `line`、尾标 `mark`
   全是编译器管理的串，一律**不 free**。`ready` 重写成两趟单缓冲（先 `tree_ready_n` 数数，
   再落笔），省掉一次串接。
5. **判环在稠密图上指数爆炸**。判断 7 最初的实现是「递归走 deps + 深度上限（≤ 节点数）」，
   上限只挡住无限、挡不住指数：t6 那团六节点互相指着的图，问一个到不了的目标，
   实测 **25 秒不返回**（`timeout 25` 吃掉，零输出）。换成带「已看过」表的走查后 **0.6 秒**。
   对照实验：同一图、同一入口、同一 `timeout`，只差 `tree_reaches` 的实现。
   于是这条判断被改写成可检验的形状 —— 门禁里 `t6.dense_*` + `t6.reaches_unknown`，
   判据就是**门禁跑得完**。
6. **`tree_ready` 的截断分支是死循环**：`cur = tree_next(cur)` 的缩进落在 `when stop == 0:` 块里，
   于是 `stop` 一置真，链就再也不往前走。这条只有「预算不够列完」时发作 —— 而那恰好是
   §26.4 之前没有断言覆盖的唯一分支。补 `t10.ready_130/170/240/300` 四格 + 逐格扫之后，
   它才成为可红的。**「截断必被测」不是一句口号**：不测这一格，这层就带着一个挂死上线。
7. **渲染不留尾标位子**。落笔判据写成 `w + ln >= out_cap`，等到真写不下了才丢节点，
   剩下的空档可能连 56 字节的尾标都塞不进 → 走到「整段不给」，于是「少列必说话」
   在中间那一档直接消失。改成 `w + ln >= out_cap - TREE_MARK`，与 P5/P6 同一条口径。
   症状：`t10.small_speaks` 红（这一条从上轮就红着，只是当时归错给了期望）。

### 26.3 门禁自己算错的地方

- **`loop:` 当 `while:` 用会挂死**：`when si < 420: ... si = si + 1` —— 条件转假时整块跳过，
  既不自增也不 break，从此空转。BS 的 `loop:` 只有 `break` 一个出口，
  循环守卫必须写成 `when 结束条件: break`。这就是那条「两分钟前台超时」的真凶之一
  （另一条是 §26.2 之 5）。
- 容量格位是**猜的**：`tree_render(p10, 170)` 里 170 连一行都放不下（抬头 69 + 尾标 56）。
  先用探针把 129/130/170/240/260/300 各档列出几行量出来，再挑格位下断言，
  并把「三格数字是量出来的」写进门禁注释。
- `rep(120, 4)` 给的是 `"xxxx"`，我在期望里写成 `"hhhh"`；顺手补一条 `t3.own_mutated`
  （改自己的缓冲，树上的副本必须不动）—— 只测「文本相等」证明不了复制。
- 往已经满员的计划里再加一个节点 ⇒ `-146`，不是我的复制断言坏了。
- `t8.cascade` 期望 2 实为 3：菱形合流节点在第二趟才被标，这是**实现正确、期望错了**。
- `t11.empty_shape`：我原本要 `tree_shape_ok` 也报 `NODE`。分工其实是清楚的 ——
  逐节点走查对空树没有意见（0），「这还不是一份计划」由 `tree_validate_plan` 说
  （`t11.empty_plan` + `empty_reason` 两条已在）。宿主拿 `shape_ok` 做增量检查时
  不该顺带给出「可用」的结论，于是断言改成 `0` 并写下这句分工。
- `E0003 符号已定义`：同一作用域里 `pb` 与 t3 撞名，改叫 `putb`。

### 26.4 语言与工具事实（本轮新增）

- `hub_format` 的返回值归编译器管：`tool_heap_free` 它 = abort。第二次踩（§25.2 之 5）。
- `loop:` 无 `continue`、无循环守卫语义；`when` 块缩进决定语句归属（§26.2 之 6）。
- 探针文件一律用 Write 工具落盘：`printf` 会把 `%d` 当格式串吃掉（本轮又误判一次）。
- `tree_put` 这类"落笔原语"值得被门禁**直接调**：`t10.put_exact` 钉「正好写满也算写不下」，
  比在渲染里构造一个恰好写满的格位便宜得多。

### 26.5 变异检验（19 个变异体）

| 变异 | 判据 | 结果 |
|---|---|---|
| M1 校验门要求放宽 | `verify_ready == 0` → `== 2` | **RED** `t4.validate_noverify` |
| M2a/M2b `--check` 只判一侧边界 | 前界/后界 `> 32` → `> 0` | **RED** 各 19/20 条 |
| M3 不判环 | `tree_reaches(...) == 1` → `== 2` | **RED** `t6.cycle2/cycle4` |
| M4 判环去掉「已看过」表 | `tree_ptr_in(...) == 0` → `<= 1` | SURVIVED（队列上限让它仍答对，只是多走几步）|
| M4′ 换回递归 + 深度上限 | 真实旧实现 | **RED：exit 124（30 秒上限吃掉，t6.dense 之后不再输出）** |
| M5 渲染不留尾标位 | 去掉 `- TREE_MARK` | **RED** `t10.none_fit_*` |
| M6 尾标写不下仍交残文 | 去掉 `w + mn >= out_cap` 一支 | SURVIVED（有 M5 的位子在，这一支按构造不可达）|
| M7 `tree_put` 允许正好写满 | `>=` → `>` | **RED** `t10.put_exact/put_offset_full` |
| M8 允许重名 id | 拒收 → `return 0` | **RED** `t3.dup_id` |
| M9 settle 数趟数 | `+ moved` → `+ 1` | **RED** `t8.settle0/cascade` |
| M10 成功仍留旧理由 | 传一句非空 reason | **RED** `t5.reason_gone` |
| M11 空文本当 OOM | 末支 `return 0` → `return 1` | **RED**（段错误 ec=139）|
| M12 允许重复依赖 | `deps_find != 0` → `== 99` | **RED** `t3.dup_deps/deps_over` |
| M13 加节点不作废结论 | 去掉 `v.valid = 0` | **RED** `t11.valid_reset` |
| M14 ready 不留尾标位 | 去掉 `- TREE_MARK` | **RED** `t10.ready_130_*`（补这格前它 SURVIVED）|
| M15 失败不连累后代 | `deps_broken == 1` → `== 2` | **RED** 9 条 |
| M16 PRODUCE 可不写产出 | 判据取反 | **RED** 11 条 |
| M17 节点上限放开 | `>= MAX` → `>= MAX + 4` | **RED** `t3.full_over/full_still` |
| M18 抬头不报总数 | 格式串改字 | **RED** `t10.count_line/too_small` |

两个存活者都记在这里，因为它们是**有名字的**：M4 是纯性能变异（行为等价，
队列上限已保证终止），把它换回"当初真写的那版"（M4′）就被 30 秒上限杀掉 ——
门禁对这一条的判据是跑得完，不是某一行输出；M6 是**按构造不可达**的保险丝，
它的位置由 M5 的位子和 `TREE_MARK ≥ 尾标最长 56` 共同保证。
M14 首跑 SURVIVED 是门禁的洞（ready 从来没被测过截断），补四格 + 逐格扫才转红。

### 26.6 回归

`bash tests/run.sh task_tree` → **PASS=1 FAIL=0**；`BSCC=bin/bscc` 同 → **PASS=1 FAIL=0**。
门禁 **295 条断言 / 296 行**，「失败 0 项」，exit 0；两引擎输出逐字节全等，才写进
`tests/expected/task_tree.out`（本会话新建的期望文件 —— 没有它 `run.sh` 会静默跳过这个门禁）。
`bin/bshost --check` 干净（无输出）、`bin/bscc --check` 走到 `🗑️ 死代码消除`；门禁文件本身也过 `--check`。
`tests/scan.sh` → `task_tree.bs` OK（未净的 9 份仍是 media/font/png/ssh 遗留）。
`tests/errors.sh` → **PASS=10 FAIL=0**（TREE 段 -141..-149 落进预留带）。
全量 `tests/run.sh` → **PASS=55 FAIL=8**，8 条仍是 media/font/png 遗留（用户指示本轮不管）。
README §五（TREE 九码）/ §七（判据表 + 三条口径 + 消费者）/ §十一（本轮落地）同步。

### 26.7 还欠的接线（不当已完成的假象）

- **门还没人推**：`tree_validate_plan` 现在只有门禁这一个调用者。§七 承诺的形状是
  「违反 → 带 `reject_reason` re-plan 一次 → 仍违反 → 降级扁平 + 记 `plan_rejected`」，
  这三步活在 orchestrator / agent_host 里，是下一格。
- **树还没被调度**：`tree_ready` 交出清单、`tree_plan_settle` 传播失败，但内循环
  （动态提示词→codegen→编译→调试→校验）还没照着它走。本层是骨架，不是执行器。
- **渲染文本没进提示词**：`tree_render` 与 `prompt_build` 的接线（占多少预算、
  与画像规则谁先让步）未定，同 §25.7 第三条一条债。
- 宿主若要跨进程记住"跑到哪个节点"，只能自己存 goal 再重建树（本层刻意不落盘）；
  这条边界要在接线时写死，别顺手加 `tree_save`。
- `*_mkpath` 仍是三份拷贝（`mem`/`prf`/`sess`）；TREE 层不碰路径，没有新增第四份。
- 代理可执行 `main`（加载索引并调 `host_mount_prompt`）仍未落地，见 README §十一。

## 二十七、G5 字形光栅化与整数键映射（`font_render` / `font_atlas` / `intmap` 门禁）（2026-09-24 会话）

这一段同时是 media/font 移植五道门（G1 颜色打包 → G5 字体引擎）的第一次整体记账：
前四门只把设计史实写进了各自模块的头注释，bug.md 里一直没有它们的段落。

### 27.1 光栅化：GRAY 存储按亮度收，覆盖度被自己改写了一遍

- **现象**：方环（upem 1000、字号 16、aa 4）孔内块 `(8,8)` 期望 0 实得 178，
  边缘块得 221/235 而不是 143/191。
- **排查**：逐级探针先证明超采样掩膜（逐行和全对）与 box 滤波的 `cover/denom`
  算式都对——错误只可能在最后写出那一步。
- **根源**：`hub_image_set_pixel_color` 对 GRAY 目标存的是 `(299r+587g+114b)/1000`。
  当年写成 `rgba(v, 255, 255, 255)`，于是 `v → (299v + 178755)/1000`：
  0→178、143→221、191→235、255→255，四个数把「全错」解释得完完整整。
- **修复**：三通道同值 `rgba(gv, gv, gv, 255)`。受影响断言（301..310）按覆盖度
  逐格重推，不是放宽。

### 27.2 拿 HubMap 存码点：等于把 65 当地址读

- **现象**：`font_atlas` 门禁一跑就 SIGSEGV。
- **根源**：`HubMap` 的键是字符串——哈希与比较都要 `hub_strlen`/`hub_str_eq`
  解引用键指针。把码点 65 当键塞进去，第一次探测就去读地址 65。
- **修复**：新增 L2 容器 `L2-structure/hub_intmap.bs`（I32 键 / I64 载荷；槽定长 16
  字节 state@0 key@4 val@8；线性探测 + 墓碑；装载阈值 3/4、容量只翻倍；
  `hub_intmap_locate` 是查找与插入共用的唯一探测实现，杜绝两套规则分叉）。
  `L4-domain/font/hub_font.bs` 的字形表随之换到本表。
- **命名撞车**：新模块起初叫 `hub_imap`，而邮件协议早已占走 `hub_imap_` 前缀
  （`L4-domain/network/hub_imap.bs`）——两套 `hub_imap_*` 一旦同链就说不清。
  改名 `HubIntMap` / `hub_intmap_*` / `HUB_INTMAP`。改名用的批量替换顺手把
  `core.bs` 里的邮件类型号 `HUB_IMAP_CONN`(405) 也换成了 `HUB_INTMAP_CONN`，
  `net_pipe_registry` 与 `agent_four_verbs` 当场编译失败，已还原。
- **类型号与验证表**：结构容器 10～21 已排满、22～24 归 IR，故 `HUB_INTMAP` 取 25，
  IR 预留下界推到 26；`hub_type_is_valid` 补上 101～104（`HUB_GPATH`/`HUB_CTX`/
  `HUB_LAYER`/`HUB_LAYER_STACK` 此前在有效类型表里是空洞——遗留缺口，非本轮引入），
  `hub_type_name` 补齐这五个名字。

### 27.3 墓碑复用不计数：`used` 少算一格

- **现象**：`intmap` 门禁 161 红。探针（cap 64 插 30 → 删 14 → 重插 14）报
  `used 29 tombs 0`，正确答案是 30。
- **根源**：`hub_intmap_put` 写成 `when st == TOMB: tombs-- else: used++`，
  把「复用墓碑」误当成「不算新增」。此后 `hub_intmap_size` 与装载因子一起少算，
  反复删插能让表塞进超过阈值的键。
- **修复**：新增路径一律 `used++`，落在墓碑上再额外 `tombs--`。
- **同一格暴露的第二条**：哈希未命中与「载荷恰好是 0」在 `get` 里都是 0。本表用
  `found` 出参消歧；字形表按下标存 `idx + 1`，`hub_font_glyph` 以 `biased <= 0`
  判缺失——下标 0 是合法记录，不偏这一位就分不开「第一条字形」和「没这条字形」。

### 27.4 门禁自己错的两处

- 306/307/503/504 是我算错而非实现错：块 16 已在墨迹之外；`chan(cov,3,3,2)` 读到了
  1 字节灰度像素外面；圆环的中心与部分覆盖格坐标凭印象推的。方环格值按 `sk` 重推，
  圆环换成 15×15（圆心 (29.125, 29.125)、R=28.125px、r=13.75px）具体格。
- 断言 159 把键 14 的载荷改成 100，而第 5 节「扩容后全量可读」的 loop 仍按原载荷
  `k` 校验同一批键——自己撞自己（173 红）。159/162 恢复载荷 2。

### 27.5 期望文件：新立四份，不是改别人的考卷

`tests/expected/font_render.out`（`P=48 F=0`）、`tests/expected/font_atlas.out`
（`P=41 F=0`）、`tests/expected/intmap.out`（`P=51 F=0`）、`tests/expected/font_ttf.out`
（`P=43 F=0`，见 §二十八）。四份此前都不存在，而 `run.sh` 对没有期望文件的门禁是
**静默跳过**——不立文件，这四道门等于没锁。四道门都在 `bin/bscc` 下复跑过，输出逐字节相同。

### 27.6 回归

`bash tests/run.sh` → **PASS=67 FAIL=0**；`bash tests/scan.sh` →
`files=152 clean=150 total_errors=48`，未净的只剩 `L4-domain/network/hub_ssh_crypto.bs`(29)
与 `hub_ssh_proto.bs`(19)，media/font 已全部净；`bash tests/errors.sh` → **PASS=10 FAIL=0**。

### 27.7 还欠的（不当已完成的假象）

- `/root/ByteStream/lib/hub/multimedia/fontext.bs` 里 hmtx 左边界精化、WOFF 容器尚未移植；
  cmap format 12 已在 §二十八落地。字形对字距（kerning）本库字体放在 GPOS，
  `kern` 表移植对它无意义，GPOS 查表是另一件大事。复合字形（`numberOfContours < 0`）
  仍不展开，见 §二十八末条。- `hub_font_render.bs` 自带一张 256 槽的指针载荷哈希表，将来可挪到 `HubIntMap` 上。
- ~~L4 头部元数据收口~~：本轮已收 —— `find L4-domain -name '*.bs'` 逐个查 `@description`，
  唯一缺口 `L4-domain/compiler/codegen.bs` 已补头；`hub_truetype.bs` 的 `@usage` 还留着
  旧仓库的 Windows 字体路径，已换成 `resource/LXGWWenKai-Regular.ttf`。
  （`hub_audio.bs` / `hub_mesh.bs` 本就不存在，是这条记录自己陈旧。）
- `hub.md` 两处类型段叙述（第 158 行与第 342 行表）还没按 22～24 / 25 / 26～49 改。

## 二十八、真字体门 `font_ttf`：cmap 的错只有真实字体能照出来（2026-09-24 会话）

G1～G5 的门禁此前一律用**程序化轮廓**（方环 / 圆环），从没加载过一个真实 `.ttf`。
把仓库里的 `resource/LXGWWenKai-Regular.ttf`（18 MB、36548 glyph、upem 1000）接进门禁，
一次照出四处。

1. **`idRangeOffset` 的基准算错**。规范里它是**相对本条 idRangeOffset 条目自身地址**的
   字节偏移；旧代码按「相对 `glyphIdArray` 起点」算，两者差 `segCountX2 - 2j` 字节 ——
   只有正中间那一段碰巧对上。后果是凡走 glyphIdArray 的码点全查错，走 idDelta 的倒是对的：
   `A`(gid 36，delta 路径) 正常，`汉`(gid 10401，array 路径) 错。
   **变异检验**：把那一行换回旧公式 → `F300 F605 P=36 F=2`，门禁确实咬得住。
2. **endCode 有两种真实布局**。规范写作紧随 `segCountX2`（子表内 +8），而实测 LXGW 与
   DejaVu 都在其后多带一组二分查找表头（searchRange / entryCount / rangeShift，共 6 字节），
   endCode 落在 +14。判据取「末段 endCode 必为 0xFFFF」这一哨兵：认错基址不会崩，
   只会整个 cmap 查不出字 —— 这种「安静地一律返回 0」的失败最难定位，所以两种都试。
3. **非 BMP 完全没实现**。format 12 是 CJK 扩展 B 以上、区段符号一类码点唯一的来源，
   `U+1D300`、`U+1F210` 此前一律返回 0。补 `_tt_cmap12_lookup`（组三元组二分），
   分工写死：BMP 先 format 4、miss 再问 format 12（有的字体 4 只覆盖半个 BMP）；
   超出 BMP 只可能由 12 答。
4. **字体字节可越界读**。`_tt_u8` 原先无条件下标；表里的偏移一旦被截断或恶意构造，
   就读到 `HubSlice` 之外。现在越界回 0 —— `_tt_be16`/`_tt_be32` 都从它长出来，一处收口。

**记下没做的**：复合字形（`numberOfContours < 0`）不展开，只回空轮廓带前进量，
LXGW 里不少部件字是复合的，这一格还欠着；字距调整（kerning）本库字体放在 GPOS，
移植 `kern` 表对它没有意义，GPOS 查表是另一件大事。

期望值出处：`resource/LXGWWenKai-Regular.ttf` 按 OpenType 规范用 python 独立解析
（cmap 4/12、loca、glyf、hmtx）得出，不是从被测程序输出反推；`bin/bscc` 与 `bin/bshost`
跑出同一份 `P=43 F=0`。文档同步：`hub_truetype.bs` 头部改写（cmap 覆盖面、两种 endCode
布局、边界检查、复合字形边界、推荐走 `hub_font_render` 的定点路），
`L4-domain/README.md` 的 media/font 两行补齐真实模块。


## 二十九、P7-1 计划校验接线（`tools/tool_plan.bs` + `orchestrator` 降级 + 两门禁）（2026-09-24 会话）

§26.7 的第一条债（「门还没人推」）在这一格还掉：`tree_validate_plan` 有了非门禁的
调用者，re-plan 与降级也有了载体。§26.7 的第二、三条（调度、渲染）仍然欠着，见 §29.6。

### 29.1 落地的形状

- **计划进系统的唯一门是 `plan` 工具**（`tools/tool_plan.bs`，专属码 `PLAN_ERR_LINE=-151`）。
  参数只有一件 `nodes`：一行一节点 `id|kind|title|deps|tail`。选行式编码不是省事，是
  `ToolArgs` 只有串口径（`tool_args_add` 不接嵌套对象）——在提示词里再约定一层 JSON
  只是多一处会漂移的形状。`kind` 的词表复用 `tree_kind_name` 的三个词，两处不各写一份同义词。
- **一行坏就整棵不留**（半棵树挂上槽，外循环会照着它调度「缺失的那几步」，而缺的正是校验门）；
  两端空白与空行不算状态；被拒的计划**不占槽**，槽里保持被拒之前那一份。
- **goal 只从 `ToolCtx` 读**，模型说什么不算数；未声明（`goal==0`）按改动类判 —— 宁可严一档。
- **树挂在 `ToolCtx` 的新槽上**（`plan: Ptr @ 88`、`goal: U8 @ 96`，`TOOL_CTX_SIZE` 88→104）。
  换与清只走 `tree_plan_install` / `tree_plan_clear`：`tool_ctx_free` 不认识 `tree_free`
  （反向 import 成环），所以那一棵树的所有权留在任务树层，漏清就先撞上长跑 RSS 收敛门禁。
- **编排层承担三步接线**（`orch_note → orch_plan_note`）：只认 TREE 段 `-142..-149`
  （行式解析错是「话没说清」，守卫拒是「行为越界」，都不该把模型推向降级）；
  第一次退回＝re-plan 的机会，第二次退回即 `plan_degraded=1` + 作废树上槽 + 写一句
  「本轮改为扁平执行」的 user 行。`orch_run` 出口无条件 `tree_plan_clear`（本层不落盘）。
- **宿主遥测**：`session/prompt` 的结果体多两行 `plan_rejects`（次数）与 `plan_rejected`
  （是否已降级）。降级不是失败，任务照跑 —— 但「校验没跑成」必须看得见，
  老版就是把它藏在一个从不执行的 `FORCE_FLAT` 开关后面。

### 29.2 词表陷阱（自己先踩了一次）

`GOAL_EDIT=1 / GOAL_READ=2`，而 `TREE_GOAL_READ=1 / TREE_GOAL_CHANGE=2` —— 同一个数字在
两层意思相反。全库只允许 `orch_goal_to_tree` 一处跨词表映射，直接 cast 就是把目标翻转。
门禁里为此钉了三条数值事实（`agent_plan` 的 142/143/144），我第一版把它们写反了
（`GOAL_EDIT == TREE_GOAL_CHANGE`），当场 `F142 F143 F144` —— 这条断言的作用正是让
「顺手 cast」在写下那一刻就红，而不是等到某轮只读审查被判成改动类。

### 29.3 变异检验

- `ORCH_PLAN_RETRY = 2 → 99`（永不降级）→ `F132 F135 P=26 F=5`。
- 删掉 `orch_run` 出口那行 `tree_plan_clear` → `P=30 F=1`（剧本 1 的树留在了槽上）。
- 把 `plan` 工具的「字段不足五个」判据放宽 → `F151 P=47 F=1`。
  顺带记一次假阴性：第一次变异只去掉 `r4` 一个条件，`r3` 仍然拦住了那一行，`P=48 F=0`
  —— 「改了一行而门禁不红」先怀疑变异太弱，不要先怀疑门禁多余。

### 29.4 期望文件（新增与重刷，按入库规矩逐条声明）

新增两份：`tests/expected/tool_plan.out`（48 项）、`tests/expected/agent_plan.out`（31 项）。
重刷五份，全部因为**行为刻意改变**而非放宽：注册数 7→8（`plan` 挂上注册表）、
系统提示骨架 `PB_SKEL_2` 补上 plan 一件（+7 字节）。
`agent_host.out`（t29 渲染 1287→1294）、`agent_loop_min.out`（t0 tools=）、
`agent_tools.out`（t1 registered=）、`ckb_tools.out`（t1/t3 断言常量 7→8）、
`prompt_build.out`（t3.bytes 1281→1288，且 `t14.floor-pinned` 由 993 重钉为 1000 ——
那道 pin 的全部用处就是让改骨架这件事必须留痕）。

### 29.5 回归

`bash tests/run.sh` → **PASS=69 FAIL=0**；`tests/scan.sh` → files=153 clean=151
（脏的仍是那两份 legacy SSH）；`tests/errors.sh` → PASS=10。
`BSCC=bin/bscc` 对 `agent_*` / `tool_plan` / `ckb_tools` / `prompt_build` 逐字节一致。

### 29.6 还欠的（不当已完成的假象）

- **树还没被调度**（§26.7 第二条）：`tree_ready` 现在只有 `plan` 工具的回执与门禁两个
  读者，节点状态还停在 `PENDING` —— write/compile 的结果没往 `tree_node_finish` 上落，
  收尾门因此还不能引用 `tree_plan_passed`（引了就是永远不放行）。
- **渲染文本没进提示词**（§26.7 第三条）：`tree_render` 仍只有门禁读者，`prompt_build`
  里没有任务树那一段，预算归属与「谁先让步」未定。
- `plan` 工具目前只在申报那一刻判一次；申报之后结构不再变（没有加节点的口），
  所以「结构一变结论作废」这条在运行期还没有触发路径 —— 那是调度那一格会带来的。

---

## 三十、P7-2 节点调度（`tree_evidence` + 收尾门读结论 + `agent_sched` 门禁）（2026-09-24 会话）

§29.6 的第一条债在这一格还掉：工具结果有了往节点状态上落的通路，收尾门也真引用了
`tree_plan_passed`/`tree_plan_left`。§29.6 的第二条（渲染进预算）仍然欠着，见 §30.5。

### 30.1 落地的形状

- **证据入口 `tree_evidence(p, kind, text, ok, err)`**（`task_tree.bs` §六之二）。候选集是
  `PENDING/RUNNING/FAILED` 三种 —— 失败的那条允许同一次声明重跑（跑成即 DONE，`attempts` 记账），
  而 SKIPPED **永不回救**：它是「上游塌了所以这一步没做」的结论，不是一次尝试。
  PRODUCE/VERIFY 要与 `tree_claim_text` 那份声明**一字不差**才算命中；
  ACTION 没有申报物可对撞，故要求 `tree_deps_done` 并按 FIFO 取最早的可调度项。
- **推进状态的只有 `tree_node_begin` + `tree_node_finish` 这一对**，`tree_evidence` 是唯一
  把这对动作交给运行期的入口。模型的口头汇报（「我已经写好了」）在这里没有任何通道 ——
  这是判断 8（证据落树）的全部内容，也是「状态绝不由模型汇报推进」的唯一实现点。
- **编排层 `orch_tree_evidence`** 只做一件事：把「哪个工具、哪份参数、成没成」翻译成
  「哪种证据、哪段文本、ok 不 ok」。三条边界：
  1. `compile` 不入树（功劳已记在 `open_writes`/`compiles_ok`，树里再记一次就是两处真相）；
  2. 只读类（read / api_lookup / api_detail）喂 ACTION，且只在 `res.ok==1` 时报 ——
     读失败不推进任何东西，它连「开工」都不算；
  3. 失败证据的 `err` 走 `orch_why`：**截到 120 字节**再进节点。原文整段留树上，
     下一轮 `tree_render` 就要为一截用不上的日志挤掉真正的清单（渲染那一格的预算是现成的债）。
- **一次性传播**：`ok==0` 当场 `tree_plan_settle`，下游即刻 SKIPPED。门后来过了也不回救，
  `tree_plan_left` 照旧 —— 该重报一份计划，不该假装没事。
- **收尾门多一条判断**（`orch_closing_gate`）：`left > 0` 即提醒「申报的任务树还有 N 项没落地」，
  两次不改口就连 `left > 0` 一起判负。提醒的次序按「最具体的一条先说」排：open_writes →
  writes==0 → 任务树，三条各说各话，所以门禁能断言某一档里只该出现其中一句。
  `GOAL_READ` 整体豁免照旧（判断 2），审查档不被落盘门堵死。
- **轮末快照**：`OrchCfg` 多两字段 `plan_passed @ 92`（-1 没申报 / 0 没过 / 1 过了）与
  `plan_left @ 96`，`ORCH_CFG_SIZE` 100。快照必须在 `tree_plan_clear` **之前**取
  （`orch_plan_snapshot` 就插在 clear 前一行），否则宿主读到的永远是「没申报」。
  `orch_plan_passed`/`orch_plan_left` 读的是 cfg 不是树，原因写在了函数注释里。
- **`TOOL_KEY_COMMAND` 上账**（`tool_common.bs`）：bash 的入参键名从字面量提出来，
  因为编排层现在要拿它和树上的 `verify_cmd` 做字节比对 —— 两边各写一份字面量，
  哪天改一边就是「校验节点永远落不了地」这种查一天的错。
- **宿主遥测**：`session/prompt` 结果体再多两行 `plan_passed`/`plan_left`。

### 30.2 考卷（新增一份，无重刷）

新增 `tests/expected/agent_sched.out`（一份，正文只有 `P=92 F=0`）。
**没有改任何既有期望文件** —— `agent_host.out` 逐字节未变，原因不是「宿主没接线」而是
`agent_host.bs` 的门禁挂的是 stub prompt handler（`host_mount_prompt(h, 0)`），真 `m_session_prompt`
的结果体从不落到线上文本。这条当作已知缺口记在 §30.5，不当成已验证。

### 30.3 变异检验

先记一条方法教训：**「在函数开头插 `return`」这种变异编译器就不答应** ——
E0015 不可达代码，14 条错。变异要改**判据**，不是把函数体变成死码。

| 变异 | 结果 |
| --- | --- |
| `tree_text_eq` 改成前缀/子串口径 | `F112 F114 F115 P=80 F=3` |
| 删掉 `tree_evidence` 里的 `tree_deps_done` 判据 | `F105 F106 F107 F110 F114 F115 P=77 F=6` |
| `tree_evidence` 的传播改成 `ok != 0`（失败不砸下游、成功才砸） | `F208 F211 P=81 F=2` |
| 收尾门两条 `left > 0` 改成 `left > 99`（门不看树） | `F330 F331 F335 P=80 F=3` |
| `orch_tree_evidence` 里 `edit` 不再映射 PRODUCE | **第一版 `P=92 F=0` 全绿** |

最后一条是本次唯一一次假阴性，也是本例真正的收获：`agent_sched` 三档端到端全用 `write` 落地，
「证据认的是那份声明、不是工具的名字」这句话当时只写在注释里。补了剧本 23（文件由测试自己
预置，模型只 `edit` 一次）：`edit` 必须把 produce 节点砸成 DONE，且编译过、命令一字不差地跑过，
收尾门才放行。重跑该变异 → `F351 F352 F353 F354 P=88 F=4`。断言数 83 → 92。

### 30.4 回归

`bash tests/run.sh` → **PASS=70 FAIL=0**（新增一份）；`tests/scan.sh` → files=153 clean=151
（脏的仍是那两份 legacy SSH）；`tests/errors.sh` → PASS=10；
`BSCC=bin/bscc bash tests/run.sh agent_sched` → 逐字节一致。

### 30.5 还欠的（不当已完成的假象）

- **渲染文本没进提示词**（§29.6 第二条）：`tree_render`/`tree_ready` 仍只有门禁与 `plan` 工具
  两个读者。模型看不见清单，就只会按记忆做事 —— 那是 P7-3。
- **宿主层的遥测没有断言**：`plan_passed`/`plan_left` 只在编排层门禁被钉住，ACP 线上文本里
  那两行没有读者。补法要么给 `agent_host` 挂一个真 prompt handler（需要 mock 传输进宿主，
  是 §28 那格的续集），要么承认「宿主只做搬运、搬运由被搬的那层负责」并在 ACP 客户端接上时一并验。
- **树在运行期不会长**：申报之后没有加节点的口，所以「结构一变结论作废」目前只有
  `plan` 工具重报这一条触发路径。

---

## 三十一、P7-3 任务树进预算（`pb_tree_section` + `G_TC` + 渲染的一行一节点）（2026-09-24 会话）

§29.6 与 §30.5 记了同一笔债：`tree_render`/`tree_ready` 只有门禁与 `plan` 工具两个读者。
这一格给它接上唯一的真读者 —— 模型。接上之后当场发现渲染本身有个错，见 §31.2：
**没有读者的接线不只是没验证，它连累别人也验证不了。**

### 31.1 落地的形状

- **`prompt_build` 多一段「## 任务树」**，排在分档规则之后：易变的内容放最后，系统文本的
  前缀才谈得上稳定（provider 侧的 prompt cache 认的就是前缀）。份额 `PB_TREE_CAP=1024`，
  其中 `tree_render` 640 / `tree_ready` 320，抬头走 arena。
- **三条口径**：
  1. **没申报就一个字都不出。** 扁平执行是合法形态，不是降级 —— 每轮往系统行里塞一句
     「你还没申报计划」是把提示词当喇叭，而且会让 `PB_UNCHANGED` 那条遥测失去意义。
     这条不是省字，是「树段的存在与否本身要可被断言」。
  2. **整段原子。** 抬头 + 树 + 清单**拼成一串**再进 sink：分三次写就是三次「装得下前半段」
     的机会，而半截清单比没有清单更坏（判断 4）。两份各自的「装不下」各说一句，不互相代答。
  3. **ctx 的来路只有一条**：`OrchCfg.fill` 只带得动 `MsgLog`，带不出 ctx。于是
     `tool_ctx.bs` 多了一份进程级绑定 `G_TC`（`tool_ctx_bind/unbind/bound`），由 `orch_run`
     入口 bind、出口 unbind，与 `tree_plan_clear` 同一点 —— 绑定不可能比 ctx 活得更久；
     `tool_ctx_free` 里再兜一道（释放的正是绑着的那个就清零），漏网也读不到野指针。
     `G_PB`/`G_HOST`/`G_TC` 是同一个问题的三张脸，并发那一格要一次收掉（README §九 之 7）。
- **`hub_format` 的输出上限量过了**：1398 与 2097 字节两段都不截（探针跑完即删，不留在
  `tests/cases/` 里当垃圾）。本段上界 ≈ 110 + 640 + 320 = 1070，式子写在了函数旁边：
  以后抬那两份预算的人要先算这条式子。

### 31.2 渲染的一个真 bug：节点挤在同一行

`tree_render` 逐行 `tree_put(line)`，**从不写换行**；同一个文件里的 `tree_ready` 每行却都
补了 `"\n"` —— 一处有两种口径。旧门禁为什么没抓到：它数的是 `count_of(r10, "  - t") == 3`，
三个节点挤在同一行也是 3。抬头自带 `"\n"`，于是渲染文本长这样：

```
任务树（2 个节点，…）
  - t1 [pending] produce：…  - t2 [pending] action：…
```

只有当它真的被读进系统提示词、被人拿眼睛看的时候才看得出来。修法就是补那一笔换行，
并钉两条断言（`t10.one_node_per_line` 数 `"\n  - t"`、`t10.render_ends_nl` 看最后一个字节）。
t10 那两个量出来的格位（170 只够抬头+尾标、200 刚好只列 t1）量的是加换行前的行宽，
换行只让每行多 1 字节，两处判据仍然成立（门禁绿）；注释里的量法补了一句「每行另带一个换行」。

### 31.3 变异检验

| 变异 | 结果 |
| --- | --- |
| 抬头/树/清单分三次进 sink（拆掉原子性） | `F141 F143 P=37 F=2` |
| 去掉 `p == 0` 那条（没树也出段） | `F113 F114 F115 F173 P=35 F=4` |
| 删掉 `orch_run` 出口的 `tool_ctx_unbind` | `F179 P=38 F=1` |
| 删掉 `pb_render` 里的 `pb_tree_section(s)` | 段全不见，`F120 F121 …` 一片红 |

另外记一次**断言写错而不是实现写错**：`count_of(r2, "\n  - ")` 我先写成 `== 2`（两个节点
两个换行），当场 `F124` —— `tree_ready` 的清单行自己也是「换行 + 缩进」，正确值是 3。
新写断言时先问一句「这个数除了被试的这条，还被谁凑出来」。

### 31.4 期望文件

新增 `tests/expected/agent_tree_prompt.out`（`P=39 F=0`）。
重刷 `tests/expected/task_tree.out`：多两行断言，因为**渲染行为刻意改变**（补换行），不是放宽。
`prompt_build.out` 与所有 `agent_*.out` 逐字节未变 —— 扁平档零污染这条，正是由「不重刷」来证明的。

### 31.5 回归

`bash tests/run.sh` → **PASS=71 FAIL=0**；`tests/scan.sh` → files=153 clean=151（脏的仍是那两份
legacy SSH）；`tests/errors.sh` → PASS=10；`BSCC=bin/bscc` 对 `task_tree` / `agent_*` /
`prompt_build` / `tool_plan` 逐字节一致。

### 31.6 还欠的（不当已完成的假象）

- **P7 的其余四件**：并发多会话（连带 §31.1 那三份进程级状态）、取消、预算护栏、
  三档基准（新写 / 改代码 / 审查，改代码档收敛必须 > 0）。基准这一档才是 P7 的判卷人。
- **宿主层遥测仍没有读者**（§30.5 第一条照旧）：`plan_passed`/`plan_left` 只在编排层钉住，
  ACP 线上文本里那两行没人断言 —— `agent_host` 挂的是 stub prompt handler。
- **树在运行期不会长**：没有加节点的口，「结构一变结论作废」目前只有 `plan` 重报这一条路径。
- **`tree_ready` 只是被读，还没被照着调度**：模型看得见清单，但编排层没有「从清单里挑一项
  并提示这一步做什么」的动作 —— 那是提示词那一段（P7-3 的后半）而不是预算这一段。

---

## 三十二、P7-4 三档基准（`agent_bench` + `agent_bench_live` + `tests/bench.sh`）（2026-09-24 会话）

§31.6 第一条里「基准这一档才是 P7 的判卷人」的那笔债。三档 = 新写 / 改代码 / 审查，
判据是计划原文那句「编译通过 + 树跑完 + 收尾门放行」，**改代码档收敛必须 > 0**。

### 32.1 基准与门禁的分工

门禁问「判据对不对」，基准问「整条链跑一次要几步、花多少、跑不跑得完」。差别只在有没有
一张**开销表**：`agent_bench` 每档把 `turns / tools / writes / compiles / tok` 打成一行，
期望文件因此同时是开销回归的哨兵。三档的口径差：

| 档 | 起点 | 剧本 | conv 附加口径 |
| --- | --- | --- | --- |
| `write` | 文件不存在 | plan → write → compile → bash | `writes==1`（那笔来自 write）、`compiles_ok>=1` |
| `change` | 文件已在（`// old`） | plan → read → edit → compile → bash | `writes==1`（那笔来自 **edit**）、`compiles_ok>=1` |
| `review` | 只读目标 | plan → read → bash | `writes==0`、`compiles_ok>=0`，收尾门整体豁免 |

两条刻意的口径选择：

1. **`gate_used` 不进 conv。** 一次就收敛与提醒两次才收敛是两种成绩，把它们压成一个 0/1
   就把「代价」这一维丢尽了 —— 而代价正是基准要量的东西。它单独占一条断言（`base+5`），
   表里则体现在 `turns` 上。
2. **每档一份预算、一份 ctx。** 基准量的是「这一档花掉多少」，三档共用一份预算就把账记成
   一坨，`tok` 那列会一路累加而失去意义。跑完即散，也正是要在 P7-5 收进会话的那三样。

三个模式共用同一套判据与**同一张表的列**：`mock`（剧本在 BS 里，进门禁、逐字节可比）→
`socket`（`agent_bench_live.bs` 打到 `bench.sh` 临时起的 127.0.0.1 剧本服务，走真 HTTP
传输 + 真序列化/解析）→ `live`（同一份 .bs 打到真端点）。端点参数一律从环境变量来，
`BENCH_LLM_AUTH` 的值只进请求头，绝不进任何输出行；表里能说的是 host/port/model。

### 32.2 为什么真模型档不进门禁

一旦真模型档的读数进了 stdout 比对，网络抖一下门禁就红；门禁红了三五次，人就学会不看它 ——
那比没有门禁更糟。所以 `agent_bench_live.bs` **没有** `.out` 期望文件（`run.sh` 因此不跑它），
`bench.sh` 只在显式 `--live` 且环境变量齐了时才跑这一档。

写的时候顺手验了两条不体面的路径：环境变量没给 → 打 `live=skip …` 退 0；给了 host 但端口
没人听 → 三行 `conv=0`、`turns=1 tools=0`，不崩不挂不留半截文件。基准的失败形态必须是
「读数难看」，不能是「跑不动」。

### 32.3 变异检验

| 变异 | 结果 |
| --- | --- |
| `orch_tree_evidence` 里 `edit` 不再映射 PRODUCE | `F200 F203 F204 F205 F207 F400 P=51 F=6`，表里 `tier=change conv=0 turns=8` |
| `orch_read_tool` 的 `read` 不再算只读 | `F200 … F303 F304 F400 F402 P=48 F=9`（change 被依赖卡死、review 树跑不完但不烧收尾门） |
| `BUDGET_TOKEN` 每次多记 1 | **`P=57 F=0`，而门禁红**（`tok=64/80/48`） |

第三条是本格真正的收获：**断言全绿而期望不匹配**，正是那张表存在的理由 —— 记账口径漂了
1 个 token，没有任何一条 0/1 判据会疼。前两条顺带把三档的差别照出来了：同一处变异下
change 档被收尾门多烧两轮（`turns=8`），review 档因 `GOAL_READ` 豁免而 `turns=4` 就收口，
两个读数各自证明了对面那条设计。

另记一条 BS 方言的坑（当场编译不过才发现）：**`&&` 结尾不续行** —— 逗号在实参里能续，
逻辑运算符在行尾不能，于是长布尔式要先 `let a: Bool = …` 再 `yes(a && b)`。
（参数表折行截断这件事 README §二 之 7 早就写了，本次是**没去翻就重新踩了一遍** ——
记在这里当作自己的提醒：新写多参数的判具函数之前先查 §二。）判据表达式拆名还顺手让报错更短，保留写法。

### 32.4 socket 档对出来的账

第一次跑 `bench.sh`，socket 三行的 `tok` 比 mock 多 15/15/15。不是传输层记歪了，而是
python 剧本在**收口那条**也回了 `usage`，BS 内的 mock 回的是裸 `R_STOP`。把剧本收口那条
的 `usage` 去掉之后，两档表格逐字节相同 —— 于是这一格真正量出来的结论是：

> 真 HTTP 传输 + 真序列化/解析，跑三档的轮数、工具次数、写次数、编译次数与 token 记账
> 与进程内 mock 完全一致。传输层没有把账记歪。

这类差别只有把同一份判具打两遍才会露出来，是「基准」相对「门禁」的又一分增量。

### 32.5 期望文件

新增 `tests/expected/agent_bench.out`（三行表 + 一行 `conv write=1 change=1 review=1` + `P=57 F=0`）。
`agent_bench_live.bs` 有意**无**期望文件（§32.2）。既有期望文件一个都没重刷。

### 32.6 回归

`bash tests/run.sh` → **PASS=72 FAIL=0**（新增一份）；`bash tests/bench.sh` → mock/socket
两档三档全收敛；`tests/scan.sh` → files=153 clean=151（脏的仍是那两份 legacy SSH）；
`BSCC=bin/bscc bash tests/run.sh agent_bench` → 逐字节一致。冷启动（`rm -rf` 工作区后首跑）
与热跑输出相同，表格不依赖上一轮留下的文件。

### 32.7 还欠的（不当已完成的假象）

- **`live` 档从未真跑过**：本环境没有可用端点，TLS 直连公网要等 P2f。目前对它的保证只有
  「失败形态干净」+「同一份 .bs 在 socket 档收敛」。真模型档收敛第一次量出来之前，
  「换一个脑子还收敛吗」这句话没有答案。
- **三档各只有一条最小题面**：没有难档 —— 多文件、编译失败再改、一次申报带分叉。
  计划里「做真实编码工作」那条要靠往上加剧本，而不是靠这三行绿。
- **没量墙钟与 RSS**：表里只有步数与 token。基准与内存门禁（§九 之 3）目前是两个不说话的洞。
- **表格是逐字节比对的**：加第四档、或改动 `hub_format` 的列序都要重刷 `agent_bench.out`。
  这是刻意的脆，脆才看得见漂。

---

## 三十三、P7-5a 取消贯穿（一个位、一个所有者、三个读点）（2026-09-24 会话）

计划里 P7-5 那一行的第一半。取消位从 P4 起就住在 `Session.reserved`，`session_cancel`
/ `session_cancelled` / `session_clear_cancel` 三件套和宿主的 `session/cancel`  handler
也都齐了，唯独**编排层一次都没读过它** —— 宿主回了「已取消」而智能体照跑不误。
「有状态但没人看」是本子系统最容易漏的一类缺陷：单测三件套各自都对，接线却没人测。

### 33.1 三个读点与各拦什么

| 读点 | 位置 | 拦下什么 | 门禁行 |
| --- | --- | --- | --- |
| 轮顶 | `orch_loop` 每次迭代第一句，排在 `BUDGET_TURN` 记账**之前** | 旗标立着就一次请求都不发 | `B verdict=-76 reqs=0 turns_used=2` |
| 每个调用之前 | `orch_do_calls` 循环顶（不是整轮一次） | 一条响应里几个并行调用，取消落在第一个跑完的间隙 | `A verdict=-76 turns=2 calls=1 backfill=2 left=2` |
| 收口之前 | `orch_ask` 的「无工具调用」那一支 | 取消与模型收口撞在同一轮：不走收尾门、不算正常结束 | `D verdict=-76 reminders=0` |
| 审批自旋 | `host_approve` 发帧前一眼 + pump 循环里 | 不等人答到墙钟，也不向已作废的轮次发帧 | `H pre_sent=0 spin_sent=1 spin_ask=1` |

轮顶那一眼排在额度记账前面是刻意的：作废的一轮若还记 turn，遥测就把「被人掐了」记成
「自己跑光」，正是 §五 那条「三件不同的事不许并为一个码」的可见后果。新码
`ORCH_ERR_CANCEL = -76` 落在 `ORCH_ERR_*` 段内（-71..-75 之后），与 `BUDGET_ERR_*`
（-21/-22）互斥。

### 33.2 三条不显然的口径

1. **只有一个所有者、一个读者。** 位归 `session.bs` 置与清，读只经 `orch_cancelled` →
   `tool_ctx_session`（借来的会话指针，`tool_ctx` 不认得 Session 视图、也不碰它生命周期）。
   `ToolCtx` 里不复制一份「取消了吗」—— 两处各存一份必然互相代答。
2. **补写回执不是礼貌，是协议。** 被跳过的每个 `tool_call_id` 都补一条 `role=tool` 的
   「已取消，未执行。」。悬空 id 的代价见 33.4 的变异表：删掉补写，那一轮自己的断言**全绿**，
   红的是下一轮。
3. **作废不销毁产物。** 已生成的 assistant 正文照旧入日志、轮末快照照旧读得到
   （`plan_passed=0` / `plan_left=2` 这一格钉的就是它）、计划照旧被 `tree_plan_clear` 回收、
   对话照旧落盘。清旗标只有一处：`m_session_prompt` 开头。

### 33.3 顺手修掉的一处持久化分歧

`m_session_prompt` 原本是 `st < 0 → return st`，`sess_save` 排在后面 —— 于是失败或取消
那一轮的对话只在内存里，盘上没有。下一轮读内存那本、重启后读盘上那本，两本会讲出两个
故事。改为**先落盘、再回错误码**（轮次错误照样是要据以行动的事实，存不下是第二件事）。
在 `agent_host` 里以 `t9.disk-grew`（传输错误那一轮：盘上多且只多一句）钉住。

### 33.4 变异表（每条都是「改坏源码 → 期望变红」，逐条实跑）

| 改坏处 | 结果 |
| --- | --- |
| 删轮顶检查 | `B` 段 41/42/43 与 `54`（旗标漏进下一轮）红 |
| 删调用间检查 | 23/24/26/27/28/29/33/44 红（write 真落盘了、树没停在 2） |
| 只删补写回执 | 28/29/35/44 **以及 51/54** 红 —— 下一轮跑不通，这条是 33.2 第 2 点的证据 |
| 删 `orch_ask` 收口前那一眼 | 73/75 红（提醒被推给了作废的轮次），70/71 仍绿 |
| 删 `host_approve` 两处检查 | 63/65/66 红（帧白发、自旋烧满 pump budget） |
| 把 `sess_save` 挪回 `st < 0` 之后 | `t9.disk-grew ok=0 got=1 want=2` 红 |

最后一条的对照组合起来才成立：`D`（同一卷、旗标立着 → 0 句提醒）与 `E`（旗标清掉 →
2 句提醒、`-72`）。没有 `E`，`D` 只是「门本来就没跑」的空证。

### 33.5 期望文件声明（改考卷的部分，按 §总规矩逐条列出）

- **新增** `tests/expected/agent_cancel.out`（6 行读数 + `P=48 F=0`）：新门禁的首录，不是重录。
- **重录** `tests/expected/agent_host.out`：**只多一行** `t9.disk-grew ok=1 got=2 want=2`，
  由 33.3 那条被承认的行为变化引入（失败那一轮现在会落盘）。逐字节 diff 过：除这一行外
  与旧档完全相同。
- 同文件里 `approve_once` 加了 `session_clear_cancel` 一行：t10 那一段把 s2 的取消位留着了，
  而一次审批代表「正在跑的某一轮」，真提示词在开头清旗标。这是测试夹具跟上被测行为，
  **不是**为了变绿而放宽判据 —— 判据（`host_approve` 见旗标即拒）本身没动，
  它在 `agent_cancel` 的 `H pre_sent=0` 那格里被正面钉住。

### 33.6 回归

`bash tests/run.sh` → `PASS=73 FAIL=0`（新增 `agent_cancel` 一项，其余不减）；
`tests/errors.sh` → `PASS=10 FAIL=0`；`tests/scan.sh` → `files=153 clean=151`（基线不涨）；
`tests/agent_http_roundtrip.sh` → `OK (6/6)`；九个 agent 门禁在 `BSCC=bin/bscc` 下
逐字节同样绿（双编译器差分）。

### 33.7 还欠的

1. **真信号没接**：`proc_capture` 跑着的子进程、以及正在 `exchange` 里等响应的 socket，
   都不在这一轮的取消半径内 —— 位是在「下一个读点」生效的。要把已经在跑的**工具**也掐掉，
   需要 kill 掉那一程 child，属于 P7-5b/常驻服务那一档。
2. **`m_session_prompt` 里的取消仍走完整错误出口**：客户端拿到的是 `-76` 业务码 +
   `cancelled: true` 两个字段，两者是不是同一件事没人校验（`agent_host` 只钉了
   `cancelled` 出现在结果里）。
3. **审批自旋仍靠 `ask_fn` 回到泵**：泵不到新行时是靠 `pump_budget` 烧完退出，
   取消只是其中一种提前退出。真挂起（对端一直不发消息）在这里仍会白烧若干次。

## 三十四、P7-5b 预算护栏（跑光是事实，事实得说出口）（2026-09-24 会话）

计划里 P7-5 那一行的第二半（「预算护栏」）。额度这本账从 P1e 起就在记：六格 `LoopBudget`、
一个削减点 `budget_charge`、超额回 -21。缺的是**记完之后的那半句** —— 哪一格超额了、超额
那一轮在日志里怎么收口、宿主怎么把它读出来。落地前的状态是三样都在但各自不响：

- `orch_loop` 拿到 `BUDGET_ERR_EXHAUST` 就直接 `return`，日志断在模型上一轮的半截话上。
  下一轮（或重启后读盘）看到的是一份没有结局的对话。
- -21 只有一个码。「轮次跑光」该加额度重跑，「token 跑光」该去裁提示词 —— 两种完全
  不同的处置共用一个读数，等于把这句话咽回去。
- 轮顶只记 turn 不量钟。守卫那句「本轮墙上时钟已超预算」**只在真有工具调用时**才有机会
  说出口，于是纯叙述的一轮可以永远不超时间 —— 长跑服务里这正是最贵的一种漏。

### 34.1 四处补口

| 缺口 | 落点 | 口径 |
| --- | --- | --- |
| 轮末没结局 | `orch_run`：`orch_loop` 回 -21/-22 时补一句 `orch_budget_say` | 以 `role=user` 把「额度已尽（哪一格）+ 四格读数」压在日志末尾；下一轮它就在请求里，模型读得到 |
| 不知道哪一格 | `budget_spent_kind`（`tool_ctx.bs` 四之二） | 对**同一本账**的第二次读，判定口径与 `budget_charge` 逐字相同；按 turns→compiles→tools→tokens→wall 点出先见底的一格，没见底回 0 |
| 宿主读不到 | `m_session_prompt` 的 result 多一格 `budget_spent` | 取在 `orch_run` 之后、`tool_budget_free` 之前 —— 晚一步那本账就没了 |
| 纯叙述的一轮不抬头 | `orch_loop` 轮顶在 `BUDGET_TURN` 之前先 `budget_charge(WALL)` | 墙钟与次数不同类：它比「已耗时 vs 上限」，不累加，所以回的是专属码 -22 |

`orch_run` 里那句 `when st == BUDGET_ERR_EXHAUST || st == BUDGET_ERR_WALL` 是**两条**而不是一条：
写成 `st < 0` 就顺带把取消（-76）、传输错误、守卫拒绝全算成「额度没了」，那是假话。

### 34.2 四条不显然的口径

1. **超额读数按记账后的原样抄**。`budget_slot` 先加后比（`used > max`），所以跑光那一格读到
   的是 `turns=3/2`。夹回 `2/2` 就把「超出多少」这个事实抹平了 —— 而它恰好是宿主判断
   「再加两轮够不够」的唯一依据。`max <= 0` 一律视为不限额，只累计不判定。
2. **取消那一轮不写这句**。被掐的轮次与花光的轮次是两件事（§三十三 的口径），实况由工具
   回执「已取消，未执行。」承担。这条只在 `agent_cancel` 那侧有靶，见 34.3 末行。
3. **编译与工具两类额度的超额只是一条工具结果**。内循环的裁判（`compile`）不能反过来把
   选手罚下场：模型拿到「编译额度已耗尽，请基于已有诊断收尾」之后这一轮仍然继续，
   还有机会把结论交代完。反过来说，`orch_loop` 那句轮末收尾永远等不到编译额度的码。
4. **收尾句以 `user` 身份入日志**。它是系统向模型交代，不是冒充模型说过的话；
   `llm_req_serialize` 与 `prompt_build` 两类读者都按角色分支，放 `assistant` 会让下一轮的
   模型以为那段话是自己说的。

### 34.3 变异表（改坏源码 → 期望变红，逐条实跑）

| 变异 | 红在哪 |
| --- | --- |
| 删 `orch_run` 里那句轮末收尾 | 11 项红：一/二/三档的收尾句靶全红（25/26/27/28、46/47/48、55/56），加上那句进不了请求的 31/32 |
| `budget_spent_kind` 的 turns 那一行不点名 | 24、26（格名与那句「（turns）」） |
| `budget_slot` 判定 `>` 改成 `>=` | 22、23（第 2 轮就停，请求数与读数都不对）+ 连带挪动别格读数的 27、32、42、43、44、46、47、48、53 |
| 读数夹回上限（`turns_used`→`max_turns`） | 27、32、48（三处都按 3/2 与 2/24 钉） |
| 收尾句改用 `assistant` 身份 | 28（唯一的角色靶） |
| 轮顶不量墙钟（换成 `BUDGET_GATE`） | 三档全红（51/52/53/54/55/56） |
| `tool_compile` 不记编译额度 | 63（第二次仍去真编译）、66、67 |
| 宿主少回 `budget_spent` 那一格 | 83 |
| 把收尾扩成「任何负码都写」 | `agent_budget` **全绿**；红的是 `agent_cancel` 35（会话行数）与 45 |

末行是本节最值钱的读数：`agent_budget` 只钉「该写的写了」，反方向的「不该写的一个字都不写」
由取消门禁管。写第一版时我把这行错记成「两门禁同时红」，实跑下来 `agent_budget` 那五项
一个都没红 —— 一码多钉的假覆盖就是这么来的。

### 34.4 改考卷声明

- **新增** `tests/cases/agent_budget.bs`（54 项）与 `tests/expected/agent_budget.out`
  （唯一一行 `P=54 F=0`）。六档：turns / tokens / 墙钟 / 编译 / 两个对照组 / 宿主读数。
- `tests/expected/agent_cancel.out` 只改末行 `P=48 F=0` → `P=49 F=0`：新增的是断言 45
  （取消那一轮不写额度句），六行读数一字未动。同文件里 `SPENT` 一词随之加入常量表。
- `tests/expected/agent_host.out` **不需要**重录：那门禁里没有一个成功的 `session/prompt`
  往返（`t8`/`t9` 全在能力判定与错误码上），所以新字段进不了它的期望文本。
  `budget_spent` 这格由 `agent_budget` 第六档直接钉 —— 那里现挂一个假传输走完整个宿主路径。
- 宿主那一档开头补了一次 `initialize`：`session/prompt` 有 init 门（-106），
  这是既有契约而不是本节的缺陷，第一版忘了走这道门，表现为「字段查不到」。

### 34.5 回归

| 套件 | 结果 |
| --- | --- |
| `bash tests/run.sh` | `PASS=74 FAIL=0`（含新增的 `agent_budget`） |
| `BSCC=bin/bscc bash tests/run.sh agent` | `PASS=13 FAIL=0`，与 `bin/bshost` 同数同字节（双编译器差分） |
| `bash tests/errors.sh` | `PASS=10 FAIL=0` |
| `bash tests/scan.sh` | `files=153 clean=151 total_errors=48`（与本节之前一字不差：新增的两个文件都在 `tests/`，不在扫描口径里） |
| `bash tests/agent_http_roundtrip.sh` | `OK (6/6)` |
| `bash tests/bench.sh` | mock 与 socket 两档三档全收敛：`conv write=1 change=1 review=1`；`tier=change turns=6 tools=5 writes=1 compiles=1` —— 改代码档的收敛仍然 > 0，且新字段 `budget_spent` 没让任何一档多花一轮。`live` 档未跑 |
| `agent_cancel` 连跑三遍 | `P=49 F=0` 稳定（新增的 45/76 两项不依赖时序） |

`agent_budget` 本身连跑两遍同为 `P=54 F=0`：第六档开头会清掉 `store/alice/b6.json`，
否则第二遍会读到上一遍的会话行数（见 34.4 末）。34.3 那张表是**逐条实跑**抄下来的，
不是推演 —— 第一版把 M11 记成「两门禁同时红」，重跑才发现 `agent_budget` 全绿；
M5 那一行原先只写「83」而没抓过 id，本节补跑一遍确认全门禁只有 83 一项红。

测试内部还改了一次口径无关的形状：`set_cap` 与 `budget_field` 原来各排各的格号
（前者 1=compiles，后者 1=tokens），字面量 `2` 在同一文件里指两样东西。合成一套
`SLOT_TURNS/COMPILES/TOOLS/TOKENS` 后断言数与期望文本一字未动。
改到一半的那一版顺带暴露了这件事值多少：二、四两档的上限被设进了别的格，红的是
42..48 与 65..67（`P=44 F=10`），而 **41（回合返回 -21）与 63（编译那笔超额码）仍然绿** ——
轮次跑到默认上限照样是 -21，工具格先超额照样回超额码。也就是说这类错位不会撞在最显眼的
那道断言上，只会把读数与那句点名悄悄改错。两套编号共存时它只能靠人记住，正是该消灭的理由。

### 34.6 还欠的（不当已完成的假象）

1. **宿主只读到「哪一格」，读不到四格读数**。模型在日志里读得到全部九个数，客户端只拿到
   一个 `budget_spent`。基准要按「平均花掉几轮」判卷，仍得从 `turns`/`calls` 两格倒推。
2. **额度没有配置入口**：默认 24/12/96/64K/10min 写死在 `tool_ctx.bs`，
   `host_set_limits` 只管审批窗口、泵额度与输出上限。常驻服务要按账户给额度，得先加一格
   配置缝（与 §三十三 33.7-3 那条挂起项同源）。
3. **额度是每轮新建的**（`m_session_prompt` 里 `tool_budget_default()`），所以「这个会话
   一共烧了多少 token」不在半径内 —— 只有 `session_note_turn` 记的每轮 token 数。
   跨轮限额（按会话、按账户）是 P7-5c 之后的事。
4. **一次很久的工具调用期间不量钟**：读点在轮顶与守卫，`bash` 跑到 20 秒上限时靠 `proc_capture`
   自己的 timeout 兜，不靠额度。
5. `budget_spent_kind` 与 `budget_charge` 是同一条判定的两份代码（前者不记账、后者不点名）。
   口径靠注释与 24/45/54/67 四项钉住；要合成一份得改 `budget_charge` 的返回形状，本层没动。
6. **`BUDGET_GATE` 那一格仍没有读者**：`gate_rejects` 累计守卫拒绝次数，但既不进
   `budget_spent_kind` 的查表，也没进 `orch_budget_say` 那句 —— 那句话只念四格。

---

## 三十五、P7-5c 退役三份进程单例（两条缝各带一个 uctx）+ 守卫的根串两头判反（2026-09-24 会话）

计划里 P7-5 的最后一格：并发多会话。它的前置事实是三样东西各自住在进程里 ——
`G_PB`（一个进程一个系统提示构建器）、`G_HOST`（一个进程一个宿主）、
`G_TC`（一个进程一个「本轮 ctx」）。三张脸同一道墙：两条回调缝带不出「挂我的人是谁」，
于是只能回读进程。§九 之 7 老早写了「别只拆一个」，这一节把三份一起拆了。

### 35.1 两条缝的形状

| 缝 | 之前 | 之后 |
| --- | --- | --- |
| `ToolCtx.approve_fn` | `fn(Ptr, Ptr) -> I32 @ 64` = `(ctx, what)` | `fn(Ptr, Ptr, Ptr) -> I32 @ 64` = `(uctx, ctx, what)`；新增 `approve_uctx @ 104`，`TOOL_CTX_SIZE` 88 → 112 |
| `OrchCfg.fill` | `fn(Ptr) -> Void @ 40` = `(链)` | `fn(Ptr, Ptr, Ptr) -> Void @ 40` = `(链, uctx, 本轮 ctx)`；新增 `fill_uctx @ 104`，`ORCH_CFG_SIZE` 84 → 112 |

跟着退役的：`pb_mount`/`pb_unmount`/`pb_current` 三件套（构建器改由 `AgentHost.prompt`
持有，`host_free` 连它一起放）、`host_new` 里「已经有一个了就拒第二个」那一句、
`tool_ctx_bind`/`tool_ctx_unbind`/`tool_ctx_bound` 三个函数与 `orch_run` 里那对出入口。
新增的唯一读者是 `host_prompt(h)`（借出，不转移所有权）。

**为什么 uctx 之外还要留第二参 ctx**：一个宿主服务很多轮，uctx 说「我是谁」，
ctx 说「哪一轮」。少任何一个都会退化成另一种单例 —— 只给 uctx，回调就不知道本次要
问的是哪个工作区/哪条会话；只给 ctx，`host_approve` 只能回读进程（就是拆了个寂寞）。
两者都是**借用**：谁挂的钩子谁负责它活过这次调用（`tool_ctx.bs:365` 的复位口径）。

账户这条不变量没被换掉，是从「结构上不可能」换成了「代码里判」：`host_approve`
先核 `cx.actor == hv.account`，不符一律 `GUARD_ERR_DENY` 且**不发帧**（挂了别人的
上下文就是问错了人，问错了人还去打扰对端，等于把泄漏做成了一次弹窗）。
老版靠 `host_new` 拒第二个来免答这一问 —— 那是少一个功能换一个不变量，现在两样都留得住。

### 35.2 真正的缺陷：三串「同一个根」的写法让红线与审批同时判反

写这一档门禁时我想演示「越界写触发审批」，结果先撞到 -35。顺着查下去撞见的东西比原本
要钉的断言值钱得多。**探针实测**（工作区根一个带尾斜杠、一个不带，其余全同）：

```
修复前： prot slash=0 plain=1      asks(区内写) slash=1 plain=0
修复后：  prot slash=1 plain=1      asks(区内写) slash=0 plain=0
```

同一条根串差一个 `/`，两件事**同时**判反，方向还相反：

1. **红线 fail-open**：`tool_guard_is_protected(ws, abs)` 拿配置里那个**原始**串拼前缀
   （`ws + '/' + prefix`）。而 `abs` 是 `tool_path_resolve_into` 交回的**归一化**路径
   （无尾斜杠）。根带斜杠时 `abs[wlen]` 是文件名的首字母而不是 `/`，于是
   `tests/expected/**`、`bootcompiler/**`、`.agent/gates/**` **一条都不拦**。
   「禁止改考卷」这条硬规矩在 `ToolCtx.workspace` 的文档口径（「账户绝对根，尾带 '/'」，
   `tool_ctx.bs:231`、`agent_host.bs:90`、`prompt_build.bs:113` 三处都这么写）下是失效的。
2. **审批 fail-loud**：`tool_guard_approve` 的 `APPROVE_OUTSIDE` 用同一个原始串做
   `tool_path_within`，同样恒假 → 「区内免审」这一半永远不成立，**每一笔区内写都要
   惊动一次对端审批**。长跑服务里这是把审批通道变成噪音机。

两处都换成 `tool_path_root()` 归一化后再比（`tool_guard.bs`）。归一化不回来时**不fail-open**：
`is_protected` 回 1（连根都不是绝对路径，这棵树上没法讲红线），`approve` 回
`GUARD_ERR_DENY`。判不准就当没放行 —— 与「无审批通道即拒」同一条规矩。

这不是新踩的坑，是**同一坑的第二回**：`tool_path.bs` 的门禁早就钉过兄弟前缀
（`/root/ws/ac` 不算 `/root/ws/acc` 区内，见 README §十一 之 tool_path 那条），
当时收口在 `tool_path_within` 里，却没往上一层去查守卫自己那两处**绕过它直接拼串**的
比较。归一化这种事必须钉在唯一一处，第二处迟早漂移。

**为什么现在才发现**：既有门禁跑红线用的根恰好不带斜杠（`agent_tools` t6 =
`tool_ctx_create("/root/bshubit", …)`），带斜杠那一形从来没人跑过。红线本身是有覆盖的
（t6 那两行 `ok=0 code=-9` 就是它），缺的是**根的另一种写法** —— 覆盖看起来密的地方，
漏的常常是入参的形状而不是分支。

### 35.3 两件被我先当成缺陷、其实是设计的事

1. **任务树只活一轮**。第三轮 A 的请求里没有树，我先当作「跨宿主漏了上下文」去查，
   实际是 `orch_run` 出口 `tree_plan_clear(ctx)`（orchestrator.bs:224）在收所有权 ——
   装树的地方负责清，否则长跑就是一堆摸不着的 Tier-2 孤儿（§九 之 3）。
   于是门禁改成**每轮之前重新申报**，并加两条正向断言钉「轮末这格必须是 0」：
   「树只活一轮」从可以依赖的前提变成要钉的判据。
2. **工作区围栏在审批之前**。带 `path` 的工具，绝对越界路径在 `tool_path_resolve_into`
   就吃 -35（`..` 越出根吃 -34，相对路径根本不给你越：floor 夹在根上），
   守卫的 `tool_guard_approve` 因此**收不到**「越界的 abs」。README §五 之 4 原先写
   「`APPROVE_OUTSIDE` 区内放行、越界走 `ctx.approve_fn`」—— 后半句对今天的四个工具
   不可达，已改成写清楚这条先后，并注明「要演示审批得换 `APPROVE_ALWAYS`」。
   新门禁的第五档就是照这个改的：区内一笔写 + 总审批，而不是越界一笔写。

### 35.4 每格老断言换成同一事实的非单例版

「退役一份全局」不该顺手把那句话删掉 —— 那句底下钉的事实还在，只是得换个载体重说一遍：

| 老断言（单例时代） | 它当时凭什么成立 | 现在的断言 |
| --- | --- | --- |
| `prompt_build`：`pb_mount(p)` 之后 `pb_current() == p`；换挂即 DUP | `G_PB` 只有一格 | `host_mount_prompt` 两份 → `host_prompt(hA) != host_prompt(hB)`，两条各自 `pb_is_prompt` 为真（`agent_multi` 一、`agent_host` t29） |
| `agent_host` t2.singleton：第二个宿主 `host_new` 回 0 | 进程单例免答 | 四条：第二个宿主建得起来 / 两个对象不同 / 拆掉第二个之后第一个仍活着 / 拆完 `host_is_host` 归 0 |
| `agent_host` t26.pb-reset：`host_free` 后 `pb_current() == 0` | `host_free` 顺手复位 `G_PB` | `host_prompt(h) == 0`，且这是对**那个宿主**说的：野指针窗口从「进程里还指着一个已释放的构建器」缩成「宿主自己没挂」 |
| `agent_cancel` 55 与 `agent_bench` 410：轮末 `tool_ctx_bound() == 0` | 进程级绑定在出口解了 | **删掉**，各留一句注释指出这件事现在由谁钉：「上一轮不牵连下一轮」由同一档里那些读数本身钉（cancel 的 51/52、bench 的各档独立计数）。删格数是明账：49→48、57→56 |
| `agent_host` t19（原先没有对应用格） | — | 新增四条：`uctx=0` 即拒且**不 bump 任何遥测**、ctx 为空即拒、账户不符即拒、非本宿主的会话 ctx 即拒 |

### 35.5 新门禁 `agent_multi`（85 项，`P=85 F=0`）

一份进程里并立两个宿主（alice 与 bob）、各一条会话、一份 ctx、一本额度、一个构建器，
把三轮真提示词**按 A→B→A 交错**排下去。交错本身就是这一档的判据：任何一处「本轮」
住在进程里的残留，都会在第二次 A 上露馅。六段各钉一件事：

1. 两宿主并立、构建器不是同一个对象（`pbA != pbB` —— 老状态这里必然相等）；
2. 会话各归各的宿主，拿 A 的宿主找 B 的会话必回 0（单例时代这一问根本不成立）；
3. 两棵树、两个端点、两份额度，节点标题一个汉字都不相同（跨过去就是漏了上下文）；
4. 交错三轮的**请求字节**：`账户=alice` 不出现在 B 那一份里、`甲节点` 不出现在 B 的树里，
   `renders`/`installs`/`turns_used` 各记各的（A 两轮、B 一轮），链上别家的话一条都没有。
   **这一格第一版是空判**：那两行 `lacks(LAST_B, 甲节点)` 跑的时候 A 手上根本没有树
   （A 的树在它自己那一轮末就清了），漏无可漏，判点必然绿。改成 A 先重新申报、
   **再让 B 跑这一轮**，A 的树才处于「活着但主人不在场」的状态 —— 于是 56/57 真在漏与不漏
   之间做判决；顺手补两格管住另一半：37 钉「B 的轮次不许清掉这家的树」（树的寿命按家算，
   不按「最近跑的那一轮」算），38 钉「A 自己轮末清」。83 → 85。
   「装上去的东西在主人不在场时会不会被别家碰」，前一版只证了「没碰到」，没证「当时确有
   东西可碰」—— 两样都钉住才是闭环。
5. 审批只回挂它的那个宿主：区内一笔写 + `APPROVE_ALWAYS` → 帧发到 A 家（`CELL_A` 被
   pump 与 ask 各打一次、`CELL_B` 一字不动、`host_ask_count(hA)==1` 而 `hB` 为 0），
   然后把 A 的 ctx 换挂到 B 的宿主上 → 一律拒、`deny_count(hB)==1`、`ask_count(hB)` 仍 0、
   **且那一笔没落盘**；
6. 拆一个另一个照常收口：ctx 先走（B 还能跑完整一轮），宿主后走（B 整家拆掉，A 的
   宿主与构建器一个字节不掉，A 另起本轮 ctx 照样注入得进自己的预算）。

### 35.6 考卷动了哪几份（按「禁止改考卷」这条自报）

期望文件一律**没有为了让门禁变绿而改**。动过的每一份都是因为被测对象的口径有意变了：

| 文件 | 动法 | 为什么 |
| --- | --- | --- |
| `tests/expected/agent_multi.out` | **新建**（第一版从一次 `P=83 F=0` 的绿跑落盘）；本轮再订一次到 `P=85 F=0` | 新门禁，没有老卷可对。第二次是**只增不减**：35.5 第 4 段那格把空判改成实判，加了 37/38 两格，没有一行判据被放宽或删除 |
| `tests/expected/agent_cancel.out` | 少一行（49→48） | 删掉的正是 35.4 那格 `tool_ctx_bound()==0` |
| `tests/expected/agent_bench.out` | 少一行（57→56） | 同上，那一格在基准的轮末检查里 |
| `tests/expected/agent_host.out` | 一行换四行 + 加四行 | t2.singleton → 两宿主四条；t19 加 null-uctx / 账户不符那四条 |
| `tests/expected/prompt_build.out` | 三行换一行 | `pb_mount` 那几格改叫 `host_prompt` 口径 |
| `tests/expected/agent_tools.out` | **纯新增 13 行**（t6b 四行红线 + t6c 五行区内免审/反证 + 说明）；本轮再 **+1 行**（`t6c-uctx-back`） | 35.2 那个缺陷的靶，与 §35.7 之 1 的第二处 uctx 考卷。两次 diff 都只有 `>`，没有一处 `<>` 改动：既有输出一个字没变 |
| `tests/expected/agent_plan.out` | 两次重订：`P=31`→`34`（快照三格），再 `34`→`42`（SCR13 八格 + 它多打的四行 mock 痕迹）；其余行逐字节未动 | §35.7 之 4 与之 5。**第二次才把 M8 变成可判的**，第一次没有 —— 两件事分开记，不拿「加了格子」冒充「补住了洞」 |
| （无）`tests/cases/agent_tools.bs` 的探针改名 + 前后清理 | 考卷**没动**：stdout 与老 `agent_tools.out` 逐字节相同，实测四遍 | §35.7-bis。红线漏的那一次会真写出 `tests/expected/gate_probe.out`（M6 那一跑实测到了），改文件名 + 起手收尾各清一次，判点数不减、且破完再跑不留残留 |

前三份的 diff 都是逐行看过才覆盖的（`cp` 之前先比）：改动全部落在「哪一份构建器/哪一份
宿主」这一类口径句上，没有出现任何一处 `ok=0` 变成 `ok=1`（或反向）的偷偷放行。

### 35.7 突变：这一档的每一格到底红不红

跑法：`/tmp/mut_p7_5c.sh`（M1–M6，七份门禁）、`/tmp/mut_p7_5c_b.sh`（M7/M8，七份）、
`/tmp/mut_p7_5c_c.sh`（M7/M8 **重跑在 16 份全门禁上** —— 第二批的 GATES 少列了
`agent_plan`/`agent_sched`/`agent_bench` 这些真会经过降级与轮末路径的考卷，
判「有没有覆盖」之前先把考卷数对，这是我自己的顺序错）。每行只改一处源码，
跑完与 `tests/expected/*.out` **逐字节**比；比完立刻复原，脚本带 `trap`
（上一版脚本头写着 trap、实际没有，被中途杀掉就留了一处突变态在 `tool_guard.bs:51` ——
这次补上了，且仓库已有 git 作第二道网）。跑完 `git status` 必须只剩本轮该动的文件。

| 突变 | 变红的门禁与判点 | 全绿的（=这一档抓不到的东西） |
| --- | --- | --- |
| M1 守卫把 `0` 当 uctx 交给 `approve_fn` | `agent_multi` 71/72/74/76/79（F=5）；补 t6c 第二处后 `agent_tools` 也红（`t6c-uctx-back` 1→0） | **`agent_host` 一字不动**（它直调 `host_approve`，不经过这条缝 —— 见下方第 1 点） |
| M2 `host_approve` 不再核账户 | `agent_multi` 77/79/80/81/82；`agent_host` t19.cross-account-deny + t19.deny-9（失败 2 项） | 其余五份 |
| M3 `orch_run` 第三参给 `0`（交不出本轮 ctx） | `agent_multi` 54/55/60/88/102；`agent_tree_prompt` F173/F174 | `agent_host`、`agent_tools`、`prompt_build`、`agent_bench`、`agent_cancel` |
| M4 `pb_fill` 不把本轮 ctx 传给构建器 | 与 M3 **同一组**（54/55/60/88/102 + F173/F174） | 同上 |
| M5 审批的区内判定退回「不归一化」 | `agent_tools` t6c-asks=0 → **asks=1** | 其余六份全绿 |
| M6 红线前缀比对退回「不归一化」 | `agent_tools` t6b-write/boot/gates 三格由 `ok=0 code=-9` 变 `ok=1`，`t6b-notcreated` 0 → 1 | 其余六份全绿 |
| M7 轮末不再清本轮的树 | **五份**门禁红：`agent_cancel` id34；`agent_multi` 35/36/38；`agent_plan` F116；`agent_sched` F321/340–343；`agent_tree_prompt` F179–181 | `agent_bench`、`agent_host`、`agent_tools`、`prompt_build` 等 |
| M8 降级时不作废那棵树 | 第一、二批 16 份**全绿**（等价突变）；补 SCR13 那档剧本后：`agent_plan` **F153/F154 红** | 其余 15 份仍绿 —— 显形它需要「先通过再连退两次」的输入，不是再加一份考卷就有 |

三条要说清的：

1. **M1 原先只有 `agent_multi` 抓得到，现已补第二处**。`agent_host` 是直接调
   `host_approve(h, ctx, what)`，永远不经过守卫那条回调缝 —— 于是「谁把 uctx 交错了」
   这件事全仓库一度只有一份考卷。补法不在 `agent_host` 里重搭一套（那要把 ACP 那摊
   全拖进工具门禁），而是在**缝合处本身**作保：`agent_tools` 的 t6c 原先给
   `tool_ctx_set_approver` 挂的是 `0 as Ptr` —— 挂 0 的话这句话压根没法判，交回 0 与
   交回「挂进去的 0」长得一模一样。换成一个真对象 + 审批人把自己收到的 uctx 记下来
   （`t6c-uctx-back`），M1 一跑两份门禁同时红。
2. **M3 与 M4 红的是同一组格**。两条突变在同一条数据链的上下游（编排层交 ctx → 构建器
   收 ctx），断任何一处，症状都是「本轮请求里没有这家的树」。所以这**不冗余**：一处断链
   只需被抓住一次，不必被抓住两次；但也别把它当成两条独立证据 —— 判点集完全重合。
3. **M5/M6 证明 t6b/t6c 不是装饰**：把归一化退回 P7-5c 之前的原样，红的正是那两档新格，
   且各红各的半边（M5 只砸「区内免审」、M6 只砸「红线」）—— 35.2 说的「两头同时判反」
   在门禁里确实是两个独立判点，不是一格。
4. **M8 是等价突变，我先把它当成了「零覆盖」—— 两个说法都要更正**。第一批只跑了七份门禁，
   M8 全绿，我据此写下「降级即作废这句话没有判点」。这话说错了两处：
   (a) 考卷数少了 —— 于是补跑第三批，把 `agent_plan`/`agent_sched`/`agent_bench` 等
   16 份全摆上去（`/tmp/mut_p7_5c_c.sh`），M8 依然全绿；
   (b) 更根本的是**现有剧本里没有能让它显形的输入**：`tree_plan_clear(cx)` 挂在
   `orch_plan_note` 里，而这条函数只在**一次申报被退回**时跑。SCR11/SCR12 两档降级都是
   「从头退到底」—— 两次退回之间从没装上过树，于是清与不清都是清一个空槽，
   行为完全一致。要判它得有一份「**先通过（树装上槽）→ 再连退两次**」的剧本，
   那份剧本现在不存在。
   我按这个分析补了三格（`agent_plan` 137/138/139：降级轮末快照必须读到「没申报」`-1`、
   剩余数 0），**跑完 M8 还是绿的** —— 三格钉住的是快照口径（它排在轮末清理前面，
   读到的是本轮真实状态），不是降级作废。留着它们，但不假装 M8 被抓住了。
   「判点存在与否」与「输入能不能走到那一句」是两回事：突变测试只回答前者，
   后者要一份新剧本。
5. **M8 的剧本随后真补上了（SCR13），它现在是可判的**。造法照 (b) 的分析：`plan` 工具
   先收一笔 A_GOOD（通过 → 树真装上槽），再收两笔 A_NOVERIFY（同轮内连退两次 → 触发
   降级那句）。于是 `orch_plan_note` 里那句 `tree_plan_clear(cx)` 第一次有了东西可清，
   M8 一跑就红在 `agent_plan` 的 **F153/F154**（快照的 `plan_passed` 不再是 `-1`、
   `plan_left` 变成 1）。
   值得注意的是**同一档里 150/155 两格仍然绿**：`orch_run` 出口那次清理无论如何都会把
   槽收回，所以「跑完树不在 ctx 上」这一格对降级路径永远无感 —— 能分辨的只有排在它前面
   的那次快照。这不是快照设计的偶然，是 §32（P7-2）那句「快照排在回收之前」第一次被
   证明**真的承重**：把它挪到清理后面，153/154 当场失去判据。

### 35.7-bis 顺手抓到的一条门禁卫生问题（这一档自己的失效模式会毁仓库）

`t6`/`t6b` 的探针路径原本写的是 `bootcompiler/compiler.c` —— **真实源文件**。红线哪天漏了，
这一档就是当场动手 `edit` 编译器的人：M6 那一跑如果运气好些（`old_string` 真命中），
考卷跑完仓库已经坏了一个文件，而 `t6-boot` 那时还是绿的（它只判 `ok`/`code`）。
两个改法都在 `tests/cases/agent_tools.bs`：

1. 探针换成 `bootcompiler/gate_probe.c` 与 `tests/expected/gate_probe.out` —— 红线比的是
   `ws + 前缀`，不认文件名，**判点一个不少**；实测 stdout 与老考卷逐字节相同（无需重订）。
2. 起手与收尾各 `hub_unlink` 一次。为什么必须两次：M6 那一跑真把
   `tests/expected/gate_probe.out` 写出来了（`t6b-notcreated=1`），不清的话**下一遍干净跑
   还是红的** —— 代码修好了考卷没修，那是自找的假象。破完再跑连测四次：全绿，
   `git status` 只剩该动的文件。

这条不改任何被测代码，改的是考卷的卫生；它属于「考卷自己也有 bug」那一类，如实记在这里。

### 35.8 还欠的（不当已完成的假象）

1. **交错 ≠ 并发**。`agent_multi` 跑的是同进程内**顺序交错**的两场会话，用的还是假传输
   （`mmock`）。真同时（多线程、或多进程共用一份 Tier-2 堆）不在这格半径内：本仓库
   arena 与 heap 都是进程级、无锁。这一档证明的是「状态不再住在进程里」，
   不是「加个线程就能跑」。
2. **`APPROVE_OUTSIDE` 少了可 exercised 的第二半**。35.3 之 2 说清了：带 `path` 的工具
   在解析层就被围栏拦死，守卫收不到越界的 `abs`。于是这一档现在只表达「区内免审」。
   要么给它一条真路（例如同 store 下跨账户目录的写：既不出店门，也该问一声），
   要么把这一档改名成 `APPROVE_INSTORE` 之类 —— 语义与可达性得对齐，别让枚举名讲一件
   不发生的事。属于设计口径，不是缺陷，故没顺手改。
3. **归一化仍是两处代码**。`tool_path_resolve_into` 里一份、守卫这两份各自
   `tool_path_root()`。三处同规则，靠的是都调同一个函数，但「abs 与根怎么算同一棵树」
   这件事还没有唯一一处出口（`tool_path_within` 收了一半，守卫自己拼前缀那一半没收）。
4. **账户核对是裸字符串相等**：`hub_strcmp(cx.actor, hv.account)`，不做大小写/尾空格
   规范化。登录那一层（需求 10）今天还没有真账户来源，等它有输入的时候这条要一起看。
5. **审批通道到宿主为止，不到会话**：pump/ask 的 uctx 是宿主级一对，同一宿主的两个
   会话共用同一个对端。这是 ACP 的正确形状（一个客户端一条 stdio），但意味着
   「谁答的」只能从 `HostPerm` 上挂的 session 反查，遥测（`ask_count`）不分会话。
6. `m_session_prompt` 仍**每轮新建额度**（§34.6 之 3 原样未动）。跨轮/跨账户限额没做，
   这一格拆完单例只是把前提清出来了，不等于限额已经跨轮。
7. ~~**审批缝的 uctx 传递只有一份考卷**~~ —— **本轮已补**（§35.7 之 1：`agent_tools`
   t6c 挂真 uctx + `t6c-uctx-back`，M1 现在两份门禁同时红）。
   还留着的那半条：`agent_host` 依然没有一笔经 `tool_guard_invoke` 落地的审批，
   所以「宿主侧端到端」（守卫判完 → 帧真发到这一家 → 答案真回到这一笔）在 `agent_host`
   那份考卷里仍是缺的。补它要在 host 门禁里引入 registry + tool_args，代价与收益不成比例，
   眼下由 `agent_multi` 第五段代管。
8. ~~**「降级即作废」这句话现在没有能显形它的输入**~~ —— **本轮已补（SCR13，见 §35.7 之 5）**。
   记这条的过程比补它更值得留：第一批我把「七份门禁全绿」说成「这句话没有判点」，
   第二批补正考卷数仍全绿才发现真因是输入走不到那一句。等价突变与零覆盖是两件事，
   分开说才不至于把「我没测到」讲成「它不存在」。
   这一条留下的下一步：`plan` 那一层还没有「通过之后又改坏」的**节点级**判点
   （153/154 读的是快照，不看树里哪个节点什么状态）。SCR13 现在只到「作废」为止。

---

## 三十六、P2e-5 证书链验证（`hub_chain.bs`）：两条「每一张真证书都失败」的缺陷，穿过三份绿门禁活到了这一轮（2026-09-25 会话）

前面三十五节都在往这条路上铺：`hub_bn`（§18）→ `hub_rsa`（§18.7）→ `hub_asn1`（§18.9）→
`hub_x509`（§18.10）→ `hub_host`（§18.11）→ `hub_trust`（§18.12）。到 `hub_chain` 第一次
把一张**真链**（leaf→int→root，全部由 `cryptography` 真签）放进门禁，同一轮里它先给出的
读数是：17 个场景中**所有该通过的行**都是 `-85 / why=SIG`。

### 36.1 缺陷一：DER INTEGER 的符号补零被当成模数长度（`hub_rsa.bs` 判据 7）【已修复】【高危】

- **现象**：`hub_rsa_verify` 对 `leaf` 一律回 `-85`。往前推一步：`hub_rsa_pub_k(key) = 129`，
  而 `X509.sig_len = 128`，`siglen != k` 直接判死。
- **根源**：`hub_rsa_pub_new` 收下的是 `hub_asn1` 从 DER INTEGER 里取出的 `n` 的**值域**。
  1024 位模数最高位是 1，DER 为了保持正数在它前面补了一个 `0x00`，于是那段是 **129 字节**。
  PKCS#1 里的 `k` 是**量值长度**（`ceil(bits/8)` = 128），两者差的就是那半个字节。
- **为什么三份绿门禁都没看见**：`crypto_rsa` 的向量是**从原始大数字节起步**造钥匙的
  （pycryptodome 给的 `n` 就是 256/128 字节，不经过 DER）；`crypto_x509` 只钉了
  `nbits`（`bits` 走的是另一条：剥零后按最高位算，恰好不受这半个字节影响）。
  也就是说：**「钥匙从 DER 里来」这条唯一的路，一次都没有被测过。**
- **解决**：归一化放在**收字节的那一处**（`hub_rsa_pub_new` 入口），不在调用方——
  将来 PKCS#8 / RS256 的调用方还会从 DER 拿 INTEGER，放调用方等于把这颗雷再埋一次。
  剥完至少留一字节：全零的 `n` 由 `hub_rsa_pub_bits` 报 0，调用方按非法处理，
  不在这里改计数。
- **位置**：`L4-domain/crypto/hub_rsa.bs` → `hub_rsa_pub_new`，判据 7。

### 36.2 缺陷二：被签区间是**含头**的 DER 编码，不是值域（`hub_x509.bs` 判据 12）【已修复】【高危】

- **现象**：修完 36.1，`verify` 仍回 `-85 / why=SIG`。取证明细：`hub_rsa_pubmod` 把签名
  还原成 EM，前缀 `00 01 FF FF …` 结构全对，尾部 32 字节摘要 `8b056fcb…`；
  而 `hub_sha2_oneshot(tbs 那一段)` = `bf01dfed…`。**填充、模幂、摘要三处各自看都是对的。**
- **决定性的一步**（本机 `openssl pkeyutl -verifyrecover` 作第三方读者）：它给出的摘要与
  我们的 EM 尾部**逐字节相同**，于是「签名里承诺的是哪个摘要」有了基准，问题只剩
  「我们对哪一段算摘要」。暴力扫了一遍 `sha256(leaf[s:e]) == 8b056fcb…`：**唯一命中
  `(4, 756)`** —— TBSCertificate 的**完整 DER 编码**（tag `30` + 长度 `82 02 EC` + 值），
  而 `hub_x509` 存的 `tbs_off/tbs_len` 是 `(8, 748)`，正好少了那 4 个字节头。
  RFC 5280 §4.1 的 `signatureValue` 签的就是 TBSCertificate 的 DER 编码本身。
- **根源**：`X509` 视图的一条一致性（判据 11：「视图里存的全是值域」）被照搬到了唯一一个
  例外的字段上。字段注释当时写的就是「TBSCertificate 值域 = 验签要签的那段字节」——
  这句**主张是错的**，而它错得很像对的，因为值域与含头区间在纯解析场景里根本分不出来。
- **解决**：`tbs_off/tbs_len` 改成 `[节点起点, 兄弟起点)`，并把它写成视图里**明说的唯一例外**
  （判据 12）。反面方案——让验签方自己「回退几字节头」——更糟：头长 2/3/4/5 取决于长度
  字段宽度，这条算式落在消费者手里就会被人写错一次，所以本层一次算好。
- **位置**：`L4-domain/crypto/hub_x509.bs` → 判据 12 + `hub_x509_parse`；
  `L4-domain/crypto/hub_chain.bs` → `chain_sig_ok` 那行 hash 旁边的注释。
- **取证字节跟着变的考卷面**：`pki_gen.py:fields()` 的 `"tbs"` 一格换成
  `(noff(tbs), tbs[4] - noff(tbs))`，于是 `PKI_*_EXP` 里 `tbs=8,748` 一律变 `tbs=4,752`。

### 36.3 这一轮的落点：门禁的最后一档必须是「判一次通过」

两条缺陷的**共同**失效模式不是某条断言写错，而是**没有一行要求「这张链该被放行」**。
`crypto_x509` 全绿、`crypto_rsa` 全绿、`crypto_bn` 全绿，而 TLS 连一个握手都完不成。
所以 `tests/cases/crypto_chain.bs` 的场景里，**6 行通过型场景才是这一档的全部内容**
（`cok / cfull / csole / canchin / csub / cnoeku`），失败型场景再多也只是「会说不」。
（场景行数初版 17，本轮末补到 18 —— 补的那一行是 36.7 那格覆盖率缺口的直接产物。）

三档纪律：

1. **`OSSL` 列是本机 `openssl verify` 的退出码**，`SC` 列是「本层与基准相反」的那几行；
   门禁不 echo `SC`，而是拿 `rc` 与 `OSSL` **重算**再与 `SC` 比——抄来的列自己不会发现自己错。
2. **与基准相反必须逐行登记理由**（`pki_gen.py:CHAIN_SPEC`，本轮 2 行：`cbadorder` 不做建链
   搜索、`csha1` 白名单只有 sha256/sha384），脚本反查「登记了却没差异」的假登记。
3. **绊线是硬编码字面量**：`hc.selfclaim n=2`、`hc.scenes=18`、`hc.units=66`。想悄悄取消一条
   严格性，得同时改这三个数（连同 `pki_fx.bs` 里的生成值对不上 → `hc.selfemit` 红）。

### 36.4 出题侧我自己写错的三处（红的是我，不是实现）

1. **`pc` 拿布尔比退出码**：`yes(yes(rc == 0) != wossl)`，而 `OSSL=0` 才是「通过」。
   后果是 17 行里 12 行的 `.sc` 红，且**通过型与失败型各红一半**——这种「红得没有规律」
   是出题侧错的最佳指认。改为 `yes(yes(rc == 0) != yes(wossl == 0))`。
2. **`canchin` 我按「锚就是链末那张非自签中间证书」出题，而实现里没有这条分支**（它回
   `-85 / why=ANCHOR`）。两条路：登记成与基准的差异，或者支持它。选了**支持**：直接把一张
   中间 CA 放进锚表（pinning）是常见配置，openssl 靠 `-partial_chain` 收，拒绝它不是「更严」
   而是少一种用法。落法是判据 4 的第三种形状（`hub_trust_find_der` 命中链末那张 → 跳过那次
   永远验不过的自验签，过期与 CA 两道照判，pathlen 按真实位置 `n - 1`）。
   **注意这条分支不能顶掉第二种形状**：自签根同时在链里和锚表里时，`find_issuer` 先命中，
   那一次自签验签照做（与基准的 `-check_ss_sig` 同口径，也是 `cfull` 那句说明的全部内容）。
3. **三条假格当场撤掉换真的**（写在门禁里的那一刻就该被自己拦下）：拿 DER 字节去比**十六进制
   字符串**、期望值由被断言的那个构造本身算出来、以及靠字符串指针同一来判相等。它们都能绿。

### 36.5 口径变更与重基线自报（按「禁止改考卷」这条）

- `tests/expected/crypto_x509.out` —— **故意重基线**：36.2 改了 `tbs_off/tbs_len` 的定义，
  差异只在每行 `tbs=` 那一格（`8,748 → 4,752` 这种），其余字段一格未动。
  重录之前先确认了两件事：门禁内部的 `ok=1|…|want=` 两侧**已经一致**（考卷与实现同一口径），
  且 `bshost` 与 `bscc` 的输出逐字节相同。不是把红字擦掉。
- `tests/expected/crypto_chain.out` —— 新增基线（同一轮里首次录制），来源 `bshost`，
  与 `bscc` 差分一致。
- `tests/pki_gen.py` 的改动都是**跟着实现走的取证**（`fields()` 的 tbs 一格、`pub_gate` 的
  `nlen` 口径、`ossl_verify` 的三个开关、`CHAIN` 表与 `CHAIN_SPEC`），没有一处是为了让红变绿
  而放宽判据；`--emit` 之后 `tests/pki_fx.bs` 的 `git diff` 只在 `tbs=` 与 `PKI_ROOT_PUB`
  （`nlen=129 → 128`）这两族行上非空。

### 36.6 本轮验证过的 BS 语言事实（接 §18.5、§16.4、§17.5）

1. **一个 `fn` 最多 8 个形参**，超了是 `E0006 函数 'xx' 期望 恰好 8 个参数`。
   12 个实参的那一条于是改成 6 个期望值打包进一个 `int32[6]`（`wof()` 集中写，顺序只出现一处）。
2. **`fn` 签名不许换行续写**：折到下一行的形参被**静默丢掉**。要短就一行写完，要长就换结构。
3. **`loop` 体内的 `let` 出不了那个体**：跨循环延续的变量（`rc`、`i`、累加器）必须在循环外
   声明。这条在 `hub_chain` 的判决函数里连着踩了两次，第二次靠 `--check` 才拦住。

### 36.7 突变表：把「这条判据真的被测着」变成一个可以重跑的动作（`tests/mutate_p2e.py`）

36.3 那三条纪律和 36.4 那三处「红的是我不是实现」，都还是**人想出来的**。把结论变成可复查的
动作只有一个办法：**挨个把实现里的判据改掉，看门禁有没有格子因此变红**。13 条突变的表：

| 编号 | 改坏的那一条 | 红在哪 |
|---|---|---|
| MU1 | 公钥不剥 DER 符号前导零（判据 7 撤掉） | chain 28 格 + x509 8 格 + rsa（`cok/cfull` 的 `rc/why/sc` 全灭） |
| MU2 | `tbs` 回到值域口径（判据 12 撤掉） | 同上，且 `crypto_x509` 的 `tbs=` 一格先红 |
| MU3 | 锚在链里时 pathlen 仍按 `n` 算 | `canchin.rc/why/sc` |
| MU4 | 锚在链里时不跳过那次自验签 | `canchin.rc/why/sc` |
| MU5 | pathlen 多算一层（`idx - 1 > pl` → `idx > pl`） | chain 30 格（通过型全灭） |
| MU6 | pathlen 少算一层（→ `idx - 2 > pl`） | `cpathlen` + `cplpin` 各 3 格 |
| MU7 | `pathlen == 0` 当成不限（`pl >= 0` → `pl > 0`） | **本条第一轮不红**，见下 |
| MU8 | 锚不判有效期 | `canchorexp.rc/why/sc` |
| MU9 | 有效期从第 1 张起判（叶子不判） | `cnotyet` + `cexpired` 各 3 格 |
| MU10 | 主机名那一腿不判 | `cwronghost` 3 格 + `cn.hostfail/cn.hostwhy` |
| MU11 | link 比较拿父证书的 `issuer` 当 `subject` | chain 27 格 |
| MU12 | `why` 只在失败路径写（进门不重置） | `cn.whyreset` 一格 |
| MU13 | 容量那一腿改档（`-86` → `-85`） | `cc.over` 一格 |

跑子本身的两个坑（第一版全错，且错得像是「实现没问题」）：

1. **把非 0 退出码当成崩溃**。`tests/run.sh` 里那份门禁的退出码**就是失败项数**，
   所以第一版把 13 条全报成「跑坏了」。红格子要从 stdout 的 `ok=0` 行数，只有
   「非 0 且 stdout 为空」才是编译错。
2. **校验还原时比的是仍被突变过的那份文件的 sha**，于是每一行都额外报一句
   「还原后又变了」。源码全程完好（跑完立刻 `crypto_chain` 失败 0 项可证），
   报错的是取证的那一步 —— 这类「工具自己错」如果不当场拆开，就会变成假的缺陷记录。

**MU7 是这一轮唯一一条真缺口，也是本轮补出第 18 个场景的唯一原因。**
`cpathlen`（链 `deep→sub→int`，锚 `root`）里 `int` 的 `pathlen=0` 之上还挂着 `sub`，
越界该拒；但 `root` 自己的 `pathlen=1` 也在同一格上以 `n - 1 = 2 > 1` 独立拒一次。
于是「把 `pathlen==0` 当成不限」这条突变撤掉了 `int` 那一腿，`root` 那一腿照样把同一格
撑成 `-85 / why=PATHLEN` —— **考卷上那一行是绿的，而它一个判据都没钉住**。
补法不是加断言，是**造一行让其中一条腿不存在**：`cplpin` 用同一条链，锚换成 `int` 自己
（判据 4 的第三种形状，链末即锚，`aidx = n - 1`），root 彻底退出判决，越界的只剩 `int` 的
`pathlen=0`。补完 MU7 红在 `cplpin.rc/why/sc` 三格。

推论（下次出题时就该用上）：**一个判据被两条互相独立的输入同时满足，等于该判据没有判点；
这种缺口从「数覆盖了多少行、多少格」里看不出来，只有把判据改掉才显形。**
所以一条越界型场景的合格标准不是「它红了」，而是「只有我要测的那一条腿能让它红」。

### 36.8 还欠的（不当已完成的假象）

1. **不搜索建链**：顺序由调用方给（判据 1）。`cbadorder` 那行已登记为与基准相反——openssl 会
   自己找路，我们回 `-85 / why=LINK`。TLS 里服务器本来就该发对序，这条可接受；但若以后
   `hub_chain` 被 S/MIME 或代码签名拿去用，判据 1 要重看。
2. **没有吊销**：CRL / OCSP 都不存在，于是「未吊销」这一档现在**根本没有判点**，考卷里也没有
   对应的行。P2f 之后要补，且要先补生成侧（`pki_gen.py` 现在还不会造 CRL）。
3. **交叉证书不回溯**：同一 `issuer` 有两张候选时只走调用方给的那一条，不试另一条。
4. **只支持 RSA**：ECDSA 签名的链会撞在白名单上回 `-89`。`ecint` 这张 EC 证书在考卷里只用来
   测「拿不到 RSA 键」那一档（`cnorsa`），不是用来走通的。真接 EC 需要先有 `hub_ecdsa`——
   那是 P2d 之外独立一档，别在 TLS 联调时顺手加。
5. **不判强度**：openssl 的 `-auth_level 0` 关掉的那部分（短密钥、SHA-1 策略）本层也不判，
   512 位的锚照收。这是**口径**不是漏洞（`csha1` 那行已经写明白名单是算法标识白名单，不是强度），
   但接需求 11 的运行时如果连自签测试服务器，靠的是 pinning 而不是强度。
6. **突变表只覆盖三处判据**（`hub_chain` / `hub_x509` / `hub_rsa`）。`hub_asn1`（严格 DER）与
   `hub_host`（SAN 匹配）各有门禁，但「改坏一条判据看有没有格子红」这个动作**还没对它们做过**
   —— 36.7 的 MU7 教训正是这类动作唯一能发现缺口的地方，下一轮先补这两张表。
7. **`tests/probe_chain.bs` 是本轮的临时取证件**，留在树里会被误读成一份门禁；已删。
   （另：`crypto_host` 门禁里 `hh.selcount` 的 want 仍是生成值 `HN_SELFCOUNT` 的回声而不是字面量，
   与 36.3 第 3 条的口径不一致——下次改那份考卷时一并换成硬编码。）

## 三十七、P2f-3 握手状态机的第一张考卷（`tls_handshake` 门禁）：一台会「挂死」而不是「红」的门禁（2026-09-25 会话）

`L4-domain/crypto/tls_handshake.bs` 重写之后第一次有门禁：`tests/cases/tls_handshake.bs`，
377 条判线、379 行输出，`bshost` 与 `bscc` 差分一致，全树 82 份门禁 `PASS=82 FAIL=0`。
这一轮抓到的东西九成在**出题侧**，唯一一条实现侧的缺陷恰好也是被考卷写错才暴露的。

### 37.1 实现侧唯一一条缺陷：`chainwhy` 那一格有两种语言（【已修复】）

`hs_on_cert` 里 `hub_chain_add` 失败时写了 `v1.chainwhy = rc` —— 塞进去的是**错误码**
（`-87` 一类），而 `hub_hs_chainwhy` 对外的定义是 `CHAIN_WHY_*` 的细分号。同一个槽位两种
含义，调用方按细分读就会读成一个负数；更糟的是它**不会立刻错**：`hs.c-garb-chainwhy`
那一格我只写了「!= NONE」，于是两种含义在那一行上恰好等价，绿灯。

改成：add 失败不填 `chainwhy`（那一步根本不产链判决，返回码自己就是解析码），
`chainwhy` 从始至终只装 `CHAIN_WHY_*`。考卷同时钉住两条来路的形状 ——
坏 DER = `-87 / why=CHAIN / chainwhy=NONE`，空信任库找不到锚 = `-85 / why=CHAIN / chainwhy=ANCHOR`。
「!= NONE」这种断言换成等号，是我这轮给自己加的第一条硬规矩：**半开的断言等于没断**。

### 37.2 跨层期望值必须按被测层的口径写（我把 `-89` 当成了链判决）

`hs.c-noanchor` 我写成期望 `CR_ERR_X509(-89)`。实际是 `CR_ERR_AUTH(-85)`，因为
`hub_chain.bs` 早就把「验证不过」定为 `-85`、把「结构不合法/算法不支持」定为 `-89`，
而 `crypto_chain` 那份门禁（`cnoanchor.rc=-85`）已经绿了一个会话。
我凭「证书的事就该回 X509 码」的直觉出题，红的是考卷。

推论：给一个**已经绿过**的层写上层考卷之前，先把那份旧门禁的期望值抄过来当口径，
不要从协议文档重新推一遍——两条推法会各对一半，然后互相盖住。

### 37.3 三处「格子永远绿不了 / 永远红不了」的自遮蔽

1. **影子 log 提前推进**：半包那一格（一条记录分两次 `feed`）我先把 ServerHello 的消息字节
   记进影子 log，再喂前 9 字节，然后判「哈希没动」。这时 log 已经比状态机多吃了一条消息，
   那一格**注定为 0**，而且错得像实现多折了一次。修法是让 log 的推进跟着「整条消息到齐」走，
   半包时不推进 —— 早一格推进，这一格就判不出「多折一次」。
2. **`setup()` 把 random 钉死之后判「begin 有没有换新熵」**：`pinrand` 写的是固定图案，
   第二次 `setup` 之后两侧必然相同。同理「累积哈希变了没有」也被钉死了 —— random 相同 ⇒
   ClientHello 相同 ⇒ 折叠结果相同。于是拆出 `rebegin()`（只 `hub_hs_begin`，不钉不发），
   那一格改成判两件真事：`begin` 之后 random 与上一次不同；CH 还没折进去时累积哈希
   等于**空输入的 SHA384**。「上一轮哈希漏到这一轮」从此有了判点，而不是靠换 random 间接猜。
3. **到不了的状态硬写期望**：CCS 的长度档（`n != 1` → `-87`）在 `hs_on_ccs` 里排在状态检查
   之后，而进入 `HS_ST_SENT_CKS` 只有走完第二飞行一条路。Stage A 的输入里没有可验证的链，
   到不了那一格 —— 我却写了 `-87`。改成如实的 `-82 / why=CCS`（作废之后的 CCS 仍走状态档），
   并把「值/长度档」登记给 §44 的正向考卷。**拿假绿换行数是我这轮最容易复发的错**，
   所以每一处「本来想判但位置不对」都留在注释里写了归谁。

### 37.4 `seal` 的两条失败臂语义不同，考卷第一次把它们分开

`outcap` 不够 → 直接 `-86`，不 `hs_fail`（那是调用方缓冲区算错，给够容量可以接着用）；
明文超过单条记录上限 → `hs_fail`（状态机作废）。我原先只钉了「序号不许动」，两臂共用一行
断言，于是「容量不足那一臂顺手把会话判死」和「超限那一臂忘了判死」都照过。补成
`hs.s-capst`（状态仍 `SENT_CH`）+ `hs.s-bigst`（状态已 `INIT`）一对，`hs.s-st-nochange`
则改成前后快照比较 —— 前面有一格 `hs_fail` 打过状态，硬编码的常量就成了假期望。

### 37.5 真套接字那一档会把门禁从「红」变成「挂死」（两条本机事实）

`hs.k-*` 在 127.0.0.1 上判「对端消失 / 礼貌收尾 / 连接被重置」三档可分。第一版写完，
**连续运行六次里挂死四次**，每次卡在同一个地方：`accept(3)` 阻塞在 `inet_csk_accept`。
`/proc/<pid>/syscall` 是这轮最值钱的取证手段（`gdb` 对这个 stripped 二进制只能给出栈地址）。

- 根因一：**TIME_WAIT + `hub_bind` 没有 SO_REUSEADDR**（`bootcompiler/**` 不改）。模拟服务端
  每格都先 `close`，四条连接就在本机端口上留下四个 TIME_WAIT；下一次运行 `bind` 直接
  `EADDRINUSE`，`connect` 随之失败，而 `accept` 仍然照 call —— 在一条永不对来的队列上排队。
  端口现在按 `pid × 7919 + 毫秒` 取，落在 20000..31999（Linux 临时端口从 32768 起，不抢自家）。
- 根因二：**`MSG_DONTWAIT` 是 64，不是 4**。4 是 `MSG_DONTROUTE`，名字看着像「不等待」，
  实际照样阻塞；那一格从「把 CH 读干净」变成把整个进程钉死在 `recv` 上。已写成常量
  `TH_DONTWAIT` 并注在原地。
- 于是加了一条通用纪律进考卷：`accept_or(srv, crc)` —— **connect 没成就不许 accept**，
  返回一个负的假 fd 让后面每一格自己红在纸上。这条对所有用真套接字的门禁都成立，
  `tls_record`（18099）与后面 `hub_https` 对拍（#45）都要照做：`tests/run.sh` 里
  `timeout 30` 之后是「非零退出 + stdout 被缓冲在 8KiB 里」，看上去像编译坏了，查不到哪一格红。
- 顺带一条取证手艺：定位「到底停在第几格」用 `stdbuf -oL` 重跑。默认全缓冲时文件永远停在
  8192 字节，看着像卡在 259 行，实际执行点在其后 379 行里的任意一处 —— 我第一版就据此
  误判过一次「卡在 sealcells」。

### 37.6 新增的判线（不属于修复，是这一轮才想到要判的）

- **一条握手消息跨两条记录**（切点 17 字节，不在任何字段边界上）：第一段 `feed` 之后状态
  仍是 `SENT_CH`、影子哈希不变；第二段之后才进 `GOT_SH` 且只折一次。判据 1 的重组腿此前
  只有「半条记录」那一格在判，而半条记录根本到不了重组缓冲。
- **两条消息挤进一条记录**：`hs.h2-*`。这一格的真实判决是「第二条被拿出来处理了，然后按
  顺序判掉」（`-82 / why=ORDER`，因为没有 Certificate 就来了 SHD）。我原本给它写的期望是
  链判决 `-89/ANCHOR`，见 37.2 —— 现在它的注释就是它自己那条判据。
- `hub_sha2_clone` 至今没有门禁格子（`hub_hs_hashof` 依赖它）。这一轮没顺手补，
  因为那要重基线 `crypto_sha2.out`，和 §36.5 一样得单独自报，不混在这次里。

### 37.7 口径变更与新增基线自报（按「禁止改考卷」这条）

- `tests/expected/tls_handshake.out` —— **新增**基线（首次录制），来源 `bshost`，
  与 `bscc` 差分逐字节一致；录制之前该次运行 `失败 0 项`、`th.units ok=1`。
- `L4-domain/crypto/tls_handshake.bs` 的行为改动只有一处（37.1 的 `chainwhy`），
  它只影响 `hs.c-garb-*` 那一族格子，而这一族在本次之前不存在（新门禁），
  所以没有既有基线被动过。
- `hs.k-*` 的端口从常量变成 pid/时间导出量：**输出里没有端口**，判线内容与行数一格不变，
  因此不需要重录基线（六次连跑的输出逐字节相同）。


