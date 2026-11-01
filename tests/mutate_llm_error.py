#!/usr/bin/env python3
# ================================================================
# @title: mutate_llm_error — 收发失败那一轮的每一处判决都挨一刀
# @layer: tests
# @category: fixture
# @description: 对 L6-app/agent/orchestrator.bs 的失败出口施加语义突变（不抄诊断、轮末不说话、判定放宽到一切非 0、收尾句冒充 assistant 身份），每施一刀跑 tests/cases/agent_llm_error.bs，记下哪一格红；一格不红的判决就是无人看管的判决
# @related: L6-app/agent/orchestrator.bs, tests/cases/agent_llm_error.bs, tests/mutate_p2f.py
# @ai_keywords: 突变, mutation, 诊断, 收发失败, 门禁, orchestrator
# @usage: python3 tests/mutate_llm_error.py
# @complexity: medium
# ================================================================
#
# 四刀各钉住一处判决，选它们的标准只有一个：这一刀如果没人红，那处实现就是无人看管的。
#   K1 orch_ask 拿到非 0 不抄诊断（回到"那句随 resp 一起被 free"的旧行为）
#   K2 orch_run 在失败那一轮不补收尾句（日志重新断在半截话上）
#   K3 说话的范围从 -51..-55 放宽到一切非 0（-58 那种自家缺陷也开始对模型编话）
#   K4 那句收尾改用 assistant 身份入日志（冒充模型说过的话）
#
# 两刀**故意不列**，因为没有可测的面，列进来只会让人误以为钉住了：
#   · 删掉 orch_cfg_free 里对 err_msg 的 free —— Tier-2 无计数接口（hub_heap 只有
#     alloc/dup/free），本仓库量不到泄漏，这一刀必然"无人红"。它由 §二之二 的那句
#     口径与 `tool_ctx.bs` 的"出口负责清"约定看着，不由本表看着。
#   · 把 `orch_err_msg` 的读数夹回空串 —— 那只是把 82/83 两格换成另两格，没有新事实。

import os
import subprocess
import sys

SRC = "L6-app/agent/orchestrator.bs"
GATE = ["bin/bshost", "tests/cases/agent_llm_error.bs", "--run", "--quiet"]
GOLD = "tests/expected/agent_llm_error.out"

SAY_PUSH = ('                text = hub_format("端点这一轮没有可用回答（%d）：行层没给出诊断。'
            '这一格是收发层断的，不是你干得不好 —— 请把已经做完与没做完的分别说清楚，不许当成已完成。" as Ptr, code)\n'
            '    msg_log_push(log, MSG_ROLE_USER, text, 0 as Ptr)')

MUTS = [
    ("K1 no diag copy", "失败时不抄诊断，只带走码",
     "        let dup: Ptr = tool_heap_dup_text(llm_response_msg(resp))\n"
     "        let cur: OrchCfg = *(cfg as *OrchCfg)\n"
     "        tool_heap_free(cur.err_msg)\n"
     "        cur.err_msg = dup\n"
     "        *(cfg as *OrchCfg) = cur\n",
     ""),
    ("K2 silent exit", "失败那一轮不补收尾句",
     "    when orch_no_answer(st):\n        orch_no_answer_say(chk.log, st, (*(cfg as *OrchCfg)).err_msg, chk.max_tokens)\n",
     ""),
    ("K3 say on any code", "说话范围放宽到一切非 0",
     "    when code == LLM_ERR_TRANSPORT || code == LLM_ERR_OPEN || code == LLM_ERR_EXCHANGE || code == LLM_ERR_PARSE || code == LLM_ERR_EMPTY || code == ORCH_ERR_TRUNC || code == ORCH_ERR_EMPTY:\n        return true\n    return false\n",
     "    return code != 0\n"),
    ("K4 impersonate assistant", "收尾句冒充模型说过的话",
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
            print("%-22s %s rc=%d 红 %d 格 :: %s" % (tag, what, rc, len(red), "; ".join(red[:5])))
            if not red:
                bad += 1
            open(SRC, "wb").write(orig)
    finally:
        open(SRC, "wb").write(orig)
    print("== 突变取证：%d 刀，未红/漂移 %d ==" % (len(MUTS), bad))
    return 1 if bad else 0


sys.exit(main())
