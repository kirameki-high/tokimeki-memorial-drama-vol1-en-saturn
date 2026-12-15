/* truemotion1data.h comes from FFmpeg (LGPL 2.1 or later); see its header.
   TrueMotion 1 (RGB555, compression 8 = 2x2 blocks, deltaset 0, vectable 1) decoder + encoder.
   Decoder mirrors ffmpeg libavcodec/truemotion1.c (16-bit path). */
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
#include <stdio.h>
#include "truemotion1data.h"
#define W 288
#define H 144
#define PW (W/2)
static uint32_t ytab[1024], ctab[1024];
static int ydt[8], cdt[8];
static int cwlen[256]; static uint8_t cwent[256][4];
static int inited = 0;
static void init(void) {
    if (inited) return; inited = 1;
    for (int i = 0; i < 8; i++) { int v = ydt1[i]; v &= 0xFFFE; v = (int16_t)v / 2; ydt[i] = v; cdt[i] = cdt1[i]; }
    const uint8_t *t = pc_tbl2;
    for (int i = 0; i < 1024; i += 4) {
        int len = *t++ / 2, j;
        cwlen[i/4] = len;
        for (j = 0; j < len; j++) {
            uint8_t dp = *t++; cwent[i/4][j] = dp;
            int p1 = dp >> 4, p2 = dp & 15;
            int lo = ydt[p1]; lo += lo*32 + lo*1024; int hi = ydt[p2]; hi += hi*32 + hi*1024;
            ytab[i+j] = 0xfffffffe & (uint32_t)((lo + hi*(1U<<16))*2);
            int b = cdt[p2], r = cdt[p1]*1024; int l2 = b + r;
            ctab[i+j] = 0xfffffffe & (uint32_t)((l2 + l2*(1U<<16))*2);
        }
        ytab[i+j-1] |= 1; ctab[i+j-1] |= 1;
    }
}
int tm1_ydt(int i){init();return ydt[i];}
int tm1_cdt(int i){init();return cdt[i];}
int tm1_cw(int i, uint8_t *out){init(); memcpy(out,cwent[i],4); return cwlen[i];}

/* decode data (after header). frame: 288x144 uint16, in = previous, out = new. returns bytes of index stream consumed, -1 on overrun */
int tm1_decode_c(const uint8_t *data, int size, int keyframe, uint16_t *frame, int comp) {
    int bw = (comp == 3 || comp == 4) ? 4 : 2, bt = comp == 8 ? 0 : comp == 6 ? 1 : comp == 4 ? 2 : 3;
    init();
    uint32_t vert[PW]; memset(vert, 0, sizeof vert);
    const uint8_t *mb = data; int rowsz = ((W >> 2) + 7) >> 3;
    const uint8_t *ix = keyframe ? data : data + rowsz * (H >> 2);
    int ixsize = size - (ix - data), ii = 0, index; uint32_t pp, hp;
#define NEXT() { if (ii >= ixsize) return -1; index = ix[ii++] * 4; }
#define INC() { if (index >= 1023) return -2; index++; }
#define AP(tab) pp = tab[index]; hp += pp >> 1; if (pp & 1) { NEXT() if (!index) { NEXT() pp = tab[index]; hp += (pp >> 1) * 5; if (pp & 1) NEXT() else INC(); } } else INC();
#define OUT() { cur[k] = vert[k] + hp; vert[k] = cur[k]; k++; }
    NEXT();
    for (int y = 0; y < H; y++) {
        uint32_t *cur = (uint32_t *)(frame + y * W); int k = 0, mi = 0; uint8_t mbyte = 0, mask = 1;
        hp = 0;
        if (!keyframe) mbyte = mb[mi++];
        for (int x = 0; x < W; x += 4) {
            if (keyframe || !(mbyte & mask)) {
                switch (y & 3) {
                case 0: if (bw == 2) { AP(ctab) AP(ytab) OUT() AP(ctab) AP(ytab) OUT() } else { AP(ctab) AP(ytab) OUT() AP(ytab) OUT() } break;
                case 2: if (bt == 0) { AP(ctab) AP(ytab) OUT() AP(ctab) AP(ytab) OUT() } else if (bt == 2) { AP(ctab) AP(ytab) OUT() AP(ytab) OUT() } else { AP(ytab) OUT() AP(ytab) OUT() } break;
                default: AP(ytab) OUT() AP(ytab) OUT() break;
                }
            } else {
                vert[k] = cur[k]; k++; hp = cur[k] - vert[k]; vert[k] = cur[k]; k++;
            }
            if (!keyframe) { mask <<= 1; if (!mask) { mbyte = mb[mi++]; mask = 1; } }
        }
        if (((y + 1) & 3) == 0) mb += rowsz;
    }
    return ii;
}

int tm1_decode(const uint8_t *data, int size, int keyframe, uint16_t *frame) { return tm1_decode_c(data, size, keyframe, frame, 8); }
/* ---------------- encoder ---------------- */
/* per-slot choice: entry e (p1<<4|p2), escape q (p1<<4|p2) or -1 */
typedef struct { uint8_t e; int16_t q; } slot_t;
static slot_t *slots; static int nslots;
#define BIG 1e18
static void unpack(uint32_t v, int *c);
static double lam, escbytes = 2.0;
/* comps of a 15-bit pixel */
#define CR(p) (((p) >> 10) & 31)
#define CG(p) (((p) >> 5) & 31)
#define CB(p) ((p) & 31)
static double rate_e(int p1, int p2) { return (p1 == 0 && p2 == 0) ? 0.15 : (p1 == 0 || p2 == 0) ? 0.45 : 0.6; }
/* option value for index p (0..6) with optional escape q (0..6, or -1) */
static inline int val(const int *dt, int p, int q) { return dt[p] + (q >= 0 ? 5 * dt[q] : 0); }

/* choose best value for one luma component group: minimise sum over comps of (b[i]+v-t[i])^2, range-checked */
static double best_y1(const int *b, const int *t, int n, int esc, int *bp, int *bq) {
    double best = BIG;
    for (int q = esc ? 0 : -1; q < (esc ? 7 : 0); q++) for (int p = 0; p < 7; p++) {
        int v = val(ydt, p, q); double e = 0; int ok = 1;
        for (int i = 0; i < n; i++) { int o = b[i] + v; if (o < 0 || o > 31) { ok = 0; break; } double d = o - t[i]; e += d * d; }
        if (!ok) continue;
        if (e < best) { best = e; *bp = p; *bq = q; }
    }
    return best;
}
static double best_c1(const int *b, const int *t, int n, int esc, int *bp, int *bq) {
    double best = BIG;
    for (int q = esc ? 0 : -1; q < (esc ? 7 : 0); q++) for (int p = 0; p < 7; p++) {
        int v = val(cdt, p, q); double e = 0; int ok = 1;
        for (int i = 0; i < n; i++) { int o = b[i] + v; if (o < 0 || o > 31) { ok = 0; break; } double d = o - t[i]; e += d * d; }
        if (!ok) continue;
        if (e < best) { best = e; *bp = p; *bq = q; }
    }
    return best;
}
/* H state per pixel pair as comps: h[0..2]=lo r,g,b  h[3..5]=hi r,g,b ; vert similar */
static void addY(int *h, int vlo, int vhi) { h[0]+=vlo; h[1]+=vlo; h[2]+=vlo; h[3]+=vhi; h[4]+=vhi; h[5]+=vhi; }
static void addC(int *h, int vr, int vb) { h[0]+=vr; h[2]+=vb; h[3]+=vr; h[5]+=vb; }

/* choose Y for an output pair given base (vert+h) comps and target comps; returns err, sets slot */
static double chooseY(const int *base, const int *tg, slot_t *s, int *vlo, int *vhi) {
    double best = BIG;
    for (int esc = 0; esc < 2; esc++) {
        int p1=0,q1=-1,p2=0,q2=-1;
        double e1 = best_y1(base, tg, 3, esc, &p1, &q1), e2 = best_y1(base + 3, tg + 3, 3, esc, &p2, &q2);
        if (e1 >= BIG || e2 >= BIG) continue;
        if (esc && q1 < 0) q1 = 0; if (esc && q2 < 0) q2 = 0;
        if (esc && q1 == 0 && q2 == 0) continue;
        double c = e1 + e2 + lam * (rate_e(p1, p2) + (esc ? escbytes : 0));
        if (c < best) { best = c; s->e = p1 << 4 | p2; s->q = esc ? (q1 << 4 | q2) : -1; *vlo = val(ydt, p1, esc?q1:-1); *vhi = val(ydt, p2, esc?q2:-1); }
    }
    return best;
}
/* joint C + Y at rows 0/2 by coordinate descent */
static double chooseCY(const int *base, const int *tg, slot_t *sc, slot_t *sy, int *h) {
    double bestall = BIG; slot_t bc = {0,-1}, by = {0,-1}; int bvr=0,bvb=0,bylo=0,byhi=0;
    for (int cesc = 0; cesc < 2; cesc++) {
        int vr = 0, vb = 0, pr=0,qr=-1,pb=0,qb=-1;
        slot_t ty; int ylo = 0, yhi = 0; double ey = BIG;
        for (int it = 0; it < 3; it++) {
            int b2[6]; memcpy(b2, base, sizeof b2); b2[0]+=vr; b2[3]+=vr; b2[2]+=vb; b2[5]+=vb;
            ey = chooseY(b2, tg, &ty, &ylo, &yhi);
            if (ey >= BIG) break;
            /* r comps: lo r, hi r with y added */
            int br[2] = { base[0] + ylo, base[3] + yhi }, trr[2] = { tg[0], tg[3] };
            int bb[2] = { base[2] + ylo, base[5] + yhi }, tb[2] = { tg[2], tg[5] };
            double er = best_c1(br, trr, 2, cesc, &pr, &qr), eb = best_c1(bb, tb, 2, cesc, &pb, &qb);
            if (er >= BIG || eb >= BIG) { ey = BIG; break; }
            if (cesc && qr < 0) qr = 0; if (cesc && qb < 0) qb = 0;
            vr = val(cdt, pr, cesc?qr:-1); vb = val(cdt, pb, cesc?qb:-1);
        }
        if (ey >= BIG) continue;
        int b2[6]; memcpy(b2, base, sizeof b2); b2[0]+=vr; b2[3]+=vr; b2[2]+=vb; b2[5]+=vb;
        ey = chooseY(b2, tg, &ty, &ylo, &yhi);
        if (ey >= BIG) continue;
        if (cesc && qr == 0 && qb == 0) continue;
        double c = ey + lam * (rate_e(pr, pb) + (cesc ? escbytes : 0));
        if (c < bestall) { bestall = c; bc.e = pr << 4 | pb; bc.q = cesc ? (qr << 4 | qb) : -1; by = ty; bvr=vr; bvb=vb; bylo=ylo; byhi=yhi; }
    }
    if (bestall >= BIG) return BIG;
    *sc = bc; *sy = by; addC(h, bvr, bvb); addY(h, bylo, byhi);
    return bestall;
}
static uint32_t pky(int e){ int p1=e>>4,p2=e&15; int lo=ydt[p1]; lo+=lo*32+lo*1024; int hi=ydt[p2]; hi+=hi*32+hi*1024; return ((0xfffffffe & (uint32_t)((lo + hi*(1U<<16))*2)) >> 1); }
static uint32_t pkc(int e){ int p1=e>>4,p2=e&15; int b=cdt[p2], r=cdt[p1]*1024; int l2=b+r; return ((0xfffffffe & (uint32_t)((l2 + l2*(1U<<16))*2)) >> 1); }
static uint32_t apply_slot(uint32_t hp, slot_t s, int isc){ hp += isc ? pkc(s.e) : pky(s.e); if (s.q >= 0) hp += (isc ? pkc(s.q) : pky(s.q)) * 5; return hp; }
static int mism = 0;
int tm1_mismatch(void){ return mism; }
static void unpack(uint32_t v, int *c) { c[0]=CR(v); c[1]=CG(v); c[2]=CB(v); c[3]=CR(v>>16); c[4]=CG(v>>16); c[5]=CB(v>>16); }

/* pack slots into index bytes via DP. returns length */
static int pack(uint8_t *out, int maxout) {
    int N = nslots; double *f = malloc((N + 2) * sizeof(double)), *g = malloc((N + 2) * sizeof(double));
    int *fb = malloc((N+2)*sizeof(int)), *gb = malloc((N+2)*sizeof(int)); /* back pointers: encoded as (kind<<24)|(prev<<8)|cw */
    int *fp = malloc((N+2)*sizeof(int)), *gp = malloc((N+2)*sizeof(int));
    for (int i = 0; i <= N; i++) { f[i] = g[i] = BIG; }
    f[0] = 0;
    for (int s = 0; s <= N; s++) {
        /* g[s-1]: a codeword ended at slot s-1, escape pending */
        if (s >= 1 && g[s-1] < BIG) {
            int u = s - 1;
            if (slots[u].q < 0) { if (g[u] < f[s]) { f[s] = g[u]; fb[s] = 0; fp[s] = u; } }
            else {
                for (int c = 1; c < 256; c++) {
                    if (cwent[c][0] != slots[u].q) continue;
                    int L = cwlen[c];
                    if (L == 1) { if (g[u] + 2 < f[s]) { f[s] = g[u] + 2; fb[s] = 1 << 24 | c; fp[s] = u; } continue; }
                    if (u + L - 1 >= N) continue;
                    int ok = 1;
                    for (int j = 1; j < L; j++) { if (slots[u + j].e != cwent[c][j]) { ok = 0; break; } if (j < L - 1 && slots[u + j].q >= 0) { ok = 0; break; } }
                    if (!ok) continue;
                    int t = u + L - 1;
                    if (g[u] + 2 < g[t]) { g[t] = g[u] + 2; gb[t] = 1 << 24 | c; gp[t] = u; }
                }
            }
        }
        if (s >= N || f[s] >= BIG) continue;
        for (int c = 1; c < 256; c++) {
            int L = cwlen[c]; if (s + L > N) continue;
            int ok = 1;
            for (int j = 0; j < L; j++) { if (slots[s + j].e != cwent[c][j]) { ok = 0; break; } if (j < L - 1 && slots[s + j].q >= 0) { ok = 0; break; } }
            if (!ok) continue;
            int t = s + L - 1;
            if (f[s] + 1 < g[t]) { g[t] = f[s] + 1; gb[t] = 0 << 24 | c; gp[t] = s; }
        }
    }
    /* the last slot's g must resolve into f[N] (handled in loop when s==N) */
    if (f[N] >= BIG) { free(f); free(g); free(fb); free(gb); free(fp); free(gp); return -1; }
    /* backtrack: build byte list reversed */
    int cap = (int)f[N] + 8; uint8_t *rev = malloc(cap); int n = 0;
    /* state: in f at s */
    int s = N, inf = 1;
    while (!(inf && s == 0)) {
        if (inf) {
            int k = fb[s] >> 24, c = fb[s] & 0xffffff, u = fp[s];
            if (k == 1) { rev[n++] = c; rev[n++] = 0; }
            s = u; inf = 0; /* now at g[u] */
        } else {
            int k = gb[s] >> 24, c = gb[s] & 0xffffff, p = gp[s];
            if (k == 0) { rev[n++] = c; s = p; inf = 1; }
            else { rev[n++] = c; rev[n++] = 0; s = p; inf = 0; }
        }
    }
    int len = 0;
    for (int i = n - 1; i >= 0; i--) { if (len >= maxout) { len = -1; break; } out[len++] = rev[i]; }
    free(rev); free(f); free(g); free(fb); free(gb); free(fp); free(gp);
    return len;
}

/* encode. target, recon: 288x144 15-bit pixels. recon in=previous decoded frame, out=new decoded.
   skipmask: 72x36 blocks, 1 = may skip (copy). For keyframes ignored. returns data length (change bits + index stream). */
int tm1_encode(const uint16_t *target, uint16_t *recon, const uint8_t *skipmask, int keyframe, double lambda_, uint8_t *out, int maxout) {
    init(); lam = lambda_; mism = 0;
    int rowsz = ((W >> 2) + 7) >> 3, nb = keyframe ? 0 : rowsz * (H >> 2);
    if (!slots) slots = malloc(sizeof(slot_t) * W * H);
    nslots = 0;
    uint32_t vert[PW]; memset(vert, 0, sizeof vert);
    if (!keyframe) memset(out, 0, nb);
    for (int y = 0; y < H; y++) {
        uint32_t *cur = (uint32_t *)(recon + y * W); const uint32_t *tg32 = (const uint32_t *)(target + y * W);
        uint32_t hp = 0; int k = 0; int hc[6] = {0,0,0,0,0,0};
        for (int x = 0; x < W; x += 4) {
            int bx = x >> 2, by = y >> 2;
            int skip = !keyframe && skipmask[by * (W/4) + bx];
            if (skip) {
                if ((y & 3) == 0) out[by * rowsz + (bx >> 3)] |= 1 << (bx & 7);
                vert[k] = cur[k]; k++;
                { int c2[6], a2[6]; unpack(cur[k], c2); unpack(vert[k], a2); for (int i = 0; i < 6; i++) hc[i] = c2[i] - a2[i]; }
                hp = cur[k] - vert[k]; vert[k] = cur[k]; k++;
                continue;
            }
            for (int pr = 0; pr < 2; pr++) {
                int base[6], tg[6], want[6], got[6];
                { int vc[6]; unpack(vert[k], vc); for (int i = 0; i < 6; i++) base[i] = vc[i] + hc[i]; }
                unpack(tg32[k], tg);
                int h0[6] = {0,0,0,0,0,0};
                if ((y & 3) == 0 || (y & 3) == 2) {
                    slot_t sc, sy;
                    double e = chooseCY(base, tg, &sc, &sy, h0);
                    if (e >= BIG) return -3;
                    slots[nslots++] = sc; slots[nslots++] = sy;
                    hp = apply_slot(hp, sc, 1); hp = apply_slot(hp, sy, 0);
                } else {
                    slot_t sy; int vlo, vhi;
                    double e = chooseY(base, tg, &sy, &vlo, &vhi);
                    if (e >= BIG) return -3;
                    addY(h0, vlo, vhi); slots[nslots++] = sy;
                    hp = apply_slot(hp, sy, 0);
                }
                uint32_t o = vert[k] + hp;
                for (int i = 0; i < 6; i++) { want[i] = base[i] + h0[i]; hc[i] += h0[i]; }
                unpack(o, got);
                if (memcmp(want, got, sizeof want)) mism++;
                if (getenv("TMDBG") && y == atoi(getenv("TMDBG")) && k < 5) { fprintf(stderr, "y%d k%d base %d %d %d|%d %d %d tg %d %d %d|%d %d %d want %d %d %d|%d %d %d slots", y, k, base[0],base[1],base[2],base[3],base[4],base[5], tg[0],tg[1],tg[2],tg[3],tg[4],tg[5], want[0],want[1],want[2],want[3],want[4],want[5]); for (int z = nslots - 2; z < nslots; z++) fprintf(stderr, " %02x/%d", slots[z].e, slots[z].q); fprintf(stderr, "\n"); }
                cur[k] = o; vert[k] = o; k++;
            }
        }
    }
    int n = pack(out + nb, maxout - nb - 2);
    if (n < 0) return -5;
    out[nb + n] = 1; /* trailing index so the decoder's final fetch stays in bounds */
    return nb + n + 1;
}
