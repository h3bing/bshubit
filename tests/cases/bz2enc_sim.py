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
import os as _os
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
import struct, bz2

def rle1(b):
    o=bytearray(); i=0
    while i<len(b):
        r=1
        while i+r<len(b) and b[i+r]==b[i] and r<259: r+=1
        if r>=4: o+=bytes([b[i]]*4)+bytes([r-4])
        else: o+=bytes([b[i]]*r)
        i+=r
    return bytes(o)

def bwt(s):
    n=len(s)
    rots=sorted(range(n), key=lambda i: s[i:]+s[:i])
    last=bytes(s[(i+n-1)%n] for i in rots)
    op=rots.index(0)
    return last,op

def enc(data):
    out=bytearray(b"BZh9")
    crc_all=0
    off=0
    while off<len(data):
        clen=min(len(data)-off, 600000)
        chunk=data[off:off+clen]
        r=rle1(chunk)
        last,op=bwt(r)
        seq=sorted(set(r))
        mtf=bytearray(seq)
        nsym=0; zr=0; syms=[]
        for b in last:
            v=mtf.index(b)
            if v==0: zr+=1
            else:
                while zr>0:
                    d=((zr-1)&1)+1; syms.append(d-1); zr=(zr-d)//2
                syms.append(v+1)
                mtf.pop(v); mtf.insert(0,b)
        while zr>0:
            d=((zr-1)&1)+1; syms.append(d-1); zr=(zr-d)//2
        syms.append(len(seq)+1)
        nsym=len(syms)
        bcrc=0xffffffff
        for b in chunk:
            c=bcrc
            c^=b<<24
            for _ in range(8):
                if c&0x80000000: c=((c<<1)^0x04C11DB7)&0xffffffff
                else: c=(c<<1)&0xffffffff
            bcrc=c
        bcrc^=0xffffffff
        bits=[]
        def pb(v,n):
            for i in range(n-1,-1,-1): bits.append((v>>i)&1)
        pb(0x31415926,32); pb(0x5359,16)
        pb((bcrc>>24)&255,8); pb((bcrc>>16)&255,8); pb((bcrc>>8)&255,8); pb(bcrc&255,8)
        pb(0,1); pb(op,24)
        used=set(r)
        gmap=0
        for g in range(16):
            if any((g*16+h) in used for h in range(16)): gmap|=1<<(15-g)
        pb(gmap,16)
        for g in range(16):
            if gmap&(1<<(15-g)):
                bm=0
                for h in range(16):
                    if (g*16+h) in used: bm|=1<<(15-h)
                pb(bm,16)
        pb(2,3)
        nsel=(nsym+49)//50
        pb(nsel,15)
        for _ in range(nsel): pb(0,1)
        L=1
        while (1<<L)<len(seq)+2: L+=1
        for _ in range(2):
            pb(L,5)
            for _ in range(len(seq)+2): pb(0,1)
        for s in syms: pb(s,L)
        while len(bits)%8: bits.append(0)
        for i in range(0,len(bits),8):
            v=0
            for j in range(8): v=(v<<1)|bits[i+j]
            out.append(v)
        crc_all=(((crc_all<<1)|(crc_all>>31))^bcrc)&0xffffffff
        off+=clen
    bits2=[]
    def pb2(v,n):
        for i in range(n-1,-1,-1): bits2.append((v>>i)&1)
    pb2(0x17724538,32); pb2(0x5090,16)
    pb2((crc_all>>24)&255,8); pb2((crc_all>>16)&255,8); pb2((crc_all>>8)&255,8); pb2(crc_all&255,8)
    while len(bits2)%8: bits2.append(0)
    for i in range(0,len(bits2),8):
        v=0
        for j in range(8): v=(v<<1)|bits2[i+j]
        out.append(v)
    return bytes(out)

raw=open(_ROOT + "/tests/data/lz4/text.raw","rb").read()
z=enc(raw)
open(str(_TEMP / "py_enc.bz2"),"wb").write(z)
try:
    d=bz2.decompress(z)
    print("python sim: bz2 OK len",len(d),"eq_raw",d==raw)
except Exception as e:
    print("python sim: bz2 FAIL",e)
