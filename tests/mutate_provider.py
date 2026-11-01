#!/usr/bin/env python3
# ================================================================
# @title: mutate_provider — 「这一发没有补全」四臂的突变取证
# @layer: tests
# @category: fixture
# @description: 对 L6-app/agent/llm/llm_provider.bs 的无补全判决逐条施加语义突变（并回一句、
#   认错 null 那一臂、不读端点原话、只认对象型 error、只回原话不点名、退回调用点单句），
#   每施一刀跑一次 tests/cases/agent_llm_min.bs，按点名行记下哪几行变了样
# @related: L6-app/agent/llm/llm_provider.bs, tests/cases/agent_llm_min.bs, tests/mutate_p2f.py
# @ai_keywords: 突变, mutation, choices, null, error.message, 门禁, llm
# @usage: python3 tests/mutate_provider.py
# @complexity: medium
# ================================================================
#
# 考卷是 print-diff 型（每行一个点名前缀），所以"红"读作**哪几行的形状变了**。
# 选靶标准与 mutate_p2f 同一条：这一刀如果没人红，那处实现就是无人看管的。
#   P0 退回调用点单句  P1 两臂并成一句  P2 把 null 认错成"不是数组"
#   P3 不读端点的原话  P4 只认对象型 error（漏数组型）  P5 只回原话、不点名形状
# 一刀故意不做：把四臂的**句子措辞**改掉 —— 措辞不是判据，红不出任何东西，那是等价突变。

import subprocess
import sys
import os

SRC = "L6-app/agent/llm/llm_provider.bs"
GATE = ["bin/bshost", "tests/cases/agent_llm_min.bs", "--run", "--quiet"]
GOLD = "tests/expected/agent_llm_min.out"

ARMS_2 = ('    let why: Ptr = "choices 是空数组：端点一个候选都没给（这一发可以重试）" as Ptr\n'
          '    when choices == 0:\n'
          '        why = "响应里没有 choices 键：这不是一个 chat.completion 报文（该看请求路径与端点）" as Ptr\n')
MERGED = ('    let why: Ptr = "响应缺 choices 或为空数组（端点没产出任何补全）" as Ptr\n'
          '    when choices == 0:\n'
          '        why = "响应缺 choices 或为空数组（端点没产出任何补全）" as Ptr\n')
SEQ_ARM = ('    when ir_kind(a, e) == IR_KIND_SEQ:\n'
           '        when ir_child_count(a, e) == 0:\n'
           '            return 0 as Ptr\n'
           '        e = ir_child_at(a, e, 0)\n')


def run_gate():
    try:
        p = subprocess.run(GATE, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60)
    except subprocess.TimeoutExpired:
        return 124, ["<超时：60 秒没跑完>"]
    got = p.stdout.splitlines()
    gold = open(GOLD, encoding='utf-8').read().splitlines()
    red = []
    for i, want in enumerate(gold):
        if i >= len(got):
            red.append("<少了一行: %s>" % want)
        elif got[i] != want:
            red.append("<%s>" % got[i].split()[0])
    if len(got) > len(gold):
        red.append("<多出 %d 行>" % (len(got) - len(gold)))
    return p.returncode, red


MUTS = [
    ("P0 back to one line", "判决退回调用点那一句（四臂整体失效）",
     "        llm_response_set_err(resp, LLM_ERR_PARSE, __llm_no_completion(a, root, choices))",
     '        llm_response_set_err(resp, LLM_ERR_PARSE, "响应缺 choices 或为空数组（端点没产出任何补全）" as Ptr)'),
    ("P1 two arms merged", "空数组与无键两臂并成一句",
     ARMS_2, MERGED),
    ("P2 null misfiled", "null 那一臂认错，落到「不是数组」",
     "        when ir_kind(a, choices) == IR_KIND_NULL:",
     "        when ir_kind(a, choices) == IR_KIND_MAP:"),
    ("P3 endpoint words dropped", "端点开口了也不听（只回形状那句）",
     "    let said: Ptr = __llm_endpoint_says(a, root)",
     "    let said: Ptr = 0 as Ptr"),
    ("P4 object-only error", "error 只认对象型，漏数组型",
     SEQ_ARM, ""),
    ("P5 only the quote", "只回端点原话、不点名形状",
     '        return hub_format("%s；端点自己说的是：%s" as Ptr, why, said) as Ptr',
     "        return said"),
]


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
            print("%-22s %s rc=%d 红 %d 行 :: %s" % (tag, what, rc, len(red), "; ".join(red[:6])))
            if not red:
                bad += 1
            open(SRC, "wb").write(orig)
    finally:
        open(SRC, "wb").write(orig)
    print("== 突变取证：%d 刀，未红/漂移 %d ==" % (len(MUTS), bad))
    return 1 if bad else 0


sys.exit(main())
