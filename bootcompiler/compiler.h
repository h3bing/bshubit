#ifndef BSCC_COMPILER_H
#define BSCC_COMPILER_H

#define _POSIX_C_SOURCE 200809L

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdarg.h>
#include <ctype.h>
#ifndef _WIN32
#include <getopt.h>
#endif

/* 版本号单一真相（见 plans/release_readiness.md S2.3）：
 * 编译器版本与语言规范版本统一为 **0.1.0** —— 首个公开版本。
 * 改版本号时必须**同时**改：本文件、L4-domain/compiler/codegencore.bs
 * （生成的 C 头部注释）、L6-app/compiler/bs_host.bs（--version）、
 * Makefile（VER）、lang_spec.md / lang_spec.clean.md、DEPENDENCIES.md（其 §4）。 */
#define BSCC_VERSION "0.1.0"
#define BSCC_LANG_VERSION "0.1.0"

#define MAX_TOKEN_LEN 4096
/* 引导器的标识符上限：代码生成里符号名都是定长小缓冲（如 `char fnpt[512]`），
 * 把这一档抬到 lexeme 的 4096 只会把截断**挪到下游**、且下游没人报错。
 * 所以这里是**声明式上限 + 越界即编译失败**（read_ident），静默截断会把
 * 两个名字绑成同一个符号。 */
#define MAX_IDENT_LEN 128
#define MAX_STRING_LEN 4096
#define MAX_SOURCE_SIZE (10 * 1024 * 1024)
#define MAX_ERRORS 1000
#define MAX_VIEWS 1024
#define MAX_VIEW_FIELDS 64
#define MAX_SYMBOLS 65536

/* ================================================================
 * Token Types (v0.1.0)
 * ================================================================ */

typedef enum {
    TOK_INTEGER, TOK_FLOAT, TOK_STRING, TOK_BYTE_SEQ,
    TOK_BOOL, TOK_NULL,
    TOK_IDENT,
    TOK_LET, TOK_FN, TOK_VIEW, TOK_AS, TOK_WHEN, TOK_ELSE,
    TOK_MATCH, TOK_IMPORT, TOK_EXTERN, TOK_TRAP,
    TOK_TRUE, TOK_FALSE, TOK_CONST, TOK_MUT, TOK_LOOP, TOK_BREAK,
    TOK_CONTINUE, TOK_RETURN,
    TOK_SIZEOF, TOK_OFFSET_OF, TOK_STATIC_ASSERT,
    TOK_PLUS, TOK_MINUS, TOK_STAR, TOK_SLASH, TOK_PERCENT,
    TOK_EQ, TOK_NE, TOK_LT, TOK_GT, TOK_LE, TOK_GE,
    TOK_AND, TOK_OR, TOK_NOT,
    TOK_BIT_AND, TOK_BIT_OR, TOK_BIT_XOR, TOK_SHL, TOK_SHR,
    TOK_ASSIGN, TOK_COLON, TOK_AT, TOK_ARROW,
    TOK_LPAREN, TOK_RPAREN, TOK_LBRACE, TOK_RBRACE,
    TOK_LBRACKET, TOK_RBRACKET,  /* [ ] reserved for error reporting */
    TOK_COMMA, TOK_DOT, TOK_SEMICOLON, TOK_NEWLINE,
    TOK_VARIADIC, TOK_EOF, TOK_ERROR
 } TokenType;

typedef struct {
    TokenType type;
    /* lexeme 指针化（2026-12-27）：定长 4KB 内嵌使 sizeof(Token)=4120、
     * sizeof(ASTNode)=4176；204 文件导入闭包 → ~569K 节点 → 单进程
     * `--check` 峰值 2.33GB，8 路并发超出 Windows 提交上限 → arena
     * malloc 失败 → new_ast_node 返回 NULL 未检查 → SIGSEGV@0x1044。
     * 改为堆分配共享指针后 sizeof(Token)≈32B、sizeof(ASTNode)≈120B。
     * 词素在词法器出口经登记表统一回收（compiler.c lexeme_intern），
     * Token 按值拷贝只复制 8B 指针，故各读点按只读使用。 */
    const char *lexeme;
    union {
        long long int_val;
        double float_val;
        bool bool_val;
        /* TOK_STRING：**完整字面量**（堆分配，进程生命周期内不释放）。
         * `lexeme` 是截断到 MAX_TOKEN_LEN-1 的诊断前缀，只服务诊断；
         * 语义/代码生成必须用这里 —— 否则 >4095 字节的串会被静默截断
         * （2026-10-26）。 */
        char *str_val;
    } value;
    int line, col;
} Token;

typedef enum {
    AST_PROGRAM,
    AST_IMPORT, AST_EXTERN, AST_CONST_DECL,
    AST_FN_DECL, AST_VIEW_DECL,
    AST_LET_STMT, AST_ASSIGN_STMT,
    AST_WHEN_STMT, AST_LOOP_STMT,
    AST_BREAK_STMT, AST_CONTINUE_STMT, AST_RETURN_STMT, AST_TRAP_STMT,
    AST_BINARY_EXPR, AST_UNARY_EXPR, AST_CALL_EXPR,
    AST_IDENT_EXPR, AST_LITERAL_EXPR,
    AST_BLOCK,
    AST_PARAM, AST_FIELD_DECL, AST_TYPE_NAME, AST_TYPE_PTR,
    AST_BORROW_TYPE,        /* &[T] */
    AST_MATCH_EXPR, AST_MATCH_GUARD,
    AST_TYPE_CAST,     AST_MUT,
    /* v0.1.0 new */
    AST_VIEW_CONSTRUCT,     /* Point { x: 10, y: 20 } */
    AST_FIELD_ACCESS,       /* expr.field */
    AST_BORROW_EXPR,        /* &var */
    AST_DEREF_EXPR,         /* *ptr (unary) */
    AST_VARIADIC,
    /* New features: sizeof and offset_of */
    AST_SIZEOF_EXPR,
    AST_OFFSET_OF_EXPR,
    /* C99 feature: static assert */
    AST_STATIC_ASSERT,
    /* v0.2.0: unified mutability marker for const param / const view field */
    AST_CONST_MARK,
    /* v0.3.0: typed function pointer type: fn(Ptr, I32) -> I32  (view fields only) */
    AST_TYPE_FN,
    /* v0.4.0: view 内显式 union 字段组: union @ N: (规范 §7.6) */
    AST_UNION_BLOCK,
    /* v0.1.0: 静态表字面量 + countof (立项 static-table-literal) */
    AST_TABLE_TYPE,         /* [ViewName; N] 或 [ViewName; _] */
    AST_TABLE_LITERAL       /* [ ViewName {..}, ViewName {..}, ... ] */
} ASTNodeType;

typedef struct ASTNode {
    ASTNodeType type;
    Token token;
    struct ASTNode **children;
    int child_count;
    int child_capacity;
    struct ASTNode *parent;
    char *type_annotation;
    int line, col;
    char *source_file;      /* source filename (for import error attribution) */
} ASTNode;

/* ================================================================
 * View Type System (v0.1.0)
 * ================================================================ */

typedef struct {
    char *name;             /* field name */
    char *type;             /* field type */
    int offset;             /* byte offset */
    int is_const;           /* immutable field (declared with leading const) */
    int union_id;           /* 0 = 普通字段; >0 = 所属 union 组号（组内成员同 offset） */
} ViewField;

typedef struct {
    char *name;             /* view name */
    ViewField fields[MAX_VIEW_FIELDS];
    int field_count;
    int total_size;         /* max offset + field size */
    struct ASTNode *decl;   /* 首次声明节点（重复声明 E0003 判定用） */
} ViewType;

#define VIEW_HASH_SIZE 512

typedef struct {
    ViewType views[MAX_VIEWS];
    int hash[VIEW_HASH_SIZE];     /* head of chain (idx+1, 0=empty) */
    int hash_next[MAX_VIEWS];     /* next in chain (idx+1, 0=end) */
    int count;
} ViewTable;

/* ================================================================
 * Symbol Table
 * ================================================================ */

typedef enum {
    SYM_VARIABLE, SYM_FUNCTION, SYM_CONSTANT, SYM_VIEW, SYM_TYPE
} SymbolType;

typedef struct Symbol {
    char *name;
    SymbolType type;
    char *data_type;
    int param_count;
    char **param_types;
    char *return_type;
    int is_builtin;
    int is_variadic;        /* 函数是否接受可变参数 (...) */
    /* v0.1.0 new */
    int is_view;            /* is view type variable */
    int is_view_ptr;        /* is view pointer type (*ViewName) */
    int is_mut;             /* is mutable */
    int is_table;           /* v0.1.0: 静态表全局 (countof 合法实参) */
    int table_count;        /* v0.1.0: 表行数 */
    int line, col;
    struct Symbol *next;
} Symbol;
#define SYM_HASH_SIZE 4096
typedef struct SymbolTable {
    Symbol *symbols[SYM_HASH_SIZE];
    struct SymbolTable *parent;
} SymbolTable;

/* ================================================================
 * Compiler Context
 * ================================================================ */

typedef struct {
    char *source;
    int source_len;
    char *filename;
    int pos;
    int line, col;
    char *c_output;
    char *output_file;
    bool dump_ast;
    int error_count;
    char *errors[MAX_ERRORS];
    int err_line[MAX_ERRORS];     /* 与 errors[] 平行：规范序排序的键（bug.md §295） */
    int err_col[MAX_ERRORS];
    /* v0.1.0 new */
    ViewTable view_table;   /* view type table */
    /* Search paths for import resolution */
    char **search_paths;
    int search_path_count;
    int search_path_capacity;
    /* Persistent AST and symbol table (for LSP queries) */
    struct ASTNode *lsp_ast;
    struct SymbolTable *lsp_sym_table;
    char *lsp_source;
    int lsp_mode;
    int json_errors;            /* output errors as JSON (for LLM consumption) */
    int check_only;             /* only check syntax+semantics, skip codegen */
    int quiet;                  /* suppress progress banners */
    char *cc_path;              /* external C compiler path (--cc) */
    char *current_source_file;  /* current source file for error attribution (import merge) */
} CompilerContext;

/* ================================================================
 * API Functions
 * ================================================================ */

CompilerContext* bscc_init(void);
void bscc_free(CompilerContext *ctx);
int bscc_compile(CompilerContext *ctx, const char *filename);
int bscc_compile_string(CompilerContext *ctx, const char *source, const char *name);

int lexer_init(CompilerContext *ctx);
Token lexer_next_token(CompilerContext *ctx);

ASTNode* parser_parse(CompilerContext *ctx);
void ast_free(ASTNode *node);

int semantic_check(CompilerContext *ctx, ASTNode *ast);

int codegen_generate(CompilerContext *ctx, ASTNode *ast);

int tcc_compile_and_run(CompilerContext *ctx, const char *c_code, const char *output);

void bscc_error(CompilerContext *ctx, int line, int col, const char *fmt, ...);
char* bscc_read_file(const char *filename);
const char* ast_type_to_c(ASTNode *n);

/* v0.1.0 new: view table management */
ViewType* view_table_find(ViewTable *table, const char *name);
int view_table_add(ViewTable *table, const char *name, ViewType **out);
ViewField* view_find_field(ViewType *view, const char *field_name);
int view_type_size(const char *type);
void free_scope(struct SymbolTable *t);

#endif
