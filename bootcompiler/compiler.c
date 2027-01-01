#ifndef _WIN32
#define _GNU_SOURCE
#endif
#include <stddef.h>
#include <string.h>
#ifndef _WIN32
#include <sys/wait.h>
#include <unistd.h>
#include <sys/stat.h>
/* parse_depth_limit() 用 getrlimit/RLIMIT_STACK/struct rlimit 按栈大小折算
 * 递归上限；这些声明只在 <sys/resource.h> 里。不能依赖别的头文件顺带带入
 * ——glibc 版本不同（如 2.34+）传递包含关系会变，导致编译期
 * "storage size of 'rl' isn't known / RLIMIT_STACK undeclared"。显式包含。 */
#include <sys/resource.h>
#else
/* ---- Windows 适配：把用到的 POSIX 名字逐条落到 Windows 对应物 ----
 * 上面那段 `#ifndef _WIN32` 把 unistd.h 一起排除了，而本文件在**平台无关**
 * 的代码路径里仍用了 getcwd / access / F_OK / X_OK —— 在 Windows 下它们
 * 变成隐式声明（C 语言隐式声明返回 int，与 char* 比较 ⇒ 64 位下指针截断，
 * 见编译告警），F_OK/X_OK 更是直接 undeclared。所以这里**补声明而不是
 * 改调用点**：调用点保持一份，差异收在这 12 行里。
 *
 *  - getcwd → _getcwd：direct.h 提供，签名一致。
 *  - access → _access：io.h 提供。
 *  - F_OK = 0（存在）。
 *  - X_OK = 0：Windows **没有可执行位**，可执行性由扩展名决定，所以
 *    「存在即可」是唯一说得通的映射。唯一用到 X_OK 的地方是沿 PATH 找
 *    可执行文件（resolve_bin_dir），语义正好对得上。**别把它定义成 1** ——
 *    Windows 的 _access mode 1 是「只写」，会把「可读不可写的文件」误判。
 *  - windows.h：给 DWORD / STARTUPINFOA / PROCESS_INFORMATION / FALSE /
 *    INFINITE / CreateProcessA / GetTempPathA。
 */
/* ★windows.h 与本仓有一个**同名冲突**，必须先让开再包含：
   winnt.h 把 `TokenType` 用作 `TOKEN_INFORMATION_CLASS` 的枚举成员
   （全局作用域、无前缀），而本仓 compiler.h 里有
   `typedef enum {...} TokenType;` —— 两个都是全局作用域，GCC 直接报
   "redeclared as different kind of symbol"。
   谁改名都不合适：系统头改不了；本仓这个类型名在 C 侧有 15 处引用，
   为迁就一个 Win32 枚举成员而改名，等于让系统头决定本仓的命名。
   所以这里把避让**严格限定在包含 windows.h 的这几行**内（宏定义 → 包含
   → 立即 #undef）：windows.h 内部对 TokenType 的引用被一致替换，包含结束
   后本仓的 TokenType 照旧。避让范围只有一次 #include，不会泄漏到别处。 */
#define TokenType BSCC_TokenType_NotWin32TokenType
#include <windows.h>
#undef TokenType
#include <direct.h>
#include <io.h>
#include <fcntl.h>      /* _O_BINARY：把 stdout/stderr 切成二进制，输出 LF */
#define getcwd _getcwd
#define access _access
#ifndef F_OK
#define F_OK 0
#endif
#ifndef X_OK
#define X_OK 0
#endif
/* msvcrt 只导出 `_strtoi64/_strtoui64`，没有 C99 名字 `strtoll/strtoull`。
 * TCC 自带的 stdlib.h 虽然**声明**了后者，链接期仍报 undefined；gcc/MinGW
 * 则通常由 libmingwex 兜底。统一落到 CRT 的 64 位入口，两边都能链。 */
#define strtoll  _strtoi64
#define strtoull _strtoui64
#endif
#include <stdio.h>
#include <stdlib.h>
#include <errno.h>      /* ERANGE：整数字面量本身 ≥ 2^64 的判据（E1035） */
#ifdef __APPLE__
#include <mach-o/dyld.h>
#endif

#include <libtcc.h>
#include "compiler.h"

#ifdef __TINYC__
/* tcc 的 crt（crt1/crti）不提供 __dso_handle，而自建 libtcc 静态归档里的成员
 * 引用了它 —— gcc 链接时由 crtbegin.o 提供，tcc 链接时缺失，报
 *   tcc: error: undefined symbol '__dso_handle'
 * 这里补一个定义兜底；只在 tcc（__TINYC__）下生效，gcc 下由 crt 提供，不重复定义。 */
void *__dso_handle = 0;
#endif

#ifdef _WIN32
/* Windows 的 C 库头对 strtok_r 的声明不一致：MinGW-w64 某些配置有，
 * 仓库自带的 TCC 头（tcc/include/string.h）只有 strtok。缺声明时 C 会把
 * 返回值当 int，64 位下指针被截断 —— 本仓用 `-Werror` 时是编译错，不用时
 * 是**运行期才炸**。这里给一个自包含实现，三处调用点保持原名。 */
static char *bscc_strtok_r(char *s, const char *delim, char **save) {
    char *end;
    if (!s) s = *save;
    if (!s) return NULL;
    s += strspn(s, delim);
    if (*s == '\0') { *save = s; return NULL; }
    end = s + strcspn(s, delim);
    if (*end == '\0') {
        *save = end;
    } else {
        *end = '\0';
        *save = end + 1;
    }
    return s;
}
#define strtok_r bscc_strtok_r
#endif

/* ---- 可执行文件目录（用于 TCC include 路径解析） ---- */
static char bscc_bin_dir[1024] = "";

static int bscc_file_exists(const char *p) {
    FILE *f = fopen(p, "r");
    if (f) { fclose(f); return 1; }
    return 0;
}

/* ---- 路径分隔符：Windows 上两种都认 ----
 * 本文件里「取文件名 / 上移一级 / 判断是否含目录」的地方原先一律只认 '/'。
 * Linux 上没问题（只有 '/'），但 Windows 的 `getcwd()` 和 `argv[0]` 给的是
 * **反斜杠**，于是 `strrchr(p, '/')` 返回 NULL —— 而且它是**静默走错分支**，
 * 不报任何错：
 *   从 bin/ 目录调用 bscc 时，bscc_bin_dir 停在 `...\bin`、没能提升到项目根，
 *   随后所有 `<root>/bootcompiler/...` 拼接全部落空，呈现出来的错误是
 *   「找不到导入文件: core.bs」—— 看着像源码坏了，实际是**根目录认错了**。
 * 统一走这两个小函数，别在调用点各自 `strrchr(..., '/')`。 */
static char *bscc_last_sep(const char *s) {
    const char *a = strrchr(s, '/');
#ifdef _WIN32
    const char *b = strrchr(s, '\\');
    if (!a || (b && b > a)) a = b;
#endif
    return (char *)a;
}

static int bscc_has_sep(const char *s) {
    if (strchr(s, '/')) return 1;
#ifdef _WIN32
    if (strchr(s, '\\')) return 1;
#endif
    return 0;
}

/* 诊断里引用一个字节时**不许切开 UTF-8 序列**（bug.md §294；判据 `tests/diag_utf8.sh`）：
 * ASCII 原样印，>= 0x80 一律印成小写十六进制 `0xNN`。把原始字节直接打进诊断文本会让
 * **诊断自己**不是合法 UTF-8，于是任何按文本消费它的下游（金标比对、日志、
 * `utf8_out` 那一族）都得先替它兜着 —— §290 记过一次：同一形状先被当成
 * 「agent 写坏了会话文件」，逐字节增量解码数出 4854 处**假**位点。
 * ★BS 侧 `tk_msg_byte`（`L4-domain/compiler/parsercore.bs`）与本函数**逐字节同形**，
 *   两侧一致性由 `tests/bshost_cross.sh` 与新门 `tests/diag_utf8.sh` 共同把关。 */
static void fmt_diag_byte(char *out, size_t n, int c) {
    unsigned char b = (unsigned char)c;
    if (b < 0x80) snprintf(out, n, "%c", (char)b);
    else snprintf(out, n, "0x%02x", b);
}

/* 把**按字节**截断的源码片段退回字符边界：截点落在多字节序列中间时，整段残缺序列
 * 都不印（不是补 U+FFFD —— 那是对**解码器**的要求；诊断片段该做的是「不印半个字」，
 * 与 `want` 的这一处不逐字苟同，理由记在 §294）。
 * 返回可安全打印的前缀长度。BS 侧 `diag_ctx_cut`（`L4-domain/compiler/semacore.bs`）
 * 与本函数逐分支同形。 */
static int diag_utf8_backoff(const char *s, int n) {
    int i, need;
    unsigned char lead;
    if (n <= 0) return 0;
    i = n;
    while (i > 0 && ((unsigned char)s[i - 1] & 0xC0) == 0x80) i--;   /* 续字节 */
    if (i == n) {
        lead = (unsigned char)s[n - 1];
        if (lead < 0x80) return n;      /* ASCII：本来就完整 */
        return n - 1;                   /* 首字节后面没有续字节（或非法字节） */
    }
    if (i == 0) return 0;                            /* 整段都是续字节 */
    lead = (unsigned char)s[i - 1];
    if ((lead & 0xE0) == 0xC0) need = 2;
    else if ((lead & 0xF0) == 0xE0) need = 3;
    else if ((lead & 0xF8) == 0xF0) need = 4;
    else return i - 1;                               /* 非法首字节 */
    if (n - (i - 1) < need) return i - 1;            /* 序列没走完整 */
    return n;
}

/* 行级 UTF-8 清洗（bug.md §328）：上下文行里**任何位置**的非法 / 残缺序列
 * 都替换成 U+FFFD（EF BF BD），不只处理截断点 —— `ä¸` 后跟 ASCII 时
 * backoff 对每个字节单独放行，原样进诊断，输出不再是合法 UTF-8。
 * 返回清洗后的长度（U+FFFD 占 3 字节，按 500 字节缓冲原样可能溢出 ⇒
 * 调用方缓冲按 512+ 预留，清洗最长膨胀 3 倍于坏字节数；此处按逐字节
 * 就地写回、坏字节三字节计，输入 ci<500 ⇒ 输出 < 1500 < 2048 安全余量内
 * 由调用方缓冲保证）。 */
static int diag_utf8_sanitize(char *s, int n) {
    int rd = 0, wr = 0;
    while (rd < n) {
        unsigned char c = (unsigned char)s[rd];
        int need = 1, ok = 1, k;
        if (c < 0x80) need = 1;
        else if ((c & 0xE0) == 0xC0) need = 2;
        else if ((c & 0xF0) == 0xE0) need = 3;
        else if ((c & 0xF8) == 0xF0) need = 4;
        else ok = 0;
        if (ok && rd + need > n) ok = 0;            /* 残缺：行尾截断 */
        for (k = 1; ok && k < need; k++)
            if (((unsigned char)s[rd + k] & 0xC0) != 0x80) ok = 0;
        if (!ok) { s[wr++] = (char)0xEF; s[wr++] = (char)0xBF; s[wr++] = (char)0xBD; rd++; }
        else {
            int j;
            for (j = 0; j < need; j++) s[wr++] = s[rd + j];
            rd += need;
        }
    }
    return wr;
}

/* 读 bin/<可执行名>.json 里的一个字符串字段。返回 1 = 读到（out 非空即有效）。
 *
 * 为什么现在才有这个函数（bug.md §78.2）：bin/bshost.json 一直带着
 * `root` / `libtcc_static` / `expr_depth` / `stmt_depth` 四个键，而
 * compiler.c 里**一个都没读过** —— .gitignore 的注释却写着「bin/*.json 是
 * 编译器**运行期读的配置**」。那句话当时是假的：配置在、读者不在。
 * 于是「libtcc 静态库在哪」这件事在代码里是**写死的**，
 * 而配置文件声称自己拥有它 —— 政策写在两处、只有一处生效（§62）。
 *
 * 这里只做**够用**的解析：顶层平坦的 `"key": "value"` 字符串。
 * 不引 JSON 依赖（编译器要在 libtcc 之前编译完，不能自举），
 * 也不处理转义与嵌套 —— 用不到，且**用不到就该明说不用**（§十「未命中即失败」：
 * 读不懂就当没有，而不是猜）。
 * 字段找不到 / 值不是字符串 → 返回 0，调用方走默认。 */
static int bscc_config_str(const char *key, char *out, size_t outlen) {
    if (outlen == 0) return 0;
    out[0] = '\0';
    if (!bscc_bin_dir[0]) return 0;

    /* 配置路径 = 与可执行文件同名、扩展名换 .json（bshost.json / bslsp.json / bscc.json） */
    char cfg[1280];
    {
        const char *base = bscc_last_sep(bscc_bin_dir);
        base = base ? base + 1 : bscc_bin_dir;
        char stem[512];
        size_t bl = strlen(base);
        if (bl >= sizeof(stem)) return 0;
        memcpy(stem, base, bl + 1);
        char *dot = strrchr(stem, '.');
        if (dot && dot != stem) *dot = '\0';
        int n = snprintf(cfg, sizeof(cfg), "%s/%s.json", bscc_bin_dir, stem);
        if (n <= 0 || (size_t)n >= sizeof(cfg)) return 0;
    }
    if (!bscc_file_exists(cfg)) return 0;

    FILE *f = fopen(cfg, "r");
    if (!f) return 0;

    /* 找 "key" 的位置，再找它后面的第一个字符串值 */
    char pat[256];
    int pn = snprintf(pat, sizeof(pat), "\"%s\"", key);
    if (pn <= 0 || (size_t)pn >= sizeof(pat)) { fclose(f); return 0; }

    char buf[8192];
    size_t got = fread(buf, 1, sizeof(buf) - 1, f);
    fclose(f);
    buf[got] = '\0';

    char *hit = strstr(buf, pat);
    if (!hit) return 0;
    char *p = hit + pn;
    while (*p && *p != ':') {
        if (*p == '\n' && strchr(pat, '\n') == NULL) break;  /* 键名跨行没匹配上 */
        p++;
    }
    if (*p != ':') return 0;
    p++;
    while (*p == ' ' || *p == '\t' || *p == '\n' || *p == '\r') p++;
    if (*p != '"') return 0;              /* 不是字符串字段 → 当没有 */
    p++;
    size_t o = 0;
    while (*p && *p != '"') {
        if (*p == '\\' && p[1]) p++;      /* 跳过转义对（值里是路径，用不到但别数错） */
        /* 截断 = 读不成，不给半截。★这里曾多写一句 fclose(f)，而 f 在
         * 上面 fread 之后已经关过 —— 对已释放的 FILE* 再 fclose 是 UB
         * （-Wall 实测 use-after-free 告警）。 */
        if (o + 1 >= outlen) return 0;
        out[o++] = *p++;
    }
    if (*p != '"') return 0;              /* 没闭合 → 读不成 */
    out[o] = '\0';
    return 1;
}

/* 若 bscc_bin_dir 是 bin/ 目录（上级含 compiler/bscc_runtime.h），上移一级为项目根；
   若其自身已含 compiler/bscc_runtime.h，视为项目根直接接受。返回 1 表示找到有效根。 */
static int bscc_promote_to_root(void) {
    char check[1280];
    int n = snprintf(check, sizeof(check), "%s/bootcompiler/bscc_runtime.h", bscc_bin_dir);
    if (n > 0 && (size_t)n < sizeof(check) && bscc_file_exists(check)) return 1;
    n = snprintf(check, sizeof(check), "%s/../bootcompiler/bscc_runtime.h", bscc_bin_dir);
    if (n > 0 && (size_t)n < sizeof(check) && bscc_file_exists(check)) {
        char *parent = bscc_last_sep(bscc_bin_dir);
        if (parent && parent != bscc_bin_dir) *parent = '\0';  /* /.../bin → /... */
        else if (parent) bscc_bin_dir[1] = '\0';               /* "/bin" → "/" */
        return 1;
    }
    return 0;
}

/* 从可执行文件绝对/相对路径提取目录写入 bscc_bin_dir；路径过长返回 0 */
static int bscc_set_dir_from_exe(const char *exe_path) {
    int n = snprintf(bscc_bin_dir, sizeof(bscc_bin_dir), "%s", exe_path);
    if (n <= 0 || (size_t)n >= sizeof(bscc_bin_dir)) return 0;
    char *slash = bscc_last_sep(bscc_bin_dir);
    if (!slash) return 0;
    if (slash == bscc_bin_dir) bscc_bin_dir[1] = '\0';
    else *slash = '\0';
    return 1;
}

static void resolve_bin_dir(const char *argv0) {
#ifdef __APPLE__
    /* macOS 无 /proc/self/exe，必须走 _NSGetExecutablePath */
    {
        char tmp[1024];
        uint32_t sz = (uint32_t)sizeof(tmp);
        if (_NSGetExecutablePath(tmp, &sz) == 0 &&
            bscc_set_dir_from_exe(tmp) && bscc_promote_to_root()) return;
    }
#endif
#ifdef _WIN32
    /* Windows 对应 Linux 的 /proc/self/exe：GetModuleFileNameA(NULL, ...)
       返回**当前进程可执行文件的完整绝对路径**。
       这条以前是缺的，只能落到下面「argv[0] + getcwd」的猜测分支 —— 而
       argv[0] 是 `.\bscc` 这类相对写法时，拼出来是
       `E:\bshubit\bin/.\bscc`，取目录得 `E:\bshubit\bin/.`，
       随后 promote 只上移**一级**变成 `E:\bshubit\bin`（不是项目根），
       于是所有 `<root>/bootcompiler/...` 全部落空，报「找不到导入文件」。
       GetModuleFileNameA 拿到的路径没有 `.` 段，一步到位。 */
    {
        char tmp[1024];
        DWORD n = GetModuleFileNameA(NULL, tmp, (DWORD)sizeof(tmp));
        if (n > 0 && (size_t)n < sizeof(tmp) &&
            bscc_set_dir_from_exe(tmp) && bscc_promote_to_root()) return;
    }
#endif
#ifndef _WIN32
    /* Linux: /proc/self/exe */
    {
        char tmp[1024];
        ssize_t len = readlink("/proc/self/exe", tmp, sizeof(tmp) - 1);
        if (len > 0) {
            tmp[len] = '\0';
            if (bscc_set_dir_from_exe(tmp) && bscc_promote_to_root()) return;
        }
    }
#endif
    /* argv[0] 含路径分隔符：相对路径基于当前目录拼绝对路径 */
    if (argv0 && bscc_has_sep(argv0)) {
        char tmp[1024];
        int n = -1;
        if (argv0[0] == '/' || (0
#ifdef _WIN32
            || argv0[0] == '\\'
#endif
            )) {
            n = snprintf(tmp, sizeof(tmp), "%s", argv0);
        } else {
            char cwd[1024];
            if (getcwd(cwd, sizeof(cwd)) != NULL)
                n = snprintf(tmp, sizeof(tmp), "%s/%s", cwd, argv0);
        }
        if (n > 0 && (size_t)n < sizeof(tmp) &&
            bscc_set_dir_from_exe(tmp) && bscc_promote_to_root()) return;
    }
    /* argv[0] 为裸命令名（经 PATH 调用）: 逐目录搜索首个可执行命中 */
    if (argv0 && argv0[0]) {
        const char *path_env = getenv("PATH");
        if (path_env && path_env[0]) {
            char paths[4096];
            int n = snprintf(paths, sizeof(paths), "%s", path_env);
            if (n > 0 && (size_t)n < sizeof(paths)) {
                char *save = NULL;
                /* Windows 的 PATH 用 **分号** 分隔，且盘符自带冒号（C:\...）——
                   照 Linux 那样按 ':' 切会把 "C" 和 "\..." 切成两段，永远找不到。
                   分隔符随平台走，别处仍按 ':'（那是 URL 与 scheme，不是 PATH）。 */
#ifdef _WIN32
                const char *path_sep = ";";
#else
                const char *path_sep = ":";
#endif
                for (char *dir = strtok_r(paths, path_sep, &save); dir; dir = strtok_r(NULL, path_sep, &save)) {
                    char tmp[1024];
                    int m = snprintf(tmp, sizeof(tmp), "%s/%s", dir[0] ? dir : ".", argv0);
                    if (m <= 0 || (size_t)m >= sizeof(tmp)) continue;
                    if (access(tmp, X_OK) == 0 &&
                        bscc_set_dir_from_exe(tmp) && bscc_promote_to_root()) return;
                }
            }
        }
    }
    /* 最后回退: 当前目录（保持旧行为，拼接失败时编译后续步骤会给出明确报错） */
    if (getcwd(bscc_bin_dir, sizeof(bscc_bin_dir) - 1) == NULL)
        strcpy(bscc_bin_dir, ".");
}




static int c_type_size(const char *ct);
static int is_view_type(const char *t);
static int is_numeric_type(const char *t);
static const char* infer_const_type(ASTNode *expr);

/* ================================================================
 * ByteStream Compiler (bscc) - 统一实现文件
 * 包含: 词法分析、语法分析、语义检查、代码生成、TCC编译、CLI
 * ================================================================ */

/* ---- token 类型转中文名 ---- */
static const char* token_type_name(TokenType t) {
    switch(t) {
        case TOK_IDENT: return "标识符"; case TOK_INTEGER: return "整数";
        case TOK_FLOAT: return "浮点数"; case TOK_STRING: return "字符串";
        case TOK_TRUE: return "true"; case TOK_FALSE: return "false";
        case TOK_NULL: return "null"; case TOK_LET: return "let";
        case TOK_FN: return "fn"; case TOK_VIEW: return "view";
        case TOK_AS: return "as"; case TOK_WHEN: return "when";
        case TOK_ELSE: return "else";
        case TOK_IMPORT: return "import"; case TOK_EXTERN: return "extern";
        case TOK_TRAP: return "trap"; case TOK_CONST: return "const";
        case TOK_LOOP: return "loop";
        case TOK_BREAK: return "break"; case TOK_CONTINUE: return "continue";
        case TOK_RETURN: return "return";
        case TOK_SIZEOF: return "sizeof"; case TOK_OFFSET_OF: return "offset_of";
        case TOK_STATIC_ASSERT: return "static_assert";
        case TOK_PLUS: return "'+'"; case TOK_MINUS: return "'-'";
        case TOK_STAR: return "'*'"; case TOK_SLASH: return "'/'";
        case TOK_PERCENT: return "'%'"; case TOK_EQ: return "'=='";
        case TOK_NE: return "'!='"; case TOK_LT: return "'<'";
        case TOK_GT: return "'>'"; case TOK_LE: return "'<='";
        case TOK_GE: return "'>='"; case TOK_AND: return "'&&'";
        case TOK_OR: return "'||'"; case TOK_NOT: return "'!'";
        case TOK_BIT_AND: return "'&'"; case TOK_BIT_OR: return "'|'";
        case TOK_BIT_XOR: return "'^'"; case TOK_SHL: return "'<<'";
        case TOK_SHR: return "'>>'"; case TOK_ASSIGN: return "'='";
        case TOK_COLON: return "':'"; case TOK_AT: return "'@'";
        case TOK_ARROW: return "'->'"; case TOK_LPAREN: return "'('";
        case TOK_RPAREN: return "')'"; case TOK_LBRACE: return "{";
        case TOK_RBRACE: return "}"; case TOK_LBRACKET: return "[";
        case TOK_RBRACKET: return "]"; case TOK_COMMA: return ",";
        case TOK_DOT: return "."; case TOK_SEMICOLON: return ";";
        case TOK_NEWLINE: return "换行"; case TOK_EOF: return "文件末尾";
        case TOK_VARIADIC: return "'...'";
        default: return "未知token";
    }
}

/* --emit-tokens 稳定机读标签（自举 lexer.bs 交叉验证契约，改名即破坏契约） */
static const char* token_label(TokenType t) {
    switch(t) {
        case TOK_IDENT: return "IDENT"; case TOK_INTEGER: return "INTEGER";
        case TOK_FLOAT: return "FLOAT"; case TOK_STRING: return "STRING";
        case TOK_BYTE_SEQ: return "BYTE_SEQ";
        case TOK_BOOL: return "BOOL";
        case TOK_TRUE: return "TRUE"; case TOK_FALSE: return "FALSE";
        case TOK_NULL: return "NULL"; case TOK_LET: return "LET";
        case TOK_FN: return "FN"; case TOK_VIEW: return "VIEW";
        case TOK_AS: return "AS"; case TOK_WHEN: return "WHEN";
        case TOK_ELSE: return "ELSE"; case TOK_MATCH: return "MATCH";
        case TOK_IMPORT: return "IMPORT"; case TOK_EXTERN: return "EXTERN";
        case TOK_TRAP: return "TRAP"; case TOK_CONST: return "CONST";
        case TOK_MUT: return "MUT"; case TOK_LOOP: return "LOOP";
        case TOK_BREAK: return "BREAK"; case TOK_CONTINUE: return "CONTINUE";
        case TOK_RETURN: return "RETURN";
        case TOK_SIZEOF: return "SIZEOF"; case TOK_OFFSET_OF: return "OFFSET_OF";
        case TOK_STATIC_ASSERT: return "STATIC_ASSERT";
        case TOK_PLUS: return "PLUS"; case TOK_MINUS: return "MINUS";
        case TOK_STAR: return "STAR"; case TOK_SLASH: return "SLASH";
        case TOK_PERCENT: return "PERCENT"; case TOK_EQ: return "EQ";
        case TOK_NE: return "NE"; case TOK_LT: return "LT";
        case TOK_GT: return "GT"; case TOK_LE: return "LE";
        case TOK_GE: return "GE"; case TOK_AND: return "AND";
        case TOK_OR: return "OR"; case TOK_NOT: return "NOT";
        case TOK_BIT_AND: return "BIT_AND"; case TOK_BIT_OR: return "BIT_OR";
        case TOK_BIT_XOR: return "BIT_XOR"; case TOK_SHL: return "SHL";
        case TOK_SHR: return "SHR"; case TOK_ASSIGN: return "ASSIGN";
        case TOK_COLON: return "COLON"; case TOK_AT: return "AT";
        case TOK_ARROW: return "ARROW"; case TOK_LPAREN: return "LPAREN";
        case TOK_RPAREN: return "RPAREN"; case TOK_LBRACE: return "LBRACE";
        case TOK_RBRACE: return "RBRACE"; case TOK_LBRACKET: return "LBRACKET";
        case TOK_RBRACKET: return "RBRACKET"; case TOK_COMMA: return "COMMA";
        case TOK_DOT: return "DOT"; case TOK_SEMICOLON: return "SEMICOLON";
        case TOK_NEWLINE: return "NEWLINE"; case TOK_EOF: return "EOF";
        case TOK_VARIADIC: return "VARIADIC";
        default: return "ERROR";
    }
}

/* ================================================================
 * 词法分析器 (Lexer)
 * ================================================================ */

typedef struct { const char *keyword; TokenType type; } KeywordEntry;

static const KeywordEntry keywords[] = {
    {"let", TOK_LET}, {"fn", TOK_FN}, {"view", TOK_VIEW}, {"import", TOK_IMPORT}, {"extern", TOK_EXTERN}, {"const", TOK_CONST}, {"false", TOK_FALSE},
    {"as", TOK_AS}, {"when", TOK_WHEN}, {"else", TOK_ELSE},
    {"trap", TOK_TRAP}, {"true", TOK_TRUE},
    {"null", TOK_NULL}, {"loop", TOK_LOOP}, {"break", TOK_BREAK},
    {"continue", TOK_CONTINUE}, {"return", TOK_RETURN},
    {"sizeof", TOK_SIZEOF}, {"offset_of", TOK_OFFSET_OF}, {"static_assert", TOK_STATIC_ASSERT},
    {NULL, TOK_ERROR}
};

static char peek(CompilerContext *ctx) {
    if (ctx->pos >= ctx->source_len) return '\0';
    return ctx->source[ctx->pos];
}

static char advance(CompilerContext *ctx) {
    char c = peek(ctx);
    if (c != '\0') { ctx->pos++; ctx->col++; }
    return c;
}

static void skip_spaces(CompilerContext *ctx) {
    while (peek(ctx) == ' ') advance(ctx);
    if (peek(ctx) == '\t') {
        bscc_error(ctx, ctx->line, ctx->col, "[E0003] 禁止使用制表符: 请使用 4 个空格缩进");
        advance(ctx);
    }
}

static void skip_comment(CompilerContext *ctx) {
    while (peek(ctx) != '\n' && peek(ctx) != '\0') advance(ctx);
}

/* 前向声明：make_token 需要把无文本 token 的 lexeme 置为空串（见下） */
static const char *lexeme_intern(const char *s);

static Token make_token(CompilerContext *ctx, TokenType type) {
    Token tok;
    memset(&tok, 0, sizeof(Token));
    tok.type = type;
    tok.line = ctx->line;
    tok.col = ctx->col;
    /* 指针化后无文本 token（换行/EOF/TOK_ERROR）的 lexeme 必须是指向空串的
     * 有效指针而非 NULL：诊断走 `%s`，NULL 在 Windows 上打印 "(null)"，
     * 与 BS 侧 bsema 的空串 '' 不一致（sema_cross 6 处失败即此）。 */
    tok.lexeme = lexeme_intern("");
    return tok;
}

/* lexeme 指针化（2026-12-27）：Token.lexeme 改为 const char * 后的统一入口。
 * 每次写点在此 strdup 一份并登记到 g_str_registry，atexit 由
 * bscc_teardown_atexit 统一回收 —— Token 按值拷贝只复制指针，绝不逐点
 * free。分配失败直接退出（编译器是一次性进程，宁可干净报错也不 SIGSEGV）。 */
static void registry_add_str(void *p); /* 实现见 D-04 teardown 节 */
static const char *lexeme_intern(const char *s) {
    if (!s) return NULL;
    /* 空串单例：make_token 给无文本 token 置 lexeme 时走这里，
     * 避免百万级 token 各自 strdup("") + 登记一条（大文件下是可观的开销）。 */
    static char *g_empty = NULL;
    if (s[0] == '\0') {
        if (!g_empty) {
            g_empty = strdup("");
            if (!g_empty) {
                fprintf(stderr, "bscc: 内存不足：无法分配词素\n");
                exit(1);
            }
            registry_add_str(g_empty);
        }
        return g_empty;
    }
    char *copy = strdup(s);
    if (!copy) {
        fprintf(stderr, "bscc: 内存不足：无法分配词素\n");
        exit(1);
    }
    registry_add_str(copy);
    return copy;
}

static Token make_token_lexeme(CompilerContext *ctx, TokenType type, const char *lexeme) {
    Token tok = make_token(ctx, type);
    tok.lexeme = lexeme_intern(lexeme);
    return tok;
}

static TokenType lookup_keyword(const char *ident) {
    for (int i = 0; keywords[i].keyword != NULL; i++)
        if (strcmp(ident, keywords[i].keyword) == 0) return keywords[i].type;
    return TOK_IDENT;
}

static Token read_ident(CompilerContext *ctx) {
    char buf[MAX_IDENT_LEN];
    int i = 0, sc = ctx->col;
    int dropped = 0;
    while (isalnum((unsigned char)peek(ctx)) || peek(ctx) == '_') {
        if (i < MAX_IDENT_LEN - 1) buf[i++] = peek(ctx);
        else dropped++;
        advance(ctx);
    }
    buf[i] = '\0';
    /* 放不下就必须说出来：截断后的前缀会被 lookup_keyword 和语义层当成**完整**
     * 名字，于是两个只在第 MAX_IDENT_LEN 个字符之后才分开的标识符绑到同一个
     * 符号 —— 静默的错绑定比一次编译失败难查得多。 */
    if (dropped > 0)
        bscc_error(ctx, ctx->line, sc,
                   "[E0001] 标识符超长: 最长 %d 字节, 第 %d 字节起的 %d 个字符被丢弃, 前缀 '%.*s'",
                   MAX_IDENT_LEN - 1, MAX_IDENT_LEN, dropped, 40, buf);
    Token tok = make_token(ctx, lookup_keyword(buf));
    tok.col = sc;
    tok.lexeme = lexeme_intern(buf);
    return tok;
}

static Token read_number(CompilerContext *ctx) {
    char buf[MAX_TOKEN_LEN];
    int i = 0, sc = ctx->col;
    bool is_float = false;
    if (peek(ctx) == '0') { buf[i++] = advance(ctx); }
    if (peek(ctx) == 'x') {
        buf[i++] = advance(ctx);
        while (isxdigit((unsigned char)peek(ctx))) {
            if (i < MAX_TOKEN_LEN - 1) buf[i++] = peek(ctx);
            advance(ctx);
        }
        /* C 风格后缀宽容 (u64/ull...) — 十六进制路径同样处理 */
        {
            int in_sfx = 0;
            while (1) {
                int sc2 = peek(ctx);
                if (sc2 == 'u' || sc2 == 'U' || sc2 == 'l' || sc2 == 'L') { advance(ctx); in_sfx = 1; continue; }
                if (in_sfx && isxdigit((unsigned char)sc2)) { advance(ctx); continue; }
                break;
            }
        }
    } else {
        while (isdigit((unsigned char)peek(ctx))) {
            if (i < MAX_TOKEN_LEN - 1) buf[i++] = peek(ctx);
            advance(ctx);
        }
        if (peek(ctx) == '.' && !is_float) {
            is_float = true;
            buf[i++] = advance(ctx);
            while (isdigit((unsigned char)peek(ctx))) {
                if (i < MAX_TOKEN_LEN - 1) buf[i++] = peek(ctx);
                advance(ctx);
            }
            /* F32 后缀: 3.14f 或 3.14F */
            if (peek(ctx) == 'f' || peek(ctx) == 'F') {
                if (i < MAX_TOKEN_LEN - 1) buf[i++] = peek(ctx);
                advance(ctx);
            }
        }
    }
            /* C 风格无符号/长后缀宽容层: 0xFFu / 1UL / 42llu ... 静默吞掉 */
            int in_suffix = 0;
            while (1) {
                int sc2 = peek(ctx);
                if (sc2 == 'u' || sc2 == 'U' || sc2 == 'l' || sc2 == 'L') { advance(ctx); in_suffix = 1; continue; }
                if (in_suffix && isdigit((unsigned char)sc2)) { advance(ctx); continue; }
                break;
            }
    buf[i] = '\0';
    Token tok = make_token(ctx, is_float ? TOK_FLOAT : TOK_INTEGER);
    tok.col = sc;
    tok.lexeme = lexeme_intern(buf);
    if (is_float) tok.value.float_val = strtod(buf, NULL);
    else tok.value.int_val = (long long)strtoull(buf, NULL, 0);
    return tok;
}

/* D-04 teardown 前向声明（registry_add_str 已在词法器节声明） */
static void registry_add_ast(ASTNode *root);

static Token read_string(CompilerContext *ctx) {
    /* **完整串另存 `str_val`**（2026-10-26）：`Token.lexeme` 是 4096 定长且
     * 内嵌在每个 AST 节点里，抬大会让节点整体膨胀几十倍；但 `lexeme` 实际
     * 只服务诊断，语义/代码生成需要的是完整字节。于是这里用可增长堆缓冲收
     * 全文，截断副本仍写 `lexeme`。`plans/gap_todo.bs` 的 22 KB `est_note`
     * 就是被旧上限静默截断的实例（`tests/utf8_out.sh` 判金标非法 UTF-8）。
     * BS 侧对应改动见 `L4-domain/compiler/lexcore.bs` 的 `buf_grow`。 */
    size_t cap = MAX_STRING_LEN;
    size_t i = 0;
    char *buf = malloc(cap);
    int sc = ctx->col;
    if (!buf) {
        bscc_error(ctx, ctx->line, ctx->col, "[E0001] 字符串字面量内存不足");
        return make_token(ctx, TOK_ERROR);
    }
    advance(ctx);
    while (peek(ctx) != '"' && peek(ctx) != '\0' && peek(ctx) != '\n') {
        char c;
        if (peek(ctx) == '\\') {
            advance(ctx);
            char e = advance(ctx);
            switch (e) {
                case 'n': c = '\n'; break; case 't': c = '\t'; break;
                case 'r': c = '\r'; break; case '\\': c = '\\'; break;
                case '"': c = '"'; break; case '0': c = '\0'; break;
                default:
                    { char bb[8]; fmt_diag_byte(bb, sizeof bb, e);
                      bscc_error(ctx, ctx->line, ctx->col, "[E0001] 非法转义序列 '\\%s': 只允许 \\n \\t \\r \\\\ \\\" \\0", bb); }
                    c = e; break;
            }
        } else {
            c = (char)advance(ctx);
        }
        if (i + 1 >= cap) {
            size_t nc = cap * 2;
            char *nb = realloc(buf, nc);
            if (!nb) {
                bscc_error(ctx, ctx->line, ctx->col, "[E0001] 字符串字面量内存不足");
                free(buf);
                return make_token(ctx, TOK_ERROR);
            }
            buf = nb;
            cap = nc;
        }
        buf[i++] = c;
    }
    buf[i] = '\0';
    if (peek(ctx) == '"') advance(ctx);
    else bscc_error(ctx, ctx->line, ctx->col, "[E0001] 未终止的字符串字面量: 缺少结束的双引号 '\"'");
    Token tok = make_token(ctx, TOK_STRING);
    tok.col = sc;
    tok.value.str_val = buf;
    registry_add_str(buf); /* D-04: 退出统一回收 */
    size_t sl = i < MAX_TOKEN_LEN - 1 ? i : MAX_TOKEN_LEN - 1;
    /* 诊断前缀不得切在多字节字符中间：回退到完整 UTF-8 序列边界。 */
    while (sl > 0 && ((unsigned char)buf[sl] & 0xC0) == 0x80) sl--;
    {   /* 诊断前缀（≤4095 字节）需独立 NUL 结尾副本再入登记表 */
        char lbuf[MAX_TOKEN_LEN];
        memcpy(lbuf, buf, sl);
        lbuf[sl] = '\0';
        tok.lexeme = lexeme_intern(lbuf);
    }
    return tok;
}

int lexer_init(CompilerContext *ctx) {
    ctx->pos = 0; ctx->line = 1; ctx->col = 1;
    return 0;
}

/* 标点运算符 token: 记录该运算符首字符的列（在 advance 之前的状态），
 * 保证语句起始为 '*' 等运算符时缩进/列依然准确 */
static Token punct_token(CompilerContext *ctx, TokenType type, const char *lexeme, int sc) {
    Token tok = make_token_lexeme(ctx, type, lexeme);
    tok.col = sc;
    return tok;
}

Token lexer_next_token(CompilerContext *ctx) {
    skip_spaces(ctx);
    int sc = ctx->col;
    char c = peek(ctx);
    /* 处理 \ 行继续（\ 后跟换行符） */
    if (c == '\\' && ctx->source[ctx->pos + 1] == '\n') {
        advance(ctx); advance(ctx); ctx->line++; ctx->col = 1;
        return lexer_next_token(ctx);
    }
    if (c == '\0') {
        return make_token(ctx, TOK_EOF);
    }
    if (c == '\n') {
        advance(ctx); ctx->line++; ctx->col = 1;
        while (1) {
            skip_spaces(ctx);
            if (peek(ctx) == '#') skip_comment(ctx);
            if (peek(ctx) == '\n') { advance(ctx); ctx->line++; ctx->col = 1; continue; }
            break;
        }
        if (peek(ctx) == '\0') return make_token(ctx, TOK_EOF);
        return make_token(ctx, TOK_NEWLINE);
    }
    if (c == '#') { skip_comment(ctx); return lexer_next_token(ctx); }
    if (isalpha((unsigned char)c) || c == '_') return read_ident(ctx);
    if (isdigit((unsigned char)c)) return read_number(ctx);
    if (c == '"') return read_string(ctx);
    if (c == '[') { advance(ctx); return punct_token(ctx, TOK_LBRACKET, "[", sc); }
    switch (c) {
       case '+': advance(ctx); if (peek(ctx) == '=') { advance(ctx); bscc_error(ctx, ctx->line, ctx->col, "[E0001] BS 不支持复合赋值 '+='。改法: 写完整赋值形式 x = x + 表达式"); return punct_token(ctx, TOK_ASSIGN, "=", sc); } return punct_token(ctx, TOK_PLUS, "+", sc);
       case '*': advance(ctx); if (peek(ctx) == '=') { advance(ctx); bscc_error(ctx, ctx->line, ctx->col, "[E0001] BS 不支持复合赋值 '*='。改法: 写完整赋值形式 x = x * 表达式"); return punct_token(ctx, TOK_ASSIGN, "=", sc); } return punct_token(ctx, TOK_STAR, "*", sc);
       case '%': advance(ctx); if (peek(ctx) == '=') { advance(ctx); bscc_error(ctx, ctx->line, ctx->col, "[E0001] BS 不支持复合赋值 '%='。改法: 写完整赋值形式 x = x % 表达式"); return punct_token(ctx, TOK_ASSIGN, "=", sc); } return punct_token(ctx, TOK_PERCENT, "%", sc);
        case '(': advance(ctx); return punct_token(ctx, TOK_LPAREN, "(", sc);
        case ')': advance(ctx); return punct_token(ctx, TOK_RPAREN, ")", sc);
        case ']': advance(ctx); return punct_token(ctx, TOK_RBRACKET, "]", sc);
        case ',': advance(ctx); return punct_token(ctx, TOK_COMMA, ",", sc);
        case '{': advance(ctx); return punct_token(ctx, TOK_LBRACE, "{", sc);
        case '}': advance(ctx); return punct_token(ctx, TOK_RBRACE, "}", sc);
        case ';': advance(ctx); return punct_token(ctx, TOK_SEMICOLON, ";", sc);
        case '@': advance(ctx); return punct_token(ctx, TOK_AT, "@", sc);
        case '^': advance(ctx); if (peek(ctx) == '=') { advance(ctx); bscc_error(ctx, ctx->line, ctx->col, "[E0001] BS 不支持复合赋值 '^='。改法: 写完整赋值形式 x = x ^ 表达式"); return punct_token(ctx, TOK_ASSIGN, "=", sc); } return punct_token(ctx, TOK_BIT_XOR, "^", sc);
        case '-': advance(ctx); if (peek(ctx) == '>') { advance(ctx); return punct_token(ctx, TOK_ARROW, "->", sc); } if (peek(ctx) == '=') { advance(ctx); bscc_error(ctx, ctx->line, ctx->col, "[E0001] BS 不支持复合赋值 '-='。改法: 写完整赋值形式 x = x - 表达式"); return punct_token(ctx, TOK_ASSIGN, "=", sc); } return punct_token(ctx, TOK_MINUS, "-", sc);
        case '/': advance(ctx);
            if (peek(ctx) == '/') { skip_comment(ctx); return lexer_next_token(ctx); }
            if (peek(ctx) == '*') { advance(ctx); while (ctx->pos < ctx->source_len) { if (peek(ctx) == '*' && ctx->pos + 1 < ctx->source_len && ctx->source[ctx->pos + 1] == '/') { advance(ctx); advance(ctx); break; } advance(ctx); } return lexer_next_token(ctx); }
            if (peek(ctx) == '=') { advance(ctx); bscc_error(ctx, ctx->line, ctx->col, "[E0001] BS 不支持复合赋值 '/='。改法: 写完整赋值形式 x = x / 表达式"); return punct_token(ctx, TOK_ASSIGN, "=", sc); }
            return punct_token(ctx, TOK_SLASH, "/", sc);
        case '=': advance(ctx); if (peek(ctx) == '=') { advance(ctx); return punct_token(ctx, TOK_EQ, "==", sc); } return punct_token(ctx, TOK_ASSIGN, "=", sc);
        case '!': advance(ctx); if (peek(ctx) == '=') { advance(ctx); return punct_token(ctx, TOK_NE, "!=", sc); } return punct_token(ctx, TOK_NOT, "!", sc);
        case '<': advance(ctx); if (peek(ctx) == '=') { advance(ctx); return punct_token(ctx, TOK_LE, "<=", sc); } if (peek(ctx) == '<') { advance(ctx); return punct_token(ctx, TOK_SHL, "<<", sc); } return punct_token(ctx, TOK_LT, "<", sc);
        case '>': advance(ctx); if (peek(ctx) == '=') { advance(ctx); return punct_token(ctx, TOK_GE, ">=", sc); } if (peek(ctx) == '>') { advance(ctx); return punct_token(ctx, TOK_SHR, ">>", sc); } return punct_token(ctx, TOK_GT, ">", sc);
        case '&': advance(ctx); if (peek(ctx) == '&') { advance(ctx); return punct_token(ctx, TOK_AND, "&&", sc); } if (peek(ctx) == '=') { advance(ctx); bscc_error(ctx, ctx->line, ctx->col, "[E0001] BS 不支持复合赋值 '&='。改法: 写完整赋值形式 x = x & 表达式"); return punct_token(ctx, TOK_ASSIGN, "=", sc); } return punct_token(ctx, TOK_BIT_AND, "&", sc);
        case '|': advance(ctx); if (peek(ctx) == '|') { advance(ctx); return punct_token(ctx, TOK_OR, "||", sc); } if (peek(ctx) == '=') { advance(ctx); bscc_error(ctx, ctx->line, ctx->col, "[E0001] BS 不支持复合赋值 '|='。改法: 写完整赋值形式 x = x | 表达式"); return punct_token(ctx, TOK_ASSIGN, "=", sc); } return punct_token(ctx, TOK_BIT_OR, "|", sc);
        case '.': advance(ctx);
            if (peek(ctx) == '.') {
                advance(ctx);
                if (peek(ctx) == '.') { advance(ctx); return punct_token(ctx, TOK_VARIADIC, "...", sc); }
                bscc_error(ctx, ctx->line, ctx->col, "[E0001] 非法运算符 '..': 不支持范围运算符, 请用显式 loop 循环替代"); return make_token(ctx, TOK_ERROR);
            }
            return punct_token(ctx, TOK_DOT, ".", sc);
        case ':': advance(ctx); if (peek(ctx) == ':') { advance(ctx); bscc_error(ctx, ctx->line, ctx->col, "[E0001] 非法运算符 '::': 不支持命名空间, BS 使用平坦命名空间, 用 import 导入"); return make_token(ctx, TOK_ERROR); } return punct_token(ctx, TOK_COLON, ":", sc);
        case '\'': advance(ctx); bscc_error(ctx, ctx->line, ctx->col, "[E0006] 字符字面量不被支持: 请使用整数 0x41 或字符串 \"A\""); return make_token(ctx, TOK_ERROR);
        case '?': advance(ctx); bscc_error(ctx, ctx->line, ctx->col, "[E0001] 非法运算符 '?': 不支持三元运算符, 请使用 when/else 或 match"); return make_token(ctx, TOK_ERROR);
        default: advance(ctx); { char bb[8]; fmt_diag_byte(bb, sizeof bb, c); bscc_error(ctx, ctx->line, ctx->col, "[E0001] 意外的字符 '%s': 此处不允许出现该字符", bb); } return make_token(ctx, TOK_ERROR);
    }
}

/* ================================================================
 * 语法分析器 (Parser)
 * ================================================================ */

static CompilerContext *parser_ctx = NULL;
static const char *current_source_file = NULL;
static Token current_token;
static Token peek_token;

/* ---- 源文件名 intern 池 ----
 * AST 节点的 source_file 指向池中稳定指针，避免引用被释放的临时路径
 * （如 merge_imports 中 free(full_path) 后造成的悬空指针）。
 * 生命周期 = 整个进程（AST arena 不做逐节点释放，池常驻）。 */
/* 池按需求增长：旧版固定 256 且池满后直接 `return path`，而调用方
 * merge_imports() 紧接着 free(full_path)（:2171）⇒ AST 节点的 source_file
 * 变悬垂指针，语义阶段报诊断时 UAF（bug 2026-11-26）。
 * 新口径：**绝不返回调用方指针**；池满就扩容，扩容/OOM 兜底用稳定字面量。 */
static const char **src_file_pool = NULL;
static int src_file_pool_count = 0;
static int src_file_pool_cap = 0;
static const char* intern_source_file(const char *path) {
    if (!path) return NULL;
    if (!path[0]) path = "<unknown>";
    for (int i = 0; i < src_file_pool_count; i++)
        if (strcmp(src_file_pool[i], path) == 0) return src_file_pool[i];
    if (src_file_pool_count >= src_file_pool_cap) {
        int cap = src_file_pool_cap > 0 ? src_file_pool_cap * 2 : 64;
        const char **grown = (const char**)realloc(src_file_pool, (size_t)cap * sizeof(*grown));
        if (!grown) return "<unknown>";
        src_file_pool = grown;
        src_file_pool_cap = cap;
    }
    const char *copy = strdup(path);
    if (!copy) return "<unknown>";
    src_file_pool[src_file_pool_count++] = copy;
    return copy;
}

static void parser_error(const char *fmt, ...) {
    va_list args; va_start(args, fmt);
    char buffer[1024]; vsnprintf(buffer, sizeof(buffer), fmt, args); va_end(args);
    bscc_error(parser_ctx, current_token.line, current_token.col, "%s", buffer);
}

/* 有界追加：诊断提示里的字段名/函数名直接来自输入，用 strcat 拼 100+ 个
 * 字段就会打穿固定长度的栈缓冲（ASan 实测 stack-buffer-overflow；100 个
 * 字段名足够越过 1KB）。诊断可以截断，内存不可以越界。 */
static void diag_strcat(char *dst, size_t cap, const char *src) {
    if (!dst || cap == 0 || !src) return;
    size_t used = strlen(dst);
    if (used + 1 >= cap) return;
    strncat(dst, src, cap - used - 1);
}

/* 解析递归硬限。本语言没有 goto/label，嵌套只能来自括号、一元运算与
 * 缩进块；不设限时一份 5000 层括号的输入会把 C 栈打穿（实测 SIGSEGV，
 * 而「对畸形输入给诊断而不是崩溃」是编译器本层的契约）。与 bshost 侧
 * expr_depth（默认 128）同族。
 *
 * ★上限不能只按语义拍 128：这个解析器**每层很贵**。一次括号嵌套要走
 *   parse_primary → parse_paren → parse_expr → 十余个二元运算层，而沿途
 *   每个函数都按值带一份 4 KB 的 Token（MAX_TOKEN_LEN=4096），实测约
 *   **32 KB / 层**（-O2, x86-64）。于是 128 层要吃掉 4 MB 栈：
 *     8 MB 栈 → n=130 报 [E1006]（正常）
 *     4 MB / 2 MB 栈 → n=130 **SIGSEGV**（护栏还没轮到就先把栈打穿了）
 *   而 Windows 主线程默认栈只有 1 MB ⇒ 一个 25 层嵌套的表达式就能崩。
 *   ⇒ 上限按 RLIMIT_STACK 折算（每层按 64 KB 计，含 2 倍余量），并给
 *   ASan 档单独收紧（红区让每帧变得更大：实测 8 MB 栈上约 120 层就崩）。 */
#define BSCC_PARSE_MAX_DEPTH 128

static int parse_depth_limit(void) {
#ifdef __SANITIZE_ADDRESS__
    /* ASan 给每个栈对象加红区，实测每层约 64 KB；留一倍余量 */
    return 32;
#elif defined(_WIN32)
    /* 主线程默认 1 MB；64 KB/层 ⇒ 16 层是稳的 */
    return 16;
#else
    static int cached = 0;
    if (cached > 0) return cached;
    int lim = BSCC_PARSE_MAX_DEPTH;
    struct rlimit rl;
    if (getrlimit(RLIMIT_STACK, &rl) == 0 && rl.rlim_cur != RLIM_INFINITY) {
        unsigned long long per = 64ull * 1024ull;          /* 32 KB 实测 + 100% 余量 */
        unsigned long long n = (unsigned long long)rl.rlim_cur / per;
        if (n < 8) n = 8;                                   /* 再小的栈也不给 0 */
        if (n > (unsigned long long)BSCC_PARSE_MAX_DEPTH) n = BSCC_PARSE_MAX_DEPTH;
        lim = (int)n;
    }
    cached = lim;
    return cached;
#endif
}

static int parse_expr_depth = 0;
static int parse_block_depth = 0;

typedef struct {
    CompilerContext *ctx;
    Token current;
    Token peek;
} ParserState;

static ParserState save_parser_state(void) {
    ParserState s = { parser_ctx, current_token, peek_token };
    return s;
}

static void restore_parser_state(ParserState s) {
    parser_ctx = s.ctx;
    current_token = s.current;
    peek_token = s.peek;
}

static void next_token(void) { current_token = peek_token; peek_token = lexer_next_token(parser_ctx); }
static bool expect_token(TokenType expected) { if (current_token.type == expected) { next_token(); return true; } parser_error("语法错误: 期望 %s, 得到 %s ('%s')", token_type_name(expected), token_type_name(current_token.type), current_token.lexeme); return false; }
static bool check_token(TokenType t) { return current_token.type == t; }
static bool check_peek(TokenType t) { return peek_token.type == t; }

/* ---- AST Arena: 批量分配节点，整体释放 ---- */
typedef struct ASTArenaChunk {
    struct ASTArenaChunk *next;
    size_t used;
    size_t capacity;
    /* data follows */
} ASTArenaChunk;

static ASTArenaChunk *ast_arena_head = NULL;
static int ast_live_nodes = 0;

static ASTNode* arena_alloc_node(void) {
    size_t need = sizeof(ASTNode);
    /* 空间对齐到 16 字节 */
    need = (need + 15) & ~(size_t)15;

    if (!ast_arena_head || ast_arena_head->used + need > ast_arena_head->capacity) {
        size_t cap = 4096 * sizeof(ASTNode);  /* ~480 KB per chunk（指针化后） */
        ASTArenaChunk *c = malloc(sizeof(ASTArenaChunk) + cap);
        /* OOM 优雅退出（2026-12-27）： historically 这里返回 NULL，而
         * new_ast_node 的 70 个调用点多数未检查 NULL，最终在结构体偏移
         * 0x1044 处 SIGSEGV。编译器是一次性进程，宁可 stderr 一行诊断 +
         * exit(1)，把崩溃换成可判定的失败。 */
        if (!c) {
            fprintf(stderr, "bscc: 内存不足：无法为 AST 节点分配编译上下文\n");
            exit(1);
        }
        c->used = 0;
        c->capacity = cap;
        c->next = ast_arena_head;
        ast_arena_head = c;
    }

    ASTNode *n = (ASTNode *)((char *)(ast_arena_head + 1) + ast_arena_head->used);
    ast_arena_head->used += need;
    return n;
}

/* ================================================================
 * D-04 teardown（2026-11-19）：退出前全量回收，detect_leaks=1 可绿。
 *   登记式：字符串缓冲（read_string）与 AST 根在此登记，atexit 统一回收——
 *   编译器是一次性进程，按值复制的 Token.str_val 无法安全逐点 free
 *   （peek/current 同指针多次入 AST），登记表是唯一不漏不重的形态。
 * ================================================================ */
typedef struct StrEntry { void *p; struct StrEntry *next; } StrEntry;
static StrEntry *g_str_registry = NULL;
static ASTNode *g_ast_roots[8] = {0};
static int g_ast_root_count = 0;

static void registry_add_str(void *p) {
    if (!p) return;
    StrEntry *e = malloc(sizeof(StrEntry));
    if (!e) return; /* 登记失败仅损失回收，不影响编译正确性 */
    e->p = p; e->next = g_str_registry; g_str_registry = e;
}

static void registry_add_ast(ASTNode *root) {
    if (!root || g_ast_root_count >= 8) return;
    g_ast_roots[g_ast_root_count++] = root;
}

static void ast_free_annotations(ASTNode *n) {
    if (!n) return;
    if (n->children) {
        for (int i = 0; i < n->child_count; i++) {
            if (n->children[i]) ast_free_annotations(n->children[i]); /* 语法失败路径的残缺节点 child 可为 NULL */
        }
        free(n->children); n->children = NULL; n->child_count = 0; n->child_capacity = 0;
    }
    if (n->type_annotation) { free(n->type_annotation); n->type_annotation = NULL; }
}

static void ast_arena_free_all(void);
/* strdup 进登记表：语义标注多挂在孤儿节点上（重排/替换后根不可达），
   ast_free 收不到 —— 8 处标注分配统一走此 helper，atexit 兜底。 */
static char *sem_strdup(const char *s) {
    char *d = strdup(s);
    registry_add_str(d);
    return d;
}

static void registry_clear_asts(void) { g_ast_root_count = 0; }

static void bscc_teardown_atexit(void) {
    for (int i = 0; i < g_ast_root_count; i++) ast_free_annotations(g_ast_roots[i]);
    g_ast_root_count = 0;
    ast_arena_free_all();
    /* 指针可能同时挂在 AST 节点与登记表（sem_strdup 的串既被 ast_free 放、
       也在表里；孤儿节点则只靠表）——必须去重，否则 double free。
     * ★2026-11-23 由 O(N²) 线性扫改为**开放寻址哈希** O(N)（bug.md §405）：
     *   原先这里写的是「一次性 O(N²) 去重最稳」——「最稳」没错，但**没量过代价**：
     *   sem_strdup 每个表达式节点登记一次，而语义标注挂满全树。实测
     *   `L4-domain/gui/gui_surface.bs` 单份 `--check` **18.5s**，其中 PROGRESS
     *   五行（读/词法/语法/语义/折叠）只花 **187ms** —— 其余全在这一段。
     *   `sema_cross` 的 782 份语料里这类大文件是长尾，正是 D-10「1470s 跑不完」
     *   的超线性真凶（上一轮把热点误判为 semantic_check 的视图 do-while，
     *   那份视图循环是 O(N·L) 但 N 只有 2-3 个 view，量级差着数量级）。 */
    int n = 0;
    for (StrEntry *e = g_str_registry; e; e = e->next) n++;
    if (n == 0) { g_str_registry = NULL; return; }
    size_t cap = 16;
    while (cap < (size_t)n * 2 + 1) cap <<= 1;
    void **tab = calloc(cap, sizeof(void *));
    if (!tab) {
        /* 哈希表分配失败：退回「不去重直接放」。这条路可能 double free ——
           说清楚「这一半今天没验」，比假装验过好（§77.2）。 */
        StrEntry *e = g_str_registry;
        while (e) { StrEntry *nx = e->next; free(e->p); free(e); e = nx; }
        g_str_registry = NULL;
        return;
    }
    StrEntry *e = g_str_registry;
    while (e) {
        StrEntry *nx = e->next;
        size_t h = ((uintptr_t)e->p >> 4) & (cap - 1);
        while (tab[h] && tab[h] != e->p) h = (h + 1) & (cap - 1);
        if (tab[h] == e->p) { free(e); }        /* 重复：只放登记项，串留给首个 */
        else { tab[h] = e->p; free(e->p); }
        free(e);
        e = nx;
    }
    free(tab);
    g_str_registry = NULL;
}
static void ast_arena_free_all(void) {
    ASTArenaChunk *c = ast_arena_head;
    while (c) {
        ASTArenaChunk *next = c->next;
        free(c);
        c = next;
    }
    ast_arena_head = NULL;
}

static ASTNode* new_ast_node(ASTNodeType type, Token tok) {
    ASTNode *n = arena_alloc_node();
    if (!n) return NULL;
    ast_live_nodes++;
    n->type = type; n->token = tok; n->children = NULL;
    n->child_count = 0; n->child_capacity = 0;
    n->parent = NULL; n->type_annotation = NULL;
    n->line = tok.line; n->col = tok.col; n->source_file = (char*)intern_source_file(current_source_file);
    return n;
}

static void add_child(ASTNode *p, ASTNode *c) {
    if (!p || !c) return;
    if (p->child_count >= p->child_capacity) {
        int nc = p->child_capacity == 0 ? 4 : p->child_capacity * 2;
        ASTNode **a = realloc(p->children, nc * sizeof(ASTNode*));
        if (!a) return;
        p->children = a; p->child_capacity = nc;
    }
    p->children[p->child_count++] = c; c->parent = p;
}

/* ---- 前向声明 ---- */
static ASTNode* parse_expr(void);
static ASTNode* parse_type_expr(void);
static ASTNode* parse_primary(void);
static ASTNode* parse_stmt(void);
static ASTNode* parse_block(int base_indent);

/* ---- 类型表达式解析 ---- */
static ASTNode* parse_type_expr(void) {
    if (check_token(TOK_LBRACKET)) {
        /* v0.1.0 静态表类型: [ViewName; N] 或 [ViewName; _]（_ = 行数由字面量推导） */
        next_token();
        if (!check_token(TOK_IDENT)) {
            parser_error("[E0004] 表类型需要视图元素类型. 改法: let T: [行视图名; 行数或 _] = [...]");
            return NULL;
        }
        ASTNode *n = new_ast_node(AST_TABLE_TYPE, current_token);
        add_child(n, new_ast_node(AST_TYPE_NAME, current_token));
        next_token();
        if (!check_token(TOK_SEMICOLON)) {
            parser_error("[E0004] 表类型缺少数目分隔. 改法: 写成 [视图名; 行数] 或 [视图名; _]");
            return NULL;
        }
        next_token();
        int cnt = -1;
        if (check_token(TOK_INTEGER)) { cnt = (int)current_token.value.int_val; next_token(); }
        else if (check_token(TOK_IDENT) && strcmp(current_token.lexeme, "_") == 0) { cnt = -1; next_token(); }
        else {
            parser_error("[E0004] 表行数须为整数字面量或 _（推导）. 改法: [视图名; 3] 或 [视图名; _]");
            return NULL;
        }
        if (!check_token(TOK_RBRACKET)) {
            parser_error("[E0004] 表类型未闭合. 改法: 以 ] 收尾, 例如 [视图名; _]");
            return NULL;
        }
        next_token();
        n->token.value.int_val = cnt;
        return n;
    }
    if (check_token(TOK_BIT_AND)) {
        next_token();
        bool is_mut = false;
        ASTNode *inner = parse_type_expr();
        if (!inner) return NULL;
        ASTNode *n = new_ast_node(AST_BORROW_TYPE, current_token);
        add_child(n, inner);
        return n;
    }
    if (check_token(TOK_STAR)) {
        next_token();
        ASTNode *inner = parse_type_expr();
        if (!inner) return NULL;
        ASTNode *n = new_ast_node(AST_TYPE_PTR, current_token);
        add_child(n, inner);
        return n;
    }
    if (check_token(TOK_FN)) {
        /* 类型化函数指针: fn(Ptr, Ptr, I32) -> I32  (view 字段与形参, v0.3.0) */
        next_token();
        ASTNode *n = new_ast_node(AST_TYPE_FN, current_token);
        expect_token(TOK_LPAREN);
        while (check_token(TOK_NEWLINE)) next_token();
        while (!check_token(TOK_RPAREN) && !check_token(TOK_EOF)) {
            while (check_token(TOK_NEWLINE)) next_token();
            if (check_token(TOK_RPAREN)) break;
            ASTNode *pt = parse_type_expr();
            if (!pt) return NULL;
            if (pt->type == AST_TYPE_FN) {
                parser_error("函数指针类型不允许嵌套 fn(...)；参数用基本类型/view/Ptr");
                return NULL;
            }
            add_child(n, pt);
            while (check_token(TOK_NEWLINE)) next_token();
            if (check_token(TOK_COMMA)) { next_token(); } else break;
        }
        expect_token(TOK_RPAREN);
        expect_token(TOK_ARROW);
        ASTNode *rt = parse_type_expr();
        if (!rt) return NULL;
        if (rt->type == AST_TYPE_FN) {
            parser_error("函数指针类型不允许嵌套 fn(...)；返回类型用基本类型/view/Ptr/Void");
            return NULL;
        }
        add_child(n, rt);
        return n;
    }
    if (check_token(TOK_IDENT)) {
        const char *tok_text = current_token.lexeme;
        if (tok_text && tok_text[0] >= 'a' && tok_text[0] <= 'z') {
            if (strcmp(tok_text, "string") != 0 && strcmp(tok_text, "bool") != 0 &&
                strcmp(tok_text, "void") != 0) {
                /* 先修正, 再用修正后的名字报错 (含正确写法)。
                 * 指针化后 lexeme 是共享词素，诊断副本须另建（2026-12-27）。 */
                char fixed[64];
                size_t fl = strlen(tok_text);
                if (fl >= sizeof fixed) fl = sizeof fixed - 1;
                memcpy(fixed, tok_text, fl);
                fixed[fl] = '\0';
                fixed[0] = (char)(fixed[0] - 32);
                bscc_error(parser_ctx, current_token.line, current_token.col,
                    "[E0004] 类型名首字母须大写 → %s。改法: 使用大写形式", fixed);
            }
        }
        ASTNode *n = new_ast_node(AST_TYPE_NAME, current_token);
        next_token();
        return n;
    }
    parser_error("语法错误: 期望类型表达式, 得到 '%s'. 有效类型: I8, I16, I32, I64, U8, U16, U32, U64, F32, F64, Bool, Ptr, string, Void, Args 或 view 名称", current_token.lexeme);
    return NULL;
}

/* ---- 辅助解析函数 ---- */
/* 类型 AST → 规范化字符串:
 *   AST_TYPE_NAME  "I32" / "Ptr" / view名
 *   AST_TYPE_PTR   "*" + inner
 *   AST_BORROW_TYPE "&" + inner
 *   AST_TYPE_FN    "fn(仿,仿...)->返回"
 * 用于 view 字段类型、签名比较与错误消息。 */
static char canon_buf[512];
static size_t canon_pos = 0;
static void canon_reset(void) { canon_pos = 0; canon_buf[0] = '\0'; }
static void canon_append(const char *s) {
    size_t n = strlen(s);
    if (canon_pos + n + 1 < sizeof(canon_buf)) { memcpy(canon_buf + canon_pos, s, n); canon_pos += n; canon_buf[canon_pos] = '\0'; }
}
static void type_ast_to_canon_(ASTNode *t) {
    if (!t) { canon_append("?"); return; }
    switch (t->type) {
        case AST_TYPE_NAME: canon_append(t->token.lexeme); break;
        case AST_TYPE_PTR:
            canon_append("*");
            if (t->child_count > 0) type_ast_to_canon_(t->children[0]);
            break;
        case AST_BORROW_TYPE:
            canon_append("&");
            if (t->child_count > 0) type_ast_to_canon_(t->children[0]);
            break;
        case AST_TYPE_FN: {
            canon_append("fn(");
            for (int i = 0; i < t->child_count - 1; i++) {
                if (i > 0) canon_append(",");
                type_ast_to_canon_(t->children[i]);
            }
            canon_append(")->");
            if (t->child_count > 0) type_ast_to_canon_(t->children[t->child_count - 1]);
            break;
        }
        default: canon_append("?"); break;
    }
}
static const char *type_ast_to_canon(ASTNode *t) {
    canon_reset();
    if (t) type_ast_to_canon_(t);
    if (t && t->type != AST_TYPE_FN && t->token.lexeme) return t->token.lexeme; /* 单名类型直接用原始名 */
    return canon_buf;
}
/* 判断类型串是否为类型化函数指针 "fn(...)" */
static int is_fnptr_type(const char *t) { return t && strncmp(t, "fn(", 3) == 0; }
/* 函数符号 → 规范化签名 "fn(参,参)->返"; 不可取址时返回 NULL */
static const char *fnptr_sig_of_function(Symbol *s) {
    if (!s || s->type != SYM_FUNCTION) return NULL;
    canon_reset();
    canon_append("fn(");
    for (int i = 0; i < s->param_count; i++) {
        if (i > 0) canon_append(",");
        canon_append(s->param_types[i] ? s->param_types[i] : "Ptr");
    }
    canon_append(")->");
    /* 无返回类型声明的函数存为 "void"，与字段签名的 "Void" 归一（规范 §6.6.1） */
    const char *frt = s->return_type;
    canon_append((frt && strcmp(frt, "void") != 0) ? frt : "Void");
    return canon_buf;
}

static ASTNode* parse_literal(void) { ASTNode *n = new_ast_node(AST_LITERAL_EXPR, current_token); next_token(); return n; }
static ASTNode* parse_ident(void) { ASTNode *n = new_ast_node(AST_IDENT_EXPR, current_token); next_token(); return n; }

static ASTNode* parse_paren(void) {
    expect_token(TOK_LPAREN); ASTNode *e = parse_expr();
    if (!e) return NULL;
    expect_token(TOK_RPAREN);
    return e;
}

static ASTNode* parse_borrow(void) {
    ASTNode *n = new_ast_node(AST_BORROW_EXPR, current_token);
    expect_token(TOK_BIT_AND);
    ASTNode *e = parse_primary(); if (e) add_child(n, e);
    return n;
}

static ASTNode* parse_call(void) {
    ASTNode *n = new_ast_node(AST_CALL_EXPR, current_token);
    if (check_token(TOK_IDENT)) { add_child(n, new_ast_node(AST_IDENT_EXPR, current_token)); next_token(); }
    expect_token(TOK_LPAREN);
    while (check_token(TOK_NEWLINE)) next_token();
    while (!check_token(TOK_RPAREN) && !check_token(TOK_EOF)) {
        ASTNode *a = parse_expr(); if (a) add_child(n, a);
        if (check_token(TOK_COMMA)) { next_token(); while (check_token(TOK_NEWLINE)) next_token(); } else break;
    }
    expect_token(TOK_RPAREN); return n;
}

static ASTNode* parse_primary(void);
static ASTNode* parse_primary_inner(void);
static ASTNode* parse_view_construct(void);

/* 包一层只为计深度：parse_primary 里有多处 return，逐个配对递减太容易漏，
 * 于是把原函数体改成 parse_primary_inner，由本包装器统一增减。 */
static ASTNode* parse_primary(void) {
    int depth_limit = parse_depth_limit();
    if (parse_expr_depth >= depth_limit) {
        parser_error("[E1006] 表达式嵌套过深（超过 %d 层）：请拆成临时变量，或简化括号/一元运算嵌套", depth_limit);
        return NULL;
    }
    parse_expr_depth++;
    ASTNode *node = parse_primary_inner();
    parse_expr_depth--;
    return node;
}

static ASTNode* parse_primary_inner(void) {

    ASTNode *node = NULL;
    switch (current_token.type) {
        case TOK_IDENT:
        case TOK_VIEW: case TOK_FN: case TOK_LOOP: case TOK_RETURN:
        case TOK_BREAK: case TOK_CONTINUE: case TOK_TRAP: case TOK_LET:
        case TOK_CONST: case TOK_IMPORT: case TOK_EXTERN: case TOK_WHEN: case TOK_ELSE:
        case TOK_AS:
            /* 视图构造仅允许 标识符'{' 触发; 关键字后随 '{' 走各自分支, 防止
             * parse_view_construct 因类型名缺失且不消费 token 而无限互递归 */
            if (check_peek(TOK_LPAREN)) { node = parse_call(); break; }
            if (current_token.type == TOK_IDENT && check_peek(TOK_LBRACE)) { node = parse_view_construct(); break; }
            /* 'when'/'else' 关键字出现在表达式位置: 造 IDENT 节点交由语义层
             * 报专项 E0004 (parse_ident 对关键字 token 会报语法错) */
            if (current_token.type == TOK_WHEN || current_token.type == TOK_ELSE) {
                node = new_ast_node(AST_IDENT_EXPR, current_token); next_token();
                while (!check_token(TOK_EOF) && !check_token(TOK_NEWLINE) && !check_token(TOK_RBRACE)) next_token();
                break;
            }
            node = parse_ident(); break;
        case TOK_INTEGER: case TOK_FLOAT: case TOK_STRING:
        case TOK_TRUE: case TOK_FALSE: case TOK_NULL: return parse_literal();
        case TOK_LPAREN: node = parse_paren(); break;
        case TOK_BIT_AND: node = parse_borrow(); break;
        case TOK_NOT: { Token t = current_token; next_token(); ASTNode *o = parse_primary(); node = new_ast_node(AST_UNARY_EXPR, t); if (o) add_child(node, o); break; }
        case TOK_MINUS: { Token t = current_token; next_token(); ASTNode *o = parse_primary(); node = new_ast_node(AST_UNARY_EXPR, t); if (o) add_child(node, o); break; }
        case TOK_STAR: { Token t = current_token; next_token(); ASTNode *o = parse_primary(); node = new_ast_node(AST_DEREF_EXPR, t); if (o) add_child(node, o); break; }
        case TOK_SIZEOF: { 
            Token t = current_token; 
            next_token(); 
            expect_token(TOK_LPAREN); 
            ASTNode *type_node = parse_type_expr(); 
            expect_token(TOK_RPAREN); 
            node = new_ast_node(AST_SIZEOF_EXPR, t); 
            if (type_node) add_child(node, type_node); 
            break; 
        }
        case TOK_OFFSET_OF: { 
            Token t = current_token; 
            next_token(); 
            expect_token(TOK_LPAREN); 
            ASTNode *type_node = parse_type_expr(); 
            expect_token(TOK_DOT); 
            ASTNode *field_node = parse_ident(); 
            expect_token(TOK_RPAREN); 
            node = new_ast_node(AST_OFFSET_OF_EXPR, t); 
            if (type_node) add_child(node, type_node); 
            if (field_node) add_child(node, field_node); 
            break; 
        }
        case TOK_LBRACKET: {
            /* v0.1.0 静态表字面量: [ ViewName {..}, ViewName {..}, ... ] */
            ASTNode *tbl = new_ast_node(AST_TABLE_LITERAL, current_token);
            next_token();
            while (check_token(TOK_NEWLINE)) next_token();
            while (!check_token(TOK_RBRACKET) && !check_token(TOK_EOF)) {
                ASTNode *e = parse_expr();
                if (!e) { parser_error("[E0004] 静态表元素解析失败. 改法: 每个元素是完整字段初始化的视图构造 ViewName { f1: v1, f2: v2, ... }"); return NULL; }
                add_child(tbl, e);
                while (check_token(TOK_NEWLINE)) next_token();
                if (check_token(TOK_COMMA)) { next_token(); while (check_token(TOK_NEWLINE)) next_token(); continue; }
                break;
            }
            expect_token(TOK_RBRACKET);
            node = tbl;
            break;
        }
        default: parser_error("语法错误: 意外的 token '%s' ('%s')", token_type_name(current_token.type), current_token.lexeme); return NULL;
    }
    while (1) {
        if (check_token(TOK_DOT)) {
            next_token(); Token field_tok = current_token; ASTNode *f = parse_ident();
            ASTNode *a = new_ast_node(AST_FIELD_ACCESS, field_tok);
            add_child(a, node); add_child(a, f); node = a;
            /* 检查是否是 module.func(args) 形式 */
            if (check_token(TOK_LPAREN)) {
                next_token();
                while (check_token(TOK_NEWLINE)) next_token();
                ASTNode *call = new_ast_node(AST_CALL_EXPR, field_tok);
                add_child(call, node); /* module.func 作为函数名 */
                while (!check_token(TOK_RPAREN) && !check_token(TOK_EOF)) {
                    ASTNode *arg = parse_expr();
                    if (arg) add_child(call, arg);
                    if (check_token(TOK_COMMA)) { next_token(); while (check_token(TOK_NEWLINE)) next_token(); } else break;
                }
                expect_token(TOK_RPAREN);
                node = call;
            }
        }
        else break;
    }
    return node;
}

static int precedence(TokenType t) {
    switch (t) {
        case TOK_OR: return 2; case TOK_AND: return 3;
        case TOK_EQ: case TOK_NE: return 4;
        case TOK_LT: case TOK_GT: case TOK_LE: case TOK_GE: return 5;
        case TOK_BIT_OR: return 6;
        case TOK_BIT_XOR: return 7;
        case TOK_BIT_AND: return 8;
        case TOK_SHL: case TOK_SHR: return 9;
        case TOK_PLUS: case TOK_MINUS: return 10;
        case TOK_STAR: case TOK_SLASH: case TOK_PERCENT: return 11;
        default: return -1;
    }
}

static ASTNode* parse_binary(int min_p) {
    ASTNode *left = parse_primary();
    if (!left) return NULL;
    while (1) {
        /* 处理 as 类型转换（作为后缀操作符） */
        while (check_token(TOK_AS)) {
            ASTNode *c = new_ast_node(AST_TYPE_CAST, current_token);
            add_child(c, left); next_token();
            /* as 后只接受简单类型名或借用类型，不递归 parse_type_expr 以避免吞噬过多 token */
            ASTNode *t = NULL;
            if (check_token(TOK_IDENT)) {
                t = new_ast_node(AST_TYPE_NAME, current_token); next_token();
            } else if (check_token(TOK_STAR)) {
                t = parse_type_expr();
            } else if (check_token(TOK_BIT_AND)) {
                t = parse_type_expr();
            } else if (check_token(TOK_LBRACKET)) {
                t = parse_type_expr();
            } else {
                parser_error("语法错误: 'as' 后需要类型名. 正确写法: 表达式 as 类型, 例如: x as I32, ptr as *ViewType"); break;
            }
            if (t) add_child(c, t);
            left = c;
        }
        int p = precedence(current_token.type);
        if (p < min_p || p < 0) break;
        Token op = current_token; next_token();
        ASTNode *right = parse_binary(p + 1);
        if (!right) return NULL;
        ASTNode *n = new_ast_node(AST_BINARY_EXPR, op);
        add_child(n, left); add_child(n, right); left = n;
    }
    return left;
}

static ASTNode* parse_expr(void) {
    ASTNode *left = parse_binary(0);
    if (!left) return NULL;
    return left;
}

/* ---- 辅助解析函数 ----
 * match 已从语言中移除（与 when/else 冗余）。此处只发出明确诊断并跳过整个
 * match 构造，保证后续解析继续；返回一个占位整数字面量避免空节点级联。
 * 迁移写法: let mut r: T = 缺省值; when 条件: r = A else: r = B */

 static ASTNode* parse_block(int base_indent) {
     int depth_limit = parse_depth_limit();
     if (parse_block_depth >= depth_limit) {
         parser_error("[E1007] 语句块嵌套过深（超过 %d 层）：请拆分函数或减少缩进层级", depth_limit);
         return NULL;
     }
     parse_block_depth++;
     ASTNode *n = new_ast_node(AST_BLOCK, current_token);
     while (!check_token(TOK_EOF)) {
         if (current_token.col <= base_indent && current_token.type != TOK_NEWLINE) break;
         while (check_token(TOK_NEWLINE)) next_token();
         if (check_token(TOK_EOF)) break;
         if (current_token.col <= base_indent) break;
         ASTNode *s = parse_stmt();
         if (s) add_child(n, s); else next_token();
         while (check_token(TOK_SEMICOLON)) next_token();
         while (check_token(TOK_NEWLINE)) next_token();
     }
     parse_block_depth--;
     return n;
 }

static ASTNode* parse_let(void) {
    ASTNode *n = new_ast_node(AST_LET_STMT, current_token);
    expect_token(TOK_LET);
    /* 统一可变性: let 默认可变; 兼容旧写法 `let mut` (mut 作无操作处理) */
    if (check_token(TOK_IDENT)) { add_child(n, new_ast_node(AST_IDENT_EXPR, current_token)); next_token(); }
    else { parser_error("语法错误: let 语句需要变量名. 正确写法: let 变量名: 类型 = 表达式"); return n; }
    if (check_token(TOK_COLON)) { next_token(); ASTNode *t = parse_type_expr(); if (t) add_child(n, t); }
    else { parser_error("语法错误: let 语句缺少类型注解. 正确写法: let 变量名: 类型 = 表达式, 例如: let x: I32 = 42"); }
    if (check_token(TOK_ASSIGN)) { next_token(); ASTNode *v = parse_expr(); if (v) add_child(n, v); }
    return n;
}

static ASTNode* parse_fn(void);
static ASTNode* parse_import(void) {
    ASTNode *n = new_ast_node(AST_IMPORT, current_token);
    expect_token(TOK_IMPORT);
    if (check_token(TOK_STRING)) { add_child(n, new_ast_node(AST_LITERAL_EXPR, current_token)); next_token(); }
    // ★不支持 as 重命名（规范 §13.2）：语法此前可被解析，但语义未实现，
    //   C 引导端会把别名当符号查、误报「别名未定义」。全仓实测 0 处用法，
    //   与其留一个「能解析、会误报」的半开口，不如明确拒绝（E0004 族：
    //   高频误写迁移诊断，每条必附改法）。
    if (check_token(TOK_AS)) {
        next_token();
        if (check_token(TOK_IDENT)) { next_token(); }
        parser_error("[E0004] import 不支持 as 别名: 语义未实现(§13.2). 改法: 直接写 import \"路径.bs\", 以路径为唯一名 —— 传递合并下同名文件只导入一次, 无需别名");
    }
    return n;
}

static ASTNode* parse_extern(void) {
    ASTNode *n = new_ast_node(AST_EXTERN, current_token);
    expect_token(TOK_EXTERN);
    /* Handle extern "path": block form */
    if (check_token(TOK_STRING)) {
        add_child(n, new_ast_node(AST_LITERAL_EXPR, current_token)); next_token();
        expect_token(TOK_COLON);
        while (check_token(TOK_NEWLINE)) next_token();
        while (!check_token(TOK_EOF)) {
            if (current_token.col > 0 && current_token.col <= n->col && current_token.type != TOK_NEWLINE) break;
            if (check_token(TOK_FN)) { ASTNode *fn = parse_fn(); if (fn) add_child(n, fn); }
            else next_token();
            while (check_token(TOK_NEWLINE)) next_token();
        }
        return n;
    }
    /* Handle extern fn form (flat, like in core.bs)
     * 只允许一个 fn 属于本条 extern 语句：`extern fn f(...) -> T` 是一个完整的
     * 顶层声明。继续贪婪消费后续的 `fn` 会把整个下一个函数错误嵌套进 extern 节点，
     * 导致它在常量/视图注册之前被语义检查（误报 E1005 未定义标识符）。
     * 多个 extern 由顶层 parse_stmt 对 TOK_EXTERN 的重复分发处理。 */
    while (check_token(TOK_FN)) {
        ASTNode *fn = parse_fn();
        if (fn) add_child(n, fn);
        break;
    }
    while (check_token(TOK_NEWLINE)) next_token();
    return n;
}

static ASTNode* parse_const(void) {
    ASTNode *n = new_ast_node(AST_CONST_DECL, current_token);
    expect_token(TOK_CONST);
    if (check_token(TOK_IDENT)) { add_child(n, new_ast_node(AST_IDENT_EXPR, current_token)); next_token(); }
    /* 可选类型标注: const NAME: Type = EXPR */
    if (check_token(TOK_COLON)) { next_token(); ASTNode *t = parse_type_expr(); if (t) add_child(n, t); }
    expect_token(TOK_ASSIGN);
    ASTNode *v = parse_expr(); if (v) add_child(n, v);
    return n;
}

static ASTNode* parse_fn(void) {
    ASTNode *n = new_ast_node(AST_FN_DECL, current_token);
    expect_token(TOK_FN);
    if (check_token(TOK_IDENT)) { add_child(n, new_ast_node(AST_IDENT_EXPR, current_token)); next_token(); }
    if (check_token(TOK_LPAREN)) {
        next_token();
        while (!check_token(TOK_RPAREN) && !check_token(TOK_EOF)) {
            /* Handle variadic ... — §6.4: 支持 ...名字: Args（命名）与 ... （匿名，兼容旧码） */
            if (check_token(TOK_VARIADIC)) {
                ASTNode *vp = new_ast_node(AST_PARAM, current_token);
                add_child(vp, new_ast_node(AST_VARIADIC, current_token)); next_token();
                if (check_token(TOK_IDENT)) { add_child(vp, new_ast_node(AST_IDENT_EXPR, current_token)); next_token(); }
                if (check_token(TOK_COLON)) { next_token(); ASTNode *t = parse_type_expr(); if (t) add_child(vp, t); }
                add_child(n, vp);
                break;
            }
            ASTNode *p = new_ast_node(AST_PARAM, current_token);
            /* 统一可变性: 参数默认可变; 前缀 const 表示不可变 */
            if (check_token(TOK_CONST)) { add_child(p, new_ast_node(AST_CONST_MARK, current_token)); next_token(); }
            if (check_token(TOK_IDENT) || current_token.type == TOK_VIEW || current_token.type == TOK_FN) { add_child(p, new_ast_node(AST_IDENT_EXPR, current_token)); next_token(); }
            if (check_token(TOK_COLON)) { next_token(); ASTNode *t = parse_type_expr(); if (t) add_child(p, t); }
            else { parser_error("语法错误: 函数参数缺少类型注解. 正确写法: fn name(参数名: 类型, ...) -> 返回类型"); }
            /* 兼容旧写法: 后缀 mut 作无操作处理 (参数已默认可变) */
            add_child(n, p);
            if (check_token(TOK_COMMA)) next_token(); else break;
        }
        expect_token(TOK_RPAREN);
    }
    if (check_token(TOK_ARROW)) {
        next_token();
        ASTNode *r = parse_type_expr();
        /* v0.3.0 限制（与 .bs 侧 parsercore.bs parse_fn 同一条）：fn 类型只允许
         * 出现在 view 字段与形参位置。函数返回 fn 指针没有可用的调用形态，
         * 旧行为是静默落成 void + char* 临时量，生成的 C 在 libtcc 下报
         * `cannot cast from/to void`（任何 import 该模块的程序都无法 JIT）。 */
        if (r && r->type == AST_TYPE_FN) {
            parser_error("[E0019] 函数指针类型不能作返回类型（v0.3.0 限制）；返回类型用基本类型/view/Ptr/Void");
            return NULL;
        }
        if (r) add_child(n, r);
    }
    /* extern fn has no body - optional colon and no body */
    if (check_token(TOK_COLON)) {
        next_token();
        while (check_token(TOK_NEWLINE)) next_token();
        if (check_token(TOK_EOF) || current_token.type == TOK_NEWLINE) {
            ASTNode *body = new_ast_node(AST_BLOCK, current_token);
            add_child(n, body);
        } else if (current_token.col > n->col) {
            ASTNode *body = parse_block(n->col);
            if (body) add_child(n, body);
        } else {
            /* 如果下一个 token 是 fn/view/extern 等顶层声明，不吞入当前函数体 */
            if (check_token(TOK_FN) || check_token(TOK_VIEW) || check_token(TOK_EXTERN) ||
                check_token(TOK_CONST) || check_token(TOK_IMPORT)) {
                ASTNode *body = new_ast_node(AST_BLOCK, current_token);
                add_child(n, body);
            } else {
                ASTNode *body = new_ast_node(AST_BLOCK, current_token);
                ASTNode *stmt = parse_stmt();
                if (stmt) add_child(body, stmt);
                add_child(n, body);
            }
        }
    } else {
        /* 无冒号 → 前向声明/裸 extern fn：不添加函数体，让 gen_fn 按前向声明处理 */
        return n;
    }
    return n;
}

static ASTNode* parse_view_construct(void) {
    ASTNode *n = new_ast_node(AST_VIEW_CONSTRUCT, current_token);
    if (check_token(TOK_IDENT)) { add_child(n, new_ast_node(AST_TYPE_NAME, current_token)); next_token(); }
    expect_token(TOK_LBRACE);
    while (check_token(TOK_NEWLINE)) next_token();
    while (!check_token(TOK_RBRACE) && !check_token(TOK_EOF)) {
        if (check_token(TOK_IDENT)) { add_child(n, new_ast_node(AST_IDENT_EXPR, current_token)); next_token(); }
        expect_token(TOK_COLON);
        ASTNode *val = parse_expr();
        if (val) add_child(n, val);
        else { break; } /* 失败即止: 交由 expect(RBRACE) 收尾, 不预吞 token */
        if (check_token(TOK_COMMA)) next_token();
        while (check_token(TOK_NEWLINE)) next_token();
    }
    expect_token(TOK_RBRACE);
    return n;
}

static ASTNode* parse_view(void) {
    ASTNode *n = new_ast_node(AST_VIEW_DECL, current_token);
    expect_token(TOK_VIEW);
    if (check_token(TOK_IDENT)) { add_child(n, new_ast_node(AST_IDENT_EXPR, current_token)); next_token(); }
    expect_token(TOK_COLON);
    while (check_token(TOK_NEWLINE)) next_token();
    int vi = n->col;
    int guard_line = -1, guard_col = -1;
    while (!check_token(TOK_EOF)) {
        while (check_token(TOK_NEWLINE)) next_token();
        if (current_token.col > 0 && current_token.col <= vi) break;
        if (check_token(TOK_EOF)) break;
        /* 进度保护: 同位置重复处理 => 不可解析语法(如数组大小 U32[N]), 强制前进防死循环 */
        if (current_token.line == guard_line && current_token.col == guard_col) {
            parser_error("[E0005] view 字段解析无进展: 不支持的语法(例如数组大小 U32[N])");
            next_token();
            continue;
        }
        guard_line = current_token.line; guard_col = current_token.col;
        /* [规范 §7.6] 显式 union 字段组: 'union @ N:' + 缩进的 '名: 类型' 成员行
           union 为上下文关键字: 仅在 view 体内成员位置识别 */
        if (check_token(TOK_IDENT) && strcmp(current_token.lexeme, "union") == 0 && check_peek(TOK_AT)) {
            ASTNode *u = new_ast_node(AST_UNION_BLOCK, current_token);
            int ui = current_token.col;
            next_token();               /* union */
            next_token();               /* @ */
            ASTNode *ob = parse_expr();
            if (ob) add_child(u, ob);
            expect_token(TOK_COLON);
            while (check_token(TOK_NEWLINE)) next_token();
            int u_guard_line = -1, u_guard_col = -1;
            while (!check_token(TOK_EOF) && !(current_token.col > 0 && current_token.col <= ui)) {
                if (current_token.line == u_guard_line && current_token.col == u_guard_col) {
                    parser_error("[E0005] union 成员解析无进展: 不支持的语法");
                    next_token();
                    continue;
                }
                u_guard_line = current_token.line; u_guard_col = current_token.col;
                ASTNode *m = new_ast_node(AST_FIELD_DECL, current_token);
                if (check_token(TOK_IDENT)) { add_child(m, new_ast_node(AST_IDENT_EXPR, current_token)); next_token(); }
                if (check_token(TOK_COLON)) next_token(); else parser_error("语法错误: union 成员声明缺少 ':' (正确写法: 成员名: 类型)");
                add_child(m, parse_type_expr());
                if (check_token(TOK_AT)) parser_error("[E0004] union 成员不能指定 @ 偏移: 成员起点即组起点");
                add_child(u, m);
                while (check_token(TOK_NEWLINE)) next_token();
            }
            add_child(n, u);
            continue;
        }
        ASTNode *f = new_ast_node(AST_FIELD_DECL, current_token);
        /* 统一可变性: 字段默认可变; 前缀 const 表示不可变 */
        if (check_token(TOK_CONST)) { add_child(f, new_ast_node(AST_CONST_MARK, current_token)); next_token(); }
        if (check_token(TOK_IDENT)) { add_child(f, new_ast_node(AST_IDENT_EXPR, current_token)); next_token(); }
        if (check_token(TOK_COLON)) next_token(); else parser_error("语法错误: view 字段声明缺少 ':'. 正确写法: 字段名: 类型 @ 偏移量");
        ASTNode *t = parse_type_expr();
        add_child(f, t);
        /* 专项早检: view 字段不支持数组类型 (C 结构体翻译高频误写 U32[256] @0) */
        int arr_offset_done = 0;
        if (check_token(TOK_LBRACKET)) {
            parser_error("[E0004] view 字段不支持数组类型 (如 U32[256])。改法: 字段声明为 Ptr, 用偏移量算术读写元素 hub_ptr_read_u32(hub_ptr_add(base, i*4)); 或在 view 外用 alloc 分配数组");
            while (!check_token(TOK_AT) && !check_token(TOK_NEWLINE) && !check_token(TOK_EOF) && !check_token(TOK_RBRACE)) next_token();
            if (check_token(TOK_AT)) { next_token(); parse_expr(); arr_offset_done = 1; }
        }
        /* 必需的 @offset 注解 */
        if (!arr_offset_done) {
            if (check_token(TOK_AT)) { next_token(); ASTNode *o = parse_expr(); if (o) add_child(f, o); }
            else { parser_error("语法错误: view 字段必须指定 @ 偏移量. 正确写法: 字段名: 类型 @ 偏移量"); }
        }
        add_child(n, f);
    }
    return n;
}

static ASTNode* parse_loop(void) {
    ASTNode *n = new_ast_node(AST_LOOP_STMT, current_token);
    expect_token(TOK_LOOP); expect_token(TOK_COLON);
    while (check_token(TOK_NEWLINE)) next_token();
    ASTNode *b = parse_block(n->col);
    if (b) add_child(n, b);
    return n;
}

static ASTNode* parse_return(void) {
    ASTNode *n = new_ast_node(AST_RETURN_STMT, current_token);
    expect_token(TOK_RETURN);
    if (!check_token(TOK_NEWLINE) && !check_token(TOK_EOF)) {
        ASTNode *e = parse_expr(); if (e) add_child(n, e);
    }
    return n;
}

static ASTNode* parse_trap(void) {
    ASTNode *n = new_ast_node(AST_TRAP_STMT, current_token);
    expect_token(TOK_TRAP); expect_token(TOK_LPAREN);
    expect_token(TOK_RPAREN); return n;
}


/* `when` 的条件：允许**跨行续写**（bug.md §78.6）。
 *
 * 为什么需要：BS 侧解析器在表达式里**不看换行**，所以
 *     when a == 0
 *         && b == 1:
 * 是一句合法条件；而 C 引导器原先是**换行敏感**的 —— `parse_expr` 撞上
 * TOK_NEWLINE 就停，于是同一个文件在两套解析器下**一个能过一个报错**。
 * 这不是措辞差异：它让 13 个文件（凡是 import 到 `L4-domain/compiler/semacore.bs`
 * 的）**静默掉出差分基线的覆盖范围** —— 而 C 引导器是整条自举链的**根信任**，
 * 「根信任验不到的代码」是最该记的一条。
 *
 * 形状与优先级：`||`(2) 低于 `&&`(3)，所以先按 `&&` 折成左结合链、
 * 再用 `||` 折外层 —— 于是 `a || b && c` 仍读成 `a || (b && c)`，与 C 一致。
 *
 * **声明能力的边界**（不夸大）：本函数只让**换行**在 `&&` / `||` 处无害。
 * 条件里其他任何位置的新行仍然终止表达式（`a\n+ b` 依然不合法）——
 * 那不是本轮要补的，补它要动 `parse_binary`，而 `parse_binary` 是**每一个**
 * 表达式的入口，动它的风险与收益不成比例（§十二「边界如实声明」那一条纪律）。
 * 真要放宽，行首续写应当进 `lang_spec.md` 成为一个**被规定的**特性，
 * 而不是像现在这样「BS 侧顺带能过、��范里没写、C 侧不行」。
 */
static ASTNode* parse_when_cond(void) {
    /* 跳过条件开始前的换行（`when` 单独一行、条件在下一行的写法） */
    while (check_token(TOK_NEWLINE)) next_token();
    ASTNode *left = parse_expr();
    if (!left) return NULL;
    while (1) {
        /* 记录有没有跨行：这一格是「续写」与「同���」的唯一区别 */
        int saw_nl = 0;
        while (check_token(TOK_NEWLINE)) { next_token(); saw_nl = 1; }
        if (check_token(TOK_AND)) {
            Token op = current_token; next_token();
            while (check_token(TOK_NEWLINE)) next_token();
            /* 与 BS 侧 parsercore 的 parse_when_cond 同形：右操作数只吃更高
             * 优先级，同级 &&/|| 留给外层 while 左折。parse_expr 会吞掉整条
             * 续行，AST 变成按物理行分组，两条代码生成路径的 .c 就不一致。 */
            ASTNode *r = parse_binary(precedence(op.type) + 1);
            if (!r) return left;
            ASTNode *b = new_ast_node(AST_BINARY_EXPR, op);
            add_child(b, left); add_child(b, r); left = b;
            continue;
        }
        if (check_token(TOK_OR)) {
            Token op = current_token; next_token();
            while (check_token(TOK_NEWLINE)) next_token();
            ASTNode *r = parse_binary(precedence(op.type) + 1);
            if (!r) return left;
            ASTNode *b = new_ast_node(AST_BINARY_EXPR, op);
            add_child(b, left); add_child(b, r); left = b;
            continue;
        }
        /* 不是续写：把刚才吃掉的换行**放回去语义上** —— 直接停，
         * 让 expect_token(TOK_COLON) 自己处理（它本来就会跳换行）。
         * saw_nl 只为可读性保留，语义不依赖它。 */
        (void)saw_nl;
        break;
    }
    return left;
}

static ASTNode* parse_when_stmt(void) {
    ASTNode *n = new_ast_node(AST_WHEN_STMT, current_token);
    int when_col = current_token.col;
    expect_token(TOK_WHEN);
    ASTNode *c = parse_when_cond(); if (c) add_child(n, c);
    expect_token(TOK_COLON);
    ASTNode *then_b = NULL;
    if (check_token(TOK_NEWLINE)) {
        while (check_token(TOK_NEWLINE)) next_token();
        then_b = parse_block(when_col);
    } else {
        /* single-line when body — parse all semicolon-separated statements */
        then_b = new_ast_node(AST_BLOCK, current_token);
        while (!check_token(TOK_NEWLINE) && !check_token(TOK_EOF)) {
            ASTNode *single = parse_stmt();
            if (single) add_child(then_b, single); else next_token();
            while (check_token(TOK_SEMICOLON)) next_token();
            if (check_token(TOK_NEWLINE) || check_token(TOK_EOF)) break;
        }
    }
    if (then_b) add_child(n, then_b);
    while (check_token(TOK_NEWLINE)) next_token();
    while (check_token(TOK_ELSE)) {
        /* else 缩进小于 when，属于外层结构 */
        if (current_token.col < when_col) break;
        next_token();
        if (check_token(TOK_COLON)) {
            /* else: body — 终止链式分支 */
            next_token();
            while (check_token(TOK_NEWLINE)) next_token();
            if (check_token(TOK_EOF) ||
                (current_token.col > 0 && current_token.col <= when_col && current_token.type != TOK_NEWLINE)) {
                /* empty else branch - skip */
            } else {
                ASTNode *else_b = parse_block(when_col);
                if (else_b) add_child(n, else_b);
            }
            break;
        } else if (check_token(TOK_WHEN)) {
            /* else when -> 继续链式分支 */
            next_token();
            ASTNode *cond = parse_expr();
            if (cond) add_child(n, cond);
            expect_token(TOK_COLON);
            while (check_token(TOK_NEWLINE)) next_token();
            ASTNode *wb = parse_block(when_col);
            if (wb) add_child(n, wb);
            /* 继续循环处理后续 else when / else */
        } else {
            break;
        }
        while (check_token(TOK_NEWLINE)) next_token();
    }
    return n;
}

static ASTNode* parse_stmt(void) {
    switch (current_token.type) {
        case TOK_SEMICOLON: return NULL;
        case TOK_LET: return parse_let();
        case TOK_IMPORT: return parse_import();
        case TOK_CONST: return parse_const();
        case TOK_EXTERN: return parse_extern();
        case TOK_FN: return parse_fn();
        case TOK_VIEW: return parse_view();
        case TOK_WHEN: return parse_when_stmt();
        case TOK_LOOP: return parse_loop();
        case TOK_BREAK: { ASTNode *n = new_ast_node(AST_BREAK_STMT, current_token); next_token(); return n; }
        case TOK_CONTINUE: { ASTNode *n = new_ast_node(AST_CONTINUE_STMT, current_token); next_token(); return n; }
        case TOK_RETURN: return parse_return();
        case TOK_TRAP: return parse_trap();
        case TOK_STATIC_ASSERT: { 
            ASTNode *n = new_ast_node(AST_STATIC_ASSERT, current_token);
            next_token(); // consume static_assert
            expect_token(TOK_LPAREN);
            // Parse condition expression
            ASTNode *cond = parse_expr();
            if (cond) add_child(n, cond);
            expect_token(TOK_COMMA);
            // Parse message string literal
            if (check_token(TOK_STRING)) {
                ASTNode *msg = new_ast_node(AST_LITERAL_EXPR, current_token);
                next_token();
                add_child(n, msg);
            } else {
                parser_error("[E0011] static_assert: expected string literal for message");
                return n;
            }
            expect_token(TOK_RPAREN);
            return n; 
        }
        default: {
            /* C 转译宽容: 语句开头的 'static' 修饰符静默跳过 */
            if (current_token.type == TOK_IDENT && strcmp(current_token.lexeme, "static") == 0) {
                next_token();
                return parse_stmt();
            }
            /* 定向诊断 (与 BS 自举编译器 frontend.bs 对齐): C 风格循环关键字 */
            if (current_token.type == TOK_IDENT && (strcmp(current_token.lexeme, "for") == 0 ||
                                                    strcmp(current_token.lexeme, "while") == 0)) {
                int is_while = (strcmp(current_token.lexeme, "while") == 0);
                parser_error(is_while
                    ? "[E0016] 不支持 while 关键字. 改法: 用 loop + when + break, 例如: loop:\\n    when cond: break\\n    ..."
                    : "[E0016] 不支持 for 关键字. 改法: 用 loop + when + break, 例如: loop:\\n    when i >= N: break\\n    ...\\n    i = i + 1");
                /* 行末重同步: 杜绝一条 C 风格 for 向后续语句级联误报 */
                while (!check_token(TOK_EOF) && !check_token(TOK_NEWLINE) && !check_token(TOK_RBRACE)) next_token();
                return NULL;
            }
            ASTNode *expr = parse_expr();
            if (!expr) {
                /* 语句级重同步: 跳至行尾/块边界, 杜绝同一坏语句向后续语句级联 */
                while (!check_token(TOK_EOF) && !check_token(TOK_NEWLINE) && !check_token(TOK_RBRACE)) next_token();
                return NULL;
            }
            if (check_token(TOK_ASSIGN)) {
                ASTNode *assign = new_ast_node(AST_ASSIGN_STMT, current_token);
                add_child(assign, expr);
                next_token();
                ASTNode *rhs = parse_expr();
                if (rhs) add_child(assign, rhs);
                return assign;
            }
            return expr;
        }
    }
}

ASTNode* parser_parse(CompilerContext *ctx) {
    parser_ctx = ctx;
    if (lexer_init(ctx) != 0) return NULL;
    current_token = lexer_next_token(ctx);
    peek_token = lexer_next_token(ctx);
    while (check_token(TOK_NEWLINE)) { next_token(); if (check_token(TOK_EOF)) break; }
    ASTNode *prog = new_ast_node(AST_PROGRAM, current_token);
    while (!check_token(TOK_EOF)) {
        ASTNode *s = parse_stmt();
        if (s) add_child(prog, s); else next_token();
        while (check_token(TOK_SEMICOLON)) next_token();
        while (check_token(TOK_NEWLINE)) next_token();
    }
    return prog;
}

/* ================================================================
 * AST Dump (for --dump-ast)
 * ================================================================ */

static const char* ast_node_type_name(ASTNodeType t) {
    switch(t) {
        case AST_PROGRAM: return "PROGRAM";
        case AST_IMPORT: return "IMPORT";
        case AST_EXTERN: return "EXTERN";
        case AST_CONST_DECL: return "CONST_DECL";
        case AST_FN_DECL: return "FN_DECL";
        case AST_VIEW_DECL: return "VIEW_DECL";
        case AST_LET_STMT: return "LET_STMT";
        case AST_ASSIGN_STMT: return "ASSIGN_STMT";
        case AST_WHEN_STMT: return "WHEN_STMT";
        case AST_LOOP_STMT: return "LOOP_STMT";
        case AST_BREAK_STMT: return "BREAK_STMT";
        case AST_CONTINUE_STMT: return "CONTINUE_STMT";
        case AST_RETURN_STMT: return "RETURN_STMT";
        case AST_TRAP_STMT: return "TRAP_STMT";
        case AST_BINARY_EXPR: return "BINARY_EXPR";
        case AST_UNARY_EXPR: return "UNARY_EXPR";
        case AST_CALL_EXPR: return "CALL_EXPR";
        case AST_IDENT_EXPR: return "IDENT_EXPR";
        case AST_LITERAL_EXPR: return "LITERAL_EXPR";
        case AST_BLOCK: return "BLOCK";
        case AST_PARAM: return "PARAM";
        case AST_FIELD_DECL: return "FIELD_DECL";
        case AST_TYPE_NAME: return "TYPE_NAME";
        case AST_TYPE_PTR: return "TYPE_PTR";
        case AST_BORROW_TYPE: return "BORROW_TYPE";
        case AST_MATCH_EXPR: return "MATCH_EXPR";
        case AST_MATCH_GUARD: return "MATCH_GUARD";
        case AST_TYPE_CAST: return "TYPE_CAST";
        case AST_MUT: return "MUT";
        case AST_VIEW_CONSTRUCT: return "VIEW_CONSTRUCT";
        case AST_TABLE_TYPE: return "TABLE_TYPE";
        case AST_TABLE_LITERAL: return "TABLE_LITERAL";
        case AST_FIELD_ACCESS: return "FIELD_ACCESS";
        case AST_BORROW_EXPR: return "BORROW_EXPR";
        case AST_DEREF_EXPR: return "DEREF_EXPR";
        case AST_VARIADIC: return "VARIADIC";
        default: return "UNKNOWN";
    }
}

static void ast_dump_node(ASTNode *n, int depth, FILE *out) {
    if (!n) return;
    for (int i = 0; i < depth; i++) fprintf(out, "  ");
    fprintf(out, "%s", ast_node_type_name(n->type));
    /* 字符串节点打**完整**内容（`str_val`），不是 `lexeme` 的 4095 诊断前缀。
     * 本导出是 `tests/parser_cross.sh` 逐字节契约的另一端，自举 parser.bs
     * 侧按需读全文；两侧口径不一致时长字面量会恒定红（bug.md §262）。 */
    const char *dump_lex = (n->token.type == TOK_STRING && n->token.value.str_val)
                         ? n->token.value.str_val : n->token.lexeme;
    if (dump_lex[0]) {
        fprintf(out, " '%s'", dump_lex);
    }
    if (n->line > 0) {
        fprintf(out, " @%d:%d", n->line, n->col);
    }
    if (n->type_annotation && strcmp(n->type_annotation, "unknown") != 0) {
        fprintf(out, " :%s", n->type_annotation);
    }
    if (n->child_count > 0) {
        fprintf(out, " (%d children)\n", n->child_count);
        for (int i = 0; i < n->child_count; i++) {
            ast_dump_node(n->children[i], depth + 1, out);
        }
    } else {
        fprintf(out, "\n");
    }
}
void ast_free(ASTNode *n) {
    if (!n) return;
    for (int i = 0; i < n->child_count; i++) ast_free(n->children[i]);
    free(n->children); n->children = NULL; /* type_annotation 归 registry 放（D-04，防 DAG 双 free） */
    ast_live_nodes--;
    if (ast_live_nodes == 0) { ast_arena_free_all(); registry_clear_asts(); } /* D-04: arena 已放，登记根同步失效 */
}

/* ================================================================
 * 导入系统 (Import System)
 * ================================================================ */

typedef struct {
    char **paths;
    int count;
    int capacity;
} ImportSet;

static ImportSet* import_set_create(void) {
    ImportSet *s = calloc(1, sizeof(ImportSet));
    if (!s) return NULL;
    s->capacity = 8;
    s->paths = malloc(s->capacity * sizeof(char*));
    if (!s->paths) { free(s); return NULL; }
    return s;
}

static void import_set_free(ImportSet *s) {
    if (!s) return;
    for (int i = 0; i < s->count; i++) free(s->paths[i]);
    free(s->paths); free(s);
}

static bool import_set_contains(ImportSet *s, const char *path) {
    for (int i = 0; i < s->count; i++)
        if (strcmp(s->paths[i], path) == 0) return true;
    return false;
}

static void import_set_add(ImportSet *s, const char *path) {
    if (s->count >= s->capacity) {
        s->capacity *= 2;
        char **tmp = realloc(s->paths, s->capacity * sizeof(char*));
        if (!tmp) return;
        s->paths = tmp;
    }
    s->paths[s->count++] = strdup(path);
    if (!s->paths[s->count-1]) return;
}

/* 取路径的目录部分（堆分配，调用方 free）。无分隔符返回 NULL。
 * ★这里是**导入路径解析的核心**：只认 '/' 时，Windows 传进来的 `..\tests\x.bs`
 *   会得到 NULL，于是 base_dir 为空、所有相对 import（`import "core.bs"`）
 *   全部解析失败 —— 报「找不到导入文件」，看着像文件真不存在。 */
static char* dir_of_path(const char *path) {
    if (!path) return NULL;
    const char *slash = bscc_last_sep(path);
    if (!slash) return NULL;
    size_t n = (size_t)(slash - path);
    char *d = malloc(n + 1);
    if (!d) return NULL;
    memcpy(d, path, n);
    d[n] = '\0';
    return d;
}

static char* resolve_import_path(const char *base_dir, const char *path);

/* 解析 import 路径：优先相对于引用文件自身目录（嵌套 import 的关键），
   再回退到主源文件目录、cwd 裸路径与 lib/ 回退。 */
static char* resolve_import_path_from(const char *importer_file, const char *base_dir, const char *path) {
    char *imp_dir = dir_of_path(importer_file);
    if (imp_dir) {
        char buf[8200];
        snprintf(buf, sizeof(buf), "%s/%s", imp_dir, path);
        if (access(buf, F_OK) == 0) { free(imp_dir); return strdup(buf); }
        free(imp_dir);
    }
    return resolve_import_path(base_dir, path);
}

static char* resolve_import_path(const char *base_dir, const char *path) {
    if (base_dir) {
        char buf[8200];
        snprintf(buf, sizeof(buf), "%s/%s", base_dir, path);
        if (access(buf, F_OK) == 0) return strdup(buf);
    }
    if (access(path, F_OK) == 0) return strdup(path);
    char buf[8200];
    snprintf(buf, sizeof(buf), "lib/%s", path);
    if (access(buf, F_OK) == 0) return strdup(buf);
    /* 曾经这里还有一条 "lib/extlib/<file>" -> 逐个试子目录 的回退。
       它让 32 条根本不存在的路径也能解析成功，源码里因此积累了 71 处
       写着 lib/extlib/json.bs 而真实文件在 lib/extlib/format/json.bs 的 import。
       重组时已把这些路径全部显式改写，回退随之删除：import 路径必须字面存在。 */
    return NULL;
}

/* 循环导入检测: 检查当前路径是否已在 visited 中（已导入过） */
static bool check_circular(ImportSet *visited, const char *current_path, const char *base_dir) {
    (void)base_dir;
    return import_set_contains(visited, current_path);
}

/* 合并导入：解析并合并所有 import 声明 */
static int merge_imports(ASTNode *prog, const char *base_dir) {
    ImportSet *visited = import_set_create();
    ParserState saved = save_parser_state();
    int result = 0;

    for (int i = 0; i < prog->child_count; i++) {
        if (!prog->children[i] || prog->children[i]->type != AST_IMPORT) continue;
        ASTNode *imp = prog->children[i];
        if (imp->child_count < 1 || imp->children[0]->type != AST_LITERAL_EXPR) continue;

        const char *path = imp->children[0]->token.value.str_val
                         ? imp->children[0]->token.value.str_val
                         : imp->children[0]->token.lexeme;

        /* 解析路径：先相对引用文件自身目录，再回退主文件目录/cwd/lib */
        char *full_path = resolve_import_path_from(imp->source_file, base_dir, path);
        if (!full_path) {
            bscc_error(saved.ctx, imp->line, imp->col, "找不到导入文件: %s", path);
            result = -1; prog->children[i] = NULL; continue;
        }

        /* 去重/循环检测：以解析后的规范路径为准，避免同一文件经不同
           字面路径（如 "hub_header.bs" 与 "L1-base/hub_header.bs"）被重复合并 */
        if (import_set_contains(visited, full_path)) {
            ast_free(imp);
            prog->children[i] = NULL;
            free(full_path);
            continue;
        }

        /* 读取文件 */
        char *source = bscc_read_file(full_path);
        if (!source) {
            bscc_error(saved.ctx, imp->line, imp->col, "无法读取导入文件: %s", full_path);
            free(full_path); result = -1; prog->children[i] = NULL; continue;
        }

        /* 解析导入文件。
         * ★import_ctx 必须上堆：CompilerContext 内嵌 ViewTable
         *   （1024 × ViewType，每个又带 64 个 ViewField）≈ **2.1 MB**。
         *   原先它是栈上 `{0}`，而这个函数会在主编译的栈帧之上再压一层
         *   （bscc_compile 里另有一份同尺寸的 rt_ctx，见那里的注释）。
         *   两者叠加 ≈ 4.2 MB，2–3 MB 栈的进程在**任何**带 import 的输入上
         *   直接 SIGSEGV —— 与输入深度无关。 */
        CompilerContext *import_ctx = calloc(1, sizeof(CompilerContext));
        if (!import_ctx) {
            bscc_error(saved.ctx, imp->line, imp->col, "内存不足: 无法为导入文件分配编译上下文");
            free(source); free(full_path);
            result = -1; prog->children[i] = NULL;
            continue;
        }
        import_ctx->source = source;
        import_ctx->source_len = (int)strlen(source);
        import_ctx->filename = full_path;   /* 不拥有：与 full_path 一起释放 */
        current_source_file = intern_source_file(full_path);

        ParserState saved2 = save_parser_state();
        parser_ctx = import_ctx;
        lexer_init(import_ctx);
        current_token = lexer_next_token(import_ctx);
        peek_token = lexer_next_token(import_ctx);
        while (check_token(TOK_NEWLINE)) { next_token(); if (check_token(TOK_EOF)) break; }

        ASTNode *imported = new_ast_node(AST_PROGRAM, current_token);
        while (!check_token(TOK_EOF)) {
            ASTNode *s = parse_stmt();
            if (s) add_child(imported, s); else next_token();
            while (check_token(TOK_NEWLINE)) next_token();
        }
        restore_parser_state(saved2);
        current_source_file = intern_source_file(saved.ctx->filename);

        /* 合并导入文件解析产生的错误到主上下文，避免静默吞掉 import 文件的
           语法/词法错误（否则残缺 AST 会进入语义/代码生成阶段，以难以理解的
           底层 C 错误如缺失 '}'、static 冲突等形式爆发） */
        if (import_ctx->error_count > 0) {
            for (int e = 0; e < import_ctx->error_count && saved.ctx->error_count < MAX_ERRORS; e++) {
                if (import_ctx->errors[e]) {
                    saved.ctx->err_line[saved.ctx->error_count] = import_ctx->err_line[e];
                    saved.ctx->err_col[saved.ctx->error_count] = import_ctx->err_col[e];
                    saved.ctx->errors[saved.ctx->error_count++] = import_ctx->errors[e];
                    import_ctx->errors[e] = NULL;
                }
            }
            import_ctx->error_count = 0;
            result = -1;
        }

        /* 插入导入的子节点 */
        int n_imp = imported->child_count;
        if (n_imp > 0) {
            const char *alias = NULL;
            if (imp->child_count >= 2 && imp->children[1]->type == AST_IDENT_EXPR)
                alias = imp->children[1]->token.lexeme;
            if (alias) {
                for (int j = 0; j < n_imp; j++) {
                    ASTNode *child = imported->children[j];
                    if (child->child_count > 0) {
                        ASTNode *name_node = child->children[0];
                        if (name_node->type == AST_IDENT_EXPR && name_node->token.lexeme) {
                            char prefixed[MAX_TOKEN_LEN * 2 + 1];
                            snprintf(prefixed, sizeof(prefixed), "%s_%s", alias, name_node->token.lexeme);
                            size_t plen = strlen(prefixed);
                            if (plen >= MAX_TOKEN_LEN) plen = MAX_TOKEN_LEN - 1; /* 诊断名截断语义保持不变 */
                            prefixed[plen] = '\0';
                            name_node->token.lexeme = lexeme_intern(prefixed);
                        }
                    }
                }
            }
            for (int j = 0; j < n_imp; j++) {
                ASTNode *child = imported->children[j];
                add_child(prog, child);
            }
        }

        import_set_add(visited, full_path);
        /* 上下文本身不含自有内存（source / filename 归本函数的两个指针所有，
         * 诊断串已移交给主编译上下文），只释放结构体。 */
        free(import_ctx);
        free(source); free(full_path);
        imported->child_count = 0;
        ast_free(imported);
    }

    /* 压缩子节点数组（移除 NULL） */
    int write = 0;
    for (int i = 0; i < prog->child_count; i++) {
        if (prog->children[i]) {
            prog->children[write++] = prog->children[i];
        }
    }
    prog->child_count = write;

    import_set_free(visited);
    restore_parser_state(saved);
    return result;
}


 /* ================================================================
 * 语义分析 (Semantic)
 * ================================================================ */

/* 语义错误定位：把 AST 节点自身的 source_file 传给 bscc_error，
   使 import 文件的错误能正确定位到原文件（而非主文件） */
static void bscc_sem_error(CompilerContext *ctx, int line, int col, const char *srcfile, const char *fmt, ...);
static int eval_view_offset(ASTNode *n, int *ok); /* 字段偏移位常量求值（§7.32，定义在 view_type_size 旁） */

static const char* bs_type_to_c(const char *t);

static CompilerContext *sem_ctx = NULL;
static SymbolTable *sem_scope = NULL;
static int sem_loop_depth = 0;
static int sem_in_function = 0;
static const char *sem_return_type = NULL;
static int sem_has_return = 0;

/* 互递归检测 */
#define MAX_RECURSION_STACK 256
static const char *sem_fn_stack[MAX_RECURSION_STACK];
static int sem_fn_stack_depth = 0;

static void sem_fn_enter(const char *name) {
    if (sem_fn_stack_depth < MAX_RECURSION_STACK)
        sem_fn_stack[sem_fn_stack_depth++] = name;
}

static void sem_fn_leave(void) {
    if (sem_fn_stack_depth > 0) sem_fn_stack_depth--;
}

static int sem_fn_is_analyzing(const char *name) {
    for (int i = 0; i < sem_fn_stack_depth; i++)
        if (strcmp(sem_fn_stack[i], name) == 0) return 1;
    return 0;
}

/* 所有权/借用跟踪 */
#define MAX_BORROWS 64
static const char *sem_borrow_vars[MAX_BORROWS];
static bool sem_borrow_mut[MAX_BORROWS];
static int sem_borrow_count = 0;

static void sem_borrow_add(const char *name, bool is_mut) {
    if (sem_borrow_count < MAX_BORROWS) {
        sem_borrow_vars[sem_borrow_count] = name;
        sem_borrow_mut[sem_borrow_count] = is_mut;
        sem_borrow_count++;
    }
}

static bool sem_borrow_has_mut(const char *name) {
    for (int i = 0; i < sem_borrow_count; i++)
        if (strcmp(sem_borrow_vars[i], name) == 0 && sem_borrow_mut[i]) return true;
    return false;
}

static int sem_borrow_count_for(const char *name) {
    int c = 0;
    for (int i = 0; i < sem_borrow_count; i++)
        if (strcmp(sem_borrow_vars[i], name) == 0) c++;
    return c;
}

static void sem_borrow_clear(void) { sem_borrow_count = 0; }

/* 移动语义跟踪 (SAL string move) */
#define MAX_MOVED 64
static const char *sem_moved_vars[MAX_MOVED];
static int sem_moved_count = 0;

static void sem_mark_moved(const char *name) {
    if (sem_moved_count < MAX_MOVED) {
        sem_moved_vars[sem_moved_count++] = name;
    }
}

static bool sem_is_moved(const char *name) {
    for (int i = 0; i < sem_moved_count; i++)
        if (strcmp(sem_moved_vars[i], name) == 0) return true;
    return false;
}

static void sem_moved_clear(void) { sem_moved_count = 0; }

/* sem_moved_reported removed (unused) */

static unsigned sym_hash(const char *name) {
    unsigned h = 0;
    for (const char *p = name; *p; p++) { h = h * 31 + (unsigned char)*p; }
    return h % SYM_HASH_SIZE;
}

static SymbolTable* create_scope(SymbolTable *parent) { SymbolTable *t = calloc(1, sizeof(SymbolTable)); if (!t) return NULL; t->parent = parent; return t; }

static void free_scope_local(SymbolTable *t) {
    if (!t) return;
    for (int hi = 0; hi < SYM_HASH_SIZE; hi++) {
        Symbol *s = t->symbols[hi];
        while (s) { Symbol *nx = s->next; free(s->name); free(s->data_type); free(s->return_type);
            if (s->param_types) { for (int i = 0; i < s->param_count; i++) free(s->param_types[i]); free(s->param_types); }
            free(s); s = nx;
        }
    }
    free(t);
}

void free_scope(SymbolTable *t) {
    if (!t) return;
    SymbolTable *cur = t;
    while (cur) {
        SymbolTable *parent = cur->parent;
        for (int hi = 0; hi < SYM_HASH_SIZE; hi++) {
            Symbol *s = cur->symbols[hi];
            while (s) { Symbol *nx = s->next; free(s->name); free(s->data_type); free(s->return_type);
                if (s->param_types) { for (int i = 0; i < s->param_count; i++) free(s->param_types[i]); free(s->param_types); }
                free(s); s = nx;
            }
        }
        free(cur);
        cur = parent;
    }
}

static Symbol* find_sym(SymbolTable *table, const char *name) {
    unsigned h = sym_hash(name);
    for (SymbolTable *t = table; t; t = t->parent)
        for (Symbol *s = t->symbols[h]; s; s = s->next)
            if (strcmp(s->name, name) == 0) return s;
    return NULL;
}

static int add_sym(SymbolTable *table, const char *name, SymbolType type, const char *dt, int line, int col) {
    unsigned h = sym_hash(name);
    for (Symbol *s = table->symbols[h]; s; s = s->next) {
        if (strcmp(s->name, name) == 0) {
            /* 同作用域重复定义: 同名同类型 → 报错。
             * ★2026-11-01（release_readiness S8.2）：函数**曾是例外**，注释写「允许重载」，
             *   但 BS 没有重载 —— `find_sym` 只按名字查，后定义的那份直接覆盖前一份
             *   （`s->data_type` 被 free 后重挂），于是「同一个 import 闭包里两份同名
             *   同签名 fn」让**先 import 的那份赢**，编译器一声不吭。
             *   bug.md §282 记的就是这一格：新写的 `hub_deflate_stored` 被 hub_deflate.bs
             *   里一个零调用者的同名旧函数遮住，读数全对、就是不走新代码。
             *   现在两道闸：编译期在这里报错；`tests/name_uniq.sh` 在源码文本层兜住
             *   「根本没被编到」的那些文件（2026-11-01 复算：652 文件 / 0 重复）。 */
            /* ★函数会被登记**两遍**：semantic_check 开头「预注册所有函数签名」
             *   与 check_stmt 处理 AST_FUNCTION 的定义 —— 两次都来自**同一个 AST
             *   节点**，line 与 col 必然相同，这不是重复。真正的重复（两个不同
             *   位置的同名 fn）line/col 才会不同。
             *   边界：两个**不同文件**的同名 fn 恰好落在同一行同一列时这里会放行，
             *   那种情况由 `tests/name_uniq.sh` 在源码文本层兜住（不依赖编译器）。 */
            if (s->type == type && line > 0 && s->line > 0 &&
                !(type == SYM_FUNCTION && s->line == line && s->col == col)) {
                if (type == SYM_FUNCTION)
                    bscc_sem_error(sem_ctx, line, col, NULL,
                        "[E0003] 函数 '%s' 已在同一个 import 闭包内声明过. 改法: 换一个名字(BS 没有重载, 同名同签名时先 import 的那份赢)", name);
                else
                    bscc_sem_error(sem_ctx, line, col, NULL, "[E0003] 符号 '%s' 在当前作用域已定义. 正确写法: 使用不同变量名", name);
                return -1;
            }
            /* 不同类型或来自内部代码：静默覆盖 */
            free(s->data_type);
            s->data_type = strdup(dt);
            if (!s->data_type) return -1;
            s->line = line; s->col = col;
            return 0;
        }
    }
    Symbol *s = calloc(1, sizeof(Symbol));
    if (!s) return -1;
    s->name = strdup(name); if (!s->name) { free(s); return -1; }
    s->type = type; s->data_type = strdup(dt);
    if (!s->data_type) { free(s->name); free(s); return -1; }
    s->line = line; s->col = col;
    s->next = table->symbols[h]; table->symbols[h] = s;
    return 0;
}

static const char* expr_type(ASTNode *e) {
    if (!e) return "unknown";
    switch (e->type) {
        case AST_LITERAL_EXPR:
            switch (e->token.type) {
                case TOK_INTEGER: {
                    /* 与 frontend.expr_type 对齐: 正值>U32MAX→U64, 负值<I32MIN→I64, 其余 I32。
                       历史: 此处曾硬编码 return "I32", 致 bscc 对大字面量赋值漏检,
                       而 bshost(frontend) 严格 —— 双后端诊断分歧的根因 */
                    long long lv = strtoll(e->token.lexeme, NULL, 0);
                    if (lv > 4294967295LL) return "U64";
                    if (lv < -2147483648LL) return "I64";
                    return "I32";
                }
                case TOK_FLOAT: {
                    /* 检查 F32 后缀 */
                    int slen = strlen(e->token.lexeme);
                    if (slen > 0 && (e->token.lexeme[slen-1] == 'f' || e->token.lexeme[slen-1] == 'F'))
                        return "F32";
                    return "F64";
                }
                case TOK_STRING: return "string";
                case TOK_BOOL: case TOK_TRUE: case TOK_FALSE: return "bool";
                case TOK_NULL: return "Ptr"; default: return "unknown";
            }
        case AST_UNARY_EXPR: {
            /* 一元负号 + 整数字面量: I64 取负后套用同一阈值 (与 frontend 对齐) */
            if (e->child_count >= 1 && e->token.type == TOK_MINUS) {
                ASTNode *c0 = e->children[0];
                if (c0 && c0->type == AST_LITERAL_EXPR && c0->token.type == TOK_INTEGER) {
                    long long nv = -strtoll(c0->token.lexeme, NULL, 0);
                    if (nv > 4294967295LL) return "U64";
                    if (nv < -2147483648LL) return "I64";
                    return "I32";
                }
                return expr_type(c0);
            }
            if (e->child_count >= 1) return expr_type(e->children[0]);
            return "unknown";
        }
        case AST_IDENT_EXPR: { Symbol *s = find_sym(sem_scope, e->token.lexeme); if (s && s->type == SYM_FUNCTION) return "Ptr"; /* 函数名非调用位置 = 函数地址（§6.5） */ return s ? s->data_type : "unknown"; }
        case AST_BINARY_EXPR:
            if (e->child_count >= 2) {
                TokenType op = e->token.type;
                if (op == TOK_EQ || op == TOK_NE || op == TOK_LT || op == TOK_GT ||
                    op == TOK_LE || op == TOK_GE || op == TOK_AND || op == TOK_OR)
                    return "Bool";
                const char *l = expr_type(e->children[0]);
                const char *r = expr_type(e->children[1]);
                /* 数值运算返回更宽类型 */
                if (l && r && strcmp(l, "unknown") != 0 && strcmp(r, "unknown") != 0) {
                    int l_size = view_type_size(l);
                    int r_size = view_type_size(r);
                    if (l_size > 0 && r_size > 0) {
                        bool l_float = (strcmp(l, "F32") == 0 || strcmp(l, "F64") == 0);
                        bool r_float = (strcmp(r, "F32") == 0 || strcmp(r, "F64") == 0);
                        if (l_float || r_float) return (l_size >= r_size) ? l : r;
                        return (l_size >= r_size) ? l : r;
                    }
                }
                return l;
            }
            return "unknown";
        case AST_CALL_EXPR: { ASTNode *f = e->children[0]; if (f->type == AST_IDENT_EXPR) { if (strcmp(f->token.lexeme, "countof") == 0) return "I32"; Symbol *s = find_sym(sem_scope, f->token.lexeme); if (s) { if (s->type == SYM_TYPE) return s->data_type; return s->return_type ? s->return_type : "unknown"; } return "unknown"; } return "unknown"; }
        case AST_TYPE_CAST: if (e->child_count >= 2) { ASTNode *tn = e->children[1]; if (tn->type == AST_TYPE_PTR || tn->type == AST_BORROW_TYPE) return ast_type_to_c(tn); return bs_type_to_c(tn->token.lexeme); } return "unknown";
        case AST_VIEW_CONSTRUCT:
            if (e->child_count >= 1 && e->children[0]->type == AST_TYPE_NAME)
                return e->children[0]->token.lexeme;
            return "unknown";
        case AST_TABLE_LITERAL: return "Ptr";
        case AST_FIELD_ACCESS:
            return e->type_annotation ? e->type_annotation : "unknown";

        case AST_SIZEOF_EXPR: {
            if (e->child_count >= 1) {
                ASTNode *type_node = e->children[0];
                const char *tn = type_node->type == AST_TYPE_NAME ? type_node->token.lexeme :
                                 type_node->type == AST_IDENT_EXPR ? type_node->token.lexeme : NULL;
                if (tn && view_type_size(tn) < 0 && !is_view_type(tn)) {
                    bscc_sem_error(sem_ctx, e->line, e->col, e->source_file, "sizeof 需要已知类型名, 得到 '%s'", tn);
                }
            }
            return "I32";
        }
        case AST_OFFSET_OF_EXPR: {
            if (e->child_count >= 2) {
                ASTNode *type_node = e->children[0];
                if (type_node->type == AST_TYPE_NAME) {
                    const char *tn = type_node->token.lexeme;
                    if (view_type_size(tn) < 0 && !is_view_type(tn)) {
                        bscc_sem_error(sem_ctx, e->line, e->col, e->source_file, "offset_of 需要已知类型名, 得到 '%s'", tn);
                    } else {
                        ViewType *vt = view_table_find(&sem_ctx->view_table, tn);
                        if (vt && e->children[1]->type == AST_IDENT_EXPR) {
                            const char *fn = e->children[1]->token.lexeme;
                            if (!view_find_field(vt, fn)) {
                                bscc_sem_error(sem_ctx, e->line, e->col, e->source_file, "view '%s' 没有字段 '%s'", tn, fn);
                            }
                        }
                    }
                }
            }
            return "I32";
        }

         case AST_BORROW_EXPR: { const char *inner = e->child_count > 0 ? expr_type(e->children[0]) : "unknown"; static char borrow_buf[256]; snprintf(borrow_buf, 256, "&%s", inner); return borrow_buf; }
        default: return "unknown";
    }
}


/* 检查块中 return/break/continue 后的不可达代码 */
static void check_unreachable(ASTNode *block) {
    if (!block || block->type != AST_BLOCK) return;
    ASTNodeType terminator = (ASTNodeType)-1;
    for (int i = 0; i < block->child_count; i++) {
        ASTNode *s = block->children[i];
        if (terminator != (ASTNodeType)-1 && s) {
            const char *kw = terminator == AST_RETURN_STMT ? "return" : "break/continue";
            bscc_sem_error(sem_ctx, s->line, s->col, s->source_file, "[E0015] 不可达代码: 此语句位于 %s 之后, 永远不会执行", kw);
        }
        if (s && (s->type == AST_RETURN_STMT || s->type == AST_BREAK_STMT || s->type == AST_CONTINUE_STMT))
            terminator = s->type;
    }
}

/* ---- 诊断辅助: 操作数是否视图类型（fnptr/内建/数值/字符串除外） ---- */
static int is_view_operand(const char *t) {
    if (!t || strcmp(t, "unknown") == 0) return 0;
    if (is_fnptr_type(t)) return 0;
    if (is_numeric_type(t)) return 0;
    if (strcmp(t, "Ptr") == 0 || strcmp(t, "Ptr32") == 0 || strcmp(t, "char*") == 0 ||
        strcmp(t, "string") == 0 || strcmp(t, "Args") == 0 || strcmp(t, "char**") == 0 ||
        strcmp(t, "Void") == 0 || strcmp(t, "void") == 0 || strcmp(t, "void*") == 0 ||
        strcmp(t, "bool") == 0) return 0;
    return is_view_type(t);
}
/* 整数类型的位移位宽; 非整数返回 0（不参与移位宽度诊断） */
static int int_bit_width(const char *t) {
    if (!t) return 0;
    if (strcmp(t, "I8") == 0 || strcmp(t, "U8") == 0 || strcmp(t, "signed char") == 0 || strcmp(t, "unsigned char") == 0) return 8;
    if (strcmp(t, "I16") == 0 || strcmp(t, "U16") == 0 || strcmp(t, "short") == 0 || strcmp(t, "unsigned short") == 0) return 16;
    if (strcmp(t, "I32") == 0 || strcmp(t, "U32") == 0 || strcmp(t, "int") == 0 || strcmp(t, "unsigned int") == 0) return 32;
    if (strcmp(t, "I64") == 0 || strcmp(t, "U64") == 0 || strcmp(t, "long long") == 0 || strcmp(t, "unsigned long long") == 0) return 64;
    return 0;
}

/* ================================================================
 * [E1019] 常量表达式溢出判定 —— 规范 §11.1
 *
 * §11.1 把「常量表达式溢出」列为**编译期错误**（括号里写的是
 * 「避免常量传播中的歧义」）。而实测（bug.md §79.2）本编译器**静默放行**：
 * `let x: I32 = 2147483647 * 2` 折成字面量 4294967294，截断发生在
 * C 侧赋值那一步（生成 C 实测 `int x = 4294967294;`），运行期得 -2。
 *
 * 第一版这一格用 `p = a*b; ovf = (p / b != a)` 判定，**抓不到**——
 * 那只抓「64 位里就算不出来」的，而本例在 long long 里算得出来
 * （4294967294），真正的溢出在**收窄到 W 位**那一步。
 * 问错了问题，就抓不到。**判据要问「放不放得进 W 位」。**
 *
 * 两边都必须是整数字面量（规格如此，也是爆炸半径能预先量的原因）。
 * ================================================================ */
static int int_const_ovf(long long a, long long b, const char *op, int w) {
    long long lo, hi;
    if (w == 32) { lo = -2147483648LL; hi = 2147483647LL; }
    else         { lo = (-9223372036854775807LL - 1); hi = 9223372036854775807LL; }
    if (strcmp(op, "+") == 0)
        return (b > 0 && a > hi - b) || (b < 0 && a < lo - b);
    if (strcmp(op, "-") == 0)
        return (b > 0 && a < lo + b) || (b < 0 && a > hi + b);
    if (strcmp(op, "*") != 0) return 0;
    if (a == 0 || b == 0) return 0;
    if (w == 32) {
        /* |a|、|b| ≤ 2^31 ⇒ 乘积 ≤ 2^62，放得进 I64：**纯乘法**，无除法 */
        long long aa = a < 0 ? -a : a, bb = b < 0 ? -b : b;
        long long m = aa * bb;
        if (m <= hi) return 0;                 /* 两边都放得下 */
        if (m == 2147483648LL && (a < 0) != (b < 0)) return 0;  /* -2^31 合法 */
        return 1;
    }
    /* W=64：乘积可能溢出 long long ⇒ 不能真算，用 SEI INT33-C 的除法反查 */
    {
        long long m = a * b;
        if (m / b != a) return 1;
        if (a == -1 && b == lo) return 1;
        if (b == -1 && a == lo) return 1;
        return m < lo || m > hi;
    }
}


/* ================================================================
 * [E1027] view 形参上的 `p as Ptr` —— 规范 §20.1（附录 I）
 *
 * **一个拼法两种语义**，且是本项目全部年限里没人发现的那一条：
 *   · `&p as Ptr` → **入口副本**的地址（§17.1 机制成立）
 *   · `p as Ptr`  → **调用方对象**的地址（绕过入口副本）
 * 实测两者在 view 形参上**差 8 字节**（两个指针槽），在**局部** view 上**相同**
 * —— 所以模型无法从代码本身判断对错（bug.md §82.3b 四步分离）。
 *
 * 同一个 `p as Ptr` 在 **Ptr 变量上是恒等 cast**，模型没有任何线索能看出
 * 它在 view 形参上换了语义。所以**报错并给出唯一正确写法**。
 *
 * 规范曾自相矛盾：§17.4-1 说它是副本地址，§6.5 R4 把它定为主机制惯用法，
 * 而 13 处生产代码正照 R4 写（bug.md §82.3c）。§6.5 R4 已改为
 * 「self 一律传字段值本身」，本检查是那次修订的落地。
 * ================================================================ */
static const char **sem_view_params = NULL;
static int sem_view_params_n = 0;
/* [E1028] 禁止对 `const` 形参取 `&`（规范 §6.2 + §20.1）
 *
 * `const p: ViewType` 的「字段只读」只拦得住 `p.f = x`（[E1010]），
 * **拦不住** `&p as Ptr` 之后的 `ptr_write_*` —— 实测那样写**干净编译通过**，
 * 而且**写入直达调用方**（bug.md §87.1）。
 * 而 §20.1 把 `&p as Ptr` 定成取址的**唯一规范写法**，§6.4/§7.4 整章在教裸偏移写
 * —— **一条只在「规规矩矩那条路」上生效的约束，换一种写法就绕过。**
 *
 * 正解是**减法**：const 形参**不提供**取址写法，于是没有绕过路径。
 * `&p as Ptr` 仍是「可写 view 形参取址」的唯一拼法，两条规则不冲突。 */
static const char **sem_const_params = NULL;
static int sem_const_params_n = 0;
static int sem_is_const_param(const char *name) {
    for (int i = 0; i < sem_const_params_n; i++)
        if (strcmp(sem_const_params[i], name) == 0) return 1;
    return 0;
}
static void sem_const_params_clear(void) {
    for (int i = 0; i < sem_const_params_n; i++) free((void *)sem_const_params[i]);
    free((void *)sem_const_params);
    sem_const_params = NULL; sem_const_params_n = 0;
}
static int sem_is_view_param(const char *name) {
    for (int i = 0; i < sem_view_params_n; i++)
        if (strcmp(sem_view_params[i], name) == 0) return 1;
    return 0;
}
static void sem_view_params_clear(void) {
    for (int i = 0; i < sem_view_params_n; i++) free((void *)sem_view_params[i]);
    free((void *)sem_view_params);
    sem_view_params = NULL; sem_view_params_n = 0;
}
static void check_expr(ASTNode *n) {
    if (!n) return;
    switch (n->type) {
        case AST_BINARY_EXPR: if (n->child_count >= 2) {
            check_expr(n->children[0]); check_expr(n->children[1]);
            ASTNode *L = n->children[0], *R = n->children[1];
            TokenType bop = n->token.type;
            /* [E1014] 视图是值类型，没有"空"的概念，也不可整体比较（规范 §3.5.4） */
            if (bop == TOK_EQ || bop == TOK_NE) {
                const char *lt = expr_type(L), *rt = expr_type(R);
                int lv = is_view_operand(lt), rv = is_view_operand(rt);
                int r_is_null_lit = (R->type == AST_LITERAL_EXPR && R->token.type == TOK_NULL);
                int r_is_int_lit = (R->type == AST_LITERAL_EXPR && R->token.type == TOK_INTEGER);
                int l_is_null_lit = (L->type == AST_LITERAL_EXPR && L->token.type == TOK_NULL);
                int l_is_int_lit = (L->type == AST_LITERAL_EXPR && L->token.type == TOK_INTEGER);
                if ((lv && (rv || r_is_null_lit || r_is_int_lit)) ||
                    (rv && (l_is_null_lit || l_is_int_lit))) {
                    bscc_sem_error(sem_ctx, n->line, n->col, n->source_file,
                        "[E1014] 视图类型 '%s' 不能参与 ==/!= 比较: 视图是值类型没有空语义. 改法: 对指针参数用 ptr == null; 对视图字段逐个比较; 判 union 槽未绑定用字段判空(如 p.fn == 0)",
                        lv ? lt : rt);
                }
            }
            /* [E1018] 常量移位量越界: 编译期错误（规范 §11.3，trap 语义只适用于变量移位量） */
            if ((bop == TOK_SHL || bop == TOK_SHR) &&
                R->type == AST_LITERAL_EXPR && R->token.type == TOK_INTEGER) {
                long long sh = R->token.value.int_val;
                int w = int_bit_width(expr_type(L));
                if (w > 0 && sh >= w) {
                    bscc_sem_error(sem_ctx, n->line, n->col, n->source_file,
                        "[E1018] 移位量 %lld 超出左操作数类型 '%s' 的位宽 %d. 改法: 需要 64 位位移时显式写 (x as U64) << n",
                        sh, expr_type(L), w);
                }
            }
            /* [E1019] 常量表达式溢出 —— 规范 §11.1：这是**编译期错误**
             * （括号：「避免常量传播中的歧义」）。实测（bug.md §79.2）
             * 两侧都**静默放行**：`2147483647 * 2` 折成 4294967294，
             * 截断落在 C 侧赋值那一步，运行期得 -2 —— 一个**静默的错误值**。
             * 判定见文件上方 int_const_ovf()：问的是「放不放得进 W 位」，
             * 不是「64 位里算不算得出」。 */
            if (L->type == AST_LITERAL_EXPR && L->token.type == TOK_INTEGER &&
                R->type == AST_LITERAL_EXPR && R->token.type == TOK_INTEGER &&
                (bop == TOK_PLUS || bop == TOK_MINUS || bop == TOK_STAR)) {
                long long a = L->token.value.int_val, b = R->token.value.int_val;
                int w = int_bit_width(expr_type(L));
                /* 裸整数字面量**没有**已解析类型（expr_type 回 NULL），
                 * 按 §11.3「`1` 缺省为 `I32`」回退：有标注用标注，没有才回退。 */
                if (w != 32 && w != 64)
                    w = (a >= -2147483648LL && a <= 2147483647LL &&
                         b >= -2147483648LL && b <= 2147483647LL) ? 32 : 64;
                const char *op = (bop == TOK_PLUS) ? "+" : (bop == TOK_MINUS) ? "-" : "*";
                if (int_const_ovf(a, b, op, w)) {
                    bscc_sem_error(sem_ctx, n->line, n->col, n->source_file,
                        "[E1019] 常量表达式 %lld %s %lld 的结果放不进 '%s' 的 %d 位（规范 §11.1 要求常量溢出是编译期错误；两补码截断只适用于**运行期**的变量运算）. 改法: 显式拓宽左操作数（写成 a as I64 %s b），或改用运行期变量表达这个值",
                        a, op, b, expr_type(L) ? expr_type(L) : (w == 32 ? "I32" : "I64"), w, op);
                }
            }
            /* [E1025] 常量表达式除零 —— 规范 §11.2 把这条列为**编译期错误**，
             * 而实测（bug.md §79.2）本编译器**静默折成 0**：一个静默的错误值比判死坏得多。
             * 修好了，`tests/spec.sh` 的 `const_div0` 那一案从红转绿。
             *
             * **同一段里原本还有一条 [E1019] 常量溢出，量过之后撤掉了**：
             * 它挂在 `case AST_BINARY_EXPR` 的 `L`/`R` 都是整数字面量这一支上，而
             * `2147483647 * 2` 的那个节点**根本走不到这里**（加临时探针量到的是别的
             * 二元式，来自 import 的运行时声明）。留着不触发的代码比没有更坏 ——
             * 它读起来像「已实现」，而门禁是红的，两者会互相掩盖。
             * 那一案仍然**红着并被钉住**（`tests/spec.sh` 的 `const_i32_overflow`），
             * 见 bug.md §79.3：溢出这一格要在常量求值的那一层判，不是语义遍历那一层。 */
            if (L->type == AST_LITERAL_EXPR && L->token.type == TOK_INTEGER &&
                R->type == AST_LITERAL_EXPR && R->token.type == TOK_INTEGER &&
                (bop == TOK_SLASH || bop == TOK_PERCENT) && R->token.value.int_val == 0) {
                bscc_sem_error(sem_ctx, n->line, n->col, n->source_file,
                    "[E1025] 常量表达式 %lld %s 0 是常量除零（规范 §11.2 要求编译期错误；运行期整数除零才走 trap）. 改法: 把除数改成运行期变量，或先判非零再除",
                    L->token.value.int_val, (bop == TOK_SLASH) ? "/" : "%");
            }
            break; }
        case AST_IDENT_EXPR:
            if (strcmp(n->token.lexeme, "_") == 0) break;
            if (!find_sym(sem_scope, n->token.lexeme)) {
                /* 专项: 表达式位置的 'when' — 语言无 when 表达式 (双端一致) */
                if (strcmp(n->token.lexeme, "when") == 0) {
                    bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "[E0004] 不支持 when 表达式。改法: 先声明 let mut x: T = 默认值, 再用 when 条件: x = 分支A else: x = 分支B 两步赋值");
                    break;
                }
                bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "[E1005] 未定义的标识符 '%s': 变量或函数未声明. 若是扩展库函数, 需先 import 对应模块; 若是局部变量, 需先用 let 声明", n->token.lexeme);
            } else if (sem_is_moved(n->token.lexeme)) {
                /* [E1006] 移动后使用: 在表达式访问的唯一路径上检查, 避免 check_stmt 重复遍历导致双报 */
                bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "[E1006] 变量 '%s' 已被移动: 赋值后原变量失效. 字符串使用移动语义", n->token.lexeme);
            }
            if (!n->type_annotation) {
                Symbol *s = find_sym(sem_scope, n->token.lexeme);
                if (s) { n->type_annotation = sem_strdup(s->data_type); if (!n->type_annotation) return; }
            }
            break;
        case AST_CALL_EXPR:
            for (int i = 1; i < n->child_count; i++) check_expr(n->children[i]);
            {
                ASTNode *f = n->children[0];
                if (f->type == AST_IDENT_EXPR && strcmp(f->token.lexeme, "countof") == 0) {
                    /* v0.1.0 内建 countof: 编译期行数，实参必须是静态表全局名 */
                    ASTNode *arg = n->child_count >= 2 ? n->children[1] : NULL;
                    Symbol *ts = (arg && arg->type == AST_IDENT_EXPR) ? find_sym(sem_scope, arg->token.lexeme) : NULL;
                    if (!ts || !ts->is_table) {
                        bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "[E1024] countof 实参必须是静态表全局名. 改法: 先声明 let 表名: [视图名; _] = [...], 再 countof(表名)");
                    } else {
                        if (n->type_annotation) { free(n->type_annotation); n->type_annotation = NULL; }
                        n->type_annotation = sem_strdup("I32");
                        if (!n->type_annotation) return;
                        n->token.value.int_val = ts->table_count;
                    }
                    break;
                }
                if (f->type == AST_IDENT_EXPR) {
                    Symbol *s = find_sym(sem_scope, f->token.lexeme);
                    /* [E1005] 未定义函数调用: 禁止隐式外部函数声明（规范 §13.4, bug 7.4/幻影调用链接期才爆的根因） */
                    if (!s) {
                        bscc_sem_error(sem_ctx, f->line, f->col, f->source_file,
                            "[E1005] 未定义的函数 '%s': 全项目(含 import 闭包与 runtime.bs)无此声明. 幻影 API 改法: 检索确认实际函数名; 跨模块函数需先 import 其定义模块",
                            f->token.lexeme);
                    } else
                    if (s && s->type != SYM_TYPE) {
                        /* ★[E1026]（§20.1/附录 C）：callee 是 **SYM_VAR 变量** = 把
                           函数地址装在 Ptr 里当函数直调 —— L0 不支持。早先放行到
                           codegen，从 tcc 漏出 `<string>:NNN: function pointer
                           expected`（无文件位置，bug.md §83.2）；规范已写明「要补
                           的是诊断，不是这个能力」。典型形状：
                           let f: Ptr = twice as Ptr … f(21)。
                           类型化回调的唯一规范形态是 fn 字段 + p.字段(实参)
                           （§6.5/§20.3）。与 BS 侧 semacore 同构。 */
                        if (s->type == SYM_VARIABLE && s->data_type &&
                            (strcmp(s->data_type, "Ptr") == 0 || strcmp(s->data_type, "Ptr32") == 0)) {
                            bscc_sem_error(sem_ctx, f->line, f->col, f->source_file,
                                "[E1026] 不能直接调用 Ptr 形态的函数地址 '%s'. 改法: 把函数装进类型化 fn 字段 (§6.5), 经 p.字段(实参) 调用 —— ABI 由编译器生成, 不经裸地址",
                                f->token.lexeme);
                        }
                        /* 重分析同一节点时先释放旧标注，避免覆盖泄漏（LSP 长驻场景） */
                        if (n->type_annotation) { free(n->type_annotation); n->type_annotation = NULL; }
                        n->type_annotation = sem_strdup(s->return_type ? s->return_type : "Void"); if (!n->type_annotation) return;
                        /* 禁止 free(string): 检查函数名为 free 且参数为 string 类型 */
                        if ((strcmp(f->token.lexeme, "free") == 0 || strcmp(f->token.lexeme, "hub_free") == 0) && n->child_count >= 2) {
                            ASTNode *arg = n->children[1];
                            /* 仅当参数是直接为 string 变量（无 as Ptr 转换）时禁止 */
                            if (arg->type == AST_IDENT_EXPR) {
                                const char *arg_type = expr_type(arg);
                                if (arg_type && (strcmp(arg_type, "string") == 0 || strcmp(arg_type, "char*") == 0)) {
                                    char _emsg[6208];
                                    int _en = snprintf(_emsg, sizeof(_emsg), "[E1003] 不能 free string 变量 '%s': string 由编译器自动管理内存. 若需手动释放, 请先用 '%s as Ptr' 转换为裸指针", arg->token.lexeme, arg->token.lexeme);
                                    if (_en < 0 || (size_t)_en >= sizeof(_emsg)) {
                                        /* 标识符超长时截断展示，保证诊断仍可用 */
                                        _emsg[sizeof(_emsg) - 1] = '\0';
                                    }
                                    bscc_sem_error(sem_ctx, arg->line, arg->col, arg->source_file, _emsg);
                                }
                            }
                        }
                        /* 互递归检测: 如果函数体内调用自身或形成循环 */
                        if (strcmp(f->token.lexeme, "main") != 0 && sem_fn_is_analyzing(f->token.lexeme)) {
                            /* 允许直接递归，但检测间接互递归 */
                            if (sem_fn_stack_depth > 1 && sem_fn_stack[sem_fn_stack_depth - 1] != f->token.lexeme) {
                                /* 构建调用链消息 */
                                char chain[1024] = "";
                                for (int si = 0; si < sem_fn_stack_depth; si++) {
                                    if (si > 0) diag_strcat(chain, sizeof(chain), " → ");
                                    diag_strcat(chain, sizeof(chain), sem_fn_stack[si]);
                                }
                                diag_strcat(chain, sizeof(chain), " → ");
                                diag_strcat(chain, sizeof(chain), f->token.lexeme);
                                bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "[E1011] 检测到互递归调用: %s. 互递归可能导致无限代码生成, 请使用单层递归或循环替代", chain);
                            }
                        }
                        /* print 家族类型引导 (LLM 高频陷阱, 双端对齐 frontend) */
                        if ((strcmp(f->token.lexeme, "print") == 0 || strcmp(f->token.lexeme, "println") == 0) && n->child_count >= 2) {
                            const char *pt0 = expr_type(n->children[1]);
                            if (pt0[0]=='I' || pt0[0]=='U' || pt0[0]=='F' || strcmp(pt0,"Bool")==0)
                                bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "[E1002] %s() 只接受 string 实参 (传入 %s)。改法: 整型用 print_int(x); 字符串化用 print(hub_string(x)); 浮点用 print(hub_stringf(x))", f->token.lexeme, pt0);
                        }
                        /* 参数数量检查: builtin 有签名(param_count>0)同样纳入
                         * (对齐 frontend —— core extern 参数个数漏检修复) */
                        if (s->param_count > 0) {
                            int arg_count = n->child_count - 1;
                            int min_args = s->param_count;
                            if (s->is_variadic) min_args--;  /* 可变参数函数: 最后一个参数是 ... */
                            bool ok = s->is_variadic ? (arg_count >= min_args) : (arg_count == min_args);
                            if (!ok)
                                bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "[E0006] 函数 '%s' 期望 %s %d 个参数, 但传入了 %d 个. 改法: 检查函数调用参数个数",
                                    f->token.lexeme,
                                    s->is_variadic ? "至少" : "恰好",
                                    min_args, arg_count);
                            /* 参数类型检查 (仅警告; builtin 收窄 —— 与 frontend 对齐,
                             * 待 lib/compiler 源清偿 I32→U8 债后再全开) */
                            if (ok && s->param_types && !s->is_builtin) {
                                int check_count = s->is_variadic ? min_args : arg_count;
                                for (int ai = 0; ai < check_count && ai < arg_count; ai++) {
                                    ASTNode *arg = n->children[ai + 1];
                                    const char *arg_type = expr_type(arg);
                                    const char *param_type = s->param_types[ai];
                                    if (strcmp(arg_type, "unknown") == 0 || strcmp(param_type, "unknown") == 0) continue;
                                    const char *ca = bs_type_to_c(arg_type);
                                    const char *cp = bs_type_to_c(param_type);
                                    if (strcmp(ca, cp) == 0) continue;
                                    /* null 可传给指针类型 */
                                    if (strcmp(arg_type, "Ptr") == 0 && strstr(cp, "char*")) continue;
                                    /* 整数字面量可传给整数类型 */
                                    if (arg->type == AST_LITERAL_EXPR && arg->token.type == TOK_INTEGER) {
                                        if (strstr(cp, "int") || strstr(cp, "char") || strstr(cp, "short") || strstr(cp, "long"))
                                            continue;
                                    }
                                    bscc_sem_error(sem_ctx, arg->line, arg->col, arg->source_file, "[E1002] 函数 '%s' 的第 %d 个参数类型不匹配: 期望 %s, 传入 %s. 请使用 'as' 显式转换",
                                        f->token.lexeme, ai + 1, param_type, arg_type);
                                }
                            }
                        }
                    }
                }
            }
            break;
        case AST_BORROW_EXPR:
            if (n->child_count > 0) {
                ASTNode *inner = n->children[0];
                if (inner->type == AST_IDENT_EXPR) {
                    /* [E1028] 禁止对 `const` 形参取 `&`（规范 §6.2 + §20.1）。
                     * 不禁的话 `const` 只拦得住 `p.f = x`（[E1010]），
                     * 而 `&p as Ptr` 之后的 `ptr_write_*` **干净编译通过且直达调用方**
                     * （bug.md §87.1）—— §20.1 说 `&p as Ptr` 是取址的**唯一**拼法，
                     * 所以禁掉它 const 才有牙齿。 */
                    if (sem_is_const_param(inner->token.lexeme)) {
                        bscc_sem_error(sem_ctx, inner->line, inner->col, inner->source_file,
                            "[E1028] 不能对 `const` 形参 '%s' 取地址: `const` 承诺「字段只读」，而 `&` 会把可写别名交出去，ptr_write_* 就能绕过 [E1010] 直达调用方（规范 §6.2 + §20.1）. 改法: 去掉 `const`；或不要取地址，直接在函数体内改字段（那会正常报 [E1010]）",
                            inner->token.lexeme);
                    }
                    if (!find_sym(sem_scope, inner->token.lexeme))
                        bscc_sem_error(sem_ctx, inner->line, inner->col, inner->source_file, "未定义的标识符: %s", inner->token.lexeme);
                    bool is_mut = n->child_count > 1 && n->children[1]->type == AST_MUT;
                    if (is_mut && sem_borrow_count_for(inner->token.lexeme) > 0)
                        bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "不能可变借用 '%s'，已有活跃借用存在", inner->token.lexeme);
                    if (!is_mut && sem_borrow_has_mut(inner->token.lexeme))
                        bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "不能不可变借用 '%s'，已有可变借用存在", inner->token.lexeme);
                    sem_borrow_add(inner->token.lexeme, is_mut);
                } else {
                    check_expr(inner);
                }
            }
            break;
        case AST_FIELD_ACCESS: {
            if (n->child_count >= 2) {
                check_expr(n->children[0]);
                const char *base_type = expr_type(n->children[0]);
                if (base_type && strcmp(base_type, "unknown") != 0) {
                    ViewType *vt = view_table_find(&sem_ctx->view_table, base_type);
                    if (vt) {
                        const char *field_name = n->children[1]->token.lexeme;
                        ViewField *vf = view_find_field(vt, field_name);
                        if (vf) {
                            n->type_annotation = sem_strdup(vf->type); if (!n->type_annotation) return;
                        } else {
                            char avail_hint[1024]; avail_hint[0] = '\0';
                            for (int k = 0; k < vt->field_count; k++) {
                                if (k > 0) diag_strcat(avail_hint, sizeof(avail_hint), ", ");
                                diag_strcat(avail_hint, sizeof(avail_hint), vt->fields[k].name);
                                diag_strcat(avail_hint, sizeof(avail_hint), ": ");
                                diag_strcat(avail_hint, sizeof(avail_hint), vt->fields[k].type);
                            }
                            bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "view '%s' 没有字段 '%s'. 可用字段: %s", base_type, field_name, avail_hint);
                        }
                    }
                }
            }
            break;
        }
        case AST_VIEW_CONSTRUCT: {
            for (int i = 1; i < n->child_count; i += 2) {
                if (i + 1 < n->child_count) check_expr(n->children[i + 1]);
            }
            /* 校验字段完整性: 所有字段必须提供，不允许多余字段 */
            if (n->child_count >= 1 && n->children[0]->type == AST_TYPE_NAME) {
                const char *vtype = n->children[0]->token.lexeme;
                ViewType *vt = view_table_find(&sem_ctx->view_table, vtype);
                if (vt) {
                    /* 收集提供的字段名 */
                    int provided = 0;
                    const char *provided_names[64];
                    for (int i = 1; i + 1 < n->child_count; i += 2) {
                        if (n->children[i]->type == AST_IDENT_EXPR && provided < 64)
                            provided_names[provided++] = n->children[i]->token.lexeme;
                    }
                    /* 检查缺失字段 */
                    for (int i = 0; i < vt->field_count; i++) {
                        bool found = false;
                        for (int j = 0; j < provided; j++) {
                            if (strcmp(vt->fields[i].name, provided_names[j]) == 0) { found = true; break; }
                        }
                        if (!found) {
                            /* 构建正确写法提示 */
                            char fields_hint[2048]; fields_hint[0] = '\0';
                            for (int k = 0; k < vt->field_count; k++) {
                                if (k > 0) diag_strcat(fields_hint, sizeof(fields_hint), ", ");
                                diag_strcat(fields_hint, sizeof(fields_hint), vt->fields[k].name);
                                diag_strcat(fields_hint, sizeof(fields_hint), ": ...");
                            }
                            bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "view 构造缺少字段 '%s.%s'. 需要提供所有字段. 正确写法: %s { %s }", vtype, vt->fields[i].name, vtype, fields_hint);
                        }
                    }
                    /* 检查多余字段 */
                    for (int j = 0; j < provided; j++) {
                        bool found = false;
                        for (int i = 0; i < vt->field_count; i++) {
                            if (strcmp(vt->fields[i].name, provided_names[j]) == 0) { found = true; break; }
                        }
                        if (!found) {
                            char avail_hint[1024]; avail_hint[0] = '\0';
                            for (int k = 0; k < vt->field_count; k++) {
                                if (k > 0) diag_strcat(avail_hint, sizeof(avail_hint), ", ");
                                diag_strcat(avail_hint, sizeof(avail_hint), vt->fields[k].name);
                            }
                            bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "view '%s' 没有字段 '%s'. 可用字段: %s", vtype, provided_names[j], avail_hint);
                        }
                    }
                    /* 检查字段类型匹配 */
                    for (int i = 1; i + 1 < n->child_count; i += 2) {
                        if (n->children[i]->type != AST_IDENT_EXPR) continue;
                        const char *fname = n->children[i]->token.lexeme;
                        ASTNode *fval = n->children[i + 1];
                        ViewField *vf = view_find_field(vt, fname);
                        if (!vf) continue;
                        const char *val_type = expr_type(fval);
                        if (strcmp(val_type, "unknown") == 0) continue;
                        const char *fc = bs_type_to_c(vf->type);
                        const char *vc = bs_type_to_c(val_type);
                        /* 类型化函数指针字段 (v0.3.0): 绑定具名函数并按签名校验, 0 = 空 */
                        if (is_fnptr_type(vf->type)) {
                            if (fval->type == AST_LITERAL_EXPR && fval->token.type == TOK_INTEGER)
                                continue; /* p.f = 0 */
                            if (fval->type == AST_IDENT_EXPR) {
                                Symbol *fs = find_sym(sem_scope, fval->token.lexeme);
                                if (fs && fs->type == SYM_FUNCTION) {
                                    const char *fsig = fnptr_sig_of_function(fs);
                                    if (fsig && strcmp(fsig, vf->type) == 0) continue;
                                    bscc_sem_error(sem_ctx, fval->line, fval->col, fval->source_file,
                                        "[E1021] view '%s' 函数指针字段 '%s' 签名不匹配: 字段签名 %s, 函数签名 %s. 参数个数/类型/返回类型必须逐一相等",
                                        vtype, fname, vf->type, fsig ? fsig : "?");
                                    continue;
                                }
                                bscc_sem_error(sem_ctx, fval->line, fval->col, fval->source_file,
                                    "view '%s' 函数指针字段 '%s' 只能绑定具名函数或 0 (不能绑定 'as Ptr' 取址)", vtype, fname);
                                continue;
                            }
                        }
                        if (strcmp(fc, vc) == 0) continue;
                        /* null 可赋值给指针类型 */
                        if (strcmp(val_type, "Ptr") == 0 && strstr(fc, "char*")) continue;
                        /* 整数字面量可赋值给整数类型 */
                        if (fval->type == AST_LITERAL_EXPR && fval->token.type == TOK_INTEGER) {
                            if (strstr(fc, "int") || strstr(fc, "char") || strstr(fc, "short") || strstr(fc, "long"))
                                continue;
                        }
                        bscc_sem_error(sem_ctx, fval->line, fval->col, fval->source_file, "view '%s' 字段 '%s' 类型不匹配: 期望 %s, 传入 %s. 请使用 'as' 显式转换",
                            vtype, fname, vf->type, val_type);
                    }
                }
            }
            break;
        }

        case AST_TABLE_LITERAL:
            for (int i = 0; i < n->child_count; i++) check_expr(n->children[i]);
            break;

        case AST_TYPE_CAST: if (n->child_count > 0) { check_expr(n->children[0]);
            /* 禁止的类型转换检查 */
            if (n->child_count >= 2) {
                ASTNode *src_expr = n->children[0];
                ASTNode *target_type = n->children[1];
                const char *src_t = expr_type(src_expr);
                const char *tgt_t = NULL;
                if (target_type->type == AST_TYPE_PTR || target_type->type == AST_BORROW_TYPE) {
                    tgt_t = ast_type_to_c(target_type);
                } else {
                    tgt_t = bs_type_to_c(target_type->token.lexeme);
                }
                if (target_type->type == AST_TYPE_PTR || target_type->type == AST_TYPE_NAME || target_type->type == AST_BORROW_TYPE) {
                /* [E1015] 整数(含 0) as ViewType 一律禁止: NULL 视图实参不存在（规范 §3.5, bug 11.4 根因） */
                if (is_view_operand(tgt_t) && int_bit_width(src_t) > 0) {
                    bscc_sem_error(sem_ctx, n->line, n->col, n->source_file,
                        "[E1015] 禁止的转换: 整数类型 '%s' 不能转换为视图 '%s'. 视图参数必须有真实对象; 传空指针请改用 Ptr 形参 (0 as Ptr)",
                        src_t, target_type->token.lexeme);
                }
                /* [E1017] 非零整数字面量 as Ptr: 值/指针语义混用（规范 §3.5 rule 4, bug 3.5/10.2/11.3 三轮根因） */
                int tgt_is_ptr = (target_type->type == AST_TYPE_NAME && strcmp(target_type->token.lexeme, "Ptr") == 0);
                /* [E1028] `const` 形参**不提供**取址写法（规范 §6.2 + §20.1）。
                 *
                 * 原实现只挂在 AST_BORROW_EXPR（`&p`）上，而 §7.6a **已废止 `&`** ——
                 * 于是**唯一合法的取址拼法 `p as Ptr` 整个绕过了 E1028**：
                 * `const` 在唯一能写的那条路上没有牙齿。实测那样写**干净编译通过**、
                 * 且 `ptr_write_*` **直达调用方**（bug.md §87.1）。
                 * 门禁 tests/spec/const_param_amp_neg 走的就是 `p as Ptr`，它曾是红的。
                 * 两种拼法共用同一个判据 `sem_is_const_param`。 */
                if (tgt_is_ptr && src_expr->type == AST_IDENT_EXPR &&
                    sem_is_const_param(src_expr->token.lexeme)) {
                    bscc_sem_error(sem_ctx, src_expr->line, src_expr->col, src_expr->source_file,
                        "[E1028] 不能对 `const` 形参 '%s' 取地址: `const` 承诺「字段只读」，而 `as Ptr` 会把可写别名交出去，ptr_write_* 就能绕过 [E1010] 直达调用方（规范 §6.2 + §20.1）. 改法: 去掉 `const`；或不要取地址，直接在函数体内改字段（那会正常报 [E1010]）",
                        src_expr->token.lexeme);
                }
                /* [E1029] 一元 `&` **已废止**（规范 §7.6a / §20.1 / §20.1b）。
                 *
                 * `&p` 与 `p as Ptr` 在 view 形参上**不等价**：前者给**入口副本**、
                 * 后者给**调用方那个对象**，实测差 8 字节（bug.md §82.3b）。
                 * **一个拼法在两类位置上含义不同**是 0.x 期最主要的自洽性缺口。
                 * 废止后 `&T` 的合法用途数为 **0**（§20.1b），所以判据不挑目标类型：
                 * 只要源表达式是借用就报错 —— `&p as Ptr` / `&p as *T` 全覆盖。
                 *
                 * 保留 `&T` 这个残余类型、而不让 `&` 直接变成语法错误，是为了让诊断
                 * 说清「你传的是 `&VPair`，我要 `Ptr`」并给出迁移落点（§20.1b）。
                 *
                 * 本码是**迁移期门禁**：它让 `&` 的每一处使用可被机械定位，
                 * 从而把「读站点」（迁移可观测等价）与「写站点」（不等价）分开处理。 */
                if (src_expr->type == AST_BORROW_EXPR) {
                    bscc_sem_error(sem_ctx, n->line, n->col, n->source_file,
                        "[E1029] 一元 `&` 取地址已废止（规范 §7.6a / §20.1）. 唯一规范拼法是 `x as Ptr`. 注意两者**不等价**: `&x` 给**副本**地址，`x as Ptr` 给**该 view 所指的那个对象**的地址 —— 在 view 形参上实测差 8 字节（规范 §17.1）. 改法: 先确认你要哪一个 —— 改调用方状态用 `p.f = x`（A 通路，出口写回有保证）；要活过本次调用的 self 指针用 `p as Ptr`（B 通路，该回调必须只读）");
                }
                /* [E1027] 已撤回（规范 §17.1 冻结）：view 形参上的 `p as Ptr` 是
                 * **地址通路 B**（该 view 所指的对象），是自注册回调
                 * （compile_pipe 的 ops.run 等）的**承重**写法。撤回理由与教训
                 * 见 bug.md §88/§89 —— 落地前必须先量「被禁的那个写法在仓库里
                 * 到底在干什么」，而不是假定它没用。 */
                if (tgt_is_ptr && src_expr->type == AST_LITERAL_EXPR && src_expr->token.type == TOK_INTEGER &&
                    src_expr->token.value.int_val != 0) {
                    bscc_sem_error(sem_ctx, n->line, n->col, n->source_file,
                        "[E1017] 非零整数字面量不能转为 Ptr: 切片/缓冲区按地址读取会段错误. 改法: 值语义写入用 slice_wbyte; 需存数值先 ptr_alloc 写入再传指针");
                }
                /* [E1001] 32 位及以下整数 as Ptr 必须先链式 as I64（规范 §3.5 rule 4, 编译器强制）
                   整数字面量源不参与本规则: 0 豁免, 非零字面量由 E1017 定向诊断 */
                if (tgt_is_ptr && int_bit_width(src_t) > 0 && int_bit_width(src_t) < 64 &&
                    !(src_expr->type == AST_LITERAL_EXPR && src_expr->token.type == TOK_INTEGER)) {
                    bscc_sem_error(sem_ctx, n->line, n->col, n->source_file,
                        "[E1001] 禁止的转换: %s 不能直接转 Ptr. 改法: 先 (x as I64) as Ptr（0 as Ptr 空指针除外）", src_t);
                }
                }
                /* Bool -> Ptr: 禁止 */
                if ((strcmp(src_t, "Bool") == 0 || strcmp(src_t, "bool") == 0) &&
                    strstr(tgt_t, "*") != NULL) {
                    bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "[E1001] 禁止的类型转换: Bool 不能转换为指针类型 %s", tgt_t);
                }
                /* Void -> 任何类型: 禁止 */
                if ((strcmp(src_t, "Void") == 0 || strcmp(src_t, "void") == 0) &&
                    n->line > 0) {
                    bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "[E1001] 禁止的类型转换: Void 不能转换为其他类型");
                }
                /* Ptr -> Bool: 禁止 */
                if (strstr(tgt_t, "bool") != NULL && strcmp(tgt_t, "bool") == 0 &&
                    (strstr(bs_type_to_c(src_t), "*") != NULL || strcmp(src_t, "Ptr") == 0 || strcmp(src_t, "string") == 0)) {
                    bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "[E1001] 禁止的类型转换: 指针类型不能转换为 Bool");
                }
                /* Ptr -> string: 禁止（绕过 SAL 自动生命周期）。
                   判定须用 BS 源类型名: string 与 Ptr 的 C 映射同为 char*, 在 C 层无法区分 */
                if ((strcmp(src_t, "Ptr") == 0) &&
                    target_type->type == AST_TYPE_NAME && strcmp(target_type->token.lexeme, "string") == 0) {
                    bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "[E1001] 禁止的类型转换: Ptr 不能转换为 string（绕过 SAL 生命周期）. 改法: 用 hub_from_cstr(p) 读取 C 字符串");
                }
                /* string -> 整数: 禁止（改用 hub_text_parse_int） */
                if (strcmp(src_t, "string") == 0 && target_type->type == AST_TYPE_NAME) {
                    const char *tl = target_type->token.lexeme;
                    if ((tl[0]=='I' && (strcmp(tl,"I8")==0||strcmp(tl,"I16")==0||strcmp(tl,"I32")==0||strcmp(tl,"I64")==0)) ||
                        (tl[0]=='U' && (strcmp(tl,"U8")==0||strcmp(tl,"U16")==0||strcmp(tl,"U32")==0||strcmp(tl,"U64")==0))) {
                        bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "[E1001] 禁止的类型转换: string 不能转换为整数类型 %s. 改法: 用 hub_text_parse_int(s, &out) 解析", tl);
                    }
                }
                /* *ViewType -> string: 禁止（结构化指针不能当字符串使用） */
                if (strcmp(tgt_t, "char*") == 0 && !strcmp(bs_type_to_c(src_t), "char*") &&
                    src_t != NULL && src_t[0] != '\0' && src_t[0] != 'I' && src_t[0] != 'U' &&
                    src_t[0] != 'F' && src_t[0] != 'B' && src_t[0] != 's' && src_t[0] != 'P' &&
                    src_t[0] != 'V' && src_t[0] != 'A' && strcmp(src_t, "null") != 0) {
                    /* View type pointer -> string: detect by checking if src is a view type */
                    if (strcmp(src_t, "string") != 0) {
                        bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "[E1001] 禁止的类型转换: *%s 不能转换为 string（结构化指针不是字符串）", src_t);
                    }
                }
                /* string -> *ViewType: 禁止（string 不是结构化布局） */
                if (strcmp(src_t, "string") == 0 && tgt_t != NULL && tgt_t[0] != '\0' &&
                    strcmp(tgt_t, "char*") != 0 && strstr(tgt_t, "*") != NULL) {
                    bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "[E1001] 禁止的类型转换: string 不能转换为指针类型（string 不是结构化布局）");
                }
                /* 指针 -> 浮点: 禁止 */
                if ((strcmp(src_t, "Ptr") == 0 || strcmp(src_t, "string") == 0) &&
                    (strcmp(tgt_t, "float") == 0 || strcmp(tgt_t, "double") == 0)) {
                    bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "[E1001] 禁止的类型转换: %s 不能转换为浮点类型", src_t);
                }
            }
        } break;
        case AST_DEREF_EXPR: if (n->child_count > 0) { check_expr(n->children[0]);
            const char *pt = n->children[0]->type_annotation;
            if (pt && strlen(pt) > 1 && pt[strlen(pt)-1] == '*') {
                static char deref_buf[256];
                size_t len = strlen(pt) - 1;
                memcpy(deref_buf, pt, len);
                deref_buf[len] = '\0';
                n->type_annotation = sem_strdup(deref_buf); if (!n->type_annotation) return;
            } else {
                n->type_annotation = pt ? strdup(pt) : strdup("unknown"); if (!n->type_annotation) return;
            }
        } break;
        case AST_SIZEOF_EXPR: {
            if (n->child_count >= 1) {
                ASTNode *type_node = n->children[0];
                const char *tn = (type_node->type == AST_TYPE_NAME) ? type_node->token.lexeme :
                                 (type_node->type == AST_IDENT_EXPR) ? type_node->token.lexeme : NULL;
                if (tn && strcmp(tn, "unknown") != 0) {
                    /* ★不认 is_view_type 的「大写未知名猜是视图」启发式：
                       那会把 sizeof(Nope) 豁免成静默（view_type_size 对未知
                       返回 -1 本身就是判据）。 */
                    if (view_type_size(tn) < 0) {
                        bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "[E1031] sizeof 需要已知类型名, 得到 '%s'", tn);
                    }
                }
            }
            break;
        }
        case AST_OFFSET_OF_EXPR: {
            if (n->child_count >= 2) {
                ASTNode *type_node = n->children[0];
                /* 守卫放宽到标识符形：parse_type_expr 对任何标识符都回
                   TYPE_NAME，但下游判据必须走**权威注册表** —— is_view_type
                   的「大写未知名猜是视图」启发式会把未知与基本类型
                   （offset_of(I32.f) 同样无意义）双双豁免成静默发 0
                   （bug.md §286 活缺口）。与 BS 侧 vt_find 同构。 */
                if (type_node->type == AST_TYPE_NAME || type_node->type == AST_IDENT_EXPR) {
                    const char *tn = type_node->token.lexeme;
                    ViewType *vt = view_table_find(&sem_ctx->view_table, tn);
                    if (!vt) {
                        bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "[E1031] offset_of 需要已注册的视图名, 得到 '%s'", tn);
                    } else if (n->children[1]->type == AST_IDENT_EXPR) {
                        const char *fn = n->children[1]->token.lexeme;
                        if (!view_find_field(vt, fn)) {
                            bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "[E1032] view '%s' 没有字段 '%s'", tn, fn);
                        }
                    }
                }
            }
            break;
        }
        default: break;
    }
    const char *et = expr_type(n);
    if (strcmp(et, "unknown") != 0) { n->type_annotation = sem_strdup(et); if (!n->type_annotation) return; }
}

/* 整数字面量按目标类型做值域检查（lang_spec §5.3；AUDIT-2026-11-21 P1-1）：
 * U64 的 18446744073709551615 合法，赋给 I64 必须诊断。只看字面量（含一元
 * 负号），不做变量传播 —— 与 BS 侧 sm_lit_bad 同口径（逐类型同判据，包括
 * U64 只看 neg 这一条）。**用 lexeme 而非 token.value.int_val**：后者是
 * `(long long)strtoull`，> 2^63-1 会被截成负数/饱和，值域检查就看不见真值。 */
static int literal_out_of_range(ASTNode *e, const char *type) {
    if (!e || !type) return 0;
    ASTNode *lit = e;
    int neg = 0;
    if (e->type == AST_UNARY_EXPR && e->token.type == TOK_MINUS && e->child_count >= 1) {
        lit = e->children[0]; neg = 1;
    }
    if (lit->type != AST_LITERAL_EXPR || lit->token.type != TOK_INTEGER || !lit->token.lexeme)
        return 0;
    /* 浮点写法（含小数点/指数）不属整数字面量 */
    if (strchr(lit->token.lexeme, '.') || strchr(lit->token.lexeme, 'e') || strchr(lit->token.lexeme, 'E'))
        return 0;
    /* ★errno 必须先清：strtoull 只在**本次**溢出时置 ERANGE，残留的旧值会
       让一个正常字面量被误判成溢出。 */
    errno = 0;
    unsigned long long v = strtoull(lit->token.lexeme, NULL, 0);
    /* ★字面量本身 ≥ 2^64：放不进**任何**整数类型（含 U64），一律报 ——
       与 BS 侧 sm_num_at 的 SM_NUM_OVF 同判据。否则 U64 目标会静默收下
       饱和值 0xffff…ff（静默错误值）。 */
    if (errno == ERANGE) return 1;
    int bits = 0, uns = 0;
    if (!strcmp(type, "I8")) bits = 8;
    else if (!strcmp(type, "U8")) { bits = 8; uns = 1; }
    else if (!strcmp(type, "I16")) bits = 16;
    else if (!strcmp(type, "U16")) { bits = 16; uns = 1; }
    else if (!strcmp(type, "I32")) bits = 32;
    else if (!strcmp(type, "U32")) { bits = 32; uns = 1; }
    else if (!strcmp(type, "I64")) bits = 64;
    else if (!strcmp(type, "U64")) { bits = 64; uns = 1; }
    if (!bits) return 0;
    if (uns) {
        /* ★U64 只判 neg（BS sm_lit_bad 的 `return neg`）：-0 也报，与 BS 逐字同判 */
        if (bits == 64) return neg;
        if (neg) return v != 0;
        return v > ((1ULL << bits) - 1);
    }
    unsigned long long maxv = (bits == 64) ? 0x7FFFFFFFFFFFFFFFULL : ((1ULL << (bits - 1)) - 1);
    if (neg) return v > maxv + 1;
    return v > maxv;
}

static void check_stmt(ASTNode *n) {
    if (!n) return;
    switch (n->type) {
        case AST_LET_STMT:
            if (n->child_count > 0) {
                const char *vn = NULL;
                for (int i = 0; i < n->child_count; i++)
                    if (n->children[i]->type == AST_IDENT_EXPR) { vn = n->children[i]->token.lexeme; break; }
                if (!vn) break;
                const char *explicit_type = NULL;
                ASTNode *table_type = NULL;
                for (int i = 0; i < n->child_count; i++) {
                    ASTNode *c = n->children[i];
                    if (c->type == AST_TABLE_TYPE) {
                        table_type = c; explicit_type = "Ptr"; break;
                    }
                    if (c->type == AST_TYPE_NAME) {
                        explicit_type = c->token.lexeme; break;
                    }
                    if (c->type == AST_TYPE_PTR || c->type == AST_BORROW_TYPE) {
                        explicit_type = ast_type_to_c(c); break;
                    }
                    if (c->type == AST_TYPE_FN) {
                        /* v0.3.0: fn(...) 类型仅用于 view 字段 */
                        bscc_sem_error(sem_ctx, n->line, n->col, n->source_file,
                            "函数指针类型仅用于 view 字段 (v0.3.0 限制); 局部变量请经字段 p.stage(...) 直接调用或使用 Ptr32 兼容形态");
                        explicit_type = "Ptr"; break;
                    }
                }
                ASTNode *ie = NULL;
                for (int i = 0; i < n->child_count; i++) {
                    ASTNode *c = n->children[i];
                    if ((c->type == AST_IDENT_EXPR && strcmp(c->token.lexeme, vn) == 0) ||
                        c->type == AST_TYPE_NAME || c->type == AST_TYPE_PTR || c->type == AST_BORROW_TYPE || c->type == AST_TABLE_TYPE || c->type == AST_MUT)
                        continue;
                    ie = c; break;
                }
                if (ie) {
                    check_expr(ie);
                    /* ★值域检查（AUDIT P1-1；lang_spec §5.3）：紧跟 check_expr，
                       与 BS sm_check_stmt 的 sm_lit_bad 调用同位置（诊断顺序两侧一致） */
                    if (explicit_type && literal_out_of_range(ie, explicit_type)) {
                        bscc_sem_error(sem_ctx, n->line, n->col, n->source_file,
                            "[E1035] 整数字面量超出目标类型 '%s' 的值域. 改法: 换用值域更大的类型或显式 as 转换", explicit_type);
                    }
                    /* v0.1.0 静态表: 行数/元素类型一致性校验 + is_table 登记（countof 实参资格） */
                    if (table_type) {
                        const char *elem_t = (table_type->child_count >= 1) ? table_type->children[0]->token.lexeme : NULL;
                        int declared = (int)table_type->token.value.int_val;
                        if (ie->type != AST_TABLE_LITERAL) {
                            bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "[E1023] 表类型 [T; N] 的初始化式必须是 [ ... ] 表字面量. 改法: let %s: [%s; _] = [ %s {…}, … ]", vn, elem_t ? elem_t : "视图名", elem_t ? elem_t : "视图名");
                        } else {
                            if (declared >= 0 && declared != ie->child_count) {
                                bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "[E1023] 表 '%s' 声明行数 %d 与字面量行数 %d 不符. 改法: 改为 %d, 或写 _ 由字面量推导", vn, declared, ie->child_count, ie->child_count);
                            }
                            for (int i = 0; i < ie->child_count; i++) {
                                ASTNode *el = ie->children[i];
                                const char *el_t = (el->type == AST_VIEW_CONSTRUCT && el->child_count >= 1 && el->children[0]->type == AST_TYPE_NAME)
                                                       ? el->children[0]->token.lexeme : NULL;
                                if (!el_t || (elem_t && strcmp(el_t, elem_t) != 0)) {
                                    bscc_sem_error(sem_ctx, el->line, el->col, el->source_file, "[E1022] 表 '%s' 第 %d 行元素类型 '%s' 与表元素类型 '%s' 不符. 改法: 每行都写成 %s { 全字段 }", vn, i + 1, el_t ? el_t : "非视图构造", elem_t ? elem_t : "?", elem_t ? elem_t : "视图名");
                                }
                            }
                        }
                    }
                    /* 检测 string 移动语义: let b: string = a 会使 a 失效 */
                    if (ie->type == AST_IDENT_EXPR && explicit_type && strcmp(explicit_type, "string") == 0) {
                        const char *src_name = ie->token.lexeme;
                        Symbol *src_sym = find_sym(sem_scope, src_name);
                        if (src_sym && src_sym->type == SYM_VARIABLE && src_sym->data_type &&
                            strcmp(src_sym->data_type, "string") == 0)
                            sem_mark_moved(src_name);
                    }
                    const char *var_type = explicit_type ? explicit_type : expr_type(ie);
                    if (!explicit_type) {
                        /* 类型标注强制: 所有变量绑定必须显式标注类型 */
                        bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "类型标注强制: let 语句必须显式标注类型. 正确写法: let %s: 类型 = 表达式, 例如: let %s: I32 = 42", vn, vn);
                    }
                    if (explicit_type) {
                        const char *init_type = expr_type(ie);
                        bool type_mismatch = strcmp(init_type, "unknown") != 0 &&
                            strcmp(bs_type_to_c(init_type), bs_type_to_c(explicit_type)) != 0;
                        /* null 可赋值给指针类型 */
                        if (type_mismatch && strcmp(init_type, "Ptr") == 0 && strstr(bs_type_to_c(explicit_type), "char*") != NULL)
                            type_mismatch = false;
                        /* 函数指针值可赋给裸指针目标 (兼容) */
                        if (type_mismatch && is_fnptr_type(init_type) &&
                            strcmp(bs_type_to_c(explicit_type), "char*") == 0)
                            type_mismatch = false;
                        /* Ptr 可赋值给任何 view 类型（解引用初始化） */
                        if (type_mismatch && explicit_type && is_view_type(explicit_type) &&
                            (strcmp(init_type, "Ptr") == 0 || strcmp(init_type, "string") == 0 || strcmp(init_type, "char*") == 0))
                            type_mismatch = false;
                        /* 整数字面量可赋值给任意整数类型 */
                        if (type_mismatch && ie->type == AST_LITERAL_EXPR && ie->token.type == TOK_INTEGER) {
                            const char *et = explicit_type;
                            if (strcmp(et,"I8")==0||strcmp(et,"I16")==0||strcmp(et,"I32")==0||strcmp(et,"I64")==0||
                                strcmp(et,"U8")==0||strcmp(et,"U16")==0||strcmp(et,"U32")==0||strcmp(et,"U64")==0)
                                type_mismatch = false;
                        }
                        if (type_mismatch)
                            bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "[E1008] 类型不匹配: 变量 '%s' 声明为 %s, 但初始化表达式类型为 %s. 请使用 'as' 显式转换, 例如: 表达式 as %s", vn, explicit_type, init_type, explicit_type);
                    }
                    n->type_annotation = sem_strdup(var_type); if (!n->type_annotation) return;
                    add_sym(sem_scope, vn, SYM_VARIABLE, var_type, n->line, n->col);
                    /* 统一可变性: let 默认可变 (const 才不可变) */
                    { Symbol *vs = find_sym(sem_scope, vn); if (vs) vs->is_mut = 1; }
                    if (table_type && ie->type == AST_TABLE_LITERAL) {
                        Symbol *ts = find_sym(sem_scope, vn);
                        if (ts) { ts->is_table = 1; ts->table_count = ie->child_count; }
                    }
                } else {
                    if (!explicit_type) {
                        bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "类型标注强制: let 语句必须显式标注类型. 正确写法: let %s: 类型, 例如: let %s: I32", vn, vn);
                    }
                    n->type_annotation = sem_strdup(explicit_type ? explicit_type : "unknown"); if (!n->type_annotation) return;
                    add_sym(sem_scope, vn, SYM_VARIABLE, explicit_type ? explicit_type : "unknown", n->line, n->col);
                    { Symbol *vs = find_sym(sem_scope, vn); if (vs) vs->is_mut = 1; }
                }
            } break;
        case AST_CONST_DECL: if (n->child_count >= 2) {
            /* 子节点: [IDENT, TYPE?(可选), VALUE] — 根据第二个子节点类型判断 */
            const char *ctype = NULL;
            if (n->child_count >= 3 && n->children[1]->type == AST_TYPE_NAME) {
                /* 有显式类型标注 */
                ctype = n->children[1]->token.lexeme;
            } else {
                /* 无类型标注，从字面量推断类型 */
                ASTNode *val = n->children[n->child_count - 1];
                ctype = infer_const_type(val);
            }
            add_sym(sem_scope, n->children[0]->token.lexeme, SYM_CONSTANT, ctype, n->line, n->col);
        } break;
        case AST_ASSIGN_STMT:
            if (n->child_count >= 2) {
                /* 左值检查走 E1010 分型（字面量 / 调用结果 / 表达式各一档，见下方
                 * LITERAL / CALL 两档与 check_expr 里的运算/转换档）——与 BS 侧
                 * sm_check_stmt 同码同措辞（T-TOOL-CHECK：--check 必须挡住
                 * 「代码生成才炸」的左值形状）。★合并注记：本地 v0.1.0 曾以
                 * [E1033] 泛化一档实现同一检查，远程以 [E1010] 分型实现并已进
                 * semacore 与负例金标——两侧并存会对同一赋值语句报两条且互不同步，
                 * 故撤 E1033 档、统一走 E1010 分型。 */
                if (n->children[0]->type == AST_IDENT_EXPR && sem_borrow_count_for(n->children[0]->token.lexeme) > 0)
                    bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "不能赋值给 '%s': 已有活跃借用存在", n->children[0]->token.lexeme);
                /* 统一可变性检查: const 绑定 / const 参数 / const 字段 均不可写 */
                if (n->children[0]->type == AST_IDENT_EXPR) {
                    Symbol *ts = find_sym(sem_scope, n->children[0]->token.lexeme);
                    if (ts && ts->type == SYM_CONSTANT)
                        bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "[E1010] 不能赋值给常量 '%s' (const 不可变)", n->children[0]->token.lexeme);
                } else if (n->children[0]->type == AST_FIELD_ACCESS && n->children[0]->child_count >= 2) {
                    ASTNode *base = n->children[0]->children[0];
                    const char *fname = n->children[0]->children[1]->token.lexeme;
                    if (base->type == AST_IDENT_EXPR) {
                        Symbol *bs = find_sym(sem_scope, base->token.lexeme);
                        if (bs && bs->type == SYM_CONSTANT) {
                            bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "[E1010] 不能修改常量 '%s' 的字段 '%s' (const 不可变)", base->token.lexeme, fname);
                        } else if (bs && bs->type == SYM_VARIABLE && !bs->is_mut) {
                            bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "[E1010] 不能修改 '%s' 的字段 '%s': 参数声明为 const (不可变)", base->token.lexeme, fname);
                        } else if (bs && bs->data_type) {
                            ViewType *vt = view_table_find(&sem_ctx->view_table, bs->data_type);
                            if (vt) {
                                for (int fi = 0; fi < vt->field_count; fi++) {
                                    if (strcmp(vt->fields[fi].name, fname) == 0) {
                                        if (vt->fields[fi].is_const)
                                            bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "[E1010] 不能修改 view '%s' 的只读字段 '%s' (const 字段)", bs->data_type, fname);
                                        break;
                                    }
                                }
                            }
                        }
                    }
                }
                if (n->children[0]->type == AST_LITERAL_EXPR)
                    bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "[E1010] 不能给字面量赋值: 赋值目标须是变量 / 字段 / 下标 / 解引用");
                if (n->children[0]->type == AST_CALL_EXPR)
                    bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "[E1010] 不能给函数调用结果赋值: 赋值目标须是变量 / 字段 / 下标 / 解引用");
                /* 表达式档（合并补齐）：二元/一元运算、类型转换、取址等节点形作左端
                 * 与 lit/call 同码同段位 —— 本地 v0.1.0 的 [E1033] 泛化档覆盖过它，
                 * 撤泛化保分型时把它落回 E1010 分型（两侧同形，判据
                 * tests/errors/assign_lvalue_expr.bs）。 */
                if (n->children[0]->type != AST_IDENT_EXPR
                    && n->children[0]->type != AST_FIELD_ACCESS
                    && n->children[0]->type != AST_DEREF_EXPR)
                    bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "[E1010] 不能给表达式赋值: 赋值目标须是变量 / 字段 / 下标 / 解引用");
                check_expr(n->children[0]); check_expr(n->children[1]);
                /* 检测 string 移动语义: b = a 会使 a 失效 */
                if (n->children[1]->type == AST_IDENT_EXPR) {
                    const char *src_name = n->children[1]->token.lexeme;
                    Symbol *src_sym = find_sym(sem_scope, src_name);
                    if (src_sym && src_sym->type == SYM_VARIABLE && src_sym->data_type &&
                        strcmp(src_sym->data_type, "string") == 0 &&
                        !sem_is_moved(src_name))
                        sem_mark_moved(src_name);
                }
                const char *lt = expr_type(n->children[0]); const char *rt = expr_type(n->children[1]);
                const char *clt = bs_type_to_c(lt); const char *crt = bs_type_to_c(rt);
                if (strcmp(lt, "unknown") != 0 && strcmp(rt, "unknown") != 0 && strcmp(clt, crt) != 0) {
                    if (is_fnptr_type(lt)) {
                        /* 类型化函数指针字段赋值 (v0.3.0): p.f = 函数名 / 0 / 同签名 fn 值 */
                        ASTNode *rhs = n->children[1];
                        if (rhs->type == AST_LITERAL_EXPR && rhs->token.type == TOK_INTEGER) {
                            /* p.f = 0 → 空实现 */
                        } else if (is_fnptr_type(rt) && strcmp(rt, lt) == 0) {
                            /* p.f = 同签名 fn 值 */
                        } else if (rhs->type == AST_IDENT_EXPR) {
                            Symbol *fs = find_sym(sem_scope, rhs->token.lexeme);
                            if (fs && fs->type == SYM_FUNCTION) {
                                const char *fsig = fnptr_sig_of_function(fs);
                                if (fsig && strcmp(fsig, lt) == 0) {
                                    /* 签名一致 */
                                } else {
                                    bscc_sem_error(sem_ctx, n->line, n->col, n->source_file,
                                        "[E1021] 函数指针字段签名不匹配: 字段 %s, 函数 %s. 参数个数/类型/返回类型必须逐一相等",
                                        lt, fsig ? fsig : "?");
                                }
                            } else {
                                bscc_sem_error(sem_ctx, n->line, n->col, n->source_file,
                                    "函数指针字段只能绑定具名函数、同签名 fn 值或 0; 禁止 '%s as Ptr' 取址存入", rhs->token.lexeme);
                            }
                        } else {
                            bscc_sem_error(sem_ctx, n->line, n->col, n->source_file,
                                "函数指针字段 %s 只能绑定具名函数、同签名 fn 值或 0; 禁止 as Ptr 取址存入", lt);
                        }
                    } else if (is_fnptr_type(rt)) {
                        /* 函数指针值赋给裸指针目标 (兼容: Ptr/Ptr32 显式取用) */
                        if (strcmp(lt, "Ptr") == 0 || strcmp(lt, "Ptr32") == 0) {
                            /* ok */
                        } else {
                            bscc_sem_error(sem_ctx, n->line, n->col, n->source_file,
                                "[E1007] 类型不匹配: 函数指针类型 %s 不能赋给 %s", rt, lt);
                        }
                    } else {
                        bool null_to_ptr = (strcmp(rt, "Ptr") == 0 && strstr(clt, "char*") != NULL);
                        if (!null_to_ptr)
                            bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "[E1007] 类型不匹配: 赋值目标类型为 %s, 右侧表达式类型为 %s. 请使用 'as' 显式转换", lt, rt);
                    }
                }
            } break;
        case AST_FN_DECL:
            sem_borrow_clear(); sem_moved_clear();
            if (n->child_count >= 2) { ASTNode *nn = n->children[0]; if (nn->type == AST_IDENT_EXPR) { const char *fn = nn->token.lexeme; const char *rt = "void"; int bi = 1;
            sem_fn_enter(fn);
            for (int i = 1; i < n->child_count; i++) { if (n->children[i]->type == AST_TYPE_NAME) { rt = n->children[i]->token.lexeme; bi = i + 1; } else if (n->children[i]->type == AST_PARAM) bi = i + 1; }
            int pc = 0; int has_variadic = 0; for (int i = 1; i < n->child_count; i++) if (n->children[i]->type == AST_PARAM) {
                pc++;
                for (int j = 0; j < n->children[i]->child_count; j++) if (n->children[i]->children[j]->type == AST_VARIADIC) { has_variadic = 1; break; }
            }
            char **pt = NULL; if (pc > 0) { pt = malloc(pc * sizeof(char*)); if (!pt) return; int idx = 0;
                for (int i = 1; i < n->child_count; i++) if (n->children[i]->type == AST_PARAM) { const char *p = "unknown";
                    for (int j = 0; j < n->children[i]->child_count; j++) if (n->children[i]->children[j]->type == AST_TYPE_NAME) { p = n->children[i]->children[j]->token.lexeme; break; }
                    pt[idx] = strdup(p); if (!pt[idx]) return; idx++; } }
                /* ★extern 声明（**没有函数体**）可以重复出现在同一个 import 闭包里：
                 *   `runtime.bs:235` 与 `hub_header.bs:48` 都声明 `hub_time_now()`，
                 *   实现在 `bootcompiler/bscc_runtime.h`。声明撞声明不是重定义。
                 *   已经登记过同名函数就跳过 —— 不覆盖签名、也不报 E0003。
                 *   边界：extern 声明 + 同签名真定义共存时，这里也会放行（真定义
                 *   在前时它自己会被 add_sym 按位置判重）；两侧实现一致，见
                 *   `semacore.bs` 的 sm_add_sym 调用点。 */
                int has_body = 0;
                for (int i = 1; i < n->child_count; i++)
                    if (n->children[i]->type == AST_BLOCK) { has_body = 1; break; }
                if (has_body || !find_sym(sem_scope, fn))
                    add_sym(sem_scope, fn, SYM_FUNCTION, rt, n->line, n->col);
                Symbol *fs = find_sym(sem_scope, fn);
                if (fs) { fs->param_count = pc; if (fs->param_types && fs->param_types != pt) { for (int pi2 = 0; pi2 < fs->param_count; pi2++) free(fs->param_types[pi2]); free(fs->param_types); } /* D-04 */
                            fs->param_types = pt; if (fs->return_type) free(fs->return_type); fs->return_type = strdup(rt); if (!fs->return_type) return; fs->is_variadic = has_variadic; }
                SymbolTable *fs_scope = create_scope(sem_scope);
                for (int i = 1; i < n->child_count; i++) if (n->children[i]->type == AST_PARAM && n->children[i]->child_count >= 1) {
                    ASTNode *pn = NULL; const char *p = "unknown";
                    bool param_const = false;
                    for (int j = 0; j < n->children[i]->child_count; j++) {
                        if (n->children[i]->children[j]->type == AST_IDENT_EXPR) { pn = n->children[i]->children[j]; }
                        else if (n->children[i]->children[j]->type == AST_TYPE_NAME) { p = n->children[i]->children[j]->token.lexeme; }
                        else if (n->children[i]->children[j]->type == AST_CONST_MARK) { param_const = true; }
                    }
                    if (!pn) continue;
                    add_sym(fs_scope, pn->token.lexeme, SYM_VARIABLE, p, pn->line, pn->col);
                    Symbol *ps2 = find_sym(fs_scope, pn->token.lexeme);
                    if (ps2) ps2->is_mut = param_const ? 0 : 1; }
                /* [E1027] 收集本函数的 view 型形参名，供 `p as Ptr` 检查用 */
                sem_view_params_clear(); sem_const_params_clear();
                {   int cap = 0;
                    for (int i = 1; i < n->child_count; i++) {
                        if (n->children[i]->type != AST_PARAM) continue;
                        const char *pt2 = NULL; const char *pname2 = NULL;
                        for (int j = 0; j < n->children[i]->child_count; j++) {
                            ASTNode *cc = n->children[i]->children[j];
                            if (cc->type == AST_IDENT_EXPR) pname2 = cc->token.lexeme;
                            else if (cc->type == AST_TYPE_NAME) pt2 = cc->token.lexeme;
                        }
                        if (!pname2) continue;
                        /* [E1028] const 形参（不论是否 view）都要登记 */
                        {   int is_const2 = 0;
                            for (int j = 0; j < n->children[i]->child_count; j++)
                                if (n->children[i]->children[j]->type == AST_CONST_MARK) { is_const2 = 1; break; }
                            if (is_const2) {
                                sem_const_params = (const char **)realloc((void *)sem_const_params,
                                    (sem_const_params_n + 1) * sizeof(char *));
                                if (sem_const_params)
                                    sem_const_params[sem_const_params_n++] = strdup(pname2);
                            }   }
                        if (!pt2 || !is_view_operand(pt2)) continue;
                        if (sem_view_params_n >= cap) {
                            cap = cap ? cap * 2 : 8;
                            sem_view_params = (const char **)realloc((void *)sem_view_params, cap * sizeof(char *));
                            if (!sem_view_params) { cap = 0; sem_view_params_n = 0; break; }
                        }
                        sem_view_params[sem_view_params_n++] = strdup(pname2);
                    }   }
                SymbolTable *ps = sem_scope; sem_scope = fs_scope; int pi = sem_in_function; sem_in_function = 1; const char *pr = sem_return_type; sem_return_type = rt; int prh = sem_has_return; sem_has_return = 0;
                if (bi < n->child_count) check_stmt(n->children[bi]);
                /* E0017 (与 BS 自举编译器 frontend.bs 对齐): 非 Void 函数缺少 return。
                   仅当函数确有函数体(非 extern/前向声明)时才判定, 避免 extern 空体误报 */
                if (bi < n->child_count && rt && strcmp(rt, "Void") != 0 && strcmp(rt, "void") != 0 && sem_has_return == 0)
                    bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "[E0017] 非 Void 函数缺少 return 语句. 改法: 在函数末尾添加 return 表达式, 例如: return 0");
                sem_has_return = prh;
                sem_scope = ps; sem_in_function = pi; sem_return_type = pr; free_scope_local(fs_scope);
                sem_view_params_clear(); sem_const_params_clear();
            sem_fn_leave();
            } } break;
        case AST_LOOP_STMT: {
            sem_loop_depth++; sem_borrow_clear(); sem_moved_clear();
            SymbolTable *ls = create_scope(sem_scope);
            SymbolTable *save = sem_scope; sem_scope = ls;
            if (n->child_count > 0) check_stmt(n->children[0]);
            sem_scope = save; free_scope_local(ls);
            sem_loop_depth--;
        } break;
        case AST_BREAK_STMT: if (sem_loop_depth <= 0) bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "[E0008] break语句必须在循环内部使用 改法: 将 break 移到 loop 块内部, 或改用 return 退出函数"); break;
        case AST_CONTINUE_STMT: if (sem_loop_depth <= 0) bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "[E0009] continue语句必须在循环内部使用 改法: 将 continue 移到 loop 块内部, 或改用 break 跳出当前迭代"); break;
        case AST_RETURN_STMT:
            sem_has_return = 1;
            if (!sem_in_function) bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "[E0010] return语句必须在函数内部使用 改法: 将 return 移到 fn 定义块内部, 或改用 break 退出循环");
            else if (n->child_count > 0) {
                check_expr(n->children[0]);
                const char *et = expr_type(n->children[0]);
                /* [E1016] 视图栈地址逃逸: return <view> as Ptr 返回栈帧局部/参数副本地址，悬垂（规范 §3.5 rule 13, bug 3.3/11.5 根因） */
                ASTNode *re = n->children[0];
                if (re->type == AST_TYPE_CAST && re->child_count >= 2) {
                    ASTNode *tt = re->children[1];
                    if (tt->type == AST_TYPE_NAME && strcmp(tt->token.lexeme, "Ptr") == 0) {
                        ASTNode *sv = re->children[0];
                        const char *st = expr_type(sv);
                        if (is_view_operand(st) && (sv->type == AST_IDENT_EXPR || sv->type == AST_BORROW_EXPR)) {
                            bscc_sem_error(sem_ctx, n->line, n->col, n->source_file,
                                "[E1016] 悬垂返回: 'return %s as Ptr' 返回栈上视图 '%s' 的地址，调用方读取即悬垂. 改法: 返回堆拷贝 hub_*_clone(%s)",
                                sv->type == AST_IDENT_EXPR ? sv->token.lexeme : "?", st,
                                sv->type == AST_IDENT_EXPR ? sv->token.lexeme : "v");
                        }
                    }
                }
                if (sem_return_type && strcmp(sem_return_type, "Void") != 0 && strcmp(et, "unknown") != 0) {
                    const char *expected_c = bs_type_to_c(sem_return_type);
                    const char *actual_c = bs_type_to_c(et);
                    if (strcmp(expected_c, actual_c) != 0) {
                        bool null_to_ptr = (strcmp(et, "Ptr") == 0 && strstr(expected_c, "char*") != NULL);
                        if (!null_to_ptr)
                            bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "[E1009] 返回类型不匹配: 函数声明返回 %s, 但 return 表达式类型为 %s. 请使用 'as' 显式转换或修正返回表达式", sem_return_type, et);
                    }
                }
            } else {
                if (sem_return_type && strcmp(sem_return_type, "Void") != 0 && strcmp(sem_return_type, "void") != 0)
                    bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "函数声明返回类型为 '%s', 但 return 语句没有返回值. 正确写法: return 表达式", sem_return_type);
            }
            break;
        case AST_WHEN_STMT: case AST_TRAP_STMT: {
            for (int i = 0; i < n->child_count; i++) {
                SymbolTable *ws = create_scope(sem_scope);
                SymbolTable *save = sem_scope; sem_scope = ws;
                check_stmt(n->children[i]);
                sem_scope = save; free_scope_local(ws);
            }
        } break;
        case AST_VIEW_DECL:
            if (n->child_count >= 1 && n->children[0]->type == AST_IDENT_EXPR) {
                const char *vn = n->children[0]->token.lexeme;
                add_sym(sem_scope, vn, SYM_TYPE, vn, n->line, n->col);
                ViewType *vt;
                view_table_add(&sem_ctx->view_table, vn, &vt);
                if (!vt->decl) vt->decl = n;
                /* [规范 §7.6] 收集普通字段与 union 组成员 → 区间重叠检查 [E1020] → 注册 */
                typedef struct { const char *nm; const char *ty; int off; int sz; int is_const; int gid; ASTNode *nd; } VEnt;
                VEnt ents[128]; int entc = 0;
                struct { int base; int sz; } grps[16]; int grpc = 0;
                for (int i = 1; i < n->child_count; i++) {
                    ASTNode *ch = n->children[i];
                    if (ch->type == AST_FIELD_DECL) {
                        const char *fname = NULL;
                        const char *ftype = "int";
                        int foffset = 0;
                        int fconst = 0;
                        int fbad = 0;
                        for (int j = 0; j < ch->child_count; j++) {
                            ASTNode *c = ch->children[j];
                            if (c->type == AST_IDENT_EXPR) fname = c->token.lexeme;
                            else if (c->type == AST_TYPE_NAME) ftype = c->token.lexeme;
                            else if (c->type == AST_TYPE_FN) ftype = sem_strdup(type_ast_to_canon(c)); /* 拷贝: canon_buf 共享；临时 ty 登记兜底（vf->type 另 strdup） */ /* fn(Ptr)->I32 (v0.3.0); 必须拷贝: canon_buf 是共享静态缓冲 */
                            else if (c->type == AST_CONST_MARK) fconst = 1;
                            else if (c->type == AST_LITERAL_EXPR && c->token.type == TOK_INTEGER)
                                foffset = (int)c->token.value.int_val;
                            else {
                                /* 组合偏移（§7.32）：sizeof 已词法预展开，组合式到 sema
                                   仍是 BINARY_EXPR —— 早先非字面量一律落 0，而 codegen
                                   折叠成真值，布局与账面（offset_of）分家且零诊断。
                                   这里求值，求不出 E1030 拒绝，绝不按 0 处理。 */
                                int ok = 1;
                                foffset = eval_view_offset(c, &ok);
                                if (!ok) {
                                    bscc_sem_error(sem_ctx, ch->line, ch->col, ch->source_file,
                                        "[E1030] view '%s' 字段 '%s' 的偏移表达式无法编译期求值. 只认: 整数字面量, 整数算术(+ - * / %%), sizeof(T), offset_of(视图.字段)(仅限已注册的视图) —— 不按 0 处理",
                                        n->children[0]->token.lexeme, fname);
                                    /* 坏字段不入账：再按 0 走重叠检查只会多一条
                                       「[0,4) 与 a 重叠」的连带噪声，把主诊断埋掉 */
                                    fbad = 1;
                                }
                            }
                        }
                        if (!fname || fbad) continue;
                        if (strcmp(ftype, "Void") == 0 || strcmp(ftype, "Args") == 0) {
                            bscc_sem_error(sem_ctx, ch->line, ch->col, ch->source_file, "view 字段 '%s' 不能使用类型 '%s' 作为字段类型", fname, ftype);
                            ftype = "int";
                        }
                        int fsz = is_fnptr_type(ftype) ? 8 : view_type_size(ftype);
                        if (fsz <= 0) {
                            bscc_sem_error(sem_ctx, ch->line, ch->col, ch->source_file, "view 字段 '%s' 类型 '%s' 大小未知", fname, ftype);
                            fsz = 4;
                        }
                        if (entc < 128) {
                            VEnt e; e.nm = fname; e.ty = ftype; e.off = foffset; e.sz = fsz;
                            e.is_const = fconst; e.gid = 0; e.nd = ch;
                            ents[entc++] = e;
                        }
                    } else if (ch->type == AST_UNION_BLOCK) {
                        int base = -1;
                        int ubad = 0;
                        if (ch->child_count >= 1 && ch->children[0]->type == AST_LITERAL_EXPR &&
                            ch->children[0]->token.type == TOK_INTEGER)
                            base = (int)ch->children[0]->token.value.int_val;
                        else if (ch->child_count >= 1) {
                            /* 组合基址（§7.32）：与字段偏移同一套求值器（eval_view_offset）。
                               求不出报 E1030，绝不按 0 处理 —— 组基址归 0 会让整组
                               成员与前文字段重叠，E1020 的连带噪声把主诊断埋掉。 */
                            int ok = 1;
                            base = eval_view_offset(ch->children[0], &ok);
                            if (!ok) {
                                bscc_sem_error(sem_ctx, ch->line, ch->col, ch->source_file,
                                    "[E1030] view '%s' union 组的起始偏移无法编译期求值. 只认: 整数字面量, 整数算术(+ - * / %%), sizeof(T), offset_of(视图.字段)(仅限已注册的视图) —— 不按 0 处理",
                                    n->children[0]->token.lexeme);
                                ubad = 1;
                            }
                        }
                        /* 主诊断是 E1030 时不再补报 E0004（「必须声明」会误导：声明了，是求不出） */
                        if (base < 0 && !ubad) {
                            bscc_sem_error(sem_ctx, ch->line, ch->col, ch->source_file, "[E0004] union 组必须声明起始偏移: union @ N:");
                            continue;
                        }
                        if (ubad || grpc >= 16) continue;
                        if (grpc >= 16) continue;
                        grps[grpc].base = base; grps[grpc].sz = 0;
                        int mc = 0;
                        for (int j = 1; j < ch->child_count; j++) {
                            ASTNode *m = ch->children[j];
                            if (m->type != AST_FIELD_DECL) continue;
                            const char *fname = NULL; const char *ftype = "int";
                            for (int k = 0; k < m->child_count; k++) {
                                ASTNode *c = m->children[k];
                                if (c->type == AST_IDENT_EXPR) fname = c->token.lexeme;
                                else if (c->type == AST_TYPE_NAME) ftype = c->token.lexeme;
                                else if (c->type == AST_TYPE_FN) ftype = sem_strdup(type_ast_to_canon(c)); /* 拷贝: canon_buf 共享；临时 ty 登记兜底（vf->type 另 strdup） */ /* 拷贝: canon_buf 共享 */
                            }
                            if (!fname) continue;
                            if (strcmp(ftype, "Void") == 0 || strcmp(ftype, "Args") == 0) {
                                bscc_sem_error(sem_ctx, m->line, m->col, m->source_file, "union 成员 '%s' 不能使用类型 '%s'", fname, ftype);
                                ftype = "int";
                            }
                            int msz = is_fnptr_type(ftype) ? 8 : view_type_size(ftype);
                            if (msz <= 0) {
                                bscc_sem_error(sem_ctx, m->line, m->col, m->source_file, "union 成员 '%s' 类型 '%s' 大小未知", fname, ftype);
                                msz = 4;
                            }
                            if (msz > grps[grpc].sz) grps[grpc].sz = msz;
                            if (entc < 128) {
                                VEnt e; e.nm = fname; e.ty = ftype; e.off = base; e.sz = msz;
                                e.is_const = 0; e.gid = grpc + 1; e.nd = m;
                                ents[entc++] = e;
                                mc++;
                            }
                        }
                        if (mc == 0) grps[grpc].sz = 0; /* 空组宽度 0 */
                        grpc++;
                    }
                }
                /* [E1020] 区间重叠: union 组外的任何两条目(普通字段/其他组)不得相交;
                   同组内成员共享起点是合法语义 */
                for (int a = 0; a < entc; a++) {
                    int abase = ents[a].gid ? grps[ents[a].gid - 1].base : ents[a].off;
                    for (int b = 0; b < a; b++) {
                        if (ents[a].gid && ents[a].gid == ents[b].gid) continue;
                        int bbase = ents[b].gid ? grps[ents[b].gid - 1].base : ents[b].off;
                        int bsz = ents[b].gid ? grps[ents[b].gid - 1].sz : ents[b].sz;
                        int asz = ents[a].gid ? grps[ents[a].gid - 1].sz : ents[a].sz;
                        if (abase < bbase + bsz && bbase < abase + asz) {
                            bscc_sem_error(sem_ctx, ents[a].nd->line, ents[a].nd->col, ents[a].nd->source_file,
                                "[E1020] 字段 '%s' [%d,%d) 与 '%s' [%d,%d) 区间重叠: 重叠布局必须声明为 union @ N 字段组 (规范 §7.6)",
                                ents[a].nm, abase, abase + asz, ents[b].nm, bbase, bbase + bsz);
                            break;
                        }
                    }
                }
                for (int a = 0; a < entc; a++) {
                    if (vt->field_count >= MAX_VIEW_FIELDS) break;
                    ViewField *vf = &vt->fields[vt->field_count++];
                    vf->name = strdup(ents[a].nm); if (!vf->name) return;
                    vf->type = strdup(ents[a].ty); if (!vf->type) return;
                    vf->offset = ents[a].off;
                    vf->is_const = ents[a].is_const;
                    vf->union_id = ents[a].gid;
                    int end = (ents[a].gid ? grps[ents[a].gid - 1].base + grps[ents[a].gid - 1].sz
                                           : ents[a].off + ents[a].sz);
                    if (end > vt->total_size) vt->total_size = end;
                }
            }
            break;
        case AST_BINARY_EXPR: case AST_LITERAL_EXPR:
        case AST_CALL_EXPR: case AST_BORROW_EXPR: case AST_TYPE_CAST:
        case AST_UNARY_EXPR:
        case AST_SIZEOF_EXPR: case AST_OFFSET_OF_EXPR:
            /* check_expr 已递归遍历表达式树全部子节点; 此处不再重走, 否则诊断双报 */
            check_expr(n); break;
        case AST_IDENT_EXPR:
            check_expr(n);
            for (int i = 0; i < n->child_count; i++) check_stmt(n->children[i]);
            break;
        case AST_FIELD_ACCESS:
            check_expr(n); break;
        case AST_DEREF_EXPR:
            check_expr(n); break;
        case AST_VIEW_CONSTRUCT:
            check_expr(n);
            break;

        case AST_FIELD_DECL:
        case AST_PARAM:
            /* 字段/参数声明: 不检查字段名作为变量引用 */
            for (int i = 0; i < n->child_count; i++) {
                if (n->children[i]->type != AST_IDENT_EXPR)
                    check_stmt(n->children[i]);
            }
            break;
         case AST_BLOCK:
             check_unreachable(n);
             for (int i = 0; i < n->child_count; i++) check_stmt(n->children[i]);
             break;
         case AST_STATIC_ASSERT: {
             /* ★必须真求值，不能只查「类型 known」——过去 1==2 折叠后明明是 0，
                --check 仍 rc=0（AUDIT-2026-11-21 P1-1）。与 BS sm_check_stmt 的
                K_STATIC_ASSERT 同构：求不出 → 非常量诊断；求出 0 → 带消息的
                「条件为假」诊断。消息取第二个子节点的**完整串**（str_val 优先，
                lexeme 是 4096 截断副本，与 dump/codegen 同一取法）。 */
             if (n->child_count >= 1) {
                 ASTNode *cond = n->children[0];
                 check_expr(cond);
                 int ok = 1;
                 int cv = eval_view_offset(cond, &ok);
                 if (!ok) {
                     bscc_sem_error(sem_ctx, n->line, n->col, n->source_file,
                         "[E1034] static_assert: condition must be a compile-time constant expression");
                 } else if (cv == 0) {
                     const char *msg = "";
                     if (n->child_count >= 2 && n->children[1]->type == AST_LITERAL_EXPR &&
                         n->children[1]->token.type == TOK_STRING)
                         msg = n->children[1]->token.value.str_val ? n->children[1]->token.value.str_val
                                                                  : n->children[1]->token.lexeme;
                     bscc_sem_error(sem_ctx, n->line, n->col, n->source_file,
                         "[E1034] static_assert 条件为假: '%s'", msg);
                 }
             } else {
                 bscc_sem_error(sem_ctx, n->line, n->col, n->source_file, "static_assert: missing condition");
             }
             break;
         }
         default: for (int i = 0; i < n->child_count; i++) check_stmt(n->children[i]); break;
    }
}


int view_type_size(const char *type) {
    if (!type) return 0;
    if (strcmp(type, "I8") == 0 || strcmp(type, "U8") == 0 || strcmp(type, "Bool") == 0 || strcmp(type, "bool") == 0) return 1;
    if (strcmp(type, "I16") == 0 || strcmp(type, "U16") == 0) return 2;
    if (strcmp(type, "I32") == 0 || strcmp(type, "U32") == 0 || strcmp(type, "F32") == 0 ||
        strcmp(type, "int") == 0 || strcmp(type, "float") == 0) return 4;
    if (strcmp(type, "I64") == 0 || strcmp(type, "U64") == 0 || strcmp(type, "F64") == 0 ||
        strcmp(type, "Ptr") == 0 || strcmp(type, "string") == 0 || strcmp(type, "double") == 0 || strcmp(type, "long long") == 0) return 8;
    if (is_fnptr_type(type)) return 8; /* 类型化函数指针字段: 与指针同宽 */
    ViewType *vt = view_table_find(&sem_ctx->view_table, type);
    if (vt) return vt->total_size;
    return -1;
}

/* 检查 view 类型是否有指定名称的字段（用于避免 #define 命名冲突） */
static int view_has_field(ViewTable *table, const char *type_name, const char *field_name) {
    if (!table || !type_name || !field_name) return 0;
    ViewType *vt = view_table_find(table, type_name);
    if (!vt) return 0;
    for (int i = 0; i < vt->field_count; i++) {
        if (vt->fields[i].name && strcmp(vt->fields[i].name, field_name) == 0) return 1;
    }
    return 0;
}

/* ---- 字段偏移位的编译期求值（规范 §7.32；与 BS 侧 sm_off_eval 同构）----
   sizeof 已在词法期预展开（bscc_sizeof_preprocess），但组合式（如 @ sizeof(Ptr)+4）
   到 sema 仍是 BINARY_EXPR。早先字段偏移只认字面量节点、非字面量一律落 0，而
   codegen 的常量折叠会把组合式折成真值 → 布局与账面（offset_of）分家且零诊断
   （账实分离）。求不出 → *ok=0，调用方 E1030 拒绝，绝不按 0 处理。
   offset_of 只认已注册视图的字段（本视图自身的账在字段收集完才落表，前向引用
   求不出，同样 E1030）。 */
static int eval_view_offset_i(ASTNode *n, int *ok) {
    *ok = 1;
    if (!n) { *ok = 0; return 0; }
    if (n->type == AST_LITERAL_EXPR) {
        if (n->token.type == TOK_INTEGER) return (int)n->token.value.int_val;
        *ok = 0;
        return 0;
    }
    if (n->type == AST_UNARY_EXPR) {
        if (n->child_count >= 1 && n->token.type == TOK_MINUS)
            return -eval_view_offset_i(n->children[0], ok);
        /* ★T_NOT 与 BS sm_off_eval_i 同构（static_assert 的判据要认 !x）：
           子式求不出时子调用已把 *ok 置 0，这里不再回写 —— 与 BS 的全局
           SM_OFF_OK 同一语义（失败不会被外层成功覆盖）。 */
        if (n->child_count >= 1 && n->token.type == TOK_NOT)
            return eval_view_offset_i(n->children[0], ok) == 0 ? 1 : 0;
        *ok = 0;
        return 0;
    }
    if (n->type == AST_BINARY_EXPR && n->child_count >= 2) {
        int ok1 = 1, ok2 = 1;
        int a = eval_view_offset_i(n->children[0], &ok1);
        int b = eval_view_offset_i(n->children[1], &ok2);
        if (!ok1 || !ok2) { *ok = 0; return 0; }
        switch (n->token.type) {
            case TOK_PLUS: return a + b;
            case TOK_MINUS: return a - b;
            case TOK_STAR: return a * b;
            case TOK_SLASH: if (b != 0) return a / b; *ok = 0; return 0;
            case TOK_PERCENT: if (b != 0) return a % b; *ok = 0; return 0;
            /* ★比较/逻辑一并认（AUDIT P1-1）：static_assert(1 == 2, msg) 的
               判据要真求值，不能只看「类型 known」。与 BS sm_off_eval_i 的
               T_EQ..T_OR 逐条同构；字段偏移位若写 `@ 1 < 2` 两侧同样得 1
               （BS 用同一个求值器，这里保持一致）。 */
            case TOK_EQ: return a == b;
            case TOK_NE: return a != b;
            case TOK_LT: return a < b;
            case TOK_GT: return a > b;
            case TOK_LE: return a <= b;
            case TOK_GE: return a >= b;
            case TOK_AND: return (a != 0 && b != 0) ? 1 : 0;
            case TOK_OR: return (a != 0 || b != 0) ? 1 : 0;
            default: *ok = 0; return 0;
        }
    }
    if (n->type == AST_SIZEOF_EXPR && n->child_count >= 1 &&
        n->children[0]->type == AST_TYPE_NAME) {
        int sz = view_type_size(n->children[0]->token.lexeme);
        if (sz > 0) return sz;
        *ok = 0;
        return 0;
    }
    if (n->type == AST_OFFSET_OF_EXPR && n->child_count >= 2 &&
        n->children[0]->type == AST_TYPE_NAME && n->children[1]->type == AST_IDENT_EXPR) {
        ViewType *vt = view_table_find(&sem_ctx->view_table, n->children[0]->token.lexeme);
        if (vt) {
            ViewField *vf = view_find_field(vt, n->children[1]->token.lexeme);
            if (vf) return vf->offset;
        }
    }
    *ok = 0;
    return 0;
}

static int eval_view_offset(ASTNode *n, int *ok) {
    *ok = 1;
    return eval_view_offset_i(n, ok);
}

ViewType* view_table_find(ViewTable *table, const char *name) {
    if (!table || !name) return NULL;
    unsigned h = 0;
    for (const char *p = name; *p; p++) h = h * 31 + (unsigned char)*p;
    h %= VIEW_HASH_SIZE;
    int idx = table->hash[h];
    while (idx > 0) {
        if (strcmp(table->views[idx - 1].name, name) == 0) return &table->views[idx - 1];
        idx = table->hash_next[idx - 1];
    }
    return NULL;
}

/* D-04: view 表退出回收（name/field 串均为 strdup，挂 ctx 内嵌表） */
void view_table_free(ViewTable *table) {
    if (!table) return;
    for (int i = 0; i < table->count; i++) {
        ViewType *vt = &table->views[i];
        free(vt->name);
        for (int j = 0; j < vt->field_count; j++) { free(vt->fields[j].name); free(vt->fields[j].type); }
    }
    table->count = 0;
}

int view_table_add(ViewTable *table, const char *name, ViewType **out) {
    if (!table || !name) return -1;
    ViewType *existing = view_table_find(table, name);
    if (existing) { if (out) *out = existing; return 0; }
    if (table->count >= MAX_VIEWS) return -1;
    ViewType *vt = &table->views[table->count];
    vt->name = strdup(name); if (!vt->name) return -1;
    vt->field_count = 0;
    vt->total_size = 0;
    unsigned h = 0;
    for (const char *p = name; *p; p++) h = h * 31 + (unsigned char)*p;
    h %= VIEW_HASH_SIZE;
    table->hash_next[table->count] = table->hash[h];
    table->hash[h] = table->count + 1;
    table->count++;
    if (out) *out = vt;
    return 0;
}

ViewField* view_find_field(ViewType *view, const char *field_name) {
    if (!view || !field_name) return NULL;
    for (int i = 0; i < view->field_count; i++) {
        if (strcmp(view->fields[i].name, field_name) == 0) return &view->fields[i];
    }
    return NULL;
}

int semantic_check(CompilerContext *ctx, ASTNode *ast) {
    sem_ctx = ctx;
    sem_scope = create_scope(NULL);
    add_sym(sem_scope, "int", SYM_TYPE, "int", 0, 0); add_sym(sem_scope, "float", SYM_TYPE, "float", 0, 0);
    add_sym(sem_scope, "string", SYM_TYPE, "string", 0, 0);
    add_sym(sem_scope, "bool", SYM_TYPE, "bool", 0, 0);
    add_sym(sem_scope, "I8", SYM_TYPE, "I8", 0, 0); add_sym(sem_scope, "I16", SYM_TYPE, "I16", 0, 0);
    add_sym(sem_scope, "I32", SYM_TYPE, "I32", 0, 0); add_sym(sem_scope, "I64", SYM_TYPE, "I64", 0, 0);
    add_sym(sem_scope, "U8", SYM_TYPE, "U8", 0, 0); add_sym(sem_scope, "U16", SYM_TYPE, "U16", 0, 0);
    add_sym(sem_scope, "U32", SYM_TYPE, "U32", 0, 0); add_sym(sem_scope, "U64", SYM_TYPE, "U64", 0, 0);
    add_sym(sem_scope, "F32", SYM_TYPE, "F32", 0, 0); add_sym(sem_scope, "F64", SYM_TYPE, "F64", 0, 0);
    add_sym(sem_scope, "Bool", SYM_TYPE, "Bool", 0, 0); add_sym(sem_scope, "Ptr", SYM_TYPE, "Ptr", 0, 0);
    add_sym(sem_scope, "Void", SYM_TYPE, "Void", 0, 0); add_sym(sem_scope, "Args", SYM_TYPE, "Args", 0, 0);
    /* 运行时函数不再有“内置”特例：compiler/runtime.bs 由 bscc_compile 自动导入并
       并入 AST，其 extern 声明在下面第二遍 check_stmt 中按普通函数注册。 */
    /* 预注册所有函数签名，确保跨文件引用可用 */
    if (ast && ast->type == AST_PROGRAM) {
        for (int i = 0; i < ast->child_count; i++) {
            ASTNode *n = ast->children[i];
            if (n->type == AST_FN_DECL && n->child_count >= 1) {
                ASTNode *nn = n->children[0];
                if (nn->type == AST_IDENT_EXPR) {
                    const char *fn = nn->token.lexeme;
                    const char *rt = "void";
                    for (int j = 1; j < n->child_count; j++) {
                        if (n->children[j]->type == AST_TYPE_NAME) { rt = n->children[j]->token.lexeme; break; }
                    }
                    /* 预注册：提取参数类型，确保跨文件函数签名正确 */
                    if (!find_sym(sem_scope, fn)) {
                        add_sym(sem_scope, fn, SYM_FUNCTION, rt, n->line, n->col);
                        Symbol *fs = find_sym(sem_scope, fn);
                        if (!fs) continue;
                        free(fs->return_type); /* D-04: 重定义覆盖时先放旧串 */
                        fs->return_type = strdup(rt);
                        if (!fs->return_type) return -1;
                        fs->line = n->line; fs->col = n->col;
                        /* 提取参数类型 */
                        int pc = 0;
                        for (int j = 1; j < n->child_count; j++)
                            if (n->children[j]->type == AST_PARAM) pc++;
                        if (pc > 0) {
                            char **pt = malloc(pc * sizeof(char*));
                            if (!pt) return -1;
                            int idx2 = 0;
                            for (int j = 1; j < n->child_count && idx2 < pc; j++) {
                                if (n->children[j]->type == AST_PARAM) {
                                    const char *p2 = "Ptr";
                                    for (int k = 0; k < n->children[j]->child_count; k++) {
                                        if (n->children[j]->children[k]->type == AST_TYPE_NAME) { p2 = n->children[j]->children[k]->token.lexeme; break; }
                                    }
                                    pt[idx2++] = strdup(p2);
                                }
                            }
                            fs->param_count = pc;
                            fs->param_types = pt;
                        }
                    }
                }
            }
        }
    }
    int r = 0;
    if (ast) {
        if (ast->type == AST_PROGRAM) {
            /* 第一遍：按依赖顺序注册所有 view（名称 + 字段 + 大小） */
            int remaining;
            do {
                remaining = 0;
                int registered_this_round = 0;
                for (int i = 0; i < ast->child_count; i++) {
                    ASTNode *c = ast->children[i];
                    if (c->type != AST_VIEW_DECL) continue;
                    const char *vn = (c->child_count >= 1 && c->children[0]->type == AST_IDENT_EXPR)
                        ? c->children[0]->token.lexeme : NULL;
                    if (!vn) continue;
                    ViewType *existing = view_table_find(&sem_ctx->view_table, vn);
                    if (existing && existing->field_count > 0) {
                        /* 重复视图定义: import 合并已按规范路径去重, 故同名第二次出现必为真实冲突 [E0003] */
                        if (existing->decl && existing->decl != c) {
                            bscc_sem_error(sem_ctx, c->line, c->col, c->source_file,
                                "[E0003] 视图 '%s' 重复定义 (首个定义位于 %s:%d). 改法: 检索确认后删除或重命名其一",
                                vn, existing->decl->source_file ? existing->decl->source_file : "?", existing->decl->line);
                        }
                        continue;
                    }
                    /* 检查所有字段类型是否已解析（基本类型或已注册的 view） */
                    int deps_ok = 1;
                    for (int fi = 1; fi < c->child_count && deps_ok; fi++) {
                        if (c->children[fi]->type != AST_FIELD_DECL) continue;
                        for (int fj = 0; fj < c->children[fi]->child_count; fj++) {
                            ASTNode *fc = c->children[fi]->children[fj];
                            if (fc->type == AST_TYPE_NAME) {
                                const char *ft = fc->token.lexeme;
                                if (view_type_size(ft) < 0) { deps_ok = 0; break; }
                            }
                        }
                    }
                    if (deps_ok) {
                        check_stmt(c);
                        registered_this_round++;
                    } else {
                        remaining++;
                    }
                }
                /* 无进展保护: 依赖永远无法满足(如导入失败的未知视图类型)时退出, 防死循环 */
                if (registered_this_round == 0) break;
            } while (remaining > 0);
            /* 第二遍：完整语义检查（跳过已处理的 view 声明） */
            for (int i = 0; i < ast->child_count; i++) {
                if (ast->children[i]->type != AST_VIEW_DECL)
                    check_stmt(ast->children[i]);
            }
        } else {
            check_stmt(ast);
        }
    }
    if (sem_ctx->lsp_mode) {
        sem_ctx->lsp_sym_table = sem_scope;
        sem_ctx->lsp_ast = ast;
    } else {
        free_scope(sem_scope); sem_scope = NULL;
    }
    return r;
}

/* ================================================================
 * 代码生成 (Codegen)
 * ================================================================ */

static char *out_buf = NULL; static size_t out_size = 0; static size_t out_cap = 0; static int out_level = 0;

/* Forward declarations for codegen helpers */
static void out_indent(void);
static int out_format(const char *f, ...);
static int is_string_type(const char *t);
static const char* expr_type(ASTNode *e);
static int is_view_type(const char *t);

/* ================================================================
 * SAL (String Automatic Lifetime) 跟踪系统
 * ================================================================ */
#define SAL_MAX_DEPTH 64
#define SAL_MAX_OWNED 256
static int sal_depth = 0;
static int sal_counts[SAL_MAX_DEPTH];
static const char *sal_owned[SAL_MAX_DEPTH][SAL_MAX_OWNED];

static void sal_init(void) {
    sal_depth = 0;
    memset(sal_counts, 0, sizeof(sal_counts));
    memset(sal_owned, 0, sizeof(sal_owned));
}

static void sal_push(void) {
    if (sal_depth < SAL_MAX_DEPTH - 1) {
        sal_depth++;
        sal_counts[sal_depth] = 0;
    }
}

static void sal_add(const char *name) {
    if (sal_depth <= 0 || sal_depth >= SAL_MAX_DEPTH) return;
    int c = sal_counts[sal_depth];
    if (c >= SAL_MAX_OWNED) return;
    sal_owned[sal_depth][c] = name;
    sal_counts[sal_depth] = c + 1;
}

static void sal_remove(const char *name) {
    if (!name || sal_depth <= 0) return;
    for (int d = 1; d <= sal_depth; d++) {
        int c = sal_counts[d];
        for (int i = 0; i < c; i++) {
            if (sal_owned[d][i] && strcmp(sal_owned[d][i], name) == 0) {
                for (int j = i; j < c - 1; j++) sal_owned[d][j] = sal_owned[d][j + 1];
                sal_counts[d] = c - 1;
                return;
            }
        }
    }
}

static int sal_is_owned(const char *name) {
    if (!name || sal_depth <= 0) return 0;
    for (int d = 1; d <= sal_depth; d++) {
        int c = sal_counts[d];
        for (int i = 0; i < c; i++)
            if (sal_owned[d][i] && strcmp(sal_owned[d][i], name) == 0) return 1;
    }
    return 0;
}

/* 返回借用/静态 string 的函数：调用方不得 free 其返回值 */
static int is_borrowed_ret_fn(const char *fn) {
    if (!fn) return 0;
    if (strcmp(fn, "hub_argv") == 0 || strcmp(fn, "hub_getenv") == 0 || strcmp(fn, "hub_stderr") == 0) return 1;
    return 0;
}

static int sal_is_heap_string(ASTNode *expr) {
    if (!expr || expr->type < 0) return 0;
    if (expr->type == AST_LITERAL_EXPR && expr->token.type == TOK_STRING) return 0;
    if (expr->type == AST_IDENT_EXPR) return 0;
    if (expr->type == AST_CALL_EXPR && expr->child_count >= 1) {
        ASTNode *func = expr->children[0];
        if (func->type == AST_IDENT_EXPR) {
            const char *fn = func->token.lexeme;
            if (strcmp(fn, "concat") == 0 || strcmp(fn, "str_concat") == 0) return 1;
            if (is_borrowed_ret_fn(fn)) return 0;
        }
        if (expr->type_annotation && is_string_type(expr->type_annotation)) return 1;
    }
    if (expr->type == AST_BINARY_EXPR && expr->token.type == TOK_PLUS) {
        if (expr->type_annotation && is_string_type(expr->type_annotation)) return 1;
    }
    return 0;
}

static void sal_pop_gen_free(void) {
    if (sal_depth <= 0) return;
    int c = sal_counts[sal_depth];
    for (int i = 0; i < c; i++) {
        const char *name = sal_owned[sal_depth][i];
        if (name) {
            out_indent();
            out_format("if (%s) { hub_free((Ptr)%s); %s = (string)0; }\n", name, name, name);
        }
    }
    sal_counts[sal_depth] = 0;
}

/* 递归遍历表达式，移除所有 SAL 托管的标识符（防止 return 时被 sal_pop_gen_free 释放导致悬垂指针） */
static void sal_remove_expr_owned(ASTNode *expr) {
    if (!expr || expr->type < 0) return;
    if (expr->type == AST_IDENT_EXPR) {
        if (sal_is_owned(expr->token.lexeme)) sal_remove(expr->token.lexeme);
        return;
    }
    if (expr->type == AST_TYPE_CAST && expr->child_count >= 1) {
        sal_remove_expr_owned(expr->children[0]);
        return;
    }
    if (expr->type == AST_UNARY_EXPR && expr->child_count >= 1) {
        sal_remove_expr_owned(expr->children[0]);
        return;
    }
    if (expr->type == AST_BINARY_EXPR) {
        for (int i = 0; i < expr->child_count; i++)
            sal_remove_expr_owned(expr->children[i]);
        return;
    }
    if (expr->type == AST_FIELD_ACCESS || expr->type == AST_DEREF_EXPR ||
        expr->type == AST_BORROW_EXPR) {
        if (expr->child_count >= 1) sal_remove_expr_owned(expr->children[0]);
        return;
    }
}

static void sal_pop(void) {
    sal_pop_gen_free();
    if (sal_depth > 0) sal_depth--;
}

static int is_string_type(const char *t) {
    return t && (strcmp(t, "string") == 0 || strcmp(t, "char*") == 0);
}

/* 缓冲区：暂存需要在语句级别输出的提升声明 — 声明在 out_append 之后 */
static const char *current_fn_ret_bs = NULL; /* 当前函数的 BS 返回类型名，用于 view 返回检测 */
static int current_fn_ret_is_view = 0;       /* 当前函数是否返回 view 类型 */

static int out_init(void) { out_cap = 4096; out_buf = malloc(out_cap); if (!out_buf) return -1; out_buf[0] = '\0'; out_size = 0; return 0; }
static int out_ensure(size_t n) { if (out_size + n >= out_cap) { size_t nc = out_cap * 2; if (nc < out_size + n) nc = out_size + n + 1; char *nb = realloc(out_buf, nc); if (!nb) return -1; out_buf = nb; out_cap = nc; } return 0; }
static int out_append(const char *s) { size_t l = strlen(s); if (out_ensure(l + 1) != 0) return -1; memcpy(out_buf + out_size, s, l); out_size += l; out_buf[out_size] = '\0'; return 0; }
static int out_format(const char *f, ...) { va_list a, b; va_start(a, f); va_copy(b, a); int l = vsnprintf(NULL, 0, f, a); va_end(a); if (l < 0) return -1; if (out_ensure((size_t)l + 1) != 0) return -1; vsnprintf(out_buf + out_size, (size_t)l + 1, f, b); va_end(b); out_size += l; return 0; }
static void out_indent(void) { for (int i = 0; i < out_level; i++) out_append("    "); }

/* pre_buf: 缓冲区用于暂存需要在语句级别输出的提升声明 */
static char *pre_buf = NULL; static size_t pre_size = 0; static size_t pre_cap = 0;
static int pre_append(const char *s) { size_t l = strlen(s); if (pre_size + l + 1 >= pre_cap) { size_t nc = pre_cap * 2; if (nc < pre_size + l + 1) nc = pre_size + l + 2; char *tmp = realloc(pre_buf, nc); if (!tmp) return -1; pre_buf = tmp; pre_cap = nc; } memcpy(pre_buf + pre_size, s, l); pre_size += l; pre_buf[pre_size] = '\0'; return 0; }
static void pre_insert_at(size_t offset) {
    if (pre_size == 0) return;
    size_t tail_len = out_size - offset;
    char *tail = malloc(tail_len + 1);
    if (!tail) return;
    memcpy(tail, out_buf + offset, tail_len);
    tail[tail_len] = '\0';
    out_size = offset;
    out_buf[offset] = '\0';
    out_append(pre_buf);
    out_append(tail);
    free(tail);
    pre_size = 0; pre_buf[0] = '\0';
}

/* ---- const 类型推断 ---- */
static const char* infer_const_type(ASTNode *expr) {
    if (!expr) return "int";
    switch (expr->type) {
        case AST_LITERAL_EXPR:
            if (expr->token.type == TOK_FLOAT) {
                int len = strlen(expr->token.lexeme);
                if (len > 0 && (expr->token.lexeme[len-1] == 'f' || expr->token.lexeme[len-1] == 'F'))
                    return "float";
                return "double";
            }
            if (expr->token.type == TOK_STRING) return "const char*";
            if (expr->token.type == TOK_TRUE || expr->token.type == TOK_FALSE) return "bool";
            if (expr->token.type == TOK_INTEGER) {
                long long val = expr->token.value.int_val;
                if (val >= -128 && val <= 127) return "int";
                if (val >= -32768 && val <= 32767) return "int";
                if (val >= -2147483648LL && val <= 2147483647LL) return "int";
                if (val >= 0 && val <= (long long)4294967295ULL) return "unsigned int";
                return "long long";
            }
            return "int";
        case AST_IDENT_EXPR:
            if (strcmp(expr->token.lexeme, "true") == 0 || strcmp(expr->token.lexeme, "false") == 0)
                return "bool";
            return "int";
        case AST_UNARY_EXPR:
            if (expr->token.type == TOK_MINUS) {
                const char *inner = infer_const_type(expr->children[0]);
                if (strcmp(inner, "unsigned int") == 0) return "long long";
                return inner;
            }
            return "int";
        default:
            return "int";
    }
}

static const char* bs_type_to_c_one(const char *t) {
    if (!t) return "int";
    /* 小写类型别名自动修正 (LLM 常见误写, E0004 已报但仍继续解析) */
    if (strcmp(t, "i8") == 0) t = "I8";
    else if (strcmp(t, "i16") == 0) t = "I16";
    else if (strcmp(t, "i32") == 0) t = "I32";
    else if (strcmp(t, "i64") == 0) t = "I64";
    else if (strcmp(t, "u8") == 0) t = "U8";
    else if (strcmp(t, "u16") == 0) t = "U16";
    else if (strcmp(t, "u32") == 0) t = "U32";
    else if (strcmp(t, "u64") == 0) t = "U64";
    else if (strcmp(t, "f32") == 0) t = "F32";
    else if (strcmp(t, "f64") == 0) t = "F64";
    static const char *bs_names[] = {"Args","Bool","F32","F64","I16","I32","I64","I8","Ptr","U16","U32","U64","U8","Void","bool","bytes","float","int","null","string",NULL};
    static const char *c_names[]  = {"char**","bool","float","double","short","int","long long","signed char","char*","unsigned short","unsigned int","unsigned long long","unsigned char","void","bool","char*","float","int","void*","char*",NULL};
    int lo = 0, hi = 19;
    while (lo <= hi) {
        int mid = (lo + hi) / 2;
        int c = strcmp(t, bs_names[mid]);
        if (c == 0) return c_names[mid];
        if (c < 0) hi = mid - 1;
        else lo = mid + 1;
    }
    return t;
}
/* 规范化签名 fn(P1,P2)->R → C 函数指针类型 "RET (*)(C1,C2)"。
 * 参数与返回为单个 BS 类型名 (基本类型/view/Ptr/&View/`*View), 嵌套 fn 已被解析器禁止。 */
static const char* bs_fnptr_to_c(const char *bs_fn) {
    static char out[1024];
    if (strncmp(bs_fn, "fn(", 3) != 0) return bs_fn;
    const char *start = bs_fn + 3;
    const char *arrow = strstr(start, ")->");
    if (!arrow) return bs_fn;
    char params[512], ret[256];
    size_t plen = (size_t)(arrow - start);
    if (plen >= sizeof(params)) plen = sizeof(params) - 1;
    memcpy(params, start, plen); params[plen] = '\0';
    size_t rlen = strlen(arrow + 3);
    if (rlen >= sizeof(ret)) rlen = sizeof(ret) - 1;
    memcpy(ret, arrow + 3, rlen); ret[rlen] = '\0';
    const char *cret = bs_type_to_c_one(ret);
    char cargs[768]; cargs[0] = '\0';
    size_t cpos = 0;
    char *save = NULL;
    char *tok = strtok_r(params, ",", &save);
    while (tok) {
        while (*tok == ' ' || *tok == '\t') tok++;
        char *end = tok + strlen(tok);
        while (end > tok && (end[-1] == ' ' || end[-1] == '\t')) { end[-1] = '\0'; end--; }
        char mapped[256] = {0};
        if (*tok == '&' || *tok == '*') {
            const char *inner = bs_type_to_c_one(tok + 1);
            snprintf(mapped, sizeof(mapped), "%s*", inner);
        } else {
            const char *cm = bs_type_to_c_one(tok);
            snprintf(mapped, sizeof(mapped), "%s", cm);
        }
        size_t mlen = strlen(mapped);
        if (cpos + mlen + (cpos ? 2 : 0) + 1 < sizeof(cargs)) {
            if (cpos) { cargs[cpos++] = ','; cargs[cpos++] = ' '; }
            memcpy(cargs + cpos, mapped, mlen);
            cpos += mlen; cargs[cpos] = '\0';
        }
        tok = strtok_r(NULL, ",", &save);
    }
    snprintf(out, sizeof(out), "%s (*)(%s)", cret, cargs);
    return out;
}
static const char* bs_type_to_c(const char *t) {
    if (is_fnptr_type(t)) return bs_fnptr_to_c(t); /* 类型化函数指针 (v0.3.0) */
    return bs_type_to_c_one(t);
}

/* ---- 前向声明 ---- */
static int gen_expr(ASTNode *n);
static int gen_stmt(ASTNode *n);

/* ---- 代码生成辅助函数 ---- */
static int gen_escaped_str(const char *s) {
    out_append("\"");
    for (const char *p = s; *p; p++) {
        switch (*p) {
            case '\\': out_append("\\\\"); break;
            case '"': out_append("\\\""); break;
            case '\n': out_append("\\n"); break;
            case '\t': out_append("\\t"); break;
            case '\r': out_append("\\r"); break;
            default: { char c[2] = { *p, '\0' }; out_append(c); break; }
        }
    }
    out_append("\"");
    return 0;
}
static int gen_literal(ASTNode *n) { switch (n->token.type) { case TOK_INTEGER: { long long iv = n->token.value.int_val; if (iv < 0) { const char *lx = n->token.lexeme; if (lx && lx[0]=='0' && lx[1]=='x') return out_format("%su", lx); return out_format("(long long)0x%llxULL", (unsigned long long)iv); } return out_format("%lld", iv); } case TOK_FLOAT: { const char *lex = n->token.lexeme; int slen = strlen(lex); if (slen > 0 && (lex[slen-1] == 'f' || lex[slen-1] == 'F')) { char buf[MAX_TOKEN_LEN]; memcpy(buf, lex, slen-1); buf[slen-1] = '\0'; return out_format("%s", buf); } /* §336（T-COMP-LIT6DIG）：无 f 后缀的浮点字面量也按 lexeme 原样吐出 —— %f 六位小数会把
           小数位 >6 的常数静默改写（0.70710678… 落成 f32(0.707107)，偏 4 ULP）。原样交
           十进制串给 C 编译器，赋 F32/F64 都由它精确 round，与 f 后缀那支同路径。 */
      return out_format("%s", lex); } case TOK_STRING: return gen_escaped_str(n->token.value.str_val ? n->token.value.str_val : n->token.lexeme); case TOK_BOOL: return out_format("%s", n->token.value.bool_val ? "true" : "false"); case TOK_TRUE: return out_append("true"); case TOK_FALSE: return out_append("false"); case TOK_NULL: return out_append("NULL"); default: return -1; } }
/* C 保留字 → 不冲突的用户符号名: 用户函数若与 C 关键字同名 (如 fn double),
 * 直接发射 C 标识符会产生非法 C (int double(int x); → tcc: too many basic types).
 * 统一加 __bs_ 前缀转移, 声明/定义/调用三处必须一致使用。必须定义于 bscc_alias 之前。 */
static char bscc_mangled_buf[128];
static int is_c_reserved(const char *name) {
    if (!name || !*name) return 0;
    static const char *const reserved[] = {
        "auto","break","case","char","const","continue","default","do","double","else","enum",
        "extern","float","for","goto","if","inline","int","long","register","restrict","return",
        "short","signed","sizeof","static","struct","switch","typedef","union","unsigned","void",
        "volatile","while","_Bool","_Complex","_Imaginary", NULL
    };
    for (int i = 0; reserved[i]; i++)
        if (strcmp(name, reserved[i]) == 0) return 1;
    return 0;
}
static const char *bscc_mangle(const char *name) {
    if (!name) return name;
    if (!is_c_reserved(name)) return name;
    snprintf(bscc_mangled_buf, sizeof(bscc_mangled_buf), "__bs_%s", name);
    return bscc_mangled_buf;
}
static const char *bscc_alias(const char *name) {
    if (!name) return name;
    /* 不再有内置函数别名：运行时函数与 runtime.bs/bscc_runtime.h 一一对应，
       源码直接按真实名（hub_*）调用，编译器不做裸名到 hub_* 的映射。 */
    return bscc_mangle(name);
}
static int gen_ident(ASTNode *n) {
    if (is_c_reserved(n->token.lexeme)) {
        /* 仅当该名字在符号表中登记为函数时转移 (变量声明走 gen_let 原样输出, 不可转移) */
        Symbol *s = find_sym(sem_scope, n->token.lexeme);
        if (s && s->type == SYM_FUNCTION) return out_append(bscc_mangle(n->token.lexeme));
    }
    return out_append(bscc_alias(n->token.lexeme));
}
/* 判断是否为用户定义的结构体类型（非内建类型） */
static int is_view_type(const char *t) {
    if (!t || !t[0] || strcmp(t, "unknown") == 0) return 0;
    /* Quick rejection: builtin types start with specific chars */
    char c = t[0];
    if ((c >= 'A' && c <= 'Z') || c == '_') {
        /* Capitalized: check if it's a known builtin */
        int len = strlen(t);
        if (len <= 7) {
            /* Single-letter: I8, I16, I32, I64, U8, U16, U32, U64, F32, F64, Ptr, etc. */
            if (len == 2 && (c == 'I' || c == 'U')) return 0; /* I8, U8, etc. */
            if (len == 3 && (c == 'I' || c == 'U')) {
                if (t[1] == '1' && t[2] == '6') return 0; /* I16, U16 */
                if (t[1] == '3' && t[2] == '2') return 0; /* I32, U32 */
                if (t[1] == '6' && t[2] == '4') return 0; /* I64, U64 */
            }
            if (len == 3 && c == 'F') {
                if (t[1] == '3' && t[2] == '2') return 0; /* F32 */
                if (t[1] == '6' && t[2] == '4') return 0; /* F64 */
            }
            if (c == 'P' && (strcmp(t, "Ptr") == 0 || strcmp(t, "Ptr32") == 0)) return 0;
            if (c == 'V' && strcmp(t, "Void") == 0) return 0;
            if (c == 'A' && strcmp(t, "Args") == 0) return 0;
            if (c == 'B' && strcmp(t, "Bool") == 0) return 0;
        }
        /* Not a known capitalized builtin → likely a view type */
        return 1;
    }
    /* Lowercase: check builtins */
    if (c == 'n' && strcmp(t, "null") == 0) return 0;
    if (c == 'v' && strcmp(t, "void") == 0) return 0;
    if (c == 'i' && strcmp(t, "int") == 0) return 0;
    if (c == 'b' && strcmp(t, "bool") == 0) return 0;
    if (c == 'f' && strcmp(t, "float") == 0) return 0;
    if (c == 'd' && strcmp(t, "double") == 0) return 0;
    if (c == 'c' && strcmp(t, "char*") == 0) return 0;
    if (c == 's') {
        if (strcmp(t, "string") == 0) return 0;
        if (strcmp(t, "short") == 0) return 0;
        if (strcmp(t, "signed char") == 0) return 0;
    }
    if (c == 'u') {
        if (strcmp(t, "unsigned char") == 0) return 0;
        if (strcmp(t, "unsigned short") == 0) return 0;
        if (strcmp(t, "unsigned int") == 0) return 0;
        if (strcmp(t, "unsigned long long") == 0) return 0;
    }
    if (c == 'l' && strcmp(t, "long long") == 0) return 0;
    return 1;
}
static const char *view_param_names[32];
static int view_param_count = 0;
static int tmp_counter = 0;
static int is_numeric_type(const char *t) {
    if (!t) return 0;
    static const char *nums[] = { "int", "signed int", "unsigned int", "short", "unsigned short", "long",
        "long long", "unsigned long", "unsigned long long", "signed char", "unsigned char", "char",
        "float", "double", "I8", "I16", "I32", "I64", "U8", "U16", "U32", "U64", "F32", "F64",
        "bool", "Bool", NULL };
    for (int i = 0; nums[i]; i++) if (strcmp(t, nums[i]) == 0) return 1;
    return 0;
}
static int gen_binary(ASTNode *n) { if (n->child_count < 2) return -1;
    /* 常量折叠：整数常量表达式在编译期求值 */
    {
        ASTNode *l = n->children[0], *r = n->children[1];
        if (l->type == AST_LITERAL_EXPR && l->token.type == TOK_INTEGER &&
            r->type == AST_LITERAL_EXPR && r->token.type == TOK_INTEGER) {
            long long lv = l->token.value.int_val, rv = r->token.value.int_val;
            long long result = 0;
            int folded = 1;
            switch (n->token.type) {
                case TOK_PLUS: result = lv + rv; break;
                case TOK_MINUS: result = lv - rv; break;
                case TOK_STAR: result = lv * rv; break;
                case TOK_SLASH: if (rv == 0) folded = 0; else result = lv / rv; break;
                case TOK_PERCENT: if (rv == 0) folded = 0; else result = lv % rv; break;
                case TOK_SHL: result = lv << (int)rv; break;
                case TOK_SHR: result = (unsigned long long)lv >> (int)rv; break;
                case TOK_BIT_AND: result = lv & rv; break;
                case TOK_BIT_OR: result = lv | rv; break;
                case TOK_BIT_XOR: result = lv ^ rv; break;
                default: folded = 0; break;
            }
            if (folded) return out_format("%lld", result);
        }
    }
    if (n->token.type == TOK_PLUS && n->type_annotation && (strcmp(n->type_annotation, "string") == 0 || strcmp(n->type_annotation, "char*") == 0)) {
        /* 字符串拼接：数值操作数自动转字符串。仅当左侧是裸指针(非 string)且右侧为数值时才按指针算术 */
        ASTNode *left = n->children[0], *right = n->children[1];
        const char *lt0 = left->type_annotation ? left->type_annotation : expr_type(left);
        const char *rt0 = right->type_annotation ? right->type_annotation : expr_type(right);
        int left_is_ptr = lt0 && (strcmp(lt0, "Ptr") == 0 || strcmp(lt0, "char*") == 0 || strcmp(lt0, "void*") == 0);
        int is_ptr_arith = left_is_ptr && is_numeric_type(rt0) && !is_numeric_type(lt0);
        if (!is_ptr_arith) {
            out_append("hub_concat(");
            for (int bi = 0; bi < 2; bi++) {
                if (bi > 0) out_append(",");
                ASTNode *child = n->children[bi];
                const char *ct = child->type_annotation ? child->type_annotation : expr_type(child);
                bool needs_wrap = false;
                if (child->type_annotation && (
                        strcmp(child->type_annotation, "I8") == 0 ||
                        strcmp(child->type_annotation, "U8") == 0 ||
                        strcmp(child->type_annotation, "signed char") == 0 ||
                        strcmp(child->type_annotation, "unsigned char") == 0 ||
                        strcmp(child->type_annotation, "char") == 0)) {
                    needs_wrap = true;
                }
                if (is_numeric_type(ct) && !needs_wrap) {
                    if (strcmp(ct, "I64") == 0 || strcmp(ct, "U64") == 0 || strcmp(ct, "long long") == 0 ||
                        strcmp(ct, "unsigned long long") == 0) {
                        if (strcmp(ct, "U64") == 0 || strcmp(ct, "unsigned long long") == 0) out_append("hub_string_u64(");
                        else out_append("hub_string64(");
                    } else if (strcmp(ct, "F32") == 0 || strcmp(ct, "F64") == 0 || strcmp(ct, "float") == 0 || strcmp(ct, "double") == 0) {
                        out_append("hub_stringf(");
                    } else if (strcmp(ct, "bool") == 0 || strcmp(ct, "Bool") == 0) {
                        out_append("hub_string_bool(");
                    } else if (strcmp(ct, "U32") == 0 || strcmp(ct, "unsigned int") == 0) {
                        out_append("hub_string_u32(");
                    } else {
                        out_append("hub_string(");
                    }
                    gen_expr(child);
                    out_append(")");
                    continue;
                }
                if (needs_wrap) out_append("((const char[]){(char)(");
                gen_expr(child);
                if (needs_wrap) out_append("), 0})");
            }
            out_append(")"); return 0;
        }
    }
    /* 结构体 + 整数 → 取地址后按字节偏移 */
    if (n->token.type == TOK_PLUS) {
        ASTNode *left = n->children[0];
        ASTNode *right = n->children[1];
        if (right->type == AST_LITERAL_EXPR && right->token.type == TOK_INTEGER &&
            left->type_annotation && is_view_type(left->type_annotation)) {
            out_append("((unsigned char*)&"); gen_expr(left); out_append(" + "); gen_expr(right); out_append(")"); return 0;
        }
    }
    /* String/Ptr == null: compare pointer addresses directly (per spec).
     * Content comparison uses xstr_eq() library function. */
    if ((n->token.type == TOK_EQ || n->token.type == TOK_NE) &&
        n->children[0]->type_annotation && (strcmp(n->children[0]->type_annotation, "string") == 0 || strcmp(n->children[0]->type_annotation, "char*") == 0) &&
        n->children[1]->type == AST_LITERAL_EXPR && n->children[1]->token.type == TOK_NULL) {
        out_append("("); gen_expr(n->children[0]);
        if (n->token.type == TOK_EQ) out_append(" == NULL)");
        else out_append(" != NULL)");
        return 0;
    }
    if ((n->token.type == TOK_EQ || n->token.type == TOK_NE) &&
        n->children[1]->type_annotation && (strcmp(n->children[1]->type_annotation, "string") == 0 || strcmp(n->children[1]->type_annotation, "char*") == 0) &&
        n->children[0]->type == AST_LITERAL_EXPR && n->children[0]->token.type == TOK_NULL) {
        out_append("(NULL ");
        if (n->token.type == TOK_EQ) out_append("== ");
        else out_append("!= ");
        gen_expr(n->children[1]); out_append(")");
        return 0;
    }
    /* string == string / string != string: use xstr_eq() for content comparison */
    if ((n->token.type == TOK_EQ || n->token.type == TOK_NE)) {
        const char *lt = n->children[0]->type_annotation ? n->children[0]->type_annotation : expr_type(n->children[0]);
        const char *rt = n->children[1]->type_annotation ? n->children[1]->type_annotation : expr_type(n->children[1]);
        if (lt && rt && (strcmp(lt, "string") == 0 || strcmp(lt, "char*") == 0) &&
            (strcmp(rt, "string") == 0 || strcmp(rt, "char*") == 0)) {
            if (n->token.type == TOK_EQ) out_append("hub_str_eq(");
            else out_append("!hub_str_eq(");
            gen_expr(n->children[0]); out_append(", "); gen_expr(n->children[1]); out_append(")");
            return 0;
        }
    }
    /* F64/F32 取模 → fmod() (TCC 不支持浮点 %) */
    if (n->token.type == TOK_PERCENT) {
        int has_float = 0;
        for (int mi = 0; mi < 2; mi++) {
            const char *mt = expr_type(n->children[mi]);
            if (mt && (strcmp(mt, "F32") == 0 || strcmp(mt, "F64") == 0)) { has_float = 1; break; }
            /* 回退: 检查字面量 token */
            if (n->children[mi]->type == AST_LITERAL_EXPR && n->children[mi]->token.type == TOK_FLOAT) { has_float = 1; break; }
            /* 回退: 检查 type_annotation */
            if (n->children[mi]->type_annotation && (strcmp(n->children[mi]->type_annotation, "F32") == 0 || strcmp(n->children[mi]->type_annotation, "F64") == 0)) { has_float = 1; break; }
        }
        if (has_float) {
            out_append("fmod("); gen_expr(n->children[0]); out_append(", "); gen_expr(n->children[1]); out_append(")");
            return 0;
        }
    }
    /* [规范 §11.3] 移位: 运算宽度 = 左操作数静态宽度; 变量移位量越界 → 运行时 trap(abort)。
       常量移位量的越界已由语义层 [E1018] 拦截, 此处只发射宽度包裹。 */
    if ((n->token.type == TOK_SHL || n->token.type == TOK_SHR)) {
        const char *lt = n->children[0]->type_annotation ? n->children[0]->type_annotation : expr_type(n->children[0]);
        int W = int_bit_width(lt);
        ASTNode *R = n->children[1];
        int rconst = (R->type == AST_LITERAL_EXPR && R->token.type == TOK_INTEGER);
        if (W > 0) {
            const char *cty = bs_type_to_c(lt);
            if (rconst) {
                out_format("((%s)((%s)(", cty, cty); gen_expr(n->children[0]);
                out_format(") %s (%s)(", n->token.type == TOK_SHL ? "<<" : ">>", cty);
                gen_expr(R);
                out_append(")))");
                return 0;
            }
            int gsh = tmp_counter++;
            out_format("(({ long long __bs_sh%d = (long long)", gsh);
            gen_expr(R);
            out_format("; (__bs_sh%d < 0 || __bs_sh%d >= %d) ? (abort(), (%s)0) : (%s)((%s)",
                       gsh, gsh, W, cty, cty, cty);
            gen_expr(n->children[0]);
            out_format(") %s (%s)__bs_sh%d; }))",
                       n->token.type == TOK_SHL ? "<<" : ">>", cty, gsh);
            return 0;
        }
    }
    /* [规范 §11.2] 整数除零: 除数非常量(或为 0 常量)时发射运行时 trap 守卫; 浮点 IEEE 语义不守卫 */
    if ((n->token.type == TOK_SLASH || n->token.type == TOK_PERCENT)) {
        ASTNode *DL = n->children[0], *DR = n->children[1];
        const char *lt = DL->type_annotation ? DL->type_annotation : expr_type(DL);
        const char *rt = DR->type_annotation ? DR->type_annotation : expr_type(DR);
        int li = int_bit_width(lt) > 0, ri = int_bit_width(rt) > 0;
        /* 字面量适配: 整数字面量按整数处理; F32/F64 排除 */
        if (DR->type == AST_LITERAL_EXPR && DR->token.type == TOK_INTEGER) ri = 1;
        if (lt && (strcmp(lt, "F32") == 0 || strcmp(lt, "F64") == 0)) li = 0;
        if (rt && (strcmp(rt, "F32") == 0 || strcmp(rt, "F64") == 0)) ri = 0;
        int rconst_nz = (n->children[1]->type == AST_LITERAL_EXPR && n->children[1]->token.type == TOK_INTEGER &&
                         n->children[1]->token.value.int_val != 0);
        if (li && ri && !rconst_nz) {
            /* 除数只求值一次: 存入守卫局部变量后复用, 避免副作用重复执行。
             * ★守卫的类型必须能装下**两个**操作数: 一律截成有符号 long long 时,
             *   U64 里 ≥ 2^63 的值会变负, 除法随之算错 —— 实测
             *   `a / (3 as U64)`（a = 0xffff…ff）运行期得 0（bug.md 本轮）。
             *   故任一操作数为 U64 时整条守卫走无符号; 其余情况维持原口径
             *   （有符号 64 位装得下所有 ≤ 32 位的操作数, 不受影响）。 */
            const char *gty = "long long";
            if ((lt && strcmp(lt, "U64") == 0) || (rt && strcmp(rt, "U64") == 0) ||
                (lt && strcmp(lt, "unsigned long long") == 0) ||
                (rt && strcmp(rt, "unsigned long long") == 0))
                gty = "unsigned long long";
            int gdv = tmp_counter++;
            out_format("(({ %s __bs_dv%d = (%s)", gty, gdv, gty);
            gen_expr(n->children[1]);
            out_format("; __bs_dv%d == 0 ? (abort(), (%s)0) : ((%s)(", gdv, gty, gty);
            gen_expr(n->children[0]);
            out_format(") %s __bs_dv%d); }))", n->token.type == TOK_SLASH ? "/" : "%", gdv);
            return 0;
        }
    }
    out_append("("); gen_expr(n->children[0]); out_append(" "); const char *op = n->token.lexeme; if (n->token.type == TOK_AND) op = "&&"; else if (n->token.type == TOK_OR) op = "||"; out_format("%s", op); out_append(" "); gen_expr(n->children[1]); out_append(")"); return 0; }
static const char *view_ret_target = NULL; /* 由 gen_let/gen_assign 设置在 gen_expr 之前，供 view 返回调用使用 */
static int view_ret_target_ref = 1;       /* 1: 生成 &(target); 0: target 已是指针，直接使用 */

/* 预扫描函数调用参数，将返回 view 类型的函数调用/类型转换参数提升为独立语句。
 * 声明和初始化调用写入 pre_buf（不是 out_buf），由调用者在适当时机插入到输出中。 */
/* 参数表的长度按 AST 现算（可变参函数没有实参上限）：旧版固定 128，
 * ≥128 个实参时 child_count = 129，下面的初始化循环直接写越栈（bug 2026-11-26）。 */
static void hoist_view_ret_call_args(ASTNode *n, int *hoisted_tmp, int *hoisted_as_ptr) {
    for (int i = 0; i < n->child_count; i++) { hoisted_tmp[i] = -1; hoisted_as_ptr[i] = 0; }
    for (int i = 1; i < n->child_count; i++) {
        ASTNode *arg = n->children[i];
        if (arg->type == AST_BORROW_EXPR) continue;
        if (!arg->type_annotation || !is_view_type(arg->type_annotation)) continue;

        ASTNode *call_node = NULL;
        int need_cast = 0;
        if (arg->type == AST_CALL_EXPR) {
            call_node = arg;
        } else if (arg->type == AST_TYPE_CAST && arg->child_count >= 2) {
            ASTNode *src = arg->children[0];
            ASTNode *tgt = arg->children[1];
            if (src->type == AST_CALL_EXPR && src->type_annotation && is_view_type(src->type_annotation)) {
                const char *tgt_ct;
                if (tgt->type == AST_TYPE_PTR || tgt->type == AST_BORROW_TYPE) {
                    tgt_ct = ast_type_to_c(tgt);
                } else {
                    tgt_ct = bs_type_to_c(tgt->token.lexeme);
                }
                if (strstr(tgt_ct, "*")) {
                    call_node = src;
                    need_cast = 1;
                }
            }
        }
        if (!call_node) continue;

        const char *arg_ct = bs_type_to_c(call_node->type_annotation);
        int my_tmp = tmp_counter++;
        hoisted_tmp[i] = my_tmp;
        hoisted_as_ptr[i] = need_cast;

        /* 写入 pre_buf：声明临时变量（带缩进） */
        char line[256];
        snprintf(line, sizeof(line), "%*s%s __tmp_%d;\n", out_level * 4, "", arg_ct, my_tmp);
        pre_append(line);

        /* 设置 view_ret_target 让内层 gen_call 直接写入 __tmp_N */
        const char *svt = view_ret_target;
        int svtr = view_ret_target_ref;
        char tn[32];
        snprintf(tn, sizeof(tn), "__tmp_%d", my_tmp);
        view_ret_target = strdup(tn);
        if (!view_ret_target) return;
        view_ret_target_ref = 1;

        /* 生成初始化调用：捕获 gen_expr 输出，加缩进后写入 pre_buf */
        size_t saved_out_size = out_size;
        gen_expr(call_node);
        if (out_size > saved_out_size) {
            char init_line[4096];
            snprintf(init_line, sizeof(init_line), "%*s%s;\n", out_level * 4, "", out_buf + saved_out_size);
            pre_append(init_line);
            out_size = saved_out_size;
            out_buf[out_size] = '\0';
        }

        view_ret_target = svt;
        view_ret_target_ref = svtr;
    }
}

/* 上面那两张表随调用现算长度，避免任何固定上限被实参个数越过。 */
static void hoist_args_free(int *hoisted, int *has_ptr) { free(hoisted); free(has_ptr); }
static int hoist_args_new(ASTNode *n, int **hoisted, int **has_ptr) {
    size_t slots = (size_t)(n->child_count > 0 ? n->child_count : 1);
    *hoisted = (int*)calloc(slots, sizeof(int));
    *has_ptr = (int*)calloc(slots, sizeof(int));
    if (!*hoisted || !*has_ptr) {
        hoist_args_free(*hoisted, *has_ptr);
        *hoisted = *has_ptr = NULL;
        return -1;
    }
    hoist_view_ret_call_args(n, *hoisted, *has_ptr);
    return 0;
}

/* 生成调用实参（不含函数名与外层括号）；可变参数按规范 §6.4.2 打包为槽数组：
   槽 0 = 额外实参个数，槽 1..n = 64 位槽值 */
/* 可变参数函数注册表（前向声明遍历时登记，codegen 阶段查询） */
/* Arena 默认启用（§8.8）；--no-arena 时置 1，生成 main 前置代码时跳过 hub_arena_init */
static int g_no_arena = 0;
static char *g_variadic_fns[256]; static int g_variadic_fn_count = 0;
static int fn_is_variadic(const char *name) {
    for (int i = 0; i < g_variadic_fn_count; i++)
        if (strcmp(g_variadic_fns[i], name) == 0) return 1;
    return 0;
}
/* D-69：TCC 0.9.27 x64 在「多参调用 + 首参为浮点二元/一元复合表达式」时会破坏
 * 首参 XMM 寄存器（实测 f2(a - 2.0, b) 把 b 传成 x）。生成的 C 本身合法，故在
 * 代码生成层规避：把这类首参先用 statement expression 落到临时变量再传入。
 * 自举侧 codegencore.bs 的 cg_arg_needs_float_hoist/cg_emit_args 必须保持同规则、
 * 同 __atmp_<pt> 命名，否则 fixed_point/codegen_cross 的逐字节比对会红。 */
static int arg_needs_float_hoist(ASTNode *a) {
    if (!a) return 0;
    const char *at = a->type_annotation ? a->type_annotation : expr_type(a);
    const char *ct = bs_type_to_c(at);
    if (!ct || (strcmp(ct, "double") != 0 && strcmp(ct, "float") != 0)) return 0;
    ASTNode *cur = a;
    while (cur) {
        if (cur->type == AST_TYPE_CAST && cur->child_count >= 1) { cur = cur->children[0]; continue; }
        if (cur->type == AST_UNARY_EXPR && cur->child_count >= 1) { cur = cur->children[0]; continue; }
        break;
    }
    return cur && cur->type == AST_BINARY_EXPR && cur->child_count >= 2;
}
static int emit_call_args(ASTNode *n, int va_named, int *hoisted, int *has_ptr) {
    int extra = 0, pt = tmp_counter++;
    if (va_named >= 0 && n->child_count - 1 > va_named)
        extra = n->child_count - 1 - va_named;
    int first = 1;
    for (int i = 1; i < n->child_count; i++) {
        if (extra > 0 && i == va_named + 1) {
            if (!first) out_append(", ");
            first = 0;
            out_format("({ void* __va_%d = hub_alloc((U64)(8*(%d+1))); ((long long*)__va_%d)[0] = %d;", pt, pt, pt, extra);
        }
        if (extra > 0 && i > va_named) {
            out_format("((long long*)__va_%d)[%d] = (long long)(", pt, i - va_named);
            gen_expr(n->children[i]);
            out_append(");");
            continue;
        }
        if (!first) out_append(", ");
        first = 0;
        if (n->children[i]->type == AST_VARIADIC) { out_append("..."); continue; }
        if (hoisted[i] >= 0) {
            if (has_ptr[i]) out_format("(char*)&__tmp_%d", hoisted[i]);
            else out_format("&__tmp_%d", hoisted[i]);
            continue;
        }
        if (n->children[i]->type != AST_BORROW_EXPR && n->children[i]->type_annotation && is_view_type(n->children[i]->type_annotation) && !(n->children[i]->type == AST_TYPE_CAST && n->children[i]->child_count >= 2 && n->children[i]->children[1] && (n->children[i]->children[1]->type == AST_TYPE_PTR || n->children[i]->children[1]->type == AST_BORROW_TYPE))) {
            out_append("&("); gen_expr(n->children[i]); out_append(")");
            continue;
        }
        if (i == 1 && n->child_count > 2 && arg_needs_float_hoist(n->children[i])) {
            const char *act = bs_type_to_c(n->children[i]->type_annotation ? n->children[i]->type_annotation : expr_type(n->children[i]));
            out_format("({ %s __atmp_%d = ", act, pt);
            gen_expr(n->children[i]);
            out_format("; __atmp_%d; })", pt);
            continue;
        }
        gen_expr(n->children[i]);
    }
    if (extra > 0) out_format("__va_%d; })", pt);
    return 0;
}
static int gen_call(ASTNode *n) {
    if (n->child_count < 1) return -1;
    ASTNode *func = n->children[0];
    /* v0.1.0 内建 countof: 语义阶段已把行数折入 n->token.value.int_val */
    if (func->type == AST_IDENT_EXPR && strcmp(func->token.lexeme, "countof") == 0) {
        out_format("%lld", n->token.value.int_val);
        return 0;
    }
    /* SAL: free(x as Ptr) — 从 SAL 跟踪中移除防止双重释放 */
    if (func->type == AST_IDENT_EXPR && n->child_count >= 2 &&
        (strcmp(func->token.lexeme, "free") == 0 || strcmp(func->token.lexeme, "xfree") == 0)) {
        ASTNode *arg = n->children[1];
        if (arg->type == AST_TYPE_CAST && arg->child_count >= 1) {
            ASTNode *inner = arg->children[0];
            if (inner->type == AST_IDENT_EXPR) {
                const char *inner_type = inner->type_annotation ? inner->type_annotation : expr_type(inner);
                if (inner_type && is_string_type(inner_type)) sal_remove(inner->token.lexeme);
            }
        }
    }
    const char *saved_target = view_ret_target;
    int saved_ref = view_ret_target_ref;
    view_ret_target = NULL;
    /* 可变参数（§6.4.2）：识别被调函数，具名参数之外的实参打包为槽数组 */
    int va_named = -1;
    if (func->type == AST_IDENT_EXPR && fn_is_variadic(func->token.lexeme)) {
        Symbol *cs = find_sym(sem_scope, func->token.lexeme);
        va_named = (cs && cs->param_count >= 1) ? cs->param_count - 1 : 1;
    }
    int is_view_ret = (n->type_annotation && is_view_type(n->type_annotation));
    int is_view_constructor = (func->type == AST_IDENT_EXPR && is_view_ret && isupper((unsigned char)func->token.lexeme[0]));
    if (is_view_constructor) {
        out_append("(");
        gen_expr(func);
        out_append("){0}");
        view_ret_target = saved_target;
        view_ret_target_ref = saved_ref;
        return 0;
    }
    /* view 类型返回值：需要一个临时变量存放结果 */
    if (is_view_ret) {
        const char *ct = bs_type_to_c(n->type_annotation);
        /* 如果有 view_ret_target（从 gen_let/gen_assign 传入），直接使用它 */
        if (saved_target) {
            /* 提升参数中的 view 返回调用为独立语句 */
            int *hoisted = NULL, *has_ptr = NULL;
            if (hoist_args_new(n, &hoisted, &has_ptr) != 0) return -1;
            /* 生成函数调用 */
            gen_expr(func);
            out_append("(");
            if (saved_ref) out_format("&%s", saved_target);
            else out_append(saved_target);
            if (n->child_count > 1) {
                out_append(", ");
                emit_call_args(n, va_named, hoisted, has_ptr);
            }
            out_append(")");
            view_ret_target = saved_target;
            view_ret_target_ref = saved_ref;
            hoist_args_free(hoisted, has_ptr);
            return 0;
        }
        /* 否则（内联调用），创建临时变量并用 GCC statement expression 包装 */
        int my_tmp = tmp_counter++;
        /* 提升参数中的 view 返回调用为独立语句（在 __cret 语句之前） */
        int *hoisted = NULL, *has_ptr = NULL;
        if (hoist_args_new(n, &hoisted, &has_ptr) != 0) return -1;
        out_format("({ %s __cret_%d; ", ct, my_tmp);
        gen_expr(func);
        out_format("(&__cret_%d", my_tmp);
        if (n->child_count > 1) {
            out_append(", ");
            emit_call_args(n, va_named, hoisted, has_ptr);
        }
        out_format("); __cret_%d; })", my_tmp);
        view_ret_target = saved_target;
        view_ret_target_ref = saved_ref;
        hoist_args_free(hoisted, has_ptr);
        return 0;
    }
    /* 提升参数中的 view 返回调用为独立语句 */
    int *hoisted = NULL, *has_ptr = NULL;
    if (hoist_args_new(n, &hoisted, &has_ptr) != 0) return -1;
    gen_expr(func);
    out_append("(");
    emit_call_args(n, va_named, hoisted, has_ptr);
    out_append(")");
    view_ret_target = saved_target;
    view_ret_target_ref = saved_ref;
    hoist_args_free(hoisted, has_ptr);
    return 0;
}
static int gen_borrow(ASTNode *n) { if (n->child_count < 1) return -1; out_append("&"); gen_expr(n->child_count > 1 ? n->children[1] : n->children[0]); return 0; }
static int gen_cast(ASTNode *n) { if (n->child_count < 2) return -1;
    ASTNode *tn = n->children[1];
    ASTNode *sv = n->children[0];
    const char *ct;
    if (tn->type == AST_TYPE_PTR || tn->type == AST_BORROW_TYPE) {
        ct = ast_type_to_c(tn);
    } else {
        const char *tname = tn->token.lexeme;
        ct = bs_type_to_c(tname);
    }
    /* 当源是 view 类型，目标是 Ptr 时，取地址。排除 borrow 表达式（已含 &） */
    if (sv->type != AST_BORROW_EXPR && sv->type_annotation && is_view_type(sv->type_annotation) && strstr(ct, "*")) {
        /* 如果源是函数调用，需要先存到临时变量 */
        if (sv->type == AST_CALL_EXPR) {
            const char *vct = bs_type_to_c(sv->type_annotation);
            int my_tmp = tmp_counter++;
            out_format("({ %s __vtmp_%d; ", vct, my_tmp);
            const char *saved_vrt = view_ret_target;
            int saved_vrtr = view_ret_target_ref;
            char tmp_name_buf[32];
            snprintf(tmp_name_buf, sizeof(tmp_name_buf), "__vtmp_%d", my_tmp);
            view_ret_target = strdup(tmp_name_buf);
            if (!view_ret_target) return -1;
            view_ret_target_ref = 1;
            gen_expr(sv);
            view_ret_target = saved_vrt;
            view_ret_target_ref = saved_vrtr;
            out_format("; (char*)&__vtmp_%d; })", my_tmp);
        } else if (sv->type == AST_IDENT_EXPR) {
            /* 检查是否是 view 参数（命名冲突时用局部变量存储） */
            const char *sv_name = sv->token.lexeme;
            int is_vp = 0;
            for (int vi = 0; vi < view_param_count; vi++) {
                if (view_param_names[vi] && strcmp(view_param_names[vi], sv_name) == 0) {
                    is_vp = 1;
                    break;
                }
            }
            if (is_vp) {
                /* view 参数：用原始指针参数，避免取地址局部变量 */
                out_format("((char*)(%s__p))", sv_name);
            } else {
                out_append("(char*)&(");
                gen_expr(sv);
                out_append(")");
            }
        } else {
            out_append("(char*)&(");
            gen_expr(sv);
            out_append(")");
        }
        return 0;
    }
    /* 当目标是 view 类型（非 Ptr），解引用指针获取 view 值 */
    if (is_view_type(ct) && !strstr(ct, "*")) {
        int vsz = view_type_size(ct);
        if (vsz <= 0) vsz = 64;
        ASTNode *sv = n->children[0];
        int my_tmp = tmp_counter++;
        /* view 变量赋值：memcpy 从 lvalue 拷贝 */
        if ((sv->type == AST_IDENT_EXPR || sv->type == AST_FIELD_ACCESS) && sv->type_annotation && is_view_type(sv->type_annotation)) {
            out_format("({ %s __vtmp_%d; memcpy(&__vtmp_%d, &(", ct, my_tmp, my_tmp);
            gen_expr(sv);
            out_format("), %d); __vtmp_%d; })", vsz, my_tmp);
        } else {
            /* Ptr → view：解引用指针。
             * 特例：源是视图字段访问且其字段类型是 Ptr/指针（如函数指针字段），
             * 应取字段裸值本身，而非把字段值当地址再解引用。 */
            int is_ptr_field = 0;
            if (sv->type == AST_FIELD_ACCESS && sv->type_annotation) {
                const char *fct = bs_type_to_c(sv->type_annotation);
                if (strstr(fct, "*")) is_ptr_field = 1;
            }
            if (is_ptr_field) {
                out_append("((");
                out_append(ct);
                out_append(")");
                gen_expr(sv);
                out_append(")");
            } else {
                out_format("((%s*)", ct);
                gen_expr(sv);
                out_format(")[0]");
            }
        }
        return 0;
    }
    out_append("("); out_format("%s)(", ct); gen_expr(n->children[0]); out_append(")");
    return 0; }
static int gen_type_name(ASTNode *n) { return out_append(bs_type_to_c(n->token.lexeme)); }

static int gen_import(ASTNode *n) {
    (void)n;
    /* 导入在AST级别由 merge_imports 处理，代码生成时忽略 */
    return 0;
}

static int gen_expr(ASTNode *n) {
    if (!n) return -1;
    switch (n->type) {
        case AST_LITERAL_EXPR: return gen_literal(n); case AST_IDENT_EXPR: return gen_ident(n);
        case AST_BINARY_EXPR: return gen_binary(n); case AST_CALL_EXPR: return gen_call(n);
        case AST_BORROW_EXPR: return gen_borrow(n); case AST_TYPE_CAST: return gen_cast(n);
        case AST_FIELD_ACCESS: {
            if (n->child_count >= 2) {
                int need_paren = (n->children[0]->type == AST_DEREF_EXPR || n->children[0]->type == AST_TYPE_CAST || n->children[0]->type == AST_BINARY_EXPR);
                if (need_paren) out_append("(");
                gen_expr(n->children[0]);
                if (need_paren) out_append(")");
                out_append("."); out_append(n->children[1]->token.lexeme);
            }
            return 0;
        }
        case AST_VIEW_CONSTRUCT: {
            if (n->child_count >= 1 && n->children[0]->type == AST_TYPE_NAME) {
                out_format("(%s){", bs_type_to_c(n->children[0]->token.lexeme));
                for (int i = 1; i < n->child_count; i += 2) {
                    if (i > 1) out_append(", ");
                    if (i + 1 < n->child_count) {
                        out_format(".%s = ", n->children[i]->token.lexeme);
                        gen_expr(n->children[i + 1]);
                    }
                }
                out_append("}");
            }
            return 0;
        }
        case AST_UNARY_EXPR: if (n->child_count == 1) { if (n->token.type == TOK_MINUS) { out_append("-"); } else { out_append("!"); } gen_expr(n->children[0]); } return 0;
        case AST_DEREF_EXPR: if (n->child_count == 1) { out_append("*("); gen_expr(n->children[0]); out_append(")"); } return 0;
        case AST_TYPE_NAME: return gen_type_name(n);
         case AST_VARIADIC: return out_append("...");
case AST_SIZEOF_EXPR: { 
            // sizeof(type) -> 编译期常量（与 BS 编译器一致）
            if (n->child_count >= 1) {
                ASTNode *type_node = n->children[0];
                const char *type_name = "int";
                if (type_node->type == AST_TYPE_NAME) {
                    type_name = type_node->token.lexeme;
                } else if (type_node->type == AST_IDENT_EXPR) {
                    type_name = type_node->token.lexeme;
                }
                int sz = view_type_size(type_name);
                if (sz > 0) {
                    out_format("%d", sz);
                } else if (is_view_type(type_name)) {
                    int vsz = view_type_size(type_name);
                    if (vsz > 0) out_format("%d", vsz);
                    else out_append("sizeof(void*)");
                } else {
                    out_append("sizeof(void*)");
                }
            } else {
                out_append("4");
            }
            return 0; 
        }
        case AST_OFFSET_OF_EXPR: { 
            // offset_of(type.field) -> 编译期常量（与 BS 编译器一致）
            if (n->child_count >= 2) {
                ASTNode *type_node = n->children[0];
                ASTNode *field_node = n->children[1];
                if (type_node->type == AST_TYPE_NAME && field_node->type == AST_IDENT_EXPR) {
                    const char *type_name = type_node->token.lexeme;
                    const char *field_name = field_node->token.lexeme;
                    ViewType *vt = view_table_find(&sem_ctx->view_table, type_name);
                    if (vt) {
                        ViewField *vf = view_find_field(vt, field_name);
                        if (vf) {
                            out_format("%d", vf->offset);
                        } else {
                            out_append("0");
                        }
                    } else {
                        out_append("0");
                    }
                } else {
                    out_append("0");
                }
            } else {
                out_append("0");
            }
            return 0; 
        }
         case AST_STATIC_ASSERT: {
             // static_assert(condition, message) - generate C static_assert
             if (n->child_count >= 1) {
                 // First child is the condition expression
                 out_append("static_assert(");
                 gen_expr(n->children[0]);
                 // Second child (if exists) is the message string
                 if (n->child_count >= 2) {
                     out_append(", \"");
                     // Extract message string from literal
                     if (n->children[1]->type == AST_LITERAL_EXPR && n->children[1]->token.type == TOK_STRING) {
                         out_append(n->children[1]->token.lexeme);
                     }
                     out_append("\"");
                 }
                 out_append(")");
             } else {
                 out_append("static_assert(1)"); // pass by default
             }
             return 0;
         }
         default: return -1;
    }
}

const char* ast_type_to_c(ASTNode *n) {
    if (!n) return "int";
    switch (n->type) {
        case AST_TYPE_NAME: return bs_type_to_c(n->token.lexeme);
        case AST_BORROW_TYPE:
        case AST_TYPE_PTR:
            if (n->child_count >= 1) { const char *et = ast_type_to_c(n->children[0]); static char pbuf[256]; snprintf(pbuf, sizeof(pbuf), "%s*", et); return pbuf; }
            return "char*";
        default: return "int";
    }
}

static int gen_let(ASTNode *n) {
    if (n->child_count == 0) return -1;
    size_t stmt_start = out_size;
    out_indent();
    const char *vn = NULL;
    int name_idx = -1;
    for (int i = 0; i < n->child_count; i++)
        if (n->children[i]->type == AST_IDENT_EXPR) { vn = n->children[i]->token.lexeme; name_idx = i; break; }
    if (!vn) return -1;
    /* v0.1.0 静态表全局: T name[N] = { 复合字面量, … }; 变量使用处按 Ptr 自然衰减 */
    {
        ASTNode *tt = NULL;
        for (int i = 0; i < n->child_count; i++)
            if (n->children[i]->type == AST_TABLE_TYPE) { tt = n->children[i]; break; }
        if (tt) {
            ASTNode *lit = NULL;
            for (int i = 0; i < n->child_count; i++)
                if (n->children[i]->type == AST_TABLE_LITERAL) { lit = n->children[i]; break; }
            if (!lit || lit->child_count == 0 || tt->child_count < 1) { out_size = stmt_start; if (out_buf) out_buf[out_size] = '\0'; return -1; }
            const char *elem_c = bs_type_to_c(tt->children[0]->token.lexeme);
            out_format("%s %s[%d] = {", elem_c, vn, lit->child_count);
            /* 行用嵌套花括号而非复合字面量: libtcc 0.9.27 对静态初始化器中的
               复合字面量会丢失首个重定位 (行首字符串指针被置 0) */
            for (int i = 0; i < lit->child_count; i++) {
                ASTNode *row = lit->children[i];
                if (i > 0) out_append(", ");
                if (!row || row->type != AST_VIEW_CONSTRUCT) { out_size = stmt_start; if (out_buf) out_buf[out_size] = '\0'; return -1; }
                out_append("{");
                for (int j = 1; j < row->child_count; j += 2) {
                    if (j + 1 >= row->child_count) { out_size = stmt_start; if (out_buf) out_buf[out_size] = '\0'; return -1; }
                    if (j > 1) out_append(", ");
                    const char *fname = row->children[j]->type_annotation
                        ? row->children[j]->children[0]->token.lexeme
                        : row->children[j]->token.lexeme;
                    out_format(".%s = ", fname);
                    gen_expr(row->children[j + 1]);
                }
                out_append("}");
            }
            out_append("}");
            pre_insert_at(stmt_start);
            out_append(";\n");
            return 0;
        }
    }
    const char *ct = "int"; ASTNode *ie = NULL; int has_explicit_type = 0;
    const char *bs_decl_type = NULL;
    for (int i = 0; i < n->child_count; i++) {
        if (n->children[i]->type == AST_TYPE_NAME) { bs_decl_type = n->children[i]->token.lexeme; ct = bs_type_to_c(bs_decl_type); has_explicit_type = 1; }
        else if (n->children[i]->type == AST_TYPE_PTR || n->children[i]->type == AST_BORROW_TYPE) { ct = ast_type_to_c(n->children[i]); has_explicit_type = 1; }
        else if (n->children[i]->type == AST_IDENT_EXPR && i != name_idx) ie = n->children[i];
        else if (n->children[i]->type != AST_IDENT_EXPR && n->children[i]->type != AST_MUT && n->children[i]->type != AST_TYPE_NAME && n->children[i]->type != AST_TYPE_PTR && n->children[i]->type != AST_BORROW_TYPE) ie = n->children[i];
    }
    if (!ct) ct = "int";
    if (!has_explicit_type && n->type_annotation && strcmp(n->type_annotation, "unknown") != 0) {
        ct = bs_type_to_c(n->type_annotation);
    }
    else if (!has_explicit_type && ie) { const char *et = expr_type(ie); if (strcmp(et, "unknown") != 0) ct = bs_type_to_c(et); }
    if (!ct) ct = "int";
    int is_view_ret_call = (ie && ie->type == AST_CALL_EXPR && ie->type_annotation && is_view_type(ie->type_annotation) && !(ie->children[0]->type == AST_IDENT_EXPR && isupper((unsigned char)ie->children[0]->token.lexeme[0])));
    if (is_view_ret_call) {
        /* view 类型函数返回值 — 先声明变量，再传递 &vn 给 callee */
        const char *saved_target = view_ret_target;
        int saved_ref = view_ret_target_ref;
        out_format("%s %s;\n", ct, vn);
        view_ret_target = vn;
        view_ret_target_ref = 1;
        out_indent(); gen_expr(ie);
        pre_insert_at(stmt_start);
        out_append(";\n");
        view_ret_target = saved_target;
        view_ret_target_ref = saved_ref;
        return 0;
    } else if (ie && ct && is_view_type(ct) && !is_view_ret_call && ie->type != AST_BORROW_EXPR) {
        /* dereference Ptr→view when RHS type is non-view */
        int needs_deref = 0;
        if (ie->type == AST_IDENT_EXPR) {
            const char *ta = ie->type_annotation;
            if (ta && strcmp(ta, "unknown") != 0 && !is_view_type(ta)) needs_deref = 1;
        } else if (ie->type == AST_CALL_EXPR) {
            const char *ta = ie->type_annotation;
            if (ta && strcmp(ta, "unknown") != 0 && !is_view_type(ta)) needs_deref = 1;
        }
        if (needs_deref) {
            out_format("%s %s = *(%s*)", ct, vn, ct);
            gen_expr(ie);
            pre_insert_at(stmt_start);
            out_append(";\n");
            return 0;
        }
        out_format("%s %s", ct, vn);
    } else if (ie && ie->type == AST_BORROW_EXPR) {
        out_format("%s %s", ct, vn);
    } else {
        out_format("%s %s", ct, vn);
    }
    if (ie) {
        /* SAL 只跟踪显式声明为 string 的变量；Ptr 变量由用户手动管理 */
        int is_sal_string = bs_decl_type ? (strcmp(bs_decl_type, "string") == 0)
                                         : is_string_type(ct);
        /* SAL: string-to-string 移动语义 */
        if (is_sal_string && ie->type == AST_IDENT_EXPR && sal_is_owned(ie->token.lexeme)) {
            out_append(" = "); gen_expr(ie);
            out_append("; "); gen_expr(ie);
            out_append(" = (string)0;\n");
            sal_remove(ie->token.lexeme);
            sal_add(vn);
            return 0;
        }
        out_append(" = "); gen_expr(ie);
        pre_insert_at(stmt_start);
        /* SAL: 跟踪堆分配的 string 变量 */
        if (is_sal_string && sal_is_heap_string(ie)) {
            sal_add(vn);
        }
    } else {
        /* 规范 §4.1: 无初始化式的 let 由编译器零填充, 读取未写字段为已定义行为 */
        out_append(" = {0}");
    }
    out_append(";\n"); return 0;
}

static int gen_assign(ASTNode *n) {
    if (n->child_count < 2) return -1;
    size_t stmt_start = out_size;
    ASTNode *rhs = n->children[1];
    if (rhs->type == AST_CALL_EXPR && rhs->type_annotation && is_view_type(rhs->type_annotation) && !(rhs->children[0]->type == AST_IDENT_EXPR && isupper((unsigned char)rhs->children[0]->token.lexeme[0]))) {
        /* view 类型函数赋值 — 生成 func_name(&lhs, args) 而非 lhs = func_name(lhs, args) */
        const char *saved_target = view_ret_target;
        int saved_ref = view_ret_target_ref;
        /* 提升参数中的 view 返回调用为独立语句 */
        int *hoisted = NULL, *has_ptr = NULL;
        if (hoist_args_new(rhs, &hoisted, &has_ptr) != 0) return -1;
        /* 生成函数名 */
        out_indent();
        ASTNode *func = rhs->children[0];
        gen_expr(func);
        out_append("(");
        /* 第一个参数: &lhs */
        out_append("&(");
        gen_expr(n->children[0]);
        out_append(")");
        /* 剩余参数 */
        for (int i = 1; i < rhs->child_count; i++) {
            out_append(", ");
            if (hoisted[i] >= 0) {
                if (has_ptr[i]) out_format("(char*)&__tmp_%d", hoisted[i]);
                else out_format("&__tmp_%d", hoisted[i]);
            } else if (rhs->children[i]->type != AST_BORROW_EXPR && rhs->children[i]->type_annotation && is_view_type(rhs->children[i]->type_annotation)) {
                out_append("&("); gen_expr(rhs->children[i]); out_append(")");
            } else {
                gen_expr(rhs->children[i]);
            }
        }
        out_append(");\n");
        pre_insert_at(stmt_start);
        view_ret_target = saved_target;
        view_ret_target_ref = saved_ref;
        hoist_args_free(hoisted, has_ptr);
        return 0;
    }
    ASTNode *lhs = n->children[0];
    /* SAL: string-to-string 移动语义 on assignment */
    if (is_string_type(expr_type(lhs)) && rhs->type == AST_IDENT_EXPR && sal_is_owned(rhs->token.lexeme)) {
        out_indent(); gen_expr(lhs); out_append(" = "); gen_expr(rhs);
        out_append("; "); gen_expr(rhs); out_append(" = (string)0;\n");
        sal_remove(rhs->token.lexeme);
        return 0;
    }
    /* SAL: 如果 lhs 是 owned string, 先释放旧值再赋值 */
    if (is_string_type(expr_type(lhs)) && lhs->type == AST_IDENT_EXPR && sal_is_owned(lhs->token.lexeme)) {
        out_indent(); out_append("{ char* __old = "); gen_expr(lhs);
        out_append("; "); gen_expr(lhs); out_append(" = "); gen_expr(rhs);
        out_append("; if (__old) hub_free((Ptr)__old); }\n");
    } else {
        out_indent(); gen_expr(lhs); out_append(" = "); gen_expr(rhs);
        pre_insert_at(stmt_start);
        out_append(";\n");
    }
    /* SAL: 跟踪堆分配的 string */
    if (is_string_type(expr_type(lhs)) && sal_is_heap_string(rhs) && lhs->type == AST_IDENT_EXPR) {
        if (!sal_is_owned(lhs->token.lexeme)) sal_add(lhs->token.lexeme);
    }
    return 0;
}
static int gen_const(ASTNode *n) { 
    if (n->child_count >= 2) { 
        out_indent(); 
        out_format("#define %s ", n->children[0]->token.lexeme); 
        gen_expr(n->children[n->child_count - 1]); 
        out_append("\n"); 
    } 
    return 0; 
}
static int gen_extern(ASTNode *n) {
    int i;
    int start = (n->child_count > 0 && n->children[0]->type == AST_LITERAL_EXPR) ? 1 : 0;
    for (i = start; i < n->child_count; i++) {
        ASTNode *fn = n->children[i];
        if (fn->type == AST_FN_DECL && fn->child_count >= 1) {
            const char *rn = fn->children[0]->token.lexeme;
            { Symbol *_bs = find_sym(sem_scope, rn); if (_bs && _bs->is_builtin) continue; }
            /* 运行时函数完全由 runtime.h/runtime.bs 自动导入，不再需要内置函数映射 */
            /* 注意："hub_" 为 4 字符前缀，strncmp 长度必须为 4，写 5 会因第 5 字节永不相等而使过滤失效 */
            if (strncmp(rn, "hub_", 4) == 0) continue;
            const char *rt = "void";
            int j;
            for (j = 1; j < fn->child_count; j++) {
                if (fn->children[j]->type == AST_TYPE_NAME) { rt = bs_type_to_c(fn->children[j]->token.lexeme); break; }
            }
            out_append("extern "); out_format("%s %s(", rt, rn);
            int f = 1;
            for (j = 1; j < fn->child_count; j++) {
                if (fn->children[j]->type == AST_PARAM) {
                    if (!f) out_append(", ");
                    f = 0;
                    /* Check if variadic */
                    int is_variadic = 0;
                    for (int k = 0; k < fn->children[j]->child_count; k++) {
                        if (fn->children[j]->children[k]->type == AST_VARIADIC) {
                            is_variadic = 1;
                            break;
                        }
                    }
                    if (is_variadic) {
                        /* §6.4.2: 可变参数按槽数组指针声明，不再透传 C 变参 */
                        const char *vn = "args";
                        for (int k = 0; k < fn->children[j]->child_count; k++)
                            if (fn->children[j]->children[k]->type == AST_IDENT_EXPR) vn = fn->children[j]->children[k]->token.lexeme;
                        out_format("void* %s", vn);
                        /* 登记到 codegen 可变参数注册表 */
                        if (g_variadic_fn_count < 256) {
                            const char *fname = fn->children[0]->token.lexeme;
                            g_variadic_fns[g_variadic_fn_count++] = strdup(fname);
                        }
                        continue;
                    }
                    const char *pt = "int";
                    for (int k = 0; k < fn->children[j]->child_count; k++) {
                        if (fn->children[j]->children[k]->type == AST_TYPE_NAME) { pt = bs_type_to_c(fn->children[j]->children[k]->token.lexeme); break; }
                        else if (fn->children[j]->children[k]->type == AST_TYPE_NAME) { pt = ast_type_to_c(fn->children[j]->children[k]); break; }
                    }
                    out_append(pt);
                }
            }
            out_append(");\n");
        }
    }
    return 0;
}

static int fn_params_count(ASTNode *fn) {
    int c = 0;
    for (int j = 1; j < fn->child_count; j++)
        if (fn->children[j]->type == AST_PARAM) c++;
    return c;
}
static int gen_param_list(ASTNode *fn) {
    int first = 1;
    for (int j = 1; j < fn->child_count; j++) {
        if (fn->children[j]->type != AST_PARAM) continue;
        if (!first) out_append(", ");
        first = 0;
        /* Check if this is a variadic param */
        int is_variadic = 0;
        for (int k = 0; k < fn->children[j]->child_count; k++) {
            if (fn->children[j]->children[k]->type == AST_VARIADIC) {
                is_variadic = 1;
                break;
            }
        }
        if (is_variadic) {
            /* §6.4.2: 可变参数按槽数组指针传递，不再透传 C 变参 */
            const char *vn = "args";
            for (int k = 0; k < fn->children[j]->child_count; k++)
                if (fn->children[j]->children[k]->type == AST_IDENT_EXPR) vn = fn->children[j]->children[k]->token.lexeme;
            out_format("void* %s", vn);
            /* 登记到 codegen 可变参数注册表 */
            if (g_variadic_fn_count < 256) {
                const char *fname = fn->children[0]->token.lexeme;
                g_variadic_fns[g_variadic_fn_count++] = strdup(fname);
            }
            continue;
        }
        const char *pt_bs = NULL;
        const char *pt = "int";
        const char *pn = "p";
        char fnpt[512]; fnpt[0] = '\0';
        for (int k = 0; k < fn->children[j]->child_count; k++) {
            ASTNode *child = fn->children[j]->children[k];
            if (child->type == AST_TYPE_NAME) { pt_bs = child->token.lexeme; pt = bs_type_to_c(pt_bs); }
            else if (child->type == AST_TYPE_FN) {
                /* 类型化函数指针形参: fn(P)->R → C "RET (*name)(C P)"，与 view 字段同一转换 (v0.3.0) */
                const char *cn = type_ast_to_canon(child);
                snprintf(fnpt, sizeof(fnpt), "%s", cn);
            }
            else if (child->type == AST_TYPE_PTR || child->type == AST_BORROW_TYPE) {
                pt = ast_type_to_c(child);
                /* 提取基础 BS 类型名用于 view 检测 */
                if (child->child_count >= 1 && child->children[0]->type == AST_TYPE_NAME)
                    pt_bs = child->children[0]->token.lexeme;
            }
            else if (child->type == AST_IDENT_EXPR) { pn = child->token.lexeme; }
        }
        if (fnpt[0]) {
            /* "RET (*)(ARGS)" → "RET (*name)(ARGS)"，与 view 函数字段同法 */
            const char *fptr = bs_fnptr_to_c(fnpt);
            const char *m = strstr(fptr, " (*)(");
            if (m) {
                char pret[256];
                size_t plen3 = (size_t)(m - fptr);
                if (plen3 >= sizeof(pret)) plen3 = sizeof(pret) - 1;
                memcpy(pret, fptr, plen3); pret[plen3] = '\0';
                out_format("%s (*%s)(%s", pret, pn, m + 5);
            } else {
                out_format("%s %s", fptr, pn);
            }
        } else if (pt_bs && is_view_type(pt_bs)) {
            /* 检查参数是否已经是 *ViewType（指针到 view）*/
            int is_already_ptr = 0;
            for (int k2 = 0; k2 < fn->children[j]->child_count; k2++) {
                ASTNode *ch2 = fn->children[j]->children[k2];
                if (ch2->type == AST_TYPE_PTR || ch2->type == AST_BORROW_TYPE) { is_already_ptr = 1; break; }
            }
            if (is_already_ptr) {
                /* *WaitGroup → C: WaitGroup* wg（已是指针，不加额外 * 和 __p） */
                out_format("%s %s", pt, pn);
            } else {
                /* WaitGroup → C: WaitGroup* wg__p（加 * 供 #define 解引用） */
                out_format("%s* %s__p", pt, pn);
            }
        } else {
            out_format("%s %s", pt, pn);
        }
    }
    return 0;
}

static int c_type_size(const char *ct) {
    if (!ct) return 4;
    if (strcmp(ct, "char") == 0 || strcmp(ct, "signed char") == 0 || strcmp(ct, "unsigned char") == 0 || strcmp(ct, "bool") == 0) return 1;
    if (strcmp(ct, "short") == 0 || strcmp(ct, "unsigned short") == 0) return 2;
    if (strcmp(ct, "int") == 0 || strcmp(ct, "unsigned int") == 0 || strcmp(ct, "float") == 0) return 4;
    if (strcmp(ct, "long long") == 0 || strcmp(ct, "unsigned long long") == 0 || strcmp(ct, "double") == 0) return 8;
    if (strstr(ct, "*") != NULL) return 8;
    return 4;
}

static int gen_view(ASTNode *n) {
    if (n->child_count < 1) return -1;
    const char *vn = n->children[0]->token.lexeme;
    /* 视图字段使用显式 @偏移量 且为紧凑(pack)布局: 例如 Token.lexeme@4
     * 紧跟在 type@0(I32) 之后, 若不加 packed, C 编译器会把 char* 对齐到 8
     * 字节边界, 导致结构体实际偏移与 @偏移量不一致。而 bs 源码通过
     * xptr_write / xptr_read 直接按 @偏移量读写原始内存(如 Symbol.return_type@20),
     * 因此必须生成 packed 结构体, 让字段严格落在显式偏移上。
     * 注意: tcc 0.9.27 在包含系统头文件后会忽略 __attribute__((packed)),
     * 因此必须用 #pragma pack(1) 才能保证 gcc/tcc 布局一致。 */
    out_format("#pragma pack(1)\ntypedef struct __attribute__((packed)) %s {\n", vn);
    /* 收集发射单元: 普通字段(kind=0) 与显式 union 组(kind=1, 规范 §7.6)。
       [v0.4.0] 同址普通字段已改由语义层报 [E1020], 此处不再自动分组。
       ft 需拷贝保存: type_ast_to_canon 返回共享静态缓冲。 */
    typedef struct { const char *fn2; char ft[280]; int off; int kind; int gsz; char mem[8][280]; int memc; } VField;
    static VField vfs[128];
    int vfc = 0;
    int i;
    for (i = 1; i < n->child_count; i++) {
        if (n->children[i]->type == AST_UNION_BLOCK) {
            ASTNode *u = n->children[i];
            int base = -1, gsz = 0;
            if (u->child_count >= 1 && u->children[0]->type == AST_LITERAL_EXPR &&
                u->children[0]->token.type == TOK_INTEGER)
                base = (int)u->children[0]->token.value.int_val;
            else if (u->child_count >= 1 &&
                     (u->children[0]->type == AST_SIZEOF_EXPR || u->children[0]->type == AST_OFFSET_OF_EXPR ||
                      u->children[0]->type == AST_BINARY_EXPR || u->children[0]->type == AST_UNARY_EXPR)) {
                /* 组合基址兜底：字面量算术常量折叠早已折成字面量节点，这里剩的是
                   含 offset_of 的组合 —— 用 sema 同一求值器（此时视图已注册）。
                   求不出保持 -1：跳过该组，与旧行为一致；账实分离在 sema 的 E1030 已拦。 */
                int ok = 1;
                base = eval_view_offset(u->children[0], &ok);
                if (!ok) base = -1;
            }
            if (base < 0 || vfc >= 128) continue;
            vfs[vfc].fn2 = NULL; vfs[vfc].ft[0] = '\0'; vfs[vfc].off = base;
            vfs[vfc].kind = 1; vfs[vfc].gsz = 0; vfs[vfc].memc = 0;
            for (int j = 1; j < u->child_count; j++) {
                ASTNode *m = u->children[j];
                if (m->type != AST_FIELD_DECL) continue;
                const char *mfn = "m"; char mft[280] = "int";
                for (int k = 0; k < m->child_count; k++) {
                    ASTNode *c = m->children[k];
                    if (c->type == AST_IDENT_EXPR) mfn = c->token.lexeme;
                    else if (c->type == AST_TYPE_NAME) snprintf(mft, sizeof(mft), "%s", bs_type_to_c(c->token.lexeme));
                    else if (c->type == AST_TYPE_FN) { const char *cn = type_ast_to_canon(c); snprintf(mft, sizeof(mft), "%s", cn); }
                }
                int s2 = view_type_size(mft);
                if (s2 <= 0) s2 = c_type_size(mft);
                if (s2 > gsz) gsz = s2;
                if (vfs[vfc].memc < 8) snprintf(vfs[vfc].mem[vfs[vfc].memc++], 280, "%s %s;", mft, mfn);
            }
            vfs[vfc].gsz = gsz;
            vfc++;
            continue;
        }
        if (n->children[i]->type != AST_FIELD_DECL) continue;
        const char *fn2 = "int";
        const char *ft = "int";
        int field_offset = -1;
        int j;
        for (j = 0; j < n->children[i]->child_count; j++) {
            ASTNode *c = n->children[i]->children[j];
            if (c->type == AST_IDENT_EXPR) fn2 = c->token.lexeme;
            else if (c->type == AST_TYPE_NAME) ft = bs_type_to_c(c->token.lexeme);
            else if (c->type == AST_TYPE_FN) ft = type_ast_to_canon(c); /* fn(Ptr)->I32 → 完整原型 */
            else if (c->type == AST_LITERAL_EXPR && c->token.type == TOK_INTEGER)
                field_offset = (int)c->token.value.int_val;
            else if (c->type == AST_SIZEOF_EXPR || c->type == AST_OFFSET_OF_EXPR ||
                     c->type == AST_BINARY_EXPR || c->type == AST_UNARY_EXPR) {
                /* 组合偏移兜底：字面量算术常量折叠早已折成字面量节点，这里剩的是
                   含 offset_of 的组合 —— 用 sema 同一求值器（此时视图已注册）。
                   求不出保持 -1：按「无显式偏移」顺序排放，与旧行为一致；
                   账实分离在 sema 的 E1030 就已拦下。 */
                int ok = 1;
                field_offset = eval_view_offset(c, &ok);
                if (!ok) field_offset = -1;
            }
        }
        if (vfc < 128) {
            vfs[vfc].fn2 = fn2;
            snprintf(vfs[vfc].ft, sizeof(vfs[vfc].ft), "%s", ft);
            vfs[vfc].off = field_offset;
            vfs[vfc].kind = 0;
            vfc++;
        }
    }
    int current_offset = 0;
    for (i = 0; i < vfc; i++) {
        if (vfs[i].kind == 1) {
            /* 显式 union 组: 补齐起点 padding 后发射匿名联合体, 组宽推进偏移 */
            if (vfs[i].off > current_offset) {
                out_format("    char _pad%d[%d];\n", i, vfs[i].off - current_offset);
                current_offset = vfs[i].off;
            }
            out_format("    union {\n");
            for (int j = 0; j < vfs[i].memc; j++) out_format("        %s\n", vfs[i].mem[j]);
            out_format("    };\n");
            current_offset = vfs[i].off + vfs[i].gsz;
            continue;
        }
        const char *fn2 = vfs[i].fn2;
        const char *ft = vfs[i].ft;
        int field_offset = vfs[i].off;
        const char *ct = bs_type_to_c(ft);
        int is_fn = is_fnptr_type(ft);
        int fsz = is_fn ? 8 : view_type_size(ft);
        if (!is_fn && fsz <= 0) fsz = c_type_size(ct);
        /* Add padding if field offset is greater than current offset */
        if (field_offset >= 0 && field_offset > current_offset) {
            int pad_size = field_offset - current_offset;
            out_format("    char _pad%d[%d];\n", i, pad_size);
            current_offset = field_offset;
        }
        /* 函数指针字段: bs_fnptr_to_c 生成 "RET (*)(ARGS)"，需转为 "RET (*name)(ARGS)" */
        if (is_fn) {
            const char *fptr = bs_fnptr_to_c(ft);
            const char *m = strstr(fptr, " (*)(");
            if (m) {
                char tmp[1024];
                size_t plen3 = (size_t)(m - fptr);
                if (plen3 >= sizeof(tmp)) plen3 = sizeof(tmp) - 1;
                memcpy(tmp, fptr, plen3); tmp[plen3] = '\0';
                out_format("    %s (*%s)(%s;\n", tmp, fn2, m + 5);
            } else {
                out_format("    %s %s;\n", fptr ? fptr : ct, fn2);
            }
        } else {
            out_format("    %s %s;\n", ct, fn2);
        }
        current_offset += fsz;
    }
    out_format("} %s __attribute__((packed));\n#pragma pack()\n", vn);
    /* ★S7.1（2026-11-01）：把「view 布局字节级一致」从「设计上成立」变成「编译期看着」。
     * 规范 §7.1：view 大小 = 最大字段结束位置（偏移 + 类型大小），且无自动 padding。
     * 上面逐字段补 `char _padN[]` 保证 C 的落点与 `@偏移` 一致，但**没有任何东西在验
     * 这件事**：一旦 view_type_size / c_type_size 对某个字段类型估错，C 的 sizeof 就
     * 悄悄偏掉，而 BS 侧仍按自己的偏移读写 —— 表现为「字段串位」这种最难查的症状。
     * 这条 assert 落在**产物 C** 里：bscc 与 bshost 产同一份 C，定点门禁随之覆盖它。
     * ★用 `typedef char[N]` 的负数组技巧，**不是** `_Static_assert`：后者在 tcc 0.9.27
     *   下报 `<string>:12: error: identifier expected`（实测），而产物 C 正是交给内嵌
     *   tcc 编的。typedef 版在所有 C 编译器上都成立，报错形态是
     *   `size of array '__bsl_Xxx' is negative` —— 名字里带 view 名，定位够用。 */
    if (current_offset > 0)
        out_format("typedef char __bsl_%s[(sizeof(%s) == %d) ? 1 : -1];\n",
                   vn, vn, current_offset);
    return 0;
}

static int gen_fn_body(ASTNode *block, const char *rt) {
    (void)rt;
    if (!block || block->type != AST_BLOCK) return 0;
    sal_push();
    for (int i = 0; i < block->child_count; i++) {
        if (gen_stmt(block->children[i]) < 0) { sal_pop(); return -1; }
    }
    sal_pop();
    return 0;
}

/* 函数定义去重记录 */
static char generated_fns[512][MAX_TOKEN_LEN];
static int generated_fn_count = 0;

static int gen_fn(ASTNode *n) {
    if (n->child_count < 1) return -1;
    const char *fn_name = n->children[0]->token.lexeme;
    /* 无函数体的 fn 是前向声明：原型已由 gen_forward_declarations 输出，
     * 这里只返回，不生成空函数体、也不占去重名额，否则真实定义会被跳过 */
    int has_body = 0;
    for (int i = 1; i < n->child_count; i++) { if (n->children[i]->type == AST_BLOCK) { has_body = 1; break; } }
    if (!has_body) return 0;
    /* 函数定义去重: 同名函数只生成一次 */
    for (int di = 0; di < generated_fn_count; di++) {
        if (strcmp(generated_fns[di], fn_name) == 0) return 0;
    }
    if (generated_fn_count < 512) { snprintf(generated_fns[generated_fn_count], MAX_TOKEN_LEN, "%s", fn_name); generated_fn_count++; }
    const char *fn = n->children[0]->token.lexeme; const char *rt = "void"; const char *rt_bs = NULL; int bi = -1;
    for (int i = 1; i < n->child_count; i++) {
        if (n->children[i]->type == AST_TYPE_NAME) { rt_bs = n->children[i]->token.lexeme; rt = bs_type_to_c(rt_bs); }
        /* ★返回类型是**类型化函数指针** `fn(P,..) -> R` 时，parser 产出的是
         * AST_TYPE_FN 而不是 AST_TYPE_NAME。原实现只认 AST_TYPE_NAME，于是这类
         * 函数一律落到默认的 `rt = "void"`，函数体里的 `return <函数指针>`
         * 就变成了「void 函数返回值」。
         *   - Linux/gcc 下只是 warning（`return` 从 void 函数返回值），**所以
         *     一直没被发现**；
         *   - Windows/TCC 下直接 `error: cannot cast from/to void`，
         *     bsclientgui 因此在 Windows 上根本构建不出来。
         * 修法：AST_TYPE_FN 走 type_ast_to_canon 还原成 `fn(...)` 签名，
         * 再由 bs_type_to_c 映射成 `RET (*)(args)`。 */
        /* ★这里**刻意不处理** AST_TYPE_FN（即 `-> fn(...) -> R` 这种返回类型）。
         * 理由有两层：
         *   ① 规范 §3.3 表（L272）的 v1 限制：「局部变量与函数参数不能声明
         *      `fn(...)` 类型」；§6.6 只承诺 **view 字段**可以是 `fn(...)`，
         *      从未承诺**函数返回值**。所以这是规范外的写法，不该由 codegen 兜。
         *   ② 更要紧的是**两侧一致性**：本仓有 C 与 BS 两份 codegen
         *      （compiler.c 与 L4-domain/compiler/codegencore.bs），
         *      `bshost_fixed_point.sh` 要求两者产出的 C **逐字节相同**。
         *      而 BS 侧对应位置（codegencore.bs:1904 / :2395）同样只认
         *      K_TYPE_NAME。这里若单方面兜住，就成了「只有 C 侧认、BS 侧不认」
         *      —— 一旦有人写 `-> fn(...)`，两份产物立刻分叉，门禁红而根因难查。
         *      所以两边统一**都不处理**，落默认 `void`。
         * 使用侧的正确写法是 `-> Ptr`（§6.5 兼容形态），见 gui_widget.bs 里
         * 那五个 `widget_row_*` 访问器的记账 —— 它们正是踩了这个坑才改的。 */
        else if (n->children[i]->type == AST_BLOCK) bi = i;
    }
    current_fn_ret_bs = rt_bs;
    current_fn_ret_is_view = rt_bs && is_view_type(rt_bs);
    if (strcmp(fn, "main") == 0) { rt = "int"; out_append(g_no_arena ? "int main(int __bscc_argc, char **__bscc_argv) {\n_bscc_set_args(__bscc_argc, __bscc_argv);\nsignal(SIGPIPE, SIG_IGN);\nsrand((unsigned int)((unsigned long)time(NULL) ^ ((unsigned long)getpid() << 16)));\n" : "int main(int __bscc_argc, char **__bscc_argv) {\n_bscc_set_args(__bscc_argc, __bscc_argv);\nhub_arena_init();\nsignal(SIGPIPE, SIG_IGN);\nsrand((unsigned int)((unsigned long)time(NULL) ^ ((unsigned long)getpid() << 16)));\n"); }
    else if (current_fn_ret_is_view) {
        /* view 类型返回值：void + __ret_0 参数，与 forward declaration 一致 */
        const char *ct = bs_type_to_c(rt_bs);
        out_format("void %s(%s* __ret_0", bscc_mangle(fn), ct);
        if (fn_params_count(n) > 0) out_append(", ");
        gen_param_list(n);
        out_append(") {\n");
    }
    else {
        out_format("%s %s", rt, bscc_mangle(fn)); out_append("("); gen_param_list(n); out_append(") {\n");
    }
    out_level++;
    /* 对于 view 类型的参数，用 #define 将别名映射到指针解引用 */
    view_param_count = 0;
    for (int j = 1; j < n->child_count; j++) {
        if (n->children[j]->type != AST_PARAM) continue;
        const char *pt_bs = NULL;
        const char *pn = NULL;
        for (int k = 0; k < n->children[j]->child_count; k++) {
            if (n->children[j]->children[k]->type == AST_TYPE_NAME) { pt_bs = n->children[j]->children[k]->token.lexeme; }
            else if (n->children[j]->children[k]->type == AST_TYPE_PTR && n->children[j]->children[k]->child_count >= 1 && n->children[j]->children[k]->children[0]->type == AST_TYPE_NAME) { pt_bs = n->children[j]->children[k]->children[0]->token.lexeme; }
            else if (n->children[j]->children[k]->type == AST_IDENT_EXPR) { pn = n->children[j]->children[k]->token.lexeme; }
        }
        if (pn && pt_bs && is_view_type(pt_bs)) {
            /* 检查参数是否已经是 *ViewType（指针到 view），不需要 #define */
            int is_ptr_param = 0;
            for (int k3 = 0; k3 < n->children[j]->child_count; k3++) {
                ASTNode *ch3 = n->children[j]->children[k3];
                if (ch3->type == AST_TYPE_PTR || ch3->type == AST_BORROW_TYPE) { is_ptr_param = 1; break; }
            }
            if (is_ptr_param) {
                /* *WaitGroup → C: WaitGroup* wg，已经是指针，无需 #define */
                continue;
            }
            /* 检查参数名是否与 view 类型的字段名冲突 */
            int conflicts = view_has_field(&sem_ctx->view_table, pt_bs, pn);
            /* 也检查是否与其他 view 参数的字段名冲突 */
            if (!conflicts) {
                for (int j2 = 1; j2 < n->child_count; j2++) {
                    if (j2 == j || n->children[j2]->type != AST_PARAM) continue;
                    const char *pt2 = NULL;
                    for (int k2 = 0; k2 < n->children[j2]->child_count; k2++) {
                        if (n->children[j2]->children[k2]->type == AST_TYPE_NAME) pt2 = n->children[j2]->children[k2]->token.lexeme;
                        else if (n->children[j2]->children[k2]->type == AST_TYPE_PTR && n->children[j2]->children[k2]->child_count >= 1 && n->children[j2]->children[k2]->children[0]->type == AST_TYPE_NAME) pt2 = n->children[j2]->children[k2]->children[0]->token.lexeme;
                    }
                    if (pt2 && is_view_type(pt2) && view_has_field(&sem_ctx->view_table, pt2, pn)) { conflicts = 1; break; }
                }
            }
            if (1) {
                /* 创建局部变量 + 写回模式，使 mut 参数的修改能传播回调用方 */
                const char *ct = bs_type_to_c(pt_bs);
                out_format("#define __bscc_%s (*%s__p)\n", pn, pn);
                out_format("%s %s = __bscc_%s;\n", ct, pn, pn);
            }
            if (view_param_count < 32) { view_param_names[view_param_count++] = pn; }
        }
    }
    if (bi >= 0) { if (gen_fn_body(n->children[bi], rt) < 0) { out_level--; return -1; } }
    for (int u = 0; u < view_param_count; u++) {
        const char *pn = view_param_names[u];
        out_format("#undef __bscc_%s\n", pn);
                out_format("*%s__p = %s;\n", pn, pn);
    }
    out_level--; out_indent(); out_append("}\n\n");
    current_fn_ret_bs = NULL; current_fn_ret_is_view = 0;
    return 0;
}

static int gen_when_stmt(ASTNode *n) {
    if (n->child_count < 2) return -1;
    size_t stmt_start = out_size;
    out_indent(); out_append("if ("); gen_expr(n->children[0]); out_append(") {\n");
    pre_insert_at(stmt_start);
    out_level++;
    sal_push();
    if (n->children[1]->type == AST_BLOCK) gen_stmt(n->children[1]);
    else if (n->children[1]->type == AST_RETURN_STMT || n->children[1]->type == AST_BREAK_STMT || n->children[1]->type == AST_CONTINUE_STMT || n->children[1]->type == AST_TRAP_STMT) { out_indent(); gen_stmt(n->children[1]); }
    else { out_indent(); gen_expr(n->children[1]); out_append(";\n"); }
    sal_pop();
    out_level--; out_indent(); out_append("}");
    for (int i = 2; i < n->child_count; i++) {
        if (n->children[i]->type == AST_WHEN_STMT) {
            /* 递归处理嵌套的 else when 分支 */
            gen_when_stmt(n->children[i]);
        } else if (i + 1 < n->child_count && n->children[i + 1]->type == AST_BLOCK) {
            /* else if (cond): body 在 i+1 */
            out_append(" else if ("); gen_expr(n->children[i]); pre_insert_at(stmt_start); out_append(") {\n");
            out_level++;
            sal_push();
            gen_stmt(n->children[i + 1]);
            sal_pop();
            out_level--;
            out_indent(); out_append("}"); i++;
        } else if (n->children[i]->type == AST_BLOCK) {
            /* else: body 在 i */
            pre_insert_at(stmt_start);
            out_append(" else {\n"); out_level++;
            sal_push();
            gen_stmt(n->children[i]);
            sal_pop();
            out_level--; out_indent(); out_append("}");
        }
    }
    out_append("\n"); return 0;
}

static int gen_loop(ASTNode *n) { out_indent(); out_append("for (;;) {\n"); out_level++; sal_push(); if (n->child_count > 0) gen_stmt(n->children[0]); sal_pop(); out_level--; out_indent(); out_append("}\n"); return 0; }
static int gen_break(void) { out_indent(); out_append("break;\n"); return 0; }
static int gen_continue(void) { out_indent(); out_append("continue;\n"); return 0; }
/* 在任何 return 处，先把 mut view 参数的修改写回调用方。
 * 原因：函数结尾处虽有 *pn__p = pn 的写回逻辑，但函数体内部的
 * return 语句会提前退出，绕过那段 epilogue，导致 mut view 参数的
 * 修改（如 CompilerContext.pos）对调用方不可见，进而造成死循环。 */
static void gen_view_param_writeback(void) {
    for (int u = 0; u < view_param_count; u++) {
        const char *pn = view_param_names[u];
        out_indent();
        out_append("*"); out_append(pn); out_append("__p = "); out_append(pn); out_append(";\n");
    }
}
static int gen_return(ASTNode *n) {
    size_t stmt_start = out_size;
    out_indent();
    /* SAL: 如果返回值是 owned string, 从跟踪中移除（防止双重释放） */
    int ret_var_owned = 0;
    const char *ret_var = NULL;
    if (n->child_count > 0 && n->children[0]->type == AST_IDENT_EXPR) {
        ret_var = n->children[0]->token.lexeme;
        if (sal_is_owned(ret_var)) { ret_var_owned = 1; sal_remove(ret_var); }
    }
    if (current_fn_ret_is_view && n->child_count > 0) {
        ASTNode *ret_expr = n->children[0];
        if (ret_expr->type == AST_CALL_EXPR && ret_expr->type_annotation && is_view_type(ret_expr->type_annotation)) {
            const char *saved_target = view_ret_target;
            int saved_ref = view_ret_target_ref;
            view_ret_target = "__ret_0";
            view_ret_target_ref = 0;
            gen_expr(ret_expr);
            view_ret_target = saved_target;
            view_ret_target_ref = saved_ref;
            pre_insert_at(stmt_start);
            out_append(";\n");
            sal_pop_gen_free();
            gen_view_param_writeback();
            out_indent(); out_append("return;\n");
        } else {
            /* 先写回 mut view 参数，再赋值返回值，避免两者别名时（__ret_0 与 pn__p 相同）
             * 参数回写覆盖返回值。返回值（修改值）最后生效。 */
            gen_view_param_writeback();
            out_append("*__ret_0 = "); gen_expr(ret_expr);
            pre_insert_at(stmt_start);
            out_append(";\n");
            sal_pop_gen_free();
            out_indent(); out_append("return;\n");
        }
    } else {
        if (n->child_count > 0) {
            ASTNode *ret_expr = n->children[0];
            /* SAL: string 返回函数中，非 owned 的返回值必须拷贝为堆字符串，
             * 否则调用方会在作用域结束时 free() 静态字面量或借用值 */
            int wrap = 0;
            if (current_fn_ret_bs && strcmp(current_fn_ret_bs, "string") == 0 &&
                is_string_type(ret_expr->type_annotation ? ret_expr->type_annotation : expr_type(ret_expr))) {
                if (ret_expr->type == AST_IDENT_EXPR && ret_var_owned) {
                    wrap = 0; /* owned 局部变量 → 移动语义，不拷贝 */
                } else if (ret_expr->type == AST_CALL_EXPR || ret_expr->type == AST_BINARY_EXPR) {
                    wrap = 0; /* 函数调用/字符串拼接 → 已返回堆字符串 */
                } else {
                    wrap = 1; /* 字面量/借用值/参数 → 必须拷贝 */
                }
            }
            if (ret_var_owned) {
                /* Simple owned variable: free other strings, return variable */
                sal_pop_gen_free();
                gen_view_param_writeback();
                out_append("return ");
                out_append(ret_var);
                pre_insert_at(stmt_start);
                out_append(";\n");
            } else {
                /* Complex expression: save to temp to avoid SAL free before eval */
                char tmp[64];
                snprintf(tmp, sizeof(tmp), "__bs_ret_%d", tmp_counter++);
                const char *ret_type_c = current_fn_ret_bs && strlen(current_fn_ret_bs) > 0 ? 
                    bs_type_to_c(current_fn_ret_bs) : "char*";
                if (!ret_type_c || strlen(ret_type_c) == 0) ret_type_c = "char*";
                out_indent();
                out_append("{\n");
                out_level++;
                out_indent();
                out_append(ret_type_c);
                out_append(" ");
                out_append(tmp);
                out_append(" = ");
                if (wrap) out_append("hub_from_cstr(");
                gen_expr(ret_expr);
                if (wrap) out_append(")");
                out_append(";\n");
                /* 移除返回表达式中的 SAL 托管变量，防止被 sal_pop_gen_free 释放 */
                sal_remove_expr_owned(ret_expr);
                sal_pop_gen_free();
                gen_view_param_writeback();
                out_indent();
                out_append("return ");
                out_append(tmp);
                out_append(";\n");
                out_level--;
                out_indent();
                out_append("}\n");
                pre_insert_at(stmt_start);
            }
        } else {
            sal_pop_gen_free();
            gen_view_param_writeback();
            out_append("return");
            pre_insert_at(stmt_start);
            out_append(";\n");
        }
    }
    return 0;
}
static int gen_trap(ASTNode *n) { (void)n; out_indent(); out_append("abort();\n"); return 0; }
static int gen_block(ASTNode *n) { for (int i = 0; i < n->child_count; i++) gen_stmt(n->children[i]); return 0; }

static int gen_stmt(ASTNode *n) {
    if (!n) return 0;
    switch (n->type) {
        case AST_LET_STMT: return gen_let(n); case AST_ASSIGN_STMT: return gen_assign(n);
        case AST_IMPORT: return gen_import(n); case AST_CONST_DECL: return gen_const(n);
        case AST_EXTERN: return gen_extern(n); case AST_FN_DECL: return gen_fn(n);
        case AST_VIEW_DECL: return gen_view(n);
        case AST_WHEN_STMT: return gen_when_stmt(n);
        case AST_LOOP_STMT: return gen_loop(n); case AST_BREAK_STMT: return gen_break(); case AST_CONTINUE_STMT: return gen_continue();
        case AST_RETURN_STMT: return gen_return(n); case AST_TRAP_STMT: return gen_trap(n);
        case AST_BLOCK: return gen_block(n);
        case AST_BINARY_EXPR: case AST_IDENT_EXPR: case AST_LITERAL_EXPR: case AST_CALL_EXPR:
        case AST_BORROW_EXPR: case AST_TYPE_CAST:
        case AST_UNARY_EXPR: {
            /* 加花括号：C 标准不允许「标签后直接跟声明」（C23 前），
             * gcc 当扩展放行，TCC 直接报 `';' expected (got "stmt_start")`。
             * 这一处曾让「用仓库自带 tcc.exe 重建 bscc」整条路走不通。 */
            size_t stmt_start = out_size;
            out_indent(); gen_expr(n); pre_insert_at(stmt_start); out_append(";\n"); return 0;
        }
        case AST_VARIADIC: return out_append("...");
        default: return 0;
    }
}

/* 对程序子节点重排：view/extern/const 在前，fn 在后 */
static void reorder_program(ASTNode *prog) {
    if (!prog || prog->type != AST_PROGRAM || prog->child_count <= 1) return;
    ASTNode **tmp = malloc(prog->child_count * sizeof(ASTNode*));
    if (!tmp) return;
    int w = 0;
    /* v0.1.0: 表字面量等顶层 let 的初始化式可在常量位置求值，
       故 extern/const/view 一律先于 let 登记（let 内部保持原序） */
    for (int i = 0; i < prog->child_count; i++) {
        ASTNode *n = prog->children[i];
        if (!n) continue;
        if (n->type == AST_VIEW_DECL || n->type == AST_EXTERN || n->type == AST_CONST_DECL)
            tmp[w++] = n;
    }
    for (int i = 0; i < prog->child_count; i++) {
        ASTNode *n = prog->children[i];
        if (!n) continue;
        if (n->type == AST_LET_STMT)
            tmp[w++] = n;
    }
    for (int i = 0; i < prog->child_count; i++) {
        ASTNode *n = prog->children[i];
        if (!n) continue;
        if (n->type == AST_FN_DECL) {
            bool is_main = n->child_count >= 1 && n->children[0]->type == AST_IDENT_EXPR && strcmp(n->children[0]->token.lexeme, "main") == 0;
            if (!is_main) tmp[w++] = n;
        }
    }
    for (int i = 0; i < prog->child_count; i++) {
        ASTNode *n = prog->children[i];
        if (!n) continue;
        if (n->type == AST_FN_DECL) {
            bool is_main = n->child_count >= 1 && n->children[0]->type == AST_IDENT_EXPR && strcmp(n->children[0]->token.lexeme, "main") == 0;
            if (is_main) tmp[w++] = n;
        }
    }
    for (int i = 0; i < prog->child_count; i++) {
        ASTNode *n = prog->children[i];
        if (!n) continue;
        if (n->type != AST_VIEW_DECL && n->type != AST_EXTERN && n->type != AST_CONST_DECL && n->type != AST_LET_STMT && n->type != AST_FN_DECL)
            tmp[w++] = n;
    }
    memcpy(prog->children, tmp, w * sizeof(ASTNode*));
    prog->child_count = w;
    free(tmp);
}

static int gen_header(void) {
    out_append("/* Generated by ByteStream Compiler v" BSCC_VERSION " */\n");
    out_append("#include \"bscc_runtime.h\"\n\n");

    return 0;
}

/* 检查 view 是否依赖指定的类型名（含 fnptr 字段的参数/返回类型） */
static int view_depends_on(ASTNode *view, const char *type_name) {
    if (!view || view->type != AST_VIEW_DECL) return 0;
    for (int i = 1; i < view->child_count; i++) {
        if (view->children[i]->type != AST_FIELD_DECL) continue;
        for (int j = 0; j < view->children[i]->child_count; j++) {
            ASTNode *c = view->children[i]->children[j];
            if (c->type == AST_TYPE_NAME && strcmp(c->token.lexeme, type_name) == 0) return 1;
            /* fnptr 字段: 递归检查参数/返回类型中的视图依赖 */
            if (c->type == AST_TYPE_FN) {
                for (int k = 0; k < c->child_count; k++) {
                    ASTNode *sub = c->children[k];
                    if (sub && sub->type == AST_TYPE_NAME && strcmp(sub->token.lexeme, type_name) == 0) return 1;
                }
            }
        }
    }
    return 0;
}
/* 前向声明：先输出 view 定义（拓扑排序），再为所有顶层 fn 生成前向声明 */
static void gen_forward_declarations(ASTNode *ast) {
    if (!ast || ast->type != AST_PROGRAM) return;
    out_append("/* Type definitions */\n");
    /* 收集所有 view 节点 */
    ASTNode *views[256];
    int view_count = 0;
    for (int i = 0; i < ast->child_count && view_count < 256; i++) {
        if (ast->children[i] && ast->children[i]->type == AST_VIEW_DECL)
            views[view_count++] = ast->children[i];
    }
    /* 拓扑排序：迭代输出没有未处理依赖的 view */
    int emitted[256] = {0};
    int total_emitted = 0;
    while (total_emitted < view_count) {
        int progress = 0;
        for (int i = 0; i < view_count; i++) {
            if (emitted[i]) continue;
            /* 检查所有依赖是否已输出 */
            int blocked = 0;
            for (int j = 0; j < view_count; j++) {
                if (j == i || emitted[j]) continue;
                const char *dep_name = views[j]->children[0]->token.lexeme;
                if (view_depends_on(views[i], dep_name)) { blocked = 1; break; }
            }
            if (!blocked) {
                gen_view(views[i]);
                emitted[i] = 1;
                total_emitted++;
                progress = 1;
            }
        }
        if (!progress) {
            /* 循环依赖或未知类型，按原顺序输出剩余 */
            for (int i = 0; i < view_count; i++) {
                if (!emitted[i]) { gen_view(views[i]); emitted[i] = 1; total_emitted++; }
            }
            break;
        }
    }
    out_append("\n/* Forward declarations */\n");
    /* 去重: 记录已输出的函数名，避免重复前向声明。
       ★原来是 `char declared_names[256][MAX_TOKEN_LEN]` = **1 MB 栈帧**
       （256 × 4096）—— Windows 1 MB 栈下这一行自己就能把栈吃干。
       改成**指针数组**（256 × 8 = 2 KB）：名字本身来自
       `n->children[0]->token.lexeme`，那份存储挂在 AST 上、生命周期覆盖整个
       代码生成阶段，不需要在这里再复制一遍。语义完全等价。 */
    const char *declared_names[256];
    int declared_count = 0;
    for (int i = 0; i < ast->child_count; i++) {
        ASTNode *n = ast->children[i];
        if (!n || n->type != AST_FN_DECL || n->child_count < 1) continue;
        const char *fn_name = n->children[0]->token.lexeme;
        if (strcmp(fn_name, "main") == 0) continue;
        { Symbol *_bs = find_sym(sem_scope, fn_name); if (_bs && _bs->is_builtin) continue; }
        /* 运行时函数经由 extern 声明机制处理；语言层函数（含 hub_ 开头的模块函数）一律生成前向声明 */
        /* 去重检查 */
        int already_declared = 0;
        for (int di = 0; di < declared_count; di++) {
            if (strcmp(declared_names[di], fn_name) == 0) { already_declared = 1; break; }
        }
        if (already_declared) continue;
        if (declared_count < 256) { declared_names[declared_count] = fn_name; declared_count++; }
        /* 跳过 extern "C" 块中声明的函数，避免与 runtime header 中的 static inline 冲突 */
        int is_extern = 0;
        for (int e = 0; e < ast->child_count; e++) {
            ASTNode *en = ast->children[e];
            if (en && en->type == AST_EXTERN) {
                int start = (en->child_count > 0 && en->children[0]->type == AST_LITERAL_EXPR) ? 1 : 0;
                for (int ei = start; ei < en->child_count; ei++) {
                    if (en->children[ei]->type == AST_FN_DECL && en->children[ei]->child_count >= 1 &&
                        strcmp(en->children[ei]->children[0]->token.lexeme, fn_name) == 0) {
                        is_extern = 1; break;
                    }
                }
            }
            if (is_extern) break;
        }
        if (is_extern) continue;
        /* 提取返回类型 */
        const char *rt = "void";
        const char *rt_bs = NULL;
        for (int j = 1; j < n->child_count; j++) {
            if (n->children[j]->type == AST_TYPE_NAME) { rt_bs = n->children[j]->token.lexeme; rt = bs_type_to_c(rt_bs); break; }
        }
        int ret_is_view = rt_bs && is_view_type(rt_bs);
        if (ret_is_view) {
            const char *ct = bs_type_to_c(rt_bs);
            out_format("void %s(%s* __ret_0", bscc_mangle(fn_name), ct);
            if (fn_params_count(n) > 0) out_append(", ");
            gen_param_list(n);
            out_append(");\n");
        } else {
            out_format("%s %s", rt, bscc_mangle(fn_name));
            out_append("(");
            gen_param_list(n);
            out_append(");\n");
        }
    }
    out_append("\n");
}

/* ================================================================
 * 常量折叠 — 编译期计算常量表达式
 * ================================================================ */
static int is_const_literal(ASTNode *n) {
    return n->type == AST_LITERAL_EXPR;
}
static long long fold_binary(long long a, long long b, const char *op) {
    if (strcmp(op, "+") == 0) return a + b;
    if (strcmp(op, "-") == 0) return a - b;
    if (strcmp(op, "*") == 0) return a * b;
    if (strcmp(op, "/") == 0) return b != 0 ? a / b : 0;
    if (strcmp(op, "%") == 0) return b != 0 ? a % b : 0;
    if (strcmp(op, "<<") == 0) return a << b;
    if (strcmp(op, ">>") == 0) return a >> b;
    if (strcmp(op, "&") == 0) return a & b;
    if (strcmp(op, "|") == 0) return a | b;
    if (strcmp(op, "^") == 0) return a ^ b;
    if (strcmp(op, "<") == 0) return a < b;
    if (strcmp(op, ">") == 0) return a > b;
    if (strcmp(op, "<=") == 0) return a <= b;
    if (strcmp(op, ">=") == 0) return a >= b;
    if (strcmp(op, "==") == 0) return a == b;
    if (strcmp(op, "!=") == 0) return a != b;
    if (strcmp(op, "&&") == 0) return a && b;
    if (strcmp(op, "||") == 0) return a || b;
    return 0;
}
static void constant_fold_expr(ASTNode *n) {
    if (!n) return;
    for (int i = 0; i < n->child_count; i++)
        constant_fold_expr(n->children[i]);
    if (n->type == AST_BINARY_EXPR && n->child_count >= 2) {
        ASTNode *l = n->children[0], *r = n->children[1];
        if (is_const_literal(l) && is_const_literal(r) &&
            l->token.type == TOK_INTEGER && r->token.type == TOK_INTEGER) {
            long long lv = l->token.value.int_val;
            long long rv = r->token.value.int_val;
            long long res = fold_binary(lv, rv, n->token.lexeme);
            n->type = AST_LITERAL_EXPR;
            n->token.type = TOK_INTEGER;
            n->token.value.int_val = res;
            { char fbuf[32]; snprintf(fbuf, sizeof fbuf, "%lld", res); n->token.lexeme = lexeme_intern(fbuf); }
        }
    }
    if (n->type == AST_UNARY_EXPR && n->child_count >= 1) {
        ASTNode *c = n->children[0];
        if (is_const_literal(c) && c->token.type == TOK_INTEGER && strcmp(n->token.lexeme, "-") == 0) {
            n->token.type = TOK_INTEGER;
            n->token.value.int_val = -c->token.value.int_val;
            { char fbuf[32]; snprintf(fbuf, sizeof fbuf, "%lld", n->token.value.int_val); n->token.lexeme = lexeme_intern(fbuf); }
            n->type = AST_LITERAL_EXPR;
        }
    }
}
static void constant_fold(ASTNode *ast) {
    for (int i = 0; i < ast->child_count; i++)
        constant_fold_expr(ast->children[i]);
}

/* ================================================================
 * 死代码消除 — 移除不可达语句
 * ================================================================ */
static int is_terminal_stmt(ASTNode *n) {
    return n->type == AST_RETURN_STMT || n->type == AST_BREAK_STMT ||
           n->type == AST_CONTINUE_STMT || n->type == AST_TRAP_STMT;
}
static void dce_block(ASTNode *block) {
    if (!block || block->child_count == 0) return;
    int reached_terminal = 0;
    int wi = 0;
    for (int i = 0; i < block->child_count; i++) {
        ASTNode *c = block->children[i];
        if (reached_terminal) {
            ast_free(c);
            continue;
        }
        if (is_terminal_stmt(c)) reached_terminal = 1;
        block->children[wi++] = c;
    }
    block->child_count = wi;
}
static void dce_pass(ASTNode *n) {
    if (!n) return;
    for (int i = 0; i < n->child_count; i++)
        dce_pass(n->children[i]);
    if (n->type == AST_BLOCK) dce_block(n);
}
static void dead_code_elim(ASTNode *ast) {
    for (int i = 0; i < ast->child_count; i++)
        dce_pass(ast->children[i]);
}

int codegen_generate(CompilerContext *ctx, ASTNode *ast) {
    reorder_program(ast);
    out_level = 0;
    if (out_init() != 0) { bscc_error(ctx, 0, 0, "无法初始化代码生成缓冲区"); return -1; }
    sal_init();
    gen_header();
    gen_forward_declarations(ast);
    if (ast && ast->type == AST_PROGRAM) for (int i = 0; i < ast->child_count; i++) {
        if (ast->children[i] && ast->children[i]->type == AST_VIEW_DECL) continue;
        gen_stmt(ast->children[i]);
    }
    if (ctx->c_output) free(ctx->c_output);
    ctx->c_output = out_buf;
    out_buf = NULL; out_size = 0; out_cap = 0;
    if (ctx->dump_ast) printf("=== 生成的C代码 ===\n%s\n", ctx->c_output);
    return 0;
}
/* 三个外部工具路径：默认一律走 PATH 上的裸命令名（tcc / gcc），不写死任何
   主机绝对路径 —— 非标准前缀安装（~/.local、/opt、conda、nix）下
   /usr/bin/tcc 这类路径根本不存在。Windows 的 libtcc 用仓库自带那份。
   全部可被 BSCC_TCC / BSCC_GCC / BSCC_TCC_LIB 环境变量覆盖，环境变量优先。 */
#ifndef TCC_PATH
/* 默认走 PATH 上的裸命令名（不再写死 /usr/bin/tcc）。BSCC_TCC 环境变量优先。 */
#define TCC_PATH getenv("BSCC_TCC") ? getenv("BSCC_TCC") : "tcc"
#endif
#ifndef GCC_PATH
/* 同上：默认走 PATH，不再写死 /usr/bin/gcc。BSCC_GCC 环境变量优先。 */
#define GCC_PATH getenv("BSCC_GCC") ? getenv("BSCC_GCC") : "gcc"
#endif
/* ★TCC_LIB 默认值：Windows 侧仍在用（下方 gcc 后端命令与 EXE 归档供给两处引用；
 *   Linux 侧 EXE 模式已改由 find_libtcc_archive() 现搜，不再读这个宏 —— 写死
 *   发行版多架构路径换一家就失效）。bin/<name>.json 的 libtcc_static 字段可覆盖
 *   两者（见 compile_with_tcc）。 */
#ifndef TCC_LIB
#ifdef _WIN32
#define TCC_LIB getenv("BSCC_TCC_LIB") ? getenv("BSCC_TCC_LIB") : "tcc/libtcc/libtcc.a"
#else
/* Linux 不再写死某个发行版的多架构路径（/usr/lib/x86_64-linux-gnu 换一家即失效）；
 * EXE 模式由 find_libtcc_archive() 现搜，这里默认空串，仅作 BSCC_TCC_LIB 覆盖入口。 */
#define TCC_LIB getenv("BSCC_TCC_LIB") ? getenv("BSCC_TCC_LIB") : ""
#endif
#endif
#ifndef TMP_DIR
#define TMP_DIR getenv("TMPDIR") ? getenv("TMPDIR") : (getenv("TEMP") ? getenv("TEMP") : "/tmp")
#endif

typedef enum { BACKEND_TCC, BACKEND_GCC } BackendType;

/* ================================================================
 * C 代码 → 可执行文件（libtcc 内存编译）
 * ================================================================ */

static char* create_temp(const char *pre, const char *suf);
static char* create_temp_at(const char *dir, const char *pre, const char *suf);
static int write_temp(const char *fn, const char *c);
static void remove_temp(const char *fn);
static int exec_compiler(const char *cf, const char *of, BackendType backend, const char *cc_path, char **err);

static char* create_temp_at(const char *dir, const char *pre, const char *suf) {
    char t[1024];
#ifdef _WIN32
    /* ★**XXXXXX 必须在模板末尾**：`_mktemp`/`_mktemp_s` 的契约是
       「把模板**结尾**的 6 个 X 换成唯一串」，X 后面不允许再有字符。
       原先写成 "%s_XXXXXX%s"（suf 跟在 X 之后，如 `_XXXXXX.exe`），
       在 Linux 的 mkstemps 下没问题（它本来就支持后缀），在 Windows CRT
       下**模板非法、直接返回 NULL**。
       后果是整条 --run 链最阴的一环：
         create_temp() 返回 NULL → `--run` 静默回退到 TCC **内存模式**
         → 该模式在 Windows 上 segfault（本文件上方注释早就写着
         「编译到临时文件再执行，避免 TCC 内存模式 segfault」，可回退分支
         恰恰又把它请了回来）→ 退出码 0xC0000005，看起来像生成代码崩了。
       正确做法：先在不带后缀的模板上取唯一名，再把后缀接到末尾。 */
    char base[1024];
    snprintf(base, sizeof(base), "%s/%s_XXXXXX", dir, pre);
    /* `_mktemp_s` 是 **MSVC 才有的安全版**（带缓冲区长度参数）；MinGW 只提供
       `_mktemp`。两者语义相同（就地把末尾 XXXXXX 替换成随机串、返回模板指针），
       所以按编译器分派 —— 只留 _mktemp_s 则 MinGW 下隐式声明（返回 int 当
       char* 用），只留 _mktemp 则 MSVC 下告警 C4996。 */
#ifdef _MSC_VER
    if (_mktemp_s(base, sizeof(base)) != 0) return NULL;
#else
    if (!_mktemp(base)) return NULL;
#endif
    snprintf(t, sizeof(t), "%s%s", base, suf);   /* 唯一名已定，再补后缀 */
#else
    snprintf(t, sizeof(t), "%s/%s_XXXXXX%s", dir, pre, suf);
    int fd = mkstemps(t, strlen(suf)); if (fd == -1) return NULL; close(fd);
#endif
    return strdup(t);
}

static char* create_temp(const char *pre, const char *suf) {
#ifdef _WIN32
    char tmpdir[256] = "";
    DWORD len = GetTempPathA(sizeof(tmpdir), tmpdir);
    if (len == 0) snprintf(tmpdir, sizeof(tmpdir), ".");
    return create_temp_at(tmpdir, pre, suf);
#else
    /* ★TMPDIR/TEMP 可以被设成一个**根本不存在**的目录（tests/compiler_robustness.sh
       第 8 条就是这么钉的，见 §320 / D-20）。此时不能一路失败到「--run 用不了」：
       -o 模式早已把临时件落在输出目录旁边，--run 也该有兜底。
       顺序：调用方指定的 TMP_DIR → /tmp → 当前目录（必然可写，否则源码都读不到）。 */
    char *t = create_temp_at(TMP_DIR, pre, suf);
    if (!t) t = create_temp_at("/tmp", pre, suf);
    if (!t) t = create_temp_at(".", pre, suf);
    return t;
#endif
}

/* 输出路径 → 所在目录（无分隔符则当前目录）。
 * ★为什么需要它：Windows 上有些机器的安全软件会拦**原生进程**写 `%TEMP%`
 * （实测 MinGW 程序 `fopen(%TEMP%/x)` 回 EACCES=13，§320）。EXE 模式的临时
 * 文件因此一律落在**输出文件旁边**——那里必然可写（否则产物本就写不出），
 * 且不依赖杀软对 %TEMP% 的心情。`bscc --run` 没有 -o 时 out 是「源文件名.out」，
 * 目录即当前目录。 */
static void bscc_out_dir(const char *path, char *buf, size_t n) {
    snprintf(buf, n, "%s", path ? path : "");
    char *slash = bscc_last_sep(buf);
    if (slash) *slash = '\0';
    else snprintf(buf, n, ".");
}

static int write_temp(const char *fn, const char *c) {
    FILE *f = fopen(fn, "wb");
    if (!f) return -1;
    /* fputs 进缓冲区成功不代表落盘；fclose 的 flush 失败必须一道报出来。
     * 旧版两个返回值都吞掉，磁盘满时把截断的临时 C 交给外部编译器。 */
    int bad = (fputs(c, f) == EOF);
    if (fclose(f) != 0) bad = 1;
    return bad ? -1 : 0;
}
static void remove_temp(const char *fn) { if (fn) unlink(fn); }


static int file_exists(const char *path) {
#ifdef _WIN32
    return _access(path, 0) == 0;
#else
    return access(path, F_OK) == 0;
#endif
}

static int exec_compiler(const char *cf, const char *of, BackendType backend, const char *cc_path, char **err) {
    const char *compiler;
    if (backend == BACKEND_GCC) {
        compiler = (cc_path && cc_path[0]) ? cc_path : GCC_PATH;
    } else {
        compiler = TCC_PATH;
    }
    /* 运行时头文件目录必须绝对定位：旧参数写死 `-Icompiler`，而仓里的目录
     * 早已叫 `bootcompiler/` —— 从别处调用时生成的 C 连 bscc_runtime.h 都找不到。
     * -Wno-error=incompatible-pointer-types：runtime 里 FileHandle(char*) 与
     * FILE* 是有意的类型双关，gcc 14 默认 C23 会把它当错误。 */
    char inc_dir[1280];
    int inc_n = snprintf(inc_dir, sizeof(inc_dir), "%s/bootcompiler", bscc_bin_dir);
    if (inc_n <= 0 || (size_t)inc_n >= sizeof(inc_dir)) {
        if (err) *err = strdup("include 路径过长");
        return -1;
    }
#ifdef _WIN32
    /* Linux 那串 `-lm -ltcc -ldl` 在 Windows 上**两条都不成立**：
       - `-ldl` 不存在（Windows 没有 libdl，动态加载走 LoadLibrary）；
       - `-ltcc` 要求 libtcc 装在链接器默认搜索路径里，而仓库自带的是
         tcc/libtcc/libtcc.a —— 直接给**全路径**（TCC_LIB）最省事，也顺带
         绕开 MinGW 的 `-l` 搜索顺序问题。
       ★zlib 已从构建链移除（2026-12-29）：本仓 C 运行时/生成 C 无任何
       zlib API 或类型引用，`-lz` 与 `#include <zlib.h>` 都是历史残留。 */
     /* 生成的 C 代码 `#include "bscc_runtime.h"`，该头在 **bootcompiler/** 下。
        原来这里写 `-Icompiler`：**目录名少了个 boot，而且是相对 cwd 的** ——
        只要在不在项目根调用、或目录名不叫 compiler，这条后端必然失败。
        改成用项目根拼绝对路径，顺带把目录名改对（inc_dir 由函数顶部声明并填充）。 */
    char cmd[1536];
    if (backend == BACKEND_GCC)
        snprintf(cmd, sizeof(cmd), "\"%s\" -O2 -I\"%s\" -o \"%s\" \"%s\" \"%s\" -lm", compiler, inc_dir, of, cf, TCC_LIB);
    else
        snprintf(cmd, sizeof(cmd), "\"%s\" -I\"%s\" -o \"%s\" \"%s\" \"%s\" -lm", compiler, inc_dir, of, cf, TCC_LIB);
    STARTUPINFOA si = {0}; si.cb = sizeof(si);
    PROCESS_INFORMATION pi = {0};
    if (!CreateProcessA(NULL, cmd, NULL, NULL, FALSE, 0, NULL, NULL, &si, &pi)) {
        /* OOM 时保持 NULL：调用方 free(NULL) 安全，打印走「未知原因」。
         * 旧版把静态字面量塞进 *err 又在调用点 free(err) ⇒ 非法 free。 */
        if (err) *err = strdup("CreateProcess失败");
        return -1;
    }
    WaitForSingleObject(pi.hProcess, INFINITE);
    DWORD ec; GetExitCodeProcess(pi.hProcess, &ec);
    CloseHandle(pi.hProcess); CloseHandle(pi.hThread);
    if (ec == 0) return 0;
    if (err) *err = strdup("编译失败");
    return -1;
#else
    pid_t pid = fork();
    if (pid == -1) { if (err) *err = strdup("fork失败"); return -1; }
    if (pid == 0) {
        /* 同 Windows 分支：`-Icompiler` 名字错、且依赖 cwd，改为绝对路径 */
        char inc_dir[1280];
        snprintf(inc_dir, sizeof(inc_dir), "%s/bootcompiler", bscc_bin_dir);
        if (backend == BACKEND_GCC) {
            char *a[] = {(char*)compiler, "-O2", "-w", "-Wno-error=incompatible-pointer-types", "-I", inc_dir,
                         "-o", (char*)of, (char*)cf, "-lm", "-ltcc", "-ldl", "-lpthread", NULL};
            execvp(compiler, a);
        } else {
            char *a[] = {(char*)compiler, "-I", inc_dir, "-o", (char*)of, (char*)cf,
                         "-lm", "-ltcc", "-ldl", "-lpthread", NULL};
            execvp(compiler, a);
        }
        fprintf(stderr, "无法执行编译器\n"); exit(127);
    }
    int st; waitpid(pid, &st, 0);
    if (WIFEXITED(st)) { int e = WEXITSTATUS(st); if (e == 0) return 0; if (err) *err = strdup("编译失败"); return -1; }
    if (err) *err = strdup("编译器异常终止");
    return -1;
#endif
}
/* libtcc 的 sysinclude 目录由编译期的 CONFIG_TCCDIR 决定。部分发行版
 * （如 Debian 的 libtcc-dev）只装库、不装 tcc 二进制/头目录，于是
 * tcc_new() 之后连 <stddef.h> 都找不到（实测：安装 libtcc-dev 而没装
 * tcc 时，任何 BS 程序都死在 `include file 'stddef.h' not found`）。
 * 按常见安装位置探测一次；找不到就沿用 libtcc 的编译内置路径。 */
static void tcc_set_runtime_path(TCCState *s) {
    /* 环境变量优先：BSCC_TCC_RUNTIME 直接指定 tcc 运行时目录（含 include/），
     * 其次由 BSCC_TCC_LIB 所在目录推 —— 自建 tcc 装在非标准前缀时不写死路径。
     * 两者都没有才回落到下面这张发行版候选表。 */
    const char *env_rt = getenv("BSCC_TCC_RUNTIME");
    if (env_rt && env_rt[0] && access(env_rt, R_OK) == 0) {
        char p0[512];
        int n0 = snprintf(p0, sizeof(p0), "%s/include/stddef.h", env_rt);
        if (n0 > 0 && (size_t)n0 < sizeof(p0) && access(p0, R_OK) == 0) {
            tcc_set_lib_path(s, env_rt);
            return;
        }
    }
    const char *env_lib = getenv("BSCC_TCC_LIB");
    if (env_lib && env_lib[0]) {
        char rt[512];
        const char *slash = strrchr(env_lib, '/');
        if (slash && (size_t)(slash - env_lib) + 5 < sizeof(rt)) {
            int k = (int)(slash - env_lib);
            memcpy(rt, env_lib, (size_t)k);
            rt[k] = 0;
            strncat(rt, "/tcc", sizeof(rt) - strlen(rt) - 1);
            char p1[512];
            int n1 = snprintf(p1, sizeof(p1), "%s/include/stddef.h", rt);
            if (n1 > 0 && (size_t)n1 < sizeof(p1) && access(p1, R_OK) == 0) {
                tcc_set_lib_path(s, rt);
                return;
            }
        }
    }
    const char *cands[] = {
        "/usr/lib/tcc",
        "/usr/lib/x86_64-linux-gnu/tcc",
        "/usr/lib/aarch64-linux-gnu/tcc",
        "/usr/lib/arm-linux-gnueabihf/tcc",
        "/usr/lib64/tcc",
        "/usr/local/lib/tcc",
        "/usr/local/lib64/tcc",
        NULL
    };
    for (int i = 0; cands[i]; i++) {
        char p[512];
        int n = snprintf(p, sizeof(p), "%s/include/stddef.h", cands[i]);
        if (n > 0 && (size_t)n < sizeof(p) && access(p, R_OK) == 0) {
            tcc_set_lib_path(s, cands[i]);
            return;
        }
    }
}

/* libtcc 静态归档的位置随发行版而变（Debian 多架构目录 / Arch /usr/lib /
 * Fedora /usr/lib64）。只用于「产物里可能调用 tcc_* API」的那一组符号；
 * 普通程序不需要它，所以找不到就跳过，而不是拿一个不存在的路径让链接失败。 */
static const char *find_libtcc_archive(void) {
    /* 先认显式环境变量 —— 自建 tcc 装在非标准前缀（如 ~/.local）时，下面那张
     * 发行版路径表一条都命中不了，EXE 模式于是拿不到归档、任何引用 tcc_* 的程序
     * 都链接失败。BSCC_TCC_LIB 直接给归档路径；LIBTCC_DIR 给安装前缀，按
     * <prefix>/lib/libtcc.a 找。两者都没有才落回候选表。 */
    static char env_buf[1024];
    const char *env_lib = getenv("BSCC_TCC_LIB");
    if (env_lib && env_lib[0] && access(env_lib, R_OK) == 0) return env_lib;
    const char *env_dir = getenv("LIBTCC_DIR");
    if (env_dir && env_dir[0]) {
        int n = snprintf(env_buf, sizeof(env_buf), "%s/lib/libtcc.a", env_dir);
        if (n > 0 && (size_t)n < sizeof(env_buf) && access(env_buf, R_OK) == 0) return env_buf;
    }
    const char *cands[] = {
        "/usr/lib/x86_64-linux-gnu/libtcc.a",
        "/usr/lib/aarch64-linux-gnu/libtcc.a",
        "/usr/lib/arm-linux-gnueabihf/libtcc.a",
        "/usr/lib/libtcc.a",
        "/usr/lib64/libtcc.a",
        "/usr/local/lib/libtcc.a",
        "/usr/local/lib64/libtcc.a",
        NULL
    };
    for (int i = 0; cands[i]; i++) {
        if (access(cands[i], R_OK) == 0) return cands[i];
    }
    return NULL;
}

/* TCC 编译: 内存编译 + 写入可执行文件 或 直接执行 */
static int compile_with_tcc(CompilerContext *ctx, const char *c_code, const char *output) {
    TCCState *s = tcc_new();
    if (!s) { bscc_error(ctx, 0, 0, "无法初始化 TCC 状态"); return -1; }

#ifdef _WIN32
    /* ---- Windows: 必须显式告诉 libtcc **系统头与运行时库在哪** ----
     * Linux 上 libtcc 靠编译期写死的 CONFIG_TCCDIR（如 /usr/lib/tcc）找到
     * stdio.h 与 libtcc1.a，所以这里**什么都不写也能过**。Windows 上那个
     * 路径不存在，libtcc 于是在「当前目录 + 几个默认值」里找不到系统头，
     * 症状是每个 --run 都死在同一句：
     *     bscc_runtime.h:19: error: include file 'stdio.h' not found
     * —— 注意它**不是**找不到 bscc_runtime.h（下面那步已把它加上了），
     *   是 bscc_runtime.h **自己** include 的 stdio.h 找不到。
     * 本仓自带了一整棵 TCC 运行时树：tcc/include/*.h（MinGW 系统头）、
     * tcc/lib/libtcc1-64.a + kernel32/msvcrt/user32/gdi32.def。这正是
     * CONFIG_TCCDIR 该指向的那棵树，用项目根（bscc_bin_dir）拼出来指过去。
     *
     * ★**顺序是关键**：`tcc_set_output_type` 内部才会按当时的 lib path
     *   去 ExpandSysIncludePath，把 `<TCCDIR>/include` 塞进系统头搜索表。
     *   所以必须在**它之前**调用 set_lib_path —— 放在后面看似更自然
     *   （和别的一起设置），实测却**完全无效**：路径设对了，sysinclude
     *   表里仍是旧默认值，症状与没设一模一样。下面还额外显式
     *   add_sysinclude_path 一次作双保险：libtcc 的初始化顺序不该被我们
     *   的调用顺序决定，两条路都铺上。 */
    char tcc_dir[1280] = "";
    {
        int n = snprintf(tcc_dir, sizeof(tcc_dir), "%s/tcc", bscc_bin_dir);
        if (n > 0 && (size_t)n < sizeof(tcc_dir)) {
            tcc_set_lib_path(s, tcc_dir);
        } else {
            tcc_dir[0] = '\0';
            fprintf(stderr, "[E0018] TCC 运行时路径过长被截断 (bin_dir 长度 %zu)，请缩短安装路径\n", strlen(bscc_bin_dir));
        }
    }
#else
    /* Linux：libtcc 默认靠编译期 CONFIG_TCCDIR（如 /usr/lib/tcc）找系统头与
     * libtcc1.a，但该路径在 Ubuntu 24.04 等多架构发行版上并不存在（实际装在
     * /usr/lib/x86_64-linux-gnu/tcc），症状是任何编译都死在
     * `include file 'stddef.h' not found` / 链不到 libtcc1.a，只能靠手工
     * `ln -sfn /usr/lib/x86_64-linux-gnu/tcc /usr/lib/tcc` 绕过。
     * tcc_set_runtime_path()（下方定义）按 BSCC_TCC_RUNTIME → BSCC_TCC_LIB
     * 所在目录 → 发行版候选表的顺序探测并 tcc_set_lib_path()，候选表含各
     * 多架构路径，探测不到就什么都不设、回落到 CONFIG_TCCDIR 原行为。
     * 它只调 tcc_set_lib_path（发行版/自带 libtcc 都有此 API，无符号冲突），
     * 且必须在 tcc_set_output_type 之前调用（后者按当时 lib path 展开系统头
     * 搜索表，见上方 Windows 段注释）。 */
    tcc_set_runtime_path(s);
    /* 本地版对应的 Windows 段（set_lib_path + 双保险 sysinclude）见 #ifdef _WIN32。
     *
     * ★自建 tcc（LIBTCC_DIR / BSCC_TCC_LIB）的 libtcc.h：bscc_runtime.h 的 JIT 封装
     *   （受 BSCC_NO_JIT 控制）要它，装在 <prefix>/include，不在任何默认搜索路径里 ——
     *   不加这一条，用非标准前缀 tcc 构建任何 .bs 都会死在
     *   `include file 'libtcc.h' not found`（与 Windows 段的 sysinclude 是同一件事）。 */
    {
        char inc[1280];
        const char *env_dir = getenv("LIBTCC_DIR");
        if (env_dir && env_dir[0]) {
            int n = snprintf(inc, sizeof(inc), "%s/include", env_dir);
            if (n > 0 && (size_t)n < sizeof(inc)) tcc_add_include_path(s, inc);
        }
        const char *env_lib = getenv("BSCC_TCC_LIB");
        if (env_lib && env_lib[0]) {
            const char *slash = strrchr(env_lib, '/');
            if (slash && (slash - env_lib) > 0) {
                int k = (int)(slash - env_lib);
                if ((size_t)k + 11 < sizeof(inc)) {
                    memcpy(inc, env_lib, (size_t)k);
                    inc[k] = 0;
                    strncat(inc, "/../include", sizeof(inc) - strlen(inc) - 1);
                    tcc_add_include_path(s, inc);
                }
            }
        }
    }
#endif

    /* 写文件用 EXE 模式，直接执行用 MEMORY 模式 */
    tcc_set_output_type(s, (output && strlen(output) > 0) ? TCC_OUTPUT_EXE : TCC_OUTPUT_MEMORY);
    /* 生成的 C 代码语义已由编译器校验, 关闭 C 层指针转换警告噪音 */
    tcc_set_options(s, "-w");
    /* bscc_runtime.h 与 stb_truetype.h 都在 compiler/ 下 — 使用绝对路径确保 TCC 可靠解析 */
    {
        char inc_path[1280];
        int n = snprintf(inc_path, sizeof(inc_path), "%s/bootcompiler", bscc_bin_dir);
        if (n > 0 && (size_t)n < sizeof(inc_path)) {
            tcc_add_include_path(s, inc_path);
        } else {
            fprintf(stderr, "[E0018] 编译器 include 路径过长被截断 (bin_dir 长度 %zu)，请缩短安装路径\n", strlen(bscc_bin_dir));
        }
    }
#ifdef _WIN32
    /* 双保险：显式把 `<TCCDIR>/include` 加进系统头搜索路径（见上面顺序说明） */
    if (tcc_dir[0]) {
        char sys_inc[1280];
        int n = snprintf(sys_inc, sizeof(sys_inc), "%s/include", tcc_dir);
        if (n > 0 && (size_t)n < sizeof(sys_inc)) tcc_add_sysinclude_path(s, sys_inc);
        /* libtcc.h：bscc_runtime.h 的 JIT 封装（第 2191 行，受 BSCC_NO_JIT
           控制）要它。Linux 上它装在 /usr/include（-ltcc 的配套头），Windows
           上只在仓库 tcc/libtcc/ 里有一份，不在任何默认搜索路径中 ——
           不加这条，任何 --run 都会死在 `include file 'libtcc.h' not found`。 */
        n = snprintf(sys_inc, sizeof(sys_inc), "%s/libtcc", tcc_dir);
        if (n > 0 && (size_t)n < sizeof(sys_inc)) tcc_add_include_path(s, sys_inc);
    }
#endif

    if (tcc_compile_string(s, c_code) < 0) {
        tcc_delete(s);
        return -1;
    }

    /* 先编译，后添加库文件（TCC 链接器按需解析符号）。
     *
     * 两种输出模式要的东西**不同**（bug.md §78.4）—— 症状从
     * 「undefined symbol」翻成「defined twice」量的就是这一刀：
     *   EXE（tcc_output_file 落盘真 ELF）：libtcc 的**代码**必须进那个可执行文件，
     *       所以要 tcc_add_file(libtcc.a)。这一条给的是**目标码**。
     *   MEMORY（JIT 进程内跑）：**不要**那个归档。归档成员一旦被拉进来，libtcc 会
     *       发现 tcc_new 既被 tcc_add_symbol 登记过、又在归档里，于是报
     *       `tcc: error: 'tcc_new' defined twice`。
     *       正确形状是把**宿主自己那份**的函数地址按符号登记进去。
     * 路径可由 bin/<name>.json 的 libtcc_static 覆盖（空 = 用本机默认）；
     * 那个字段此前**从未被读过**，而路径是写死的（§78.2）。 */
#ifdef _WIN32
    /* Windows 的 TCC 链接需要的是**系统导入库**，不是 -lm/-ldl/-lpthread
     * —— 后三个在 Windows 上根本不存在（libm 并入 CRT、没有 libdl、
     * 线程在 kernel32）。仓库 tcc/lib/ 下正好备了四个 .def：
     * kernel32 / msvcrt / user32 / gdi32。前两个是 CRT 与内核，
     * 后两个是 bscc_runtime.h 的 GUI 段（BeginPaint / CreateWindowExA …）
     * 要的 —— 少任何一个，链接期就报一串
     * `tcc: error: undefined symbol 'BeginPaint'`。 */
    tcc_add_library(s, "kernel32");
    tcc_add_library(s, "msvcrt");
    tcc_add_library(s, "user32");
    tcc_add_library(s, "gdi32");
    /* ws2_32：socket/bind/connect/send/recv/htons… 全在这里。
     * 仓库 tcc/lib 原本只有四个 .def（kernel32/msvcrt/user32/gdi32），
     * 缺这一个时 **bsagent 构建不出来**（它 import hub_agent 的网络层），
     * 症状是一串 `undefined symbol 'htons' / 'socket' / 'bind' …`。
     * 该 .def 由 `tcc -impdef C:\Windows\System32\ws2_32.dll -o …` 生成，
     * 不是手抄的导出表 —— 手抄必漏，且换系统版本就失配。 */
    tcc_add_library(s, "ws2_32");
#else
    tcc_add_library(s, "m");
    tcc_add_library(s, "dl");
    tcc_add_library(s, "pthread");
#endif
    if (output && strlen(output) > 0) {
        /* EXE：要目标码。
         * 取用顺序：bin/<name>.json 的 libtcc_static > TCC_LIB 宏（按平台分叉）。
         * ★原来这里的默认值是**写死的** `/usr/lib/x86_64-linux-gnu/libtcc.a`
         * —— 那是某**一个** Debian/Ubuntu 发行版的路径：换发行版（Fedora 的
         * /usr/lib64、Alpine 的 /usr/lib、Arch 的 /usr/lib）立刻失效，换平台
         * （Windows）更不用说。而上面 TCC_LIB 宏**早就存在、也早就分过平台**，
         * 只是这里没取它 —— 配置项写在两处、只有一处生效，正是本仓反复记的
         * 那一族毛病。这里改为直接取 TCC_LIB。 */
        char tcc_lib_buf[1024];
#ifdef _WIN32
        const char *tcc_lib = TCC_LIB;
        /* 是否由配置显式指定了「真静态库」——决定走归档还是走 .def（见下） */
        int config_static_given = 0;
#else
        /* Linux：现搜 libtcc 归档（写死发行版多架构路径换一家就失效）；
         * 找不到为 NULL，下方按空判跳过 —— 普通程序不引用 tcc_*，
         * 加一个不存在的归档反而会让所有 EXE 编译失败。 */
        const char *tcc_lib = find_libtcc_archive();
#endif
        if (bscc_config_str("libtcc_static", tcc_lib_buf, sizeof(tcc_lib_buf)) && tcc_lib_buf[0]) {
            tcc_lib = tcc_lib_buf;
#ifdef _WIN32
            config_static_given = 1;
#endif
        }
        /* ★相对路径必须**相对项目根**解析，不能依赖 cwd：
         * Windows 的默认值 TCC_LIB="tcc/libtcc/libtcc.a" 是相对写法，
         * 而 bscc 完全可以在任意目录被调用（`bscc ../x.bs --run`）。
         * 靠 cwd 命中只在那一个目录下成立 —— 换个目录就变 undefined。
         * 上面所有 include/lib 路径都是用 bscc_bin_dir 拼的绝对路径，
         * 唯独这一条漏了。绝对路径（`/…` 或 `C:…`）原样放行。 */
        char tcc_lib_abs[1400];
        /* find_libtcc_archive() 在 Linux 找不到归档时返回 NULL；注释承诺
         * 「下方按空判跳过」，但这一行在空判之前就读了 tcc_lib[0] ⇒ SIGSEGV。 */
        int is_abs = tcc_lib ? (tcc_lib[0] == '/' || tcc_lib[0] == '\\'
#ifdef _WIN32
                      || (tcc_lib[0] && tcc_lib[1] == ':')
#endif
                      ) : 0;
        if (!is_abs && tcc_lib && bscc_bin_dir[0]) {
            int an = snprintf(tcc_lib_abs, sizeof(tcc_lib_abs), "%s/%s", bscc_bin_dir, tcc_lib);
            if (an > 0 && (size_t)an < sizeof(tcc_lib_abs)) tcc_lib = tcc_lib_abs;
        }
#ifdef _WIN32
        /* ★Windows：GNU 导入库 `libtcc.a` TCC **不认**，报
         *     E:/…/tcc/libtcc/libtcc.a: error: invalid object file
         * 随后是一串 `undefined symbol 'tcc_new'` …（12 个 libtcc API）。
         * 后果不是「JIT 不可用」那么轻 —— 任何调用 hub_tcc_* 的 BS 程序在
         * EXE 模式下都解不出这些符号，而 **bshost 自己就调用它们**，于是
         * 「用 bscc 构建 bshost」这条引导链在 Windows 上直接断掉。
         *
         * TCC 自己的导入格式是 `.def`。仓库正好带了 tcc/libtcc/libtcc.def
         * （内容即 `LIBRARY libtcc.dll` + `EXPORTS tcc_*`）。实测用它链接：
         * 产物 2 KB、导入表里是 `libtcc.dll`、运行正常。
         * 因此 Windows 下**优先 .def**；只有配置里显式给了 libtcc_static
         * （真静态库）时才走归档那条路 —— 那才是「不依赖 dll」的正确形态，
         * 见 Makefile 顶部的说明。 */
        if (config_static_given) {
            tcc_add_file(s, tcc_lib);
        } else {
            char def_path[1400];
            int dn = snprintf(def_path, sizeof(def_path), "%s/tcc/libtcc/libtcc.def", bscc_bin_dir);
            if (dn > 0 && (size_t)dn < sizeof(def_path) && bscc_file_exists(def_path)) {
                tcc_add_file(s, def_path);
            } else {
                tcc_add_file(s, tcc_lib);
            }
        }
#else
        if (tcc_lib) tcc_add_file(s, tcc_lib);
#endif
    } else {
        /* MEMORY：要符号，不要归档（见上）。修法与理由见 bug.md §78.1：
         * 宿主静态链接 libtcc 且产物被 strip，动态符号表里一个 tcc_* 都没有
         * （实测 `nm -D bin/bshost | grep -c tcc` = 0），libtcc 自己的 relocate
         * 用 dlsym 找不到 tcc_new；而 tcc_add_file 也救不了自引用（要解的正是
         * libtcc 自己的 API，静态归档按「当前未解引用符号」拉成员，拉不出来）。
         * 症状：任何调用 hub_tcc_* 的 BS 程序在 --run 下立刻死在那一步
         * （tcc: error: undefined symbol 'tcc_new'）。
         * 顺带消掉「进程里两份 libtcc」这件更糟的事：全进程只有一份 libtcc 状态。
         * 只登记这 12 个（= bscc_runtime.h 里裸调用的 libtcc 函数全体，见那里
         * 那条可复算的取法）—— 另外 hub_tcc_call_main /
         * hub_tcc_call_entry 两个包装，名字里带 "tcc_" 容易被 grep 认成 libtcc API，
         * 它们其实是**纯 BS 侧**助手（直接调函数指针），libtcc.h 里根本没有这两个（§78.3）。 */
        tcc_add_symbol(s, "tcc_new", (void *)tcc_new);
        tcc_add_symbol(s, "tcc_delete", (void *)tcc_delete);
        /* hub_tcc_new 的 Windows 分支调用它；漏登记时 --run 的 JIT 产物
         * 会报 undefined symbol 'tcc_set_lib_path'（见 bscc_runtime.h 同处）。 */
        tcc_add_symbol(s, "tcc_set_lib_path", (void *)tcc_set_lib_path);
        tcc_add_symbol(s, "tcc_set_output_type", (void *)tcc_set_output_type);
        tcc_add_symbol(s, "tcc_set_options", (void *)tcc_set_options);
        tcc_add_symbol(s, "tcc_add_include_path", (void *)tcc_add_include_path);
        tcc_add_symbol(s, "tcc_compile_string", (void *)tcc_compile_string);
        tcc_add_symbol(s, "tcc_relocate", (void *)tcc_relocate);
        tcc_add_symbol(s, "tcc_get_symbol", (void *)tcc_get_symbol);
        tcc_add_symbol(s, "tcc_output_file", (void *)tcc_output_file);
        tcc_add_symbol(s, "tcc_add_file", (void *)tcc_add_file);
        tcc_add_symbol(s, "tcc_add_library", (void *)tcc_add_library);
        /* tcc_add_symbol 自己也要登记：hub_tcc_register_api 展开后引用它，
         * 于是它是被编译程序的一个未解引用符号（§78.5）。 */
        tcc_add_symbol(s, "tcc_add_symbol", (void *)tcc_add_symbol);
    }

    /* 有输出路径: 写入可执行文件 */
    if (output && strlen(output) > 0) {
        if (tcc_output_file(s, output) < 0) {
            tcc_delete(s);
            return -1;
        }
        tcc_delete(s);
        return 0;
    }

    /* 无输出路径: relocate 后直接执行 main */
    if (tcc_relocate(s, TCC_RELOCATE_AUTO) < 0) {
        tcc_delete(s);
        return -1;
    }

    void *main_ptr = tcc_get_symbol(s, "main");
    if (!main_ptr) {
        tcc_delete(s);
        bscc_error(ctx, 0, 0, "[E0015] 未找到 main 函数: 程序入口必须定义 fn main() -> I32");
        return -1;
    }

    int argc = 1;
    char *argv[] = { "bscc", NULL };
    ((int(*)(int, char**))main_ptr)(argc, argv);

    tcc_delete(s);
    return 0;
}

#ifdef _WIN32
/* ---- D-20：Windows 上把「调 libtcc」搬进子进程 ----
 * 仓内 libtcc.dll / libtcc.a（0.9.27，2017-12-17）在 `tcc_compile_string`
 * **报错时不是返回负值，而是在 DLL 内崩溃**。最小探针（只有 tcc_new /
 * set_lib_path / set_output_type / compile_string 四步，C 串 `int 1 = 1;`）
 * 打完 `<string>:1: error: identifier expected` 就 SIGSEGV；gdb 回溯落在
 * `tcc_error → _setjmpex → RtlRaiseStatus`。静态归档同样崩（probe3）。
 * 也就是说「编译失败」在 Windows 上没有干净返回路径，bscc 会连带 rc=139 死，
 * tcc 的真错误被埋在崩溃下面（D-20 的原症状）。
 *
 * 修法：EXE 模式（--run 与 -o 都走它）不在本进程内调 libtcc，而是
 *   ① 把生成的 C 落到临时 .c；
 *   ② CreateProcess 起**自己**的隐藏档 `--tcc-child-c <cfile> <out>`；
 *   ③ 等退出、取退出码。子进程崩了只是子进程：tcc 的错误原文经**继承的
 *      stderr** 原样透出，父进程再补一句「libtcc 在报错路径上崩溃」并回 -1。
 * 为什么不用 SEH 包：MinGW GCC 不支持 `__try/__except`（实测编译期就报
 *   `expected ';' before '{'`），而 vectored/UnhandledException 回调只能观察、
 *   不能恢复执行。
 * 代价：一次进程创建 + 一份临时 C，换来「编译失败可诊断」。 */
static int compile_via_tcc_child(const char *c_code, const char *output) {
    /* 临时 C 放在**输出文件所在目录**：那里必然可写（否则产物本就写不出），
     * 且不依赖 %TEMP% —— 本机杀软拦原生进程写 %TEMP%（§320），
     * 用 %TEMP% 会让 `bscc x.bs -o out.exe` 这种本不需要临时文件的操作也失败。 */
    char cdir[1280];
    bscc_out_dir(output, cdir, sizeof(cdir));
    char *cf = create_temp_at(cdir, "bscc_tccchild", ".c");
    if (!cf) {
        fprintf(stderr, "bscc: 无法创建 libtcc 子进程用的临时 C 文件（输出目录不可写: %s）\n", cdir);
        return -1;
    }
    if (write_temp(cf, c_code) != 0) {
        fprintf(stderr, "bscc: 临时 C 写入失败: %s\n", cf);
        remove_temp(cf); free(cf); return -1;
    }

    /* ★bscc_bin_dir 是**项目根**（resolve_bin_dir 会把 bin/ 上移一级，见那里），
     * 可执行件在 <root>/bin 下 —— 写成 `<root>/bscc.exe` 会 FILE_NOT_FOUND。 */
    char self[1400];
    snprintf(self, sizeof(self), "%s/bin/bscc.exe", bscc_bin_dir);
    if (!bscc_file_exists(self)) snprintf(self, sizeof(self), "%s/bin/bscc", bscc_bin_dir);

    char cmd[4096];
    snprintf(cmd, sizeof(cmd), "\"%s\" --tcc-child-c \"%s\" \"%s\"",
             self, cf, (output && output[0]) ? output : "");

    /* 子进程要看得见父进程的 std 句柄，否则 tcc 的原文丢失，只剩崩溃。 */
    HANDLE h_in = GetStdHandle(STD_INPUT_HANDLE);
    HANDLE h_out = GetStdHandle(STD_OUTPUT_HANDLE);
    HANDLE h_err = GetStdHandle(STD_ERROR_HANDLE);
    HANDLE hs[3] = { h_in, h_out, h_err };
    for (int i = 0; i < 3; i++) {
        if (hs[i] && hs[i] != INVALID_HANDLE_VALUE)
            SetHandleInformation(hs[i], HANDLE_FLAG_INHERIT, HANDLE_FLAG_INHERIT);
    }

    STARTUPINFOA si; memset(&si, 0, sizeof(si)); si.cb = sizeof(si);
    si.dwFlags = STARTF_USESTDHANDLES;
    si.hStdInput = h_in; si.hStdOutput = h_out; si.hStdError = h_err;
    PROCESS_INFORMATION pi; memset(&pi, 0, sizeof(pi));
    if (!CreateProcessA(NULL, cmd, NULL, NULL, TRUE, 0, NULL, NULL, &si, &pi)) {
        fprintf(stderr, "bscc: 无法拉起 libtcc 子进程（GetLastError=%lu）\n", (unsigned long)GetLastError());
        remove_temp(cf); free(cf);
        return -1;
    }
    WaitForSingleObject(pi.hProcess, INFINITE);
    DWORD ec = 1;
    if (!GetExitCodeProcess(pi.hProcess, &ec)) ec = 1;
    CloseHandle(pi.hProcess); CloseHandle(pi.hThread);
    remove_temp(cf); free(cf);

    if (ec == 0) return 0;
    /* 崩溃码（0xC0000005 等）与普通非零要分开说：前者是 libtcc 的缺陷，
     * 后者是它给出了正常判决。混成一句会让排查又跑偏（正是 D-20 要避免的）。 */
    if (ec >= 0x80000000u || ec >= 128)
        fprintf(stderr, "bscc: libtcc 在编译失败路径上崩溃（子进程退出码 %lu，已知缺陷 D-20）；上面 tcc 的原文才是真错误\n",
                (unsigned long)ec);
    else
        fprintf(stderr, "bscc: libtcc 编译失败（子进程退出码 %lu）\n", (unsigned long)ec);
    return -1;
}
#endif

static int compile_c_to_exe(CompilerContext *ctx, const char *c_code, const char *output, BackendType backend) {
    if (!c_code) { bscc_error(ctx, 0, 0, "无效的输入参数"); return -1; }

    /* --backend gcc/cc 此前是**死选项**：main 里照收不误，这里却 `(void)backend`
     * 一律走 libtcc —— 用户以为换了编译器，实际一个字节都没换。
     * 现在 EXE 模式真的调外部编译器；MEMORY 模式（--run 的兜底路径）仍走
     * libtcc，因为「进程内执行」没有等价物。 */
    if (backend == BACKEND_GCC && output && output[0]) {
        /* 临时 C 落**输出目录**而非 %TEMP%：本机杀软拦原生进程写 %TEMP%（§320）时，
         * 旧写法建不出临时文件 ⇒ 打印「退回内置 libtcc」——用户明明指定了
         * `--backend gcc`，却被静默换成另一个编译器。放输出旁边就没这回事。
         * （旧写法还会先印一句「警告: 无法创建临时文件，退回内置 libtcc」，
         *  用户以为自己选的后端生效了——那句话本身就是假信息。） */
        char cdir[1280];
        bscc_out_dir(output, cdir, sizeof(cdir));
        char *cf = create_temp_at(cdir, "bscc_c", ".c");
        if (cf && write_temp(cf, c_code) == 0) {
            char *err = NULL;
            int r = exec_compiler(cf, output, backend, ctx->cc_path, &err);
            remove_temp(cf);
            free(cf);
            if (r != 0) {
                bscc_error(ctx, 0, 0, "外部编译器失败: %s（可用 --cc 指定编译器，或去掉 --backend 使用内置 libtcc）",
                           err ? err : "未知原因");
                free(err);  /* err 只在 strdup 成功时非 NULL，见 exec_compiler */
            }
            return r;
        }
        free(cf);
        if (!ctx->quiet) fprintf(stderr, "警告: 无法创建临时文件，退回内置 libtcc\n");
    }

#ifdef _WIN32
    /* EXE 模式（--run / -o）在 Windows 上必须走子进程：libtcc 报错时在 DLL 内
     * 崩溃，本进程直接调就跟着死（D-20，实测 rc=139）。见 compile_via_tcc_child。
     * MEMORY 模式（无 output）在 CLI 上不可达 —— --run 一定给输出路径，
     * 临时目录不可写时早已如实报错、不回退内存模式。 */
    if (output && output[0]) return compile_via_tcc_child(c_code, output);
#endif
    /* 默认路径：libtcc 进程内编译（写文件或直接执行），不产生缓存文件 */
    return compile_with_tcc(ctx, c_code, output);
}

/* ================================================================
 * 编译器核心 API
 * ================================================================ */




#define PROGRESS(...) do { if (ctx->json_errors) fprintf(stderr, __VA_ARGS__); else if (!ctx->quiet) printf(__VA_ARGS__); } while(0)

int bscc_compile(CompilerContext *ctx, const char *filename) {
    /* 库入口也要自守：调用方漏传源文件名时给诊断，而不是 strdup(NULL) 崩掉 */
    if (!ctx || !filename) { if (ctx) bscc_error(ctx, 0, 0, "缺少输入源文件"); return 1; }
    ctx->filename = strdup(filename);
    if (!ctx->filename) return 1;
    ctx->source = bscc_read_file(filename);
    if (!ctx->source) { bscc_error(ctx, 0, 0, "无法读取文件: %s", filename); return 1; }
    ctx->source_len = (int)strlen(ctx->source); PROGRESS("📖 读取源文件: %zu 字节\n🔤 词法分析...\n", strlen(ctx->source));
    if (lexer_init(ctx) != 0) { bscc_error(ctx, 0, 0, "词法分析器初始化失败"); return 1; }
    /* 主源文件节点需带 source_file，嵌套 import 才能相对各自文件目录解析 */
    current_source_file = intern_source_file(ctx->filename);
    PROGRESS("🌳 语法分析...\n"); ASTNode *ast = parser_parse(ctx); registry_add_ast(ast); if (!ast) { bscc_error(ctx, 0, 0, "语法分析失败"); return 1; }
    if (ctx->dump_ast) { PROGRESS("\n=== AST 结构 ===\n"); ast_dump_node(ast, 0, stdout); PROGRESS("\n"); }

    /* 提取 base_dir 并合并导入 */
    char *base_dir = NULL;
    char *last_slash = bscc_last_sep(filename);
    if (last_slash) {
        base_dir = malloc(last_slash - filename + 1);
        if (!base_dir) return 1;
        memcpy(base_dir, filename, last_slash - filename);
        base_dir[last_slash - filename] = '\0';
    }
    /* 自动导入 runtime.bs 中的运行时声明 */
    {
        char rt_dir[1024];
        snprintf(rt_dir, sizeof(rt_dir), "%s", bscc_bin_dir);
        char rt_path[1280];
        int rn = snprintf(rt_path, sizeof(rt_path), "%s/bootcompiler/runtime.bs", rt_dir);
        if (rn <= 0 || (size_t)rn >= sizeof(rt_path) || !bscc_file_exists(rt_path)) {
            char *parent = bscc_last_sep(rt_dir);
            if (parent && parent != rt_dir) {
                *parent = '\0';
                snprintf(rt_path, sizeof(rt_path), "%s/bootcompiler/runtime.bs", rt_dir);
            }
        }
        if (bscc_file_exists(rt_path)) {
            char *rt_src = bscc_read_file(rt_path);
            if (rt_src) {
                /* ★必须上堆：CompilerContext 内嵌 ViewTable（1024 × ViewType，
                 *   每个 ViewType 又带 64 个 ViewField）≈ **2.1 MB**。原先这里是
                 *   栈上 `{0}`，而本函数自己的栈帧也不小 —— 在 2–3 MB 栈的进程里
                 *   （Windows 主线程默认只有 1 MB）**任何一次编译**都会在进入
                 *   runtime.bs 解析时 SIGSEGV，与输入内容无关。
                 *   分配失败也只是少了 runtime 声明，不值得崩。 */
                CompilerContext *rt_ctx = calloc(1, sizeof(CompilerContext));
                if (!rt_ctx) {
                    fprintf(stderr, "警告: 内存不足，跳过 runtime.bs 声明注册\n");
                    free(rt_src);
                } else {
                    rt_ctx->source = rt_src;
                    rt_ctx->source_len = (int)strlen(rt_src);
                    rt_ctx->filename = strdup(rt_path);
                    rt_ctx->quiet = ctx->quiet;
                    rt_ctx->json_errors = ctx->json_errors;
                    ParserState rt_saved = save_parser_state();
                    current_source_file = intern_source_file(rt_path);
                    parser_ctx = rt_ctx;
                    lexer_init(rt_ctx);
                    current_token = lexer_next_token(rt_ctx);
                    peek_token = lexer_next_token(rt_ctx);
                    while (check_token(TOK_NEWLINE)) { next_token(); if (check_token(TOK_EOF)) break; }
                    ASTNode *rt_ast = new_ast_node(AST_PROGRAM, current_token);
                    while (!check_token(TOK_EOF)) {
                        ASTNode *s = parse_stmt();
                        if (s) add_child(rt_ast, s); else next_token();
                        while (check_token(TOK_NEWLINE)) next_token();
                    }
                    restore_parser_state(rt_saved);
                    current_source_file = intern_source_file(ctx->filename);
                    int n_rt = rt_ast->child_count;
                    if (n_rt > 0) {
                        for (int j = 0; j < n_rt; j++) {
                            ASTNode *rtn = rt_ast->children[j];
                            /* 将运行时声明的函数注册为 builtin 符号，避免代码生成阶段重复生成 extern */
                            if (rtn->type == AST_EXTERN) {
                                int rstart = (rtn->child_count > 0 && rtn->children[0]->type == AST_LITERAL_EXPR) ? 1 : 0;
                                for (int ri = rstart; ri < rtn->child_count; ri++) {
                                    ASTNode *rfn = rtn->children[ri];
                                    if (rfn->type == AST_FN_DECL && rfn->child_count >= 1) {
                                        const char *rn = rfn->children[0]->token.lexeme;
                                        /* sem_scope 在语义分析阶段才创建；语法阶段为 NULL 时跳过注册，
                                         * 运行时声明节点已挂到主 AST，语义阶段会正常建立符号 */
                                        if (sem_scope && !find_sym(sem_scope, rn)) {
                                            const char *rrt = "Void";
                                            for (int rj = 1; rj < rfn->child_count; rj++) {
                                                if (rfn->children[rj]->type == AST_TYPE_NAME) { rrt = rfn->children[rj]->token.lexeme; break; }
                                            }
                                            add_sym(sem_scope, rn, SYM_FUNCTION, rrt, 0, 0);
                                            Symbol *rfs = find_sym(sem_scope, rn);
                                            if (rfs) { if (rfs->return_type) free(rfs->return_type); rfs->return_type = strdup(rrt); rfs->is_builtin = 1; rfs->param_count = 0; }
                                        }
                                    }
                                }
                            }
                            add_child(ast, rtn);
                            rt_ast->children[j] = NULL;
                        }
                    }
                    ast_free(rt_ast);
                    free(rt_src);
                    free((char*)rt_ctx->filename);
                    free(rt_ctx);
                }
            }
        }
    }
    if (merge_imports(ast, base_dir) != 0) {
        fprintf(stderr, "⚠️  导入合并出现警告\n");
    }
    free(base_dir);

    /* 解析完成，源代码不再需要，释放以减少内存占用 */
    /* 在语义分析前重排程序节点，确保 const/view/extern 在 fn 之前处理 */
    reorder_program(ast);
    free(ctx->source); ctx->source = NULL; ctx->source_len = 0;

    PROGRESS("🔍 语义分析...\n"); if (semantic_check(ctx, ast) != 0) { bscc_error(ctx, 0, 0, "语义检查失败"); ast_free(ast); return 1; }
    PROGRESS("🔧 常量折叠...\n"); constant_fold(ast);
    PROGRESS("🗑️  死代码消除...\n"); dead_code_elim(ast);
    if (ctx->check_only) {
        int ec = ctx->error_count;
        ast_free(ast);
        if (ec > 0) {
            return 1;
        }
        return 0;
    }
    PROGRESS("⚡ 代码生成...\n"); if (codegen_generate(ctx, ast) != 0) { bscc_error(ctx, 0, 0, "代码生成失败"); ast_free(ast); return 1; }
    ast_free(ast);
    if (ctx->error_count > 0) return 1;
    PROGRESS("✅ 编译完成，生成 %zu 字节C代码\n", strlen(ctx->c_output)); return 0;
}

int bscc_compile_string(CompilerContext *ctx, const char *source, const char *name) {
    if (!ctx || !source) return 1;
    ctx->source = strdup(source);
    if (!ctx->source) return 1;
    ctx->source_len = (int)strlen(ctx->source); ctx->filename = strdup(name ? name : "<string>");
    if (!ctx->filename) return 1;
    if (!ctx->lsp_mode) PROGRESS("📖 编译字符串源: %zu 字节\n🔤 词法分析...\n", strlen(ctx->source));
    if (lexer_init(ctx) != 0) { bscc_error(ctx, 0, 0, "词法分析器初始化失败"); return 1; }
    ASTNode *ast = parser_parse(ctx); registry_add_ast(ast); if (!ast) { bscc_error(ctx, 0, 0, "语法分析失败"); return 1; }
    if (ctx->dump_ast) { PROGRESS("\n=== AST 结构 ===\n"); ast_dump_node(ast, 0, stdout); PROGRESS("\n"); }
    if (semantic_check(ctx, ast) != 0) { if (!ctx->lsp_mode) ast_free(ast); return 1; }
    constant_fold(ast);
    dead_code_elim(ast);
    if (!ctx->lsp_mode) {
        if (codegen_generate(ctx, ast) != 0) { ast_free(ast); return 1; }
        ast_free(ast);
        if (ctx->error_count > 0) return 1;
        PROGRESS("✅ 编译完成，生成 %zu 字节C代码\n", strlen(ctx->c_output));
    }
    return 0;
}

CompilerContext* bscc_init(void) { return calloc(1, sizeof(CompilerContext)); }

void view_table_free(ViewTable *table);
void free_scope(SymbolTable *t);
void bscc_free(CompilerContext *ctx) { if (!ctx) return; view_table_free(&ctx->view_table); if (ctx->lsp_sym_table) { free_scope(ctx->lsp_sym_table); ctx->lsp_sym_table = NULL; } free(ctx->source); free(ctx->filename); free(ctx->c_output); free(ctx->cc_path); for (int i = 0; i < ctx->error_count; i++) free(ctx->errors[i]); free(ctx); }

/* 合并文件源码映射：把合并行号 line 映射回原单元。
   查 <fname>.srcmap（每行: 合并行<TAB>原基名<TAB>原行），命中返回 1 并写出原基名/原行。
   找不到 .srcmap 或未命中都返回 0（不标注）。用于重组后多个源文件并入同一 .bs，
   让诊断信息仍能指出“这段出错代码来自哪个原单元”。 */
static int bscc_lookup_srcmap(const char *fname, int line, char *obuf, size_t obufsz, int *orig_line) {
    if (!fname || !fname[0]) return 0;
    /* LSP 可能以 file:// URI 形式传入文件名，去掉前缀得到真实路径 */
    if (strncmp(fname, "file://", 7) == 0) fname += 7;
    char path[2048];
    snprintf(path, sizeof(path), "%s.srcmap", fname);
    FILE *f = fopen(path, "r");
    if (!f) return 0;
    char lbuf[1024];
    int found = 0;
    while (fgets(lbuf, sizeof(lbuf), f)) {
        int ml = 0; char base[512]; int ol = 0;
        if (sscanf(lbuf, "%d\t%511[^\t]\t%d", &ml, base, &ol) == 3 && ml == line) {
            snprintf(obuf, obufsz, "%s", base);
            *orig_line = ol;
            found = 1;
            break;
        }
    }
    fclose(f);
    return found;
}

void bscc_error(CompilerContext *ctx, int line, int col, const char *fmt, ...) {
    if (!ctx || ctx->error_count >= MAX_ERRORS) return;
    char buf[2048]; va_list a; va_start(a, fmt); vsnprintf(buf, sizeof(buf), fmt, a); va_end(a);
    const char *fname = current_source_file ? current_source_file : (ctx->filename ? ctx->filename : "<unknown>");
    int msglen = strlen(fname) + 32 + strlen(buf);
    /* 添加源码上下文行 */
    char context_line[1600] = "";   /* §328: 清洗最坏膨胀 3×500 ⇒ 512 不够 */
    if (ctx->source && line > 0) {
        const char *src = ctx->source;
        int current_line = 1;
        const char *line_start = src;
        while (*src && current_line < line) {
            if (*src == '\n') { current_line++; line_start = src + 1; }
            src++;
        }
        if (current_line == line) {
            const char *p = line_start;
            int ci = 0;
            while (*p && *p != '\n' && *p != '\r' && ci < 500) {
                context_line[ci++] = *p;
                p++;
            }
            ci = diag_utf8_backoff(context_line, ci);   /* 截点退回字符边界（§294） */
            ci = diag_utf8_sanitize(context_line, ci);  /* 行中坏序列 → U+FFFD（§328） */
            context_line[ci] = '\0';
        }
    }
    size_t msz = (size_t)msglen + 1024;
    char *m = malloc(msz);
    if (m) {
        int n = snprintf(m, msz, "%s:%d:%d: %s", fname, line, col, buf);
        /* 源码映射标注：合并文件行号 -> 原单元:原行（紧跟消息，CLI 与 JSON 都可见） */
        char obase[512]; int ol = 0;
        if (bscc_lookup_srcmap(fname, line, obase, sizeof(obase), &ol)) {
            n += snprintf(m + n, msz - n, " (来自 %s:%d)", obase, ol);
        }
        if (context_line[0]) {
            snprintf(m + n, msz - n, "\n  --> %s", context_line);
        }
    }
    ctx->err_line[ctx->error_count] = line;
    ctx->err_col[ctx->error_count] = col;
    ctx->errors[ctx->error_count++] = m;
}

/* 语义错误定位助手：优先使用 srcfile（AST 节点的 source_file），
   使 import 文件的错误报告能指向原始源文件，而不会误标为主文件 */
static void bscc_sem_error(CompilerContext *ctx, int line, int col, const char *srcfile, const char *fmt, ...) {
    const char *saved_src = current_source_file;
    if (srcfile) current_source_file = srcfile;
    va_list a; va_start(a, fmt);
    char buf[2048]; vsnprintf(buf, sizeof(buf), fmt, a); va_end(a);
    bscc_error(ctx, line, col, "%s", buf);
    current_source_file = saved_src;
}

/* 诊断的**规范序**（bug.md §295，缺口格 `T-TOOL-DIAG-XORDERSYNC`）。
 * 两侧架构不同：BS 侧 `lex_tokens()` 预词法整文件 ⇒ 词法错一律排在语法错之前，
 * C 侧惰性逐 token ⇒ 两者按读取顺序交错 ⇒ 同一批诊断在两个实现之间没有唯一顺序。
 * 键取 (行, 列, 消息逐字节) 升序：行/列与 `%s:%d:%d:` 里打印的是同两个数，
 * 所以「两侧消息多重集相同」蕴含「两侧排序结果逐字节相同」；对用户而言它就是
 * 从上往下读源码的顺序。★排的位置是**报告层**（`main` 里两个打印分支各自之前各调一次，
 * 而不是把循环抄进每个打印点）—— 与 BS 侧同一条理由：一条规则抄在多个出口就会漂成三个样（§295）。
 * 两侧都不动词法架构。
 * 两侧必须算出同一个全序：`strcmp` 按无符号字节比（C 标准如此），BS 侧那一半
 * 也按无符号字节比 —— 消息里有中文，有符号比出来的序不一样。 */
static int bscc_err_before(CompilerContext *ctx, int a, int b) {
    if (ctx->err_line[a] != ctx->err_line[b]) return ctx->err_line[a] < ctx->err_line[b];
    if (ctx->err_col[a] != ctx->err_col[b]) return ctx->err_col[a] < ctx->err_col[b];
    if (!ctx->errors[a] || !ctx->errors[b]) return 0;
    return strcmp(ctx->errors[a], ctx->errors[b]) < 0;
}

static void bscc_errors_canonicalize(CompilerContext *ctx) {
    int n = ctx->error_count;
    if (n <= 1) return;
    for (int i = 0; i + 1 < n; i++) {
        int m = i;
        for (int j = i + 1; j < n; j++) if (bscc_err_before(ctx, j, m)) m = j;
        if (m == i) continue;
        char *e = ctx->errors[i]; ctx->errors[i] = ctx->errors[m]; ctx->errors[m] = e;
        int l = ctx->err_line[i]; ctx->err_line[i] = ctx->err_line[m]; ctx->err_line[m] = l;
        int c = ctx->err_col[i]; ctx->err_col[i] = ctx->err_col[m]; ctx->err_col[m] = c;
    }
}

/* sizeof(Type) 源码级预展开 (与 frontend.bs sizeof_preprocess 行为一致)。
 *
 * ★只许改「代码」里的 sizeof(...)：字符串/字符字面量与注释里出现
 *   "sizeof(" 是**数据**（如 `let p6 = "sizeof(U8)"`、`# sizeof(I32)`），
 *   旧实现全文扫，把字面量内容静默改字 —— tests/fixtures/lex_edge.bs
 *   第 65 行即定向夹具，C 侧打出 `STRING 65 1` 而 BS 侧是全文
 *   `sizeof(U8)`，词法交叉因此恒红。与 BS 侧 lexcore.bs 的
 *   `ls_preprocess` 状态机逐字节同构（含转义跳过）。 */
static char *bscc_sizeof_preprocess(const char *src) {
    if (!src) return NULL;
    size_t slen = strlen(src);
    char *out = malloc(slen * 2 + 16);
    if (!out) return NULL;
    size_t w = 0, i = 0;
    int in_str = 0, in_chr = 0, in_line = 0, in_block = 0;
    while (i < slen) {
        unsigned char ci = (unsigned char)src[i];
        if (in_str || in_chr) {
            out[w++] = (char)ci; i++;
            if (ci == '\\' && i < slen) { out[w++] = src[i]; i++; }
            else if (ci == '"' && in_str) in_str = 0;
            else if (ci == '\'' && in_chr) in_chr = 0;
            continue;
        }
        if (in_line) {
            out[w++] = (char)ci; i++;
            if (ci == '\n') in_line = 0;
            continue;
        }
        if (in_block) {
            out[w++] = (char)ci; i++;
            if (ci == '*' && i < slen && src[i] == '/') { out[w++] = src[i]; i++; in_block = 0; }
            continue;
        }
        if (ci == '"') in_str = 1;
        else if (ci == '\'') in_chr = 1;
        else if (ci == '/' && i + 1 < slen && src[i + 1] == '/') in_line = 1;
        else if (ci == '/' && i + 1 < slen && src[i + 1] == '*') in_block = 1;
        if (src[i] == 's' && i + 7 <= slen && strncmp(src + i, "sizeof(", 7) == 0) {
            size_t j = i + 7; int d = 1;
            while (j < slen) {
                if (src[j] == '(') d++;
                if (src[j] == ')') { d--; if (d == 0) break; }
                j++;
            }
            if (j < slen) {
                char name_buf[32]; int nb = 0; int is_ptr = 0;
                for (size_t k = i + 7; k < j && nb < 31; k++) {
                    char kc = src[k];
                    if (kc == ' ' || kc == '\t') continue;
                    if (kc == '*') { is_ptr = 1; continue; }
                    name_buf[nb++] = kc;
                }
                name_buf[nb] = 0;
                int size = -1;
                if (!strcmp(name_buf,"I8")||!strcmp(name_buf,"U8")||!strcmp(name_buf,"Bool")||!strcmp(name_buf,"char")||!strcmp(name_buf,"bool")) size = 1;
                else if (!strcmp(name_buf,"I16")||!strcmp(name_buf,"U16")) size = 2;
                else if (!strcmp(name_buf,"I32")||!strcmp(name_buf,"U32")||!strcmp(name_buf,"F32")||!strcmp(name_buf,"int")||!strcmp(name_buf,"unsigned")||!strcmp(name_buf,"float")||!strcmp(name_buf,"uint32_t")||!strcmp(name_buf,"int32_t")) size = 4;
                else if (!strcmp(name_buf,"I64")||!strcmp(name_buf,"U64")||!strcmp(name_buf,"F64")||!strcmp(name_buf,"double")||!strcmp(name_buf,"long")||!strcmp(name_buf,"size_t")||!strcmp(name_buf,"uint64_t")||!strcmp(name_buf,"int64_t")||!strcmp(name_buf,"Ptr")||!strcmp(name_buf,"string")) size = 8;
                if (size > 0) {
                    if (is_ptr) size = 8;
                    w += snprintf(out + w, 16, "%d", size);
                    i = j + 1;
                    continue;
                }
            }
        }
        out[w++] = src[i++];
    }
    out[w] = 0;
    return out;
}

char* bscc_read_file(const char *filename) {
    FILE *f = fopen(filename, "r");
    if (f) {
#ifndef _WIN32
        /* 必须是常规文件。导入 /dev/tty 这类字符设备时 fopen 会成功、
           ftell 却返回 0，于是「读到 0 字节源码」被静默当成编译成功 ——
           而 bshost 侧 lex_all 读不出内容会报「无法读取导入文件」并退 1，
           两侧行为因此分叉（tests/bshost_failmodes.sh「导入设备文件」）。
           在读取入口统一拦掉非常规文件，交由调用方的
           「无法读取导入文件」通道报出，与 bshost 逐字节对齐。 */
        {
            struct stat st;
            if (fstat(fileno(f), &st) != 0 || !S_ISREG(st.st_mode)) { fclose(f); return NULL; }
        }
#endif
        fseek(f, 0, SEEK_END); long sz = ftell(f); fseek(f, 0, SEEK_SET);
        /* ftell 失败回 -1：不受下面的上限检查拦截，随后 fread(b,1,-1,f)
         * 会把 -1 转成 SIZE_MAX 写爆 malloc(0) 的缓冲。 */
        if (sz < 0 || sz > MAX_SOURCE_SIZE) { fclose(f); return NULL; }
        char *b = malloc(sz + 1); if (!b) { fclose(f); return NULL; }
        size_t rd = fread(b, 1, sz, f); b[rd] = '\0'; fclose(f);
        char *p = bscc_sizeof_preprocess(b); free(b); return p;
    }
    /* 尝试从项目根目录查找 */
    const char *roots[] = {"./", "../", "../../", NULL};
    for (int i = 0; roots[i]; i++) {
        char path[1024];
        snprintf(path, sizeof(path), "%s%s", roots[i], filename);
        f = fopen(path, "r");
        if (f) {
            fseek(f, 0, SEEK_END); long sz = ftell(f); fseek(f, 0, SEEK_SET);
            if (sz < 0 || sz > MAX_SOURCE_SIZE) { fclose(f); return NULL; }
            char *b = malloc(sz + 1); if (!b) { fclose(f); return NULL; }
            size_t rd = fread(b, 1, sz, f); b[rd] = '\0'; fclose(f);
        char *p = bscc_sizeof_preprocess(b); free(b); return p;
        }
    }
    return NULL;
}

/* ================================================================
 * JSON 字符串转义（用于 --json-errors 输出）
 * ================================================================ */
static char* bslsp_json_escape(const char *s) {
    if (!s) return strdup("");
    int len = strlen(s);
    int cap = len * 2 + 8;
    char *out = malloc(cap);
    if (!out) return NULL;
    int pos = 0;
    for (int i = 0; i < len; i++) {
        unsigned char c = s[i];
        if (pos + 8 > cap) { cap *= 2; char *tmp = realloc(out, cap); if (!tmp) { free(out); return NULL; } out = tmp; }
        if (c == '"') { out[pos++] = '\\'; out[pos++] = '"'; }
        else if (c == '\\') { out[pos++] = '\\'; out[pos++] = '\\'; }
        else if (c == '\n') { out[pos++] = '\\'; out[pos++] = 'n'; }
        else if (c == '\r') { out[pos++] = '\\'; out[pos++] = 'r'; }
        else if (c == '\t') { out[pos++] = '\\'; out[pos++] = 't'; }
        else if (c < 0x20) { snprintf(out + pos, 8, "\\u%04x", c); pos += 6; }
        else { out[pos++] = c; }
    }
    out[pos] = '\0';
    return out;
}

/* ================================================================
 * CLI 主入口
 * ================================================================ */
static void print_usage(const char *p) {
printf("ByteStream Compiler v%s (Language v%s)\n", BSCC_VERSION, BSCC_LANG_VERSION);
printf("用法: %s <source.bs> [选项]\n\n", p);
printf("选项:\n");
printf("  -o <file>        输出可执行文件路径 (默认: <source>.out)\n");
printf("  --emit-c <file>  仅生成 C99 代码到指定文件\n");
printf("  --dump-ast       输出抽象语法树 (AST) 到标准输出\n");
printf("  --run            编译并立即执行 (15s 超时)\n");
printf("  --no-arena       产物 main 不调 hub_arena_init (真实 malloc/free; 内存类判据的前提)\n");
printf("  --backend <type> 编译后端: tcc (默认, 内置libtcc), gcc, cc\n");
  printf("  --cc <path>      外部C编译器路径 (默认: gcc, 与 --backend cc 配合)\n");
  printf("  --check          仅检查语法和语义，不生成代码 (exit 0=ok, 1=error)\n");
  printf("  --json-errors    以JSON格式输出错误信息（便于LLM解析）\n");
  printf("  --quiet          静默模式：不打印编译进度横幅（配合 --run / --json-errors 使用）\n");
  printf("  -h, --help       显示帮助信息\n");
  printf("  -v, --version    显示版本信息\n");
  printf("\n说明: 默认使用内置 libtcc 编译，无需外部依赖。\n");
  printf("      --backend cc 或 --cc <path> 使用外部编译器。\n");
  printf("      示例: --backend cc --cc clang\n");
  printf("      --json-errors 输出JSON格式错误，供AI Agent程序化处理\n");
}

#ifndef BSCC_NO_MAIN
int main(int argc, char *argv[]) {
#ifdef _WIN32
    /* 编译器自身也走二进制输出：进度条、诊断文本、--version 都要与 Linux
       逐字节一致（tests/ 下大量门禁比 stdout/stderr 全文，CRLF 会让全红）。
       生成程序的同样处理在 bscc_runtime.h 的 _bscc_set_args() 里。 */
    _setmode(_fileno(stdout), _O_BINARY);
    _setmode(_fileno(stderr), _O_BINARY);
#endif
    atexit(bscc_teardown_atexit); /* D-04 */
    resolve_bin_dir(argv[0]);
#ifdef _WIN32
    /* 隐藏档 `--tcc-child-c <cfile> <out>`：由 compile_via_tcc_child 拉起，
     * 只调 libtcc 把 C 编成 out。它存在的唯一理由是「libtcc 报错就崩」——
     * 崩溃被关在子进程里，父进程才拿得到退出码与 tcc 原文（D-20）。
     * 这里必须**赶在**普通参数解析之前：否则 `--tcc-child-c` 会撞「未知开关」。 */
    for (int i = 1; i + 2 < argc; i++) {   /* 需要 argv[i+1]、argv[i+2] 都在界内 */
        if (strcmp(argv[i], "--tcc-child-c") != 0) continue;
        const char *cf = argv[i + 1];
        const char *co = argv[i + 2];
        CompilerContext cctx;
        memset(&cctx, 0, sizeof(cctx));
        cctx.quiet = 1;              /* 子进程不印进度条，父进程已经印过 */
        cctx.json_errors = 0;
        char *src = bscc_read_file(cf);
        if (!src) return 1;
        int r = compile_with_tcc(&cctx, src, co);
        free(src);
        return r == 0 ? 0 : 1;
    }
#endif
    if (argc < 2) { print_usage(argv[0]); return 1; }
    if (strcmp(argv[1], "-v") == 0 || strcmp(argv[1], "--version") == 0) {
        printf("ByteStream Compiler v%s (Language v%s)\n", BSCC_VERSION, BSCC_LANG_VERSION);
        return 0;
    }
    const char *filename = NULL;
    const char *output = NULL;
    const char *emit_c = NULL;
    const char *emit_tokens = NULL;
    const char *emit_ast = NULL;
    bool dump_ast = false;
    bool run = false;
    bool check_only = false;
    bool json_errors = false;
    bool quiet = false;
    BackendType backend = BACKEND_TCC;
    const char *cc_path = NULL;

    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "-o") == 0 && i + 1 < argc) {
            output = argv[++i];
        } else if (strcmp(argv[i], "--emit-c") == 0 && i + 1 < argc) {
            emit_c = argv[++i];
        } else if (strcmp(argv[i], "--emit-tokens") == 0 && i + 1 < argc) {
            emit_tokens = argv[++i];
        } else if (strcmp(argv[i], "--emit-ast") == 0 && i + 1 < argc) {
            emit_ast = argv[++i];
        } else if (strcmp(argv[i], "--dump-ast") == 0) {
            dump_ast = true;
        } else if (strcmp(argv[i], "--run") == 0) {
            run = true;
        } else if (strcmp(argv[i], "--no-arena") == 0) {
            g_no_arena = 1;
        } else if (strcmp(argv[i], "--cc") == 0 && i + 1 < argc) {
            cc_path = argv[++i];
            backend = BACKEND_GCC;
        } else if (strcmp(argv[i], "--backend") == 0 && i + 1 < argc) {
            i++;
            if (strcmp(argv[i], "gcc") == 0 || strcmp(argv[i], "cc") == 0) backend = BACKEND_GCC;
            else if (strcmp(argv[i], "tcc") == 0) backend = BACKEND_TCC;
            else { fprintf(stderr, "未知后端: %s (可选: tcc, gcc, cc)\n", argv[i]); return 1; }
        } else if (strcmp(argv[i], "--check") == 0) {
            check_only = true;
        } else if (strcmp(argv[i], "--json-errors") == 0) {
            json_errors = true;
        } else if (strcmp(argv[i], "--quiet") == 0) {
            quiet = true;
        } else if (strcmp(argv[i], "-h") == 0 || strcmp(argv[i], "--help") == 0) {
            print_usage(argv[0]); return 0;
        } else if (strcmp(argv[i], "-v") == 0 || strcmp(argv[i], "--version") == 0) {
            printf("ByteStream Compiler v%s (Language v%s)\n", BSCC_VERSION, BSCC_LANG_VERSION);
            return 0;
        } else if (argv[i][0] != '-') {
            filename = argv[i];
        } else {
            /* 未识别的开关 → 报错而不是静默忽略（与 bshost 侧 bh_unknown_switch 同规约，
               bug.md §102：未知开关被吞掉正是「选项存在但从未被消费」的温床）。 */
            fprintf(stderr, "未知开关: %s (用 --help 查看可用选项)\n", argv[i]);
            return 1;
        }
    }

    /* 有选项会"吃掉"一个路径实参（--emit-c / --emit-tokens / --emit-ast / -o），
     * 于是 `bscc --emit-c out.c` 这种漏写源文件的调用到这里 filename 仍是 NULL。
     * 此前没有这道守卫，bscc_compile 直接 strdup(NULL) ── 实测 SIGSEGV。 */
    if (!filename) {
        fprintf(stderr, "错误: 缺少输入源文件（用法: bscc <source.bs> [选项]）\n");
        print_usage(argv[0]);
        return 1;
    }

    CompilerContext *ctx = bscc_init(); if (!ctx) { fprintf(stderr, "错误: 无法初始化编译器\n"); return 1; }
    ctx->dump_ast = dump_ast;
    ctx->json_errors = json_errors;
    ctx->quiet = quiet;
    ctx->check_only = check_only;
    if (cc_path) { ctx->cc_path = strdup(cc_path); if (!ctx->cc_path) return 1; }

    /* --emit-tokens: 独立词法导出（自举 lexer.bs 交叉验证基准）。
       每行三段 TAB 分隔: 类型名 <TAB> 行号 <TAB> 词素；EOF 终止不落行。
       字符串词素 = 解码后内容（不含引号）；换行/缩进由 NEWLINE 词形承载。 */
    if (emit_tokens) {
        if (!filename) { fprintf(stderr, "--emit-tokens 需要源文件\n"); return 1; }
        ctx->source = bscc_read_file(filename);
        if (!ctx->source) { fprintf(stderr, "无法读取文件: %s\n", filename); return 1; }
        ctx->source_len = (int)strlen(ctx->source);
        lexer_init(ctx);
        FILE *tf = (strcmp(emit_tokens, "-") == 0) ? stdout : fopen(emit_tokens, "wb");
        if (!tf) { fprintf(stderr, "无法写入: %s\n", emit_tokens); return 1; }
        int rcode = 0;
        for (;;) {
            Token tk = lexer_next_token(ctx);
            if (tk.type == TOK_EOF) break;
            if (tk.type == TOK_ERROR) { rcode = 1; break; }
            /* 字符串词素打**完整**内容（`str_val`），不是 `lexeme` 的 4095
             * 诊断前缀：本导出的契约是「自举 lexer.bs 的逐字节基准」，而后者
             * 运行时按需读全文。两侧口径必须一致，否则账本里的长字段会让
             * `tests/lexer_cross.sh` 恒定红（bug.md §262）。 */
            const char *lex = (tk.type == TOK_STRING && tk.value.str_val)
                            ? tk.value.str_val : tk.lexeme;
            fprintf(tf, "%s\t%d\t%s\n", token_label(tk.type), tk.line, lex);
        }
        if (tf != stdout) fclose(tf);
        if (rcode) fprintf(stderr, "词法错误: %s:%d\n", filename, ctx->line);
        return rcode;
    }

    /* --emit-ast: 独立语法导出（自举 parser.bs 交叉验证基准）。
       仅 lex+parse 目标文件（不合并 import、不做语义），ast_dump_node 同款缩进树；
       语法错误不改写树输出，仅置退出码 1。 */
    if (emit_ast) {
        if (!filename) { fprintf(stderr, "--emit-ast 需要源文件\n"); return 1; }
        ctx->source = bscc_read_file(filename);
        if (!ctx->source) { fprintf(stderr, "无法读取文件: %s\n", filename); return 1; }
        ctx->source_len = (int)strlen(ctx->source);
        if (lexer_init(ctx) != 0) { fprintf(stderr, "词法分析器初始化失败\n"); return 1; }
        current_source_file = intern_source_file(filename);
        ASTNode *ast = parser_parse(ctx); registry_add_ast(ast);
        FILE *af = (strcmp(emit_ast, "-") == 0) ? stdout : fopen(emit_ast, "wb");
        if (!af) { fprintf(stderr, "无法写入: %s\n", emit_ast); return 1; }
        int rcode = (!ast || ctx->error_count > 0) ? 1 : 0;
        if (ast) ast_dump_node(ast, 0, af);
        if (af != stdout) fclose(af);
        if (rcode) {
            fprintf(stderr, "语法错误: %s\n", filename);
            bscc_errors_canonicalize(ctx);
            for (int i = 0; i < ctx->error_count && i < 3; i++)
                fprintf(stderr, "  %s\n", ctx->errors[i]);
        }
        return rcode;
    }

    int result = bscc_compile(ctx, filename);

    if (ctx->error_count > 0) {
        bscc_errors_canonicalize(ctx);
        if (ctx->json_errors) {
            fprintf(stdout, "{\"error_count\":%d,\"errors\":[", ctx->error_count);
            for (int i = 0; i < ctx->error_count; i++) {
                if (i > 0) fprintf(stdout, ",");
                char *e = ctx->errors[i];
                char file[256] = "", msg[2048] = "", context[512] = "";
                int line = 0, col = 0;
                if (e) {
                    char *p = e;
                    int fi = 0; while (*p && *p != ':' && fi < 255) { file[fi++] = *p; p++; } file[fi] = '\0';
                    if (*p == ':') { p++; line = atoi(p); }
                    while (*p && *p != ':') p++;
                    if (*p == ':') { p++; col = atoi(p); }
                    while (*p && *p == ' ') p++;
                    while (*p && *p != ':') p++;
                    if (*p == ':') { p++; while (*p == ' ') p++; }
                    int mi = 0;
                    while (*p && *p != '\n' && mi < 2047) { msg[mi++] = *p; p++; } msg[mi] = '\0';
                    if (*p == '\n') {
                        p++; while (*p && *p == ' ') p++;
                        int ci = 0;
                        while (*p && ci < 511) { context[ci++] = *p; p++; } context[ci] = '\0';
                    }
                }
                char *escaped_file = bslsp_json_escape(file);
                char *escaped_msg = bslsp_json_escape(msg);
                char *escaped_ctx = bslsp_json_escape(context);
                fprintf(stdout, "{\"file\":\"%s\",\"line\":%d,\"col\":%d,\"message\":\"%s\",\"context\":\"%s\"}",
                    escaped_file ? escaped_file : "", line, col,
                    escaped_msg ? escaped_msg : "",
                    escaped_ctx ? escaped_ctx : "");
                free(escaped_file); free(escaped_msg); free(escaped_ctx);
            }
            fprintf(stdout, "]}\n");
        } else {
            fprintf(stderr, "编译错误 (%d):\n", ctx->error_count);
            for (int i = 0; i < ctx->error_count; i++)
                fprintf(stderr, "  %s\n", ctx->errors[i]);
        }
    }

    if (result == 0 && !check_only) {
        /* Tier-A prelude 拼接: 纯逻辑运行时函数的 BS 实体 (header 中仅存原型)。
         * 缓存缺失时静默跳过 —— 首次自举或 prelude 尚未生成场景由 make 顺序保证。 */
        char *pre = bscc_read_file("lib/runtime/prelude.out.c");
        if (pre && ctx->c_output) {
            size_t a = strlen(ctx->c_output), b = strlen(pre);
            char *nc = (char*)malloc(a + b + 2);
            if (nc) {
                memcpy(nc, ctx->c_output, a);
                nc[a] = '\n';
                memcpy(nc + a + 1, pre, b + 1);
                free(ctx->c_output);
                ctx->c_output = nc;
            }
        }
        if (pre) free(pre);
    }

    if (result == 0 && emit_c) {
        /* ★Windows 必须二进制写：`"w"` 会把每个 `\n` 翻成 `\r\n`，而
         * bshost 侧写 C 用的是原样字节。两侧差 22000 个 CR 时，
         * `bshost_fixed_point.sh` 的「产物 C 逐字节一致」会假红 ——
         * 墙不在编译器，在 fopen 的文本模式。 */
        FILE *f = fopen(emit_c, "wb");
        /* ★2026-11-23（bug.md §408）：原先是 `if (f) { fputs(...); fclose(f); }`
         * —— **fopen 失败就什么都不做**，退出码仍是 0。实测：
         * `bscc tls13_keys.bs --emit-c /tmp/tmp.XXXX`（本机安全策略只放行工作区写，
         * §405）⇒ rc=0 而文件 **0 字节**。用户拿到一个空文件、一条成功提示都没有，
         * 这正是 §297「静默通过比报错更糟」—— 而且它同时把 `bshost_cross` 的
         * 交叉判据变成「0 vs 1」的假红（bshost 侧老实报 1）。
         * 修法：开不了要**报出来**、要**红**；写失败（fputs/fclose）同样。 */
        if (!f) {
            /* ★直接印：`ctx->errors` 那批在 7228 就已经打印完了，走 bscc_error
             * 只会把诊断**吞掉**（error_count 加了、rc 红了、用户什么都看不到）。 */
            fprintf(stderr, "编译错误 (1):\n  %s:0:0: 无法写入 C 代码文件: %s\n",
                    filename ? filename : "<string>", emit_c);
            result = 1;
        } else if (fputs(ctx->c_output, f) == EOF || fclose(f) != 0) {
            fprintf(stderr, "编译错误 (1):\n  %s:0:0: 写入 C 代码文件失败: %s\n",
                    filename ? filename : "<string>", emit_c);
            result = 1;
        } else {
            PROGRESS("C代码已生成: %s\n", emit_c);
        }
    }

    if (check_only) {
        /* --check: 只检查语法和语义，不生成任何输出 */
        result = ctx->error_count > 0 ? 1 : 0;
    } else if (result == 0 && !emit_c) {
        /* ★out_buf 必须活到本分支末尾：此前它声明在 `if (!out)` 块内，
         * 出了块 out 就是悬垂指针，随后编译成功那句 printf（以及
         * compile_with_tcc 里的 strlen）都在读一块已失效的栈内存 ——
         * ASan 实测 stack-use-after-scope。正常 -O2 碰巧还能印对，
         * 所以它一直没被看见。 */
        char out_buf[1024];
        const char *out = output;
        int out_ok = 1;
        if (!out) {
            int n = snprintf(out_buf, sizeof(out_buf), "%s.out", filename);
            if (n < 0 || (size_t)n >= sizeof(out_buf)) {
                bscc_error(ctx, 0, 0, "输出路径过长（超过 %d 字节）：请用 -o 指定输出路径", (int)sizeof(out_buf) - 1);
                out_ok = 0;
            } else {
                char *dot = strrchr(out_buf, '.');
                if (dot) strcpy(dot, ".out");
                out = out_buf;
            }
        }
        if (!out_ok) {
            result = 1;
        } else if (run) {
            if (!ctx->quiet) { printf("--- 运行输出 ---\n"); fflush(stdout); }
            /* --run: 编译到临时文件再执行，避免 TCC 内存模式 segfault。
             * ★Windows 下后缀**必须是 .exe**：TCC 的 tcc_output_file 在 Windows
             * 上**按输出文件扩展名选格式** —— `.exe` 才走 PE 可执行，`.out` 之类
             * 会落到目标文件路径。症状极具误导性：编译、链接**全部成功**，
             * 然后 CreateProcess 启动一个不是 PE 可执行的 40448 字节文件，
             * 进程以 0xC0000005(ACCESS_VIOLATION) 秒退 —— 看起来像「生成代码
             * 跑崩了」，实际是「生成的根本不是可执行文件」。
             * Linux 上 `.out` 无此问题（ELF 不看扩展名），所以照搬过来必炸。 */
#ifdef _WIN32
            /* 临时可执行也落**输出目录**（= 当前目录，除非给了 -o）：本机杀软拦
             * 原生进程写 %TEMP%（§320）时，create_temp 回 NULL ⇒ --run 直接报
             * 「无法建临时文件」，而用户什么都没做错。 */
            char rundir[1280];
            bscc_out_dir(out, rundir, sizeof(rundir));
            char *tmp_run = create_temp_at(rundir, "bscc_run", ".exe");
#else
            char *tmp_run = create_temp("bscc_run", ".out");
#endif
            if (tmp_run) {
                if (compile_c_to_exe(ctx, ctx->c_output, tmp_run, backend) == 0) {
                    /* 编译成功，执行 */
                    result = 0;
#ifdef _WIN32
                    char cmd[1024];
                    snprintf(cmd, sizeof(cmd), "\"%s\"", tmp_run);
                    STARTUPINFOA si = {0}; si.cb = sizeof(si);
                    PROCESS_INFORMATION pi = {0};
                    if (CreateProcessA(NULL, cmd, NULL, NULL, FALSE, 0, NULL, NULL, &si, &pi)) {
                        WaitForSingleObject(pi.hProcess, INFINITE);
                        /* ★必须取退出码：原写法**只 Wait 不 Get**，于是 Windows 下
                           `bscc x.bs --run` **恒返回 0** —— 被测程序 assert 失败、
                           abort、return 1，全被吞成「编译运行成功」。而 Linux 分支
                           老实取了 WEXITSTATUS。两侧行为分叉，且分叉的方向是
                           「 Windows 上永远不会红 」—— 门禁在那里是**失明的**，
                           比报错更危险。 */
                        DWORD run_ec = 1;
                        if (GetExitCodeProcess(pi.hProcess, &run_ec)) result = (int)run_ec;
                        else result = 1;
                        CloseHandle(pi.hProcess); CloseHandle(pi.hThread);
                    } else {
                        /* 起不来（临时可执行被杀软拦、路径含空格没引号…）= 运行失败，
                           不是成功。别沿用上面 `result = 0`。 */
                        result = 1;
                    }
#else
                    pid_t run_pid = fork();
                    if (run_pid == 0) {
                        execl(tmp_run, tmp_run, (char*)NULL);
                        fprintf(stderr, "无法执行: %s\n", tmp_run);
                        exit(127);
                    }
                    int run_st; waitpid(run_pid, &run_st, 0);
                    if (!WIFEXITED(run_st)) result = 1;
                    else result = WEXITSTATUS(run_st);
#endif
                } else {
                    result = 1;
                }
                remove_temp(tmp_run);
                free(tmp_run);
            } else {
                /* 旧版在这里回退到 TCC 内存模式，而本文件 :6228 明确记着该模式
                 * 在 Windows 上 segfault —— 临时目录不可写时用户看到的是
                 * 0xC0000005，看着像生成代码崩了。现在如实报「无法建临时文件」，
                 * 不再把已知会崩的分支请回来。 */
                /* 不套 E 码：E0015 在本仓已是「不可达代码 / 缺 main」的语义，
                 * 借它报临时文件失败会误导诊断族门禁的按码检索。 */
                bscc_error(ctx, 0, 0, "无法创建 --run 临时文件（检查临时目录权限/空间）；不回退到内存模式");
                result = 1;
            }
        } else {
            if (compile_c_to_exe(ctx, ctx->c_output, out, backend) == 0) {
                if (ctx->json_errors) fprintf(stderr, "编译成功: %s\n", out);
                else if (!ctx->quiet) printf("编译成功: %s\n", out);
                result = 0;
            } else {
                result = 1;
            }
        }
    }

    bscc_free(ctx);
    return result;
}
#endif

