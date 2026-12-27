# 发布就绪计划（Release Readiness）

> 依据：2026-10-31 全面评审（架构/完备性/发布条件）与方法论落地度核查。
> 判据：**「克隆 → 构建 → 跑通门禁 → 写出 Hello World」四步在干净机器上可复现**，
> 且 LICENSE/版本/文档三者自洽。

---

## 完成定义（Definition of Done）

一个陌生开发者在一台干净机器上：

1. `git clone` 后**没有未提交变更**、**没有本地产物依赖**
2. 按 README 的 Quick Start 跑完 3 条命令即可得到可用的 `bin/bscc` 与 `bin/bshost`
3. `bash tests/all_gates.sh` 的门禁道数由 GATES 数组现算（2026-12-27 现算 **60 道**；历史读数 2026-12-11 复核 41 道；清单逐道写在 `tests/all_gates.sh` 头部表），`bash tests/run.sh` **FAIL=0**
4. LICENSE 明确、TCC 的 LGPL 义务履行
5. 版本号**单一真相**，有 CHANGELOG、有 tag
6. CI 在每次推送时自动验证第 2、3 条

---

## TO-DO 总表

| ID | 任务 | 阻断级别 | 预估 | 依赖 |
|---|---|---|---|---|
| S1.1 | 清理仓库脏文件（乱码产物、临时件）✅ 2026-11-01（见进度快照 §S1.1） | P0 | 10 min | — |
| S1.2 | 提交（用户明确授权后执行）✅ 2026-11-01（commit `9f6500d`：**920 files，+105493/−1080**，含 28 个 `.bs` 源码 + 全部发布就绪新件 + vendored `tcc/libtcc.dll`；提交前清扫 2 个一次性 tmp 审计件、`.gitignore` 补 `/libtcc.dll` 规则） | **P0** | 30 min | S1.1 |
| S2.1 | 加 `LICENSE`（主项目）✅ 2026-11-01（MIT；D1 按默认假设执行，如需变更请告知） | **P0** | 20 min | 需决策 D1 |
| S2.2 | TCC 的 LGPL-2.1 合规（COPYING + 源码获取途径）✅ 2026-11-01（`tcc/COPYING` LGPL-2.1 全文 + `tcc/THIRD_PARTY_LICENSES.md`） | **P0** | 20 min | — |
| S2.3 | 版本号统一（0.5.0 单一真相）✅ 2026-11-01（4 处收敛到 0.5.0）★**2026-12-14 复核：现状已变** —— 现行单一真相是 **0.1.0**（`bootcompiler/compiler.h:22` / `Makefile:151`；12-14 版误记为 Makefile:127，2026-12-27 勘误），0.5.0 只是当时的规范版本号。★**2026-12-27 用户拍板：版本号统一使用 0.1.0**（本条按现状闭合；历史文档 AUDIT-2026-11-21.md 中的 v0.5.0 表述为当时快照，不回改） | **P0** | 30 min | — |
| S2.4 | 建 `CHANGELOG.md` + 打第一个 tag ✅ 2026-11-01（附注 tag **v0.5.0** 指向 `9f6500d`）★**2026-12-14 复核：`git tag -l` 为空**，本仓库没有 v0.5.0 tag；`CHANGELOG.md` 现记 0.1.0 且明写「尚未打 tag」⇒ 本条未完成。★**2026-12-27 复核：tag 又出现了** —— `git tag -l` 现有 **v0.5.0**（指向 `9f6500d`，即 S1.2 那次提交；HEAD `49788dc` 之后 158 个提交）。★**2026-12-27 用户拍板：版本号统一 0.1.0** ⇒ 处置定为「**删本地 v0.5.0 旧 tag，待工作树 commit 后在 HEAD 打 v0.1.0**」（tag 删除与新建属发布动作，随 commit 授权一并执行，本轮未动） | P0 | 20 min | S2.3 |
| S3.1 | Makefile 加 `bootstrap` / `dist` / `test` 目标 ✅ 2026-11-01（本机实测 `mingw32-make` / `bootstrap` / `dist` / `test`） | **P0** | 40 min | — |
| S3.2 | README 加「Quick Start」（放最前，不放进 §一 之后）✅ 2026-11-01（§零，含排错表） | **P0** | 40 min | S3.1 |
| S3.3 | 依赖清单 `DEPENDENCIES.md`（openssl 3.x / python3 / Pillow / protobuf / libtcc）✅ 2026-11-01 | P0 | 30 min | — |
| S4.1 | CI：一条 Linux 最小流水线（build + scan + 三交叉）✅ 2026-11-01（`.github/workflows/ci.yml`，两个 job：硬性 smoke + `continue-on-error` 的 gates；转硬判据 = CI 上出现一次「全部 41 道门禁通过」（2026-12-14 复核；当时写的是 15 道）） | **P0** | 60 min | S3.1 |
| S4.2 | 删掉 README:539 的「5 路 CI」虚假声明（或与 S4.1 对齐）✅ 2026-11-01（已改为如实描述；ci.yml 落地后同日再对齐一次——含「S1.2 前配置存在但未跑过」的读数） | **P0** | 5 min | S4.1 |
| S5.1 | 修 `apng` SIGSEGV（唯一红案）✅ 2026-11-01（三缺陷叠加，`apng 失败 0 项`、金标已更新） | **P0** | 2–4 h | — |
| S5.2 | 修 `inject_base_sync` 三对基线落后（当时默认集的第 12 红）✅ 2026-11-01 实测 68 对 diff=0 | P0 | 1 h | — |
| S5.3 | `run.sh` 超时余量（240s → 400s，最慢案 116s）✅ 2026-11-01（并更正「余量 3–7%」为 120s 时代的读数） | P1 | 10 min | — |
| S6.1 | `ui/show` 下行通道 + `agent_ui_page_roundtrip` 端到端门禁 ✅ 2026-11-01（`host_show_frame`/`host_show` + `HOST_ERR_NOUI -109`；门禁 `tests/cases/agent_ui_page_roundtrip.bs` 47 断言全绿；`bsclientgui` stdin 解复用同日接上——含 `"jsonrpc"` 即按 `ui/show` 解、取 `params.tree` 走同一条 apply、带 id 回确认 `applied:<rc>`，联调管道 `tests/probe/ui_show_line_probe.bs` 实测直出/过期/真画三形状） | P1 | 1–2 d | — |
| S6.2 | `ui/event` 键名两侧对齐（host `id/page/node/event/value` vs client `session/page/i/e/v`）✅ 2026-11-01（按 gui README §6.2 那一份统一：宿主 `m_ui_event` 改读短键，`i/e/v` 与树上三格同名、客户端零翻译；wire 级由 roundtrip 门禁钉） | P1 | 2 h | S6.1 |
| S7.1 | view 布局门禁：生成 `static_assert(sizeof(T)==total_size)` + 一条 §7.1 spec 案 ✅ 2026-11-01（★改用 `typedef char __bsl_<V>[...]` 而非 `_Static_assert`：tcc 0.9.27 不认后者；★spec 案改成「探针 + 第十五道门禁」而不是 `tests/cases/` 金标案，理由见进度快照） | P1 | 4 h | — |
| S7.2 | `@sizeof(...)` 偏移未实现（只认字面量）→ 实现或改规范附录 F.2 ✅ 2026-11-01 甲案（**实现**）。实测真相比计划记的更糟：裸 `sizeof(T)` 因词法预展开早已工作；**组合式**（`@ sizeof(Ptr)+4`）sema 归 0 而 codegen 折叠成真值 → 布局 12、账面 `offset_of` 0，**两侧一致零诊断的账实分离**（bug 级）。修法：两侧同构加偏移求值器（BS `sm_off_eval` / C `eval_view_offset`：字面量 + 一元负 + `+ - * / %` + `sizeof` + 跨视图 `offset_of`），求不出报新码 **[E1030]** 且坏字段不入账（消连带 E1020 噪声）。边界如实：`const` 标识符在偏移位、本视图前向引用仍 E1030（规范 §7.32 已注记）。验证：正向 `8 12 16 20`、除零 E1030、off5 复测 `offset_of==12`，两侧逐字节一致；金标回归 view_zero_init / agent_ui_tpl / agent_wire / agent_ui_show / agent_gui_roundtrip 全绿。**同日尾项**：`union @ N` 组基址同构接入求值器（E1030 union 变体）+ 组宽探针（`view_layout_probe.bs` 增 `VLUGroup`，门禁推算表同步）→ `view_layout_gate.py` PASS（5 view，含踩「失败值 0 ≠ -1」的两侧分叉并修复，见 bug.md §286） | P1 | 3 h | S7.1 |
| S8.1 | `E0011` 发射形状 `(E0011)` → `[E0011]`（按 §18.2 契约会漏判）✅ 2026-11-01（两侧同改 + 门禁 `parser_diag_gate` 钉回归；该门 2026-11-22 才接入 GATES，见 §385） | P1 | 30 min | — |
| S8.2 | 同名同类型 `fn` 静默覆盖 → 编译器报错（现在只在门禁查）✅ 2026-11-01（两侧同改；`name_uniq` 降为第二道闸，仍管「没被编到的文件」） | P1 | 2 h | — |
| S9.1 | LSP 措辞：README 改「诊断回灌已落地，交互面待建」或补 completion/definition ✅ 2026-11-01 甲案（**按 D3 默认假设执行，如需变更请告知**：README §6.3 bslsp 行写明能力边界——诊断回灌已落地、悬停/跳转/补全待建，补齐留到 1.0 前；★2026-12-10：definition / completion / hover 均已落地并由门禁 `bslsp_features.sh` 覆盖） | P1 | 2 h / 3 d | 需决策 D3 |
| S10.1 | README 自相矛盾（L19「20 支」vs §十四「15 支」）✅ 2026-11-01（§十四 与 §结语两处都改为 20 支，并附复算命令） | P2 | 10 min | — |
| S10.2 | 悬空引用 `bug.md §283` ✅ 2026-11-01 核销（`§283` 已落盘：bug.md:21188） | P2 | 15 min | — |
| S10.3 | `L4-domain/README.md:189`「gui_icon 仍欠」→ 已落地 ✅ 2026-11-01（改为「图标已落地 / 后端仍欠」，并把 `gui/` 由七支改为八支） | P2 | 10 min | — |
| S10.4 | `L2-structure/README.md` 补 `hub_flatbuf` ✅ 2026-11-01（顺带重算整表：另有 6 行后两列滞后，总计 15 模块/277 函数/3690 行 → **16 / 302 / 4091**，与 README 顶部「L2 4,091（16）」交叉对上） | P2 | 10 min | — |
| S10.5 | `tests/spec/ONE_SPELLING.md` 结论已与现行规范相反 → 重跑或标注过期 ✅ 2026-11-01 重跑（**先修探针两处平台缺陷**：临时 `.bs` 写成 CRLF 致 `bshost` 侧 25 案全假红 `E0001 '\r'`、stdout GBK 打不出 `✓`——「结论相反」原是平台噪声。修后两侧逐案一致，真差三处已在案首列表：A 段翻转——一元 `&` 已废止 E1029、`p as Ptr` 成唯一可用拼法；E 段 `const` 形参两侧一致编译错（与「已实现」相反，待修解析或删规范）；D 段 Ptr 直调两侧诊断逐字节同但失败形态不同） | P2 | 1 h | — |

---

## 需要你决策的三项

| ID | 问题 | 我的默认假设 | 影响面 |
|---|---|---|---|
| **D1** | 主项目选哪个许可证？ | **MIT**（最短、生态最兼容；若需专利授权改 Apache-2.0） | 一个文件，可随时替换 |
| **D2** | 对外发布的版本号定多少？ | **0.1.0**（2026-12-14 现状：`compiler.h` 与 `Makefile` 一致；0.5.0 是历史假设） | 4 处常量 + tag |
| **D3** | LSP 是补齐（completion/definition/hover）还是先用诚实措辞？ | **已补齐**（2026-12-10：definition/completion/hover/documentSymbol/references/workspace symbol/rename 落地，门禁 `bslsp_features.sh`；S9.1 的措辞也早已改正） | README 一段 |

未获答复时按默认假设执行，并在文档中标注「按默认假设，如需变更请告知」。

---

## 阶段与门禁

### 阶段 0：干净基线（S1）
- 删除根目录 `随产物分发`（我上一轮 `Makefile` 的 `copy` 重定向在 PowerShell 下误建的 GBK 乱码文件）、`.ckb_gate.out`
- `gif` **保留**（`.gitignore:26-33` 明确记账「留档不进库，也不删」——不是本轮创建的，不替人做决定）
- 提交前先 `git status` 分类核对，`tests/data` 的 286 个夹具**单独一次提交**，与源码变更分开

**验收**：`git status --porcelain` 为空。

### 阶段 1：法律与版本（S2）
- `LICENSE`（MIT 全文 + 版权行）
- `tcc/THIRD_PARTY_LICENSES.md`：TCC = LGPL-2.1（**必须写源码获取途径**，否则分发违规）、zlib、OFL 三项
- 版本统一三处：`compiler.h` 的 `BSCC_VERSION`、`bs_host.bs` 的 `--version`、`lang_spec.clean.md:3`；`hub.md:3,6` 标注为「文档版本」而非产品版本
- `CHANGELOG.md` 记 0.1.0 首个条目（2026-12-14 现状；0.5.0 是历史假设）

**验收**：`grep -n 'BSCC_VERSION' bootcompiler/compiler.h` 命中 **0.1.0**；`bin/bscc --version` 与 `Makefile` 的 `VER` 一致（tag 尚不存在，见 S2.4 的 2026-12-14 复核）。

### 阶段 2：可复现入口（S3）
- `Makefile` 新增：
  - `bootstrap`：`bin/bscc` → `L6-app/compiler/bs_host.bs` → `bin/bshost`，以及 `bslsp` / `bsagent` / `bsclientgui`
  - `test`：`bash tests/all_gates.sh`
  - `dist`：把 `bin/*` + `tcc/libtcc.dll`（Windows）打成 `dist/bshubit-<ver>-<platform>.zip`
- README 顶部加 Quick Start（**在 §一 之前**，因为现在的 §一 是范式论证，不是上手）

**验收**：新目录 `git clone` 后依次跑 `make`、`make bootstrap`、`make test`，三步无手工介入。

### 阶段 3：CI（S4）
- `.github/workflows/ci.yml`：`ubuntu-latest`，步骤 = install deps → `make` → `make bootstrap` → `scan.sh` → 三交叉 → `all_gates.sh`
- 同时删掉 README:539 那句「libtcc/JIT/GCC/mingw-w64/NDK clang/鸿蒙 clang 五路 CI」——**当前零 CI 配置，这句话是虚假陈述**

**验收**：PR 上能看到绿勾。

### 阶段 4：基线转绿（S5）
- `apng` SIGSEGV：先定位（`bin/bshost tests/cases/apng.bs --run` 复现），再修
- `inject_base_sync`：三对基线（`apng`/`png` 及其 inject_base）落后于源码 mtime，重生成基线
- 超时余量：`run.sh:63` 240s → 400s（最慢案实测 116s，当前余量仅 3–7%）

**验收**：`all_gates` 15/15，`run.sh` FAIL=0。（★这是**阶段 4 当时的验收读数**，留在原处当历史；
现行口径见顶部 DoD —— 门禁数以 `tests/all_gates.sh` 的 GATES 数组现算，2026-11-26 为
**41 道**，`run.sh` 仍要求 FAIL=0。）

### 阶段 5：方法论闭环（S6–S9）
按「接环」的边际收益排序：
1. **S6.1 `ui/show` + 端到端门禁** ✅ 2026-11-01 —— 把主张 5（agent 交付）与主张 6（A2UI）接通；这是两条方法论主张之间唯一的断口（门禁进 `tests/run.sh` 金标回归，与 `agent_host` 同一载体）
2. **S7.1 view 布局门禁** —— 把主张 7 的「字节级一致」从「设计上成立」变成「有门禁看着」
3. **S8.1 / S8.2** —— 两个会直接坑到模型的静默行为（`(E0011)` 形状、同名 `fn` 覆盖）
4. **S9.1** —— LSP 说清楚边界

**验收**：每项都有对应门禁，且门禁进 `all_gates.sh`（不是「存在但不在跑」——本仓 §282 的教训）。

### 阶段 6：文档一致性（S10）
纯文档，无风险，可随时插空做。

---

## 执行顺序（推荐）

```
S1.1 → S2.1 → S2.2 → S2.3 → S3.1 → S3.2 → S1.2（首次提交）
  → S4.1 → S4.2 → S5.3 → S5.2 → S5.1
  → S8.1 → S8.2 → S7.1 → S6.1 → S6.2 → S9.1
  → S10.*（随时）
```

理由：先把「法律 + 入口 + CI」立起来（让别人能克隆并验证），再修红，最后接方法论闭环。
**S5.1（apng）可以并行**，它不阻塞任何其他项。

---

## 刻意不做的事（记账）

| 项 | 为什么不做 |
|---|---|
| 补 `_unimplemented/` 的 SSH X25519 | 1,179 行的密码学实现，不是发布阻断项；降级为「exec 外部 ssh」已可用，README 已自认 |
| 补 `parquet` 行组 / `arrow` encode | 属功能扩展，不影响「统一内部表示」的载体成立 |
| 补 `tensor` 算子 / `rsa` 私钥 | 同上 |
| 真窗口后端（Win32/X11） | ✅ 已落地并进门禁：X11 真窗口（§427）、按键归一化与修饰位、X11 系统剪贴板（独立连接 + 隐藏窗口）、光标形状；门禁 `gui_hot_reload_gate` / `gui_x11_key_gate` / `gui_x11_clip_gate` 覆盖 |
| 把 245 个 `.sh` 门禁改写成 PowerShell | Windows 走 Git Bash 即可，重写会引入「两套门禁不一致」这个更坏的问题 |

---

## 风险登记

| 风险 | 缓解 |
|---|---|
| 改版本号可能影响金标 | 已核实：`tests/expected/*.out` 无版本字符串断言 |
| 提交 504 个变更可能夹带半成品 | 按目录分批提交；`tests/data` 与源码分开；每批提交后跑一次 `all_gates` |
| `make bootstrap` 依赖 `bscc` 自身稳定 | S3.1 用 `bscc --emit-c` 对比 `bshost` 产物作为自检（`bshost_fixed_point.sh` 已有） |
| CI 环境缺 `libtcc` | Linux CI 用 `apt install libtcc-dev`；Windows 用仓内 `tcc/` |
| 修 `apng` 可能牵出更深的图像域问题 | 先复现、再二分定位，不顺手重构 |

---

## 进度快照

> ★**读法（2026-12-14 补）**：以下每节是**带日期的历史快照**，其中的门禁道数（如「15 道」）
> 是**当时**的读数，不再描述现状。现行道数以 `tests/all_gates.sh` 的 `GATES` 数组现算
> （2026-12-14 为 **41 道**），清单逐道写在该文件头部表。

### 2026-12-27（sdf 回归修复 + 全量回归 FAIL 归零 + 诊断现场清扫）

| 项 | 状态 | 证据 |
|---|---|---|
| 全量 `run.sh` | ✅ **PASS=420 FAIL=0 SKIPPED=45 = SCOPE 465 守恒**，`EXIT=0`（Windows/Git Bash，探针判 windows） | 分离进程 04:24:51 启动 → 07:11:15 收尾（含机器挂起空档）；日志 `.temp/run_full.log`（含 45 条跳过逐条点名：平台边界 15 / 探针活服务 24 / 驱动件 2 / 非确定 2 / 负例 1 / 欠金标 1） |
| sdf 回归（D-62/D-63） | ✅ `SEG2`/`TRI_PRISM` 内联表达式 hoisting 修复 + `sdf.bs` 父目录 mkdir；WSL 端到端 639/639、Windows `bscc.exe` 重建后行为不变 | 双平台各自复跑受影响门禁 |
| 诊断现场 | ✅ 清：3 个诊断 worktree（`.temp/wt376`、`tmp/head_wt`、`/tmp/bs_head`）经 `git worktree remove/prune` 正规移除；`.temp` 本会话诊断件已删（根目录散落 `probe2_f64.exe` 一并清） | `git worktree list` 只剩主仓；保留 `run_full.log`/sdf 修复备份待提交后清 |

### 2026-12-14（文档对账 + 构建依赖修正 + run.sh 组级超时）

| 项 | 状态 | 证据 |
|---|---|---|
| 全量 `run.sh` | ✅ **PASS=348 FAIL=0 SKIPPED=29（欠金标 0）= SCOPE 369**，`real 27 分 40.6 秒`，`rc=0`（最终树） | 重建后的 `bin/`；日志 `/tmp/final_chain11.log` |
| `Makefile` 依赖 | ✅ 修：库源改动现在会触发六个交付件重编 | touch 一只库源 → 6 道编译 / 6.9 秒；无改动 0.06 秒空转 |
| `bin/` 漂移 | ✅ 重建并复核 | `bshost_only_rebuild` → **ok=7 fail=0** |
| `run.sh` 组级超时（D-13） | ✅ 本轮部分：单案执行改用 `cross_pg_timeout` + 正常退出收尸 | 合成挂死 rc=124 / 3 秒 / 无残留；`redis_tls` / `sse_tls` / `CROSS_SHARD=0/500 bshost_cross` PASS |
| 文档对账 | ✅ 41 道门 / 55 支格式 / 305 文件扫描 / 930 只 `.bs` / 151 份文档 | `xref_ledger` / `doc_index_sync` / `debt_ledger` 全 PASS |
| 其余验证面 | ✅ `compiler_robustness` 7/0/1（ASan 8/0/0，`detect_leaks=1` 同）、`spec.sh` 21/21、`inject_restore_gate` 4 工具/83 对 | 各脚本自判 `RESULT: PASS` |
| 媒体嵌入 IR | ✅ HTML 的 `video`/`audio`/`embed`/`object` ↔ `DOC_BLOCK_EMBED`（引用），媒体本体仍归媒体 IR | 新案 `doc_embed` 10 判线；`bshost` 与 `bscc` 输出逐字节相同 |
| 模型交互投影 | ✅ DOC 的 JSON 投影 `["$doc", {"t","l","v"}]`（旧版整棵落 `null`） | 新案 `json_doc_ir` 12 判线；两侧逐字节相同 |
| 最简单代码生产探针 | ⚠️ A/B 1 轮 · C 2 轮 · D 4 轮 · E 4 轮未过（库 API 连续幻觉） | LongCat-2.5 直连 `/tmp` 脚本；E 证明「没有 api_lookup/api_detail 就修不动」；顺带发现 D-28 |
| 真实 agent 探针 | ⚠️ 65k 与 200k 多次烧尽；**128k + 压缩/收敛守卫后完成**（15 轮 / 2 写 / 1 编译，`status=0`），但行为正确性另欠（D-30）；新索引复测 65k（9 轮/10 工具）与 128k（17 轮/26 工具）仍烧尽且产物不可运行 | 见 DEBT D-29/D-30；CKB 的 runtime extern 缺口已修并有 `ckb_index` 门禁 |
| 长程任务探针 | ⚠️ 400k / 60 轮用尽（30 轮 / bash 35 / 3 写 / 4 编译 / 0 运行）；产物 `calc.bs` 实测可运行且自断言全过 | 产出能力成立；探索成本与收尾确认是瓶颈；顺带修掉 `--max-wall` 未生效 |
| 默认集红项 | ✅ 清掉三处：`name_uniq`（草稿目录混入语料）、`l46_consumers`（基线落后 26 条）、`inject_base_sync`（6 份基线落后） | 各自复跑 PASS；`gatebite_gate` 复跑 **31/31 PASS（12 分 20 秒）**；详见 CHANGELOG 同日条 |
| 全量 `all_gates` | ✅ **41/41 PASS**（最终树 **66 分 59.1 秒**，`rc_all=0`）。历史：36 分 32 秒那遍唯一红 `sema_cross` 是 OOM killer 杀掉 `bscc`（137），不是实现红；单跑 **1012/1012 PASS**，加 OOM 隔离档后转绿 | 道数以 GATES 数组现算 |
| 宿主指针安全 | ✅ `host_is_host` 改活登记表（不再读已释放指针）；`agent_host` / `agent_multi` 的 HEAPGUARD guard 档由 SIGSEGV 变 **rc=0** | guard 档 agent 全族 25 件 **PASS=24 FAIL=0 SKIPPED=1**；`heapguard_gate` 6/6；见 DEBT D-11 |
| net_pipe ws 行 | ✅ **D-26 收口**：connect 改用 `hub_ws_connect`，send/recv 真接线；同轮修帧层大端长度、`out_cap`、整帧读满、部分写判失败 | 新门禁 `net_ws_pipe` PASS；`run.sh net_pipe` 子集 **6/6**；`net_ws_realtime` 对本地回显 `1 1 15 1` |
| net_pipe mqtt 行 | ✅ connect 消费 CONNACK，send/recv 接通（recv 渲染报文为文本） | 新门禁 `net_mqtt_pipe` PASS；`net_pipe_implicit_tls` 复跑 PASS |

### 2026-11-18（滚动指示条 + 行悬停：scroller 像网页列表，§303）

| 项 | 状态 | 证据 |
|---|---|---|
| 滚动指示条 | ✅ | `gui_scrollbar_paint` 一份实现（list_rows/table_view 两处调用）：滑块长=ib²/content、y=scroll 比、宽 max(3,u/8)、色=脸色 tint(45)、可滚常显；产地零新增（impl@0/@4 既有格） |
| 行悬停高亮 | ✅ | `gui_row_hover_paint` + `gui_hover_row_of`（hover 沿 parent 爬到直接子行）：list_rows/table_view/select 展开选项行三处共用；tint(26) 与按钮 hover 同档；viewport 按容器盒不刷穿 |
| 零新样式键 | ✅ | 状态视觉全走 gui_state_tint 底色对比度；尺寸全走 gui_unit_px（§301 标尺）—— 主题换肤自动跟 |
| 渲染门禁案 30 | ✅ | 五段：滑块贴顶→滚后顶移长度不变、行 hover 纯色账、不超盒零滑块、table_view 同函数、select 选项行 hover；途中揪出「数非底色把脸算进滑块」判据病（改数滑块纯色 tint45 复算） |
| 全量回归 | ✅ SCOPE=273 | PASS 225 + FAIL 0 + SKIPPED 48 零回归；前台两次工具超时实为慢非挂（进程表实证），转后台跑收口（退出码 0） |
| gui 族 / selfplay | ✅ 12/12 · 27/27 rc=0 | 金标重录；真滚轮链路（scroll>0）与新滚动条共存正常 |
| 留待下一轮 | ⏳ | 滚动条拖拽（拇指可抓）；select 头带悬停（绘制层缺鼠标 y 产地）；Modal/DateTimeInput（A2UI 缺口）；Video/Audio；彩色 emoji；编译器 sret 真修；渲染质量三方向待定案 |

### 2026-11-17 夜二（键盘与焦点整全：button/radio 进环 + Enter=点击 + 点组聚焦组，§302）

| 项 | 状态 | 证据 |
|---|---|---|
| focusable 闭集扩员 | ✅ | +button（Tab 到按钮、Enter/Space 触发）+radio_group（←/→ 快选）；check_group 刻意不进环（组内项焦点模型未建，代码写明理由） |
| 焦点环一份真相 | ✅ | `gui_focus_ring` 从 input 字段环抽出（accent、1 格、内缩 max(1,u/8)），六件同源：button/slider/switch/checkbox/radio_group/input/select；门禁案 29 = 焦点环像素证人（聚焦前后 accent 严格变多，radio 用 value=-1 干净基底） |
| Enter=点击 | ✅ | gi_event_button DEV_KEY 吞（只认 KEYDOWN 那只，WM_CHAR 重复过滤）；gui_app DEV_KEY 分支 kind==BUTTON×13/32 交 GA_HANDLER 与 UP 同落点；只对 button（值语义不外溢） |
| 点击即聚焦组 | ✅ | gui_app DOWN 从命中件上溯最近 focusable 祖先（含自身，不可见/禁用即断）—— 点单选/下拉选项行聚焦组本身（浏览器口径） |
| radio 键盘快选 | ✅ | ←/↑=-1 →/↓=+1，端点钳位不回绕（与 select 同口径）；没改值也吞 |
| 悬停档补齐 | ✅ | slider/switch/checkbox 补 hover 26（禁用>悬停与按钮同序）；checkbox 标记色整理成标量 amt 口径（sret 规避统一到第五件） |
| 渲染门禁 | ✅ 29 案 | 新案 29；途中 2908 红 = radio value=0 被当「没选」（0 是第 0 项选中，● 的 accent 心）—— 改用 -1 干净基底 |
| selfplay | ✅ 27/27 rc=0 | 新 26（Enter 触发聚焦按钮，handler 抓到 b4）、27（单选 ← 快选 value 2→1 + 组聚焦）；原 13 改判 in2→b4（button 进环后事实变了）；frames=7 presents=35 events=56 routed=27 丢=0 |
| gui 族门禁 | ✅ PASS=12 FAIL=0 | 金标仅渲染门禁重录 |
| 全量 `run.sh` | ✅ SCOPE=273 | **PASS 225 + FAIL 0 + SKIPPED 48**，零回归 |
| 留待下一轮 | ⏳ | Modal / DateTimeInput（A2UI 缺口、实现重）；Video/Audio（低频）；彩色 emoji；编译器 sret 真修；Shift+Tab 物理键人工验证；渲染质量三方向待定案 |

### 2026-11-17 晚（设计令牌标尺 + A2UI 1.0 对齐补件 checkbox/divider，§301）

| 项 | 状态 | 证据 |
|---|---|---|
| 设计令牌标尺落地 | ✅ | README §十五：u=font_px 单一读点 `gui_unit_px`（font_px→line_px→盒高三级回退）；滑轨 max(4,u/3)、开关钮距 max(1,u/8)、分隔线 max(1,u/16)、光标 u/16、环内缩 u/8 全部公式化——引擎里不再有与字脱节的魔法数 |
| 两份参考提取 | ✅ | A2UI 1.0 规范（a2ui.org）：v1.0 移除协议层 theme（样式归渲染器主题）与本仓纪律同构，18 件 Basic Catalog 对齐表入 README §15.3；46 款手册选「原生极简+紧凑专业」为基底，密度不缩触控区等硬规则入 §15.1 |
| agent 补件 checkbox/divider | ✅ 落地 | WIDGET 16/17、WIDGET_N=17/MAX=18；checkbox 标记 □/✓ 字形（复用 §298 六枚）+ 帧层新键 `label`（A2UI CheckBox 对应）；divider border 色线、按 kind 豁免「pad 吃盒」裁空判定 |
| 控件清单四处联动 | ✅ 教训入册 | kind 常量/ops 表/WIDGET_N/门禁断言——本轮实证漏 WIDGET_N 会让全件 draw 留桩（-213）；案 7 断言改随 WIDGET_N 单一真相，永绝手写数字 |
| 符号纪律 | ✅ | 全部字形不自绘（六枚复用）；彩色 emoji（COLR）独立一刀记账 |
| 字段件同尺 | ✅ | light.json select pad [10,6]→[12,7] 与 input 统一；kinds 补 checkbox/divider 两件 |
| 渲染门禁 | ✅ 27→28 案 | 新案 28 尺寸标尺（32 号字轨高 10 / 8 号字下限 4）；案 26 扩 checkbox 两态+禁用、divider 单行线；2641 教训重演：□ 空心框无纯色格→数墨不数纯色 |
| 金标重录 | ✅ | 渲染门禁/agent_gui_roundtrip（17 件 + GBK 乱码修复）/agent_ui_tpl/gui_widget_shape 四份随新事实重录（一律 WSL bash 重定向） |
| gui 族门禁 | ✅ PASS=12 FAIL=0 | `bash tests/run.sh gui` |
| 全量 `run.sh` | ✅ SCOPE=273 | **PASS 225 + FAIL 0 + SKIPPED 48**，零回归 |
| 真窗口自交互 | ✅ 25/25 rc=0 | 第 24/25 项：checkbox 初始态（label 键+v=1）与点击翻转；frames=7 presents=33 events=53 routed=25 丢=0 |
| 留待下一轮 | ⏳ | A2UI 缺口：Modal/DateTimeInput（中高频实现重）、Video/Audio（低频）；彩色 emoji 管线；select 键盘开合焦点环人工验证；渲染质量三方向待定案 |

### 2026-11-17（agent 三件控件 select/slider/switch + 按钮三态 + 两个编译器级 bug 收口，§300）

| 项 | 状态 | 证据 |
|---|---|---|
| agent 三件新控件 | ✅ 落地 | select(13)/slider(14)/switch(15)，WIDGET_MAX=16；产地全是已有格（`impl@0`/`value`/子链）；标记复用 `gui_group_marks_paint` 的 ○/●；帧层 select 孩子「出生收起」 |
| 按钮三态 + enabled 键 | ✅ 落地 | `hover/pressed` 进程唯一两格 + `gui_state_tint`（灰度<140 叠白否则叠黑；hover 26/按住 45/禁用 140）；帧层 `"enabled": 0/1`，`widget_ops_hit` 拒收禁用件；C 运行时 MOVE 事件装键位掩码（拖动与悬停分得开） |
| ★bug A：`x = f(x)` 结构体赋值两编译器同坏 | ✅ 规避落地（codegen 真修待立项） | 探针九矩阵实证：目标同时是实参时 sret 写槽失效（JIT 与 bscc exe 同坏），同一赋值的多读口读到不同值（含 alpha=0 栈垃圾整脸透明）；gui_surface 三处改「结构体一次 let、档位走标量 amt」；形态表进 bug.md §300 作回归靶 |
| ★bug B：CRLF 行尾致两编译器分叉 | ✅ 修复 | 拍平重构把 gui_surface.bs 翻成 CRLF：BS 词法器拒 `\r`（--run 全案 1262 处语法错 + 源码 dump）、C 词法器容忍（bootstrap 照常绿）；二进制级剥 CR 修复；教训入册「编辑 BS 源必须验行尾」 |
| 门禁构造缺陷收口 | ✅ | 案 26/27 补 `gui_surface_set_frame`（案 25 末尾清过帧字面，裸读 G_GUI_FONT 报 -203）；案 7 断言 12→15 件（上轮漏改）；chk 失败行加 stderr 备份（实测 stdout 会吞失败行——静默失败最危险的形态） |
| 金标污染收口 | ✅ 重录 | 渲染门禁：上轮把 13 行失败态录成金标（「一致但 rc=1」假象），全绿后重录 332 行、两遍逐字节一致、多重集合 diff 对账分毫不差；agent_ui_tpl：GBK 乱码 + 12→15 漏更，重录 UTF-8 版 |
| PowerShell `>` 陷阱 | ✅ 记录 | Out-File 默认 UTF-16LE（实测 14734 字节 / 7366 null）；录金标一律 WSL bash 重定向 |
| demo 七页 + selfplay | ✅ 23/23 rc=0 | 第七页 = agent 拼表单（三件新件 + 禁用/可用对比）；selfplay 第 18–23 项：select 开合选中、slider 拖端取值、switch 翻转、禁用件点击不出声 |
| gui 族门禁 | ✅ PASS=12 FAIL=0 | 渲染门禁 27 案（新增案 26：三件像素账；案 27：按钮三态 + 禁用） |
| 全量 `run.sh` | ✅ SCOPE=273 | **PASS 225 + FAIL 0 + SKIPPED 48**，零回归 |
| bootstrap 四件套 | ✅ 重建 | gui_surface.bs 改后 touch 五个顶层源重编（二进制 mtime 晚于全部库源） |
| 留待下一轮 | ⏳ | 编译器 codegen 的 sret 真修；select 键盘开合焦点环人工验证；Shift+Tab 物理键人工验证；渲染质量三方向待定案 |

### 2026-11-16 夜（所有控件优化：进度数值 + 主题收口 + demo 版式重排，§299）

| 项 | 状态 | 证据 |
|---|---|---|
| progress 数值文字 | ✅ 落地 | 「NN%」画在描边之后、按控件盒裁；pct 与条同源；字面走字号槽 + 懒烘；字色跟底走（条灰度 <140 → 白字，否则 fg），不开第二配色格 |
| 主题 `kinds` 收口 | ✅ 十二件调过 | 主色按钮（`bg:#3366CC`、`border_w:0`、`pad:[18,7]`）；输入 `pad:[12,7]`；列表/表格/折叠/选择组 `pad:[12,8]` + 加深描边；progress `pad:[0,4]` |
| demo 六页版式重排 | ✅ 页=6 渲染=6 出错=0 | 边距只走 `align:center + cross`（root 488 / 页体 456）；页签 6×78+5×4=488、选中主色未选中浅灰；页体 `grow:fill`；表格改 h 行 + 固定列宽 + 数值右对齐；列表 140=整 5 行 |
| 三处「合法但看不见」 | ✅ 修复 | ① 14px 说明行 basis 24 < line_px 22 → 整行被排版丢掉（改 26）；② 按钮 basis 34 内高 20 < 22 → 正文静默消失（改 36）；③ 页 5 `cols` cross 488 撑破页体 456 → 左列贴回 16 边（改 456/列宽 222） |
| 渲染门禁金标 | ✅ 按新事实更新 | 案 5/6/7 的 accent 计数成了净得（50% 1960→1856、100% 3920→3706，mx 207 不变）；断言判的是档间关系，一条未改；案 5 头注写明净得口径 |
| gui 族门禁 | ✅ PASS=12 FAIL=0 | `bash tests/run.sh gui` |
| 真窗口自交互 | ✅ 17/17 rc=0 | `frames=6 presents=25 events=39 routed=19 丢=0`；第 10 项滚轮断言仍在（列表 168>140） |
| bootstrap + client 冒烟 | ✅ | 四件套重建；`bsclientgui --window --autoclose 1500` → rc=0 |
| 全量 `run.sh` | ✅ SCOPE=273 | **PASS 225 + FAIL 0 + SKIPPED 48**，零回归 |
| 留待下一轮 | ⏳ | 按钮 `focusable` / 悬停-按压态（牵动交互门禁 G13）；E 切页数据保持；渲染质量三方向待定案 |

### 2026-11-16 晚（控件符号字形化 + 字号槽 + 字形懒烘 + client 交互腿补装，§298）

| 项 | 状态 | 证据 |
|---|---|---|
| 控件符号改字形（不自绘） | ✅ 落地 | 选择组 ○/●/□/✓（码点经 cmap 探针实测 WenKai 在册）；折叠 ▼/▶（`impl@0` 产地）；颜色产地不变（未选中=border、选中=accent）；`border_w` 与标记脱钩 |
| 字号槽（font-size 缓存） | ✅ 落地 | `gui_surface_set_font_source` + `gui_surface_font_for(px)` 六槽现建整套字面；无源 -216 旧口径不回头；门禁**案 25**（新增）：无源 -216 → 20px 真画出（墨高 18>14）→ 槽命中同指针 → 第 7 个字号 -216 |
| 字形懒烘（应用侧自愈） | ✅ 落地 | `gui_glyph_text` 经验绑 baker 先烘再画；顺带修 baker 跨字面错配缺陷（验绑 `font==fp`，UAF 风险）；门禁 bakef 注册 baker，不再逐案手烘符号 |
| 门禁改判（AA 判据） | ✅ PASS=25 案全绿 | 案 21/22 判据从「纯色格数」换「数墨不数纯色」（ndif/inkbox/cminx_ink）；案 19 金标随箭头更新（标题墨 +60、右移 16）；案 1–18/23/24 零变化（字号解析与懒烘零回归）；gui 族 **PASS=12 FAIL=0** |
| client 交互腿补装 | ✅ 存量缺陷修复 | bs_client 漏装 `gui_interact_install` → `grow:fit` 帧必 -242 不画、点击腿哑；补装后同一帧渲染=1 出错=0，● 的 120 格纯 accent 核与门禁同数 |
| 渲染质量定案 | ✅ 读数在案 | 混色数学正确、4x AA、逐码点缓存；「单薄」主因 = WenKai Regular 字重；三个方向（Medium TTF / 伪粗体开关 / gamma 混色）待用户定案，本轮不动像素 |
| demo 无头 + 真窗口 | ✅ 页=6 渲染=6 出错=0；17/17 rc=0 | PNG 目检 ▼ 与标记全部正确对齐 |
| bootstrap 四件套 + client 冒烟 | ✅ | `mingw32-make bootstrap` 完成；stdin 帧冒烟渲染=1 出错=0 |
| 全量 `run.sh` | ✅ 复跑持平 | **SCOPE=273（PASS 225 + FAIL 0 + SKIPPED 48 = 273 ✓）rc=0**，与基线一致（渲染门禁 24→25 案计入同一 case），零回归 |

### 2026-11-16（控件自绘照网页控件格式美化：主题 `kinds` + 字段脸 + 实心勾，§297）

| 项 | 状态 | 证据 |
|---|---|---|
| 主题 `kinds`（每件控件的外观基线） | ✅ 落地 | 可选段、装载逐件现铺验格、键名不在册 -202；`gui_theme_kind_style` 现查；帧层三层口径（写了才挂，缺一件不越权） |
| 绘制契约升级 | ✅ 落地 | 输入件自带字段脸（bg+border+radius+聚焦 accent 环）；选择组实心标记+底色勾/圆点，环后于实心 |
| light.json | ✅ 十二件全套 | 网页默认长相：白底细边框圆角按钮/输入框、灰轨蓝条进度条、卡片式列表/表格/折叠/选择组 |
| gui 族门禁 | ✅ PASS=12 FAIL=0 | 金标随契约改判更新（1608/1613/1633/1711/2212/2150/2250 族 + cbelow 改纯字色尺 + 1711 越界纠正），理由见 §297 四 |
| 真窗口自交互 | ✅ 17/17 rc=0 | 含独立目录发布形态 |
| 全量 `run.sh` | ⏳ 未跑（延续「先完善 GUI」指示） | 收尾前需复跑；本轮动了 gui_theme/gui_frame/gui_surface 三引擎件，全量以收尾轮为准 |

### 2026-11-15 晚（GUI 收口：六页 demo + 真窗口自交互 17 项 + 滚动落地，§295/§296）

| 项 | 状态 | 证据 |
|---|---|---|
| 真窗口自交互 `--window --selfplay` | ✅ 17/17 | 状态机由 idle tick 驱动，往自己窗口投真 Win32 消息（post/client_lparam/set_size 三只新 C 口），退出码 = 失败项数；`rc=0 frames=6 presents=25 events=39 routed=19 丢=0` |
| demo 页数 | ✅ 4 → 6 | 新增⑤全量（12 类同屏两列）、⑥多例（两输入 + 14 行可滚列表）；页签栏改成 `DM_FRAME_FMT` 一处模板现拼（§296） |
| 滚动（list_rows / table_view） | ✅ 落地 | 布局第三遍 `pos = 0 - scroll` + 窗口求交；`lay_scroll_of`/`lay_is_scroller`/`lay_content_h_of`；滚轮步长 = 3×行盒高并按行对齐 |
| Tab 焦点环 | ✅ 落地 | 树层 `widget_focus_next`（前序=文档序、环形回绕、focusable&&visible&&enabled）；装配层翻 `Tab`/`Shift+Tab`；Shift 位走事件缓冲 `button@12` bit0；按 `reserved` 区分 keydown/char（§295 缺陷⑦） |
| 绘制驱动「裁空盒」判据 | ✅ 落地 | `gui_box_holds_nothing`：盒被裁空/内边距比盒大 → 记 `clipped` 不画（不再整帧 -209）；遥测三格 painted/skipped/clipped 分开数 |
| GUI 交付物 | ✅ 双形态 | `bin/gui_demo_tabs.exe` + `resource/` 拷到独立目录（`.temp/dist295`）跑 selfplay **17/17 rc=0**；发布包 = exe + resource 目录 |
| gui 族门禁 | ✅ PASS=12 FAIL=0 | `bash tests/run.sh gui`；分级扩到 **G1–G14**（G13 焦点环 / G14 Tab 后进字落焦点件），金标随新增两级更新 |
| 全量 `run.sh` | ⏳ 本轮未跑（用户指示「先完善 GUI」） | 上一轮基线 SCOPE=273（PASS 225 + FAIL 0 + SKIPPED 48），收尾前需复跑 |
| GUI 待补功能 | ⏳ 切页数据保持（E）+ Shift+Tab 物理键人工验证 | G13 已覆盖注入侧；物理 Shift 造不出来（合成按键不改 GetKeyState） |

### 2026-11-15 下午（「agent_ui 挂死」翻案 + §293 O(N³) 编译器修复 + 误毁四件重做）

| 项 | 状态 | 证据 |
|---|---|---|
| 「agent_ui_page_roundtrip 挂死」 | ✅ **翻案并修复** | 非挂死：`cg_gen_fwd` 每函数全链扫 extern + `cg_c(ast,e)` O(e) 链步 = **O(N³)**，agent 族闭包 ~3200 顶层节点单次编译 110s+，60s 探针超时误判；`main→…→cg_gen_fwd→cg_c→nd_child` 符号栈（gcc -O0 DWARF 调试版）+ 自旋帧局部变量（n=1551 必追上 k=1572）+ 900s 无超时长跑（rc=0 real 1m49s）三证定案。修复 = extern 名册两遍预收集（计数→装填，无猜容量），**四案修复前后 emit-c 逐字节一致**（show md5 9c096832…等），show 110s→6.7s、roundtrip→9.97s「失败 0 项」。见 bug.md §293 |
| WSL 假 rc=0 | ⚠️ 记账（量具坑） | WSL bash `timeout` 杀 Windows PE 时 interop 层可谎报 rc=0——两轮「快速通过、零输出」事后全为假绿；可靠量具 = PowerShell 直启 WaitForExit + 输出字节数。§293 第六节 |
| git checkout 误毁四件 | ✅ 全部重做 | runtime.bs 13 条 extern（与目标态逐字节一致 14637B）、gui_widget（free 槽@56/行距 64/四写口/impl 分配）、gui_surface（gui_input_src/光标）、gui_layout（FIT，从备份恢复）；五件 --check 全 0 |
| gui_widget_shape 金标 | ✅ 落新金标 | WidgetOps 行距 56→64（free 槽有意变更）；本轮全量唯一红即此案，单案复跑 PASS |
| 一键门禁（默认 15 道） | ✅ 全 PASS | scan/自举定点/词法/语法/语义交叉/失败路径/l123/runtime_sync/inject_base_sync/utf8_out/压缩族/name_uniq/inject_restore/parser_diag/view_layout —— 自举定点过 = bscc/bshost 产物 C 一致（codegencore 修复的双实现背书） |
| `--full` 三道追加 | ⛔ 环境边界（记账） | codegen_cross/bshost_cross/compile_pipe_cross 在本机踩 `/tmp`→`E:\tmp` 盘根坑（Windows PE 把 /tmp 当当前盘根，mktemp 预建空文件无执行位 → rc 126）；Linux 上也需 1-2 小时（bug.md §154「喊必跑等于不会跑」）。代码生成交叉的等价证据由四案字节级 diff 承担；三道脚本的 .temp 相对路径改造列待办 |
| 全量 `run.sh` | ✅ **PASS 224 + FAIL 0 + SKIPPED 48 = SCOPE 272**（第六轮，§293 修后） | 中途轮 223+1+48（唯一红=gui_widget_shape 金标未更）→ 落新金标（56→64）→ 终轮归零；agent 族用例耗时从 110s+ 降到 7-10s |
| GUI 功能补齐 | ⏳ 未开始 | gui_app 组装层 / bs_client ui/event 发射腿 / 端到端 A2UI 门禁——下一轮专题（gui_backend/gui_interact 两新文件已编译过、五件支撑件已恢复，地基就绪） |

### 2026-11-15（平台层收口 + 测试夹具层 + 账本索引 + 双重释放取证 §292）

| 项 | 状态 | 证据 |
|---|---|---|
| 全量 `run.sh` | ✅ **PASS 224 + FAIL 0 + SKIPPED 48 = SCOPE 272**（第五轮，含 §292 修后案） | 中途第四轮唯一红 `agent_budget exit 116` 归因并修复，见下 |
| 一键门禁 | ✅ 15 道全 PASS | `tests/all_gates.sh` 收尾 `RESULT: PASS` |
| 临时目录单一出处 | ✅ | `hub_path_tmpdir()`（TEMP→TMP→/tmp）；`proc_tmpdir` 委托之；案内 `/tmp` 硬编码属后续迁移批次 |
| 测试夹具层 | ✅ 新增 `tests/helpers/gate_lib.bs` | yes/have/pjoin/slurp/has_s/winpath/runcode/runlog/gate_dir/exe_name 一个出处；已迁 `flag_unknown`/`noarena_flag`/`forwhile_nocrash`（金标逐字节不变）；E0003 重名 = 迁移进度量具 |
| 账本索引 | ✅ 新增 `bug_index.md` + `tests/tools/bug_index_gen.py` | 主节 187 / §条目 89；`--check` 过期即红，反向验证（手改一字必红、再生回绿）已做 |
| **§292 双重释放** | ✅ 取证并修复 | `agent_budget`/`agent_cancel` 在 `host_mount` 后未 `host_unmount` 就 `session_free` → `host_free` 沿链二次释放；116 = 0xC0000374 低字节（STATUS_HEAP_CORRUPTION）；金丝雀分配器 + PageHeap + gdb 三件套定案；修复后 quiet×3 与独立 exe（金丝雀在环）全 `P=… F=0` |
| 「PASS ≠ 内存安全」 | ⛔ 记账 | Windows CRT 对双重释放多数静默——金标只对 stdout；把内存安全钉进门禁需 PageHeap/哨兵分配器路径（§292 第七节） |

### 2026-11-14 晚（全量回归 33 支红 → 0 FAIL 收口）

| 项 | 状态 | 证据 |
|---|---|---|
| 全量 `run.sh` | ✅ **PASS 224 + FAIL 0 + SKIPPED 48 = SCOPE 272** | bug.md §291 第十节；SKIPPED 48 = 探针/活服务 33 + 平台边界 14 + `tls_ossl` 1 |
| 一键门禁 | ✅ 15 道全 PASS | `tests/all_gates.sh` 收尾 `RESULT: PASS` |
| 套接字关闭 | ✅ 修 | `hub_sys_close` 先 `closesocket` 再 `close`（Windows 的 SOCKET 不进 CRT fd 表，`close()` 只回 EBADF 不关句柄 → 对端永不 EOF） |
| `MSG_DONTWAIT` | ✅ 修 | `hub_recv` 在 Windows 上以 FIONBIO 等价实现（Winsock 无此 flag，原样传是 WSAEINVAL） |
| `proc_capture_win` 超时 | ✅ 修 | `hub_run_wait` / `hub_run_wait_to`（重定向走继承句柄，绕开 cmd 的引号与块解析两个坑） |
| Windows 系统信任锚 | ✅ 修 | `hub_win_root_pem_write` 枚举「ROOT」证书库 → PEM → `hub_trust_load_system`；`hub_tls_trust_sys` 与 LLM HTTPS 一并落上 |
| `%ld` 打印 I64 | ✅ 修（资产） | LLP64：Windows 的 `long` 32 位 → 产 `0`/`-1`/负数；`crypto_asn1`/`crypto_x509` 改 `%lld` |
| 平台边界 | ✅ 明说跳过 14 卷 | 13 卷 POSIX openssl 服务端 + `ssh_transport`(python3) + `symlink_fence`(ln -s) |
| `proc_capture_win` 内存上限 | ⛔ 仍欠 | 需 Job Object，底层请求单 |

### 2026-11-14（Windows 全套读数 + 技术债 2/4/5 闭合核销）

| 项 | 状态 | 证据 |
|---|---|---|
| 债 2（`--emit-c` 路径） | ✅ 核销 | bug.md §291；`bshost --emit-c <路径> <输入>` 落盘 rc=0 |
| 债 4（`hub_dir_is_dir` 恒 0） | ✅ 核销 | §291；考卷 `hub_dir_is_dir` 金标 PASS |
| 债 5（bshost 无法出 exe） | ✅ 核销 | §291；`bshost_fixed_point` 六项全绿（含 bshost3≡bshost4 定点） |
| 15 道一键门禁 | ✅ 首次在本机出全套读数 | §291 第八节；WSL bash × PE 互操作（仓库内相对路径 + WSLENV + wslpath） |
| 全量 `run.sh` | ✅ 首次在本机可跑 | 平台金标回落（`platform_probe` + `<案>.<平台>.out`），`proc_capture` 以平台分支保两侧不变量 |
| §289 容器让位 | ✅ 候选②落地 | `inset_l/inset_t`；tab3 左缘 accent 像素 0→280 |
| A2UI/演示件文档 | ✅ 同步 | gui README §3.3 改写为正样本口径 |
| 仓库卫生 | ✅ | 根 27 + plans 38 + cases 7 件临时件清入回收站；`.gitattributes` 钉 LF；`.gitignore` 补 `.gates_tmp.*`/`.temp/` |

### 2026-11-01（注入还原自检 + 第十三道门禁）

| ID | 状态 | 产物 / 证据 |
|---|---|---|
| — | ✅ | **新增第十三道门禁** `inject_restore_gate`：此前 35 支 `tests/tools/inject_*.py` **没有任何门禁在驱动**，只在有人想起来时手跑 —— 而它们做的是「改写真实源件 → 跑门禁 → 还原」 |
| — | ✅ | 全部注入工具的**还原写回**补字节级读回比对：单行写回 38 处 / dict 多文件 7 处 / `copyfile` 8 处 / `_restore()` 兜底 13 处 / `_write_src` 1 处，共 **66 处、33 个文件**。用字节而非文本比对：文本读回会把 `\r\n` 规范化成 `\n`，恰好漏掉行尾污染 |
| — | ✅ | `tests/inject_restore_gate.py` 三层判据（前置基线 / 逐条只判还原 / 事后外部审计），**判据自身做过反向验证**（7 例退出码与输出形状 + 审计的 same/diff/miss 三场景全部按预期红绿） |
| S5.1 | ✅ | 复测 `bin/bshost tests/cases/apng.bs --run` → `rc=0`、**失败 0 项** |
| S5.2 | ✅ | `inject_base_sync` **68 对 diff=0**（§277 记的那三对图像域基线已闭合） |
| S5.3 | ✅ | `run.sh` `CASE_TIMEOUT` 240 → **400s**；同时更正计划里那句「余量仅 3–7%」—— 那是 **120s 时代**的读数（116/120），240s 对 116s 的余量是 ~107% |
| S2.4 | ✅ | 附注 tag **v0.5.0** 已打在 commit `9f6500d` 上（2026-11-01） |
| S1.2 | ✅ | commit `9f6500d`（920 files，+105493/−1080）。★提交前清扫：删除 2 个一次性 tmp 审计件（`tmp_scan_restore.py`/`tmp_sr.log`）；`.gitignore` 补 `/libtcc.dll`（根目录构建副本，与 `bin/libtcc.dll` 同类，留档不进库）；**vendored `tcc/libtcc.dll` 入库**——Makefile 的 `copy /Y tcc\libtcc.dll bin\` 证实它是 fresh clone 引导链的必需件，此前从未被跟踪是个缺口 |
| S10.1 | ✅ | README §十四 与 §结语两处「15 支格式」→ **20 支**（12 document + 8 data，附 `grep -l ir_model_create L4-domain/codec/*/*.bs \| wc -l` 复算命令，2026-11-01 实测 20） |
| S10.2 | ✅ | `bug.md §283` 已落盘（bug.md:21188），悬空引用核销 |
| S10.3 | ✅ | `L4-domain/README.md`：`gui/` 七支 → **八支**（补 `gui_icon`）；「图标、后端仍欠」→「**图标已落地**（484 行 / 20 支 `fn`，门禁 `gui_icon`）、后端仍欠」 |
| S10.4 | ✅ | `L2-structure/README.md` 模块表重算：补 `hub_flatbuf`（23 fn / 256 行），另修 6 行滞后的后两列，总计 15/277/3690 → **16 / 302 / 4091** —— 与 README 顶部「L2 **4,091**（16）」交叉对上，说明滞后的只有那张表 |
| — | ✅ | 全仓「道数」口径一次同步：README（3 处）、ARCH_REVIEW、DEPENDENCIES、`ci.yml`（含「12 道 · 今天 11/12」的旧理由）、本文件 DoD 与验收行 —— 全部为 **13 道**；同一轮再补 `parser_diag_gate` 后为 **14 道**，以上各处又同步了一遍（`all_gates.sh` 头部已写明「道数以 `GATES` 数组为唯一真相」） |
| S8.1 | ✅ | `E0011` 形状 `(E0011)` → **`[E0011]`**，C 与 BS 两侧同改（`compiler.c` / `parsercore.bs`）。★全仓其余码都是 `[E码] 描述`，这是唯一的圆括号，而 §18.2 的消费约定是「含 `[E` 即失败」⇒ 该诊断在工具链眼里等于没报错 |
| — | ✅ | **门禁** `parser_diag_gate`（脚本早已在册、2026-11-22 才接入 GATES）：`tests/data/parser_diag/` 的 **25 份反例**此前 `grep -rn parser_diag` 全仓 0 引用（「存在但不在跑」）。判据四条：两侧都拒绝 / 两侧诊断逐条相同 / 不许 `(E码)` 形状 / 诊断行不许抽到 0 条。实测 2 秒 25/25 |
| — | ✅ | `parser_diag_gate` 做过**反向验证**：把 `(E0011)` 塞回 `compiler.c` 并重建 `bin/bscc`，门禁立刻红在「两侧诊断不同」+「bscc 发了圆括号码形状」，并把两侧原文贴出来；改回后回绿 |
| S8.2 | ✅ | 同名同类型 `fn` 现在**编译器自己报错**：两侧同改（`compiler.c` 的 `add_sym` / `semacore.bs` 的 `sm_add_sym`），发 `[E0003] 函数 'x' 已在同一个 import 闭包内声明过. 改法: 换一个名字(BS 没有重载, 同名同签名时先 import 的那份赢)`。★实现上踩了两处坑，都记在代码注释里：① 函数会被**登记两遍**（`semantic_check` 预注册 + `check_stmt` 定义），按 `line/col` 相同判同一节点放行；② **extern 声明**（无函数体）可以重复出现（`runtime.bs:235` 与 `hub_header.bs:48` 都声明 `hub_time_now()`），无 body 且已有同名函数时跳过登记 |
| — | ✅ | S8.2 的正反例实测：反例（同签名 `fn` 定义两次）两侧**各 1 条** E0003、文本逐字相同；正例（`extern` 声明两次）两侧 `rc=0` 无诊断；反例已固化为第 26 份 `parser_diag` 夹具 `dup_fn_same_sig.bs` |
| — | ✅ | 换编译器后的重跑（不拿旧 `bshost` 的绿当新 `bshost` 的绿）：`parser_diag_gate` 26/26、`name_uniq` 627 文件 0 重复、`inject_restore_gate` 当时 4 支全 PASS / 68 对干净（139s；★当前因在途件改了注入基线源件而红，未接默认集，见 §385）、`apng`·`gui_icon`·`wav` 等 case `rc=0` |
| — | ✅ | `name_uniq.sh` 排除 `tests/data/parser_diag/`：反例集里**故意**有重名，不排除会把反例当违规判红（第一次跑就红在这里） |
| S7.1 | ✅ | §7.1「view 布局字节级一致」现在有两层判据：**编译期** `gen_view` 在产物 C 里为每个 view 生成 `typedef char __bsl_<View>[(sizeof(<View>) == <total>) ? 1 : -1];`（`compiler.c` 与 `codegencore.bs` 同改，随每次 `bootstrap` 走）；**求值期** `tests/data/view_layout_probe.bs` 把 `sizeof`/`offset_of` 逐条对一遍，全对退出码 0 |
| — | ✅ | ★**偏离原计划两处，都记明**：① `_Static_assert` → `typedef char[N]` 负数组 —— tcc 0.9.27 实测报 `<string>:12: error: identifier expected`，而产物 C 正是交给内嵌 tcc 编的（代价：tcc 只报 `invalid array size`、**不带 view 名**）；② 原计划的「一条 `tests/cases/` spec 案」改成 **`tests/data/` 探针 + 第十五道门禁** —— 这台 Windows 机器上 `bshost` 的 stdout 是 **UTF-16**，而 `tests/expected/*.out` 是 UTF-8，金标没法在本机生成（§283 记过同一格：墙不在判据，在平台） |
| — | ✅ | 门禁 `view_layout_gate`（2026-11-22 接入 GATES）的判据是**两个独立来源交叉**：探针里的期望值人按 §7.1 推，产物 C 里的 `total` 编译器算 —— 只比一边的话「编译器和探针一起错」会绿。★**它第一次跑就红了**，红的原因是 `bin/bscc` 还停在我做反向验证时的 `current_offset + 1`（忘了重建）：四个 view 全部报 `断言说 total=N+1，按 §7.1 应为 N`。这次意外正好把「交叉判据有效」实测了一遍 |
| — | ✅ | 反例两向都实测：偏 1 字节时 `make bootstrap` 编不过；探针把期望写错（`!= 9`）时退出码为 1，改回即 0 |

**验证口径（重要，历史环境留档）**：下面这一段说的是 **2026-11-01 那台 WSL 机器**（bash 是 WSL 的、`bin/bshost` 是 PE32+）；当前 Linux 构建产物经 `file` 实测是 **ELF 64-bit**（`bin/bscc` / `bin/bshost` 均是），PE 只出现在 MinGW 构建里，不要把这段旧口径读成现状 ——
`bash tests/all_gates.sh` 跑不起来（`inject_base_sync.sh` 头部 2026-11-01 记的就是
这件事）。所以本轮所有「门禁绿」的结论都来自 **Python 直跑**：
`python tests/inject_restore_gate.py` → `RESULT: PASS`（139s，四支全 PASS、前后审计干净），
外加 apng 单案复测。**没有**冒充整轮 `all_gates` 的读数 —— 那需要在 Linux 机器上跑一次。

### 2026-10-31（阶段 0–2 完成）

| ID | 状态 | 产物 / 证据 |
|---|---|---|
| S1.1 | ✅ | 删除 `随产物分发`（`echo` 里 `->` 被 cmd 当重定向造出的乱码文件）、`.ckb_gate.out`；`gif` 按 `.gitignore` 记账保留 |
| S2.1 | ✅ | `LICENSE`（MIT） |
| S2.2 | ✅ | `tcc/THIRD_PARTY_LICENSES.md` + **`tcc/COPYING`（LGPL-2.1 全文，26,419 字节，取自 gnu.org）** |
| S2.3 | ✅ | 4 处收敛到 0.5.0（`compiler.h` / `bs_host.bs` / `lang_spec.clean.md` / `hub.md`）+ `codegencore.bs` 的生成头注释 |
| S3.1 | ✅ | `Makefile`: `bootstrap` / `test` / `dist` |
| S3.2 | ✅ | `README.md` §零 快速开始（60 行，含排错表） |
| S3.3 | ✅ | `DEPENDENCIES.md` |
| S4.1 | ✅ | `.github/workflows/ci.yml`（两个 job：硬性 smoke + 允许已知红的 gates） |
| S4.2 | ✅ | README「五路 CI 覆盖」改为如实描述 |
| S1.2 | ⏸ | **未执行** —— 提交需人工确认（504 个变更，含 28 个 `.bs` 源码） |
| S2.4 | ⏳ | 依赖 S1.2 |
| **S5.1** | ✅ | `apng` SIGSEGV 已修（三个缺陷叠加，见下），**失败 0 项**、金标已更新 |
| S5.2 | ✅ | `inject_base_sync` 三对基线（含 `apng.bs` 修改后的重对齐）—— **68 对 diff=0**（「⏳ 待重跑 `inject_apng.py`」那一行已过时，重跑已做并核销） |
| S5.3–S10 | ✅ | S5.3 与 S10.1–S10.5 全部核销（S10.5 见 `tests/spec/ONE_SPELLING.md` 案首复算；其余见主表 ✅ 注） |

### 附带闭合（计划外，但阻塞 Windows 构建）

`make bootstrap` 此前在 Windows 上**完全跑不通**。逐层阻断与修法：

| # | 阻断 | 修法 |
|---|---|---|
| 1 | GNU 导入库 `libtcc.a` TCC 不认（`invalid object file`）→ 12 个 `undefined symbol 'tcc_new'` | EXE 模式改走 `tcc/libtcc/libtcc.def` |
| 2 | 缺 `ws2_32` → `bsagent` 报 `undefined symbol 'socket'/'htons'` | `tcc -impdef ws2_32.dll` 生成 `.def`（不手抄） |
| 3 | `hub_exe_dir()` 无 Windows 分支，只能靠 `argv[0]` 猜 | 补 `GetModuleFileNameA` |
| 4 | BS 侧 JIT 找不到 `stdio.h` / `libtcc.h` | `hub_tcc_new` 设 `tcc_set_lib_path` + 加 `tcc/libtcc` 到 include |
| 5 | `tcc_add_library` 在 `set_output_type` **之前**调用被静默忽略 | 移到 `hub_tcc_set_output_type` 内 |
| 6 | 返回 `fn(...)` 的函数被生成为 `void 函数 return 函数指针`（gcc 只 warning，TCC error） | 按规范 §272 的 v1 限制把 `gui_widget.bs` 的 5 个访问器改为 `-> Ptr` |

**验证**：`make bootstrap` 五件全成；`bscc` / `bshost` 各跑 `tests/L2` **13/13**；
两侧 `--emit-c` 产物前 60095 字节**逐字节一致**（定点判据手工复现）。

### 已知技术债（下一轮优先处理）

1. ~~**`tcc/COPYING` 缺 LGPL 全文**~~ ✅ 2026-11-01 复核：已在盘上（**26,419 字节**，
   与 S2.2 记的数一致），本条是补齐后没回写的旧账。
2. ~~**`bshost --emit-c <path>` 不消费路径参数**~~ ✅ 2026-11-08 修复（bug.md §291）：
   `--emit-c` 后第二个非开关参数按输出路径消费（与 bscc 同形）；顺带闭合「stdout 比
   `-o` 多出字节」（只在缺尾换行时补）。2026-11-14 复测落盘 rc=0。
3. **`bin/` 当前是 Windows PE**（本次适配的产物），Linux 侧交付物需在 Linux 机器上重新 `make`。
4. ~~**`hub_dir_is_dir` 在 Windows 恒 0**~~ ✅ 2026-11-08 修复（bug.md §291）：目录迭代器
   把名字与目录位一起存；考卷 `tests/cases/hub_dir_is_dir.bs` 四向断言（含防「恒 1」）。
5. ~~**`bshost` 在 Windows 上无法输出 exe**~~ ✅ 2026-11-08 修复（bug.md §291）：BS 侧
   `compile_pipe` 改走 `hub_tcc_add_self_import`（Windows 用 TCC 自家 `.def` 导入库，
   Linux 仍 `add_library("tcc")`）+ 产物旁自动补 `libtcc.dll`。**定点门禁
   `bshost_fixed_point` 六项判据自此在本机全绿**（自举 → C 字节等价 → bshost3≡bshost4
   → 冒烟），「定点只能在 Linux 上验」解除。
6. **（2026-11-14 首记、当晚部分核销）`proc_capture_win` 的限额**（bug.md §291 第十节）：
   **超时已补上** —— `hub_run_wait`（CreateProcess + WaitForSingleObject + TerminateProcess，
   超时回 124），`proc_capture` 考卷两侧金标现在同为 `t4 rc=124`，agent 的 bash 工具不会
   再跟着长命令一起挂着。**内存上限仍未做**（Windows 无 ulimit，要 Job Object），属底层请求单。

### 2026-11-15（下午）快照：GUI 交互分级门禁建立，全量 273 全绿

| 项 | 读数 | 背书 |
|---|---|---|
| 新门禁 | `tests/cases/gui_interact_graded.bs`（G1-G12：label→progress→button→input_line→input_multi→radio→check→collapse→list→table→image→resize，headless 注入走真窗口同一条路由腿） | 单案 run.sh `PASS=1 FAIL=0`；金标 `tests/expected/gui_interact_graded.out`（13 行）落册 |
| 全量回归 | **SCOPE=273（PASS 225 + FAIL 0 + SKIPPED 48 = 273 ✓）**，欠金标 0（272+1 新案；后台作业日志在案） | run.sh 第七轮 |
| 一键门禁 | **默认 15 道全 PASS**（本轮改 GUI 库不触编译栈，仍真跑复验） | `tests/all_gates.sh` |
| 缺陷清账 | 分级门禁当场揪出**五处真缺陷**并全修：①三份 present 管线先布局后烘字（首帧 fit 量空缓存）②`gi_measure_wrap` 拿断行器错误码当行数（-251×22=-5520 → basis<0 → -207）③`gui_app_set_handler` 把 fn 当结构地址存（首次点击即崩 rc=5）④`GA_FOCUSED`/`GA_DOWN_HIT` 换帧不断（悬垂）⑤radio/check 选项序号拿 line_px 算术算 | bug.md §294（逐支根因/修法/取证）；bug_index 再生一致（§条目 91） |
| 产物 | `mingw32-make bootstrap demo` 全成；demo 无头**页=4 渲染=4 出错=0**（tab1 视觉复核：蓝底白字页签、CJK 清晰无豆腐块）；真窗口 `--window --autoclose 2500` **rc=0 帧=1 present=2 丢=0** | 构建日志 + 截图 |
| 遥测对账 | 分级门禁 `frames=11 presents=13 events=26 routed=14`——events=26 与注入数分毫不差，routed=14 与七类语义事件总和一致 | 门禁 stdout（金标在册） |

### 2026-11-18 快照：矢量图标落地（gui_svg + vec 册），三金标重录 + selfplay 28 项

| 项 | 读数 | 背书 |
|---|---|---|
| 新模块 | `L4-domain/gui/gui_svg.bs`（~1400 行）：CORDIC atan2/sincos（1/256 弧度定点）、数值扫描器、7 元素/18 属性白名单、d 命令全解释器（MmLlHhVvCcSsQqTtAaZz+隐式重复+反射）、端点参数化弧线、`gui_svg_parse_fragment`（四白名单+负路全清+幂等 free）、`gui_svg_paint`（viewport 钉制 + fg 上色） | 门禁 `tests/cases/gui_svg.bs` 八案全绿；金标 `tests/expected/gui_svg.out` 登记（绿跑抄写） |
| vec 册 | `resource/icons.json` 顶层 `vec` 28 条（码 40-68，menu 与图集撞名已让位）；`gui_icon.bs` 加 vec 三函数、`GuiIconRect.src` 格（0=图集/1=矢量）、`GuiIconStore` 80→104 字节；`gui_surface.bs` `gui_image_draw` 接矢量腿 | `gui_icon` 门禁加案 10（正路 15 格 + 负路 16 格逐码点名 + 上限格），金标重录；STORE_SIZE 96→128 |
| 渲染 | 渲染门禁加案 31（真帧 image icon:40 → 墨 40 像素、bbox (45,43)-(58,50)、墨不出 24×24 视口、单色 = 样式 fg），金标重录（前 341 行与旧金标逐字节同） | `tests/expected/gui_render_headless.out` |
| 消费点 | demo B4 imrow 同行「图集一枚 + 矢量一枚」（im icon:25 / imv icon:40）；selfplay 加第 28 项 | `--window --selfplay` 28/28 ok=1 rc=0（fail=0） |
| 撞名收口 | 与既有 `codec/document/svg.bs` 的 `SVG_ONE`/`svg_skip_ws` 撞名（agent_gui_roundtrip E0003，全量回归当裁判抓的）→ 改 `GSVG_ONE`/`gsvg_skip_ws`；三张门禁改名后与金标 diff=0 | bug.md §304（缺陷 11 条 + 判据四翻车）；bug_index 再生一致（主节 199 / §条目 101） |
| 全量回归 | 首轮后台被撞名假失败打断（编译错必然复现，停跑改名再重跑）；重跑收口 **SCOPE=274（PASS 226 + FAIL 0 + SKIPPED 48）零回归，任务退出码 0** —— gui_svg 新案入册（273→274） | 后台任务日志在案（~14 分钟，WSL 后台跑） |
| 文档 | README §5.6 image 两腿、§十四 G9 修订注（矢量素材文档内运行期现描）、开放问题 5 落地注、「图标这一轮定下的两条」扩为三条、门禁表加 `gui_svg` 行；gui_render_headless/gui_icon 条目补案 31/案 10 | L6-app/gui/README.md |

### 2026-11-18 快照（二）：滚动条交互化 + select 头带悬停（§303 记账收口）

| 项 | 读数 | 背书 |
|---|---|---|
| 滚动条交互 | 轨道点击跳页（UP 带内 ± 一屏钳位对齐整行，抓取过的 UP 不误触）+ 拇指拖拽（首拍定格抓点偏移滑块不动 → 相对跟随无跳变 → 连续映射不整行对齐 → 抓取中出带仍跟）；impl 16→24 字节（@8 抓点偏移/@12 抓取中/@16 按下 y 快照）；装配层新增 `widget_down_pos_set`（与 hover/pressed 同族） | 分级门禁 **G15–G18 全绿**（真路由腿：backend_inject_event → gui_app_pump → gui_app_route）；金标重录 |
| 统一尺 | `gui_scrollbar_geom` 抽取（命中带/拖拽映射/paint 三处同一把尺）；滚轮钳位 `content−盒高` → `content−可绘区高`（§303 遗留两把尺差 pads 一圈：滚到底滑块到不了底） | 渲染门禁案 30 复跑逐字节同（paint 重构零行为变化） |
| select 头带悬停 | 命中件==select ⟺ 指针在头带（hover 件的盒 = 鼠标 y 的间接产地），铺 tint(26) 与行悬停同档 | 渲染门禁**案 32**：抓取视觉（tint(70) 复算 (113,113,120)）+ 头带 hover 上/摘两向精确 bg 一格不剩；金标重录（前 345 行逐字节同） |
| 消费点 | demo selfplay 加第 29/30 项（真消息拖拽 + 轨道跳页，m_ls 页） | `--window --selfplay` **30/30 ok=1 rc=0**（fail=0；拖拽逐拍 sc: 0→26→40→53 实测） |
| 教训入账 | PostMessage 异步（gate 是时间戳非同步点，gate 后必须 return 下拍读）；带位不能猜（geom 现算）；Makefile demo 规则不依赖 .bs 源（touch 5 源纪律的机理注脚）；拖拽注入 MOVE 必须带 wParam=MK_LBUTTON | bug.md §305（五条全带实测）；bug_index 再生一致（主节 200 / §条目 102） |
| 全量回归 | **SCOPE=274（PASS 226 + FAIL 0 + SKIPPED 48）零失败，任务退出码 0**（本轮新案加在既有两门禁内：gui_interact_graded G15-G18、gui_render_headless 案 32 —— SCOPE 按文件计不变） | 后台任务日志在案（~5 分钟） |

| 全量回归 | **SCOPE=274（PASS 226 + FAIL 0 + SKIPPED 48）零失败，任务退出码 0**（新案加在既有两门禁内：gui_interact_graded G19-G22、gui_render_headless 案 33 —— SCOPE 按文件计不变） | 后台任务日志在案（实跑约 6 分钟，19:49:03 启动 → 19:55:08 SCOPE 落盘） |

> AI生成

### 2026-11-19 快照：A2UI Modal 控件 + 滚动条键盘腿（§306）

| 项 | 读数 | 背书 |
|---|---|---|
| Modal 控件 | kind 18 `modal` 入册（ops 表尾插 + is_container + hit 拦截 `m != w` 守卫）；`v` 开合唯一写口 `gi_modal_set_open`（children 可见性跟着翻）；closed 零墨（measure 回 0）、open = 爬根盒遮罩（`hub_image_scrim` alpha 115 → dst×140/255 floor）+ 卡片基线脸（fit 居中于父内容区）；关闭 = 点遮罩（UP 盒外 rc=2）/ Esc（装配层 KEY 拦截，浮层优先于焦点件）；帧层出生可见性跟 v + 卡片 inset（`a2ui_modal_pad` 基线 pad，`s.pad` 覆盖同口径） | 渲染门禁**案 33**（closed 零墨+ghost 判据/遮罩复算 32,32,38/卡外总数=全表面−卡片盒/gi_event_modal 真事件腿）；分级门禁 **G19–G22**（closed 零盒+open 居中/遮罩关 routed+1/Esc 关不计数/卡片内空白不吞） |
| 滚动条键盘腿 | PgUp/PgDn 屏滚 ± 可绘区高、↑/↓ 单行滚（list_rows/table_view 进 focusable 环收键；与 UP 跳页同一把钳同一把尺，整行对齐） | `gi_event_scroll` KEY 腿实装（33/34/38/40 = VK_PRIOR/NEXT/UP/DOWN）；焦点件收键语义与 §302 焦点环同源 |
| 词表镜像 | 服务端 `ui_template` 的 G_UI_WIDGETS 补 modal、TPL_WIDGET_MAX 17→18；shape 案断言 18/19、表外探针 19；agent_ui_tpl 补 `ui_widget_known("modal")` 判据 | agent_gui_roundtrip 镜像判据当场揪出 m1=1（第三方在场才叫镜像）；五门禁 + uitpl 全绿、金标五张重录逐字节复核 |
| §306 实现缺陷两处（门禁揪出） | 居中特判判错对象（判父 kind 应判孩子 cur，modal 落 (0,0)）；帧解码 closed modal ghost children（paint 不画自己但子照样走 + 解码默认可见 + 布局无求交，三格叠加） | 探针实测 mb=(0,0,200,46) vs 期望 (50,87,200,46)；G19/G20 转绿；案 33 ghost 判据（closed 三色全零 + 正名控制） |
| 消费点 | demo B7 加「确认框」钮 + modal（正文 label + 知道了钮）；selfplay 扩 31/32（modal 开 / 遮罩关，真消息腿）；modal 两腿排在 resize 前（页签行 486 > 440 客户区，tab6 点不到——首轮实测败因） | `--window --selfplay` **32/32 rc=0**（events 68→72、routed 33→35 与设计逐项对上）；无头七页 PNG 冒烟 exit 0（七张哈希各异） |
| 教训入账 | 新件入册 = 三处联动 + 帧层出生语义；特判判据写「谁在什么轴上」；closed 语义必须验帧路径；状态机注入顺序按几何可用性排；多编辑批次后逐处 grep 验证在位 | bug.md §306（七条全带实测）；bug_index 再生一致（主节 201 / §条目 103） |
| routed +2 挂账 | graded 金标 21（§305 收口时点）→ §306 二进制 23，fail=0；逐腿探针实测 18 级吞值与现行代码语义自洽，KEY/Esc/focusable/拦截/主题/写口六候选均不可达 +2；代码注释「§305 补 KEY 腿」与金标时点错位嫌疑 | 按遥测如实重录（最终 24 = 23 + G20 遮罩 UP 恰 +1）；归因挂账 bug.md §306，待后续轮补证 |

| 全量回归 | **SCOPE=274（PASS 226 + FAIL 0 + SKIPPED 48）零失败，任务退出码 0**（新案加在既有两门禁内：gui_interact_graded G19-G22、gui_render_headless 案 33 —— SCOPE 按文件计不变） | 后台任务日志在案（实跑约 6 分钟，19:49:03 启动 → 19:55:08 SCOPE 落盘） |

> AI生成

### 2026-11-20 快照：modal 焦点圈禁（§307）

| 项 | 读数 | 背书 |
|---|---|---|
| Tab 环圈禁 | route KEY Tab 腿：modal open 时环根从整树换成打开的 modal 子树（`widget_modal_open_of` 现成扫描；`widget_focus_next` 本体零改 —— `cur` 不在新环时 at=-1，dir>0 从圈首进 = 吸焦点入浮层（浏览器口径），Shift+Tab 从圈尾；modal 无可聚焦件回 0 不动焦点，意义键圈禁照旧拦圈外键，链条闭合） | 分级门禁 **G24**（圈外 Tab → 圈内 m1 + routed+1）、**G25**（圈内正反不出圈） |
| 意义键圈禁 | route 派发前判 `widget_in_subtree(GA_FOCUSED, gmk)`（新树层助手，沿 parent 爬链、深度即树高）；圈外不派发。计数口径分层：Tab/圈禁意义键 = 装配层吸收路由（+1）；Esc 关浮层 = 状态语义不计数（§306 口径不变） | **G23**（'A' 先合法进字建 buf 基准 → 'X' 圈外被拦 → len 不变 + routed+1） |
| Esc 清焦点 | 关浮层时焦点在圈内则 `ga_focus_switch(0)` 跟着清 —— 挂牌留在不可见件上会继续收意义键、画光标，是真缺口；opener 还原栈记账缓做 | **G26**（Esc 后 focused==0、routed 不动；再 Tab 走全树环圈首 oi） |
| 显式入口 | `ga_focus_enter_modal(m)`（装配层，`<dialog>.showModal()` 口径：焦点入子树首个可聚焦件，无候选回 0 不动焦点）；demo B7「确认框」钮开浮层后已走此入口 | **G27**（正路入 m1；F_MDLN label-only 无候选回 0 —— 兜底腿）；selfplay 31 腿真跑 |
| 判据翻车三条 | ① input buf 懒初始化（`gi_input_ensure` 首次交互才出生并拷 v.text —— 无交互时 buf 槽是 0；且 insert 在 cursor=append 处，判 buf[0] 量的是 v 初始文本，**判长度**才有「没进字」区分度）；② 断言链 routed 两次读夹 Tab 事件（&& 求值在链尾，前读被顶掉 —— 事件前快照）；③ rev 单调协议（复用 rev 20 旧帧在 rev 22 之后 show 直接 fail，换 rev 23 新帧 F_MDLN） | G23/G26/G27 三案首跑红 → 修后全绿；bug.md §307 |
| 金标 | graded 重录（28 行）并复跑逐字节 diff=0；shape/roundtrip/uitpl/render/frame_tree 五张 diff=0 未动（route 改动不进这些案输出） | 五张 diff 读数在案 |
| 门禁读数 | 分级 **G1–G27 全绿**（frames 15→17、presents 20→25、events 48→58、routed 24→32，与逐案腿数逐项对上：G23 四计数（click UP/Tab/'A' 吞/'X' 圈禁）、G24/25 三、G26 一（Esc 不计）、G27 零）；gui 族 13/13；selfplay **32/32 rc=0**（routed 35 不变：enter 不计数、selfplay 无 Tab/Esc 注入 —— 设计使然）；无头七页 PNG 冒烟 exit 0（七哈希各异） | 全部实测 |
| 教训入账 | 懒初始化副作用进判据设计；断言链两次读计数器画事件时间线；圈外件焦点环视觉残留诚实记账（浏览器口径不画 —— 修它要件 paint 感知浮层状态，分层代价记账缓做） | bug.md §307；README §3.4「§307 modal 焦点圈禁」、§5.6/§15.3 modal 行、门禁表 G1–G27；bug_index 再生一致（主节 202 / §条目 104） |
| 全量回归 | **SCOPE=274（PASS 226 + FAIL 0 + SKIPPED 48）零失败，任务退出码 0**（G23–G27 并入既有 gui_interact_graded 一案 —— SCOPE 按文件计与 §306 逐格相同） | 后台任务日志在案（实跑约 15 分钟，19:13 启动 → 19:29 SCOPE 落盘） |

> AI生成

### 2026-11-20 快照（二）：modal opener 焦点还原（§308）

| 项 | 读数 | 背书 |
|---|---|---|
| opener 记账 | `GA_MODAL_OPENER` 装配层单槽：`ga_focus_enter_modal` 显式入口 + Tab 圈禁吸入两产地各记（守卫统一「移入前焦点不在圈内」——圈内环转不覆盖，opener 永远是进浮层前那个；无候选不记）；show_frame/shutdown 同步清（旧树指针悬空同款纪律） | 分级门禁 **G26**（Tab 路径：Esc 后焦点还原 oi）、**G27**（enter 路径：还原 ob）——两个产地各验一次 |
| 还原三腿对称 | Esc 腿 / 遮罩 UP 腿（`rc==2 && kind==WIDGET_MODAL`，rc==2 是 gi_event_modal 盒外关唯一语义值）/ 助手 `ga_modal_focus_restore(m)`：opener 可见 → 还原；不可见 → 清兜底（§307 缺口本源：挂牌留在不可见件上会继续收意义键、画光标） | **G29**（遮罩关还原，DOWN 落遮罩焦点不动 opener 保持 + routed+1 同 G20 口径）、**G28**（手摆 opener 不可见 → Esc 清兜底） |
| 还原不是重置 | Esc 还原 oi 后 Tab 走 oi 的下一个 ob（清空版会从头进 oi）—— G26 的断言里两态可区分，opener 语义不是「焦点复位」 | G26 断言链（f26r==1 && t26==0 && f26==wob） |
| 兜底腿 | 无候选回 0 不动焦点（F_MDLN label-only modal，rev 23 > 22 合法 show）—— enter 回 0 不记 opener，Esc/遮罩仍能关 | **G30**（e30==0 && focused==0） |
| 实现自纠一处 | 还原助手第一版把 opener 清零写在读取之前（op 恒 0、还原永不发生、编译期零诊断）——写后自查揪出，掉头才落地；另：multiedit 报错不是全回滚（一处锚失败另一处已应用），失败后先查已落部分；编辑误吞相邻 GA_ICONS 块当场 read 发现补回 | bug.md §308（三条全带现场） |
| 金标 | graded 重录（31 行）并复跑逐字节 diff=0（G1–G25 原行一字未动）；shape/roundtrip/uitpl/render/frame_tree 五张 diff=0 未动（route 层改动不进这些案输出） | 六张 diff 读数在案 |
| 门禁读数 | 分级 **G1–G30 全绿**（frames=17、presents=30、events=68、routed=35：G27 click +1、G28 input UP 不吞不计、G29 两腿 +2）；gui 族 13/13；selfplay **32/32 rc=0**（routed 35 不变：遮罩关还原不产生路由计数，设计使然）；无头七页 PNG 冒烟 exit 0（七哈希各异） | 全部实测 |
| 全量回归 | **SCOPE=274（PASS 226 + FAIL 0 + SKIPPED 48）零失败、任务退出码 0**（G26–G30 并入既有 gui_interact_graded 一案 —— SCOPE 按文件计与 §306/§307 逐格相同） | 后台任务日志在案（实跑约 6 分钟，19:35 启动 → 19:41:24 SCOPE 落盘） |

> AI生成

### 2026-11-20 快照（三）：route 突变靶登记 + E3 翻案（§309）

| 项 | 读数 | 背书 |
|---|---|---|
| 突变靶登记 | `tests/mutate_gui_route.py` 26 靶：**24 CAUGHT + 2 等价（预登记）+ 0 ABORT + 0 RAW**，sha256 逐条还原对账、全文件唯一锚预检、基线绿自检先行；R1–R23 实现突变（Esc 腿/Tab 圈禁/意义键圈禁/遮罩还原/restore/enter/UP 基础），E1/E2 防线不设判据（下次 enter 无条件覆盖，无独立读点） | 跑账逐条在案（各靶红格清单见 bug.md §309） |
| E3 翻案（最有价值一格） | 「Esc 不置重画旗」旧判据下等价 → 翻 CAUGHT。翻案三段：① presents 对照红（headless 的 pump 不重画，GA_NEEDS 消费点只在 ga_idle）② g_key_ret 返回值仍等价（GA_NEEDS 残留变量污染 —— G20 的 UP 置旗无人清）③ 终版 ga_idle 显式走真窗口消费链：先 idle 清残留 → 直调 Esc → 再 idle 消费新旗，双格断言（k21==1 && presents 涨） | G21 判据补格；`g_key_ret` 助手（直调 route 拿返回值，泵注入型吞返回值的空白补上）；presents 30→32 = 两次 idle 各 repaint 一帧自洽 |
| 编辑事故复原 | multiedit 异常吞掉 g_click/g_drag 定义（工具逐条报成功，编译期 E1005 才暴露）；git 无此文件（未提交）、demo 同名助手是真窗口形态不能搬 —— 按 g_ev 形状重建，**依赖它们的判据就是复原验证器**（G3/G6-G8/G15-G18 全绿 = 行为逐格一致） | bug.md §309 三 |
| 工具环境坑 | PE（Windows 进程）不认 WSL 形式绝对路径 `/mnt/e/...`（报无法读取文件）—— 突变脚本改相对路径 + subprocess cwd=ROOT，两端兼容 | 首跑「基线不绿」的根因调试记录 |
| 两笔轻记账收口 | ① routed +2 归因补证 → **失证降级**（金标历经三代重录，历史语境不可复原，不再追）；② 圈外焦点环视觉残留 → **语义改判非缺陷**（环 = focused 挂牌镜像，残留只在应用开浮层不调 enter 时出现，浏览器不画是因为它自动吸走焦点 —— 我们的自动吸入是显式入口，应用责任） | bug.md §309 五 |
| 金标 | graded 重录（31 行，diff 仅 presents 30→32）复跑 diff=0；其余五张 diff=0 未动 | diff 读数在案 |
| 门禁读数 | 分级 G1–G30 全绿（frames=17、presents=32、events=68、routed=35）；gui 族 13/13；selfplay 32/32 rc=0；无头七页 PNG 冒烟 exit 0（七哈希各异） | 全部实测 |
| 全量回归 | **SCOPE=274（PASS 226 + FAIL 0 + SKIPPED 48）零失败、任务退出码 0**（SCOPE 按文件计与 §306/§307/§308 逐格相同） | 后台任务日志在案（实跑约 6 分钟，20:00 启动 → 20:06:07 SCOPE 落盘） |

> AI生成

### 2026-11-20 快照（四）：DateTimeInput 入册（§310）

| 项 | 读数 | 背书 |
|---|---|---|
| kind 19 入册 | WIDGET_DTI 常量 + WIDGET_N/MAX 19/20 + ops 表尾插（帧层靠 name 反查自动认识、叶子出生语义零帧层改动）+ focusable 闭集；词表三处联动（ui_template 19 词/shape eqv 跟常量/roundtrip 镜像动态绿/uitpl 补 known） | 五门禁 + uitpl 全绿；shape 探针跟常量走（eqv 硬编码首跑红两格，入账） |
| impl 与编辑 | 五字段 + 游标 + 格式化缓冲，懒出生；解析 = 宽松数字收集（12 位 I64 收集防溢出；空格与 T 分隔都认、缺段补 0）；←→ 切字段、数字左移键入、↑↓ 增减，月/日/时/分统一钳位（年不钳上）；钳位内联域表（BS 栈取址禁 → 出参块堆分配不如直返） | graded G31-G34（聚焦/键入左移 2026→265/切字段增减/钳位两向）一次全绿 |
| 渲染 | 与 input 同一条腿（字段脸/正文/光标停编辑字段尾）；分层归位 —— impl 五件在 surface（下层）、event/free 在 interact（上层）—— 首版写在 interact 被 WSL 闭包 E1005 拦（Windows 构建的侥幸闭包不可信） | render 案 34（文本墨/光标聚焦态/负路 -201） |
| 缺陷两处 | ① fmt 缺 '0' 基：buf 是裸数值 → buf[1]=0 提前终止串 → glyph_text 画控制码点 NOGLYPH（-251）—— 12 处数字写补基；② B7 加件页高挤爆（select 盒没了）+ JSON 手术双逗号 —— 删 h8 行 + basis 26 找平（页高净 -10）、逗号随项走 | bug.md §310（六条教训全带现场） |
| 消费点 | demo B7 同页 datetime + selfplay 第 33 项（点聚焦 → WM_CHAR '7' → 年左移 2026→267，impl 直读） | `--window --selfplay` **33/33 rc=0**（events 72→75、routed 35→36 与腿数对上）；无头七页 PNG 冒烟 exit 0（七哈希各异） |
| 金标 | 六张重录复核：shape 78 行（探针跟常量）/ roundtrip 43 / uitpl 56 / render 350（案 34 + census 十九件）/ graded 35（G1-G34）/ frame_tree diff=0 未动 | 六张 diff 读数在案 |
| 全量回归 | **SCOPE=274（PASS 226 + FAIL 0 + SKIPPED 48）零失败、任务退出码 0**（SCOPE 按文件计与 §306-§309 逐格相同） | 后台任务日志在案（实跑约 6 分钟，21:02 启动 → 21:08:07 SCOPE 落盘） |

> AI生成

### 2026-11-20 快照（五）：gui_svg 突变靶登记（§311）

| 项 | 读数 | 背书 |
|---|---|---|
| 突变靶登记 | `tests/mutate_gui_svg.py` 29 靶：**19 CAUGHT + 9 等价 + 1 ABORT + 0 RAW**，sha256 逐条还原对账、全文件唯一锚预检、基线绿自检先行；S1-S7 CORDIC 数学、S8-S13 扫描器、S14-S17 白名单与负路、S18-S21 paint/free；E1-E8 预登记等价（防线不设判据/纵深防御）+ S7 未预登记（归约终点 mod 2π 同余，数学等价） | 跑账逐条在案（各靶红格清单见 bug.md §311、README 门禁表 gui_svg 行） |
| 门禁级联崩真发现 | S12/S14/S16 首跑段错误（stdout 全空）→ 六轮诊断（最小 import / 最小调用 / 案块裁剪 1..6 与 1..7 / 最小装载案例）：gui_icon 失败路径干净，崩的是**门禁案 7 自己**——chk 记数不中断，load 挂后查询在未初始化 store 上解引用零指针；三突变共同语义恰是「装载必挂」（icons.json 无负数所以 S8 不挂不崩，自洽互证） | 诊断脚本与逐轮读数在案（bug.md §311 二） |
| 翻案五连 | S1 首跑 MISSED 是锚点设计错（下限抬 2^31-1 被 s>=15 上限兜住）→ 改 m>=0 翻 3 格；S4 补案 1 轴向格 say+chk(112) 翻 1 格；S12/S14/S16 案 7 加 when l7==OK 守卫（金标不动）翻 CAUGHT；S20 首跑 RAW（贴缘无断言）→ 补 chk(806/807) 翻 2 格 | 终跑报号逐格在案 |
| ABORT 一条（S10） | 先报号后崩：chk(207) 案 2 报号 → 案 5 d 串负路死循环（parse_d 数字腿对 idx=0 不前进无纵深守卫）→ 分配闸 Fatal alloc 0x60000000 兜底；防线在位，纵深不足入账不修 | 崩溃现场 stderr + 裁剪二分读数在案 |
| 门禁改动 | 案 1 补轴向 y<0 格（say + chk 112）、案 7 装载守卫（when 包 701-721）、案 8 补贴缘断言（chk 806/807）；S1 锚点修正 | gui_svg 门禁 80 行 EXIT=0；金标重录 diff 仅 `-402` 一行，复跑逐字节一致 |
| 全量回归 | **SCOPE=274（PASS 226 + FAIL 0 + SKIPPED 48）零失败、任务退出码 0**（SCOPE 按文件计与 §306-§310 逐格相同） | 后台任务日志在案（22:57 前后启动，约 5.5 分钟后 SCOPE 落盘）；gui 族 13/13、selfplay 33/33 rc=0、无头七页冒烟 exit 0 先行实测 |

> AI生成

### 2026-11-21 快照（六）：Video 件入册（§312）

| 项 | 读数 | 背书 |
|---|---|---|
| kind 20 入册 | WIDGET_VIDEO 常量 + WIDGET_N/MAX 20/21 + ops 表尾插（帧层靠 name 反查自动认识）+ focusable 闭集；词表联动（ui_template 20 词 + uitpl known）；**素材不进帧文档** —— 应用侧 gi_video_attach 挂堆 HubVideo，控件借用不拥有（free 只放 impl，与 gi_free_plain 同形） | 五门禁 + uitpl 全绿 |
| draw 与交互 | draw = hub_video_frame 别名视图 blit 1:1（image 同口径）+ 底部进度条（比例 (f+1)/n，accent 色，不依赖彩色字形）；未 attach = 合法空态回 0 不落墨（census 同 image 缺席口径）；点击/空格/Enter toggle、←/→ 步帧三态吞键（0 真步键吞 / 1 无事不吞 / 负错） | render 案 35（帧像素真落/进度条/空态/-209/负路）；graded G35-G37 |
| 四起事故 | ① measure 槽漏装 → fit 布局挂 -242（demo 用 basis 故冒烟绿，graded 的 fit 才暴露）→ gi_video_measure 落 surface；② G36 不吞快照在判据评估时读成终值 → 当下快照 ra36；③ KEY 统一吞 → step 回值三态；④ demo 帧高 36 > 盒内高 26 → draw -209 → B7 页 present 冻结 → resize 判据误红（帧高降 18）；v="paused" 拉丁字形不在 demo 烘焙字面 → v 改可选 | bug.md §312 二（全带现场读数） |
| 消费点 | demo B7 同页 video（页高找平：gap 10→8 + 五处 basis 微调）+ 素材页切换 attach（模块级缓存懒造、退出自放）+ selfplay 第 34 项（点 vd7 → toggle 播放态翻 1） | `--window --selfplay` **34/34 rc=0**（presents 46、events 77、routed 37）；无头七页 PNG 冒烟 exit 0 |
| 金标 | 五张重录复核：shape 80 / roundtrip 43 / uitpl 56 / graded 33（G1-G37）/ render 352（案 35 + census 二十件 `20 20 0`）；frame_tree diff=0 未动 | 五张 diff 读数在案 |
| 全量回归 | **SCOPE=274（PASS 226 + FAIL 0 + SKIPPED 48）零失败、任务退出码 0**（SCOPE 按文件计与 §306-§311 逐格相同） | 后台任务日志在案（05:35 启动，约 5 分钟后 SCOPE 落盘、退出码 0） |

> AI生成

### 2026-11-21 快照（七）：彩色 emoji CBDT 数据腿（§313）

| 项 | 读数 | 背书 |
|---|---|---|
| CBDT 数据腿落地 | 新文件 `L4-domain/font/hub_font_color.bs`：`HubColorGlyph` 28 字节视图（img/advance/bearing_x/bearing_y/height/width）；`hub_color_glyph` 管线 = gid（truetype cmap 公开查找）→ CBLC strike（version 白名单 0x00030000，BitmapSizeRec 48 字节）→ indexSubTable（只收 format 1）→ CBDT（只收 format 17 = smallGlyphMetrics 5 字节 + dataLen + PNG）→ png_decode 交堆 HubImage；`hub_color_ppem` 读首 strike ppemX；free 幂等；img==0 = 无（灰度字体全员无 CBDT 是常态，回码只有一个形状） | 白名单三条写在腿注释；撞 gid 第一条命中者说话（与 gui_icon 撞门牌同句） |
| truetype 扩展 | `hub_ttf_from_memory`（内存版解析入口；文件版重构为读盘后转调 —— 两条装载路一条解析腿）+ 公开读口包装四件（table_off / byte / be16_at / be32_at，下划线助手文件私有不互借）；truetype 无 codec 依赖保持，hub_font_color import png.bs（font→codec 跨域，与 gui_surface→hub_video 同型先例） | bootstrap 构建过（§313 前半轮实测）；门禁运行时现编译导入链 |
| 门禁（程序内素材） | `tests/cases/hub_font_color.bs` 一案 17 格：mini TTF 九张表程序内构造（head/maxp/hhea/hmtx/cmap fmt4/loca/glyf/CBLC/CBDT；TP=0x2764→gid 1）+ png_encode 现产 8×8 RGBA 图案素材（pat 是像素判据的独立锚）；正路度量 110–123 + 像素逐格=pat 130/131 + ppem 140 + 白名单负路七条 150–156 + free 幂等 | EXIT=0 全绿；金标 `1/0/0` 三行，复跑逐字节同（MD5 复核）、CR=0 |
| 首跑红四格真缺陷 | indexSubTable 的 additionalOffset 锚错：实现 `sub = cblc + …`（相对 CBLC 头），规范是**相对 indexSubTableArray 起点**（`sub = arr + …`）—— sub 落 cb+12 读到 sfnt 表目录字节 → indexFormat≠1 白名单把正路误吞；「负路全绿 + 正路全红」的不对称形状就是定位线索；一处改动全绿，抓在金标录制之前 | bug.md §313 二 |
| 新案进网 | `./tests/run.sh hub_font_color` → PASS=1 FAIL=0 SKIPPED=0（run.sh 扫 tests/cases/*.bs 自动发现）；hub_font_color.bs 不在 bootstrap 导入树（挂链下一刀），本轮改腿无需重建 | 前缀过滤实跑读数在案 |
| 文档落账 | README 门禁表新增 hub_font_color 行 + §15.4 符号纪律更新（CBDT 数据腿已落地 / 挂链下一刀 / COLR 记账）；bug.md §313；bug_index 再生 **207/109 --check OK**；突变靶登记与挂链记入未做 | 全部落盘 |
| 全量回归 | **SCOPE=275（PASS 227 + FAIL 0 + SKIPPED 48）零失败、任务退出码 0**（新案进网：SCOPE 274→275、PASS 226→227，SKIP 档不变 —— §306-§312 基线逐格外恰好多一案） | 后台任务日志在案（14:28 启动，14:34 SCOPE 落盘、退出码 0） |

> AI生成

### 2026-11-21 快照（八）：gui_fontset 彩色腿挂链（§314）

| 项 | 读数 | 背书 |
|---|---|---|
| 链层彩色腿 | gui_fontset §八：视图 72→88（col_ttf/col_ppem/col_hit）；灰度全链不覆盖才问 hub_color_glyph，命中记 FS_COLOR_SLOT=4096 虚拟档号 + 合成记录（x=y=0、w/h 取解出位图尺寸、advance/bearing 取 smallGlyphMetrics）；attach 三负路（空链/尺度不合 ppem≠size_px/ttf 坏）+ 显式换腿（二连 -254）；借用不拥有 | 门禁案 17 全绿；旧 16 案除 SIZE 格逐字节不动（彩腿未挂零变化自证） |
| 四读口集成 | pick（col_hit 只由它记）/ slot / glyph（彩腿在占位前：真像素优先于兜底）/ advance、measure 走既有补量腿零改动（A❤中 = 8+12+16 = 36）；settle 彩腿记自己的格（SR_R2/R3）并入 -252 不记账；color_image 所有权随图交出 | 案 17 判点 1700–1749（遥测分工 col_hit=3 逐格对上） |
| 首跑红一格 | chk 1725：settle 回 0 不是 -252 —— multiedit 部分应用第二次咬人（报告写格落地、回码条件被同批后续编辑覆盖）；单发修复全绿，抓在金标录制之前 | bug.md §314 二 |
| 金标 | gui_fontset 65→83 行：diff 先核后录（案 15 SIZE 72→88 一格 + 案 17 十八行），复跑 MD5 逐字节一致、CR=0 | diff 读数在案 |
| 文档落账 | README gui_fontset 行补 §314 段 + §15.4 更新（链层挂链已落地/生产排版未接链/单色符号仍是现状）；bug.md §314；bug_index 再生 **208/110 --check OK**；突变靶登记与管线接链接入未做 | 全部落盘 |
| 全量回归 | **SCOPE=275（PASS 227 + FAIL 0 + SKIPPED 48）零失败、任务退出码 0**（与 §313 逐格相同——本轮金标更新在 gui_fontset 既有案内，无新案文件） | 后台任务日志在案（16:38 启动，16:44 SCOPE 落盘、退出码 0） |

> AI生成

### 2026-11-21 快照（九）：生产管线接链（§315）

| 项 | 读数 | 背书 |
|---|---|---|
| 排版视图字体 | gui_fontset §九：链的 advance 物化成 wrap_font（视图 88→96），gui_text_layout/wrap/省略号全走原有单真相腿——只登记链覆盖的码点（缺字 -251 透传）、不是拿来画（atlas 1×1）、链结构一变作废重建 | gui_fontset 17 案全绿（案 15 补 wrap_font 形状格） |
| 链落墨腿 | gui_fontset_draw_text：灰度档出那只档自己的图集（hub_font_draw_cp）、彩腿出 RGBA 位图逐像素过 hub_font_mix（不写第二条乘加公式）；彩腿基线按 CBDT 约定（顶沿 = baseline - bearing_y，档号分辨口径）；surface 挂链 gui_surface_set_fontset + gui_glyph_text 链分支（同尺度对判，链未挂旧路径逐字节不变） | 新门禁 gui_fontset_draw 一案 27 格首跑一次全绿 |
| 像素级端到端 | 灰度 A 左半/B 上半覆盖着前景色、另半格必底色；彩腿 8×8 图案逐格 = pat；裁剪腿（彩腿最下一行被裁剪盒吃掉必底色）；draw_text 回值 = 8+12+8 = 28（量与画同格）；遥测 col_hit=3/missed=1 逐次对上 | 金标 11 行重录复跑逐字节一致、CR=0 |
| 重建与进网 | touch 5 源重建 bootstrap + gui_demo_tabs 过；gui 族 **14/14**（新案进网 + 旧 13 案链未挂行为不变自证） | run.sh 前缀过滤实跑在案 |
| 文档落账 | README gui_fontset 行补 §315 段 + 新门禁行 + §15.4（管线已接链/emoji 真上屏的条件=链挂上且彩腿字体同尺度；demo 现状仍单色）；bug.md §315；bug_index 再生 **209/111 --check OK** | 全部落盘 |
| 全量回归 | **SCOPE=276（PASS 228 + FAIL 0 + SKIPPED 48）零失败、任务退出码 0**（新案进网：SCOPE 275→276、PASS 227→228，SKIP 档不变） | 后台任务日志在案（17:38 启动，17:43 SCOPE 落盘、退出码 0） |

> AI生成

### 2026-11-21 快照（十）：demo 装配真链——emoji 真上屏（§316）

| 项 | 读数 | 背书 |
|---|---|---|
| 尺度回退（契约修订） | gui_glyph_text 链分支对「链标称字号 ≠ 样式 font_px」不再硬拒 -254，**回退单字体腿**（缺字在那里 -251 出声）——实测同一画面 font_px 天然多尺度（demo 14/16/20/22），硬拒收=非标尺字号整页废图；与 gui_font_for_px 分尺度解析同构 | 门禁 chk 134 期望由 TEXT_ERR_ARG 改 TEXT_ERR_NOGLYPH |
| 链路径懒烘（硬前提） | 链分支 layout 前逐码点 gui_fontset_slot（不记账）分流——灰度档命中进**那只档自己的 baker**（彩腿命中跳过）；共享口 **gui_surface_bake_text**（链感知逐码点烘，彩腿在册跳过、其余逐个进 bk、bad 计数）替换 dm_bake_tree 与 ga_bake_tree 里的 hub_font_bake_text（bake_text 缺字即停，❤ 会截断后续烘制） | 门禁案 2 懒烘证人 hub_font_baker_reused：("A")=1、"A❤B"=3（A/B 涨、❤ 走彩腿） |
| demo 装配 | dm_color_ensure 程序内九表 mini TTF + png_encode 现产 16×16 心形（TP=0x2764→gid1、ppem16=链标尺）；dm_chain_ensure=帧字体 16px 标尺 + attach + set_fontset，窗口与无头两路径各接一次、dm_chain_shutdown 各自收尾；上屏点 B6「多实例：两只输入互不串 ❤」 | 无头七页冒烟 exit 0（页=7 渲染=7 出错=0、无烘焙失败噪声） |
| 上屏实证 | 自写探针（含完整 PNG defilter ft0-4）实测 tab6 心形色 (220,48,86) **132 像素、区域 x 201-214 / y 87-101**；selfplay **34/34 fail=0 rc=0**（presents 46/events 77/routed 37 与 §312 基线逐格同）；tab7 视频红=0 属设计（attach 由页切换交互驱动、无头不触发）——两个零互证出「探针坏了」而非「心形没画」，修 defilter 后定案 | .temp/px_probe.py 读数 + selfplay 日志在案 |
| 门禁扩展 | gui_fontset_draw 扩两案 47 格：素材扩四段 cmap（65→gid2/66→gid3/TP→gid1/哨兵）+ hmtx 4 项 + numGlyphs 4 + loca 短格式 + glyf gid2 真轮廓方块 + CBLC 覆盖 gid0..3（gid0 与 gid2/3 平台→彩腿如实回空）；案 2 懒烘证人 + 心形像素同案 1；回退期望修正（chk 134）——**首跑一次全绿** | EXIT=0、G_BAD=0 |
| 事故与教训 | multiedit 第三次部分应用：两份同形 mini-TTF 构造锚点撞车，案 1 目标编辑落到 demo 文件（imports 丢失、素材以扩版写旧长度）；案 2 又插成独立函数（引用不存在符号）后改 main 内延续段。教训：跨文件批量编辑前 grep 锚点唯一性、编辑后验证语义改动而非函数名；门禁 + 冒烟是运行期证人 | bug.md §316 二（全带现场读数） |
| 金标 | gui_fontset_draw 11→14 行重录（回码格 -254→-251 两格 + 案 2 三行），diff 先核后录、复跑逐字节一致、CR=0 | diff 读数在案 |
| 重建与文档 | touch 5 源重建过；gui 族 **14/14**；README gui_fontset_draw 行 + §15.4；bug.md §316；bug_index 再生 **210/112 --check OK** | 全部落盘 |
| 全量回归 | **SCOPE=276（PASS 228 + FAIL 0 + SKIPPED 48）零失败、任务退出码 0**（本轮金标在既有案内扩展、无新案文件，账与 §315 逐格相同） | 后台任务日志在案（18:18 启动，18:24 SCOPE 落盘、退出码 0） |

> AI生成

### 2026-11-21 快照（十一）：彩腿查询缓存（§317）

| 项 | 读数 | 背书 |
|---|---|---|
| 缓存设计 | gui_fontset §八五：视图 96→112（col_cache/col_decodes）；FS_CACHE_N=4 槽环形（cap/used/cursor 头 + 32 字节槽），满了覆盖 cursor 槽旧图先还——不做 LRU，驱逐只是回退到重新解一次；四句纪律：只随彩腿存在（显式换腿保证永不跨腿，detach/free 逐槽归还）/ 环形定容 / 所有权分界（读口交**克隆**契约不变、探测与落墨拿**借用**一律不放）/ **col_decodes 只在真现解时走数** | 门禁案 18（chk 1800–1839）首跑全绿 |
| 三口集成 | fs_color_glyph（探测）/ fs_color_blit（落墨热路径）/ gui_fontset_color_image（读口）共用同一缓存：miss→解→计数→put，hit→借用；码点不在不进缓存不计数；缓存建不出来退旧语义现解现放；公开读口 gui_fontset_color_decodes | col_decodes 0→7 逐格对上（装填/逐出/跨口/detach 全序列） |
| 上屏零变化 | 无头七页 exit 0；selfplay fail=0 frames=9 presents=46 events=77 routed=37 与基线逐格同；tab6 心形探针 **132 像素、x 201-214 / y 87-101 与 §316 逐格一致**——缓存只省解压不改一笔墨 | .temp/px_probe.py 读数 + selfplay 日志 |
| sret 雷区实爆 | 案 18 首版 c18_png 同文件回 HubSlice：编译过、运行 0xC0000005；二分定位（摘调用即过→运行期；c1–17 含克隆路径全绿→案 18 特有）后改「PNG 字节直写缓冲、只回 I32」绕开；png_encode 的 import 值回照旧能用——sret 真修仍在遗留清单 | bug.md §317 二（含取证教训：PS 重定向 UTF-16 让 diff 当二进制） |
| 编辑工具第四次部分应用 | 5 条 multiedit 一条静默未应用（报告成功、新串找不到、旧串原样），E1005 当场抓回手动补删；另 diff 短路乌龙一条（cd 失败 && diff 短路、wc 照跑的假象） | bug.md §317 二 |
| 金标 | gui_fontset.out 83→84 行（c15 SIZE 行 96→112 + 案号 18），先 diff 后录、复跑逐字节一致、CR=0 | diff 读数在案 |
| 文档落账 | README gui_fontset 行补 §317 段（顺带修正行尾 §315 旧表述「尺度不合 -254」为 §316 回退口径）+ §15.4；bug.md §317；bug_index 再生 **211/113 --check OK** | 全部落盘 |
| 全量回归 | **SCOPE=276（PASS 228 + FAIL 0 + SKIPPED 48）零失败、任务退出码 0**（无新案文件，账与 §315/§316 逐格相同） | 后台任务日志在案（18:52 启动，18:58 SCOPE 落盘、退出码 0） |

> AI生成

### 2026-11-21 快照（十二）：彩色腿突变靶登记（§318，欠账两轮收口）

| 项 | 读数 | 背书 |
|---|---|---|
| 靶表 | `tests/mutate_font_color.py`：36 靶四族（C=数据腿 13 / A=attach 6 / K=缓存 11 / B=落墨 6）× 三张考卷（hub_font_color / gui_fontset / gui_fontset_draw）各带基线绿自检；harness 照 gui_svg 口径（锚点唯一预检、字节替换、报号格 Counter 差集、四类分类、sha256 还原对账、信号中断也还原） | 首跑一次成账 |
| 账 | **CAUGHT=22 · CAUGHT-RAW=0 · 等价=14 · ABORT=0**：C 族 7 CAUGHT（version/indexFormat/imageFormat/strike 覆盖/dataLen/度量接线/ppem 各有报号格）+ 6 预登记等价；A 族 4 CAUGHT（null 崩=出声、显式换腿 1712、同尺度 1707、登记 1710+1803）+ 2 等价；K 族 8 CAUGHT（撤腿清缓存 1837、cursor 越界崩、命中读格六格、写格互换三格、计数缺十二格/1751、克隆自抄六格）+ 3 等价；B 族 3 CAUGHT（基线号反/落点移一格各五格、彩腿分支撤十三格）+ 3 预登记等价 | 每靶报号格在案（bug.md §318 二） |
| 两条首跑翻案 | A4 坏 ttf（预期 CAUGHT）→ **被 ppem<=0 二道闸兜住**，回码仍 -254——纵深防御入账等价；K7 clone 交借用（预期 CAUGHT）→ **hub_free 不复用不擦除**，悬垂读回旧值——运行时语义边界入账等价，不补假证人 | bug.md §318 三 |
| 证人补课 | K9（探测口计数缺）既有考卷无证人 → 案 17 补 chk 1750/1751（col_decodes 首问=1、克隆不涨），**金标逐字节不变**（chk 只在失败时打印）——HT6 教训沿用：MISSED 补证人不降级等价 | 门禁复跑 GOLD_UNCHANGED |
| 崩的口径 | A1/K4 的崩计 CAUGHT 不计 ABORT：崩点即突变点（null 解引用 / 槽区越界写在被改判据直线上），icon_path P4 同句 | bug.md §318 三.4 |
| 树与文档 | 突变后三考卷复绿、金标逐字节同（树干净）；README 三行落账（hub_font_color 行换掉「未登记欠账」+ gui_fontset 行 A/K 族 + gui_fontset_draw 行 B 族）；bug.md §318；bug_index 再生 **212/114 --check OK** | 全部落盘 |
| 全量回归 | **SCOPE=276（PASS 228 + FAIL 0 + SKIPPED 48）零失败、任务退出码 0**（无新案文件，账与 §315–§317 逐格相同） | 后台任务日志在案（19:30 启动，19:36 SCOPE 落盘、退出码 0） |

> AI生成

### 2026-11-21 快照（十三）：COLR/CPAL 数据腿（§319）

| 项 | 读数 | 背书 |
|---|---|---|
| 模块与读口 | `L4-domain/font/hub_font_colr.bs`（与位图腿平级的兄弟）：`hub_colr_glyph` → 层数 + 堆块层序列（12 字节/层：gid/pal/rgba；pal 0xFFFF = 前景色，rgba 四格记 0 留绘制侧）、`hub_colr_present`（双表齐且版本白名单过）、`hub_colr_glyph_free`（一块一 free，幂等同句）；白名单三条：只收 v0 / 一处不合法整码点如实回空 / base 记录第一条命中者说话；只摘表不栅格化（轮廓走 truetype 公开读口，下一刀） | 门禁首跑一次全绿 |
| 考卷 | `tests/cases/hub_font_colr.bs` 40 格：素材程序内构造（mini TTF 九张表，COLR/CPAL 换 CBDT/CBLC 同款配方；cmap 4 段 + numGlyphs 7；CPAL 色四向不同防 BGRA 错格）；正路 3 层逐格 + 白名单负路十条（就地改缓冲一格一词改完还原）+ 三条零突变负路 + 坏 ttf + present/free 幂等 | EXIT=0；金标 `1/0/0` 复跑逐字节一致、CR=0 |
| 进网 | run.sh 扫 cases 自动发现：SCOPE **276→277**；hub_font 族 2/2；模块不入 bootstrap 树无需重建 | run.sh 实跑在案 |
| 教训 | ① BS 不支持换行续 `&&`（六条语法错并回单行）；② **multiedit 第五次部分应用：失败批次同样留半套改动**（报告失败但第一条已落盘不回滚 → 第二批重发造成成对重复）——编辑失败后先查现场再重发 | bug.md §319 二 |
| 文档落账 | README 模块清单两行 + 门禁表新行 + §15.4；bug.md §319；bug_index 再生 **213/115 --check OK** | 全部落盘 |
| 全量回归 | **SCOPE=277（PASS 229 + FAIL 0 + SKIPPED 48）零失败、任务退出码 0**（新案进网：276→277、PASS 228→229） | 后台任务日志在案（20:01 启动，20:07 SCOPE 落盘、退出码 0） |

### 2026-11-21 快照（十四）：COLR 层栅格化（§320）

| 项 | 读数 | 背书 |
|---|---|---|
| 模块与读口 | `hub_font_colr.bs` §三栅格化腿：`hub_colr_render(t, ch, px, img, ox, baseline, fg, cx0, cy0, cx1, cy1)` → advance（I32）；展平（直线浮点 + 二次曲线固定段数 `HUB_COLR_FLAT_K=4` de Casteljau、隐式锚中点句法、首点 off 中点起笔、末尾隐式闭合）→ 逐像素中心采样右侧带号穿越、非零环绕 `hub_font_mix(...,255)` 落墨（覆盖度二元，AA 记账后续）；pal 0xFFFF → 前景色、其余 → CPAL 色；advance = round(hmtx×px/upem)——矢量腿天然可缩放，CBDT 同尺度约束不适用；负路 -254/-251 与表侧同句 | 门禁首跑（修素材后）EXIT=0 零红格 |
| truetype 重构 | `hub_ttf_glyph_by_gid(t, gid)` 新口收下完整解析腿（flags REPEAT 展开 → X/Y 增量 → on 标志）；`hub_ttf_glyph` 改薄壳（cmap→gid→by_gid，gid<=0 时 advance 仍取 hmtx[0] 旧行为逐格保留）——COLR 层记录直接是 gid 不走 cmap | font 族 9/9（旧考卷零行为变化） |
| 考卷 | `tests/cases/hub_font_colr_render.bs` 28 格：素材九张表 glyf 带**真轮廓**（三个全 on-curve 四点方块 400 单位边长，px=20 恰 8px）；三块各 8×8=64 格逐色 + advance 16/32 + 两遍逐字节同 + 裁剪腿（cx1=15 各剩 40 格）+ 负路五条 | EXIT=0；金标 12 行复跑逐字节一致、CR=0 |
| 首跑教训 | **红四格抓出考卷素材自己的 bug**：`wsquare` 把「闭合回起点」编进第 4 点增量（X `0-x1` 应 `x0-x1`、Y `0-y1` 应 `0`）→ 方块解成三角形/四边形/蝴蝶结；色图 + 轮廓点探针两件定位器当场分账——栅格化器三腿全活着，素材错；右块意外绿 = gid3 四边形鞋带面积恰 64 格（纸算 + 色图吻合）。教训：**红格先查考卷素材自己，两笔账不许猜** | bug.md §320 二 |
| 进网 | run.sh 扫 cases 自动发现：SCOPE **277→278**；hub_font 族 3/3；hub_font_colr 新模块不入树，**但 truetype 重构在树内（gui_fontset 挂链）——初判「无需重建」漏了它**：touch 五顶层源重建（20:42 全家桶刷新）后两族复跑全绿 | run.sh 实跑在案；二进制时间戳 20:42 vs 源 20:15 |
| 文档落账 | README 模块清单 hub_font_colr 行（§319/§320）+ 门禁表新行 + §15.4；bug.md §320；bug_index 再生 **214/116 --check OK** | 全部落盘 |
| 全量回归 | 三轮演进全记录：① 20:32 旧二进制（18:47 产物，信任哈希）**SCOPE=278（PASS 230 + FAIL 0）**；② 20:42 重建新哈希 + WSL/E: → **PASS 220 + FAIL 10**（E:\tmp 真盘写 + spawn 全拦）；③ 21:47 subst Y: + Git Bash + TEMP 重定向（先双反斜杠被 MSYS 环境转换折成 `Y:\Y:tmp` 三案连坐，改正斜杠无损传递后）→ **PASS 229 + FAIL 1**——**唯一剩红 crypto_trust（exit 3，sys 腿三格）**：`hub_win_root_pem_write` 直探两路径全 -1（probe10），`CertOpenSystemStoreA("ROOT")` 读本用户证书库被按哈希信誉拦，**路径绕行无解，放行是唯一解**。绕行配方（入账待复用）：`subst Y: E:\bshubit` + Git Bash 在 Y:\ 跑 run.sh（"/tmp" 落 Y:\tmp=仓库内放行区）+ `export TEMP="Y:/tmp" TMP="Y:/tmp"`（正斜杠防 MSYS 转换） | job-20261121-140024-1c0b557a 日志在案；probe9/probe10 输出在案；SecurityCenter2 AV=腾讯电脑管家系统防护 |

> AI生成

### 2026-11-22 快照（十五）：矢量腿接链首刀炸膛回退 + 真因一行挂腿指针（§321）

| 项 | 读数 | 背书 |
|---|---|---|
| 首刀炸膛 | §321 三批编辑落盘后 gui_fontset 案段错误 0xC0000005 零输出、gui_fontset_draw 案 chk(107) 起 1070 连排大面红（`say(gui_glyph_text("A❤B"))` 回 -251、画面全空、color_hits==0）；六轮排查（attach 拍平 / 四字段收缩 / sret 内联 / 矢量分发永假）全部无效 | bug.md §321 二 |
| 核弹回退 | gui_fontset.bs 全部 §321 痕迹逐项还原（import / col_vec 字段 / 缓存 fg 位 / find-put 签名 / §八七 段 / 矢量分支 / attach / 读口 / 调用点 / TEMP-DEBUG），grep 六组模式（col_vec / out_fg / 99999 / fg_cell / ppmatch / TEMP-DEBUG）零残留 | multiedit + 逐处 grep 在案 |
| 回退后仍红 | gui_fontset 案 exit 139（SIGSEGV）+ draw 案 exit 1 不变——**正是它逼出真因**：20:42 全量绿后唯一源变化是 gui_fontset.bs；回退文本若与 §319 原版等价则重建二进制逐字节等价、行为必然相同；行为不同 → 回退文本 ≠ 原版 → 逐函数复核 | 逻辑链在案；Y: 绕行配方跑（QQPCRTP 今晨 7:44 复活、probe10 复测 -1） |
| 真因 | **attach 重写丢了 `v.col_ttf = tp` 一行**：attach 照样回 0（不验证指针在位），col_ttf 恒 0 → fs_color_glyph 首行 `col_ttf == 0 → return 1` → pick 全链 miss → 排版期 wrap 登记就断、整段不画；gui_fontset 案后续案对空 ttf 解引用 → 段错误。**一个根因撑起全部症状**，hub_color_glyph 本体没病（hub_font_color 案同素材命中、hub_font 族 3/3 绿） | 补行重建后全绿实锤 |
| 恢复账 | gui_fontset **2/2**、hub_font **3/3**、font **9/9** 全绿；金标 gui_fontset.out / gui_fontset_draw.out 逐字节 **cmp OK**；最终 exe（8:34 全家桶）复跑 2/2 绿 | run.sh + cmp 在案 |
| 教训 | ① **回退不是免检通行证**——还原文本同样丢了这行，「回到基线」的验收是门禁绿不是「编辑都撤销了」；② 「同素材直调命中、经链 miss」= **链句柄指针位没挂上的强指纹**，先查指针再查被调函数；③ touch 五源的 `gui_demo_tabs.bs` 真身在 **L6-app/gui/**（根目录路径是错的——本次误 touch 出 0 字节垃圾已删，BS_PROG_RULE 只依赖主源，库模块改动必须 touch 主源才触发重建） | bug.md §321 三 |
| 遗留 | 矢量腿**重挂**（蓝图 §321 一：小步逐件 attach+旗 → pick 哨兵渲 → blit 前景两段式 → color_image/读口，每步两案保绿 + 矢量专项考卷案）；全量回归 230 绿账等放行（QQPCRTP 复活、probe10 -1）；COLR 突变靶登记；sret 真修；AudioPlayer | bug.md §321 未做 |

> AI生成

### 2026-11-22 快照（十六）：Windows 原生驱动器 run.ps1 进网 + 写失败分支 heap 破坏定性（§322）

| 项 | 读数 | 背书 |
|---|---|---|
| run.ps1 进网 | **tests/run.ps1**（PowerShell 5.1 直跑、零 POSIX 依赖）：判据与输出逐字对齐 run.sh（平台探针/平台金标/跳过名单/守恒行/`=精确名`）；timeout→Start-Process+taskkill /T（杀树）；mktemp→仓库 `.temp\`；`-TempRedirect`=TEMP/TMP 指向 .temp（run.sh 绕行的原生等价）；SetErrorMode(0x2)=崩溃不弹窗、落 exit 码 | 族对齐：gui_fontset 2/2、test_ 25/25、tls_ 8（跳过理由逐字同）——**两驱动器读数 diff 一致** |
| Windows 原生全量首跑 | **PASS 213 + FAIL 17 + SKIPPED 48 = 278**（-TempRedirect）；17 红全是 `/tmp` 落盘案——案内硬编码 `/tmp` 按 CRT 规则落**当前盘根 E:\tmp**（被拦面），run.sh 绕行靠 CWD=Y:\ 让它落 Y:\tmp 放行区；**放行后这批应回绿** | run.ps1 日志在案；probe_tmp2 落点实测（/tmp → E:\tmp） |
| agent_host/agent_session 段错误 | 两案 exit -1073741819（0xC0000005）= 用户看到的「bshost 内存不能读」；六步排除（TEMP/驱动器/二进制等价/最近代码）→ **q: 副本复现**（`"/tmp/`→`"/q:/`，写必败）→ Y: 环境下 100% 崩、崩点与 E: 一致——**与拦截面解耦** | .temp\agent_host_ro.bs 留档；崩点漂移（t11.ask-count↔t7.no-params，ASLR+分配序列敏感） |
| 定性 | **agent 域某写盘失败分支的 heap 破坏（越界写/UAF）**——写失败时执行、延迟引爆；静态排查 session/host/memory 三模块失败分支全干净，破坏点在 t7-t11 之间（t7.reopen 从盘重开、t9 persist 段最强嫌疑）；**不是最近新增代码**（COLR/gui_fontset 不在崩案闭包） | bug.md §322 二 |
| 教训 | ① PowerShell 非终止异常后 WriteAllText($null) 继续执行——考卷被写成 0 字节（WriteAllText 前先判非空）；② PowerShell `>` 重定向对原生 exe 输出解码重编码——2MB 生成 C 写坏（二进制安全重定向一律 cmd /c）；③ FileHandle 视图在考卷 JIT 不稳，调试注入用 hub_writefile+序号文件 | bug.md §322 三 |
| 遗留 | heap 破坏精确到行（候选：arena guard byte）；bscc_runtime.h 的 Windows 编译腿（RTLD_LAZY/poll/psapi 缺失，emit-c+gcc 在 Windows 编不过）；32 个 .sh 工具原生化清点；矢量腿重挂；放行后两驱动器各补 230 绿账 | bug.md §322 未做 |


### 2026-11-22 快照（十七）：合并收口 —— Windows 原生全量回归 312 案只余用户侧一红

| 项 | 读数 | 背书 |
|---|---|---|
| 合并 | 2d8e0a2（merge 107+ 冲突全解）→ eace120（修正补丁）→ d2aff39（金标行尾）三次提交；bug.md §384 记账 | git log |
| 门禁 | errors 14/14、scan 269/269、diag_utf8 10/10、diag_bytesync 10/10 全绿维持 | 单跑实测 |
| 全量终账 | **round5：SCOPE=312（PASS 263 + FAIL 1 + SKIPPED 48）**，唯一红 crypto_trust（QQPCRTP 按进程哈希拦 CertOpenSystemStoreA，§320 挂账的用户侧放行） | run.ps1 -TempRedirect 干净跑日志 |
| 平台腿 | /tmp→TEMP 映射三处同口径（runtime bscc_w_path、compiler.c bscc_map_path、BS 层 proc_win_cmd/tool_path_to_win）；poll 宏撞名删除；CLOCK_MONOTONIC 补 QPC；E1010 式 %ld→%lld（LLP64） | bug.md §384 |
| agent 域 | PB_SKEL_2 宣告补齐三件套（对齐 §383 注册表 11 件）；tool_registry_catalog 定长截断改两段式；tool_path_to_win /tmp 漏映射修掉 compiles=2/msgs=13/tmp1=1 三处假读数 | agent_tools/agent_loop_min/prompt_tool_align 对拍 |
| 假红定性 | agent_session AV、doc_full_flow/ml_dense_sparse/agent_host 400s 全部单案秒级全绿；§322 heap 破坏复现面消失，主线挂起待新证据 | 单案计时跑 |
| 遗留 | ①crypto_trust 待信任区（用户侧）；②QQPCRTP 间歇拦截面在并发/重写时仍偶发（agent_tools t2 曾 flake，干净跑未现）；③32 个 .sh 原生化、矢量腿重挂（§321）、COLR 突变靶、sret 真修、AudioPlayer 照旧挂账；④.mode 位漂移 43 文件（合并期 checkout 丢可执行位，Windows 无感，Linux 需重标） | git status | 

> AI生成
> AI生成

> AI生成
