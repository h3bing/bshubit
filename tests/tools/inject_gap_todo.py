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

# NICE 档的全部 8 条（域/ID 由金标实测列出，不是猜的）：
# 改分组循环会把这一整档吃掉，多一条少一条都算不符。
NICE_KEYS = {
    "文档/T-DOC-06", "文档/T-DOC-07",
    "网络/T-NET-11", "网络/T-NET-12", "网络/T-NET-07",
    "图片/T-IMG-01", "图片/T-IMG-04", "图片/T-IMG-05",
}
# 图片 + 渲染两域的全部 9 条：改域循环会把这两整域吃掉。
IMG_REN_KEYS = {
    "图片/T-IMG-01", "图片/T-IMG-02", "图片/T-IMG-03",
    "图片/T-IMG-04", "图片/T-IMG-05",
    "渲染/T-REN-01", "渲染/T-REN-02", "渲染/T-REN-03",
}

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
            "红集 = NICE 档全部 8 条，**恰好等于**金标里实测的那 8 条，既不多也不少。"
            "上界用 `SEV_WEAK`（=2）而不是字面量："
            "**第一版我写的是 `sev > 1`，结果 WEAK 档也被一起吃掉、多红 6 条** —— "
            "`SEV_WEAK` 是 2，`1` 在中间，等于砍了两档。"
            "这种「差一个常量值」的注入错，只能靠实得红集与登记红集比对发现。",
    ),
    dict(
        name="dom-loop-truncate", kind="diff",
        expect_red=set(IMG_REN_KEYS) | {"HDR:图片", "HDR:渲染"},
        old="        when dom > DOM_RENDER:",
        new="        when dom > DOM_NET:",
        why="把域循环上界从 RENDER(3) 砍到 NET(1) ⇒ **图片与渲染两域整域消失**，"
            "文档与网络仍在。红集 = 这两域的 9 条 + **两个域标题行** —— "
            "标题行的缺席单列成 `HDR:*`，证明「域没了」与「域在但条目挪了」"
            "（`dom-reassign`）在本门禁里**分得开**。"
            "**这条与上面 `sev-loop-truncate` 是同一个坑，连栽两次**："
            "第一版我写 `when dom > DOM_IMAGE`（=2），结果**图片域照印、只掉了渲染域**，"
            "少红 5 条。边界该取**最后一个要保留的域**（这里保留文档+网络 ⇒ 取 DOM_NET），"
            "而不是「第一个要去掉的域」—— 后者会把要去掉的那一域也留下。",
    ),
]


def restore():
    shutil.copyfile(BASE, TARGET)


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
            m = re.match(r"^  (T-[A-Z]+-\d+)( |$)", line)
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
    gold = open(GOLD, encoding="utf-8").read()
    a, b = parse_keys(gold), parse_keys(out)
    return {k for k in set(a) | set(b) if a.get(k) != b.get(k)}


def run_gate(timeout=240):
    p = subprocess.run([os.path.join(ROOT, "bin", "bshost"), TARGET, "--run", "--quiet"],
                       cwd=ROOT, capture_output=True, text=True, timeout=timeout)
    return p.returncode, p.stdout + p.stderr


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
        open(TARGET, "w", encoding="utf-8").write(src.replace(inj["old"], inj["new"], 1))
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