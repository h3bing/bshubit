#!/usr/bin/env python3
# ================================================================
# @title: http_ready — 本地 HTTP 端点的就绪探测
# @layer: tests
# @category: test
# @description:
#   替代测试脚本里的 `curl -s -m 1 -o /dev/null <url>`：TCP 连得上即 0，
#   连接失败/超时即 1。只用于「等服务起来」，不参与任何判据。
#   2026-12-29：消除测试对系统 curl 的依赖（Python 已是测试必需）。
#   ★用**裸 TCP 连接**而不是 urllib 发 GET：mock 常是单线程 HTTPServer，
#     一次未关闭的 GET 会把 handler 卡在 keep-alive 上，随后真请求全部排队；
#     裸连接探测不发请求、不占 handler，探测完立即 close。
# @usage: python3 tests/tools/http_ready.py <url>
# @complexity: small
# ================================================================
import socket
import sys
from urllib.parse import urlparse

if len(sys.argv) != 2:
    print("usage: http_ready.py <url>", file=sys.stderr)
    sys.exit(2)

u = urlparse(sys.argv[1])
if not u.hostname:
    print(f"http_ready: 无法解析 URL: {sys.argv[1]}", file=sys.stderr)
    sys.exit(2)
port = u.port or (443 if u.scheme == "https" else 80)

try:
    s = socket.create_connection((u.hostname, port), timeout=1)
    s.close()
except Exception:
    sys.exit(1)
sys.exit(0)
