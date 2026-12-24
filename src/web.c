/* Runs one .inp file with the original engine (mode 0) or the repaired one (mode 2)
   and counts the water that EPANET keeps in links beyond what fits. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include "types.h"
#include "epanet2_2.h"
#define X(n) __attribute__((export_name(#n)))
extern int AUDIT_TRIM, AUDIT_CUTS, AUDIT_SORTS; static EN_Project p; static int solved, hasp; static double *ph,*nq,*vol,*fl; static double S[3][1200]; static double R[24];
X(alloc) char* alloc_(int n){ return malloc(n); }
X(load) int load_(char*b,int n){ if(hasp){ EN_close(p); EN_deleteproject(p); free(ph);free(nq);free(vol);free(fl); ph=nq=vol=fl=0; hasp=0; } FILE*f=fopen("/a.inp","w"); if(!f)return -1; fwrite(b,1,n,f); fclose(f); free(b); EN_createproject(&p); hasp=1; solved=0; int e=EN_open(p,"/a.inp","/a.rpt",""); if(e>100)return e; Project*pr=(Project*)p; int L=pr->network.Nlinks,N=pr->network.Nnodes; ph=calloc(L+1,8); fl=calloc(L+1,8); nq=calloc(N+1,8); vol=calloc(L+1,8); for(int k=1;k<=L;k++){ Slink*q=&pr->network.Link[k]; vol[k]=q->Type<=PIPE?0.785398*q->Len*q->Diam*q->Diam*0.0283168466:0; } return 0; }
X(count) int count_(int w){ int x; if(w==9){ return ((Project*)p)->network.Njuncs; } EN_getcount(p,w,&x); return x; }
X(coord) double coord_(int n,int w){ double x=0,y=0; if(EN_getcoord(p,n,&x,&y)) return 1e99; return w?y:x; }
X(ntype) int ntype_(int n){ int t; EN_getnodetype(p,n,&t); return t; }
static char idb[64];
X(nid) char* nid_(int n){ EN_getnodeid(p,n,idb); return idb; }
X(lid) char* lid_(int n){ EN_getlinkid(p,n,idb); return idb; }
X(lend) int lend_(int k,int w){ Slink*q=&((Project*)p)->network.Link[k]; return w==2?q->Type:w?q->N2:q->N1; }
X(tparam) long tparam_(int w){ long x; EN_gettimeparam(p,w,&x); return x; }
X(ptr) double* ptr_(int w){ return w==0?ph:w==1?nq:w==2?vol:w==3?S[0]:w==4?S[1]:w==5?R:w==7?S[2]:fl; }
X(hyd) int hyd_(double hours){ if(hours>0) EN_settimeparam(p,EN_DURATION,(long)(hours*3600)); EN_setqualtype(p,EN_AGE,"","",""); Project*pr=(Project*)p; for(int n=1;n<=pr->network.Nnodes;n++) EN_setnodevalue(p,n,EN_INITQUAL,0); int e=EN_solveH(p); solved=e<=100; return e; }
X(run) int run_(int qstep,int mode){ if(!solved)return -2; Project*pr=(Project*)p; Network*net=&pr->network; Hydraul*hyd=&pr->hydraul; Quality*qual=&pr->quality; EN_settimeparam(p,EN_QUALSTEP,qstep); EN_setoption(p,EN_TOLERANCE,((Project*)p)->network.Nlinks<50?.0005:qstep<600?.05:.01); AUDIT_TRIM=mode; int e=EN_openQ(p); if(e>100)return e; AUDIT_CUTS=0; e=EN_initQ(p,0); if(e>100)return e;
  long t=0,ts=0,D; EN_gettimeparam(p,EN_DURATION,&D); long W0=D>86400?D-86400:0; int L=net->Nlinks,N=net->Nnodes; memset(ph,0,8*(L+1)); memset(nq,0,8*(N+1)); memset(fl,0,8*(L+1)); double vt=0,num=0,den=0,u=0,un=0,ex=0,W=0; for(int k=1;k<=L;k++)vt+=vol[k]; int steps=0,so=0,cu=0,loop=0; AUDIT_SORTS=0;
  do{ e=EN_runQ(p,&t); if(e>100)break; if(AUDIT_SORTS!=so){ loop=AUDIT_CUTS>cu; so=AUDIT_SORTS; cu=AUDIT_CUTS; } e=EN_nextQ(p,&ts); if(e>100)break; steps++; double x=0; int last=t>=W0&&ts>0, hr=t%3600==0&&t/3600<1200; if(last||hr) for(int k=1;k<=L;k++){ double s=0; for(Pseg g=qual->FirstSeg[k];g;g=g->prev)s+=g->v; s=s*0.0283168466-vol[k]; if(s>vol[k]*1e-3+1e-9){ x+=s; if(last)ph[k]+=s*ts; } }
    if(last){ W+=ts; ex+=x*ts; for(int k=1;k<=L;k++) fl[k]+=(hyd->LinkStatus[k]<=CLOSED?0:hyd->LinkFlow[k])*0.0283168466*ts; for(int n=1;n<=N;n++) nq[n]+=qual->NodeQual[n]*ts; for(int n=1;n<=net->Njuncs;n++) if(hyd->NodeDemand[n]>0){ num+=hyd->NodeDemand[n]*ts*qual->NodeQual[n]; den+=hyd->NodeDemand[n]*ts; u+=qual->NodeQual[n]*ts; un+=ts; } }
    if(hr){ S[0][t/3600]=x; S[2][t/3600]=loop; double a=0;int m=0; for(int n=1;n<=net->Njuncs;n++) if(hyd->NodeDemand[n]>0){ a+=qual->NodeQual[n]; m++; } S[1][t/3600]=m?a/m:0; } }while(ts>0);
  double r=0; EN_getstatistic(p,EN_MASSBALANCE,&r); for(int k=1;k<=L;k++){ph[k]/=W;fl[k]/=W;} for(int n=1;n<=N;n++)nq[n]/=W; R[0]=un>0?u/un:-1; R[1]=den>0?num/den:-1; R[2]=r; R[3]=ex/W; R[4]=vt; R[5]=AUDIT_CUTS; R[6]=D/3600.; R[7]=steps; R[8]=den/W*0.0283168466; EN_closeQ(p); return e>100?e:0; }
