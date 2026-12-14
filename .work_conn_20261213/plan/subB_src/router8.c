/* router.c -- 6-layer grid A* router for the 74CNN backplane (offline planning only)
 *
 * Units: tenths of a mil (0.1 mil) as integers.
 * Grid  : 2 mil pitch.  cell (i,j) center = (20i+10, -(20j+10)) tenths
 * Layers: 0..5
 *
 * Clearance model (conservative vs. the real requirement):
 *   track centerline -> other net track centerline : >= 140 (14.0)  [req 12.0]
 *   track centerline -> other pad center          : >= pad_r+115    [req pad_r+90]
 *   track centerline -> other via center          : >= 215         [req 190]
 *   via center       -> any pad center            : >= 505         [req 493.1]
 *   via center       -> other via center          : >= 275         [req 260]
 *   copper to board edge: track >= 160, via >= 230                 [req 150/220]
 * (extra 1.5-2.0 mil slack absorbs the 45-degree corner chamfers inserted
 *  during post-processing)
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <math.h>

#define W 6300
#define H 1968
#define NL 6
#define NCELL ((long)W * H)
#define NSTATE (NCELL * NL)
#define CELL 20
#define PAD_TRK 115   /* added to pad radius for track keepout */
#define TRK_TRK 140
#define TRK_VIA 215
#define VIA_PAD 505
#define VIA_VIA 275
#define EDGE_TRK 160
#define EDGE_VIA 230
#define CHAMFER 10    /* 1.0 mil in tenths */
#define INF 0x3f3f3f3f
#define RIP_PEN 4000

static inline int I2X(int i) { return 20 * i + 10; }
static inline int J2Y(int j) { return -(20 * j + 10); }
static inline int X2I(int x) { int i = (x - 10) / 20; if (i < 0) i -= ((x - 10) % 20 != 0); return i; }
static inline int Y2J(int y) { int j = (-y - 10) / 20; if (j < 0) j -= ((-y - 10) % 20 != 0); return j; }

/* ---------- geometry ---------- */
static double dist_pt_seg(double px, double py, double x1, double y1, double x2, double y2)
{
    double dx = x2 - x1, dy = y2 - y1;
    double l2 = dx * dx + dy * dy;
    if (l2 <= 0.0) return hypot(px - x1, py - y1);
    double t = ((px - x1) * dx + (py - y1) * dy) / l2;
    if (t < 0) t = 0; else if (t > 1) t = 1;
    return hypot(px - (x1 + t * dx), py - (y1 + t * dy));
}

/* ---------- data ---------- */
typedef struct { int x, y, net, r; } Pad;
static Pad *pads; static int npads;
static int nnets;
static char (*netname)[128];
static int **netpads; static int *nnetpads;

static int16_t *padown;   /* NCELL  : 0 free, >0 net keepout, -1 blocked for all */
static int16_t *viasite;  /* NCELL  : 1 if a via may be placed there statically   */
static int16_t *trkown;   /* NSTATE : 0 free, >0 net keepout                       */
static int16_t *viaown;   /* NCELL  : 0 free, >0 net that owns a via               */
static int32_t *G, *PAR;
static uint8_t *ST;
static int32_t *touched; static long ntouched, touched_cap;

typedef struct { int32_t f; int32_t node; } HE;
static HE *heap; static long hn, hcap;

static int SX0, SX1, SY0, SY1, VX0, VX1, VY0, VY1;

/* ---------- per-net copper ---------- */
typedef struct { int layer; double x1, y1, x2, y2; } Seg;
typedef struct { double x, y; } Via;
typedef struct {
    Seg *seg; int nseg, cseg;
    Via *via; int nvia, cvia;
    int32_t *src; int nsrc, csrc;
    int placed, connected, failed, attempts;
    int npad_conn;
    int *padconn;
} NetRec;
static NetRec *NR;

static void nr_push_seg(NetRec *r, int layer, double x1, double y1, double x2, double y2)
{
    if (r->nseg == r->cseg) { r->cseg = r->cseg ? r->cseg * 2 : 16; r->seg = realloc(r->seg, r->cseg * sizeof(Seg)); }
    Seg *s = &r->seg[r->nseg++];
    s->layer = layer; s->x1 = x1; s->y1 = y1; s->x2 = x2; s->y2 = y2;
}
static void nr_push_via(NetRec *r, double x, double y)
{
    if (r->nvia == r->cvia) { r->cvia = r->cvia ? r->cvia * 2 : 8; r->via = realloc(r->via, r->cvia * sizeof(Via)); }
    r->via[r->nvia].x = x; r->via[r->nvia].y = y; r->nvia++;
}
static void nr_push_src(NetRec *r, int32_t node)
{
    if (r->nsrc == r->csrc) { r->csrc = r->csrc ? r->csrc * 2 : 64; r->src = realloc(r->src, r->csrc * sizeof(int32_t)); }
    r->src[r->nsrc++] = node;
}

/* ---------- heap ---------- */
static void hpush(int32_t f, int32_t node)
{
    if (hn == hcap) { hcap = hcap ? hcap * 2 : (1 << 20); heap = realloc(heap, hcap * sizeof(HE)); }
    long k = hn++;
    heap[k].f = f; heap[k].node = node;
    while (k > 0) {
        long p = (k - 1) >> 1;
        if (heap[p].f <= heap[k].f) break;
        HE t = heap[p]; heap[p] = heap[k]; heap[k] = t; k = p;
    }
}
static HE hpop(void)
{
    HE r = heap[0];
    hn--;
    if (hn > 0) {
        heap[0] = heap[hn];
        long k = 0;
        for (;;) {
            long l = 2 * k + 1, rr = l + 1, s = k;
            if (l < hn && heap[l].f < heap[s].f) s = l;
            if (rr < hn && heap[rr].f < heap[s].f) s = rr;
            if (s == k) break;
            HE t = heap[s]; heap[s] = heap[k]; heap[k] = t; k = s;
        }
    }
    return r;
}

/* ---------- reset ---------- */
static void astar_reset(void)
{
    for (long k = 0; k < ntouched; k++) {
        int32_t n = touched[k];
        G[n] = INF; PAR[n] = -1; ST[n] = 0;
    }
    ntouched = 0;
    hn = 0;
}
static void astar_touch(int32_t n)
{
    if (ntouched >= touched_cap) {
        touched_cap *= 2;
        touched = realloc(touched, touched_cap * sizeof(int32_t));
    }
    touched[ntouched++] = n;
}

/* ---------- marking ---------- */
static void mark_track(int layer, int owner, double x1, double y1, double x2, double y2, double rad)
{
    double minx = fmin(x1, x2) - rad, maxx = fmax(x1, x2) + rad;
    double miny = fmin(y1, y2) - rad, maxy = fmax(y1, y2) + rad;
    int i0 = X2I((int)floor(minx)), i1 = X2I((int)ceil(maxx)) + 1;
    int j0 = Y2J((int)ceil(maxy)), j1 = Y2J((int)floor(miny)) + 1;
    if (i0 < 0) i0 = 0; if (j0 < 0) j0 = 0;
    if (i1 > W - 1) i1 = W - 1; if (j1 > H - 1) j1 = H - 1;
    int16_t *base = trkown + (long)layer * NCELL;
    for (int j = j0; j <= j1; j++) {
        double cy = J2Y(j);
        int16_t *row = base + (long)j * W;
        for (int i = i0; i <= i1; i++) {
            if (row[i]) continue;
            double cx = I2X(i);
            if (dist_pt_seg(cx, cy, x1, y1, x2, y2) <= rad) row[i] = (int16_t)owner;
        }
    }
}

/* track keepout of a via, applied on every layer */
static void mark_via_fringe(int owner, double x, double y)
{
    double rad = TRK_VIA;
    int i0 = X2I((int)floor(x - rad)), i1 = X2I((int)ceil(x + rad)) + 1;
    int j0 = Y2J((int)ceil(y + rad)), j1 = Y2J((int)floor(y - rad)) + 1;
    if (i0 < 0) i0 = 0; if (j0 < 0) j0 = 0;
    if (i1 > W - 1) i1 = W - 1; if (j1 > H - 1) j1 = H - 1;
    for (int j = j0; j <= j1; j++) {
        double cy = J2Y(j);
        for (int i = i0; i <= i1; i++) {
            double cx = I2X(i);
            if (hypot(cx - x, cy - y) > rad) continue;
            long idx = (long)j * W + i;
            for (int L = 0; L < NL; L++) {
                int16_t *p = trkown + (long)L * NCELL + idx;
                if (*p == 0) *p = (int16_t)owner;
            }
        }
    }
}

/* ---------- input ---------- */
static void read_input(const char *fn)
{
    FILE *f = fopen(fn, "r");
    if (!f) { fprintf(stderr, "cannot open %s\n", fn); exit(1); }
    if (fscanf(f, "%d %d", &npads, &nnets) != 2) exit(1);
    pads = calloc(npads, sizeof(Pad));
    for (int i = 0; i < npads; i++)
        if (fscanf(f, "%d %d %d %d", &pads[i].x, &pads[i].y, &pads[i].net, &pads[i].r) != 4) exit(1);
    netname = calloc(nnets + 1, sizeof(*netname));
    netpads = calloc(nnets + 1, sizeof(int *));
    nnetpads = calloc(nnets + 1, sizeof(int));
    for (int k = 0; k < nnets; k++) {
        int id, np; char nm[128];
        if (fscanf(f, "%d %127s %d", &id, nm, &np) != 3) exit(1);
        strcpy(netname[id], nm);
        netpads[id] = calloc(np, sizeof(int));
        nnetpads[id] = np;
        for (int q = 0; q < np; q++) {
            if (fscanf(f, "%d", &netpads[id][q]) != 1) exit(1);
        }
    }
    fclose(f);
}

static void build_static(void)
{
    long n = NCELL;
    padown = calloc(n, sizeof(int16_t));
    viasite = malloc(n * sizeof(int16_t));
    memset(viasite, 1, n * sizeof(int16_t));
    trkown = calloc(NSTATE, sizeof(int16_t));
    viaown = calloc(n, sizeof(int16_t));
    G = malloc(NSTATE * sizeof(int32_t));
    PAR = malloc(NSTATE * sizeof(int32_t));
    ST = calloc(NSTATE, 1);
    for (long k = 0; k < NSTATE; k++) { G[k] = INF; PAR[k] = -1; }
    touched_cap = 1 << 23;
    touched = malloc(touched_cap * sizeof(int32_t));

    for (int p = 0; p < npads; p++) {
        Pad *pd = &pads[p];
        int owner = pd->net > 0 ? pd->net : -1;
        double rad = pd->r + PAD_TRK;
        int i0 = X2I((int)floor(pd->x - rad)), i1 = X2I((int)ceil(pd->x + rad)) + 1;
        int j0 = Y2J((int)ceil(pd->y + rad)), j1 = Y2J((int)floor(pd->y - rad)) + 1;
        if (i0 < 0) i0 = 0; if (j0 < 0) j0 = 0;
        if (i1 > W - 1) i1 = W - 1; if (j1 > H - 1) j1 = H - 1;
        for (int j = j0; j <= j1; j++) {
            double cy = J2Y(j);
            for (int i = i0; i <= i1; i++) {
                double cx = I2X(i);
                if (hypot(cx - pd->x, cy - pd->y) > rad) continue;
                long idx = (long)j * W + i;
                int16_t v = padown[idx];
                if (v == 0) padown[idx] = (int16_t)owner;
                else if (v != owner) padown[idx] = -1;
            }
        }
        /* via sites */
        double vr = VIA_PAD;
        i0 = X2I((int)floor(pd->x - vr)); i1 = X2I((int)ceil(pd->x + vr)) + 1;
        j0 = Y2J((int)ceil(pd->y + vr)); j1 = Y2J((int)floor(pd->y - vr)) + 1;
        if (i0 < 0) i0 = 0; if (j0 < 0) j0 = 0;
        if (i1 > W - 1) i1 = W - 1; if (j1 > H - 1) j1 = H - 1;
        for (int j = j0; j <= j1; j++) {
            double cy = J2Y(j);
            for (int i = i0; i <= i1; i++) {
                double cx = I2X(i);
                if (hypot(cx - pd->x, cy - pd->y) <= vr) viasite[(long)j * W + i] = 0;
            }
        }
    }
    /* grid bounds */
    SX0 = VX0 = W; SX1 = SY1 = VX1 = VY0 = -1;
    int minx = EDGE_TRK, maxx = 125984 - EDGE_TRK, miny = -39370 + EDGE_TRK, maxy = -EDGE_TRK;
    SX0 = X2I(minx); if (I2X(SX0) < minx) SX0++;
    SX1 = X2I(maxx); if (I2X(SX1) > maxx) SX1--;
    SY0 = Y2J(maxy); if (J2Y(SY0) > maxy) SY0++;
    SY1 = Y2J(miny); if (J2Y(SY1) < miny) SY1--;
    minx = EDGE_VIA; maxx = 125984 - EDGE_VIA; miny = -39370 + EDGE_VIA; maxy = -EDGE_VIA;
    VX0 = X2I(minx); if (I2X(VX0) < minx) VX0++;
    VX1 = X2I(maxx); if (I2X(VX1) > maxx) VX1--;
    VY0 = Y2J(maxy); if (J2Y(VY0) > maxy) VY0++;
    VY1 = Y2J(miny); if (J2Y(VY1) < miny) VY1--;
}

/* ---------- A* ---------- */
static long expand_count, expand_cap;
static int allow_rip;

/* record which nets a via would violate (for rip-up) */
static int via_check(int i, int j, int net, int *hit, int *nhit, int *extra)
{
    long idx = (long)j * W + i;
    if (!viasite[idx]) return 0;
    if (i < VX0 || i > VX1 || j < VY0 || j > VY1) return 0;
    double cx = I2X(i), cy = J2Y(j);
    int lo_i = i - 15, hi_i = i + 15, lo_j = j - 15, hi_j = j + 15;
    if (lo_i < 0) lo_i = 0; if (hi_i > W - 1) hi_i = W - 1;
    if (lo_j < 0) lo_j = 0; if (hi_j > H - 1) hi_j = H - 1;
    int ok = 1;
    for (int jj = lo_j; jj <= hi_j; jj++) {
        double dy = J2Y(jj) - cy;
        for (int ii = lo_i; ii <= hi_i; ii++) {
            double dx = I2X(ii) - cx;
            double d = dx * dx + dy * dy;
            long k = (long)jj * W + ii;
            if (d <= (double)VIA_VIA * VIA_VIA) {
                int16_t o = viaown[k];
                if (o && o != net) { if (!allow_rip) return 0; ok = 0; if (nhit) { hit[*nhit >= 8 ? 7 : *nhit] = o; (*nhit)++; } }
            }
            for (int L = 0; L < NL; L++) {
                int16_t o = trkown[(long)L * NCELL + k];
                if (o && o != net) { if (!allow_rip) return 0; ok = 0; if (nhit) { hit[*nhit >= 8 ? 7 : *nhit] = o; (*nhit)++; } }
            }
        }
    }
    if (!ok) *extra += RIP_PEN;
    return 1;
}

static int astar(int net, int target_pad, int32_t *src, int nsrc, double *tx, double *ty, int32_t *out_node)
{
    astar_reset();
    double px = pads[target_pad].x, py = pads[target_pad].y;
    int ti = X2I((int)lround(px)), tj = Y2J((int)lround(py));
    if (ti < 0) ti = 0; if (ti > W - 1) ti = W - 1;
    if (tj < 0) tj = 0; if (tj > H - 1) tj = H - 1;
    expand_count = 0;

    for (int s = 0; s < nsrc; s++) {
        int32_t n = src[s];
        if (G[n] != INF) continue;
        int i = n % W, j = (n / W) % H;
        int dx = abs(i - ti), dy = abs(j - tj);
        int h = 20 * (dx > dy ? dx : dy) + 8 * (dx < dy ? dx : dy);
        if (h > 300) h -= 300; else h = 0;
        G[n] = 0; PAR[n] = -1; ST[n] = 1;
        astar_touch(n);
        hpush(h, n);
    }
    if (hn == 0) return 0;

    static const int DI[8] = { 1, -1, 0, 0, 1, 1, -1, -1 };
    static const int DJ[8] = { 0, 0, 1, -1, 1, -1, 1, -1 };
    static const int DC[8] = { 20, 20, 20, 20, 28, 28, 28, 28 };

    while (hn > 0) {
        HE e = hpop();
        int32_t node = e.node;
        if (ST[node] == 2) continue;
        ST[node] = 2;
        if (++expand_count > expand_cap) return 0;

        int layer = node / NCELL;
        int rem = (int)(node - (long)layer * NCELL);
        int i = rem % W, j = rem / W;

        if (hypot(I2X(i) - px, J2Y(j) - py) <= 300.0) { *out_node = node; return 1; }

        int g0 = G[node];

        /* --- layer change (via) --- */
        {
            long idx = (long)j * W + i;
            if (viasite[idx] && i >= VX0 && i <= VX1 && j >= VY0 && j <= VY1) {
                int hit[8], nhit = 0, extra = 0;
                if (via_check(i, j, net, hit, &nhit, &extra)) {
                    for (int L = 0; L < NL; L++) {
                        if (L == layer) continue;
                        int32_t n2 = (int32_t)((long)L * NCELL + idx);
                        if (ST[n2] == 2) continue;
                        int ng = g0 + 400 + extra;
                        if (ng < G[n2]) {
                            if (G[n2] == INF) astar_touch(n2);
                            G[n2] = ng; PAR[n2] = node; ST[n2] = 1;
                            int dx = abs(i - ti), dy = abs(j - tj);
                            int h = 20 * (dx > dy ? dx : dy) + 8 * (dx < dy ? dx : dy);
                            if (h > 300) h -= 300; else h = 0;
                            hpush(ng + h, n2);
                        }
                    }
                }
            }
        }

        /* --- planar moves --- */
        for (int d = 0; d < 8; d++) {
            int i2 = i + DI[d], j2 = j + DJ[d];
            if (i2 < SX0 || i2 > SX1 || j2 < SY0 || j2 > SY1) continue;
            long idx2 = (long)j2 * W + i2;
            int16_t po = padown[idx2];
            int extra = 0;
            if (po != 0 && po != net) {
                if (po < 0) continue;
                if (!allow_rip) continue;
                extra += RIP_PEN;
            }
            int16_t to = trkown[(long)layer * NCELL + idx2];
            if (to && to != net) {
                if (!allow_rip) continue;
                extra += RIP_PEN;
            }
            if (d >= 4) { /* no corner cutting on diagonal moves */
                int oi = i + DI[d], oj = j + DJ[0];
                long k1 = (long)j * W + oi;
                long k2 = (long)oj * W + i;
                int16_t a = padown[k1], b = padown[k2];
                if ((a != 0 && a != net) || (b != 0 && b != net)) {
                    if (!allow_rip) continue;
                    if (a < 0 || b < 0) continue;
                    extra += RIP_PEN;
                }
                int16_t ta = trkown[(long)layer * NCELL + k1], tb = trkown[(long)layer * NCELL + k2];
                if ((ta && ta != net) || (tb && tb != net)) {
                    if (!allow_rip) continue;
                    extra += RIP_PEN;
                }
            }
            int32_t n2 = (int32_t)((long)layer * NCELL + idx2);
            if (ST[n2] == 2) continue;
            int ng = g0 + DC[d] + extra;
            if (ng < G[n2]) {
                if (G[n2] == INF) astar_touch(n2);
                G[n2] = ng; PAR[n2] = node; ST[n2] = 1;
                int dx = abs(i2 - ti), dy = abs(j2 - tj);
                int h = 20 * (dx > dy ? dx : dy) + 8 * (dx < dy ? dx : dy);
                if (h > 300) h -= 300; else h = 0;
                hpush(ng + h, n2);
            }
        }
    }
    return 0;
}

/* ---------- path extraction / chamfer / emit ---------- */
static double PX[20000], PY[20000];   /* simplified points of one run */
static double QX[40000], QY[40000];   /* chamfered points                */

static void add_run_to_net(int net, int layer, const int *ii, const int *jj, int npts)
{
    NetRec *r = &NR[net];
    if (npts < 2) return;
    /* convert to mil-tenths */
    int n = 0;
    for (int k = 0; k < npts; k++) {
        double x = I2X(ii[k]), y = J2Y(jj[k]);
        if (n > 0 && fabs(x - PX[n - 1]) < 0.5 && fabs(y - PY[n - 1]) < 0.5) continue;
        PX[n] = x; PY[n] = y; n++;
    }
    if (n < 2) return;
    /* merge collinear */
    int m = 1;
    for (int k = 1; k < n - 1; k++) {
        double ax = PX[k] - PX[k - 1], ay = PY[k] - PY[k - 1];
        double bx = PX[k + 1] - PX[k], by = PY[k + 1] - PY[k];
        double la = hypot(ax, ay), lb = hypot(bx, by);
        double cr = (ax * by - ay * bx) / (la * lb);
        if (fabs(cr) < 1e-9) continue;   /* same direction -> drop middle */
        PX[m] = PX[k]; PY[m] = PY[k]; m++;
    }
    PX[m] = PX[n - 1]; PY[m] = PY[n - 1]; m++;
    n = m;
    if (n < 2) return;

    /* chamfer 90 degree corners (delta = 5 tenths) */
    const double D = 5.0;
    double sgn_in_x[20000], sgn_in_y[20000], sgn_out_x[20000], sgn_out_y[20000];
    for (int k = 0; k < n; k++) {
        sgn_in_x[k] = sgn_in_y[k] = sgn_out_x[k] = sgn_out_y[k] = 0;
    }
    for (int k = 1; k < n - 1; k++) {
        double ax = PX[k] - PX[k - 1], ay = PY[k] - PY[k - 1];
        double bx = PX[k + 1] - PX[k], by = PY[k + 1] - PY[k];
        double ux = (ax > 0) - (ax < 0), uy = (ay > 0) - (ay < 0);
        double vx = (bx > 0) - (bx < 0), vy = (by > 0) - (by < 0);
        if (ux * vx + uy * vy == 0.0) { sgn_in_x[k] = ux; sgn_in_y[k] = uy; sgn_out_x[k] = vx; sgn_out_y[k] = vy; }
    }
    int q = 0;
    for (int k = 0; k < n; k++) {
        int has = (sgn_in_x[k] != 0 || sgn_in_y[k] != 0);
        if (k == 0 || k == n - 1) has = 0;
        if (has) {
            QX[q] = PX[k] - D * sgn_in_x[k]; QY[q] = PY[k] - D * sgn_in_y[k]; q++;
            QX[q] = PX[k] + D * sgn_out_x[k]; QY[q] = PY[k] + D * sgn_out_y[k]; q++;
        } else {
            QX[q] = PX[k]; QY[q] = PY[k]; q++;
        }
    }
    /* emit */
    for (int k = 0; k + 1 < q; k++) {
        double x1 = QX[k], y1 = QY[k], x2 = QX[k + 1], y2 = QY[k + 1];
        if (fabs(x2 - x1) < 0.25 && fabs(y2 - y1) < 0.25) continue;
        nr_push_seg(r, layer, x1, y1, x2, y2);
        mark_track(layer, net, x1, y1, x2, y2, TRK_TRK);
        /* source samples */
        double L = hypot(x2 - x1, y2 - y1);
        int ns = (int)(L / 200.0); if (ns < 1) ns = 1;
        for (int s = 0; s <= ns; s++) {
            double t = (double)s / ns;
            double x = x1 + t * (x2 - x1), y = y1 + t * (y2 - y1);
            int ci = X2I((int)lround(x)), cj = Y2J((int)lround(y));
            if (ci < 0 || ci >= W || cj < 0 || cj >= H) continue;
            nr_push_src(r, (int32_t)((long)layer * NCELL + (long)cj * W + ci));
        }
    }
}

/* extract and commit one A* path */
static void commit_path(int net, int32_t node)
{
    static int32_t buf[200000];
    int n = 0;
    while (node >= 0 && n < 200000) { buf[n++] = node; node = PAR[node]; }
    /* buf is end..start; reverse */
    for (int a = 0, b = n - 1; a < b; a++, b--) { int32_t t = buf[a]; buf[a] = buf[b]; buf[b] = t; }
    static int pi[200000], pj[200000];
    int pn = 0;
    int pos = 0;
    while (pos < n) {
        int layer = buf[pos] / NCELL;
        int rem = (int)(buf[pos] - (long)layer * NCELL);
        /* collect run */
        int cnt = 0;
        int lastlayer = layer;
        for (;;) {
            int rem2 = (int)(buf[pos] - (long)(buf[pos] / NCELL) * NCELL);
            pi[cnt] = rem2 % W; pj[cnt] = rem2 / W; cnt++;
            if (pos + 1 >= n) { pos++; break; }
            int nl = buf[pos + 1] / NCELL;
            if (nl != lastlayer) { pos++; break; }
            pos++;
        }
        add_run_to_net(net, layer, pi, pj, cnt);
        if (pos < n) {
            /* layer change at previous node */
            int32_t pn_node = buf[pos - 1];
            int r2 = (int)(pn_node - (long)(pn_node / NCELL) * NCELL);
            int ci = r2 % W, cj = r2 / W;
            double x = I2X(ci), y = J2Y(cj);
            nr_push_via(&NR[net], x, y);
            viaown[(long)cj * W + ci] = (int16_t)net;
            mark_via_fringe(net, x, y);
        }
    }
}

/* which nets does a path cross (for rip-up) */
static int path_crossers(int32_t node, int net, int *out, int maxout)
{
    int n = 0;
    while (node >= 0 && n <= maxout) {
        int layer = node / NCELL;
        int rem = (int)(node - (long)layer * NCELL);
        int cnt = 0;
        int16_t po = padown[(long)rem];
        if (po > 0 && po != net) out[n++] = po;
        for (int L = 0; L < NL; L++) {
            int16_t o = trkown[(long)L * NCELL + rem];
            if (o > 0 && o != net) out[n++] = o;
        }
        int16_t vo = viaown[rem];
        if (vo > 0 && vo != net) out[n++] = vo;
        node = PAR[node];
    }
    return n;
}

static void clear_net(int net)
{
    NetRec *r = &NR[net];
    r->nseg = r->nvia = r->nsrc = 0;
    r->placed = 0;
    r->npad_conn = 0;
}
static void rebuild_maps(void)
{
    memset(trkown, 0, NSTATE * sizeof(int16_t));
    memset(viaown, 0, NCELL * sizeof(int16_t));
    for (int n = 1; n <= nnets; n++) {
        NetRec *r = &NR[n];
        if (!r->placed) continue;
        for (int s = 0; s < r->nseg; s++)
            mark_track(r->seg[s].layer, n, r->seg[s].x1, r->seg[s].y1, r->seg[s].x2, r->seg[s].y2, TRK_TRK);
        for (int v = 0; v < r->nvia; v++) {
            int ci = X2I((int)lround(r->via[v].x)), cj = Y2J((int)lround(r->via[v].y));
            if (ci >= 0 && ci < W && cj >= 0 && cj < H) viaown[(long)cj * W + ci] = (int16_t)n;
            mark_via_fringe(n, r->via[v].x, r->via[v].y);
        }
    }
}

static int route_net(int net, int rip)
{
    NetRec *r = &NR[net];
    if (r->placed) return 1;
    clear_net(net);
    int np = nnetpads[net];
    int *plist = netpads[net];
    /* seed with first pad */
    double sx = pads[plist[0]].x, sy = pads[plist[0]].y;
    int si = X2I((int)lround(sx)), sj = Y2J((int)lround(sy));
    if (si < 0 || si >= W || sj < 0 || sj >= H) return 0;
    for (int L = 0; L < NL; L++) nr_push_src(r, (int32_t)((long)L * NCELL + (long)sj * W + si));
    int done = 1;   /* pad 0 is a source */
    int nconn = 1;
    char *conn = calloc(np, 1);
    conn[0] = 1;
    while (nconn < np) {
        /* pick nearest unconnected pad to current copper centroid (use last pad) */
        int best = -1; double bd = 1e18;
        for (int k = 0; k < np; k++) {
            if (conn[k]) continue;
            Pad *pd = &pads[plist[k]];
            double d = hypot(pd->x - sx, pd->y - sy);
            if (d < bd) { bd = d; best = k; }
        }
        double tx, ty;
        int32_t term;
        if (!astar(net, plist[best], r->src, r->nsrc, &tx, &ty, &term)) { done = 0; break; }
        if (rip) {
            int cross[256], nc = path_crossers(term, net, cross, 255);
            int uniq[64], nu = 0;
            for (int a = 0; a < nc; a++) {
                int dup = 0;
                for (int b = 0; b < nu; b++) if (uniq[b] == cross[a]) dup = 1;
                if (!dup && nu < 64) uniq[nu++] = cross[a];
            }
            if (nu > 3) { done = 0; break; }   /* too invasive */
            for (int b = 0; b < nu; b++) {
                clear_net(uniq[b]);
                NR[uniq[b]].attempts++;
            }
            if (nu) rebuild_maps();
        }
        commit_path(net, term);
        Pad *pt = &pads[plist[best]];
        for (int L = 0; L < NL; L++) {
            int ci = X2I((int)lround(pt->x)), cj = Y2J((int)lround(pt->y));
            if (ci < 0 || ci >= W || cj < 0 || cj >= H) continue;
            nr_push_src(r, (int32_t)((long)L * NCELL + (long)cj * W + ci));
        }
        conn[best] = 1; nconn++;
        sx = pt->x; sy = pt->y;
    }
    if (!done) { clear_net(net); free(conn); return 0; }
    free(conn);
    r->placed = 1;
    r->failed = 0;
    return 1;
}

/* ---------- output ---------- */
static void wnum(FILE *f, double v) { fprintf(f, "%.1f", v / 10.0); }

static void write_plan(const char *fn)
{
    FILE *f = fopen(fn, "w");
    if (!f) { fprintf(stderr, "cannot write %s\n", fn); exit(1); }
    fprintf(f, "[\n");
    int first = 1;
    for (int n = 1; n <= nnets; n++) {
        NetRec *r = &NR[n];
        if (!first) fprintf(f, ",\n");
        first = 0;
        fprintf(f, "{\"net\":\"%s\",\"width\":6,\"lines\":[", netname[n]);
        int ok = r->placed && r->nseg > 0;
        if (ok) {
            for (int s = 0; s < r->nseg; s++) {
                if (s) fprintf(f, ",");
                fprintf(f, "{\"Layer\":%d,\"X1\":", r->seg[s].layer); wnum(f, r->seg[s].x1);
                fprintf(f, ",\"Y1\":"); wnum(f, r->seg[s].y1);
                fprintf(f, ",\"X2\":"); wnum(f, r->seg[s].x2);
                fprintf(f, ",\"Y2\":"); wnum(f, r->seg[s].y2);
                fprintf(f, "}");
            }
        }
        fprintf(f, "],\"vias\":[");
        if (ok) {
            for (int v = 0; v < r->nvia; v++) {
                if (v) fprintf(f, ",");
                fprintf(f, "[");
                wnum(f, r->via[v].x); fprintf(f, ","); wnum(f, r->via[v].y); fprintf(f, "]");
            }
        }
        fprintf(f, "],\"failed\":%s}", ok ? "false" : "true");
    }
    const char *pw[3] = { "GND", "+5V", "+VLED" };
    for (int k = 0; k < 3; k++)
        fprintf(f, ",\n{\"net\":\"%s\",\"width\":6,\"lines\":[],\"vias\":[],\"failed\":true}", pw[k]);
    fprintf(f, "\n]\n");
    fclose(f);
}

/* ---------- ordering ---------- */
static int *ord; static int nord;
static int order_mode;
static double *key1, *key2;

static int cmp_order(const void *a, const void *b)
{
    int x = *(const int *)a, y = *(const int *)b;
    if (key1[x] != key1[y]) return key1[x] < key1[y] ? 1 : -1;
    if (key2[x] != key2[y]) return key2[x] < key2[y] ? 1 : -1;
    return x - y;
}

static void build_order(void)
{
    key1 = calloc(nnets + 1, sizeof(double));
    key2 = calloc(nnets + 1, sizeof(double));
    ord = calloc(nnets, sizeof(int));
    nord = 0;
    for (int n = 1; n <= nnets; n++) {
        double x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
        for (int k = 0; k < nnetpads[n]; k++) {
            Pad *p = &pads[netpads[n][k]];
            if (p->x < x0) x0 = p->x; if (p->x > x1) x1 = p->x;
            if (p->y < y0) y0 = p->y; if (p->y > y1) y1 = p->y;
        }
        double span = (x1 - x0) + (y1 - y0);
        ord[nord++] = n;
        switch (order_mode) {
        case 0: key1[n] = nnetpads[n]; key2[n] = span; break;
        case 1: key1[n] = span; key2[n] = nnetpads[n]; break;
        case 2: key1[n] = -nnetpads[n]; key2[n] = -span; break;
        case 3: key1[n] = span * (1.0 + 0.3 * nnetpads[n]); key2[n] = 0; break;
        case 4: key1[n] = -span; key2[n] = nnetpads[n]; break;
        case 5: key1[n] = -(span / (double)nnetpads[n]); key2[n] = span; break;
        case 6:
            if (span > 4000) { key1[n] = 1e9 + span; key2[n] = nnetpads[n]; }
            else { key1[n] = -(span / (double)nnetpads[n]); key2[n] = span; }
            break;
        default: key1[n] = rand(); key2[n] = 0; break;
        }
    }
    qsort(ord, nord, sizeof(int), cmp_order);
}


/* ---------- local rip-up window repair ---------- */
typedef struct { Seg *seg; int nseg; Via *via; int nvia; int32_t *src; int nsrc; } Snap;
static Snap *SNAP;

static void snap_save(int n, Snap *s)
{
    NetRec *r = &NR[n];
    s->nseg = r->nseg; s->seg = malloc((r->nseg + 1) * sizeof(Seg)); memcpy(s->seg, r->seg, r->nseg * sizeof(Seg));
    s->nvia = r->nvia; s->via = malloc((r->nvia + 1) * sizeof(Via)); memcpy(s->via, r->via, r->nvia * sizeof(Via));
    s->nsrc = r->nsrc; s->src = malloc((r->nsrc + 1) * sizeof(int32_t)); memcpy(s->src, r->src, r->nsrc * sizeof(int32_t));
}
static void snap_restore(int n, Snap *s)
{
    NetRec *r = &NR[n];
    free(r->seg); r->seg = s->seg; r->nseg = r->cseg = s->nseg;
    free(r->via); r->via = s->via; r->nvia = r->cvia = s->nvia;
    free(r->src); r->src = s->src; r->nsrc = r->csrc = s->nsrc;
    r->placed = 1;
    s->seg = NULL; s->via = NULL; s->src = NULL;
}
static void snap_free(Snap *s)
{
    free(s->seg); free(s->via); free(s->src);
    s->seg = NULL; s->via = NULL; s->src = NULL;
}

static int local_repair(int f, double inflate, int maxnets, long cap)
{
    /* bbox of the failed net pads */
    double x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
    for (int k = 0; k < nnetpads[f]; k++) {
        Pad *p = &pads[netpads[f][k]];
        if (p->x < x0) x0 = p->x; if (p->x > x1) x1 = p->x;
        if (p->y < y0) y0 = p->y; if (p->y > y1) y1 = p->y;
    }
    x0 -= inflate; x1 += inflate; y0 -= inflate; y1 += inflate;
    int *victim = malloc(sizeof(int) * (nnets + 1));
    int nv = 0;
    victim[nv++] = f;
    for (int m = 1; m <= nnets; m++) {
        if (m == f || !NR[m].placed) continue;
        int inside = 0;
        for (int s = 0; s < NR[m].nseg && !inside; s++) {
            Seg *g = &NR[m].seg[s];
            if ((g->x1 >= x0 && g->x1 <= x1 && g->y1 >= y0 && g->y1 <= y1) ||
                (g->x2 >= x0 && g->x2 <= x1 && g->y2 >= y0 && g->y2 <= y1)) inside = 1;
        }
        for (int v = 0; v < NR[m].nvia && !inside; v++)
            if (NR[m].via[v].x >= x0 && NR[m].via[v].x <= x1 && NR[m].via[v].y >= y0 && NR[m].via[v].y <= y1) inside = 1;
        if (!inside) {
            for (int k = 0; k < nnetpads[m] && !inside; k++) {
                Pad *p = &pads[netpads[m][k]];
                if (p->x >= x0 && p->x <= x1 && p->y >= y0 && p->y <= y1) inside = 1;
            }
        }
        if (inside && nv <= maxnets) victim[nv++] = m;
    }
    if (nv > maxnets) { free(victim); return 0; }

    Snap *snap = malloc(sizeof(Snap) * nv);
    for (int a = 0; a < nv; a++) snap_save(victim[a], &snap[a]);
    for (int a = 0; a < nv; a++) { clear_net(victim[a]); }
    rebuild_maps();

    expand_cap = cap;
    allow_rip = 0;
    int ok = 0;
    /* failed net first, then victims ordered by rising span */
    int *order = malloc(sizeof(int) * nv);
    for (int a = 0; a < nv; a++) order[a] = a;
    if (getenv("LR_SORT") && atoi(getenv("LR_SORT"))) {
        for (int a = 1; a < nv; a++)
            for (int b = a; b > 0; b--) {
                int p1 = victim[order[b]], p2 = victim[order[b - 1]];
                if (key1[p1] < key1[p2]) { int t = order[b]; order[b] = order[b - 1]; order[b - 1] = t; }
                else break;
            }
    } else {
        for (int a = nv - 1; a > 0; a--) { int b = 1 + rand() % a; int t = order[a]; order[a] = order[b]; order[b] = t; }
    }
    for (int a = 0; a < nv; a++) {
        int m = victim[order[a]];
        if (route_net(m, 0)) ok++;
    }
    int after = 0;
    for (int a = 0; a < nv; a++) if (NR[victim[a]].placed) after++;
    int before = nv - 1;              /* every victim except the failed net was placed */
    if (after > before) {
        for (int a = 0; a < nv; a++) snap_free(&snap[a]);
        free(snap); free(victim); free(order);
        return 1;
    }
    for (int a = 0; a < nv; a++) { if (!NR[victim[a]].placed) snap_restore(victim[a], &snap[a]); else snap_free(&snap[a]); }
    rebuild_maps();
    free(snap); free(victim); free(order);
    return 0;
}



/* ---------- targeted rip-up repair (find the nets that actually block) ---------- */
static int target_repair(int f, long cap, int maxcross)
{
    NetRec *r = &NR[f];
    int np = nnetpads[f];
    int *plist = netpads[f];
    if (np < 2) return 0;
    clear_net(f);
    double sx = pads[plist[0]].x, sy = pads[plist[0]].y;
    int si = X2I((int)lround(sx)), sj = Y2J((int)lround(sy));
    if (si < 0 || si >= W || sj < 0 || sj >= H) return 0;
    for (int L = 0; L < NL; L++) nr_push_src(r, (int32_t)((long)L * NCELL + (long)sj * W + si));

    /* probe with rip allowed to discover the blocking nets */
    expand_cap = cap;
    allow_rip = 1;
    double tx, ty; int32_t term;
    int found = astar(f, plist[1], r->src, r->nsrc, &tx, &ty, &term);
    allow_rip = 0;
    if (!found) { clear_net(f); rebuild_maps(); return 0; }
    int cross[512];
    int nc = path_crossers(term, f, cross, 511);
    int uniq[32], nu = 0;
    for (int a = 0; a < nc; a++) {
        int dup = 0;
        for (int b = 0; b < nu; b++) if (uniq[b] == cross[a]) dup = 1;
        if (!dup && nu < 32) uniq[nu++] = cross[a];
    }
    clear_net(f);
    if (nu == 0 || nu > maxcross) { rebuild_maps(); return 0; }

    int nv = nu + 1;
    int *victim = malloc(sizeof(int) * nv);
    victim[0] = f;
    for (int a = 0; a < nu; a++) victim[a + 1] = uniq[a];
    Snap *snap = malloc(sizeof(Snap) * nv);
    for (int a = 0; a < nv; a++) snap_save(victim[a], &snap[a]);
    for (int a = 0; a < nv; a++) clear_net(victim[a]);
    rebuild_maps();

    int before = nu;   /* the crossed nets were placed */
    expand_cap = cap;
    allow_rip = 0;
    /* two orders: blocked net first, then last */
    for (int mode = 0; mode < 2; mode++) {
        if (mode == 1) {
            /* restore the ripped nets only, then try with f last */
            for (int a = 1; a < nv; a++) { snap_restore(victim[a], &snap[a]); }
            rebuild_maps();
        }
        int after = 0;
        if (mode == 0) {
            route_net(f, 0);
            for (int a = 1; a < nv; a++) route_net(victim[a], 0);
            for (int a = 0; a < nv; a++) if (NR[victim[a]].placed) after++;
            if (NR[f].placed && after >= before + 1) {
                for (int a = 0; a < nv; a++) snap_free(&snap[a]);
                free(snap); free(victim);
                return 1;
            }
            /* roll back to the state before mode 0 reroutes */
            for (int a = 0; a < nv; a++) { if (NR[victim[a]].placed) clear_net(victim[a]); }
            for (int a = 1; a < nv; a++) snap_restore(victim[a], &snap[a]);
            rebuild_maps();
        } else {
            for (int a = 1; a < nv; a++) route_net(victim[a], 0);
            route_net(f, 0);
            for (int a = 0; a < nv; a++) if (NR[victim[a]].placed) after++;
            if (NR[f].placed && after >= before + 1) {
                for (int a = 0; a < nv; a++) snap_free(&snap[a]);
                free(snap); free(victim);
                return 1;
            }
            for (int a = 0; a < nv; a++) { if (NR[victim[a]].placed) clear_net(victim[a]); }
            for (int a = 1; a < nv; a++) snap_restore(victim[a], &snap[a]);
            rebuild_maps();
        }
    }
    for (int a = 1; a < nv; a++) snap_free(&snap[a]);
    snap_free(&snap[0]);
    free(snap); free(victim);
    return 0;
}

/* ---------- global best snapshot ---------- */
static Snap *BEST = NULL; static int best_ok = -1;

static void save_best(int nok)
{
    if (!BEST) BEST = calloc(nnets + 1, sizeof(Snap));
    for (int n = 1; n <= nnets; n++) {
        Snap *b = &BEST[n];
        free(b->seg); free(b->via); free(b->src);
        b->seg = NULL; b->via = NULL; b->src = NULL;
        if (NR[n].placed) snap_save(n, b);
        else { b->nseg = 0; b->nvia = 0; b->nsrc = 0; }
    }
    best_ok = nok;
}
static void restore_best(void)
{
    for (int n = 1; n <= nnets; n++) {
        Snap *b = &BEST[n];
        NetRec *r = &NR[n];
        free(r->seg); free(r->via); free(r->src);
        r->seg = NULL; r->via = NULL; r->src = NULL;
        r->nseg = r->cseg = b->nseg;
        r->nvia = r->cvia = b->nvia;
        r->nsrc = r->csrc = b->nsrc;
        if (b->nseg) { r->seg = malloc(b->nseg * sizeof(Seg)); memcpy(r->seg, b->seg, b->nseg * sizeof(Seg)); }
        if (b->nvia) { r->via = malloc(b->nvia * sizeof(Via)); memcpy(r->via, b->via, b->nvia * sizeof(Via)); }
        if (b->nsrc) { r->src = malloc(b->nsrc * sizeof(int32_t)); memcpy(r->src, b->src, b->nsrc * sizeof(int32_t)); }
        r->placed = b->nseg > 0 || b->nvia > 0;
    }
}


/* ---------- load existing copper (resume a plan) ---------- */
static int load_segs(const char *fn, int *nplaced)
{
    FILE *f = fopen(fn, "r");
    if (!f) { fprintf(stderr, "cannot open %s\n", fn); return 0; }
    int nn = 0;
    if (fscanf(f, "%d", &nn) != 1) { fclose(f); return 0; }
    int cnt = 0;
    for (int k = 0; k < nn; k++) {
        int id, ns, nv;
        if (fscanf(f, "%d %d %d", &id, &ns, &nv) != 3) break;
        NetRec *r = (id >= 1 && id <= nnets) ? &NR[id] : NULL;
        for (int i2 = 0; i2 < ns; i2++) {
            int lay; long x1, y1, x2, y2;
            if (fscanf(f, "%d %ld %ld %ld %ld", &lay, &x1, &y1, &x2, &y2) != 5) break;
            if (r) nr_push_seg(r, lay, (double)x1, (double)y1, (double)x2, (double)y2);
        }
        for (int i2 = 0; i2 < nv; i2++) {
            long x, y;
            if (fscanf(f, "%ld %ld", &x, &y) != 2) break;
            if (r) nr_push_via(r, (double)x, (double)y);
        }
        if (r && r->nseg > 0) { r->placed = 1; cnt++; }
    }
    fclose(f);
    *nplaced = cnt;
    return 1;
}

int main(int argc, char **argv)
{
    if (argc < 3) { fprintf(stderr, "usage: router <in> <out.json> [order] [cap] [rounds]\n"); return 1; }
    order_mode = argc > 3 ? atoi(argv[3]) : 0;
    long cap = argc > 4 ? atol(argv[4]) : 2000000L;
    int rounds = argc > 5 ? atoi(argv[5]) : 6;
    srand(argc > 6 ? atoi(argv[6]) : 12345);

    read_input(argv[1]);
    build_static();
    NR = calloc(nnets + 1, sizeof(NetRec));
    for (int n = 1; n <= nnets; n++) {
        NR[n].padconn = calloc(nnetpads[n], 1);
    }
    build_order();

    if (getenv("PLAN_SEGS")) {
        int np2 = 0;
        if (load_segs(getenv("PLAN_SEGS"), &np2)) {
            rebuild_maps();
            fprintf(stderr, "loaded %d placed nets from %s\n", np2, getenv("PLAN_SEGS"));
        }
    }

    /* pass 1: clean */
    allow_rip = 0; expand_cap = cap;
    for (int k = 0; k < nord; k++) {
        int n = ord[k];
        NR[n].attempts++;
        route_net(n, 0);
    }
    int nok = 0, nfail = 0;
    for (int n = 1; n <= nnets; n++) { if (NR[n].placed) nok++; else nfail++; }
    fprintf(stderr, "pass1: ok=%d fail=%d\n", nok, nfail);

    /* repair rounds: bigger budget, no indiscriminate rip-up, keep global best */
    int nok0 = nok;
    save_best(nok);
    for (int rd = 1; rd <= rounds && nfail > 0; rd++) {
        expand_cap = cap * (rd < 2 ? 2 : (rd < 4 ? 4 : 6));
        for (int k = 0; k < nord; k++) {
            int n = ord[k];
            if (NR[n].placed) continue;
            if (NR[n].attempts > 20) continue;
            NR[n].attempts++;
            allow_rip = 0;
            route_net(n, 0);
        }
        nok = nfail = 0;
        for (int n = 1; n <= nnets; n++) { if (NR[n].placed) nok++; else nfail++; }
        if (nok > best_ok) save_best(nok);
        fprintf(stderr, "round %d: ok=%d fail=%d (best %d)%s", rd, nok, nfail, best_ok, "\n");
        /* local rip-up window repair at several radii */
        double radii[2] = { 400.0, 900.0 };
        for (int ri = 0; ri < 2; ri++) {
            for (int k = 0; k < nord; k++) {
                int n = ord[k];
                if (NR[n].placed) continue;
                if (NR[n].attempts > 40) continue;
                NR[n].attempts++;
                expand_cap = cap * 2;
                if (local_repair(n, radii[ri], (int)(getenv("LR_MAXNET")?atoi(getenv("LR_MAXNET")):20), cap)) { }
            }
            nok = nfail = 0;
            for (int n = 1; n <= nnets; n++) { if (NR[n].placed) nok++; else nfail++; }
            if (nok > best_ok) save_best(nok);
            fprintf(stderr, "  local r=%.0f: ok=%d fail=%d (best %d)%s", radii[ri], nok, nfail, best_ok, "\n");
            if (!nfail) break;
        }
        if (!nfail) break;
    }
    /* targeted rip-up phase */
    for (int tr = 0; tr < 5; tr++) {
        int fixed = 0;
        for (int k = 0; k < nord; k++) {
            int n = ord[k];
            if (NR[n].placed) continue;
            if (NR[n].attempts > 60) continue;
            NR[n].attempts++;
            if (target_repair(n, cap * 2, 8)) fixed++;
        }
        nok = nfail = 0;
        for (int n = 1; n <= nnets; n++) { if (NR[n].placed) nok++; else nfail++; }
        if (nok > best_ok) save_best(nok);
        fprintf(stderr, "target %d: ok=%d fail=%d fixed=%d (best %d)%s", tr, nok, nfail, fixed, best_ok, "\n");
        if (!fixed || !nfail) break;
    }

    if (best_ok > 0) {
        restore_best();
        rebuild_maps();
    }
    nok = nfail = 0;
    for (int n = 1; n <= nnets; n++) { if (NR[n].placed) nok++; else nfail++; }
    fprintf(stderr, "final: ok=%d fail=%d%s", nok, nfail, "\n");
    rebuild_maps();
    write_plan(argv[2]);

    long segs = 0, vias = 0, lay[6] = { 0 };
    for (int n = 1; n <= nnets; n++) {
        if (!NR[n].placed) continue;
        segs += NR[n].nseg; vias += NR[n].nvia;
        for (int s = 0; s < NR[n].nseg; s++) lay[NR[n].seg[s].layer]++;
    }
    printf("routed %d / %d  segs=%ld vias=%ld\n", nok, nnets, segs, vias);
    printf("layer segs: %ld %ld %ld %ld %ld %ld\n", lay[0], lay[1], lay[2], lay[3], lay[4], lay[5]);
    for (int n = 1; n <= nnets; n++)
        if (!NR[n].placed) printf("FAILED %s\n", netname[n]);
    return 0;
}
