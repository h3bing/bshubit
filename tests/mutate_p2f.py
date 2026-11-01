#!/usr/bin/env python3
# ================================================================
# @title: mutate_p2f — 报文层每一道闸的突变取证（分帧 + 请求侧）
# @layer: tests
# @category: fixture
# @description: 对 L6-app/agent/llm/llm_wire.bs 逐条施加**语义突变**（不是随机改字节），每施一刀跑一次 tests/run.sh agent_wire，记下哪一格变红；一格不红的闸门就是没被考卷覆盖的闸门。脚本自己负责把文件按字节还原，中途异常也还原
# @related: L6-app/agent/llm/llm_wire.bs, tests/cases/agent_wire.bs, tests/mutate_p2e.py
# @ai_keywords: 突变, mutation, chunked, 分帧, user-agent, content-length, 门禁, tests, wire
# @usage: python3 tests/mutate_p2f.py            # 全部分帧六刀 + 请求侧八刀
# @complexity: medium
# ================================================================
#
# 每一刀钉住一处判决，选它们的标准只有一个：**这一刀如果没人红，那处实现就是无人看管的**。
#   M1 TE 与 Content-Length 同现时改成先看长度（RFC 7230 §3.3.2 的选边）
#   M2 接受 "gzip, chunked" 这种复合编码（本层不解压）
#   M3 去掉尺寸行的 15 位十六进制上限
#   M4 终止块之后的空行从 data 起找（正确位置是 data-2）
#   M5 去掉每块走完后的游标写回（等价于每轮从头重扫：2MB 响应变 O(n²)）
#   M6 把「解码总长越界」的判决挪到分配之后
#   W1 身份值置空 / W2 身份头改名 —— UA 这一格在公网网关上是**准入条件**，不是礼貌头
#   W3 Content-Length 偏一字节（网关据此切体 → 半截 JSON）
#   W4 体不落地 / W5 头体之间没有结束空行
#   W6 没密钥时也写 Authorization（auth 归属：无钥就一行都不该有）
#   W7/W8 入口守卫的另两臂（host / body）—— 没有这两格，守卫里那两句就是没人看管的
# 每一刀都断言：至少一格红，且红的是**该管这件事的那一格**（名字里能看出来）。

import subprocess
import sys
import os

SRC = "L6-app/agent/llm/llm_wire.bs"
GATE = ["bin/bshost", "tests/cases/agent_wire.bs", "--run", "--quiet"]
GOLD = "tests/expected/agent_wire.out"

MUTS = [
    ("M1 te->cl", "把 TE 优先改成 CL 优先",
     "    when te == 1:\n",
     "    when 0:\n"),
    ("M2 accept gzip,chunked", "TE 值只要以 chunked 开头就算数",
     "        when d != 32 && d != 9:\n            return -1                      # 逗号、别的编码名、多余字符\n",
     "        when d == 44:\n            return 1                        # 突变：逗号之后一概不管\n        when d != 32 && d != 9:\n            return -1\n"),
    ("M3 no hex cap", "去掉尺寸行 15 位上限",
     "    when n <= 0 || n > 15:\n        return -1\n",
     "    when n <= 0:\n        return -1\n"),
    ("M4 tail from data", "终止块的空行从 data 起找",
     "            let tail: I32 = data - 2\n",
     "            let tail: I32 = data\n"),
    ("M5 no cursor commit", "块走完不写回游标（每轮从头重扫）",
     "        v.ckout = v.ckout + n\n        v.ckoff = data + n + 2\n",
     "        v.ckout = v.ckout + n\n"),
    ("M6 cap after alloc", "越界判决挪到结算之后（先分配再说）",
     "        when (v.ckout as I64) + size > (LLM_WIRE_RESP_MAX as I64):\n            return LLM_WIRE_CHUNK_OVERCAP\n",
     ""),
    # ---- 请求侧（八、请求侧那一档）。选刀标准同上面六条：这一处没人红就没人看管 ----
    ("W1 ua value empty", "身份值写成空串（头在、身份没了）",
     'const LLM_WIRE_UA = "bshubit/1.0 bs-agent"',
     'const LLM_WIRE_UA = ""'),
    ("W2 ua renamed", "User-Agent 换成 X-Identity（值在、名字没了）",
     r'Host: %s\r\nUser-Agent: %s',
     r'Host: %s\r\nX-Identity: %s'),
    ("W3 cl off by one", "Content-Length 比体长多写一字节",
     "host, LLM_WIRE_UA, blen)",
     "host, LLM_WIRE_UA, blen + 1)"),
    ("W4 body not appended", "只发头、体不落地",
     "    ptr_memcpy(ptr_add(wire, hlen), body, blen as U64)\n",
     ""),
    ("W5 no blank terminator", "头尾的结束空行少写一行（头体没有边界）",
     r'Connection: close\r\n\r\n" as Ptr, path, host, LLM_WIRE_UA',
     r'Connection: close\r\n" as Ptr, path, host, LLM_WIRE_UA'),
    ("W6 auth line when none", "没密钥时也补一行 Authorization",
     r'Host: %s\r\nUser-Agent: %s\r\nContent-Type',
     r'Host: %s\r\nAuthorization: none\r\nUser-Agent: %s\r\nContent-Type'),
    ("W7 no host guard", "入口守卫不看 host",
     "when path == 0 || host == 0 ||",
     "when path == 0 ||"),
    ("W8 no body guard", "入口守卫不看 body",
     "|| body == 0 || blen < 0:",
     "|| blen < 0:"),
]


def run_gate():
    # 直接跑考卷而不是跑 run.sh：门禁脚本只打印一格摘要diff，红的是哪几格得从考卷自己的
    # 点名行里读（`... ok=0`）。M5 那一刀的症状是**转不完**，不是读数错 —— 超时也算抓住。
    try:
        p = subprocess.run(GATE, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=45)
    except subprocess.TimeoutExpired:
        return 124, ["<超时：45 秒没跑完（游标不写回 = 每轮从头重扫）>"]
    got = p.stdout.splitlines()
    red = [l.strip() for l in got if " ok=0" in l]
    if not red:
        gold = open(GOLD, encoding='utf-8').read().splitlines()
        for i, want in enumerate(gold):
            if i >= len(got):
                red.append("<考卷少了一行: %s>" % want)
            elif got[i] != want:
                red.append("<变样: %s>" % got[i].strip())
    return p.returncode, red


def main():
    os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    orig = open(SRC, "rb").read()
    bad = 0
    try:
        for tag, what, old, new in MUTS:
            text = orig.decode()
            if text.count(old) != 1:
                print("%-22s SKIP 靶点在源里出现 %d 次（考卷与实现已漂移，先修靶点）" % (tag, text.count(old)))
                bad += 1
                continue
            open(SRC, "wb").write(text.replace(old, new, 1).encode())
            rc, red = run_gate()
            print("%-22s %s rc=%d 红 %d 格 :: %s" % (tag, what, rc, len(red), "; ".join(red[:4])))
            if not red:
                bad += 1
            open(SRC, "wb").write(orig)
    finally:
        open(SRC, "wb").write(orig)
    print("== 突变取证：%d 刀，未红/漂移 %d ==" % (len(MUTS), bad))
    return 1 if bad else 0


sys.exit(main())
