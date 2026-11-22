#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""彩色腿这一刀的突变表（§318）：`hub_font_color`（CBDT/CBLC 数据腿）× `gui_fontset`
（挂链关口 + §八五 查询缓存）× `gui_fontset_draw`（像素端到端）三张考卷。

一条突变 = 把源码里的某一处判据改掉，看考卷里到底有没有**一格因此报号**：
  rc==1（G_BAD>0）即有判据发言 = CAUGHT（报号格写进账）；
  rc==0 但输出变了、没有一格报号 = CAUGHT-RAW（只有遥测数值变了）；
  rc==0 且逐字节全同 = 等价（预登记的纵深防御 / 语料不可达，登记不是漏判）；
  编译不过（E00） / 崩溃（rc<0） / 少行 = ABORT（没跑到那一格，不算判住）。

靶表四族：
  C1–C7  数据腿白名单与度量（hub_font_color 考卷：七条负路 + ppem 读口 + 像素锚）；
  E1–E6  预登记等价（纵深防御——考卷语料够不着，或下游有第二道闸）；
  A1–A6  attach 关口（同尺度 / 显式换腿 / 解析坏 / null 指针 / ppem 无表 / 登记写格）；
  K1–K11 缓存与克隆（撤腿不清 / 逐槽归还 / 逐出先还 / cursor 环形 / 命中读格 /
         克隆交出 / 三处计数 / 缓存建不出来）；
  B1–B7  落墨（基线号 / 落点列 / 混色门槛 / 现解现放 / blit 计数 / 彩腿分支 / 桌面分支）。

只改源码，每条跑完立刻按字节还原，还原后比 sha256，对不上就当场炸停——
半套源码留在树里比一份红的门禁危险得多。三张考卷（tests/cases/*.bs）一个字都不动。

锚点按**子串唯一**预检：0 次 = 实现被重构过，多次 = 改的不是我想改的那一处，都当场停。

跑法：`python3 tests/mutate_font_color.py`（约 5 分钟）。
"""
import hashlib
import os
import re
import signal
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOST = os.environ.get("BSCC", str(ROOT / "bin" / "bshost"))

COLOR_SRC = ROOT / "L4-domain/font/hub_font_color.bs"
FSET_SRC = ROOT / "L4-domain/gui/gui_fontset.bs"

# 门禁名 → (被改的那份源码, 考卷, 期望)。同一份 gui_fontset.bs 对两张考卷：
# 挂链与缓存的判点在 gui_fontset，落墨像素的判点在 gui_fontset_draw。
GATES = {
    "hub_font_color": (COLOR_SRC, ROOT / "tests/cases/hub_font_color.bs",
                       ROOT / "tests/expected/hub_font_color.out"),
    "gui_fontset": (FSET_SRC, ROOT / "tests/cases/gui_fontset.bs",
                    ROOT / "tests/expected/gui_fontset.out"),
    "gui_fontset_draw": (FSET_SRC, ROOT / "tests/cases/gui_fontset_draw.bs",
                         ROOT / "tests/expected/gui_fontset_draw.out"),
}

# (编号, 门禁, 源码里的旧片段, 换成的新片段, 这一条在问什么)
MUTS = [
    # ---- C：数据腿（hub_font_color 考卷）——白名单与度量，七条负路的另一端 ----
    ("C1", "hub_font_color",
     "    when hub_ttf_be32_at(t, cblc) != 196608:                  # version 0x00030000\n        return g",
     "    when 0 == 1:                                              # MUT: version 白名单撤\n        return g",
     "CBLC version 白名单撤（0x00020000 也收）—— 考卷负路③的 version 格"),
    ("C2", "hub_font_color",
     "    when hub_ttf_be16_at(t, sub) != 1:                        # indexFormat 1\n        return g",
     "    when 0 == 1:                                              # MUT: indexFormat 白名单撤\n        return g",
     "indexSubTable format 3 放行（变长 codeOffset 不在第一版）—— 负路⑤"),
    ("C3", "hub_font_color",
     "    when hub_ttf_be16_at(t, sub + 2) != 17:                   # imageFormat 17（PNG 小图）\n        return g",
     "    when 0 == 1:                                              # MUT: imageFormat 白名单撤\n        return g",
     "imageFormat 1（raw bitplane）放行 —— 负路⑥"),
    ("C4", "hub_font_color",
     "        when gid >= gs && gid <= ge:\n            rec = r\n            break",
     "        when gid >= gs:\n            rec = r\n            break",
     "strike 不再看 endGlyph（不覆盖的 gid 拿后面 strike 的数据）—— 负路④"),
    ("C5", "hub_font_color",
     "    when plen <= 0 || plen > rec_len - 9:\n        return g",
     "    when plen < 0:\n        return g",
     "PNG dataLen 越出记录尾不拦（解码器吃到邻表字节）—— 负路⑦"),
    ("C6", "hub_font_color",
     "    g.bearing_x = bx\n    g.bearing_y = by",
     "    g.bearing_x = bx\n    g.bearing_y = bx",
     "bearing_y 读成 bearing_x（度量接线错一格）—— 正路度量格"),
    ("C7", "hub_font_color",
     "    return hub_ttf_byte(t, cblc + 8 + 44)",
     "    return 0",
     "ppem 读口交 0（挂链侧同尺度关口全拒）—— 考卷②的 ppem 格"),
    # ---- E：预登记等价（纵深防御 / 语料不可达 —— 登记不是漏判）----
    ("E1", "hub_font_color",
     "    let gid: I32 = hub_ttf_char_to_gid(t, ch)\n    when gid <= 0:\n        return g",
     "    let gid: I32 = hub_ttf_char_to_gid(t, ch)\n    when gid < 0:\n        return g",
     "gid=0（.notdef）放行：offsetArray 的 gid0 平台 [0,0) 零长照样空手回 —— 下游闸挡住，语料分不出"),
    ("E2", "hub_font_color",
     "    when o2 <= o1:\n        return g",
     "    when o2 < o1:\n        return g",
     "零长记录（o2==o1）放行：metrics/plen 读到邻表字节，plen > rec_len-9 的闸在下游挡住 —— 纵深防御"),
    ("E3", "hub_font_color",
     "    let ns: I32 = hub_ttf_be32_at(t, cblc + 4)                # numSizes\n    when ns <= 0:\n        return g",
     "    let ns: I32 = hub_ttf_be32_at(t, cblc + 4)                # numSizes\n    when ns < 0:\n        return g",
     "numSizes=0 放行：strike 扫描一圈空手回 —— 语料无零 strike 字体"),
    ("E4", "hub_font_color",
     "    when hub_ttf_ok(t) == 0:\n        return g",
     "    when 0 == 1:\n        return g",
     "坏 ttf 不拦：考卷素材全是解析过的 ttf（坏件在 attach 关口已拒）—— 纵深防御"),
    ("E5", "hub_font_color",
     "    when (im.width as I32) <= 0 || (im.height as I32) <= 0:",
     "    when 0 == 1:",
     "零尺寸位图不拦：语料无零尺寸 PNG（解码器侧另有 png_dims 突变表）—— 纵深防御"),
    ("E6", "hub_font_color",
     "    when imgp == 0 as Ptr:\n        return g                                              # 不是本解码器读得开的 PNG",
     "    when 0 == 1:\n        return g                                              # 不是本解码器读得开的 PNG",
     "png_decode 失败不拦：C5 在场时语料没有能走到解码又解不开的流 —— 不可达"),
    # ---- A：attach 关口（gui_fontset 考卷，案 17 的四条负路与登记）----
    ("A1", "gui_fontset",
     "    when tp == 0:\n        return TEXT_ERR_ARG",
     "    when 0 == 1:\n        return TEXT_ERR_ARG",
     "null 指针放行（下一行解引用即崩）—— 案 17 的 1702"),
    ("A2", "gui_fontset",
     "    when v.col_ttf != 0 as Ptr:\n        return TEXT_ERR_ARG                                        # 已挂：换腿先撤",
     "    when 0 == 1:                                               # MUT: 显式换腿撤\n        return TEXT_ERR_ARG",
     "已挂再挂放行（静默换腿搅账）—— 案 17 的 1712"),
    ("A3", "gui_fontset",
     "    when pp != (v.size_px as I32):\n        return TEXT_ERR_ARG                                        # 尺度不合（fs_conforms 同一句话）",
     "    when 0 == 1:                                               # MUT: 同尺度关口撤\n        return TEXT_ERR_ARG",
     "同尺度关口撤（ppem 128 的 Noto 收进 16px 链）—— 案 17 的 1707"),
    ("A4", "gui_fontset",
     "    when hub_ttf_ok(*(tp as *HubTtf)) == 0:\n        return TEXT_ERR_ARG",
     "    when 0 == 1:\n        return TEXT_ERR_ARG",
     "ttf 解析坏也收（下一问在坏表上查）—— 案 17 的 1708"),
    ("A5", "gui_fontset",
     "    when pp <= 0:\n        return TEXT_ERR_ARG                                        # 无 CBLC/strike，不是彩色字体",
     "    when pp < 0:\n        return TEXT_ERR_ARG                                        # 无 CBLC/strike，不是彩色字体",
     "无 CBLC 的 ttf 也收成彩腿（ppem=0 记进视图）—— 考卷语料无此类字体（预登记等价）"),
    ("A6", "gui_fontset",
     "    v.col_ttf = tp\n    v.col_ppem = pp",
     "    v.col_ttf = tp\n    v.col_ppem = 0",
     "attach 登记不写 ppem 格（读口回 0）—— 案 17 的 1710"),
    # ---- K：缓存与克隆（gui_fontset 考卷，案 18 的 col_decodes 全序列 + 案 17 证人）----
    ("K1", "gui_fontset",
     "    fs_cache_drop(h)                                     # 缓存只随彩腿存在：撤腿即清（显式换腿纪律的另一半）",
     "    # MUT: 撤腿不清缓存",
     "detach 不清缓存（换腿后旧腿的像素还在缓存里）—— 案 18 的 1837（再挂真现解 7）"),
    ("K2", "gui_fontset",
     "            when img != 0 as Ptr:\n                hub_image_free(*(img as *HubImage))\n                hub_free(img)",
     "            when 0 == 1:\n                hub_image_free(*(img as *HubImage))\n                hub_free(img)",
     "detach 逐槽归还撤（泄漏，无别名无崩溃）—— 泄漏类靶无行为证人（预登记等价）"),
    ("K3", "gui_fontset",
     "    when old != 0 as Ptr:\n        hub_image_free(*(old as *HubImage))\n        hub_free(old)",
     "    when 0 == 1:\n        hub_image_free(*(old as *HubImage))\n        hub_free(old)",
     "逐出不还旧图（泄漏，槽被覆盖无别名）—— 泄漏类靶无行为证人（预登记等价）"),
    ("K4", "gui_fontset",
     "    ptr_write_i32(ptr_add(c, 8), (cur + 1) % cap)",
     "    ptr_write_i32(ptr_add(c, 8), (cur + 1))",
     "cursor 不取模（第 5 次 put 写出槽区 32 字节）—— 案 18 的装填+逐出序列"),
    ("K5", "gui_fontset",
     "                adv: ptr_read_i32(ptr_add(c, e + 16)),",
     "                adv: ptr_read_i32(ptr_add(c, e + 20)),",
     "命中读格错位（advance 读到 bearing_y）—— 案 18 的 1814（合成格 sum12=21）"),
    ("K6", "gui_fontset",
     "                           hit.adv as U8, hit.by as I8)",
     "                           hit.by as U8, hit.adv as I8)",
     "命中写格 adv/by 互换（探测口的合成记录错格）—— 案 18 的 1814"),
    ("K7", "gui_fontset",
     "        return fs_color_img_clone(hit.img)                       # 克隆交出，缓存留原件",
     "        return hit.img                                           # MUT: 借用冒充交出",
     "color_image 交借用（调用方两步 free 后缓存里是悬垂指针）—— 案 17/18 的释放后序列"),
    ("K8", "gui_fontset",
     "        return 0 as Ptr\n    v.col_decodes = v.col_decodes + 1",
     "        return 0 as Ptr",
     "读口现解不计数（col_decodes 缺一腿）—— 案 18 的 1806/1811"),
    ("K9", "gui_fontset",
     "        return 1                                                   # 无位图（码点不在/素材坏）= 不覆盖\n    v.col_decodes = v.col_decodes + 1",
     "        return 1                                                   # 无位图（码点不在/素材坏）= 不覆盖",
     "探测口现解不计数（col_decodes 缺一腿）—— 案 17 的 1750/1751（首问现解 1）"),
    ("K10", "gui_fontset",
     "fn fs_cache_create() -> Ptr:\n    let c: Ptr = ptr_calloc(1 as U64, FS_CACHE_SIZE as U64)",
     "fn fs_cache_create() -> Ptr:\n    let c: Ptr = 0 as Ptr",
     "缓存建不出来（退旧语义现解现放，正确性不变、账变）—— 案 18 的 1811（每问都现解）"),
    ("K11", "gui_fontset",
     "            hub_image_set_pixel_color(d, sx as U32, sy as U32,\n                hub_image_pixel_color(s, sx as U32, sy as U32))",
     "            hub_image_set_pixel_color(d, sx as U32, sy as U32,\n                hub_image_pixel_color(d, sx as U32, sy as U32))",
     "克隆自抄（交出的是空图）—— 案 17 的 1736（像素逐格 = pat）"),
    # ---- B：落墨（gui_fontset_draw 考卷，像素端到端）----
    ("B1", "gui_fontset_draw",
     "    let gy0: I32 = baseline - byv",
     "    let gy0: I32 = baseline + byv",
     "彩腿基线号反（顶沿跑到基线下方）—— 案 1 的 ❤ 像素逐格"),
    ("B2", "gui_fontset_draw",
     "                let dx: I32 = pen_x + i",
     "                let dx: I32 = pen_x + i + 1",
     "彩腿落点右移一格（列错位）—— 案 1 的 ❤ 像素逐格"),
    ("B3", "gui_fontset_draw",
     "        when slot == FS_COLOR_SLOT:",
     "        when 0 == 1:",
     "draw_text 的彩腿分支撤（4096 档号去问灰度图集 = 越界）—— 案 1 的 ❤ 像素"),
    ("B4", "gui_fontset_draw",
     "                    when (pc.a as I32) > 0:",
     "                    when (pc.a as I32) >= 0:",
     "透明像素也过混色（alpha=0 的 mix 应为零贡献）—— 门槛的纵深（预登记等价）"),
    ("B5", "gui_fontset_draw",
     "    when transient == 1:\n        hub_image_free(*(imgp as *HubImage))\n        hub_free(imgp)",
     "    when 0 == 1:\n        hub_image_free(*(imgp as *HubImage))\n        hub_free(imgp)",
     "现解现放腿不还图（泄漏；且缓存命中纪律下 transient 仅在分配断粮时可达）—— 预登记等价"),
    ("B6", "gui_fontset_draw",
     "            return TEXT_ERR_NOGLYPH\n        v.col_decodes = v.col_decodes + 1",
     "            return TEXT_ERR_NOGLYPH",
     "落墨口现解不计数（blit 的 miss 腿在「pick 必先装填」纪律下语料不可达）—— 预登记等价"),
]

TAG_LO, TAG_HI = 100, 1849          # 三张考卷全部 chk 编号域（含案 18 的 18xx）


def fail_tags(out: str, want: str):
    """报号提取：与金标做 Counter 差集，新增行里形状为「3-4 位数字连印 0」的
    行视作 chk 失败行。正常输出里的数值行要么不在差集里、要么解析后出界被排除。"""
    extra = Counter(out.splitlines()) - Counter(want.splitlines())
    tags = set()
    for line in extra:
        m = re.match(r"^(\d{3,4})0$", line)
        if m:
            tag = int(m.group(1))
            if TAG_LO <= tag <= TAG_HI:
                tags.add(tag)
    return sorted(tags)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


CUR = {}


def restore_all():
    for src, text in list(CUR.items()):
        Path(src).write_bytes(text.encode("utf-8"))
    CUR.clear()


def on_signal(*_a):
    restore_all()
    print("SIGNAL: 已按字节还原")
    sys.exit(3)


def run_gate(gate: str, want: str):
    _, case, _want_file = GATES[gate]
    try:
        proc = subprocess.run([HOST, str(case), "--run", "--quiet"],
                              capture_output=True, text=True, encoding='utf-8',
                              errors='replace', timeout=120, cwd=str(ROOT))
    except subprocess.TimeoutExpired:
        return ("CAUGHT", "超时（门禁跑到没有尽头的那条路上了）", "")
    out = proc.stdout + proc.stderr
    tags = fail_tags(proc.stdout, want)
    # 编译不过 = 这一格语言自己不让改（ABORT），既不是判据弱，也不许冒充「门禁杀了突变」
    if "E00" in out:
        first = out.strip().splitlines()[0] if out.strip() else ""
        return ("ABORT", first, "")
    if proc.returncode < 0:
        return ("ABORT", "exit %d（崩）" % proc.returncode, "")
    if proc.returncode != 0:
        return ("CAUGHT", "exit %d" % proc.returncode, ",".join(map(str, tags)))
    if out != want:
        if tags:
            return ("CAUGHT", "", ",".join(map(str, tags)))
        diff = next((i for i, (a, b) in enumerate(zip(out.splitlines(), want.splitlines()))
                     if a != b), -1)
        return ("CAUGHT-RAW", "第 %d 行变了但无格报号" % diff, "")
    return ("MISSED", "", "")


def preflight():
    bases = {}
    for src in {GATES[g][0] for (_, g, _, _, _) in MUTS}:
        bases[str(src)] = sha(src)
    bad = []
    for (mid, gate, old, _new, _q) in MUTS:
        src = GATES[gate][0]
        text = src.read_text()
        k = text.count(old)
        if k != 1:
            bad.append("%s: 锚点出现 %d 次（要 1 次）@ %s" % (mid, k, src.name))
    if bad:
        for b in bad:
            print("ANCHOR-BAD " + b)
        sys.exit(2)
    return bases


def main():
    for sig in filter(None, (signal.SIGTERM, signal.SIGINT,
                             getattr(signal, 'SIGHUP', None))):
        signal.signal(sig, on_signal)
    # 基线自检：三张考卷先各自跑绿，否则突变结果没有对照
    for gate, (_src, case, want_file) in GATES.items():
        want = want_file.read_text()
        base = subprocess.run([HOST, str(case), "--run", "--quiet"], cwd=str(ROOT),
                              capture_output=True, text=True, encoding='utf-8',
                              errors='replace', timeout=300)
        if base.returncode != 0 or base.stdout != want:
            print("基线不绿：%s —— 先把门禁跑绿再谈突变" % gate)
            sys.exit(1)
        print("基线绿：%s（%d 行）" % (gate, len(want.splitlines())))
    bases = preflight()
    tally = {"CAUGHT": 0, "CAUGHT-RAW": 0, "MISSED": 0, "ABORT": 0}
    for (mid, gate, old, new, why) in MUTS:
        src = GATES[gate][0]
        key = str(src)
        original = src.read_text()
        CUR[key] = original
        src.write_bytes(original.replace(old, new, 1).encode("utf-8"))
        try:
            want = GATES[gate][2].read_text()
            kind, note, tags = run_gate(gate, want)
        finally:
            src.write_bytes(original.encode("utf-8"))
            if sha(src) != bases[key]:
                print("RESTORE-FAIL %s @ %s" % (mid, src))
                sys.exit(4)
        CUR.clear()
        tally[kind] = tally.get(kind, 0) + 1
        print("%-10s %-4s %-17s %s" % (kind, mid, gate, why))
        if note:
            print("           %s" % note)
        if tags:
            print("           报号格：%s" % tags)
    print("=============================")
    print("CAUGHT=%(CAUGHT)d CAUGHT-RAW=%(CAUGHT-RAW)d 等价=%(MISSED)d ABORT=%(ABORT)d" % tally)
    return 0


if __name__ == "__main__":
    sys.exit(main())
