#!/usr/bin/env python3
# ================================================================
# agent 会话生命周期长跑门禁：判「建→用→关」这一圈会不会越跑越胖
# ================================================================
# 补的是 `tests/agent_soak.py` 补不了的那一半：那张门禁只驱动**一个**会话
# 反复 prompt，量的是宿主 arena 每轮复位（`hub_arena_reset`）这一件事。
# 这一张驱动**多会话**且每个都用完就关，量的是另外三件：
#
#   ① `session/close` 真的把会话从 `AgentHost.sessions` 链上摘下来并释放了
#      ——在那之前 `host_mount` 头插、唯一的释放点是 `host_free`（= 进程退出），
#      于是每建一个会话就永久挂一份完整 MsgLog。
#   ② 轮末 `session_trim_blocks` 不会把单个会话的链撑爆。
#   ③ arena 复位在「有会话在」「会话在换」的情况下同样成立。
#
# 判据与 agent_soak 同口径：**总漂移 ≤ 1024 kB 且末两档差 ≤ 256 kB**。
# 泄漏的特征不是「涨得多」是「一直涨」——所以看趋势，不看绝对值。
#
# 缺 env 就 SKIP 而不是 FAIL：这张门禁要 bin/bsagent 在场（fresh clone 走
# make + 自举才有），没有它时这一格是「还没构建」不是「构建坏了」。
#
# 用法: python3 tests/agent_session_soak.py [轮数]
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
BSAGENT = os.path.join(ROOT, "bin", "bsagent")
ROUNDS = int(sys.argv[1]) if len(sys.argv) > 1 else 200
SAMPLE_EVERY = 25
DRIFT_LIMIT_KB = 1024
TAIL_LIMIT_KB = 256
STORE = str(_TEMP / "bsh_agent_sess_soak/store")
WS = str(_TEMP / "bsh_agent_sess_soak/ws")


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
    if not (os.path.isfile(BSAGENT) and os.access(BSAGENT, os.X_OK)):
        print("SKIP: bin/bsagent 不存在（先 make + 自举）")
        return 0
    os.makedirs(WS, exist_ok=True)
    os.makedirs(STORE, exist_ok=True)

    proc = subprocess.Popen(
        [BSAGENT, "--account", "soak", "--ws", WS, "--store", STORE],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, text=True, encoding='utf-8', errors='replace', bufsize=1,
    )

    def send(rid: int, method: str, params: str) -> str:
        proc.stdin.write(
            '{"jsonrpc":"2.0","id":%d,"method":"%s","params":%s}\n' % (rid, method, params)
        )
        proc.stdin.flush()
        return proc.stdout.readline()

    marks = []
    rc = 0
    try:
        send(1, "initialize", "{}")
        for i in range(ROUNDS):
            sid = "s%d" % i
            r = send(100 + i, "session/new", '{"id":"%s"}' % sid)
            if r == "":
                print(f"FAIL: 第 {i + 1} 轮建会话时宿主就没声了")
                rc = 1
                break
            # 同一会话里推几轮：没配 LLM 时 prompt 如实回 -104，但整条
            # 派发 + 轮末裁剪 + 落盘都真的走了 —— 量的就是这一圈。
            for k in range(3):
                r = send(200 + i * 3 + k, "session/prompt",
                         '{"id":"%s","text":"round %d"}' % (sid, k))
                if r == "":
                    print(f"FAIL: 第 {i + 1} 轮第 {k + 1} 次 prompt 时宿主就没声了")
                    rc = 1
                    break
            if rc != 0:
                break
            r = send(300 + i, "session/close", '{"id":"%s"}' % sid)
            if r == "" or '"error"' in r:
                print(f"FAIL: 第 {i + 1} 轮关会话没成（close 路径坏了？）: {r.strip()[:120]}")
                rc = 1
                break
            if (i + 1) % SAMPLE_EVERY == 0:
                marks.append((i + 1, rss_kb(proc.pid)))
                print("轮 %4d  RSS %9d kB" % marks[-1])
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
    print(f"建/用/关 {ROUNDS} 个会话 | 末两档差 {tail}kB | 总漂移 {drift}kB")
    if drift > DRIFT_LIMIT_KB:
        print(f"FAIL: 总漂移 {drift}kB > {DRIFT_LIMIT_KB}kB —— 会话在链上没被释放？"
              "（查 session/close 有没有真的 host_unmount + session_free）")
        rc = 1
    if tail > TAIL_LIMIT_KB:
        print(f"FAIL: 末两档差 {tail}kB > {TAIL_LIMIT_KB}kB —— 此刻仍在涨")
        rc = 1
    if rc == 0:
        print("PASS: 会话生命周期不涨（建了又关了 %d 个，RSS 收敛）" % ROUNDS)
    return rc


if __name__ == "__main__":
    sys.exit(main())
