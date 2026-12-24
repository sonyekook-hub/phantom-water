/* Runs one network and measures the water that does not fit in its links. Prints one line of JSON.

     scan file.inp step repair hours tolerance [what [nodes.txt]]

   step       quality step in seconds, 0 = the step written in the file
   repair     0 = EPANET 2.2 as it is, 1 = with the repair
   what       age (default) or chlorine: 1 mg/L in the reservoirs, decay 0.5 per day
   nodes.txt  gets one line per tap: its average over the last day

   A tap is a junction that uses water. Averages cover the last day of the run.
   Build it with EPANET 2.2 and src/instrumented-2.2.patch, see scan.py. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <unistd.h>
#include "types.h"
#include "epanet2_2.h"

extern int AUDIT_TRIM;                       /* 2 switches the repair on */
#define DAY 86400

static double room(Network *net, int k)      /* volume of a link in cubic feet; pumps and valves have none */
{
    return net->Link[k].Type <= PIPE ? 0.785398 * net->Link[k].Len * net->Link[k].Diam * net->Link[k].Diam : 0;
}

int main(int argc, char **argv)
{
    EN_Project ph; Project *pr; Network *net; Hydraul *hyd; Quality *qual;
    int e, k, n, over = 0, repair, chlorine, pumps = 0, pipes = 0, warn;
    long t = 0, dt, step, filestep, hours, end, days0; double tol, volume = 0, sum = 0, time = 0, wsum = 0, wtime = 0;
    double extra = 0, peak = 0, last = 0, looptime = 0, check = 0, x, s, *age, *used; char rpt[64], bin[64]; Pseg g; FILE *f;

    if (argc < 6) { fprintf(stderr, "scan file.inp step repair hours tolerance [age|chlorine [nodes.txt]]\n"); return 2; }
    step = atol(argv[2]); repair = atoi(argv[3]); hours = atol(argv[4]); tol = atof(argv[5]);
    chlorine = argc > 6 && strcmp(argv[6], "chlorine") == 0;
    snprintf(rpt, 64, "scan%d.rpt", (int)getpid()); snprintf(bin, 64, "scan%d.bin", (int)getpid());
    EN_createproject(&ph);
    e = EN_open(ph, argv[1], rpt, bin);
    if (e > 100) { printf("{\"error\":%d,\"where\":\"open\"}\n", e); remove(rpt); remove(bin); return 0; }
    pr = (Project *)ph; net = &pr->network; hyd = &pr->hydraul; qual = &pr->quality;

    EN_gettimeparam(ph, EN_QUALSTEP, &filestep); EN_gettimeparam(ph, EN_DURATION, &days0);
    EN_settimeparam(ph, EN_DURATION, hours * 3600);
    EN_setqualtype(ph, chlorine ? EN_CHEM : EN_AGE, "", "mg/L", "");
    EN_settimeparam(ph, EN_QUALSTEP, step ? step : filestep); EN_gettimeparam(ph, EN_QUALSTEP, &step);
    EN_setoption(ph, EN_TOLERANCE, tol);
    for (n = 1; n <= net->Nnodes; n++) EN_setnodevalue(ph, n, EN_INITQUAL, chlorine && net->Node[n].Type == RESERVOIR ? 1.0 : 0.0);
    if (chlorine)
    {
        for (k = 1; k <= net->Nlinks; k++) if (net->Link[k].Type <= PIPE) { EN_setlinkvalue(ph, k, EN_KBULK, -0.5); EN_setlinkvalue(ph, k, EN_KWALL, 0); }
        for (n = net->Njuncs + 1; n <= net->Nnodes; n++) if (net->Node[n].Type == TANK) EN_setnodevalue(ph, n, EN_TANK_KBULK, -0.5);
        EN_setoption(ph, EN_BULKORDER, 1); EN_setoption(ph, EN_TANKORDER, 1); EN_setoption(ph, EN_CONCENLIMIT, 0);
    }
    for (k = 1; k <= net->Nlinks; k++) { volume += room(net, k); pipes += net->Link[k].Type <= PIPE; pumps += net->Link[k].Type == PUMP; }
    age = calloc(net->Nnodes + 1, sizeof(double)); used = calloc(net->Nnodes + 1, sizeof(double));

    warn = EN_solveH(ph);
    if (warn > 100) { printf("{\"error\":%d,\"where\":\"flows\"}\n", warn); remove(rpt); remove(bin); return 0; }
    AUDIT_TRIM = repair ? 2 : 0;
    EN_openQ(ph); EN_initQ(ph, 0); end = hours * 3600;
    do
    {
        if (EN_runQ(ph, &t) > 100 || EN_nextQ(ph, &dt) > 100) break;
        if (qual->HasLoop) looptime += dt;
        for (x = 0, over = 0, k = 1; k <= net->Nlinks; k++)
        {
            for (s = -room(net, k), g = qual->FirstSeg[k]; g != NULL; g = g->prev) s += g->v;
            if (s > 1e-3 * room(net, k) + 1e-9) { x += s; over++; }
        }
        if (x > peak) peak = x;
        if (t >= end - DAY && dt > 0)
        {
            extra += x * dt; last += dt;
            for (n = 1; n <= net->Njuncs; n++) if (hyd->NodeDemand[n] > 0)
            {
                s = qual->NodeQual[n]; if (chlorine) s /= 28.3168466;
                age[n] += s * dt; used[n] += dt; sum += s * dt; time += dt;
                wsum += s * hyd->NodeDemand[n] * dt; wtime += hyd->NodeDemand[n] * dt;
            }
        }
    } while (dt > 0);
    EN_getstatistic(ph, EN_MASSBALANCE, &check);

    printf("{\"nodes\":%d,\"pipes\":%d,\"pumps\":%d,\"tanks\":%d,\"step_in_file\":%ld,\"step\":%ld,\"hours_reached\":%.2f,\"hours_with_loop\":%.2f,"
           "\"extra_peak_percent\":%.4f,\"extra_last_day_percent\":%.4f,\"mean_at_taps\":%.5f,\"mean_weighted_by_use\":%.5f,\"own_check\":%.5f,\"links_too_full\":%d,\"warning\":%d}\n",
           net->Nnodes, pipes, pumps, net->Ntanks, filestep, step, t / 3600., looptime / 3600., volume > 0 ? 100 * peak / volume : 0, last > 0 && volume > 0 ? 100 * extra / last / volume : 0,
           time > 0 ? sum / time : -1, wtime > 0 ? wsum / wtime : -1, check, over, warn);
    if (argc > 7 && (f = fopen(argv[7], "w"))) { for (n = 1; n <= net->Njuncs; n++) if (used[n] > 0) fprintf(f, "%s %.9g\n", net->Node[n].ID, age[n] / used[n]); fclose(f); }
    EN_closeQ(ph); EN_close(ph); EN_deleteproject(ph); remove(rpt); remove(bin);
    return 0;
}
