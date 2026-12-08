#include "cy63300_runtime.h"

/* MiBench Dijkstra on 32-node static weighted graph (4 KB adj matrix, word-only, zero malloc) */
#define DIJ_N 32u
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

int main(void)
{
    uint32_t u, v, s;
    /* Deterministic strongly connected weighted graph */
    for (u = 0; u < DIJ_N; ++u) {
        for (v = 0; v < DIJ_N; ++v) {
            if (u == v) g_adj[u][v] = 0u;
            else if (((u + 1u) & 31u) == v) g_adj[u][v] = 5u + (u & 7u);
            else if (((u + 5u) & 31u) == v) g_adj[u][v] = 12u + ((u * 3u) & 15u);
            else if (((u + 11u) & 31u) == v) g_adj[u][v] = 20u + ((u * 7u) & 15u);
            else g_adj[u][v] = DIJ_INF;
        }
    }

    uint32_t pass = 1u, chk = 0u;
    uint32_t total_dist = 0u;

    /* Timed pure Dijkstra: 4 sources x 32 nodes = 128 node evaluations */
    uint64_t c0 = cy_read_cycle64();
    for (s = 0; s < 4u; ++s) {
        dijkstra_run(s * 8u);
        total_dist += g_dist[(s * 8u + 19u) & 31u];
    }
    uint64_t c1 = cy_read_cycle64();

    /* Strict optimality check on last source (src = 24): triangle inequality for ALL edges */
    dijkstra_run(24u);
    if (g_dist[24] != 0u) pass = 0u;
    for (u = 0; u < DIJ_N; ++u) {
        if (g_dist[u] >= DIJ_INF) pass = 0u;
        chk ^= (g_dist[u] << (u & 15u));
        for (v = 0; v < DIJ_N; ++v) {
            if (g_adj[u][v] < DIJ_INF && g_dist[v] > g_dist[u] + g_adj[u][v]) {
                pass = 0u;
            }
        }
    }

    cy_report_result(17u, pass, chk ^ total_dist, c1 - c0, 128u, total_dist);
    return pass ? 0 : 1;
}
