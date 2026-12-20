#!/usr/bin/env bash
# 全库顶层函数重名检查：BS 没有命名空间，一个文件只要 import 闭包里出现两个同名顶层
# 函数，后声明的那个就把前一个遮掉 —— 于是**类型不同的同名函数会在调用点报类型错**。
# ★而类型**相同**的那一对**完全静默**：`--check` 一个字都不报，实际生效的是
#   **先 import 的那一份**，新写的那一份一次都不会被执行。bug.md §282 实测踩过：
#   新写的 `hub_deflate_stored` 被 `hub_deflate.bs` 里一个零调用者的同名旧函数遮住，
#   症状是「stored 档产出的字节与我刚写的那份不符」—— 本闸一跑就指名道姓。
#   ⇒ 2026-10-31 起本闸进 `tests/all_gates.sh` 默认集（此前它只能手动跑，所以没人跑）。
#
# ★第二判据（D-21，2026-12-10）：**Windows 后端特有**的撞名 —— 生产源（core + L1..L6）
#   顶层 `fn`/`let`/`const` 名撞 `tcc/include/winapi/*.h` 导出的宏或 typedef。
#   宏会被预处理原地替换（`DM_OUT_DEFAULT` 展开成别的记号），typedef 会让定义变成
#   redefinition；同一份代码在 Linux 上完全合法 ⇒ 这不是全平台避让。
#   负对照：`ABC`（typedef）与 `DM_OUT_DEFAULT`（宏）必须还能从头文件里抽出来，
#   抽不出来判「量具坏了」而不是「没有撞名」。
# 用法: bash tests/name_uniq.sh        # 无违规退 0，有违规退 1 并逐条指名
set -u
cd "$(dirname "$0")/.." || exit 1
python3 - <<'PY'
import glob, os, re, sys
from collections import defaultdict

# Windows 控制台默认 GBK/CP936：诊断文本里有 ⇒ 等非 GBK 字符时会 UnicodeEncodeError
# 把门禁本身打崩（实测）。统一按 UTF-8 输出，避免「工具坏了」盖住「门红了」。
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

# ---- 收 .bs 源（bin/build/.git 不算）----
files = {}
for dp, dn, fn in os.walk('.'):
    # ★本地草稿 / 临时目录不算仓库源（2026-12-14 实测）：`.scratch`（89 支）、`.temp`（34）、
    #   `tmp`（11）都被 `.gitignore` 排除，却一直被本闸读进来。`.scratch/aesdec.bs` 是
    #   `hub_aes` 的一份草稿副本，与库里的 `hub_aes_decrypt_block` 同名 ⇒ 本闸对一棵
    #   **不属于仓库的树**报红。门禁只该判仓库里有的东西（与 `xref_ledger` 的
    #   「已入库 ∪ 未入库但没被排除」同口径）；要判草稿，先把草稿入库。
    dn[:] = [d for d in dn if d not in ('.git', 'bin', 'build', '.scratch', '.temp', 'tmp')]
    for f in fn:
        if f.endswith('.bs'):
            # ★统一成正斜杠：os.path.normpath 在 Windows 上产出反斜杠，而本脚本的
            #   前缀判据（`L4-domain/` 等）与 import 解析都按正斜杠写 —— 不归一的话
            #   Windows 原生 python 下第二判据只扫到 core.bs（实测 bs_top_names 从
            #   9315 掉到 143），量具静默失明。
            p = os.path.normpath(os.path.join(dp, f)).replace('\\', '/')
            # ★排除 `tests/data/parser_diag/`：那一层是**故意**写坏的反例集
            #   （2026-11-01 起含 `dup_fn_same_sig.bs`，正是「同名同签名 fn」本身），
            #   它们由 `tests/parser_diag_gate.py` 负责「必须被两侧拒绝」。
            #   不排除的话本闸会把自己那条反例判红 —— 反例不是违规。
            if 'parser_diag' in p.replace('\\', '/'):
                continue
            files[p] = open(p, encoding='utf-8', errors='replace').read()

imp_re = re.compile(r'^\s*import\s+"([^"]+)"', re.M)
fn_re = re.compile(r'^fn\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(', re.M)

# ---- import 图：先按根相对解析，再按同目录相对解析（"core.bs" 这种）----
imports, unresolved = {}, []
for p, s in files.items():
    out = []
    for m in imp_re.finditer(s):
        t = m.group(1)
        hit = None
        for cand in (t, os.path.normpath(os.path.join(os.path.dirname(p), t)).replace('\\', '/')):
            if cand in files:
                hit = cand
                break
        if hit is None:
            unresolved.append((p, t))
        else:
            out.append(hit)
    imports[p] = out

# ---- 每个文件的顶层函数名 -> 行号 ----
fns = {}
for p, s in files.items():
    d = defaultdict(list)
    for m in fn_re.finditer(s):
        d[m.group(1)].append(s[:m.start()].count('\n') + 1)
    fns[p] = d

def closure(p, seen=None):
    if seen is None:
        seen = set()
    if p in seen:
        return seen
    seen.add(p)
    for q in imports.get(p, ()):
        closure(q, seen)
    return seen

# ---- 判据：每个文件的闭包内，同一函数名只能被一个文件声明一次 ----
# 注意判据的形状：**不是**「全库不许重名」（用例各写各的 c1/b2i 是常态，全库重名有几百处），
# 而是「同一个闭包里不许有两个声明」—— 因为遮蔽只在这时候才发生。
# ★这一格补的是 `--check` 的那半边盲区：它只在两侧**类型不同**时于调用点报类型错，
#   类型相同的一对**静默取先 import 的那份**（bug.md §282 实测）。
bad = defaultdict(list)
for p in sorted(files):
    seen = defaultdict(list)
    for q in sorted(closure(p)):
        for name, lines in fns[q].items():
            for ln in lines:
                seen[name].append((q, ln))
    for name, locs in sorted(seen.items()):
        if len(locs) > 1:
            bad[p].append((name, locs))

n_pairs = sum(len(v) for v in bad.values())
print('files=%d closures_with_dup=%d dup_pairs=%d' % (len(files), len(bad), n_pairs))
if unresolved:
    # 解析不到的 import 由 --check 那一档负责（E1005），这里只报数不判红：
    # _unimplemented/ 那一层引用着 13 个还没落地的 API，它本来就红（bug.md §78.17）。
    print('unresolved_imports=%d（不判红：由 --check 负责）' % len(unresolved))
if n_pairs:
    for p, v in sorted(bad.items(), key=lambda kv: -len(kv[1])):
        print('\n%s  (%d)' % (p, len(v)))
        for name, locs in v:
            print('   %s: %s' % (name, ', '.join('%s:%d' % (q, l) for q, l in locs)))

# ---- 判据二（D-21）：Windows 后端特有 —— 顶层名撞 winapi 的宏/typedef ----
# 口径：**只判 Windows 后端**。宏会被预处理原地替换（`DM_OUT_DEFAULT` 展开成
# 别的记号），typedef 会让定义变成 redefinition；同一份代码在 Linux 上完全合法
# ⇒ 这里判的是「Windows 后端会不会炸」，不是全平台避让。
# ★只扫生产源（core + L1..L6），不扫 tests/：夹具会故意写坏名字。
# ★负对照 `ABC` / `DM_OUT_DEFAULT` 是 bug.md §419 记下的两个真现场：
#   它们必须还能从头文件里抽出来，否则是量具坏了而不是没有撞名。
# ★第二腿的口径（D-35，2026-12-20 扩）：生成 C 里**所有**来自 BS 的标识符都会落到
#   C 的普通标识符命名空间 —— 不只是顶层名。形参（`fn f(near: F64)` → 生成的 C
#   `double near`）、局部 `let`/`const`、view 字段名同样被 Windows 头的宏原地替换
#   （windef.h:66-67 `#define far` / `#define near` 展开为空 ⇒ tcc 报
#   `identifier expected`，bscc 随后在 libtcc 错误路径里 0xC0000005 崩掉，
#   表现为「Windows 构建 bsagent 直接失败」且错误行号指向生成 C 的无关位置）。
#   D-21 原先只扫顶层 `fn`/`let`/`const`，抓不到这一格；此腿补齐。
prod = tuple('%s/' % d for d in ('L1-base', 'L2-structure', 'L3-interaction',
                                'L4-domain', 'L5-pipe', 'L6-app'))
bs_names = defaultdict(list)
for p, s in files.items():
    if not (p == 'core.bs' or p.startswith(prod)):
        continue
    for m in re.finditer(r'^(?:fn|let|const)\s+([A-Za-z_][A-Za-z0-9_]*)', s, re.M):
        bs_names[m.group(1)].append((p, s[:m.start()].count('\n') + 1, 'top'))
    # 形参名单：`fn name(a: T, b: T)`（BS 形参声明单行；跨行不是语言写法）
    for m in re.finditer(r'^fn\s+[A-Za-z_][A-Za-z0-9_]*\s*\(([^)]*)\)', s, re.M):
        line0 = s[:m.start()].count('\n') + 1
        for pm in re.finditer(r'([A-Za-z_][A-Za-z0-9_]*)\s*:', m.group(1)):
            nm = pm.group(1)
            if nm in ('mut', 'const'):
                continue
            bs_names[nm].append((p, line0, 'param'))
    # 局部声明：行首缩进的 `let x` / `const X`
    for m in re.finditer(r'^[ \t]+(?:let|const)\s+([A-Za-z_][A-Za-z0-9_]*)', s, re.M):
        bs_names[m.group(1)].append((p, s[:m.start()].count('\n') + 1, 'local'))
    # view 字段（`name: T @ off`）：生成的 C 视图结构若带成员名同样会撞宏
    for m in re.finditer(r'^[ \t]+([A-Za-z_][A-Za-z0-9_]*)\s*:\s*[A-Za-z_][A-Za-z0-9_]*\s*@', s, re.M):
        bs_names[m.group(1)].append((p, s[:m.start()].count('\n') + 1, 'field'))

mac, fmac, td = set(), set(), set()
for h in sorted(glob.glob('tcc/include/winapi/*.h')):
    txt = open(h, encoding='utf-8', errors='replace').read()
    for m in re.finditer(r'^\s*#\s*define\s+([A-Za-z_][A-Za-z0-9_]*)(\()?', txt, re.M):
        # ★区分对象式宏与函数式宏：`#define near` 是对象式（任何出现都替换）；
        #   `#define max(a,b)` 是函数式（只有紧跟 `(` 才展开，形参/局部叫 max 在 C 里合法）。
        #   全算进来会把 `max`/`min` 这类常见局部名报成假撞名（实测 2 组）。
        (fmac if m.group(2) else mac).add(m.group(1))
    # typedef 可以跨行且内部含分号（`typedef struct _ABC { … } ABC;`），
    # 所以从 `typedef` 起按花括号深度找**那一层**的收尾分号；
    # 名字取 `(*name)` 里的那个（函数指针）或最后一个标识符。
    pos = 0
    while True:
        m = re.search(r'\btypedef\b', txt[pos:])
        if not m:
            break
        j = pos + m.end()
        k, depth = j, 0
        while k < len(txt):
            c = txt[k]
            if c == '{':
                depth += 1
            elif c == '}':
                depth -= 1
            elif c == ';' and depth == 0:
                break
            k += 1
        # 花括号体里的是成员名/枚举值，不是普通标识符命名空间 ⇒ 整段丢掉。
        tail, depth = [], 0
        for c in txt[j:k]:
            if c == '{':
                depth += 1
            elif c == '}':
                depth -= 1
            elif depth == 0:
                tail.append(c)
        tail_s = ''.join(tail)
        # `struct _ABC` 里的 tag 是另一个命名空间，不算撞名。
        tail_s = re.sub(r'\b(?:struct|union|enum)\s+[A-Za-z_][A-Za-z0-9_]*', ' ', tail_s)
        # ★只取**被声明的名字**，不能把函数指针形参名/函数形参名也收进来（2026-12-20 修）：
        #   旧口径把 tail 里所有标识符都当 typedef，于是 `typedef void (*FN)(int a, void *data)`
        #   里的 `data`/`code`/`x`/`cx` 都被当成 typedef 名 ⇒ 扩到局部名后一次报 14 组假撞名
        #   （实测 collisions=14，绝大多数是这类噪声）。判据应是「这个名字在 Windows 头里
        #   是 typedef 名」，不是「这几个字母在头文件里出现过」。
        # ★先把函数指针的**形参表** `)(HWND, int code, LPARAM data)` 去掉再按逗号分段：
        #   否则逗号会把形参表切成「段」，段尾的 `code` / `data` / `param` 被当成声明名
        #   （实测又报 5 组假撞名）。去形参表只保留声明器本身 `(CALLBACK *NAME)`。
        tail_p = tail_s
        while True:
            nxt = re.sub(r'\)\s*\([^()]*\)', ')', tail_p)
            if nxt == tail_p:
                break
            tail_p = nxt
        for seg in tail_p.split(','):
            mfn = re.search(r'\(\s*(?:[A-Za-z_][A-Za-z0-9_]*\s+)*\*+\s*([A-Za-z_][A-Za-z0-9_]*)\s*\)', seg)
            if mfn:
                cands = [mfn.group(1)]
            else:
                cands = re.findall(r'[A-Za-z_][A-Za-z0-9_]*', seg.split('(')[0].split('[')[0])
                cands = cands[-1:] if cands else []
            for name in cands:
                if name not in ('unsigned', 'signed', 'long', 'short', 'int', 'char',
                                'void', 'float', 'double', 'const', 'volatile'):
                    td.add(name)
        pos = k + 1

win = []
for name in sorted(bs_names):
    if name in mac:
        win.append((name, 'macro', bs_names[name]))
    elif name in td:
        win.append((name, 'typedef', bs_names[name]))
neg = [k for k, table in (('ABC', td), ('DM_OUT_DEFAULT', mac), ('near', mac), ('far', mac)) if k not in table]
print('winapi: macros=%d typedefs=%d | bs_identifiers=%d | collisions=%d'
      % (len(mac), len(td), len(bs_names), len(win)))
for name, kind, locs in win:
    print('  %s (%s): %s' % (name, kind, ', '.join('%s:%d[%s]' % q for q in locs)))
if neg:
    print('负对照失败：已知撞名 %s 没从头文件集里抽出来 ⇒ 量具坏了，不是没有撞名'
          % ','.join(neg))

if n_pairs or win or neg:
    print('RESULT: FAIL')
    sys.exit(1)
print('RESULT: PASS')
PY
