#!/usr/bin/env python3
# ================================================================
# @title: http_post — 本地 HTTP 端点的 POST 客户端
# @layer: tests
# @category: test
# @description:
#   替代 ml_serve_live.sh 里的 `curl -X POST -d '<json>'`：把 body 发到 url，
#   stdout 原样打印响应体。用 Python stdlib urllib，消除对系统 curl 的依赖。
# @usage: python3 tests/tools/http_post.py <url> <body>
# @complexity: small
# ================================================================
import sys
import urllib.request

if len(sys.argv) != 3:
    print("usage: http_post.py <url> <body>", file=sys.stderr)
    sys.exit(2)

req = urllib.request.Request(
    sys.argv[1],
    data=sys.argv[2].encode(),
    headers={"Content-Type": "application/json"},
    method="POST",
)
try:
    with urllib.request.urlopen(req, timeout=60) as r:
        sys.stdout.write(r.read().decode())
except Exception as e:
    print(f"http_post: {e}", file=sys.stderr)
    sys.exit(1)
