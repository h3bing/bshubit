#!/usr/bin/env bash
# ================================================================
# 金标输出必须是**合法 UTF-8**
#
# 起因（2026-10-22，bug.md §242）：改 `plans/gap_todo.bs` 的 `want` 字段时，
# 金标 `tests/expected/gap_todo.out` 里冒出一个**半个汉字**的坏字节
# （`0xe7` 后面没有两条 `0x80..0xBF`），`bash tests/run.sh` 照样绿
# —— run.sh 比的是**字节**，字节级比较对「坏编码」完全瞎。而下游按文本读的工具
# 当场炸：`tests/tools/inject_gap_todo.py` 用 `subprocess(..., text=True)` 读门禁
# stdout，`UnicodeDecodeError` 直接退出，**注入基线检查都没走到**。
#
# 坏字节不是凭空来的，根因在词法层：`L4-domain/compiler/lexcore.bs:165`
#   fn buf_put(c: I32) -> Void:
#       when LEX_N < 4095:            # ★越界的字节**静默丢弃**，没有任何诊断
# 于是**任何超过 4095 字节的字符串字面量在进程序之前就断了**。
# 断点落在多字节字符中间时，输出里就留一个孤立前导字节；落在字符边界上就一切正常
# —— 差一个字节都不行。`plans/gap_todo.bs` 的 `want`/`est_note` 常年 4KB 以上，
# 所以这不是假想风险：本轮实测 `want` 字段源文 4533 字节，程序里只存在前 4095 字节。
#
# 判据：逐个 `tests/expected/*.out` 按 UTF-8 解码。解码失败 ⇒ 红，并报出
# 字节偏移 + 该行前 60 字节上下文（红要能自己解释自己）。
# ★本闸**只判症状**，不判根因：根因（超长字面量被静默截断）要靠人去读
#   `lexcore.bs` 那一行，本闸负责让「截断切进字符里」这一族**不再能悄悄溜过金标**。
#
# @usage: bash tests/utf8_out.sh            # 全量
#         bash tests/utf8_out.sh --selftest # 当场打坏一格，验证本闸**会红**，随后还原
#         ★`--selftest` 能传进来靠下面那行的 `"$@"`：`python3 - <<PY` 的 heredoc
#           **不继承 shell 参数**，漏了它 `--selftest` 会走成全量检查并印 PASS ——
#           一个「永远通过」的自检，比没有自检更坏（本轮就是这么错了一次才发现）。
# @related: plans/gap_todo.bs, L4-domain/compiler/lexcore.bs, tests/tools/inject_gap_todo.py
# ================================================================
set -u
cd "$(dirname "$0")/.." || exit 1

python3 - "$@" <<'PY'
import glob, os, sys

def check():
    bad = []
    n = 0
    for path in sorted(glob.glob("tests/expected/*.out")):
        n += 1
        data = open(path, "rb").read()
        try:
            data.decode("utf-8")
        except UnicodeDecodeError as e:
            lo = max(0, e.start - 40)
            bad.append((path, e.start, data[lo:e.start + 12]))
    return n, bad

if "--selftest" in sys.argv[1:]:
    # 打坏一格：把一个金标的**末尾**换成一个孤立前导字节（不碰内容，只加一个坏字节）。
    victim = "tests/expected/gap_todo.out"
    orig = open(victim, "rb").read()
    try:
        open(victim, "wb").write(orig + b"\xe7")
        n, bad = check()
        hit = [b for b in bad if b[0] == victim]
        print("selftest: 打坏 %s ⇒ 本闸报红 %d 处" % (victim, len(hit)))
        for p, off, ctx in hit:
            print("  UTF8  %-52s 偏移 %d  上下文 %r" % (p, off, ctx[-40:]))
    finally:
        open(victim, "wb").write(orig)
    back = open(victim, "rb").read()
    print("selftest: 还原 %s ⇒ %s" % (victim, "字节级相同" if back == orig else "**没还原!**"))
    sys.exit(0 if (len(hit) == 1 and back == orig) else 1)

n, bad = check()
for p, off, ctx in bad:
    print("UTF8  %-52s 偏移 %d  上下文 %r" % (p, off, ctx[-40:]))
print("------------------------------")
print("金标 %d 份，非法 UTF-8 %d 份" % (n, len(bad)))
if bad:
    print("RESULT: FAIL  （多半是某个 >4095 字节的字符串字面量被词法层静默截断，"
          "截点切进了多字节字符里；见 L4-domain/compiler/lexcore.bs:165 的 `when LEX_N < 4095`）")
    sys.exit(1)
print("RESULT: PASS")
PY
