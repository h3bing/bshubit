#!/usr/bin/env python3
# ================================================================
# @title: mutate_p2h — 顶格记录的突变取证（记录层长度上限 + 收的一侧不静默）
# @layer: tests
# @category: fixture
# @description: 对两处各下一刀并允许一刀跨两文件：L4-domain/crypto/tls_record.bs 的 REC_BODY_MAX（长度字段的最大合法值，必须含显式 IV）与 L6-app/agent/llm/transport_https.bs 读环里「记录层在头部之后失败」那一臂的处置。每刀跑一次 tests/agent_https_roundtrip.sh，记下哪一格红；等价突变单列一组并写清为什么不红。脚本按字节还原两个文件，还原前后各比一次 sha256
# @related: L4-domain/crypto/tls_record.bs, L6-app/agent/llm/transport_https.bs, tests/fixtures/agent_https_driver.bs, tests/agent_https_roundtrip.sh, tests/mutate_p2g.py
# @ai_keywords: 突变, mutation, tls, record, 显式 iv, 顶格记录, 门禁, tests
# @usage: python3 tests/mutate_p2h.py            # 前台串行跑，中途不要 kill（SIGTERM 会跳过还原）
# @complexity: medium
# ================================================================
#
# 这一组的靶子来自 bug.md §69：合规对端（OpenSSL）按顶格 16384 字节明文发记录，长度字段是
# 16408 = 16384 + 8 显式 IV + 16 标签；而本层以前把上限写成 16400（少算那 8 字节），
# 于是**每一条顶格记录都被判成越限**。它只在响应体超过一条记录时才显形，所以十四刀 p2f
# 与四刀 p2g 全绿，公网那一条却在收完响应头之后没有下文。
#
#   H1 上限少算显式 IV     → 回到修之前那个数：s9（40000 字节的定长响应）红，读数是 -163
#   H4 = H1 + 恢复静默 break → 同一故障回到修前的读数：s9 读到 -55「上游响应体为空」。
#      这一对是「那句话值多少」的度量 —— 同一个越限记录，报 -163 与报 -55 的差别只在
#      处置那一臂上，而 -55 把人支去查端点、-163 才把人支来查这一行
#   H3 只恢复静默 break、上限不动 → **s12 红**（读数 `-163 headless=0 record_blamed=1`，
#      期望是 `-53 headless=1 record_blamed=0`）。这一条**改判过**：它先前被列在
#      EQUIV 里，理由是「修好上限之后没有任何一格会在头部之后失败」——
#      那个理由只覆盖了「越限记录」这一型失败，漏掉了 §71 那一型：**对面把连接掐了**
#      （`hub_rec_pump` 读到 got<0 → `HS_WHY_EOF`）也是 `n < 0` 的一条臂，
#      静默 break 之后由 `llm_wire_settle` 结算，于是记录层替一条 socket 事件背了锅。
#      而这个误判能活过一整轮，正是因为它的锚点早已漂移、那一刀**一次也没跑过**。
#      教训与 §65.4 同源：一条「量出来的等价」要重新问「它问的是不是同一件事」，
#      而锚点漂移的那一条连「量过」都不成立。
#
# EQUIV 两组明知不该红，列出来是给下一个改这一处的人划边界：
#   E1 把读环换成当年那只 32775：不红。因为读环的循环是 take-before-pump（先取完整记录
#      再攒字节），一只装不下两条顶格记录的环还能周转 —— §69 的因**不是**换环少了 30 字节，
#      是长度上限少算一笔。这一刀留着是因为它把这条误判钉在纸面上：下一个人再看到
#      「环比响应小」也别再去改环。换环真正该死的地方是它可能丢掉环里已收的字节，
#      而那件事没有考卷（不丢字节的那条路走不到丢字节的读数上）。
#   E2 解密落点收到 REC_PLAIN_MAX：不红。hub_hs_read 比的是**开完密封之后**的长度
#      （≤ 16384），不是长度字段那 16408 —— 所以 REC_BODY_MAX 那个落点是宽裕、不是必需。

import hashlib
import os
import subprocess
import sys

GATE = ["bash", "tests/agent_https_roundtrip.sh"]
REC = "L4-domain/crypto/tls_record.bs"
TRA = "L6-app/agent/llm/transport_https.bs"

LIMIT_ORIG = "const REC_BODY_MAX = (REC_PLAIN_MAX + REC_EXP_IV + REC_TAG_MAX)"
LIMIT_NOIV = "const REC_BODY_MAX = (REC_PLAIN_MAX + REC_TAG_MAX)"

# 锚点只取**结构那五行**，不带注释：`transport_https` 那一块上面压着五行说明
# （为什么 EOF 要与记录层自己的失败分家），把注释写进锚点等于让下一次改注释变成
# 「考卷与实现已漂移」—— 第一版就是把 `when n < 0:` 整块连注释一起锚的，
# 而那一版的 `llm_https_rec_fail` 还是三参（`raw, out, why`）；后来加了 `n`
# （会话里的 err/why 是粘性读数，只报它会报出上一枪的码），锚点就此失配，
# H4 与 E3 两条**静默跳过**了整整一轮（`== 未红/漂移 1 ==` 里那一位就是它）。
# 判据：结构那五行在文件里恰好出现一次（用 `python3 tests/mutate_p2h.py` 的预检核对）。
SPEAK = """            when hub_hs_why(c.hs) == HS_WHY_EOF:
                rc = llm_wire_read_break(r, out)
                break
            rc = llm_https_rec_fail(raw, n, out, llm_https_hs_diag(c.hs))
            break
"""
SWALLOW = """            when llm_wire_headed(r) == false:
                rc = llm_https_rec_fail(raw, n, out, llm_https_hs_diag(c.hs))
            break
"""

# 每刀 = 一组 (文件, 原文, 改后)；允许跨文件，因为「同一个故障的两种读数」正是两处的乘积
MUTS = [
    ("H1 limit-no-iv", "长度上限少算显式 IV（回到修之前）",
     [(REC, LIMIT_ORIG, LIMIT_NOIV)]),
    ("H4 limit+swallow", "少算 IV **且**头部之后静默 break（修前的整对）",
     [(REC, LIMIT_ORIG, LIMIT_NOIV), (TRA, SPEAK, SWALLOW)]),
    # 从 EQUIV 改判过来的那一条（原先叫 E3）。它问的是**处置**那一臂，与 H1 的
    # 「长度上限」是两回事：红的是 s12（§71 那一型，对面掐流），不是 s9（§69 那一型）。
    ("H3 swallow alone", "只恢复「头部之后静默 break」、上限不动（原先误列为等价）",
     [(TRA, SPEAK, SWALLOW)]),
]

EQUIV = [
    ("E1 ring 32775", "把读环换成当年那只小 30 字节的环（等价，不该红）",
     [(TRA, "    let ring: Ptr = hub_rec_new()", "    let ring: Ptr = hub_rec_nnew(32775)")]),
    ("E2 plain max=16384", "解密落点收到明文上限（等价，不该红）",
     [(TRA, "const LLM_HTTPS_PLAIN_MAX  = REC_BODY_MAX",
       "const LLM_HTTPS_PLAIN_MAX  = REC_PLAIN_MAX")]),
]


def run_gate():
    """返回 (rc, 红格名册)。OK 行 == 这一刀没被任何一格抓住。"""
    try:
        p = subprocess.run(GATE, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300)
    except subprocess.TimeoutExpired:
        return 124, ["<超时：5 分钟没跑完>"]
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


def preflight(books):
    """锚点按**子串唯一**预检：0 次 = 实现被重构过或锚点写宽了，多次 = 改的不是
    我想改的那一处。两种都当场停，一条也不跑。

    为什么要有这一步（第一版没有，代价已经付过）：漂移是**逐条**报 SKIP 的，
    于是「2 刀里跑掉了 1 刀」与「2 刀都跑了、1 刀没红」在收尾那行读出来是同一个数
    ——「未红/漂移 1」。读数分不出这两种，而它们要修的东西完全不同。
    先停下来问一句「锚点在不在」，比跑完五条再回头猜要便宜。"""
    bad = []
    for tag, what, edits in MUTS + EQUIV:
        for path, old, _new in edits:
            n = books[path].decode().count(old)
            if n != 1:
                bad.append((tag, path, n))
    if bad:
        for tag, path, n in bad:
            print("预检未过：%s 的靶点在 %s 里出现 %d 次（考卷与实现已漂移，先修靶点）" % (tag, path, n))
        return False
    return True


def apply_and_run(books, tag, what, edits):
    mut = dict(books)                      # 改后文本另存一份，books 永远是原字节 —— 还原只认它
    for path, old, new in edits:
        text = mut[path].decode()
        n = text.count(old)
        if n != 1:
            print("%-20s SKIP 靶点在 %s 里出现 %d 次（考卷与实现已漂移，先修靶点）" % (tag, path, n))
            return None
        mut[path] = text.replace(old, new, 1).encode()
    for path in mut:
        open(path, "wb").write(mut[path])
    try:
        rc, red = run_gate()
    finally:
        for path, blob in books.items():
            open(path, "wb").write(blob)
    print("%-20s %s rc=%d 红 %d 处 :: %s" % (tag, what, rc, len(red), "; ".join(red[:3])))
    return red


def main():
    os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    paths = [REC, TRA]
    orig = {p: open(p, "rb").read() for p in paths}
    digest = {p: hashlib.sha256(orig[p]).hexdigest() for p in paths}
    if not preflight(orig):
        print("== 突变取证：0 条（锚点预检未过，一条也没跑）==")
        return 2
    bad = 0
    eq_bad = 0
    try:
        for tag, what, edits in MUTS:
            red = apply_and_run(dict(orig), tag, what, edits)
            if red is None or not red:
                bad += 1
        for tag, what, edits in EQUIV:
            red = apply_and_run(dict(orig), tag + "（等价）", what, edits)
            if red is None or red:
                eq_bad += 1
    finally:
        for p in paths:
            open(p, "wb").write(orig[p])
    for p in paths:
        now = hashlib.sha256(open(p, "rb").read()).hexdigest()
        if now != digest[p]:
            print("!! 还原失败：%s sha256 对不上（原 %s / 现 %s）—— 树里的源码是半套，先修这个"
                  % (p, digest[p][:12], now[:12]))
            return 2
    print("== 突变取证：%d 刀（未红/漂移 %d）+ 等价 %d 组（红了的 %d）；两个文件按字节还原，sha256 已核 ==" %
          (len(MUTS), bad, len(EQUIV), eq_bad))
    return 1 if (bad or eq_bad) else 0


sys.exit(main())
