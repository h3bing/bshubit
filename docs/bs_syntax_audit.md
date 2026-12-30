# BS 语法特性使用审计（2026-12-29）

> 依据：`docs/audit_target.md` 的 **B 面**（三零 + 最简）与 `bootcompiler/lang_spec.md`。
> 口径：`tests/tools/bs_syntax_audit.py` 剥离 `#` 注释与 `"..."` 字符串后按 token 统计；
> 命令：`python3 tests/tools/bs_syntax_audit.py --top 8`。
> 范围：`git ls-files '*.bs'` = **1150** 只（生产 384 / 测试与其它 766）。

---

## 一、总表（生产 vs 测试）

### 1.1 20 个保留关键字

| 关键字 | 总 | 生产 | 测试 | 关键字 | 总 | 生产 | 测试 |
|---|---:|---:|---:|---|---:|---:|---:|
| `as` | 106079 | 51552 | 54527 | `let` | 68929 | 40530 | 28399 |
| `when` | 54314 | 38763 | 15551 | `return` | 38139 | 26349 | 11790 |
| `fn` | 15344 | 9350 | 5994 | `break` | 9230 | 6195 | 3035 |
| `loop` | 7785 | 5152 | 2633 | `const` | 6807 | 3812 | 2995 |
| `else` | 4404 | 3211 | 1193 | `null` | 3171 | 1807 | 1364 |
| `true` | 2550 | 1797 | 753 | `false` | 2396 | 1532 | 864 |
| `import` | 6526 | 2518 | 4008 | `view` | 433 | 355 | 78 |
| `sizeof` | 298 | 123 | 175 | `extern` | 260 | 37 | 223 |
| `continue` | 780 | 653 | 127 | `offset_of` | 9 | **0** | 9 |
| `static_assert` | 4 | **0** | 4 | `trap` | 4 | 2 | 2 |

### 1.2 基本类型（15 + Ptr32 遗留）

| 类型 | 总 | 生产 | 类型 | 总 | 生产 |
|---|---:|---:|---|---:|---:|
| `Ptr` | 95244 | 45376 | `I32` | 67558 | 38594 |
| `U64` | 13531 | 8279 | `F64` | 7329 | 7003 |
| `U32` | 5355 | 3042 | `I64` | 5197 | 3180 |
| `F32` | 2417 | 1322 | `U8` | 10449 | 5642 |
| `Bool` | 1546 | 806 | `Void` | 1914 | 1248 |
| `string` | 414 | 285 | `Args` | 2 | **0** |
| `Ptr32` | 2 | **0** | `I8/I16/U16` | 1477 | 902 |

### 1.3 语法特性

| 特性 | 总 | 生产 | 判断 |
|---|---:|---:|---|
| `view` | 433 | 355 | 唯一复合类型；正常 |
| typed `fn` 字段 | 157 | 135 | **主多态机制**；热点 `net_pipe.bs` 14 / `gui_widget.bs` 11 / `agent_host.bs` 10 |
| `union` 字段组 | 9 | 3 | 唯一合法重叠布局；生产 3 处（`hub_ir.bs` 2、`hub_value.bs` 1），均为 tagged-union |
| `countof` | 73 | 40 | 静态表行数；GUI/agent 表大量使用，符合规范 §7.7 |
| `extern` | 260 | 37 | 运行时声明（`runtime.bs`）与 C 边界 |
| `import` | 6526 | 2518 | 模块合并；无 `import ... as` |
| `as` | 106079 | 51552 | 唯一转换机制；**无隐式转换** |
| `->` 返回 | 13403 | 8511 | 返回类型 |
| 单 `&`（位与） | 1644 | 1089 | 位与；**一元取址 `&` 已被 E1029 拒绝** |
| `&&` | 6831 | 3990 | 逻辑与 |
| `static_assert` | 3 | **0** | 编译期断言：**生产零使用**，只在测试/夹具 |
| `offset_of` | 8 | **0** | 编译期偏移：**生产零使用**，只在测试 |
| `Args` 变参 | 2 | **0** | 变参机制：**生产零使用**，只在测试 |

### 1.4 迁移期 / 禁用项

| 项 | 总 | 生产 | 处置 |
|---|---:|---:|---|
| `mut` | 1 | **0** | 仅 `tests/errors/lit_lvalue.bs`（测 `let mut` 别名 + E1010）；计划 v0.2.0 移除 |
| `if` | 1 | **0** | 仅 `tests/data/parser_diag/if_keyword.bs`（负例，期待 E0016） |
| `while` / `for` / `enum` | 0 | **0** | 无 |
| `match` | 0 | **0** | 原 `gui_icon.bs` 参数与 `crypto_host.bs` 函数已改名（见 §三） |
| `Ptr32` | 2 | **0** | 仅测试；只作存储/ABI 兼容，无直调 |
| 一元 `&` | — | **0** | 编译器 E1029 拒绝；生产无 |

---

## 二、结论（对照审查标准）

| 审查标准 | 结论 | 证据 |
|---|---|---|
| **关键字固定 20 个** | ✅ 达标 | `syntax_surface.sh` 三方对表 20/20/20；全树无新关键字 |
| **无 `if/while/for/enum/match`** | ✅ 达标 | 代码使用 0；`if` 仅在负例夹具 |
| **无隐式转换** | ✅ 达标 | `as` 106k 次；规范 §3.5 转换矩阵；无隐式转换代码 |
| **迁移别名收敛** | ✅ 达标（生产） | `mut` 生产 0；仅 1 个负例夹具 |
| **`Ptr32` 不是调用路径** | ✅ 达标 | 生产 0；测试 2 处（类型处理）；无直调 |
| **`union` 只用于 tagged-union** | ✅ 达标 | 生产 3 处：`hub_ir.bs` / `hub_value.bs`，均带判别字段 |
| **typed fn 是主多态机制** | ✅ 达标 | 157 处（135 生产），无 class/interface/trait/closure |
| **`static_assert`/`offset_of`/`Args` 生产零使用** | ⚠️ 记录 | 不是缺陷（它们是可选工具），但说明"语言提供了、库里没用"；建议在规范里标注"生产未用"或补正例 |

---

## 三、本轮修掉的语法使用问题

1. **`gui_icon.bs` 的 `match` 形参** → `matcher`。`match` 已从关键字移除，作标识符合法，但与旧 `match` 构造同名，读起来像"模式匹配"；生产代码里应避免。
2. **`crypto_host.bs` 的 `fn match()`** → `fn host_match()`。同上，测试函数名避开旧关键字。
3. **`gui_render_theme.bs` 的 `let mut` 变量** → `let mt`。`mut` 是迁移别名，用作变量名会让人误以为在用别名。
4. **`inject_net_pipe_plan.bs` 的 `//` 注释** → `#`。BS 只认 `#`；该文件此前整份用 `//`，`bin/bshost --check` 会报 `E0001 意外的字符`。转成 `#` 后 `--check` 干净（rc=0）。它此前没有任何引用，属于"BS 迁移但从未编译"的死件。

**验证**：
```
bash tests/run.sh gui_render_theme   PASS=1
bash tests/run.sh gui_icon           PASS=1
bash tests/run.sh crypto_host        PASS=1
bin/bshost tests/tools/inject_net_pipe_plan.bs --check --quiet   rc=0
```

---

## 四、建议（不新增语法，只加判据）

1. **把 `match`/`mut` 纳入标识符审计**：`syntax_surface.sh` 的 `mut_scan.py` 已管生产 `mut`；建议扩一条"生产源不得用 `match`/`mut`/`if`/`while`/`for`/`enum` 作标识符"的提示（`match`/`mut` 是软禁忌，不是编译错误）。
2. **加一道 `//` 注释门禁**：BS 只认 `#`；`inject_net_pipe_plan.bs` 这类"用 `//` 的 .bs"应被 `scan.sh` 或独立门禁拦住（当前靠人发现）。
3. **`static_assert`/`offset_of`/`Args` 补一个正例**：语言提供了但生产零使用；在 `tests/spec/cases/` 里各留一个正例，避免"功能存在但没人验证"。
4. **`Ptr32` 与 `mut` 一起 v0.2.0 移除**：两者都是迁移期遗留；`syntax_surface.sh` 已管 `mut`，建议把 `Ptr32` 的"仅存储/ABI"也做成判据。
5. **不新增语法**：本轮审计未发现任何需要新关键字/新产生式的场景；三支柱/工具/评分/技能全部建立在既有 20 关键字 + view + typed fn + when/loop 上。

---

## 五、复算

```bash
python3 tests/tools/bs_syntax_audit.py --top 8
bash tests/syntax_surface.sh
python3 tests/tools/mut_scan.py
grep -rn '\bmatch\b\|\bmut\b' --include='*.bs' L1-base L2-structure L3-interaction L4-domain L5-pipe L6-app
```

> 本文件是 `docs/audit_target.md` B 面的展开；B 面当前 **8/8**。§18 错误码表的 4 个登记位/历史码（E0007/E1004/E1013/E1027）已移到 `lang_spec.md` §18.3，不再混在活动表里。
