#!/usr/bin/env python3
# ================================================================
# @title: gzip_ref — gzip 容器的独立外部裁判
# @layer: tests
# @category: test
# @description:
#   gzip_roundtrip 的 A 档：把本仓 BS gzip 编码器的产物写成 .gz，
#   交给 **Python stdlib gzip**（与本仓实现无关的独立实现）解开，
#   调用方逐字节比对原始数据。
#   2026-12-29：此前 unix 分支调系统 `gzip -dc`、Windows 分支调 python3；
#   统一到本脚本后，测试不再依赖系统 gzip 二进制，同时保留"外部实现"的独立性。
# @usage: python3 tests/tools/gzip_ref.py <in.gz> <out>
# @complexity: small
# ================================================================
import gzip
import sys

if len(sys.argv) != 3:
    print("usage: gzip_ref.py <in.gz> <out>", file=sys.stderr)
    sys.exit(2)

with open(sys.argv[1], "rb") as f:
    data = gzip.decompress(f.read())
with open(sys.argv[2], "wb") as f:
    f.write(data)
sys.exit(0)
