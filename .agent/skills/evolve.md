allowed_tools: read,write,edit,compile,run,bash,plan,api_lookup,api_detail
# 自修复 / 自扩展 / 自进化规范

## 循环（每次只动一个变量）
1. **复现**：跑失败的门禁/案，拿到**失败断言原文**（不要凭记忆，不要只说「红了」）。
2. **定位**：`api_lookup` / `grep` 找到最小函数；先写两行最小复现，再二分。
3. **最小改**：只改被测实现文件；不改 `tests/expected/**`、不放宽门禁、不碰 `bootcompiler/**`。
4. **复验**：同一命令复跑；再跑相邻域；最后整集。
5. **记账**：把根因、修法、判据写进 `DEBT.md` / `bug.md`（如果它是一类会再犯的错）。

## 进化（加能力）
- 新能力优先组合既有原语（`view` + typed `fn` + `when/loop` + `import`）。
- 需要新挂载点 → 走 `hub-mount`；需要新运行时 → 走 `runtime-ext`；需要新语法 → 走 `lang-ext`（默认不加）。
- 每加一个能力，必须配一条**能红**的判据（门禁 / 反向注入 / 金标），否则不算落地。

## 评分驱动（先读 `@score`）
- `trust=yes`（S/A）：**没必要**为"完善"而动；只在有新证据（bug / 缺口 / 新需求）时改。
- `trust=touch`（B）：碰它时才补短板（补测试 / 补基准 / 补文档）。
- `trust=fix`（C）：优先修；`trust=experimental`（D）或未评分：先补证据再依赖。
- 改完重评：`python3 tests/tools/module_score.py --module <path>`，更新 `# @score:`。
- rubric 见 `docs/module_score.md`；`bash tests/module_score_gate.sh` 判格式与证据一致性。

## 停止条件
- 同一处修了两次仍红 → 停下来写「为什么判据/实现会一起错」，不要继续试。
- 需要改红线（测试金标 / 门禁 / 引导器）→ 先向用户要授权。

## 证据
每次交付带：改了哪些文件、跑了哪些命令、读数（`PASS`/`FAIL`、字节数、退出码）、未完成项。
