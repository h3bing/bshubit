#!/bin/bash
# ================================================================
# 证书链「交叉签名止锚」门禁（2026-11-27 新增，账本 T-CRYPTO-XSIGN）
#
# 病（want 原文）：公网上真实存在的一条链 —— 服务器发下的**链末是「被老根签的根 R'」**，
# 而本机信任库里躺的是**「自签的同一根 R」**。两份的 issuer 与签名不同，但 subject 与 SPKI
# **逐字节相同**（同一个实体）。旧实现只会两种止锚形状：① 链末由某张锚签发、③ 链末字节
# **整张**等于某张锚；它认不出「同名同公钥」这一形，于是判决 `-85`（细分 4 = 链末找不到
# 信任锚）。实测 GlobalSign Root R46 的交叉链正是这一形：`*.longcat.chat ← R46 DV TLS CA
# ← Root R46(交叉版)`，信任库里有自签的 `Root R46`，而旧实现连不上。
#
# 修法（L4-domain/crypto/hub_chain.bs 判据 4 的第④形 + hub_trust 的 hub_trust_find_subj_key）：
# 链末与某张锚**同名同公钥**（subject 与 SPKI 的 DER 都全等）时，在该锚处终止、**跳过对
# 链末的那一次验签**（那次签名由老根签，拿同名同公钥的锚去验必然 -85/6）。与判据 4 的第③形
# 同一信任逻辑，只是匹配从「整张字节」放宽到「名字 + 公钥」。
#
# 本门禁现场用 openssl 合成这样一条链（老根 O / 自签根 R / 交叉版 R' / 中间 I / 叶子 L），
# 再喂 hub_chain_verify，钉四正两反。证书每次现签，所以只比**判决码**、不写金标字节：
#   ① 链=[L,I]     信任=[R]             → 0     （判据 4 第①形，两张链，不回归）
#   ② 链=[L,I,R']  信任=[R]             → 0     （判据 4 第④形，★本次修复点）
#   ③ 链=[L,I,R]   信任=[R]             → 0     （判据 4 第②形，自签根也随链发下）
#   ④ 链=[L,I,R']  信任=[R2]（同名异键）→ 非 0  （反例：同名的**别的**根不许被当锚放行）
#   ⑤ 链=[L,I,R']  信任=[]              → 非 0  （反例：空信任库）
#   ⑥ 链=[L,I,R']  信任=[R]  主机名错    → 非 0  （反例：止锚之后叶子主机名照判，没被跳过）
# 另把「openssl verify 自己的判决」也量一遍（外部裁判）：① ② ③ 必须 OK、④ 必须失败，
# 本层与它对账 —— 若哪天 openssl 改了建链口径、或本层放宽过了头，这一行会先红。
#
# 缺 openssl / python3 / bin/bscc 时**红**（这一腿等于没跑），与 Makefile「测试侧缺依赖
# 会红，不静默跳过」同口径；bin/bscc 未构建则提示先 make。
#
# 用法: bash tests/crypto_crosssign.sh
# ================================================================
cd "$(dirname "$0")/.." || exit 1

# ---- Git Bash/MSYS 的两个路径地雷（§421 记；不改这两处本门在 Windows 上必红）----
# ① `-subj "/CN=..."` 以 / 开头，被 MSYS 当 Unix 路径改写成 `C:/Program Files/Git/CN=...`
#    （实测报错原文：subject name is expected to be in the format ...），故按子串豁免转换。
# ② `<(printf ...)` 交出的 `/proc/<pid>/fd/N` 伪路径对原生 openssl.exe 不可见
#    （BIO_new_file 打不开）⇒ extfile 一律落**实文件**，不用进程替换。
case "$(uname -s 2>/dev/null)" in
    MINGW*|MSYS*|CYGWIN*) export MSYS2_ARG_CONV_EXCL="${MSYS2_ARG_CONV_EXCL:+$MSYS2_ARG_CONV_EXCL;}/CN=" ;;
esac

BSCC="${BSCC:-bin/bscc}"

miss=0
for t in openssl python3; do
    command -v "$t" >/dev/null 2>&1 || { echo "!! 缺工具 $t（这一腿等于没跑）"; miss=1; }
done
if [ ! -x "$BSCC" ]; then echo "!! 缺编译器 $BSCC（先 make）"; miss=1; fi
if [ "$miss" -eq 1 ]; then echo "RESULT: FAIL"; exit 1; fi

W=$(mktemp -d)
trap 'rm -rf "$W"' EXIT

CN="Bshu Cross Root R46"
gen() {  # 现场合成一条交叉签名链
    openssl req -x509 -newkey rsa:2048 -keyout "$W/o.key" -out "$W/o.pem" -nodes -days 3650 \
      -subj "/CN=Bshu Cross Old Root" \
      -addext "basicConstraints=critical,CA:TRUE" \
      -addext "keyUsage=critical,keyCertSign,cRLSign" >/dev/null 2>&1 || return 1
    openssl genrsa -out "$W/k.key" 2048 >/dev/null 2>&1 || return 1
    openssl req -new -key "$W/k.key" -subj "/CN=$CN" -out "$W/k.csr" >/dev/null 2>&1 || return 1
    # 自签根 R（subject 与后面那些都取自同一 CSR，保证名字字节一致）
    openssl req -x509 -in "$W/k.csr" -key "$W/k.key" -days 3650 -out "$W/R.pem" \
      -addext "basicConstraints=critical,CA:TRUE" \
      -addext "keyUsage=critical,keyCertSign,cRLSign" >/dev/null 2>&1 || return 1
    # 交叉版 R'（由老根 O 签，公钥仍是 K）
    printf 'basicConstraints=critical,CA:TRUE\nkeyUsage=critical,keyCertSign,cRLSign\n' > "$W/x_r.ext"
    openssl x509 -req -in "$W/k.csr" -CA "$W/o.pem" -CAkey "$W/o.key" -CAcreateserial \
      -days 3650 -out "$W/Rp.pem" \
      -extfile "$W/x_r.ext" >/dev/null 2>&1 || return 1
    # 反例根 R2（与 R 同名、换一把键）
    openssl genrsa -out "$W/k2.key" 2048 >/dev/null 2>&1 || return 1
    openssl req -new -key "$W/k2.key" -subj "/CN=$CN" -out "$W/k2.csr" >/dev/null 2>&1 || return 1
    openssl req -x509 -in "$W/k2.csr" -key "$W/k2.key" -days 3650 -out "$W/R2.pem" \
      -addext "basicConstraints=critical,CA:TRUE" \
      -addext "keyUsage=critical,keyCertSign,cRLSign" >/dev/null 2>&1 || return 1
    # 中间 I（由 R 签）
    openssl genrsa -out "$W/i.key" 2048 >/dev/null 2>&1 || return 1
    openssl req -new -key "$W/i.key" -subj "/CN=Bshu Cross Intermediate" -out "$W/i.csr" >/dev/null 2>&1 || return 1
    printf 'basicConstraints=critical,CA:TRUE,pathlen:0\nkeyUsage=critical,keyCertSign,cRLSign\n' > "$W/x_i.ext"
    openssl x509 -req -in "$W/i.csr" -CA "$W/R.pem" -CAkey "$W/k.key" -CAcreateserial \
      -days 3650 -out "$W/I.pem" \
      -extfile "$W/x_i.ext" >/dev/null 2>&1 || return 1
    # 叶子 L（由 I 签，SAN=cross.example）
    openssl genrsa -out "$W/l.key" 2048 >/dev/null 2>&1 || return 1
    openssl req -new -key "$W/l.key" -subj "/CN=cross.example" -out "$W/l.csr" >/dev/null 2>&1 || return 1
    printf 'basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature\nextendedKeyUsage=serverAuth\nsubjectAltName=DNS:cross.example\n' > "$W/x_l.ext"
    openssl x509 -req -in "$W/l.csr" -CA "$W/I.pem" -CAkey "$W/i.key" -CAcreateserial \
      -days 3650 -out "$W/L.pem" \
      -extfile "$W/x_l.ext" >/dev/null 2>&1 || return 1
    return 0
}
gen || { echo "!! 现场合成交叉签名链失败（openssl 不可用或版本不符）"; echo "RESULT: FAIL"; exit 1; }

# ---- 外部裁判：openssl verify 的判决（与本层对账） ----
# 用法: ossl <CA> [untrusted…]  → 印 0=OK / 1=FAIL
ossl() {
    local ca="$1"; shift
    local u=()
    for f in "$@"; do u+=(-untrusted "$W/$f.pem"); done
    if openssl verify -CAfile "$W/$ca.pem" "${u[@]}" "$W/L.pem" >/dev/null 2>&1; then echo 0; else echo 1; fi
}
OSSL_1=$(ossl R I)
OSSL_2=$(ossl R I Rp)
OSSL_3=$(ossl R I R)
OSSL_4=$(ossl R2 I Rp)

# ---- 生成 BS 探针（证书 DER 以 hex 内嵌，编译运行拿本层判决） ----
python3 - "$W" > "$W/probe.bs" <<'PY'
import subprocess, sys
W = sys.argv[1]
def hexof(p):
    return subprocess.run(['openssl','x509','-in',p,'-outform','DER'],
                          capture_output=True).stdout.hex()
v = {'R':hexof(W+'/R.pem'), 'RP':hexof(W+'/Rp.pem'), 'R2':hexof(W+'/R2.pem'),
     'I':hexof(W+'/I.pem'), 'L':hexof(W+'/L.pem')}
tpl = r'''# 生成物：tests/crypto_crosssign.sh 的探针，勿手改
import "core.bs"
import "L1-base/hub_ptr.bs"
import "L1-base/hub_text.bs"
import "L4-domain/crypto/hub_crerr.bs"
import "L4-domain/crypto/hub_x509.bs"
import "L4-domain/crypto/hub_trust.bs"
import "L4-domain/crypto/hub_chain.bs"

const FX_R_HEX: Ptr = "@R@"
const FX_RP_HEX: Ptr = "@RP@"
const FX_R2_HEX: Ptr = "@R2@"
const FX_I_HEX: Ptr = "@I@"
const FX_L_HEX: Ptr = "@L@"
const FX_HOST: Ptr = "cross.example"

fn fx_bin(hex: Ptr) -> Ptr:
    let n: I32 = hub_strlen(hex) / 2
    let out: Ptr = ptr_calloc(1, n as U64)
    hub_text_hex_to_bin(hex, out, n)
    return out

fn fx_n(hex: Ptr) -> I32:
    return hub_strlen(hex) / 2

fn yes(b: Bool) -> I32:
    when b:
        return 1
    return 0

fn check(tag: Ptr, rc: I32, want: I32) -> I32:
    let ok: I32 = yes(rc == want)
    hub_println(hub_format("%s rc=%d want=%d ok=%d" as Ptr, tag, rc, want, ok) as Ptr)
    when ok == 0:
        return 1
    return 0

fn checknz(tag: Ptr, rc: I32) -> I32:
    let ok: I32 = yes(rc != 0)
    hub_println(hub_format("%s rc=%d ok=%d" as Ptr, tag, rc, ok) as Ptr)
    when ok == 0:
        return 1
    return 0

fn addchain(c: Ptr, d: Ptr, n: I32, a: Ptr):
    hub_chain_add(c, d, n, a)
    return

fn verify(trust: Ptr, c: Ptr, now: I64, host: Ptr, hostn: I32) -> I32:
    let why: Ptr = ptr_calloc(4, 1)
    let rc: I32 = hub_chain_verify(c, trust, now, host, hostn, why)
    ptr_free(why)
    return rc

fn main() -> I32:
    let R: Ptr = fx_bin(FX_R_HEX)
    let Rn: I32 = fx_n(FX_R_HEX)
    let RP: Ptr = fx_bin(FX_RP_HEX)
    let RPn: I32 = fx_n(FX_RP_HEX)
    let R2: Ptr = fx_bin(FX_R2_HEX)
    let R2n: I32 = fx_n(FX_R2_HEX)
    let I: Ptr = fx_bin(FX_I_HEX)
    let In: I32 = fx_n(FX_I_HEX)
    let L: Ptr = fx_bin(FX_L_HEX)
    let Ln: I32 = fx_n(FX_L_HEX)
    let now: I64 = hub_time_now()
    let host: Ptr = FX_HOST
    let hostn: I32 = hub_strlen(host)
    let badhost: Ptr = "wrong.example" as Ptr
    let badhostn: I32 = hub_strlen(badhost)
    let a: Ptr = ptr_calloc(4, 1)
    let fails: I32 = 0
    let trR: Ptr = hub_trust_new()
    hub_trust_add_der(trR, R, Rn, a)
    let trR2: Ptr = hub_trust_new()
    hub_trust_add_der(trR2, R2, R2n, a)
    let trE: Ptr = hub_trust_new()
    let c1: Ptr = hub_chain_new()
    addchain(c1, L, Ln, a)
    addchain(c1, I, In, a)
    fails = fails + check("cross.2chain" as Ptr, verify(trR, c1, now, host, hostn), 0)
    let c2: Ptr = hub_chain_new()
    addchain(c2, L, Ln, a)
    addchain(c2, I, In, a)
    addchain(c2, RP, RPn, a)
    fails = fails + check("cross.3chain.cross" as Ptr, verify(trR, c2, now, host, hostn), 0)
    let c3: Ptr = hub_chain_new()
    addchain(c3, L, Ln, a)
    addchain(c3, I, In, a)
    addchain(c3, R, Rn, a)
    fails = fails + check("cross.3chain.self" as Ptr, verify(trR, c3, now, host, hostn), 0)
    fails = fails + checknz("cross.wrongkey" as Ptr, verify(trR2, c2, now, host, hostn))
    fails = fails + checknz("cross.empty" as Ptr, verify(trE, c2, now, host, hostn))
    fails = fails + checknz("cross.badhost" as Ptr, verify(trR, c2, now, badhost, badhostn))
    when fails == 0:
        hub_println("CROSSSIGN PASS" as Ptr)
    else:
        hub_println(hub_format("CROSSSIGN FAIL n=%d" as Ptr, fails) as Ptr)
    return fails
'''
for k, val in v.items():
    tpl = tpl.replace("@" + k + "@", val)
sys.stdout.write(tpl)
PY

"$BSCC" "$W/probe.bs" --run --quiet > "$W/out" 2>&1
brc=$?

echo "--- openssl verify（外部裁判）：①=$OSSL_1 ②=$OSSL_2 ③=$OSSL_3 ④=$OSSL_4（want 0 0 0 1）"
sed 's/^/    本层: /' "$W/out"

fail=0
[ "$OSSL_1" = 0 ] || { echo "!! 外部裁判①不合：openssl 判两链失败（夹具或 openssl 行为变了）"; fail=1; }
[ "$OSSL_2" = 0 ] || { echo "!! 外部裁判②不合：openssl 判交叉链失败"; fail=1; }
[ "$OSSL_3" = 0 ] || { echo "!! 外部裁判③不合：openssl 判带自签根的三链失败"; fail=1; }
[ "$OSSL_4" = 1 ] || { echo "!! 外部裁判④不合：openssl 判「同名异键」通过（那反例就不成立了）"; fail=1; }
grep -q "CROSSSIGN PASS" "$W/out" || { echo "!! 本层判决未全过（见上）；bscc rc=$brc"; fail=1; }

if [ "$fail" -eq 0 ]; then
    echo "RESULT: PASS（交叉签名止锚：② 通过，④⑤⑥ 拒绝，与 openssl 对账一致）"
    exit 0
fi
echo "RESULT: FAIL"
exit 1
