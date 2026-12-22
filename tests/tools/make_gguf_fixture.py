#!/usr/bin/env python3
"""生成自包含的微型 GGUF 夹具（不依赖任何外部模型）。

产物:
  tests/data/ai_ml/tiny.gguf      # 2 个张量 + 6 条元数据（含字符串数组）
  tests/data/ai_ml/r_gguf_magic.gguf  # magic 坏掉，解析器必须拒

用法: python3 tests/tools/make_gguf_fixture.py
"""

import os
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "tests", "data", "ai_ml")

ALIGN = 32
T_U32, T_I32, T_F32, T_BOOL, T_STR, T_ARR = 4, 5, 6, 7, 8, 9
T_F32_TENSOR, T_Q4_0, T_Q8_0 = 0, 2, 8


def s(b):
    return struct.pack("<Q", len(b)) + b


def kv_u32(key, v):
    return s(key) + struct.pack("<II", T_U32, v)


def kv_f32(key, v):
    return s(key) + struct.pack("<If", T_F32, v)


def kv_bool(key, v):
    return s(key) + struct.pack("<IB", T_BOOL, 1 if v else 0)


def kv_str(key, v):
    return s(key) + struct.pack("<I", T_STR) + s(v)


def kv_arr_str(key, items):
    out = s(key) + struct.pack("<IIQ", T_ARR, T_STR, len(items))
    for it in items:
        out += s(it)
    return out


def kv_arr_i32(key, items):
    out = s(key) + struct.pack("<IIQ", T_ARR, T_I32, len(items))
    for it in items:
        out += struct.pack("<i", it)
    return out


def tensor_info(name, dims, typ, off):
    out = s(name) + struct.pack("<I", len(dims))
    for d in dims:
        out += struct.pack("<Q", d)
    return out + struct.pack("<IQ", typ, off)


def build(magic):
    kvs = [
        kv_u32(b"general.alignment", ALIGN),
        kv_str(b"general.architecture", b"qwen2"),
        kv_u32(b"qwen2.block_count", 1),
        kv_arr_str(b"tokenizer.ggml.tokens", [b"a", b"b", b"c", b"ab", b"bc", b"abc", b"\xc4\xa0", b"\xc3\x83\xc2\xa9", b"xyz"]),
        kv_arr_str(b"tokenizer.ggml.merges", [b"a b", b"b c", b"ab c", b"\xc3\x83 \xc2\xa9"]),
        # "xyz"（下标 8）是 CONTROL token：普通编码失败，parse_special 时整体命中。
        kv_arr_i32(b"tokenizer.ggml.token_type", [1, 1, 1, 1, 1, 1, 1, 1, 3]),
        kv_bool(b"test.some_bool", True),
        kv_f32(b"test.some_f32", 0.5),
    ]
    f32_vals = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0]
    f32_off = 0
    q8_off = 24  # 6 * 4
    f16_off = q8_off + 34
    q4_off = f16_off + 8
    infos = [
        tensor_info(b"test.f32", [3, 2], T_F32_TENSOR, f32_off),
        tensor_info(b"test.q8", [32], T_Q8_0, q8_off),
        tensor_info(b"test.f16", [4], 1, f16_off),
        tensor_info(b"test.q4", [32], T_Q4_0, q4_off),
    ]
    head = magic + struct.pack("<IQQ", 3, len(infos), len(kvs)) + b"".join(kvs) + b"".join(infos)
    pad = (ALIGN - len(head) % ALIGN) % ALIGN
    head += b"\0" * pad
    data = struct.pack("<6f", *f32_vals)
    data += struct.pack("<e", 0.5) + struct.pack("<32b", *range(-16, 16))
    data += struct.pack("<4e", 1.0, -2.5, 0.5, 3.0)
    # Q4_0 一块：scale=0.25，低半 nibble j、高半 nibble 15-j ⇒ 值 (j-8)*.25 与 (7-j)*.25
    data += struct.pack("<e", 0.25) + bytes(((j & 15) | (((15 - j) & 15) << 4)) for j in range(16))
    return head + data, len(head)


def main():
    os.makedirs(OUT, exist_ok=True)
    blob, data_off = build(b"GGUF")
    with open(os.path.join(OUT, "tiny.gguf"), "wb") as f:
        f.write(blob)
    bad, _ = build(b"GGUX")
    with open(os.path.join(OUT, "r_gguf_magic.gguf"), "wb") as f:
        f.write(bad)
    print("tiny.gguf bytes=%d data_offset=%d" % (len(blob), data_off))
    print("r_gguf_magic.gguf bytes=%d" % len(bad))
    return 0


if __name__ == "__main__":
    sys.exit(main())
