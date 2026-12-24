/* ledger file.inp quality_step_seconds : keeps the books of water age from outside the simulator.
   Over the last day of a ten-day run

     volume of the pipes and tanks x time = age carried out by the water that leaves + growth of the stored age

   Everything comes through the toolkit: pipe sizes, flows, demands and reported ages. Prints the gap in percent,
   next to the ratio that EPANET reports for its own check. A gap above zero means the water is older than the
   pipes allow. Compile it once with the original source and once with the repaired one.
   If a pump or valve switches in the middle of a quality step, the program uses the flow at the start of the step.
   Then a small gap remains with either engine. */
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include "epanet2_2.h"

static EN_Project p;
static int N, L;
static double *room, *tank; /* cubic metres */

static double stored(void) /* cubic metres x hours */
{
    double s = 0, x; int i;
    for (i = 1; i <= L; i++) if (room[i] > 0) { EN_getlinkvalue(p, i, EN_LINKQUAL, &x); s += room[i] * x; }
    for (i = 1; i <= N; i++) if (tank[i] >= 0) { EN_getnodevalue(p, i, EN_QUALITY, &x); s += tank[i] * x; }
    return s;
}

/* Water can also leave into a reservoir. The toolkit does not report its age at the end of the pipe, so the program
   follows that one pipe itself: a row of parcels, each with a volume and an age, first in, first out. */
typedef struct { int link, node, sign, n, cap; double *vol, *age; } Row;
static void put(Row *r, int at, double vol, double age)
{
    int i;
    if (r->n == r->cap) { r->cap = r->cap * 2 + 64; r->vol = realloc(r->vol, r->cap * sizeof(double)); r->age = realloc(r->age, r->cap * sizeof(double)); }
    if (at == 0) for (i = r->n; i > 0; i--) { r->vol[i] = r->vol[i - 1]; r->age[i] = r->age[i - 1]; }
    else at = r->n;
    r->vol[at] = vol; r->age[at] = age; r->n++;
}
static double take(Row *r, int end, double v, double fresh) /* age x volume of the water that comes out */
{
    double w, sum = 0; int i, j;
    while (v > 1e-12 && r->n > 0)
    {
        j = end ? r->n - 1 : 0; w = v < r->vol[j] ? v : r->vol[j]; sum += w * r->age[j]; r->vol[j] -= w; v -= w;
        if (r->vol[j] < 1e-12) { if (!end) for (i = 1; i < r->n; i++) { r->vol[i - 1] = r->vol[i]; r->age[i - 1] = r->age[i]; } r->n--; }
    }
    return sum + v * fresh;
}

int main(int c, char **v)
{
    static const double M3S[] = {0.0283168466, 6.30902e-5, 0.0438126, 0.0526168, 0.0142764, 1e-3, 1.0 / 60000, 0.0115740741, 1.0 / 3600, 1.0 / 86400};
    const long H = 864000, W = 86400;
    long t, left, dt; int i, u, type, a, b, warn; double x, y, f, si, lhs = 0, out = 0, s0 = 0, s1 = 0, vol = 0, ratio, *d, *flow; Row *rows; int nr = 0, j;
    if (c < 3) { fprintf(stderr, "ledger file.inp quality_step_seconds\n"); return 2; }
    EN_createproject(&p);
    if (EN_open(p, v[1], "/dev/null", "") > 100) { printf("cannot open %s\n", v[1]); return 1; }
    EN_getcount(p, EN_NODECOUNT, &N); EN_getcount(p, EN_LINKCOUNT, &L); EN_getflowunits(p, &u);
    f = M3S[u]; si = u >= EN_LPS;
    room = calloc(L + 1, sizeof(double)); tank = calloc(N + 1, sizeof(double)); d = calloc(N + 1, sizeof(double));
    for (i = 1; i <= L; i++)
    {
        EN_getlinktype(p, i, &type); if (type > EN_PIPE) continue;
        EN_getlinkvalue(p, i, EN_LENGTH, &x); EN_getlinkvalue(p, i, EN_DIAMETER, &y);
        if (!si) { x *= 0.3048; y *= 25.4; }
        room[i] = 3.14159265358979 / 4 * y * y * 1e-6 * x; vol += room[i];
    }
    for (i = 1; i <= N; i++)
    {
        EN_getnodetype(p, i, &type); tank[i] = -1; EN_setnodevalue(p, i, EN_INITQUAL, 0);
        if (type == EN_TANK) { EN_getnodevalue(p, i, EN_INITVOLUME, &x); tank[i] = si ? x : x * 0.0283168466; }
    }
    rows = calloc(L + 1, sizeof(Row)); /* links with a reservoir at one end; parcel 0 is at the reservoir */
    for (i = 1; i <= L; i++)
    {
        EN_getlinknodes(p, i, &a, &b); EN_getnodetype(p, a, &type);
        if (type == EN_RESERVOIR) { rows[nr].link = i; rows[nr].node = b; rows[nr].sign = -1; nr++; continue; }
        EN_getnodetype(p, b, &type);
        if (type == EN_RESERVOIR) { rows[nr].link = i; rows[nr].node = a; rows[nr].sign = 1; nr++; }
    }
    flow = calloc(nr + 1, sizeof(double));
    for (j = 0; j < nr; j++) if (room[rows[j].link] > 0) put(&rows[j], 0, room[rows[j].link], 0);
    EN_settimeparam(p, EN_DURATION, H); EN_setqualtype(p, EN_AGE, "", "", ""); EN_settimeparam(p, EN_QUALSTEP, atol(v[2]));
    warn = EN_solveH(p); if (warn > 100) return 1;
    EN_openQ(p); EN_initQ(p, 0);
    do
    {
        EN_runQ(p, &t);
        for (i = 1; i <= N; i++) { EN_getnodevalue(p, i, EN_DEMAND, &x); d[i] = x * f; }
        if (t == H - W) s0 = stored();
        for (j = 0; j < nr; j++) { EN_getlinkvalue(p, rows[j].link, EN_FLOW, &x); flow[j] = x * f * rows[j].sign; }
        EN_stepQ(p, &left); dt = H - left - t;
        for (j = 0; j < nr; j++) /* flow[j] > 0: into the reservoir */
        {
            Row *r = &rows[j]; double big = room[r->link], w = fabs(flow[j]) * dt, z;
            for (i = 0; i < r->n; i++) r->age[i] += dt / 3600.0;
            EN_getnodevalue(p, r->node, EN_QUALITY, &x);
            if (flow[j] > 0) { z = take(r, 0, w, x); if (big > 0) put(r, 1, w < big ? w : big, x); if (t >= H - W) out += z; }
            else if (flow[j] < 0) { take(r, 1, w, 0); if (big > 0) put(r, 0, w < big ? w : big, 0); }
        }
        for (i = 1; i <= N; i++)
        {
            EN_getnodetype(p, i, &type);
            if (t >= H - W && type == EN_TANK) lhs += tank[i] * dt / 3600.0;
            if (t >= H - W && type == EN_JUNCTION && d[i] > 0) { EN_getnodevalue(p, i, EN_QUALITY, &x); out += d[i] * dt * x; }
            if (type == EN_TANK) tank[i] += d[i] * dt;
        }
        if (t >= H - W) lhs += vol * dt / 3600.0;
    } while (left > 0);
    s1 = stored(); EN_getstatistic(p, EN_MASSBALANCE, &ratio);
    x = ((out + s1 - s0) / lhs - 1) * 100; if (fabs(x) < 0.005) x = 0;
    printf("gap %7.2f%%   EPANET's own check %.4f\n", x, ratio);
    EN_closeQ(p); EN_close(p); EN_deleteproject(p); return 0;
}
