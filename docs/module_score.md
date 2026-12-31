# 模块评分体系（`@score`）

> 目的：给每个 `.bs` 模块一个**可复算**的四维评分，写进头部注释，供 agent 在审计 / 修复 / 扩展 / 进化时判断：
> - **S/A**：可信任，非必要不动；
> - **B**：可用，碰它时才补短板；
> - **C**：优先修复 / 补测 / 补基准；
> - **D**：实验或死代码，不要依赖；
> - **未评分**：未知，**不能默认信任**（按 C 处理）。

---

## 一、四维（每维 0–4）

| 维 | 含义 | 0 | 1 | 2 | 3 | 4 |
|---|---|---|---|---|---|---|
| **doc** | 文档格式与命名 | 无头注 / <4 字段 | 4–5 字段 | 6–7 字段或有陈旧断言 | 8 字段齐全，个别 `@usage` 偏薄 | 8 字段齐全、`@layer`/`@category` 正确、命名合规范、无陈旧断言 |
| **fn** | 功能完备程度 | 未实现 / 死模块 | 只有骨架 | 部分实现，有 `_unimplemented` / TODO / stub | 核心实现，边界在文档里明说未做 | 文档承诺的全部实现，无 TODO/stub，且有正例 |
| **perf** | 性能基准 | 已知 O(N³)/热点 | 无复杂度说明或有已知慢路径 | 有 `@complexity`，无测量 | 有实测记录（一次性或 bench），无上限 | 有 benchmark 门禁 + 记录数 + 上限，无已知热点 |
| **test** | 测试覆盖度 | 零覆盖 | 只有 `--check` / `scan.sh` | 只被别的案间接 import | 有专属案/门禁，含部分负例 | 专属案 + 负例/注入 +（适用时）外部裁判 |

**doc 的 8 个字段**：`@title` `@layer` `@category` `@description` `@related` `@ai_keywords` `@usage` `@complexity`。

**证据口径**（门禁可复算）：
- **doc**：头注字段数、`@layer`/`@category` 是否合法。
- **test**：`tests/cases/*.bs` 与 `tests/*.sh` 里是否出现该模块路径；`test>=3` 必须有专属引用，`test>=4` 还要有负例/注入/外部裁判的痕迹（`neg`/`reject`/`inject`/`ref` 关键字）。
- **perf**：`perf>=3` 必须能在 `tests/*bench*` / `tests/sdf_bench.sh` / `tests/ml_serve_live.sh` 等基准脚本里找到该模块；`perf>=4` 还要有上限（`ceiling`/`timeout`/上限字样）。
- **fn**：`fn>=3` 不许出现 `TODO`/`未实现`/`stub`（头注里声明的边界除外）；`fn>=4` 还要有正例（被 `test` 引用）。

> `fn` 是四维里唯一**不能完全自动**的：门禁只做"不许虚高"的反向校验（声明 4 但文件里有 TODO 就红），不做"必须 4"的正向要求。

---

## 二、合成分与信任档

```
avg   = (doc + fn + perf + test) / 4          # 保留两位小数
grade = S (avg >= 3.75) | A (>= 3.0) | B (>= 2.0) | C (>= 1.0) | D (< 1.0)
trust = S/A → yes（可信任，非必要不动）
        B   → touch（可用，碰它时才补短板）
        C   → fix（优先修复/补测）
        D   → experimental（实验/死代码，勿依赖）
```

**为什么用平均而不是总分**：四维量的是不同东西，相加会让"文档好"掩盖"没测试"。平均 + 分档，让任何一维塌到 0 都拉得动等级（例如 doc=4 fn=4 perf=4 test=0 → avg=3.0，仍是 A，但 `test=0` 会在门禁里单独点名）。

---

## 三、头部格式（机器可读）

在文件头 `@complexity` 之后加一行：

```
# @score: doc=4 fn=4 perf=2 test=4 avg=3.50 grade=A trust=yes
```

字段固定顺序 `doc fn perf test`，`avg` 两位小数，`grade` ∈ `S/A/B/C/D`，`trust` ∈ `yes/touch/fix/experimental`。
可选的**证据尾巴**写在行末括号里（人读，门禁不解析）：

```
# @score: doc=4 fn=3 perf=1 test=4 avg=3.00 grade=A trust=yes  # 证据：tests/cases/hub_text.bs；perf 未测
```

**395 个 hub 模块都已写这一行**（2026-12-30 批量初始化：`doc/fn/test` 用 `module_score.py` 的复算值，`perf` 按 `@complexity`/基准脚本复算；同日新增 GIS/MCP 五只后 382→387；再加 binmcp 后 389、sfx 三只后 392、docmcp 两只后 394、cad 解析器后 395）。`--check` 以 **100% 覆盖**为基线；新增模块必须在首次提交前补 `@score`，否则门禁红。

---

## 四、评分纪律（给 agent）

1. **先证据后分数**：每一维都要能指到一条命令/文件/读数；指不出来就写低分，不写"应该"。
2. **改行为就重评**：修完一个模块、补完测试或基准，重跑 `module_score.py --module <path>`，更新 `@score`。
3. **高分不等于免检**：`trust=yes` 只表示"没有已知短板"，不表示"可以跳过回归"；改了它仍要跑相邻域。
4. **不要为了分数改分**：把 `test` 从 2 抬到 4 的唯一方式是**真的补上专属案 + 负例**，不是改数字。
5. **未评分即门禁红**：新增模块在第一次提交前补 `@score`；`--check` 的覆盖基线是 0 个未评分。初始分是机器复算值，不代表质量结论；改行为后必须重评。

---

## 五、工具与门禁

```bash
# 全树评分表（声明值 + 证据复算 + 分布）
python3 tests/tools/module_score.py --report

# 单模块复算（改完代码/测试后重评）
python3 tests/tools/module_score.py --module L1-base/hub_text.bs

# 给未评分模块批量落复算值（新模块首次初始化用）
python3 tests/tools/module_score.py --init

# 按复算值重写非试点评分（改评分口径/补测试后重评用）
python3 tests/tools/module_score.py --refresh

# 模块级性能基线（5 个热点；机器相关，非 all_gates）
bash tests/hot_bench.sh

# 门禁：格式/范围/证据一致性 + 100% 覆盖
bash tests/module_score_gate.sh
```

- `tests/module_score_gate.sh` 已进 `tests/all_gates.sh`。
- 试点名单：`tests/data/module_score_pilot.txt`（全量覆盖的子集，保留作回归样本）。
- 覆盖基线：`--check` 要求未评分模块数为 0；`--report` 的 `unscored` 行是新增模块的待办队列。
- `perf` 证据：`tests/hot_bench.sh` 目前覆盖 59 个热点模块（基础/结构 9 + 图像/容器 8 + 音视频 9 + 文档/数据 17 + ML/推理 6 + 其他 6 + hub_sdf/hub_fmt），其余 336 个模块仍是 `perf=2`（只有 `@complexity`，没有按模块测量）。
- 专属案识别：测试文件名等于模块名、包含模块名，或 `hub_` 前缀模块的不带前缀同名案（`orc.bs` / `ssh_auth.bs`）都算专属案；`test>=4` 还要求该案含 `neg/reject/inject/mutate` 痕迹。
- 试点 10 个保留人工评分，`--refresh` 不覆盖；其余模块是复算值，`--report` 会同时列声明值与复算值。

---

## 五·一、perf 完成口径（2026-12-30）

- **perf=3**：`tests/hot_bench.sh` 里 59 个热点模块，每条有既有用例 + 3–5 倍上限；
- **perf=2**：其余 336 个模块。它们大多是 getter、thin wrapper、draft 或没有可分离负载的工具模块；
  对这些模块硬编一个 bench 只会量到函数调用开销，不会产生可信的回归信号。
- 因此 **perf 的完成口径是“热点有实测 + 上限，非热点不伪造基准”**，不是 395/395 都有 bench。
- 若某模块后来变成热点，加入 `hot_bench.sh` 后重跑 `--refresh` 即可升到 3；有明确上限和记录数再升 4。

## 六、与本仓其他机制的关系

| 机制 | 关系 |
|---|---|
| `tests/scan.sh` | 依赖铁律/幻影 API；是 `doc`/`test` 的底噪，不是评分本身 |
| `tests/spec.sh` | 规范一致性；`test=4` 的加分项 |
| `tests/*_cross.sh` | 差分；`test=4` 的加分项 |
| `DEBT.md` | 欠账；评分低的模块应在这里有条目或明确"暂不处理" |
| `l46_consumers.sh` | 零引用台账；`fn=0` 的候选 |
| `module-style` skill | 头注/命名规范；`doc` 维度的判据来源 |
| `audit` / `evolve` skill | 用 `trust` 决定"要不要修/进化" |
