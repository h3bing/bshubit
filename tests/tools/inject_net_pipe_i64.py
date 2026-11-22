#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
`tests/cases/net_pipe_i64.bs` 的反向注入（MIN_I64 判据承重证明）。

被测点是 `net_i64_str`：Redis 的整数回复是完整 I64 域，MIN 属协议内输入。
手写 `x = -x` 在 MIN 上回绕回自身，只写出负号 —— 本注入把这条旧形状塞回去，
要求门禁**只红 i64.min 一格**。
"""
import os, re, shutil, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TARGET = os.path.join(ROOT, "L5-pipe", "net_pipe.bs")
BASE = os.path.join(ROOT, "tests", "data", "net_pipe_inject_base.bs")
CASE = os.path.join(ROOT, "tests", "cases", "net_pipe_i64.bs")
GOLD = os.path.join(ROOT, "tests", "expected", "net_pipe_i64.out")

INJECTS = [
    dict(
        name="min-i64-negate-overflow",
        old="""    let n: I32 = fmt_write_int(buf, 24, v)""",
        new="""    when v == ((1 as I64) << 63):
        slice_wbyte(s, 0x2D)
        hub_free(buf)
        return
    let n: I32 = fmt_write_int(buf, 24, v)""",
        expect_red={"i64.min"},
        why="MIN_I64 只写负号（旧手写版 `x = -x` 回绕后的可观察结果）⇒ "
            "只有 i64.min 的值变，其余九档必须全绿。",
    ),
]


def restore():
    shutil.copyfile(BASE, TARGET)
    if open(TARGET, 'rb').read() != open(BASE, 'rb').read():
        print('!! 还原失败：%s 与基线件 %s 字节不一致，立刻停手' % (TARGET, BASE), flush=True)
        raise SystemExit(3)


def parse_vals(out):
    vals = {}
    for line in out.splitlines():
        m = re.match(r"^(i64\.[a-z0-9_]+)=(.*)$", line.strip())
        if m:
            vals[m.group(1)] = m.group(2)
    return vals


def want_vals():
    vals = {}
    for line in open(GOLD, encoding="utf-8"):
        m = re.match(r"^(i64\.[a-z0-9_]+)=(.*)$", line.strip())
        if m:
            vals[m.group(1)] = m.group(2)
    return vals


def run_gate():
    # ★WSL→Windows 互操作：bin/bshost 是 PE,绝对 WSL 路径（/mnt/e/...）会被
    #   当成盘符根相对路径 ⇒ 读不到文件。exe 用相对名、脚本参数用仓库内相对路径,
    #   两侧都落在 cwd=ROOT 上。
    p = subprocess.run(['./bin/bshost', os.path.relpath(CASE, ROOT), "--run"],
                       cwd=ROOT, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300)
    return p.returncode, p.stdout + p.stderr


def main():
    want = want_vals()
    print("== net_pipe_i64 反向注入：%d 条 ==" % len(INJECTS))
    ok = 0
    bad = []
    for inj in INJECTS:
        restore()
        src = open(TARGET, encoding="utf-8").read()
        n = src.count(inj["old"])
        if n != 1:
            print("[注入坏] %-27s 命中 %d 次（须恰好 1 次）" % (inj["name"], n))
            bad.append(inj["name"]); continue
        open(TARGET, "w", encoding="utf-8", newline='').write(src.replace(inj["old"], inj["new"], 1))
        try:
            rc, out = run_gate()
        except subprocess.TimeoutExpired:
            print("[超时]   %-27s 门禁挂死" % inj["name"])
            bad.append(inj["name"]); continue
        got = parse_vals(out)
        reds = {k for k, v in want.items() if got.get(k) != v}
        if reds == inj["expect_red"]:
            print("[OK]     %-27s 红集=%s" % (inj["name"], sorted(reds)))
            ok += 1
        else:
            print("[不符]   %-27s 期望=%s 实得=%s"
                  % (inj["name"], sorted(inj["expect_red"]), sorted(reds)))
            print("          %s" % inj["why"])
            bad.append(inj["name"])
    restore()
    rc, out = run_gate()
    got = parse_vals(out)
    base_red = {k for k, v in want.items() if got.get(k) != v}
    if base_red:
        print("[基线坏] 还原后仍红：%s" % sorted(base_red))
        bad.append("<baseline>")
    else:
        print("[基线绿] 还原后 0 红")
    print("== 通过 %d/%d ==" % (ok, len(INJECTS)))
    if bad:
        print("!! 失败项：%s" % bad)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
