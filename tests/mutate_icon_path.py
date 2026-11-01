#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""图标这一刀的突变表：`gui_icon` + `hub_path` 两张门禁，加上「门牌 → 样式格 → 像素」那一条链，
再往后是 PNG 那一刀（`png.bs` × `png_filter` / `png_roundtrip`：四条滤波腿、三条数据长判据与 IHDR 定长那一判），
最后是 `hub_text`（与 `hub_path` 同构同病的那一份：柔性尾、两个空态、码点计数）。

一条突变 = 把 L4/L2 源码里的某一处判据改掉，看门禁里到底有没有**一格因此报号**。
报号或退出码非零 = CAUGHT（那条判据真被测着）；只有印出来的数值变了但门禁照绿 = MISSED；
编译不过 = ABORT（这一格语言自己不让改，不是判据弱）。

链上那几条（T*/S*）问的是同一句话的两个方向：样式里那一格**存的是问题**（「这张图在哪」），
不是答案（一块矩形）—— 于是「查库」与「盖矩形」必须分别有证人：查库那一步在 `gui_theme`
（铺样式时只问「库里有没有这一条」），查到的坐标只在 `gui_image_draw` 里现用一次。
把任何一步挪进另一步，红的就是这里，不是等热重载换了库才发现像素与门牌对不上。

只改源码，每条跑完立刻按字节还原，还原前后各比一次 sha256，对不上就当场炸停 ——
半套源码留在树里比一份红的门禁危险得多。两张考卷（tests/cases/*.bs）一个字都不动。

锚点按**子串唯一**预检：0 次 = 实现被重构过，多次 = 改的不是我想改的那一处，两种都当场停。

跑法：`python3 tests/mutate_icon_path.py`（默认 bshost，约三分半）。
"""
import hashlib
import os
import signal
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOST = os.environ.get("BSCC", str(ROOT / "bin" / "bshost"))

ICON_SRC = ROOT / "L4-domain/gui/gui_icon.bs"
PATH_SRC = ROOT / "L2-structure/hub_path.bs"
TEXT_SRC = ROOT / "L1-base/hub_text.bs"
THEME_SRC = ROOT / "L4-domain/gui/gui_theme.bs"
SURF_SRC = ROOT / "L4-domain/gui/gui_surface.bs"
FRAME_SRC = ROOT / "L4-domain/gui/gui_frame.bs"
PNG_SRC = ROOT / "L4-domain/codec/image/png.bs"

# 门禁名 → (被改的那份源码, 考卷, 期望)。同一份源码可以对不同考卷（`icon` 那一格的
# 两个消费者：主题文档与帧里的 `s`），同一个考卷也可以被不同源码的突变打到。
GATES = {
    "gui_icon": (ICON_SRC, ROOT / "tests/cases/gui_icon.bs", ROOT / "tests/expected/gui_icon.out"),
    "hub_path": (PATH_SRC, ROOT / "tests/cases/hub_path.bs", ROOT / "tests/expected/hub_path.out"),
    "hub_text": (TEXT_SRC, ROOT / "tests/cases/hub_text.bs", ROOT / "tests/expected/hub_text.out"),
    "gui_theme": (THEME_SRC, ROOT / "tests/cases/gui_theme.bs", ROOT / "tests/expected/gui_theme.out"),
    "image_draw": (SURF_SRC, ROOT / "tests/cases/gui_render_headless.bs",
                   ROOT / "tests/expected/gui_render_headless.out"),
    "theme_in_frame": (THEME_SRC, ROOT / "tests/cases/gui_render_headless.bs",
                       ROOT / "tests/expected/gui_render_headless.out"),
    "theme_gate": (FRAME_SRC, ROOT / "tests/cases/gui_render_theme.bs",
                   ROOT / "tests/expected/gui_render_theme.out"),
    # 同一份 `png.bs` 对两张考卷：滤波四条腿的判点在 `png_filter`，长度与截断的判点在 `png_roundtrip`。
    "png_filter": (PNG_SRC, ROOT / "tests/cases/png_filter.bs", ROOT / "tests/expected/png_filter.out"),
    "png_stored": (PNG_SRC, ROOT / "tests/cases/png_roundtrip.bs", ROOT / "tests/expected/png_roundtrip.out"),
}

# (编号, 门禁, 源码里的旧片段, 换成的新片段, 这一条在问什么)
MUTS = [
    # ---- gui_icon：解全成才收的那几条腿 ----
    ("I1", "gui_icon",
     "    when gui_icon_sep(nm) != 0:\n        return GUI_ERR_SHAPE",
     "    when 0 == 1:\n        return GUI_ERR_SHAPE",
     "图集名带分隔符这一格没人判了 —— 案 6 有没有声音"),
    ("I2", "gui_icon",
     "    when w < 1 || h < 1:",
     "    when w < 0 || h < 0:",
     "零宽高被当成「一个很小的图标」收下 —— 案 4"),
    ("I3", "gui_icon",
     "    when x + w > aw || y + h > ah:",
     "    when x + w > aw + 4096 || y + h > ah + 4096:",
     "出图集的矩形被放行（blit 会静默裁掉那一段）—— 案 4"),
    ("I4", "gui_icon",
     "    let j: I32 = 0\n    loop:\n        when j >= i:",
     "    let j: I32 = 0\n    loop:\n        when j >= 0:",
     "id 撞名那条内循环整条不可达 —— 案 4"),
    ("I5", "gui_icon",
     "    when cnt == 0:",
     "    when cnt < 0:",
     "零图标的库被收下 —— 案 4/案 6"),
    ("I6", "gui_icon",
     "    when cnt > GUI_ICON_N_MAX:",
     "    when cnt > GUI_ICON_N_MAX + 1024:",
     "条目上限放宽（「太大」不必先解析就有资格说）—— 案 4 的 -214"),
    ("I7", "gui_icon",
     "    when av.depth != 8 as U8 || av.channels != 4 as U8 || av.format != HUB_IMG_FMT_RGBA as U8:",
     "    when av.depth == 255 as U8:",
     "图集不是 RGBA8 也照收 —— 案 5 那四张 -209"),
    ("I8", "gui_icon",
     "    return GUI_ERR_ICON",
     "    return GUI_ERR_OK",
     "未命中回 0（查不到被画成「有一个空矩形」）—— 案 3"),
    ("I9", "gui_icon",
     "    when ver == 0 as U64 || ir_kind(a, ver) != IR_KIND_INT || ir_int_of(a, ver) != GUI_ICON_VERSION:",
     "    when ver == 0 as U64 || ir_kind(a, ver) != IR_KIND_INT:",
     "版本号不判值（下一版的文档今天照收）—— 案 4"),
    ("I10", "gui_icon",
     "    ptr_memset(s, 0, sizeof(GuiIconStore) as U64)\n    return",
     "    return",
     "free 之后留一个 type=1004 的空壳 —— 案 8"),
    ("I11", "gui_icon",
     '        return GUI_ERR_RESOURCE                         # 素材没在',
     '        return GUI_ERR_SHAPE                            # MUT: 两码并一码',
     "「文件不在」与「文件坏了」并成一码 —— 案 6.5"),
    ("I12", "gui_icon",
     "    let full: Ptr = hub_path_join(hub_path_body(dir), name)",
     '    let full: Ptr = hub_path_join(hub_path_body(dir), "icons.png" as Ptr)',
     "`atlas` 那一格其实没人读（硬写文件名）—— 案 6/案 7"),
    ("I13", "gui_icon",
     "    when G_ICON_CUR == s:\n        G_ICON_CUR = 0 as Ptr",
     "    when 0 == 1:\n        G_ICON_CUR = 0 as Ptr",
     "放掉的库还留在「当前库」那一格 —— 案 8.5（下一帧拿已释放的内存查表）"),
    ("I14", "gui_icon",
     "    G_ICON_CUR = s\n    return GUI_ERR_OK",
     "    when G_ICON_CUR == 0:\n        G_ICON_CUR = s\n    return GUI_ERR_OK",
     "「当前库」只认第一次那一座 —— 换库这件事根本没发生（案 9 的 911/913，与案 24 的 B 档）"),
    ("I15", "gui_icon",
     "    when G_ICON_CUR == s:",
     "    when gui_icon_is(s) == 1:",
     "放掉「不是当前」的那一座也把当前格抹了（换库之后再放旧库 = 现场没素材）—— 案 9 的 950/955"),

    # ---- 门牌 → 样式格：`gui_theme_overlay` 的 ICON 那一类（案 6） ----
    ("T1", "gui_theme",
     "                    when k.kind == GUI_SK_ICON:",
     "                    when 0 == 1:                                   # MUT: 铺样式不查库",
     "「库里有没有这一条」整步没人判 —— 案 6 的 -206 与 -218 两格"),
    ("T2", "gui_theme",
     "                        when x != 0:",
     "                        when x >= 0:",
     "0 也去查库（「不指任何图标」成了一种需要素材的状态）—— 案 6 撤库后那一格 0"),
    ("T3", "gui_theme",
     "                                return irc               # 不在册 -206，原样出声，不压平",
     "                                return GUI_ERR_SHAPE     # MUT: 两个号并一个",
     "「码不在册」压平成 -204 —— 案 6 的 TI_NOPE 那一格"),
    ("T4", "gui_theme",
     "                                return GUI_ERR_RESOURCE  # 素材没收 —— 与「码不在册」-206 两个号",
     "                                return GUI_ERR_ICON      # MUT: 没库与不在册并码",
     "「没素材」与「号不在册」并成一码（救法不同）—— 案 6 的 -218 那一格"),
    ("T5", "gui_theme",
     "                    when x < 0 || x > k.hi as I64:",
     "                    when x < -4096 || x > k.hi as I64:",
     "越界那一判放负 —— 案 6 的 TI_NEG，与案 2 的 radius 负格同一把尺"),
    ("T6", "gui_theme",
     '    StyleKey { name: "icon" as Ptr, kind: 6, hi: GUI_ICON_NUM_MAX, off: 40, wide: 4 }',
     "",
     "词表里没这一行：文档与帧里的 `icon` 被无声忽略 —— 案 6 印不回那个数"),
    ("T7", "theme_in_frame",
     "fn gui_theme_style_key_n() -> I32:\n    return countof(G_STYLE_KEYS)",
     "fn gui_theme_style_key_n() -> I32:\n    return countof(G_STYLE_KEYS) - 1",
     "帧层读词表少一格（`icon` 键变「不在册」）—— 案 23 的 H 档整帧不收"),

    # ---- 门牌 → 像素：`gui_image_draw` 的四条出口（案 23 的 A～I 档） ----
    ("S1", "image_draw",
     "    when (*(w as *Widget)).kind != WIDGET_IMAGE:",
     "    when 0 == 1:",
     "槽不认自己那件控件 —— 案 23 的 F 档（`gui_image_draw(lab, dst)` 回 -201）"),
    ("S2", "image_draw",
     "    when s.icon == 0:\n        return GUI_ERR_OK",
     "    when 0 == 1:\n        return GUI_ERR_OK",
     "门牌 0 不再等于「不落墨」—— 案 23 的 D 档（0 那一片一格都不该涂）"),
    ("S3", "image_draw",
     "        return GUI_ERR_RESOURCE",
     "        return GUI_ERR_ICON",
     "绘制这一侧也把没库（B 档 -218）与不在册（C 档 -206）并成一码"),
    ("S4", "image_draw",
     "    when r.w > ib.w || r.h > ib.h:",
     "    when 0 == 1:",
     "装不下这一判没了（越界那段交给 blit 静默裁）—— 案 23 的 E 档 -209"),
    ("S5", "image_draw",
     "    let n: I32 = hub_image_blit(img, ib.x, ib.y, a, r.x, r.y, r.w, r.h)",
     "    let n: I32 = hub_image_blit(img, 0, 0, a, r.x, r.y, r.w, r.h)",
     "落点不认内边距（画到表面原点）—— 案 23 的 A 档与墨包围盒"),
    ("S6", "image_draw",
     "    let n: I32 = hub_image_blit(img, ib.x, ib.y, a, r.x, r.y, r.w, r.h)",
     "    let n: I32 = hub_image_blit(img, ib.x, ib.y, a, r.x, r.y, ib.w, ib.h)",
     "把图集那一格拉满可绘盒（发明缩放）—— 案 23 的 A 档逐格比色与 E 档不铺满"),
    ("S7", "image_draw",
     "    let n: I32 = hub_image_blit(img, ib.x, ib.y, a, r.x, r.y, r.w, r.h)",
     "    let n: I32 = hub_image_blit(img, ib.x, ib.y, a, 0, 0, r.w, r.h)",
     "源坐标写死成图集左上（真素材那块恰在 0,0，只有换库之后那块不在）—— 案 24 的 B 档逐格比色"),

    # ---- hub_path：内联值陷阱与那条共用的分隔符规则 ----
    ("P1", "hub_path",
     "    return p.data",
     "    return ptr_add(&p as Ptr, HUB_PATH_SIZE as U64)",
     "内容退回柔性尾 —— 案 1 那条「穿过一次传参仍然相同」"),
    ("P2", "hub_path",
     "    ptr_memset(p, 0, sizeof(HubPath) as U64)\n    return",
     "    (*(p as *HubPath)).bytes = 0 as U32\n    return",
     "free 只抹副本不抹 `data` —— 案 6"),
    ("P3", "hub_path",
     "    when s == 0:\n        return hp\n    let n: I32 = hub_strlen(s)",
     "    let n: I32 = hub_strlen(s)\n    when n == 0:\n        return hp",
     "「空路径」与「没有路径」并成一个态 —— 案 2"),
    ("P4", "hub_path",
     "        when ptr_read_u8(s) as I32 == 47:\n            abs = 1 as U8",
     "        when ptr_read_u8(hub_path_body(hp)) as I32 == 47:\n            abs = 1 as U8",
     "绝对性看的是结构体自己那一字节（原缺陷）—— 案 2/案 5"),
    ("P5", "hub_path",
     "                    when p.is_abs == 1:\n                        when w < 1:\n                            w = 1",
     "                    when 0 == 1:\n                        when w < 1:\n                            w = 1",
     "根弹光之后不回落到 `/` —— 案 5 的 `/a/..`"),
    ("P6", "hub_path",
     "                    else:\n                        w = s - 1",
     "                    else:\n                        w = s",
     "弹出留着上一段那个分隔符（`a/b/../c` 解成 `a//c`）—— 案 5"),
    ("P7", "hub_path",
     "                        when ptr_read_u8(ptr_add(out, w - 1)) as I32 != 47:",
     "                        when ptr_read_u8(ptr_add(out, w - 1)) as I32 == 47:",
     "补分隔符那条唯一规则判反 —— 案 5 全表"),
    # resolve 这一族问的不是「normalize 对不对」，而是**这条门自己还认不认 normalize**：
    # 二者择一之后语义只有一处落地，于是「门把答案换掉」这两种换法（换源头、换空值口径）都必须有声音。
    ("P8", "hub_path",
     "    when sp.data == 0 as Ptr:\n        return 0 as Ptr",
     "    when sp.data == 0 as Ptr:\n        return hub_strdup(\"/\" as Ptr)",
     "「没有路径」被门猜成根（旧腿的口径）—— 案 7 的 700 一格红（全卷只此一格：门里其余三条腿都还在）"),
    ("P9", "hub_path",
     "    let out: Ptr = hub_strdup(hub_path_body(mp))",
     "    let out: Ptr = hub_strdup(hub_path_body(sp))",
     "门交出的是**没过 normalize 的那条**（归一化白做）—— 实测 14 格红：案 5 第三列 12 行 + 案 7 的 701/703"),
    # ---- hub_text：与 HubPath 同构同病的那一份，柔性尾陷阱在这里是**安静**的 ----
    ("HT1", "hub_text",
     "    return t.data",
     "    return ptr_add(t as Ptr, 40)",
     "内容退回柔性尾（`t as Ptr` 是内联槽）—— 案 1 的 104/105/106/107/110 起、全卷 25 格红：长度那一格还是 11，只有内容是栈上别人的字节"),
    ("HT2", "hub_text",
     "    ptr_memset(p, 0, sizeof(HubText) as U64)",
     "    ptr_memset(p, 0, 32 as U64)",
     "free 只抹头 32 字节、把 `data` 那一格留在原地（旧写法连这块都没人放）—— 案 6 的 610"),
    ("HT3", "hub_text",
     "    when t.data == 0 as Ptr:\n        return hub_text_create(0 as Ptr)",
     "    when 0 == 1:\n        return hub_text_create(0 as Ptr)",
     "切「没有文本」时先钳制后分家 —— 空值被算成 `len <= 0` 交回一段**空文本**，两个态并掉（案 3 的 320）"),
    ("HT4", "hub_text",
     "    when a.data == 0 as Ptr || b.data == 0 as Ptr:\n        return hub_text_create(0 as Ptr)",
     "    when 0 == 1:\n        return hub_text_create(0 as Ptr)",
     "拼接按 `bytes` 走，而空文本与空值的 `bytes` 都是 0 —— 不显式判就在拼接这一步并态（案 3 的 322）"),
    ("HT5", "hub_text",
     "    when (first as I32) < 128:\n        return 1",
     "    when (first as I32) < 127:\n        return 1",
     "首字节 127 那一格归给两字节 —— 案 2 那张 11 行边界表就是为它写的"),
    ("HT6", "hub_text",
     "fn hub_text_count(t: HubText) -> I32:\n    return t.chars as I32",
     "fn hub_text_count(t: HubText) -> I32:\n    return t.bytes as I32",
     "「字符数」读成「字节数」—— 这一条**第一遍是 MISSED**：案 2 只读 `u.chars` 那一格、没问过门面，"
     "补上案 2 的 223 与案 5 的 507 之后才有声音（纯 ASCII 时两个数同值，只有 10 字节 4 码点那一档分得开）"),
    ("HT8", "hub_text",
     "fn hub_text_len(t: HubText) -> I32:\n    return t.bytes as I32",
     "fn hub_text_len(t: HubText) -> I32:\n    return t.chars as I32",
     "另一侧同一处写反：`len` 交回码点数 —— 门面那两个函数只有都被问过，两个数才互相钉住（案 2 的 223、案 5 的 507）"),
    ("HT7", "hub_text",
     "    ht.header = hub_header_create(HUB_TEXT, (n + 1) as U32)",
     "    ht.header = hub_header_create(HUB_TEXT, n as U32)",
     "头里那格记成不含结尾 0 的长度 —— 案 1 的 103：内容区一共 12 字节，`bytes` 那一格才是 11"),
    # ---- 主题门禁（gui_frame 的两处：外壳点名 + 铺样式要基线）→ gui_render_theme ----
    # 三个 -205 同码不同产，所以这一族每条都要问「换了哪把扳手，谁出声」：
    # 撤销判据后如果只剩「谁也画不出」，那是 MISSED 而不是杀得住 —— 救法证人就是为此而设。
    ("TG1", "theme_gate",
     '    let th: U64 = ir_map_find(a, root, "theme" as Ptr)\n    when th != 0 as U64:',
     '    let th: U64 = ir_map_find(a, root, "theme" as Ptr)\n    when th == 0 as U64:\n        return GUI_ERR_THEME\n    when th != 0 as U64:',
     "「缺席不查」改成「缺席也回 -205」—— 六格红：案 3 不点名那篇（305/306）+ 案 4 三格（407/408/409/410，"
     "案 4 用的帧全都不点名）（第一版在这里加了 `ir_model_free(model)`，考卷崩在 -11 上而不是报号：见 bug.md §59.4）"),
    ("TG2", "theme_gate",
     "            return GUI_ERR_SHAPE\n        let cur: Ptr = gui_theme_current()",
     "            return GUI_ERR_THEME\n        let cur: Ptr = gui_theme_current()",
     "那一键写成整数被并进 -205（形状那个号丢了）—— 案 5"),
    ("TG3", "theme_gate",
     "        when tn == 0 || hub_str_eq(tn, ir_text_of(a, th)) == false:",
     "        when tn == 0:",
     "只问「当前有没有一篇」，不问「点名的是不是这一篇」—— 案 2 与案 6 的反向"),
    ("TG4", "theme_gate",
     "    let cur: Ptr = gui_theme_current()\n    when cur == 0:\n        return GUI_ERR_THEME",
     "    let cur: Ptr = gui_theme_current()\n    when 0 == 1:\n        return GUI_ERR_THEME",
     "没有基线也让 `s` 过（落到 -201 / 落到全零那一格黑）—— 案 4 两档"),

    # ---- PNG 滤波四条腿 + 三条数据长判据 + IHDR 定长 → png_filter ----
    # 四条腿各有一条「整腿不可达」的靶（PG1~PG5），另有两处**平局**才分得出来的靶（PG6/PG7：
    # `<=` 改成严格 `<`，只有 pa==pb / pa==pc / pb==pc 那种格子才会换分支 —— 案 8 就是为最后那一格造的）。
    ("PG1", "png_filter",
     "            when ft == 1:\n                v = v + left",
     "            when 0 == 1:\n                v = v + left",
     "Sub 那条腿整条不可达（喂进去的字节原样吐出）—— 案 3 逐格比图案"),
    ("PG2", "png_filter",
     "            when ft == 2:\n                v = v + up",
     "            when 0 == 1:\n                v = v + up",
     "Up 那条腿整条不可达 —— 案 4（第一行 up=0 与后面真有上行是同一条腿的两个位置）"),
    ("PG3", "png_filter",
     "                v = v + (left + up) / 2",
     "                v = v + (left + up)",
     "Average 忘了取半 —— 案 5 的输入证人 `nsum > 0` 就是为这一格设的"),
    ("PG4", "png_filter",
     "                v = v + (left + up) / 2",
     "                v = v + (left + up + 1) / 2",
     "取整方向反了（PNG 要向下取整）—— 只有和为奇数的格子才分得出来，案 5 的 `nodd > 0` 是它的产地"),
    ("PG5", "png_filter",
     "            when ft == 4:\n                v = v + png_paeth(left, up, ul)",
     "            when 0 == 1:\n                v = v + png_paeth(left, up, ul)",
     "Paeth 那条腿整条不可达 —— 案 1、案 8 的手算档与案 6 的稠密档"),
    ("PG6", "png_filter",
     "    when pa <= pb && pa <= pc:\n        return a",
     "    when pa < pb && pa < pc:\n        return a",
     "第一判两处平局改成「不算平局」—— 通道 2（pa==pb）与通道 1（pa==pc）各红一片"),
    ("PG7", "png_filter",
     "    when pb <= pc:\n        return b",
     "    when pb < pc:\n        return b",
     "第二判的平局（`pb == pc`）：稠密档四个通道数不出这一格，产地只有案 8 那六个手算字节"),
    ("PG8", "png_filter",
     "            when x >= bpp:\n                left",
     "            when x >= 1:\n                left",
     "`left` 往回一个**字节**而不是一个**像素** —— 四通道就串了通道，案 3 当场逐格红"),
    ("PG9", "png_filter",
     "        when ft > 4:\n            return -1",
     "        when ft > 255:\n            return -1",
     "「没有第五条腿」这一判作废（`ft` 是 U8，255 就是永不成立）—— 案 7 的标记字节改成 5"),
    ("PG10", "png_filter",
     "                up = hub_ptr_read_u8(hub_ptr_add(cur, 0 - (stride + 1))) as I32",
     "                up = hub_ptr_read_u8(hub_ptr_add(cur, 0 - stride)) as I32",
     "上行偏移少跳那个标记字节（`up` 拿到的是左上那格）—— 案 4/案 6"),
    ("PG11", "png_filter",
     "                    ul = hub_ptr_read_u8(hub_ptr_add(cur, 0 - (stride + 1) - bpp)) as I32",
     "                    ul = hub_ptr_read_u8(hub_ptr_add(cur, 0 - stride - bpp)) as I32",
     "左上偏移同一处写错（Paeth 的 `c` 拿错）—— 实测由案 1 的手算档点名（见 bug.md §六十）"),
    ("PG12", "png_filter",
     "            when y > 0:\n",
     "            when 0 == 1:\n",
     "「第一行没有上行」这一判被抹平（所有行的 up/ul 都当 0）—— 案 4 起的所有腿"),
    ("PG13", "png_filter",
     "hub_ptr_add(raw, yy * (stride + 1) + 1), stride as U64)",
     "hub_ptr_add(raw, yy * (stride + 1)), stride as U64)",
     "搬回像素时不跳每行那个标记字节（整张右移一格）—— 案 2 那档对照组第一个红"),
    ("PG14", "png_filter",
     "        let row: Ptr = hub_ptr_add(raw, y * (stride + 1))",
     "        let row: Ptr = hub_ptr_add(raw, y * stride)",
     "行基址按 `stride` 走（标记字节被算进像素里）—— 案 2 起的所有档"),
    ("PG15", "png_filter",
     "    when png_unfilter(raw, w, h, ch) != 0:",
     "    when png_unfilter(raw, w, h, 1) != 0:",
     "调用点把 bpp 写成 1（每像素字节数 ≠ 通道数这一件事没人证）—— 案 3/案 6 四通道"),
    # 三条长度判据的产地也在这里（PG16/PG17 是数据长，PG18 是块长）：`png_roundtrip` 案 3 的截断流
    # **走不到** PG16/PG17 那两判（外层 clen 先拦），实测见 bug.md §六十 —— 所以它们挂 `png_filter`
    # （案 9 / 案 10 / 案 11），而不是挂那张旧考卷。
    ("PG16", "png_filter",
     "    when raw_len != raw_cap:\n        hub_free(raw)\n        return 0 as Ptr",
     "    when 0 == 1:\n        hub_free(raw)\n        return 0 as Ptr",
     "「解出来的字节数必须正好等于 h*(行宽+1)」作废 —— 案 10 那张块头把 LEN 说小的流：上半对、下半白"),
    ("PG17", "png_filter",
     "        when pos + len > n:\n            return -1",
     "        when 0 == 1:\n            return -1",
     "inflate 的**源侧**那一判作废（外层框自洽、块头说谎）—— 案 9 唯一拦得住它的是这一判"),
    ("PG18", "png_filter",
     "            when clen != 13:\n                break",
     "            when 0 == 1:\n                break",
     "IHDR 定长那一判作废（短掉四格仍按固定偏移读 `depth`/`color`）—— 案 11：撤判后解出一张看着正常的 3×2 灰度"),
    # ---- 外层块长：这条的可见后果是**崩**（SIGSEGV），不是报号 ----
    ("PR1", "png_stored",
     "        when clen < 0 || clen > n - pos - 12:\n            break",
     "        when clen < 0:\n            break",
     "块声称的长度不判「装不装得进这块缓冲」—— `png_roundtrip` 案 3 把 IDAT 长度改成 0x7FFFFFFF，"
     "撤判后是一次越界读，进程 -11 而**不是**回一张坏图"),
]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_gate(gate: str):
    _, case, want_file = GATES[gate]
    want = want_file.read_text()
    proc = subprocess.run([HOST, str(case), "--run", "--quiet"],
                          capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60, cwd=str(ROOT))
    out = proc.stdout + proc.stderr
    # 编译不过 = 这一格语言自己不让改（ABORT），既不是判据弱，也不许冒充「门禁杀了突变」
    if "E00" in out:
        return ("ABORT", out.strip().splitlines()[0] if out.strip() else "")
    if proc.returncode != 0:
        return ("CAUGHT", "exit %d" % proc.returncode)
    if out != want:
        diff = next((i for i, (a, b) in enumerate(zip(out.splitlines(), want.splitlines())) if a != b), -1)
        return ("CAUGHT", "第 %d 行输出与期望不同" % diff)
    return ("MISSED", "")


def preflight():
    bases = {}
    for src in {GATES[g][0] for (_, g, _, _, _) in MUTS}:
        bases[str(src)] = sha(src)
    bad = []
    for (mid, gate, old, new, _q) in MUTS:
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


CUR = {}


def restore_all():
    for src, text in list(CUR.items()):
        Path(src).write_bytes(text.encode())
        CUR.clear() if src == list(CUR.keys())[0] else None


CUR = {}


def on_signal(*_a):
    for src, text in list(CUR.items()):
        Path(src).write_bytes(text.encode())
    print("SIGNAL: 已按字节还原")
    sys.exit(3)


def main():
    for sig in filter(None, (signal.SIGTERM, signal.SIGINT,
                             getattr(signal, 'SIGHUP', None))):
        signal.signal(sig, on_signal)
    bases = preflight()
    tally = {"CAUGHT": 0, "MISSED": 0, "ABORT": 0}
    for (mid, gate, old, new, why) in MUTS:
        src = GATES[gate][0]
        key = str(src)
        original = Path(src).read_text()
        CUR[key] = original
        Path(src).write_bytes(original.replace(old, new, 1).encode())
        try:
            kind, note = run_gate(gate)
        except subprocess.TimeoutExpired:
            kind, note = "CAUGHT", "超时（门禁跑到没有尽头的那条路上了）"
        finally:
            Path(src).write_bytes(original.encode())
            if sha(src) != bases[key]:
                print("RESTORE-FAIL %s @ %s" % (mid, src))
                sys.exit(4)
        tally[kind] = tally.get(kind, 0) + 1
        print("%-7s %-3s %-9s %s" % (kind, mid, gate, why))
        if note:
            print("                 %s" % note)
    print("=============================")
    print("CAUGHT=%(CAUGHT)d MISSED=%(MISSED)d ABORT=%(ABORT)d" % tally)
    return 0 if tally["MISSED"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
