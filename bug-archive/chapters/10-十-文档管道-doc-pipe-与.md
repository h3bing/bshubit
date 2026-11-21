# 十、文档管道（doc_pipe）与统一编解码器缺陷（2026-09-18 会话）

（只读归档副本；正本 bug.md）

本轮修复聚焦 `L5-pipe/doc_pipe.bs` 与 `L4-domain/codec/document/*` 九个编解码器从「`--check` 零错误」到「9 格式管道路径全部跑通」的过程。共定位 6 大类共 12 项缺陷，含 3 条编译器能力边界的**新增**发现。

### 10.1 编译器能力边界（新增发现）

#### 10.1.1 Ptr32 函数指针调用完全不可用 【已规避】【高危】

- **现象**：doc_pipe 按 net_pipe 的 Ptr32 虚表模式实现 9 格式阶段回调，任何 Ptr32 调用（最简复现：`let b: Ptr32 = one_arg as Ptr32; b(41)`）运行即段错误，且无任何输出
- **根源**：bscc 对 `Ptr32`（`typedef char *(*)()`）生成的间接调用代码不可用（寄存器/参数约定错乱）；net_pipe 各测试**从不真正执行**其阶段函数，掩盖了该缺陷
- **解决**：doc_pipe 入口改为按 `p.format` 格式名字符串 else-when 分派（与 `net_pipe_load` 的装载方式同构），彻底移除函数指针字段与调用
- **位置**：`L5-pipe/doc_pipe.bs`（整文件重写，删除 open/parse/export 函数指针槽）
- **教训**：**参考既有模块时，必须确认其被测试真实执行过的路径，而非照抄未被验证的形态**

#### 10.1.2 结构体字段裸偏移写入跨帧不回传 【已规避】【高危】

- **现象**：阶段函数内经 `*(ptr_add(p, 96) as *Ptr) = ...` 直写视图字段，调用方读到的字段仍是旧值（如 doc 指针恒 0，导出报 -5）
- **根源**：编译器对视图按值拷贝生成代码，裸偏移写不触发 copy-out，字段更新不回传调用方结构
- **解决**：阶段内跨帧数据一律经**堆 out 单元**回传——入口分配 8 字节堆单元，实现写好指针后入口读回并赋 `p.doc`（copy-out 生效）
- **位置**：doc_pipe 全阶段；另见临时实验结论「view 标注偏移与编译后布局可能不一致」，**一律不要依赖裸偏移读写结构体**

#### 10.1.3 全程序聚合检查比单文件检查更严 【经验】

- **现象**：csv/xml 的 `hub_header_create(..., )` 第二参、html 的 `DOC_BLOCK_*` 常量、table_md 的 `HUB_COL_STRING`——单文件 `--check` 全零错误，doc_pipe 聚合 import 后全程序编译才报「参数类型不匹配」
- **解决**：按报错补 `as U32` / `as U8`
- **教训**：**验证必须做"全程序聚合编译"，单文件 --check 零错误不代表可用**

### 10.2 字面量字符经 slice_push 误用（值语义与指针语义混用）

#### 10.2.1 slice_push(out, 0x22 as Ptr) 崩溃 【已修复】【高危】【8 文件共犯】

- **现象**：任一编码器首次输出即段错误；valgrind 定位 memmove 从地址 `0x7b` 读 1 字节
- **根源**：`slice_push` 语义是「从参数指针拷贝 elem_size 字节」（指针语义），把数值字面量当指针传入 → 从 0x22 等低地址解引用
- **解决**：`hub_slice.bs` 新增值语义 `slice_wbyte(s, c)`（尾部写数值字节）；9 个编解码器全部字面量字符输出点改用它；字符串内容仍走 `slice_push(out, ptr_add(s, i))`
- **位置**：`L2-structure/hub_slice.bs` → `slice_wbyte`；json / csv / xml / table_md / markdown / toml / yaml 编码器

#### 10.2.2 ini 整行写入被当单字节 【已修复】

- **现象**：`slice_push(rs, line)` 期望追加整行字符串，实际仅写入首个字节
- **根源**：byte 切片 elem_size=1，slice_push 只拷贝 1 字节
- **解决**：逐字节推入 `slice_push(rs, hub_ptr_add(line, i))`
- **位置**：`L4-domain/codec/document/ini.bs` → `ini_encode_entry`

### 10.3 空指针出参（out 单元传 0）

#### 10.3.1 toml/yaml/markdown `*_read_line(0)` 经空指针写 【已修复】【高危】

- **现象**：toml_decode 等运行即段错误；valgrind：`Invalid write of size 8 @ 0x0`（`t_read_line(linep as Ptr)` 传 0）
- **根源**：out 参数应传真实 8 字节堆单元，误传裸 0
- **解决**：调用侧 `let linep: Ptr = hub_calloc(8, 1)` → 传入 → 读回 → `hub_free(linep)`；修复 3 处
- **位置**：`toml.bs` / `yaml.bs` / `markdown.bs` → `*_decode`

### 10.4 悬垂 / 栈地址跨帧存活

#### 10.4.1 yaml_decode 返回栈结构体指针 【已修复】【高危】

- **现象**：yaml 解码成功但编码输出为空（模型数据是栈上残留）
- **根源**：`return kv as Ptr` 指向函数栈帧内结构体，帧销毁后内容被覆写（json.bs 早已改堆拷贝模式，yaml 漏改）
- **解决**：`return hub_kv_clone(kv)`
- **位置**：`yaml.bs` → `yaml_decode`

#### 10.4.2 doc_pipe 关闭双重释放 【已修复】

- **现象**：重构残留 `ptr_free(pipe.doc)` 后又 `hub_free(pipe.doc)`（非 json 分支），同一指针二次释放
- **解决**：删除残留分支，统一 `hub_kv_free(m)` + `ptr_free(doc)`
- **位置**：`doc_pipe.bs` → `doc_kv_close_impl`

### 10.5 解析器逻辑缺陷

#### 10.5.1 toml 键名扫描死循环 【已修复】【高危】

- **现象**：`k = v`（键与 `=` 之间有空格）进入无限循环；`k=v` 正常
- **根源**：键名扫描的空格分支不推进扫描下标（只有非空格分支 `kw = kw + 1`）
- **解决**：改为「非空格才写入、每次都 `kw = kw + 1`」
- **位置**：`toml.bs` → `toml_decode`

#### 10.5.2 table_md 首格永远取不到 【已修复】

- **现象**：表格解码出 0 列（编码只剩孤立的 `|` 与换行）
- **根源**：单元格提取用 `ci == cell_idx - 1` 触发 start，cell_idx=0 时目标值 -1 永不匹配
- **解决**：按「第 n 个管道符」定位——第 cell_idx 根管道符后记 start，第 cell_idx+1 根记 end
- **位置**：`table_md.bs` → `tm_extract_cell`

#### 10.5.3 table_md 复用缓冲区未复位 【已修复】

- **现象**：数据行首格多出上一行（分隔行）残留，如 `| 1 - | --- |`
- **根源**：`tm_read_line` 复用同一 buf 而不写终止符，`hub_strlen` 读到旧行残留
- **解决**：行末写 `buf[w] = 0`
- **位置**：`table_md.bs` → `tm_read_line`

### 10.6 编码语义偏差

#### 10.6.1 yaml 缩进 1 空格/层 【已修复】

- **现象**：round-trip 不稳定：期望 `db:\n  host: x\n`，输出 `db:\n host: x\n`
- **根源**：`y_ws(out, depth)` 按层号输出空格数，应为 2 倍
- **解决**：`y_ws(out, depth * 2)`
- **位置**：`yaml.bs` → `y_enc`

### 10.7 排查记录（非缺陷真相，供复盘）

- **表格数据「丢失」实为测试输入长度截断**：table_md 空单元格曾误疑为 hub_table / 克隆缺陷（独立最小复现全部通过），真因是测试传 `n=28` 而源串实为 34 字节，数据行被截断只剩 `| 1 `。**复现前先核对 n 与源串长度一致**

### 10.8 已知限制（文档化）

- hub_map 容量 8 触发 rebuild（used≥6），本轮「填后克隆」浅克隆仅对每层 ≤5 键安全（既有限制）
- `codec_encode` 经函数指针返回结构体不可用（见 3.4）；编码一律直调具体 `*_encode`
- markdown / toml 编码做规范化（尾部补空行 / 节前空行），身份性断言以规范化文本为准

### 10.9 修复成果

- 9 格式 open/parse/export 全 `0 0 0`，导出长度正确：json 13 / csv 14 / ini 4 / toml 29 / yaml 13 / xml 21 / html 38 / markdown 9 / table_md 34
- `tests/cases/doc_pipe_flow.bs` 24 项断言全过，期望固化于 `tests/expected/doc_pipe_flow.out`
- `tests/run.sh` → `PASS=8 FAIL=0`；L1-base / L2-structure / L5-pipe / L4 编解码器全目录扫描 0 错误
