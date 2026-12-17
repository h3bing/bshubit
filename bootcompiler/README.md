# bootcompiler —— C 引导编译器（参考实现）

## 地位声明（D-03 短期消账，2026-11-19）

本目录的 C 编译器（`compiler.c`，2026-12-14 实测 7,558 行）与 `.bs` 自举编译器（`bshost`，
`L4-domain/compiler/*.bs`）共享语言规范（见 `lang_spec.md`）、**不共享实现**。
两者靠 `tests/` 的四道差分门耦合：`lexer_cross` / `parser_cross` /
`sema_cross` / `diag_bytesync`。

**本 C 侧自即日起冻结为「参考实现」：只修安全类缺陷（段错误、越界、泄漏、
崩溃），不再加功能、不再扩诊断、不再改代码生成策略。** 功能演进只发生在
`.bs` 自举侧；C 侧的任何非安全改动都会使差分门变红的成本落在自举侧，
违反「一份规范、一份实现」的收敛方向（DEBT.md D-03 长期目标：`.bs` 单实现
+ 极小 C 启动器）。

改动前自查：
1. 这是安全缺陷吗（崩/越界/泄漏/挂死）？不是 → 不改 C 侧。
2. 改了之后四道差分门还绿吗？`bash tests/all_gates.sh --gate=lexer_cross.sh` 等。
3. 自举定点（`tests/bshost_fixed_point.sh`）还绿吗？
