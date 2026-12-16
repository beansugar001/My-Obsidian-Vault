#include "gate.h"
unsigned evaluate(Gate *g){
    unsigned i,total=0,lo=~0u,hi=0;
    g->raw=0;
    if(g->elapsed<GATE_TICKS || g->elapsed>GATE_TICKS+128) return g->status=2;
    if(!g->maxgap || g->maxgap>96) return g->status=3;
    for(i=0;i<10;i++){
        unsigned x=g->edges[i];
        if(x<10 || x>3000) return g->status=4;
        total+=x;
        if(x<lo) lo=x;
        if(x>hi) hi=x;
    }
    if(hi-lo>2+lo/100) return g->status=5;
    g->raw=(unsigned)(((uint64_t)total*CPU_HZ+g->elapsed/2)/g->elapsed);
    return g->status=1;
}
