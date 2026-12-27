#!/usr/bin/env python3
# ================================================================
# agent 长跑门禁：判「常驻服务会不会越跑越胖」
# ================================================================
# 这条门禁补的是 bug.md §80.2 记的那笔账：agent README §九 第 1 条
# 「每轮收尾 hub_arena_reset()」与第 3 条「RSS 三轮收敛进门禁」，
# **两条在代码里一处都没实现**——而 §九 的标题恰恰是
# 「内存纪律（长跑服务的生死线）」。
#
# 判据（照 tests/bshost_serve_cross.py 的同一条尺，那条测的是 bshost）：
#   真驱动 bin/bsagent 的 stdio 循环跑 N 轮 session/prompt，
#   每 50 轮采一次 /proc/<pid>/status 的 VmRSS：
#     ① **末两轮差 ≤ 2048 kB** —— 还在长就是泄漏，不等它涨到 OOM
#     ② **首尾总漂移 ≤ 8192 kB** —— 前几轮的预热（字体/索引/首帧）不算泄漏，
#        持续单调爬升才是
#
# 为什么要 Python 驱动而不是 .bs 用例：arena 挂在进程级，而 RSS 是**外部可观测量**
# ——进程内的自己看不见自己胖了。bslsp/bshost 那两条门禁都是这个形状。
#
# 判红不是失败，是「常驻服务还不会长跑」这件事第一次有了读数。
# 用法: python3 tests/agent_soak.py [轮数] [bin/bsagent 路径]
#   轮数默认 300（约 30 秒）。想看长期走势可传 2000。
# ================================================================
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
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BSAGENT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "bin", "bsagent")
ROUNDS = int(sys.argv[1]) if len(sys.argv) > 1 else 300
SAMPLE_EVERY = 50
# 判据的形状在下面 main() 里逐条讲；这两个是**回落容差**，不是「涨多少算泄漏」。
# RSS 本身的锯齿与页缓存会让相邻两档有几百 kB 抖动，所以先看**趋势**再回落到这两条。
TAIL_LIMIT_KB = 256
DRIFT_LIMIT_KB = 1024

STORE = str(_TEMP / "bsh_agent_soak/store")
WS = str(_TEMP / "bsh_agent_soak/ws")


def rss_kb(pid: int) -> int:
    try:
        with open(f"/proc/{pid}/status", "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    return int(line.split()[1])
    except OSError:
        pass
    return 0


def main() -> int:
    if not os.path.isfile(BSAGENT) or not os.access(BSAGENT, os.X_OK):
        print(f"SKIP: {BSAGENT} 不存在（先 make + 自举出 bin/bsagent）")
        return 0
    os.makedirs(STORE, exist_ok=True)
    os.makedirs(WS, exist_ok=True)

    proc = subprocess.Popen(
        [BSAGENT, "--account", "soak", "--ws", WS, "--store", STORE],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, text=True, encoding='utf-8', errors='replace', bufsize=1,
    )
    marks = []
    rc = 0
    try:
        proc.stdin.write('{"jsonrpc":"2.0","id":1,"method":"initialize"}\n')
        proc.stdin.flush()
        proc.stdout.readline()
        proc.stdin.write('{"jsonrpc":"2.0","id":2,"method":"session/new","params":{"id":"s1"}}\n')
        proc.stdin.flush()
        proc.stdout.readline()

        for i in range(ROUNDS):
            # 无 LLM 端点时 prompt 如实回 -104，这条腿照样走完整条派发 + 落盘路径，
            # 量的是**常驻循环本身的增长**，与端点无关（这是本门禁要的那一格）。
            proc.stdin.write(
                '{"jsonrpc":"2.0","id":%d,"method":"session/prompt",'
                '"params":{"id":"s1","text":"soak round %d"}}\n' % (1000 + i, i)
            )
            proc.stdin.flush()
            line = proc.stdout.readline()
            if line == "":
                print(f"FAIL: 第 {i + 1} 轮宿主就没声了（服务中途退出）")
                rc = 1
                break
            if (i + 1) % SAMPLE_EVERY == 0:
                marks.append((i + 1, rss_kb(proc.pid)))
                print("轮 %5d  RSS %9d kB" % marks[-1])
    finally:
        try:
            proc.stdin.close()
            proc.wait(timeout=30)
        except Exception:
            proc.kill()

    if len(marks) < 2:
        print("读数不足两档（轮数太少），不判")
        return rc

    tail = marks[-1][1] - marks[-2][1]
    drift = marks[-1][1] - marks[0][1]
    print(f"末两轮差 {tail}kB | 首尾总漂移 {drift}kB | 采样 {len(marks)} 档 / {ROUNDS} 轮")

    if proc.returncode not in (0, None):
        print(f"FAIL: 退出码 {proc.returncode}（常驻服务不该自己死）")
        rc = 1

    # **趋势这一条才是主判据**。第一版把「末两轮差 ≤ 2048kB」当主判据，
    # 300 轮跑出 792kB 就报了绿 —— 而那 792kB 是**每 50 轮稳定续上的**，
    # 整条曲线一路单调爬升到总漂移 4224kB。用固定阈值判「泄漏」是错的：
    # 泄漏的特征不是「涨得多」，是**一直涨、永不回落**。一个跑 300 轮就 4MB、
    # 外推十万轮就撞 16MB arena 上限的服务，判它「收敛」是本门禁自己骗自己。
    #
    # 落在门禁里的判据只有一条真的回答「会不会越跑越胖」：
    #   ① **首尾总漂移 ≤ 1024 kB**（约一页多）。常驻服务的 arena 每轮复位时，
    #      RSS 会稳在一个平台上（页缓存/堆碎片有小抖动）；只要还在爬，就是没在复位。
    #   ② **末两档差 ≤ 256 kB**（抖动容差），判「此刻还在不在涨」。
    # 阈值刻意压得很紧：这一格要红着直到有人真的把 hub_arena_reset 接上，
    # 而不是给一条「跑绿了就算过」的宽判据。
    if drift > DRIFT_LIMIT_KB:
        print(f"FAIL: 总漂移 {drift}kB > {DRIFT_LIMIT_KB}kB —— 一路单调爬升，常驻服务会 OOM")
        print("      逐档: " + ", ".join(f"{r}轮:{v}kB" for r, v in marks))
        print("      查 host_serve_stdio 循环体有没有 hub_arena_reset()"
              "（bug.md §80.2：这笔账从来没被门禁看过）")
        rc = 1
    if tail > TAIL_LIMIT_KB:
        print(f"FAIL: 末两档差 {tail}kB > {TAIL_LIMIT_KB}kB —— 此刻仍在涨，没到平台")
        rc = 1
    if rc == 0:
        print("PASS: RSS 收敛（总漂移与末两档差都在阈内 = arena 每轮真的还回去了）")
    return rc


if __name__ == "__main__":
    sys.exit(main())
