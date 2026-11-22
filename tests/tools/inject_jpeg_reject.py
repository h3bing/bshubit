#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
拒档覆盖门禁 `tests/cases/jpeg_reject.bs` 的**反向注入**：把解码器里那些
「明拒」守卫与「该放行」的豁免各改坏一次，验证门禁那 87 条判线确实**承重**
（§244 的 9 条源守卫注入 + §245 补的 3 条豁免注入 = **12 条源注入**，
另有 **14 条夹具注入**，共 26 条，实测 **26/26** 承重）。
规则与本仓其它注入工具同套：基线必须绿，每条注入必须**在期望的那一格**红；
期望格**先量后定**（`--probe` 实测），族外新红算「意外附带」也判失败。

为什么这批要单列：`jpeg.bs` 的文档块（L4-domain/codec/image/jpeg.bs:112-146）
逐条**点名**了十几种明拒，`tests/cases/jpeg.bs` 只钉住了其中十三张夹具；
其余九条理由（SOF5/SOF6/SOF14、采样因子 0、量化表值 0、分量数 2、SOS 里
重复的分量 ID、SOS 里不在 SOF 的分量 ID、引用未定义的量化表）**一条判据都没有**。
「文档说有守卫、守卫没被测过」与「没有守卫」在门禁上是同一个颜色 ——
§227 的 `rej_cmyk12` 就是为同一病根补的（「一条没有判据的明拒等于本来就没测过
的那种绿，删了那行门禁也不会红」）。

★每条注入都只有一个**唯一**写入点（实测 count=1，防「模式出现两次 ⇒ 工具
静默跳过」）。三条 SOF 注入的写法值得单记：**不能**删 `when mk == J_SOF5 ||
mk == J_SOF6 || mk == J_SOF7: rc = -1` 那一段 —— 删掉之后那个标记会被当成
「未知标记」跳过，流走到最后仍然**被拒**（「没见到 SOF」），`.reject` 那一格
**不红**，工具会报「不承重」，那是工具的假阴。承重的是**放行侧**：把 SOF5
加进 2456 那条接受析取式，它才会真的按帧头解下去。

十二条源注入（放行侧 / 夹紧侧）：
  ①`rj_sof5_accept`   SOF5（差分顺序 DCT）进接受析取式。
  ②`rj_sof6_accept`   SOF6（差分顺序算术）同上。
  ③`rj_sof14_accept`  SOF14（差分渐进无损）同上。
  ④`rj_samp_lower`    采样因子的下界 `hs < 1 || ... || vs < 1` 拆掉（0 被放行）。
  ⑤`rj_qt_zero`       量化表项的 `val <= 0` 拆掉（0 被放行）。
  ⑥`rj_nfc2_accept`   `nfc != 1 && nfc != 3 && nfc != 4` 放行 2。
  ⑦`rj_sos_dup_off`   SOS 分量重复判据 `dup != 0` 改成恒假 `dup > 1`。
  ⑧`rj_sos_fnd_off`   SOS 分量必须在 SOF 里 `fnd < 0` 改成恒假 `fnd < -1`。
  ⑨`rj_qt_ready_off`  「量化表必须已定义」`== 0` 改成恒假 `== 2`
      （★这正是本仓反复点名的「**存在但无效**的保护比没有更坏」那一类形状）。
  ⑪⑫⑬`rj_ac_check_always` / `rj_dc_check_in_acscan` /
      `rj_dc_check_no_ref_exempt`（§245 新增）★这三条的方向与前九条**相反**：
      前九条把「拒」改成「不拒」，这三条把「**不拒**」改成「拒」—— 它们把
      `jpeg.bs:2896-2905` 那个「按扫描形状决定要不要查表」的三个条件各收窄回
      旧的无条件写法，期望恰好打死对应那条 accept 判据的 7 格。
      ★为什么要为「宽松」编注入：A.2.4 的豁免是**解码器少拒**的那一侧，
        没有判据时它坏了也不响（表现成「prog.jpg 解不出」这种间接红）；
        §204 当年修过 AC 侧那一半、DC 侧对称的另一半一直漏着，就是这种坏法
        —— 只有正向的 accept 判据 + 反向的注入，才让「过严」也变成会红的东西。

★**不收**的那两条（§245 实测的空手）：`hready`（哈夫曼表必须已定义）那道守卫
   改成恒假之后，`rej_htundef`（基线 Td=2 未定义）与 `rej_htundefac`（基线 Ta=2
   未定义）**照样被拒** —— 未定义表的槽位是全零，熵解码走到那儿必然失败。
   ⇒ 按本仓口径「拆掉守卫它**照样被拒** ⇒ 这张夹具钉的不是这一条理由」，
     这两张夹具只作**行为**判据（IJG 同判：都拒），不给守卫作证；
     收一条注定「判据不承重」的注入比不收更坏 —— 它每次跑都报同一个假失败，
     久了就被当成工具的噪声忽略掉。原文与读数记在 `bug.md` §245。

另有**十四条夹具注入**（把被翻的那个字段翻回供体值）：它们不碰守卫，
钉的是门禁自己那 `.field` / `.field2` 结构格**能红** —— 结构格若恒真，
它对字节布局的任何改动都作不了证。`comp2` 是删了分量（整条流位移 5 字节），
没法单字节还原，故改钉 SOS 的 Ns 字节（`.field2`）。

★**崩溃作证**那一类（两条：④ `rj_samp_lower`、⑥ `rj_nfc2_accept`）：
它们
在门禁里**一格都不红** —— 进程在打印任何东西之前就被信号打死（stdout 全缓冲，
一死就丢），单看门禁会误判成「红了但非期望格」。实测（逐个夹具隔离跑，
`stdbuf -oL` 把行缓冲打开才看见死点）：
  · `hs < 1` 拆掉 → 解 `rej_samp0`（hv=0x00）**SIGABRT**（rc=-6），
    最后一行是 `slurped` ⇒ 死在 `jpeg_decode` 里面；
  · `nfc == 2` 放行 → 解 `rej_comp2`（Nf=2）**SIGSEGV**（rc=-11），
    同样死在 `jpeg_decode` 里面。
⇒ 这两条守卫承重的方式不是「拒得对」而是「**不拒就死**」：把崩溃换成干净拒绝。
工具因此带一个 `crash='<夹具文件名>'` 声明，命中时**当场归因**：同一份打补丁的源
必须（a）在期望的那个夹具上打死进程、（b）在**供体** `rgb_444.jpg` 上完好退出。
只满足 (a) 不满足 (b) ⇒ 「补丁见谁杀谁，与这张夹具无关」，判归因失败。
（这两次实测也顺手量出一个**未收口的事实**：`jpeg_decode` 对 hv=0 / Nf=2 没有
内部兜底，守卫一旦被删就是硬崩 —— 记在 bug.md §244，不改代码。）

@usage: python3 tests/tools/inject_jpeg_reject.py            # 跑注入
@usage: python3 tests/tools/inject_jpeg_reject.py --probe    # 只报红集（首次标定期用）
@related: tests/cases/jpeg_reject.bs, tests/tools/jpeg_rej_markers.py,
          L4-domain/codec/image/jpeg.bs
"""
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'L4-domain/codec/image/jpeg.bs')
BASE = os.path.join(ROOT, 'tests/data/jpeg_inject_base.bs')
GATE = os.path.join(ROOT, 'tests/cases/jpeg_reject.bs')
GBASE = os.path.join(ROOT, 'tests/data/jpeg_reject_gate_base.bs')
D = os.path.join(ROOT, 'tests', 'data', 'jpeg')

ACC = ("        when mk == J_SOF0 || mk == J_SOF1 || mk == J_SOF2"
       " || mk == J_SOF3 || mk == J_SOF9 || mk == J_SOF10:")


# ★期望格一律带**尾随空格**：打印格式是 `<tag> rc=… want=… ok=…`，而
#   `rej.sof5.field` 是 `rej.sof5.field2` 的**前缀** —— 不带尾随空格时
#   「`.field2` 红」会被当成「`.field` 也红」，`extra`/`missing` 两头同时失真。
def red(stem):
    return ['rej.%s.reject ' % stem]


def field(stem):
    return ['rej.%s.field ' % stem, 'rej.%s.reject ' % stem]


def accfail(stem):
    """一条 accept 判据被「该放行的流被挡回去」打死时，应当恰好红这 7 格。

    ★`.present`/`.size`/`.field`/`.field2`/`.donor` 五条**不该**红 —— 它们与守卫无关，
      红了说明这次注入牵连了别处（例如把供体也挡回去 = 旧的过严写法复发）。
    ★`check_acc` 固定打满 12 格（哨兵 0），所以红集里**不该**再出现
      「!! 判线数」与 `rej.units` 这两条门禁自己的噪声。
    """
    return ['acc.%s.decode ' % stem, 'acc.%s.w ' % stem, 'acc.%s.h ' % stem,
            'acc.%s.ch ' % stem, 'acc.%s.depth ' % stem, 'acc.%s.len ' % stem,
            'acc.%s.same ' % stem]


# (名字, 旧, 新, 出现次数, 期望红的判线名, 崩溃归因 (stem, size) 或 None)
INJECTIONS = [
    ('rj_sof5_accept', ACC,
     ACC.replace('|| mk == J_SOF3', '|| mk == J_SOF3 || mk == J_SOF5'), 1, red('sof5'), None),
    ('rj_sof6_accept', ACC,
     ACC.replace('|| mk == J_SOF3', '|| mk == J_SOF3 || mk == J_SOF6'), 1, red('sof6'), None),
    ('rj_sof14_accept', ACC,
     ACC.replace('|| mk == J_SOF3', '|| mk == J_SOF3 || mk == J_SOF14'), 1, red('sof14'), None),
    ('rj_samp_lower',
     "                when hs < 1 || hs > 4 || vs < 1 || vs > 4:",
     "                when hs > 4 || vs > 4:", 1, red('samp0'), 'rej_samp0.jpg'),
    ('rj_qt_zero',
     "                    when val <= 0 || val > 65535:",
     "                    when val > 65535:", 1, red('qtzero'), None),
    ('rj_nfc2_accept',
     "            when nfc != 1 && nfc != 3 && nfc != 4:",
     "            when nfc != 1 && nfc != 2 && nfc != 3 && nfc != 4:",
     1, red('comp2'), 'rej_comp2.jpg'),
    ('rj_sos_dup_off',
     "                when dup != 0:",
     "                when dup > 1:", 1, red('sosdup'), None),
    ('rj_sos_fnd_off',
     "                when fnd < 0:",
     "                when fnd < -1:", 1, red('sosunk'), None),
    ('rj_qt_ready_off',
     "                when hub_ptr_read_u8(hub_ptr_add(qready, j_xg(x, X_CQ + cf))) == 0:",
     "                when hub_ptr_read_u8(hub_ptr_add(qready, j_xg(x, X_CQ + cf))) == 2:",
     1, red('qtundef'), None),
    # ⑩⑭ 哈夫曼表那道守卫**不在此列**（★实测过的空手，见文件头「守卫拆掉也拒」）：
    #   把 `hready` 检查改成恒假之后，`rej_htundef`/`rej_htundefac` **照样被拒** ——
    #   未定义表的槽位是全零，熵解码走到那儿必然失败，拒绝**不是**守卫产生的。
    #   ⇒ 这两张夹具只钉「这样的流必须被拒」这个**行为**，不给守卫作证，
    #     本工具因此**不收**对应的注入（收一条注定不承重的注入，比不收更坏：
    #     它每次跑都报「判据不承重」，久了就会被当成工具的噪声忽略掉）。
    # ⑪⑫⑬ ★**反向**那三格：这三条注入才是真正给守卫作证的 —— 每条把
    #   `L4-domain/codec/image/jpeg.bs:2896-2905` 那个「按扫描形状决定要不要查表」
    #   的条件**收窄/放宽回**旧写法，期望恰好打死对应那一格的 7 条
    #   （`.decode` + 五条几何 + `.same`；`check_acc` 固定打满 12 格，
    #   所以「!! 判线数」与 `rej.units` **不再**被牵连进红集 —— 上一轮就是被
    #   这两条噪声绊过一次，期望写成 3 条实测成 5 条）。
    # ⑪ 把 AC 侧豁免拆掉（`se != 0` → `se >= 0`，恒真）。★实测红 **9** 条而不是 7：
    #   三条 accept 判据**共用供体 `prog.jpg`**，而它自己的**第一道** DC-only 扫描
    #   （偏移 226，Ns=3，Ta 全 0）此刻 **AC 表还没出现**（DHT 要到 248 才来）⇒
    #   供体自己就先被挡回去：每条 pin 红 `.decode`+`.donor`+`.same` 三格。
    #   这正是 §204 当年那个缺陷的**原样复活**，红在这里是**对**的。
    #   ★几何那五格反而**不红** —— 候选与供体同时失败，哨兵 0 对哨兵 0 相等。
    ('rj_ac_check_always',
     "                    when se != 0:",
     "                    when se >= 0:", 1,
     ['acc.dconly.decode ', 'acc.dconly.donor ', 'acc.dconly.same ',
      'acc.dcref.decode ', 'acc.dcref.donor ', 'acc.dcref.same ',
      'acc.acscan.decode ', 'acc.acscan.donor ', 'acc.acscan.same '], None),
    ('rj_dc_check_in_acscan',
     "                    when ss == 0:",
     "                    when ss >= 0:", 1, accfail('acscan'), None),
    ('rj_dc_check_no_ref_exempt',
     "                        when ah == 0:",
     "                        when ah >= 0:", 1, accfail('dcref'), None),
]

# (名字, 夹具文件, 偏移, 新字节, 期望红的判线名)
FIXTURES = [
    ('rjf_sof5', 'rej_sof5.jpg', 159, 192, field('sof5')),
    ('rjf_sof6', 'rej_sof6.jpg', 159, 192, field('sof6')),
    ('rjf_sof14', 'rej_sof14.jpg', 159, 192, field('sof14')),
    ('rjf_samp0', 'rej_samp0.jpg', 172, 17, field('samp0')),
    ('rjf_qtzero', 'rej_qtzero.jpg', 31, 2, field('qtzero')),
    # comp2：整条流位移 5 字节，单字节还原不了 ⇒ 钉 SOS 的 Ns（`.field2`）。
    # 期望只有 `.field2` 红：Nf=2 那条守卫仍然先拒，`.reject` 保持绿。
    ('rjf_comp2', 'rej_comp2.jpg', 610, 1, ['rej.comp2.field2 ']),
    ('rjf_sosdup', 'rej_sosdup.jpg', 616, 2, field('sosdup')),
    ('rjf_sosunk', 'rej_sosunk.jpg', 616, 2, field('sosunk')),
    ('rjf_qtundef', 'rej_qtundef.jpg', 170, 0, field('qtundef')),
    # ⑩ 把未定义的 Td 翻回供体值 0x11 ⇒ 流重新合法 ⇒ `.field` 与 `.reject` 同时红。
    ('rjf_htundef', 'rej_htundef.jpg', 617, 17, field('htundef')),
    # ⑭ 与 ⑩ 成对：那条是 DC 表号（Td）未定义，这条是 **AC 表号（Ta）** 未定义，
    #   且基线扫描（Ss=0 Se=63）**确实要用** AC 表 ⇒ 该拒（外部 djpeg 同判）。
    ('rjf_htundefac', 'rej_htundefac.jpg', 615, 0, field('htundefac')),
    # ⑪⑫⑬ ★**反向**夹具：把无意义的那半字节翻回 0 ⇒ 那张仍然该放行
    #   （`.decode`/`.same` 保持绿），只有钉住那个字节的 `.field` 红
    #   ⇒ 证明该格读的是**对的那一字节**，而不是「随便读一个字节都红」。
    ('rjf_dconly', 'dconly_taundef.jpg', 232, 0, ['acc.dconly.field ']),
    ('rjf_dcref', 'dcref_undefTd.jpg', 651, 0, ['acc.dcref.field ']),
    ('rjf_acscan', 'acscan_undefTd.jpg', 287, 0, ['acc.acscan.field ']),
]


def run_gate():
    try:
        r = subprocess.run(['./bin/bshost', os.path.relpath(GATE, ROOT), '--run'],
                           cwd=ROOT, capture_output=True, timeout=300)
    except subprocess.TimeoutExpired:
        return 'kill', 0, []
    out = (r.stdout + r.stderr).decode('utf-8', 'replace')
    if '编译错误' in out or '错误 (' in out:
        return 'compile', r.returncode, []
    red_lines = [l.strip()[:70] for l in out.splitlines() if ' ok=0' in l or l.startswith('!! ')]
    return ('red', r.returncode, red_lines) if (red_lines or r.returncode != 0) else ('ok', r.returncode, red_lines)


# 崩溃归因用的最小桩：一次只喂**一张**流，打三行（读进、解完、退出）。
# 补丁下若在 `slurped` 之后死 ⇒ 死点在 `jpeg_decode` 里面，且只可能是这一张。
# ★BS 源里 `%s` 太常见，拼串一律走 token 替换，不用 `%` 格式化（否则
#   `hub_format("%s/%s")` 会被 Python 吃掉）。
SCRATCH_TMPL = '''import "L1-base/hub_ptr.bs"
import "L4-domain/system/hub_file.bs"
import "L4-domain/media/hub_image.bs"
import "L2-structure/hub_slice.bs"
import "L4-domain/codec/image/jpeg.bs"

fn main() -> I32:
    let n: I32 = hub_file_size("@PATH@" as Ptr) as I32
    when n <= 0:
        hub_println("no-file" as Ptr)
        return 1
    let b: Ptr = ptr_calloc(1, (n + 1) as U64)
    let f: Ptr = hub_fopen("@PATH@" as Ptr, "rb" as Ptr)
    let got: I32 = hub_fread(b, 1, n as U64, f) as I32
    hub_fclose(f)
    hub_println("slurped" as Ptr)
    let img: Ptr = jpeg_decode(b, got)
    hub_println("decoded" as Ptr)
    when img != 0:
        hub_image_free(*(img as *HubImage))
        hub_free(img)
    hub_println("end" as Ptr)
    return 0
'''


def died_hard(rc):
    """进程是否**异常终止**（不是「跑完回非零」，而是被信号/NTSTATUS 打死）。

    POSIX 回负数（SIGABRT=-6、SIGSEGV=-11）；Windows 没有信号，回的是 NTSTATUS
    原值（0xC0000409 abort / 0xC0000005 访问违例），**永远是正数**。
    """
    if not isinstance(rc, int):
        return False
    return rc < 0 or rc >= 0xC0000000


def run_scratch(fname):
    """在当前（已打补丁的）jpeg.bs 上喂一张流；返回 (rc, 输出)。"""
    # ★WSL→Windows 互操作（§291）：bin/bshost 是 PE,草稿与夹具路径都必须落在
    #   **仓库内相对路径**（PE 不认 `/mnt/e/...` / `/tmp/...` 这类 WSL 绝对路径）。
    scratch_dir = os.path.join(ROOT, 'tests', '.gates_tmp.rj_%d' % os.getpid())
    os.makedirs(scratch_dir, exist_ok=True)
    p = os.path.join(scratch_dir, 'rj_attr_%s.bs' % stem_of(fname))
    # ★路径里必须是正斜杠：`@PATH@` 落在 BS 的**字符串字面量**里，
    #   Windows 的反斜杠会被当成转义（`\b`/`\t`/`\r`）⇒ 编译不过或找错文件。
    fx = os.path.relpath(os.path.join(D, fname), ROOT).replace('\\', '/')
    open(p, 'w', encoding='utf-8', newline='').write(
        SCRATCH_TMPL.replace('@PATH@', fx))
    # stdbuf 只是 POSIX 的**行缓冲**开关：崩溃时别把最后一行丢在缓冲里。
    # Windows 没有它（有的话也照样用），没有就直接跑 —— 归因判的是 rc 与关键字。
    cmd = ['./bin/bshost', os.path.relpath(p, ROOT), '--run']
    if shutil.which('stdbuf'):
        cmd = ['stdbuf', '-oL'] + cmd
    try:
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=300)
    except subprocess.TimeoutExpired:
        return 'kill', ''
    finally:
        shutil.rmtree(scratch_dir, ignore_errors=True)
    return r.returncode, (r.stdout + r.stderr).decode('utf-8', 'replace')


def stem_of(fname):
    return fname[:-4] if fname.endswith('.jpg') else fname


def attribute(fname):
    """崩溃归因：期望夹具打死进程、供体完好退出。调用时 SRC 必须仍是补丁态。"""
    rc_fx, out_fx = run_scratch(fname)
    rc_don, out_don = run_scratch('rgb_444.jpg')
    died = rc_fx not in (0, 'kill')
    # `slurped` 在、`decoded` 不在 ⇒ 死在 `jpeg_decode` 里面。
    inside = 'slurped' in out_fx and 'decoded' not in out_fx
    # ★Windows 上的第二形态：访问违例（0xC0000005）把进程**直接干掉**，
    #   stdout 缓冲里那行 `slurped` 一起丢了（POSIX 的 SIGSEGV 也是这样，只是
    #   那边靠 `stdbuf -oL` 才看得见死点）。此时由 NTSTATUS 本身作证 ——
    #   干净的拒绝不会带 0xC0000xxx，而供体在同一次跑里 rc=0 跑完。
    fault = isinstance(rc_fx, int) and rc_fx >= 0xC0000000
    lost = not out_fx.strip()
    if died and not inside and fault and lost:
        inside = True
        where = '（NTSTATUS 0x%X：死得连 slurped 都没落盘）' % rc_fx
    else:
        where = '（死在 jpeg_decode 里面）' if died and inside else ''
    donor_ok = rc_don == 0 and 'end' in out_don
    why = '夹具 rc=%s%s，供体 rc=%s' % (rc_fx, where, rc_don)
    return (died and inside and donor_ok), why


def verdict(name, st, rc, red_lines, expect, attr=None):
    """把一次实测红集折成「承重 / 不承重 / 漏红 / 意外附带」。

    ★`attr` 非空 = 门禁**一格没红就被信号打死**的那一类（见文件头「崩溃作证」）：
      归因成立（期望夹具打死进程、供体完好）⇒ 记「承重（以崩溃作证）」；
      归因不成立 ⇒ 「意外附带」，判失败。
    """
    if st in ('compile', 'kill'):
        return 'nomatch', '[%s] %s 红=%d' % (st, name, len(red_lines))
    if attr is not None:
        if attr[0]:
            return 'ok', '  [承重·崩溃作证] %-18s %s' % (name, attr[1])
        return 'bad', '  [崩溃归因失败] %-18s %s' % (name, attr[1])
    hit = [r for r in red_lines if any(e in r for e in expect)]
    missing = [e for e in expect if not any(e in r for r in red_lines)]
    extra = [r for r in red_lines if not any(e in r for e in expect)]
    if not red_lines:
        if died_hard(rc):
            return 'bad', '  [进程被打死但无法归因] %-18s rc=%s（未声明 crash）' % (name, rc)
        return 'bad', '  [未变红] %s  ★判据不承重' % name
    if not hit:
        return 'bad', '  [红了但非期望格] %-20s %s' % (name, red_lines[:3])
    if missing:
        return 'bad', '  [期望格漏红] %-20s 漏 %d：%s' % (name, len(missing), missing[:6])
    if extra:
        return 'bad', '  [意外附带] %-20s 期望 %d 红，族外附带 %d：%s' \
               % (name, len(hit), len(extra), ' | '.join(extra[:6]))
    return 'ok', '  [承重] %-22s 期望格红 %d 条（总红 %d）' % (name, len(hit), len(red_lines))


def main():
    probe = '--probe' in sys.argv
    if open(SRC, encoding='utf-8').read() != open(BASE, encoding='utf-8').read():
        print('!! 源与基线不一致（jpeg.bs 被改过而基件未同步）—— 先同步再跑，'
              '否则注入会把别人的在飞修复回滚')
        return 2
    if open(GATE, encoding='utf-8').read() != open(GBASE, encoding='utf-8').read():
        print('!! 门禁基件不一致 —— cp 两处后重试')
        return 2
    st, rc, red_lines = run_gate()
    print('基线自检：状态=%s rc=%s 红=%d' % (st, rc, len(red_lines)))
    if st != 'ok':
        print('!! 基线不绿：%s' % red_lines[:3])
        return 2

    ok = bad = nomatch = crash_n = 0
    cur = open(SRC, encoding='utf-8').read()
    try:
        for name, old, new, want_n, expect, crash in INJECTIONS:
            n = cur.count(old)
            if n != want_n:
                nomatch += 1
                print('  [模式未命中] %-22s 出现 %d 次（期望 %d）' % (name, n, want_n))
                continue
            open(SRC, 'w', encoding='utf-8', newline='').write(cur.replace(old, new, want_n))
            st, rc, red_lines = run_gate()
            attr = None
            if st == 'red' and not red_lines and crash:
                # ★归因必须在**补丁还没还原**的时候跑（否则测的是干净源的行为）。
                # ★2026-11-01：原来这里还要求 `died_hard(rc)`，Windows 上会把这条
                #   判成「未变红」—— BS 运行时 abort 在 POSIX 是 SIGABRT（rc=-6），
                #   在没有信号的 Windows 上是 `exit 3`（正数、也够不着 NTSTATUS 区）。
                #   判据交给归因本身：最小桩在期望夹具上死、在供体上跑完 ⇒ 承重。
                attr = attribute(crash)
            open(SRC, 'w', encoding='utf-8', newline='').write(cur)
            if open(SRC, encoding='utf-8').read() != cur:
                print('!! 还原失败：源与运行前不一致，立刻停手')
                return 3
            if probe:
                print('  %-22s 状态=%-7s rc=%-4s 红=%d' % (name, st, rc, len(red_lines)))
                for r in red_lines:
                    print('        %s' % r)
                if attr:
                    print('        归因：%s → %s' % (attr[0], attr[1]))
                continue
            kind, msg = verdict(name, st, rc, red_lines, expect, attr)
            print(msg)
            if kind == 'ok':
                ok += 1
                if attr is not None:
                    crash_n += 1
            elif kind == 'nomatch':
                nomatch += 1
            else:
                bad += 1

        for name, fx, off, nb, expect in FIXTURES:
            path = os.path.join(D, fx)
            raw = open(path, 'rb').read()
            if raw[off] == nb:
                nomatch += 1
                print('  [模式未命中] %-22s 偏移 %d 已经是 %d' % (name, off, nb))
                continue
            patched = bytearray(raw)
            patched[off] = nb
            try:
                open(path, 'wb').write(bytes(patched))
                st, rc, red_lines = run_gate()
            finally:
                open(path, 'wb').write(raw)
                if open(path, 'rb').read() != raw:
                    print('!! 夹具还原失败：%s' % fx)
                    return 3
            if probe:
                print('  %-22s 状态=%-7s rc=%-4s 红=%d' % (name, st, rc, len(red_lines)))
                for r in red_lines:
                    print('        %s' % r)
                continue
            kind, msg = verdict(name, st, rc, red_lines, expect)
            print(msg)
            if kind == 'ok':
                ok += 1
            elif kind == 'nomatch':
                nomatch += 1
            else:
                bad += 1
    finally:
        open(SRC, 'w', encoding='utf-8', newline='').write(cur)
        if open(SRC, 'rb').read() != cur.encode('utf-8'):
            print('!! 还原失败：%s 与运行前内存原件字节不一致，立刻停手' % SRC, flush=True)
            raise SystemExit(3)
    if probe:
        return 0
    total = len(INJECTIONS) + len(FIXTURES)
    print('\n注入 %d 条：承重 %d（含「崩溃作证」%d），不承重 %d，未命中 %d'
          % (total, ok, crash_n, bad, nomatch))
    return 0 if bad == 0 and nomatch == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
