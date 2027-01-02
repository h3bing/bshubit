#define _GNU_SOURCE
/*
 * ByteStream Runtime Library (bscc_runtime.h)
 * ================================================================
 * 运行时库 — 提供 ByteStream 程序运行所需的基础设施。
 *
 * 设计原则：
 *   - 能用 .bs + extern "C" 实现的放在 lib/ 扩展库中（数学、随机数等）
 *   - 需要 C 标准库/系统调用且无法用 extern "C" 简化的放在这里
 *   - 编译器只生成 #include "bscc_runtime.h"，不硬编码任何函数体
 *
 * 对应声明：lib/core.bs
 * 编译：编译器自动 -Ilib/ 包含此头文件
 */
#ifndef BSCC_RUNTIME_H
#define BSCC_RUNTIME_H


#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdarg.h>
#include <time.h>
#include <ctype.h>
#include <errno.h>
#include <limits.h>
#include <assert.h>
#include <math.h>

#ifdef __TINYC__
/* ★[局部补丁·非上游] 自建 libtcc 静态归档不含 __dso_handle，TCC 在 EXE 模式
 * 链接任何引用 tcc_* 的程序（bshost 自己就是）时报
 *   tcc: error: undefined symbol '__dso_handle'
 * 这里补一个定义兜底；gcc 侧由 crtbegin.o 提供，故只在 __TINYC__ 下生效。 */
void *__dso_handle = 0;
#endif


#ifdef _WIN32
#include <windows.h>
#include <direct.h>
#include <sys/stat.h>
#include <signal.h>     /* 生成代码的 main 前缀里有 signal(SIGPIPE, SIG_IGN) */
#include <process.h>    /* _getpid：Windows 上 getpid() 的等价物 */
#include <io.h>         /* _setmode / _fileno */
#include <fcntl.h>      /* _O_BINARY */
#ifdef __TINYC__
#include <sys/unistd.h>
#include <sys/time.h>
#include <sys/types.h>
#else
#include <pthread.h>
#include <ws2tcpip.h>
#include <dirent.h>
#include <unistd.h>
#include <sys/time.h>
#include <sys/types.h>
#endif
#define BSCC_PATH_SEP "\\"

/* ---- 生成代码里两个 POSIX 名字的 Windows 落地 ----
 * 每个被编译的程序的 main 前缀都是 codegen 固定的：
 *     signal(SIGPIPE, SIG_IGN);
 *     srand(... time(NULL) ^ ((unsigned long)getpid() << 16));
 * （模板在 bootcompiler/compiler.c 的代码生成段与 L4-domain/compiler/
 *   codegencore.bs 里各一份，两者必须一致 —— bshost_fixed_point.sh 会逐字节比）
 * 这两个名字在 Windows 上不存在：
 *   - **SIGPIPE**：Windows 没有这个信号。写已关闭的管道返回
 *     ERROR_BROKEN_PIPE，是**同步错误码**而不是异步信号，所以「忽略 SIGPIPE」
 *     在 Windows 上是**无害的空操作**。这里给个值只为让那行编译得过；
 *     MSVCRT 的 signal() 收到未知信号返回 SIG_ERR，不会崩。
 *   - **getpid**：不存在，process.h 的 _getpid() 是等价物。
 * ★刻意**不改生成代码文本**：一旦动模板，bscc 与 bshost 两侧都得改，
 *   且全部金标 C 文本都会变（定点门禁直接红）。把平台差异收在这里，
 *   生成代码保持平台无关 —— 这也是适配该有的方向。 */
#ifndef SIGPIPE
#define SIGPIPE 13
#endif
#define getpid _getpid
#else

#define BSCC_PATH_SEP "/"
#include <unistd.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/socket.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include <netdb.h>
#include <pthread.h>
#include <semaphore.h>
#include <dlfcn.h>
#include <sys/mman.h>
#include <fcntl.h>
#include <poll.h>
#include <dirent.h>
#include <sys/time.h>
#include <sys/ioctl.h>
#include <signal.h>
#include <termios.h>
#include <sys/wait.h>
#endif

/* Windows/TCC 兼容: strtoll/strtoull 在旧 msvcrt 中不可用 */
#ifdef _WIN32
  #ifndef strtoll
    #define strtoll(s, end, base) _strtoi64(s, end, base)
  #endif
  #ifndef strtoull
    #define strtoull(s, end, base) _strtoui64(s, end, base)
  #endif
#endif



/* ================================================================
 * 类型定义 — 与 core.bs 中的类型声明对应
 * ================================================================ */

typedef signed char    I8;
typedef short          I16;
typedef int            I32;
typedef long long      I64;
typedef unsigned char  U8;
typedef unsigned short U16;
typedef unsigned int   U32;
typedef unsigned long long U64;
typedef float          F32;
typedef double         F64;
typedef bool           Bool;
typedef char*         Ptr;
/* 回调函数指针：参数个数不固定，兼容各模块 fn(data)/fn(key,data,ud) 等形态 */
typedef char *(*Ptr32)();
typedef char*          string;             /* string = char* per §3.1 */

#ifdef _WIN32
/* ---- 远程新增两族 POSIX 名字的 Windows 落地（与 SIGPIPE/getpid 同一口径：
 *      平台差异收在这里，调用点保持平台无关；Linux 分支有真 dlfcn.h/poll.h）----
 * ① dlfcn（hub_dlclose 与 X11 窗口后端用）：dlopen→LoadLibraryA、
 *   dlsym→GetProcAddress、dlclose→FreeLibrary（成功 0 对齐）。RTLD_* 在
 *   LoadLibrary 语义下没有对应开关 —— Windows 加载即完整绑定，给位值只为
 *   让 `RTLD_LAZY | RTLD_LOCAL` 编得过。X11 后端在 Windows 上必然打不开
 *   libX11.so ⇒ dlopen 失败 ⇒ hub_x11_init 返回 -1 —— 这正是无头模式要的
 *   形状：编译得过、运行时诚实失败，不假装支持。 */
#define RTLD_LAZY   1
#define RTLD_NOW    2
#define RTLD_GLOBAL 0x100
#define RTLD_LOCAL  0
static inline Ptr bscc_w_dlopen(const char *path) {
    if (!path) return NULL;
    return (Ptr)LoadLibraryA(path);
}
static inline Ptr bscc_w_dlsym(Ptr h, const char *name) {
    if (!h || !name) return NULL;
    return (Ptr)GetProcAddress((HMODULE)h, name);
}
static inline I32 bscc_w_dlclose(Ptr h) {
    if (!h) return -1;
    return FreeLibrary((HMODULE)h) ? 0 : -1;
}
#define dlopen(path, flags) bscc_w_dlopen((path))
#define dlsym(h, name)      bscc_w_dlsym((h), (name))
#define dlclose(h)          bscc_w_dlclose(h)

/* ② poll（hub_stdin_poll 用）：控制台句柄按「有无输入事件」、管道句柄按
 *   「有无未读字节」判可读，其余句柄如实报错。超时用 Sleep 粗粒度兜底
 *   （轮询语义，不是精确等待）。
 *   ★不定义全局 `poll` 宏——BS 生成的 BackendOps 等结构有名为 poll 的
 *   函数指针成员，`v.poll(inst,out)` 会被全局宏按 2 参撞 3 参形参（TCC
 *   报 "macro 'poll' used with too few args"）；分派收进 hub_stdin_poll
 *   内部按平台直调，命名空间保持干净。 */
#define POLLIN  0x0001
#define POLLOUT 0x0004
#define POLLERR 0x0008
struct pollfd { int fd; short events; short revents; };
static inline int bscc_w_poll(struct pollfd *fds, unsigned long nfds, int timeout_ms) {
    if (!fds || nfds != 1) return -1;
    HANDLE h = (HANDLE)_get_osfhandle(fds[0].fd);
    if (h == INVALID_HANDLE_VALUE || !h) return -1;
    DWORD avail = 0, evn = 0;
    if (GetFileType(h) == FILE_TYPE_CHAR) {
        if (!GetNumberOfConsoleInputEvents(h, &evn)) return -1;
        avail = evn;
    } else if (!PeekNamedPipe(h, NULL, 0, NULL, &avail, NULL)) {
        return -1;
    }
    if (avail == 0) {
        if (timeout_ms > 0) Sleep((DWORD)timeout_ms);
        return 0;
    }
    fds[0].revents = POLLIN;
    return 1;
}
#endif

/* 前向声明 — 解决调用顺序依赖 */
static inline string hub_from_cstr(char *s);

/* ================================================================
 * 命令行参数访问
 * ================================================================ */
static int _bscc_argc = 0;
static char **_bscc_argv = NULL;

#ifdef _WIN32
static char **_bscc_utf8_argv = NULL;
/* Windows CRT 的 main(argv) 走 ANSI 代码页（中文 Windows 上是 GBK），而 BS 的
 * 源码 / JSON / A2UI 帧一律 UTF-8。直接把 argv 塞进帧会写出非法 UTF-8：
 * 实测 `bsclient --template login --fill login.title=欢迎` 落进帧的是
 * `\xbb\xb6\xd3\xad`（GBK），既过不了 UTF-8 裁判也烘不出字形。
 * 在唯一入口 _bscc_set_args 里把 argv 统一转成 UTF-8，与 Linux 语义对齐。 */
static char *hub_win_utf8_arg(const char *s) {
    /* TCC 自带的 windows.h 没有 CP_ACP / CP_UTF8 宏；这两个码页号是 Win32 常量。 */
    const unsigned int cp_acp = 0, cp_utf8 = 65001;
    int wlen = (int)MultiByteToWideChar(cp_acp, 0, s, -1, NULL, 0);
    if (wlen <= 0) return _strdup(s);
    wchar_t *ws = (wchar_t *)malloc((size_t)wlen * sizeof(wchar_t));
    if (!ws) return _strdup(s);
    if ((int)MultiByteToWideChar(cp_acp, 0, s, -1, ws, wlen) <= 0) {
        free(ws);
        return _strdup(s);
    }
    int ulen = (int)WideCharToMultiByte(cp_utf8, 0, ws, -1, NULL, 0, NULL, NULL);
    char *u = NULL;
    if (ulen > 0) {
        u = (char *)malloc((size_t)ulen);
        if (u) WideCharToMultiByte(cp_utf8, 0, ws, -1, u, ulen, NULL, NULL);
    }
    free(ws);
    if (!u) return _strdup(s);
    return u;
}
#endif

static inline void _bscc_set_args(int argc, char **argv) {
    _bscc_argc = argc;
    _bscc_argv = argv;
#ifdef _WIN32
    /* ---- 换行语义对齐（Windows 适配的关键一条）----
     * Windows 的 CRT 默认把文本模式的 stdout 里的 '\n' **自动翻译成 "\r\n"**，
     * 而 Linux 原样输出 '\n'。后果：同一份 .bs 源码在 Windows 上跑出来的字节
     * 与 tests/expected/*.out（LF 金标，245 份）**逐字节不等** —— 每一道金标
     * 都会红，且差异只体现在肉眼看不见的行尾上（PowerShell 里对比甚至显示
     * 内容一模一样，只有长度 11 vs 8）。
     * 这里把 stdout/stderr 切成二进制模式，让「同一个程序在哪跑，输出字节
     * 就一样」—— 这正是金标比对能成立的前提，也是跨平台该有的语义。
     *
     * 为什么放在这里：每个生成程序的 main **第一句**都是
     * `_bscc_set_args(__bscc_argc, __bscc_argv);`（三种模板都一样，
     * 见 compiler.c / codegencore.bs），所以这是唯一「必然执行、且早于任何
     * 输出」的点。刻意**不改生成代码模板** —— 那会让 bscc 与 bshost 两份
     * 模板都要动，且全部金标 C 文本改变（bshost_fixed_point.sh 直接红）。 */
    _setmode(_fileno(stdout), _O_BINARY);
    _setmode(_fileno(stderr), _O_BINARY);
    if (argc > 0) {
        _bscc_utf8_argv = (char **)calloc((size_t)argc + 1, sizeof(char *));
        if (_bscc_utf8_argv) {
            int i;
            for (i = 0; i < argc; i++) {
                _bscc_utf8_argv[i] = hub_win_utf8_arg(argv[i]);
            }
            _bscc_argv = _bscc_utf8_argv;
        }
    }
#endif
}

static inline int hub_argc(void) {
    return _bscc_argc;
}

static inline char* hub_strdup(Ptr s);
static inline char* hub_argv(int index) {
    if (index < 0 || index >= _bscc_argc) return hub_from_cstr("");
    return hub_strdup(_bscc_argv[index]);
}
/* ---- 可变参数访问（规范 §6.4.2 槽数组布局：槽 0 = 个数，槽 1..n = 64 位槽值） ---- */
static inline I32 hub_args_count(Ptr args) {
    if (!args) return 0;
    return (I32)*(long long*)args;
}
static inline Ptr hub_args_get(Ptr args, I32 index) {
    if (!args) return NULL;
    long long n = *(long long*)args;
    if (index < 0 || (long long)index >= n) return NULL;
    return (Ptr)(((long long*)args)[1 + index]);
}

/* ================================================================
 * 输出函数（统一 hub_ 前缀，codegen 通过 #define 映射旧名）
 * ================================================================ */

static inline void hub_print(char *msg) {
    if (msg) printf("%s", msg);
}

static inline void hub_print_int(int val) {
    printf("%d", val);
}

static inline void hub_println(char *msg) {
    if (msg) printf("%s\n", msg);
    else printf("\n");
}

static inline void hub_print_byte(unsigned char b) {
    putchar((int)b);
}

static inline void hub_print_char(char c) {
    putchar(c);
}

static inline void hub_print_newline(void) {
    putchar('\n');
}

/* ================================================================
 * 内存管理
 * ================================================================ */

/* ================================================================
 * 两层内存分配器（Tier-1 bump arena / Tier-2 真实堆）
 *
 * 默认模式 (arena_mode=0)：行为与原实现完全一致（真 malloc/free），
 * 保证用户程序（独立进程嵌入本运行时）零回归。
 * 编译器/LSP 入口调用 hub_arena_init() 开启 arena 模式后：
 *   - alloc/concat/str_sub 等瞬态内存从 Tier-1 bump arena 分配；
 *   - free 对这些 arena 指针为安全 no-op（double-free / use-after-free /
 *     invalid-free 在根源上不可能发生）；
 *   - hub_arena_reset() 一次性释放整段 arena（“一个 arena 一次 free”）；
 *   - 需要在 reset 后存活的长生命周期对象（如 LSP 文档缓冲）用
 *     hub_heap_*（Tier-2 真 malloc/free），明确与 arena 区分。
 * ================================================================ */
static int _bscc_arena_mode = 0;                       /* 默认关闭：真 malloc/free */
#define BSCC_ARENA_SEG (16u*1024u*1024u)               /* 16MB 分段 */
static void  *_bscc_arena_head = NULL;                 /* 段链表（存于各段头部 prev 链） */
static char *_bscc_arena_cur   = NULL;                 /* 当前段 bump 指针 */
static char *_bscc_arena_end   = NULL;                 /* 当前段末 */

static unsigned long long _bscc_arena_total = 0;   /* 诊断: 累计分配量 */
static int _bscc_arena_segs = 0;                   /* 诊断: 段计数 */

/* ================================================================
 * ★TEMP-PROBE（§322 越界写狩猎）——用后即删，期间禁止重建 bscc/bshost。
 * 双轨哨兵：Tier-2 heap 每块 16B 头（size+magic）+ 8B 尾 0xC5（free 时验）；
 * arena 每块尾 8B 0xA5 + 登记表（真 malloc，防递归），新分配前验上一块、
 * 每 65536 次全表巡检、reset/atexit 终检。命中即打 stderr 并**计数**。
 * ★2026-11-23（bug.md §404 / DEBT D-11 ①）：原先命中后 `*(volatile int*)0 = 0`
 * **故意 AV**「冻结现场」—— 那在生产路径上意味着：用户程序一个 off-by-one
 * 就崩在 `0xC0000005` 上，而不是任何可指的诊断；且崩了就没有后续读数，
 * 「命中几次」永远只能知道 ≥1。现在改成**计数 + 报告**，进程跑完，
 * 收尾印 `[HEAPGUARD] hits=N`（N>0 即红，②接进门禁）。
 * 探针只影响 JIT 读盘的头，不重建宿主则宿主自身不带哨兵（避免重蹈 §322 宿主挂死）。
 * ================================================================ */
#define BS_HG_MAGIC 0xB5C0A11C0FFEE5EELL
#define BS_HG_FREED 0xB5DEAD5EEDBEEF00LL
#define BS_HG_GUARD_MAGIC 0xB5C0A11C6DADE5EELL

/* ★D-11③ 确定性档（2026-12-11）：guard page。
 * `BS_HEAPGUARD_GUARD=1` 时 Tier-2 每块单独 mmap，末页 PROT_NONE，载荷**贴着**
 * guard 收尾（16B 对齐余量在 free 时逐字节验 0xC5）⇒ 越界写不再取决于「恰好落在
 * 哪里」：对齐余量内由哨兵抓，越过余量即当场 SIGSEGV。
 * 头 32B：[base][len][n][magic]，于是旧的 `ptr-16` / `ptr-8` 读法（n / magic）不变。
 * Windows 没有 mmap ⇒ 该档不生效（回落普通档，读数如实）。 */
#ifndef MAP_ANONYMOUS
#define MAP_ANONYMOUS MAP_ANON
#endif
static int _bs_hg_guard_on(void) {
#ifdef _WIN32
    return 0;
#else
    static int v = -1;
    if (v < 0) v = getenv("BS_HEAPGUARD_GUARD") != NULL;
    return v;
#endif
}
static unsigned long long _bs_hg_seq = 0;
static unsigned long long _bs_hg_hits = 0;   /* ★D-11 ①：命中累计，收尾印出 */
/* ★2026-11-22：**最近 16 次分配的环形记录**（地址/尺寸/序号）。
 * `recent` 那一支报的是「上一块」，可光有「上一块」定位不到人 —— 报出它前后
 * 各几块的尺寸，就能把它对回源码里那一行分配（尺寸是最好的指纹）。
 * 只在探针里，默认静默、不改变任何分配行为。 */
#define BS_AG_RING 16
typedef struct { char *p; unsigned long long n; unsigned long long seq; } _bs_ag_ent;
static _bs_ag_ent _bs_ag_ring[BS_AG_RING];
static unsigned long long _bs_ag_ringn = 0;
static void _bs_ag_note(char *p, unsigned long long n) {
    _bs_ag_ring[_bs_ag_ringn % BS_AG_RING].p = p;
    _bs_ag_ring[_bs_ag_ringn % BS_AG_RING].n = n;
    _bs_ag_ring[_bs_ag_ringn % BS_AG_RING].seq = _bs_hg_seq;
    _bs_ag_ringn++;
}
static void _bs_hg_report(const char *kind, char *p, unsigned long long n, long long off, unsigned char v) {
    /* ★默认静默（§385/§322 述）：探针的每条报告含**裸机器地址**（ptr=0x7f…，
     * 每次运行都不同），run.sh 逐字节比 stdout，且它把 stderr 合进输出（2>&1），
     * 未观察时的全量回归会被这些行污染成红 —— 「不静默」本身破坏了一条门禁
     * 的契约（hub_path/vtt 那类案必须一如既往地绿）。观察时显式开
     * BS_HEAPGUARD_PROBE，heapguard_gate 也在此口径上建有真正的判线（§297）。
     * 命中计数仍然有效：收尾报告的 summary 同样由 arm 控制，不打印即判据缺失。 */
    if (getenv("BS_HEAPGUARD_PROBE") == NULL)
        return;
    /* ★2026-11-22：`free-non-heap` 这一支的**定性**信息。原报告只说「magic 不对」，
     * 可 magic 不对有两种完全不同的成因：① 真跨层 —— 指针是 **arena** 块的，
     * `ptr-16` 落在前一块的载荷里（读到 0 很正常）；② 头被覆写 —— 指针是真堆块的，
     * 但 16B 头被程序写坏了。这两种的修法相反（① 要走 `ptr_free`/`_bsa_free`，
     * ② 要找越界写），不区分就是「报了个判据但没报判据看到了什么」（§297 同族）。
     * 判据：`_bscc_arena_head` 段链逐段量 `p` 是否落在 `[seg, seg+SEG)` 内。 */
    int in_arena = 0;
    void *s;
    int k;
    unsigned long long seg_lo = 0, seg_hi = 0;
    if (_bscc_arena_mode) {
        for (s = _bscc_arena_head; s; s = *(void **)s) {
            char *lo = (char *)s, *hi = lo + BSCC_ARENA_SEG;
            if (p >= lo && p < hi) {
                in_arena = 1; seg_lo = (unsigned long long)(size_t)lo;
                seg_hi = (unsigned long long)(size_t)hi;
                break;
            }
        }
    }
    fflush(stderr);
    fprintf(stderr, "\nHEAPGUARD[%s]: size=%llu off=%+lld now=0x%02x ptr=%p seq=%llu\n",
            kind, n, off, (unsigned int)v, (void *)p, _bs_hg_seq);
    fprintf(stderr, "  tier: arena_mode=%d ptr_in_arena_seg=%d seg=[%llx,%llx)\n",
            _bscc_arena_mode, in_arena, seg_lo, seg_hi);
    /* 头 16B 逐字节。`p` 可能贴着页首，故先挡掉低地址；真 AV 也无所谓 —— 本来就是
     * 「钉在证据上」的那一步。 */
    if ((unsigned long long)(size_t)p > 0x10000ULL) {
        fprintf(stderr, "  hdr[-16..-1]:");
        for (k = 0; k < 16; k++)
            fprintf(stderr, " %02x", (unsigned char)p[-16 + k]);
        fprintf(stderr, "\n");
    }
    /* 最近 16 次分配（旧→新）。最后一条就是**触发本次检查**的那一次分配。 */
    if (_bs_ag_ringn > 0) {
        unsigned long long start = _bs_ag_ringn > BS_AG_RING ? _bs_ag_ringn - BS_AG_RING : 0;
        fprintf(stderr, "  ring[%llu..%llu):", start, _bs_ag_ringn);
        for (k = 0; k < 16; k++) {
            unsigned long long i = start + (unsigned long long)k;
            if (i >= _bs_ag_ringn) break;
            fprintf(stderr, " #%llu:p=%p,n=%llu", i, (void *)_bs_ag_ring[i % BS_AG_RING].p,
                    _bs_ag_ring[i % BS_AG_RING].n);
        }
        fprintf(stderr, "\n");
    }
    fflush(stderr);
    fflush(stdout);   /* ★探针自阐：stdout 重定向到文件时是块缓冲，不刷就连同
                          「跑死在第几条判线之后」一起丢 —— 现场必须完整 */
    _bs_hg_hits++;                /* ★D-11 ①：只计数，**不 AV**（原 `*(volatile int*)0=0`） */
}
static _bs_ag_ent *_bs_ag_reg = NULL;
static unsigned long long _bs_ag_regn = 0, _bs_ag_cap = 0;
static void _bs_ag_check(_bs_ag_ent *e, const char *when) {
    unsigned char *c;
    int k;
    if (!e->p) return;
    c = (unsigned char *)e->p + e->n;
    /* ★D-11 ①：一个块只算**一次**命中。原先循环里每发现一个坏字节就报一次，
     * 于是一块被抹平 8 字节就记 8 次 —— 计数会把「一块被写坏」放大成「八次越界」。 */
    for (k = 0; k < 8; k++)
        if (c[k] != 0xA5) { _bs_hg_report(when, e->p, e->n, k, c[k]); break; }
}
static void _bs_ag_scan(const char *when) {
    unsigned long long i;
    for (i = 0; i < _bs_ag_regn; i++) _bs_ag_check(&_bs_ag_reg[i], when);
}
static void _bs_ag_register(char *p, unsigned long long n) {
    if (_bs_ag_regn > 0) _bs_ag_check(&_bs_ag_reg[_bs_ag_regn - 1], "recent");  /* 新块落盘前验上一块：追身越界零延迟接住 */
    if (_bs_ag_regn == _bs_ag_cap) {
        unsigned long long nc = _bs_ag_cap ? _bs_ag_cap * 2 : 8192;
        _bs_ag_ent *np = (_bs_ag_ent *)realloc(_bs_ag_reg, (size_t)(nc * sizeof(_bs_ag_ent)));
        if (!np) return;
        _bs_ag_reg = np;
        _bs_ag_cap = nc;
    }
    _bs_ag_reg[_bs_ag_regn].p = p;
    _bs_ag_reg[_bs_ag_regn].n = n;
    _bs_ag_regn++;
}
static inline char *_bsa_arena_alloc(unsigned long long size) {
    unsigned long long orig = size;                 /* ★PROBE: 哨兵钉在「调用方以为的块尾」 */
    size = (size + 15u) & ~(unsigned long long)15u;                /* 16 字节对齐 */
    if (size == 0) size = 16;
    unsigned long long want = size + 8u;            /* ★PROBE: 每块多备 8B 哨兵 */
    if (want > (1u<<20)) {
        /* fprintf(stderr, "[ARENA] big alloc size=%zu\n", size); */
    }
    if (_bscc_arena_cur == NULL || (unsigned long long)(_bscc_arena_end - _bscc_arena_cur) < want) {
        /* 分支阈值必须把**段头**算进去：段头（`*(char**)nb = prev`，8 字节）是
         * 从这一段里**切出来**的，所以 `seg = BSCC_ARENA_SEG` 时实际可用只有
         * `BSCC_ARENA_SEG - 8`。
         *
         * 原条件是 `size > BSCC_ARENA_SEG`，对 `size ∈ (SEG-8, SEG]`（也就是
         * **正好 16 MiB** 这个最常见的「按 2 的幂翻倍」落点）判成「16MB 段装得下」，
         * 紧接着的自检 `end - cur < size` 必然成立 → abort。
         * 症状：`ptr_alloc(16MiB)` 必炸，`Fatal: arena segment too small`、
         *       exit 134、**一字节输出都没有**，且报错点在分配器内部，
         *       离真正做这次分配的调用点隔了好几层。
         * 判据（新）：段要能装下 `size` **加上**段头，就用大段。
         */
        unsigned long long need = want + sizeof(char *) + 16u;
        unsigned long long seg = need > BSCC_ARENA_SEG ? need : BSCC_ARENA_SEG;
        char *nb = (char*)malloc(seg);
        if (!nb) { fprintf(stderr, "Fatal: arena OOM (%zu bytes)\n", size); abort(); }
        *(char **)nb = _bscc_arena_head;                /* 段头存 prev 链 */
        _bscc_arena_head = nb;
        _bscc_arena_cur  = nb + sizeof(char *);
        _bscc_arena_end  = nb + seg;
        _bscc_arena_segs++;
        _bscc_arena_total += seg;
        /* fprintf(stderr, "[ARENA] new segment #%d seg=%zu total=%lluMB\n",
                _bscc_arena_segs, seg, _bscc_arena_total / (1024u*1024u)); */
        if ((unsigned long long)(_bscc_arena_end - _bscc_arena_cur) < want) {
            fprintf(stderr,
                "Fatal: arena segment too small: size=%llu seg=%llu avail=%llu "
                "hdr=%zu BSCC_ARENA_SEG=%u\n",
                size, (unsigned long long)seg,
                (unsigned long long)(_bscc_arena_end - _bscc_arena_cur),
                sizeof(char *), (unsigned)(BSCC_ARENA_SEG));
            abort();
        }
    }
    char *p = _bscc_arena_cur;
    _bscc_arena_cur += want;
    {
        unsigned char *c = (unsigned char *)p + orig;
        int k;
        for (k = 0; k < 8; k++) c[k] = 0xA5;        /* ★PROBE 尾哨兵 */
    }
    _bs_ag_register(p, orig);
    _bs_ag_note(p, orig);
    _bs_hg_seq++;
    if ((_bs_hg_seq & 0xFFFFULL) == 0) _bs_ag_scan("periodic");
    return p;
}

/* 内部分配器：arena 模式取 arena，否则取真 malloc */

/* 单次分配上限。与 hub_alloc 原有策略（1GB）一致；hub_readfile 自身另限 64MB，
 * 编译器自己也没有一次要 1GB 以上的缓冲。留在这里而不是只留在 hub_alloc，
 * 是因为 `_bsa_alloc` 是**所有**分配路径的唯一收口（hub_alloc / hub_calloc /
 * hub_realloc / hub_from_cstr / hub_str_dup / hub_concat / hub_format /
 * hub_getenv / hub_readline / hub_readfile 都经过它）。 */
#define HUB_ALLOC_MAX (1024ULL*1024ULL*1024ULL)

/* `size` 是 `unsigned long long`，所以**任何负的 I32/I64 都以接近 2^64 的值进来**。
 * 这不是理论问题：`_bsa_arena_alloc` 的 16 字节对齐
 *   `size = (size + 15) & ~15`
 * 对 `size ∈ [2^64-15, 2^64-1]` 回绕成 0（被 `if (size==0) size=16` 吞掉，看起来
 * 正常），但 `size = 2^64-16` 这类值**原样穿过对齐**，接着
 *   `seg = size + sizeof(char*) + 16`  →  回绕成 8
 * 于是 `malloc(8)` 成功、`cur == end`，那句自检
 *   `if (end - cur < size) "arena segment too small"`
 * 才炸 —— 报错点在**分配器里**，离真正把负长度算出来的调用点隔了好几层，
 * 症状是 exit 134 且**一个字节的输出都没有**。
 * 真正的 bug 在调用方（把负的 count/size 传了进来），这里只负责**不装作成功**：
 * 原实现把一个 2^64-16 字节的请求压成 8 字节的段，等于默默返回一块 8 字节的
 * 内存给一个要 2^64 字节的调用方 —— 紧接着的 memcpy 才是真正的段错误。 */
static inline char *_bsa_alloc(unsigned long long size) {
    if (size > HUB_ALLOC_MAX) {
        fprintf(stderr,
            "Fatal: implausible alloc size=%llu (0x%llx) bytes, cap=%llu\n"
            "  ↑ 负长度当 size_t 传进来了（I32 越界/下溢/相减出错）；\n"
            "    真正的 bug 在调用方，abort 只是最后一道闸。\n",
            size, size, (unsigned long long)HUB_ALLOC_MAX);
        abort();
    }
    if (_bscc_arena_mode) return _bsa_arena_alloc(size);
    return malloc(size ? size : 1);
}
/* `count * size` 必须查溢出：两个都合法（各自 ≤ 1GB）而乘积回绕的组合，
 * 会把 `ptr_calloc(负数, 4)` 这种错误变成一次「成功」的 8 字节分配。 */
static inline char *_bsa_calloc(unsigned long long count, unsigned long long size) {
    if (size != 0 && count > (~0ULL) / size) {
        fprintf(stderr,
            "Fatal: calloc overflow count=%llu size=%llu product=0x%llx\n"
            "  ↑ 负 count 当 size_t 传进来了。\n",
            count, size, count * size);
        abort();
    }
    unsigned long long n = count * size;
    char *p = _bsa_alloc(n ? n : 1);
    if (p) memset(p, 0, n ? n : 1);
    return p;
}
static inline char *_bsa_realloc(char *ptr, unsigned long long size) {
    if (_bscc_arena_mode) {
        /* arena 不支持原地扩展：新建+拷贝，旧块随 reset 统一释放 */
        char *np = _bsa_alloc(size ? size : 1);
        if (np && ptr) memcpy(np, ptr, size);
        return np;
    }
    return realloc(ptr, size);
}
static inline void _bsa_free(char *ptr) {
    if (_bscc_arena_mode) return;                      /* arena 指针：统一回收，不做单块释放 */
    free(ptr);
}

/* ---- 编译器/LSP 入口 API ---- */
static inline void hub_arena_reset(void);
static void _hub_arena_atexit(void) { hub_arena_reset(); }
/* ★D-11 ①：收尾报总命中数。**印在 `hub_arena_reset` 里**而不是 atexit 里 ——
 * 因为 JIT 变体（`hub_arena_init_nx`，`bshost --run/--jit` 走的就是它）
 * **不注册 atexit**（宿主 `tcc_delete` 后处理器地址即悬垂），只在
 * `compile_pipe_close` 显式 `hub_arena_reset`。印在 reset 里两条路径都覆盖。
 * 一次性标志：reset 会被多次调用（同进程内多次编译），只报**最后一次**的累计。
 * ★armed 时**无条件**印（hits=0 也印）：②的门禁要读 `hits=0` 当判据，
 * 不印就等于判据缺失 —— §297「静默通过比报错更糟」。 */
static int _bs_hg_reported = 0;
static void _bs_hg_summary(void) {
    if (_bs_hg_reported) return;
    _bs_hg_reported = 1;
    if (getenv("BS_HEAPGUARD_PROBE") != NULL)
        fprintf(stderr, "[HEAPGUARD] hits=%llu  (越界写/跨层 free 命中总数)\n", _bs_hg_hits);
}
static inline void hub_arena_init(void) {
    _bscc_arena_mode = 1; atexit(_hub_arena_atexit);
    /* ★PROBE 默认静默：无条件 fprintf 会让 bshost 的每条 stderr 多 51 字节，
     * diag_bytesync（两侧诊断逐字节相同）10/10 全红 —— 探针不能改编译器合同。
     * 需要观察时显式开 BS_HEAPGUARD_PROBE=1（§385）。 */
    if (getenv("BS_HEAPGUARD_PROBE") != NULL)
        fprintf(stderr, "[HEAPGUARD] armed (arena+heap canary, §322 probe)\n");
}
/* JIT 变体：只开 arena 模式, 不注册 atexit —— 宿主 tcc_delete 后
 * 处理器地址即悬垂; JIT 镜像改由 bs_jit_entry 显式 hub_arena_reset() 收尾 */
static inline void hub_arena_init_nx(void) { _bscc_arena_mode = 1; }
static inline int  hub_arena_is_on(void) { return _bscc_arena_mode; }
static inline void hub_arena_reset(void) {
    if (_bscc_arena_head) _bs_ag_scan("reset");      /* ★PROBE: 段链还活着时终检，双重 reset 不误报 */
    char *s = _bscc_arena_head;
    while (s) { char *n = *(char **)s; free(s); s = n; }
    _bscc_arena_head = NULL; _bscc_arena_cur = NULL; _bscc_arena_end = NULL;
    _bs_ag_regn = 0;                                 /* ★PROBE: 旧段已释放，登记表作废 */
    _bs_hg_summary();                                /* ★D-11 ①：收尾报命中总数 */
}
/* Tier-2 真堆（跨 reset 存活对象）
 * ★PROBE（§322）：16B 头（size+magic）+ 8B 尾 0xC5。载荷指针仍 16 对齐
 * （raw 16 对齐 + 头 16B），调用方指针算术与 SIMD 对齐不受影响；跨层 free
 * （arena 指针进 hub_heap_free）与双重 free 由头 magic 拦下，越界写由尾哨兵拦下。 */
static inline char *hub_heap_alloc(unsigned long long size) {
    unsigned long long n = size ? size : 1;
#ifndef _WIN32
    if (_bs_hg_guard_on()) {
        unsigned long long rn = (n + 15u) & ~(unsigned long long)15u;
        unsigned long long need = rn + 32u;
        unsigned long long pages = (need + 4095u) / 4096u;
        unsigned long long total = (pages + 1u) * 4096u;
        char *base = (char*)mmap(NULL, (size_t)total, PROT_READ | PROT_WRITE,
                                MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
        if (base == MAP_FAILED) return NULL;
        char *guard = base + pages * 4096u;
        if (mprotect(guard, 4096u, PROT_NONE) != 0) {
            munmap(base, (size_t)total);
            return NULL;
        }
        char *p = guard - rn;
        char *h = p - 32;
        *(unsigned long long *)(h + 0) = (unsigned long long)(size_t)base;
        *(unsigned long long *)(h + 8) = total;
        *(unsigned long long *)(h + 16) = n;
        *(unsigned long long *)(h + 24) = BS_HG_GUARD_MAGIC;
        memset(p + n, 0xC5, (size_t)(rn - n));
        _bs_hg_seq++;
        return p;
    }
#endif
    char *raw = (char*)malloc((size_t)(n + 16 + 8));
    if (!raw) return NULL;
    char *p = raw + 16;
    *(unsigned long long *)(raw + 0) = n;
    *(unsigned long long *)(raw + 8) = BS_HG_MAGIC;
    memset(p + n, 0xC5, 8);
    _bs_hg_seq++;
    return p;
}
static inline char *hub_heap_dup(char *s) {
    if (!s) return NULL;
    unsigned long long n = strlen(s);
    char *raw = (char*)malloc((size_t)(n + 1 + 16 + 8));
    if (!raw) return NULL;
    char *p = raw + 16;
    *(unsigned long long *)(raw + 0) = n + 1;
    *(unsigned long long *)(raw + 8) = BS_HG_MAGIC;
    memcpy(p, s, (size_t)(n + 1));
    memset(p + n + 1, 0xC5, 8);
    _bs_hg_seq++;
    return p;
}
static inline void hub_heap_free(char *ptr) {
    char *raw;
    unsigned long long m, n;
    int i;
    if (!ptr) return;
    raw = ptr - 16;
    m = *(unsigned long long *)(raw + 8);
    n = *(unsigned long long *)(raw + 0);
    /* 坏头就**到此为止**：旧版报完仍按任意 n 读尾哨兵、并把 ptr-16 当 malloc
     * 基址交给 free() —— 对 arena 指针或已释放块这是实打实的堆破坏。
     * 探针默认静默，所以这里不能指望报告本身拦住任何事；提前 return 才是护栏。 */
    if (m == BS_HG_FREED) { _bs_hg_report("double-free", ptr, n, -1, 0); return; }
#ifndef _WIN32
    if (m == BS_HG_GUARD_MAGIC) {
        char *h = ptr - 32;
        char *gbase = (char*)(size_t)*(unsigned long long *)(h + 0);
        unsigned long long gtotal = *(unsigned long long *)(h + 8);
        unsigned long long rn = (n + 15u) & ~(unsigned long long)15u;
        for (i = 0; i < (int)(rn - n); i++) {
            unsigned char v = (unsigned char)ptr[n + i];
            if (v != 0xC5) { _bs_hg_report("oob-write(guard)", ptr, n, i, v); break; }
        }
        munmap(gbase, (size_t)gtotal);
        return;
    }
#endif
    if (m != BS_HG_MAGIC) { _bs_hg_report("free-non-heap(cross-tier/header-smashed)", ptr, n, -1, 0); return; }
    for (i = 0; i < 8; i++) {
        unsigned char v = (unsigned char)ptr[n + i];
        if (v != 0xC5) _bs_hg_report("oob-write", ptr, n, i, v);
    }
    *(unsigned long long *)(raw + 8) = BS_HG_FREED;
    free(raw);
}

static int _bscc_alloc_count = 0;
static inline Ptr hub_alloc(unsigned long long size) {
    if (size == 0) return NULL;
    _bscc_alloc_count++;
    if (_bscc_alloc_count % 10000000 == 0) {
        fprintf(stderr, "[ALLOC] count=%d last_size=%llu\n", _bscc_alloc_count, size);
    }
    if (size > 1073741824ULL) {
        fprintf(stderr, "Fatal: suspicious alloc #%d size=%llu bytes\n", _bscc_alloc_count, size);
        abort();
    }
    Ptr p = (Ptr)_bsa_alloc((unsigned long long)size);
    if (!p) {
        fprintf(stderr, "Fatal: out of memory (alloc %llu bytes)\n", size);
        abort();
    }
    return p;
}

static inline Ptr hub_realloc(Ptr ptr, unsigned long long size) {
    Ptr p = (Ptr)_bsa_realloc(ptr, (unsigned long long)size);
    if (!p && size > 0) {
        fprintf(stderr, "Fatal: out of memory (realloc %llu bytes)\n", size);
        abort();
    }
    return p;
}

static inline Ptr hub_calloc(unsigned long long count, unsigned long long size) {
    if (count == 0 || size == 0) return NULL;
    Ptr p = (Ptr)_bsa_calloc((unsigned long long)count, (unsigned long long)size);
    if (!p) {
        fprintf(stderr, "Fatal: out of memory (calloc %llu x %llu)\n", count, size);
        abort();
    }
    return p;
}


static inline void hub_free(Ptr ptr) {
    _bsa_free(ptr);
}

static inline void hub_memcpy(char * dst, char * src, unsigned long long n) {
    if (dst && src && n > 0) memcpy(dst, src, n);
}

static inline void hub_memset(Ptr ptr, int val, unsigned long long n) {
    if (ptr && n > 0) memset(ptr, val, n);
}

static inline void hub_memmove(Ptr dst, Ptr src, unsigned long long n) {
    if (dst && src && n > 0) memmove(dst, src, n);
}

static inline int hub_memcmp(Ptr a, Ptr b, unsigned long long n) {
    if (n == 0) return 0;
    if (!a && !b) return 0;
    if (!a) return -1;
    if (!b) return 1;
    return memcmp(a, b, n);
}
/* ================================================================
 * 数学函数 (基础 — 无需 import 即可使用)
 * ================================================================ */

extern double sin(double x);
extern double cos(double x);
extern double tan(double x);
extern double asin(double x);
extern double acos(double x);
extern double atan(double x);
extern double atan2(double y, double x);
extern double tanh(double x);
extern double pow(double base, double exp);
extern double sqrt(double x);
extern double cbrt(double x);
extern double exp(double x);
extern double exp2(double x);
extern double log(double x);
extern double log2(double x);
extern double log10(double x);
extern double fabs(double x);
extern double ceil(double x);
extern double floor(double x);
extern double round(double x);
extern double trunc(double x);
extern double fmod(double a, double b);
extern double fmin(double a, double b);
extern double fmax(double a, double b);

/* x-前缀数学包装（供 BS 标准库 stats.bs 等调用；libm 已链接） */
static F64 hub_sqrt(F64 x) { return sqrt(x); }
static F64 hub_exp(F64 x)  { return exp(x); }
static F64 hub_log(F64 x)  { return log(x); }
static F64 hub_cos(F64 x)  { return cos(x); }
static F64 hub_sin(F64 x)  { return sin(x); }

/* ================================================================
 * 随机数 (基础 — 无需 import 即可使用)
 * ================================================================ */

extern void srand(unsigned int seed);
extern int rand(void);

/* ================================================================
 * 时间/时钟
 * ================================================================ */

/* 返回 Unix 时间戳 (秒) */
static inline I64 hub_time_now(void) {
    return (I64)time(NULL);
}
/* 轮询 stdin: 等待至多 timeout_ms 毫秒, 有数据可读返回 1, 超时返回 0, 出错返回 -1 */
static inline I32 hub_stdin_poll(int timeout_ms) {
    struct pollfd pfd;
    pfd.fd = 0;
    pfd.events = POLLIN;
#ifdef _WIN32
    int r = bscc_w_poll(&pfd, 1, timeout_ms);
#else
    int r = poll(&pfd, 1, timeout_ms);
#endif
    if (r <= 0) return r;
    if (pfd.revents & POLLIN) return 1;
    return 0;
}
static inline int hub_strcmp(Ptr a, Ptr b) {
    if (a == b) return 0;
    if (!a) return -1;
    if (!b) return 1;
    return strcmp((const char*)a, (const char*)b);
}
static inline Bool hub_str_eq(Ptr a, Ptr b) {
    return hub_strcmp(a, b) == 0;
}
static inline I32 hub_strlen(Ptr s) {
    if (!s) return 0;
    return (I32)strlen((const char*)s);
}


/* 字符串查找 — 返回指针或 null */




/* 字符分类 — ctype 封装 */

/* 复制字符串 (堆分配) */
static inline string hub_strdup(Ptr s) {
    if (!s) return hub_from_cstr("");
    return hub_from_cstr((char*)s);
}

/* 子串检查 — 是否包含前缀/后缀 */


/* 修剪空白 (原地修改) — 返回新字符串堆分配 */

static inline Ptr hub_ptr_read_ptr(Ptr p) { return *(Ptr*)p; }
static inline void hub_ptr_write_ptr(Ptr p, Ptr v) { *(Ptr*)p = v; }
static inline Bool hub_ptr_read_bool(Ptr p) { return *(Bool*)p; }
static inline void hub_ptr_write_bool(Ptr p, Bool v) { *(Bool*)p = v; }
static inline I32 hub_ptr_read_i32(Ptr p) { return *(I32*)p; }
static inline void hub_ptr_write_i32(Ptr p, I32 v) { *(I32*)p = v; }

/* 返回毫秒级时间戳 */
/* ★Windows 上没有 clock_gettime/CLOCK_REALTIME（那是 POSIX；
 * Windows 的 CRT 直到 VS2015 才有 timespec_get，MinGW/TCC 下并不总是有）。
 * 直接用 GetSystemTimeAsFileTime：FILETIME 是「自 1601-01-01 起的 100ns 数」，
 * 除以 10000 得毫秒，再减去两纪元之间的固定偏移才是 Unix 毫秒。
 * 这是 Windows 上取墙钟时间的标准做法，精度与 clock_gettime 同量级。 */
#ifdef _WIN32
#define BSCC_FILETIME_TO_UNIX_MS(ft) \
    (((I64)((((ULONGLONG)(ft).dwHighDateTime) << 32) | (ft).dwLowDateTime) / 10000LL) - 11644473600000LL)
#endif

static inline I64 hub_time_millis(void) {
#ifdef _WIN32
    FILETIME ft;
    GetSystemTimeAsFileTime(&ft);
    return BSCC_FILETIME_TO_UNIX_MS(ft);
#else
    struct timespec ts;
    clock_gettime(CLOCK_REALTIME, &ts);
    return (I64)ts.tv_sec * 1000 + (I64)ts.tv_nsec / 1000000;
#endif
}

/* 返回微秒级时间戳 */
static inline I64 hub_time_micros(void) {
#ifdef _WIN32
    FILETIME ft;
    GetSystemTimeAsFileTime(&ft);
    /* 100ns → µs 是 /10；先算成 100ns 再减偏移，避免毫秒精度不够 */
    return (I64)((((ULONGLONG)ft.dwHighDateTime) << 32) | ft.dwLowDateTime) / 10LL - 11644473600000000LL;
#else
    struct timespec ts;
    clock_gettime(CLOCK_REALTIME, &ts);
    return (I64)ts.tv_sec * 1000000 + (I64)ts.tv_nsec / 1000;
#endif
}

/* 单调时钟（毫秒/微秒）—— **只用于算间隔**。
 * 上面两个是墙上时间：NTP 校时或手动改表会让它跳（甚至倒退），
 * 拿它做「两次调用相隔多久」的判断，一次校时就能把 40ms 窗口
 * 变成几小时或负数。CLOCK_MONOTONIC 不受改表影响。
 * Windows：QueryPerformanceCounter（§merge 后 agent_ui_stream 实锤，
 * POSIX 分支的 CLOCK_MONOTONIC 在 TCC 的 winapi 头集合里不存在）。 */
static inline I64 hub_time_mono_ms(void) {
#ifdef _WIN32
    static LARGE_INTEGER bscc_qpf = {0, 0};
    LARGE_INTEGER now;
    if (!bscc_qpf.QuadPart) QueryPerformanceFrequency(&bscc_qpf);
    QueryPerformanceCounter(&now);
    return (I64)(now.QuadPart * 1000 / bscc_qpf.QuadPart);
#else
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (I64)ts.tv_sec * 1000 + (I64)ts.tv_nsec / 1000000;
#endif
}

static inline I64 hub_time_mono_micros(void) {
#ifdef _WIN32
    static LARGE_INTEGER bscc_qpf2 = {0, 0};
    LARGE_INTEGER now;
    if (!bscc_qpf2.QuadPart) QueryPerformanceFrequency(&bscc_qpf2);
    QueryPerformanceCounter(&now);
    return (I64)(now.QuadPart * 1000000 / bscc_qpf2.QuadPart);
#else
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (I64)ts.tv_sec * 1000000 + (I64)ts.tv_nsec / 1000;
#endif
}

/* 休眠指定毫秒数 */
static inline void hub_sleep_ms(U32 ms) {
#ifdef _WIN32
    Sleep(ms);
#else
    struct timespec ts;
    ts.tv_sec = ms / 1000;
    ts.tv_nsec = (ms % 1000) * 1000000L;
    nanosleep(&ts, NULL);
#endif
}

static inline void hub_sleep_us(U32 us) {
#ifdef _WIN32
    Sleep(us / 1000);
#else
    struct timespec ts;
    ts.tv_sec = us / 1000000;
    ts.tv_nsec = (us % 1000000) * 1000L;
    nanosleep(&ts, NULL);
#endif
}

/* ================================================================
 * 类型转换
 * ================================================================ */

static inline I32 hub_int(string s) {
    if (!s) return 0;
    return (I32)atoi(s);
}

static inline I64 hub_int64(string s) {
    if (!s) return 0;
    return (I64)strtoll(s, NULL, 0);
}

static inline F64 hub_float(string s) {
    if (!s) return 0.0;
    return (F64)atof(s);
}


string hub_string(I32 val);

string hub_string64(I64 val);

static inline string hub_stringf(F64 val) {
    /* ★最短往返表示（AUDIT-2026-11-21 P1-1）：%g 只有 6 位有效数字，
     * 3.141592653589793 会被静默改成 3.14159，数值程序产出「正确的假象」。
     * 从 1 位到 17 位逐档打印，strtod 回读与原值 bit-equal 的第一档就是
     * 最短、且无损的十进制写法（17 位覆盖所有 IEEE-754 double）。 */
    char *buf = (char*)_bsa_alloc(64);
    if (!buf) return buf;
    int p;
    for (p = 1; p <= 17; p++) {
        char fmt[8];
        snprintf(fmt, sizeof(fmt), "%%.%dg", p);
        snprintf(buf, 64, fmt, val);
        if (strtod(buf, NULL) == val) return buf;
    }
    snprintf(buf, 64, "%.17g", val);
    return buf;
}


string hub_string_bool(Bool val);

string hub_string_u32(U32 val);

string hub_string_u64(U64 val);

U32 hub_u32(string s);

U64 hub_u64(string s);

static inline I32 hub_bytes(string s) {
    if (!s) return 0;
    return (I32)strlen(s);
}

static inline Bool hub_bool(I32 val) {
    return val != 0;
}

/* ================================================================
 * 格式化 (sprintf 包装)
 * ================================================================ */

static inline string hub_format(char *fmt, ...) {
    if (!fmt) return hub_from_cstr("");
    va_list args;
    va_start(args, fmt);
    int len = vsnprintf(NULL, 0, fmt, args);
    va_end(args);
    if (len < 0) return hub_from_cstr("");
    char *buf = (char*)_bsa_alloc((unsigned long long)len + 1);
    if (!buf) return hub_from_cstr("");
    va_start(args, fmt);
    vsnprintf(buf, (unsigned long long)len + 1, fmt, args);
    va_end(args);
    return buf;
}

/* ================================================================
 * 格式化解析 (sscanf 封装)
 * ================================================================ */

/* 从字符串解析整数 — 返回解析的字符数，0 表示失败 */
/* 填充的整数格式化 */

/* 断言：编译期用 static_assert 关键字，运行期不可恢复终止用 trap() 关键字；
 * 旧 hub_assert / hub_assert_msg 封装无调用点，已删（runtime 瘦身 PR2）。 */

/* ================================================================
 * 系统操作
 * ================================================================ */

static inline void hub_exit(I32 code) {
    exit(code);
}

/* ★hub_getenv 契约：**未设置的变量返回空串（非 NULL）**，调用方判「有没有」
 *   必须查 hub_strlen(...) > 0，不能只判指针 != 0（2026-12-20：bsclient 手风琴默认展开、
 *   bsagent 空 Authorization 头、gui_demo 计时恒开三处都是这条口径踩坑）。 */
static inline string hub_getenv(char *name) {
    if (!name) return hub_from_cstr("");
    char *val = getenv(name);
    if (!val) return hub_from_cstr("");
    /* Return a private malloc'd copy. The caller (and SAL's automatic
     * free at end of scope) must be able to free this value, but getenv()
     * returns a pointer owned by libc's environ — freeing it corrupts the
     * environment. Copying makes the result safe to free. */
    unsigned long long len = strlen(val);
    string result = (string)_bsa_alloc(len + 1);
    if (result) memcpy(result, val, len + 1);
    return result;
}

/* Set an environment variable. overwrite=0 keeps any existing value
 * (so an explicit shell export wins over a .env file). */
static inline I32 hub_setenv(char *name, char *val) {
    if (!name || !val) return -1;
#ifdef _WIN32
    /* Windows 没有 setenv（那是 POSIX），对应物是 _putenv_s（stdlib.h）。
       语义差异：POSIX 的 overwrite=0 表示「已存在就别动」，_putenv_s 总是覆盖。
       调用点（.env 加载）本来就在 getenv 为空时才进来，实测等价；
       若将来真有「不覆盖」需求，要显式补 getenv 判断而不是假设它存在。 */
    return (I32)_putenv_s(name, val);
#else
    return (I32)setenv(name, val, 0);
#endif
}

static inline I32 hub_system(char *cmd) {
    if (!cmd) return -1;
    return (I32)system(cmd);
}

/* popen 封装：Windows 用 _popen/_pclose，Unix 用 popen/pclose。
   返回 FILE*（作为 Ptr），失败返回 0。mode 为 "r"/"w"。 */
static inline Ptr hub_popen(char *cmd, char *mode) {
    if (!cmd || !mode) return 0;
#ifdef _WIN32
    return (Ptr)_popen(cmd, mode);
#else
    return (Ptr)popen(cmd, mode);
#endif
}

static inline I32 hub_pclose(Ptr f) {
    if (!f) return -1;
#ifdef _WIN32
    return (I32)_pclose((FILE*)f);
#else
    return (I32)pclose((FILE*)f);
#endif
}

/* 从 FILE* 读全部内容到新分配的堆缓冲区（含 NUL 终止），返回字节数（不含 NUL） */
static inline I32 hub_read_all(Ptr f, Ptr *out) {
    if (!f || !out) return -1;
    size_t cap = 4096, len = 0;
    char *buf = (char*)malloc(cap);
    if (!buf) return -1;
    for (;;) {
        if (len + 1 >= cap) {
            size_t ncap = cap * 2;
            char *nb = (char*)realloc(buf, ncap);
            if (!nb) { free(buf); return -1; }
            buf = nb; cap = ncap;
        }
        size_t got = fread(buf + len, 1, cap - len - 1, (FILE*)f);
        len += got;
        if (got == 0) break;
    }
    buf[len] = 0;
    *out = (Ptr)buf;
    return (I32)len;
}

static inline I32 hub_getpid(void) {
#ifdef _WIN32
    return (I32)GetCurrentProcessId();
#else
    return (I32)getpid();

#endif
}

/* 平台检测：返回静态串 "windows" / "unix"，供 BS 层选择兼容代码路径 */
static inline Ptr hub_platform(void) {
#ifdef _WIN32
    return (Ptr)"windows";
#else
    return (Ptr)"unix";
#endif
}

/* 平台判定：C 侧唯一出处。BS 侧不比较 "windows" 字符串（D-68 同一口径）。
 * 只回答「是不是 Windows」，不暴露平台名；其他平台差异仍由各 API 的 #ifdef 收口。 */
static inline Bool hub_is_windows(void) {
#ifdef _WIN32
    return true;
#else
    return false;
#endif
}

/* ================================================================
 * 字节操作 / 位操作
 * ================================================================ */

U16 hub_bswap16(U16 v);
static inline U8 hub_ptr_read_u8(Ptr p) { return *(U8*)p; }
static inline void hub_ptr_write_u8(Ptr p, U8 v) { *(U8*)p = v; }
static inline U16 hub_ptr_read_u16(Ptr p) { return *(U16*)p; }
static inline void hub_ptr_write_u16(Ptr p, U16 v) { *(U16*)p = v; }
static inline U32 hub_ptr_read_u32(Ptr p) { return *(U32*)p; }
static inline void hub_ptr_write_u32(Ptr p, U32 v) { *(U32*)p = v; }
static inline U64 hub_ptr_read_u64(Ptr p) { return *(U64*)p; }
static inline void hub_ptr_write_u64(Ptr p, U64 v) { *(U64*)p = v; }
static inline I8 hub_ptr_read_i8(Ptr p) { return *(I8*)p; }
static inline void hub_ptr_write_i8(Ptr p, I8 v) { *(I8*)p = v; }
static inline I16 hub_ptr_read_i16(Ptr p) { return *(I16*)p; }
static inline void hub_ptr_write_i16(Ptr p, I16 v) { *(I16*)p = v; }
static inline I64 hub_ptr_read_i64(Ptr p) { return *(I64*)p; }
static inline void hub_ptr_write_i64(Ptr p, I64 v) { *(I64*)p = v; }
static inline F32 hub_ptr_read_f32(Ptr p) { return *(F32*)p; }
static inline void hub_ptr_write_f32(Ptr p, F32 v) { *(F32*)p = v; }
static inline F64 hub_ptr_read_f64(Ptr p) { return *(F64*)p; }
U32 hub_bswap32(U32 v);


static inline U16 hub_htons(U16 v) { return htons(v); }



static inline void hub_set_byte(Ptr p, U64 offset, U8 val) {
    if (p) ((U8*)p)[offset] = val;
}
/* ================================================================
 * 指针算术（Ptr 不参与运算，通过库函数实现）
 * ================================================================ */

static inline Ptr hub_ptr_add(Ptr p, I32 offset) {
    return (Ptr)((char*)p + offset);
}

static inline Ptr hub_ptr_sub(Ptr p, I32 offset) {
    return (Ptr)((char*)p - offset);
}

static inline I64 hub_ptr_diff(Ptr a, Ptr b) {
    return (I64)((unsigned char*)a - (unsigned char*)b);
}


/* ================================================================
 * 文件 I/O
 * ================================================================ */

/* 文件句柄类型 — 使用 Ptr 避免与 BS 生成的 char* 类型不兼容 */
typedef Ptr FileHandle;

/* fopen/fclose/fwrite/fread/fprintf/fflush/fseek — 这些函数由 core.bs 通过 extern "C" 直通到 C 标准库，不在这里实现。
 * 避免与内部使用 FILE* 的代码产生类型不匹配。 */

/* ================================================================
 * 路径平台映射 — POSIX "/tmp" → Windows %TEMP%（§merge 后 Windows 全量回归）
 * 背景：套件与 BS 程序按 POSIX 惯例把临时文件写在 "/tmp/..."；Windows 上
 * 它按「当前盘根」解析成 E:\tmp 等 —— 那正是安全软件按字面前缀拦截的
 * 路径（§320 实锤：E:\tmp / C:\tmp / %TEMP% 同面，仓库内路径放行）。
 * Windows 对 /tmp 的语义等价物是用户 TEMP；run.ps1 -TempRedirect 把 TEMP
 * 指到仓库 .temp\ 时，/tmp 落盘随之进放行面。
 * 映射只发生在 C 侧 FS 包装器（本文件）与 compiler.c 的源文件读入两处；
 * BS 层看到的字符串（含金标里的路径字面量）保持原样。子进程侧的命令
 * 正文由 hub_process.bs 的 proc_win_cmd 做同一口径翻译，两边落同一目录。
 * 双槽轮转：rename(a,b)、stat+fopen 连用各占一槽，互不踩。
 * ================================================================ */
#ifndef _WIN32
static inline const char *bscc_w_path(const char *p) { return p; }
static inline FILE *bscc_w_fopen(const char *path, const char *mode) {
    return fopen(path, mode ? mode : "r");
}
#else
/* /tmp → %TEMP%（Windows）窄路径映射；bscc_w_path 保留供 bscc_w_wpath 与
 * 未升级成宽字符 API 的窄路径包装器共用。 */
static inline const char *bscc_w_path(const char *p) {
    static char bufs[2][1024];
    static int rot = 0;
    if (!p) return p;
    size_t n = strlen(p);
    if (n >= 4 && p[0] == '/' && p[1] == 't' && p[2] == 'm' && p[3] == 'p'
        && (n == 4 || p[4] == '/' || p[4] == '\\')) {
        const char *tmp = getenv("TEMP");
        if (!tmp || !tmp[0]) tmp = getenv("TMP");
        if (!tmp || !tmp[0]) return p;
        int m = snprintf(bufs[rot], sizeof(bufs[0]), "%s\\%s", tmp, (n == 4) ? "" : p + 5);
        if (m > 0 && (size_t)m < sizeof(bufs[0])) { const char *r = bufs[rot]; rot = (rot + 1) % 2; return r; }
    }
    return p;
}
/* ★UTF-8 路径 → UTF-16（2026-12-20 Windows 实测）：Windows 的窄字符文件 API（fopen/_stat/
 *   _mkdir…）按**活动代码页（中文 Windows 为 CP936）**解释路径字节，而 BS 源码里的文件名
 *   是 UTF-8 ⇒ 任何含中文的路径（如 PDF 夹具 `APP-UI-设计风格手册-46款-晴能.pdf`）在
 *   Windows 上 fopen 直接失败（doc_formats_pdf_manual 12 格全 0）。`_wfopen` 等宽字符
 *   API 收 UTF-16，先用 MultiByteToWideChar(CP_UTF8) 转再调；tcc 的 winapi 头没有声明它，
 *   这里自备原型（与库里 GetProcAddress 取 wincrypt 同一条理由），kernel32.def 已导出。
 *   4 槽轮转：rename(a,b) / stat+fopen 连用互不踩。转换失败回 NULL，调用方退回窄路径。 */
extern int __stdcall MultiByteToWideChar(unsigned int CodePage, unsigned long dwFlags,
                                         const char *lpMultiByteStr, int cbMultiByte,
                                         wchar_t *lpWideCharStr, int cchWideChar);
static inline const wchar_t *bscc_w_wpath(const char *p) {
    static wchar_t wbufs[4][1024];
    static int wrot = 0;
    if (!p) return NULL;
    const char *q = bscc_w_path(p);
    int m = MultiByteToWideChar(65001u /*CP_UTF8*/, 0u, q, -1, wbufs[wrot], 1024);
    if (m <= 0) return NULL;
    const wchar_t *r = wbufs[wrot];
    wrot = (wrot + 1) & 3;
    return r;
}
static inline void bscc_w_lit(const char *s, wchar_t *buf, int cap) {
    int i = 0;
    if (!s) { buf[0] = 0; return; }
    while (s[i] && i < cap - 1) { buf[i] = (wchar_t)(unsigned char)s[i]; i++; }
    buf[i] = 0;
}
static inline FILE *bscc_w_fopen(const char *path, const char *mode) {
    const wchar_t *wp = bscc_w_wpath(path);
    if (wp) {
        wchar_t wm[16];
        bscc_w_lit(mode ? mode : "r", wm, 16);
        /* msvcrt.dll 的 _wfopen 不支持 C11 'x'（独占新建）修饰符，会直接返回 NULL；
         * 文件锁（subagent_lock_acquire 的 "wx"）因此永远拿不到锁。改走 Win32
         * CreateFileW(CREATE_NEW) 原子抢占，再包成 CRT FILE*；传给 _wfdopen 的
         * 模式串去掉 'x'（文件已建好，fdopen 只需普通写模式）。 */
        int has_x = 0;
        for (int i = 0; wm[i]; i++) if (wm[i] == L'x') has_x = 1;
        if (has_x) {
            HANDLE h = CreateFileW(wp, 0x40000000u /*GENERIC_WRITE*/, 0x1u /*FILE_SHARE_READ*/,
                                   NULL, 1u /*CREATE_NEW*/, 0x80u /*FILE_ATTRIBUTE_NORMAL*/, NULL);
            if (h == (HANDLE)(long long)-1 || h == NULL) return NULL;
            wchar_t fdmode[16];
            int j = 0;
            for (int i = 0; wm[i] && j < 15; i++) if (wm[i] != L'x') fdmode[j++] = wm[i];
            fdmode[j] = 0;
            int fd = _open_osfhandle((intptr_t)h, _O_WRONLY | _O_BINARY);
            if (fd < 0) { CloseHandle(h); return NULL; }
            FILE *fp = _wfdopen(fd, fdmode);
            if (!fp) { _close(fd); return NULL; }
            return fp;
        }
        return _wfopen(wp, wm);
    }
    return fopen(bscc_w_path(path), mode ? mode : "r");
}
#endif

/* 打开文件 */
static inline FileHandle hub_fopen(char *path, char *mode) {
    if (!path) return NULL;
    return (Ptr)bscc_w_fopen(path, mode ? mode : "r");
}

/* 关闭文件 */
static inline void hub_fclose(FileHandle f) {
    if (f) fclose((FILE*)f);
}

/* 读取一行 (调用者负责释放) */
static inline string hub_readline(FileHandle f) {
    if (!f) return NULL;
    char buf[4096];
    if (!fgets(buf, sizeof(buf), (FILE*)f)) return NULL;
    unsigned long long len = strlen(buf);
    while (len > 0 && (buf[len-1] == '\n' || buf[len-1] == '\r')) buf[--len] = '\0';
    string result = (string)_bsa_alloc(len + 1);
    if (result)  memcpy(result, buf, len + 1);
    return result;
}

/* 读取整个文件 (调用者负责释放)
 * 目录/设备/FIFO 一律视为读取失败：Linux 上 fopen 目录可以成功, 而 ftell
 * 会返回 LONG_MAX, 直接按该长度分配即触发 arena OOM abort —— 长驻宿主
 * (bshost/bslsp) 绝不允许被一个坏输入打死。上限同时挡住一切异常尺寸。 */
#define HUB_READFILE_MAX (64u * 1024u * 1024u)
static inline string hub_readfile(char *path) {
    if (!path) return NULL;
#ifdef _WIN32
    /* Windows 走宽字符 fopen；目录在 Windows 上 fopen 本身就会失败，无需先 stat
       （stat 走窄路径在中文文件名上同样打不开）。 */
    FILE *f = bscc_w_fopen(path, "rb");
    if (!f) return NULL;
#else
    struct stat _hrst;
    if (stat(bscc_w_path(path), &_hrst) != 0) return NULL;
    if (!S_ISREG(_hrst.st_mode)) return NULL;
    if ((unsigned long long)_hrst.st_size > (unsigned long long)HUB_READFILE_MAX) return NULL;
    FILE *f = fopen(bscc_w_path(path), "rb");
    if (!f) return NULL;
#endif
    fseek(f, 0, SEEK_END);
    long sz = ftell(f);
    fseek(f, 0, SEEK_SET);
    if (sz < 0 || (unsigned long long)sz > (unsigned long long)HUB_READFILE_MAX) { fclose(f); return NULL; }
    string buf = (string)_bsa_alloc((unsigned long long)sz + 1);
    if (!buf) { fclose(f); return NULL; }
    unsigned long long rd = fread(buf, 1, (unsigned long long)sz, f);
    fclose(f);
    buf[rd] = '\0';
    return buf;
}

/* 写入文件 */
static inline Bool hub_writefile(char *path, const string data) {
    if (!path || !data) return false;
    FILE *f = bscc_w_fopen(path, "wb");
    if (!f) return false;
    unsigned long long len = strlen(data);
    unsigned long long wr = fwrite(data, 1, len, f);
    /* fwrite 只说明进了 stdio 缓冲；ENOSPC 往往在 fclose 的 flush 才暴露。
     * 旧版吞掉 fclose 的返回值，调用方拿到 true 却并没有落盘。 */
    int flush_bad = (fclose(f) != 0);
    return wr == len && !flush_bad;
}

/* 写入一行到文件 */
static inline void hub_writeline(FileHandle f, const string line) {
    if (!f || !line) return;
    fputs(line, (FILE*)f);
    fputc('\n', (FILE*)f);
}

/* fflush wrapper */
static inline I32 hub_fflush(FileHandle f) {
    if (!f) return -1;
    return (I32)fflush((FILE*)f);
}

/* fwrite wrapper */
static inline U64 hub_fwrite(char *data, U64 size, U64 count, FileHandle f) {
    if (!data || !f) return 0;
    return (U64)fwrite(data, (unsigned long long)size, (unsigned long long)count, (FILE*)f);
}

/* fread wrapper — 参数用 Ptr/FileHandle(char *)，供 BS 直接调用而无需裸 C fread(其第4参为 FILE*) */
static inline U64 hub_fread(Ptr buf, U64 size, U64 count, FileHandle f) {
    if (!buf || !f) return 0;
    return (U64)fread(buf, (unsigned long long)size, (unsigned long long)count, (FILE*)f);
}

/* 文件是否存在 */
static inline Bool hub_file_exists(char *path) {
    if (!path) return false;
#ifdef _WIN32
    const wchar_t *wp = bscc_w_wpath(path);
    if (wp) return _waccess(wp, 0) == 0;
    return _access(bscc_w_path(path), 0) == 0;
#else
    return access(path, F_OK) == 0;

#endif
}

/* 文件大小 */
static inline I64 hub_file_size(char *path) {
    if (!path) return -1;
#ifdef _WIN32
    struct _stat st;
    /* 宽路径：_wstat 在 tcc 的 sys/stat.h 里被宏改写成 _wstat64i32，而 msvcrt.def
       只导出 _wstat ⇒ 链接失败（实测）。改用 _wfopen + 定位末尾求大小，语义等价。 */
    { const wchar_t *wp = bscc_w_wpath(path);
      if (wp) {
          FILE *f = _wfopen(wp, L"rb");
          if (!f) return -1;
          if (fseek(f, 0, SEEK_END) != 0) { fclose(f); return -1; }
          long sz = ftell(f);
          fclose(f);
          return (I64)sz;
      } }
    if (_stat(bscc_w_path(path), &st) != 0) return -1;
#else
    struct stat st;
    if (stat(path, &st) != 0) return -1;

#endif
    return (I64)st.st_size;
}

/* 文件定位 */
static inline I64 hub_ftell(FileHandle f) {
    if (!f) return -1;
    return (I64)ftell((FILE*)f);
}

/* 删除文件 */
static inline I32 hub_file_remove(char *path) {
    if (!path) return -1;
#ifdef _WIN32
    { const wchar_t *wp = bscc_w_wpath(path); if (wp) return (I32)_wremove(wp); }
#endif
    return (I32)remove(bscc_w_path(path));
}

/* 文件权限与目录操作 */
static inline I32 hub_chmod(char *path, U32 mode) {
#ifdef _WIN32
    /* Windows 无 chmod；_chmod 只认 _S_IREAD/_S_IWRITE 两个位，传 Unix 的
       0644/0755 会被截断成「只读/可写」。这里按可写位折算，让 .bs 侧
       「让文件可写」的意图成立（只读文件是 Windows 上最常见的实际需求）。 */
    { const wchar_t *wp = bscc_w_wpath(path);
      if (wp) return (I32)_wchmod(wp, (mode & 0200) ? _S_IWRITE : _S_IREAD); }
    return (I32)_chmod(bscc_w_path(path), (mode & 0200) ? _S_IWRITE : _S_IREAD);
#else
    return (I32)chmod(path, (mode_t)mode);
#endif
}
#ifdef _WIN32
static inline I32 hub_chown(char *path, U32 uid, U32 gid) {
    (void)path; (void)uid; (void)gid; return -1; /* chown not available */
}
#else
static inline I32 hub_chown(char *path, U32 uid, U32 gid) {
    return (I32)chown(path, (uid_t)uid, (gid_t)gid);
}
#endif
static inline I32 hub_mkdir(char *path, U32 mode) {
#ifdef _WIN32
    (void)mode;
    { const wchar_t *wp = bscc_w_wpath(path); if (wp) return (I32)_wmkdir(wp); }
    return (I32)_mkdir(bscc_w_path(path));
#else
    return (I32)mkdir(path, (mode_t)mode);
#endif
}
static inline I32 hub_rmdir(char *path) {
#ifdef _WIN32
    { const wchar_t *wp = bscc_w_wpath(path); if (wp) return (I32)_wrmdir(wp); }
    return (I32)_rmdir(bscc_w_path(path));
#else
    return (I32)rmdir(path);
#endif
}


/* 标准流 */
static inline FileHandle hub_stdin(void)  { return (Ptr)stdin; }
static inline FileHandle hub_stdout(void) { return (Ptr)stdout; }
static inline FileHandle hub_stderr(void) { return (Ptr)stderr; }



/* 从文件流读取一个字符 */
static inline int hub_getc(FileHandle f) {
    return fgetc((FILE*)f);
}

/* ================================================================
 * Base-N 字符串编码
 * ================================================================ */

/* 字节数据转十六进制字符串 (小写) */

/* 十六进制字符串转字节数据 (返回分配缓冲区) */

/* 整数转十六进制字符串 (64 位) */
string hub_string64_hex(I64 val);

/* 整数转二进制字符串 */

/* 前向声明 — 供早期函数引用 */
static inline string hub_from_cstr(char *s);

/* Forward declaration for hub_strdup */
static inline string hub_strdup(Ptr s);

/* ================================================================
 * C 互操作辅助
 * ================================================================ */

/* 从 C 字符串创建 BS 字符串 (复制) */
static inline string hub_from_cstr(char *s) {
    if (!s) s = "";
    unsigned long long len = strlen(s);
    string result = (string)_bsa_alloc(len + 1);
    if (result)  memcpy(result, s, len + 1);
    return result;
}

/* 接管堆 Ptr 为 BS 字符串（零拷贝，SAL 接管所有权） */
static inline string hub_str_adopt(char *buf) {
    return (string)buf;
}

/* Duplicate a C string into a fresh malloc'd buffer the caller owns.
 * Used when a value must outlive the (SAL-managed) source string. */
static inline char *hub_str_dup(char *s) {
    if (!s) return NULL;
    unsigned long long len = strlen(s);
    char *r = (char*)_bsa_alloc(len + 1);
    if (r) memcpy(r, s, len + 1);
    return r;
}

static inline string hub_concat(char *a, char *b) {
    if (!a) a = "";
    if (!b) b = "";
    unsigned long long la = strlen(a), lb = strlen(b);
    string r = (string)_bsa_alloc(la + lb + 1);
    if (r) { memcpy(r, a, la); memcpy(r + la, b, lb + 1); }
    return r;
}

/* ================================================================
 * 标准库函数（附录 C）— 与 bscc_runtime.h 内部实现对应
 * ================================================================ */



static inline string hub_bscc_str_sub(const string s, I32 start, I32 len) {
    if (!s || start < 0) return hub_from_cstr("");
    I32 slen = (I32)strlen((const char*)s);
    if (start >= slen) return hub_from_cstr("");
    if (len < 0) len = 0;
    if (start + len > slen) len = slen - start;
    string r = (string)_bsa_alloc(len + 1);
    if (r) { memcpy(r, s + start, len); r[len] = '\0'; }
    return r;
}

/* 旧 hub_bscc_* 文件 I/O 封装已删（runtime 瘦身 PR2）：
 * BS 侧统一用 hub_fopen/hub_fclose/hub_fread/hub_fwrite，避免重复 ABI。 */


/* 前向声明：hub_sys_close（下方）先调用、本文件的定义在 :2070 附近。
 * GCC 下「先隐式声明、后出现 static inline 定义」是编译错误而不是警告，
 * Windows GCC 后端（--backend gcc/cc）整条链因此编不出来（bug 2026-11-26）。 */
static inline void hub_wsa_ensure(void);

/* 常用系统调用封装 */
static inline I32 hub_sys_open(char *path, int flags, int mode) {
    return (I32)open(path, flags, mode);
}
/* ★先套接字、再文件（§291）：Windows 的 SOCKET 是**内核句柄**，不进 CRT 的 fd 表，
   所以 `close(fd)` 对它只会回 EBADF **而什么都不关** —— 套接字一直开着，对端永远等不到
   EOF，punp/recv 就阻塞到门禁超时（tls_record 的 `tr.w-eof` 那一格实测挂 200s+、输出 0 行）。
   closesocket 对非套接字句柄回 WSAENOTSOCK 且不动它，所以这个「先试套接字」的次序是安全的；
   反过来（先 close）就丢了真正的套接字。unix 一侧 fd 与 socket 同源，无需分派。 */
static inline I32 hub_sys_close(int fd) {
#ifdef _WIN32
    hub_wsa_ensure();
    /* 不用 `SOCKET` 类型、也不直接调 closesocket：内嵌 tcc 没有 winsock.h，
       那个 typedef 根本不存在（同 hub_wsa_ensure 的理由，见 §291）。走运行期取址，
       句柄按 pointer 宽度传（win64 的 SOCKET 是 UINT_PTR，截成 int 会丢高位）。 */
    {
        HMODULE h = GetModuleHandleA("ws2_32.dll");
        if (h) {
            int (WINAPI *pClose)(void *) =
                (int (WINAPI *)(void *))GetProcAddress(h, "closesocket");
            if (pClose && pClose((void *)(size_t)(long long)fd) == 0) return 0;
        }
    }
    return (I32)close(fd);
#else
    return (I32)close(fd);
#endif
}
static inline I32 hub_sys_read(int fd, char *buf, U64 count) {
    return (I32)read(fd, buf, count);
}
static inline I32 hub_sys_write(int fd, char *buf, U64 count) {
    return (I32)write(fd, buf, count);
}
static inline Ptr hub_sys_mmap(char *addr, U64 length, int prot, int flags, int fd, long offset) {
#ifdef _WIN32
    (void)addr; (void)length; (void)prot; (void)flags; (void)fd; (void)offset; return NULL;
#else
    return (Ptr)mmap(addr, length, prot, flags, fd, offset);
#endif
}
static inline I32 hub_sys_munmap(char *addr, U64 length) {
#ifdef _WIN32
    (void)addr; (void)length; return -1;
#else
    return (I32)munmap(addr, length);
#endif
}
static inline I32 hub_sys_ioctl(int fd, unsigned long request, char *arg) {
#ifdef _WIN32
    (void)fd; (void)request; (void)arg; return -1;
#else
    return (I32)ioctl(fd, request, arg);
#endif
}

/* ================================================================
 * 进程管理
 * ================================================================ */

/* fork — 创建子进程 */
static inline I32 hub_fork(void) {
#ifdef _WIN32
    return -1;
#else
    pid_t pid = fork();
    return (I32)pid;
#endif
}

/* ================================================================
 * hub_spawn_io — 带两条管道的长驻子进程（bsclient ↔ bsagent、MCP 等共用）
 * 2026-12-20 Windows 落地：此前 Windows 侧 hub_sys_pipe 恒 -1、hub_fork 恒 -1，
 *   agent_channel 永远「pipe(to_child) 创建失败」，真窗口客户端连不上 agent。
 *   fds_out 是 8 字节：fds[0] = 父写端 fd（子 stdin），fds[1] = 父读端 fd（子 stdout）。
 *   Windows 用 CreatePipe + CreateProcessA（句柄可继承）+ _open_osfhandle 转 CRT fd；
 *   POSIX 用 pipe + fork + dup2 + execvp。返回子进程 pid（>0），失败 -1。
 * ================================================================ */
#ifdef _WIN32
#define HUB_SP_MAX 64
static I32 hub_sp_pid[HUB_SP_MAX];
static HANDLE hub_sp_handle[HUB_SP_MAX];
static HANDLE hub_sp_job[HUB_SP_MAX];
/* 进程槽表自旋锁：异步 task / MCP 可能跨线程 spawn/wait/kill，旧版无锁扫表+
 * 先写 pid 后写 handle 会让另一线程读到半成品槽位；容量 16 也容易在长跑宿主里耗尽。 */
static volatile LONG hub_sp_lock = 0;
static inline void hub_sp_lock_enter(void) {
    while (InterlockedCompareExchange(&hub_sp_lock, 1, 0) != 0) { Sleep(1); }
}
static inline void hub_sp_lock_leave(void) {
    InterlockedExchange(&hub_sp_lock, 0);
}

/* Win64 布局与 JOBOBJECT_BASIC_LIMIT_INFORMATION / EXTENDED 逐字段一致
 * （TCC 自带 windows 头不定义这两个结构体，故用 ABI 前缀类型自声明）。 */
typedef struct hub_job_basic_limits {
    long long PerProcessUserTimeLimit;
    long long PerJobUserTimeLimit;
    unsigned long LimitFlags;
    size_t MinimumWorkingSetSize;
    size_t MaximumWorkingSetSize;
    unsigned long ActiveProcessLimit;
    size_t Affinity;
    unsigned long PriorityClass;
    unsigned long SchedulingClass;
} hub_job_basic_limits;
typedef struct hub_job_ext_limits {
    hub_job_basic_limits BasicLimitInformation;
    unsigned long long IoInfo[6];
    size_t ProcessMemoryLimit;
    size_t JobMemoryLimit;
    size_t PeakProcessMemoryUsed;
    size_t PeakJobMemoryUsed;
} hub_job_ext_limits;

/* 给刚 CreateProcess 出来的进程建 Job Object 并挂入：
 * - kill_on_close != 0 时设置 KILL_ON_JOB_CLOSE（最后句柄关闭即回收整棵遗留进程树）；
 * - memlimit_kb > 0 时设置 JOB_MEMORY 内存上限（落实 Windows 侧 memlimit_kb）。
 * Job 创建/挂载失败返回 NULL（调用方回退单进程 TerminateProcess）。 */
/* kernel32.def 缺这四个 Job 导出符号，经 GetProcAddress 取址（kernel32 内建函数，地址进程内恒定）。 */
typedef HANDLE (WINAPI *hub_fn_create_job)(LPSECURITY_ATTRIBUTES, LPCSTR);
typedef BOOL (WINAPI *hub_fn_set_job)(HANDLE, int, LPVOID, DWORD);
typedef BOOL (WINAPI *hub_fn_assign_job)(HANDLE, HANDLE);
typedef BOOL (WINAPI *hub_fn_term_job)(HANDLE, UINT);
static hub_fn_create_job hub_p_create_job = NULL;
static hub_fn_set_job hub_p_set_job = NULL;
static hub_fn_assign_job hub_p_assign_job = NULL;
static hub_fn_term_job hub_p_term_job = NULL;
static inline void hub_job_api_init(void) {
    if (hub_p_create_job) return;
    HMODULE k = GetModuleHandleA("kernel32.dll");
    if (!k) return;
    hub_p_create_job = (hub_fn_create_job)GetProcAddress(k, "CreateJobObjectA");
    hub_p_set_job = (hub_fn_set_job)GetProcAddress(k, "SetInformationJobObject");
    hub_p_assign_job = (hub_fn_assign_job)GetProcAddress(k, "AssignProcessToJobObject");
    hub_p_term_job = (hub_fn_term_job)GetProcAddress(k, "TerminateJobObject");
}
static inline int hub_job_terminate(HANDLE job, UINT code) {
    hub_job_api_init();
    return (job && hub_p_term_job) ? (hub_p_term_job(job, code) ? 1 : 0) : 0;
}

/* Toolhelp32 进程快照整树击杀：Job Object 只能约束「留在 Job 内」的进程；
 * Windows 10 的 Store 应用别名（WindowsApps\python.exe 等 AppExecLink）经系统
 * 激活代理起的子进程会脱离本 Job（实测 child in_job=0），单靠 TerminateJobObject
 * 杀不到它们。这里按 PPID 快照走一遍后代闭包，对每个后代 OpenProcess+
 * TerminateProcess 兜底；PID 链在别名场景下仍是连通的（cmd → python3.11 → 孙）。
 * kernel32.def 没导出 Toolhelp32 三件套给 TCC 直接链接，仍经 GetProcAddress 取址。
 * 返回成功终止的后代数（不含 root 自身；root 由调用方 TerminateProcess）。 */
typedef struct hub_pe32a {
    DWORD dwSize;
    DWORD cntUsage;
    DWORD th32ProcessID;
    unsigned long long th32DefaultHeapID;
    DWORD th32ModuleID;
    DWORD cntThreads;
    DWORD th32ParentProcessID;
    long pcPriClassBase;
    DWORD dwFlags;
    char szExeFile[260];
} hub_pe32a;
typedef HANDLE (WINAPI *hub_fn_snap32)(DWORD, DWORD);
typedef BOOL (WINAPI *hub_fn_p32first)(HANDLE, hub_pe32a *);
typedef BOOL (WINAPI *hub_fn_p32next)(HANDLE, hub_pe32a *);
static inline int hub_kill_tree_win(DWORD root_pid, UINT code) {
    if (root_pid == 0) return 0;
    HMODULE k = GetModuleHandleA("kernel32.dll");
    if (!k) return 0;
    hub_fn_snap32 psnap = (hub_fn_snap32)GetProcAddress(k, "CreateToolhelp32Snapshot");
    hub_fn_p32first pfirst = (hub_fn_p32first)GetProcAddress(k, "Process32First");
    hub_fn_p32next pnext = (hub_fn_p32next)GetProcAddress(k, "Process32Next");
    if (!psnap || !pfirst || !pnext) return 0;
    HANDLE snap = psnap(0x00000002u /*TH32CS_SNAPPROCESS*/, 0);
    if (snap == INVALID_HANDLE_VALUE) return 0;
    enum { HUB_PT_MAX = 2048 };
    DWORD *pids = (DWORD *)malloc(sizeof(DWORD) * HUB_PT_MAX);
    DWORD *ppids = (DWORD *)malloc(sizeof(DWORD) * HUB_PT_MAX);
    int *mark = (int *)calloc(HUB_PT_MAX, sizeof(int));
    if (!pids || !ppids || !mark) {
        free(pids); free(ppids); free(mark); CloseHandle(snap); return 0;
    }
    int n = 0;
    hub_pe32a pe;
    memset(&pe, 0, sizeof(pe));
    pe.dwSize = (DWORD)sizeof(pe);
    if (pfirst(snap, &pe)) {
        do {
            if (n < HUB_PT_MAX) {
                pids[n] = pe.th32ProcessID;
                ppids[n] = pe.th32ParentProcessID;
                n++;
            }
        } while (pnext(snap, &pe));
    }
    CloseHandle(snap);
    /* 从 root_pid 求后代闭包；root 已退出时快照里没有 root 行，直接按
     * ppid == root_pid 种下第一层子进程，后续按 ppid 链逐层扩展。 */
    int changed = 1;
    while (changed) {
        int i, j;
        changed = 0;
        for (i = 0; i < n; i++) {
            if (mark[i]) continue;
            int reach = (pids[i] == root_pid || ppids[i] == root_pid);
            if (!reach) {
                for (j = 0; j < n; j++) {
                    if (mark[j] && ppids[i] == pids[j]) { reach = 1; break; }
                }
            }
            if (reach) { mark[i] = 1; changed = 1; }
        }
    }
    DWORD self = GetCurrentProcessId();
    int killed = 0;
    {
        int i;
        for (i = 0; i < n; i++) {
            if (!mark[i] || pids[i] == root_pid || pids[i] == self) continue;
            HANDLE h = OpenProcess(0x0001u /*PROCESS_TERMINATE*/, FALSE, pids[i]);
            if (h) {
                if (TerminateProcess(h, code)) killed++;
                CloseHandle(h);
            }
        }
    }
    free(pids); free(ppids); free(mark);
    return killed;
}

static inline HANDLE hub_job_create_for_proc(HANDLE proc_h, I32 memlimit_kb, int kill_on_close) {
    hub_job_api_init();
    if (!hub_p_create_job || !hub_p_set_job || !hub_p_assign_job) return NULL;
    HANDLE job = hub_p_create_job(NULL, NULL);
    if (!job) return NULL;
    hub_job_ext_limits lim;
    memset(&lim, 0, sizeof(lim));
    lim.BasicLimitInformation.LimitFlags = (kill_on_close ? 0x2000u : 0u);
    if (memlimit_kb > 0) {
        lim.BasicLimitInformation.LimitFlags |= 0x0200u; /* JOB_OBJECT_LIMIT_JOB_MEMORY */
        lim.JobMemoryLimit = (size_t)memlimit_kb * 1024u;
    }
    if (!hub_p_set_job(job, 9 /*JobObjectExtendedLimitInformation*/, &lim, (DWORD)sizeof(lim))) {
        memset(&lim, 0, sizeof(lim));
        lim.BasicLimitInformation.LimitFlags = (kill_on_close ? 0x2000u : 0u);
        if (!hub_p_set_job(job, 9, &lim, (DWORD)sizeof(lim))) {
            CloseHandle(job);
            return NULL;
        }
    }
    if (!hub_p_assign_job(job, proc_h)) {
        /* 未挂载任何进程的空 Job，关闭不会杀任何进程。 */
        CloseHandle(job);
        return NULL;
    }
    return job;
}
static inline char *hub_win_append_arg(char *p, const char *s) {
    int needq = (*s == 0);
    const char *q;
    for (q = s; *q; q++) {
        if (*q == ' ' || *q == '\t' || *q == '"' || *q == '\n') { needq = 1; break; }
    }
    if (!needq) { while (*s) *p++ = *s++; return p; }
    *p++ = '"';
    int bs = 0;
    while (*s) {
        if (*s == '\\') { bs++; s++; continue; }
        if (*s == '"') {
            int k; for (k = 0; k < 2 * bs + 1; k++) *p++ = '\\';
            *p++ = '"'; bs = 0; s++; continue;
        }
        { int k; for (k = 0; k < bs; k++) *p++ = '\\'; }
        bs = 0;
        *p++ = *s++;
    }
    { int k; for (k = 0; k < 2 * bs; k++) *p++ = '\\'; }
    *p++ = '"';
    return p;
}
/* 裸命令名 → PATH 中的真实可执行文件绝对路径。
 * Windows 上 CreateProcessA 的 PATH 搜索会命中 %LOCALAPPDATA%\Microsoft\WindowsApps
 * 里 0 字节的 App Execution Alias（python.exe / python3.exe 等）并直接失败；
 * 解析时跳过 0 字节桩，取第一个大小 > 0 的普通文件。带目录分隔符的路径不适用。 */
static inline char *hub_win_resolve_exe(const char *exe) {
    const char *path, *p;
    if (!exe || !exe[0]) return NULL;
    if (strchr(exe, '/') || strchr(exe, '\\') || strchr(exe, ':')) return NULL;
    path = getenv("PATH");
    if (!path) return NULL;
    p = path;
    while (*p) {
        const char *end = strchr(p, ';');
        size_t dlen = end ? (size_t)(end - p) : strlen(p);
        if (dlen > 0) {
            int k;
            for (k = 0; k < 2; k++) {
                char cand[1024];
                struct stat st;
                if (dlen + strlen(exe) + 8 >= sizeof(cand)) continue;
                memcpy(cand, p, dlen);
                cand[dlen] = '\\';
                strcpy(cand + dlen + 1, exe);
                if (k == 1) strcat(cand, ".exe");
                if (stat(cand, &st) == 0 && S_ISREG(st.st_mode) && st.st_size > 0) {
                    char *out = (char *)malloc(strlen(cand) + 1);
                    if (out) strcpy(out, cand);
                    return out;
                }
            }
        }
        if (!end) break;
        p = end + 1;
    }
    return NULL;
}

/* 命令行组装：hub_spawn_io_err 与 hub_spawn_wait_inherit 共用同一套
 * 「exe 规范化 + Windows 引号转义」。Windows 的参数解析对反斜杠/引号极敏感，
 * 两处各写一遍必然漂移，所以收成一处。返回 malloc 的 cmd；*exe_out 收
 * malloc 的规范化 exe（调用方 free）；失败回 NULL（不分配）。 */
static inline char *hub_win_build_cmdline(char *exe, char *const argv[], char **exe_out) {
    *exe_out = NULL;
    if (!exe || !argv || !argv[0]) return NULL;
    /* 模块路径：正斜杠转反斜杠；**带目录分隔符**且无扩展名时补 .exe。
     * 裸名（cmd.exe / gcc 等）走 PATH 解析，跳过 WindowsApps 0 字节 alias 桩。 */
    size_t el = strlen(exe);
    char *exe_w = (char *)malloc(el + 8);
    if (!exe_w) return NULL;
    { size_t i; int dot = 0, sep = 0; for (i = 0; i < el; i++) { char c = exe[i]; exe_w[i] = (c == '/') ? '\\' : c; }
      for (i = el; i > 0; i--) { if (exe_w[i-1] == '\\' || exe_w[i-1] == ':') { sep = 1; break; } if (exe_w[i-1] == '.') { dot = 1; break; } }
      if (sep && !dot) { exe_w[el++] = '.'; exe_w[el++] = 'e'; exe_w[el++] = 'x'; exe_w[el++] = 'e'; }
      exe_w[el] = 0; }
    { char *resolved = hub_win_resolve_exe(exe_w);
      if (resolved) { free(exe_w); exe_w = resolved; } }
    size_t total = strlen(exe_w) * 2 + 16;
    { int i; for (i = 1; argv[i]; i++) total += strlen(argv[i]) * 2 + 8; }
    char *cmd = (char *)malloc(total);
    if (!cmd) { free(exe_w); return NULL; }
    { char *p = hub_win_append_arg(cmd, exe_w);
      int i; for (i = 1; argv[i]; i++) { *p++ = ' '; p = hub_win_append_arg(p, argv[i]); }
      *p = 0; }
    *exe_out = exe_w;
    return cmd;
}
static inline I32 hub_spawn_io_err(char *exe, char *const argv[], Ptr fds_out, char *err_path) {
    if (!exe || !argv || !fds_out || !argv[0]) return -1;
    HANDLE in_r = NULL, in_w = NULL, out_r = NULL, out_w = NULL;
    HANDLE err_h = NULL;
    SECURITY_ATTRIBUTES sa;
    memset(&sa, 0, sizeof(sa));
    sa.nLength = sizeof(sa);
    sa.bInheritHandle = TRUE;
    if (!CreatePipe(&in_r, &in_w, &sa, 0)) return -1;
    if (!CreatePipe(&out_r, &out_w, &sa, 0)) {
        CloseHandle(in_r); CloseHandle(in_w); return -1;
    }
    SetHandleInformation(in_w, 0x1 /*HANDLE_FLAG_INHERIT*/, 0);
    SetHandleInformation(out_r, 0x1, 0);
    if (err_path && err_path[0]) {
        err_h = CreateFileA(err_path, 0x40000000u /*GENERIC_WRITE*/, 0x1u /*FILE_SHARE_READ*/,
                            &sa, 2u /*CREATE_ALWAYS*/, 0x80u /*FILE_ATTRIBUTE_NORMAL*/, NULL);
        if (err_h == INVALID_HANDLE_VALUE) err_h = NULL;
    }
    /* 命令行组装抽成 hub_win_build_cmdline：hub_spawn_io_err 与
       hub_spawn_wait_inherit 共用同一套「exe 规范化 + 引号转义」，避免规则漂移。 */
    char *exe_w = NULL;
    char *cmd = hub_win_build_cmdline(exe, argv, &exe_w);
    if (!cmd) { CloseHandle(in_r); CloseHandle(in_w); CloseHandle(out_r); CloseHandle(out_w); if (err_h) CloseHandle(err_h); return -1; }
    STARTUPINFOA si;
    PROCESS_INFORMATION pi;
    memset(&si, 0, sizeof(si));
    si.cb = sizeof(si);
    memset(&pi, 0, sizeof(pi));
    si.dwFlags = 0x100 /*STARTF_USESTDHANDLES*/;
    si.hStdInput = in_r;
    si.hStdOutput = out_w;
    si.hStdError = err_h ? err_h : GetStdHandle((DWORD)-12 /*STD_ERROR_HANDLE*/);
    if (si.hStdError == NULL || si.hStdError == (HANDLE)(long long)-1) si.hStdError = out_w;
    /* lpApplicationName 传无目录的裸名（如 "python3.exe"）时，Windows 不按预期
     * 搜索 PATH（且 WindowsApps 符号链接 stat 受 ACL 限制，resolve 未必命中）；
     * 裸名改传 NULL，让 CreateProcess 从 cmd 首参按标准 PATH/App Paths 规则解析。
     * 带目录的 exe_w 仍显式传 lpApplicationName 保持精确指向。 */
    int bare_name = (strchr(exe_w, '\\') == NULL && strchr(exe_w, '/') == NULL && strchr(exe_w, ':') == NULL);
    /* CREATE_SUSPENDED(0x4)：先挂 Job 再恢复线程，避免 cmd/解释器在 Assign 前就
     * 拉起子进程导致后代漏出 Job（挂载竞态）。 */
    BOOL ok = CreateProcessA(bare_name ? NULL : exe_w, cmd, NULL, NULL, TRUE, 0x08000000u /*CREATE_NO_WINDOW*/ | 0x00000004u /*CREATE_SUSPENDED*/, NULL, NULL, &si, &pi);
    free(cmd);
    if (!ok) { free(exe_w); CloseHandle(in_r); CloseHandle(in_w); CloseHandle(out_r); CloseHandle(out_w); if (err_h) CloseHandle(err_h); return -1; }
    free(exe_w);
    if (err_h) CloseHandle(err_h);
    CloseHandle(in_r);
    CloseHandle(out_w);
    int fd_in_w = _open_osfhandle((intptr_t)in_w, _O_WRONLY | _O_BINARY);
    int fd_out_r = _open_osfhandle((intptr_t)out_r, _O_RDONLY | _O_BINARY);
    if (fd_in_w < 0 || fd_out_r < 0) {
        if (fd_in_w >= 0) _close(fd_in_w); else CloseHandle(in_w);
        if (fd_out_r >= 0) _close(fd_out_r); else CloseHandle(out_r);
        TerminateProcess(pi.hProcess, 1); CloseHandle(pi.hThread); CloseHandle(pi.hProcess);
        return -1;
    }
    HANDLE job_h = hub_job_create_for_proc(pi.hProcess, 0, 1);
    int slot = -1;
    hub_sp_lock_enter();
    { int i; for (i = 0; i < HUB_SP_MAX; i++) if (hub_sp_handle[i] == NULL) { slot = i; break; } }
    if (slot >= 0) {
        hub_sp_pid[slot] = (I32)pi.dwProcessId;
        hub_sp_handle[slot] = pi.hProcess;
        hub_sp_job[slot] = job_h;
    }
    hub_sp_lock_leave();
    if (slot < 0) {
        _close(fd_in_w); _close(fd_out_r);
        hub_job_terminate(job_h, 1);
        TerminateProcess(pi.hProcess, 1);
        if (job_h) CloseHandle(job_h);
        CloseHandle(pi.hThread);
        CloseHandle(pi.hProcess);
        return -1;
    }
    ResumeThread(pi.hThread);
    CloseHandle(pi.hThread);
    ((I32 *)fds_out)[0] = fd_in_w;
    ((I32 *)fds_out)[1] = fd_out_r;
    return (I32)pi.dwProcessId;
}
static inline I32 hub_spawn_io(char *exe, char *const argv[], Ptr fds_out) {
    return hub_spawn_io_err(exe, argv, fds_out, NULL);
}

/* Windows 没有 exec：CreateProcess + 继承当前 std 句柄 + 等待，模拟 execvp 的
 * 「跑完这个程序再返回」语义。返回子进程退出码；创建失败回 -1。
 * 用途：`bs serve` 在 POSIX 上 exec 掉自己，Windows 上只能起子进程再等。
 * 注意：不建管道、不代理 stdio —— 子进程直接继承父进程的 console/重定向句柄。 */
static inline I32 hub_spawn_wait_inherit(char *exe, char *const argv[]) {
    char *exe_w = NULL;
    char *cmd = hub_win_build_cmdline(exe, argv, &exe_w);
    if (!cmd) return -1;
    STARTUPINFOA si;
    PROCESS_INFORMATION pi;
    memset(&si, 0, sizeof(si));
    si.cb = sizeof(si);
    memset(&pi, 0, sizeof(pi));
    si.dwFlags = 0x100 /*STARTF_USESTDHANDLES*/;
    si.hStdInput = GetStdHandle((DWORD)-10 /*STD_INPUT_HANDLE*/);
    si.hStdOutput = GetStdHandle((DWORD)-11 /*STD_OUTPUT_HANDLE*/);
    si.hStdError = GetStdHandle((DWORD)-12 /*STD_ERROR_HANDLE*/);
    int bare_name = (strchr(exe_w, '\\') == NULL && strchr(exe_w, '/') == NULL && strchr(exe_w, ':') == NULL);
    BOOL ok = CreateProcessA(bare_name ? NULL : exe_w, cmd, NULL, NULL, TRUE,
                             0x08000000u /*CREATE_NO_WINDOW*/, NULL, NULL, &si, &pi);
    free(cmd);
    free(exe_w);
    if (!ok) return -1;
    CloseHandle(pi.hThread);
    WaitForSingleObject(pi.hProcess, INFINITE);
    DWORD code = 0;
    GetExitCodeProcess(pi.hProcess, &code);
    CloseHandle(pi.hProcess);
    return (I32)code;
}
#else
static inline I32 hub_spawn_io_err(char *exe, char *const argv[], Ptr fds_out, char *err_path) {
    (void)err_path;
    return hub_spawn_io(exe, argv, fds_out);
}
static inline I32 hub_spawn_io(char *exe, char *const argv[], Ptr fds_out) {
    if (!exe || !argv || !fds_out || !argv[0]) return -1;
    int cpipe[2], ppipe[2];
    if (pipe(cpipe) != 0) return -1;
    if (pipe(ppipe) != 0) { close(cpipe[0]); close(cpipe[1]); return -1; }
    pid_t pid = fork();
    if (pid < 0) { close(cpipe[0]); close(cpipe[1]); close(ppipe[0]); close(ppipe[1]); return -1; }
    if (pid == 0) {
        dup2(cpipe[0], 0);
        dup2(ppipe[1], 1);
        close(cpipe[0]); close(cpipe[1]); close(ppipe[0]); close(ppipe[1]);
        argv[0] = exe;
        execvp(exe, argv);
        _exit(127);
    }
    close(cpipe[0]);
    close(ppipe[1]);
    ((I32 *)fds_out)[0] = cpipe[1];
    ((I32 *)fds_out)[1] = ppipe[0];
    return (I32)pid;
}
#endif

/* setsid — 创建新会话 (用于 daemonize) */
static inline I32 hub_setsid(void) {
#ifdef _WIN32
    return -1;
#else
    pid_t pid = setsid();
    return (pid == -1) ? -1 : 0;
#endif
}

/* execvp — 在 PATH 中搜索并执行。
 * POSIX：替换当前进程（成功不返回）。
 * Windows：没有 exec，用 CreateProcess + 继承 std 句柄 + 等待来模拟；
 *          返回子进程退出码（0 表示成功），创建失败回 -1。
 *          这样 `bs serve` 在两个平台上都是「把 agent 跑完再退出」。 */
static inline I32 hub_execvp(char *file, char *const argv[]) {
#ifdef _WIN32
    return hub_spawn_wait_inherit(file, argv);
#else
    return (I32)execvp(file, argv);
#endif
}

/* waitpid — 等待子进程状态改变 */
static inline I32 hub_waitpid(I32 pid, int *status, int options) {
#ifdef _WIN32
    if (pid <= 0) return -1;
    int i, idx = -1;
    HANDLE h = NULL, job = NULL;
    hub_sp_lock_enter();
    for (i = 0; i < HUB_SP_MAX; i++) {
        if (hub_sp_pid[i] == pid && hub_sp_handle[i] != NULL) {
            idx = i; h = hub_sp_handle[i]; job = hub_sp_job[i];
            break;
        }
    }
    hub_sp_lock_leave();
    if (idx < 0) return -1;
    /* 绝不持锁 WaitForSingleObject：等待期间别的线程必须能进来 hub_kill 同一 pid。 */
    DWORD w = WaitForSingleObject(h, (options & 1) ? 0u : 0xFFFFFFFFu);
    if (w == 0x102u /*WAIT_TIMEOUT*/) return 0;
    if (w != 0) return -1;
    DWORD code = 0;
    GetExitCodeProcess(h, &code);
    /* 认领式出槽：并发重复 wait 只有一个线程拿到 handle/job 去 CloseHandle。 */
    int owner = 0;
    hub_sp_lock_enter();
    if (hub_sp_handle[idx] == h && hub_sp_pid[idx] == pid) {
        hub_sp_handle[idx] = NULL;
        hub_sp_job[idx] = NULL;
        hub_sp_pid[idx] = 0;
        owner = 1;
    }
    hub_sp_lock_leave();
    if (owner) {
        /* 子进程已退出后再关 job：KILL_ON_JOB_CLOSE 只会顺带收掉仍活着的孤儿孙进程。 */
        if (job) CloseHandle(job);
        CloseHandle(h);
    }
    if (status) *status = (int)(((code & 0xFFu) << 8) | (code & 0xFF00u));
    return pid;
#else
    pid_t ret = waitpid((pid_t)pid, status, options);
    return (I32)ret;
#endif
}

/* spawn_wait — fork+exec+wait 组合 */
static inline I32 hub_spawn_wait(char *file, char *const argv[], I32 options) {
#ifdef _WIN32
    (void)file; (void)argv; (void)options; return -1;
#else
    pid_t pid = fork();
    if (pid == 0) { execvp(file, argv); _exit(127); }
    if (pid < 0) return -1;
    int status = 0;
    waitpid(pid, &status, options);
    return status;
#endif
}

/* kill — 发送信号到进程 */
static inline I32 hub_kill(I32 pid, int sig) {
#ifdef _WIN32
    int i;
    (void)sig;
    HANDLE h = NULL, job = NULL;
    hub_sp_lock_enter();
    for (i = 0; i < HUB_SP_MAX; i++) {
        if (hub_sp_pid[i] == pid && hub_sp_handle[i] != NULL) {
            h = hub_sp_handle[i]; job = hub_sp_job[i];
            break;
        }
    }
    hub_sp_lock_leave();
    if (h != NULL) {
        int ok = 0;
        /* 先按 PPID 快照树杀兜底（覆盖 WindowsApps 别名等脱离 Job 的后代），
         * 再 TerminateJobObject 杀 Job 内整棵树，最后 TerminateProcess 兜底根进程。
         * handle 所有权仍归 waitpid 关闭。 */
        hub_kill_tree_win((DWORD)pid, 1);
        if (hub_job_terminate(job, 1)) ok = 1;
        if (TerminateProcess(h, 1)) ok = 1;
        return ok ? 0 : -1;
    }
    /* 非本表 spawn 的 pid：与 POSIX hub_kill 一样允许按 pid 杀（整树 + 根进程）。 */
    { hub_kill_tree_win((DWORD)pid, 1);
      HANDLE ph = OpenProcess(1u /*PROCESS_TERMINATE*/, 0, (DWORD)pid);
      if (!ph) return -1;
      int ok = TerminateProcess(ph, 1) ? 0 : -1;
      CloseHandle(ph);
      return ok; }
#else
    return (I32)kill((pid_t)pid, sig);
#endif
}

/* run_wait — 跑一条**命令行**、等它结束、带回退出码；timeout_ms>0 时到点强杀回 124（§291）。
   Windows 侧此前没有任何带限时的启动原语：`_popen` 只能读到 EOF，读到 EOF 的前提是
   子进程自己退出 —— 于是 `proc_capture` 的 timeout_ms 在 Windows 上**被整个忽略**，
   agent 的 bash 工具遇到 `sleep 100000` 会一直挂着（门禁 t9-timeout 想要 124、实得 0）。
   这里换成 CreateProcess + WaitForSingleObject(超时) + TerminateProcess。
   返回值约定与 unix 的 `system()` 分开：本函数**只回退出码**（超时回 124），
   不再有 wait status 的左移 8 位 —— 归一在 BS 侧（proc_run_code）。
   命令行按 CreateProcessA 的要求是可写缓冲，这里拷贝一份再传。 */
static inline I32 hub_run_wait(char *cmdline, I32 timeout_ms) {
#ifdef _WIN32
    if (!cmdline) return -1;
    size_t n = strlen(cmdline);
    char *buf = (char *)malloc(n + 1);
    if (!buf) return -1;
    memcpy(buf, cmdline, n + 1);
    STARTUPINFOA si;
    PROCESS_INFORMATION pi;
    memset(&si, 0, sizeof(si));
    si.cb = sizeof(si);
    memset(&pi, 0, sizeof(pi));
    I32 rc;
    /* CREATE_NO_WINDOW(0x08000000)：被测程序是控制台程序，别给它弹窗；
     * CREATE_SUSPENDED(0x4)：先挂 Job 再恢复，避免子进程在 Assign 前抢跑。 */
    if (!CreateProcessA(NULL, buf, NULL, NULL, TRUE, 0x08000000u | 0x00000004u, NULL, NULL, &si, &pi)) {
        free(buf);
        return -1;
    }
    HANDLE job_h = hub_job_create_for_proc(pi.hProcess, 0, 0);
    ResumeThread(pi.hThread);
    DWORD w = WaitForSingleObject(pi.hProcess, (timeout_ms > 0) ? (DWORD)timeout_ms : 0xFFFFFFFFu);
    if (w == 0x00000102u /* WAIT_TIMEOUT */) {
        hub_kill_tree_win(pi.dwProcessId, 124);
        hub_job_terminate(job_h, 124);
        TerminateProcess(pi.hProcess, 124);
        WaitForSingleObject(pi.hProcess, 5000);
        rc = 124;
    } else {
        DWORD code = 0;
        GetExitCodeProcess(pi.hProcess, &code);
        rc = (I32)code;
    }
    if (job_h) CloseHandle(job_h);
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    free(buf);
    return rc;
#else
    (void)timeout_ms;
    if (!cmdline) return -1;
    {
        int st = system(cmdline);
        return (I32)(st >> 8);   /* unix wait status → 退出码，与 Windows 侧同口径 */
    }
#endif
}




/* ================================================================
 * 线程管理 (pthreads 封装)
 * ================================================================ */

typedef Ptr            ThreadHandle;
typedef Ptr            MutexHandle;
typedef Ptr            CondHandle;
typedef Ptr            SemHandle;

/* 线程创建 — 接受 Ptr 参数以兼容 BS 生成的 char* */
#ifdef _WIN32
#include <windows.h>
static I32 hub_thread_create(ThreadHandle th, Ptr func, Ptr arg) {
    /* 不能把 64 位函数指针强转成 LPDWORD（32 位）—— 那会截断高 32 位，
     * Win64 上 CreateThread 必失败或跳到野地址（task_worker 线程起不来）。
     * 用 LPTHREAD_START_ROUTINE 保住完整指针宽度。 */
    LPTHREAD_START_ROUTINE entry = (LPTHREAD_START_ROUTINE)(uintptr_t)func;
    HANDLE h = CreateThread(NULL, 0, entry, arg, 0, NULL);
    if (th) *(HANDLE*)th = h;
    return h ? 0 : -1;
}
static I32 hub_thread_join(ThreadHandle th, char **retval) {
    (void)retval;
    WaitForSingleObject(*(HANDLE*)th, INFINITE);
    return 0;
}
static MutexHandle hub_mutex_new(void) {
    CRITICAL_SECTION *m = (CRITICAL_SECTION*)malloc(sizeof(CRITICAL_SECTION));
    if (m) InitializeCriticalSection(m);
    return (Ptr)m;
}
static void hub_mutex_free(MutexHandle m) {
    if (m) { DeleteCriticalSection((CRITICAL_SECTION*)m); free(m); }
}
static I32 hub_mutex_lock(MutexHandle m) {
    if (m) { EnterCriticalSection((CRITICAL_SECTION*)m); return 0; }
    return -1;
}
static I32 hub_mutex_unlock(MutexHandle m) {
    if (m) { LeaveCriticalSection((CRITICAL_SECTION*)m); return 0; }
    return -1;
}
/* Win32 条件变量（Vista+）：与上面的 CRITICAL_SECTION 配对。
 * 此前是返回 NULL/-1 的空桩，导致 Windows 上所有 cond_new() 回 0：
 * task_table_run（要 cond）、控制面读线程队列、异步 task 全都起不来。
 * 内嵌 TCC 的 windows.h 没有 CONDITION_VARIABLE 声明；CONDITION_VARIABLE 的
 * ABI 就是一个 0 初始化的指针格，入口按 kernel32 取址，避免与 MinGW 头文件撞声明。 */
static CondHandle hub_cond_new(void) {
    return (CondHandle)calloc(1, sizeof(void *));
}
static void hub_cond_free(CondHandle c) { free(c); }
static I32 hub_cond_wait(CondHandle c, MutexHandle m) {
    if (!c || !m) return -1;
    HANDLE k = GetModuleHandleA("kernel32.dll");
    if (!k) return -1;
    BOOL (WINAPI *pSleep)(void *, void *, DWORD) =
        (BOOL (WINAPI *)(void *, void *, DWORD))GetProcAddress(k, "SleepConditionVariableCS");
    return (pSleep && pSleep(c, m, 0xFFFFFFFFu)) ? 0 : -1;
}
static I32 hub_cond_signal(CondHandle c) {
    if (!c) return -1;
    HANDLE k = GetModuleHandleA("kernel32.dll");
    void (WINAPI *pWake)(void *) = (void (WINAPI *)(void *))GetProcAddress(k, "WakeConditionVariable");
    if (!pWake) return -1;
    pWake(c);
    return 0;
}
static I32 hub_cond_broadcast(CondHandle c) {
    if (!c) return -1;
    HANDLE k = GetModuleHandleA("kernel32.dll");
    void (WINAPI *pWake)(void *) = (void (WINAPI *)(void *))GetProcAddress(k, "WakeAllConditionVariable");
    if (!pWake) return -1;
    pWake(c);
    return 0;
}
static I32 hub_sem_wait(SemHandle s) {
    if (!s) return -1;
    return WaitForSingleObject((HANDLE)s, INFINITE) == 0x80u /*WAIT_OBJECT_0*/ ? 0 : -1;
}
static I32 hub_sem_post(SemHandle s) {
    if (!s) return -1;
    return ReleaseSemaphore((HANDLE)s, 1, NULL) ? 0 : -1;
}
#else
static I32 hub_thread_create(ThreadHandle th, Ptr func, Ptr arg) {
    typedef void *(*thread_fn)(void *);
    return (I32)pthread_create((pthread_t*)th, NULL, (thread_fn)func, arg);
}
static I32 hub_thread_join(ThreadHandle th, char **retval) {
    /* th 是 8 字节句柄格子的地址（thread_start 用 ptr_alloc(8) 分配，
       hub_thread_create 把 pthread_t 写进 *th）。以前这里把格子地址本身
       当 pthread_t 传，join 一个野 ID ⇒ SIGSEGV。*/
    return (I32)pthread_join(*(pthread_t*)th, (void**)retval);
}
static MutexHandle hub_mutex_new(void) {
    pthread_mutex_t *m = (pthread_mutex_t*)malloc(sizeof(pthread_mutex_t));
    if (m) pthread_mutex_init(m, NULL);
    return (Ptr)m;
}
static void hub_mutex_free(MutexHandle m) {
    if (m) { pthread_mutex_destroy((pthread_mutex_t*)m);  free(m); }
}
static I32 hub_mutex_lock(MutexHandle m) {
    return m ? (I32)pthread_mutex_lock((pthread_mutex_t*)m) : -1;
}
static I32 hub_mutex_unlock(MutexHandle m) {
    return m ? (I32)pthread_mutex_unlock((pthread_mutex_t*)m) : -1;
}

/* 条件变量创建 */
static CondHandle hub_cond_new(void) {
    pthread_cond_t *c = (pthread_cond_t*)malloc(sizeof(pthread_cond_t));
    if (c) pthread_cond_init(c, NULL);
    return (Ptr)c;
}

/* 条件变量销毁 */
static void hub_cond_free(CondHandle c) {
    if (c) { pthread_cond_destroy((pthread_cond_t*)c);  free(c); }
}

/* 条件等待 */
static I32 hub_cond_wait(CondHandle c, MutexHandle m) {
    return (c && m) ? (I32)pthread_cond_wait((pthread_cond_t*)c, (pthread_mutex_t*)m) : -1;
}

/* 条件信号 */
static inline I32 hub_cond_signal(CondHandle c) {
    return c ? (I32)pthread_cond_signal((pthread_cond_t*)c) : -1;
}

/* 条件广播 */
static inline I32 hub_cond_broadcast(CondHandle c) {
    return c ? (I32)pthread_cond_broadcast((pthread_cond_t*)c) : -1;
}

/* 信号量等待 */
static I32 hub_sem_wait(SemHandle s) {
    return s ? (I32)sem_wait((sem_t*)s) : -1;
}

/* 信号量释放 */
static I32 hub_sem_post(SemHandle s) {
    return s ? (I32)sem_post((sem_t*)s) : -1;
}
#endif



/* ================================================================
 * 原子操作及内存序常量
 * ================================================================ */

#define MEMORY_ORDER_RELAXED 0
#define MEMORY_ORDER_CONSUME 1
#define MEMORY_ORDER_ACQUIRE 2
#define MEMORY_ORDER_RELEASE 3
#define MEMORY_ORDER_ACQ_REL 4
#define MEMORY_ORDER_SEQ_CST 5

/* ================================================================
 * 动态库加载 (dlopen/dlsym)
 * ================================================================ */





/* 关闭动态库 */
static inline I32 hub_dlclose(Ptr handle) {
    return (I32)dlclose(handle);
}

/* ================================================================
 * X11 窗口后端 (dlopen libX11) — Linux GUI 支持
 * 系统面仅: 主窗口创建 + 消息泵 + 像素 blit; 其余全部 BS 自绘
 * (widget 树 CPU 软渲染到 PPM 画布, 字体为内置位图表)
 * 所有类型以 void 指针与 unsigned long 直传, 不依赖 X11 头文件
 * ================================================================ */
static char *g_x11_lib = NULL;
static char *g_x11_dpy = NULL;
static unsigned long g_x11_win = 0;
static char *g_x11_gc = NULL;
static char *g_x11_img = NULL;
static unsigned char *g_x11_pix = NULL;   /* BGRA ZPixmap 缓冲 */
static int g_x11_w = 0, g_x11_h = 0;
static Ptr x11_evt_cb = NULL;
static unsigned long g_x11_proto_atom = 0;
static I32 g_x11_should_close = 0;
static unsigned long g_x11_del_atom = 0;

static inline I32 hub_x11_init(void) {
    if (!g_x11_lib) {
        g_x11_lib = dlopen("libX11.so.6", RTLD_LAZY | RTLD_LOCAL);
        if (!g_x11_lib) g_x11_lib = dlopen("libX11.so", RTLD_LAZY | RTLD_LOCAL);
        if (!g_x11_lib) g_x11_lib = dlopen("libX11.dylib", RTLD_LAZY | RTLD_LOCAL);
        if (!g_x11_lib) return -1;
    }
    if (g_x11_dpy) return 0;
    typedef char *(*xdopen_t)(char *);
    xdopen_t f = (xdopen_t)dlsym(g_x11_lib, "XOpenDisplay");
    if (!f) return -1;
    g_x11_dpy = f(NULL);
    if (!g_x11_dpy) return -1;
    return 0;
}

/* 创建主窗口并映射; 返回窗口句柄(非0), 失败 NULL */
static inline Ptr hub_x11_create_window(char *title, I32 w, I32 h) {
    if (!g_x11_dpy) return NULL;
    typedef char *(*scrn_t)(char *);
    typedef unsigned long (*ul1_t)(char *);
    typedef int (*i1_t)(char *);
    typedef char *(*vis_t)(char *);
    typedef unsigned long (*csw_t)(char *, unsigned long, int, int, unsigned, unsigned, int, unsigned long, unsigned long);
    typedef int (*sel_t)(char *, unsigned long, long);
    typedef int (*map_t)(char *, unsigned long);
    typedef int (*flush_t)(char *);
    typedef char *(*gc_t)(char *, unsigned long, unsigned long, char *);
    typedef char *(*img_t)(char *, char *, unsigned, int, int, char *, unsigned, unsigned, int, int);
    typedef unsigned long (*atom_t)(char *, char *, int);
    typedef int (*proto_t)(char *, unsigned long, unsigned long *, int);
    typedef int (*store_t)(char *, unsigned long, char *);
    scrn_t get_scr      = (scrn_t)dlsym(g_x11_lib, "XDefaultScreenOfDisplay");
    ul1_t  get_root     = (ul1_t)dlsym(g_x11_lib, "XRootWindowOfScreen");
    ul1_t  get_black    = (ul1_t)dlsym(g_x11_lib, "XBlackPixelOfScreen");
    i1_t   get_depth    = (i1_t)dlsym(g_x11_lib, "XDefaultDepthOfScreen");
    vis_t  get_vis      = (vis_t)dlsym(g_x11_lib, "XDefaultVisualOfScreen");
    csw_t  create_sw    = (csw_t)dlsym(g_x11_lib, "XCreateSimpleWindow");
    sel_t  sel_in       = (sel_t)dlsym(g_x11_lib, "XSelectInput");
    map_t  map_w        = (map_t)dlsym(g_x11_lib, "XMapWindow");
    flush_t do_flush    = (flush_t)dlsym(g_x11_lib, "XFlush");
    gc_t   mk_gc        = (gc_t)dlsym(g_x11_lib, "XCreateGC");
    img_t  mk_img       = (img_t)dlsym(g_x11_lib, "XCreateImage");
    atom_t intern_a     = (atom_t)dlsym(g_x11_lib, "XInternAtom");
    proto_t set_protos  = (proto_t)dlsym(g_x11_lib, "XSetWMProtocols");
    store_t store_name  = (store_t)dlsym(g_x11_lib, "XStoreName");
    if (!get_scr || !get_root || !get_black || !create_sw || !sel_in || !map_w ||
        !do_flush || !mk_gc || !mk_img || !intern_a || !set_protos || !store_name)
        return NULL;
    char *scr         = get_scr(g_x11_dpy);
    unsigned long root  = get_root(scr);
    unsigned long black = get_black(scr);
    int depth           = get_depth(scr);
    char *visual        = get_vis(scr);
    unsigned long win   = create_sw(g_x11_dpy, root, 0, 0,
                                    (unsigned)w, (unsigned)h, 1, black, black);
    if (!win) return NULL;
    /* Exposure|StructureNotify|ButtonPress|ButtonRelease|PointerMotion|KeyPress */
    sel_in(g_x11_dpy, win,
           (1L << 15) | (1L << 17) | (1L << 2) | (1L << 3) | (1L << 6) | (1L << 0));
    g_x11_proto_atom = intern_a(g_x11_dpy, "WM_PROTOCOLS", 0);
    g_x11_del_atom   = intern_a(g_x11_dpy, "WM_DELETE_WINDOW", 0);
    if (g_x11_proto_atom && g_x11_del_atom) {
        unsigned long del = g_x11_del_atom;
        set_protos(g_x11_dpy, win, &del, 1);   /* 点关闭按钮→ClientMessage */
    }
    map_w(g_x11_dpy, win);
    store_name(g_x11_dpy, win, title ? title : "ByteStream");
    g_x11_win = win;
    g_x11_gc  = mk_gc(g_x11_dpy, win, 0, NULL);
    g_x11_pix = (unsigned char *)malloc((unsigned long long)w * (unsigned long long)h * 4u);
    memset(g_x11_pix, 255, (unsigned long long)w * (unsigned long long)h * 4u);
    g_x11_img = mk_img(g_x11_dpy, visual, (unsigned)depth, 2 /*ZPixmap*/, 0,
                       (char *)g_x11_pix, (unsigned)w, (unsigned)h, 32, 0);
    g_x11_w = w;
    g_x11_h = h;
    do_flush(g_x11_dpy);
    return (Ptr)(unsigned long)win;
}

/* RGB 画布 → BGRA 缓冲 → 整帧 XPutImage */
static inline void hub_x11_blit_rgb(Ptr rgb_data, I32 w, I32 h) {
    if (!g_x11_dpy || !g_x11_img || !g_x11_pix || !rgb_data) return;
    if (w != g_x11_w || h != g_x11_h) return;
    unsigned long long n = (unsigned long long)w * (unsigned long long)h;
    for (unsigned long long i = 0; i < n; i++) {
        g_x11_pix[i * 4 + 0] = ((unsigned char *)rgb_data)[i * 3 + 2];
        g_x11_pix[i * 4 + 1] = ((unsigned char *)rgb_data)[i * 3 + 1];
        g_x11_pix[i * 4 + 2] = ((unsigned char *)rgb_data)[i * 3 + 0];
        g_x11_pix[i * 4 + 3] = 255;
    }
    typedef int (*put_t)(char *, unsigned long, char *, char *, int, int, int, int, unsigned, unsigned);
    put_t put = (put_t)dlsym(g_x11_lib, "XPutImage");
    typedef int (*flush_t)(char *);
    flush_t do_flush = (flush_t)dlsym(g_x11_lib, "XFlush");
    if (put && do_flush && g_x11_win && g_x11_gc) {
        put(g_x11_dpy, g_x11_win, g_x11_gc, g_x11_img, 0, 0, 0, 0, (unsigned)w, (unsigned)h);
        do_flush(g_x11_dpy);
    }
}

/* 把 X11 后端自己的 BGRA 画布整帧推上屏（PAINT 回调填完画布之后调用）。
 * 与 hub_x11_blit_rgb 同一条 XPutImage 路，只是源已经是 BGRA，不再做 R/B 交换。 */
static inline void bs_x11_present_pix(void) {
    if (!g_x11_dpy || !g_x11_win || !g_x11_gc || !g_x11_img || !g_x11_pix) return;
    typedef int (*put_t)(char *, unsigned long, char *, char *, int, int, int, int, unsigned, unsigned);
    typedef int (*flush_t)(char *);
    put_t put = (put_t)dlsym(g_x11_lib, "XPutImage");
    flush_t do_flush = (flush_t)dlsym(g_x11_lib, "XFlush");
    if (put) put(g_x11_dpy, g_x11_win, g_x11_gc, g_x11_img, 0, 0, 0, 0,
                 (unsigned)g_x11_w, (unsigned)g_x11_h);
    if (do_flush) do_flush(g_x11_dpy);
}

/* 派发一个事件到 48 字节缓冲并调用 BS 回调。
 * ★@32 是 PAINT 的 hdc：Windows 那边是真实 DC，X11 这边是同一张 BGRA 画布，
 * 两条路径的 bev_on_win_event 都从 @32 取它填色 + 贴后端快照，口径不分家。 */
static inline void hub_x11_dispatch(I32 type, I32 x, I32 y, I32 btn, I32 key, I32 w, I32 h) {
    if (!x11_evt_cb) return;
    unsigned char buf[48];
    memset(buf, 0, sizeof buf);
    *(I32 *)(buf + 0)  = type;
    *(I32 *)(buf + 4)  = x;
    *(I32 *)(buf + 8)  = y;
    *(I32 *)(buf + 12) = btn;
    *(I32 *)(buf + 16) = key;
    *(I32 *)(buf + 20) = w;
    *(I32 *)(buf + 24) = h;
    *(Ptr *)(buf + 32) = (type == 1 || type == 7) ? (Ptr)g_x11_pix : NULL;
    ((void (*)(Ptr))x11_evt_cb)((Ptr)buf);
}

/* 泵一个事件: 返回 1=已派发, 0=无事件/忽略
 * XEvent 字段偏移 (x86-64): type@0; 按键类 x@64 y@68 button/keycode@88;
 * Expose x@40 y@44 w@48 h@52; Configure w@56 h@60; ClientMsg msg@40 data@56 */
/* 剪贴板在自己的 X 连接上泵事件（定义在文件尾部剪贴板一节）：
 * 主事件循环每拍顺带服务一次 CLIPBOARD 的 SelectionRequest。 */
static inline I32 hub_clip_pump(void);

static inline I32 hub_x11_poll_event(void) {
    hub_clip_pump();
    if (!g_x11_dpy) return 0;
    typedef int (*pend_t)(char *);
    pend_t pending = (pend_t)dlsym(g_x11_lib, "XPending");
    typedef void (*nexte_t)(char *, char *);
    nexte_t next_e = (nexte_t)dlsym(g_x11_lib, "XNextEvent");
    typedef long (*ksym_t)(char *, int);
    ksym_t lookup_ks = (ksym_t)dlsym(g_x11_lib, "XLookupKeysym");
    if (!pending || !next_e) return 0;
    while (pending(g_x11_dpy) > 0) {
        unsigned char ev[192];
        memset(ev, 0, sizeof ev);
        next_e(g_x11_dpy, ev);
        I32 etype = *(I32 *)(ev + 0);
        if (etype == 12) {            /* Expose → PAINT */
            hub_x11_dispatch(1, 0, 0, 0, 0, g_x11_w, g_x11_h);
            bs_x11_present_pix();
            return 1;
        }
        if (etype == 6) {             /* MotionNotify → MOUSE_MOVE */
            hub_x11_dispatch(2, *(I32 *)(ev + 64), *(I32 *)(ev + 68),
                              0, 0, g_x11_w, g_x11_h);
            return 1;
        }
        if (etype == 4 || etype == 5) {   /* ButtonPress / Release */
            I32 bnum = *(I32 *)(ev + 88);
            if (etype == 4 && (bnum == 4 || bnum == 5)) {
                /* 滚轮简化为按键 'A'/'B' 下发 */
                hub_x11_dispatch(5, *(I32 *)(ev + 64), *(I32 *)(ev + 68), 1,
                                  bnum == 4 ? 65 : 66, g_x11_w, g_x11_h);
            } else {
                hub_x11_dispatch(etype == 4 ? 3 : 4,
                                  *(I32 *)(ev + 64), *(I32 *)(ev + 68),
                                  bnum <= 2 ? bnum : 0, 0, g_x11_w, g_x11_h);
            }
            return 1;
        }
        if (etype == 2) {             /* KeyPress → KEY_DOWN (+可打印 KEY_CHAR) */
            long ks = lookup_ks ? lookup_ks(ev, 0) : 0;
            /* 修饰键位（与 Win32 那条同义）：bit0 Shift / bit1 Ctrl / bit2 Alt。
               XKeyEvent 的 state 在 +80（与 +64 x、+68 y 同一份 ABI）。 */
            I32 xst = *(I32 *)(ev + 80);
            I32 mods = ((xst & 1) ? 1 : 0) | ((xst & 4) ? 2 : 0) | ((xst & 8) ? 4 : 0);
            /* X11 keysym → VK 归一化：BS 侧按 VK 码判方向键/编辑键/快捷键；
               直接截低 8 位会把 XK_Left(0xff51) 变成 'Q'。只映射已知键，其余
               ASCII 保持原值；Ctrl+字母把控制字符抬回 'A'..'Z' 以便快捷键匹配。 */
            I32 vk = (I32)(ks & 0xFF);
            if (ks == 0xff08) vk = 8;        /* BackSpace */
            else if (ks == 0xff09) vk = 9;   /* Tab */
            else if (ks == 0xff0d) vk = 13;  /* Return */
            else if (ks == 0xff1b) vk = 27;  /* Escape */
            else if (ks == 0xff50) vk = 36;  /* Home */
            else if (ks == 0xff51) vk = 37;  /* Left */
            else if (ks == 0xff52) vk = 38;  /* Up */
            else if (ks == 0xff53) vk = 39;  /* Right */
            else if (ks == 0xff54) vk = 40;  /* Down */
            else if (ks == 0xff55) vk = 33;  /* Page_Up */
            else if (ks == 0xff56) vk = 34;  /* Page_Down */
            else if (ks == 0xff57) vk = 35;  /* End */
            else if (ks == 0xff63) vk = 45;  /* Insert */
            else if (ks == 0xffff) vk = 46;  /* Delete */
            else if ((mods & 2) != 0 && ks >= 1 && ks <= 26) vk = (I32)ks + 64; /* Ctrl+A..Z */
            else if ((mods & 2) != 0 && ks >= 'a' && ks <= 'z') vk = (I32)ks - 32;
            hub_x11_dispatch(5, *(I32 *)(ev + 64), *(I32 *)(ev + 68), mods,
                              vk, g_x11_w, g_x11_h);
            if ((mods & 2) == 0 && (mods & 4) == 0 && ks >= 32 && ks < 127) {
                hub_x11_dispatch(6, *(I32 *)(ev + 64), *(I32 *)(ev + 68),
                                  0, (I32)ks, g_x11_w, g_x11_h);
            }
            return 1;
        }
        if (etype == 22) {            /* ConfigureNotify → RESIZE + PAINT */
            I32 nw = *(I32 *)(ev + 56);
            I32 nh = *(I32 *)(ev + 60);
            if (nw > 0 && nh > 0 && (nw != g_x11_w || nh != g_x11_h)) {
                typedef void (*di_t)(char *);
                di_t destroy_img = (di_t)dlsym(g_x11_lib, "XDestroyImage");
                typedef char *(*img_t)(char *, char *, unsigned, int, int, char *, unsigned, unsigned, int, int);
                img_t mk_img = (img_t)dlsym(g_x11_lib, "XCreateImage");
                typedef char *(*vis_t)(char *);
                vis_t get_vis = (vis_t)dlsym(g_x11_lib, "XDefaultVisualOfScreen");
                typedef int (*i1_t)(char *);
                i1_t get_depth = (i1_t)dlsym(g_x11_lib, "XDefaultDepthOfScreen");
                if (destroy_img && g_x11_img) destroy_img(g_x11_img);  /* 连旧缓冲释放 */
                g_x11_pix = (unsigned char *)malloc((unsigned long long)nw * (unsigned long long)nh * 4u);
                memset(g_x11_pix, 255, (unsigned long long)nw * (unsigned long long)nh * 4u);
                g_x11_w = nw;
                g_x11_h = nh;
                g_x11_img = (mk_img && get_vis && get_depth && g_x11_pix)
                    ? mk_img(g_x11_dpy, get_vis(g_x11_dpy),
                             (unsigned)get_depth(g_x11_dpy), 2, 0,
                             (char *)g_x11_pix, (unsigned)nw, (unsigned)nh, 32, 0)
                    : NULL;
                /* XConfigureNotify 的尺寸在事件的 w/h 格，而 bev_on_win_event 的
                 * RESIZE 腿读 x/y 格（Windows 的 WM_SIZE 就是 x/y）—— 两格都填，
                 * 否则客户区变了、表面/影子/快照仍拿旧尺寸，控件盒不会重排。 */
                hub_x11_dispatch(7, nw, nh, 0, 0, nw, nh);
                hub_x11_dispatch(1, 0, 0, 0, 0, nw, nh);
                bs_x11_present_pix();
                return 1;
            }
            continue;
        }
        if (etype == 33) {            /* ClientMessage → WM_DELETE_WINDOW → CLOSE */
            if (*(unsigned long *)(ev + 40) == g_x11_proto_atom &&
                *(unsigned long *)(ev + 56) == g_x11_del_atom) {
                g_x11_should_close = 1;
                hub_x11_dispatch(8, 0, 0, 0, 0, g_x11_w, g_x11_h);
                return 1;
            }
            continue;
        }
        if (etype == 17) {            /* DestroyNotify → DESTROY */
            g_x11_should_close = 1;
            hub_x11_dispatch(9, 0, 0, 0, 0, g_x11_w, g_x11_h);
            return 1;
        }
    }
    return 0;
}

static inline void hub_x11_set_event_callback(Ptr fn) { x11_evt_cb = fn; }

/* 阻塞消息循环: 泵事件; 空闲时调 idle_fn (~60fps); 关闭后返回 */
static inline I32 hub_x11_message_loop(Ptr idle_fn) {
    while (!g_x11_should_close && g_x11_dpy) {
        I32 got = hub_x11_poll_event();
        if (!got) {
            if (idle_fn) ((void (*)())idle_fn)();
            hub_sleep_us(16000);
        }
    }
    return 0;
}

#ifndef _WIN32
/* 光标形状（X11）：按形状懒建游标，挂到主窗口上。形状号是 XC_* 常量。 */
static inline void hub_cursor_set(I32 kind) {
    unsigned shape = 68;                       /* XC_left_ptr */
    if (kind == 1) shape = 152;                 /* XC_xterm */
    else if (kind == 2) shape = 60;             /* XC_hand2 */
    else if (kind == 3) shape = 108;            /* XC_sb_h_double_arrow */
    else if (kind == 4) shape = 116;            /* XC_sb_v_double_arrow */
    typedef char *(*cfc_t)(char *, unsigned);
    typedef int (*dfc_t)(char *, unsigned long, unsigned long);
    cfc_t cfc = (cfc_t)dlsym(g_x11_lib, "XCreateFontCursor");
    dfc_t dfc = (dfc_t)dlsym(g_x11_lib, "XDefineCursor");
    static unsigned long cache[5] = {0, 0, 0, 0, 0};
    I32 slot = kind;
    if (slot < 0 || slot > 4) slot = 0;
    if (!cfc || !dfc || !g_x11_dpy || !g_x11_win) return;
    if (!cache[slot]) cache[slot] = cfc(g_x11_dpy, shape);
    if (cache[slot]) dfc(g_x11_dpy, g_x11_win, cache[slot]);
}
#endif

static inline void hub_x11_resize(I32 w, I32 h) {
    if (!g_x11_dpy || !g_x11_win) return;
    typedef int (*rsz_t)(char *, unsigned long, unsigned, unsigned);
    rsz_t rs = (rsz_t)dlsym(g_x11_lib, "XResizeWindow");
    if (rs) rs(g_x11_dpy, g_x11_win, (unsigned)w, (unsigned)h);
}

static inline void hub_x11_close(void) {
    if (g_x11_dpy && g_x11_win) {
        typedef int (*dw_t)(char *, unsigned long);
        dw_t dw = (dw_t)dlsym(g_x11_lib, "XDestroyWindow");
        if (dw) dw(g_x11_dpy, g_x11_win);
    }
    if (g_x11_dpy) {
        typedef int (*cdt)(char *);
        cdt cd = (cdt)dlsym(g_x11_lib, "XCloseDisplay");
        if (cd) cd(g_x11_dpy);
    }
    free(g_x11_pix);
    g_x11_pix = NULL;
    g_x11_img = NULL;
    g_x11_dpy = NULL;
    g_x11_win = 0;
    g_x11_should_close = 0;
}

/* 删除文件 */
static inline I32 hub_unlink(char *path) {
    return (I32)unlink(bscc_w_path(path));
}

/* ================================================================
 * 网络 (BSD Socket)
 * ================================================================ */

#ifdef _WIN32
/* Winsock 进程级初始化（§291）：Windows 的 socket 族必须先 WSAStartup，
   否则 socket()/gethostbyname() 一律回 WSANOTINITIALISED —— Linux 无此步，
   所以整个网络/TLS 家族此前只在 Windows 上整片假红。★tcc 的内嵌头没有
   winsock.h（WSADATA/WSAStartup 无声明，struct addrinfo 都是不完整类型），
   所以这里走 GetProcAddress 取 WSAStartup —— ws2_32.dll 必已被本进程加载
   （socket 符号就来自它），WSADATA 按文档给一块足够大的未初始化缓冲即可，
   初始化方只写不读。懒初始化一次；进程退出不调 WSACleanup（短命进程无所谓，
   长驻进程少一次反初始化竞态）。 */
static int hub_wsa_done = 0;
static inline void hub_wsa_ensure(void) {
    if (!hub_wsa_done) {
        /* ★GetModuleHandle 可能为 NULL：Windows 的 PE 延迟载入让 ws2_32 在第一个
         *   socket 调用时才进进程（bshost/bslsp 自身不 import 它，bscc 只 import
         *   msvcrt/kernel32/user32/libtcc）—— 实测在 JIT 程序里先调 gethostbyname 时
         *   h=0，解析恒 -1（localhost fail）。显式 LoadLibraryA 一次兜底。 */
        HMODULE h = GetModuleHandleA("ws2_32.dll");
        if (!h) h = LoadLibraryA("ws2_32.dll");
        if (h) {
            int (WINAPI *pStartup)(unsigned short, void *) =
                (int (WINAPI *)(unsigned short, void *))GetProcAddress(h, "WSAStartup");
            unsigned char buf[512];
            if (pStartup) (void)pStartup(0x0202, buf);
        }
        hub_wsa_done = 1;
    }
}
#else
static inline void hub_wsa_ensure(void) {}
#endif

/* 最近一次 socket 调用的错误码（§291 新增）：Windows 回 WSAGetLastError()，
   unix 回 errno。给网络域的诊断与门禁用 —— 此前 BS 侧只能看到 -1，
   「bind 被拒」与「句柄无效」长一个样，排查全靠猜。 */
static inline I32 hub_wsa_lasterror(void) {
#ifdef _WIN32
    return (I32)WSAGetLastError();
#else
    return (I32)errno;
#endif
}

/* 创建套接字 */
static inline I32 hub_socket(int domain, int type, int protocol) {
    hub_wsa_ensure();
    return (I32)socket(domain, type, protocol);
}

/* 绑定地址 */
#ifdef _WIN32
typedef int socklen_t;
#endif
static inline I32 hub_bind(int sockfd, char *addr, U32 addrlen) {
    return (I32)bind(sockfd, (const struct sockaddr *)addr, (socklen_t)addrlen);
}

/* 监听 */
static inline I32 hub_listen(int sockfd, int backlog) {
    return (I32)listen(sockfd, backlog);
}

/* 接受连接 */
static inline I32 hub_accept(int sockfd, char *addr, char *addrlen) {
    return (I32)accept(sockfd, (struct sockaddr *)addr, (socklen_t *)addrlen);
}

/* 连接 */
static inline I32 hub_connect(int sockfd, char *addr, U32 addrlen) {
    return (I32)connect(sockfd, (const struct sockaddr *)addr, (socklen_t)addrlen);
}

/* 带超时的 connect: 非阻塞连接 + poll 等待写就绪。
 * 背景: 对黑洞地址 (防火墙 DROP / DNS sinkhole) 阻塞 connect 会挂起
 * 数分钟, ws/http 客户端因此卡死。timeout_ms <= 0 时退化为阻塞语义。 */
static inline I32 hub_connect_timeout(I32 sockfd, Ptr addr, U32 addrlen, I32 timeout_ms) {
    if (timeout_ms <= 0) return hub_connect(sockfd, addr, addrlen);
#ifdef _WIN32
#if defined(_WINSOCKAPI_) || defined(_WINSOCK2API_) || defined(_WINSOCK2_H)
    /* Windows 没有 fcntl/F_GETFL/O_NONBLOCK，也没有 poll：
     *   - 非阻塞开关是 ioctlsocket(FIONBIO)；
     *   - 等可写用 select（winsock 版的 select，第一个参数忽略，传 0）；
     *   - 「连接还在进行」的错误码是 WSAEWOULDBLOCK 而不是 EINPROGRESS。
     * SOCKET 在 win64 上是 UINT_PTR 而不是 int，所以统一按 SOCKET 转换。 */
    unsigned long nb = 1;   /* 不用 u_long：TCC 的 winnt.h 没有这个 typedef */
    if (ioctlsocket((SOCKET)sockfd, FIONBIO, &nb) != 0) return -1;
    int r = (int)connect((SOCKET)sockfd, (const struct sockaddr *)addr, (int)addrlen);
    if (r == 0) { nb = 0; ioctlsocket((SOCKET)sockfd, FIONBIO, &nb); return 0; }
    if (WSAGetLastError() != WSAEWOULDBLOCK) {
        nb = 0; ioctlsocket((SOCKET)sockfd, FIONBIO, &nb); return -1;
    }
    fd_set wfds;
    FD_ZERO(&wfds);
    FD_SET((SOCKET)sockfd, &wfds);
    struct timeval tv;
    tv.tv_sec  = timeout_ms / 1000;
    tv.tv_usec = (timeout_ms % 1000) * 1000;
    int pr = select(0, NULL, &wfds, NULL, &tv);
    int err = 0; int el = (int)sizeof(err);
    getsockopt((SOCKET)sockfd, SOL_SOCKET, SO_ERROR, (char *)&err, &el);
    nb = 0; ioctlsocket((SOCKET)sockfd, FIONBIO, &nb);
    if (pr <= 0 || err != 0) return -1;
    return 0;
#else
    /* ★**能力探测**：内嵌 libtcc 的 win32 头集合里**没有 winsock.h**
     * （tcc/include/winapi/windows.h 第 87 行无条件 `#include <winsock.h>`，
     * 而该文件在整棵 tcc/include 里不存在），因此没有 `SOCKET` typedef、
     * 也没有 `ioctlsocket`/`WSAGetLastError`。socket/bind/connect 本身倒是有
     * 声明（来自 sys/socket.h 一路），所以代码能编到这一行为止。
     * 这里的取舍：**超时是可选优化，编译不过才是致命的**。没有 winsock
     * 就退化为阻塞 connect —— 与 timeout_ms<=0 的语义一致，只是黑洞地址
     * 上会等系统默认超时（约 20s）而不是 timeout_ms。
     * 用 MinGW gcc 编译生成物时 _WINSOCK2API_ 有定义，走上面那条完整路径。 */
    (void)timeout_ms;
    return hub_connect(sockfd, addr, addrlen);
#endif
#else
    int flags = fcntl(sockfd, F_GETFL, 0);
    if (flags < 0) return -1;
    if (fcntl(sockfd, F_SETFL, flags | O_NONBLOCK) < 0) return -1;
    int r = (int)connect(sockfd, (const struct sockaddr *)addr, (socklen_t)addrlen);
    if (r == 0) { fcntl(sockfd, F_SETFL, flags); return 0; }
    if (errno != EINPROGRESS) { fcntl(sockfd, F_SETFL, flags); return -1; }
    struct pollfd pfd;
    pfd.fd = sockfd; pfd.events = POLLOUT; pfd.revents = 0;
    int pr = poll(&pfd, 1, timeout_ms);
    int err = 0; socklen_t el = sizeof(err);
    getsockopt(sockfd, SOL_SOCKET, SO_ERROR, &err, &el);
    fcntl(sockfd, F_SETFL, flags);
    if (pr <= 0 || err != 0) return -1;
    return 0;
#endif
}

/* 发送 */
static inline I32 hub_send(int sockfd, char *buf, U64 len, int flags) {
    return (I32)send(sockfd, buf, (unsigned long long)len, flags);
}

/* 接收 */
static inline I32 hub_recv(int sockfd, char *buf, U64 len, int flags) {
#ifdef _WIN32
    /* MSG_DONTWAIT 是 Linux 的值（64），Winsock 里**没有这个 flag** —— 原样传给 recv
       会回 WSAEINVAL(-1)，调用方（如 tls_handshake 的 drain）拿到 -1 就当「没数据」，
       症状是「服务端明明收到 CH 却说自己一个字节没读到」。Windows 的等价语义是
       「这一刻非阻塞」，用 ioctlsocket(FIONBIO) 临时切一下再切回来（同样走 GetProcAddress，
       tcc 内嵌头没有 winsock.h，见 §291）。 */
    if ((flags & 64) != 0) {
        HMODULE h = GetModuleHandleA("ws2_32.dll");
        if (h) {
            int (WINAPI *pIoctl)(void *, long, void *) =
                (int (WINAPI *)(void *, long, void *))GetProcAddress(h, "ioctlsocket");
            if (pIoctl) {
                unsigned long nb = 1;
                if (pIoctl((void *)(size_t)(long long)sockfd, 0x8004667EL, &nb) == 0) {
                    int r = (int)recv(sockfd, buf, (unsigned long long)len, flags & ~64);
                    nb = 0;
                    (void)pIoctl((void *)(size_t)(long long)sockfd, 0x8004667EL, &nb);
                    return (I32)r;
                }
            }
        }
    }
#endif
    return (I32)recv(sockfd, buf, (unsigned long long)len, flags);
}

/* 带超时的 recv（DNS/UDP 等需要「等不到就放弃」的场景）。
 * POSIX 用 select 等可读；Windows 用 winsock 的 select（第一个参数忽略）。
 * 返回 -1 = 超时或错误；>=0 = recv 的返回值（0 = 对端关闭）。
 * timeout_ms <= 0 退化为阻塞 recv。 */
static inline I32 hub_recv_timeout(int sockfd, char *buf, U64 len, int flags, I32 timeout_ms) {
    if (timeout_ms <= 0) return hub_recv(sockfd, buf, len, flags);
#ifdef _WIN32
#if defined(_WINSOCKAPI_) || defined(_WINSOCK2API_) || defined(_WINSOCK2_H)
    /* 与 hub_connect_timeout 同一条能力探测：内嵌 libtcc 的 win32 头集合里没有
     * winsock.h（fd_set/SOCKET 未声明），有 winsock 才走 select 超时路径。 */
    fd_set rfds;
    FD_ZERO(&rfds);
    FD_SET((SOCKET)sockfd, &rfds);
    struct timeval tv;
    tv.tv_sec  = timeout_ms / 1000;
    tv.tv_usec = (timeout_ms % 1000) * 1000;
    int pr = select(0, &rfds, NULL, NULL, &tv);
    if (pr <= 0) return -1;
    return hub_recv(sockfd, buf, len, flags);
#else
    /* 没有 winsock 就退化为阻塞 recv（超时是可选优化，编译不过才是致命的）。 */
    return hub_recv(sockfd, buf, len, flags);
#endif
#else
    fd_set rfds;
    FD_ZERO(&rfds);
    FD_SET(sockfd, &rfds);
    struct timeval tv;
    tv.tv_sec  = timeout_ms / 1000;
    tv.tv_usec = (timeout_ms % 1000) * 1000;
    int pr = select(sockfd + 1, &rfds, NULL, NULL, &tv);
    if (pr <= 0) return -1;
    return hub_recv(sockfd, buf, len, flags);
#endif
}

/* 关闭套接字 */
static inline I32 hub_shutdown(int sockfd, int how) {
    return (I32)shutdown(sockfd, how);
}

/* run_wait_to — 同 hub_run_wait，但把子进程的 stdout **与** stderr 一起接到 out_path（§291）。
   为什么不在命令行里写重定向：Windows 的 cmd 在 `/c "带引号的脚本" > "带引号的输出"` 这
   种形态下会按引号剥离规则吃掉一半引号（实测 rc=1、输出文件不建）；把重定向挪进 .bat 的
   括号块里虽然能跑，但**括号块是一次性解析的** —— 块内的 `%errorlevel%` 在进入块时就展开，
   于是「编译失败」会被读成 0（agent_loop_min 的 compiles_ok 因此多算一次）。
   两个坑都绕开：重定向交给 CreateProcess 的继承句柄，命令行只剩 `cmd /c "脚本"`。 */
#ifdef _WIN32
static inline I32 hub_run_wait_to(char *cmdline, I32 timeout_ms, char *out_path, I32 memlimit_kb) {
    if (!cmdline || !out_path) return -1;
    SECURITY_ATTRIBUTES sa;
    sa.nLength = (unsigned long)sizeof(sa);
    sa.lpSecurityDescriptor = NULL;
    sa.bInheritHandle = 1;
    HANDLE hf = CreateFileA(out_path, 0x40000000u /* GENERIC_WRITE */,
                            1u /* FILE_SHARE_READ */,
                            &sa, 2u /* CREATE_ALWAYS */, 0x80u /* FILE_ATTRIBUTE_NORMAL */, NULL);
    if (hf == (HANDLE)(long long)-1) return -1;
    size_t n = strlen(cmdline);
    char *buf = (char *)malloc(n + 1);
    if (!buf) { CloseHandle(hf); return -1; }
    memcpy(buf, cmdline, n + 1);
    STARTUPINFOA si;
    PROCESS_INFORMATION pi;
    memset(&si, 0, sizeof(si));
    si.cb = sizeof(si);
    si.dwFlags = 0x100u /* STARTF_USESTDHANDLES */;
    si.hStdOutput = hf;
    si.hStdError = hf;
    si.hStdInput = GetStdHandle((unsigned long)-10 /* STD_INPUT_HANDLE */);
    memset(&pi, 0, sizeof(pi));
    I32 rc;
    if (!CreateProcessA(NULL, buf, NULL, NULL, TRUE, 0x08000000u | 0x00000004u, NULL, NULL, &si, &pi)) {
        free(buf); CloseHandle(hf);
        return -1;
    }
    HANDLE job_h = hub_job_create_for_proc(pi.hProcess, memlimit_kb, 0);
    ResumeThread(pi.hThread);
    DWORD w = WaitForSingleObject(pi.hProcess, (timeout_ms > 0) ? (DWORD)timeout_ms : 0xFFFFFFFFu);
    if (w == 0x00000102u) {
        /* 超时杀整棵 cmd 子树（含孙进程）：快照树杀兜底脱离 Job 的后代（如 WindowsApps
         * 别名），再 TerminateJobObject 清 Job 内剩余进程，最后 TerminateProcess 根。 */
        hub_kill_tree_win(pi.dwProcessId, 124);
        hub_job_terminate(job_h, 124);
        TerminateProcess(pi.hProcess, 124);
        WaitForSingleObject(pi.hProcess, 5000);
        rc = 124;
    } else {
        DWORD code = 0;
        GetExitCodeProcess(pi.hProcess, &code);
        rc = (I32)code;
    }
    if (job_h) CloseHandle(job_h);
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    CloseHandle(hf);
    free(buf);
    return rc;
}
#else
static inline I32 hub_run_wait_to(char *cmdline, I32 timeout_ms, char *out_path, I32 memlimit_kb) {
    (void)out_path; (void)memlimit_kb;
    return hub_run_wait(cmdline, timeout_ms);
}
#endif

/* ================================================================
 * 系统信任根（Windows 证书库 → PEM 包）（§291）
 * unix 侧系统 CA 就是 `/etc/ssl/certs/ca-certificates.crt` 这样一个**文件**，
 * 所以 hub_trust 只要 load_file。Windows 没有这个文件：根证书在注册表背后的
 * 「ROOT」证书库里，只能经 CryptoAPI 枚举。这里把它**落成同一个形状**（一个 PEM 包），
 * 让 BS 侧只认识「一个路径」这一种事实，解析/去重/回滚全部复用既有代码。
 *
 * tcc 内嵌头里没有 wincrypt.h（也没有 CERT_CONTEXT），所以：
 *   · 函数指针全部经 GetProcAddress 从 crypt32.dll 取；
 *   · CERT_CONTEXT 只声明**前三个字段**（编码类型 / 内容指针 / 内容长度）——
 *     枚举只读这三个，其余字段占位即可（结构体前缀布局是 ABI 的一部分，不会变）。
 *
 * ★「ROOT」库的打开口径（2026-11-22 本机实测，判据可重跑，见 bug.md §403）：
 *   · `CertOpenSystemStoreA(NULL, "ROOT")` → NULL + GetLastError()=5（ACCESS_DENIED），此路不通；
 *   · `CertOpenStore(CERT_STORE_PROV_SYSTEM, …, LOCAL_MACHINE|READONLY, "ROOT")`
 *     → 打开**成功**但枚举 **0** 张 —— 拿到一个空库，是最坏的一种：不报错，只是空；
 *   · 同一调用把 `pvPara` 换成 `L"ROOT"` → 枚举 **53** 张。
 *   ⇒ `pvPara` 必须给**宽字符**（crypt32 内部按 UTF-16 解这个名字）。
 *   ★张数口径：certutil / 注册表 HKLM\…\SystemCertificates\ROOT\Certificates 是 **13** 张
 *     （用户态去重视图），而 `CertEnumCertificatesInStore` 枚举的是库内**全部上下文** ⇒
 *     53 ≠ 多写了 40 张，是两种口径。判据（非空 / added==n / 逐张可回查）不依赖具体张数。
 * ================================================================ */
#ifdef _WIN32
typedef struct hub_cert_ctx {
    unsigned long enc_type;
    unsigned char *pb_cert;
    unsigned long cb_cert;
    void *p_cert_info;
    void *h_store;
} hub_cert_ctx;

static const char hub_b64_alpha[] =
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

/* 把一段字节按 PEM 的 64 列折行 base64 写进流；成功回 0 */
static inline int hub_pem_write_b64(FILE *f, const unsigned char *d, unsigned long n) {
    unsigned long i = 0;
    int col = 0;
    while (i + 2 < n) {
        unsigned long v = ((unsigned long)d[i] << 16) | ((unsigned long)d[i + 1] << 8) | d[i + 2];
        if (fputc(hub_b64_alpha[(v >> 18) & 63], f) == -1) return -1;
        if (fputc(hub_b64_alpha[(v >> 12) & 63], f) == -1) return -1;
        if (fputc(hub_b64_alpha[(v >> 6) & 63], f) == -1) return -1;
        if (fputc(hub_b64_alpha[v & 63], f) == -1) return -1;
        col += 4;
        if (col >= 64) { fputc('\n', f); col = 0; }
        i += 3;
    }
    if (i < n) {
        unsigned long v = (unsigned long)d[i] << 16;
        int rem = (int)(n - i);
        if (rem == 2) v |= (unsigned long)d[i + 1] << 8;
        if (fputc(hub_b64_alpha[(v >> 18) & 63], f) == -1) return -1;
        if (fputc(hub_b64_alpha[(v >> 12) & 63], f) == -1) return -1;
        fputc(rem == 2 ? hub_b64_alpha[(v >> 6) & 63] : '=', f);
        fputc('=', f);
        fputc('\n', f);
    }
    return 0;
}

/* 把 Windows「ROOT」证书库里的全部根证书写成 PEM 包；返回写入的张数，失败回 -1。
   枚举到的那一张由下一次 CertEnumCertificatesInStore 自动释放（文档口径）。 */
static inline I32 hub_win_root_pem_write(char *path) {
    if (!path) return -1;
    HMODULE h = LoadLibraryA("crypt32.dll");
    if (!h) return -1;
    hub_cert_ctx * (WINAPI *pEnum)(void *, hub_cert_ctx *) =
        (hub_cert_ctx * (WINAPI *)(void *, hub_cert_ctx *))GetProcAddress(h, "CertEnumCertificatesInStore");
    int (WINAPI *pCloseStore)(void *, unsigned long) =
        (int (WINAPI *)(void *, unsigned long))GetProcAddress(h, "CertCloseStore");
    void * (WINAPI *pOpenStore)(const void *, unsigned long, void *, unsigned long, const void *) =
        (void * (WINAPI *)(const void *, unsigned long, void *, unsigned long, const void *))GetProcAddress(h, "CertOpenStore");
    if (!pOpenStore || !pEnum || !pCloseStore) return -1;
    /* CERT_STORE_PROV_SYSTEM = (LPCSTR)10；X509_ASN_ENCODING|PKCS_7_ASN_ENCODING = 0x10001；
       CERT_SYSTEM_STORE_LOCAL_MACHINE|CERT_STORE_READONLY_FLAG = 0x28000。
       wincrypt.h 的数值随 SDK 不变，但 tcc 内嵌头没有它 ⇒ 自备（与上面 GetProcAddress 同一条理由）。 */
    void *store = pOpenStore((const void *)(uintptr_t)10, 0x10001UL, NULL, 0x28000UL, L"ROOT");
    if (!store) return -1;
    FILE *f = fopen(bscc_w_path(path), "wb");
    if (!f) { pCloseStore(store, 0); return -1; }
    hub_cert_ctx *c = NULL;
    I32 n = 0;
    while ((c = pEnum(store, c)) != NULL) {
        if (!c->pb_cert || c->cb_cert == 0) continue;
        if (fputs("-----BEGIN CERTIFICATE-----\n", f) == -1) break;
        if (hub_pem_write_b64(f, c->pb_cert, c->cb_cert) != 0) break;
        if (fputs("-----END CERTIFICATE-----\n", f) == -1) break;
        n = n + 1;
    }
    fclose(f);
    pCloseStore(store, 0);
    return n;
}
#else
static inline I32 hub_win_root_pem_write(char *path) { (void)path; return -1; }
#endif

/* 统一取系统 CA 包路径（2026-12-29，D-68）：
 *   Linux/macOS：直接给系统 bundle 路径，返回 0（调用方直接用）。
 *   Windows：把 ROOT 店导出成临时 PEM，out 收路径，返回 1（调用方用完删）。
 *   失败回 -1。cap 是 out 的字节数（含结尾 NUL）。
 * 为什么放在 C：这是平台差异（Windows 没有 CA 文件），BS 侧不该出现 hub_platform() 分支。 */
static inline I32 hub_trust_system_ca_path(char *out, I32 cap) {
    if (!out || cap <= 0) return -1;
#ifdef _WIN32
    char tmp[1024];
    DWORD n = GetTempPathA((DWORD)sizeof(tmp), tmp);
    if (n == 0 || n >= sizeof(tmp)) return -1;
    char path[1200];
    snprintf(path, sizeof(path), "%sbsh_roots_%lu.pem", tmp, (unsigned long)GetCurrentProcessId());
    if (hub_win_root_pem_write(path) <= 0) return -1;
    if ((I32)strlen(path) + 1 > cap) { remove(path); return -1; }
    strcpy(out, path);
    return 1;
#else
    const char *p = "/etc/ssl/certs/ca-certificates.crt";
    if ((I32)strlen(p) + 1 > cap) return -1;
    strcpy(out, p);
    return 0;
#endif
}

/* ================================================================
 * 网络多路复用 (Linux epoll / macOS kqueue / Windows stub)
 * ================================================================ */
#if defined(__APPLE__)
#include <sys/event.h>
#include <sys/time.h>
static inline I32 hub_sys_epoll_create1(int flags) {
    (void)flags;
    return (I32)kqueue();
}
static inline I32 hub_sys_epoll_ctl(int epfd, int op, int fd, char *event) {
    (void)epfd; (void)op; (void)fd; (void)event;
    return -1;  /* kqueue 使用 kevent 而非 epoll_ctl */
}
static inline I32 hub_sys_epoll_wait(int epfd, char *events, int maxevents, int timeout) {
    (void)epfd; (void)events; (void)maxevents; (void)timeout;
    return -1;  /* kqueue 使用 kevent 而非 epoll_wait */
}
static inline I32 hub_sys_pipe(char *fds) {
    return (I32)pipe((int *)fds);
}
static inline I64 hub_sys_lseek(int fd, I64 offset, int whence) {
    return (I64)lseek(fd, (off_t)offset, whence);
}
#elif !defined(_WIN32)
#include <sys/epoll.h>
static inline I32 hub_sys_epoll_create1(int flags) {
    return (I32)epoll_create1(flags);
}
static inline I32 hub_sys_epoll_ctl(int epfd, int op, int fd, char *event) {
    return (I32)epoll_ctl(epfd, op, fd, (struct epoll_event *)event);
}
static inline I32 hub_sys_epoll_wait(int epfd, char *events, int maxevents, int timeout) {
    return (I32)epoll_wait(epfd, (struct epoll_event *)events, maxevents, timeout);
}
static inline I32 hub_sys_pipe(char *fds) {
    return (I32)pipe((int *)fds);
}
static inline I64 hub_sys_lseek(int fd, I64 offset, int whence) {
    return (I64)lseek(fd, (off_t)offset, whence);
}
#else
static inline I32 hub_sys_epoll_create1(int flags) { (void)flags; return -1; }
static inline I32 hub_sys_epoll_ctl(int epfd, int op, int fd, char *event) { (void)epfd; (void)op; (void)fd; (void)event; return -1; }
static inline I32 hub_sys_epoll_wait(int epfd, char *events, int maxevents, int timeout) { (void)epfd; (void)events; (void)maxevents; (void)timeout; return -1; }
static inline I32 hub_sys_pipe(char *fds) { (void)fds; return -1; }
static inline I64 hub_sys_lseek(int fd, I64 offset, int whence) { (void)fd; (void)offset; (void)whence; return -1; }
#endif

/* 信号处理 (POSIX sigaction via Linux raw syscall) */
#ifndef _WIN32
#include <signal.h>
#include <sys/syscall.h>
#include <unistd.h>


#else
static inline I32 hub_sys_rt_sigaction(int signum, char *act, char *oldact, I64 sigsetsize) { (void)signum; (void)act; (void)oldact; (void)sigsetsize; return -1; }
static inline I32 hub_sys_rt_sigprocmask(int how, char *set, char *oldset, I64 sigsetsize) { (void)how; (void)set; (void)oldset; (void)sigsetsize; return -1; }
#endif

/* ================================================================
 * 内存映射
 * ================================================================ */



/* ================================================================
 * 系统信息与查询
 * ================================================================ */

/* CPU 核心数 */
#ifdef _WIN32
static inline I32 hub_cpu_count(void) {
    SYSTEM_INFO sysinfo;
    GetSystemInfo(&sysinfo);
    return (I32)sysinfo.dwNumberOfProcessors;
}
#else
static inline I32 hub_cpu_count(void) {
    long n = sysconf(_SC_NPROCESSORS_ONLN);
    return (n > 0) ? (I32)n : 1;
}
#endif

/* 页大小 */
#ifdef _WIN32
static inline I32 hub_page_size(void) {
    SYSTEM_INFO sysinfo;
    GetSystemInfo(&sysinfo);
    return (I32)sysinfo.dwPageSize;
}
#else
static inline I32 hub_page_size(void) {
    long n = sysconf(_SC_PAGESIZE);
    return (n > 0) ? (I32)n : 4096;
}
#endif

/* 进程 RSS（驻留集大小，字节）— Linux: /proc/self/statm */
static inline I64 hub_mem_rss(void) {
#ifdef _WIN32
    PROCESS_MEMORY_COUNTERS pmc;
    if (GetProcessMemoryInfo(GetCurrentProcess(), &pmc, sizeof(pmc)))
        return (I64)pmc.WorkingSetSize;
    return 0;
#else
    FILE *f = fopen("/proc/self/statm", "r");
    if (!f) return 0;
    long pages = 0;
    fscanf(f, "%ld", &pages);  /* total size in pages */
    fclose(f);
    long ps = sysconf(_SC_PAGESIZE);
    if (ps <= 0) ps = 4096;
    return (I64)pages * ps;
#endif
}

/* 进程虚拟内存总量（字节） */
static inline I64 hub_mem_total(void) {
#ifdef _WIN32
    PROCESS_MEMORY_COUNTERS pmc;
    if (GetProcessMemoryInfo(GetCurrentProcess(), &pmc, sizeof(pmc)))
        return (I64)pmc.PagefileUsage;
    return 0;
#else
    FILE *f = fopen("/proc/self/statm", "r");
    if (!f) return 0;
    long total = 0, resident = 0;
    fscanf(f, "%ld %ld", &total, &resident);
    fclose(f);
    long ps = sysconf(_SC_PAGESIZE);
    if (ps <= 0) ps = 4096;
    return (I64)total * ps;
#endif
}

/* 获取工作目录 */
static inline string hub_getcwd(void) {
    char buf[4096];
    if (getcwd(buf, sizeof(buf))) return hub_from_cstr(buf);
    return hub_from_cstr("");
}

/* 可执行文件所在目录（跨平台配置定位: JSON 配置与 bshost/bslsp 同放 bin/）
 * Linux: /proc/self/exe; macOS: _NSGetExecutablePath; 其余: argv[0] 回退 */
static inline string hub_exe_dir(void) {
    char buf[4096];
    ssize_t n = 0;
    buf[0] = '\0';
#if defined(__linux__)
    n = readlink("/proc/self/exe", buf, sizeof(buf) - 1);
#elif defined(__APPLE__)
    extern int _NSGetExecutablePath(char *bufp, unsigned int *bufsz);
    unsigned int sz = (unsigned int)sizeof(buf);
    if (_NSGetExecutablePath(buf, &sz) == 0) n = (ssize_t)strlen(buf);
#elif defined(_WIN32)
    /* ★Windows 原本只能靠下方 argv[0] 回退，而 argv[0] 可能是 `.\bin\bshost`
     * 这种相对写法 —— 拼出来的目录随 cwd 漂移。GetModuleFileNameA 给的是
     * **完整绝对路径**，与 Linux 的 /proc/self/exe 对称。
     * 这条直接影响 bshost 的 JIT：它要用本函数定位 `<root>/tcc`（TCC 的系统
     * 头与 libtcc1），路径漂了就是 `include file 'stdio.h' not found`。 */
    {
        DWORD wl = GetModuleFileNameA(NULL, buf, (DWORD)sizeof(buf));
        if (wl > 0 && (size_t)wl < sizeof(buf)) n = (ssize_t)wl;
    }
#endif
    if (n <= 0) {
        if (_bscc_argv && _bscc_argv[0]) {
            strncpy(buf, _bscc_argv[0], sizeof(buf) - 1);
            buf[sizeof(buf) - 1] = '\0';
            n = (ssize_t)strlen(buf);
        }
    }
    if (n <= 0) return hub_from_cstr(".");
    char *slash = strrchr(buf, '/');
#if defined(_WIN32)
    char *bs = strrchr(buf, '\\');
    if (bs && (!slash || bs > slash)) slash = bs;
#endif
    if (!slash) return hub_from_cstr(".");
    *slash = '\0';
    return hub_from_cstr(buf[0] ? buf : ".");
}

/* 可执行文件后缀：Windows 的 PE 加载器与 TCC 的 tcc_output_file 都按
 * 扩展名决定「可执行 vs 目标文件」，无后缀会写成 .o（见 Makefile 顶部）。
 * 默认输出名由 .bs 侧拼，平台差异收在这一个函数里，不散落到调用点。 */
static inline string hub_exe_suffix(void) {
#ifdef _WIN32
    return (string)".exe";
#else
    return (string)"";
#endif
}

/* 设置工作目录 */
static inline I32 hub_chdir(char *path) {
    return (I32)chdir(path);
}



/* ================================================================
 * 网络扩展 (DNS, HTTP辅助, setsockopt)
 * ================================================================ */

/* DNS 解析 — 获取主机名的 IP 地址 */
#ifdef _WIN32
#if defined(_WINSOCKAPI_) || defined(_WINSOCK2API_) || defined(_WINSOCK2_H)
static inline I32 hub_gethostbyname(char *name, char *buf, U64 bufsize) {
    struct addrinfo hints, *res = NULL;
    memset(&hints, 0, sizeof(hints));
    hints.ai_family = AF_INET;
    hints.ai_socktype = SOCK_STREAM;
    hub_wsa_ensure();
    int r = getaddrinfo(name, NULL, &hints, &res);
    if (r != 0) return -1;
    struct sockaddr_in *sa = (struct sockaddr_in *)res->ai_addr;
    inet_ntop(AF_INET, &sa->sin_addr, buf, (unsigned int)bufsize);
    freeaddrinfo(res);
    return 0;
}
#else
/* 同 hub_connect_timeout：内嵌 libtcc 没有 winsock.h，`struct addrinfo`
 * 只是个不完整类型（TCC 报 `unknown type size`），getaddrinfo/inet_ntop
 * 也没有声明。这里退化为「只认点分十进制」：name 本身是合法 IPv4 就原样
 * 拷贝进 buf，否则返回 -1（主机名解析不可用）。
 * ★这是**能力降级**，不是静默失败：调用方拿到 -1 会走自己的错误分支，
 *   与 DNS 真的解析失败是同一条路径。用 MinGW gcc 编译则走上面完整实现。 */
/* ★tcc 侧同名解析（2026-12-20 Windows 实测）：此前只认点分十进制 ⇒ `localhost` 解析失败
 *   （hub_tls_open("localhost",…) 在 Windows 上恒 -2/ERR_TCP，TLS 1.3 主通道门禁 3 档红）。
 *   仍走 GetProcAddress 取 ws2_32 的 gethostbyname —— tcc 内嵌头没有 winsock.h 声明，
 *   但 ws2_32.dll 已在进程里（socket 符号就来自它）。hostent 布局按 Winsock 文档自备。 */
struct bscc_hostent {
    char *h_name;
    char **h_aliases;
    short h_addrtype;
    short h_length;
    char **h_addr_list;
};
static inline I32 hub_gethostbyname(char *name, char *buf, U64 bufsize) {
    if (!name || !buf || bufsize == 0) return -1;
    unsigned a, b, c, d; char tail;
    if (sscanf(name, "%u.%u.%u.%u%c", &a, &b, &c, &d, &tail) == 4 &&
        a < 256 && b < 256 && c < 256 && d < 256) {
        size_t n = strlen(name);
        if (n + 1 > (size_t)bufsize) return -1;
        memcpy(buf, name, n + 1);
        return 0;
    }
    hub_wsa_ensure();
    {
        HMODULE h = GetModuleHandleA("ws2_32.dll");
        if (h) {
            struct bscc_hostent *(WINAPI *pgh)(const char *) =
                (struct bscc_hostent *(WINAPI *)(const char *))GetProcAddress(h, "gethostbyname");
            if (pgh) {
                struct bscc_hostent *he = pgh(name);
                if (he && he->h_addr_list && he->h_addr_list[0]) {
                    unsigned char *ip = (unsigned char *)he->h_addr_list[0];
                    int n = snprintf(buf, (size_t)bufsize, "%u.%u.%u.%u",
                                     (unsigned)ip[0], (unsigned)ip[1],
                                     (unsigned)ip[2], (unsigned)ip[3]);
                    if (n > 0 && (U64)n < bufsize) return 0;
                }
            }
        }
    }
    return -1;
}
#endif
#else
static inline I32 hub_gethostbyname(char *name, char *buf, U64 bufsize) {
    struct addrinfo hints, *res = NULL;
    memset(&hints, 0, sizeof(hints));
    hints.ai_family = AF_INET;
    hints.ai_socktype = SOCK_STREAM;
    int r = getaddrinfo(name, NULL, &hints, &res);
    if (r != 0 || !res) return -1;
    struct sockaddr_in *sa = (struct sockaddr_in *)res->ai_addr;
    inet_ntop(AF_INET, &sa->sin_addr, buf, (unsigned int)bufsize);
    freeaddrinfo(res);
    return 0;
}

/* getaddrinfo 简化版 */
#ifdef _WIN32
static inline I32 hub_resolve(char *host, char *port, char *result, U64 result_size) {
    struct addrinfo hints, *res = NULL;
    memset(&hints, 0, sizeof(hints));
    hints.ai_family = AF_INET;
    hints.ai_socktype = SOCK_STREAM;
    int r = getaddrinfo(host, port, &hints, &res);
    if (r != 0) return -1;
    struct sockaddr_in *sin = (struct sockaddr_in *)res->ai_addr;
    memcpy(result, sin, result_size < sizeof(struct sockaddr_in) ? result_size : sizeof(struct sockaddr_in));
    freeaddrinfo(res);
    return 0;
}
#else
static inline I32 hub_resolve(char *host, char *port, char *result, U64 result_size) {
    struct addrinfo hints, *res = NULL;
     memset(&hints, 0, sizeof(hints));
    hints.ai_family = AF_UNSPEC;
    hints.ai_socktype = SOCK_STREAM;
    int r = getaddrinfo(host, port, &hints, &res);
    if (r != 0 || !res) return -1;
    struct sockaddr_in *sin = (struct sockaddr_in *)res->ai_addr;
    char *buf = (char *)result;
    snprintf(buf, result_size, "%s", inet_ntoa(sin->sin_addr));
    freeaddrinfo(res);
    return 0;
}
#endif  /* 1347: #ifdef _WIN32 — hub_resolve */
#endif  /* 1319: #ifdef _WIN32 — hub_gethostbyname */

/* setsockopt */
static inline I32 hub_setsockopt(int sockfd, int level, int optname, char *optval, U32 optlen) {
    return (I32)setsockopt(sockfd, level, optname, optval, (socklen_t)optlen);
}

/* inet_addr — 字符串 IP 转网络字节序 */
static inline U32 hub_inet_addr(char *cp) {
    return (U32)inet_addr(cp);
}





/* ================================================================
 * hub_srand / hub_rand — 随机数函数包装
 * ================================================================ */

static inline void hub_srand(unsigned int seed) {
    srand(seed);
}

static inline int hub_rand(void) {
    return rand();
}

/* ================================================================
 * hub_fseek / hub_fprintf — 文件操作包装
 * ================================================================ */

static inline I32 hub_fseek(FileHandle f, I64 offset, I32 whence) {
    if (!f) return -1;
    return (I32)fseek((FILE*)f, offset, whence);
}

static inline I32 hub_fprintf(FileHandle f, char *fmt, ...) {
    if (!f) return -1;
    va_list args;
    va_start(args, fmt);
    I32 r = (I32)vfprintf((FILE*)f, fmt, args);
    va_end(args);
    return r;
}

/* ---- 长任务进度/取消回调 ----
 * 本仓库内置 TCC 对「struct 成员是函数指针」的 f.call(...) 调用会生成
 * 错误代码并触发 0xC0000005（实测 .temp/tcc_fnptr.c 最小复现）；
 * 而纯 typedef 函数指针调用正常。因此回调经纯函数指针槽注册，不用 view 承载。 */
typedef int (*bs_progress_fn)(int cur, int total, char *msg);
static bs_progress_fn bs_progress_hook = NULL;
static inline void hub_progress_set(Ptr cb) {
    bs_progress_hook = (bs_progress_fn)cb;
}
static inline int hub_progress_call(int cur, int total, char *msg) {
    return bs_progress_hook ? bs_progress_hook(cur, total, msg) : 0;
}

/* ================================================================
 * 宏别名已移除.
 * codegen 直接输出 hub_* 名称, 不再需要宏重定向.
 * 所有 runtime 函数统一使用 hub_ 前缀, 唯一来源.
 * ================================================================ */

/* ================================================================
 * BS 辅助函数 — 供 BS 生成的 C 代码使用
 * ================================================================ */

/* Helper for BS-generated code: call a function pointer stored as Ptr */
static inline void hub_ptr_call(Ptr fn) {
    if (fn) {
        ((void (*)(void))fn)();
    }
}

/* Helper for BS-generated code: call a function pointer with one Ptr arg, returns Ptr */
static inline Ptr hub_ptr_call1(Ptr fn, Ptr arg) {
    if (!fn) return NULL;
    return ((Ptr(*)(char *))fn)(arg);
}

/* FS helpers for lib/fs/fs.bs */
#ifdef _WIN32
#include <io.h>
#include <direct.h>
#else
#include <sys/stat.h>
#include <dirent.h>
#endif

static inline I32 hub_stat(const char* path, Ptr buf) {
#ifdef _WIN32
    struct _stat st;
    int ret = _stat(bscc_w_path(path), &st);
#else
    struct stat st;
    int ret = stat(path, &st);
#endif
    if (ret != 0) return ret;
    memcpy(buf, &st, sizeof(st));
    return 0;
}

/* Platform-independent stat field accessors */
static inline I64 hub_stat_get_size(Ptr buf) {
#ifdef _WIN32
    return (I64)((struct _stat*)buf)->st_size;
#else
    return (I64)((struct stat*)buf)->st_size;
#endif
}
static inline U32 hub_stat_get_mode(Ptr buf) {
#ifdef _WIN32
    return (U32)((struct _stat*)buf)->st_mode;
#else
    return (U32)((struct stat*)buf)->st_mode;
#endif
}
static inline I64 hub_stat_get_mtime(Ptr buf) {
#ifdef _WIN32
    return (I64)((struct _stat*)buf)->st_mtime;
#elif defined(__APPLE__) || defined(__FreeBSD__) || defined(__NetBSD__) || defined(__OpenBSD__)
    return (I64)((struct stat*)buf)->st_mtimespec.tv_sec;
#else
    return (I64)((struct stat*)buf)->st_mtim.tv_sec;
#endif
}

/* ----------------------------------------------------------------
 * hub_secure_random：从内核 CSPRNG 取 n 字节填进 p
 * ----------------------------------------------------------------
 * 2026-11-14（§291 底层请求单落地）：TLS 熵源此前只有 /dev/urandom 一条路，
 * Windows 上这个设备文件不存在 ⇒ `hub_tls_rand` 必败，整个 TLS 家族门禁
 * 在本机连环假红。Windows 走 RtlGenRandom（advapi32 的 SystemFunction036）：
 * **运行期 LoadLibrary 取址**，不给链接线加依赖 —— tcc 的 lib 集里没有
 * bcrypt/advapi32 的 .def，静态导入会同时断 JIT 与 AOT 两条路。
 * unix 保持逐次 fopen("/dev/urandom")，与 hub_tls_rand 原实现的口径逐条
 * 对应（读不满即败、不缓存 fd、绝不回退别的来源）。
 * 返回 0 = 填好；-1 = 入参不合法或取不到（**不碰 p**，失败清零是调用方的职责）。
 */
static inline I32 hub_secure_random(unsigned char *p, I32 n) {
    if (!p || n <= 0) return -1;
#ifdef _WIN32
    static unsigned char (WINAPI *fn)(void *, unsigned long) = NULL;
    static int done = 0;
    if (!done) {
        HMODULE h = LoadLibraryA("advapi32.dll");
        if (h) fn = (unsigned char (WINAPI *)(void *, unsigned long))
                    GetProcAddress(h, "SystemFunction036");
        done = 1;
    }
    if (!fn) return -1;
    if (!fn(p, (unsigned long)n)) return -1;
    return 0;
#else
    FILE *f = fopen("/dev/urandom", "rb");
    if (!f) return -1;
    {
        size_t got = fread(p, 1, (size_t)n, f);
        fclose(f);
        if (got != (size_t)n) return -1;
    }
    return 0;
#endif
}

/* ----------------------------------------------------------------
 * hub_realpath：把路径解析成**去掉全部符号链接**的绝对路径
 * ----------------------------------------------------------------
 *
 * 为什么要有它（2026-09-30）：工作区围栏此前是**纯字符串**判定
 * （`tool_path_resolve_into` 逐段消掉 `.`/`..` 再前缀比对），而文件系统上
 * 「区内一个软链指向区外」是完全合法的 —— 字符串判定看不出这件事。
 * 实测：在工作区里建 `link -> /tmp/bsh_out`，让 write 工具写 `link/pwned.txt`，
 * 工具返回 ok=1、围栏放行，文件真的落在**区外** `/tmp/bsh_out/pwned.txt`。
 *
 * 语义：成功返回写入的字节数（含结尾 NUL），失败返回 -1，**不碰 buf**。
 * POSIX 走 `realpath()`；Windows 走 `_fullpath()` —— 后者只补成绝对路径，
 * **不解析符号链接**，所以这一格的防线在 Windows 上弱一档（注释里写明，
 * 不假装两平台一样强）。
 *
 * **`cap` 的前置条件**：`cap` 必须 ≥ `PATH_MAX`（Windows 下 ≥ `_MAX_PATH`）。
 * glibc 的 `realpath(path, buf)` 在 `buf != NULL` 时**要求**缓冲区至少 `PATH_MAX`，
 * 传小了是未定义行为（实测会截断或直接崩）。这条要求放在函数里判，
 * 免得调用方拿一个正常大小的缓冲区（如 4 KB）来调 —— 那会变成一个
 * 「随平台与路径长度时灵时不灵」的洞，比直接失败坏得多。
 */
#define HUB_REALPATH_ERR_ARG   (-1)
#define HUB_REALPATH_ERR_SMALL (-2)   /* 缓冲区小于本平台的 PATH_MAX */

static inline I32 hub_realpath(const char *path, char *buf, I32 cap) {
    if (!path || !buf) return HUB_REALPATH_ERR_ARG;
#ifdef _WIN32
    if (cap < _MAX_PATH) return HUB_REALPATH_ERR_SMALL;
    /* ★走 bscc_w_path：POSIX `/tmp/...` 被其余 FS 包装器（fopen/mkdir/stat…）映射到
     * %TEMP%，而 realpath 此前不映射 ⇒ 围栏拿 `/tmp/ws`（解析成 E:\\tmp\\ws）与真落盘目录
     * （%TEMP%\\ws）比，判成 NOROOT/越界，`/tmp` 工作区的工具调用（agent_anim 等）全失败
     * （2026-12-20 Windows 实测）。realpath 必须与写入侧同口径。 */
    if (_fullpath(buf, bscc_w_path(path), cap) == NULL) return HUB_REALPATH_ERR_ARG;
#else
    /* 缓冲不够时**单独报一个码**而不是混进 -1：某些平台（如把 PATH_MAX 配到
     * 8192 的构建）会让调用方按 4096 申请的缓冲永远不够，于是每一次路径判定都
     * 失败 —— 若与「解析不出来」共用一个码，症状是「所有写入莫名其妙被围栏拒了」，
     * 排查方向会完全跑偏。这个码让 BS 侧能把它报成「平台缓冲上限与常量不符」。 */
    if (cap < PATH_MAX) return HUB_REALPATH_ERR_SMALL;
    /* 带 buf 的 realpath 失败时返回 NULL 且不写入 buf —— 与上面「失败不碰 buf」
     * 的约定天然一致，不需要调用方再判一次。 */
    if (realpath(path, buf) == NULL) return HUB_REALPATH_ERR_ARG;
#endif
    return (I32)strlen(buf);
}

/* Platform-independent signal wrapper */
static inline I32 hub_bsd_signal(I32 sig, Ptr handler) {
    signal(sig, (void(*)(int))handler);
    return 0;
}

/* Platform-independent sigprocmask (POSIX only) */
#ifndef _WIN32
static inline I32 hub_bsd_sigprocmask(I32 how, I32 sig) {
    sigset_t mask;
    sigemptyset(&mask);
    sigaddset(&mask, sig);
    return sigprocmask(how, &mask, NULL);
}
#else
static inline I32 hub_bsd_sigprocmask(I32 how, I32 sig) {
    (void)how; (void)sig; return -1;
}
#endif

static inline Bool hub_isatty(I32 fd) {
#ifdef _WIN32
    return (_isatty(fd) != 0) ? (Bool)1 : (Bool)0;
#else
    return (isatty(fd) != 0) ? (Bool)1 : (Bool)0;
#endif
}

/* Platform-independent terminal raw mode (POSIX only) */
#ifndef _WIN32
static inline I32 hub_termios_raw_mode(I32 fd, Ptr save_buf) {
    struct termios tio;
    if (tcgetattr(fd, &tio) != 0) return -1;
    if (save_buf) memcpy(save_buf, &tio, sizeof(tio));
    struct termios raw = tio;
    raw.c_iflag &= ~(IGNBRK | BRKINT | PARMRK | ISTRIP | INLCR | IGNCR | ICRNL | IXON);
    raw.c_oflag &= ~OPOST;
    raw.c_lflag &= ~(ECHO | ECHONL | ICANON | ISIG | IEXTEN);
    raw.c_cflag &= ~(CSIZE | PARENB);
    raw.c_cflag |= CS8;
    raw.c_cc[VMIN] = 1;
    raw.c_cc[VTIME] = 0;
    return tcsetattr(fd, TCSANOW, &raw);
}
static inline I32 hub_termios_restore(I32 fd, Ptr save_buf) {
    if (!save_buf) return -1;
    struct termios *tio = (struct termios*)save_buf;
    return tcsetattr(fd, TCSANOW, tio);
}
static inline void hub_term_set_raw(void) {
    static char save_buf[sizeof(struct termios)];
    hub_termios_raw_mode(0, save_buf);
}
#else
static inline I32 hub_termios_raw_mode(I32 fd, Ptr save_buf) {
    (void)fd; (void)save_buf; return -1;
}
static inline I32 hub_termios_restore(I32 fd, Ptr save_buf) {
    (void)fd; (void)save_buf; return -1;
}
static inline void hub_term_set_raw(void) {}
#endif
static inline I32 hub_termios_set_baud(I32 fd, I32 baud_code) {
#ifdef _WIN32
    DCB dcb;
    HANDLE h = (HANDLE)_get_osfhandle(fd);
    GetCommState(h, &dcb);
    dcb.BaudRate = baud_code;
    SetCommState(h, &dcb);
    return 0;
#else
    struct termios tio;
    tcgetattr(fd, &tio);
    cfsetispeed(&tio, baud_code);
    cfsetospeed(&tio, baud_code);
    tcsetattr(fd, TCSANOW, &tio);
    return 0;
#endif
}

/* 声明（非定义）：实际定义由 lib/ui/term.bs 提供。
   若在此处保留 static inline 定义，导入 term.bs 的程序会因
   “同一翻译单元内重复定义”而编译失败（见 testbscc158）。 */
void hub_term_restore(void);

static inline I32 hub_rename(const char* old_path, const char* new_path) {
#ifdef _WIN32
    {
        /* 先取两个独立槽位再调 Win32：连续调用共享同一槽的辅助函数会互相覆盖 */
        const wchar_t *wo = bscc_w_wpath(old_path);
        const wchar_t *wn = bscc_w_wpath(new_path);
        /* MOVEFILE_REPLACE_EXISTING(1) | MOVEFILE_WRITE_THROUGH(8)：与 POSIX rename
           一致地原子覆盖目标；MSVCRT _wrename 在目标已存在时直接失败。 */
        if (wo && wn) return MoveFileExW(wo, wn, 0x1 | 0x8) ? 0 : -1;
    }
#endif
    return rename(bscc_w_path(old_path), bscc_w_path(new_path));
}

#ifdef _WIN32
/* ---- 目录遍历：直接用 Win32 FindFirstFile/FindNextFile ----
 * 原实现走 `_findfirst/_findnext`，有两个问题：
 *   1. `_findfirst(pattern, NULL)` 把「结果结构」传 NULL —— 那么**第一项永久丢失**，
 *      任何目录都会少第一个条目（MSVC 文档要求非 NULL）。Linux 分支用的是
 *      opendir/readdir，不丢项 ⇒ 同一段 .bs 在两个平台遍历出的条目数不同。
 *   2. 它的结构体类型靠 io.h 里一组 `#define _finddata_t _finddata32_t |
 *      _finddata64i32_t` 别名。这套别名在 MinGW 与 TCC 自带的 io.h 之间不一致，
 *      TCC 下直接 `_finddata64i32_t undeclared` —— 编译就过不去。
 * FindFirstFileA/FindNextFileA 是 windows.h 的稳定 API，两个编译器一模一样，
 * 顺带把「第一项丢失」也修了（与 Linux 分支语义对齐）。 */
typedef struct {
    HANDLE h;
    WIN32_FIND_DATAA d;
    int pending;    /* FindFirstFile 已带回第一项，等第一次 readdir 取走 */
    char *name;     /* 最近一次 readdir 的名字（下一次 readdir/closedir 前有效） */
    int isdir;      /* 与 name 同生命周期；hub_dir_is_dir 由此读出 */
} BsccDirIter;

static inline Ptr hub_opendir(const char* path) {
    char pattern[4096];
    int n = snprintf(pattern, sizeof(pattern), "%s\\*", bscc_w_path(path));
    if (n <= 0 || (size_t)n >= sizeof(pattern)) return NULL;
    BsccDirIter *it = (BsccDirIter *)malloc(sizeof(BsccDirIter));
    if (!it) return NULL;
    it->h = FindFirstFileA(pattern, &it->d);
    if (it->h == INVALID_HANDLE_VALUE) { free(it); return NULL; }
    it->pending = 1;
    it->name = NULL;
    it->isdir = 0;
    return (Ptr)it;
}

static inline Ptr hub_readdir(Ptr dir) {
    BsccDirIter *it = (BsccDirIter *)dir;
    if (!it) return NULL;
    if (it->pending) it->pending = 0;
    else if (!FindNextFileA(it->h, &it->d)) return NULL;
    /* 名字与「是不是目录」必须来自**同一项**。旧实现只回一个 strdup 的名字，
       目录标志在 Windows 上无处可取，于是 hub_dir_is_dir 恒 0（bug:
       bsagent 的代码索引只看得见顶层目录）。现在把它们一起存在迭代器里：
       返回的 ent 就是迭代器本身，hub_dir_name/hub_dir_is_dir 各自取一项，
       生命周期与 Linux 的 dirent* 相同（下一次 readdir/closedir 前有效）。
       顺带消掉旧实现每次 readdir 都 strdup 一次的泄漏。 */
    {
        size_t n = strlen(it->d.cFileName);
        char *nm = (char *)realloc(it->name, n + 1);
        if (!nm) return NULL;
        it->name = nm;
        memcpy(it->name, it->d.cFileName, n + 1);
        it->isdir = (it->d.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) ? 1 : 0;
    }
    return (Ptr)it;
}

static inline Ptr hub_dir_name(Ptr ent) {
    BsccDirIter *it = (BsccDirIter *)ent;
    return it ? (Ptr)it->name : NULL;
}

static inline I32 hub_dir_is_dir(Ptr ent) {
    BsccDirIter *it = (BsccDirIter *)ent;
    return it ? it->isdir : 0;
}

static inline void hub_closedir(Ptr dir) {
    BsccDirIter *it = (BsccDirIter *)dir;
    if (it) {
        if (it->h != INVALID_HANDLE_VALUE) FindClose(it->h);
        free(it->name);
        free(it);
    }
}
#else
static inline Ptr hub_opendir(const char* path) {
    return (Ptr)opendir(path);
}

static inline Ptr hub_readdir(Ptr dir) {
    if (!dir) return NULL;
    return (Ptr)readdir((DIR*)dir);
}

/* 读取目录项文件名（struct dirent.d_name 不在偏移 0，必须由此函数提取，切勿直接 hub_ptr_read_ptr(entry)） */
static inline Ptr hub_dir_name(Ptr ent) {
    if (!ent) return NULL;
    struct dirent *de = (struct dirent*)ent;
    return (Ptr)(de->d_name);
}

/* 判断目录项是否为子目录（基于 d_type；DT_UNKNOWN 视为非目录，避免误递归） */
static inline I32 hub_dir_is_dir(Ptr ent) {
    if (!ent) return 0;
    struct dirent *de = (struct dirent*)ent;
    if (de->d_type == DT_DIR) return 1;
    return 0;
}

static inline void hub_closedir(Ptr dir) {
    if (dir) closedir((DIR*)dir);
}
#endif

/* ================================================================
 * 共享内存 — POSIX shm 封装（需要 -lrt）
 * ================================================================ */

static inline I32 hub_sys_shm_open(char *name, I32 oflag, U32 mode) {
#ifdef _WIN32
    (void)name; (void)oflag; (void)mode; return -1;
#else
    return shm_open(name, oflag, mode);
#endif
}

static inline I32 hub_sys_ftruncate(I32 fd, I64 length) {
#ifdef _WIN32
    (void)fd; (void)length; return -1;
#else
    return ftruncate(fd, length);
#endif
}

static inline I32 hub_sys_shm_unlink(char *name) {
#ifdef _WIN32
    (void)name; return -1;
#else
    return shm_unlink(name);
#endif
}

/* ================================================================
 * libtcc 封装 — 直接链接 libtcc，避免 dlopen 问题
 * BS 编译器生成的 C 代码调用 hub_tcc_* 函数
 * 注意：仅在需要 JIT 编译时包含，普通 BS 程序不依赖 libtcc
 * ================================================================ */
#ifndef BSCC_NO_JIT

#include <libtcc.h>

static inline Ptr hub_tcc_new(void) {
    TCCState *s = tcc_new();
#ifdef _WIN32
    /* ★与 C 侧 `compile_with_tcc` 同款的 Windows 修复，但这里是 **BS 侧**
     * （bshost / bslsp 走这条）：
     * libtcc 在 Linux 上靠编译期写死的 CONFIG_TCCDIR 找到 stdio.h 与
     * libtcc1-64.a；Windows 上那个路径不存在，于是任何 JIT 都死在
     *     bscc_runtime.h:19: error: include file 'stdio.h' not found
     * 仓库自带了一整棵 TCC 运行时树（tcc/include + tcc/lib），
     * 用 hub_exe_dir()（bin/）上移一级拼出 `<root>/tcc` 指过去。
     * ★**顺序**：必须在任何 tcc_compile/tcc_set_output_type 之前调用 ——
     *   sysinclude 表是在 set_output_type 时按当时的 lib path 展开的。 */
    if (s) {
        /* TCC 运行时树的定位顺序（Windows 没有编译期 CONFIG_TCCDIR）：
         *   1. <exe_dir>/../tcc       —— 仓库布局（bin/bshost → <root>/tcc）
         *   2. $BSCC_TCC              —— 与 C 引导器同一个覆盖口
         *   3. <cwd>/tcc              —— 产物被复制到别处时（定点门禁的 bshost2）
         * 第 3 条是「把 bshost 复制出去再自举」能跑通的关键：此时 exe_dir
         * 已经不再是 bin/，而 cwd 通常仍是项目根。 */
        char tcc_dir[4096];
        char cand[4096];
        char probe[4096];
        const char *exed = hub_exe_dir();
        const char *cwd = hub_getcwd();
        tcc_dir[0] = '\0';
        probe[0] = '\0';
        if (exed && exed[0]) {
            snprintf(cand, sizeof(cand), "%s/../tcc", exed);
            snprintf(probe, sizeof(probe), "%s/include", cand);
        }
        if ((!probe[0] || !hub_file_exists(probe))) {
            const char *env = getenv("BSCC_TCC");
            if (env && env[0]) {
                snprintf(cand, sizeof(cand), "%s", env);
                snprintf(probe, sizeof(probe), "%s/include", cand);
            }
        }
        if ((!probe[0] || !hub_file_exists(probe)) && cwd && cwd[0]) {
            snprintf(cand, sizeof(cand), "%s/tcc", cwd);
            snprintf(probe, sizeof(probe), "%s/include", cand);
        }
        if (probe[0] && hub_file_exists(probe)) {
            snprintf(tcc_dir, sizeof(tcc_dir), "%s", cand);
            tcc_set_lib_path(s, tcc_dir);
        }
        /* libtcc.h：生成的 C 里 bscc_runtime.h 的 JIT 段要 include 它。
         * Linux 上它在 /usr/include（-ltcc 的配套头），Windows 上只有
         * `tcc/libtcc/libtcc.h` 这一份，不在任何默认搜索路径中 ——
         * 不加这条，bshost 的每一次 JIT 都死在
         *     bscc_runtime.h:2364: error: include file 'libtcc.h' not found */
        if (tcc_dir[0]) {
            char inc_dir[4096];
            snprintf(inc_dir, sizeof(inc_dir), "%s/libtcc", tcc_dir);
            if (hub_file_exists(inc_dir)) tcc_add_include_path(s, inc_dir);
        }
        /* Win32 导入库**不在这里加** —— 见 hub_tcc_set_output_type 里的说明：
         * tcc_add_library 必须在 set_output_type 之后调用才进链接列表。 */
    }
#endif
    return (Ptr)s;
}

static inline void hub_tcc_delete(Ptr s) {
    if (s) tcc_delete((TCCState*)s);
}

static inline I32 hub_tcc_set_output_type(Ptr s, I32 output_type) {
    I32 rc = (I32)tcc_set_output_type((TCCState*)s, (int)output_type);
#ifdef _WIN32
    /* ★Win32 导入库必须在这里加，**不能**在 hub_tcc_new 里加：
     * `tcc_add_library` 要在 `tcc_set_output_type` 之后调用才进入链接列表，
     * 太早调用会被静默忽略 —— 症状是路径明明设对了、def 文件明明在
     * `<root>/tcc/lib/` 下，链接仍报一串
     *     tcc: error: undefined symbol 'BeginPaint' / 'DefWindowProcA' …
     * （C 侧 compile_with_tcc 是在 tcc_compile_string 之后加的库，所以那边
     *   一直是好的；BS 侧走 hub_tcc_* 封装，加库时机跟着这条路走。） */
    tcc_add_library((TCCState*)s, "kernel32");
    tcc_add_library((TCCState*)s, "msvcrt");
    tcc_add_library((TCCState*)s, "user32");
    tcc_add_library((TCCState*)s, "gdi32");
    tcc_add_library((TCCState*)s, "ws2_32");
#endif
    return rc;
}

static inline I32 hub_tcc_add_include_path(Ptr s, const char* pathname) {
    return tcc_add_include_path((TCCState*)s, pathname);
}

static inline I32 hub_tcc_add_library(Ptr s, const char* libraryname) {
    return tcc_add_library((TCCState*)s, libraryname);
}

static inline void hub_tcc_set_options(Ptr s, const char* options) {
    tcc_set_options((TCCState*)s, options);
}

static inline I32 hub_tcc_add_file(Ptr s, const char* filename) {
    return tcc_add_file((TCCState*)s, filename);
}

static inline I32 hub_tcc_relocate(Ptr s, I32 mode) {
    return tcc_relocate((TCCState*)s, (void*)(long)mode);
}

static inline Ptr hub_tcc_get_symbol(Ptr s, const char* name) {
    return (Ptr)tcc_get_symbol((TCCState*)s, name);
}

static inline I32 hub_tcc_call_main(Ptr fn) {
    int argc = 1;
    char *argv[] = {"bsjit", NULL};
    if (!fn) return -1;
    return ((int(*)(int, char**))fn)(argc, argv);
}

/* JIT 入口包装 bs_jit_entry 为无参函数（内部自备 argv） */
static inline I32 hub_tcc_call_entry(Ptr fn) {
    if (!fn) return -1;
    return ((int(*)(void))fn)();
}



static inline I32 hub_tcc_compile_string(Ptr s, const char* buf) {
    return tcc_compile_string((TCCState*)s, buf);
}

static inline I32 hub_tcc_output_file(Ptr s, const char* filename) {
    return tcc_output_file((TCCState*)s, filename);
}

/* Windows：给 EXE 链接加 libtcc 的导入定义（.def）。
 *
 * 仓库里的 tcc/libtcc/libtcc.a 是 GNU 导入库，TCC 0.9.27 **不认**
 * （`invalid object file`）——C 侧 compile_with_tcc 早已改走 .def，BS 侧的
 * cp_libtcc_link_exe 却仍只 add_library("tcc")，于是 `bshost -o x.exe` 在
 * Windows 上解不出 tcc_new/tcc_output_file/tcc_add_symbol 等 12 个符号。
 * 这里把 C 侧那条路补到 BS 侧：先找 <exe_dir>/libtcc.def（dist 时可放这里），
 * 再找仓库布局 <exe_dir>/../tcc/libtcc/libtcc.def，最后找 <cwd>/tcc/…
 * 返回 1 = 已把 .def 加进链接；0 = 非 Windows 或找不到（调用方回退旧路径）。 */
static inline I32 hub_tcc_add_self_import(Ptr s) {
#ifdef _WIN32
    const char *exed = hub_exe_dir();
    const char *cwd = hub_getcwd();
    char p[4096];
    if (exed && exed[0]) {
        snprintf(p, sizeof(p), "%s/libtcc.def", exed);
        if (hub_file_exists(p)) { tcc_add_file((TCCState*)s, p); return 1; }
        snprintf(p, sizeof(p), "%s/../tcc/libtcc/libtcc.def", exed);
        if (hub_file_exists(p)) { tcc_add_file((TCCState*)s, p); return 1; }
    }
    if (cwd && cwd[0]) {
        snprintf(p, sizeof(p), "%s/tcc/libtcc/libtcc.def", cwd);
        if (hub_file_exists(p)) { tcc_add_file((TCCState*)s, p); return 1; }
    }
    return 0;
#else
    (void)s;
    return 0;
#endif
}

/* Windows：把 libtcc.dll 复制到产出 exe 的旁边。
 *
 * 用 .def 链接出来的是**导入表**（依赖 libtcc.dll），不是自包含 PE。bin/ 下
 * 有 dll，所以 `make bootstrap` 的产物能跑；但 bshost 的 `-o` 可以写到任意
 * 目录（定点门禁写到临时目录），那里没有 dll 就会 0xC0000135。
 * 这里做一次「缺了才补」的 sidecar 复制；Linux 无操作。
 * 失败不改变编译结果（返回 -1 只表示 sidecar 没放成），由调用方决定是否理会。 */
static inline I32 hub_deploy_libtcc_dll(const char* out_path) {
#ifdef _WIN32
    if (!out_path || !out_path[0]) return -1;
    char src[4096], dst[4096];
    const char *exed = hub_exe_dir();
    const char *cwd = hub_getcwd();
    int found = 0;
    src[0] = '\0';
    if (exed && exed[0]) {
        snprintf(src, sizeof(src), "%s/libtcc.dll", exed);
        if (hub_file_exists(src)) found = 1;
        else {
            snprintf(src, sizeof(src), "%s/../tcc/libtcc.dll", exed);
            if (hub_file_exists(src)) found = 1;
        }
    }
    if (!found && cwd && cwd[0]) {
        snprintf(src, sizeof(src), "%s/tcc/libtcc.dll", cwd);
        if (hub_file_exists(src)) found = 1;
    }
    if (!found) return -1;
    {
        int cut = -1;
        int i = 0;
        for (; out_path[i]; i++) {
            if (out_path[i] == '/' || out_path[i] == '\\') cut = i;
        }
        if (cut < 0) snprintf(dst, sizeof(dst), "%s", "libtcc.dll");
        else snprintf(dst, sizeof(dst), "%.*s/libtcc.dll", cut, out_path);
    }
    if (hub_file_exists(dst)) return 0;
    return CopyFileA(src, dst, TRUE) ? 0 : -1;
#else
    (void)out_path;
    return 0;
#endif
}

/* 把 libtcc 的 API 按**符号**登记进一个 TCCState。
 *
 * 为什么必须有它（bug.md §78.1）：宿主是用 `-ltcc` **静态**链接 libtcc 的，
 * 而产物二进制（bin/bshost / bin/bscc）都被 strip 过 —— 动态符号表里一个
 * tcc_* 都没有（实测 `nm -D bin/bshost | grep -c tcc` = 0）。于是当**被编译的
 * 那个程序自己**调用 libtcc（也就是本文件里这一族 `hub_tcc_*`）时：
 *   - libtcc 自己的 relocate 用 dlsym 找不到 `tcc_new`；
 *   - `tcc_add_file(libtcc.a)` 也救不了：静态归档只按「当前未解引用符号」拉取成员，
 *     而这里要解的**正是 libtcc 自己的 API**，属于自引用，拉不出成员。
 * 症状是任何调用 `hub_tcc_*` 的 BS 程序在 MEMORY（JIT）模式下立刻死：
 * `tcc: error: undefined symbol 'tcc_new'`（`tests/cases/pipe_exe_tool.bs` 与
 * `compile_pipe_drv.bs` 两张门禁就是因此 exit 1）。
 *
 * 登记**宿主自己那份**的地址，顺带消掉「进程里两份 libtcc」这件更糟的事：
 * 全进程只有一份 libtcc 状态。
 *
 * 只登记这 **12** 个：把本文件里**裸调用**的 libtcc 函数全部登记，即
 * `grep -oE "(^|[^a-zA-Z0-9_])tcc_[a-z_]+\(" bscc_runtime.h | grep -oE "tcc_[a-z_]+" | sort -u`
 * 出来的那一打（**排除** `hub_tcc_*` 那一族包装 —— 那是子串匹配的假阳性）。
 * 每一项都对着 `/usr/include/libtcc.h` 核过「有没有这个名字」。
 * `hub_tcc_call_main` / `hub_tcc_call_entry` **不在内** ——
 * 它们名字里带 "tcc_" 容易被当成 libtcc API，其实是纯 BS 侧助手（直接调函数指针），
 * libtcc.h 里根本没有这两个（§78.3）。
 *
 * 幂等：重复调用只是把同一个地址再登记一遍，libtcc 允许。
 * 在 `BSCC_NO_JIT` 下不存在（TCCState 与 libtcc API 都没有）。 */
static inline void hub_tcc_register_api(Ptr s) {
    TCCState *st = (TCCState*)s;
    if (!st) return;
    tcc_add_symbol(st, "tcc_new", (void*)tcc_new);
    tcc_add_symbol(st, "tcc_delete", (void*)tcc_delete);
    /* hub_tcc_new 的 Windows 分支会调 tcc_set_lib_path；漏登记它时，
     * 任何**自己也用 libtcc** 的 BS 程序在 --jit/--run 下都会死在这一个符号上
     * （实测 bshost_failmodes：tcc: error: undefined symbol 'tcc_set_lib_path'）。
     * 这又是「12 个」清单与实现脱节的一格：清单按 grep 取，而 set_lib_path
     * 是在 Windows #ifdef 里的调用，Linux 上 grep 不到。 */
    tcc_add_symbol(st, "tcc_set_lib_path", (void*)tcc_set_lib_path);
    tcc_add_symbol(st, "tcc_set_output_type", (void*)tcc_set_output_type);
    tcc_add_symbol(st, "tcc_set_options", (void*)tcc_set_options);
    tcc_add_symbol(st, "tcc_add_include_path", (void*)tcc_add_include_path);
    tcc_add_symbol(st, "tcc_compile_string", (void*)tcc_compile_string);
    tcc_add_symbol(st, "tcc_relocate", (void*)tcc_relocate);
    tcc_add_symbol(st, "tcc_get_symbol", (void*)tcc_get_symbol);
    tcc_add_symbol(st, "tcc_output_file", (void*)tcc_output_file);
    tcc_add_symbol(st, "tcc_add_file", (void*)tcc_add_file);
    tcc_add_symbol(st, "tcc_add_library", (void*)tcc_add_library);
    /* tcc_add_symbol **自己**也要登记 —— 漏了它 symptoms 会退化成
     * `tcc: error: undefined symbol 'tcc_add_symbol'`：被编译的程序里
     * hub_tcc_register_api 这个 static inline 会被展开，于是它引用的
     * tcc_add_symbol 成了该程序的一个未解引用符号。
     * 这一条是**加了上面那个函数之后**才暴露出来的第二层
     * —— 修一层往往只是把「undefined」换成下一个 undefined，
     * 直到把这一族符号**穷举**登记完（§78.5）。 */
    tcc_add_symbol(st, "tcc_add_symbol", (void*)tcc_add_symbol);
}

#endif /* BSCC_NO_JIT */


/* ================================================================
 * RGBA → BGRA 的唯一打包口径（跨平台、无 GDI 依赖、可在 headless 测）
 * ================================================================
 * 这一格从 hub_gdi_blit_rgba 里抽出来，不是「顺手重构」：窗口这条腿在
 * Linux CI 上跑不了 GDI，若打包口径只住在 Win32 分支里，端到端门就只能
 * 目视截图 —— 那不是判据。现在 Win32 的 blit 与 headless 驱动门调同一个
 * 函数，同一条 R/B 交换 + alpha 压满的口径由逐字节断言钉住。
 *
 * src_stride 是源行距字节（hub_image 允许行对齐），不是写死的 w*4；
 * out 必须放得下 w*h*4。返回 0 成功，-1 参数不合（坏 stride 必须出声）。 */
static inline I32 hub_gdi_pack_bgra(Ptr rgba_data, I32 w, I32 h, I32 src_stride, Ptr out) {
    if (!rgba_data || !out || w <= 0 || h <= 0) return -1;
    I64 row = (I64)w * 4;
    if (row <= 0 || row > 0x7fffffffLL) return -1;
    if (src_stride < (I32)row) return -1;
    const unsigned char *src = (const unsigned char *)rgba_data;
    unsigned char *dst = (unsigned char *)out;
    for (I32 y = 0; y < h; y++) {
        const unsigned char *s = src + (I64)y * src_stride;
        unsigned char *d = dst + (I64)y * row;
        for (I32 x = 0; x < w; x++, s += 4, d += 4) {
            d[0] = s[2];  /* B = src.R */
            d[1] = s[1];  /* G */
            d[2] = s[0];  /* R = src.B */
            d[3] = 255;   /* alpha 压满：合成已在前序完成 */
        }
    }
    return 0;
}


/* ================================================================
 * 函数指针调用辅助 — 支持多参数回调
 * ================================================================ */

static inline void hub_ptr_call_ptr(Ptr fn, Ptr arg) {
    if (fn) ((void(*)(Ptr))fn)(arg);
}

static inline void hub_ptr_call_ptr_i32(Ptr fn, Ptr arg, I32 v) {
    if (fn) ((void(*)(Ptr, I32))fn)(arg, v);
}

static inline I32 hub_ptr_call_i32_ptr(Ptr fn, Ptr arg) {
    if (!fn) return 0;
    return ((I32(*)(Ptr))fn)(arg);
}

static inline void hub_ptr_call_4(Ptr fn, I32 a1, Ptr a2, I32 a3, Ptr a4) {
    if (fn) ((void(*)(I32, Ptr, I32, Ptr))fn)(a1, a2, a3, a4);
}

static inline Ptr hub_ptr_call4(Ptr fn, Ptr a1, Ptr a2, Ptr a3, Ptr a4) {
    if (fn) return ((Ptr(*)(Ptr, Ptr, Ptr, Ptr))fn)(a1, a2, a3, a4);
    return NULL;
}

static inline void hub_ptr_call_2(Ptr fn, I32 a1, Ptr a2) {
    if (fn) ((void(*)(I32, Ptr))fn)(a1, a2);
}


/* ================================================================
 * Win32 窗口系统 (Windows GUI 后端)
 * ================================================================
 * 仅在 Windows 平台编译。提供窗口注册、创建、消息循环、销毁
 * 及基本 GDI 绘图封装。BS 代码通过 extern "C" 声明调用。
 *
 * 事件回调机制：
 *   BS 代码通过 hub_win_set_event_callback 注册回调函数
 *   运行时将事件数据填充到事件缓冲区并调用回调
 *   事件缓冲区布局 (48 字节):
 *     type:   I32 @ 0   (1=paint 2=mouse_move 3=mouse_down 4=mouse_up
 *                        5=key_down 6=key_char 7=resize 8=close 9=destroy)
 *     x:      I32 @ 4   (鼠标 X / 宽度)
 *     y:      I32 @ 8   (鼠标 Y / 高度)
 *     button: I32 @ 12  (鼠标：0=left 1=right 2=middle；
 *                        键事件：修饰键位 bit0 = Shift —— 同一格，两类事件不混用)
 *     key:    I32 @ 16  (按键码 / 字符)
 *     width:  I32 @ 20  (窗口客户区宽度)
 *     height: I32 @ 24  (窗口客户区高度)
 *     hdc:    Ptr @ 32  (绘图上下文，仅 paint 事件有效)
 *     hwnd:   Ptr @ 40  (窗口句柄)
 * ================================================================ */

#ifdef _WIN32

/* 事件类型常量 */
#define XWIN_EVT_PAINT       1
#define XWIN_EVT_MOUSE_MOVE  2
#define XWIN_EVT_MOUSE_DOWN  3
#define XWIN_EVT_MOUSE_UP    4
#define XWIN_EVT_KEY_DOWN    5
#define XWIN_EVT_KEY_CHAR    6
#define XWIN_EVT_RESIZE      7
#define XWIN_EVT_CLOSE       8
#define XWIN_EVT_DESTROY     9
#define XWIN_EVT_MOUSE_WHEEL 10

/* 鼠标按键常量 */
#define XWIN_BTN_LEFT    0
#define XWIN_BTN_RIGHT   1
#define XWIN_BTN_MIDDLE  2

/* 事件缓冲区大小 */
#define XWIN_EVT_SIZE 48

/* 全局事件回调函数指针 */
static Ptr g_xwin_event_callback = NULL;

/* 设置事件回调 — fn 签名为 void(Ptr evt_buf) */
static inline void hub_win_set_event_callback(Ptr fn) {
    g_xwin_event_callback = fn;
}

/* 填充事件缓冲区公共字段 (hwnd/width/height) */
static inline void xwin_fill_common(char *buf, char *hwnd) {
    RECT rc;
    GetClientRect((HWND)hwnd, &rc);
    *(I32*)((char*)buf + 20) = (I32)(rc.right - rc.left);
    *(I32*)((char*)buf + 24) = (I32)(rc.bottom - rc.top);
    *(Ptr*)((char*)buf + 40) = (Ptr)hwnd;
}

/* 派发事件到 BS 回调 */
static inline void xwin_dispatch(I32 type, I32 x, I32 y, I32 button, I32 key, char *hdc, char *hwnd) {
    if (!g_xwin_event_callback) return;
    char buf[XWIN_EVT_SIZE];
    memset(buf, 0, sizeof(buf));
    *(I32*)(buf + 0)  = type;
    *(I32*)(buf + 4)  = x;
    *(I32*)(buf + 8)  = y;
    *(I32*)(buf + 12) = button;
    *(I32*)(buf + 16) = key;
    *(Ptr*)(buf + 32) = (Ptr)hdc;
    xwin_fill_common(buf, hwnd);
    ((void(*)(Ptr))g_xwin_event_callback)((Ptr)buf);
}

/* 默认窗口过程 — 翻译 Windows 消息为 BS 事件 */
static LRESULT CALLBACK xwin_wnd_proc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp) {
    switch (msg) {
        case WM_ERASEBKGND:
            /* 阻止系统用背景画刷擦除窗口 — 我们在 WM_PAINT 中全量绘制 PPM */
            return 1;
        case WM_PAINT: {
            PAINTSTRUCT ps;
            HDC hdc = BeginPaint(hwnd, &ps);
            xwin_dispatch(XWIN_EVT_PAINT, 0, 0, 0, 0, hdc, hwnd);
            EndPaint(hwnd, &ps);
            return 0;
        }
        case WM_MOUSEMOVE: {
            I32 x = (I32)(short)LOWORD(lp);
            I32 y = (I32)(short)HIWORD(lp);
            /* button 沿用 0/2/3（LEFT=0 是 DOWN/UP 的既有口径，这里不动）；
               「按住的键位掩码」装进 key@16（MOVE 事件的 key 格本来就空闲）——
               桥据此给 GuiEvent.pressed：拖动（pressed=1）与悬停（0）从此分得开，
               slider 拖拽与按钮悬停态都要这一格（§300）。 */
            I32 held = 0;
            if (wp & MK_LBUTTON) held = 1;
            else if (wp & MK_RBUTTON) held = 2;
            else if (wp & MK_MBUTTON) held = 4;
            I32 btn = 0;
            if (wp & MK_RBUTTON) btn = XWIN_BTN_RIGHT;
            else if (wp & MK_MBUTTON) btn = XWIN_BTN_MIDDLE;
            else if (wp & MK_LBUTTON) btn = XWIN_BTN_LEFT;
            xwin_dispatch(XWIN_EVT_MOUSE_MOVE, x, y, btn, held, NULL, hwnd);
            return 0;
        }
        case WM_LBUTTONDOWN:
            xwin_dispatch(XWIN_EVT_MOUSE_DOWN, (I32)(short)LOWORD(lp), (I32)(short)HIWORD(lp), XWIN_BTN_LEFT, 0, NULL, hwnd);
            return 0;
        case WM_RBUTTONDOWN:
            xwin_dispatch(XWIN_EVT_MOUSE_DOWN, (I32)(short)LOWORD(lp), (I32)(short)HIWORD(lp), XWIN_BTN_RIGHT, 0, NULL, hwnd);
            return 0;
        case WM_MBUTTONDOWN:
            xwin_dispatch(XWIN_EVT_MOUSE_DOWN, (I32)(short)LOWORD(lp), (I32)(short)HIWORD(lp), XWIN_BTN_MIDDLE, 0, NULL, hwnd);
            return 0;
        case WM_LBUTTONUP:
            xwin_dispatch(XWIN_EVT_MOUSE_UP, (I32)(short)LOWORD(lp), (I32)(short)HIWORD(lp), XWIN_BTN_LEFT, 0, NULL, hwnd);
            return 0;
        case WM_RBUTTONUP:
            xwin_dispatch(XWIN_EVT_MOUSE_UP, (I32)(short)LOWORD(lp), (I32)(short)HIWORD(lp), XWIN_BTN_RIGHT, 0, NULL, hwnd);
            return 0;
        case WM_MBUTTONUP:
            xwin_dispatch(XWIN_EVT_MOUSE_UP, (I32)(short)LOWORD(lp), (I32)(short)HIWORD(lp), XWIN_BTN_MIDDLE, 0, NULL, hwnd);
            return 0;
        case WM_MOUSEWHEEL: {
            /* wp 高位字 = wheel delta (WHEEL_DELTA=120), 低位字 = 修饰键 */
            /* lp = 屏幕坐标, 需要转换为客户区坐标 */
            I32 delta = (I32)(short)HIWORD(wp);
            POINT pt;
            pt.x = (LONG)(short)LOWORD(lp);
            pt.y = (LONG)(short)HIWORD(lp);
            ScreenToClient(hwnd, &pt);
            /* delta > 0 向上滚 (key 为正), delta < 0 向下滚 (key 为负) */
            xwin_dispatch(XWIN_EVT_MOUSE_WHEEL, (I32)pt.x, (I32)pt.y, 0, delta, NULL, hwnd);
            return 0;
        }
        case WM_KEYDOWN:
            /* button 那一格在键事件里空闲，装修饰键位（bit0 = Shift）。焦点环的
               Shift+Tab 要从这里来：GuiEvent 只有 btn@1 一个 8 位空闲格，
               且这一位是「方向」不是「按钮」，两类事件不会互相污染。
               取实时状态（GetKeyState）而不是从 wp/lp 反推：lp 的 bit29 是
               Alt 上下文位，Shift 要从 GetKeyState 拿才是同一把尺。 */
            xwin_dispatch(XWIN_EVT_KEY_DOWN, 0, 0,
                          (((GetKeyState(VK_SHIFT) & 0x8000) ? 1 : 0)
                           | ((GetKeyState(VK_CONTROL) & 0x8000) ? 2 : 0)
                           | ((GetKeyState(VK_MENU) & 0x8000) ? 4 : 0)),
                          (I32)wp, NULL, hwnd);
            return 0;
        case WM_CHAR:
            xwin_dispatch(XWIN_EVT_KEY_CHAR, 0, 0, 0, (I32)wp, NULL, hwnd);
            return 0;
        case WM_SIZE:
            xwin_dispatch(XWIN_EVT_RESIZE, (I32)LOWORD(lp), (I32)HIWORD(lp), 0, 0, NULL, hwnd);
            return 0;
        case WM_CLOSE:
            xwin_dispatch(XWIN_EVT_CLOSE, 0, 0, 0, 0, NULL, hwnd);
            DestroyWindow(hwnd);
            return 0;
        case WM_DESTROY:
            xwin_dispatch(XWIN_EVT_DESTROY, 0, 0, 0, 0, NULL, hwnd);
            PostQuitMessage(0);
            return 0;
        default:
            return DefWindowProcA(hwnd, msg, wp, lp);
    }
}

/* 注册窗口类 — 返回 0 成功，非 0 失败 */
static inline I32 hub_win_init(void) {
    WNDCLASSEXA wc;
    memset(&wc, 0, sizeof(wc));
    wc.cbSize = sizeof(WNDCLASSEXA);
    wc.style = CS_HREDRAW | CS_VREDRAW;
    wc.lpfnWndProc = xwin_wnd_proc;
    wc.hInstance = GetModuleHandleA(NULL);
    wc.hCursor = LoadCursorA(NULL, IDC_ARROW);
    wc.hbrBackground = NULL;  /* 不自动擦除背景，WM_PAINT 全量绘制 */
    wc.lpszClassName = "ByteStreamWindow";
    if (!RegisterClassExA(&wc)) {
        DWORD err = GetLastError();
        if (err != ERROR_CLASS_ALREADY_EXISTS) return (I32)err;
    }
    return 0;
}

/* 创建窗口 — 返回窗口句柄 (Ptr)，失败返回 null */
static inline Ptr hub_win_create(char *title, I32 w, I32 h) {
    RECT rc = { 0, 0, w, h };
    AdjustWindowRect(&rc, WS_OVERLAPPEDWINDOW, FALSE);
    I32 real_w = rc.right - rc.left;
    I32 real_h = rc.bottom - rc.top;
    HWND hwnd = CreateWindowExA(
        0,
        "ByteStreamWindow",
        title ? title : "ByteStream",
        WS_OVERLAPPEDWINDOW,
        CW_USEDEFAULT, CW_USEDEFAULT,
        real_w, real_h,
        NULL, NULL, GetModuleHandleA(NULL), NULL
    );
    return (Ptr)hwnd;
}

/* 显示窗口 */
/* 光标形状：0 箭头 / 1 I 形 / 2 手形 / 3 水平拖拽 / 4 垂直拖拽 */
static inline void hub_cursor_set(I32 kind) {
    LPCSTR id = MAKEINTRESOURCEA(32512);       /* IDC_ARROW */
    if (kind == 1) id = MAKEINTRESOURCEA(32513);   /* IDC_IBEAM */
    else if (kind == 2) id = MAKEINTRESOURCEA(32649); /* IDC_HAND */
    else if (kind == 3) id = MAKEINTRESOURCEA(32644); /* IDC_SIZEWE */
    else if (kind == 4) id = MAKEINTRESOURCEA(32645); /* IDC_SIZENS */
    SetCursor(LoadCursorA(NULL, id));
}

static inline void hub_win_show(Ptr hwnd) {
    if (!hwnd) return;
    ShowWindow((HWND)hwnd, SW_SHOWNORMAL);
    UpdateWindow((HWND)hwnd);
}

/* 触发重绘 (异步，经 WM_PAINT) */
static inline void hub_win_invalidate(Ptr hwnd) {
    if (!hwnd) return;
    InvalidateRect((HWND)hwnd, NULL, FALSE);  /* FALSE: 不擦除背景，WM_PAINT 全量绘制 */
}

/* 获取窗口客户区 DC (主动绘制用，用完必须 hub_win_release_dc) */
static inline Ptr hub_win_get_dc(Ptr hwnd) {
    if (!hwnd) return NULL;
    return (Ptr)GetDC((HWND)hwnd);
}

/* 释放 DC */
static inline void hub_win_release_dc(Ptr hwnd, Ptr hdc) {
    if (!hwnd || !hdc) return;
    ReleaseDC((HWND)hwnd, (HDC)hdc);
}

/* 销毁窗口 */
static inline void hub_win_destroy(Ptr hwnd) {
    if (!hwnd) return;
    DestroyWindow((HWND)hwnd);
}

/* 退出消息循环 */
static inline void hub_win_quit(I32 code) {
    PostQuitMessage((int)code);
}

/* 改窗口尺寸（等价于用户拖边角）——WM_SIZE 由系统补发，事件桥照常入队 */
static inline void hub_win_set_size(Ptr hwnd, I32 w, I32 h) {
    if (!hwnd || w <= 0 || h <= 0) return;
    SetWindowPos((HWND)hwnd, NULL, 0, 0, w, h, SWP_NOMOVE | SWP_NOZORDER | SWP_NOACTIVATE);
}

/* 投递一条窗口消息（自交互/自测用）。等价于系统投递 —— 走同一条 WndProc →
 * 同一条事件桥，这正是「真窗口交互」与「内存注入」的区别所在。 */
static inline void hub_win_post(Ptr hwnd, I32 msg, I32 wp, I32 lp) {
    if (!hwnd) return;
    PostMessageA((HWND)hwnd, (UINT)msg, (WPARAM)wp, (LPARAM)lp);
}

/* 客户区坐标 → 消息 lparam 用的屏幕坐标打包（y<<16 | x）。
 * 点击类消息的 lparam 本身就是客户区坐标，直接用；**滚轮**（WM_MOUSEWHEEL）
 * 的 lparam 是屏幕坐标（WndProc 里 ScreenToClient 转回来），必须经这一口合成。 */
static inline I32 hub_win_client_lparam(Ptr hwnd, I32 x, I32 y) {
    POINT pt;
    pt.x = x;
    pt.y = y;
    if (hwnd) ClientToScreen((HWND)hwnd, &pt);
    return (I32)((((U32)(pt.y & 0xFFFF)) << 16) | (U32)(pt.x & 0xFFFF));
}

/* 消息循环 — 阻塞直到窗口销毁。
 * idle_callback 可为 null；若非空则在无消息时被周期调用。
 * 返回 WM_QUIT 的退出码。 */
static inline I32 hub_win_message_loop(Ptr idle_callback) {
    MSG msg;
    while (1) {
        if (PeekMessageA(&msg, NULL, 0, 0, PM_REMOVE)) {
            if (msg.message == WM_QUIT) return (I32)msg.wParam;
            TranslateMessage(&msg);
            DispatchMessageA(&msg);
        } else {
            if (idle_callback) {
                ((void(*)(void))idle_callback)();
            } else {
                WaitMessage();
            }
        }
    }
}

/* ================================================================
 * GDI 绘图封装
 * ================================================================ */

/* 设置像素 */
static inline void hub_gdi_set_pixel(Ptr hdc, I32 x, I32 y, U8 r, U8 g, U8 b) {
    if (!hdc) return;
    SetPixel((HDC)hdc, x, y, RGB(r, g, b));
}

/* 填充矩形 */
static inline void hub_gdi_fill_rect(Ptr hdc, I32 x, I32 y, I32 w, I32 h, U8 r, U8 g, U8 b) {
    if (!hdc || w <= 0 || h <= 0) return;
    HBRUSH brush = CreateSolidBrush(RGB(r, g, b));
    RECT rc;
    rc.left = x;
    rc.top = y;
    rc.right = x + w;
    rc.bottom = y + h;
    FillRect((HDC)hdc, &rc, brush);
    DeleteObject(brush);
}

/* 绘制矩形边框 */
static inline void hub_gdi_draw_rect(Ptr hdc, I32 x, I32 y, I32 w, I32 h, U8 r, U8 g, U8 b) {
    if (!hdc || w <= 0 || h <= 0) return;
    HPEN pen = CreatePen(PS_SOLID, 1, RGB(r, g, b));
    HPEN old = (HPEN)SelectObject((HDC)hdc, pen);
    HBRUSH brush = (HBRUSH)GetStockObject(NULL_BRUSH);
    HBRUSH old_b = (HBRUSH)SelectObject((HDC)hdc, brush);
    Rectangle((HDC)hdc, x, y, x + w, y + h);
    SelectObject((HDC)hdc, old);
    SelectObject((HDC)hdc, old_b);
    DeleteObject(pen);
}

/* 绘制直线 */
static inline void hub_gdi_draw_line(Ptr hdc, I32 x1, I32 y1, I32 x2, I32 y2, U8 r, U8 g, U8 b) {
    if (!hdc) return;
    HPEN pen = CreatePen(PS_SOLID, 1, RGB(r, g, b));
    HPEN old = (HPEN)SelectObject((HDC)hdc, pen);
    MoveToEx((HDC)hdc, x1, y1, NULL);
    LineTo((HDC)hdc, x2, y2);
    SelectObject((HDC)hdc, old);
    DeleteObject(pen);
}

/* 绘制文本 (使用默认字体) */
static inline void hub_gdi_draw_text(Ptr hdc, I32 x, I32 y, char *text, U8 r, U8 g, U8 b) {
    if (!hdc || !text) return;
    COLORREF old_fg = SetTextColor((HDC)hdc, RGB(r, g, b));
    COLORREF old_bg = SetBkColor((HDC)hdc, RGB(255, 255, 255));
    SetBkMode((HDC)hdc, TRANSPARENT);
    SIZE sz;
    GetTextExtentPoint32A((HDC)hdc, text, (int)strlen(text), &sz);
    TextOutA((HDC)hdc, x, y, text, (int)strlen(text));
    (void)old_bg;
    (void)old_fg;
    (void)sz;
}

/* 绘制文本 (指定背景色) */
static inline void hub_gdi_draw_text_bg(Ptr hdc, I32 x, I32 y, char *text, U8 fr, U8 fg, U8 fb, U8 br, U8 bg, U8 bb) {
    if (!hdc || !text) return;
    SetTextColor((HDC)hdc, RGB(fr, fg, fb));
    SetBkColor((HDC)hdc, RGB(br, bg, bb));
    SetBkMode((HDC)hdc, OPAQUE);
    TextOutA((HDC)hdc, x, y, text, (int)strlen(text));
}

/* 获取窗口客户区尺寸 */
static inline void hub_win_get_client_size(Ptr hwnd, I32 *w, I32 *h) {
    if (!hwnd) { if (w) *w = 0; if (h) *h = 0; return; }
    RECT rc;
    GetClientRect((HWND)hwnd, &rc);
    if (w) *w = (I32)(rc.right - rc.left);
    if (h) *h = (I32)(rc.bottom - rc.top);
}

/* 设置窗口标题 */
static inline void hub_win_set_title(Ptr hwnd, char *title) {
    if (!hwnd || !title) return;
    SetWindowTextA((HWND)hwnd, title);
}

/* 将 RGB 像素数据 (PPM 格式: R,G,B,R,G,B,...) 拷贝到 GDI 设备上下文。
 * 自动交换 R/B 通道以匹配 Windows DIB 的 BGR 字节序。
 * 使用 StretchDIBits 实现高效整块复制。 */
static inline void hub_gdi_blit_rgb(Ptr hdc, I32 dst_x, I32 dst_y, I32 w, I32 h, Ptr rgb_data) {
    if (!hdc || !rgb_data || w <= 0 || h <= 0) return;
    U8 *src = (U8*)rgb_data;
    /* 24bpp BI_RGB 的每行按 DWORD 对齐：`w=1` 时 GDI 每行读 4 字节，
     * 而旧缓冲每行只有 3 字节 ⇒ SetDIBitsToDevice 越界读（h 行累计最多 3*(h-1)）。
     * 行距现算并带整数溢出闸，缓冲按 stride*h 而不是 w*h*3 分配。 */
    long long stride64 = ((long long)w * 3 + 3) / 4 * 4;
    long long need64 = stride64 * h;
    if (need64 <= 0 || need64 > 1073741824LL) return;
    I32 need = (I32)need64;
    /* 预分配转换缓冲 (按需扩展，避免每帧 malloc/free) */
    static U8 *s_bgr_buf = NULL;
    static I32 s_bgr_cap = 0;
    if (need > s_bgr_cap) {
        if (s_bgr_buf) free(s_bgr_buf);
        s_bgr_buf = (U8*)malloc((unsigned long long)need);
        s_bgr_cap = need;
        if (!s_bgr_buf) { s_bgr_cap = 0; return; }
    }
    U8 *tmp = s_bgr_buf;
    for (I32 y = 0; y < h; y++) {
        U8 *dst_row = tmp + (I32)((long long)y * stride64);
        U8 *src_row = src + (I32)((long long)y * w * 3);
        for (I32 x = 0; x < w; x++) {
            dst_row[x * 3 + 0] = src_row[x * 3 + 2];  /* B = src.R */
            dst_row[x * 3 + 1] = src_row[x * 3 + 1];  /* G = src.G */
            dst_row[x * 3 + 2] = src_row[x * 3 + 0];  /* R = src.B */
        }
        /* 补齐字节清 0：DIB 读取整行，未写的 pad 字节不能是上一帧残留。 */
        for (I32 k = w * 3; k < stride64; k++) dst_row[k] = 0;
    }
    BITMAPINFO bi;
    memset(&bi, 0, sizeof(bi));
    bi.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
    bi.bmiHeader.biWidth = w;
    bi.bmiHeader.biHeight = -h;  /* 负值 = 自顶向下 */
    bi.bmiHeader.biPlanes = 1;
    bi.bmiHeader.biBitCount = 24;
    bi.bmiHeader.biCompression = BI_RGB;
    /* 双缓冲: 先画到内存DC，再 BitBlt 到窗口DC (原子操作，彻底消除闪烁) */
    HDC win_dc = (HDC)hdc;
    HDC mem_dc = CreateCompatibleDC(win_dc);
    HBITMAP mem_bmp = CreateCompatibleBitmap(win_dc, w, h);
    HBITMAP old_bmp = (HBITMAP)SelectObject(mem_dc, mem_bmp);
    SetDIBitsToDevice(mem_dc, dst_x, dst_y, w, h, 0, 0, 0, h, tmp, &bi, DIB_RGB_COLORS);
    BitBlt(win_dc, dst_x, dst_y, w, h, mem_dc, dst_x, dst_y, SRCCOPY);
    SelectObject(mem_dc, old_bmp);
    DeleteObject(mem_bmp);
    DeleteDC(mem_dc);
}

/* 将 RGBA 像素数据 (R,G,B,A 每像素 4 字节) 拷贝到 GDI 设备上下文（§293 GUI 后端）。
 * 与 hub_gdi_blit_rgb 同一双缓冲路径，多两件事：R/B 交换 + **把 alpha 压到不透明**。
 * 压法不是乘进 RGB（GDI 32bpp DIB 的 alpha 通道交给驱动时语义不定，classic GDI
 * 假定 alpha=255 才是「实色」）—— 而 GUI 表面的合成在 hub_image 一侧**早已完成**
 * （前序树形合成：父先铺底、子后叠上），到 blit 这一格不存在「还要再混一次窗底」的事；
 * 真把 alpha 当混合权重，半透明格会与屏幕底色相乘，等于每帧偷偷重合成一次。
 *
 * src_stride 由调用方给（后端快照是紧致的 w*4，但口径不该在这里偷偷假设）。
 * 旧版把 mem_dc 的 BitBlt **源点**写成 dst_x/dst_y，dst 非零时整帧偏一段 ——
 * 现在 DIB 永远落在 mem_dc 的 (0,0)，BitBlt 的源点也就是 (0,0)，只有目标点
 * 跟 dst 走；这两点必须同源，否则「整体偏移」又回来了。 */
static inline void hub_gdi_blit_rgba(Ptr hdc, I32 dst_x, I32 dst_y, I32 w, I32 h, Ptr rgba_data, I32 src_stride) {
    if (!hdc || !rgba_data || w <= 0 || h <= 0) return;
    I64 need64 = (I64)w * (I64)h * 4;
    if (need64 <= 0 || need64 > 0x7fffffffLL) return;
    I32 need = (I32)need64;
    static U8 *s_bgra_buf = NULL;
    static I32 s_bgra_cap = 0;
    if (need > s_bgra_cap) {
        if (s_bgra_buf) free(s_bgra_buf);
        s_bgra_buf = (U8*)malloc((unsigned long long)need);
        s_bgra_cap = need;
        if (!s_bgra_buf) { s_bgra_cap = 0; return; }
    }
    U8 *tmp = s_bgra_buf;
    if (hub_gdi_pack_bgra(rgba_data, w, h, src_stride, tmp) != 0) return;
    BITMAPINFO bi;
    memset(&bi, 0, sizeof(bi));
    bi.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
    bi.bmiHeader.biWidth = w;
    bi.bmiHeader.biHeight = -h;  /* 负值 = 自顶向下 */
    bi.bmiHeader.biPlanes = 1;
    bi.bmiHeader.biBitCount = 32;
    bi.bmiHeader.biCompression = BI_RGB;
    /* 双缓冲: 先画到内存DC，再 BitBlt 到窗口DC (原子操作，彻底消除闪烁) */
    HDC win_dc = (HDC)hdc;
    HDC mem_dc = CreateCompatibleDC(win_dc);
    HBITMAP mem_bmp = CreateCompatibleBitmap(win_dc, w, h);
    HBITMAP old_bmp = (HBITMAP)SelectObject(mem_dc, mem_bmp);
    SetDIBitsToDevice(mem_dc, 0, 0, w, h, 0, 0, 0, h, tmp, &bi, DIB_RGB_COLORS);
    BitBlt(win_dc, dst_x, dst_y, w, h, mem_dc, 0, 0, SRCCOPY);
    SelectObject(mem_dc, old_bmp);
    DeleteObject(mem_bmp);
    DeleteDC(mem_dc);
}

#else
/* 非 Windows 平台 — 把 hub_win_* 落在已有的 X11 真窗口上（不是内存注入）。
 * 为什么必须有这一层：此前非 Windows 的 hub_win_init 恒回 -1，于是 `gui_demo
 * --window --selfplay` 在 Linux 永远装配失败，第 34 道门在本机连基线都不绿。
 * 这里复用 gui_backend 已用的 X11 显示/画布/事件泵：窗口是真实 X 窗口，
 * 自投递消息仍走同一条 x11_evt_cb → bev_on_win_event → gui_app_route 链。
 * 没有 DISPLAY / libX11 时 hub_win_init 仍诚实失败，不假装开窗。 */
#define BS_XWIN_QCAP 256
static I32 bs_xwin_q[BS_XWIN_QCAP][4];
static I32 bs_xwin_qh = 0, bs_xwin_qt = 0, bs_xwin_qn = 0;
static I32 bs_xwin_quit_code = 0, bs_xwin_quit_set = 0;

static inline I32 hub_win_init(void) { return hub_x11_init() == 0 ? 0 : -1; }

static inline Ptr hub_win_create(char *title, I32 w, I32 h) {
    return hub_x11_create_window(title, w, h);
}

static inline void hub_win_show(Ptr hwnd) { (void)hwnd; }  /* create 已 MapWindow */

/* 提交走 PAINT 回调：hdc@32 是 X11 的 BGRA 画布，回调填完当场 XPutImage。
 * 不直贴表面，前后端仍只有一次 present。 */
static inline void hub_win_invalidate(Ptr hwnd) {
    if (!hwnd || !g_x11_dpy) return;
    hub_x11_dispatch(1, 0, 0, 0, 0, g_x11_w, g_x11_h);
    bs_x11_present_pix();
}

static inline Ptr hub_win_get_dc(Ptr hwnd) { (void)hwnd; return (Ptr)g_x11_pix; }
static inline void hub_win_release_dc(Ptr hwnd, Ptr hdc) { (void)hwnd; (void)hdc; }

static inline void hub_win_destroy(Ptr hwnd) {
    if (!hwnd) return;
    hub_x11_close();
    bs_xwin_qh = 0; bs_xwin_qt = 0; bs_xwin_qn = 0;
    bs_xwin_quit_code = 0; bs_xwin_quit_set = 0;
}

static inline void hub_win_quit(I32 code) { bs_xwin_quit_code = code; bs_xwin_quit_set = 1; }

static inline void hub_win_set_size(Ptr hwnd, I32 w, I32 h) {
    (void)hwnd;
    hub_x11_resize(w, h);   /* ConfigureNotify → RESIZE + PAINT，事件桥照常入队 */
}

/* 自投递：Win32 消息号原样收进队列，泵里翻译成 X11 事件桥的 t/x/y/btn/key。
 * PostMessage 与真实设备事件从此共用 x11_evt_cb，不是绕过事件路径改状态。 */
static inline void hub_win_post(Ptr hwnd, I32 msg, I32 wp, I32 lp) {
    (void)hwnd;
    if (bs_xwin_qn >= BS_XWIN_QCAP) return;
    bs_xwin_q[bs_xwin_qt][0] = msg;
    bs_xwin_q[bs_xwin_qt][1] = wp;
    bs_xwin_q[bs_xwin_qt][2] = lp;
    bs_xwin_q[bs_xwin_qt][3] = 0;
    bs_xwin_qt = (bs_xwin_qt + 1) % BS_XWIN_QCAP;
    bs_xwin_qn = bs_xwin_qn + 1;
}

static inline void hub_win_set_event_callback(Ptr fn) { hub_x11_set_event_callback(fn); }

static inline I32 hub_win_message_loop(Ptr idle_callback) {
    while (!bs_xwin_quit_set && !g_x11_should_close && g_x11_dpy) {
        I32 got = 0;
        if (bs_xwin_qn > 0) {
            I32 msg = bs_xwin_q[bs_xwin_qh][0];
            I32 wp = bs_xwin_q[bs_xwin_qh][1];
            I32 lp = bs_xwin_q[bs_xwin_qh][2];
            I32 x = lp & 0xFFFF;
            I32 y = (lp >> 16) & 0xFFFF;
            bs_xwin_qh = (bs_xwin_qh + 1) % BS_XWIN_QCAP;
            bs_xwin_qn = bs_xwin_qn - 1;
            if (msg == 0x0200) {           /* WM_MOUSEMOVE：wp 是按键掩码 */
                I32 btn = (wp & 1) ? 0 : ((wp & 2) ? 1 : ((wp & 4) ? 2 : 0));
                hub_x11_dispatch(2, x, y, btn, wp, g_x11_w, g_x11_h);
            } else if (msg == 0x0201) {    /* LBUTTONDOWN */
                hub_x11_dispatch(3, x, y, 0, 0, g_x11_w, g_x11_h);
            } else if (msg == 0x0202) {    /* LBUTTONUP */
                hub_x11_dispatch(4, x, y, 0, 0, g_x11_w, g_x11_h);
            } else if (msg == 0x020A) {    /* MOUSEWHEEL：wp 高位 = delta */
                I32 delta = (I32)(short)(unsigned short)((wp >> 16) & 0xFFFF);
                hub_x11_dispatch(10, x, y, 0, delta, g_x11_w, g_x11_h);
            } else if (msg == 0x0100) {    /* KEYDOWN：btn@12 借作 Shift 位 */
                hub_x11_dispatch(5, 0, 0, (wp == 16) ? 1 : 0, wp, g_x11_w, g_x11_h);
            } else if (msg == 0x0102) {    /* CHAR */
                hub_x11_dispatch(6, 0, 0, 0, wp, g_x11_w, g_x11_h);
            } else if (msg == 0x000F) {    /* PAINT */
                hub_win_invalidate((Ptr)g_x11_win);
            } else if (msg == 0x0005) {    /* SIZE */
                hub_x11_dispatch(7, wp & 0xFFFF, (wp >> 16) & 0xFFFF,
                                 0, 0, g_x11_w, g_x11_h);
            } else if (msg == 0x0010) {    /* CLOSE */
                g_x11_should_close = 1;
                hub_x11_dispatch(8, 0, 0, 0, 0, g_x11_w, g_x11_h);
            }
            got = 1;
        }
        if (hub_x11_poll_event()) got = 1;
        if (!got && idle_callback) ((void (*)())idle_callback)();
        hub_sleep_us(got ? 500 : 3000);
    }
    return bs_xwin_quit_code;
}

static inline void hub_win_get_client_size(Ptr hwnd, I32 *w, I32 *h) {
    (void)hwnd;
    if (w) *w = g_x11_w;
    if (h) *h = g_x11_h;
}
static inline void hub_win_set_title(Ptr hwnd, char *title) {
    (void)hwnd; (void)title;  /* create 时已 XStoreName；改名不在自交互路径上 */
}
static inline I32 hub_win_client_lparam(Ptr hwnd, I32 x, I32 y) {
    (void)hwnd;
    return ((y & 0xFFFF) << 16) | (x & 0xFFFF);
}

/* GDI 的「DC」在 X11 这边就是那张 BGRA 画布：BS 侧 bev_on_win_event 照旧
 * fill_rect + blit_rgba，平台差异只落在写像素这几行，调用点一行不改。 */
static inline void hub_gdi_set_pixel(Ptr hdc, I32 x, I32 y, U8 r, U8 g, U8 b) {
    if (!hdc || x < 0 || y < 0 || x >= g_x11_w || y >= g_x11_h) return;
    U8 *d = (U8 *)hdc + ((unsigned long long)y * (unsigned long long)g_x11_w + (unsigned long long)x) * 4u;
    d[0] = b; d[1] = g; d[2] = r; d[3] = 255;
}
static inline void hub_gdi_fill_rect(Ptr hdc, I32 x, I32 y, I32 w, I32 h, U8 r, U8 g, U8 b) {
    if (!hdc || w <= 0 || h <= 0) return;
    I32 x0 = x < 0 ? 0 : x, y0 = y < 0 ? 0 : y;
    I32 x1 = x + w < g_x11_w ? x + w : g_x11_w;
    I32 y1 = y + h < g_x11_h ? y + h : g_x11_h;
    for (I32 yy = y0; yy < y1; yy++)
        for (I32 xx = x0; xx < x1; xx++)
            hub_gdi_set_pixel(hdc, xx, yy, r, g, b);
}
static inline void hub_gdi_draw_rect(Ptr hdc, I32 x, I32 y, I32 w, I32 h, U8 r, U8 g, U8 b) {
    if (!hdc || w <= 0 || h <= 0) return;
    hub_gdi_fill_rect(hdc, x, y, w, 1, r, g, b);
    hub_gdi_fill_rect(hdc, x, y + h - 1, w, 1, r, g, b);
    hub_gdi_fill_rect(hdc, x, y, 1, h, r, g, b);
    hub_gdi_fill_rect(hdc, x + w - 1, y, 1, h, r, g, b);
}
static inline void hub_gdi_draw_line(Ptr hdc, I32 x1, I32 y1, I32 x2, I32 y2, U8 r, U8 g, U8 b) {
    (void)hdc; (void)x1; (void)y1; (void)x2; (void)y2; (void)r; (void)g; (void)b;
}
static inline void hub_gdi_draw_text(Ptr hdc, I32 x, I32 y, char *text, U8 r, U8 g, U8 b) {
    (void)hdc; (void)x; (void)y; (void)text; (void)r; (void)g; (void)b;
}
static inline void hub_gdi_draw_text_bg(Ptr hdc, I32 x, I32 y, char *text, U8 fr, U8 fg, U8 fb, U8 br, U8 bg, U8 bb) {
    (void)hdc; (void)x; (void)y; (void)text; (void)fr; (void)fg; (void)fb; (void)br; (void)bg; (void)bb;
}
/* RGBA → BGRA，源行距照旧不从 w*4 猜（hub_image 允许行对齐） */
static inline void hub_gdi_blit_rgba(Ptr hdc, I32 dst_x, I32 dst_y, I32 w, I32 h, Ptr rgba_data, I32 src_stride) {
    if (!hdc || !rgba_data || w <= 0 || h <= 0 || src_stride < w * 4) return;
    for (I32 yy = 0; yy < h; yy++) {
        I32 dy = dst_y + yy;
        if (dy < 0 || dy >= g_x11_h) continue;
        for (I32 xx = 0; xx < w; xx++) {
            I32 dx = dst_x + xx;
            if (dx < 0 || dx >= g_x11_w) continue;
            U8 *s = (U8 *)rgba_data + (unsigned long long)yy * (unsigned long long)src_stride + (unsigned long long)xx * 4u;
            hub_gdi_set_pixel(hdc, dx, dy, s[0], s[1], s[2]);
        }
    }
}
static inline void hub_gdi_blit_rgb(Ptr hdc, I32 dst_x, I32 dst_y, I32 w, I32 h, Ptr rgb_data) {
    if (!hdc || !rgb_data || w <= 0 || h <= 0) return;
    for (I32 yy = 0; yy < h; yy++)
        for (I32 xx = 0; xx < w; xx++) {
            U8 *s = (U8 *)rgb_data + ((unsigned long long)yy * (unsigned long long)w + (unsigned long long)xx) * 3u;
            hub_gdi_set_pixel(hdc, dst_x + xx, dst_y + yy, s[0], s[1], s[2]);
        }
}

#define XWIN_EVT_PAINT       1
#define XWIN_EVT_MOUSE_MOVE  2
#define XWIN_EVT_MOUSE_DOWN  3
#define XWIN_EVT_MOUSE_UP    4
#define XWIN_EVT_KEY_DOWN    5
#define XWIN_EVT_KEY_CHAR    6
#define XWIN_EVT_RESIZE      7
#define XWIN_EVT_CLOSE       8
#define XWIN_EVT_DESTROY     9
#define XWIN_EVT_MOUSE_WHEEL 10

#define XWIN_BTN_LEFT    0
#define XWIN_BTN_RIGHT   1
#define XWIN_BTN_MIDDLE  2

#define XWIN_EVT_SIZE 48

#endif /* _WIN32 */

/* stdin（或指定 fd）上现在有没有可读字节 —— 非阻塞（§293 GUI 客户端）。
 * 真窗口的消息循环要「设备事件 + 帧输入」两个源一起泵：idle 里先问这一格，
 * 有字节才去读，没有就不读 —— 阻塞的读法会把整个消息循环卡死在等一行上。
 * Windows：stdin 是管道时 PeekNamedPipe；是控制台时 PeekNamedPipe 失败回 0
 * （控制台交互输入不归这条腿管，本函数的唯一消费者是 A2UI 帧管道）。
 * unix：poll 一次 0 超时。只支持 fd 0（stdin）。 */
static inline I32 hub_pipe_ready(I32 fd) {
#ifdef _WIN32
    /* 2026-12-20：按 fd 查句柄（_get_osfhandle），不再写死 STD_INPUT_HANDLE ——
       agent_channel 的读端是 CreatePipe 出来的匿名管道 + _open_osfhandle 的 CRT fd。 */
    HANDLE h = (fd == 0) ? GetStdHandle((DWORD)-10) : (HANDLE)_get_osfhandle(fd);
    if (!h || h == (HANDLE)(long long)-1) return 0;
    DWORD avail = 0;
    if (!PeekNamedPipe(h, NULL, 0, NULL, &avail, NULL)) return 0;
    return (I32)(avail > 0 ? 1 : 0);
#else
    struct pollfd p;
    p.fd = fd; p.events = 0x1 /*POLLIN*/; p.revents = 0;
    return (poll(&p, 1, 0) > 0) ? 1 : 0;
#endif
}

/* close 一个裸 fd（FILE* 由 hub_fclose 管；pipe 两端是裸 int）。 */
static inline I32 hub_close_fd(I32 fd) {
#ifdef _WIN32
    return (I32)_close(fd);
#else
    return (I32)close(fd);
#endif
}

/* dup2 — 把 src 复制到 dst（子进程重定向 stdin/stdout 用）。 */
static inline I32 hub_dup2(I32 src, I32 dst) {
#ifdef _WIN32
    (void)src; (void)dst; return -1;
#else
    return (I32)dup2(src, dst);
#endif
}

/* fileno — 取 FILE* 的裸 fd（子进程把 stderr 重定向到日志文件时用）。 */
static inline I32 hub_fileno(FileHandle f) {
    if (!f) return -1;
#ifdef _WIN32
    return (I32)_fileno((FILE*)f);
#else
    return (I32)fileno((FILE*)f);
#endif
}

/* fdopen — 把一个裸 fd 包成 FILE*（bs_clientgui 从 pipe fd 读帧复用 cl_read_line 那条腿）。 */
static inline Ptr hub_fdopen(I32 fd, char *mode) {
#ifdef _WIN32
    if (fd < 0) return 0;
    return (Ptr)_fdopen(fd, mode ? mode : "r");
#else
    return (Ptr)fdopen(fd, mode ? mode : "r");
#endif
}

/* setnonblock — fd 置非阻塞（事件循环里 poll 完再读，不能被 read 卡住）。 */
static inline I32 hub_fd_set_nonblock(I32 fd, I32 on) {
#ifdef _WIN32
    /* Windows 管道的「不阻塞」由调用方 hub_pipe_ready(PeekNamedPipe) 保证；
       这里没有 fcntl/O_NONBLOCK 等价物，按成功返回（避免 agent_channel 失败）。 */
    (void)fd; (void)on; return 0;
#else
    int flags = fcntl(fd, F_GETFL, 0);
    if (flags < 0) return -1;
    if (on) flags |= O_NONBLOCK;
    else    flags &= ~O_NONBLOCK;
    return fcntl(fd, F_SETFL, flags);
#endif
}

/* fd 直接 read — 绕开 stdio FILE* 的用户态缓冲（FILE* + poll 组合会出现
 * 预读把数据拉进用户缓冲、poll 再看内核 fd 以为没数据的经典坑；
 * 我们的管道读侧需要「poll 一次 → getc 一个字节 → 下次 poll 还有数据」
 * 的逐字节语义，直接 read 最干净）。返回读到的字节数；<0 = EAGAIN/错。 */
static inline I32 hub_fd_read(I32 fd, Ptr buf, I32 cap) {
#ifdef _WIN32
    if (fd < 0 || !buf || cap <= 0) return -1;
    /* 与 POSIX O_NONBLOCK 对齐：匿名管道没有数据就立刻回 -1，
     * 否则 _read 会一直阻塞，调用方（subagent/mcp 读环）的截止时间失效。 */
    if (hub_pipe_ready(fd) == 0) return -1;
    return (I32)_read(fd, buf, (unsigned int)cap);
#else
    if (fd < 0 || !buf || cap <= 0) return -1;
    ssize_t n = read(fd, buf, (size_t)cap);
    return (I32)n;
#endif
}

/* ================================================================
 * SIMD 加速像素操作 — CPU 软渲染热路径
 * ================================================================
 * 设计约束：
 *   - 所有输出必须位一致（SIMD 路径和标量路径结果逐字节相同）
 *   - 无 SIMD 时自动回退标量路径（不依赖任何编译器选项）
 *   - 所有指针参数来自 BS 的 Ptr = char *，由 BS 侧做边界检查
 *
 * 平台检测：
 *   - _M_X64 / __x86_64__ / _M_IX86 / __i386__  启用 SSE2
 *   - __ARM_NEON / _M_ARM64 / __aarch64__       启用 NEON
 *   - 其他编译器 / 无匹配                        纯标量回退
 * ================================================================ */

/*
 * 仅在 GCC / Clang / MSVC 下启用 SIMD intrinsic 头 (emmintrin.h / arm_neon.h)。
 * TCC 不自带这些头文件，且 BS 编译期通过 TCC 即时编译，因此 TCC 下统一走标量回退。
 * 生成独立 C 文件再由 GCC/Clang/MinGW 编译时可正常启用 SIMD。
 */
#if (defined(_M_X64) || defined(__x86_64__) || defined(_M_IX86) || defined(__i386__)) && \
    (defined(__GNUC__) || defined(__clang__) || defined(_MSC_VER))
  #define BSCC_SIMD_SSE2 1
  #include <emmintrin.h>
#elif (defined(__ARM_NEON) || defined(_M_ARM64) || defined(__aarch64__)) && \
      (defined(__GNUC__) || defined(__clang__) || defined(_MSC_VER))
  #define BSCC_SIMD_NEON 1
  #include <arm_neon.h>
#else
  #define BSCC_SIMD_NONE 1
#endif

/* ----------------------------------------------------------------


/* ----------------------------------------------------------------


/* ----------------------------------------------------------------


/* ----------------------------------------------------------------


/* ----------------------------------------------------------------


/* ================================================================
 * 剪贴板封装 (Windows: OpenClipboard/GetClipboardData)
 * ================================================================ */

/* 剪贴板的 X11 侧（非 Windows）：**独立的一条 X 连接 + 一个隐藏窗口**。
 * 为什么不借主窗口：同步读取要等 SelectionNotify，与主事件队列共用一条连接
 * 就会把鼠标/按键事件吞进等待循环里。
 * 边界（写在这里，不假装跨平台）：
 *   · 只传文本：UTF8_STRING，回退 STRING（Latin-1 语义，我们仍给 UTF-8 字节）；
 *   · 不支持 INCR 增量属性（超大文本会被 X 的属性上限截断）；
 *   · 无主时不阻塞：最多等 300ms，拿不到就回 0。 */
static char *g_clip_dpy = NULL;
static unsigned long g_clip_win = 0;
static unsigned long g_clip_sel = 0, g_clip_prop = 0, g_clip_utf8 = 0, g_clip_targets = 0;
static char *g_clip_text = NULL;
static I32 g_clip_owned = 0;
static I32 g_clip_got = 0;
static unsigned long g_clip_notify_prop = 0;

static void hub_clip_lazy(void) {
    typedef char *(*od_t)(char *);
    typedef char *(*scrn_t)(char *);
    typedef unsigned long (*root_t)(char *);
    typedef unsigned long (*csw_t)(char *, unsigned long, int, int, unsigned, unsigned, int, unsigned long, unsigned long);
    typedef unsigned long (*atom_t)(char *, char *, int);
    typedef int (*cd_t)(char *);
    od_t od;
    scrn_t scr;
    root_t root;
    csw_t csw;
    atom_t atom;
    cd_t cd;
    char *dpy;
    unsigned long r, win;
    if (g_clip_dpy != NULL || g_x11_lib == NULL) return;
    od = (od_t)dlsym(g_x11_lib, "XOpenDisplay");
    scr = (scrn_t)dlsym(g_x11_lib, "XDefaultScreenOfDisplay");
    root = (root_t)dlsym(g_x11_lib, "XRootWindowOfScreen");
    csw = (csw_t)dlsym(g_x11_lib, "XCreateSimpleWindow");
    atom = (atom_t)dlsym(g_x11_lib, "XInternAtom");
    if (!od || !scr || !root || !csw || !atom) return;
    dpy = od(NULL);
    if (!dpy) return;
    r = root(scr(dpy));
    win = csw(dpy, r, 0, 0, 1, 1, 0, 0, 0);
    if (!win) {
        cd = (cd_t)dlsym(g_x11_lib, "XCloseDisplay");
        if (cd) cd(dpy);
        return;
    }
    g_clip_dpy = dpy;
    g_clip_win = win;
    g_clip_sel = atom(dpy, "CLIPBOARD", 0);
    g_clip_prop = atom(dpy, "BS_CLIP", 0);
    g_clip_utf8 = atom(dpy, "UTF8_STRING", 0);
    g_clip_targets = atom(dpy, "TARGETS", 0);
}

/* 泵一次剪贴板连接：服务 SelectionRequest（我们是所有者）、收下 SelectionNotify。
 * 回 1 = 处理过事件，0 = 没有。主循环每拍调它一次。 */
static inline I32 hub_clip_pump(void) {
    typedef int (*pend_t)(char *);
    typedef void (*next_t)(char *, char *);
    typedef int (*cp_t)(char *, unsigned long, unsigned long, unsigned long, int, int, char *, int);
    typedef int (*se_t)(char *, unsigned long, int, long, char *);
    typedef int (*flush_t)(char *);
    pend_t pend;
    next_t next;
    I32 did = 0;
    if (g_clip_dpy == NULL) return 0;
    pend = (pend_t)dlsym(g_x11_lib, "XPending");
    next = (next_t)dlsym(g_x11_lib, "XNextEvent");
    if (!pend || !next) return 0;
    while (pend(g_clip_dpy) > 0) {
        unsigned char ev[192];
        I32 et;
        memset(ev, 0, sizeof ev);
        next(g_clip_dpy, (char *)ev);
        et = *(I32 *)(ev + 0);
        if (et == 30) {                 /* SelectionRequest */
            /* XSelectionRequestEvent：owner@32 requestor@40 selection@48
               target@56 property@64 time@72（比 SelectionNotify 多一格 owner）。 */
            unsigned long req = *(unsigned long *)(ev + 40);
            unsigned long sel_in = *(unsigned long *)(ev + 48);
            unsigned long target = *(unsigned long *)(ev + 56);
            unsigned long prop = *(unsigned long *)(ev + 64);
            unsigned long tstamp = *(unsigned long *)(ev + 72);
            unsigned char ne[192];
            I32 reply = 0;
            cp_t cp = (cp_t)dlsym(g_x11_lib, "XChangeProperty");
            se_t se = (se_t)dlsym(g_x11_lib, "XSendEvent");
            flush_t fl = (flush_t)dlsym(g_x11_lib, "XFlush");
            if (prop == 0) prop = target;
            if (cp != NULL && req != 0) {
                if (target == g_clip_targets) {
                    unsigned long atoms[2];
                    atoms[0] = g_clip_utf8;
                    atoms[1] = 31;             /* XA_STRING */
                    cp(g_clip_dpy, req, prop, g_clip_targets, 32, 0,
                       (char *)atoms, 2);
                    reply = 1;
                } else if ((target == g_clip_utf8 || target == 31) && g_clip_text != NULL) {
                    cp(g_clip_dpy, req, prop, target, 8, 0,
                       g_clip_text, (int)strlen(g_clip_text));
                    reply = 1;
                }
            }
            if (se != NULL && req != 0) {
                memset(ne, 0, sizeof ne);
                *(I32 *)(ne + 0) = 31;              /* SelectionNotify */
                *(char **)(ne + 24) = g_clip_dpy;
                *(unsigned long *)(ne + 32) = req;
                *(unsigned long *)(ne + 40) = sel_in;
                *(unsigned long *)(ne + 48) = target;
                *(unsigned long *)(ne + 56) = reply ? prop : 0;
                *(unsigned long *)(ne + 64) = tstamp;
                se(g_clip_dpy, req, 0, 0, (char *)ne);
            }
            if (fl != NULL) fl(g_clip_dpy);
        } else if (et == 31) {          /* SelectionNotify */
            g_clip_got = 1;
            g_clip_notify_prop = *(unsigned long *)(ev + 56);
        } else if (et == 29) {          /* SelectionClear：别人接管了 */
            g_clip_owned = 0;
        }
        did = 1;
    }
    return did;
}

/* 读取系统剪贴板文本到调用方提供的缓冲区，返回实际写入长度(不含\0)。
 * 当 buf==null 或 cap<=0 时仅返回所需长度，不写入。
 * 失败或剪贴板非文本时返回 0。 */
static inline I32 hub_clip_get_text(char* buf, I32 cap) {
#ifdef _WIN32
    if (!OpenClipboard(NULL)) return 0;
    HANDLE h = GetClipboardData(CF_TEXT);
    if (h == NULL) { CloseClipboard(); return 0; }
    char *src = (char *)GlobalLock(h);
    if (src == NULL) { CloseClipboard(); return 0; }
    I32 len = (I32)strlen(src);
    if (buf != NULL && cap > 0) {
        char *dst = (char *)buf;
        I32 n = len < cap - 1 ? len : cap - 1;
        memcpy(dst, src, n);
        dst[n] = '\0';
        len = n;
    }
    GlobalUnlock(h);
    CloseClipboard();
    return len;
#else
    typedef int (*cs_t)(char *, unsigned long, unsigned long, unsigned long, unsigned long, unsigned long);
    typedef int (*gwp_t)(char *, unsigned long, unsigned long, long, long, int, unsigned long,
                         unsigned long *, int *, unsigned long *, unsigned long *, unsigned char **);
    typedef int (*xf_t)(char *, char *);
    cs_t cs;
    I32 waited = 0;
    hub_clip_lazy();
    if (g_clip_dpy == NULL) return 0;
    if (g_clip_owned && g_clip_text != NULL) {
        I32 len = (I32)strlen(g_clip_text);
        if (buf != NULL && cap > 0) {
            I32 n = len < cap - 1 ? len : cap - 1;
            memcpy(buf, g_clip_text, (size_t)n);
            buf[n] = '\0';
            len = n;
        }
        return len;
    }
    cs = (cs_t)dlsym(g_x11_lib, "XConvertSelection");
    if (!cs) return 0;
    g_clip_got = 0;
    g_clip_notify_prop = 0;
    cs(g_clip_dpy, g_clip_sel, g_clip_utf8, g_clip_prop, g_clip_win, 0);
    while (!g_clip_got && waited < 300) {
        if (!hub_clip_pump()) hub_sleep_ms(1);
        waited = waited + 1;
    }
    if (!g_clip_got || g_clip_notify_prop == 0) return 0;
    {
        gwp_t gwp = (gwp_t)dlsym(g_x11_lib, "XGetWindowProperty");
        xf_t xf = (xf_t)dlsym(g_x11_lib, "XFree");
        unsigned long type = 0, nitems = 0, after = 0;
        int fmt = 0;
        unsigned char *data = NULL;
        I32 len = 0;
        if (!gwp || !xf) return 0;
        if (gwp(g_clip_dpy, g_clip_win, g_clip_notify_prop, 0, 0x1FFFFF, 1, 0,
                &type, &fmt, &nitems, &after, &data) != 0 || data == NULL) return 0;
        len = (I32)nitems;
        if (buf != NULL && cap > 0) {
            I32 n = len < cap - 1 ? len : cap - 1;
            memcpy(buf, data, (size_t)n);
            buf[n] = '\0';
            len = n;
        }
        xf(g_clip_dpy, (char *)data);
        return len;
    }
#endif
}

/* 将文本写入系统剪贴板，成功返回 1，失败返回 0。
 * text 必须以 \0 结尾。 */
static inline I32 hub_clip_set_text(char* text) {
    if (text == NULL) return 0;
#ifdef _WIN32
    char *src = (char *)text;
    I32 len = (I32)strlen(src);
    HGLOBAL h = GlobalAlloc(GMEM_MOVEABLE, (SIZE_T)(len + 1));
    if (h == NULL) return 0;
    char *dst = (char *)GlobalLock(h);
    if (dst == NULL) { GlobalFree(h); return 0; }
    memcpy(dst, src, len + 1);
    GlobalUnlock(h);
    if (!OpenClipboard(NULL)) { GlobalFree(h); return 0; }
    EmptyClipboard();
    SetClipboardData(CF_TEXT, h);
    CloseClipboard();
    return 1;
#else
    typedef int (*sso_t)(char *, unsigned long, unsigned long, unsigned long);
    typedef unsigned long (*gso_t)(char *, unsigned long);
    sso_t sso;
    gso_t gso;
    I32 n;
    char *copy;
    hub_clip_lazy();
    if (g_clip_dpy == NULL) return 0;
    sso = (sso_t)dlsym(g_x11_lib, "XSetSelectionOwner");
    gso = (gso_t)dlsym(g_x11_lib, "XGetSelectionOwner");
    if (!sso || !gso) return 0;
    n = (I32)strlen(text);
    copy = (char *)malloc((size_t)n + 1);
    if (!copy) return 0;
    memcpy(copy, text, (size_t)n + 1);
    if (g_clip_text) free(g_clip_text);
    g_clip_text = copy;
    sso(g_clip_dpy, g_clip_sel, g_clip_win, 0);
    g_clip_owned = (gso(g_clip_dpy, g_clip_sel) == g_clip_win) ? 1 : 0;
    return g_clip_owned;
#endif
}

/* ---- 补齐: 从编译缓存提取的原始运行时实现 (2026-09-04) ---- */
int when_neg_i(bool b) {
    if (b) {
                {
            int __bs_ret_92 = 1;
            return __bs_ret_92;
        }
    }
        {
        int __bs_ret_93 = 0;
        return __bs_ret_93;
    }
}
int when_pos(int v) {
    if ((v > 0)) {
                {
            int __bs_ret_94 = v;
            return __bs_ret_94;
        }
    }
        {
        int __bs_ret_95 = 0;
        return __bs_ret_95;
    }
}

unsigned const char _HEXDIGITS[16] = "0123456789abcdef";
int _u64_to_dec(unsigned long long v, char* buf) {
    if ((v == 0)) {
        hub_ptr_write_u8(buf, 48);
                {
            int __bs_ret_0 = 1;
            return __bs_ret_0;
        }
    }
    char* tmpbuf = hub_alloc(24);
    int n = 0;
    for (;;) {
        unsigned int d = (unsigned int)((v % 10));
        hub_ptr_write_u8(hub_ptr_add(tmpbuf, n), (unsigned char)((48 + d)));
        n = (n + 1);
        v = (v / 10);
        if ((v == 0)) {
            break;
        }
    }
    int i = 0;
    for (;;) {
        if ((i >= n)) {
            break;
        }
        unsigned char c = hub_ptr_read_u8(hub_ptr_add(tmpbuf, ((n - 1) - i)));
        hub_ptr_write_u8(hub_ptr_add(buf, i), c);
        i = (i + 1);
    }
        {
        int __bs_ret_1 = n;
        return __bs_ret_1;
    }
}

int _i64_to_dec(long long v, char* buf) {
    int pos = 0;
    if ((v < 0)) {
        hub_ptr_write_u8(buf, 45);
        pos = 1;
        v = (0 - v);
    }
    int n = _u64_to_dec((unsigned long long)(v), hub_ptr_add(buf, pos));
        {
        int __bs_ret_2 = (pos + n);
        return __bs_ret_2;
    }
}

int _u64_to_hex(unsigned long long v, char* buf) {
    if ((v == 0)) {
        hub_ptr_write_u8(buf, 48);
                {
            int __bs_ret_3 = 1;
            return __bs_ret_3;
        }
    }
    char* tmpbuf = hub_alloc(20);
    int n = 0;
    for (;;) {
        unsigned int d = (unsigned int)((v % 16));
        unsigned int c = (unsigned int)((48 + d));
        if ((d >= 10)) {
            c = (unsigned int)((87 + d));
        }
        hub_ptr_write_u8(hub_ptr_add(tmpbuf, n), (unsigned char)(c));
        n = (n + 1);
        v = (v / 16);
        if ((v == 0)) {
            break;
        }
    }
    int i = 0;
    for (;;) {
        if ((i >= n)) {
            break;
        }
        unsigned char c2 = hub_ptr_read_u8(hub_ptr_add(tmpbuf, ((n - 1) - i)));
        hub_ptr_write_u8(hub_ptr_add(buf, i), c2);
        i = (i + 1);
    }
        {
        int __bs_ret_4 = n;
        return __bs_ret_4;
    }
}

char* hub_string(int val) {
    char* buf = hub_alloc(32);
    if ((buf == NULL)) {
                {
            char* __bs_ret_5 = NULL;
            return __bs_ret_5;
        }
    }
    int n = _i64_to_dec((long long)(val), buf);
    hub_ptr_write_u8(hub_ptr_add(buf, n), 0);
        {
        char* __bs_ret_6 = hub_from_cstr((char*)(buf));
        return __bs_ret_6;
    }
}

char* hub_string64(long long val) {
    char* buf = hub_alloc(32);
    if ((buf == NULL)) {
                {
            char* __bs_ret_7 = NULL;
            return __bs_ret_7;
        }
    }
    int n = _i64_to_dec(val, buf);
    hub_ptr_write_u8(hub_ptr_add(buf, n), 0);
        {
        char* __bs_ret_8 = hub_from_cstr((char*)(buf));
        return __bs_ret_8;
    }
}

char* hub_string_u32(unsigned int val) {
    char* buf = hub_alloc(32);
    if ((buf == NULL)) {
                {
            char* __bs_ret_9 = NULL;
            return __bs_ret_9;
        }
    }
    int n = _u64_to_dec((unsigned long long)(val), buf);
    hub_ptr_write_u8(hub_ptr_add(buf, n), 0);
        {
        char* __bs_ret_10 = hub_from_cstr((char*)(buf));
        return __bs_ret_10;
    }
}

char* hub_string_u64(unsigned long long val) {
    char* buf = hub_alloc(32);
    if ((buf == NULL)) {
                {
            char* __bs_ret_11 = NULL;
            return __bs_ret_11;
        }
    }
    int n = _u64_to_dec(val, buf);
    hub_ptr_write_u8(hub_ptr_add(buf, n), 0);
        {
        char* __bs_ret_12 = hub_from_cstr((char*)(buf));
        return __bs_ret_12;
    }
}


char* hub_string64_hex(long long val) {
    char* buf = hub_alloc(20);
    if ((buf == NULL)) {
                {
            char* __bs_ret_15 = NULL;
            return __bs_ret_15;
        }
    }
    int n = _u64_to_hex((unsigned long long)(val), buf);
    hub_ptr_write_u8(hub_ptr_add(buf, n), 0);
        {
        char* __bs_ret_16 = hub_from_cstr((char*)(buf));
        return __bs_ret_16;
    }
}


char* hub_string_bool(bool val) {
    char* buf = hub_alloc(7);
    if ((buf == NULL)) {
                {
            char* __bs_ret_19 = NULL;
            return __bs_ret_19;
        }
    }
    if (val) {
        hub_memcpy(buf, (char*)("true"), (unsigned long long)(5));
    } else {
        hub_memcpy(buf, (char*)("false"), (unsigned long long)(6));
    }
        {
        char* __bs_ret_20 = hub_from_cstr((char*)(buf));
        return __bs_ret_20;
    }
}

int _scan_base0(char* s, char* out_val, char* out_neg) {
    if ((s == NULL)) {
                {
            int __bs_ret_21 = 0;
            return __bs_ret_21;
        }
    }
    int slen = hub_bytes(s);
    int i = 0;
    for (;;) {
        if ((i >= slen)) {
            break;
        }
        int c0 = (int)(hub_ptr_read_u8(hub_ptr_add((char*)(s), i)));
        if (((c0 == 32) || ((c0 >= 9) && (c0 <= 13)))) {
            i = (i + 1);
            continue;
        }
        break;
    }
    bool neg = false;
    if ((i < slen)) {
        unsigned char cs = hub_ptr_read_u8(hub_ptr_add((char*)(s), i));
        if ((cs == 43)) {
            i = (i + 1);
        } else if ((cs == 45)) {
            neg = true;
            i = (i + 1);
        }
    }
    unsigned int base = 10;
    int digits_start = i;
    if ((i < slen)) {
        unsigned char c1 = hub_ptr_read_u8(hub_ptr_add((char*)(s), i));
        if ((c1 == 48)) {
            digits_start = i;
            if (((i + 1) < slen)) {
                unsigned char c2 = hub_ptr_read_u8(hub_ptr_add((char*)(s), (i + 1)));
                if (((c2 == 120) || (c2 == 88))) {
                    if (((i + 2) < slen)) {
                        unsigned char c3 = hub_ptr_read_u8(hub_ptr_add((char*)(s), (i + 2)));
                        bool is_h = ((((c3 >= 48) && (c3 <= 57)) || ((c3 >= 97) && (c3 <= 102))) || ((c3 >= 65) && (c3 <= 70)));
                        if (is_h) {
                            base = (unsigned int)(16);
                            i = (i + 2);
                            digits_start = i;
                        }
                    }
                } else {
                    base = (unsigned int)(8);
                }
            }
        }
    }
    bool any = false;
    unsigned long long acc = 0;
    for (;;) {
        if ((i >= slen)) {
            break;
        }
        unsigned char cd = hub_ptr_read_u8(hub_ptr_add((char*)(s), i));
        unsigned int dv = 999;
        if (((cd >= 48) && (cd <= 57))) {
            dv = (unsigned int)((cd - 48));
        } else if (((cd >= 97) && (cd <= 122))) {
            dv = (unsigned int)((cd - 87));
        } else if (((cd >= 65) && (cd <= 90))) {
            dv = (unsigned int)((cd - 55));
        }
        if ((dv >= base)) {
            break;
        }
        any = true;
        acc = ((acc * (unsigned long long)(base)) + (unsigned long long)(dv));
        i = (i + 1);
    }
    if ((any == false)) {
        if (((digits_start > 0) || (i == 0))) {
                        {
                int __bs_ret_22 = 0;
                return __bs_ret_22;
            }
        }
        acc = (unsigned long long)(0);
        i = (int)((digits_start + 1));
        hub_ptr_write_u64(out_val, 0);
        if (neg) {
            hub_ptr_write_u8(out_neg, 1);
        } else {
            hub_ptr_write_u8(out_neg, 0);
        }
                {
            int __bs_ret_23 = i;
            return __bs_ret_23;
        }
    }
    hub_ptr_write_u64(out_val, acc);
    if (neg) {
        hub_ptr_write_u8(out_neg, 1);
    } else {
        hub_ptr_write_u8(out_neg, 0);
    }
        {
        int __bs_ret_24 = i;
        return __bs_ret_24;
    }
}

unsigned int hub_u32(char* s) {
    char* vb = hub_alloc(8);
    char* nb = hub_alloc(1);
    int _u = _scan_base0(s, vb, nb);
    unsigned long long uv = hub_ptr_read_u64(vb);
    if ((hub_ptr_read_u8(nb) == 1)) {
        uv = (0 - uv);
    }
        {
        unsigned int __bs_ret_33 = (unsigned int)(uv);
        return __bs_ret_33;
    }
}

unsigned long long hub_u64(char* s) {
    char* vb = hub_alloc(8);
    char* nb = hub_alloc(1);
    int _u = _scan_base0(s, vb, nb);
    unsigned long long uv = hub_ptr_read_u64(vb);
    if ((hub_ptr_read_u8(nb) == 1)) {
        uv = (0 - uv);
    }
        {
        unsigned long long __bs_ret_34 = uv;
        return __bs_ret_34;
    }
}

unsigned short hub_bswap16(unsigned short v) {
    unsigned short hi = (unsigned short)((v >> 8));
    unsigned short lo = (unsigned short)(((unsigned short)(v) << 8));
        {
        unsigned short __bs_ret_53 = (unsigned short)((hi | lo));
        return __bs_ret_53;
    }
}

unsigned int hub_bswap32(unsigned int v) {
    v = (((v & 0x00FF00FF) << 8) | ((v >> 8) & 0x00FF00FF));
        {
        unsigned int __bs_ret_54 = ((v << 16) | (v >> 16));
        return __bs_ret_54;
    }
}

int _hex_val(int c) {
    if (((c >= 48) && (c <= 57))) {
                {
            int __bs_ret_63 = (c - 48);
            return __bs_ret_63;
        }
    }
    if (((c >= 97) && (c <= 102))) {
                {
            int __bs_ret_64 = (c - 87);
            return __bs_ret_64;
        }
    }
    if (((c >= 65) && (c <= 70))) {
                {
            int __bs_ret_65 = (c - 55);
            return __bs_ret_65;
        }
    }
        {
        int __bs_ret_66 = -1;
        return __bs_ret_66;
    }
}








#endif /* BSCC_RUNTIME_H */
