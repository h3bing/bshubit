# 信任边界表（Trust Boundaries）

> 借鉴 Anthropic Rattle（2026-12-17 研究预览）的 THREAT_MODEL 做法：把
> **被证明的 / 被信任的 / 被测试的 / 只是假定的**逐项写清，而不是笼统一句「有测试」。
>
> 本仓目前的诚实结论只有一句：**没有任何一条链是从源码形式化证明到机器码的**。
> 下面登记的是「每一段到底靠什么站住」，以及它烂掉时谁会先发现。

## 一、证据等级

| 记号 | 含义 |
|---|---|
| **P** | 形式证明。**本仓目前没有**（Rattle 的 proved 档） |
| **T** | 根信任：假定正确，不在本仓证明范围内（C 编译器、libc、内核、硬件、第三方工具） |
| **X** | 测试证据：门禁 / 金标 / 差分交叉 / 注入灵敏度 |
| **A** | 假定：无自动化证据，靠人工评审与文档（应逐条消成 X 或注明为什么消不掉） |

★ **X 不是 P**：差分交叉只能说明「两边一样」，不能说明「两边都对」（`ARCH_REVIEW.md` §3.1）。
★ 等级是**每项最弱的一环**，不是最好的一环：一条链上 9 个 X + 1 个 T，整条记 T。

## 二、总表

### 2.1 构建与自举链

| 组件 | 等级 | 证据 | 失效后果 |
|---|---|---|---|
| 宿主编译器 gcc / clang | **T** | 由 `make deps` 检查存在与版本；正确性不在本仓范围 | 引导器二进制错，后续全错 |
| `bootcompiler/compiler.c`（C 引导器） | **T** | 根信任。辅助证据：`lexer_cross` / `parser_cross` / `sema_cross` 与 BS 侧逐字节对比；`bshost_failmodes`；`compiler_robustness`（含 ASan 档 `bin/bscc-asan`） | 自举种子错，且 BS 侧对照也错时差分看不见 |
| `bootcompiler/bscc_runtime.h`（C 运行时） | **T** | 根信任。`runtime_sync.sh`（声明同步）、`runtime_unused_gate.sh`（反向未登记）、`heapguard_gate.sh` | 内存/系统调用行为错；HEAPGUARD 只覆盖被抽检的案 |
| 内嵌 TCC / libtcc（`tcc/`） | **T** | 第三方。`deps_preflight.sh` 检查 API 代次；`bshost --run` 走 JIT | 代码生成或执行错 |
| `bin/bscc` → `bin/bshost` 自举 | **X** | `bshost_fixed_point.sh`（定点）、`bshost_only_rebuild.sh`（交付件按件名对表，默认集外） | 自举漂移；定点只钉「不再变」，不钉「对」 |

### 2.2 编译器（BS 侧）

| 组件 | 等级 | 证据 | 失效后果 |
|---|---|---|---|
| 词法 / 语法 / 语义前端（`L4-domain/compiler/`） | **X** | `lexer_cross` / `parser_cross` / `sema_cross`（2026-12-21 全量 657 份语料，与 C 侧逐字节比 rc + stderr + stdout）；`diag_utf8` / `diag_bytesync`；`no_line_continuation` | 接受错程序或拒绝对程序；差分只保证与 C 侧同错 |
| 代码生成 / 管道 | **X** | 默认集外：`codegen_cross` / `bshost_cross` / `compile_pipe_cross`（`--full`，小时级）；默认集内靠 `bshost_fixed_point` + 金标回归 | 语义保持没有独立证明；错码可能只在全量差分里现形 |
| BS 语言表面语义 | **A** | 无形式语义定义；前端「读到什么算什么」 | 与 C 侧共享同一个误读时无人发现 |

### 2.3 运行时与平台

| 组件 | 等级 | 证据 | 失效后果 |
|---|---|---|---|
| extern 运行时（`bootcompiler/runtime.bs` 214 条声明，实现散布在 `bscc_runtime.h` / libc / OS） | **T**（C 实现）+ **X**（行为） | 金标回归、压缩/网络/图形各族门禁、`heapguard_gate`、`runtime_unused_gate` | 平台差异或 UB；门禁只覆盖被跑到的路径 |
| Linux 平台 | **X** | 默认 `PLATFORM=unix`；绝大多数门禁在此跑 | 其它平台不因此受保 |
| Windows / MinGW | **X（仅 Windows 主机上）** | `Makefile` 的 `Windows_NT` 分支、`make test-win`（PowerShell + `-TempRedirect`）、8 份 `.windows.out` 变体（平台探针见 `tests/data/platform_probe.bs`） | 在 Linux 上无法验证 Windows 分支；未跑时它是 **A** 不是 X |
| GUI / X11 / Win32 后端 | **X / A** | `gui_*_gate.sh`（真实点击、按键、剪贴板、热加载、单页渲染） | 无显示环境时门禁红或需跳过；窗口管理器行为是 T |
| 网络 / TLS / HTTP2 | **X** | `tls13_con_gate`、`http2_frames_gate`、压缩族门禁；对端是本机 openssl/夹具 | 真实网络、真实证书、真实服务器行为是 T/A |
| 文件系统 / 时钟 / 调度 | **A** | 超时门禁只防挂死；时间读数在文档里明确不作精确判据 | 非确定、平台差异、并发竞态可能静默 |

extern 域粗分（2026-12-21，取数命令见 §五）：`ptr` 34 · `tcc` 15 · `win` 13 · `x11` 9 ·
`time` 5 · `cond` 5 · `string`/`print`/`mutex` 各 4 · `str`/`heap`/`gdi`/`file`/`arena` 各 3 ·
其余 1–2 条。★ 这张粗分只回答「信任面由哪些域构成」，不回答「每个域的不变量是什么」。
下面的机器可读块由 `tests/tools/trust_inventory.py` 重算比对（`tests/trust_boundaries.sh` 是它的门）：

<!-- trust-inventory:begin -->
extern_total=223
accept=1
alloc=1
arena=3
argc=1
args=2
argv=1
bind=1
bytes=1
calloc=1
chdir=1
chmod=1
clip=2
close=1
closedir=1
cond=5
connect=2
cos=1
cursor=1
deploy=1
dir=2
dup2=1
exe=2
execvp=1
exit=1
exp=1
fclose=1
fd=2
fdopen=1
fflush=1
file=3
fileno=1
fopen=1
fork=1
format=1
fprintf=1
fread=1
free=1
from=1
fseek=1
ftell=1
fwrite=1
gdi=3
getc=1
getcwd=1
getenv=1
gethostbyname=1
getpid=1
heap=3
htons=1
inet=1
is=1
kill=1
listen=1
log=1
memcmp=1
memcpy=1
memmove=1
memset=1
mkdir=1
mutex=4
opendir=1
pipe=1
platform=1
print=5
println=1
ptr=34
rand=1
read=1
readdir=1
readfile=1
readline=1
realloc=1
realpath=1
recv=2
rename=1
rmdir=1
run=2
secure=1
sem=2
send=1
set=1
setenv=1
setsid=1
setsockopt=1
shutdown=1
sin=1
sleep=1
socket=1
spawn=2
sqrt=1
srand=1
stat=3
stderr=1
stdin=1
stdout=1
str=3
strcmp=1
strdup=1
string=4
string64=1
stringf=1
strlen=1
sys=2
system=1
tcc=15
thread=2
time=5
trust=1
unlink=1
waitpid=1
win=13
writefile=1
writeline=1
x11=9
<!-- trust-inventory:end -->

### 2.4 测试与证据工具自身

| 组件 | 等级 | 证据 | 失效后果 |
|---|---|---|---|
| 金标文件 `tests/expected/*.out` | **X**（自指） | `run.sh` 逐字节比；`utf8_out` 校验编码 | 金标被 bless 错时整套「回归」只是在维护同一个错 |
| 外部裁判（Pillow、pysrt、webvtt-py、cryptography、openssl、lz4/bzip2） | **T**（正确性）+ **X**（接线） | 各门禁自带「裁判不在场就红，不静默跳过」的口径 | 裁判本身错时无人复核；依赖升级会改读数 |
| 量具的量具（`gatebite_gate` / `inject_*_base`） | **X** | 反向注入：改坏实现必须精确红，还原必须回绿 | 只覆盖已登记的注入点 |
| LLM / 图像生成端点 | **A** | 测试用本地 mock / 夹具；未验证真实供应商行为 | 线上端点行为、费率、超时都不在证据内 |
| `bin/` 交付件 | **X** | `bor_gate.sh` 按件名对表重建（默认集外）；否则可能只是旧产物 | 二进制与源码漂移 |

## 三、这张表不覆盖什么（明写的边界）

1. **没有形式化语义**：BS 源码到 MIR/C 的翻译是读取，不是证明。
2. **没有机器模型**：证明止步于「C 编译器和 x86/Linux 是对的」这一假定；与 Rattle 的差距就在这里。
3. **差分天花板的形状**：`bscc` 与 `bshost` 同错时交叉门禁全绿。
4. **金标自指**：expected 文件与实现可以一起错。
5. **时间与并发**：门禁的超时上限是防挂死，不是性能或竞态证明。
6. **平台外推**：Linux 上全绿不推出 Windows 行为；Windows 分支只在 Windows 主机上有 X。
7. **第三方与硬件**：gcc、tcc、libc、内核、CPU、外部 Python 包均为 T。

## 四、维护规则

1. 新增 `extern`、平台分支、`bin/` 交付件或门禁 ⇒ **同一改动里**更新本表。
2. 表内数字必须带日期与取数命令；**不写行号**（行号会腐烂，同 `bug-index.md` 的规矩）。
3. 表里没有 = **还没登记**，不是「不受信任」。登记优先于争论等级。
4. 等级只能按**整条链最弱一环**记；想升到 X，必须指出具体门禁与它覆盖的输入面。
5. 本表暂不进门禁（`plans/` 与 `docs/` 都不在 `scan.sh` 白名单）；后续接 `tests/trust_sync.sh` 后再改这条。

## 五、最近一次读数（2026-12-29）

```bash
wc -l bootcompiler/compiler.c bootcompiler/bscc_runtime.h
# 7769 bootcompiler/compiler.c
# 5624 bootcompiler/bscc_runtime.h
grep -c '^extern fn' bootcompiler/runtime.bs          # 222
sed -n '/^GATES=(/,/^)/p' tests/all_gates.sh | grep -c '^  "'
# 66
bash tests/run.sh                                    # 未跑全量（本轮只做单案复跑）
```

> 2026-12-21 的读数见下方；两段并存是为了让「数字随日期变」可见，不覆盖历史。

### 2026-12-21（历史）

```bash
wc -l bootcompiler/compiler.c bootcompiler/bscc_runtime.h
# 7701 bootcompiler/compiler.c
# 5209 bootcompiler/bscc_runtime.h
grep -c '^extern' bootcompiler/runtime.bs            # 214
sed -n '/^GATES=(/,/^)/p' tests/all_gates.sh | grep -c '^  "'
# 45（道数以数组现算为准；总纲里的 41 是旧读数）
bash tests/run.sh                                    # 2026-12-21 首轮：SCOPE=404
                                                     # PASS=374 FAIL=1 SKIPPED=29
                                                     # 唯一红项 agent_anim 已修并单案复跑 PASS
```

相关文档：`ARCH_REVIEW.md`、`AUDIT-2026-11-21.md`、`REVIEW_bshubit.md`、`DEBT.md`、
`bug-index.md`、`docs/总纲.md`。
