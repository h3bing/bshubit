#!/usr/bin/env python3
# ================================================================
# @title: runtime_audit — 运行时 extern 面分类审计
# @layer: tests
# @category: test
# @description:
#   按 docs/audit_target.md 的 C 面（运行时最小化 + 跨平台）审计 bootcompiler/runtime.bs：
#   把 221 个 extern 按规则分成「BS 可化 / OS 边界 / 平台专用 / libtcc / ABI」等类，
#   并统计 C 运行时的平台分支与桩。规则是**前缀 + 名字模式**，偏保守；
#   边界函数（如 hub_file_exists）在 RUNTIME_DEPS.md 里另有逐条处置。
#   用法：python3 tests/tools/runtime_audit.py
#         python3 tests/tools/runtime_audit.py --names   # 只输出 BS 可化候选名（给门禁用）
# @related: docs/audit_target.md, docs/RUNTIME_DEPS.md, docs/runtime_slimming.md
# @ai_keywords: runtime, extern, 审计, 最小化, 跨平台
# @usage: python3 tests/tools/runtime_audit.py
# @complexity: medium
# ================================================================
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "bootcompiler/runtime.bs")
C = os.path.join(ROOT, "bootcompiler/bscc_runtime.h")

# 顺序即优先级：先匹配到的类别赢。
RULES = [
    ("libtcc 绑定", r"^hub_tcc_"),
    ("平台专用 GUI", r"^hub_(win|x11|gdi|clip|cursor)_|^hub_deploy_libtcc_dll$"),
    ("指针/内存原语", r"^hub_ptr_|^hub_(alloc|free|calloc|realloc|heap_|arena_|set_byte|from_cstr|memcpy|memset|memmove|memcmp)"),
    ("字符串/文本（BS 可化）", r"^hub_(str|string|format|fprintf|bytes)"),
    ("数学/随机（BS 可化）", r"^hub_(sin|cos|sqrt|exp|log|rand|srand)$"),
    ("文件/目录", r"^hub_(f(open|close|read|write|seek|tell|flush|getc|ileno|dopen)|read|write|open|dir|stat|chmod|chown|rename|unlink|rmdir|mkdir|chdir|realpath|file_|pipe_|close_fd|closedir|dup2|fd_|getc)"),
    ("进程/线程/同步", r"^hub_(fork|execvp|waitpid|kill|getpid|setsid|system|run_wait|spawn|exit|thread_|mutex_|cond_|sem_)"),
    ("网络", r"^hub_(socket|bind|listen|accept|connect|send|recv|shutdown|setsockopt|gethostbyname|htons|inet_addr|sys_)"),
    ("时间/环境/ABI", r"^hub_(time_|sleep_|getenv|setenv|getcwd|platform|is_windows|exe_|secure_random|argc|argv|args_|trust_)"),
    ("标准 I/O", r"^hub_(print|println|print_int|print_char|print_byte|print_newline|stdin|stdout|stderr)"),
]


def classify(name):
    for cat, pat in RULES:
        if re.search(pat, name):
            return cat
    return "未分类"


def main():
    text = open(SRC, encoding="utf-8").read()
    names = re.findall(r"^extern fn (hub_[a-z0-9_]+)", text, re.M)
    cats = {}
    for n in names:
        cats.setdefault(classify(n), []).append(n)

    bsc = sorted(cats.get("字符串/文本（BS 可化）", []) + cats.get("数学/随机（BS 可化）", []))

    # --names：只吐候选名，供 runtime_deps.sh 做「存量处置」对表。
    if "--names" in sys.argv[1:]:
        print("\n".join(bsc))
        return

    print("=== 运行时 extern 分类审计 ===")
    print(f"runtime.bs extern 总数：{len(names)}")
    print(f"C 运行时 bscc_runtime.h：{sum(1 for _ in open(C, encoding='utf-8', errors='replace'))} 行")
    hdr = open(C, encoding="utf-8", errors="replace").read()
    plat = len(re.findall(r'#if(n)?def _WIN32|#if defined\(_WIN32\)', hdr))
    stubs = len(re.findall(r'return -1;', hdr))
    print(f"平台分支（#ifdef _WIN32 等）：{plat} 处")
    print(f"return -1 桩：{stubs} 处")
    print()

    order = [c for c, _ in RULES] + ["未分类"]
    for cat in order:
        ns = cats.get(cat, [])
        if not ns:
            continue
        print(f"--- {cat}（{len(ns)}）---")
        print("  " + " ".join(sorted(ns)))
        print()

    # 判据：BS 可化但未处置的
    print(f"=== BS 可化候选（{len(bsc)}）===")
    print("  " + " ".join(bsc))
    print()
    print("=== 判据 ===")
    print("  · OS 边界（文件/进程/网络/同步/平台/libtcc/ABI）必须留 C；")
    print("  · 字符串/数学类可按 docs/RUNTIME_DEPS.md 逐条处置（BS 化或登记保留理由）；")
    print("  · 未分类若不为空，说明规则需要补。")


if __name__ == "__main__":
    main()
