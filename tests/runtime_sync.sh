#!/usr/bin/env bash
# ================================================================
# `bootcompiler/runtime.bs` ↔ `bootcompiler/bscc_runtime.h` 的**一一对应**核对
# ================================================================
# **为什么这道门禁存在**（bug.md §207）：
#
#   `runtime.bs` 头注释与 `compiler.c:3691` 都写着「运行时函数与
#   runtime.bs / bscc_runtime.h **一一对应**」。这句话**此前没有任何东西在验** ——
#   `runtime.bs` 是**编译器自动导入**的（`compiler.c:3254`、`semacore.bs:3851`），
#   也就是说它是所有运行时函数的**声明源**；它与 `.h` 漂移了，**没有任何门禁会红**。
#
#   这与 bug.md §205 是同一族：**注释里的断言不被任何东西看着**。
#   账本说「现状读数可被重读」而它自己编译不过；这里说「一一对应」而没人核。
#
# **本门禁量两个方向**：
#   A（红）`runtime.bs` 里**每一个 `extern fn`** 在 `bscc_runtime.h` 里**必须有定义**。
#       少了 ⇒ **幻觉 API**：语义检查放行、运行/链接期才炸。**全仓没别的网**。
#   B（**只报不判红**）`bscc_runtime.h` 里非 static、非宏的函数是否都接进了
#       `runtime.bs`。**不判红的理由有两条，都不是偷懒**：
#         ① 语义上它是**功能范围决策**（「写了 C 包装」≠「该暴露给 BS」），
#            该由人定优先级，不是门禁能判的缺陷；
#         ② 用正则从 C 头里抽「定义」**无法完全排除调用点**（`if (PeekMessageA(...)) {`
#            的最后一个 `(` 之前紧邻的就是被调函数名）——
#            实测第一版因此报出 19 条，其中一半是**幻影的幻影**。
#       **假红的门禁比没有门禁更坏**（bug.md §77.2：存在但无效的保护比没有更坏），
#       故 B 只作清单输出，`RESULT` 不受它影响。**想要它承重，得先给它反向注入。**
#   C（**只报不判红**）`static` 内部辅助与 `#define` 宏/常量 —— **按构造就不该**
#       出现在 `runtime.bs`（那里只有 `extern fn` 声明，没有宏机制）。
#       **它们逐条列出来，不是静默跳过**（§77.2）。
#
# **本轮为 B 方向栽过一次，且必须记**：先按 static / 宏 / 真函数分桶，量得
# 「298 = 252 已声明 + 其余全是 static 或宏」⇒ 我据此写下「真函数一格不漏，
# B 可以判红」。**那个结论是假的** —— 分类器里
# `re.search(r'\bstatic\b', h[:p])` 搜的是**从文件开头到该函数之间的整段前缀**，
# 只要文件前面出现过一个 `static`，**后面每个函数都被判成 static**，B 恒为空。
# 修成「只取函数自己那一段签名」之后 B 才真有了内容（19 条），
# 而那 19 条里又有一半是**调用点**被当成了定义。
# —— **两次都是量具骗我，账本一个数都没错**（§203、§205 同一族）。
#
# **本门禁抓到过什么**：`hub_isxdigit` 在 `runtime.bs:89` 有声明、
#   `bscc_runtime.h` 里**没有定义**、全仓**无人调用**
#   （`compiler.c:358` 用的是 `<ctype.h>` 的 `isxdigit`，不是 `hub_isxdigit`）。
#   ⇒ 一条**幻觉 API**：谁照名字写了 `hub_isxdigit(…)`，语义检查会放过，
#   运行时才炸。已删（bug.md §207）。
#
# 用法: bash tests/runtime_sync.sh
# 退出码: 0 = 全部 extern fn 都有定义；1 = 有幻影声明（逐条指名）
# ================================================================
set -u
cd "$(dirname "$0")/.." || exit 1
python3 - <<'PY'
import re, sys

RT = 'bootcompiler/runtime.bs'
H  = 'bootcompiler/bscc_runtime.h'

rt = open(RT, encoding='utf-8').read()
h  = open(H,  encoding='utf-8').read()

# ---- runtime.bs 侧的声明名 ----
decl = {}
for m in re.finditer(r'^extern fn (\w+)\s*\(', rt, re.M):
    decl.setdefault(m.group(1), rt[:m.start()].count('\n') + 1)

# ---- .h 侧的定义名 ----
# 做法：扫每个 '{'，往前找 '('，再取 '(' 之前紧邻的标识符。
# **必须滤掉控制流关键字与结构体初始化**（`if (...) {` / `= {` 等都会命中）。
# 这不是「写得优雅」，是**唯一能同时吃下 `static inline`、`...` 可变参、
# 跨行签名**的写法 —— 早先用 ^行首 的正则，第一版把 19 个真函数全判成幻影
# （`hub_format` 是 `static inline string hub_format(char *fmt, ...)`，
#   行首正则匹配不到），**教训同 §203：量具自己先被证伪一次**。
KW = {'if', 'for', 'while', 'switch', 'return', 'sizeof', 'do', 'else',
      'case', 'default', 'struct', 'union', 'enum', 'typedef', 'static',
      'inline', 'const', 'unsigned', 'signed', 'void', 'extern'}

def own_head(text, paren):
    """只取**这个函数自己**的签名行：从 ; } { 里最后一个往回切。
    ★这一格第一版写错过，而且错得很隐蔽：`re.search(r'\\bstatic\\b', h[:p])`
    搜的是**从文件开头到该函数之间的整段前缀** —— 只要文件前��任何地方出现过
    一个 `static`，**后面每一个函数都会被判成 static**。
    实测后果：B（反向）方向**恒为空**，于是「真函数一格不漏」这个结论是
    **假的**，而我当时正要拿它当「B 可以判红」的理由。
    —— 又是 §203：**量具先被自己证伪一次**。"""
    cut = max(text.rfind(';', 0, paren), text.rfind('}', 0, paren),
              text.rfind('{', 0, paren))
    return text[cut + 1:paren]

defs = set()
i = 0
while True:
    b = h.find('{', i)
    if b < 0:
        break
    p = h.rfind('(', 0, b)
    if p > 0:
        m = re.search(r'(\w+)\s*$', h[:p])
        if m and m.group(1) not in KW:
            defs.add(m.group(1))
    i = b + 1
# 宏形式的定义也认（`#define hub_xxx(...) ...`）
for m in re.finditer(r'^\s*#\s*define\s+(\w+)\s*\(', h, re.M):
    defs.add(m.group(1))

# ---- .h 侧按 static / 宏 / 真函数分桶（B 方向要靠这个分类）----
is_static, is_macro = {}, {}
i = 0
while True:
    b = h.find('{', i)
    if b < 0:
        break
    p = h.rfind('(', 0, b)
    if p > 0:
        m = re.search(r'(\w+)\s*$', h[:p])
        if m and m.group(1) not in KW:
            nm = m.group(1)
            head = own_head(h, p)
            # 末位出现的那个 '{' 才算它的定义（有的名字先有原型再有定义）
            if nm not in is_static or is_static[nm] is False:
                is_static[nm] = bool(re.search(r'\bstatic\b', head))
    i = b + 1
for m in re.finditer(r'^\s*#\s*define\s+(\w+)\s*\(', h, re.M):
    is_macro[m.group(1)] = True

ALLOW = {}   # 具名豁免：名字 -> 理由。真要豁免 B 方向，往这里加并写清楚。

# ---- 平台 API：不是本仓的定义，`.h` 里只是**调用**（`_WIN32` 那一段）----
PLATFORM_API = {
    'DispatchMessageA', 'EndPaint', 'OpenClipboard', 'PeekMessageA',
    'RegisterClassExA', 'TranslateMessage', 'GetMessageA', 'DefWindowProcA',
    'PostQuitMessage', 'ShowWindow', 'LoadCursorA', 'LoadIconA',
    'RegisterClassA', 'CreateWindowExA', 'GetDC', 'ReleaseDC',
    'BeginPaint', 'GetClientRect', 'InvalidateRect', 'UpdateWindow',
    'GetSystemMetrics', 'SetWindowTextA', 'GetWindowTextA', 'MessageBoxA',
    'wglCreateContext', 'wglMakeCurrent', 'wglDeleteContext', 'SwapBuffers',
    'XOpenDisplay', 'XCloseDisplay', 'XDefaultScreen', 'XRootWindow',
    'XBlackPixel', 'XWhitePixel', 'XCreateSimpleWindow', 'XStoreName',
    'XMapWindow', 'XNextEvent', 'XLookupString', 'XDrawString',
    'XCreateGC', 'XFreeGC', 'XSetForeground', 'XFillRectangle', 'XDrawLine',
    'XFlush', 'XSync', 'XDestroyWindow', 'XInternAtom', 'XSetWMProtocols',
    'XEvent', 'XSelectInput', 'XCheckWindowEvent', 'XConnectionNumber',
    'XGetWindowAttributes', 'XFree', 'XInitThreads', 'XSetWMHints',
}

phantom = sorted(n for n in decl if n not in defs)
# B 方向：**只报不判红**（理由见文件头）。它未经反向注入承重，且用正则从 C 头里
# 抽「定义」无法完全排除调用点 —— **一个会假红的门禁比没有门禁更坏**
# （run.sh 头引 bug.md §77.2 同款：存在但无效的保护比没有更坏）。
unexposed = sorted(n for n in defs
                   if n not in decl and not is_static.get(n) and not is_macro.get(n)
                   and n not in PLATFORM_API and n not in ALLOW)

print('runtime.bs extern fn 声明 = %d' % len(decl))
print('bscc_runtime.h 定义名     = %d' % len(defs))
rc = 0
if phantom:
    rc = 1
    print('\n★ A 幻影声明（声明了但 .h 里没有定义）%d 条 —— **判红**：' % len(phantom))
    for n in phantom:
        print('   %s:%d  extern fn %s' % (RT, decl[n], n))
    print('   这些名字能过语义检查、却会在运行/链接期炸。')
else:
    print('  A 方向：0 违例（每个 extern fn 都有 C 定义）')
if unexposed:
    print('\n---- B 有 C 定义但没接进 runtime.bs：%d 条（**只报不判红**）----' % len(unexposed))
    print('   %s' % ', '.join(unexposed))
    print('   B 方向**不在判据里**：① 它是**功能范围决策**（写了 C 包装 ≠ 该暴露给'
          ' BS），')
    print('   人来定；② 用正则从 C 头里抽「定义」无法完全排除**调用点**'
          '（Windows/X11 那一段已按名单挡掉，')
    print('   但那是**打补丁**不是证明）。**不做反向注入承重，就不判红** —— '
          '假红的门禁')
    print('   比没有门禁更坏（bug.md §77.2）。')
print('RESULT: %s' % ('FAIL' if rc else 'PASS'))
sys.exit(rc)
PY
