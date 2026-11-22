# tests/lib/cross_timeouts.sh —— 全语料差分那三道门**共用**的两个天花板。
# 被 `codegen_cross.sh` / `bshost_cross.sh` / `compile_pipe_cross.sh` source。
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
