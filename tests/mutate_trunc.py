#!/usr/bin/env python3
# ================================================================
# @title: mutate_trunc — 「话没说完」那一轮每一道闸的突变取证
# @layer: tests
# @category: fixture
# @description: 对 L6-app/agent/orchestrator.bs 逐条施加语义突变（判据形状、判定顺序、截断的
#   工具调用、原因点名、说话范围、上限读数），每施一刀跑一次 tests/cases/agent_trunc.bs，
#   记下哪一格变红；一格不红的闸门就是没被考卷覆盖的闸门。脚本自己按字节还原
# @related: L6-app/agent/orchestrator.bs, tests/cases/agent_trunc.bs, tests/mutate_llm_error.py
# @ai_keywords: 突变, mutation, 截断, max_tokens, finish_reason, 收尾门, 门禁, agent
# @usage: python3 tests/mutate_trunc.py           # 全部七刀
# @complexity: medium
# ================================================================
#
# 选靶标准与 `mutate_llm_error` 同一条：**这一刀如果没人红，那处实现就是无人看管的**。
#   T1 判据退回历史形状（只认 content==0 那种切法）—— 真端点实测的残句那一格就此漏掉
#   T2 把截断判定挪到执行工具**之前** —— 一条能救的轮次被推去重来
#      （为什么不打「删掉 `&& calls == 0`」那一刀：走到判据时本来就没有工具调用，
#        删与不删同行为，那是等价突变；界线因此写在位置上，由五档接住）
#   T3 判定挪回收尾门**之后** —— 只有二档分得开：白花两发提醒，最后报的是 -72 而不是真因
#   T4/T4b 专属原因接不上（-73、-74 各一刀，也去说行层那句）—— 三种处置方向并成一个
#   T5 上限读数丢掉 cap<=0 那一臂 —— 「没设上限」被写成「max_tokens=0」
#   T6 收尾句冒充 assistant —— 与 llm_error 的 K4 同一处、各钉自己那几格
# 一刀故意为做而不做：把整块判据删掉（T1 的加强版）红的还是 T1 那几格，不构成独立靶。

import subprocess
import sys
import os

SRC = "L6-app/agent/orchestrator.bs"
GATE = ["bin/bshost", "tests/cases/agent_trunc.bs", "--run", "--quiet"]
GOLD = "tests/expected/agent_trunc.out"

TRUNC_TEST = ("    when fin == FIN_LENGTH:\n"
              "        return ORCH_ERR_TRUNC\n")
CALLS_BLOCK = ("    when calls != 0:\n"
               "        let crc: I32 = orch_do_calls(cfg, calls)\n")

SAY_PUSH = ('                text = hub_format("端点这一轮没有可用回答（%d）：行层没给出诊断。'
            '这一格是收发层断的，不是你干得不好 —— 请把已经做完与没做完的分别说清楚，不许当成已完成。" as Ptr, code)\n'
            '    msg_log_push(log, MSG_ROLE_USER, text, 0 as Ptr)')

MUTS = [
    ("T1 stub not cut", "判据退回历史形状：只认没内容的切法",
     TRUNC_TEST,
     "    when fin == FIN_LENGTH && content == 0 && raw == 0:\n        return ORCH_ERR_TRUNC\n"),
    ("T2 cut tool calls", "把截断判定挪到执行工具之前（截断的 tool_call 一并判负）",
     CALLS_BLOCK,
     TRUNC_TEST + CALLS_BLOCK),
    ("T3 cut after gate", "截断判定挪到收尾门之后",
     TRUNC_TEST + "    # 没有工具调用 = 模型想收口。改动类目标在此过门\n"
     "    let gate: I32 = orch_closing_gate(cfg)\n"
     "    when gate == ORCH_AGAIN:\n        return TOOL_ERR_OK\n"
     "    when gate != TOOL_ERR_OK:\n        return gate\n",
     "    # 没有工具调用 = 模型想收口。改动类目标在此过门\n"
     "    let gate: I32 = orch_closing_gate(cfg)\n"
     "    when gate == ORCH_AGAIN:\n        return TOOL_ERR_OK\n"
     "    when gate != TOOL_ERR_OK:\n        return gate\n" + TRUNC_TEST),
    ("T4 reasons merged", "专属原因接不上：-73/-74 也去说行层那句",
     "        when code == ORCH_ERR_TRUNC:\n",
     "        when code == -999:\n"),
    ("T4b empty reason", "空 200 那句接不上：也去说行层那句",
     "            when code == ORCH_ERR_EMPTY:\n",
     "            when code == -998:\n"),
    ("T5 cap always read", "上限读数丢掉「没带 max_tokens」那一臂",
     "    when cap > 0:\n",
     "    when cap >= 0:\n"),
    ("T6 impersonate assistant", "收尾句冒充模型说过的话",
     SAY_PUSH + "\n",
     SAY_PUSH.replace("MSG_ROLE_USER", "MSG_ROLE_ASSISTANT") + "\n"),
]


def run_gate():
    try:
        p = subprocess.run(GATE, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=45)
    except subprocess.TimeoutExpired:
        return 124, ["<超时：45 秒没跑完>"]
    got = p.stdout.splitlines()
    red = [l.strip() for l in got if l.strip().startswith("FAIL id=")]
    gold = open(GOLD, encoding='utf-8').read().splitlines()
    if not red and got != gold:
        red.append("<读数漂移: %s>" % " | ".join(got))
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
