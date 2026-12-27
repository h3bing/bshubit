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
class BR:
    def __init__(s,d):
        s.d=d; s.p=4; s.b=0; s.c=0
    def bit(s):
        if s.c==0:
            s.b=s.d[s.p]; s.p+=1; s.c=8
        s.c-=1
        return (s.b>>s.c)&1
    def bits(s,n):
        v=0
        for _ in range(n): v=(v<<1)|s.bit()
        return v

def parse(fn):
    d=open(fn,"rb").read()
    r=BR(d)
    m48=r.bits(48)
    crc=r.bits(32)
    rnd=r.bits(1)
    op=r.bits(24)
    gmap=r.bits(16)
    used=[]
    for g in range(16):
        if (gmap>>(15-g))&1:
            bm=r.bits(16)
            for h in range(16):
                if (bm>>(15-h))&1: used.append(g*16+h)
    ng=r.bits(3); ns=r.bits(15)
    sels=[]
    for i in range(ns):
        j=0
        while j<ng and r.bit(): j+=1
        sels.append(j)
    print("%s: len=%d magic=%x crc=%x rand=%d origPtr=%d gmap=%x nused=%d alphaSize=%d ng=%d ns=%d" % (fn,len(d),m48,crc,rnd,op,gmap,len(used),len(used)+2,ng,ns))
    print("  sels=",sels[:10],"...")
    # Read code lengths for each group
    for gi in range(ng):
        L=r.bits(5)
        print("  group",gi,"codelen",L)
        for ai in range(len(used)+2):
            d_bit=r.bit()
            if d_bit==1:
                e=r.bit()
                # adjust
        print("  (skipped delta detail)")
    return r

parse(str(_TEMP / "ref.bz2"))
parse(str(_TEMP / "bs_bz2_enc_gate/text.my.bz2"))
