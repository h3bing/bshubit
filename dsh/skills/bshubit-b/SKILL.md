---
name: bshubit-b
description: Write, check, compile, run, and test ByteStream (B) source in the bshubit repository with bshost and bslsp.
whenToUse: When the task edits or creates a .bs file, asks about B syntax or bshubit compiler errors, or needs a bshubit build/test/diagnostic command.
---

# bshubit B language

The bshubit repository implements the ByteStream (B) language and its compiler.
`bin/bshost.exe` is the compiler and JIT runner; `bin/bslsp.exe` is the language server.

## Syntax essentials

```bs
# comments start with '#'
import "core.bs"

@title: "sample"

fn add(a: I32, b: I32) -> I32:
    return a + b

fn main() -> I32:
    let total: I32 = add(1, 2)
    if total > 0:
        hub_println(hub_format("total=%d" as Ptr, total) as Ptr)
    return 0
```

- Functions: `fn name(params) -> Type:` with an indented body. `main` returns `I32`.
- Bindings: `let name: Type = value`, `const name: Type = value`.
- Types: `I8 I16 I32 I64 U8 U16 U32 U64 F32 F64 Bool Void Ptr` and project types.
- Explicit casts: `value as I32`, pointers such as `"text" as Ptr`.
- Control flow: `if` / `else`, `loop`, `while`, `for`, `break`, `continue`, `return`.
- Strings use `"..."`; escapes with `\`; `#` starts a comment anywhere.
- Common pitfalls: implicit narrowing is rejected (`E1008` type mismatch); a missing
  `return` on a non-`Void` path is an error; BOM bytes at the start of a file produce
  `E0001`; unknown identifiers are reported as undefined functions.

## Commands

```powershell
# semantic check (diagnostics to stderr)
bin/bshost.exe path/to/file.bs --check

# compile to an executable
bin/bshost.exe path/to/file.bs -o .temp/out.exe

# compile and run in-process (JIT)
bin/bshost.exe path/to/file.bs --run

# emit the C99 translation
bin/bshost.exe path/to/file.bs --emit-c -o .temp/out.c

# run a source string
bin/bshost.exe --jit --string "fn main() -> I32:`n    return 0"
```

`bshost.json` may set `root` and `libtcc_static`; `--root` and `--config` override it.
`--no-arena` builds with real `malloc`/`free` instead of the arena.

## Tests

- Positive cases: `tests/cases/<name>.bs`, expected stdout in
  `tests/expected/<name>.out`; optional CLI args in `tests/cases/<name>.args`.
- Level suites: `tests/L1`, `tests/L2`, `tests/L3`, plus `plans/*.bs`.
- Negative cases: `tests/errors/<name>.bs` with the expected `E`-codes in
  `tests/errors/<name>.codes`.
- Run them with `bash tests/run.sh [filter]` and `bash tests/errors.sh`.

## In DeepSeek Harness

The `@bshubit/dsh-workbench` plugin adds these model tools:

| Tool | Purpose |
|---|---|
| `bs_check` | `bshost --check` on a file |
| `bs_compile` | compile to a project-root path |
| `bs_run` | `bshost --run` |
| `bs_test` | run one `tests/cases/<name>.bs` |
| `bs_diagnose` | bslsp `publishDiagnostics` |
| `bs_symbols` | bslsp `documentSymbol` |
| `bs_emit_c` | emit C99 to a file |
| `bs_hover` / `bs_definition` | bslsp hover and go-to-definition |
| `bs_test_list` | enumerate test cases |
| `bs_test_errors` | run negative tests |
| `bs_repl` | run a B source string |

Human commands: `/bs check|compile|run|diagnose|symbols|emit-c <file.bs>`,
`/bs test <name>`, `/bs test-errors [name]`, `/bs repl <code>`.

The right-hand `.bs` preview offers Check, Build, Run, Diagnose, Outline and a
generated-C view; `.bs` files also have B actions in their context menu.
