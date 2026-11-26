#!/bin/bash
# 两份诊断门禁**共用**的夹具单（bug.md §294）。拆出来是因为这两道判据不同族：
#   tests/diag_utf8.sh      —— 判「诊断文本自己是不是合法 UTF-8」（形状判据）
#   tests/diag_bytesync.sh  —— 判「同一份输入两侧 stderr 是否逐字节相同」（差分判据）
# 两道跑的是**同一批**夹具：夹具单只有一份，改一处两侧同时生效 —— 各写一份的写法
# 迟早会漂（与 `all_gates.sh` 的「清单 ↔ 数组」自检同一族）。
# ★夹具在临时目录里造，**不进仓库语料**（与 `tests/bshost_failmodes.sh` 同一口径：
#   不污染 `scan.sh` 基线，也不给形状判据添负夹具）。
diag_make_fixtures() {
    python3 - "$1" <<'PY' || return 1
import os, sys
W = sys.argv[1]
def w(name, body):
    if isinstance(body, str):
        body = body.encode('utf-8')
    open(os.path.join(W, name), 'wb').write(body)
# 多字节字符直接落在语句位置 ⇒ 每个字节一条 E0001
w('mb_badchar.bs', 'fn main() -> I32:\n    冷\n    return 0\n')
# 三字节里只有尾字节非法 ⇒ 前两个字节进标识符、第三个吐 badchar（混合形状）
w('mb_ident.bs', 'fn main() -> I32:\n    let 冷: I32 = 1\n    return 0\n')
# 非法转义序列的**参数**是多字节字节
w('mb_escape.bs', 'fn main() -> I32:\n    let s: Str = "a\\冷b"\n    return 0\n')
# 文件结尾截断在多字节序列中间
w('mb_partial.bs', b'fn main() -> I32:\n    \xe5\n    return 0\n')
# 行**中段**残缺序列（bug.md §328）：`ä¸` 后跟 ASCII —— backoff 只管截点，
# 行中残缺序列原样进上下文行 ⇒ 输出非法 UTF-8。与 mb_partial（行尾截断）不同因
w('mb_midrow.bs', b'fn main() -> I32:\n    let x: I32 = 3 \\xe4\\xb8 4\n    return 0\n')
# 尾字节孤立（continuation byte 单独出现）
w('mb_trail.bs', b'fn main() -> I32:\n    \x86\x00return 0\n')
# 上下文行截断：源码行 >500 字节，且第 500 字节正好落在一个三字节字符**中间**
# ⇒ 「引用源码片段按字节截断」这一族单独成立（与上面几条不同因）
w('mb_widectx.bs', b'fn main() -> I32:\n'
  + ('    let a: I32 = "' + 'A' * 480 + '冷' + '" + $\n    return 0\n').encode('utf-8'))
# 控制档：**纯 ASCII** 的同类单条错，钉住「修编码不许把消息本体改掉」
w('ascii_badchar.bs', 'fn main() -> I32:\n    let stage: I32 = 1\n    $\n    return 0\n')
# ★纯 ASCII 的一行**多条**词法错 + 语法错：立门那一版这一档**与编码无关也红**，
#   红在两侧的**交错顺序**（BS 预词法整文件、C 惰性逐 token）⇒ 它是「`diag_bytesync`
#   那半边不是 UTF-8 问题」的证人。§295 定下规范序之后它钉的是**回归**：顺序再漂一次，
#   这一档立刻红，而它不含任何多字节 ⇒ 不需要先怀疑编码
w('ascii_multierr.bs', 'fn main() -> I32:\n    $ $ $\n    return 0\n')
# ★常量表达式溢出的 [E1019] 诊断文本里带着**运算符**：C 侧是三元
#   `(bop==PLUS)?"+":(bop==MINUS)?"-":"*"`，只吐一个符号；BS 侧原写成并列
#   `when`+`else`（末尾 `else` 只跟最后一个 `when` 配对）⇒ 对 `+` 会吐 `+*`
#   （算式与改法括注各一处，bug.md §319）。它不含多字节 ⇒ 归 `diag_bytesync`
#   那一半（两侧文本分叉），放进共用夹具单两道同时看见它。
#   ★`*` 恰好走 `else` 才一直没红 —— 现成的 `const_i32_overflow` 用的是 `*`。
w('const_ovf_plus.bs', 'fn main() -> I32:\n    let x: I32 = 2147483647 + 1\n    return 0\n')
# ★Tab 缩进：C 侧 skip_spaces 当场发 [E0003]，BS 侧 lexcore 旧版静默吞掉
#   （`when peek() == 9: adv()`），于是同一份坏输入在 bscc 红、在 bshost 绿。
#   两档分别钉「单个 Tab 的行首位置」和「连续两个 Tab 各自一条诊断」。
w('tab_indent.bs', 'fn main() -> I32:\n\treturn 0\n')
w('tab_double.bs', 'fn main() -> I32:\n\t\treturn 0\n')
PY
}
