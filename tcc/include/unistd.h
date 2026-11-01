/* ================================================================
 * unistd.h 顶层转发头（Windows 适配补全）
 * ================================================================
 * 这套 TCC 自带头集合把 unistd.h 的实体放在 sys/unistd.h（内容即
 * `#include <io.h>`，只 14 行），**顶层没有同名文件**。
 * 在 MinGW gcc 下这不是问题：gcc 的系统 include 目录里另有一份完整
 * unistd.h。但内嵌 libtcc 只认这棵 tcc/include 树，于是凡是直接
 * `#include <unistd.h>` 的第三方头一律失败 —— 典型症状：
 *
 *     zconf.h:488: error: include file 'unistd.h' not found
 *     （zlib 的 zconf.h:440 有一行 configure 写死的 `#if 1 ->
 *       #define Z_HAVE_UNISTD_H`，与 _WIN32 无关，绕不开。）
 *
 * 补一个转发即可补齐这套头集合，不改任何第三方头的内容。
 * sys/unistd.h 自身没有 include guard，但它转发的 io.h 有，
 * 重复包含无害。
 * ================================================================ */
#include <sys/unistd.h>
