#include "common.h"
/*AUTHOR_FIFO*/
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
/* Distances are never negative. Stop only on extraction of the target.
 * All tie breaks in the binary heap and linear scan use vertex index. */
static int before(int u,int v){
    int a=rgnNodes[u].iDist,b=rgnNodes[v].iDist;
    return a<b || (a==b && u<v);
}
static void init_nodes(int src){
    for(int v=0;v<64;v++){
        rgnNodes[v].iDist=NONE;
        rgnNodes[v].iPrev=NONE;
    }
    rgnNodes[src].iDist=0;
}
static int by_heap(int src,int dst){
    int heap[64],pos[64],n=1;
    init_nodes(src);
    for(int i=0;i<64;i++)pos[i]=-1;
    heap[0]=src;pos[src]=0;
    while(n){
        int u=heap[0],x=heap[--n],at=0;
        pos[u]=-1;
        if(u==dst)return rgnNodes[u].iDist;
        if(n){
            while(at*2+1<n){
                int child=at*2+1;
                if(child+1<n && before(heap[child+1],heap[child]))child++;
                if(!before(heap[child],x))break;
                heap[at]=heap[child];pos[heap[at]]=at;at=child;
            }
            heap[at]=x;pos[x]=at;
        }
        for(int v=0;v<64;v++){
            int alt=rgnNodes[u].iDist+AdjMatrix[u][v];
            if(alt>=rgnNodes[v].iDist)continue;
            rgnNodes[v].iDist=alt;rgnNodes[v].iPrev=u;
            int j=pos[v];
            if(j<0){if(n==64){ok=0;return NONE;}j=n++;}
            while(j && before(v,heap[(j-1)/2])){
                heap[j]=heap[(j-1)/2];pos[heap[j]]=j;j=(j-1)/2;
            }
            heap[j]=v;pos[v]=j;
        }
    }
    return NONE;
}
/* Key = (distance << 6) | vertex; both encodings order ties by vertex. */
static int packed_heap(int src,int dst){
    int heap[64],pos[64],n=1;
    init_nodes(src);
    for(int i=0;i<64;i++)pos[i]=-1;
    heap[0]=src;pos[src]=0;
    while(n){
        int u=heap[0]&63,x=heap[--n],at=0;
        pos[u]=-1;
        if(u==dst)return rgnNodes[u].iDist;
        if(n){
            while(at*2+1<n){
                int child=at*2+1;
                if(child+1<n && heap[child+1]<heap[child])child++;
                if(heap[child]>=x)break;
                heap[at]=heap[child];pos[heap[at]&63]=at;at=child;
            }
            heap[at]=x;pos[x&63]=at;
        }
        for(int v=0;v<64;v++){
            int alt=rgnNodes[u].iDist+AdjMatrix[u][v];
            if(alt>=rgnNodes[v].iDist)continue;
            rgnNodes[v].iDist=alt;rgnNodes[v].iPrev=u;
            int j=pos[v],key=(alt<<6)|v;
            if(j<0){if(n==64){ok=0;return NONE;}j=n++;}
            while(j && key<heap[(j-1)/2]){
                heap[j]=heap[(j-1)/2];pos[heap[j]&63]=j;j=(j-1)/2;
            }
            heap[j]=key;pos[v]=j;
        }
    }
    return NONE;
}
static int by_scan(int src,int dst){
    int done[64];
    init_nodes(src);
    for(int i=0;i<64;i++)done[i]=0;
    for(;;){
        int u=-1,best=NONE;
        for(int v=0;v<64;v++)
            if(!done[v] && rgnNodes[v].iDist<best){u=v;best=rgnNodes[v].iDist;}
        if(u<0 || u==dst)return best;
        done[u]=1;
        for(int v=0;v<64;v++){
            int alt=best+AdjMatrix[u][v];
            if(alt<rgnNodes[v].iDist){rgnNodes[v].iDist=alt;rgnNodes[v].iPrev=u;}
        }
    }
}
/* Reuse the author's queue records, one FIFO for each active priority.
 * Stale candidates are discarded; consumed records are recycled. */
static int by_fifo(int src,int dst){
    int head[151],tail[151],used=0,free_id=-1;
    init_nodes(src);
    for(int i=0;i<=150;i++)head[i]=tail[i]=-1;
    qitems[0]=(dijkstra_qitem){src,0,NONE,-1};used=1;
    head[0]=tail[0]=0;
    for(int b=0;b<=150;b++){
        while(head[b]>=0){
            int id=head[b],u=qitems[id].iNode;
            head[b]=qitems[id].qNext;
            if(head[b]<0)tail[b]=-1;
            qitems[id].qNext=free_id;free_id=id;
            if(rgnNodes[u].iDist!=b)continue;
            if(u==dst)return b;
            for(int v=0;v<64;v++){
                int alt=b+AdjMatrix[u][v];
                if(alt>=rgnNodes[v].iDist)continue;
                if(alt>150 || (free_id<0 && used==QSIZE)){ok=0;return NONE;}
                rgnNodes[v].iDist=alt;rgnNodes[v].iPrev=u;
                int j=free_id;
                if(j<0)j=used++;else free_id=qitems[j].qNext;
                qitems[j]=(dijkstra_qitem){v,alt,u,-1};
                if(tail[alt]<0)head[alt]=j;else qitems[tail[alt]].qNext=j;
                tail[alt]=j;
            }
        }
    }
    return NONE;
}
static __attribute__((noinline)) void batch(volatile unsigned *out){
    for(int i=0;i<20;i++){
#if VARIANT==7
        out[i]=packed_heap(i,i+32);
#elif VARIANT==4
        out[i]=by_heap(i,i+32);
#elif VARIANT==5
        out[i]=by_scan(i,i+32);
#elif VARIANT==6
        out[i]=by_fifo(i,i+32);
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
