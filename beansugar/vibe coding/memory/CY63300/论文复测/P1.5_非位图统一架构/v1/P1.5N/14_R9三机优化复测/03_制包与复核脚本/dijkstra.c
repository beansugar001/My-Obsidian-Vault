#include "common.h"
/*AUTHOR_FIFO*/
/* Queue with at most one live entry per vertex; read its current distance. */
static int coalesced(int src,int dst){
    int q[64], in[64],d[64],head=0,tail=1;
    for(int i=0;i<64;i++){in[i]=0;d[i]=NONE;}
    q[0]=src;in[src]=1;d[src]=0;
    while(head!=tail){
        int u=q[head++ & 63];in[u]=0;
        for(int v=0;v<64;v++){
            int w=AdjMatrix[u][v],cost=d[u]+w;
            if(w==NONE || cost>=d[v])continue;
            d[v]=cost;
            if(!in[v]){
                if(tail-head==64){ok=0;return NONE;}
                q[tail++ & 63]=v;in[v]=1;
            }
        }
    }
    return d[dst];
}
/* Dial's algorithm. All weights are integers in 1..50. Each off-diagonal
 * non-edge has a two-hop path: the two excluded mod-7 classes leave at
 * least five other classes. Distances therefore never need exceed 100.
 * Allocate 151 buckets so tentative paths via a settled vertex fit too. */
static int buckets(int src,int dst){
    int heads[151],next[64],prev[64],d[64];
    for(int i=0;i<151;i++)heads[i]=-1;
    for(int i=0;i<64;i++)d[i]=NONE;
    heads[0]=src;d[src]=0;next[src]=prev[src]=-1;
    int left=64;
    for(int b=0;b<=150 && left;b++){
        while(heads[b]>=0){
            int u=heads[b];
            heads[b]=next[u];
            if(next[u]>=0)prev[next[u]]=-1;
            --left;
#if VARIANT==3
            if(u==dst)return b;
#endif
            for(int v=0;v<64;v++){
                int cost=b+AdjMatrix[u][v],old=d[v];
                if(cost>=old)continue;
                if(cost>150){ok=0;return NONE;}
                if(old!=NONE){
                    if(prev[v]<0)heads[old]=next[v];else next[prev[v]]=next[v];
                    if(next[v]>=0)prev[next[v]]=prev[v];
                }
                d[v]=cost;prev[v]=-1;next[v]=heads[cost];
                if(next[v]>=0)prev[next[v]]=v;
                heads[cost]=v;
            }
        }
    }
    if(left)ok=0;
    return d[dst];
}
static __attribute__((noinline)) void batch(volatile unsigned *out){
    for(int i=0;i<20;i++){
#if VARIANT==0
        out[i]=dijkstra(i,i+32);
#elif VARIANT==1
        out[i]=coalesced(i,i+32);
#else
        out[i]=buckets(i,i+32);
#endif
    }
}
int main(void){
    volatile unsigned *trace=(void*)0x2000e000;
    volatile unsigned *out=(void*)0x20000000;
    init_adj_matrix();
    for(unsigned r=0;r<ROUNDS;r++){
        unsigned a=tick();batch(out+20*r);unsigned b=tick();
        cycles+=b-a;
        for(unsigned i=0;i<20;i++)mix(out[20*r+i]);
        trace[3*r]=a;trace[3*r+1]=b;trace[3*r+2]=hash;
    }
    IO[4]=ROUNDS;IO[6]=UNITS;IO[7]=VARIANT;
    return finish();
}
