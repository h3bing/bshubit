/* IJG jdarith.c 的 arith_decode **逐字抽出**，做成独立参照实现，
 * 用来和 Python 探针的逐位状态演化对拍。
 * 目的：BS/Python 侧的 QM 解码「解出噪声且不报错」，靠读代码看不出
 * 哪一步偏了；把 IJG 的原函数摆出来逐状态比对，差一个字段就现形。
 *
 * 抽出范围：jdarith.c 的 LOCAL(int) arith_decode(...) 及其用到的
 * get_byte()（原始字节读，不做 0xFF 解 stuffing —— stuffing 在
 * arith_decode 里做）。
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

typedef int64_t JLONG;
typedef uint8_t JSAMPLE;

/* ---- 与 IJG 相同的常量 ---- */
#define SCALEBITS 16
#define ONE_HALF  ((JLONG)1 << (SCALEBITS - 1))
#define FIX(x)    ((JLONG)((x) * (1L << SCALEBITS) + 0.5))
#define MAXJSAMPLE 255
#define CENTERJSAMPLE 128

/* IJG jaricom.c 的 jpeg_aritab（压法 (Qe<<16)|(NM<<8)|(SW<<7)|NL） */
extern const JLONG jpeg_aritab[];

/* ---- 算术解码器状态（对应 IJG 的 arith_entropy_ptr）---- */
typedef struct {
    JLONG c;      /* 码寄存器 */
    JLONG a;      /* 区间寄存器 */
    int ct;       /* 位移计数 */
    const unsigned char *data;
    int pos;
    int n;
    int unread_marker;
} arith_entropy;

static int get_byte(arith_entropy *e) {
    if (e->pos >= e->n) return 0;
    return e->data[e->pos++];
}

/* ★与 IJG jdarith.c 的 arith_decode **逐字相同*** */
static int g_trace = 0;
static int arith_decode(arith_entropy *e, unsigned char *st) {
    register unsigned char nl, nm;
    register JLONG qe, temp;
    register int sv, data;

    while (e->a < 0x8000L) {
        if (--e->ct < 0) {
            if (e->unread_marker)
                data = 0;
            else {
                data = get_byte(e);
                if (data == 0xFF) {
                    do data = get_byte(e);
                    while (data == 0xFF);
                    if (data == 0)
                        data = 0xFF;
                    else {
                        e->unread_marker = data;
                        data = 0;
                    }
                }
            }
            e->c = (e->c << 8) | data;
            if ((e->ct += 8) < 0)
                if (++e->ct == 0)
                    e->a = 0x8000L;
        }
        e->a <<= 1;
    }

    sv = *st;
    qe = jpeg_aritab[sv & 0x7F];
    nl = qe & 0xFF;  qe >>= 8;
    nm = qe & 0xFF;  qe >>= 8;

    temp = e->a - qe;
    e->a = temp;
    temp <<= e->ct;
    if (e->c >= temp) {
        e->c -= temp;
        if (e->a < qe) {
            e->a = qe;
            *st = (sv & 0x80) ^ nm;
        } else {
            e->a = qe;
            *st = (sv & 0x80) ^ nl;
            sv ^= 0x80;
        }
    } else if (e->a < 0x8000L) {
        if (e->a < qe) {
            *st = (sv & 0x80) ^ nl;
            sv ^= 0x80;
        } else {
            *st = (sv & 0x80) ^ nm;
        }
    }
    if (g_trace) {
        g_trace--;
        printf("  C dec sv=%d qe=0x%llx nl=%d nm=%d -> %d a=0x%llx c=0x%llx ct=%d pos=%d\n",
               sv, (unsigned long long)qe, nl, nm, sv >> 7,
               (unsigned long long)e->a, (unsigned long long)e->c, e->ct, e->pos);
    }
    return sv >> 7;
}

int main(int argc, char **argv) {
    if (argc < 2) { fprintf(stderr, "usage: ref <file.jpg>\n"); return 1; }
    FILE *f = fopen(argv[1], "rb");
    if (!f) { perror("open"); return 1; }
    static unsigned char buf[1 << 20];
    int n = (int)fread(buf, 1, sizeof buf, f);
    fclose(f);

    /* 找 SOS，取熵数据起点 */
    int p = 2, estart = -1;
    while (p + 3 < n) {
        if (buf[p] != 0xFF) { p++; continue; }
        int m = buf[p + 1];
        if (m == 0xD9) break;
        if (m == 0xDA) { estart = p + 2 + ((buf[p+2] << 8) | buf[p+3]); break; }
        p += 2 + ((buf[p + 2] << 8) | buf[p + 3]);
    }
    if (estart < 0) { fprintf(stderr, "no SOS\n"); return 1; }

    arith_entropy e;
    memset(&e, 0, sizeof e);
    e.c = 0; e.a = 0; e.ct = -16;
    e.data = buf; e.pos = estart; e.n = n;

    unsigned char dcst[64];
    memset(dcst, 0, sizeof dcst);
    unsigned char fixd[4];
    memset(fixd, 0, sizeof fixd);
    fixd[0] = 113;

    int dcc = 0, last = 0;
    g_trace = 60;
    for (int blk = 0; blk < 3; blk++) {
        unsigned char *st = dcst + dcc;
        int m, sign;
        if (arith_decode(&e, st) == 0) {
            dcc = 0;
        } else {
            sign = arith_decode(&e, st + 1);
            st += 2; st += sign;
            if ((m = arith_decode(&e, st)) != 0) {
                st = dcst + 20;
                while (arith_decode(&e, st)) {
                    if ((m <<= 1) == 0x8000) { fprintf(stderr, "overflow\n"); return 2; }
                    st += 1;
                }
            }
            if (m < ((1L << 0) >> 1)) dcc = 0;
            else if (m > ((1L << 1) >> 1)) dcc = 12 + (sign * 4);
            else dcc = 4 + (sign * 4);
            int v = m;
            st += 14;
            while (m >>= 1)
                if (arith_decode(&e, st)) v |= m;
            v += 1; if (sign) v = -v;
            last = (last + v) & 0xffff;
            printf("  C DC: m=%d sign=%d v=%d last=%d dcc=%d\n", m, sign, v, (int)(short)last, dcc);
        }
        printf("blk %d: DC=%d dcc=%d last=%d  a=0x%llx c=0x%llx ct=%d pos=%d\n",
               blk, (int)(short)last, dcc, (int)(short)last,
               (unsigned long long)e.a, (unsigned long long)e.c, e.ct, e.pos);
    }
    return 0;
}
