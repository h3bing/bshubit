#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""量具的量具 —— 给**门禁自己**做反向注入证明（2026-11-05 §303，账本 `T-TOOL-GATEBIT`）.

为什么需要它
------------
默认集那十七道门，此前**没有任何东西证明它们会红**。§297 一口气抓出四道「恒绿」的门
（`scan.sh` 根本不印判决行也不按判据退出、`no_line_continuation.sh` 恒红、
`agent_llm_wired_stdio.sh` 缺件时 `RESULT: SKIP` + exit 0、聚合器把「没印」读成「没过」），
靠的是**人逐道手动喂坏输入**。那次之后没有留下任何**可重跑**的东西 ——
也就是说：今天这十七道里再出现一道「判据写歪、永远红不了」的门，
唯一的发现方式还是**有人再手动喂一遍**。

本工具把那次手工动作变成登记表：每条 = **门名 × 注入机制 × 期望的档位**，
每条跑三档 —— 基线必绿 ⇒ 注入必到期望档 ⇒ 还原必回绿。
「还原必回绿」不是走过场：它同时证明这份注入**没有漏在树里**（见下面「崩在中间会怎样」）。

跑法**复用聚合器**，不抄判据
--------------------------
每条注入都跑 `bash tests/all_gates.sh --gate=<那道门>`，读的是**聚合器自己那一行判决**
（`PASS` / `FAIL` / `SKIP`）与整条命令的退出码。为什么非要绕这一圈而不是直接
`bash tests/<那道>.sh`：

    ① 天花板在那一道里（`GATES` 每道一个上限，§302）；
    ② `RESULT: SKIP` 那一档**只在聚合器里**（单跑时 shell 只看到 rc=0）；
    ③ 「绿 = rc==0 ∧ 有 PASS 行 ∧ 无 FAIL 行 ∧ 无 SKIP 行」那四半判决全仓只有**这一份**
       （§62「一条规则不许写三处」—— 本工具再抄一份，两份就会开始分家）。

每道的**上限数字也不在这里再写一遍**：从 `tests/all_gates.sh` 的 `GATES` 数组里读，
本工具拿它当「单档墙钟护栏」（超了就是聚合器没走 `--gate` 那半边、在跑整集）。

注入的三条纪律
--------------
* **只碰便宜的档位**：`sema_cross` 一遍 485 秒，三档 = 16 分钟，且它要的钩子是往语料里塞
  夹具（会连带被 `scan` / `lexer` / `parser` 看见）。本轮配的都是 0.02–0.2 秒的门，
  唯一两道贵的（`scan.sh` 基线 81 秒、挂死档 60 秒）各有各为什么，见登记表下注。
* **基线绿按「门」跑一次，还原绿按「条目」跑**：同一道门的基线与还原是同一句命令，
  逐条再跑一遍基线只是把墙钟翻倍；而**还原**那一半才是必须逐条验的（它证明这条注入
  自己没在树里留下东西）。
* **期望档位取的是聚合器的词**：`FAIL` / `SKIP` / 以及 `FAIL` 且输出里有「超时被杀」
  （= 外面那一枪打的，不是实现红，§302 的归因那一格）。**挂死与红是两种读数**，
  混记会把「预算不够」当成「判据承重」。

崩在中间会怎样
--------------
所有改动都在 `try/finally` 里还原，且还原后**逐字节比对**；比对不过就单独报 `!!` 并
退出码 2。另外：① 启动时若发现上一轮留下的 `.gatebite/` 目录，**直接拒绝开跑**
（不猜、也不删别人的东西）；② 同一时刻只许跑一个实例（两份同时改同一份基件会把彼此
的还原比对照成假的）；③ 临时件（挂死桩）写在 `/tmp`，不进仓。

用法
----
    python3 tests/tools/inject_gate_bite.py            # 全部条目
    python3 tests/tools/inject_gate_bite.py --list     # 只列登记表，不跑任何东西
    python3 tests/tools/inject_gate_bite.py --only=scan-fake-cc   # 只跑一条

退出码：0 = 每条都落在期望档位；1 = 有条目不落在；2 = 拒绝开跑 / 还原没验过。

★**给改这个文件的人留一句**：模块级**别**写 `BASE` / `TARGET` / `SRC` / `GATE` / `GBASE` 这类
键名 —— `tests/inject_base_sync.sh`  glob 的是 `tests/tools/inject_*.py`，它**按键名**发现配对，
写了它就会要求一份逐字节相同的基件（本工具的受害者都藏在 `Bite(...)` 的参数里，不在模块级，
正是为了不被那张网当成注册项；§303 查出「键名不合规 ⇒ 基件逃在网外」是同一条规则的**反方向**）。
"""
import glob
import os
import re
import shutil
import signal
import subprocess
import sys

# ★Windows 适配：原生 python 的 stdout 默认按 locale（GBK）编码，本工具打印的
#   `⇒`（U+21D2）等字符 GBK 编不出来 ⇒ 一遇到失败说明就 UnicodeEncodeError 当场崩，
#   真正的失败项反而看不见。统一把 stdout 钉成 UTF-8（与本仓金标/聚合器一致）。
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# ★2026-11-22（bug.md §400）：本文件跑在 Git Bash 的 python 上，`ROOT` 是
#   `E:\bshubit` 这种**宿主**形式；而 `subprocess.run(["bash", AGG, …])` 交给的是
#   bash —— 反斜杠在 bash 里是转义，`E:\bshubit\tests\all_gates.sh` 被读成
#   `E:bshubittestsall_gates.sh`，实测报 `/bin/bash: E:bshubittestsall_gates.sh:
#   No such file or directory`、rc=127、聚合器一行判决都没有（NOVERDICT）。
#   于是每条 bite 都「不落位」，而红因是**路径形态**，不是判据。
#   凡是要交给 bash 的路径一律走 `_posix`；只在 python 自己手里用的（os.path.*）
#   保持宿主形态，不绕。
def _posix(p):
    """宿主路径 → MSYS 路径。`E:\\x` → `/e/x`；`E:/x` 同样处理（Git Bash 不认 `E:/`）。"""
    q = p.replace("\\", "/")
    if len(q) >= 2 and q[1] == ":" and q[0].isalpha():
        return "/" + q[0].lower() + q[2:]
    return q


# ★2026-11-22（bug.md §402）：`subprocess.run(["bash", …])` 在本机**不是** Git Bash。
#   python 是 Windows 原生程序，`CreateProcess` 找可执行件的顺序是
#   应用目录 → **System32** → 16 位系统目录 → Windows 目录 → 当前目录 → PATH，
#   而 `C:\Windows\System32\bash.exe` 存在（WSL 的启动器）⇒ 裸名 `bash` 命中 **WSL**。
#   WSL 只把 `WSLENV` 点名的变量带进 Linux 侧（本机 WSLENV 为空 ⇒ 子 bash 只剩
#   14 个变量、PATH 全成 `/mnt/…`），于是 `BSCC` / `BSAGENT` / `CROSS_SHARD` 全数丢失：
#   实测 `scan-fake-cc` 读到 PASS（真跑 134 秒）、`sema_cross` 的 1/40 分片失效
#   （全量 485 秒 × 三档）、`bscc_ident` / `name_uniq` / `agent_llm_wired_stdio`
#   三道基线在 WSL 的 PATH 下直接红 ⇒ 「基线不绿」一排。
#   ★判据（可重跑）：`bash -c 'env | wc -l'` 裸名 = 14、换 Git Bash 绝对路径 = 125；
#   同一份 `env` 里 `FOO=bar` 裸名收不到、绝对路径收得到。
#   ★不硬编码安装路径：从 **Windows 形态**的 PATH 里找 `bash.exe` 并**排除
#   `\windows\system32` / `\windows\syswow64`**（那两个是 WSL）；找不到就退回裸名
#   （Linux/macOS 上本来就对）。
#   ★`sh` / `cmd` 不背这个锅：System32 里没有 `sh.exe`，`cmd.exe` 本来就该是系统那个。
def _bash_exe():
    if os.name != "nt":
        return "bash"
    for d in os.environ.get("PATH", "").split(os.pathsep):
        if not d:
            continue
        p = os.path.join(d, "bash.exe")
        low = os.path.normcase(p)
        if not os.path.isfile(p):
            continue
        if "\\windows\\system32\\" in low or "\\windows\\syswow64\\" in low:
            continue
        return p
    return "bash"

# ★`subprocess.run` 已经 `cwd=ROOT` ⇒ 直接给**仓库相对**路径，两形态问题一次绕开
#   （`E:/…` 不是 MSYS 路径，Git Bash 同样不认，实测 `/bin/bash: E:/bshubit/…:
#   No such file or directory`）。
AGG = "tests/all_gates.sh"
# ★2026-11-22：原先写 `SCRATCH = "/tmp/bshubit_gatebite"`。Windows 的 Python 不认
#   POSIX 根，`/tmp/…` 会落在**当前盘根**（本机 = `E:\tmp\…`），既在仓库之外、
#   又不是任何地方都有的目录；同时它还是 `.gitignore` 里 `/tmp/` 想排除的那类东西。
#   改锚在仓库内、已被 .gitignore 排除的 `.temp/` 下。
# ★`SCRATCH` 要**两份形态**（§402 同轮）：python 自己 `open/makedirs/rmtree` 用**宿主**形态；
#   而它作为 `BSCC` / `BSAGENT` 的值交给 bash 时必须是 **MSYS** 形态 ——
#   写成 `_posix(...)` 的话，python 侧会把它落在 `E:\e\bshubit\…`（Windows 把
#   `/e/…` 读成「当前盘根下的 e 子目录」），于是「python 写在 A 处、bash 读 B 处」，
#   `hang-outer-ceiling` 那条的挂死桩就指向一个不存在的文件。
SCRATCH = os.path.join(ROOT, ".temp", "gatebite")   # python 侧：宿主形态
SCRATCH_MSYS = _posix(SCRATCH)                        # 交给 bash 的 env：MSYS 形态
BITE_DIR = os.path.join(ROOT, ".gatebite")          # name_uniq 那条的临时夹具目录
WALL_PAD = 180                                       # 单档墙钟 = 该道上限 + 这个余量


def die(msg, code=2):
    print("!! " + msg)
    print("RESULT: FAIL")
    sys.exit(code)


def load_ceilings():
    """从聚合器的 `GATES` 数组读「门名 -> 上限秒」——★不在这里抄第二份数（§62）."""
    ceil = {}
    with open(AGG, encoding="utf-8") as f:
        for line in f:
            m = re.match(r'^\s+"([A-Za-z0-9_]+\.sh):([^:]*):([0-9]+)"$', line)
            if m:
                ceil[m.group(1)] = int(m.group(3))
    if len(ceil) < 28:
        die("从 %s 的 GATES 数组只读出 %d 条上限（<17）⇒ 聚合器那张表的形状变了，"
            "本工具的墙钟护栏就没有依据了" % (AGG, len(ceil)))
    return ceil


CEIL = load_ceilings()
BASH = _bash_exe()        # §402：Windows 上裸名 `bash` 是 WSL，不是 Git Bash

# ---------------------------------------------------------------- 单条注入的机制
# 三种机制，各自的「为什么只有这一种」写在登记表下注里：
#   env      —— 改环境变量里的**被测件**（假编译器 / 缺失的交付件）。不落盘 ⇒ 还原=不传。
#   append   —— 往一份**已入库**的文件末尾加几个字节。还原=写回原字节 + 逐字节比对。
#   files    —— 新建临时文件。还原=删除（并删空目录）。

class Bite:
    def __init__(self, bid, gate, expect, why, env=None, append=None, files=None, remove=None, base_env=None):
        self.id = bid
        self.gate = gate
        self.expect = expect          # "FAIL" | "SKIP" | "TIMEOUT"
        self.why = why
        self.env = env or {}
        self.append = append or []    # [(相对路径, bytes)]
        self.files = files or {}      # {相对路径: 文本}
        self.remove = remove or []    # [相对路径]（移走一份在库件，还原=移回）
        self.base_env = base_env or {}  # 基线/还原档透传的环境（如 CROSS_SHARD 小分片）
        self._orig = {}               # 相对路径 -> 原字节 / None（原本不存在）

    def apply(self):
        for rel, data in self.append:
            p = os.path.join(ROOT, rel)
            if not os.path.isfile(p):
                raise RuntimeError("注入目标不存在: %s" % rel)
            self._orig[rel] = open(p, "rb").read()
            with open(p, "wb") as f:
                f.write(self._orig[rel] + data)
        for rel in self.remove:
            p = os.path.join(ROOT, rel)
            if not os.path.isfile(p):
                raise RuntimeError("remove 目标不存在: %s" % rel)
            tmp = os.path.join(SCRATCH, os.path.basename(rel) + ".bite_away")
            os.makedirs(SCRATCH, exist_ok=True)
            shutil.move(p, tmp)
            self._orig[rel] = tmp          # 记移走后的暂存路径，undo 移回
        for rel, text in self.files.items():
            p = os.path.join(ROOT, rel)
            if os.path.exists(p):
                raise RuntimeError("临时夹具已经存在，不覆盖: %s" % rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            self._orig[rel] = None
            # §421：写盘必须 newline=''（Windows 文本模式否则会把 \n 翻成 \r\n）
            with open(p, "w", encoding="utf-8", newline="") as f:
                f.write(text)

    def undo(self):
        """还原，返回**没验过**的清单（空 = 全部逐字节对上）。"""
        bad = []
        for rel, raw in self._orig.items():
            p = os.path.join(ROOT, rel)
            if isinstance(raw, str):
                shutil.move(raw, p)        # remove 档：从暂存处移回
                if not os.path.isfile(p):
                    bad.append("%s 移回后不存在" % rel)
            elif raw is None:
                try:
                    os.remove(p)
                except OSError as e:
                    bad.append("%s 删不掉: %s" % (rel, e))
            else:
                with open(p, "wb") as f:
                    f.write(raw)
                if open(p, "rb").read() != raw:
                    bad.append("%s 还原后与保存的原字节**不一致**" % rel)
        self._orig = {}
        if self.files:
            # 只在自己确实是空的时候删目录；不为空 = 别人也有东西，留着并说一声。
            try:
                os.rmdir(BITE_DIR)
            except OSError:
                pass
        return bad


# ---------------------------------------------------------------- 登记表
# ★每条都写明「期望哪一档」与「这条量的是聚合器的哪一半」。
BITES = [
    Bite("scan-fake-cc", "scan.sh", "FAIL",
         "假编译器对每份文件都输出 0 字节、退出码 0 ⇒ 那道**负对照**（`tests/errors/"
         "mutability.bs` 必须被诊断出至少一条）必须把整道门按红。§297 实测：没有负对照时"
         "它读起来与真跑一遍**逐字相同**（`files=216 clean=216`）。⇒ 这条量的是"
         "「判据能区分『都干净』与『没人看』」，代价在基线那档（真跑 81 秒），"
         "注入那一档 0.2 秒都花不到。",
         env={"BSCC": "/bin/true"}),
    Bite("bscc_ident-fake-cc", "bscc_ident.sh", "FAIL",
         "引导器标识符那道门没有负对照，但它的判据是「报错条数必须==2」⇒ "
         "假编译器一条不报，第一格就红。这条与上一条同族，量的是**同一件事在另一道门里"
         "也确实成立**（不是「多一道门」的凑数：它的基线只有 0.1 秒）。",
         env={"BSCC": "/bin/true"}),
    Bite("agent-no-binary-SKIP", "agent_llm_wired_stdio.sh", "SKIP",
         "★期望的是 **SKIP** 而不是 FAIL：交付件不存在时这道门自己报告没跑并 `exit 0`。"
         "单看 shell 的 rc 它是 0 = 过；只有聚合器那一档把它读成「不算绿」（§297 抓出的"
         "第二半）。⇒ 这条量的正是**本工具为什么必须绕聚合器**那一圈。",
         env={"BSAGENT": SCRATCH_MSYS + "/no_such_bsagent"}),
    Bite("base-one-byte", "inject_base_sync.sh", "FAIL",
         "往一份**在册**基件（`lz4_block_inject_base.bs`，由 `inject_lz4_block.py` 的 "
         "`BASE`/`BASE2` 在册）末尾加一个字节 ⇒ 基线与被验对象不再逐字节相同 ⇒ DIFF。"
         "这条量的是同步网自己：它数的是**键名**，所以键名不合规矩的工具（`BAK`）"
         "根本不在网里 —— bug.md §303 记了这一格。",
         append=[("tests/data/lz4_block_inject_base.bs", b"\n")]),
    Bite("gold-bad-byte", "utf8_out.sh", "FAIL",
         "金标里塞一个孤立前导字节 `0xe7`（§242 那个形状：超长字面量被词法层静默截断、"
         "截点切进多字节字符里）⇒ 严格解码必须失败。★不选 `gap_todo.out`：那是账本的金标，"
         "它自己有一份 `--selftest` 在动，两份证据别撞在同一件上。",
         append=[("tests/expected/agent_budget.out", b"\xe7")]),
    Bite("closure-dup-fn", "name_uniq.sh", "FAIL",
         "新建两份临时 `.bs`（`.gatebite/`），同一个 import 闭包里声明**同名同型**的 `fn` "
         "⇒ 正是 §282 里 `--check` 完全静默的那一档，本闸必须指名。这条量的是「新加的门禁"
         "自己的判据接没接上」，而它用的机制是**建文件**而不是改文件（还原=删除）。",
         files={".gatebite/a.bs": 'import "b.bs"\nfn bite_dup(x: I32) -> I32:\n    return x\n',
                ".gatebite/b.bs": 'fn bite_dup(x: I32) -> I32:\n    return x\n'}),
    Bite("xref-phantom-gapname", "xref_ledger.sh", "FAIL",
         "往一份**已入库**的文档（`ARCH_REVIEW.md`）末尾追加一行「引用缺口『本 Bite 自己造的假名』」"
         "⇒ 名单里没有这一条 ⇒ 必须红。这条量的是 ① 那半（缺口名子集判定）**端到端**接在聚合器"
         "那一圈上。★假名在本文件里一律**拆成两段拼**（`b\"T-\" + b\"…\"`）：本门判的是**源码文本**，"
         "而本文件正被它扫 —— 写成整串就等于在自己的量具上刻一个假名，主判先把探针读成缺陷"
         "（本轮实测过：门扩到未入库文件之后，第一批红里有三处来自自家注释与自家探针）。"
         "★机制口径也随本轮改：名单已是「已入库 ∪ 未入库但没被 .gitignore 排除」，"
         "`files=` 那种新建临时件如今**也在射程内**；这里仍走 `append`，为的是量「已入库正文里"
         "指一个不存在的缺口名」那一档真形状。",
         append=[("ARCH_REVIEW.md", b"\n<!-- gate-bite: cite gap " + b"T-" + b"GATE-BITE-PHANTOM -->\n")]),
    Bite("xref-phantom-section", "xref_ledger.sh", "FAIL",
         "同一处追加的是一个**远大于** bug.md 现存最大节号的节号（同样拆开写，理由同上一条）⇒ ② 那半必须红。"
         "★这一条与上一条分家是因为**两个判定读的是两份名单**（账本 `id:` 与 `^## §` 标题），合成一条就变成"
         "「一条红掩盖另一条根本没跑」；代价同上一条（基线 6 秒级）。",
         append=[("ARCH_REVIEW.md", b"\n<!-- gate-bite: cite bug.md " + "§".encode() + b"99999 -->\n")]),
    Bite("hang-outer-ceiling", "bscc_ident.sh", "TIMEOUT",
         "★期望的是**超时被杀**而不是实现红：把被测件换成一个只睡不回的桩 ⇒ 这道门自己"
         "没有内部限时（`bscc_ident` 全道无 `timeout`），于是**必须**由聚合器外面那一枪"
         "（`timeout -k 10 60`）在 60 秒处杀掉，并且聚合器要**点名这是预算不是红**"
         "（§302 那句「归因不含糊」）。§302 记下过：十七道的上限此前**只咬过合成的挂死**，"
         "而那一枪是当场造的；这一条把它变成**登记表里可重跑的一档**。代价 = 该道上限 60 秒。",
         env={"BSCC": SCRATCH_MSYS + "/hang.sh"}),
    Bite("sema-missing-negfixture", "sema_cross.sh", "FAIL",
         "显式追加的五份负例是**手写的契约**（§297：缺一份不许被 `[ -f ] || continue` "
         "静默吞掉）⇒ 移走一份（`tests/errors/mutability.bs`）必须把整道门按红，"
         "读数 `FAIL 显式追加的负例不存在`。量的是「语料契约」那一半判据。"
         "★用 remove 机制而不是 append：这份负例参与语料，往里塞内容两侧都会诊断出"
         "同样的错、诊断比对仍然一致 —— 只有**缺席**才是这半判据的必红形状。"
         "代价 = 该道小分片基线（CROSS_SHARD=1/40 约 11 秒；全量 485 秒不在此跑）。",
         remove=["tests/errors/mutability.bs"], base_env={"CROSS_SHARD": "1/40", "PROGRESS_EVERY": "100"}),
    Bite("gui-selfplay-negfail", "gui_selfplay_gate.sh", "FAIL",
         "★D-17 消账②：把 §423 那一条负档接进登记表。门的正常臂多一个 env 旋钮 "
         "`GUI_SP_EXPECT_FAIL`（默认不设 ⇒ 命令逐字节不变），设成 43 就是把第 43 项的"
         "期望取反：自交互 `ok_count` 43→42、退出码 0→1，金标对表当场不符 ⇒ 聚合器必须"
         "读成 FAIL。这一条量两半：①门的判据**接得上「某条断言被弄红」**（四样读数替代挡不住"
         "恒真，§423）；②这一档的红能一路穿到聚合器那一圈（判据不抄第二份）。"
         "★与假交付件那一类分家：那条量的是「判线缺席即红」，本条只碰正常臂这一条命令；"
         "两者都不改被测源码，还原 = 不传这个 env。代价 = 该门基线（实测 13.6 秒）×3。",
         env={"GUI_SP_EXPECT_FAIL": "43"}),
]

STATUS_RE_TMPL = r'\b(PASS|FAIL|SKIP)  \(%s, '
KILLED_MARK = "超时被杀"


def run_phase(gate, env=None):
    """跑一档：返回 (档位, rc, 是否被上限杀掉, 该道自报秒数, 原文)。"""
    e = dict(os.environ)
    if env:
        e.update(env)
    cmd = [BASH, AGG, "--gate=" + gate]
    try:
        p = subprocess.run(cmd, cwd=ROOT, env=e, timeout=CEIL[gate] + WALL_PAD,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    except subprocess.TimeoutExpired as ex:
        out = (ex.output or b"").decode("utf-8", "replace")
        return ("NOWALL", -1, False, "", out)
    out = p.stdout.decode("utf-8", "replace")
    m = re.search(STATUS_RE_TMPL % re.escape(gate), out)
    tier = m.group(1) if m else "NOVERDICT"
    sec = ""
    if m:
        # ★秒数取的是**聚合器自己那行**里的读数（它有自己的表），不是这里另掐一只钟。
        tail = out[m.end():out.index("\n", m.end())] if "\n" in out[m.end():] else out[m.end():]
        s = re.search(r'([\d.]+)s', tail)
        sec = s.group(1) if s else ""
    return (tier, p.returncode, KILLED_MARK in out, sec, out)


def judge(expect, tier, rc, killed):
    """把一档读数对到期望上；返回 (是否合期望, 说明)。"""
    if expect == "GREEN":
        return (tier == "PASS" and rc == 0, "期望 PASS/rc0，读到 %s/rc%s" % (tier, rc))
    if expect == "FAIL":
        if tier != "FAIL":
            return (False, "期望 FAIL，读到 %s" % tier)
        if killed:
            return (False, "读到 FAIL 但那是**超时被杀** ⇒ 红的原因是预算，不是这条注入")
        return (True, "FAIL/rc%s，且不是外面那一枪" % rc)
    if expect == "SKIP":
        return (tier == "SKIP", "期望 SKIP，读到 %s" % tier)
    if expect == "TIMEOUT":
        if tier != "FAIL" or not killed:
            return (False, "期望「FAIL + 超时被杀」，读到 %s / 超时标记=%s" % (tier, killed))
        return (True, "FAIL + ★超时被杀（归因写明了是上限）")
    return (False, "登记表里写了未知期望 %r" % expect)


def main():
    # ★D-34（2026-12-20）：被外层天花板（all_gates 的组级 TERM，或 timeout 的 TERM）杀掉时
    #   默认动作是**立刻终止，finally 不跑** ⇒ 正在做的注入原样留在树里（实测把
    #   tests/errors/mutability.bs 删了没还原，下一轮 gatebite 基线假红）。装信号处理把
    #   TERM/INT/HUP 转成 SystemExit ⇒ 走到下面的 finally 逐条 undo（逐字节还原+核验）。
    #   SIGKILL 无法捕获，所以外层要给 TERM 后的宽限（cross_timeouts.sh：TERM→3s→KILL）。
    def _sig_exit(signum, _frame):
        raise SystemExit(128 + signum)
    for _nm in ("SIGTERM", "SIGINT", "SIGHUP"):
        _sig = getattr(signal, _nm, None)
        if _sig is not None:
            try:
                signal.signal(_sig, _sig_exit)
            except (ValueError, OSError):
                pass
    argv = sys.argv[1:]
    if "--list" in argv:
        for b in BITES:
            print("%-22s %-26s 期望 %-7s 机制 %s" % (
                b.id, b.gate, b.expect,
                "env" if b.env and not b.append and not b.files else
                ("append" if b.append else ("files" if b.files else
                ("remove" if b.remove else "?")))))
        print("条目 %d / 门 %d" % (len(BITES), len({b.gate for b in BITES})))
        print("RESULT: PASS")
        return 0
    only = [a.split("=", 1)[1] for a in argv if a.startswith("--only=")]
    for o in only:
        if o not in {b.id for b in BITES}:
            die("--only=%s 不在登记表里（可选：%s）" % (o, ", ".join(b.id for b in BITES)))
    bites = [b for b in BITES if not only or b.id in only]

    if os.path.isdir(BITE_DIR):
        die("上一轮留下的 %s 还在 ⇒ 拒绝开跑（不猜它是不是本轮那份，也不删）。"
            "确认后可手工移除再跑。" % BITE_DIR)
    lock = _acquire_singleton()

    os.makedirs(SCRATCH, exist_ok=True)
    hang = os.path.join(SCRATCH, "hang.sh")
    with open(hang, "w", encoding="utf-8", newline="") as f:
        f.write("#!/bin/sh\nexec sleep 3600\n")
    os.chmod(hang, 0o755)
    open(os.path.join(SCRATCH, "no_such_bsagent"), "w", newline="").close()
    os.remove(os.path.join(SCRATCH, "no_such_bsagent"))   # 要的就是「不存在」

    print("=== 量具的量具：%d 条注入 / %d 道门（跑法走 all_gates.sh --gate=，判据不抄第二份）===" %
          (len(bites), len({b.gate for b in bites})))
    print("每道门先跑一档基线；每条注入再各跑「注入」与「还原」两档。")
    print()

    rows = []
    leaks = []
    baselined = set()
    rc_all = 0
    try:
        for b in bites:
            if b.gate not in baselined:
                tier, rc, killed, sec, out = run_phase(b.gate, env=b.base_env)
                ok, note = judge("GREEN", tier, rc, killed)
                rows.append(("%s#baseline" % b.gate, "GREEN", tier, rc, sec, ok, note))
                if not ok:
                    print("!! 基线不绿: %s ⇒ %s ⇒ **这条门现在的绿都不承重**，注入档跑了也说明不了什么"
                          % (b.gate, note))
                    print("".join(out.splitlines(True)[-12:]))
                    rc_all = 1
                baselined.add(b.gate)

            b.apply()
            tier, rc, killed, sec, out = run_phase(b.gate, env={**b.base_env, **b.env})
            ok, note = judge(b.expect, tier, rc, killed)
            rows.append((b.id, b.expect, tier, rc, sec, ok, note))
            if not ok:
                rc_all = 1
                print("!! 注入没落进期望档: %s ⇒ %s" % (b.id, note))
                print("\n".join(out.splitlines(True)[-12:]))
            bad = b.undo()
            if bad:
                leaks.extend(bad)

            tier, rc, killed, sec, out = run_phase(b.gate, env=b.base_env)
            ok2, note2 = judge("GREEN", tier, rc, killed)
            rows.append(("%s#restored" % b.id, "GREEN", tier, rc, sec, ok2, note2))
            if not ok2:
                rc_all = 1
                print("!! ★还原后不绿: %s ⇒ %s（★这条注入可能漏在树里，见下面「还原核验」）" % (b.id, note2))
    finally:
        for b in bites:
            leaks.extend(b.undo())
        shutil.rmtree(SCRATCH, ignore_errors=True)
        _release_singleton(lock)
        if os.path.isdir(BITE_DIR):
            try:
                os.rmdir(BITE_DIR)
            except OSError:
                print("!! %s 非空，没敢删（里面有不是本轮建的东西？）" % BITE_DIR)

    print()
    print("%-26s %-8s %-10s %-4s %-9s %s" % ("档", "期望", "读到", "rc", "自报秒", "判定"))
    for name, exp, tier, rc, sec, ok, note in rows:
        print("%-26s %-8s %-10s %-4s %-9s %s" % (
            name[:26], exp, tier, rc, sec or "-", "✓" if ok else "✗ " + note))
    n_ok = sum(1 for r in rows if r[5])
    print("------------------------------")
    print("档 %d 个：落在期望位 %d / 不落在 %d（★「读到 NOVERDICT」不是 0 秒那种小毛病，"
          "是聚合器根本没给这道门下判决）" % (len(rows), n_ok, len(rows) - n_ok))
    if leaks:
        print("!! 还原核验**没过**的清单：")
        for l in leaks:
            print("   %s" % l)
        print("RESULT: FAIL")
        return 2
    print("还原核验：改过的文件逐字节对上、建的临时文件已删、临时目录已删")
    if rc_all == 0:
        print("全部 %d 条注入都落进期望档" % len(bites))
        print("RESULT: PASS")
    else:
        print("有注入不落进期望档 ⇒ 那一道门的判据**今天不承重**")
        print("RESULT: FAIL")
    return rc_all


# ---- 单实例锁 ----
# ★2026-11-22：原版是 `os.listdir("/proc")` + `_is_self` 读 `/proc/<pid>/cmdline`。
#   **Windows 没有 /proc** —— `os.listdir` 直接 FileNotFoundError，工具在 main 里
#   就崩了（实测 `gatebite_gate` rc=1，栈顶就停在这一行），也就是这道门在
#   Windows 上**从来没有真正跑起来过**，而金标是 29 行绿。
# ★改用**独占建文件**（`O_EXCL`，原子）而不是「扫进程列表看有没有别人」：
#   后者有竞态 —— 别人可能正好走在 `os.makedirs(BITE_DIR)` 之前那一刻，扫不到；
#   而且它要求「读别人的命令行」，这本身就是平台相关的脆弱接口。
# ★残壳要能自愈：进程被 kill -9 留下的锁文件，看里面记的 pid 还活不活 ——
#   活着才拒绝，死了就当残壳收掉。判据宁可漏拒也不能把合法实例锁在门外。
# ★锁也锚在仓库内（`.temp/` 已被 .gitignore 排除）：`tempfile.gettempdir()` 在本机
#   返回 `C:\Users\…\AppData\Local\Temp` —— 那是**仓库之外**，且随机器变。
LOCK_PATH = os.path.join(ROOT, ".temp", "gatebite.lock")


def _pid_alive(pid):
    """进程还活着吗 —— POSIX 用 `kill(pid,0)`，Windows 用 `OpenProcess`。"""
    if os.name != "nt":
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:            # 存在但不归自己 —— 也是「活着」
            return True
        return True
    import ctypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    h = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
    if not h:
        return False
    k32.CloseHandle(h)
    return True


def _acquire_singleton():
    os.makedirs(os.path.dirname(LOCK_PATH), exist_ok=True)
    while True:
        try:
            fd = os.open(LOCK_PATH, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
        except FileExistsError:
            try:
                with open(LOCK_PATH, "r", encoding="utf-8") as f:
                    old = int((f.read().strip() or "0").split()[0])
            except (OSError, ValueError, IndexError):
                old = 0
            if old and _pid_alive(old):
                die("已有另一个 inject_gate_bite.py 在跑（pid %d）⇒ 拒绝：两份会改同一份基件，"
                    "彼此的「还原逐字节比对」会被对方顶成假读数。" % old)
            try:
                os.remove(LOCK_PATH)
            except OSError:
                die("锁 %s 在，但既读不出 pid、也删不掉 ⇒ 不猜，拒绝开跑。" % LOCK_PATH)
            continue
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write("%d\n" % os.getpid())
        return LOCK_PATH


def _release_singleton(lock):
    try:
        os.remove(lock)
    except OSError:
        pass


if __name__ == "__main__":
    sys.exit(main())
