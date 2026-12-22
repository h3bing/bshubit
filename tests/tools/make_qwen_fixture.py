#!/usr/bin/env python3
"""生成自包含的微型 Qwen2 GGUF 夹具（带独立参考 logits）。

产物: tests/data/ai_ml/tiny_qwen.gguf
  - 2 层 Qwen2：hidden=8, ffn=16, heads=2 / kv=1, head_dim=4, rope_base=10000；
    词表 259 = 256 个字节 token + 3 个 ChatML 控制 token（任意文本可编码/解码）
  - 全部 F32 张量（QKV 带偏置），带 output.weight（非 tied）
  - 元数据齐全（qwen2.* 结构参数 + tokenizer 词表），所以 qwen_cfg_from_gguf
    和 qwen_forward 都能只靠这个文件跑
  - 额外一个 ref.logits 张量 [3,16]：由 tests/llm_eval/gguf_ref.py（独立 numpy
    实现）在 token [3,5,11]（pos 0,1,2，带 KV cache）上算出的 logits，
    供 BS 侧逐值对表。参考值与模型同文件，测试不需要外部模型。

用法: python3 tests/tools/make_qwen_fixture.py
"""

import os
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "tests", "llm_eval"))
import gguf_ref  # noqa: E402

OUT = os.path.join(ROOT, "tests", "data", "ai_ml")
ALIGN = 32
T_U32, T_I32, T_F32, T_STR, T_ARR = 4, 5, 6, 8, 9
T_F32_TENSOR = 0

H, FFN, NH, NKV, NL = 8, 16, 2, 1, 2
HD = H // NH
KD = NKV * HD
EPS = 1e-6
ROPE_BASE = 10000.0


def _bytes_to_unicode():
    bs = list(range(ord("!"), ord("~") + 1)) + list(range(ord("¡"), ord("¬") + 1)) + \
         list(range(ord("®"), ord("ÿ") + 1))
    cs = bs[:]
    n = 0
    for b in range(256):
        if b not in bs:
            bs.append(b)
            cs.append(256 + n)
            n += 1
    return dict(zip(bs, [chr(c) for c in cs]))


# 词表 = 256 个字节 token + 3 个 ChatML 控制 token：任意文本都能编码/解码。
SPECIALS = ["<|im_start|>", "<|im_end|>", "<|endoftext|>"]
TOKENS = [_bytes_to_unicode()[b] for b in range(256)] + SPECIALS
TOKEN_TYPES = [1] * 256 + [3, 3, 3]
# 与内置 ChatML 等价的一段模板：给 Jinja 引擎一个真消费者
TEMPLATE = (b"<|im_start|>system\n{{ messages[0].content }}<|im_end|>\n"
            b"<|im_start|>user\n{{ messages[1].content }}<|im_end|>\n"
            b"<|im_start|>assistant\n")
VOCAB = len(TOKENS)
PROMPT = [3, 5, 11]


def rnd(seed, n, lo, hi):
    """确定性 LCG：同一 seed 永远给同一串数。"""
    x = (seed * 2654435761 + 12345) & 0x7FFFFFFF
    out = []
    for _ in range(n):
        x = (x * 1103515245 + 12345) & 0x7FFFFFFF
        out.append(lo + (hi - lo) * ((x >> 8) / float(1 << 23)))
    return np.array(out, dtype=np.float32)


def make_tensors():
    """[(名字, ndarray)]，形状按 (rows, cols) 的常规语义写，落盘时反转成 ne[]。"""
    ts = []
    seed = 1

    def add(name, shape, lo, hi):
        nonlocal seed
        n = int(np.prod(shape))
        ts.append((name, rnd(seed, n, lo, hi).reshape(shape)))
        seed += 1

    add("token_embd.weight", (VOCAB, H), -0.5, 0.5)
    add("output_norm.weight", (H,), 0.9, 1.1)
    add("output.weight", (VOCAB, H), -0.5, 0.5)
    for L in range(NL):
        p = "blk.%d." % L
        add(p + "attn_norm.weight", (H,), 0.9, 1.1)
        add(p + "attn_q.weight", (H, H), -0.5, 0.5)
        add(p + "attn_k.weight", (KD, H), -0.5, 0.5)
        add(p + "attn_v.weight", (KD, H), -0.5, 0.5)
        add(p + "attn_q.bias", (H,), -0.1, 0.1)
        add(p + "attn_k.bias", (KD,), -0.1, 0.1)
        add(p + "attn_v.bias", (KD,), -0.1, 0.1)
        add(p + "attn_output.weight", (H, H), -0.5, 0.5)
        add(p + "ffn_norm.weight", (H,), 0.9, 1.1)
        add(p + "ffn_gate.weight", (FFN, H), -0.5, 0.5)
        add(p + "ffn_up.weight", (FFN, H), -0.5, 0.5)
        add(p + "ffn_down.weight", (H, FFN), -0.5, 0.5)
    return ts


def s(b):
    return struct.pack("<Q", len(b)) + b


def kv_u32(key, v):
    return s(key) + struct.pack("<II", T_U32, v)


def kv_f32(key, v):
    return s(key) + struct.pack("<If", T_F32, v)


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


def build(tensors):
    kvs = [
        kv_u32(b"general.alignment", ALIGN),
        kv_str(b"general.architecture", b"qwen2"),
        kv_u32(b"qwen2.block_count", NL),
        kv_u32(b"qwen2.embedding_length", H),
        kv_u32(b"qwen2.feed_forward_length", FFN),
        kv_u32(b"qwen2.attention.head_count", NH),
        kv_u32(b"qwen2.attention.head_count_kv", NKV),
        kv_f32(b"qwen2.attention.layer_norm_rms_epsilon", EPS),
        kv_f32(b"qwen2.rope.freq_base", ROPE_BASE),
        kv_u32(b"qwen2.vocab_size", VOCAB),
        kv_arr_str(b"tokenizer.ggml.tokens", [t.encode() for t in TOKENS]),
        kv_arr_i32(b"tokenizer.ggml.token_type", TOKEN_TYPES),
        kv_str(b"tokenizer.chat_template", TEMPLATE),
    ]
    infos = []
    blobs = []
    off = 0
    for name, arr in tensors:
        raw = np.ascontiguousarray(arr, dtype="<f4").tobytes()
        infos.append(tensor_info(name.encode(), list(reversed(arr.shape)), T_F32_TENSOR, off))
        pad = (-len(raw)) % ALIGN
        blobs.append(raw + b"\0" * pad)
        off += len(raw) + pad
    head = b"GGUF" + struct.pack("<IQQ", 3, len(infos), len(kvs)) + b"".join(kvs) + b"".join(infos)
    head += b"\0" * ((ALIGN - len(head) % ALIGN) % ALIGN)
    return head + b"".join(blobs), len(head)


def main():
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "tiny_qwen.gguf")
    tensors = make_tensors()
    blob, data_off = build(tensors)
    with open(path, "wb") as f:
        f.write(blob)
    # 独立参考：gguf_ref 的 numpy 前向（不是 BS 实现）
    q = gguf_ref.Qwen(path)
    cache = [([], []) for _ in range(q.n_layer)]
    ref = []
    for pos, tok in enumerate(PROMPT):
        ref.append(q.forward(tok, pos, cache))
    del q
    ref = np.stack(ref).astype(np.float32)
    blob, data_off = build(tensors + [("ref.logits", ref)])
    with open(path, "wb") as f:
        f.write(blob)
    print("tiny_qwen.gguf bytes=%d data_offset=%d tensors=%d"
          % (len(blob), data_off, len(tensors) + 1))
    for pos in range(len(PROMPT)):
        print("ref[%d] tok=%d argmax=%d logits=%s"
              % (pos, PROMPT[pos], int(np.argmax(ref[pos])),
                 " ".join("%.4f" % v for v in ref[pos])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
