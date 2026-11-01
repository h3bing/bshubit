#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""`gui_surface.bs` 里「选择组」那一块（案 21 / 案 22：radio_group / check_group）的突变表。
一条突变 = 把那一块里的某一处判据改掉，看门禁里到底有没有**一格 chk 因此报号**。
报号 = 那条判据真的被测着；只有印出来的数值变了 = 那一格没证人；什么都不变 = 等价突变。
三类都必须写进 bug.md，不许悄悄留着。跑完的账在 bug.md §55.8（24 CAUGHT + 1 ABORT）。

只改 L4 源码，每条突变跑完立刻按字节还原，还原前后各比一次 sha256，对不上就当场炸停 ——
半套源码留在树里比一份红的门禁危险得多。门禁本身（tests/cases/*.bs）一个字都不动。

三处这一族踩过的坑，跑具里各有一道锁：
⑴ **锚点必须在窗口内唯一**，不是在全文件唯一 —— 两件 draw 的守卫段有逐字相同的那几行。
⑵ **窗口按函数名定位，不按行号，且开跑前先验一遍锚** —— 注释加两行就会让所有行号漂，
    漂了必须有声音（本轮就是这么把 G11 跳了一跑的）。起点取 `gui_group_sel_index`
    （那一块的第一行），终点取 `check_group` 那一次 `gui_group_marks_paint` 调用
    —— 它是这块的最后一行，也是**两条槽各自那次调用里唯一的一条**，两块不会互相抢锚。
    预检（`preflight`）在第一条突变之前把 25 个锚全查一遍：0 次 = 实现被重构过，
    多次 = 改的不是我想改的那一处，两种都当场停，而不是跑完 8 分钟再报一排 ANCHOR-BAD。
⑶ **ABORT 不是 CAUGHT** —— 少掉的行单独记一类（G20 走的是语言自己的 `>> 64` 陷阱，
    见 §55.6：它证明容量那一判是定义域边界，但没有任何一格为它报过号）。
⑷ **被杀也要还原** —— SIGTERM/SIGINT/SIGHUP 各挂一个按字节还原的句柄：`finally` 只覆盖
    异常路径，不覆盖「外面等不及把你停了」。本轮就是这么在源码里留下一版窄化比较，
    下一跑把它当基线读的（`timeout 60 … | head -3` 那一跑）。

跑法：`python3 tests/mutate_gui_group.py`（默认 bshost，约 8 分钟）。
"""
import hashlib
import signal
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOST = ROOT / "bin" / "bshost"
SRC = ROOT / "L4-domain/gui/gui_surface.bs"
CASE = ROOT / "tests/cases/gui_render_headless.bs"
WANT = (ROOT / "tests/expected/gui_render_headless.out").read_text()

WIN_HEAD = "fn gui_group_sel_index("
WIN_TAIL = "    return gui_group_marks_paint(dst, w, sty, gui_group_sel_bit)"


def window(lines):
    """返回 (起, 止)（1-based，含头不含尾的下一行）—— 按函数名与收尾定位，不按行号。"""
    head = next(i for i, l in enumerate(lines) if l.startswith(WIN_HEAD))
    tail = next(i for i, l in enumerate(lines[head:], start=head) if l.rstrip("\n") == WIN_TAIL)
    return head, tail + 1

# (编号, 一句话, old, new)
MUTS = [
    # —— 配色 ——
    ("G1", "环取 accent、心取 border（两色对调）",
     """                gfx_set_pen(ctx, hub_color_unpack_rgba(s.border))
                gfx_set_width(ctx, s.border_w as I32)""",
     """                gfx_set_pen(ctx, hub_color_unpack_rgba(s.accent))
                gfx_set_width(ctx, s.border_w as I32)"""),
    ("G2", "心取 border（面上那一点墨换色，计数尺看不见）",
     """                gfx_set_pen(ctx, hub_color_unpack_rgba(s.accent))
                gfx_fill_path(img, ctx, q)""",
     """                gfx_set_pen(ctx, hub_color_unpack_rgba(s.border))
                gfx_fill_path(img, ctx, q)"""),

    # —— 两条「哪一项算选中」的谓词 ——
    ("G3", "单选比较先窄化成 I32（2^32+1 假装等于 1）",
     """fn gui_group_sel_index(sel: I64, i: I32) -> I32:
    when sel != i as I64:""",
     """fn gui_group_sel_index(sel: I64, i: I32) -> I32:
    when sel as I32 != i:"""),
    ("G4", "位图不判符号（-1 画成全选）",
     """    when sel < 0:
        return 0
    when ((sel >> (i as I64)) & 1) == 0:""",
     """    when ((sel >> (i as I64)) & 1) == 0:"""),
    ("G16", "单选槽接到位图谓词（v=1 点成第 0 项）",
     """    return gui_group_marks_paint(dst, w, sty, gui_group_sel_index)""",
     """    return gui_group_marks_paint(dst, w, sty, gui_group_sel_bit)"""),
    ("G17", "多选槽接到序号谓词（v=5 变成越界）",
     """    return gui_group_marks_paint(dst, w, sty, gui_group_sel_bit)""",
     """    return gui_group_marks_paint(dst, w, sty, gui_group_sel_index)"""),

    # —— 序号跟谁 ——
    ("G5", "编号跟可见序走（隐藏一项，后面的全往前挪）",
     """        i = i + 1
        child = cv.next""",
     """        when cv.visible != 0:
            i = i + 1
        child = cv.next"""),
    ("G21", "隐藏的子照画（visible 这一判没了）",
     """        when cv.visible != 0:""",
     """        when 1 != 0:"""),

    # —— 环的有无 / 粗细 ——
    ("G6", "border_w == 0 也描环（『零环是合法主题』作废）",
     """            when s.border_w != 0:""",
     """            when 1 != 0:"""),
    ("G7", "环只在 border_w > 254 时才画（这一格的产地读错了人）",
     """            when s.border_w != 0:""",
     """            when s.border_w > 254:"""),
    ("G22", "环的粗细不取样式那一格，写常数 1",
     """                gfx_set_width(ctx, s.border_w as I32)""",
     """                gfx_set_width(ctx, 1)"""),

    # —— 形状分岔 ——
    ("G24", "round 恒 1（两件都是圆，尺⑺的两半塌一半）",
     """    let round: I32 = 0
    when v.kind == WIDGET_RADIO_GROUP:
        round = 1""",
     """    let round: I32 = 1"""),
    ("G25", "round 恒 0（两件都是方）",
     """    let round: I32 = 0
    when v.kind == WIDGET_RADIO_GROUP:
        round = 1""",
     """    let round: I32 = 0"""),
    ("G15", "心半径 = 环半径（点变成整枚标记实心）",
     """    let ri: I32 = d / 4""",
     """    let ri: I32 = r"""),

    # —— 标记落在哪 ——
    ("G13", "标记压在父盒左沿（位置不跟子盒）",
     """            let cx: I32 = cv.box_x - r""",
     """            let cx: I32 = v.box_x - r"""),
    ("G14", "标记画进子盒里（右沿越过那条左边线）",
     """            let cx: I32 = cv.box_x - r""",
     """            let cx: I32 = cv.box_x + r"""),
    ("G23", "垂直中心跟父盒不跟子盒（三枚标记叠成一行）",
     """            let cy: I32 = cv.box_y + cv.box_h / 2""",
     """            let cy: I32 = v.box_y + v.box_h / 2"""),
    ("G12", "不设视口（出盒的那一列没人裁）",
     """    gfx_set_viewport(img, ctx, v.box_x, v.box_y,
        v.box_x + v.box_w - 1, v.box_y + v.box_h - 1)
    let i: I32 = 0""",
     """    let i: I32 = 0"""),

    # —— 守卫与码 ——
    ("G8", "单选少一条 line_px 守卫（0 也照画）",
     """    when s.line_px as I32 <= 0:
        return GUI_ERR_STYLE
    let ib: GuiInner
    let rc: I32 = gui_inner_box(w, sty, &ib as Ptr)
    when rc != GUI_ERR_OK:
        return rc
    let img: HubImage = *(dst as *HubImage)
    gui_face_paint(img, v.box_x, v.box_y, v.box_x + v.box_w, v.box_y + v.box_h, sty)
    return gui_group_marks_paint(dst, w, sty, gui_group_sel_index)""",
     """    let ib: GuiInner
    let rc: I32 = gui_inner_box(w, sty, &ib as Ptr)
    when rc != GUI_ERR_OK:
        return rc
    let img: HubImage = *(dst as *HubImage)
    gui_face_paint(img, v.box_x, v.box_y, v.box_x + v.box_w, v.box_y + v.box_h, sty)
    return gui_group_marks_paint(dst, w, sty, gui_group_sel_index)"""),
    ("G18", "单选没样式出的是 -209 而不是 -205（两把扳手抢同一格）",
     """    when (*(w as *Widget)).kind != WIDGET_RADIO_GROUP:
        return GUI_ERR_ARG
    let sty: Ptr = gui_style_for(w)
    when sty == 0:
        return GUI_ERR_THEME""",
     """    when (*(w as *Widget)).kind != WIDGET_RADIO_GROUP:
        return GUI_ERR_ARG
    let sty: Ptr = gui_style_for(w)
    when sty == 0:
        return GUI_ERR_STYLE"""),
    ("G19", "单选的槽不认 kind（拿 label 调这一格也不吭声）",
     """    when (*(w as *Widget)).kind != WIDGET_RADIO_GROUP:
        return GUI_ERR_ARG
    let sty: Ptr = gui_style_for(w)
    when sty == 0:
        return GUI_ERR_THEME""",
     """    when 0 != 0:
        return GUI_ERR_ARG
    let sty: Ptr = gui_style_for(w)
    when sty == 0:
        return GUI_ERR_THEME"""),

    # —— 载体容量 ——
    ("G9", "容量判到 63 为止（64 这一格还够却被拒）",
     """    when gui_group_children(w) > 64:""",
     """    when gui_group_children(w) >= 64:"""),
    ("G10", "超容量回 0（位宽不够当没看见）",
     """        return GUI_ERR_OPTION""",
     """        return GUI_ERR_OK"""),
    ("G11", "容量判挪到铺脸之后（坏输入留下半张图）",
     """    when gui_group_children(w) > 64:                 # 不只「画错一位」：放行则第 65 项落到 `>> 64`，语言没有定义
        return GUI_ERR_OPTION
    let img: HubImage = *(dst as *HubImage)
    gui_face_paint(img, v.box_x, v.box_y, v.box_x + v.box_w, v.box_y + v.box_h, sty)""",
     """    let img: HubImage = *(dst as *HubImage)
    gui_face_paint(img, v.box_x, v.box_y, v.box_x + v.box_w, v.box_y + v.box_h, sty)
    when gui_group_children(w) > 64:
        return GUI_ERR_OPTION"""),
    ("G20", "计数只数可见的孩子（藏一项就少一格容量）",
     """        n = n + 1
        kid = (*(kid as *Widget)).next""",
     """        n = n + 1
        when (*(kid as *Widget)).visible == 0:
            n = n - 1
        kid = (*(kid as *Widget)).next"""),
]


def load_tags():
    """门禁里所有 `chk(<tag>, ...)` 的 tag —— 用来把「某格报号」与「印出来的数值变了」分开。
    `chk` 失败时打的是 `<tag>` 紧跟 `0`（`hub_print_int` 不分隔），所以报号行长成 "21920"。"""
    txt = CASE.read_text()
    return {int(m) for m in __import__("re").findall(r"chk\((\d+),", txt)}


TAGS = load_tags()


def red_lines(out: str, rc: int):
    """返回 (报号的 chk 格, 多出的数值行, 少掉的行数)。少掉的行 = 这一跑被截断/中止，
    它不是「判住了」，是「跑不到那一格」，必须单独记。"""
    a = out.splitlines()
    b = WANT.splitlines()
    tags, raw = [], []
    for ln in a:
        if ln in b and a.count(ln) == b.count(ln):
            continue
        t = ln.split()[0] if ln.split() else ""
        if t.isdigit() and int(t) % 10 == 0 and int(t) // 10 in TAGS:
            tags.append(int(t) // 10)
        else:
            raw.append(ln)
    missing = len(b) - len(a)
    return sorted(set(tags)), raw, missing, rc


ORIG_BYTES = None


def restore():
    """按字节还原。信号也要走这条路 —— `timeout` 发的 SIGTERM 默认直接终止进程，
    连 `finally` 都不跑，于是树里留下一套改到一半的实现（本轮实测：G3 的那一版
    窄化比较就是这么留在源码里、下一跑把它当成「基线」读的）。"""
    if ORIG_BYTES is not None:
        SRC.write_bytes(ORIG_BYTES)


def preflight(win: str):
    bad = [(cid, win.count(old)) for cid, _d, old, _n in MUTS if win.count(old) != 1]
    if bad:
        for cid, n in bad:
            print(f"{cid} ANCHOR-BAD count={n}")
        print(f"预检未过：{len(bad)}/{len(MUTS)} 条锚点在窗口里不唯一 —— 停，一条也不跑")
        sys.exit(1)
    print(f"预检通过：{len(MUTS)} 条锚点在窗口内各唯一")


def run():
    orig = SRC.read_text()
    global ORIG_BYTES
    ORIG_BYTES = orig.encode()
    for sig in filter(None, (signal.SIGTERM, signal.SIGINT,
                             getattr(signal, 'SIGHUP', None))):
        signal.signal(sig, lambda *_: (restore(), sys.exit(130)))
    sha0 = hashlib.sha256(orig.encode()).hexdigest()
    lines = orig.splitlines(keepends=True)
    w0, w1 = window(lines)
    win = "".join(lines[w0:w1])
    preflight(win)
    for cid, desc, old, new in MUTS:
        n = win.count(old)
        if n != 1:
            print(f"{cid} ANCHOR-BAD count={n} :: {desc}")
            continue
        mutated = win.replace(old, new, 1)
        SRC.write_bytes("".join(lines[:w0]) + mutated + "".join(lines[w1:]).encode('utf-8'))
        try:
            p = subprocess.run([str(HOST), str(CASE), "--run", "--quiet"],
                               capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300)
            out = p.stdout + p.stderr
        finally:
            restore()
        if hashlib.sha256(SRC.read_text().encode()).hexdigest() != sha0:
            print(f"{cid} RESTORE-MISMATCH —— 树里留了半套源码，停")
            sys.exit(2)
        tags, raw, missing, rc = red_lines(out, p.returncode)
        if missing > 0 or rc < 0:
            print(f"{cid} ABORT（少 {missing} 行 / rc={rc}）—— 这一跑没走到那一格，不算判住 :: {desc}")
            continue
        if tags:
            print(f"{cid} CAUGHT {len(tags)} 格 {tags}"
                  + (f"（另有 {len(raw)} 条数值行）" if raw else "") + f" :: {desc}")
        elif raw or missing != 0 or out != WANT:
            print(f"{cid} CAUGHT-RAW（只有印出来的数变了，没有一格 chk 报号）:: {desc}")
        else:
            print(f"{cid} MISSED :: {desc}")
    print("还原校验通过（sha256 与开跑前一致）")


run()
