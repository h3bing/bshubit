#!/usr/bin/env python3
"""生成 safetensors 夹具（HF 权重格式，不依赖 safetensors 包）。

产物:
  tests/data/ai_ml/tiny.safetensors          # F32/F16/BF16/U8 四种值 + __metadata__
  tests/data/ai_ml/r_safetensors_trunc.gguf  # 截断文件，加载器必须拒

用法: python3 tests/tools/make_safetensors_fixture.py
"""

import json
import os
import struct
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "tests", "data", "ai_ml")


def main():
    os.makedirs(OUT, exist_ok=True)
    tensors = {}
    data = b""

    def add(name, raw, shape, dtype):
        nonlocal data
        off0 = len(data)
        data += raw
        tensors[name] = {"dtype": dtype, "shape": shape, "data_offsets": [off0, len(data)]}

    add("w.f32", np.array([[1, 2], [3, 4], [5, 6]], dtype="<f4").tobytes(), [3, 2], "F32")
    add("w.f16", np.array([0.5, -1.5], dtype="<f2").tobytes(), [2], "F16")
    bf = (np.array([2.0, -0.25], dtype="<f4").view("<u4") >> np.uint32(16)).astype("<u2")
    add("w.bf16", bf.tobytes(), [2], "BF16")
    add("w.u8", np.array([7, 200], dtype=np.uint8).tobytes(), [2], "U8")

    header = {"__metadata__": {"format": "pt"}}
    header.update(tensors)
    hb = json.dumps(header, separators=(",", ":")).encode()
    hb += b" " * ((8 - len(hb) % 8) % 8)   # 规范：头按 8 字节对齐（空格填充）
    blob = struct.pack("<Q", len(hb)) + hb + data
    with open(os.path.join(OUT, "tiny.safetensors"), "wb") as f:
        f.write(blob)
    with open(os.path.join(OUT, "r_safetensors_trunc.safetensors"), "wb") as f:
        f.write(blob[:12])
    print("tiny.safetensors bytes=%d tensors=%d" % (len(blob), len(tensors)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
