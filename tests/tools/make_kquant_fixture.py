#!/usr/bin/env python3
"""生成 K-quant / 传统量化反量化夹具（Q2_K / Q3_K / Q4_K / Q5_K / Q6_K / Q4_1 / Q5_0 / Q5_1）。

产物: tests/data/ai_ml/tiny_kquant.gguf
  - 每个类型一个 512 元素的量化张量（多块随机量化字节；
    块里的 f16 scale 字段被改写成固定的小值，避免随机字节造出 inf/nan）
  - 每个类型配一个 F32 参考张量 ref.*：由 **gguf 官方 Python 包**
    （llama.cpp 的 gguf-py，`gguf.quants.dequantize`）反量化得到。
    它是本仓之外的独立实现，BS 侧读数与它逐值对表。

这个生成器需要 `gguf` 包（开发期依赖）；夹具本身入库，门禁不依赖它。
用法: PYTHONPATH=<gguf 包路径> python3 tests/tools/make_kquant_fixture.py
"""

import os
import struct
import sys

import numpy as np

from gguf import GGMLQuantizationType
from gguf.quants import dequantize

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, "tests", "data", "ai_ml")

ALIGN = 32
T_U32 = 4
T_F32_TENSOR = 0
Q4_1, Q5_0, Q5_1, Q2_K, Q3_K, Q4_K, Q5_K, Q6_K = 3, 6, 7, 10, 11, 12, 13, 14
QT = GGMLQuantizationType
QTYPES = [
    (Q2_K, QT.Q2_K, 84, "k.q2", "ref.q2"),
    (Q3_K, QT.Q3_K, 110, "k.q3", "ref.q3"),
    (Q4_K, QT.Q4_K, 144, "k.q4", "ref.q4"),
    (Q5_K, QT.Q5_K, 176, "k.q5", "ref.q5"),
    (Q6_K, QT.Q6_K, 210, "k.q6", "ref.q6"),
    (Q4_1, QT.Q4_1, 20, "k.q41", "ref.q41"),
    (Q5_0, QT.Q5_0, 22, "k.q50", "ref.q50"),
    (Q5_1, QT.Q5_1, 24, "k.q51", "ref.q51"),
]
NELEM = 512   # 多块，覆盖块间循环


def s(b):
    return struct.pack("<Q", len(b)) + b


def kv_u32(key, v):
    return s(key) + struct.pack("<II", T_U32, v)


def tensor_info(name, dims, typ, off):
    out = s(name) + struct.pack("<I", len(dims))
    for d in dims:
        out += struct.pack("<Q", d)
    return out + struct.pack("<IQ", typ, off)


def f16_bytes(v):
    return np.array([v], dtype=np.float16).view(np.uint8).tobytes()


def make_blocks(ts, seed):
    rng = np.random.default_rng(seed)
    blocks = rng.integers(0, 256, size=(NELEM // (256 if ts >= 84 else 32), ts), dtype=np.uint8)
    h = np.frombuffer(f16_bytes(0.02), dtype=np.uint8)
    hm = np.frombuffer(f16_bytes(0.01), dtype=np.uint8)
    if ts == 210:        # Q6_K：d 在块尾
        blocks[:, 208:210] = h
    elif ts == 84:       # Q2_K：d / dmin 在块尾
        blocks[:, 80:82] = h
        blocks[:, 82:84] = hm
    elif ts == 110:      # Q3_K：d 在块尾
        blocks[:, 108:110] = h
    elif ts in (20, 24):  # Q4_1 / Q5_1：d、m 在块头
        blocks[:, 0:2] = h
        blocks[:, 2:4] = hm
    elif ts == 22:       # Q5_0：d 在块头
        blocks[:, 0:2] = h
    else:                # Q4_K / Q5_K：d、dmin 在块头
        blocks[:, 0:2] = h
        blocks[:, 2:4] = hm
    return blocks


def build():
    kvs = [kv_u32(b"general.alignment", ALIGN)]
    tensors = []
    for i, (qty, pyty, ts, qname, rname) in enumerate(QTYPES):
        blocks = make_blocks(ts, 7 + i)
        ref = dequantize(blocks, pyty).reshape(NELEM).astype(np.float32)
        tensors.append((qname, blocks.tobytes()))
        tensors.append((rname, ref.tobytes()))
    infos = []
    blobs = []
    off = 0
    for name, raw in tensors:
        typ = T_F32_TENSOR
        ts = 4
        for qty, _, qts, qname, _ in QTYPES:
            if name == qname:
                typ = qty
                ts = qts
        infos.append(tensor_info(name.encode(), [NELEM], typ, off))
        pad = (-len(raw)) % ALIGN
        blobs.append(raw + b"\0" * pad)
        off += len(raw) + pad
    head = b"GGUF" + struct.pack("<IQQ", 3, len(infos), len(kvs)) + b"".join(kvs) + b"".join(infos)
    head += b"\0" * ((ALIGN - len(head) % ALIGN) % ALIGN)
    return head + b"".join(blobs), len(head)


def main():
    os.makedirs(OUT, exist_ok=True)
    blob, data_off = build()
    path = os.path.join(OUT, "tiny_kquant.gguf")
    with open(path, "wb") as f:
        f.write(blob)
    print("tiny_kquant.gguf bytes=%d data_offset=%d tensors=%d" % (len(blob), data_off, 2 * len(QTYPES)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
