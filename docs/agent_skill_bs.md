# Agent 技能：写 BS（ByteStream）代码

> 面向在本仓写代码的模型。目标：**一次编译通过**，少一轮「猜 API → 编译失败 → 重试」。
> 完整规范在 `bootcompiler/lang_spec.md`（2,100+ 行）；本页只收高频、易错、可验证的部分。

## 0. 一分钟工作流

1. **查 API，别凭记忆猜**：用 agent 的 `api_lookup`（名字或中文关键词）→ `api_detail` 拿签名；
   离线时直接 `grep -rn 'fn hub_xxx' L1-base L2-structure L4-domain core.bs`。
2. 写文件（`.bs`）。
3. **只查语法/语义**：`bin/bshost path/to.bs --check`
4. **真跑**：`bin/bshost path/to.bs --run`（JIT）或 `bin/bshost path/to.bs -o /tmp/x && /tmp/x`（原生）。
5. 有门禁的域跑单案：`bash tests/run.sh <case名>`；脚本类门禁：
   `bash tests/all_gates.sh --gate=<门脚本名>.sh`。

## 1. 语言硬约束（记住这几条就不会写错一半）

- **20 个关键字**（不可作标识符）：
  `as break const continue else extern false fn import let loop null return static_assert sizeof offset_of trap true when view`
- **没有** `if` / `while` / `for` / `enum` / `match` / `mut`：
  - 条件：`when cond:` … `else:` … `else when cond2:`
  - 循环：`loop:` + `when cond: break`（**写 `while` 会报 `E0016`**，改法就是这句）
- **15 种基本类型**：`U8 I8 U16 I16 U32 I32 U64 I64 F32 F64 Bool Ptr string Args Void`。
  复合类型只有 `view`（字段必须写显式偏移 `@ N`）。
- `let` 声明的变量**可变**；`const` 不可变。没有 `mut`。
- 语句**不以分号结尾**；分号只用于一行里分隔多条语句。
- 字符串转义只认 `\n \t \r \\ \" \0`；**不认** `\xHH` / `\uXXXX`。
- 没有数组类型：用 `Ptr` + `hub_ptr_add` / `hub_ptr_read_*`，或 `HubSlice` 这类 view。
- 函数返回类型可省略（`fn f(x: I32):`），`main` 用 `fn main() -> I32:`。

## 2. 类型转换（`as`）

- 整数间互转、整数 ↔ 浮点：`x as F64`、`n as I32`。
- `string` → `Ptr`：`s as Ptr`（文本借用）。
- view 变量 → `Ptr`：`v as Ptr`（`&v` 已废止，语义不同）。
- 空指针写 `0 as Ptr` 或 `null`。
- 指针**不参与算术**：`ptr_add(p, i)` / `hub_ptr_add(p, n)`，不是 `p + 1`。

## 3. 常用运行时（自动加载，无需 import）

以下都在本仓用真名出现过（签名以源码为准，写前 `grep` 一眼）：

| 用途 | 函数 |
|---|---|
| 输出 | `hub_print(s)` · `hub_println(s)` · `hub_print_int(i)` · `hub_print_char(c)` · `hub_print_byte(b)` · `hub_print_newline()` |
| 格式化 | `hub_format("%d" as Ptr, x) as Ptr`（格式串要 `as Ptr`，返回值也是 `Ptr`） |
| 字符串 | `hub_strlen(s)` · `hub_str_eq(a, b)` |
| 内存 | `ptr_calloc(count, size)` · `ptr_free(p)` · `ptr_add(p, n)` |
| 文件 | `hub_fopen(path, "rb" as Ptr)` · `hub_fread` · `hub_fwrite` · `hub_fclose(f)` · `hub_file_size(path)` |
| 目录 | `hub_mkdir(path, 493)` · `hub_unlink(path)` |

需要扩展库时才 `import`，例如 `import "core.bs"`、`import "L2-structure/hub_slice.bs"`。

## 4. 本仓特有的坑（每条都真咬过人）

- **不许跨行续行**：一行一个完整语句，长表达式拆成中间变量。门禁 `no_line_continuation.sh`。
- **顶层函数不许重名**：同闭包内两个同名 `fn`，先 import 的那份赢且**完全静默**。门禁 `name_uniq.sh`。
- **标识符 ≤ 127 字节**：C 引导器会静默截断超长名字，两个名字塌成一个符号。门禁 `bscc_ident.sh`。
- **`plans/` 不在扫描白名单**：写在里面的 `.bs` 不会因为改坏了而变红（除非它被单独接进门禁，如 `gap_todo`）。
- **金标是自指的**：`tests/expected/*.out` 错了，回归只会一直维护同一个错；改行为要能说出「为什么新金标是对的」。
- **Windows 有独立金标**：`tests/expected/*.windows.out`；在 Linux 上不能替 Windows 的行为打包票。
- **C 引导器是根信任，BS 编译器是被测对象**：改 `bootcompiler/` 与改 `L4-domain/compiler/` 的验证方式不同（前者靠 ASan/健壮性，后者靠 `*_cross` 门禁）。

## 5. 门禁地图（按「改了什么」选）

| 改动 | 先跑 |
|---|---|
| 任意 `.bs` | `tests/scan.sh`（静态扫描）+ `bin/bshost <file> --check` |
| 编译器前端 | `lexer_cross.sh` / `parser_cross.sh` / `sema_cross.sh` |
| 代码生成 / 管道 | `all_gates.sh --full`（小时级，先分片 `CROSS_SHARD`） |
| 随机组合回归 | `tests/diff_fuzz.sh [N]`（bscc vs bshost + JIT vs 原生） |
| 运行时 / extern | `runtime_sync.sh` / `runtime_unused_gate.sh` / `heapguard_gate.sh` |
| 金标 | `bash tests/run.sh <case>`，再 `utf8_out.sh` |
| 文档 / 账本 | `xref_ledger.sh` / `doc_index_sync.sh` |

## 6. 提交前清单

- [ ] `bin/bshost <改动的每个文件> --check` 全过
- [ ] 受影响单案 `tests/run.sh` 绿
- [ ] 新增/改动行为有金标或门禁在看（没有门禁的改动 = 休眠证人）
- [ ] 新门禁自己带**灵敏度**（改坏必须红，还原必须绿）
- [ ] 文档里的数字带日期和取数命令，不写行号

## 相关技能

审计 / 扩展 / 进化类过程规范见 `.agent/skills/`（索引 [`docs/agent_skills.md`](agent_skills.md)）：

- `audit`：六条不变式 + 证据格式 + 红线
- `runtime-ext`：BS vs C 的判据与新增 extern 流程
- `cross-platform`：BS 侧一致、平台差异进 C `#ifdef`、统一名字
- `closed-system`：数据不出项目目录、env 不做状态、配置用 JSON
- `lang-ext`：新增语法特性的默认答案与流程
- `hub-mount`：六层挂载点、通用化、不用裸指针
- `module-style`：头注、一行一条、命名、确定性
- `evolve`：复现 → 定位 → 最小改 → 复验 → 记账
