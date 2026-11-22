#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
`tests/cases/net_pipe_plan.bs` 的**反向注入**脚本（阶段计划驱动器承重证明）。

规则与 `inject_net_sendrecv.py` / `inject_csv.py` 同套：
  · 每条把 `L5-pipe/net_pipe.bs` 改坏一处，要求门禁**精确红在预登记的判线集合**；
  · 少红（判据不承重）、红在别处（改到无关路径）都算失败；
  · 基线从 `tests/data/net_pipe_inject_base.bs` 还原 —— 该基线必须与被验对象
    逐字节一致（`tests/inject_base_sync.sh` 在看这条）。

用法:
    python3 tests/tools/inject_net_pipe_plan.py            # 全跑
    python3 tests/tools/inject_net_pipe_plan.py cursor     # 只跑名字含 cursor 的
"""
import os, re, shutil, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TARGET = os.path.join(ROOT, "L5-pipe", "net_pipe.bs")
BASE = os.path.join(ROOT, "tests", "data", "net_pipe_inject_base.bs")
CASE = os.path.join(ROOT, "tests", "cases", "net_pipe_plan.bs")

INJECTS = [
    dict(
        name="run-return-last",
        old="""        p.plan_cur = p.plan_cur + 1
    return NET_ERR_OK""",
        new="""        p.plan_cur = p.plan_cur + 1
    return 1""",
        expect_red={"a.run", "a.idem", "b.resume", "c.valid", "c.atomic",
                    "d.resume", "e.skip", "f.opts", "g.reset"},
        why="计划全部走完时返回「最后一段 rc」而不是 OK：末尾是 CLOSE(0) 的档看不出，"
            "但 RECV 返回文本长度(1)、空槽 SKIP(1) 的档会红 ⇒ 判据区分的是"
            "「成功」与「最后一段恰好返回几」，不是只看有没有负码。",
    ),
    dict(
        name="set-no-validate",
        old="""        when net_plan_stage_ok(*(ptr_add(plan, i) as *U8)) == 0:
            return NET_ERR_STAGE""",
        new="""        when 0 == 1:
            return NET_ERR_STAGE""",
        expect_red={"c.unknown", "c.free_ctx", "c.atomic_reject", "c.atomic"},
        why="plan_set 不做整条校验：未知阶段 99 与绑定专用 FREE_CTX 都被收下 ⇒ "
            "「set 时就明拒」两格红；坏计划还会覆盖旧计划，故 c.atomic_reject 与"
            " c.atomic（旧计划应照跑）一起红。运行期仍有一道校验，故 c.rejected "
            "不红是**对的**（它钉的是 run 的防线，不是 set 的）。",
    ),
    dict(
        name="cursor-advance-on-error",
        old="""        let rc: I32 = net_plan_step(p, st, host, port, data, frame, out)
        when rc < 0:
            return rc
        p.plan_cur = p.plan_cur + 1""",
        new="""        let rc: I32 = net_plan_step(p, st, host, port, data, frame, out)
        p.plan_cur = p.plan_cur + 1
        when rc < 0:
            return rc""",
        expect_red={"b.counts"},
        why="失败段也推进游标：b 续跑时跳过失败的 SEND（C_SEND 停 1 而非 2）⇒ "
            "「游标停在故障段」承重。d 不红是**对的**：D 的坏段在运行期校验处就停下，"
            "根本没进 net_plan_step，故另有一条 invalid-advance 钉它。",
    ),
    dict(
        name="invalid-advance",
        old="""        when net_plan_stage_ok(st) == 0:
            return NET_ERR_STAGE""",
        new="""        when net_plan_stage_ok(st) == 0:
            p.plan_cur = p.plan_cur + 1
            return NET_ERR_STAGE""",
        expect_red={"d.resume"},
        why="运行期遇到坏段也推进游标：D 修好数组后续跑会跳过 SEND 直接 RECV "
            "⇒ 钉的是「运行期坏段同样原地停」。",
    ),
    dict(
        name="free-ctx-runnable",
        old="""    when stage == NET_STAGE_CONNECT || stage == NET_STAGE_AUTH || stage == NET_STAGE_HANDSHAKE || stage == NET_STAGE_SEND || stage == NET_STAGE_RECV || stage == NET_STAGE_CLOSE:
        return 1""",
        new="""    when stage == NET_STAGE_CONNECT || stage == NET_STAGE_AUTH || stage == NET_STAGE_HANDSHAKE || stage == NET_STAGE_SEND || stage == NET_STAGE_RECV || stage == NET_STAGE_CLOSE || stage == NET_STAGE_FREE_CTX:
        return 1""",
        expect_red={"c.free_ctx"},
        why="把绑定专用的 FREE_CTX 当可执行阶段收下：plan_set 不再明拒 ⇒ 该格红。"
            "它若真被排进计划，会先 free 再 CLOSE，正是 use-after-free 的形状。",
    ),
    dict(
        name="completed-not-idempotent",
        old="""        p.plan_cur = p.plan_cur + 1
    return NET_ERR_OK""",
        new="""        p.plan_cur = p.plan_cur + 1
    p.plan_cur = 0
    return NET_ERR_OK""",
        expect_red={"a.idem"},
        why="走完的计划把游标清零而不是留在 len：第二次 run 会重放全部阶段 "
            "⇒ 只有 a.idem 钉这一格（其余档第一次就跑完/已重新 plan_set）。",
    ),
]


def restore():
    shutil.copyfile(BASE, TARGET)
    if open(TARGET, 'rb').read() != open(BASE, 'rb').read():
        print('!! 还原失败：%s 与基线件 %s 字节不一致，立刻停手' % (TARGET, BASE), flush=True)
        raise SystemExit(3)


def parse_red(out):
    reds = set()
    for line in out.splitlines():
        m = re.match(r"^([a-z0-9_.]+)=([01])$", line.strip())
        if m and m.group(2) == "0":
            reds.add(m.group(1))
    return reds


def run_gate():
    p = subprocess.run(['./bin/bshost', os.path.relpath(CASE, ROOT), "--run"],
                       cwd=ROOT, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300)
    return p.returncode, p.stdout + p.stderr


def main():
    filt = sys.argv[1] if len(sys.argv) > 1 else ""
    injs = [i for i in INJECTS if filt in i["name"]]
    if not injs:
        print("!! 没有匹配的注入：%s" % filt)
        return 2
    print("== net_pipe_plan 反向注入：%d 条 ==" % len(injs))
    ok = 0
    bad = []
    for inj in injs:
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
        reds = parse_red(out)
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
    base_red = parse_red(out)
    if base_red:
        print("[基线坏] 还原后仍红：%s" % sorted(base_red))
        bad.append("<baseline>")
    else:
        print("[基线绿] 还原后 0 红")
    print("== 通过 %d/%d ==" % (ok, len(injs)))
    if bad:
        print("!! 失败项：%s" % bad)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
