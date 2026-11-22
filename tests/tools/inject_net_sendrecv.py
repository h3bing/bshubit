#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
`tests/cases/net_pipe_sendrecv.bs` 的**反向注入**脚本（T-NET-11 门禁承重证明）。

**做什么**：逐条把 `L5-pipe/net_pipe.bs`（被验对象）改成「看起来仍能跑、但语义已坏」
的形状，然后要求 `net_pipe_sendrecv` 门禁**精确红在指定判线上**。
只有「注入了且恰好红在预登记的判线集合」才算通过 —— 少红（判据不承重）、
红在别处（改到无关路径）都算失败。

**为什么要有精确红集**：注入后「门禁红了」只能证明「门禁和这段代码有关」，
不能证明「这一格判据在承重」。登记 `expect_red` 精确集合，才钉住「改坏这一格
恰好只让这一格红」—— 若实际红集与登记不一致（例如改动波及了别的判线），
说明我理解错了影响面或判据串了味，必须回头查而不是把红当成通过。

**本轮记下的两条真发现（不是门禁的错）**：
  1. `imap`/`ftp` 的 `recv_impl` 行为完全同构（conn 布局一致、都走
     `hub_*_read_line_buf`），互换后门禁**不红** —— 注册表里这两行的接线
     无法用行为区分。要区分得换注入形状（如换成 redis 的 RESP 解析）。
  2. 门禁自身曾踩过 fork+带缓冲 stdout 的坑：`proc_fork()` 时父进程输出还在
     缓冲区，子进程继承一份、退出时再刷一遍 ⇒ 同几行凭空多出一份。
     `tests/cases/redis_tls.bs` 为此在 fork 前 `hub_fflush(hub_stdout())`，
     本门禁沿用（见 `nsr_serve`）。

用法:
    python3 tests/tools/inject_net_sendrecv.py            # 全跑
    python3 tests/tools/inject_net_sendrecv.py pop3-recv  # 只跑名字里含 pop3-recv 的

@related: tests/cases/net_pipe_sendrecv.bs, L5-pipe/net_pipe.bs
"""
import os, re, shutil, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TARGET = os.path.join(ROOT, "L5-pipe", "net_pipe.bs")
BASE = os.path.join(ROOT, "tests", "data", "net_pipe_inject_base.bs")
CASE = os.path.join(ROOT, "tests", "cases", "net_pipe_sendrecv.bs")

# ---------------------------------------------------------------- 注入表
# name        : 注入名
# old/new     : 在 net_pipe.bs 里必须**恰好命中一次**的替换（命中 0 或 >1 都算注入本身坏）
# expect_red  : 期望**恰好**红掉的判线 tag 集合
# why         : 这一格判据钉的是什么

def find_nth(s, needle, n):
    """返回第 n 次(从0计)出现的位置；不足则返回 -1。"""
    idx = -1
    for _ in range(n + 1):
        idx = s.find(needle, idx + 1)
        if idx < 0:
            return -1
    return idx

INJECTS = [
    dict(
        name="pop3-recv-swap",
        old="recv: net_pop3_recv_impl",
        new="recv: net_redis_recv_impl",
        expect_red={"nsr.pop3.stat", "nsr.pop3.stat.n"},
        why="pop3 的 recv 换成 redis 的（RESP 树解析），读行变成读 reply 树："
            "STAT 响应读不回来 ⇒ 判线比对内容而非只看「非空」。"
            "stat.n 跟着红是**对的**：长度判线在 recv 下游，recv 坏了它必然一起红。",
    ),
    dict(
        name="imap-recv-swap",
        old="recv: net_imap_recv_impl",
        new="recv: net_redis_recv_impl",
        expect_red={"nsr.imap.login"},
        why="imap 的 recv 换成 redis 的（RESP 树解析）：对端发的是 IMAP 行，"
            "RESP 解析读不出 reply ⇒ imap 确实在走自己的 recv_impl。",
    ),
    dict(
        name="ftp-recv-drop",
        old="recv: net_ftp_recv_impl",
        new="recv: 0",
        expect_red={"nsr.ftp.user"},
        why="ftp 的 recv 槽置空：net_conn_recv 回 NET_ERR_RECV（不是静默 0）"
            "⇒ 「未实现回专属错码」那一格承重。",
    ),
    dict(
        name="smtp-send-drop",
        old="send: net_smtp_send_impl",
        new="send: 0",
        expect_red=set(),
        why="smtp 的 send 槽置空。**期望本门禁不红** —— 本门禁没起 smtp 服务"
            "（smtp 的收发面与 pop3/imap/ftp 同形，由 *_tls 门禁覆盖）。"
            "这条钉的是「门禁覆盖边界诚实」：改到未覆盖面时红集必须为空。",
    ),
    dict(
        name="redis-send-invert",
        old="when hub_redis_write(pipe.ctx, s.data, s.len as I32) == false:",
        new="when hub_redis_write(pipe.ctx, s.data, s.len as I32) == true:",
        expect_red={"nsr.redis.send", "nsr.redis.set", "nsr.redis.get",
                    "nsr.redis.llen", "nsr.redis.err"},
        why="redis 的 write 成功判据取反 ⇒ 写成功反而回 NET_ERR_SEND："
            "「send 真把字节送出」这一格承重（send 返回值来自真调用，不是恒 0）。"
            "五条 send 判线同红是**对的**：它们共用同一个 send_impl。",
    ),
    dict(
        name="pop3-send-invert",
        old="when hub_pop3_write(pipe.ctx, s.data, s.len as I32) == false:",
        new="when hub_pop3_write(pipe.ctx, s.data, s.len as I32) == true:",
        expect_red={"nsr.pop3.send"},
        why="同上，pop3 侧。",
    ),
    dict(
        name="imap-send-invert",
        old="when hub_imap_write(pipe.ctx, s.data, s.len as I32) == false:",
        new="when hub_imap_write(pipe.ctx, s.data, s.len as I32) == true:",
        expect_red={"nsr.imap.send"},
        why="同上，imap 侧。",
    ),
    dict(
        name="ftp-send-invert",
        old="when hub_ftp_write(pipe.ctx, s.data, s.len as I32) == false:",
        new="when hub_ftp_write(pipe.ctx, s.data, s.len as I32) == true:",
        expect_red={"nsr.ftp.send"},
        why="同上，ftp 侧。",
    ),
    dict(
        name="redis-render-drop-int",
        old="    when t == REDIS_REPLY_INT:\n        net_i64_str(s, hub_redis_reply_int(r))",
        new="    when t == REDIS_REPLY_INT:\n        slice_wbyte(s, 48)",
        expect_red={"nsr.redis.int"},
        why="整数回复渲染成恒字符 '0'（而非真 i64）：:2 必须渲染成 '2' ⇒ "
            "int 分支承重。",
    ),
    dict(
        name="redis-render-drop-bulk",
        old="    when t == REDIS_REPLY_STRING || t == REDIS_REPLY_ERROR || t == REDIS_REPLY_BULK:",
        new="    when t == REDIS_REPLY_STRING || t == REDIS_REPLY_ERROR:",
        expect_red={"nsr.redis.bulk"},
        why="bulk 从「正文三合一」分支里摘掉 ⇒ GET 的 hello 渲染不出 ⇒ "
            "bulk 走的是这条真分支。",
    ),
    dict(
        name="redis-render-drop-simple",
        old="    when t == REDIS_REPLY_STRING || t == REDIS_REPLY_ERROR || t == REDIS_REPLY_BULK:",
        new="    when t == REDIS_REPLY_BULK || t == REDIS_REPLY_ERROR:",
        expect_red={"nsr.redis.ping", "nsr.redis.ping.n", "nsr.redis.ok"},
        why="simple string（+PONG/+OK）从分支里摘掉 ⇒ 两条 simple 判线同红 ⇒ "
            "「渲染分支真在跑」而非默认通过。"
            "**errtext 不红是对的**：ERROR 是独立条件（REDIS_REPLY_ERROR=2），"
            "摘掉 STRING 不影响它 —— 这恰好说明三个条件各自承重。"
            "ping.n 跟着红也是对的：渲染空了长度判线必然红。",
    ),
    dict(
        name="redis-recv-len-plus1",
        old="    let n: I32 = s.len as I32\n    slice_wbyte(s, 0)",
        new="    let n: I32 = s.len as I32 + 1\n    slice_wbyte(s, 0)",
        expect_red={"nsr.redis.ping.n", "nsr.redis.int.n"},
        why="recv 返回长度含 NUL 终止符（+1）⇒ 长度判线承重，"
            "钉住「返回长度 == strlen(文本)」这一格。",
    ),
    dict(
        name="guard-send-notconn",
        old="""fn net_conn_send(p: NetPipe, frame: HubSlice) -> I32:
    when p.state == NET_PIPE_NEW || p.state == NET_PIPE_CLOSED:
        return NET_ERR_NOT_CONNECTED""",
        new="""fn net_conn_send(p: NetPipe, frame: HubSlice) -> I32:
    when p.state == NET_PIPE_NEW || p.state == NET_PIPE_CLOSED:
        return NET_ERR_SEND""",
        expect_red={"nsr.b.noconn.send"},
        why="未连接时 send 回错码从 NOT_CONNECTED(-4) 改成 SEND(-5) ⇒ "
            "专属错码那一格承重（不是泛化 -5 就过）。",
    ),
    dict(
        name="guard-recv-notconn",
        old="""fn net_conn_recv(p: NetPipe, out: Ptr) -> I32:
    when p.state == NET_PIPE_NEW || p.state == NET_PIPE_CLOSED:
        return NET_ERR_NOT_CONNECTED""",
        new="""fn net_conn_recv(p: NetPipe, out: Ptr) -> I32:
    when p.state == NET_PIPE_NEW || p.state == NET_PIPE_CLOSED:
        return NET_ERR_RECV""",
        expect_red={"nsr.b.noconn.recv"},
        why="未连接时 recv 回错码改成 RECV(-6) ⇒ 同上。",
    ),
    dict(
        name="recv-slot-unwired",
        old="""    when p.recv_fn == 0:
        return NET_ERR_RECV
    return p.recv_fn(p as Ptr, out)""",
        new="""    when p.recv_fn == 0:
        return NET_ERR_RECV
    return 0 as I32""",
        expect_red={"nsr.redis.ping", "nsr.redis.ping.n", "nsr.redis.ok",
                    "nsr.redis.bulk", "nsr.redis.int", "nsr.redis.int.n",
                    "nsr.redis.errtext", "nsr.pop3.stat", "nsr.pop3.stat.n",
                    "nsr.imap.login", "nsr.ftp.user"},
        why="recv 不再调 recv_fn（恒回 0）⇒ 全部内容判线红 ⇒ "
            "recv 的内容来自真调用，不是「只判了 rc」。"
            "长度判线跟着红是**对的**：它们都在 recv 下游。",
    ),
    dict(
        name="ssh-send-invert",
        old="when hub_ssh_tr_send(pipe.ctx, s.data, s.len as I32) <= 0:",
        new="when hub_ssh_tr_send(pipe.ctx, s.data, s.len as I32) > 0:",
        expect_red={"nsr.ssh.send", "nsr.ssh.send2"},
        why="ssh 的 tr_send 成功判据取反 ⇒ 封包发送成功反而回 NET_ERR_SEND："
            "「send 真把 SSH 二进制包送出」这一格承重。"
            "nsr.ssh.close.send 不红是**对的**：net_conn_send 的 "
            "NOT_CONNECTED 守卫在 send_fn 分派**之前**，state==CLOSED 直接回 -4，"
            "走不到 send_impl —— 守卫层与实现层各管一段、互不搭车。"
            "echo 判线不红也是对的：send 报错但门禁继续跑，夹具**收到了包**"
            "（取反只坏返回值不坏发送）并正常回显，echo 仍绿 —— 恰好证明"
            "这条注入只坏「返回值语义」不坏「字节真的送出」。",
    ),
    dict(
        name="ssh-recv-free-skip",
        old="""    when n < 0:
        ptr_free(buf)
        return NET_ERR_RECV
    ptr_write_u8(ptr_add(buf, n), 0 as U8)
    *(out as *Ptr) = buf
    return n""",
        new="""    when n < 0:
        ptr_free(buf)
        return NET_ERR_RECV
    ptr_free(buf)
    return n""",
        expect_red={"nsr.ssh.echo", "nsr.ssh.echo2"},
        why="ssh 的 recv 不再移交 payload 指针（收到后即 free、恒回长度）⇒ "
            "out 里是旧堆内容 ⇒ echo 内容判线红："
            "「recv 真把解包后的 payload 还给调用方」这一格承重。"
            "长度判线 .n 不红是**对的**：长度判线读的是 recv 返回值（真 n），"
            "不是 out 内容 —— 两条判线各自承重、互不搭车。",
    ),
    dict(
        name="ssh-connect-cli-regress",
        old="    let c: Ptr = hub_ssh_tr_connect(host, port)",
        new="    let c: Ptr = 0 as Ptr",
        expect_red={"nsr.ssh.connect", "nsr.ssh.send", "nsr.ssh.echo",
                    "nsr.ssh.echo.n", "nsr.ssh.send2", "nsr.ssh.echo2",
                    "nsr.ssh.echo2.n"},
        why="ssh connect 恒失败（丢 hub_ssh_tr_connect）⇒ 状态停在非 CONNECTED："
            "「ssh 行真接了传输层 socket 而非 CLI exec」这一格承重。"
            "close.send 不红是对的：NOT_CONNECTED 检查在 send_impl 之前，"
            "与 connect 无关。",
    ),
]

# ---------------------------------------------------------------- 执行

def restore():
    shutil.copyfile(BASE, TARGET)
    if open(TARGET, 'rb').read() != open(BASE, 'rb').read():
        print('!! 还原失败：%s 与基线件 %s 字节不一致，立刻停手' % (TARGET, BASE), flush=True)
        raise SystemExit(3)

def parse_red(out):
    """从门禁输出里取红掉的判线 tag 集合。"""
    reds = set()
    for line in out.splitlines():
        m = re.match(r"^(nsr\.[a-z0-9_.]+) rc=(-?\d+) want=(-?\d+) ok=(\d+)$", line.strip())
        if m and m.group(4) == "0":
            reds.add(m.group(1))
    return reds

def run_gate(timeout=150):
    p = subprocess.run(['./bin/bshost', os.path.relpath(CASE, ROOT), "--run"],
                       cwd=ROOT, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout)
    return p.returncode, p.stdout + p.stderr

def main():
    filt = sys.argv[1] if len(sys.argv) > 1 else ""
    injs = [i for i in INJECTS if filt in i["name"]]
    if not injs:
        print("!! 没有匹配的注入：%s" % filt)
        return 2
    print("== net_pipe_sendrecv 反向注入：%d 条 ==" % len(injs))
    ok = 0
    bad = []
    for inj in injs:
        restore()                      # 每条都从干净基线出发，绝不在上一条的残留上跑
        src = open(TARGET, encoding="utf-8").read()
        n = src.count(inj["old"])
        if n != 1:
            print("[注入坏] %-24s 命中 %d 次（须恰好 1 次）" % (inj["name"], n))
            bad.append(inj["name"]); continue
        open(TARGET, "w", encoding="utf-8", newline='').write(src.replace(inj["old"], inj["new"], 1))
        try:
            rc, out = run_gate()
        except subprocess.TimeoutExpired:
            print("[超时]   %-24s 门禁挂死" % inj["name"])
            bad.append(inj["name"]); continue
        reds = parse_red(out)
        if reds == inj["expect_red"]:
            print("[OK]     %-24s 红集=%s" % (inj["name"], sorted(reds) or "∅"))
            ok += 1
        else:
            print("[不符]   %-24s 期望=%s 实得=%s"
                  % (inj["name"], sorted(inj["expect_red"]), sorted(reds)))
            print("          %s" % inj["why"])
            for l in out.splitlines():
                if "ok=0" in l or "判线数" in l:
                    print("          | %s" % l.strip())
            bad.append(inj["name"])
    restore()
    # 基线复跑：还原后必须全绿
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