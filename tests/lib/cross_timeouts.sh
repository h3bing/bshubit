# tests/lib/cross_timeouts.sh —— 全语料差分那三道门 + tests/run.sh**共用**的天花板与组级杀。
# 被 `codegen_cross.sh` / `bshost_cross.sh` / `compile_pipe_cross.sh` 与 `tests/run.sh` source。
# ★`tests/run.sh` 在 source 之前已把自己的 `CASE_TIMEOUT` 设成 400，所以下面那句 240 默认值
#   不会落到它头上（改 run.sh 的预算仍只需改 run.sh 一处）。
# ★放在 `tests/lib/` 而不是 `tests/` 下：`tests/*.sh` 这个计数在 README / ARCH_REVIEW 的
#   历史读数里出现过（「`tests/*.sh` 仍 34 道」），多一个**不被当作门**的文件不该去动它。
#
# ★为什么要有这一份（bug.md §298 / §299）：§298 查出 `bshost_cross` 的运行段写 `timeout 60`，
#   而**同一批案**在 `tests/run.sh` 的预算是 `CASE_TIMEOUT=240` ⇒ 四案恒红（`退出码 0 vs 124`）；
#   同轮又查出另两道门（`codegen_cross` / `compile_pipe_cross`）**一个 `timeout` 都没有**
#   ⇒ 一次挂死就把整道门带走，那正是 `--full` 「实际不可跑」的形状。⇒ 两边都是同一件事的两面：
#   **天花板要么太紧（造假红），要么没有（挂死不可归因）**，所以把数收在这一个地方。
#
# CASE_TIMEOUT：**默认 240，是从 `tests/run.sh:63` 那份同名预算借来的**（★不是新立的数）——
#   依据是同一棵树上 `run.sh` 以 `BSCC=bin/bshost` + `timeout 240` 跑完 **238 案全绿**（§298），
#   而恒红那四案逐案实测 `bshost --run` 用 114.1 / 115.2 / 115.7 / 114.9 秒。
#   ⇒ 115.7 × 2 = 231 秒 ⇒ 余量只剩 **3.8%**：那格若把 BS 侧再放慢，这里与 `run.sh:63` 会**一起**假红，
#   ★调一处必须调两处（`T-COMP-CODEGENSLOW` 修完之后两处一起**往下调**）。
CASE_TIMEOUT=${CASE_TIMEOUT:-240}
# FRONT_TIMEOUT：**默认 600**，管 `--check` / `--emit-c` / BS 侧驱动件那三段（★不与上面共用 240：
#   `--emit-c` 最长一份实测 2 分 13 秒 = 133 秒，钉在 240 上等于拿一个 open 的性能缺口去造新的假红）。
#   ★600 的覆盖面目前只有「今天切到的两片 + 构建那一步」，「整份语料都在 600 秒内」**还没有读数**
#   —— 它的证据形态就是账本 `T-TOOL-FULLRUN` 欠的那一次完整 `--full`。
FRONT_TIMEOUT=${FRONT_TIMEOUT:-600}

# ★D-13（2026-11-26）：`timeout` 只杀**直接子进程**。bshost --run 会 fork 出编译/运行
# 孙进程（`.temp/bscc_run_*.exe` 实测），直接子进程被杀后孙进程仍在循环编译 ⇒ 天花板
# 看起来有、实际拦不住，挂死案把整道门带走。这里给一个**进程组级**天花板：
# 用 setsid 起独立组，超时后对**整组**先 TERM 再 KILL，并把退出码归一成 timeout 的 124
# （各门都在按 124 解释「超时不是实现不一致」，口径不能分叉）。
# 没有 setsid 的平台（原生 Windows/MSYS）退回 plain timeout —— 宁可保留旧行为也不谎称
# 自己有组级护栏；调用方不需要改判据。
cross_pg_timeout() {
    local secs="$1"; shift
    if ! command -v setsid >/dev/null 2>&1; then
        timeout "$secs" "$@"
        return $?
    fi
    setsid "$@" &
    local pid=$!
    # ★竞态：setsid 刚 fork 出来时还没调用 setsid(2)，此刻读 pgid 仍是**本门自己的组**
    # —— 早期版本就是这样把 TERM 打进自己的组，而孙进程活得好好的。轮询直到
    # 组号真的换了（或进程已退出）才取，绝不拿本门自己的 pgid 去 kill。
    local pgid=""
    local self_pgid
    self_pgid=$(ps -o pgid= -p $$ 2>/dev/null | tr -d ' ')
    local tries=0
    while [ "$tries" -lt 50 ]; do
        pgid=$(ps -o pgid= -p "$pid" 2>/dev/null | tr -d ' ')
        # ★进程已经退出时 `ps` 回空：立刻收手，不要再等满 50 次（2026-12-14 实测：
        #   旧写法对一条瞬间结束的命令固定多花 1 秒，run.sh 三百多案就是几分钟）。
        [ -n "$pgid" ] || break
        [ -z "$self_pgid" ] || [ "$pgid" != "$self_pgid" ] && break
        sleep 0.02
        tries=$((tries + 1))
    done
    [ -n "$pgid" ] || pgid=$pid
    [ "$pgid" != "$self_pgid" ] || pgid=$pid
    # ★看门狗用 coproc 的 `read -t` 计时，而不是 `( sleep $secs; ... ) &`：
    #   后者在命令正常结束时得先收它的 sleep 再收子 shell，两者之间有竞态
    #   （先 kill 子 shell 时 sleep 会变孤儿，跑到 $secs 到期才退）。`read -t`
    #   是 bash 内建计时，不派生子进程；主命令一结束写一行让它自己退出。
    coproc CPG_WD {
        if read -t "$secs"; then
            exit 0            # 主命令先完成 —— 无需动手
        fi
        kill -TERM -- "-$pgid" 2>/dev/null
        # ★TERM 后的宽限 1→3 秒（D-34，2026-12-20）：被组的门（如 gatebite 的注入器）
        #   要靠信号处理里的 finally 把改过的文件写回并逐字节核对，1 秒不够它走完还原。
        sleep 3
        kill -KILL -- "-$pgid" 2>/dev/null
    }
    local watchdog=$CPG_WD_PID
    local wfd=${CPG_WD[1]}
    local rc=0
    wait "$pid"; rc=$?
    # ★正常退出也要收尸（2026-12-14 实测）：`redis_tls` 案正常 PASS 之后，同组一个
    #   `bshost` 孙进程被 PID 1 收养继续存活 —— 组级杀只在**超时**那条路上开枪。
    #   组里还有人就先 TERM 再 KILL；没人时 `kill -0` 一次即返回，不拖慢正常路径。
    if kill -0 -- "-$pgid" 2>/dev/null; then
        kill -TERM -- "-$pgid" 2>/dev/null
        local i=0
        while kill -0 -- "-$pgid" 2>/dev/null && [ "$i" -lt 10 ]; do sleep 0.1; i=$((i + 1)); done
        kill -KILL -- "-$pgid" 2>/dev/null
    fi
    printf '.\n' >&"$wfd" 2>/dev/null || true
    wait "$watchdog" 2>/dev/null
    exec {wfd}>&-
    # TERM/KILL 送进整组后组长拿到的就是 143/137；统一读作 124（与 plain timeout 同语义）
    if [ "$rc" -eq 143 ] || [ "$rc" -eq 137 ]; then
        return 124
    fi
    return "$rc"
}
