# L4-domain/compiler — 自举编译器支撑模块

以 .bs 复刻 `bootcompiler/compiler.c` 各编译阶段，独立成模块、可单独交叉验证。
基准契约全部来自 bscc 侧导出选项，两侧要求**逐字节一致**。

| 模块 | 职责 | 交叉契约 |
|---|---|---|
| `lexcore.bs` | 共享词法核心（无 main，供 lexer/parser 复用） | 内部库，被 `lexer.bs`/`parser.bs` import |
| `lexer.bs` | 词法层 + sizeof 文本预展开 | `bin/bscc f --emit-tokens -` ≡ `BSLEX_IN=f bscc lexer.bs --run`；门禁 `tests/lexer_cross.sh` |
| `parser.bs` | 递归下降语法层 → AST 导出 | `bin/bscc f --emit-ast -` ≡ `BSPARSE_IN=f bsparse`；门禁 `tests/parser_cross.sh` |
| `sema.bs` | import 合并 + 重排 + 语义检查（--check 契约） | `bin/bscc f --check --quiet` 的 stderr/stdout/rc ≡ `BSSEMA_IN=f BSSEMA_ROOT=repo bssema`；门禁 `tests/sema_cross.sh` |

## lexer.bs

- 输入：环境变量 `BSLEX_IN` 指向的 .bs 文件（仅词法，允许语法不完整）
- 输出：每行 `LABEL \t LINE \t LEXEME`；EOF 不落行；遇词法错误停止并 exit 1（已产出部分照常输出）
- 契约要点（与 C 词法器一一对应）：
  - 词法器前先做 `sizeof(基本类型)` 文本预展开（含标识符内部、字符串内部，规则同 `bscc_sizeof_preprocess`）
  - 复合赋值 `+= -= *= /= %= &= |= ^=` 退化为单 token `ASSIGN "="`；`..` `::` `'` `?` 为词法错误
  - 连续空行/整行 `#` 注释折叠为单个 NEWLINE（词素空，行号 = 下一内容行）；`\` 行续接不产生 token
  - 数字后缀 u/U/l/L 静默吞掉；字符串转义仅 `\n \t \r \\ \" \0`，词素为解码内容、截断至首个 NUL

## parser.bs

- 输入：环境变量 `BSPARSE_IN` 指向的 .bs 文件（仅词法+语法，不做 import 合并/语义）
- 输出：`ast_dump_node` 缩进树，逐字节同 `--emit-ast`；`rc = (语法错误)`，错误树照常打印
- 契约要点（与 C 语法器一一对应）：
  - 词法错误不中断（继续消费，镜像 C 惰性词法器恢复）；标识符词素截断至 127 为已知偏差
  - 块/缩进逻辑依赖 token.col，须与 C 端 `LS_TOKCOL` 采集时机严格一致（词法核已对齐）
  - 字面量在 primary 直接短路（不吃 DOT 后缀）；关键字可作 IDENT_EXPR；`as` 转型链失败即停不改左值
  - 语法夹具须 `--emit-ast rc=0`，故 `let` 全部带类型标注；`union`/`static_assert`/`sizeof`/`offset_of` 在导出树中标 `UNKNOWN`
- AST→hub_ir：`BSPARSE_IR=1` 时以 `ir_map` 逐节点建规范树（`kind/lex?/line/col/kids:SEQ`），
  输出 `ir_serialize` 字节流的 hex；同一输入两次序列化逐字节一致（门禁含此确定性检查）
- 阶段推进：`codegen.bs`（bscc1→bscc2 定点）将按此模式逐个落地

## sema.bs

- 输入：环境变量 `BSSEMA_IN` 指向的主文件 + `BSSEMA_ROOT` 指向仓库根（用于 runtime.bs 自动导入）
- 契约：完整复刻 bscc 的语义阶段管线 —— 词法+语法 → runtime.bs 自动导入（语法错误丢弃）→
  import 递归合并（resolve: 引用文件目录 → 主文件目录 → cwd → lib/，按解析全路径去重）→
  五遍稳定重排（view/extern/const → let → fn → main → 其余）→ `semantic_check`。
  两侧 stderr 错误列表与退出码逐字节一致（`[E0001..E1024]` 全族）
- 实现约束（.bs 无 var/标签，全部用平行数组）：
  - 节点=ND_* SoA 数组；符号表=SYM_* 平行数组 + SC_* 作用域栈；借用/移动/分析栈各自定容
  - 字符串池 `SM_SP` 为 16MB-4096 的 bump 池（arena 段头 8B，恰好 16MB 的请求放不下）
  - 共享静态缓冲纪律（SM_CANON/SM_PBUF/SM_HINT 等）：跨调用使用即重取 `sm_bstc`/`sm_bstc1`
  - 作用域 pop 必须回收槽位（`SC_N = SC_CUR`），对应 C 的 `free_scope_local`
- 已知对应简化：C `parse_borrow` 从不挂 AST_MUT 子节点 ⇒ 借用可变性判定用 `K_MUT_MARK=-1` 保持恒 false
- 门禁：`tests/sema_cross.sh`（全仓 .bs + tests/errors 负例，逐字节比对；
  tests/fixtures 为语法错误恢复用例，不在本门禁范围）
