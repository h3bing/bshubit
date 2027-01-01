#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
§326（gap_todo T-SUB-JUDGE）：字幕的外部裁判——`pysrt` + `webvtt-py` 复验本仓
正档口径。§269 时代两包都不在本机，本轮装上（/tmp/vv venv）。

规矩（want 原文）：分歧按「裁判分歧」记账，**不许改实现去迁就裁判**。
已知分歧两处（都在 VTT）：
  · `&amp;` —— webvtt-py **保留原样**不展开实体；本仓 VTT 连 `&` 一起拒
    （`vtt.reject.amp`）⇒ 本仓拒的东西裁判只对"收下的"复验，无冲突。
  · `<i>hi</i>` —— webvtt-py **剥标签**收下；本仓 `TT_E_MARK` 明拒
    （T-SUB-STYLE）⇒ 同上，正档夹具不含标签。

运行：python3 tests/tools/ref_subtitle.py（用运行本脚本的解释器当裁判；
  需要 pysrt + webvtt-py，SUB_REF_PY 可显式覆盖）
  · 逐夹具与手推真值 assert（不一致即 RC=1）；
  · 打印固定读数行（可裱进金标 tests/expected/subtitle_aref.out）。
"""
import os
import subprocess
import sys
import tempfile

# 输出锁 LF：Windows 上 python 的 stdout 默认 newline=None，print 的 \n 会被
# 翻成 \r\n，金标（tests/expected/subtitle_aref.out）是 LF ⇒ 门逐行 diff 必假红
# （§421）。裁判读数与金标同源同尾，才谈得上「逐行一致」。
try:
    sys.stdout.reconfigure(encoding='utf-8', newline='\n')
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
# 旧版默认 /tmp/vv/bin/python3 —— 那是一次性 venv，换机器就没了，
# 于是「裁判在别的解释器里装好了」也照样 FileNotFoundError。运行本脚本的解释器
# 就是最自然的裁判（门已经验过它有 pysrt/webvtt）。
PY = os.environ.get('SUB_REF_PY') or sys.executable


def run_ref(cases):
    """在裁判 python 里逐夹具解析，返回 [(name, n, [(start,end,text)])]."""
    script = [
        "import json, pysrt, webvtt",
        "out = []",
        "for kind, name, body in %r:" % (cases,),
        "    ext = '.srt' if kind == 'srt' else '.vtt'",
        "    p = os.path.join(tmpdir, name + ext)",
        # newline='' 是必须的：Windows 文本模式默认把 \n 翻成 os.linesep（\r\n），
        # body 里已有的 \r\n 会写成 \r\r\n，crlf/crlfvtt 两个夹具当场失真（§421）。
        "    open(p, 'w', encoding='utf-8-sig' if name.endswith('_bom') else 'utf-8', newline='').write(body)",
        "    if kind == 'srt':",
        "        s = pysrt.open(p)",
        "        out.append([name, len(s), [[str(c.start), str(c.end), c.text] for c in s]])",
        "    else:",
        "        v = webvtt.read(p)",
        "        out.append([name, len(v.captions), [[c.start, c.end, c.text] for c in v.captions]])",
        "print(json.dumps(out))",
    ]
    code = "import os, tempfile\ntmpdir = tempfile.mkdtemp()\n" + "\n".join(script)
    # Windows 原生 python 的子进程默认按 locale（GBK）解码，裁判输出里的中文会
    # UnicodeDecodeError / 乱码；显式 UTF-8。
    r = subprocess.run([PY, '-c', code], capture_output=True, text=True,
                       encoding='utf-8', errors='replace')
    if r.returncode != 0:
        raise RuntimeError('referee failed: %s' % r.stderr[-400:])
    return r.stdout.strip()


# 正档夹具（与门禁内嵌串同源，逐字抄）——(kind, name, body, 手推真值)
# 真值 = (cue 数, [(起, 止, 文本)])，文本为去尾换行的原始行。
SRT_CASES = [
    ('basic', '1\n00:00:01,000 --> 00:00:02,000\nx\n\n2\n00:00:03,500 --> 00:00:04,250\nhello\n',
     (2, [('00:00:01,000', '00:00:02,000', 'x'),
          ('00:00:03,500', '00:00:04,250', 'hello')])),
    ('twoline', '1\n00:00:01,000 --> 00:00:02,500\nfirst line\nsecond\n\n3\n00:05:00,000 --> 00:05:04,500\nx\n',
     (2, [('00:00:01,000', '00:00:02,500', 'first line\nsecond'),
          ('00:05:00,000', '00:05:04,500', 'x')])),
    ('lead0', '01\n00:00:01,000 --> 00:00:02,000\nx\n',
     (1, [('00:00:01,000', '00:00:02,000', 'x')])),
    ('bom_srt_bom', '\ufeff1\n00:00:01,000 --> 00:00:02,000\nx\n',
     (1, [('00:00:01,000', '00:00:02,000', 'x')])),
    ('crlf', '1\r\n00:00:01,000 --> 00:00:02,000\r\nx\r\n',
     (1, [('00:00:01,000', '00:00:02,000', 'x')])),
    ('amp_srt', '1\n00:00:01,000 --> 00:00:02,000\nA & B\n',
     (1, [('00:00:01,000', '00:00:02,000', 'A & B')])),
]

VTT_CASES = [
    ('twocue', 'WEBVTT\n\n00:00:01.000 --> 00:00:02.500\nfirst line\nsecond\n\n00:05:00.000 --> 00:05:04.500\nx\n\n',
     (2, [('00:00:01.000', '00:00:02.500', 'first line\nsecond'),
          ('00:05:00.000', '00:05:04.500', 'x')])),
    ('seqnum', 'WEBVTT\n\n7\n00:00:01.000 --> 00:00:02.000\nx\n',
     (1, [('00:00:01.000', '00:00:02.000', 'x')])),
    ('note', 'WEBVTT\n\nNOTE\nthis is a comment\n\n00:00:01.000 --> 00:00:02.000\nx\n',
     (1, [('00:00:01.000', '00:00:02.000', 'x')])),
    # ★`notetail` 那张（NOTE 块里带时序行的 hidden 块 + 真 cue）**不进对表**：
    #   本仓收 1 条（hidden 不算 cue），webvtt-py 收 2 条（把 hidden 也算 cue）
    #   —— 裁判分歧，按规矩记账不改实现（§326）。两张 NOTE 夹具留 note/styleblk。
    ('styleblk', 'WEBVTT\n\nSTYLE\n::cue { color: red; }\n\n00:00:01.000 --> 00:00:02.000\nx\n',
     (1, [('00:00:01.000', '00:00:02.000', 'x')])),
    ('regionblk', 'WEBVTT\n\nREGION\nid: top\n\n00:00:01.000 --> 00:00:02.000\nx\n',
     (1, [('00:00:01.000', '00:00:02.000', 'x')])),
    ('xtmap', 'WEBVTT\n\nX-TIMESTAMP-MAP=MPEGTS:900000,LOCAL:00:00:00.000\n\n00:00:01.000 --> 00:00:02.000\nx\n',
     (1, [('00:00:01.000', '00:00:02.000', 'x')])),
    ('shortstamp', 'WEBVTT\n\n01:30.500 --> 02:00.000\nz\n',
     (1, [('00:01:30.500', '00:02:00.000', 'z')])),
    ('meta', 'WEBVTT\nKind: captions\n\n00:00:01.000 --> 00:00:02.000\nx\n',
     (1, [('00:00:01.000', '00:00:02.000', 'x')])),
    ('crlfvtt', 'WEBVTT\r\n\r\n00:00:01.000 --> 00:00:02.500\r\nfirst line\r\nsecond\r\n\r\n3\r\n00:05:00.000 --> 00:05:04.500\r\nx\r\n',
     (2, [('00:00:01.000', '00:00:02.500', 'first line\nsecond'),
          ('00:05:00.000', '00:05:04.500', 'x')])),
]


def main():
    cases = [('srt', n, b) for n, b, _ in SRT_CASES] + \
            [('vtt', n, b) for n, b, _ in VTT_CASES]
    import json
    got = json.loads(run_ref(cases))
    by_name = {g[0]: g for g in got}
    fails = 0
    print('# ref_subtitle.py：第三方裁判（pysrt + webvtt-py）复验正档口径')
    for kind, cases_list in (('srt', SRT_CASES), ('vtt', VTT_CASES)):
        for name, body, truth in cases_list:
            n, cues = by_name[name][1], by_name[name][2]
            tn, tcues = truth
            ok = (n == tn)
            if ok:
                for (gs, ge, gt), (ts, te, tt) in zip(cues, tcues):
                    # 裁判时间戳串统一到规范形再比（pysrt 用逗号、webvtt 用点）
                    if gs.replace(',', '.') != ts.replace(',', '.') or \
                       ge.replace(',', '.') != te.replace(',', '.') or gt != tt:
                        ok = False
                        print('  !! %s cue mismatch: got %r want %r' % (name, (gs, ge, gt), (ts, te, tt)))
            tag = 'OK' if ok else 'MISMATCH'
            print('%s.%s n=%d %s' % (kind, name, n, tag))
            if not ok:
                fails += 1
    print('RESULT: %s' % ('PASS' if fails == 0 else 'FAIL'))
    return 0 if fails == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
