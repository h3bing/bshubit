#!/usr/bin/env python3
"""独立参考推理器：GGUF → BPE → Qwen2 前向 → 贪心生成（纯 numpy）。

用途（VER-06「独立裁判」思路）：
  · 本机跑通一个真实小模型的推理，得到可复现的真值输出；
  · 将来 BS 侧实现（hub_gguf + transformer）以它的 token/logits 为对照。

用法:
  python3 tests/llm_eval/gguf_ref.py <model.gguf> "prompt" [--tokens N]

★ 它**不是**产品路径：不走 BS/hub，只做外部参照。依赖 numpy（评测侧）。
★ 内存策略：权重按层现反量化、用完即弃；词嵌入按需取行，logits 分块算。
   这是为了在 3.4 GB 内存的机器上也能跑 0.5B。
"""

import argparse
import re
import sys

import numpy as np

# ---------------- GGUF ----------------

GGML_F32, GGML_F16, GGML_Q4_0, GGML_Q8_0 = 0, 1, 2, 8
GGML_NAMES = {0: "F32", 1: "F16", 2: "Q4_0", 8: "Q8_0"}

T_U8, T_I8, T_U16, T_I16, T_U32, T_I32, T_F32, T_BOOL, T_STR, T_ARR, T_U64, T_I64, T_F64 = range(13)
SCALAR = {T_U8: ("<u1", 1), T_I8: ("<i1", 1), T_U16: ("<u2", 2), T_I16: ("<i2", 2),
          T_U32: ("<u4", 4), T_I32: ("<i4", 4), T_F32: ("<f4", 4), T_BOOL: ("<u1", 1),
          T_U64: ("<u8", 8), T_I64: ("<i8", 8), T_F64: ("<f8", 8)}


class Reader:
    def __init__(self, buf, off=0):
        self.b = buf
        self.o = off

    def take(self, n):
        v = self.b[self.o:self.o + n]
        self.o += n
        return v

    def u32(self):
        return int(np.frombuffer(self.take(4), dtype="<u4")[0])

    def u64(self):
        return int(np.frombuffer(self.take(8), dtype="<u8")[0])

    def string(self):
        return bytes(self.take(self.u64())).decode("utf-8", "replace")

    def value(self, t):
        if t == T_STR:
            return self.string()
        if t == T_ARR:
            et = self.u32()
            n = self.u64()
            return [self.value(et) for _ in range(n)]
        fmt, sz = SCALAR[t]
        return np.frombuffer(self.take(sz), dtype=fmt)[0].item()


def parse_gguf(path):
    buf = np.memmap(path, dtype=np.uint8, mode="r")
    r = Reader(buf)
    magic = bytes(r.take(4))
    if magic != b"GGUF":
        raise SystemExit("不是 GGUF: magic=%r" % magic)
    ver = r.u32()
    nt = r.u64()
    nkv = r.u64()
    meta = {}
    for _ in range(nkv):
        k = r.string()
        t = r.u32()
        meta[k] = r.value(t)
    align = int(meta.get("general.alignment", 32))
    tensors = {}
    for _ in range(nt):
        name = r.string()
        nd = r.u32()
        dims = [r.u64() for _ in range(nd)]
        typ = r.u32()
        off = r.u64()
        tensors[name] = {"shape": tuple(reversed(dims)), "type": typ, "off": off}
    data0 = (r.o + align - 1) // align * align
    return buf, meta, tensors, data0, ver


def raw_tensor(buf, tensors, data0, name):
    t = tensors[name]
    shape = t["shape"]
    n = int(np.prod(shape))
    if t["type"] == GGML_F32:
        nb = 4 * n
    elif t["type"] == GGML_F16:
        nb = 2 * n
    elif t["type"] == GGML_Q8_0:
        nb = n // 32 * 34
    elif t["type"] == GGML_Q4_0:
        nb = n // 32 * 18
    else:
        raise SystemExit("未支持的类型 %s（%s）" % (t["type"], name))
    return buf[data0 + t["off"]: data0 + t["off"] + nb]


def dequant(buf, tensors, data0, name):
    t = tensors[name]
    shape = t["shape"]
    raw = raw_tensor(buf, tensors, data0, name)
    n = int(np.prod(shape))
    if t["type"] == GGML_F32:
        return np.frombuffer(raw, dtype="<f4").reshape(shape).astype(np.float32)
    if t["type"] == GGML_F16:
        return np.frombuffer(raw, dtype="<f2").reshape(shape).astype(np.float32)
    if t["type"] == GGML_Q8_0:
        rows = n // shape[-1]
        b = np.asarray(raw).reshape(rows, shape[-1] // 32, 34)
        d = b[..., :2].copy().view("<f2").astype(np.float32)
        q = b[..., 2:].copy().view(np.int8).astype(np.float32)
        return (d * q).reshape(shape)
    raise SystemExit("未支持的类型 %s（%s）" % (t["type"], name))


def q8_rows(buf, tensors, data0, name, ids):
    """词嵌入按行取：只反量化需要的行。"""
    t = tensors[name]
    shape = t["shape"]
    assert t["type"] == GGML_Q8_0, "row lookup 只支持 Q8_0"
    rows, cols = shape
    nb = cols // 32
    base = data0 + t["off"]
    stride = nb * 34
    out = np.zeros((len(ids), cols), dtype=np.float32)
    for j, i in enumerate(ids):
        b = np.asarray(buf[base + i * stride: base + (i + 1) * stride]).reshape(nb, 34)
        d = b[:, :2].copy().view("<f2").astype(np.float32)
        q = b[:, 2:].copy().view(np.int8).astype(np.float32)
        out[j] = (d * q).reshape(-1)
    return out


def rows(buf, tensors, data0, name, ids):
    """按行取张量的通用版：Q8_0 走按需反量化，其余类型整体反量化后取行。"""
    if tensors[name]["type"] == GGML_Q8_0:
        return q8_rows(buf, tensors, data0, name, ids)
    return dequant(buf, tensors, data0, name)[ids]


# ---------------- BPE ----------------

def bytes_to_unicode():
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


class BPE:
    def __init__(self, meta):
        self.tokens = meta["tokenizer.ggml.tokens"]
        self.vocab = {}
        for i, t in enumerate(self.tokens):
            if t not in self.vocab:
                self.vocab[t] = i
        merges = meta.get("tokenizer.ggml.merges", [])
        self.rank = {}
        for i, m in enumerate(merges):
            a, b = m.split(" ")
            self.rank[(a, b)] = i
        self.b2u = bytes_to_unicode()
        self.u2b = {v: k for k, v in self.b2u.items()}
        self.special = meta.get("tokenizer.ggml.eos_token_id", -1)

    def _bpe(self, word):
        parts = list(word)
        while len(parts) > 1:
            best, bi = None, -1
            for i in range(len(parts) - 1):
                r = self.rank.get((parts[i], parts[i + 1]))
                if r is not None and (best is None or r < best):
                    best, bi = r, i
            if best is None:
                break
            parts[bi:bi + 2] = [parts[bi] + parts[bi + 1]]
        return parts

    def encode(self, text):
        ids = []
        for piece in re.findall(r" ?[A-Za-z]+| ?[0-9]+| ?[^\sA-Za-z0-9]+|\s+", text):
            w = "".join(self.b2u[b] for b in piece.encode("utf-8"))
            for p in self._bpe(w):
                ids.append(self.vocab.get(p, 0))
        return ids

    def decode(self, ids):
        s = "".join(self.tokens[i] for i in ids)
        raw = bytearray()
        for ch in s:
            raw.extend(self.u2b.get(ch, ord(ch)).to_bytes(1, "little") if ch in self.u2b
                       else ch.encode("utf-8"))
        return raw.decode("utf-8", "replace")


# ---------------- Qwen2 前向 ----------------

class Qwen:
    def __init__(self, path):
        self.buf, self.meta, self.tensors, self.data0, self.ver = parse_gguf(path)
        m = self.meta
        self.n_layer = int(m["qwen2.block_count"])
        self.hidden = int(m["qwen2.embedding_length"])
        self.ffn = int(m["qwen2.feed_forward_length"])
        self.n_head = int(m["qwen2.attention.head_count"])
        self.n_kv = int(m["qwen2.attention.head_count_kv"])
        self.eps = float(m["qwen2.attention.layer_norm_rms_epsilon"])
        self.head_dim = self.hidden // self.n_head
        self.rope_dim = int(m.get("qwen2.rope.dimension_count", self.head_dim))
        self.rope_base = float(m.get("qwen2.rope.freq_base", 1000000.0))
        self.vocab = int(m["qwen2.vocab_size"]) if "qwen2.vocab_size" in m else len(m["tokenizer.ggml.tokens"])
        self.tied = "output.weight" not in self.tensors
        self.bpe = BPE(m)

    def W(self, name):
        return dequant(self.buf, self.tensors, self.data0, name)

    def rms(self, x, w):
        return x / np.sqrt(np.mean(x * x) + self.eps) * w

    def rope(self, x, pos):
        # x: [head_dim]，llama 式前半/后半旋转
        d = self.rope_dim
        half = d // 2
        i = np.arange(half, dtype=np.float32)
        inv = self.rope_base ** (-2.0 * i / d)
        ang = pos * inv
        c, s = np.cos(ang), np.sin(ang)
        y = x.copy()
        y[:half] = x[:half] * c - x[half:d] * s
        y[half:d] = x[half:d] * c + x[:half] * s
        return y

    def forward(self, tok, pos, cache):
        w_emb = rows(self.buf, self.tensors, self.data0, "token_embd.weight", [tok])[0]
        x = w_emb
        kvs = []
        for L in range(self.n_layer):
            p = "blk.%d." % L
            xn = self.rms(x, self.W(p + "attn_norm.weight"))
            wq = self.W(p + "attn_q.weight")
            wk = self.W(p + "attn_k.weight")
            wv = self.W(p + "attn_v.weight")
            q = wq @ xn
            k = wk @ xn
            v = wv @ xn
            if p + "attn_q.bias" in self.tensors:
                q = q + self.W(p + "attn_q.bias")
                k = k + self.W(p + "attn_k.bias")
                v = v + self.W(p + "attn_v.bias")
            q = np.concatenate([self.rope(q[h * self.head_dim:(h + 1) * self.head_dim], pos)
                               for h in range(self.n_head)])
            k = np.concatenate([self.rope(k[h * self.head_dim:(h + 1) * self.head_dim], pos)
                               for h in range(self.n_kv)])
            v = v.reshape(self.n_kv, self.head_dim)
            cache[L][0].append(k.reshape(self.n_kv, self.head_dim))
            cache[L][1].append(v)
            K = np.stack(cache[L][0])   # [t, n_kv, hd]
            V = np.stack(cache[L][1])
            rep = self.n_head // self.n_kv
            att = np.zeros(self.hidden, dtype=np.float32)
            for h in range(self.n_head):
                qh = q[h * self.head_dim:(h + 1) * self.head_dim]
                kh = K[:, h // rep, :]
                vh = V[:, h // rep, :]
                sc = kh @ qh / np.sqrt(self.head_dim)
                sc = sc - sc.max()
                e = np.exp(sc)
                e = e / e.sum()
                att[h * self.head_dim:(h + 1) * self.head_dim] = (e[:, None] * vh).sum(0)
            x = x + self.W(p + "attn_output.weight") @ att
            xn2 = self.rms(x, self.W(p + "ffn_norm.weight"))
            g = self.W(p + "ffn_gate.weight") @ xn2
            u = self.W(p + "ffn_up.weight") @ xn2
            act = (g / (1.0 + np.exp(-g))) * u
            x = x + self.W(p + "ffn_down.weight") @ act
        x = self.rms(x, self.W("output_norm.weight"))
        if self.tied:
            w = rows(self.buf, self.tensors, self.data0, "token_embd.weight", list(range(self.vocab)))
        else:
            w = self.W("output.weight")
        return w @ x

    def generate(self, prompt, ntok):
        ids = self.bpe.encode(prompt)
        cache = [([], []) for _ in range(self.n_layer)]
        out = list(ids)
        logits = None
        for pos, t in enumerate(ids):
            logits = self.forward(t, pos, cache)
        for _ in range(ntok):
            nxt = int(np.argmax(logits))
            out.append(nxt)
            logits = self.forward(nxt, len(out) - 1, cache)
        return out


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("prompt")
    ap.add_argument("--tokens", type=int, default=16)
    a = ap.parse_args(argv)
    q = Qwen(a.model)
    print("architecture: layers=%d hidden=%d ffn=%d heads=%d/%d rope=%d base=%.0f tied=%s vocab=%d"
          % (q.n_layer, q.hidden, q.ffn, q.n_head, q.n_kv, q.rope_dim, q.rope_base, q.tied, q.vocab),
          file=sys.stderr)
    ids = q.generate(a.prompt, a.tokens)
    print(q.bpe.decode(ids))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
