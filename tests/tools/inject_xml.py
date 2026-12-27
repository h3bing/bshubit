#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
T-DOC-02 反向注入：把 xml.bs 的实现改坏，验证 tests/cases/xml_ns.bs 的每一组判据
确实**承重**（能红），而不是凑出来的绿灯。

规则（与 inject_csv.py 同一套）：
  · 每条注入声明它**应当**打红的判线 tag（精确红集）。
  · 实际打红集合 == 期望集合 ⇒ 承重。
  · 未变红 ⇒ 该判据**不承重**（可能根本没验到东西），单独列出。
  · 编译不过 / 超时 / 被 OOM 杀 ⇒ **模式未命中**，单独列出，不算承重。
  · 注入用的基线是 tests/data/xml_inject_base.bs —— 脚本中途被 kill 时脏源
    不会留在树上（曾被 git checkout 冲掉过一整片工作，见 bug.md）。

用法：python3 tests/tools/inject_xml.py
"""
# —— 路径唯一真相：config/paths.conf（tests/paths.sh 的 py 侧镜像，2026-12-27 裁定）——
def _bsh_temp():
    from pathlib import Path
    p = Path(__file__).resolve().parent
    while not (p / "config" / "paths.conf").is_file():
        if p.parent == p:
            raise FileNotFoundError("bshubit root: config/paths.conf not found")
        p = p.parent
    d = ".temp"
    for ln in (p / "config" / "paths.conf").read_text(encoding="utf-8").splitlines():
        ln = ln.strip()
        if ln and not ln.startswith("#") and "=" in ln:
            k, _, v = ln.partition("=")
            if k.strip() == "TEMP_DIR":
                d = v.strip()
    t = p / d
    t.mkdir(parents=True, exist_ok=True)
    return t
_TEMP = _bsh_temp()
import os, re, subprocess, sys, shutil

# 仓库根按**本脚本自身位置**反推（tests/tools/ 上两级），不写死绝对路径：
# 这样整套测试换个目录解压也能跑（bug.md §153 记的未修项）。
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'L4-domain/codec/document/xml.bs')
BASE = os.path.join(ROOT, 'tests/data/xml_inject_base.bs')
GATE = os.path.join(ROOT, 'tests/cases/xml_ns.bs')
GOLD = os.path.join(ROOT, 'tests/expected/xml_ns.out')
GATE_BASE = os.path.join(ROOT, 'tests/data/xml_ns_gate_base.bs')
TMP = str(_TEMP / "opencode/xml_inject")
os.makedirs(TMP, exist_ok=True)

# (名字, 旧串, 新串, 期望红集 tag 前缀)
# 用前缀而非全名：多条判线常被同一次注入同时打红。
INJECTIONS = [
    ('ns.decl_prefix_too_long',
     'x_ns_push(x_strdup(hub_ptr_add(an, 6)), x_strdup(av))',
     'x_ns_push(x_strdup(an), x_strdup(av))',
     ['ns.at.prefixed', 'rt.', 'ns.at.']),

    ('ns.pop_to_top_of_stack',
     '            X_NS = saved\n            return h',
     '            x_ns_pop()\n            return h',
     ['ns.b.ns']),

    ('ns.undeclared_prefix_ok',
     '    when u == 0 as Ptr:\n        X_ERR = 1\n    return u',
     '    when u == 0 as Ptr:\n        X_ERR = 0\n    return u',
     ['ns.undecl']),

    ('ns.selfclosed_skips_resolve',
     '            let uri0: Ptr = x_ns_resolve(name, 0)\n'
     '            when uri0 != 0 as Ptr:\n'
     '                let pn0: U64 = ir_pair(a, "#ns", ir_text(a, uri0))\n'
     '                ir_append_child(a, h, pn0)\n',
     '',
     ['ns.undecl.root']),

    ('ns.deep_error_swallows',
     '    when X_ERR != 0:\n        hub_free(name)\n        return 0 as Ptr\n    ir_set_root(a, root)',
     '    ir_set_root(a, root)',
     ['ns.undecl.deep']),

    ('dt.doctype_ignored',
     '            when hub_ptr_read_u8(hub_ptr_add(X_SRC, X_POS + 1)) == 33 as U8 && hub_ptr_read_u8(hub_ptr_add(X_SRC, X_POS + 2)) == 68 as U8:\n                X_ERR = 1\n                return',
     '            when hub_ptr_read_u8(hub_ptr_add(X_SRC, X_POS + 1)) == 33 as U8 && hub_ptr_read_u8(hub_ptr_add(X_SRC, X_POS + 2)) == 68 as U8:\n                return',
     ['dt.']),

    ('cd.cdata_term_byte',
     '        when hub_ptr_read_u8(hub_ptr_add(X_SRC, X_POS)) == 93 as U8 && X_POS + 2 < X_LEN:\n'
     '            when hub_ptr_read_u8(hub_ptr_add(X_SRC, X_POS + 1)) == 93 as U8 && hub_ptr_read_u8(hub_ptr_add(X_SRC, X_POS + 2)) == 62 as U8:',
     '        when hub_ptr_read_u8(hub_ptr_add(X_SRC, X_POS)) == 93 as U8 && X_POS + 2 < X_LEN:\n'
     '            when hub_ptr_read_u8(hub_ptr_add(X_SRC, X_POS + 1)) == 93 as U8 && hub_ptr_read_u8(hub_ptr_add(X_SRC, X_POS + 2)) == 63 as U8:',
     ['cd.']),

    ('cd.cdata_skip_len',
     '    X_POS = X_POS + 9',
     '    X_POS = X_POS + 3',
     ['cd.']),

    ('cd.mix_overwrites',
     '            text = x_join(text, x_read_text(0))',
     '            text = x_read_text(0)',
     ['cd.mix']),

    ('cd.join_first_seg_offby1',
     '        loop:\n            when i0 >= n0:\n                break',
     '        loop:\n            when i0 >= n0 - 1:\n                break',
     ['cd.mix', 'cd.text']),

    ('ns.attr_inherits_default',
     '    when p == 0 as Ptr:\n        when is_attr != 0:\n            return 0 as Ptr\n        return x_ns_find("" as Ptr)',
     '    when p == 0 as Ptr:\n        return x_ns_find("" as Ptr)',
     ['ns.at.nodefault']),

    ('ns.attr_key_without_uri',
     'newkey = hub_format("%s|%s" as Ptr, au, an)',
     'newkey = x_strdup(an)',
     ['ns.at.prefixed', 'ns.at.key', 'ns.at.nocollide', 'rt.attrkey']),

    ('rt.attr_key_emits_uri',
     '        when hub_ptr_read_u8(hub_ptr_add(key, i)) == 124 as U8:\n            return hub_ptr_add(key, i + 1)',
     '        when hub_ptr_read_u8(hub_ptr_add(key, i)) == 124 as U8:\n            return key',
     ['rt.attrkey']),

    ('rt.ns_key_emitted',
     'hub_str_eq(key, "#ns") == false',
     'hub_str_eq(key, "#nsnever") == false',
     ['rt.']),

    ('ns.frame_slots_swapped',
     '    ptr_write_ptr(hub_ptr_add(nd, 8), prefix)\n    ptr_write_ptr(hub_ptr_add(nd, 16), uri)',
     '    ptr_write_ptr(hub_ptr_add(nd, 8), uri)\n    ptr_write_ptr(hub_ptr_add(nd, 16), prefix)',
     ['ns.']),
]


def run_gate():
    """跑一次门禁，返回 (状态, 打红 tag 列表)。状态 ∈ ok / red / compile / kill"""
    try:
        r = subprocess.run(['./bin/bshost', os.path.relpath(GATE, ROOT), '--run'], cwd=ROOT,
                           capture_output=True, timeout=180)
    except subprocess.TimeoutExpired:
        return 'kill', []
    out = (r.stdout + r.stderr).decode('utf-8', 'replace')
    if '编译错误' in out or '错误 (' in out:
        return 'compile', []
    red = []
    for line in out.splitlines():
        m = re.match(r'^(\S+) rc=(-?\d+) want=(-?\d+) ok=(\d+)', line)
        if m and m.group(4) == '0':
            red.append(m.group(1))
    if r.returncode != 0:
        return 'red', red
    return ('red', red) if red else ('ok', red)


def main():
    # 门禁本身也存一份：门禁被改坏时，注入读数会静默地「全部变绿」，
    # 而原因跟被验对象无关 —— 那样的读数不能用来证明任何东西。
    if open(GATE, encoding='utf-8').read() != open(GATE_BASE, encoding='utf-8').read():
        print('!! 门禁与 tests/data/xml_ns_gate_base.bs 不一致 —— 先把 xml_ns.bs 恢复干净')
        return 2
    orig = open(BASE, encoding='utf-8').read()
    cur = open(SRC, encoding='utf-8').read()
    if orig != cur:
        print('!! 注入基线与线上 xml.bs 不一致 —— 先重新 cp tests/data/xml_inject_base.bs')
        return 2
    print('基线自检：', end=' ')
    st, red = run_gate()
    print('状态=%s 打红=%d' % (st, len(red)))
    if st != 'ok':
        print('!! 基线不是全绿，注入无意义')
        return 2

    src = cur
    load = ok = bad = nomatch = 0
    try:
        for name, old, new, expect in INJECTIONS:
            if src.count(old) != 1:
                nomatch += 1
                print('  [模式未命中] %-30s 旧串出现 %d 次' % (name, src.count(old)))
                continue
            open(SRC, 'w', encoding='utf-8', newline='').write(src.replace(old, new, 1))
            st, red = run_gate()
            if st in ('compile', 'kill'):
                nomatch += 1
                print('  [%s] %-30s 打红 %d 条：%s' % (st, name, len(red), ','.join(red[:4])))
                continue
            hit = [t for t in red if any(t.startswith(e) for e in expect)]
            if not red:
                bad += 1
                print('  [未变红] %-30s %s' % (name, name))
            elif not hit:
                bad += 1
                print('  [红了但非期望] %-28s 实际 %s' % (name, ','.join(red[:5])))
            else:
                ok += 1
                print('  [承重] %-30s 红 %d 条：%s' % (name, len(hit), ','.join(hit[:4])))
            load += 1
    finally:
        open(SRC, 'w', encoding='utf-8', newline='').write(src)
        if open(SRC, 'rb').read() != src.encode('utf-8'):
            print('!! 还原失败：%s 与运行前内存原件字节不一致，立刻停手' % SRC, flush=True)
            raise SystemExit(3)

    print('\n注入 %d 条：承重 %d，不承重 %d，模式未命中 %d' % (load, ok, bad, nomatch))
    return 0 if bad == 0 and nomatch == 0 else 1


if __name__ == '__main__':
    sys.exit(main())