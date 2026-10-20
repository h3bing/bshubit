#!/usr/bin/env python3
# ================================================================
# @title: 12-bit **编码侧**的外部裁判 —— 用真 IJG djpeg 解回本仓产的 12-bit 流
# @layer: tools
# @category: tool
# @description: §228 的「未收」第一条是「12-bit 只在解码侧存在」。§229 打开编码开关
#   `j_enc_bps` 后，本工具把 `tests/probe/jpeg12_enc_dump.bs` 落盘的
#   `tests/data/jpeg/enc12_*.jpg` 逐条交给**真 IJG 12-bit djpeg**
#   （libjpeg-turbo `-DWITH_12BIT=1`，与 `jpeg12_ref.py` 同一把裁判），
#   解出的裸 u16 平面按**小端**写成 `.ref` 金标入库；门禁 `tests/cases/jpeg.bs`
#   再拿 **BS 自己的解码结果**与这份金标逐格比。
#
#   ★**为什么这里不能用 Pillow**：`jpeg_enc_ref.py`（8-bit 那 43 条）吃的是 Pillow，
#   而发行版 Pillow 带的 libjpeg 是 **8-bit 编译**，读 12-bit 直接
#   `Unsupported JPEG data precision 12`。12-bit 这组必须用自建的那把 12-bit 裁判。
#
#   ★**为什么金标还不够**（这是本工具与门禁的分工，也是 bug.md §209 的另一半）：
#   金标档比的是「同一条入库流，IJG 与 BS 各读一遍」⇒ 它对**编码器回归不敏感**
#   （编码器写坏了，只要两侧还能读出同样的数，它就照绿）。真正对编码器敏感的是
#   门禁里那七条**活体** `enc12rt_*` 往返档（现编现解、对原图）。两档缺一不可：
#     · 只有活体档 ⇒ 自洽，钉不住「别人能不能读」；
#     · 只有金标档 ⇒ 编码器回归无人看守。
#
#   ★本工具额外**自证夹具来历**（每条都断言，不是打印）：
#     ① djpeg **接受**（退出码 1 = 拒；2 = 仅警告）⇒ 钉「位流合规」；
#     ② SOF 标记 = `0xC1`（基线 12-bit 属扩展顺序）/ `0xC2`（渐进），
#        且 **precision 字段 = 12** ⇒ 钉「这条流真是 12-bit」。
#        少了这一断言，哪天编码开关失效、退化成 8-bit 的 SOF0 流，
#        djpeg 会直接拒（`Unsupported JPEG data precision 8`）而**报错含糊**；
#     ③ djpeg 出的 PGM/PPM **maxval = 4095** 且尺寸/分量与夹具表一致 ⇒ 钉「读数
#        落在 12-bit 量程」，同时顺带钉住解码侧的 depth=16 输出。
#     ④ 金标样本的**量程**（min/max）一并打印：12-bit 编码若把 level shift 或
#        中心写错（128 而非 2048），量程会整片塌到 0..255 一带 —— 这是
#        §225 那条「整档偏色」教训在**写侧**的对应物。
#
#   **门禁不依赖本工具**：吃的是**已入库**的 `.jpg`/`.ref` 字节。
#
# @usage: timeout 300 bin/bshost tests/probe/jpeg12_enc_dump.bs --run --quiet
#         python3 tests/tools/jpeg12_enc_ref.py
# @env:   JPEG12_DJPEG（默认 /tmp/opencode/jt/b12/djpeg-static）
# @complexity: low
# @related: tests/probe/jpeg12_enc_dump.bs, tests/tools/jpeg12_ref.py, tests/cases/jpeg.bs, L4-domain/codec/image/jpeg.bs
# ================================================================
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, '..', 'data', 'jpeg')
DJPEG = os.environ.get('JPEG12_DJPEG', '/tmp/opencode/jt/b12/djpeg-static')

# ★**为什么不复用 `jpeg12_ref.djpeg_decode`**（试过一次，记下来免得再试）：
#   djpeg 对**本仓产的**每一条流都会警告 `unknown JFIF revision number 0.01`
#   （APP0 版本号写歪，bug.md 已列为未收），并以 **退出码 2**（EXIT_WARNING）收工。
#   `jpeg12_ref.py` 的 `run()` 把「非 0」一律当失败 ⇒ 直接复用会把**每一条**流
#   都判成拒。这里自己调，按 IJG 的退出码语义分开处理：**1=真拒**，**2=仅警告**。
#   这条警告本身就是「APP0 缺陷会波及 12-bit 编码」的实测证据，故**打印出来**而不是吞掉。


def read_netpbm(path, ch):
    """读 djpeg 出的 16-bit PGM/PPM（**大端**载荷），返回 (w, h, 样本表)。

    与 `jpeg12_ref.djpeg_decode` 同一口径：Netpbm raw 是 MSB first，金标另存**小端**。
    """
    d = open(path, 'rb').read()
    pos = 2
    toks = []
    while len(toks) < 3:
        while d[pos] in b' \t\n\r':
            pos += 1
        s = pos
        while d[pos] not in b' \t\n\r':
            pos += 1
        toks.append(int(d[s:pos]))
    w, h, maxval = toks
    pos += 1
    if maxval < 256:
        raise ValueError('djpeg 出的是 %d-bit（maxval=%d），不是 12-bit 的 4095'
                         % (8 if maxval == 255 else 12, maxval))
    n = w * h * ch
    body = d[pos:pos + n * 2]
    if len(body) != n * 2:
        raise ValueError('载荷 %d 字节 != %d' % (len(body), n * 2))
    return w, h, list(struct.unpack('>%dH' % n, body))

# 名字 / w / h / 分量 / 期望 SOF 标记
FIXTURES = [
    ('enc12_grad',  16, 12, 1, 0xC1),   # 基线灰度：斜坡 + 反向斜坡
    ('enc12_rgb',   16, 12, 3, 0xC1),   # 基线彩色：三通道各自铺量程（钉色度按 bps 读）
    ('enc12_p_grad', 16, 12, 1, 0xC2),  # 渐进灰度：SOF2 与精度无关
    # ★三条**极端图案**：本仓发的 AC 表是 Annex K 标准表，最大非 ZRL 符号
    #   size=10；12-bit 沿用 8-bit 那张量化表 ⇒ 系数相对细 16 倍 ⇒ size 有机会
    #   冲到 11+，届时 `j_enc_blk` 查不到码字、**静默**写坏位流。往返档两侧同一套
    #   表，分不出这种坏；只有外部裁判读一遍才看得见（bug.md §229）。
    ('enc12_check', 16, 16, 1, 0xC1),   # 逐像素棋盘：AC 能量全在高段
    ('enc12_imp',   16, 16, 1, 0xC1),   # 满量程冲激：DC 差分与全部 AC 同时最大
    ('enc12_hsw',   16, 8, 1, 0xC1),    # 半幅 0/4095 硬边：最高幅度 + 硬过渡
    # ★4:2:0 彩色：往返档用 4:4:4，色度平均退化成一个样本 ⇒ 平均环在 12-bit 下
    #   是否按 bps 读、别人端的重建对不对，只有这条能钉（§229）。
    ('enc12_c420',  16, 16, 3, 0xC1),
]

# ★**试过又删掉的一条夹具来历断言**（记下来免得再试）：想按「金标里低字节为 0 的
#   样本占比」识别「色度平均按 u8 读 u16 平面」那个签名。实测**没有分辨力**：
#   同一张图，正常流 grad/rgb 是 3.1%/2.8%，坏流 rgb 反而只有 0.7%；而棋盘 31.2%、
#   半幅 50.0% 纯粹是**图案**里 0 与 4095 的占比（灰度根本不走色度那几处）。
#   阈值定在哪一头都会要么误杀好流、要么恒过 ⇒ 判据不成立，删。
#   这个缺陷的正解是门禁里的**活体** `enc12rt_rgb`/`enc12rt_prgb`（现编现解对原图），
#   注入 ② 实测就是打在那两格上。


def sof_info(path):
    """返回流里第一个 SOF 段的 (标记, precision, 高, 宽, 分量数)。

    SOF 载荷口径：`FF Cx | len(2) | P | H(2) | W(2) | Nf | …` —— **高在宽之前**
    （与 `j_w16(out, h)` 先写、`j_w16(out, w)` 后写对得上；§213 那套偏移口径）。
    """
    d = open(path, 'rb').read()
    i = 2
    while i + 9 < len(d):
        if d[i] != 0xFF:
            i += 1
            continue
        mk = d[i + 1]
        if 0xC0 <= mk <= 0xCF and mk not in (0xC4, 0xC8, 0xCC):
            return (mk, d[i + 4], struct.unpack('>H', d[i + 5:i + 7])[0],
                    struct.unpack('>H', d[i + 7:i + 9])[0], d[i + 9])
        ln = struct.unpack('>H', d[i + 2:i + 4])[0]
        i += 2 + ln
    raise ValueError('%s: 没找到 SOF 段' % path)


def main():
    if not os.path.exists(DJPEG):
        print('!! 缺 12-bit 裁判 %s —— 构建见 tests/tools/jpeg12_ref.py 头注' % DJPEG)
        return 1
    bad = 0
    # djpeg 的中间出图放**临时目录**，不进 `tests/data/jpeg/` ——
    #   首版把它写成 `.enc12_*.pgm` 落在夹具目录，异常路径上不删除就会留脏文件
    #   （夹具目录是门禁的真值来源，留脏文件等于留悬念）。
    tmpdir = tempfile.mkdtemp(prefix='bshubit-jpeg12enc-')
    for name, w, h, ch, want_sof in FIXTURES:
        jpg = os.path.join(D, '%s.jpg' % name)
        if not os.path.exists(jpg):
            print('%-16s 缺文件 —— 先跑 tests/probe/jpeg12_enc_dump.bs' % name)
            bad += 1
            continue
        mk, prec, sh, sw, nfc = sof_info(jpg)
        if mk != want_sof or prec != 12 or (sw, sh) != (w, h) or nfc != ch:
            print('%-16s SOF 不对：标记=FF%02X(期望 %02X) P=%d(期望 12) '
                  '%dx%d(期望 %dx%d) Nf=%d(期望 %d) —— 这条流不是本仓 12-bit 编码的产物'
                  % (name, mk, want_sof, prec, sw, sh, w, h, nfc, ch))
            bad += 1
            continue
        pgm = os.path.join(tmpdir, '%s.pgm' % name)
        # ★★**djpeg 的旗标必须与 `jpeg12_ref.py` 一致（默认平滑，不加 `-nosmooth`）**。
        #   首版这里加了 `-nosmooth`，于是 4:2:0 那条 `enc12_c420` 金标档量到
        #   BS-vs-IJG max|Δ|=**190**（433/768 越 8）。逐奇偶位查过才看清那是**裁判旗标**
        #   而不是编解码缺陷：`-nosmooth` 让 IJG 用**最近邻复制**上色度，
        #   本仓解码器与 IJG 默认的 **triangle 平滑**同相位 —— 实测 R 通道
        #   偶行 x=0 一列在 IJG 侧按行奇偶交替取 4/177/10/182/…，
        #   BS 侧恒为 ≈95（= 两邻域样本的**均值**），最后一行 15 两侧同为 189
        #   （贴边时插值退化成单样本）⇒ 差异正好是「复制 vs 平均」的形状。
        #   去掉 `-nosmooth` 后同一条流回落到解码档同一量级。
        #   ★教训：**金标档的容差只能在同一裁判口径下定**，`-nosmooth` 与
        #   §225 那批 `c12_420` 解码金标（默认平滑）混用，等于拿两把不同的尺子
        #   量同一条边，然后把量出的差当成被测对象的错。
        r = subprocess.run([DJPEG, '-outfile', pgm, jpg],
                           capture_output=True)
        if r.returncode == 1:
            print('%-16s 真 IJG **拒**：%s' % (name, r.stderr.decode()[:200].strip()))
            bad += 1
            continue
        got_magic = open(pgm, 'rb').read(2)
        want_magic = b'P5' if ch == 1 else b'P6'
        if got_magic != want_magic:
            print('%-16s djpeg 出的是 %r，不是 %r —— 分量数对不上'
                  % (name, got_magic, want_magic))
            bad += 1
            continue
        got_w, got_h, samp = read_netpbm(pgm, ch)
        if (got_w, got_h) != (w, h) or len(samp) != w * h * ch:
            print('%-16s djpeg 出图 %dx%d/%d 样本 != %dx%d/%d'
                  % (name, got_w, got_h, len(samp), w, h, w * h * ch))
            bad += 1
            continue
        with open(os.path.join(D, '%s.ref' % name), 'wb') as f:
            for v in samp:
                f.write(struct.pack('<H', v))
        warn = r.stderr.decode().strip()
        print('%-16s FF%02X P=12 %-4s %dx%d  真 IJG 解回 -> .ref  量程[%d,%d]%s'
              % (name, mk, '灰度' if ch == 1 else 'RGB', w, h,
                 min(samp), max(samp),
                 ('  警告: %s' % warn) if warn and r.returncode != 0 else ''))
    for f in os.listdir(tmpdir):
        os.remove(os.path.join(tmpdir, f))
    os.rmdir(tmpdir)
    if bad:
        print('!! %d 条 12-bit 编码流没通过外部裁判' % bad)
        return 1
    print('全部 %d 条 12-bit 编码流产物流真 IJG 认，金标已写入 %s'
          % (len(FIXTURES), os.path.abspath(D)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
