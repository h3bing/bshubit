# 发布就绪计划（Release Readiness）

> 依据：2026-10-31 全面评审（架构/完备性/发布条件）与方法论落地度核查。
> 判据：**「克隆 → 构建 → 跑通门禁 → 写出 Hello World」四步在干净机器上可复现**，
> 且 LICENSE/版本/文档三者自洽。

---

## 完成定义（Definition of Done）

一个陌生开发者在一台干净机器上：

1. `git clone` 后**没有未提交变更**、**没有本地产物依赖**
2. 按 README 的 Quick Start 跑完 3 条命令即可得到可用的 `bin/bscc` 与 `bin/bshost`
3. `bash tests/all_gates.sh` **15/15 全绿**，`bash tests/run.sh` **FAIL=0**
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
| S2.3 | 版本号统一（0.5.0 单一真相）✅ 2026-11-01（4 处收敛到 0.5.0） | **P0** | 30 min | — |
| S2.4 | 建 `CHANGELOG.md` + 打第一个 tag ✅ 2026-11-01（附注 tag **v0.5.0** 指向 `9f6500d`） | P0 | 20 min | S2.3 |
| S3.1 | Makefile 加 `bootstrap` / `dist` / `test` 目标 ✅ 2026-11-01（本机实测 `mingw32-make` / `bootstrap` / `dist` / `test`） | **P0** | 40 min | — |
| S3.2 | README 加「Quick Start」（放最前，不放进 §一 之后）✅ 2026-11-01（§零，含排错表） | **P0** | 40 min | S3.1 |
| S3.3 | 依赖清单 `DEPENDENCIES.md`（openssl 3.x / python3 / Pillow / protobuf / libtcc）✅ 2026-11-01 | P0 | 30 min | — |
| S4.1 | CI：一条 Linux 最小流水线（build + scan + 三交叉）✅ 2026-11-01（`.github/workflows/ci.yml`，两个 job：硬性 smoke + `continue-on-error` 的 gates；转硬判据 = CI 上出现一次「全部 15 道门禁通过」） | **P0** | 60 min | S3.1 |
| S4.2 | 删掉 README:539 的「5 路 CI」虚假声明（或与 S4.1 对齐）✅ 2026-11-01（已改为如实描述；ci.yml 落地后同日再对齐一次——含「S1.2 前配置存在但未跑过」的读数） | **P0** | 5 min | S4.1 |
| S5.1 | 修 `apng` SIGSEGV（唯一红案）✅ 2026-11-01（三缺陷叠加，`apng 失败 0 项`、金标已更新） | **P0** | 2–4 h | — |
| S5.2 | 修 `inject_base_sync` 三对基线落后（当时默认集的第 12 红）✅ 2026-11-01 实测 68 对 diff=0 | P0 | 1 h | — |
| S5.3 | `run.sh` 超时余量（240s → 400s，最慢案 116s）✅ 2026-11-01（并更正「余量 3–7%」为 120s 时代的读数） | P1 | 10 min | — |
| S6.1 | `ui/show` 下行通道 + `agent_ui_page_roundtrip` 端到端门禁 ✅ 2026-11-01（`host_show_frame`/`host_show` + `HOST_ERR_NOUI -109`；门禁 `tests/cases/agent_ui_page_roundtrip.bs` 47 断言全绿；`bsclientgui` stdin 解复用同日接上——含 `"jsonrpc"` 即按 `ui/show` 解、取 `params.tree` 走同一条 apply、带 id 回确认 `applied:<rc>`，联调管道 `tests/probe/ui_show_line_probe.bs` 实测直出/过期/真画三形状） | P1 | 1–2 d | — |
| S6.2 | `ui/event` 键名两侧对齐（host `id/page/node/event/value` vs client `session/page/i/e/v`）✅ 2026-11-01（按 gui README §6.2 那一份统一：宿主 `m_ui_event` 改读短键，`i/e/v` 与树上三格同名、客户端零翻译；wire 级由 roundtrip 门禁钉） | P1 | 2 h | S6.1 |
| S7.1 | view 布局门禁：生成 `static_assert(sizeof(T)==total_size)` + 一条 §7.1 spec 案 ✅ 2026-11-01（★改用 `typedef char __bsl_<V>[...]` 而非 `_Static_assert`：tcc 0.9.27 不认后者；★spec 案改成「探针 + 第十五道门禁」而不是 `tests/cases/` 金标案，理由见进度快照） | P1 | 4 h | — |
| S7.2 | `@sizeof(...)` 偏移未实现（只认字面量）→ 实现或改规范附录 F.2 ✅ 2026-11-01 甲案（**实现**）。实测真相比计划记的更糟：裸 `sizeof(T)` 因词法预展开早已工作；**组合式**（`@ sizeof(Ptr)+4`）sema 归 0 而 codegen 折叠成真值 → 布局 12、账面 `offset_of` 0，**两侧一致零诊断的账实分离**（bug 级）。修法：两侧同构加偏移求值器（BS `sm_off_eval` / C `eval_view_offset`：字面量 + 一元负 + `+ - * / %` + `sizeof` + 跨视图 `offset_of`），求不出报新码 **[E1030]** 且坏字段不入账（消连带 E1020 噪声）。边界如实：`const` 标识符在偏移位、本视图前向引用仍 E1030（规范 §7.32 已注记）。验证：正向 `8 12 16 20`、除零 E1030、off5 复测 `offset_of==12`，两侧逐字节一致；金标回归 view_zero_init / agent_ui_tpl / agent_wire / agent_ui_show / agent_gui_roundtrip 全绿。**同日尾项**：`union @ N` 组基址同构接入求值器（E1030 union 变体）+ 组宽探针（`view_layout_probe.bs` 增 `VLUGroup`，门禁推算表同步）→ `view_layout_gate.py` PASS（5 view，含踩「失败值 0 ≠ -1」的两侧分叉并修复，见 bug.md §286） | P1 | 3 h | S7.1 |
| S8.1 | `E0011` 发射形状 `(E0011)` → `[E0011]`（按 §18.2 契约会漏判）✅ 2026-11-01（两侧同改 + 第十四道门禁 `parser_diag_gate` 钉回归） | P1 | 30 min | — |
| S8.2 | 同名同类型 `fn` 静默覆盖 → 编译器报错（现在只在门禁查）✅ 2026-11-01（两侧同改；`name_uniq` 降为第二道闸，仍管「没被编到的文件」） | P1 | 2 h | — |
| S9.1 | LSP 措辞：README 改「诊断回灌已落地，交互面待建」或补 completion/definition ✅ 2026-11-01 甲案（**按 D3 默认假设执行，如需变更请告知**：README §6.3 bslsp 行写明能力边界——诊断回灌已落地、悬停/跳转/补全待建，补齐留到 1.0 前） | P1 | 2 h / 3 d | 需决策 D3 |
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
| **D2** | 对外发布的版本号定多少？ | **0.5.0**（与 `lang_spec.md` 一致，不动规范版本） | 4 处常量 + tag |
| **D3** | LSP 是补齐（completion/definition/hover）还是先用诚实措辞？ | **先改措辞**（S9.1 甲案，2h），补齐留到 1.0 前 | README 一段 |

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
- 版本统一三处：`compiler.h:17-18`、`bs_host.bs:451`、`lang_spec.clean.md:3`；`hub.md:3,6` 标注为「文档版本」而非产品版本
- `CHANGELOG.md` 记 0.5.0 首个条目

**验收**：`grep -r "0.1.0" bootcompiler/compiler.h` 无命中；`bin/bscc --version` 与 tag 一致。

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

**验收**：`all_gates` 15/15，`run.sh` FAIL=0。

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
| 真窗口后端（Win32/X11） | 970 行死码，**要么补要么删**；发布前先**删**更划算（S 后续单独决策） |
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
| — | ✅ | **新增第十四道门禁** `parser_diag_gate`：`tests/data/parser_diag/` 的 **25 份反例**此前 `grep -rn parser_diag` 全仓 0 引用（「存在但不在跑」）。判据四条：两侧都拒绝 / 两侧诊断逐条相同 / 不许 `(E码)` 形状 / 诊断行不许抽到 0 条。实测 2 秒 25/25 |
| — | ✅ | `parser_diag_gate` 做过**反向验证**：把 `(E0011)` 塞回 `compiler.c` 并重建 `bin/bscc`，门禁立刻红在「两侧诊断不同」+「bscc 发了圆括号码形状」，并把两侧原文贴出来；改回后回绿 |
| S8.2 | ✅ | 同名同类型 `fn` 现在**编译器自己报错**：两侧同改（`compiler.c` 的 `add_sym` / `semacore.bs` 的 `sm_add_sym`），发 `[E0003] 函数 'x' 已在同一个 import 闭包内声明过. 改法: 换一个名字(BS 没有重载, 同名同签名时先 import 的那份赢)`。★实现上踩了两处坑，都记在代码注释里：① 函数会被**登记两遍**（`semantic_check` 预注册 + `check_stmt` 定义），按 `line/col` 相同判同一节点放行；② **extern 声明**（无函数体）可以重复出现（`runtime.bs:235` 与 `hub_header.bs:48` 都声明 `hub_time_now()`），无 body 且已有同名函数时跳过登记 |
| — | ✅ | S8.2 的正反例实测：反例（同签名 `fn` 定义两次）两侧**各 1 条** E0003、文本逐字相同；正例（`extern` 声明两次）两侧 `rc=0` 无诊断；反例已固化为第 26 份 `parser_diag` 夹具 `dup_fn_same_sig.bs` |
| — | ✅ | 换编译器后的重跑（不拿旧 `bshost` 的绿当新 `bshost` 的绿）：`parser_diag_gate` 26/26、`name_uniq` 627 文件 0 重复、`inject_restore_gate` 4 支全 PASS / 68 对干净（139s）、`apng`·`gui_icon`·`wav` 等 case `rc=0` |
| — | ✅ | `name_uniq.sh` 排除 `tests/data/parser_diag/`：反例集里**故意**有重名，不排除会把反例当违规判红（第一次跑就红在这里） |
| S7.1 | ✅ | §7.1「view 布局字节级一致」现在有两层判据：**编译期** `gen_view` 在产物 C 里为每个 view 生成 `typedef char __bsl_<View>[(sizeof(<View>) == <total>) ? 1 : -1];`（`compiler.c` 与 `codegencore.bs` 同改，随每次 `bootstrap` 走）；**求值期** `tests/data/view_layout_probe.bs` 把 `sizeof`/`offset_of` 逐条对一遍，全对退出码 0 |
| — | ✅ | ★**偏离原计划两处，都记明**：① `_Static_assert` → `typedef char[N]` 负数组 —— tcc 0.9.27 实测报 `<string>:12: error: identifier expected`，而产物 C 正是交给内嵌 tcc 编的（代价：tcc 只报 `invalid array size`、**不带 view 名**）；② 原计划的「一条 `tests/cases/` spec 案」改成 **`tests/data/` 探针 + 第十五道门禁** —— 这台 Windows 机器上 `bshost` 的 stdout 是 **UTF-16**，而 `tests/expected/*.out` 是 UTF-8，金标没法在本机生成（§283 记过同一格：墙不在判据，在平台） |
| — | ✅ | 第十五道 `view_layout_gate` 的判据是**两个独立来源交叉**：探针里的期望值人按 §7.1 推，产物 C 里的 `total` 编译器算 —— 只比一边的话「编译器和探针一起错」会绿。★**它第一次跑就红了**，红的原因是 `bin/bscc` 还停在我做反向验证时的 `current_offset + 1`（忘了重建）：四个 view 全部报 `断言说 total=N+1，按 §7.1 应为 N`。这次意外正好把「交叉判据有效」实测了一遍 |
| — | ✅ | 反例两向都实测：偏 1 字节时 `make bootstrap` 编不过；探针把期望写错（`!= 9`）时退出码为 1，改回即 0 |

**验证口径（重要）**：这台机器上 **bash 是 WSL 的、`bin/bshost` 是 PE32+**，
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
2. **`bshost --emit-c <path>` 不消费路径参数**（`bs_host.bs:425` 只置 `mode`），
   文档 `--emit-c [路径]` 与实现不符；`--emit-c` 到 stdout 时末尾还多 2 字节。
   不影响 `-o` 落盘与定点门禁（门禁比的是文件），但属「清单与实现对不上」。
3. **`bin/` 当前是 Windows PE**（本次适配的产物），Linux 侧交付物需在 Linux 机器上重新 `make`。
4. **`hub_dir_is_dir` 在 Windows 恒 0** → `bsagent` 的代码索引只看得见顶层目录。
5. **`bshost` 在 Windows 上无法输出 exe**（2026-11-01 实测）：`bin/bshost --root .
   L6-app/compiler/bs_host.bs -o x.exe` → `tcc: error: undefined symbol
   'tcc_output_file'` / `'tcc_add_symbol'`，再报 `exe 失败 (rc=-6)`。
   ★**两个符号在 `tcc/libtcc/libtcc.def` 里都有**（实测 36 个条目、两者均命中）⇒
   不是 def 没写，疑似上面**阻断表 #5** 记的那个 `set_output_type` 顺序问题
   （导入库在设置之前加进去被静默忽略）。**影响**：`bshost_fixed_point.sh` 的判据 [1]
   （bshost 自举出 bshost2）在这台机器上不可跑 ⇒ **定点只能在 Linux 上验**。
   `make bootstrap`（走 `bscc`）不受影响，五件仍全成。
