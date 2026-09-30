# 立项计划：静态表字面量 + countof（语法增项，唯一允许的改动）

## 状态：✅ 已完成（v0.5.0，2026-09-21）
- 语法：`let T: [ViewName; N|_] = [ ViewName {…}, … ]` + `countof(表)` 编译期行数，全部落地（lex/parse/sem/fold/codegen）。
- 诊断：E1022（行类型不符）/ E1023（非字面量或行数冲突）/ E1024（countof 实参非表）并入 lang_spec §18；规范新增 §7.7、§12.1 扩条、§6.6.6 装载条款改两式择一；changelog 0.5.0；clean.md 2.2 同步。
- 迁移：doc_pipe（9 行）/ render_pipe（3 行）完成，样板净减；net_pipe 保留堆表（运行期注册需求，已在文件头注明理由）。
- 门禁：run 31/31（含 static_table/mutual_recursion）、errors 10/10、scan 基线不涨。
- 关键踩坑（codegen 备注）：libtcc 0.9.27 对**静态数组初始化器中的复合字面量**丢失首个重定位（行首字符串指针被置 0，且仅 bscc 内联 libtcc 路径复现、tcc CLI 同源码正常）。gen_let 表分支因此改用**嵌套花括号指定初始化**（`{ .f = … }`），编译器注释已记录。

## 动因（阶段 6 评审核实的重复度量）
同一「单例 Ops 注册表构建」样板在 **3 个模块 × 20 行**机械重复：
- L5-pipe/doc_pipe.bs `doc_ops_load`：calloc(DOC_FORMAT_COUNT, ROW_SIZE) + 9 行全字段 brace-init + 逐行 ptr_add 步进
- L5-pipe/net_pipe.bs `net_ops_load`：同型，8 行（NET_PROTO_MAX）
- L5-pipe/render_pipe.bs `render_ops_load`：同型，3 行（RENDER_TARGET_COUNT）

每行的痛点：
1. 行尾公共字段逐行重复（9 行都写 `free_model: doc_free_ir, model_type: HUB_IR_MODEL`）。
2. `r = ptr_add(r, ROW_SIZE)` 手动步进，忘一步即整表错位。
3. **COUNT 常量与实写行数人工同步**——加行忘改常量 = calloc 不足 + 越界写，编译期无人护。

## 目标语法（最小改动集）
- 静态表字面量：`let G_DOC_OPS: [DocFormatOps; _] = [ {…}, {…}, … ]`（`_` 长度由初始化式推导）。
- `countof(tbl)` 内建：编译期元素个数，替代手写 COUNT。
- 语义边界：仅编译期常量字段允许（视图 brace-init 的现约束）；空槽位 = 零值行。
- 不改：其余一切语法、类型段位、门禁基线。

## 落地步骤（届时执行，本轮不动 compiler.c）
1. 探针：bootcompiler 前端 AST 形状预演（数组类型 + 初始化式列表可否寄生于既有 view-type 节点）。
2. 编译器：parse → 常量折叠行数 → 生成 `static const View tbl[N]`（C99 指定初始化器天然匹配）。
3. 诊断：行数与声明长度冲突、非恒定字段入表 → 新 E 码（并入 lang_spec §18）。
4. 迁移三张表；`--check` 全绿 + 三门禁不回归；doc_pipe 样板净减 ~30 行。
5. lang_spec「惯用法库」§表字面量升格为规范性（从"手建单例"惯用法升级为语法糖）。

## 状态
已完成（见文首状态块）。
