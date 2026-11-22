#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
`plans/gap_todo.bs` 的**反向注入**脚本（缺口账本门禁承重证明，bug.md §205）。

**做什么**：逐条把 `plans/gap_todo.bs`（被验对象）改成「`--run` 仍成功、但账本已经说谎」的
形状，然后要求缺口账本门禁**精确红在指定对象集合上**。只有「注入了且红集**恰好等于**
预登记集合」才算通过 —— 少红（判据不承重）、红在别处（改到无关项）都算失败。

**为什么这张门禁必须有红集**：本门禁是**金标比对型**（`tests/run.sh` 拿
`--run --quiet` 的输出逐字节比 `tests/expected/gap_todo.out`）。对金标型门禁，
「门禁红了」只证明「输出变了」—— 而账本里任何一处改动都会让输出变。
要钉住的是**「改坏这一格恰好只让这一格红」**，所以红集按**条目**记，
而不是按「diff 有几行」。

**红集的键（`expect_red` 里就是这些字符串）**：
    · `<域>/<ID>`  该条目出现过的任何一行变了或消失了。
                   **键里带域是必须的**（实测踩过，见「红集设计踩的坑」）：
                   只按 `ID` 记键的话，一个条目从渲染域挪到文档域时，
                   它那五行**文本一个字都没变**、只是换了位置 ⇒ 键内容相同 ⇒ **判不出红**。
                   带域之后「挪了地方」本身就成了可判的变化。
    · `COUNT`      `缺口总数 N 项` 那行变了
    · `HDR:<名>`   `== 文档 ==` 这类域标题变了或消失了
    · `BLOCKED`    `---- 被前置项挡住的 ----` 那一节的**内容**变了（含增删条目行）
    · `TAIL`       `gap_todo ok` 那行变了

**两种形状的判据**：
    · `kind="compile"` —— 要求 `--run` **退出码非 0** 且诊断含 `expect_msg`。
      这类注入钉的是「本文件必须能编译」这条底线。只退 0 不算；
      **「跑挂了」与「编译报错」在这一层是同一种红，必须由诊断文本分开** ——
      所以登记的不是「红了」，是「红了且说的是哪句话」。
    · `kind="diff"` —— 要求红集**恰好等于** `expect_red`。
      本脚本**没有** `expect_red=∅` 的条目：**十个字段全部实测可红**（见各条注释），
      据实记账而不是留一个「覆盖不到」的窟窿（§132.4 那一族）。

**基线绿是前提**：脚本末尾还原并跑一次，红集非空即判 `[基线坏]`。
§203 的教训 —— **基线本身就红的时候，「判别得到」是假的**。

用法:
    python3 tests/tools/inject_gap_todo.py            # 全跑
    python3 tests/tools/inject_gap_todo.py probe      # 只跑名字里含 probe 的

@related: plans/gap_todo.bs, tests/expected/gap_todo.out, tests/run.sh, bug.md §205
"""
import os, re, shutil, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TARGET = os.path.join(ROOT, "plans", "gap_todo.bs")
BASE = os.path.join(ROOT, "tests", "data", "gap_todo_inject_base.bs")
GOLD = os.path.join(ROOT, "tests", "expected", "gap_todo.out")


def read_lossy(path):
    """按 UTF-8 读，但**非法字节原样保留**（surrogateescape 可逆往返）。
    为什么必须这样：见 run_gate 上面那段 —— 金标里合法地存在被 4095 字节字面量上限
    截断出来的非法字节，严格解码会把「读金标」这件事本身变成崩溃点。"""
    with open(path, "rb") as f:
        return f.read().decode("utf-8", "surrogateescape")

# NICE 档的全部条目（域/ID 由金标实测列出，不是猜的）：
# 改分组循环会把这一整档吃掉，多一条少一条都算不符。
# （2026-10-28 字幕四条立案时 T-SUB-STYLE / T-SUB-LAYOUT 落进这一档，bug.md §272；
#   2026-10-30 压缩域三条跟着 §277 扩 —— 名单由金标实测重生成，不是手加）
NICE_KEYS = {
    "文档/T-DOC-06", "文档/T-DOC-07",
    "网络/T-NET-11", "网络/T-NET-12", "网络/T-NET-07",
    "图片/T-IMG-01", "图片/T-IMG-04", "图片/T-IMG-05",
    "视频/T-VID-APNG-DELAY", "视频/T-VID-GIF-LOOP1",
    "视频/T-VID-CONTAINER", "视频/T-VID-INTER",
    "视频/T-SUB-STYLE", "视频/T-SUB-LAYOUT",
    "工具链/T-TOOL-BINTRACE",
    "压缩/T-CMP-ALGOFAM", "压缩/T-CMP-ZLIBENC", "压缩/T-CMP-TYPECODE",
}
# 图片 + 渲染 + 视频 + 音频 + 工具链 + 压缩**六域**的全部条目：把域循环上界砍到 NET 会让这六域整域消失。
# ★变量名是历史简称（早期只有图片+渲染两域），如今涵盖六域 —— 改名会牵动上面所有引用，
#   留注释在这里比改名便宜（2026-10-30）。
# （2026-10-27 视频域立案时同步扩，bug.md §259；音频三条与工具链一条是同日 §261 收口时再扩。
#   2026-10-28 字幕四条 + 音频 EXTENSIBLE 一条跟着 §272 扩。
#   2026-10-30 压缩域八条跟着 §277 扩。
#   名单由 `tests/expected/gap_todo.out` 实测，不是猜的）
IMG_REN_KEYS = {
    "图片/T-IMG-01", "图片/T-IMG-02", "图片/T-IMG-03",
    "图片/T-IMG-04", "图片/T-IMG-05",
    "渲染/T-REN-01", "渲染/T-REN-02", "渲染/T-REN-03",
    "视频/T-VID-AUDIO", "视频/T-VID-APNG-GAPS", "视频/T-VID-GIF-BADIDX",
    "视频/T-VID-GIF-TRANSCOMP", "视频/T-VID-GIF-SUBRECT", "视频/T-VID-APNG-FULL",
    "视频/T-VID-APNG-DELAY", "视频/T-VID-GIF-LOOP1",
    "视频/T-VID-CONTAINER", "视频/T-VID-INTER",
    "视频/T-SUB-JUDGE", "视频/T-SUB-STYLE", "视频/T-SUB-LAYOUT",
    "视频/T-SUB-RENDER-JUDGE",
    "音频/T-AUD-AIFF", "音频/T-AUD-Q1", "音频/T-AUD-AIFF-OFFSET",
    "音频/T-AUD-EXT-JUDGE",
    "工具链/T-TOOL-CHECK", "工具链/T-COMP-LIT6DIG",
    "工具链/T-TOOL-XREF", "工具链/T-TOOL-BINTRACE",
    "压缩/T-CMP-ERRCOLLIDE", "压缩/T-CMP-DYNHUFF", "压缩/T-CMP-STREAM",
    "压缩/T-CMP-ZIPERR", "压缩/T-CMP-BZ2CLOOP", "压缩/T-CMP-ALGOFAM",
    "压缩/T-CMP-ZLIBENC", "压缩/T-CMP-TYPECODE",
}
HDR_DROP = {"HDR:图片", "HDR:渲染", "HDR:视频", "HDR:音频", "HDR:工具链", "HDR:压缩"}

T_REN = 'id: "T-REN-03" as Ptr, domain: DOM_RENDER, sev: SEV_WEAK, est: EST_L, blocked: 0,'
REN = "渲染/T-REN-03"

INJECTS = [
    # ---------- 第一条：门禁自身的底线 ----------
    dict(
        name="untyped-const",
        kind="compile",
        expect_msg="字段 'est' 类型不匹配",
        old="const EST_L: U8 = 3    # 大：跨域 + 新数据结构",
        new="const EST_L = 3    # 大：跨域 + 新数据结构",
        why="**把刚补上的 `: U8` 类型注解去掉** —— 本轮修的就是它。"
            "原状下 bscc 与 bshost 两侧都报 81 处「view 字段类型不匹配」，"
            "而这份账本**一行都跑不出来**（§205）。"
            "这条注入钉的是「账本必须能 `--run`」这条底线："
            "一份不能跑的账本，它的读数不是读数，是一行没被执行过的文本。",
    ),

    # ---------- 五个文本字段各自：改一个字符，红集恰好一条 ----------
    dict(
        name="probe-edit", kind="diff", expect_red={REN},
        old='probe: "三个实后端输出目标文本；gui_window 是无头状态机；bs_client 落 PPM"',
        new='probe: "三个实后端输出目标文本；gui_window 是无头状态机；bs_client 落 XXX"',
        why="改 `probe`（**现状读数**本体）。**注入前这一族全绿** —— 实测过："
            "原实现十个字段只印六个，`probe` 不在输出里，改它门禁零信号。"
            "这一条是「补印四个字段」这笔改动的**直接判据**。",
    ),
    dict(
        name="want-edit", kind="diff", expect_red={REN},
        old='want: "行盒/块盒布局 + 字体度量；gui_layout（508 行）已有布局原语，可作地基"',
        new='want: "行盒/块盒布局 + 字体度量；gui_layout（508 行）已有布局原语，可作地基 X"',
        why="改 `want`。**注入前全绿**。这一族是 §95.1 那一读的落点："
            "把 `want` 写成「已达成」而 `probe` 还说没做，"
            "正是「门禁绿、能力名在那儿、实际做不到」。",
    ),
    dict(
        name="done_by-edit", kind="diff", expect_red={REN},
        old='done_by: "L4-domain/gui/gui_layout.bs + gui_fontset.bs（534 行，位图图集字体）"',
        new='done_by: "L4-domain/gui/gui_layout.bs + gui_fontset.bs（535 行，位图图集字体）"',
        why="改 `done_by` 里的行数（534→535，一个字符）。**注入前全绿**。"
            "钉的是「落地位置这一格也在网内」—— 它错了会让人以为"
            "改动已经落在某个文件里，而实际上那份文件从没被碰过。",
    ),
    dict(
        name="est_note-edit", kind="diff", expect_red={REN},
        old='est_note: "大；**且它依赖「要不要上 TrueType」这个决策**',
        new='est_note: "小；**且它依赖「要不要上 TrueType」这个决策**',
        why="改 `est_note` 的量级（大→小）。**注入前全绿**。"
            "顺带钉住一条纪律：工作量写在 `est`/`est_note` 里与「重要性」分开，"
            "改量级不该牵动严重度分档 —— 所以红集里**没有**别的条目、"
            "也没有 `HDR:*`。",
    ),
    dict(
        name="gap-edit", kind="diff", expect_red={REN},
        old='gap: "渲染管线只产文本（markdown/html/a2ui），无版式/排版引擎"',
        new='gap: "渲染管线只产文本（markdown/html/a2ui）"',
        why="对照组：`gap` 是**原本就在网内**的字段。"
            "把它和上面四条并排，才能说清「补印」补的是哪四格、"
            "而不是含糊地声称「门禁变严了」。",
    ),

    # ---------- 三个分类字段：改值应当只动该条目 ----------
    dict(
        name="sev-regrade", kind="diff", expect_red={REN},
        old=T_REN,
        new=T_REN.replace("sev: SEV_WEAK", "sev: SEV_NICE"),
        why="把一项从 WEAK 改挂到 NICE 档。**红集恰好一条且键不变**（仍是 "
            "渲染/T-REN-03，因为它换的是档不是域）⇒ 行内容变 ⇒ "
            "分档循环是按条目逐行走的，没有「整档一起动」的连坐。",
    ),
    dict(
        name="est-revalue", kind="diff", expect_red={REN},
        old=T_REN,
        new=T_REN.replace("est: EST_L", "est: EST_S"),
        why="改工作量档（L→S）。红集恰好一条 ⇒ `est` 列逐行取自该条目自身，"
            "没有读成常量、也没有读到上一行的残留。",
    ),
    dict(
        name="dom-reassign", kind="diff",
        expect_red={"渲染/T-REN-03", "文档/T-REN-03"},
        old=T_REN,
        new=T_REN.replace("domain: DOM_RENDER", "domain: DOM_DOC"),
        why="把一项从渲染域改挂到文档域。红集**两条**：旧键 `渲染/T-REN-03` 整条没了、"
            "新键 `文档/T-REN-03` 整条出现，而**两个域标题都还在**（域仍在，只是空了一档）"
            "⇒ 红集里**不含 `HDR:*`**。这条也是红集设计踩坑的证据："
            "若键只按 ID 记，这五行文本一字未改、只挪了位置 ⇒ 实测判不出红。",
    ),
    dict(
        name="blocked-flag", kind="diff", expect_red={"BLOCKED"},
        old=T_REN,
        new=T_REN.replace("blocked: 0", "blocked: 1"),
        why="置 `blocked` 位。红集**只有 `BLOCKED`**、**不含条目本身** —— "
            "这正是 `blocked` 的形状：它**只**在末节被印，主列表里不出现。"
            "顺带说明为什么红集登记成一条而不是两条：这一条是**实测**出来的，"
            "我第一版凭直觉写成两条（想当然以为置位会改主行），跑出来不符。",
    ),

    # ---------- 结构性：计数、删行、两个分组循环 ----------
    dict(
        name="count-lie", kind="diff", expect_red={"COUNT"},
        old='hub_println(hub_format("缺口总数 %d 项" as Ptr, countof(G_GAP)))',
        new='hub_println(hub_format("缺口总数 %d 项" as Ptr, countof(G_GAP) + 1))',
        why="把总数报多一项。**红集只有 `COUNT`** ⇒ 计数行与条目行各归各的，"
            "一条假计数不会带着条目一起动。",
    ),
    dict(
        name="drop-row", kind="diff",
        expect_red={"COUNT", "图片/T-IMG-05"},
        old='''    GapTodo {
        id: "T-IMG-05" as Ptr, domain: DOM_IMAGE, sev: SEV_NICE, est: EST_L, blocked: 0,
        gap: "缺 WebP / AVIF / HEIF 这类现代格式（**一期不做**，2026-10-09 复核仍维持）" as Ptr,
        probe: "全项目无对应文件" as Ptr,
        want: "先决条件是解 VP8/AV1 视频帧内预测 —— 那不是 codec 层的事，属独立决策" as Ptr,
        done_by: "明确「一期不做」；本轮四个图像格式（BMP/PNM/GIF/ICO）都不依赖这些现代格式的解码器" as Ptr,
        est_note: "大到不该混进这一批；**列出来是为了让「没做」有名字，而不是让它消失在清单外**" as Ptr },
''',
        new="",
        why="**整条删掉 T-IMG-05**（一进七出，含那个刻意留着的「一期不做」条目 —— "
            "删一条最容易被误当成「这项已收口」的账，正是要钉住的那一格）。"
            "红集 `{COUNT, 图片/T-IMG-05}` ⇒ 计数与条目列表同时变、**只**变这两处。",
    ),
    dict(
        name="sev-loop-truncate", kind="diff", expect_red=set(NICE_KEYS),
        old="            when sev > SEV_NICE:",
        new="            when sev > SEV_WEAK:",
        why="把严重度循环上界从 NICE(3) 砍到 WEAK(2) ⇒ **整个 NICE 档不再打印**。"
            "红集 = NICE 档**全部**条目，恰好等于金标里实测的那一串，既不多也不少。"
            "（条数随账本长：2026-10-15 立案时 8 条，§272 字幕两条落地后 14 条 —— "
            "★所以这份名单**必须**从金标实测维护而不是从记忆里抄，见上面 `NICE_KEYS` 的注释）"
            "上界用 `SEV_WEAK`（=2）而不是字面量："
            "**第一版我写的是 `sev > 1`，结果 WEAK 档也被一起吃掉、多红 6 条** —— "
            "`SEV_WEAK` 是 2，`1` 在中间，等于砍了两档。"
            "这种「差一个常量值」的注入错，只能靠实得红集与登记红集比对发现。",
    ),
    dict(
        name="dom-loop-truncate", kind="diff",
        expect_red=set(IMG_REN_KEYS) | HDR_DROP,
        old="        when dom > DOM_CMP:",
        new="        when dom > DOM_NET:",
        why="把域循环上界从 CMP(7) 砍到 NET(1) ⇒ **图片、渲染、视频、音频、工具链、压缩六域整域消失**，"
            "文档与网络仍在。红集 = 这六域的全部条目 + **六个域标题行** —— "
            "标题行的缺席单列成 `HDR:*`，证明「域没了」与「域在但条目挪了」"
            "（`dom-reassign`）在本门禁里**分得开**。"
            "**这条与上面 `sev-loop-truncate` 是同一个坑，连栽两次**："
            "第一版我写 `when dom > DOM_IMAGE`（=2），结果**图片域照印、只掉了渲染域**，"
            "少红 5 条。边界该取**最后一个要保留的域**（这里保留文档+网络 ⇒ 取 DOM_NET），"
            "而不是「第一个要去掉的域」—— 后者会把要去掉的那一域也留下。"
            "（2026-10-27 视频域立案时这一条的 `old` 从 `DOM_RENDER` 跟着改成 `DOM_AUDIO`，"
            "同日音频收口 + 工具链立案时再跟着改成 `DOM_TOOL`，"
            "2026-10-30 压缩域立案时跟着改成 `DOM_CMP`（bug.md §277）—— "
            "**它本身就是「上界常量」的判据**：漏改一处，注入就落在一份已经不存在的文本上，"
            "而这次真的漏改了：`--check` 不查注入文本，是脚本「命中 0 次（须恰好 1 次）」把它报出来的。"
            "★同一轮还量出 `sev-loop-truncate` 的 `NICE_KEYS` 少三条 —— **两条名单都是「账本长了而名单没跟着长」**"
            "（§275 那一族），差别只在这次的长法是**加了一个域**：一处改循环界、两处改名单，"
            "三处都要跟着动，少动哪一处都有一个注入变成**打在空气上的红**或**永不命中的哑弹）。",
    ),
    dict(
        name="audio-gap-edit", kind="diff", expect_red={"音频/T-AUD-AIFF"},
        old='gap: "**已收口**（2026-10-27，bug.md §261）：`L4-domain/codec/audio/aiff.bs` 此前**零门禁、零引用**',
        new='gap: "**已收口**（2026-10-27，bug.md §261）：`L4-domain/codec/audio/aiff.bs` 此前**零门禁、零引用X**',
        why="把**音频域第一条**（本轮收口）的 `gap` 改一个字符 ⇒ 红集恰好 `{音频/T-AUD-AIFF}`。"
            "为什么单独立这一条而不是靠上面那两条结构注入：视频/音频两域是 2026-10-27 才加的 "
            "（bug.md §259），而这套注入原本 14 条全部登记在文档/网络/图片/渲染四域上 —— "
            "**新域若没有任何一条注入落在它身上，「十个字段都在网内」这句话对新成员就只是推定**。"
            "这一条同时钉住 `HDR:音频` 那一行被解析成域（键里带域，见 `dom-reassign` 那个坑）。"
            "★文本本身也在动：收口前它钉的是「零门禁零引用」那句，收口后钉的是「已收口」那句 —— "
            "**注入跟着账本走，不是账本跟着注入走**；跟着改的成本是一行，不改的成本是"
            "「注入命中 0 次」这种**红不了也不会骗人**的失败（本脚本把它算失败项，是对的）。",
    ),
    dict(
        name="tool-probe-edit", kind="diff", expect_red={"工具链/T-TOOL-CHECK"},
        old='probe: "2026-10-27 实测（`/tmp/litbs.bs`：函数体里一行 `3 = x + 1`）',
        new='probe: "2026-10-27 实测（`/tmp/litbs.bs`：函数体里一行 `3 = x + 2`）',
        why="把**工具链域第一条**（同日新立的域）的 `probe` 改一个字符 ⇒ 红集恰好 "
            "{工具链/T-TOOL-CHECK}。这条与 `audio-gap-edit` 同一个规矩：**新域的每一个副字段"
            "都要有落在它身上的注入**，否则「新域在网内」只是推定。"
            "选 `probe` 而不选 `gap` 是为了让音频/工具链两域各自验一个**不同字段**："
            "`audio-gap-edit` 已经盖过 `gap`，同域同字段的第二条不增加覆盖。",
    ),

    # ---------- 2026-10-28 字幕四条 + 音频 EXTENSIBLE 一条（bug.md §272） ----------
    # ★这一族的规矩与上面两条同源：**新条目必须有落在它自己身上的注入**。
    #   「域循环与严重度循环已经覆盖它」只是推定 —— 那两条注入红的是**整档**，
    #   它们证明不了这一条的这五个字段各自读的是自己那一份。
    #   于是这一轮按**字段**给字幕族铺网：probe / want / done_by / est_note 各一条，
    #   外加 blocked 位在**末节**的位置验证一条（同域同字段只留一条，不重复覆盖）。
    dict(
        name="sub-judge-probe-edit", kind="diff", expect_red={"视频/T-SUB-JUDGE"},
        old='probe: "2026-10-28 实测：本机 `ffprobe` 不存在',
        new='probe: "2026-10-28 实测：本机 `ffprobe` 不存在X',
        why="改字幕域第一条（T-SUB-JUDGE）的 `probe` ⇒ 红集恰好 {视频/T-SUB-JUDGE}。"
            "选这一条还有一层：它是**「没有裁判」这件事的读数**，"
            "把「ffprobe 不存在」改掉而门禁不红，就等于账本可以说任何一句关于裁判的话。",
    ),
    dict(
        name="sub-style-want-edit", kind="diff", expect_red={"视频/T-SUB-STYLE"},
        old='want: "接样式要先答三件事：① cue 记录加字段',
        new='want: "接样式要先答两件事：① cue 记录加字段',
        why="改 T-SUB-STYLE 的 `want`（三件事→两件事）。**改的是内容里的一个数**而不是一串占位字符 —— "
            "这一族最容易被写成「已达成」而 probe 还说没做（§95.1 那一读的正主）。"
            "红集恰好一条 ⇒ 同域相邻条目（T-SUB-JUDGE 的 want）没有被牵连。",
    ),
    dict(
        name="sub-layout-done_by-edit", kind="diff", expect_red={"视频/T-SUB-LAYOUT"},
        old='done_by: "L4-domain/font 侧的 measure + 断点选择',
        new='done_by: "L4-domain/font 侧的 measurX + 断点选择',
        why="改 T-SUB-LAYOUT 的 `done_by` 里的**文件名/落点**。这一格错了会让人以为改动落在某个文件里，"
            "而那个文件从没被碰过 —— 与上面 `done_by-edit`（渲染域）同一个判据，落在新条目上。",
    ),
    dict(
        name="sub-render-blocked-off", kind="diff", expect_red={"BLOCKED"},
        old='id: "T-SUB-RENDER-JUDGE" as Ptr, domain: DOM_VIDEO, sev: SEV_WEAK, est: EST_L, blocked: 1,',
        new='id: "T-SUB-RENDER-JUDGE" as Ptr, domain: DOM_VIDEO, sev: SEV_WEAK, est: EST_L, blocked: 0,',
        why="把一条**本来就 blocked=1** 的条目的位撤掉。红集只有 `BLOCKED`、不含条目本身 —— "
            "与 `blocked-flag` 同一个形状，但那一条打在渲染域的一条 blocked=0 上（置位）。"
            "★两条并排才说清末节那一节是**逐条目读自己的位**：一个在列表前段、一个在列表尾段，"
            "一个从 0 到 1、一个从 1 到 0，四个方向都只有一个键动。",
    ),
    dict(
        name="aud-ext-est_note-edit", kind="diff", expect_red={"音频/T-AUD-EXT-JUDGE"},
        old='est_note: "小：写侧只是把头加长一段。',
        new='est_note: "大：写侧只是把头加长一段。',
        why="改音频域新条目（T-AUD-EXT-JUDGE）的 `est_note` 量级 ⇒ 红集恰好一条。"
            "这一条与上面四条合起来把字幕/EXTENSIBLE 这五个新条目的**四个副字段各覆盖一遍**"
            "（gap 由结构注入与 `audio-gap-edit` 盖着，域/严重度由循环那两条盖着）。",
    ),
    dict(
        name="comp-lit-gap-edit", kind="diff", expect_red={"工具链/T-COMP-LIT6DIG"},
        old='gap: "浮点字面量**不带 `f` 后缀**时被按 `%f`（六位小数）重新吐出',
        new='gap: "浮点字面量**不带 `f` 后缀**时被按 `%f`（七位小数）重新吐出',
        why="把 T-COMP-LIT6DIG（本轮 §264 量出、§272 补进账本的编译器缺陷）的 `gap` 里那个**实测数字**"
            "改一位（六位→七位小数）⇒ 红集恰好 {工具链/T-COMP-LIT6DIG}。"
            "★这一条与 `want-edit` / `sub-style-want-edit` 同族但更硬：它改的是**读数**而不是措辞 —— "
            "`%f` 的位数正是这条缺口的定义本身（现场量：`0.7071067811865475244` 落 1060439287 而非 1060439283）。"
            "这一条是账本里唯一落在编译器域（`DOM_TOOL` 第二条）的注入，"
            "「新条目要有落在它身上的注入」这条规矩在这里同样成立。",
    ),
    dict(
        name="xref-probe-count", kind="diff", expect_red={"工具链/T-TOOL-XREF"},
        old='两支注入工具**拒绝起跑**才现形（§273）',
        new='三支注入工具**拒绝起跑**才现形（§273）',
        why="把 T-TOOL-XREF 的 `probe` 里那个**现场计数**改一位（两支 → 三支）"
            "⇒ 红集恰好 {工具链/T-TOOL-XREF}。为什么改这一格而不是改措辞：这一条缺口讲的正是"
            "「引用与账本对不上，而没有任何一道门看得见」，它的 `probe` 是本轮人工翻出来的**三起现场**"
            "（§272/§273），把其中一起的数量写错，账本仍然自洽、仍然全绿 —— "
            "所以判据必须是**读数**而不是语气。与 `comp-lit-gap-edit` 同一个规矩："
            "新立一条就要有一条落在它身上的注入，否则「新条目在网内」只是推定（§266 同族）。",
    ),
    dict(
        name="bintrace-gap-flip", kind="diff", expect_red={"工具链/T-TOOL-BINTRACE"},
        old='「哪一件交付件是这一轮新漂移的」这件事**不可归因**',
        new='「哪一件交付件是这一轮新漂移的」这件事**可归因**',
        why="把 T-TOOL-BINTRACE 的 `gap` 里那句结论**反过来**（不可归因 → 可归因）"
            "⇒ 红集恰好 {工具链/T-TOOL-BINTRACE}。★这一条是 §95.1「把 `want` 写成已达成而 `probe` "
            "还说没做」那一族里**最便宜也最常见**的写法：不动数字、只把一个否定词去掉，"
            "整条缺口就从「看不见」变成「看得见」，而门禁、扫描、金标全都不会红 —— "
            "本轮实测 `ok=3 fail=4` 与上一读数 `ok=4 fail=3` 的差集**确实没有留档**，"
            "所以「可归因」这一句是说谎，红一格就是它该红的样子。",
    ),
]


def restore():
    shutil.copyfile(BASE, TARGET)
    if open(TARGET, 'rb').read() != open(BASE, 'rb').read():
        print('!! 还原失败：%s 与基线件 %s 字节不一致，立刻停手' % (TARGET, BASE), flush=True)
        raise SystemExit(3)


def parse_keys(out):
    """把输出解析成 {键 -> 该键对应的全部行}；用于逐键比对求差集。"""
    keys = {}
    dom = None      # 当前域（由最近的 `== xxx ==` 定）
    item = None     # 当前条目（主行 + 四个副行都归它）
    in_blocked = False
    for line in out.splitlines():
        if line.startswith("缺口总数 "):
            keys["COUNT"] = [line]; item = None; in_blocked = False
        elif line.startswith("== ") and line.endswith(" =="):
            dom = line[3:-3]
            keys["HDR:" + dom] = [line]
            item = None; in_blocked = False
        elif line.startswith("---- "):
            keys["BLOCKED"] = [line]
            item = None; in_blocked = True
        elif line.strip() == "gap_todo ok":
            keys["TAIL"] = [line]
            item = None; in_blocked = False
        elif in_blocked:
            keys.setdefault("BLOCKED", []).append(line)
        else:
            m = re.match(r"^  (T-[A-Z]+(?:-[A-Z0-9]+)+)( |$)", line)
            if m:
                item = "%s/%s" % (dom, m.group(1))
                keys.setdefault(item, []).append(line)
            elif item and line.startswith("      "):
                keys[item].append(line)      # 四个副行归它所属条目
            else:
                item = None
    return keys


def changed_keys(out):
    """与金标逐键比对，返回「变了或消失了」的键集合。"""
    gold = read_lossy(GOLD)
    a, b = parse_keys(gold), parse_keys(out)
    return {k for k in set(a) | set(b) if a.get(k) != b.get(k)}


def run_gate(timeout=240):
    # ★**两侧都按 surrogateescape 解，不许用严格 UTF-8**（2026-10-27，bug.md §259）：
    #   字面量在 codegen 处被截到 **4095 字节**，而 `T-IMG-04` 的 `want`/`gap` 两格源文都
    #   超过这个数 ⇒ 印出来的那一行**可能断在一个 UTF-8 序列中间**。金标里因此存在
    #   非法字节，`text=True, encoding='utf-8', errors='replace'` 直接 UnicodeDecodeError（不是门禁坏，是**读它的方式**坏）。
    #   surrogateescape 把非法字节原样往返，比对仍然是**逐字节**的，不假装它是合法文本。
    p = subprocess.run(['./bin/bshost', os.path.relpath(TARGET, ROOT), "--run", "--quiet"],
                       cwd=ROOT, capture_output=True, timeout=timeout)
    return p.returncode, (p.stdout + p.stderr).decode("utf-8", "surrogateescape")


def main():
    filt = sys.argv[1] if len(sys.argv) > 1 else ""
    injs = [i for i in INJECTS if filt in i["name"]]
    if not injs:
        print("!! 没有匹配的注入：%s" % filt)
        return 2
    print("== gap_todo 反向注入：%d 条 ==" % len(injs))
    # ★开跑前先量基线（§203 的教训：基线本身就红的时候，「判别得到」是假的）。
    # 这一条不是形式：脚本末尾的 `restore()` 是**从 BASE 覆盖 TARGET**，
    # 所以「BASE 本身是坏的」会把一份坏文件**盖回**目标树上，且此后每条注入
    # 都必然红、而红的原因与注入无关。实测踩过一轮（2026-10-15：BASE 在一次
    # 半途编辑后被同步成编译不过的版本，14 条全红 + `[基线坏]`）——
    # **基线检查放在末尾就晚了**：那时坏状态已经写回目标树了。
    #   **先查「目标与 BASE 是否逐字节相同」，且这一步不许碰目标树**。
    #   为什么是这一条：脚本全程（含末尾）都用 `restore()` 从 BASE 覆盖 TARGET，
    #   所以「BASE 坏了」会**把一份坏文件盖回仓里**。第一版这里写成
    #   「先 restore() 再量基线」—— 实测照样污染：坏 BASE 已经被盖回去了，
    #   拒绝开跑也已经太晚（2026-10-15 实测，见 bug.md §205 七）。
    #   改成「相同才开跑」之后：正常的编辑流程（改 TARGET → 同步 BASE）终点
    #   本来就是两者相同；而 BASE 一旦跑偏，**在碰目标之前**就被拦下。
    t0 = open(TARGET, encoding="utf-8").read()
    b0 = open(BASE, encoding="utf-8").read()
    if t0 != b0:
        print("[同步坏] plans/gap_todo.bs 与 tests/data/gap_todo_inject_base.bs **不相同**"
              " —— 拒绝开跑，**未碰目标树**。")
        print("          跑注入前请先同步：cp plans/gap_todo.bs tests/data/gap_todo_inject_base.bs")
        print("          （不相同就开跑的话，末尾 restore() 会拿 BASE 盖掉你刚改的 TARGET）")
        return 1
    rc0, out0 = run_gate()
    if rc0 != 0 or changed_keys(out0):
        print("[基线坏] 同步之后仍不绿（rc=%d，红集=%s）—— 拒绝开跑，"
              "不拿一个已经坏掉的基线去判「判别得到」。" % (rc0, sorted(changed_keys(out0))))
        return 1
    print("[基线绿] 与 BASE 同步且 0 红（rc=%d）" % rc0)
    ok = 0
    bad = []
    for inj in injs:
        restore()
        src = open(TARGET, encoding="utf-8").read()
        n = src.count(inj["old"])
        if n != 1:
            print("[注入坏] %-20s 命中 %d 次（须恰好 1 次）" % (inj["name"], n))
            bad.append(inj["name"])
            continue
        open(TARGET, "w", encoding="utf-8", newline='').write(src.replace(inj["old"], inj["new"], 1))
        try:
            rc, out = run_gate()
        except subprocess.TimeoutExpired:
            print("[超时]   %-20s 门禁挂死" % inj["name"])
            bad.append(inj["name"])
            continue

        if inj["kind"] == "compile":
            good = (rc != 0) and (inj["expect_msg"] in out)
            if good:
                ok += 1
            else:
                bad.append(inj["name"])
            print("[%s]   %-20s rc=%d  %s"
                  % ("OK" if good else "不符", inj["name"], rc,
                     "编译失败且诊断命中「%s」" % inj["expect_msg"] if good
                     else "期望编译失败且含「%s」，实得 rc=%d" % (inj["expect_msg"], rc)))
            continue

        reds = changed_keys(out) if rc == 0 else {"<编译失败>"}
        if reds == inj["expect_red"]:
            print("[OK]     %-20s 红集=%s" % (inj["name"], sorted(reds)))
            ok += 1
        else:
            print("[不符]   %-20s 期望=%s" % (inj["name"], sorted(inj["expect_red"])))
            print("          实得=%s" % sorted(reds))
            print("          %s" % inj["why"])
            bad.append(inj["name"])

    restore()
    rc, out = run_gate()
    base_red = changed_keys(out) if rc == 0 else {"<编译失败>"}
    if base_red:
        print("[基线坏] 还原后仍红：%s" % sorted(base_red))
        bad.append("<baseline>")
    else:
        print("[基线绿] 还原后 0 红（rc=%d）" % rc)
    print("== 通过 %d/%d ==" % (ok, len(injs)))
    if bad:
        print("!! 失败项：%s" % bad)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())