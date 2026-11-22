#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""`gui_app.bs` 里 route 的 modal 焦点三腿（§306 Esc 关 / §307 圈禁 / §308 opener
还原）+ enter/restore 助手 + show 清点的突变表 —— gui_interact_graded（G19–G30）
的突变靶登记。一条突变 = 把某一处判据改掉，看门禁里到底有没有一格 `G.. ok=0`
因此报号。报号 = 那条判据真的被测着；只有印出来的计数变了 = 那一格没证人；
逐字节全同 = 等价突变。三类都必须写进 bug.md，不许悄悄留着。

只改 L6 源码，每条突变跑完立刻按字节还原，还原前后各比一次 sha256，对不上就
当场炸停 —— 半套源码留在树里比一份红的门禁危险得多（§55.8 同款纪律）。门禁
本身（tests/cases/*.bs）一个字都不动。

与 mutate_gui_group.py 的差异：
⑴ 锚点做**全文件唯一**预检（本表突变条目少、old 均带足上下文，不需要函数级窗口）；
⑵ 门禁是 graded 而非 render：报号行是 `G<n> ok=0`（不是 chk 编号），
  报号提取按这个形状来；总结行（fail/frames/…/routed）属于计数行，
  只有它变 = CAUGHT-RAW（没有一格判据发言，只有遥测变了）；
⑶ 三条**预登记等价突变**（E1/E2/E3）故意放进表里：账本清点、重画旗这类
  「防线不设判据」的格子，用突变证明它们在现有判据下确实没有证人 ——
  这是登记，不是漏判。

跑法：`python3 tests/mutate_gui_route.py`（约 2–3 分钟，每条几秒）。
"""
import hashlib
import re
import signal
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# HOST/CASE 用**相对路径** + subprocess cwd=ROOT：bin/bshost 是 Windows PE（WSL interop
# 下 PE 不认 /mnt/e/... 形式的绝对路径，相对路径由它自己在 Windows CWD 下解析）；
# Windows python 下同样成立 —— 两端兼容。SRC/WANT 是 python 自己的文件 IO，无此限制。
HOST = "bin/bshost"
CASE = "tests/cases/gui_interact_graded.bs"
SRC = ROOT / "L6-app/gui/gui_app.bs"
WANT = (ROOT / "tests/expected/gui_interact_graded.out").read_text()

# (编号, 一句话, old, new)
MUTS = [
    # —— Esc 腿（§306 关 + §308 还原）——
    ("R1", "Esc 键码判反（27→28，Esc 腿整个死）",
     "        when e.key == 27:",
     "        when e.key == 28:"),
    ("R2", "Esc 不关反开（写口第二参 0→1）",
     "                gi_modal_set_open(gm, 0)\n                ga_modal_focus_restore(gm)",
     "                gi_modal_set_open(gm, 1)\n                ga_modal_focus_restore(gm)"),
    ("R3", "Esc 还原退化成清（§307 保守版回潮）",
     "                ga_modal_focus_restore(gm)",
     "                ga_focus_switch(0 as Ptr)"),

    # —— Tab 腿圈禁（§307）——
    ("R4", "环根替换失效（圈禁根换回整树）",
     "                    froot = gmt",
     "                    froot = root"),
    ("R5", "圈禁开关判反（modal open 反而不圈）",
     "                let gmt: Ptr = widget_modal_open_of(root)\n                when gmt != 0:\n                    froot = gmt",
     "                let gmt: Ptr = widget_modal_open_of(root)\n                when gmt == 0:\n                    froot = gmt"),
    ("R6", "Tab 吸入不记 opener（记账行删）",
     "                        when widget_in_subtree(GA_FOCUSED, gmt) == 0:\n                            GA_MODAL_OPENER = GA_FOCUSED",
     "                        when widget_in_subtree(GA_FOCUSED, gmt) == 0:"),
    ("R7", "Tab 记账守卫反转（圈外不记、圈内反记）",
     "when widget_in_subtree(GA_FOCUSED, gmt) == 0:",
     "when widget_in_subtree(GA_FOCUSED, gmt) == 1:"),

    # —— 意义键圈禁（§307）——
    ("R8", "圈禁不拦（blocked 永远置不上）",
     "                    blocked = 1\n                    GA_ROUTED = GA_ROUTED + 1",
     "                    GA_ROUTED = GA_ROUTED + 1"),
    ("R9", "圈禁吞键不计数（装配层吸收没入账）",
     "                    blocked = 1\n                    GA_ROUTED = GA_ROUTED + 1",
     "                    blocked = 1"),
    ("R10", "圈禁守卫反转（圈外照派、圈内反吞）",
     "when widget_in_subtree(GA_FOCUSED, gmk) == 0:",
     "when widget_in_subtree(GA_FOCUSED, gmk) == 1:"),
    ("R11", "圈禁开关判反（有浮层不圈、没浮层乱圈）",
     "            let gmk: Ptr = widget_modal_open_of(root)\n            when gmk != 0:\n                when widget_in_subtree(GA_FOCUSED, gmk) == 0:",
     "            let gmk: Ptr = widget_modal_open_of(root)\n            when gmk == 0:\n                when widget_in_subtree(GA_FOCUSED, gmk) == 0:"),

    # —— UP 腿遮罩关还原（§308）——
    ("R12", "遮罩还原的 rc 语义值判错（2→3）",
     "                    when rc == 2 && (*(cur as *Widget)).kind == WIDGET_MODAL:\n                        ga_modal_focus_restore(cur)",
     "                    when rc == 3 && (*(cur as *Widget)).kind == WIDGET_MODAL:\n                        ga_modal_focus_restore(cur)"),
    ("R13", "遮罩还原退化成清",
     "                        ga_modal_focus_restore(cur)",
     "                        ga_focus_switch(0 as Ptr)"),
    ("R14", "遮罩还原的 kind 判错（modal→button）",
     "when rc == 2 && (*(cur as *Widget)).kind == WIDGET_MODAL:",
     "when rc == 2 && (*(cur as *Widget)).kind == WIDGET_BUTTON:"),

    # —— restore 助手（§308）——
    ("R15", "读序颠倒复刻（先清账再读 op —— §308 自纠的那条真实突变）",
     "    let op: Ptr = GA_MODAL_OPENER\n    GA_MODAL_OPENER = 0 as Ptr",
     "    GA_MODAL_OPENER = 0 as Ptr\n    let op: Ptr = GA_MODAL_OPENER"),
    ("R16", "还原守卫反转（圈外还原、圈内不动）",
     "when widget_in_subtree(GA_FOCUSED, m) == 1:",
     "when widget_in_subtree(GA_FOCUSED, m) == 0:"),
    ("R17", "opener 可见判反（藏着的反而还原）",
     "when ov.visible != 0 as U8:",
     "when ov.visible == 0 as U8:"),
    ("R18", "还原变清（switch(op) → switch(0)）",
     "                    ga_focus_switch(op)",
     "                    ga_focus_switch(0 as Ptr)"),

    # —— enter 入口（§307/§308）——
    ("R19", "enter 不记 opener",
     "    when widget_in_subtree(prev, m) == 0:\n        GA_MODAL_OPENER = prev",
     "    when widget_in_subtree(prev, m) == 0:"),
    ("R20", "enter 记账守卫反转",
     "when widget_in_subtree(prev, m) == 0:",
     "when widget_in_subtree(prev, m) == 1:"),
    ("R21", "enter 不移焦点（switch(nxt) → switch(0)）",
     "    ga_focus_switch(nxt)\n    return 1",
     "    ga_focus_switch(0 as Ptr)\n    return 1"),

    # —— UP 腿基础 ——
    ("R22", "UP 配对判反（按在 A 抬在 B 也算）",
     "        when hit != 0 && hit == GA_DOWN_HIT:",
     "        when hit != 0 && hit != GA_DOWN_HIT:"),
    ("R23", "UP 吞掉不计数（路由账没入）",
     "                let rc: I32 = row.on_event(cur, ev)\n                when rc > 0:\n                    GA_ROUTED = GA_ROUTED + 1",
     "                let rc: I32 = row.on_event(cur, ev)\n                when rc > 0:"),

    # —— 预登记等价突变（防线不设判据，突变证明没证人 —— 登记不是漏判）——
    ("E1", "show_frame 不清 opener（悬空防线；现有判据下 G30 的 enter 会覆盖，无独立读点）",
     "    GA_FOCUSED = 0 as Ptr\n    GA_MODAL_OPENER = 0 as Ptr",
     "    GA_FOCUSED = 0 as Ptr"),
    ("E2", "restore 不结 opener 账（下次 enter 无条件覆盖，无独立读点）",
     "    let op: Ptr = GA_MODAL_OPENER\n    GA_MODAL_OPENER = 0 as Ptr",
     "    let op: Ptr = GA_MODAL_OPENER"),
    ("E3", "Esc 关浮层不置重画旗（状态变了不重画；G21 判据没有重画格）",
     "                gi_modal_set_open(gm, 0)\n                ga_modal_focus_restore(gm)\n                GA_NEEDS = 1",
     "                gi_modal_set_open(gm, 0)\n                ga_modal_focus_restore(gm)"),
]


def restore():
    """按字节还原。信号也要走这条路 —— timeout 发的 SIGTERM 默认直接终止进程，
    连 finally 都不跑，于是树里留下一套改到一半的实现（§55.8 实测教训）。"""
    if ORIG_BYTES is not None:
        SRC.write_bytes(ORIG_BYTES)


def preflight(txt: str):
    bad = [(cid, txt.count(old)) for cid, _d, old, _n in MUTS if txt.count(old) != 1]
    if bad:
        for cid, n in bad:
            print(f"{cid} ANCHOR-BAD count={n}")
        print(f"预检未过：{len(bad)}/{len(MUTS)} 条锚点在全文件不唯一 —— 停，一条也不跑")
        sys.exit(1)
    print(f"预检通过：{len(MUTS)} 条锚点全文件各唯一")


def run():
    orig = SRC.read_text()
    global ORIG_BYTES
    ORIG_BYTES = orig.encode()
    for sig in filter(None, (signal.SIGTERM, signal.SIGINT,
                             getattr(signal, 'SIGHUP', None))):
        signal.signal(sig, lambda *_: (restore(), sys.exit(130)))
    sha0 = hashlib.sha256(ORIG_BYTES).hexdigest()
    # 基线自检：开跑前门禁必须先绿，否则突变结果没有对照
    base = subprocess.run([HOST, CASE, "--run", "--quiet"], cwd=str(ROOT),
                          capture_output=True, text=True, encoding='utf-8',
                          errors='replace', timeout=300)
    if base.returncode != 0 or base.stdout != WANT:
        print("基线不绿 —— 先把门禁跑绿再谈突变")
        sys.exit(1)
    print(f"基线绿（fail=0，{len(WANT.splitlines())} 行）")
    preflight(orig)
    caught, raw, missed, abort = [], [], [], []
    for cid, desc, old, new in MUTS:
        mutated = orig.replace(old, new, 1)
        SRC.write_bytes(mutated.encode())
        try:
            p = subprocess.run([HOST, CASE, "--run", "--quiet"], cwd=str(ROOT),
                               capture_output=True, text=True, encoding='utf-8',
                               errors='replace', timeout=300)
            out = p.stdout
        finally:
            restore()
        if hashlib.sha256(SRC.read_bytes()).hexdigest() != sha0:
            print(f"{cid} RESTORE-MISMATCH —— 树里留了半套源码，停")
            sys.exit(2)
        reds = sorted({m.group(1) for m in re.finditer(r"^(G\d+) ok=0", out, re.M)})
        missing = len(WANT.splitlines()) - len(out.splitlines())
        if missing > 0 or p.returncode < 0:
            print(f"{cid} ABORT（少 {missing} 行 / rc={p.returncode}）—— 没跑到那一格，不算判住 :: {desc}")
            abort.append(cid)
        elif reds:
            print(f"{cid} CAUGHT {len(reds)} 格 {reds} :: {desc}")
            caught.append(cid)
        elif out != WANT:
            print(f"{cid} CAUGHT-RAW（只有遥测计数变了，没有一格判据发言）:: {desc}")
            raw.append(cid)
        else:
            print(f"{cid} MISSED（等价突变：现有判据下无证人）:: {desc}")
            missed.append(cid)
    print(f"还原校验通过（sha256 与开跑前一致）")
    print(f"账：CAUGHT {len(caught)} · CAUGHT-RAW {len(raw)} · 等价 {len(missed)} · ABORT {len(abort)}"
          + (f" · caught={caught}" if caught else "")
          + (f" · raw={raw}" if raw else "")
          + (f" · missed={missed}" if missed else "")
          + (f" · abort={abort}" if abort else ""))


run()
