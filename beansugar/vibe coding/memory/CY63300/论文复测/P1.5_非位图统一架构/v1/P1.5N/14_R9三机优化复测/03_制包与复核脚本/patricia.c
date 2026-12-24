#include "common.h"
/*AUTHOR_KEYS*/
_Static_assert(sizeof(pat_test_keys)/sizeof(pat_test_keys[0])==64, "keys");
/* A compressed binary trie for the /24-only workload. Leaf = mask 0.
 * Each data field is an index into the public source's 64 original keys.
 * Repeated inserts of the same /24 replace that index. */
#if VARIANT==4
/*AUTHOR_TYPES*/
static ptree nodes[PAT_MAX_NODES*2];
static int root,used;
static int alloc_node(void){
    if(used>=PAT_MAX_NODES*2){ok=0;return -1;}
    int id=used++;
    nodes[id]=(ptree){0};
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
            if(n->p_m[0].pm_mask!=prev->p_m[0].pm_mask){ok=0;return;}
            prev->p_m[0].pm_data=n->p_m[0].pm_data;
            continue;
        }
        unsigned pos=0;
        while(!((x^prev->p_key)&(0x80000000u>>pos)))pos++;
        int *edge=&root;
        while(!nodes[*edge].p_mlen && (unsigned)nodes[*edge].p_b<pos)edge=branch(*edge,x);
        int b=alloc_node();
        if(b<0)return;
        nodes[b].p_key=x;nodes[b].p_b=(char)pos;
        *branch(b,x)=id;*branch(b,~x)=*edge;*edge=b;
    }
}
#else
typedef struct {unsigned key, mask, data; int child[2];} Node;
static Node tree[128];
static int used,root;
static int node(unsigned key,unsigned mask,unsigned data){
    if(used>=128){ok=0;return -1;}
    int i=used++;
    tree[i].key=key;tree[i].mask=mask;tree[i].data=data;
    tree[i].child[0]=tree[i].child[1]=-1;
    return i;
}
static int leaf(unsigned key){
    int p=root;
    while(p>=0 && tree[p].mask)p=tree[p].child[(key&tree[p].mask)!=0];
    return p;
}
static unsigned highest(unsigned x){
#if VARIANT>=2
    x|=x>>1;x|=x>>2;x|=x>>4;x|=x>>8;x|=x>>16;
    return x-(x>>1);
#else
    unsigned b=1u<<31;
    while(!(x&b))b>>=1;
    return b;
#endif
}
static void __attribute__((noinline)) build(void){
    used=0;root=-1;
    for(unsigned i=0;i<64;i++){
        unsigned key=pat_test_keys[i]&0xffffff00u;
        int old=leaf(key);
        if(old<0){root=node(key,0,i+1);continue;}
        unsigned diff=tree[old].key^key;
        if(!diff){tree[old].data=i+1;continue;}
        unsigned bit=highest(diff);
        int *edge=&root;
        while(tree[*edge].mask>bit)
            edge=&tree[*edge].child[(key&tree[*edge].mask)!=0];
        int a=node(key,0,i+1),b=node(0,bit,0);
        if(a<0 || b<0)return;
        unsigned dir=(key&bit)!=0;
        tree[b].child[dir]=a;tree[b].child[1-dir]=*edge;*edge=b;
    }
}
#endif
int main(void){
    volatile uint32_t *result=(void*)0x20000000;
    unsigned word=0;
#if VARIANT==3
    build();
#endif
    unsigned start=tick();
    for(unsigned i=0;i<UNITS;i++){
#if VARIANT!=3
        if((i&63u)==0)build();
#endif
#if VARIANT==4
        unsigned key=pat_test_keys[i&63u];
        int p=leaf(key);
        unsigned code=(p>=0 && nodes[p].p_key==(key&nodes[p].p_m[0].pm_mask))?nodes[p].p_m[0].pm_data:0;
#else
        unsigned key=pat_test_keys[i&63u]&0xffffff00u;
        int p=leaf(key);
        unsigned code=(p>=0 && tree[p].key==key)?tree[p].data:0;
#endif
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
