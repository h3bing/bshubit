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

# ==== 下面三份名单**从金标实测派生**（2026-11-03，bug.md §289）====
# NICE 档的全部条目（域/ID 由金标实测列出，不是猜的）：
# 改分组循环会把这一整档吃掉，多一条少一条都算不符。
# （2026-10-28 字幕四条立案时 T-SUB-STYLE / T-SUB-LAYOUT 落进这一档，bug.md §272；
#   2026-10-30 压缩域三条跟着 §277 扩 —— 名单由金标实测重生成，不是手加）
#   2026-11-02 可执行容器 NICE 三条跟着 §288 扩。）
# 派生口径：主行 `  %-9s %-7s est=…` 里 SEV == NICE 的全部条目（id 与 SEV 之间是补位空格，
#   所以模式用 `\s+` 而不是单个空格 —— 第一版写成一个空格，`T-DOC-06` 这种不足 9 字的 id
#   整批漏掉，NICE 名单从 22 塌成 13，当场被 `sev-loop-truncate` 的「实得≠期望」抓出来）。
# ★原先这是一份**手抄名单**，而它**已经两次**因为「账本长了、名单没跟着长」而让一条注入
#   打在空气上（§275 / §288 各一次，本轮 §289 又撞第三次：新立四条之后
#   `dom-loop-truncate` 实得多四格红、判为不符）。既然金标本身就是这份名单的唯一来源，
#   那就没有理由再用手抄的 —— 手抄的代价不是「麻烦」，是**一条会自我否证的注入变成哑弹**。
_GOLD_PARSED = parse_keys(read_lossy(GOLD))

def _keys_by_sev(sev_name):
    out = set()
    for k, lines in _GOLD_PARSED.items():
        if not k.startswith(("文档/", "网络/", "图片/", "渲染/", "视频/", "音频/",
                             "工具链/", "压缩/", "可执行/")):
            continue
        head = lines[0] if lines else ""
        m = re.match(r"^  (T-[A-Z]+(?:-[A-Z0-9]+)+)\s+([A-Z]+)", head)
        if m and m.group(2) == sev_name:
            out.add(k)
    return out

NICE_KEYS = _keys_by_sev("NICE")
# 图片 + 渲染 + 视频 + 音频 + 工具链 + 压缩 + 可执行**七域**的全部条目：把域循环上界砍到 NET 会让这七域整域消失。
# ★变量名是历史简称（早期只有图片+渲染两域），如今涵盖七域 —— 改名会牵动上面所有引用，
#   留注释在这里比改名便宜（2026-10-30）。
# （2026-10-27 视频域立案时同步扩，bug.md §259；音频三条与工具链一条是同日 §261 收口时再扩。
#   2026-10-28 字幕四条 + 音频 EXTENSIBLE 一条跟着 §272 扩。
#   2026-10-30 压缩域八条跟着 §277 扩。
#   2026-11-02 可执行容器五条跟着 §288 扩。
#   名单由 `tests/expected/gap_todo.out` 实测，不是猜的）
IMG_REN_KEYS = {k for k in _GOLD_PARSED if "/" in k and k.split("/")[0] in
                ("图片", "渲染", "视频", "音频", "工具链", "压缩", "可执行")}

# 域标题行：文档与网络**保留**，其余一律缺席。同样是派生 —— 新加一个域不必再来改这里。
HDR_DROP = {k for k in _GOLD_PARSED if k.startswith("HDR:")
            and k not in ("HDR:文档", "HDR:网络")}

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
        old='gap: "渲染管线只产文本（markdown/html/a2ui），无版式/排版引擎',
        new='gap: "渲染管线只产文本（markdown/html/a2ui），有版式/排版引擎',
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
        old="        when dom > DOM_BIN:",
        new="        when dom > DOM_NET:",
        why="把域循环上界从 BIN(8) 砍到 NET(1) ⇒ **图片、渲染、视频、音频、工具链、压缩、可执行七域整域消失**，"
            "文档与网络仍在。红集 = 这七域的全部条目 + **七个域标题行** —— "
            "标题行的缺席单列成 `HDR:*`，证明「域没了」与「域在但条目挪了」"
            "（`dom-reassign`）在本门禁里**分得开**。"
            "**这条与上面 `sev-loop-truncate` 是同一个坑，连栽两次**："
            "第一版我写 `when dom > DOM_IMAGE`（=2），结果**图片域照印、只掉了渲染域**，"
            "少红 5 条。边界该取**最后一个要保留的域**（这里保留文档+网络 ⇒ 取 DOM_NET），"
            "而不是「第一个要去掉的域」—— 后者会把要去掉的那一域也留下。"
            "（2026-10-27 视频域立案时这一条的 `old` 从 `DOM_RENDER` 跟着改成 `DOM_AUDIO`，"
            "同日音频收口 + 工具链立案时再跟着改成 `DOM_TOOL`，"
            "2026-10-30 压缩域立案时跟着改成 `DOM_CMP`（bug.md §277），"
            "2026-11-02 可执行容器立案时跟着改成 `DOM_BIN`（bug.md §288）—— "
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
        old='浮点字面量**不带 `f` 后缀**时被按 `%f`（六位小数）重新吐出',
        new='浮点字面量**不带 `f` 后缀**时被按 `%f`（七位小数）重新吐出',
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

    # ---------- 2026-11-02 可执行容器域五条（bug.md §288） ----------
    # 规矩不变：**新域必须有落在自己条目上的注入**。域循环那条盖的是「整域」，
    # 它证明不了这一域的某一条目读的是自己那一份。这里按老路各钉一个**读数**：
    # 一条改 probe 里的三方对账数，一条改 gap 里的字段偏移（偏移正是 §288 的病根本身）。
    dict(
        name="bin-rej-probe-count", kind="diff", expect_red={"可执行/T-BIN-REJPOLICY"},
        old="接受档 8 份逐字段核对 + 拒解 19 份**裁判同意 15 / 裁判静默 4 / 裁判缺席 0",
        new="接受档 8 份逐字段核对 + 拒解 19 份**裁判同意 16 / 裁判静默 4 / 裁判缺席 0",
        why="把 T-BIN-REJPOLICY 的 `probe` 里那个**实测对账数**改一位（裁判同意 15→16）"
            "⇒ 红集恰好 {可执行/T-BIN-REJPOLICY}。这一格是 `make_binary_fixtures.py` 末行"
            "打印出来的三方裁判数，把它改错而门禁不红，等于账本可以随便说一句关于裁判的话"
            "（与 `xref-probe-count` 同族：改的是**读数**不是措辞）。",
    ),
    dict(
        name="bin-coff-gap-offset", kind="diff", expect_red={"可执行/T-BIN-COFF"},
        old="`PointerToSymbolTable`(coff+8) 与 `NumberOfSymbols`(coff+12)",
        new="`PointerToSymbolTable`(coff+9) 与 `NumberOfSymbols`(coff+12)",
        why="把 T-BIN-COFF 的 `gap` 里那个**字段偏移**改一字节（+8→+9）⇒ 红集恰好 "
            "{可执行/T-BIN-COFF}。★这一条比寻常的「改一个字符」更对症：§288 整轮修的就是"
            "「偏移当尺寸」那一族，账本里记录这条缺口的句子**自己就带偏移** —— "
            "把偏移抄错，下一轮动手的人会把符号表指针读到 TimeDateStamp 的高位里去，"
            "而门禁、金标、编译全都不会红。",
    ),

    # ---------- 2026-11-03 智能体交付件四条（bug.md §289） ----------
    # 同一条规矩：**新立的每一格都要有一条落在它自己读数上的注入**。四条全部改**数**
    # 或改**否定词**，不改措辞 —— 措辞类注入只能证明「这一行被印出来了」，
    # 证不了「这一行的内容是读出来的」。
    dict(
        name="agent-goal-probe-rows", kind="diff", expect_red={"工具链/T-TOOL-AGENT-GOAL"},
        old="rows=31",
        new="rows=32",
        why="把 T-TOOL-AGENT-GOAL 的 `probe` 里那两档对照的**行数**改一位（31→32）"
            "⇒ 红集恰好 {工具链/T-TOOL-AGENT-GOAL}。这一格的全部说服力就在这两个数上："
            "同一首诗，`goal=read` 是 3 行 9 秒、默认 goal 是 31 行 80 秒且结尾 -53 —— "
            "把 31 抄成 32，缺口仍然自洽、仍然读起来像实测，但已经没人能对得上"
            "（与 `xref-probe-count` / `bin-rej-probe-count` 同族）。",
    ),
    dict(
        name="agent-errmsg-codes-count", kind="diff", expect_red={"工具链/T-TOOL-AGENT-ERRMSG"},
        old="有**八处**不同出口",
        new="有**九处**不同出口",
        why="把 T-TOOL-AGENT-ERRMSG 的 `probe` 里那个**可复核的 grep 计数**改一位"
            "⇒ 红集恰好 {工具链/T-TOOL-AGENT-ERRMSG}。这一条之所以必须钉住：那句"
            "「-53 有八处不同出口」是全仓一条命令就能重量的数，把它写歪之后，"
            "下一轮动手的人会按九处去分派诊断通道，而分派不完 —— "
            "账本里凡是能被一条命令重量的数，都要有注入盯着。",
    ),
    dict(
        name="agent-autharg-gap-flip", kind="diff", expect_red={"工具链/T-TOOL-AGENT-AUTHARG"},
        old="**一句警告都没有**",
        new="**有一句警告**",
        why="把 T-TOOL-AGENT-AUTHARG 的 `gap` 里那句结论**反过来**（没有警告 → 有警告）"
            "⇒ 红集恰好 {工具链/T-TOOL-AGENT-AUTHARG}。★与 `bintrace-gap-flip` 同一族："
            "不动任何数字、只去掉一个否定词，这条缺口就从「文档推荐了泄漏的那条路」"
            "变成「文档已经提醒过了」，而门禁、扫描、金标全都不会红 —— "
            "安全类条目最容易这样被悄悄洗白，所以它必须自己带证人。",
    ),
    dict(
        name="lexdiag-probe-count", kind="diff", expect_red={"工具链/T-TOOL-LEXDIAG"},
        old="4854 处",
        new="4855 处",
        why="把 T-TOOL-LEXDIAG 的 `probe` 里那个**误诊规模**改一位（4854→4855）"
            "⇒ 红集恰好 {工具链/T-TOOL-LEXDIAG}。这一格的教训本身就是「数字不可信」："
            "逐字节增量解码报出的 4854 处位点全是**假**的（真凶是编译器打印裸字节），"
            "所以这条记录的价值全在那个数量级上 —— 抄错它，下一轮会按错的规模去估修复代价。",
    ),
    dict(
        name="codegen-slow-ratio", kind="diff", expect_red={"工具链/T-COMP-CODEGENSLOW"},
        old="0.662 秒",
        new="0.663 秒",
        why="把 T-COMP-CODEGENSLOW 的 `probe` 里**两侧比值的那个分母**改一位"
            "（C 侧 0.662 秒 → 0.663 秒）⇒ 红集恰好 {工具链/T-COMP-CODEGENSLOW}。"
            "这一格整条论证架在「同一份输入，C 侧 0.662 秒 vs BS 侧 133 秒」这一对"
            "数上：抄错任何一个，下一轮判断『要不要为此优化 BS 侧 codegen』的依据就"
            "变了 —— 而它又是**唯一**能区分「普遍慢」与「个别文件超线性」的证据"
            "（对照组 0.012 秒 vs 0.002 秒就是为它存在的）。",
    ),
    dict(
        name="fulldiff-corpus-count", kind="diff", expect_red={"工具链/T-TOOL-FULLDIFF"},
        old="652 份",
        new="653 份",
        why="把 T-TOOL-FULLDIFF 的 `probe` 里那个**语料规模**改一位（652→653）"
            "⇒ 红集恰好 {工具链/T-TOOL-FULLDIFF}。这一格的整个论证挂在「在册绿读数时的"
            "416–421 份 vs 今天的 652 份」这个比例上：三道门跑得完与否、心跳该印多密，"
            "都由这个数决定 —— 把它抄歪，下一轮就会按错的规模判断「要不要为 --full 单独留时间」。",
    ),
    dict(
        name="xordersync-shape-count", kind="diff", expect_red={"工具链/T-TOOL-DIAG-XORDERSYNC"},
        old="pass=5 fail=3",
        new="pass=5 fail=4",
        why="把 T-TOOL-DIAG-XORDERSYNC 的 `probe` 里那道**改前逐档读数**改一位（3 档红 → 4 档红）"
            "⇒ 红集恰好 {工具链/T-TOOL-DIAG-XORDERSYNC}。这一档在本格收口后**不删**（旧读数"
            "是历史，不是草稿），它全部的分量在「8 份夹具里改前红的是哪 3 份」上：名单一旦"
            "写错，下一轮就没有可对照的起点 —— 分不清那条修复到底动了 3 档还是 4 档。",
    ),
    dict(
        name="xordersync-ascii-flip", kind="diff", expect_red={"工具链/T-TOOL-DIAG-XORDERSYNC"},
        old="**纯 ASCII 也红**",
        new="**纯 ASCII 不红**",
        why="把 T-TOOL-DIAG-XORDERSYNC 里**那句定性**反过来 ⇒ 红集恰好 "
            "{工具链/T-TOOL-DIAG-XORDERSYNC}。这一格最容易被读错的地方就在这：它紧挨着 "
            "UTF-8 那一族立案，读的人会以为「同一批编码夹具的第 3 条红档」，而它想说的是"
            "**与编码无关**（拿一份不含任何多字节的 `$ $ $` 也能复现）。这句话一旦被抄成"
            "它的反面，整格就从「另立一个新缺口」变成「`T-TOOL-LEXDIAG` 没修干净」，"
            "下一轮会把工时派错方向。",
    ),
    dict(
        name="xordersync-green-count", kind="diff", expect_red={"工具链/T-TOOL-DIAG-XORDERSYNC"},
        old="**8 份夹具 pass=8 fail=0**",
        new="**8 份夹具 pass=8 fail=1**",
        why="把 T-TOOL-DIAG-XORDERSYNC 里**收口后那条绿读数**改一位（0 档红 → 1 档红）"
            "⇒ 红集恰好 {工具链/T-TOOL-DIAG-XORDERSYNC}。★这一条盯的是「已经修好了」这句话"
            "本身：账本里同一段既留着改前的 5/3 也留着改后的 8/0，两者只差一个数字，抄错的"
            "成本极低而后果是**整道门的存在理由**——若今天还红 1 档，它就不该进默认集"
            "（恒红的门等于没有门，§291），下一轮就会顺手把它摘掉。锚点取的是带「8 份夹具」"
            "前缀的整段：`pass=8 fail=0` 这个形状在本文件里另有**一处**（`T-TOOL-LEXDIAG` "
            "的 UTF-8 形状判据），只按尾段就过不了「命中恰好 1 次」那条护栏。",
    ),
    dict(
        name="xordersync-cross-corpus", kind="diff", expect_red={"工具链/T-TOOL-DIAG-XORDERSYNC"},
        old="files=657 pass=657 fail=0",
        new="files=658 pass=658 fail=0",
        why="把 T-TOOL-DIAG-XORDERSYNC 里**撤回豁免的依据**那份语料规模改一位（657→658）"
            "⇒ 红集恰好 {工具链/T-TOOL-DIAG-XORDERSYNC}。撤一条豁免的证据必须是**能在同一"
            "批语料上重取**的读数：`sema_cross` 的收尾行印 files=，份数写歪之后，下一轮拿"
            "今天的 find 结果对不上号，只能判「这条记录不可复核」而重新跑一遍 9 分钟的门 —— "
            "抄错一个数字的代价是让一条已经量过的判据重新变成待量。",
    ),
    dict(
        name="codeslow-control-path-audit", kind="diff", expect_red={"工具链/T-COMP-CODEGENSLOW"},
        old="**上面那句对照引用的路径在仓里不存在**",
        new="**上面那句对照引用的路径无误**",
        why="把 T-COMP-CODEGENSLOW 里**那句复核的定性**反过来 ⇒ 红集恰好 {工具链/"
            "T-COMP-CODEGENSLOW}。这一格最容易被读错的地方就在这：`probe` 前半段那条"
            "「对照 0.012 秒 vs 0.002 秒」是 §292 立的**结论依据**，而 2026-11-04 复核查出"
            "它引用的 `L4-domain/agent/prompt_build.bs` 全仓（含 `git log --diff-filter=A`）"
            "**从未存在**，真实路径 `L6-app/agent/prompt_build.bs` 今天量到 0.18 vs 6.03 秒。"
            "这句话一旦被抄成它的反面，下一轮就会拿那条复现不出来的对照去否决六档普查、"
            "把工时派回「只有个别文件慢」那个错方向。",
    ),
    dict(
        name="codeslow-slope-linear", kind="diff", expect_red={"工具链/T-COMP-CODEGENSLOW"},
        old="**至少二次、上档更陡**",
        new="**一次线性、上档不陡**",
        why="把六档普查的**结论**从「超线性」改成「线性」⇒ 红集恰好 {工具链/T-COMP-CODEGENSLOW}。"
            "★这条盯的是整格的**方向**：`want` 列的三个候选里，只有按输出长度平方那一类"
            "（①缓冲整体重扫 / ③重走符号表）与斜率 1.8→3.5 相符，而「②每行回溯找缩进」"
            "跟的是源文件尺寸 —— 实测 175373 字节的 `semacore` 只要 6.5 秒、6854 字节的"
            "`agent_ui_event` 要 120 秒，正好把它否掉。定性写反之后，下一轮会先去动缩进那条"
            "路径，而那是本格里唯一不该花工时的方向。",
    ),
    dict(
        name="codeslow-top-cost", kind="diff", expect_red={"工具链/T-COMP-CODEGENSLOW"},
        old="（0.089 秒/KB）",
        new="（0.0089 秒/KB）",
        why="把最高档的**单位成本**小数点挪一位 ⇒ 红集恰好 {工具链/T-COMP-CODEGENSLOW}。"
            "★为什么盯这一格而不是那个 120.23 秒：`120.23 秒` 这个字面量在本文件里出现"
            "**两次**（单档复测 + 六档表），按「命中恰好 1 次」那条护栏就进不去；而秒/KB 是"
            "把「120 秒」与「1.38 MB 输出」绑在一起的那个数 —— 挪一位之后它与低档的 "
            "0.012~0.020 只差一个量级，读起来就像「上档其实不陡」，正好是上一条注入想拦的"
            "那种误读，所以两条各钉一半：**定性**与**定量**。",
    ),
    dict(
        name="gatebit-no-witness", kind="diff", expect_red={"工具链/T-TOOL-GATEBIT"},
        old="**没有一支钉门禁**",
        new="**已有一支钉门禁**",
        why="把这一格的核心断言反写 ⇒ 红集恰好 {工具链/T-TOOL-GATEBIT}。★盯的是「38 支注入钉实现、零支钉门禁」这句话：它一旦被改成看上去像「已经有量具在量量具」，"
            "下一轮就不会再有人去立 `inject_gate_bite.py` —— 而 §297 的全部教训正是「**一道不可能红的门会一路绿着被引用**」。",
    ),
    dict(
        name="gatebit-declared-count", kind="diff", expect_red={"工具链/T-TOOL-GATEBIT"},
        old="**声明数**，不是处理数",
        new="**处理数**，不是声明数",
        why="把 `parser_cross` 那个 IR 读数的口径反写 ⇒ 只红这一格。★这一格最值得钉：改前它三份夹具全不存在时仍读 `files=3 pass=0 fail=0` + `RESULT: PASS` —— "
            "「声明数」与「处理数」只差两个字，而正是这两个字让「一份没跑」长得像「三份都过」。",
    ),
    dict(
        name="gatebit-rule-half", kind="diff", expect_red={"工具链/T-TOOL-GATEBIT"},
        old="且没印 `RESULT: SKIP`",
        new="且不管有没有印 `RESULT: SKIP`",
        why="把 §297 那条聚合器规则**去掉一半**（SKIP 那一半）⇒ 红集仍是单格。★规则现在写在这格的 `probe` 里而不是代码注释里，"
            "所以这一注钉的是「句子有没有被偷偷改松」：真的改松在 `all_gates.sh:447`（★那条四半判决 2026-11-05 实测在 447 行，"
            "§303 之前写的是 194 —— 行号会随聚合器长，钉不住就回这里重数），而**账本先红**至少让改的人先看一眼账本说什么。",
    ),
    dict(
        name="fullrun-never-red", kind="diff", expect_red={"工具链/T-TOOL-FULLRUN"},
        old="**一道恒红的门**",
        new="**一道从未红过的门**",
        why="§298 那一格的**要害**就是「恒红」两个字：运行段用 60 秒、同一批案在 `run.sh` 里预算 240 秒 ⇒ 那四案**每次**都红。"
            "把它反写成「从未红过」恰好是这道门此前在仓里的**实际状态**（从未有人跑到过末尾 ⇒ 一次也没红过），"
            "而这两种说法只差两个字，账本必须能分辨。",
    ),
    dict(
        name="fullrun-cause-moved", kind="diff", expect_red={"工具链/T-TOOL-FULLRUN"},
        old="红的不是实现，是那一档 60 秒",
        new="红的不是实现，是那一段语料",
        why="把「红因」从**天花板**挪到**语料**上 ⇒ 只红这一格。★这一句是逐案实测换来的（四案 `bscc --run` 各 0.7 秒 rc=0、"
            "`bshost --run` 114.1/115.2/115.7/114.9 秒 rc=0、两侧 stdout 逐字节相同）：改成「语料」就是把一份**已经量过**的归因"
            "悄悄换成一份没量过的，下一轮就会有人去动语料而不是动那个 60。",
    ),
    dict(
        name="fullrun-margin-gone", kind="diff", expect_red={"工具链/T-TOOL-FULLRUN"},
        old="**只剩 3.8%**",
        new="**余量充足**",
        why="删掉 240 那一档的**余量**读数 ⇒ 只红这一格。★这个数是「115.7 × 2 = 231 秒」推出来的，"
            "它是这一格「不许拿调小天花板当解法」那半句的唯一支撑；写成「余量充足」之后，把 240 降到 180 看起来就像安全的。",
    ),
    dict(
        name="fullrun-closed-early", kind="diff", expect_red={"工具链/T-TOOL-FULLRUN"},
        old="（部分，2026-11-04 §298）",
        new="（已收口，2026-11-04 §298）",
        why="把「部分」写成「已收口」⇒ 只红这一格。★这一格欠的是**一次真正的 `--full`**（4 小时量级），"
            "而 `done_by` 里那些已经落地的部分（三段天花板、124 点名、四案逐案实测）**恰恰最容易被读成整格收口** —— "
            "`want`/`done_by` 分栏就是为了让「做了什么」不能冒充「还欠什么」。",
    ),

    # ---- §300 新开 `T-TOOL-GATECEIL` + `T-TOOL-FULLRUN` 的 §300 补记 ----
    dict(
        name="gateceil-count", kind="diff", expect_red={"工具链/T-TOOL-GATECEIL"},
        old="★默认十七道里有 **15 道一个 `timeout` 都没有**",
        new="★默认十七道里有 **15 道都配有 `timeout`**",
        why="这一条的量**就是整格的全部内容**（15 / 2 / 3 三组计数是 `grep -c 'timeout '` 逐道数出来的）。"
            "把它反成「都有」⇒ 一个凭叙述就能写进账本的缺口，必须让账本自己红。"
            "★§302 之后这一条**更**要红，因为「都有」从此变成了一句**半个真话**：那 15 **份脚本**自己"
            "至今一个 `timeout` 都没有（实测各处数不变），上限是**聚合器**替它们持有的 ⇒ "
            "反写抹掉的是「配在哪儿」这一层：配在聚合器 = 一处、由 17 个数字各自推出来；"
            "配在 15 份脚本里 = 十五处各拍一个数（§62「一条规则不许写三处」的反面是这个）。",
    ),
    dict(
        name="gateceil-probe-agg", kind="diff", expect_red={"工具链/T-TOOL-GATECEIL"},
        old="★`grep -c timeout tests/all_gates.sh` = **0**",
        new="★`grep -c timeout tests/all_gates.sh` = **0**（★不写日期、不标注它就是现在时）",
        why="★这一条在 §302 **改了性质**，必须记：那句「= 0」是 §300 的实测，而 §302 给聚合器装上外层"
            "`timeout` 之后真实计数是 **5**（`:113`–`:115` 三处是**讲这一节的文字**、`:328`/`:331` 两处是机制）。"
            "⇒ 探针现在钉的是「**历史读数必须带着日期读**」：把 0 写成现在时，抹掉的是「聚合器自己"
            "如今也有天花板」这一层，而 `--run` 照样成功（★上一版这里翻成「= 3」，那个数当年是错的、"
            "今天仍是错的 —— 换成「不标注日期」才是本轮真会犯的那个错）。",
    ),
    dict(
        name="gateceil-order", kind="diff", expect_red={"工具链/T-TOOL-GATECEIL"},
        old="补的顺序按『这条路径最近完整跑完过没有』排",
        new="补的顺序按『有没有天花板』这个形状排",
        why="这一行是 §299/§300 反复用的**排序判据**本身：按形状补 = 先给那 15 道各拍一个数（会造恒红，§291），"
            "按「跑完过没有」补 = 先给从未跑完的 `--full` 补。★反写之后两个方向在文本上都通顺 ⇒ 只能靠账本钉。",
    ),
    dict(
        name="gateceil-closed-early", kind="diff", expect_red={"工具链/T-TOOL-GATECEIL"},
        old="（**已收口**，2026-11-05 §301 计时 + §302 预算）",
        new="（**部分**，2026-11-05 §301）**①已做**、★②仍欠：天花板一事本轮只量出范围并立案",
        why="§297/§298/§299 连续三轮都有「把没做的写成做过的」这一格（★本轮自己也撞过一次），"
            "所以这一条钉住 `done_by` 的状态词。★§302 之后它测的是**反方向**那一格：②已经落地了，"
            "把状态词写回「仍欠」同样要红 —— 同一个符号在两份账里各指一件事（§118），"
            "状态词错了，下一轮就有人**再配一遍预算**、把 17 个数字各改一次。",
    ),

    # ---- §302 新开：预算这一格的**四个内容**各钉一条 ----
    #   ★这一格的账本从「没数字」变成「有一串数字」，于是探针也得跟着钉**数字的来历**：
    #   规则、由规则算出的总预算、那几个故意留空的 0、以及 124 的归因 —— 少钉任何一个，
    #   下一轮都能凭一句通顺的话把它改写成另一种形状。
    dict(
        name="gateceil-rule-floor", kind="diff", expect_red={"工具链/T-TOOL-GATECEIL"},
        old="取值规则（机械可复算）= **max( 地板 60 秒, 3 × 该道样本最大值, 内部限时求和 + 60 秒 )**",
        new="取值规则（机械可复算）= **3 × 该道样本最大值**（★没有地板、也没有内部求和那一道护栏）",
        why="去掉的那两半各有实测后果：没有地板 ⇒ `utf8_out` 样本 **0.023 秒** ×3 = **0.069 秒**，"
            "比一次 fork 的抖动还小，那就是 §291 的恒红；没有「内部限时求和」⇒ `agent_llm` 会拿到 "
            "0.5 秒，而它自己三处 `timeout 90` 加起来是 **270 秒** ⇒ ★外面那一枪会在内层还合规地"
            "等着的时候把整道门杀掉。**这条规则的全部意义就是那两个护栏，翻掉规则 = 翻掉护栏。**",
    ),
    dict(
        name="gateceil-budget-vs-actual", kind="diff", expect_red={"工具链/T-TOOL-GATECEIL"},
        old="⇒ 用掉那份预算的 **23.0%**",
        new="⇒ 用掉那份预算的 **92%**",
        why="预算（3420 = 每道上限相加的最坏墙钟）与实测（788.033 = 今天真跑的全程）是**两个不同问题**的数，"
            "这一格靠那个比值活着。把它写成 92% ⇒ 下一轮有人以为「余量快用完」而去**收紧**天花板 —— "
            "★§298 那四案恒红恰恰就是这么来的（拿 60 去收 `--full` 的运行段）。"
            "★反过来把 3420 写成 789 也一样错：那是把「最坏挂多久」偷换成「跑了多久」"
            "（§302 第一版就在这里把 22% 手算错过一次，实数 23.09%，已在账本里就地认错）。",
    ),
    dict(
        name="gateceil-noceil-filling", kind="diff", expect_red={"工具链/T-TOOL-GATECEIL"},
        old="★全语料那三道填**明写的 0**，判决行印「无上限」而不是「0 秒」也不是空白，收尾单独数「无上限 N 道」",
        new="★全语料那三道也各配 **600 秒**上限（与内部逐段限时同数），判决行不必另印",
        why="那三道整道**从未完整跑完过一次**（`T-TOOL-FULLRUN`）⇒ 外面那个数只能猜，而 600 秒连"
            "「一片 6 分 18 秒」都装不下（★§300 实测的一片就到 11 案 / 6 分 18 秒，212 案的整道"
            "是 31 分 18 秒那一档）⇒ 这一条把 600 配上去 = 一道**恒红**的全量门禁。"
            "★「不许用把天花板调小让 `--full` 跑得快来交这一格」是 §300 的原文，探针钉的就是这句禁令。",
    ),
    dict(
        name="gateceil-attrib-bothhalves", kind="diff", expect_red={"工具链/T-TOOL-GATECEIL"},
        old="★归因两半都有读数：`rc=124` **且用时 ≥ 上限** 才判「超时被杀，不是实现红」",
        new="★归因只看退出码：`rc=124` 一律判「超时被杀，不是实现红」",
        why="合成夹具那两档是**同一个退出码、相反的归因**：`exit 124` 于上限 60 秒只用了 **0.002 秒**，"
            "按「只看 124」就被判成超时 —— ★方向与 §298 那四案（124 真是超时、却被当成实现不一致）相反，"
            "但丢的是同一层信息：**这一枪是谁打的**。留下的那一半（「124 而用时低于上限 ⇒ 是这道门自己"
            "返回 124」）才是这一格比 §298 多走的那一步。",
    ),
    dict(
        name="fullrun-shard-blind", kind="diff", expect_red={"工具链/T-TOOL-FULLRUN"},
        old="`CROSS_SHARD` 从此**三段都吃**",
        new="`CROSS_SHARD` 从此**仍只吃前端两段**",
        why="§300 对这一格的净收益全在这一句（此前运行段根本不认开关 ⇒ 一片 41 分、改后同一片 6 分 18 秒）。"
            "把「三段都吃」反回「只吃前端」正是改前的实际状态，账本必须能分辨这两个说法。",
    ),

]


def restore():
    shutil.copyfile(BASE, TARGET)


def changed_keys(out):
    """与金标逐键比对，返回「变了或消失了」的键集合。"""
    gold = read_lossy(GOLD)
    a, b = parse_keys(gold), parse_keys(out)
    return {k for k in set(a) | set(b) if a.get(k) != b.get(k)}


def run_gate(timeout=240):
    # ★**两侧都按 surrogateescape 解，不许用严格 UTF-8**（2026-10-27，bug.md §259）：
    #   字面量在 codegen 处被截到 **4095 字节**，而 `T-IMG-04` 的 `want`/`gap` 两格源文都
    #   超过这个数 ⇒ 印出来的那一行**可能断在一个 UTF-8 序列中间**。金标里因此存在
    #   非法字节，`text=True` 直接 UnicodeDecodeError（不是门禁坏，是**读它的方式**坏）。
    #   surrogateescape 把非法字节原样往返，比对仍然是**逐字节**的，不假装它是合法文本。
    p = subprocess.run([os.path.join(ROOT, "bin", "bshost"), TARGET, "--run", "--quiet"],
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
        # §421：写盘必须 newline=''（Windows 文本模式否则会把 \n 翻成 \r\n）
        open(TARGET, "w", encoding="utf-8", newline="").write(src.replace(inj["old"], inj["new"], 1))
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