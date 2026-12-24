/* ages file.inp quality_step_seconds hours report_file : prints every node's water age at every hour, full precision.
   EPANET's own mass balance ratio goes to stderr. */
#include <stdio.h>
#include <stdlib.h>
#include "epanet2_2.h"
int main(int c, char **v)
{
    EN_Project p; long t, ts; int n, N, e; double x;
    if (c < 5) { fprintf(stderr, "ages file.inp quality_step_seconds hours report_file\n"); return 2; }
    EN_createproject(&p);
    e = EN_open(p, v[1], v[4], ""); if (e > 100) { printf("error %d\n", e); return 1; }
    EN_settimeparam(p, EN_DURATION, atol(v[3]) * 3600);
    EN_setqualtype(p, EN_AGE, "", "", "");
    EN_settimeparam(p, EN_QUALSTEP, atol(v[2]));
    EN_getcount(p, EN_NODECOUNT, &N);
    for (n = 1; n <= N; n++) EN_setnodevalue(p, n, EN_INITQUAL, 0);
    e = EN_solveH(p); if (e > 100) { printf("error %d\n", e); return 1; }
    EN_openQ(p); EN_initQ(p, 0);
    do {
        EN_runQ(p, &t); EN_nextQ(p, &ts);
        if (t % 3600 == 0) for (n = 1; n <= N; n++) { EN_getnodevalue(p, n, EN_QUALITY, &x); printf("%.17g\n", x); }
    } while (ts > 0);
    EN_getstatistic(p, EN_MASSBALANCE, &x); fprintf(stderr, "%.4f\n", x);
    EN_closeQ(p); EN_close(p); EN_deleteproject(p); return 0;
}
