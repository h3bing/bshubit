#!/usr/bin/env bash
# ================================================================
# 反向注入基线同步门禁
#
# 每个 `tests/tools/inject_*.py` 都把「干净基线」放在 `tests/data/*_inject_base.bs`，
# 每条注入前先 `shutil.copyfile(BASE, TARGET)` 还原。**BASE 一旦落后于 TARGET，
# 注入脚本就不再是「改坏一处再还原」，而是「把 TARGET 回滚到旧版本」** ——
# 真实修复会被静默抹掉，而注入结果仍可能全绿（因为金标也是旧的）。
#
# 本仓已经发生过一次：`net_pipe.bs` 的阶段计划驱动器（plan/plan_len/plan_cur）
# 未同步进 `tests/data/net_pipe_inject_base.bs`，跑一次 `inject_net_sendrecv.py`
# 就会把整块驱动器和扩大后的 `NET_PIPE_SIZE=136` 一起还原成 120 字节的旧版。
# 这是「还原基线」与「被验对象」之间的**双份真相**，和 ARCH_REVIEW §3.1
# 「一份语言两份实现」同族：差分抓得到不一致，但没人跑差分时它永远绿。
#
# 判据：对每个脚本里声明的 (TARGET|SRC, BASE)（含 `SRC2`/`BASE2` 这类**带后缀的
# 第二、三份源**）与 (GATE, GBASE|GATE_BASE)（同样含 `GATE2`/`GBASE2` 这类**带后缀的
# 第二、三份门禁**）逐字节比较；缺文件 / 不一致都算红。
# ================================================================
set -u
cd "$(dirname "$0")/.." || exit 1

python3 - <<'PY'
import ast, glob, os, sys

ROOT = os.getcwd()

def ev(node):
    """只求值字符串字面量与 os.path.join(...)，其余返回 None。"""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
            and node.func.attr == "join"):
        parts = [ev(a) for a in node.args]
        parts = [p for p in parts if p is not None]
        return os.path.join(*parts) if parts else None
    return None

pairs = []
import re as _re

def collect_bs_vals(path):
    """从 BS 注入工具里提取 SRC/BASE/GATE/GBASE（含后缀）字符串常量。
    只认 `let KEY: Ptr = "..."` / `let KEY: string = "..."` 这类顶层字面量，
    路径相对仓库根目录。"""
    vals = {}
    txt = open(path, encoding="utf-8").read()
    for m in _re.finditer(r'(?m)^\s*let\s+([A-Za-z_][A-Za-z0-9_]*)\s*:\s*(?:Ptr|string)\s*=\s*"([^"]*)"', txt):
        vals[m.group(1)] = m.group(2)
    return vals

for path in sorted(glob.glob("tests/tools/inject_*.py")) + sorted(glob.glob("tests/tools/inject_*.bs")):
    vals = {}
    if path.endswith(".py"):
        tree = ast.parse(open(path, encoding="utf-8").read(), filename=path)
        for node in tree.body:
            if not isinstance(node, ast.Assign):
                continue
            for t in node.targets:
                if isinstance(t, ast.Name):
                    v = ev(node.value)
                    if v is not None:
                        vals[t.id] = v
    else:
        vals = collect_bs_vals(path)
    # 源件按**后缀**配对：`SRC`/`BASE`、`SRC2`/`BASE2`、`TARGET2`/`BASE2`……
    # 一个注入工具可以同时改几份源（bug.md §261 的 `inject_aiff.py` 是仓里第一个
    # 双源工具：`.slen` 那六格钉的缺陷在 `hub_audio.bs`，不归 codec 那份管）。
    # 只配 `SRC`/`BASE` 的话，第二份基线就**不在同步网内** —— 它落后于源时，
    # 注入脚本自己会用「基线不一致」拒绝开跑（那是 fail-safe，不是判据），
    # 而**同步门禁**仍然绿：它数的是它认识的键。
    for suffix in ("", "2", "3", "4"):
        target = vals.get("TARGET" + suffix) or vals.get("SRC" + suffix)
        base = vals.get("BASE" + suffix)
        if target and base:
            pairs.append((path, target, base))
    gate = vals.get("GATE")
    gbase = vals.get("GBASE") or vals.get("GATE_BASE")
    if gate and gbase:
        pairs.append((path, gate, gbase))
    # 门禁也按后缀配对：一个工具可以拿**两支门禁**量同一处退化
    # （`inject_timed_text.py` 改的是两支 codec 共用的 `timed_text.bs`，
    #   srt 与 vtt 两案各量一半 —— 只配 `GATE` 的话 `GATE2` 就漏在同步网外）。
    for suffix in ("2", "3", "4"):
        gate = vals.get("GATE" + suffix)
        gbase = vals.get("GBASE" + suffix) or vals.get("GATE_BASE" + suffix)
        if gate and gbase:
            pairs.append((path, gate, gbase))

bad = 0
for script, target, base in pairs:
    name = "%s -> %s" % (os.path.basename(script), base)
    if not os.path.isfile(target):
        print("MISS  %-72s 被验对象不存在: %s" % (name, target))
        bad += 1
        continue
    if not os.path.isfile(base):
        print("MISS  %-72s 基线不存在" % name)
        bad += 1
        continue
    a = open(target, "rb").read()
    b = open(base, "rb").read()
    if a == b:
        print("OK    %-72s" % name)
        continue
    bad += 1
    print("DIFF  %-72s（基线落后于被验对象，注入会把修复回滚）" % name)
    al = a.splitlines()
    bl = b.splitlines()
    for i in range(min(len(al), len(bl))):
        if al[i] != bl[i]:
            print("      首个差异行 %d:" % (i + 1))
            print("        target: %s" % al[i].decode("utf-8", "replace")[:160])
            print("        base  : %s" % bl[i].decode("utf-8", "replace")[:160])
            break

print("------------------------------")
print("pairs=%d diff=%d" % (len(pairs), bad))
sys.exit(0 if bad == 0 else 1)
PY

rc=$?
if [ "$rc" -eq 0 ]; then
    echo "RESULT: PASS"
    exit 0
fi
echo "RESULT: FAIL"
exit 1
