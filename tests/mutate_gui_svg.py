#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""`gui_svg.bs` 全模块的突变表 —— gui_svg 门禁八案（§304）的突变靶登记，
§311 轮收 §304 的欠账：「独立突变表下一轮补」。一条突变 = 把某一处实现改掉，
看门禁里到底有没有一格 chk 报号。报号 = 那条判据真的被测着；只有 say/pr 的
数值行变了 = 那一格没证人；逐字节全同 = 等价突变。三类都必须写进 bug.md，
不许悄悄留着。

只改 L4 源码，每条突变跑完立刻按字节还原，还原前后各比一次 sha256，对不上
就当场炸停 —— 半套源码留在树里比一份红的门禁危险得多（§55.8 同款纪律）。
门禁本身（tests/cases/gui_svg.bs）一个字都不动。

与 mutate_gui_route.py 的差异：
⑴ 门禁是 gui_svg 而非 graded：报号行是 chk 失败的「tag 连印 0」单行形状
  （如 chk(100) 失败印 `1000`），且正常输出里本就有形如 `640` 的数值行 ——
  报号提取必须先对金标做 Counter 差集（只看**新增**行），再把 tag 限在
  [100,1548]（本门禁全部 chk 编号的范围，含 tag+1000 哨兵格）；
⑵ 分类主判据是进程退出码：main 末尾 `say(0)+say(G_BAD)`，G_BAD≠0 时
  return 1 —— rc==1 即有判据发言（CAUGHT）；rc==0 且逐字节全同 = 等价；
  rc==0 但数值行变了 = CAUGHT-RAW（只有遥测变，没有一格判据发言）；
  崩溃 / 未知退出码 / 缺行 = ABORT；
⑶ 八条**预登记等价突变**（E1–E8）故意放进表里：I64 防溢出 cap、装载侧
  w≤0 契约、gfx 失败 bad 汇总、四处纵深防御拒路（删掉后仍被下一道拒住）、
  sw 四舍五入（语料 sw 恒 2px）、stroke-width 白名单条目（正面语料无此
  属性、负路只验 rc 不验拒因）—— 用突变证明它们在现有判据下确实没有
  证人，这是登记，不是漏判。

跑法：`python tests/mutate_gui_svg.py`（29 条，约 2–3 分钟，每条几秒）。
"""
import hashlib
import re
import signal
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# HOST/CASE 用**相对路径** + subprocess cwd=ROOT：bin/bshost 是 Windows PE（WSL interop
# 下 PE 不认 /mnt/e/... 形式的绝对路径，相对路径由它自己在 Windows CWD 下解析）；
# Windows python 下同样成立 —— 两端兼容（§309 实测纪律）。SRC/WANT 是 python 自己
# 的文件 IO，无此限制。
HOST = "bin/bshost"
CASE = "tests/cases/gui_svg.bs"
SRC = ROOT / "L4-domain/gui/gui_svg.bs"
WANT = (ROOT / "tests/expected/gui_svg.out").read_bytes().decode("utf-8")

# (编号, 一句话, old, new)
MUTS = [
    # —— atan2（CORDIC vectoring）——
    ("S1", "预放大封死（下限条件恒真即 break —— s 恒 0，永不预放；首轮误设 2147483647 会被 s>=15 上限兜住，等价）",
     "        when m >= 32768:",
     "        when m >= 0:"),
    ("S2", "x<0,y≥0 象限还原删（PI-ang 变原样）",
     "            ang = SVG_ANG_PI - ang",
     "            ang = ang + 0"),
    ("S3", "x<0,y<0 象限还原符号错（−π−a 变 −π+a）",
     "            ang = 0 - ang - SVG_ANG_PI",
     "            ang = 0 - ang + SVG_ANG_PI"),
    ("S4", "轴向 y<0 返回符号翻（−π/2 变 +π/2）",
     "            return 0 - SVG_ANG_PI2",
     "            return SVG_ANG_PI2"),

    # —— sincos（旋转 CORDIC）——
    ("S5", "增益补偿 155→160（§304 手算错值回潮）",
     "const SVG_GAIN: I32 = 155",
     "const SVG_GAIN: I32 = 160"),
    ("S6", "q==2 象限折叠 cos 翻（−cos 变 +cos）",
     "    when q == 2:\n        co = 0 - cs",
     "    when q == 2:\n        co = cs"),
    ("S7", "归约上界 2π→π（大角归约错半圈）",
     "        when t < SVG_ANG_2PI:",
     "        when t < SVG_ANG_PI:"),

    # —— 数值扫描器 ——
    ("S8", "负号失效（neg 恒 0 —— '-2' 读成 2）",
     "        when sc0 == 45:\n            neg = 1\n            j = j + 1",
     "        when sc0 == 45:\n            neg = 0\n            j = j + 1"),
    ("S9", "「有点无小数位」拒放行（\"5.\" 变合法）",
     "    when saw_dot != 0 && fd == 0:",
     "    when saw_dot != 0 && fd == 0 && intv < 0:"),
    ("S10", "「全无数字」拒放行（\"abc\" 变合法）",
     "    when di == 0 && fd == 0:",
     "    when di == 0 && fd == 0 && intv < 0:"),
    ("S11", "定点绝对上限抬到 I32 边界（COORD_MAX 失效）",
     "    when total > SVG_COORD_MAX as I64:",
     "    when total > 2147483647 as I64:"),
    ("S12", "小数 8 位截断封死（fd<8 变 fd<0 —— 1.5 变 1）",
     "                when fd < 8:",
     "                when fd < 0:"),
    ("S13", "svg_num_to 尾判吞掉（\"1e3\" 变合法）",
     "    when j != ve:\n        return 0 - 1",
     "    when j != ve:\n        j = ve"),

    # —— 白名单（元素/命令/属性名）——
    ("S14", "元素白名单删 circle 条目",
     '    when svg_sub_is(p, s, l, "circle" as Ptr) != 0:',
     '    when svg_sub_is(p, s, l, "circle" as Ptr) != 0 && l > 999999:'),
    ("S15", "命令表删大写 Z（闭合命令死）",
     "c == 65 || c == 97 || c == 90 || c == 122:",
     "c == 65 || c == 97 || c == 122:"),
    ("S16", "属性名字符集删数字段（x1/y1/x2/y2 扫成 x/y —— §304 T1 缺陷镜像）",
     "                when (nc2 >= 97 && nc2 <= 122) || nc2 == 45 || (nc2 >= 48 && nc2 <= 57):",
     "                when (nc2 >= 97 && nc2 <= 122) || nc2 == 45:"),

    # —— 片段解析负路 ——
    ("S17", "「属性不在册」拒失效（opacity 类放行）",
     "            when av == 0:",
     "            when av == 0 && anl > 999999:"),

    # —— paint ——
    ("S18", "fill 旗判反（要填充的不填、不填的反填）",
     "            when sf != 0:",
     "            when sf == 0:"),
    ("S19", "stroke 旗判反（要描边的不描、不描的反描）",
     "            when ss2 != 0:",
     "            when ss2 == 0:"),
    ("S20", "视口右缘内收 4px（墨越缘证人缺失探针）",
     "            gfx_set_viewport(img, ctx, dx, dy, dx + gm.w - 1, dy + gm.h - 1)",
     "            gfx_set_viewport(img, ctx, dx, dy, dx + gm.w - 5, dy + gm.h - 1)"),
    ("S21", "free 清零失效（memset 长度 0 —— 案 6 幂等格的证人）",
     "    ptr_memset(g, 0, SVG_GEOM_SIZE as U64)",
     "    ptr_memset(g, 0, 0 as U64)"),

    # —— 预登记等价突变（防线不设判据 / 纵深防御，突变证明没证人 —— 登记不是漏判）——
    ("E1", "整数积 cap 删（I64 防溢出防线；语料无 19 位数字，无证人）",
     "        when intv > 2097152 as I64:\n            return SvgNum { idx: 0 - 1, v: 0 }",
     "        when intv < 0 as I64:\n            return SvgNum { idx: 0 - 1, v: 0 }"),
    ("E2", "paint 拒 w≤0 删一半（装载侧契约；门禁扮演装载侧但没测拒绝路径）",
     "    when gm.w <= 0 || gm.h <= 0 || gm.segs == 0 as Ptr || gm.seg_n <= 0:",
     "    when gm.h <= 0 || gm.segs == 0 as Ptr || gm.seg_n <= 0:"),
    ("E3", "paint bad 汇总删（gfx 内部失败兜底；门禁全是合法几何）",
     "    when bad != 0:\n        return GUI_ERR_SURFACE\n    return total",
     "    return total"),
    ("E4", "开放标签拒失效（纵深：anl=0 路径同 rc 拒住）",
     "            when ac == 62:\n                rc = GUI_ERR_SURFACE        # 语料全自闭合；开放标签是没见过的结构\n                break",
     "            when ac == 62 && i < 0:\n                rc = GUI_ERR_SURFACE        # 语料全自闭合；开放标签是没见过的结构\n                break"),
    ("E5", "引号没收口拒降级静默（负路无此格）",
     "                when i >= n:\n                    rc = GUI_ERR_SURFACE    # 引号没收口\n                    break",
     "                when i >= n:\n                    break"),
    ("E6", "「属性名后没有 '='」拒失效（负路无此格）",
     "            when hub_ptr_read_u8(ptr_add(text, i)) != 61:\n                rc = GUI_ERR_SURFACE        # 属性名后没有 '='\n                break",
     "            when hub_ptr_read_u8(ptr_add(text, i)) != 61 && anl > 999999:\n                rc = GUI_ERR_SURFACE        # 属性名后没有 '='\n                break"),
    ("E7", "sw 四舍五入退化截断（(sww+128)>>8 → sww>>8；语料 sw 恒 512 定点，两式同值）",
     "                let wd: I32 = (sww + 128) >> 8      # 设备像素（1:1 变换下 = 单位宽四舍五入）",
     "                let wd: I32 = sww >> 8      # 设备像素（截断版）"),
    ("E8", "属性白名单删 stroke-width 条目（正面语料无此属性；负路 538/540 只验 rc 不验拒因）",
     '    when svg_sub_is(p, s, l, "stroke-width" as Ptr) != 0:\n        return SVG_A_SW',
     '    when svg_sub_is(p, s, l, "stroke-width" as Ptr) != 0 && l > 999999:\n        return SVG_A_SW'),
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


def fail_tags(out: str):
    """报号提取：与金标做 Counter 差集，新增行里形状为「3-4 位数字连印 0」的
    行视作 chk 失败行，tag 限在 [100,1548]（本门禁全部 chk 编号，含 tag+1000
    哨兵格）。正常输出里的数值行（如 640）要么不在差集里、要么 tag 解析后
    不足 3 位被排除。"""
    extra = Counter(out.splitlines()) - Counter(WANT.splitlines())
    tags = set()
    for line in extra:
        m = re.match(r"^(\d{3,4})0$", line)
        if m:
            tag = int(m.group(1))
            if 100 <= tag <= 1548:
                tags.add(tag)
    return sorted(tags)


def run():
    global ORIG_BYTES
    ORIG_BYTES = SRC.read_bytes()
    orig = ORIG_BYTES.decode("utf-8")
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
        SRC.write_bytes(mutated.encode("utf-8"))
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
        tags = fail_tags(out)
        missing = len(WANT.splitlines()) - len(out.splitlines())
        if missing > 0 or p.returncode < 0 or p.returncode > 1:
            print(f"{cid} ABORT（少 {missing} 行 / rc={p.returncode}）—— 没跑到那一格，不算判住 :: {desc}")
            abort.append(cid)
        elif p.returncode == 1:
            print(f"{cid} CAUGHT {len(tags)} 格 {tags} :: {desc}")
            caught.append(cid)
        elif out != WANT:
            print(f"{cid} CAUGHT-RAW（只有遥测数值变了，没有一格判据发言）:: {desc}")
            raw.append(cid)
        else:
            print(f"{cid} MISSED（预登记等价：现有判据下无证人）:: {desc}")
            missed.append(cid)
    print(f"还原校验通过（sha256 与开跑前一致）")
    print(f"账：CAUGHT {len(caught)} · CAUGHT-RAW {len(raw)} · 等价 {len(missed)} · ABORT {len(abort)}"
          + (f" · caught={caught}" if caught else "")
          + (f" · raw={raw}" if raw else "")
          + (f" · missed={missed}" if missed else "")
          + (f" · abort={abort}" if abort else ""))


ORIG_BYTES = None
run()
