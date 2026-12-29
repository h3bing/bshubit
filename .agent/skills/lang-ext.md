allowed_tools: read,write,edit,compile,run,bash,api_lookup,api_detail
# 语言特性扩展规范（BS）

## 默认答案：不加
- L0 冻结在 **20 个关键字**：`as break const continue else extern false fn import let loop null return static_assert sizeof offset_of trap true when view`；`union` 是唯一**上下文**关键字（不占名额，只在 view 体内识别）。
- 规范 §1.1 / 附录 G 明列「不引入」：enum / 泛型 / `for` / `while` / 异常 / 闭包 / 运算符重载 / 数组切片语法 / `match` / `mut`。
- 任何新能力先问：能否用既有 20 关键字 + `view` + typed `fn` 字段 + `when/loop` + `as` + `import` 表达？能 → 写 `.bs` 库，**不动语言**。

## 如果确实必须加（很罕见）
1. **先写设计说明**（一段即可）：
   - 哪个既有能力不够？给出**最小失败例子**（编译错误或不可表达）。
   - 为什么 `Ptr` + 库函数不行？
   - 最小语法是什么？能否只加库函数？
2. **两侧同改**：`bootcompiler/compiler.c`（词法/语法/语义/代码生成）+ `L4-domain/compiler/{lexcore,parsercore,parser,sema,codegen}.bs`。差分门必须逐字节一致。
3. **规范同步**：`bootcompiler/lang_spec.md` 的关键字表 / 附录 A / EBNF / §18 错误码；`tests/data/syntax_keywords.txt` 基线。
4. **判据先行**：在 `tests/spec/cases/` 加案，期望**手写自规范**（不许抄运行结果）；`tests/spec/MANIFEST.md` 登记条款。
5. **跑全套**：`lexer_cross` / `parser_cross` / `sema_cross` / `diag_bytesync` / `spec.sh` / `syntax_surface.sh` / `bshost_fixed_point.sh`。
6. **兼容性**：错误码一经分配不得改/复用；`mut` 别名计划 v0.2.0 移除；`Ptr32` 不是调用路径；`&` 已废止。

## 禁止
- 为「方便」加 `if` / `while` / `for` / `enum` / `match`。
- 新增关键字不改基线、不改规范（`syntax_surface.sh` 会红）。
- 用新语法绕过 `Ptr` + `as` 的显式性。
- 改 `bootcompiler/**` 的非安全代码（C 引导器冻结，见 `bootcompiler/README.md`）。

## 迁移期遗留（不要扩大）
- `mut` / `let mut` / 参数后缀 `mut`：无操作别名，计划 **v0.2.0 移除**；生产源已由 `syntax_surface.sh` 钉住零使用。
- `Ptr32`：只作**存量存储 / ABI 兼容类型**，**不是调用路径**（§20.4）。
- `&`：已废止，唯一取址拼法 `p as Ptr`。

## 验证
- `bash tests/syntax_surface.sh`（关键字面 + `mut` 别名 + 规范计数）。
- `bash tests/spec.sh`（规范一致性）。
- `bash tests/lexer_cross.sh` / `bash tests/parser_cross.sh` / `bash tests/sema_cross.sh` / `bash tests/diag_bytesync.sh`（差分）。
- `bash tests/bshost_fixed_point.sh`（自举定点）。
