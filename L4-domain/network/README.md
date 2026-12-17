# L4-domain/network 网络模块说明

> 本文档介绍 ByteStream 项目中 L4-domain/network 层所有网络协议模块的功能、真实环境测试方法、使用场景及注意事项。
>
> 最后更新：2026-09-17

---

## 模块总览

| 模块 | 协议 | 功能说明 |
|------|------|----------|
| `hub_dns.bs` | DNS | 域名解析（A/AAAA/CNAME/MX/TXT） |
| `hub_tcp_socket.bs` | TCP | TCP 连接管理（超时/收发） |
| `hub_http.bs` | HTTP/1.1 | HTTP 请求/响应语义 |
| `hub_http2.bs` | HTTP/2 | HTTP/2 帧/流管理 |
| `hub_hpack.bs` | HPACK | HTTP/2 头压缩 |
| `hub_ssh.bs` | SSH | SSH 远程运维 |
| `hub_ssh_crypto.bs` | SSH 加密 | X25519/AES-GCM |
| `hub_ssh_proto.bs` | SSH 协议 | SSH 握手/包加密 |
| `hub_mqtt.bs` | MQTT | MQTT 客户端 |
| `hub_smtp.bs` | SMTP | 邮件发送（TLS 感知） |
| `hub_pop3.bs` | POP3 | 收信/列表/删除 |
| `hub_imap.bs` | IMAP | 登录/选文件夹/搜信 |
| `hub_ftp.bs` | FTP | 登录/上传/下载 |
| `hub_web_socket.bs` | WebSocket | 握手/帧收发 |
| `hub_sse.bs` | SSE | 事件流解析 |
| `hub_jsonrpc.bs` | JSON-RPC | JSON-RPC 2.0 |
| `hub_notify.bs` | 通知 | 企微/QQ/微信推送 |
| `hub_url.bs` | URL | URL 解析/构建 |
| `hub_scraper.bs` | 网页抓取 | HTML 标签树提取（链接/标题/元信息/图片/标签计数） |
| `net_common.bs` | 公共层 | TCP/行协议公共逻辑 |

---

## 真实环境测试方法

所有协议模块均提供了真实的网络环境测试用例（位于项目测试目录下）：

| 协议 | 测试文件 | 测试目标 | 验证要点 |
|------|----------|----------|----------|
| DNS | net_dns_realtime.bs | 8.8.8.8:53 | 域名解析获得正确 IP |
| TCP | net_tcp_http_realtime.bs | example.com:80 | 连接/收发/状态管理 |
| HTTP | net_tcp_http_realtime.bs | example.com | 200 响应/头部解析 |
| HTTP2/HPACK | net_http2_realtime.bs | 本地验证 | 头压缩编解码/静态表 |
| SSH | net_ssh_realtime.bs | 本地 sshd:22 | 版本协商 |
| MQTT | net_mqtt_realtime.bs | broker.emqx.io:1883（离线回显：`tests/tools/mqtt_echo_broker.py`） | 连接/发布/订阅 |
| SMTP | net_smtp_realtime.bs | 本地 SMTP | EHLO/QUIT |
| POP3 | net_pop3_realtime.bs | pop.163.com:110 | 登录/NOOP/STAT/QUIT |
| IMAP | net_imap_realtime.bs | imap.163.com:143 | LOGIN/NOOP/LOGOUT |
| FTP | net_ftp_realtime.bs | ftp.gnu.org:21 | 匿名登录/命令交互 |
| WebSocket | net_ws_realtime.bs | 本地 ws:9001（`tests/tools/ws_echo_server.py 9001`） | 握手/帧收发 |
| SSE | net_sse_realtime.bs | 本地 SSE:9002 | 事件解析 |
| TLS | net_tls_realtime.bs | 本地 OpenSSL:8443 | 加密握手 |

**运行方法**：
```bash
cd /root/bshubit
./bin/bscc tests/cases/<测试文件> --run --quiet
```

---

## 使用场景与注意事项

### DNS (hub_dns.bs)
- **场景**：域名解析、IP 查询、网络工具
- **注意**：UDP 必须先 connect；必须使用网络字节序（hub_htons）

### TCP (hub_tcp_socket.bs)
- **场景**：通用 TCP 通信基础层
- **注意**：socket 必须用 AF_INET(2)；connect 需正确构造 sockaddr_in

### HTTP/1.1 (hub_http.bs)
- **场景**：REST API、网页抓取、Web 服务
- **注意**：host 不为空；响应解析需完整读取

### HTTP/2 (hub_http2.bs) / HPACK (hub_hpack.bs)
- **场景**：HTTP/2 客户端、头压缩优化
- **注意**：需要 ALPN h2 支持的服务端

### SSH (hub_ssh.bs)
- **场景**：远程运维、自动部署、批量管理
- **注意**：依赖 OpenSSH 客户端；使用 ControlMaster 复用连接

### MQTT (hub_mqtt.bs)
- **场景**：IoT 消息、数据采集、即时推送
- **注意**：qos=0 时无确认；需指定 broker 地址

### SMTP (hub_smtp.bs)
- **场景**：邮件通知、报表推送
- **注意**：163 等邮箱需客户端授权码而非登录密码；支持 STARTTLS

### POP3 (hub_pop3.bs) / IMAP (hub_imap.bs)
- **场景**：邮件收发、邮箱管理
- **注意**：需账号授权码；IMAP 响应前可能有未标记行需跳过

### FTP (hub_ftp.bs)
- **场景**：文件传输、软件发行
- **注意**：QUIT 需登录成功后方可执行

### WebSocket (hub_web_socket.bs)
- **场景**：实时双向通信、聊天、推送
- **注意**：遵循 RFC 6455；客户端帧需掩码

### SSE (hub_sse.bs)
- **场景**：服务端事件推送、实时通知
- **注意**：空行（\n\n）为事件边界，末尾换行需正确处理

### 网页抓取 (hub_scraper.bs)
- **场景**：网页内容提取、链接收集、元信息分析
- **注意**：纯算法实现（HTML 标签树提取），不含网络请求，需配合 TCP/HTTP 模块获取页面

### TLS (hub_tls_session.bs / tls_session_ops.bs，位于 L4-domain/crypto/)
- **场景**：加密通信、安全连接
- **注意**：连接需正确构造 sockaddr_in；证书验证需额外配置

---

## 关键修复记录

本项目修复了多项网络模块关键缺陷，完整清单见根目录 `bug.md`。重点包括：

1. UDP DNS 通信按序错误（connect 缺失、字节序、包格式）
2. TCP / TLS / WebSocket 连接逻辑协议族错误和地址构造错误
3. 各协议模块函数名引用错误、缺失导入、缺失函数定义
4. IMAP NOOP 对数行响应的处理
5. SSE 事件解析对末尾换行的处理

---

## 相关测试用例

- 逻辑测试：`tests/cases/net_l4_comprehensive.bs`、`net_l4_ssh_hpack.bs`
- 真实网络测试：`net_dns/tcp/http/ssh/mqtt/smtp/pop3/imap/ftp/ws/sse/tls/http2_realtime.bs`
- 离线管道门禁：`net_ws_pipe.bs`、`net_mqtt_pipe.bs`（分别配 `ws_echo_server.py`、`mqtt_echo_broker.py`，无需外网）
