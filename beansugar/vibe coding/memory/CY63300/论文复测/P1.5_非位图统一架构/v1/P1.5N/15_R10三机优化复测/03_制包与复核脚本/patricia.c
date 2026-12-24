#include "common.h"
/*AUTHOR_KEYS*/
_Static_assert(sizeof(pat_test_keys)/sizeof(pat_test_keys[0])==64, "keys");
/* A compressed binary trie for the /24-only workload. Leaf = mask 0.
 * Each data field is an index into the public source's 64 original keys.
 * Repeated inserts of the same /24 replace that index. */
#include <string.h>
/*AUTHOR_TYPES*/
static ptree nodes[PAT_MAX_NODES*2];
static int root,used;
static int alloc_node(void){
    if(used>=PAT_MAX_NODES*2){ok=0;return -1;}
    int id=used++;
#if VARIANT==4
    nodes[id]=(ptree){0};
#else
    memset(&nodes[id],0,sizeof(ptree));
#endif
    return id;
}
static int *branch(int p,unsigned x){
    return (x&(0x80000000u>>nodes[p].p_b))?&nodes[p].p_right:&nodes[p].p_left;
}
static int leaf(unsigned x){
    int p=root;
    while(p>=0 && !nodes[p].p_mlen)p=*branch(p,x);
    return p;
}
static void __attribute__((noinline)) build(void){
    root=-1;used=0;
    for(unsigned i=0;i<64;i++){
        int id=alloc_node();
        if(id<0)return;
        ptree *n=&nodes[id];
        n->p_mlen=1;n->p_m[0].pm_mask=0xffffff00u;n->p_m[0].pm_data=i+1;
        unsigned x=n->p_key=pat_test_keys[i]&n->p_m[0].pm_mask;
        if(root<0){root=id;continue;}
        ptree *prev=&nodes[leaf(x)];
        if(x==prev->p_key){
#if VARIANT>=6
            unsigned mi=0;
            while(mi<prev->p_mlen && prev->p_m[mi].pm_mask!=n->p_m[0].pm_mask)mi++;
            if(mi==prev->p_mlen){
                if(mi==PAT_MAX_MASKS){ok=0;return;}
                prev->p_mlen++;
            }
            prev->p_m[mi]=n->p_m[0];
#else
            if(n->p_m[0].pm_mask!=prev->p_m[0].pm_mask){ok=0;return;}
            prev->p_m[0].pm_data=n->p_m[0].pm_data;
#endif
            continue;
        }
        unsigned pos=0;
#if VARIANT>=8
        pos=__builtin_clz(x^prev->p_key); /* nonzero: equal prefix returned above */
#elif VARIANT>=6
        while((x&(0x80000000u>>pos))==(prev->p_key&(0x80000000u>>pos)))pos++;
#else
        while(!((x^prev->p_key)&(0x80000000u>>pos)))pos++;
#endif
        int *edge=&root;
        while(!nodes[*edge].p_mlen && (unsigned)nodes[*edge].p_b<pos)edge=branch(*edge,x);
#if VARIANT==9
        /* The branch constructor overwrites key, split bit and both
         * links. Initialize only the unused mask vector and count. */
        if(used>=PAT_MAX_NODES*2){ok=0;return;}
        int b=used++;
        memset(nodes[b].p_m,0,sizeof(nodes[b].p_m));
        nodes[b].p_mlen=0;
#else
        int b=alloc_node();
        if(b<0)return;
#endif
        nodes[b].p_key=x;nodes[b].p_b=(char)pos;
        *branch(b,x)=id;*branch(b,~x)=*edge;*edge=b;
    }
}
int main(void){
    volatile uint32_t *result=(void*)0x20000000;
    unsigned word=0;

    unsigned start=tick();
    for(unsigned i=0;i<UNITS;i++){
        if((i&63u)==0)build();
        unsigned key=pat_test_keys[i&63u];
        int p=leaf(key);
        unsigned code=(p>=0 && nodes[p].p_key==(key&nodes[p].p_m[0].pm_mask))?nodes[p].p_m[0].pm_data:0;
        word|=code<<((i&3u)*8);
        if((i&3u)==3u){result[i>>2]=word;word=0;}
    }
    unsigned end=tick();
    cycles=end-start;
    volatile unsigned *trace=(void*)0x2000e000;
    for(unsigned i=0;i<64;i++)trace[i]=pat_test_keys[i];
    for(unsigned i=0;i<UNITS;i++){
        unsigned id=(result[i>>2]>>((i&3u)*8))&255u;
        if(!id || id>64 || (pat_test_keys[id-1]>>8)!=(pat_test_keys[i&63u]>>8))ok=0;
        mix(id);
    }
    IO[4]=ROUNDS;IO[6]=UNITS;IO[7]=VARIANT;
    IO[8]=start;IO[9]=end;IO[10]=used;
    return finish();
}
