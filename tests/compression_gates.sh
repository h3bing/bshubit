#!/usr/bin/env bash
# ================================================================
# 压缩族门禁：逐道跑压缩金标案，并把「到底跑了几道」也当判据。
#
# 起因（2026-10-30，bug.md §277）：这一轮修压缩模块时翻出来一条 ——
# **压缩的五道案此前不在任何「一键」路径上**。它们只活在 `tests/run.sh`
# 那套半小时的全量回归里，而 `tests/all_gates.sh` **刻意不接 run.sh**
# （理由写在它头部：把半小时塞进「一键」等于没人跑）。
# 于是「改了 `hub_deflate.bs` 之后随手按一下」的实际覆盖面是**零**。
#
# 为什么不干脆让 all_gates 调 run.sh：实测这五道合计 **2 分 07 秒**
# （2026-10-30 本机，逐道：deflate 1s / gzip 1s / zip 2s /
#  lz4_bzip2 1s / **bzip2 122~124s** —— 慢全在 bzip2 编码闭环那一道，
#  而 `CASE_TIMEOUT` 是 240s，它已经吃掉一半预算，换机器要留意）。
# 两分钟换「压缩有人看着」是划得来的，半小时不是。
#
# ★为什么这里要**自己数**，而不是「run.sh 回 0 就算绿」——两个实测的静默通过：
#   ① `bash tests/run.sh bz2cloop`（案在、金标不在）回 **rc=0** 且印
#     `PASS=0 FAIL=0` + 「欠金标 1」。拿 rc 判绿 ⇒ **一道也没验、读数全绿**。
#     这正是 §207 那一族（量具的静默通过比量具的报错更危险）。
#     ★前向指针（同日 §279/§280）：那个案子已退役，「欠金标」实测回到 **0** ——
#     但**这条失效模式本身没被修**，它是 `run.sh` 的形状（缺金标 ⇒ `continue` ⇒ rc 0），
#     不是那个案子的属性。别把「靶子没了」读成「这条不成立了」。
#   ② `run.sh` 的 filter 是**子串**：`zip_roundtrip` 同时命中 `gzip_roundtrip`，
#     `bzip2_roundtrip` 同时命中 `lz4_bzip2_roundtrip` ⇒ 想跑一道实际跑两道，
#     红的是邻居也算在这道头上。所以本闸走 `=精确名`（run.sh 本轮为此加的一格，
#     用法见其头部），并**要求每道恰好 PASS=1**。
#   ③ 名单里的案若被改名/删掉，`tests/cases/$c.bs` 不存在 ⇒ 这里直接红，
#     而不是「集合悄悄从 5 缩到 4 照样绿」。
#
# ★~~本闸**不管**的：`tests/cases/bz2cloop.bs`~~ **已收（2026-10-30，T-CMP-BZ2CLOOP / §280）**：
#   该案没有金标、且读的是另一道案写在 `/tmp/bs_bz2_enc_gate/*.my.bz2` 的产物
#   （跨案状态，单独跑它判据根本不成立），闭环判据又被 `bzip2_roundtrip` 以**更强**的
#   形式全覆盖（六个夹具、`diff != 0 ⇒ 红`；该案只有三个夹具且**把 diff 印出来却不判**）。
#   ⇒ 走缺口条给的②「删案」：因为该文件**从未进过 git**（`git ls-files` 无、非 ignore），
#   `rm` 就等于唯一副本在我自己的 /tmp 里，所以**挪**到 `tests/data/bz2cloop.bs.retired`
#   （不在 `run.sh` 的扫描目录里，字节仍在、可原地挪回）。实测「欠金标」由 **1 → 0**。
#   ★外部写手那一判据（解 python 产出的 `.bz2`）本来就不在它身上，在
#   `lz4_bzip2_roundtrip`：`tests/data/bzip2/{text,rand,rep,tiny,empty,bin,two}.bz2` 七档。
#
# 用法： bash tests/compression_gates.sh                  # 五道，约 2 分 07 秒
#        bash tests/compression_gates.sh --selftest       # 只戳快案，约 4 秒
#          ★`--selftest` 把上面三条「静默通过」各戳一次（假案名 / 金标缺失 /
#          金标被改坏一个字节），**每条都要求本闸变红**，第四条要求一切照旧时**绿**
#          （排除「永远红」的自检）。全程只动 `tests/expected/` 与名单，
#          **不动任何实现**，结束后 `cmp` 确认金标逐字节回到原样。
#          没有这一步，本闸可以「永远绿」而没人发现（同 §207 那道自检自己的坑）。
# @related: bug.md §277, tests/all_gates.sh, tests/run.sh,
#           L1-base/hub_deflate.bs, L1-base/hub_deflate_enc.bs, L1-base/hub_lz4.bs,
#           L4-domain/compression/hub_{gzip,zip,bzip2}.bs
# ================================================================
set -u
cd "$(dirname "$0")/.." || exit 1

ALL_CASES=(
  "deflate_roundtrip:裸 deflate + zlib 容器**双向**（多块/码长表越界证人/编码侧 F 段/注入）"
  "gzip_roundtrip:gzip 容器（多成员、CRC、损坏必报错）"
  "zip_roundtrip:ZIP 容器（encode→parse 闭环 + 外部裁判 zipfile）"
  "lz4_bzip2_roundtrip:LZ4 帧 + 裸块 255 扩展链逐字节判界（F 段）+ bzip2 容器（多帧/多流/头校验）"
  "bzip2_roundtrip:bzip2 编解码闭环（★最慢一道，约 122~124s）"
)

# ★`CMP_CASES` **只给 `--selftest` 用**：把名单缩到快案，自检代价从 2 分降到 1 秒，
#   于是「验本闸有没有牙」这件事本身不会被「太慢所以不跑」废掉（§154 那一族）。
#   名单里查不到的名字会**照样进闸**（标签写「假案」）—— 那正是自检第 ③ 条要的：
#   一个不存在于 `tests/cases/` 的名字必须让本闸红，而不是被静默忽略。
CASES=()
if [ -n "${CMP_CASES:-}" ]; then
  for want in $CMP_CASES; do
    hit=""
    for e in "${ALL_CASES[@]}"; do
      if [ "${e%%:*}" = "$want" ]; then hit="$e"; break; fi
    done
    CASES+=("${hit:=$want:自检注入的假案}")
  done
else
  CASES=("${ALL_CASES[@]}")
fi

selftest() {
  GOLD="tests/expected/deflate_roundtrip.out"
  BAK=$(mktemp) || exit 1
  cat "$GOLD" > "$BAK"
  # 被打断也要还原：从「弄坏金标」到「还原」这段里任何一条路径（Ctrl-C、
  # 子进程被杀）都不能把坏金标留在仓里 —— 那会让**别人**下一次跑门禁红得莫名其妙。
  trap 'cp -f "$BAK" "$GOLD" 2>/dev/null; mv -f "$GOLD.selftest_bak" "$GOLD" 2>/dev/null; rm -f "$BAK"; exit 130' INT TERM
  GLOG=$(mktemp)
  # 三种「静默通过」各戳一次：③ 案不在、① 金标不在、② PASS 不等于 1。
  # 每条都要求**红**；绿了就是本闸没牙。
  echo "=== 自检（三条判据各自验红，均只动 tests/expected 与名单，不动实现）==="
  n=0
  probe() { # $1=描述 $2=CMP_CASES $3=期望红(1)/绿(0)
    echo "  · $1"
    CMP_CASES="$2" bash "$0" > "$GLOG" 2>&1
    rc=$?
    if { [ "$3" -eq 1 ] && [ "$rc" -ne 0 ]; } || { [ "$3" -eq 0 ] && [ "$rc" -eq 0 ]; }; then
      echo "    符合预期（rc=$rc）"
    else
      echo "    ★不符合预期（rc=$rc，期望 $([ "$3" = 1 ] && echo '非 0' || echo 0)）—— 本闸在这一条上没牙"
      n=$((n + 1))
    fi
  }
  probe "案文件不存在 → 应红" "no_such_gate_case" 1
  mv "$GOLD" "$GOLD.selftest_bak"
  probe "金标缺失 → 应红" "deflate_roundtrip" 1
  mv "$GOLD.selftest_bak" "$GOLD"
  printf 'X\n' >> "$GOLD"        # 只动金标尾部一个字节：字节比较必须红
  probe "金标被改坏一个字节 → 应红" "deflate_roundtrip" 1
  cp -f "$BAK" "$GOLD"
  trap - INT TERM
  if cmp -s "$GOLD" "$BAK"; then r=ok; else r=FAIL; fi
  rm -f "$BAK"
  echo "  · 还原后与备份 cmp：$r"
  [ "$r" = ok ] || n=$((n + 1))
  probe "一切照旧 → 应绿（排除『永远红』的自检）" "deflate_roundtrip" 0
  echo "=============================="
  if [ "$n" -eq 0 ]; then
    echo "RESULT: PASS （自检：四条都符合预期，坏金标/坏名单确实让本闸变红且已还原）"
    exit 0
  fi
  echo "!! 自检有 $n 条不符合预期 —— 本闸存在静默通过"
  echo "RESULT: FAIL"
  exit 1
}
[ "${1:-}" = "--selftest" ] && selftest

echo "=== 压缩族门禁：${#CASES[@]} 道 ==="
echo
bad=0
for entry in "${CASES[@]}"; do
  c="${entry%%:*}"
  label="${entry#*:}"
  # ③ 案本身必须在
  if [ ! -f "tests/cases/$c.bs" ]; then
    printf '%-26s FAIL  案文件不存在（tests/cases/%s.bs 被改名或删了？）\n' "$c" "$c"
    bad=$((bad + 1)); continue
  fi
  # ① 金标必须在 —— 缺金标时 run.sh 回 rc=0 且 PASS=0，**不会替我们红**
  if [ ! -f "tests/expected/$c.out" ]; then
    printf '%-26s FAIL  欠金标（tests/expected/%s.out）\n' "$c" "$c"
    bad=$((bad + 1)); continue
  fi
  st=$(date +%s)
  out=$(bash tests/run.sh "=$c" 2>&1)
  rcall=$?
  p=$(printf '%s\n' "$out" | sed -n 's/^PASS=\([0-9]*\) FAIL=.*/\1/p')
  f=$(printf '%s\n' "$out" | sed -n 's/^PASS=[0-9]* FAIL=\([0-9]*\).*/\1/p')
  el=$(( $(date +%s) - st ))
  if [ "$rcall" -ne 0 ]; then
    printf '%-26s FAIL  run.sh 退出码 %s（%ss）\n' "$c" "$rcall" "$el"; bad=$((bad + 1))
  elif [ "$p" != "1" ] || [ "$f" != "0" ]; then
    # ② PASS 必须**恰好 1**：0 = 没跑到，2 = 匹配到邻居，f!=0 = 判据红
    printf '%-26s FAIL  PASS=%s FAIL=%s（期望 PASS=1 FAIL=0，%ss）\n' "$c" "$p" "$f" "$el"
    printf '%s\n' "$out" | grep '^FAIL ' | sed 's/^/    /'
    bad=$((bad + 1))
  else
    printf '%-26s PASS  %s（%ss）\n' "$c" "$label" "$el"
  fi
done

echo
echo "=============================="
# ★这里**没有**「实际统计到的道数 == 名单长度」那一条：写过，且是**恒真**的 ——
#   每条分支都给计数器 +1，等式永远成立，看着像判据其实什么都没判（§277 缺陷⑧
#   「恒真/恒假的判据比没有判据更坏」在本闸自己的复发）。名单完整性由上面
#   「案文件不存在」那一格钉：它在循环**之内**，缺案照样进计数并报红。
if [ "$bad" -eq 0 ]; then
  echo "压缩族 ${#CASES[@]} 道全绿"
  echo "RESULT: PASS"
  exit 0
fi
echo "压缩族 ${bad} / ${#CASES[@]} 道红 —— 详见上方逐道读数"
echo "RESULT: FAIL"
exit 1
