#!/usr/bin/env python3
"""生成 GLB 与 .gltf 两份立方体夹具：8 个顶点、36 个 u16 索引、节点 +2 的 x 平移。
.gltf 的 buffer 0 用 base64 data URI（自包含，不需要外部 .bin）。"""
import base64
import json
import struct
import sys

POS = [
    (-1.0, -1.0, -1.0), (1.0, -1.0, -1.0), (1.0, 1.0, -1.0), (-1.0, 1.0, -1.0),
    (-1.0, -1.0, 1.0), (1.0, -1.0, 1.0), (1.0, 1.0, 1.0), (-1.0, 1.0, 1.0),
]
IDX = [
    0, 1, 2, 0, 2, 3,
    5, 4, 7, 5, 7, 6,
    4, 0, 3, 4, 3, 7,
    1, 5, 6, 1, 6, 2,
    3, 2, 6, 3, 6, 7,
    4, 5, 1, 4, 1, 0,
]


def parts():
    pos_bytes = b"".join(struct.pack("<3f", *p) for p in POS)
    idx_bytes = b"".join(struct.pack("<H", i) for i in IDX)
    bin_data = pos_bytes + idx_bytes
    doc = {
        "asset": {"version": "2.0", "generator": "bshubit-fixture"},
        "buffers": [{"byteLength": len(bin_data)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(pos_bytes)},
            {"buffer": 0, "byteOffset": len(pos_bytes), "byteLength": len(idx_bytes)},
        ],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": len(POS), "type": "VEC3"},
            {"bufferView": 1, "componentType": 5123, "count": len(IDX), "type": "SCALAR"},
        ],
        "materials": [{"pbrMetallicRoughness": {"baseColorFactor": [0.0, 1.0, 0.0, 1.0]}}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1, "material": 0}]}],
        "nodes": [{"mesh": 0, "translation": [2.0, 0.0, 0.0]}],
        "scenes": [{"nodes": [0]}],
        "scene": 0,
    }
    return doc, bin_data


def build_glb(doc, bin_data):
    jb = json.dumps(doc, separators=(",", ":")).encode()
    while len(jb) % 4:
        jb += b" "
    bd = bin_data
    while len(bd) % 4:
        bd += b"\0"
    total = 12 + 8 + len(jb) + 8 + len(bd)
    out = struct.pack("<III", 0x46546C67, 2, total)
    out += struct.pack("<II", len(jb), 0x4E4F534A) + jb
    out += struct.pack("<II", len(bd), 0x004E4942) + bd
    return out


def build_gltf(doc, bin_data):
    doc2 = json.loads(json.dumps(doc))
    doc2["buffers"][0]["uri"] = "data:application/octet-stream;base64," + base64.b64encode(bin_data).decode()
    return json.dumps(doc2, separators=(",", ":")).encode()


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else "tests/data/mesh/cube.glb"
    doc, bin_data = parts()
    with open(path, "wb") as f:
        f.write(build_glb(doc, bin_data))
    base = path.rsplit(".", 1)[0]
    with open(base + ".gltf", "wb") as f:
        f.write(build_gltf(doc, bin_data))
    print(path, base + ".gltf")
