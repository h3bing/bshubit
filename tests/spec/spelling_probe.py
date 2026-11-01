#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""枚举 ptr/view/引用/解引用/函数指针 每个概念的**全部现行拼法**，实测两侧编译结果。

产出 `tests/spec/ONE_SPELLING.md` 那张表的**数据来源**：
每一个拼法一个独立最小程序（不合并 —— 合并则一处失败就看不出是哪一种写法失败），
两侧各跑一次，判据是「编译过 / 运行结果」而不是「我以为它行」。

**为什么必须实测**：本会话已经三次因为「读规范/看代码」下结论而错
（`dumped core` 读成 SIGSEGV、grep 读的是 ELF、grep 限了目录就说符号不存在）。
拼法的存在性正是这类最容易读错的东西。
"""
import os, subprocess, sys, tempfile, json

# Windows 控制台默认 GBK，打不出 ✓ 等字符 → 中途 UnicodeEncodeError，
# 表打了一半就断。探针的读数一律按 UTF-8 出（与 ONE_SPELLING.md 同一编码）。
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PRE = '''import "core.bs"
import "L1-base/hub_ptr.bs"
view VPair:
    a: I32 @ 0
    b: I32 @ 4
view Holder:
    v: VPair @ 0
    cb: fn(I32) -> I32 @ 8
fn twice(x: I32) -> I32:
    return x * 2
fn ytrue(v: Bool) -> I32:
    when v:
        return 1
    return 0
'''

# (概念, 拼法名, 函数体, main 体, 期望输出或 None=只判编译)
CASES = [
 # ---------- A. view 取地址 ----------
 ("A view取地址", "&p（类型 &T，不 cast 直接当 Ptr 用）",
  "fn f(p: VPair) -> Ptr:\n    return &p\n",
  "    let v: VPair = VPair { a: 7, b: 8 }\n    hub_print_int(f(v))\n"),
 ("A view取地址", "&p as Ptr",
  "fn f(p: VPair) -> Ptr:\n    let q: Ptr = &p as Ptr\n    return q\n",
  "    let v: VPair = VPair { a: 7, b: 8 }\n    hub_print(hub_format(\"%d\" as Ptr, ptr_read_i32(f(v))) as Ptr)\n"),
 ("A view取地址", "p as Ptr（view 形参上）",
  "fn f(p: VPair) -> Ptr:\n    let q: Ptr = p as Ptr\n    return q\n",
  "    let v: VPair = VPair { a: 7, b: 8 }\n    hub_print(hub_format(\"%d\" as Ptr, ptr_read_i32(f(v))) as Ptr)\n"),
 ("A view取地址", "&p as *VPair（取成「指向 view 的指针」类型）",
  "fn f(p: VPair) -> Ptr:\n    let q: Ptr = &p as Ptr\n    let r: Ptr = q as Ptr\n    return r\n",
  "    let v: VPair = VPair { a: 7, b: 8 }\n    hub_print(hub_format(\"%d\" as Ptr, ptr_read_i32(f(v))) as Ptr)\n"),
 ("A view取地址", "&v（局部 view）as Ptr",
  "fn f() -> Ptr:\n    let v: VPair = VPair { a: 7, b: 8 }\n    let q: Ptr = &v as Ptr\n    return q\n",
  "    hub_print(hub_format(\"%d\" as Ptr, ptr_read_i32(f())) as Ptr)\n"),
 ("A view取地址", "v as Ptr（局部 view）",
  "fn f() -> Ptr:\n    let v: VPair = VPair { a: 7, b: 8 }\n    let q: Ptr = v as Ptr\n    return q\n",
  "    hub_print(hub_format(\"%d\" as Ptr, ptr_read_i32(f())) as Ptr)\n"),

 # ---------- B. 解引用成 view 值 ----------
 ("B 解引用成view值", "*(q as *VPair)（§7.5 说的「唯一方式」）",
  "fn f(q: Ptr) -> I32:\n    let v: VPair = *(q as *VPair)\n    return v.a\n",
  "    let v: VPair = VPair { a: 7, b: 8 }\n    hub_print_int(f(v as Ptr))\n"),
 ("B 解引用成view值", "(*q).a（不取整结构，只读字段）",
  "fn f(q: Ptr) -> I32:\n    let h: Ptr = q as Ptr\n    return (*(h as *VPair)).a\n",
  "    let v: VPair = VPair { a: 7, b: 8 }\n    hub_print_int(f(v as Ptr))\n"),
 ("B 解引用成view值", "Ptr 上 hub_ptr_read_i32（不叫解引用，但是同一件事）",
  "fn f(q: Ptr) -> I32:\n    return hub_ptr_read_i32(q)\n",
  "    let v: VPair = VPair { a: 7, b: 8 }\n    hub_print_int(f(v as Ptr))\n"),

 # ---------- C. 函数地址 ----------
 ("C 函数地址", "裸函数名存入 Ptr",
  "fn f() -> Ptr:\n    let g: Ptr = twice\n    return g\n",
  "    hub_print(hub_format(\"%d\" as Ptr, ytrue(f() != 0 as Ptr)) as Ptr)\n"),
 ("C 函数地址", "twice as Ptr",
  "fn f() -> Ptr:\n    let g: Ptr = twice as Ptr\n    return g\n",
  "    hub_print(hub_format(\"%d\" as Ptr, ytrue(f() != 0 as Ptr)) as Ptr)\n"),
 ("C 函数地址", "裸名与 as Ptr 是否同地址（R1 与 R2 等价性）",
  "fn f1() -> Ptr:\n    let g: Ptr = twice\n    return g\nfn f2() -> Ptr:\n    let g: Ptr = twice as Ptr\n    return g\n",
  "    hub_print(hub_format(\"%d\" as Ptr, ytrue(f1() == f2())) as Ptr)\n"),
 ("C 函数地址", "twice as Ptr32",
  "fn f() -> Ptr:\n    let g: Ptr = twice as Ptr32\n    return g\n",
  "    hub_print_int(f())\n"),
 ("C 函数地址", "存进 Ptr32 变量（不加 as）",
  "fn f() -> Ptr32:\n    let g: Ptr32 = twice\n    return g\n",
  "    hub_print_int(0)\n"),

 # ---------- D. 函数调用 ----------
 ("D 函数调用", "类型化 fn 字段直调 h.cb(x)（§6.5 主机制）",
  "fn f(h: Holder) -> I32:\n    return h.cb(21)\n",
  "    let h: Holder = Holder { v: VPair { a: 0, b: 0 }, cb: twice }\n    hub_print_int(f(h))\n"),
 ("D 函数调用", "经 Ptr 变量直调 f(x)（附录 C 说不支持）",
  "fn f() -> I32:\n    let g: Ptr = twice\n    return g(21)\n",
  "    hub_print_int(f())\n"),
 ("D 函数调用", "经 Ptr32 变量直调（§6.5 表里的「Ptr32 直调」）",
  "fn f() -> I32:\n    let g: Ptr32 = twice\n    return g(21)\n",
  "    hub_print_int(f())\n"),
 # **签名必须匹配**：`hub_ptr_call1` 声明为 `fn(Ptr) -> Ptr`，塞一个
# `I32(I32)` 进去，返回的整数会被当指针解引用 → SIGSEGV。
# 那一版探针让我把「桥接」误判成「实测坏」（bug.md §83.5 第五次探针之错）。
# 另加一条**故意不匹配**的探针，把「无签名校验 = UB 且零诊断」这个
# **结构性**性质（§20.4）钉住 —— 它不可诊断，所以必须被记录而不是被修。
("D 函数调用", "hub_ptr_call1 桥接（§6.5 辅机制，签名匹配）",
  "fn idp(x: Ptr) -> Ptr:\n    return x\nfn f() -> Ptr:\n    let cell: Ptr = ptr_calloc(8, 1)\n    ptr_write_i32(cell, 21)\n    return hub_ptr_call1(idp as Ptr, cell)\n",
  "    let r: Ptr = f()\n    hub_print(hub_format(\"%d\" as Ptr, ptr_read_i32(r)) as Ptr)\n"),
 ("D 函数调用", "hub_ptr_call1 桥接（**故意签名不匹配** → §20.4 的 UB）",
  "fn f() -> Ptr:\n    let cell: Ptr = ptr_calloc(8, 1)\n    return hub_ptr_call1(twice as Ptr, cell)\n",
  "    let r: Ptr = f()\n    hub_print(hub_format(\"%d\" as Ptr, ptr_read_i32(r)) as Ptr)\n"),

 # ---------- E. view 传参 / 返回 ----------
 ("E view传参返回", "view 形参按值传（字段写回）",
  "fn f(p: VPair) -> I32:\n    p.a = 99\n    return p.a\n",
  "    let v: VPair = VPair { a: 7, b: 8 }\n    hub_print(hub_format(\"%d %d\" as Ptr, f(v), v.a) as Ptr)\n"),
 ("E view传参返回", "view 形参 const（§6.2 规定）",
  "fn f(p: const VPair) -> I32:\n    return p.a\n",
  "    let v: VPair = VPair { a: 7, b: 8 }\n    hub_print_int(f(v))\n"),
 ("E view传参返回", "返回 view（§6.3 隐藏输出参数）",
  "fn f(x: I32) -> VPair:\n    return VPair { a: x, b: 2 }\n",
  "    let r: VPair = f(7)\n    hub_print_int(r.a)\n"),
 ("E view传参返回", "返回 view 的地址（应 E1016）",
  "fn f(p: VPair) -> Ptr:\n    return p as Ptr\n",
  "    let v: VPair = VPair { a: 7, b: 8 }\n    hub_print_int(0)\n"),

 # ---------- F. 指针↔view 转换 ----------
 ("F 指针view互转", "0 as VPair（应 E1015）",
  "fn f(p: VPair) -> I32:\n    return p.a\n",
  "    hub_print_int(f(0 as VPair))\n"),
 ("F 指针view互转", "Ptr 变量 as *VPair（不解引用）",
  "fn f(q: Ptr) -> Ptr:\n    let h: Ptr = q as Ptr\n    return h as Ptr\n",
  "    let v: VPair = VPair { a: 7, b: 8 }\n    hub_print(hub_format(\"%d\" as Ptr, ptr_read_i32(f(v as Ptr))) as Ptr)\n"),
]

def run(impl, src, mode):
    # ★newline='\n'：Windows 的文本模式会把 \n 写成 \r\n，而 bshost 的词法器
    # 拒绝 '\r'（bscc 宽容）—— 不修这一格，本机跑出的 BS 侧读数全是
    # 「E0001 意外的字符 '\r'」假红，ONE_SPELLING 的结论就会被平台噪声改写
    # （release_readiness S10.5 记的「结论与现行规范相反」正是这么来的）。
    with tempfile.NamedTemporaryFile('w', suffix='.bs', delete=False, encoding='utf-8', newline='\n') as f:
        f.write(src); path = f.name
    try:
        p = subprocess.run([impl, path, mode, '--quiet'], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=90, cwd=ROOT)
        out = (p.stdout or '') + (p.stderr or '')
        return p.returncode, out.strip()
    except subprocess.TimeoutExpired:
        return 124, 'TIMEOUT'
    finally:
        os.unlink(path)

def first_err_line(out):
    for ln in out.split('\n'):
        ln = ln.strip()
        if ln.startswith('-->') or not ln: continue
        if '[' in ln and ']' in ln: return ln[:150]
        if 'error' in ln.lower(): return ln[:150]
    return out.split('\n')[0][:150] if out.strip() else ''

rows = []
for concept, spell, body, mainbody in CASES:
    src = PRE + '\n' + body + '\nfn main() -> I32:\n' + mainbody + '    hub_print_char(10 as I8)\n    return 0\n'
    r = {}
    for tag, impl in (('bscc', 'bin/bscc'), ('bshost', 'bin/bshost')):
        rc, out = run(impl, src, '--run')
        r[tag] = (rc, out)
    rows.append((concept, spell, r))

if __name__ == '__main__':
    for concept, spell, r in rows:
        rc1, o1 = r['bscc']; rc2, o2 = r['bshost']
        def how(rc, out):
            if rc == 0: return '可用'
            if rc >= 128 or rc < 0: return f'★崩溃({rc})'
            if not out.strip(): return f'★静默失败({rc}, 零诊断)'
            if '<string>' in out: return f'★C 层裸错误({rc}, 无文件位置)'
            return f'带位置诊断({rc})'
        same = '同' if (rc1 == rc2) else f'★两侧不同 {rc1}/{rc2}'
        if rc1 == rc2: verdict = how(rc1, o1)
        elif rc1 == 0:  verdict = '★仅 C 侧可用；BS 侧 ' + how(rc2, o2)
        elif rc2 == 0:  verdict = '★仅 BS 侧可用；C 侧 ' + how(rc1, o1)
        else:           verdict = '★两侧坏法不同：C 侧 ' + how(rc1, o1) + ' ／ BS 侧 ' + how(rc2, o2)
        print(f"[{concept}] {spell}")
        print(f"    判定={verdict}  两侧退出码={rc1}/{rc2}  {same}")
        if rc1 != 0:
            print(f"    bscc : {first_err_line(o1)}")
        if rc2 != 0 and o2 != o1:
            print(f"    bshost: {first_err_line(o2)}")
        elif rc1 != 0:
            print(f"    两侧诊断逐字节相同 ✓")
