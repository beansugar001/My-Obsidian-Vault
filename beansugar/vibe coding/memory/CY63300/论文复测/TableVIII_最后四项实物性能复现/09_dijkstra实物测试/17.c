#include "common.h"

/* MiBench Dijkstra on 32-node static weighted graph (4 KB adj matrix, word-only, zero malloc) */
#define DIJ_N 64u
#define DIJ_INF 0x3FFFFFFFu

static uint32_t g_adj[DIJ_N][DIJ_N];
static uint32_t g_dist[DIJ_N];
static uint32_t g_vis[DIJ_N];

static void dijkstra_run(uint32_t src)
{
    uint32_t i, v;
    for (i = 0; i < DIJ_N; ++i) {
        g_dist[i] = DIJ_INF;
        g_vis[i] = 0u;
    }
    g_dist[src] = 0u;

    for (i = 0; i < DIJ_N; ++i) {
        uint32_t u = DIJ_N, best = DIJ_INF;
        for (v = 0; v < DIJ_N; ++v) {
            if (!g_vis[v] && g_dist[v] < best) {
                best = g_dist[v];
                u = v;
            }
        }
        if (u == DIJ_N) break;
        g_vis[u] = 1u;
        for (v = 0; v < DIJ_N; ++v) {
            uint32_t w = g_adj[u][v];
            if (!g_vis[v] && w < DIJ_INF && g_dist[u] + w < g_dist[v]) {
                g_dist[v] = g_dist[u] + w;
            }
        }
    }
}


int main(void){ctrl(1);
uint32_t u,v;
for (u = 0; u < DIJ_N; ++u) {
        for (v = 0; v < DIJ_N; ++v) {
            if (u == v) g_adj[u][v] = 0u;
            else if (((u + 1u) & 63u) == v) g_adj[u][v] = 5u + (u & 7u);
            else if (((u + 5u) & 63u) == v) g_adj[u][v] = 12u + ((u * 3u) & 15u);
            else if (((u + 11u) & 63u) == v) g_adj[u][v] = 20u + ((u * 7u) & 15u);
            else g_adj[u][v]=DIJ_INF;}}
  for(unsigned r=0;r<25;r++){
   uint32_t t=tick();dijkstra_run(r);cycles+=tick()-t;
   if(g_dist[r])ok=0;
   for(v=0;v<64;v++){mix(g_dist[v]);int found=v==r;
    for(u=0;u<64;u++){uint32_t x=g_dist[u]+g_adj[u][v];if(x<g_dist[v])ok=0;if(x==g_dist[v]&&u!=v)found=1;}
    if(!found||g_dist[v]>=DIJ_INF)ok=0;
   }}
return finish();}
