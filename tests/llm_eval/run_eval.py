#!/usr/bin/env python3
"""LLM 代码生成评测脚手架（协议见 docs/llm_eval_protocol.md）。

用法:
  BS_EVAL_URL=https://api.longcat.chat/openai/v1/chat/completions \
  BS_EVAL_MODEL=LongCat-2.5 BS_EVAL_KEY=... \
  python3 tests/llm_eval/run_eval.py --arm bs --n 3

  # 离线验证判分器（不调模型）：
  python3 tests/llm_eval/run_eval.py --arm bs --replay-dir tests/llm_eval/replay/bs_ok

★ 没有端点时**明拒**（exit 2），不跳过且判通过（本仓 §289 的口径）。
★ 默认温度 0、每任务独立会话、单次输出上限 2048 token（LongCat 弱模型档）。
"""
# —— 路径唯一真相：config/paths.conf（tests/paths.sh 的 py 侧镜像，2026-12-27 裁定）——
def _bsh_temp():
    from pathlib import Path
    p = Path(__file__).resolve().parent
    while not (p / "config" / "paths.conf").is_file():
        if p.parent == p:
            raise FileNotFoundError("bshubit root: config/paths.conf not found")
        p = p.parent
    d = ".temp"
    for ln in (p / "config" / "paths.conf").read_text(encoding="utf-8").splitlines():
        ln = ln.strip()
        if ln and not ln.startswith("#") and "=" in ln:
            k, _, v = ln.partition("=")
            if k.strip() == "TEMP_DIR":
                d = v.strip()
    t = p / d
    t.mkdir(parents=True, exist_ok=True)
    return t
_TEMP = _bsh_temp()

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.request

from normalize_bs import normalize
from api_hints import hints as api_hints, load_names as load_api_names

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TASKS = os.path.join(ROOT, "tests", "llm_eval", "tasks.jsonl")

BS_SYNTAX = """BS 语言速查（必须遵守）：
- 程序从 fn main() -> I32: 开始，返回 0；语句不以分号结尾。
- 非 Void 函数**每条退出路径都必须显式 return**（最后一行只写 `0` 不算）。
- 只有 when 条件、loop 循环：when x > 1: ... else: ...；loop: 里用 when cond: break。
- 没有 if / while / for / match / enum。
- 变量用 let（可变），常量用 const。
- 打印：hub_print("text") / hub_print_int(x) / hub_print_char(10) / hub_print_newline()。
- 类型写在名字后：let n: I32 = 7。字符串类型是 string（没有 Str）。
- 缩进是语法的一部分：loop/when/else 下面的语句必须比它多缩进 4 格，不许拍平。
- 不要写任何注释以外的解释文字，只输出一个代码块。"""

BS_API = """可用运行时 API（真名，别改名）：
- 输出：hub_print(string) · hub_println(string) · hub_print_int(I32) · hub_print_char(I8) · hub_print_byte(U8) · hub_print_newline() · hub_format("..." as Ptr, ...) -> string
- 字符串：hub_strlen(s: Ptr) -> I32 · hub_str_eq(a: Ptr, b: Ptr) -> Bool · s as Ptr（string 转 Ptr）
- 内存/指针：ptr_calloc(n: U64, sz: U64) -> Ptr · ptr_free(p) · hub_ptr_read_u8(p: Ptr) -> U8 · hub_ptr_add(p: Ptr, off: I32) -> Ptr（自动加载）· ptr_add(p: Ptr, off: I32) -> Ptr（★要 import "L1-base/hub_ptr.bs" 才能用）
- 文件：hub_writefile(path: string, data: string) -> Bool · hub_readfile(path: string) -> string · hub_file_size(path) -> I64
- 基本类型：U8 I8 U16 I16 U32 I32 U64 I64 F32 F64 Bool Ptr string Args Void
- 没有数组/下标语法（不许写 s[i]），用变量或 HubSlice。
- 字符字面量不存在；比较字节写 `== 97 as U8` 或 `== 97`。
"""


def load_tasks(only):
    tasks = []
    with open(TASKS, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            t = json.loads(line)
            if only and t["id"] not in only:
                continue
            tasks.append(t)
    return tasks


EX_BS = """示例（BS）：
```bs
fn main() -> I32:
    let i: I32 = 0
    loop:
        when i >= 3:
            break
        hub_print_int(i * i)
        hub_print_char(10)
        i = i + 1
    return 0
```
"""

EX_PY = """示例（Python）：
```python
def main():
    i = 0
    while i < 3:
        print(i * i)
        i += 1

main()
```
"""


def prompt_for(task, arm, guide, shot=0):
    if arm == "bs":
        sysmsg = "你是 BS（ByteStream）程序员。" + BS_SYNTAX
        if guide == "full":
            sysmsg += BS_API
        if shot >= 1:
            sysmsg += EX_BS
    else:
        sysmsg = "你是 Python 程序员。只输出一个代码块，不要解释。"
        if shot >= 1:
            sysmsg += EX_PY
    return sysmsg, task["prompt"]


def call_model(url, key, model, sysmsg, user, timeout=120, max_tokens=1024):
    body = json.dumps({
        "model": model,
        "temperature": 0,
        "max_tokens": max_tokens,
        "messages": [{"role": "system", "content": sysmsg},
                     {"role": "user", "content": user}],
    }).encode()
    req = urllib.request.Request(url, data=body, headers={
        "Content-Type": "application/json",
        "Authorization": "Bearer " + key,
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            # ★不 read() 到底：有的模型会退化成长重复，整段读进内存实测 OOM（3 GB）。
            # 超过上限就丢弃并明确报错，不让评测脚本把机器打挂。
            chunks, total = [], 0
            while True:
                b = r.read(65536)
                if not b:
                    break
                total += len(b)
                if total > 2_000_000:
                    raise RuntimeError("响应超过 2 MB 上限，已丢弃（模型可能在退化重复）")
                chunks.append(b)
    except urllib.error.HTTPError as e:
        detail = e.read(4096).decode("utf-8", "replace")
        raise RuntimeError("HTTP %s: %s" % (e.code, detail))
    data = json.loads(b"".join(chunks).decode("utf-8", "replace"))
    choices = data.get("choices") or []
    if not choices:
        return ""
    msg = choices[0].get("message") or {}
    content = msg.get("content")
    if content is None:
        # 有的模型只回 reasoning_content（或被工具调用占位）⇒ 取空串而不是 KeyError
        content = msg.get("reasoning_content") or ""
    return content


FENCE = re.compile(r"```[A-Za-z0-9_+-]*\n(.*?)```", re.S)


def extract_code(text):
    m = FENCE.search(text)
    if m:
        return m.group(1)
    return text


def run_bs(code, tmp):
    src = os.path.join(tmp, "work.bs")
    exe = os.path.join(tmp, "work.bin")
    open(src, "w", encoding="utf-8").write(code)
    cc = os.path.join(ROOT, "bin", "bshost")
    try:
        p = subprocess.run([cc, src, "-o", exe], cwd=ROOT, capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired:
        return False, "TIMEOUT: 编译超过 120 秒"
    if p.returncode != 0:
        return False, p.stdout + p.stderr
    try:
        r = subprocess.run([exe], cwd=ROOT, capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        return True, "TIMEOUT: 程序 60 秒未退出（可能是死循环）"
    return True, r.stdout


def run_py(code, tmp):
    src = os.path.join(tmp, "work.py")
    open(src, "w", encoding="utf-8").write(code)
    try:
        r = subprocess.run([sys.executable, src], capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        return True, "TIMEOUT: 程序 60 秒未退出（可能是死循环）"
    if r.returncode != 0:
        return False, r.stdout + r.stderr
    return True, r.stdout


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", choices=["bs", "py"], required=True)
    ap.add_argument("--guide", choices=["min", "full"], default="min", help="BS 臂给多少语言/API 提示")
    ap.add_argument("--shot", type=int, default=0, help="提示里放几个示例（0/1）")
    ap.add_argument("--repair", type=int, default=0, help="失败后把诊断回给模型并重试的轮数")
    ap.add_argument("--max-tokens", type=int, default=1024, help="单次输出上限（防退化重复）")
    ap.add_argument("--best-of", type=int, default=1, help="每任务最多试几个候选（第一个通过的即停）")
    ap.add_argument("--normalize", action="store_true", help="编译前做保守规范化（补末行 return 等，见 normalize_bs.py）")
    ap.add_argument("--n", type=int, default=1, help="每任务采样数")
    ap.add_argument("--task", action="append", default=[], help="只跑指定 id（可重复）")
    ap.add_argument("--replay-dir", default="", help="不调模型，读 <dir>/<task>.txt 当模型输出")
    ap.add_argument("--out", default="", help="结果 TSV 落盘路径")
    ap.add_argument("--save-dir", default="", help="原始模型输出/错误落盘目录（缺省 TMPDIR/bs_llm_eval_raw）")
    a = ap.parse_args(argv)

    url = os.environ.get("BS_EVAL_URL", "")
    key = os.environ.get("BS_EVAL_KEY", "")
    model = os.environ.get("BS_EVAL_MODEL", "")
    if not a.replay_dir and not (url and key and model):
        sys.stderr.write("缺端点：需要 BS_EVAL_URL / BS_EVAL_KEY / BS_EVAL_MODEL（或用 --replay-dir 离线验证判分）\n")
        return 2

    tasks = load_tasks(set(a.task))
    if not tasks:
        sys.stderr.write("没有匹配的任务\n")
        return 2
    # 每轮独立临时目录：两轮并发时共用 work.bs 会互相覆盖（实测过）
    import tempfile
    tmp = tempfile.mkdtemp(prefix="bs_llm_eval_", dir=str(_TEMP))
    raw = a.save_dir or str(_TEMP / "bs_llm_eval_raw")
    os.makedirs(raw, exist_ok=True)
    rows = []
    for t in tasks:
        for k in range(a.n):
            used = 0
            repairs_total = 0
            passed = 0
            compiled = 0
            code, out = "", ""
            # best-of-N：每个候选走完整的「生成 + 修复」流程，第一个通过就停。
            # 编译器就是裁判，不引入任何模型侧改动。
            while used < a.best_of and passed == 0:
                used += 1
                if a.replay_dir:
                    path = os.path.join(a.replay_dir, t["id"] + ".txt")
                    text = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
                else:
                    sysmsg, user = prompt_for(t, a.arm, a.guide, a.shot)
                    text = call_model(url, key, model, sysmsg, user, max_tokens=a.max_tokens)
                code = extract_code(text)
                if a.normalize and a.arm == "bs":
                    code = normalize(code)
                if a.arm == "bs":
                    compiled, out = run_bs(code, tmp)
                else:
                    compiled, out = run_py(code, tmp)
                repairs = 0
                while not (compiled and out.strip() == t["expect"].strip()) and repairs < a.repair and not a.replay_dir:
                    repairs += 1
                    repairs_total += 1
                    hl = api_hints(out, load_api_names())
                    htxt = ("\n".join(hl) + "\n") if hl else ""
                    fix_user = ("你上一个程序：\n```\n%s\n```\n编译器/运行反馈：\n%s\n%s期望输出：\n%s\n"
                                "请只输出修正后的完整代码块。" % (code, out[:2000], htxt, t["expect"]))
                    sysmsg, _ = prompt_for(t, a.arm, a.guide, a.shot)
                    text = call_model(url, key, model, sysmsg, fix_user, max_tokens=a.max_tokens)
                    code = extract_code(text)
                    if a.normalize and a.arm == "bs":
                        code = normalize(code)
                    if a.arm == "bs":
                        compiled, out = run_bs(code, tmp)
                    else:
                        compiled, out = run_py(code, tmp)
                passed = compiled and out.strip() == t["expect"].strip()
            stem = os.path.join(raw, "%s_%d" % (t["id"], k))
            with open(stem + ".code", "w", encoding="utf-8") as f:
                f.write(code)
            with open(stem + ".out", "w", encoding="utf-8") as f:
                f.write(out)
            rows.append((t["id"], k, int(compiled), int(passed)))
            print("%-12s #%d compiled=%d passed=%d repairs=%d bestof=%d/%d" % (t["id"], k, compiled, passed, repairs_total, used, a.best_of))
            if not passed:
                first = out.strip().splitlines()[:2]
                for ln in first:
                    print("    | " + ln)
    n = len(rows)
    c = sum(r[2] for r in rows)
    p = sum(r[3] for r in rows)
    print("----")
    print("arm=%s samples=%d compile=%d/%d pass=%d/%d" % (a.arm, n, c, n, p, n))
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            for r in rows:
                f.write("%s\t%d\t%d\t%d\n" % r)
    return 0 if p == n else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
