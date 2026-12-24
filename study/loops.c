/* loops file.inp hours : for each time with a loop in the flow, the links in loops and the largest flow in them */
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include "types.h"
#include "epanet2_2.h"
int main(int c,char**v){ if(c<3){ fprintf(stderr,"loops file.inp hours\n"); return 2; } EN_Project p; EN_createproject(&p); EN_open(p,v[1],"loops.rpt",""); Project*pr=(Project*)p; Network*net=&pr->network; Hydraul*hyd=&pr->hydraul; EN_settimeparam(p,EN_DURATION,atol(v[2])*3600); int N=net->Nnodes,L=net->Nlinks; int*in=malloc(4*(N+1)),*out=malloc(4*(N+1)); char*ok=malloc(L+1); long t,ts; EN_openQ(p); EN_closeQ(p); EN_openH(p); EN_initH(p,0); do{ EN_runH(p,&t); for(int i=0;i<=N;i++)in[i]=out[i]=0; for(int k=1;k<=L;k++){ double q=hyd->LinkStatus[k]<=CLOSED?0:hyd->LinkFlow[k]; ok[k]=fabs(q)*448.831>=.005; if(ok[k]){ int a=q>0?net->Link[k].N1:net->Link[k].N2,b=q>0?net->Link[k].N2:net->Link[k].N1; out[a]++; in[b]++; } } /* strongly connected components: Kosaraju */ int*ord=malloc(4*(N+1)),*co=calloc(N+1,4),*seen=calloc(N+1,4),*st=malloc(4*(N+2)),no=0,nc=0; 
#define A(k) (hyd->LinkFlow[k]>0?net->Link[k].N1:net->Link[k].N2)
#define Bb(k) (hyd->LinkFlow[k]>0?net->Link[k].N2:net->Link[k].N1)
for(int r=1;r<=N;r++) if(!seen[r]){ int sp=0; st[sp++]=r; seen[r]=1; while(sp){ int u=st[sp-1],ad=0; for(Padjlist a=net->Adjlist[u];a;a=a->next) if(ok[a->link]&&A(a->link)==u&&!seen[Bb(a->link)]){ seen[Bb(a->link)]=1; st[sp++]=Bb(a->link); ad=1; break; } if(!ad){ ord[no++]=u; sp--; } } }
for(int z=no-1;z>=0;z--) if(!co[ord[z]]){ int sp=0; st[sp++]=ord[z]; co[ord[z]]=++nc; while(sp){ int u=st[--sp]; for(Padjlist a=net->Adjlist[u];a;a=a->next) if(ok[a->link]&&Bb(a->link)==u&&!co[A(a->link)]){ co[A(a->link)]=nc; st[sp++]=A(a->link); } } }
for(int k=1;k<=L;k++) if(ok[k]&&co[net->Link[k].N1]!=co[net->Link[k].N2]) ok[k]=0; free(ord);free(co);free(seen);free(st); int n=0; double m=0,use=0; for(int k=1;k<=L;k++) if(ok[k]){ n++; if(fabs(hyd->LinkFlow[k])>m)m=fabs(hyd->LinkFlow[k]); } for(int i=1;i<=net->Njuncs;i++) if(hyd->NodeDemand[i]>0)use+=hyd->NodeDemand[i]; if(n||t==0) printf("%ld h: %d links in loops, largest flow %.4f L/s, demand %.1f L/s\n",t/3600,n,m*28.3168466,use*28.3168466); EN_nextH(p,&ts); }while(ts>0); return 0; }
