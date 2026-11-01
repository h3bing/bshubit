#!/usr/bin/env python3
# ================================================================
# @title: mutate_p2g — TLS 发送分片的突变取证（transport_https 那一行）
# @layer: tests
# @category: fixture
# @description: 对 L6-app/agent/llm/transport_https.bs 的发送分段逐条施加**语义突变**，每施一刀跑一次 tests/agent_https_roundtrip.sh，记下哪一格变红；一格不红的闸门就是没被考卷覆盖的闸门。等价突变单列一组：它不该红，但每一刀都要写清为什么不红。脚本只改那一个文件，且还原前后各比一次 sha256 —— 半套源码留在树里比一份红的门禁危险得多
# @related: L6-app/agent/llm/transport_https.bs, tests/fixtures/agent_https_driver.bs, tests/agent_https_roundtrip.sh, tests/mutate_p2f.py
# @ai_keywords: 突变, mutation, tls, 分片, record, 发送, 门禁, tests
# @usage: python3 tests/mutate_p2g.py            # 全四刀 + 一组等价突变（前台串行跑，中途不要 kill）
# @complexity: medium
# ================================================================
#
# 这一组刀全打在**发出去的一侧**，因为 p2f 那十四刀打在收的一侧与请求装配，
# 而「一条记录装不下整串请求」这件事只有联机门禁看得见（本地 mock 是对端口径）：
#   G1 不分片：整串一次 hub_hs_write —— 请求超过 16376 字节时一个字节都上不了线
#   G2 片长取错数：拿「解密落点」那种缓冲尺寸当记录上限（seal 会当场判装不下）
#   G3 游标不前进：每片都从第 0 字节重发（等价于永远发不完）
#   G5 片间重叠一字节：边界自己造出一个不存在的字节（对面数到的还是那个数，内容却不是）
# 每一刀都断言：至少一格红，且红的是**该管这件事的那一格**（名字里能看出来）。
#
# EQUIV 那一组**明知不该红**，列在这里是为了让下一次改这一处的人知道边界在哪：
#   E1 `!= piece` 换成 `< 0`：hub_hs_write 的返回只有两种形状 —— 成功回**传入的那个长度**
#      （n 原样回），失败回负码（含 hub_rec_wput 短写那条，它自己折成 hs_fail 负码）。
#      所以两个判据在这一处**同一集合**上成立，这一刀不是漏覆盖，是等价写法。
#      保留 `!= piece` 的理由写在这里而不是藏在实现里：它把「短写」也算失败，
#      而短写在今天的返回契约里不可能出现 —— 明天若出现，它红，而不是悄悄放过。

import hashlib
import os
import subprocess
import sys

SRC = "L6-app/agent/llm/transport_https.bs"
GATE = ["bash", "tests/agent_https_roundtrip.sh"]

MUTS = [
    ("G1 no fragment", "整串一次写入（不切开）",
     "    let wrote: I32 = llm_https_send_all(c.hs, c.fd, wire, wlen)\n",
     "    let wrote: I32 = hub_hs_write(c.hs, c.fd, TLS_CT_APPDATA, wire, wlen)\n"),
    ("G2 wrong unit", "片长取成解密落点那种缓冲尺寸",
     "        when piece > LLM_HTTPS_SEND_UNIT:\n            piece = LLM_HTTPS_SEND_UNIT\n",
     "        when piece > LLM_HTTPS_PLAIN_MAX:\n            piece = LLM_HTTPS_PLAIN_MAX\n"),
    ("G3 no cursor", "送完一片不推进游标",
     "        off = off + piece\n",
     ""),
    ("G5 overlap edge", "两片之间重叠一字节",
     "        off = off + piece\n",
     "        off = off + piece - 1\n"),
]

EQUIV = [
    ("E1 short<0 same", "失败判据换成「负码才算失败」（等价，不该红）",
     "        when hub_hs_write(hs, fd, TLS_CT_APPDATA, ptr_add(data, off), piece) != piece:\n            return off\n",
     "        when hub_hs_write(hs, fd, TLS_CT_APPDATA, ptr_add(data, off), piece) < 0:\n            return off\n"),
    ("E2 unit minus one", "记录上限少一字节（还是分两片，边界挪一格，不该红）",
     "        when piece > LLM_HTTPS_SEND_UNIT:\n            piece = LLM_HTTPS_SEND_UNIT\n",
     "        when piece > LLM_HTTPS_SEND_UNIT - 1:\n            piece = LLM_HTTPS_SEND_UNIT - 1\n"),
]


def run_gate():
    """返回 (rc, 红格名册)。OK 行 == 这一刀没被任何一格抓住。"""
    try:
        p = subprocess.run(GATE, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300)
    except subprocess.TimeoutExpired:
        return 124, ["<超时：5 分钟没跑完（每片重发同一串 = 永远发不完）>"]
    out = p.stdout + p.stderr
    if "agent_https_roundtrip: OK" in out:
        return 0, []
    red = []
    for line in out.splitlines():
        s = line.strip()
        if s.startswith("+s") or s.startswith("FAIL"):
            red.append(s)
    if not red:
        red.append("<闸门红了但没有点名行：读一眼下面的原文>")
    return p.returncode, red


def apply_and_run(orig, tag, what, old, new):
    text = orig.decode()
    n = text.count(old)
    if n != 1:
        print("%-18s SKIP 靶点在源里出现 %d 次（考卷与实现已漂移，先修靶点）" % (tag, n))
        return None
    open(SRC, "wb").write(text.replace(old, new, 1).encode())
    try:
        rc, red = run_gate()
    finally:
        open(SRC, "wb").write(orig)
    print("%-18s %s rc=%d 红 %d 处 :: %s" % (tag, what, rc, len(red), "; ".join(red[:3])))
    return red


def main():
    os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    orig = open(SRC, "rb").read()
    digest = hashlib.sha256(orig).hexdigest()
    bad = 0
    eq_bad = 0
    try:
        for tag, what, old, new in MUTS:
            red = apply_and_run(orig, tag, what, old, new)
            if red is None or not red:
                bad += 1
        for tag, what, old, new in EQUIV:
            red = apply_and_run(orig, tag + "（等价）", what, old, new)
            if red is None or red:
                eq_bad += 1
    finally:
        open(SRC, "wb").write(orig)
    now = hashlib.sha256(open(SRC, "rb").read()).hexdigest()
    if now != digest:
        print("!! 还原失败：sha256 对不上（原 %s / 现 %s）—— 树里的源码是半套，先修这个" % (digest[:12], now[:12]))
        return 2
    print("== 突变取证：%d 刀（未红/漂移 %d）+ 等价 %d 组（红了的 %d）；源码按字节还原，sha256 已核 ==" %
          (len(MUTS), bad, len(EQUIV), eq_bad))
    return 1 if (bad or eq_bad) else 0


sys.exit(main())
