#!/usr/bin/env python3
"""生成 ONNX 夹具（用官方 onnx 包，开发期依赖）。

产物:
  tests/data/ai_ml/tiny.onnx          # 3 个 initializer：F32 2×3 / F16[2] / I32[2]
  tests/data/ai_ml/r_onnx_trunc.onnx   # 截断文件，加载器必须拒

用法: PYTHONPATH=<onnx 所在路径> python3 tests/tools/make_onnx_fixture.py
"""

import os
import sys

import numpy as np
import onnx
from onnx import TensorProto, helper

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "tests", "data", "ai_ml")


def main():
    os.makedirs(OUT, exist_ok=True)
    w1 = helper.make_tensor("w1", TensorProto.FLOAT, [2, 3],
                            np.array([[1, 2, 3], [4, 5, 6]], dtype=np.float32))
    # FLOAT16 走 raw_data：整数数组会被 onnx 当**数值**转成 f16，位型就丢了
    w2 = helper.make_tensor("w2", TensorProto.FLOAT16, [2],
                            np.array([0.5, -1.5], dtype=np.float16).tobytes(), raw=True)
    w3 = helper.make_tensor("w3", TensorProto.INT32, [2], np.array([7, -9], dtype=np.int32))
    node = helper.make_node("MatMul", ["x", "w1"], ["y"])
    graph = helper.make_graph(
        [node], "tiny",
        [helper.make_tensor_value_info("x", TensorProto.FLOAT, [1, 2])],
        [helper.make_tensor_value_info("y", TensorProto.FLOAT, [1, 3])],
        [w1, w2, w3])
    model = helper.make_model(graph)
    blob = model.SerializeToString()
    with open(os.path.join(OUT, "tiny.onnx"), "wb") as f:
        f.write(blob)
    with open(os.path.join(OUT, "r_onnx_trunc.onnx"), "wb") as f:
        f.write(blob[:16])
    print("tiny.onnx bytes=%d initializers=3" % len(blob))
    return 0


if __name__ == "__main__":
    sys.exit(main())
