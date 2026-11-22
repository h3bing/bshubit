# ---- `CROSS_SHARD=i/n` 的解析、校验与取片（bug.md §300）----
# ★为什么抽成一份：这段算术此前在**四道**门里各写一遍（`bshost_cross` / `codegen_cross`
#   / `compile_pipe_cross` / `sema_cross`），而四份已经**漂开**成两种行为：
#   ① 校验位置 —— `sema_cross` 在循环**前**验片号，另外三道在循环**内**验 ⇒
#      语料为空（或过滤器写错）时那三道**永远走不到**校验，打错的片号读起来
#      与「这一片刚好没活」一模一样（§77.2「存在但无效」）；
#   ② ★更坏的一份：那三道里有一句 `[ "$_n" -gt 0 ] 2>/dev/null || _n=1` ⇒
#      `n` 写成非数字会被**悄悄改成 1**，于是 `CROSS_SHARD=0/abc` 的实际含义变成
#      「**全跑**」—— 打错的开关被读成「没开开关」，方向正好相反。⇒ 本文件**不修**、只拒。
# ★调用方约定：先设 `SHARD_NAME`（判决前缀，与那道门的收尾行同名），再 source 本文件，
#   然后在每个循环里 `_idx=$((_idx + 1))` + `_shard_take || continue`。
#   ★每个循环**各自**从 1 数自己的件数 ⇒ 片与片之间按各自语料的顺序均分，互不影响。
_sh=${CROSS_SHARD:-}
SHARD_N=1
SHARD_I=0
if [ -n "$_sh" ]; then
    SHARD_N=${_sh##*/}
    SHARD_I=${_sh%%/*}
    { [ "$SHARD_N" -gt 0 ] 2>/dev/null && [ "$SHARD_I" -ge 0 ] 2>/dev/null && [ "$SHARD_I" -lt "$SHARD_N" ]; } || {
        echo "${SHARD_NAME}: CROSS_SHARD='$_sh' 非法（需 i/n，0 <= i < n，★n 必须是正整数，不再悄悄按 1 处理）" >&2
        echo "RESULT: FAIL"
        exit 1; }
fi
# _shard_take —— 未设 CROSS_SHARD 时恒真（全跑）；设了就用调用方自增的 `_idx`。
#   ★调用方每个循环**自己** `_idx=$((_idx + 1))` ⇒ 各循环按自己的语料均分，互不影响。
_shard_take() {
    [ -z "$_sh" ] || [ $(( (_idx - 1) % SHARD_N )) -eq "$SHARD_I" ]
}
