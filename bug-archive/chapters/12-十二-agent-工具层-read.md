# 十二、agent 工具层（read/write/edit/bash + 围栏）（2026-09-22 会话）

（只读归档副本；正本 bug.md）

本轮把 `L6-app/agent` 从四动词骨架升级为「可注册 / 可围栏 / 可预算」的工具层（9 个新模块 + 2 个门禁）。过程中定位 **3 条编译器能力边界的新增发现**与 4 项自有缺陷。

### 12.1 编译器能力边界（新增发现）

#### 12.1.1 泛型指针取视图字段生成 `.` 而非 `->` 【未修复】【高危】

- **现象**：`hub_println(hub_format("direct-n=%d" as Ptr, *(p as *Box).n))` 一切合法 BS 源码，jit 即 abort：`<string>:1183: error: struct or union expected`
- **根源**：`bootcompiler/compiler.c` 对 `*(expr as *View).field` 发射 `*(((Box*)(p)).n)` —— 括号内是 **指针**，却用了成员直取运算符；正确形状是 `*((Box*)(p))->n`。凡 `Ptr` 解引用取字段（含 `(row as *AgentTool).name` 遍历式写法）全部命中，与字段类型无关（`AgentTool.name` 同报错）
- **解决**：**不改编译器**（本层裁判只读）。全库统一改「整体拷贝 → 读字段」两步式：`let v: AgentTool = *(row as *AgentTool)` 后取 `v.name`；写回同理 `v.enabled = on; *(row as *AgentTool) = v`。注册表所有 `agent_tool_row_*` 访问器即为此形状
- **位置**：`L6-app/agent/agent_tool.bs` → 第三节访问器；`tool_guard.bs` → `tool_guard_invoke`
- **教训**：**失败是硬的（libtcc 报错）而非静默错值，但报错点在 C 阶段、离 BS 源码三行远，定位成本高。写视图字段的指针访问前先跑一次 `--emit-c | grep '\.)'`**

#### 12.1.2 `fn` 类型形参不可进 brace-init（类型退化为 unknown） 【已规避】

- **现象**：`agent_tool_register` 内 `*(row as *AgentTool) = AgentTool { ..., call_fn: call_fn, ... }` 报「传入 unknown」；而 `call_fn: 0` 正常
- **根源**：注册参数类型时未记录 `fn` 形参的签名，字段初始化处无从核对
- **解决**：brace-init 填 `call_fn: 0`，随后走 12.1.1 的「拷贝→`v.call_fn = call_fn`→写回」。`fn` 形参与普通变量的**赋值、与 0 的比较**均正常，仅 brace-init 不可用
- **位置**：`agent_tool_register`

#### 12.1.3 函数签名换行即解析失败 【已知限制】

- **现象**：把 6 参数的 `agent_tool_register` 参数表拆成三行书写 → 「期望 恰好 4 个参数」，参数数被截断
- **解决**：函数签名一律单行。头注释里可以折行，`fn` 行不行
- **教训**：**长签名是形状问题的信号，先想是不是参数该收进视图**

### 12.2 工具层自有缺陷

#### 12.2.1 出参单元内混入 args 自有串 → 双重释放 【已修复】【高危】

- **现象**：门禁跑到 read 工具即 glibc abort（`free(): double free` / `unaligned fastbin chunk`），5 个探针二分定位到 `tool_take_path`
- **根源**：`tool_take_path` 把绝对路径解析进**局部** 8 字节单元，再赋给出参单元 —— 出参里留下的仍是 `ToolArgs` 自有的 Tier-2 串。工具出口 free 一次、`tool_args_free` 再 free 一次
- **解决**：`return tool_path_resolve_into(ws, raw, out)` 直接解析进出参单元，中间不留第二种所有权
- **教训**：**跨模块传路径必须「一个单元、一种所有权」；任何 `out` 单元都禁止先装借用串再改指堆块**

#### 12.2.2 红线前缀比对误传工作区长度 → 保护路径静默失效 【已修复】【严重】

- **现象**：探针真在 `tests/expected/` 下写出了文件（当场删除）。`tool_guard_is_protected` 恒返回「不保护」
- **根源**：三连——① `tool_guard_startswith(abs, wn, ws, wn, pre)` 把工作区长度当作绝对路径长度传入，`alen < wlen + plen` 恒成立；② 前缀是**工作区相对**的，拼 `ws + "/" + pre` 时漏了分隔符（`ws == "/"` 时分隔符须为 0，否则出现 `//`）；③ 大小写敏感的挂载可让 `TESTS/expected/` 绕过
- **解决**：改传 `hub_strlen(abs)`；补 `sep` 逻辑；新增 `tool_guard_same_byte` 做 ASCII 大小写无关比对
- **连带裁决**：红线**只拦写**——判定收窄为 `v.risk != RISK_READ`，agent 仍可读 `bootcompiler` 源码做代码审查（需求 12）
- **教训**：**围栏的默认值必须是「不通过」。每条红线都要有一条「文件确实没被创建」的否定断言，光断言返回码 -9 不足以证明拦截生效**

#### 12.2.3 bash 工具退出码与 proc_capture 的 `set -e` 撞车 【已修复】

- **现象**：工作区不存在时 rc=9，被误读成工具自身失败
- **根源**：脚本 `cd ws || exit 9`，而捕获器的 `sh -c` 带 `set -e`
- **解决**：专用码 `TOOL_BASH_RC_NOCWD = 70`，出口映射为 `TOOL_ERR_ARG`

#### 12.2.4 错误码跨族撞号 【已修复】

- **现象**：`ToolResult.code` 只带一个整数，无族字段。预算 `BUDGET_ERR_EXHAUST` 原为 `-1`，与 `TOOL_ERR_NOTFOUND` 同值，模型收到 -1 无法区分「工具不存在」与「额度耗尽」
- **解决**：重划为互不相交的段——`TOOL_ERR_* -1..-9`、`GUARD_ERR_* -11/-12`、`BUDGET_ERR_* -21/-22`、`PATH_ERR_* -31..-36`、`REPLACE_ERR_COUNT -41`、`EDIT_ERR_* -42/-43`
- **教训**：**无族字段的返回码，段位就是文档；新族开工前先查全库占用**

### 12.3 修复成果

- `tests/run.sh` → `PASS=42 FAIL=0`（新增 `tool_path` 26 断言、`agent_tools` 42 断言，三连跑 md5 一致）
- `tests/errors.sh` → `PASS=10 FAIL=0`；`tests/scan.sh` → `files=124 clean=122 total_errors=48`
- `tests/scan.sh` 默认目录末尾原为 `agent`（该路径不存在），**整个 `L6-app` 长期脱扫** → 改为 `L6-app`，新增 17 文件全 OK，基线错误数不变
