#include "cy63300_runtime.h"

/* 429.mcf: Real Minimum-Cost Network Flow (Successive Shortest Augmenting Path, word-only int32_t)
 * Fixes original mcf.c bug where flow was never updated and total_cost==0.
 */
#define MCF_V 12u
#define MCF_MAX_E 64u
#define MCF_INF 0x1FFFFFFF

typedef struct {
    int32_t u, v, cap, flow, cost, rev;
} mcf_edge_t;

static mcf_edge_t g_edges[MCF_MAX_E];
static uint32_t g_ecnt;
static int32_t g_dist[MCF_V];
static int32_t g_pe[MCF_V];

static void add_edge(int32_t u, int32_t v, int32_t cap, int32_t cost)
{
    int32_t f_idx = (int32_t)g_ecnt++;
    int32_t r_idx = (int32_t)g_ecnt++;
    g_edges[f_idx].u = u; g_edges[f_idx].v = v;
    g_edges[f_idx].cap = cap; g_edges[f_idx].flow = 0; g_edges[f_idx].cost = cost; g_edges[f_idx].rev = r_idx;
    g_edges[r_idx].u = v; g_edges[r_idx].v = u;
    g_edges[r_idx].cap = 0; g_edges[r_idx].flow = 0; g_edges[r_idx].cost = -cost; g_edges[r_idx].rev = f_idx;
}

static void mcf_solve(int32_t s, int32_t t, int32_t target_flow, int32_t *out_flow, int32_t *out_cost)
{
    int32_t total_flow = 0, total_cost = 0;
    while (total_flow < target_flow) {
        uint32_t i, e;
        for (i = 0; i < MCF_V; ++i) { g_dist[i] = MCF_INF; g_pe[i] = -1; }
        g_dist[s] = 0;

        for (i = 0; i + 1u < MCF_V; ++i) {
            uint32_t updated = 0u;
            for (e = 0; e < g_ecnt; ++e) {
                int32_t rem = g_edges[e].cap - g_edges[e].flow;
                if (rem > 0 && g_dist[g_edges[e].u] < MCF_INF) {
                    int32_t nd = g_dist[g_edges[e].u] + g_edges[e].cost;
                    if (nd < g_dist[g_edges[e].v]) {
                        g_dist[g_edges[e].v] = nd;
                        g_pe[g_edges[e].v] = (int32_t)e;
                        updated = 1u;
                    }
                }
            }
            if (!updated) break;
        }
        if (g_pe[t] < 0) break;

        int32_t aug = target_flow - total_flow;
        int32_t cur = t;
        while (cur != s) {
            int32_t ei = g_pe[cur];
            int32_t rem = g_edges[ei].cap - g_edges[ei].flow;
            if (rem < aug) aug = rem;
            cur = g_edges[ei].u;
        }
        cur = t;
        while (cur != s) {
            int32_t ei = g_pe[cur];
            g_edges[ei].flow += aug;
            g_edges[g_edges[ei].rev].flow -= aug;
            total_cost += aug * g_edges[ei].cost;
            cur = g_edges[ei].u;
        }
        total_flow += aug;
    }
    *out_flow = total_flow;
    *out_cost = total_cost;
}

int main(void)
{
    g_ecnt = 0u;
    /* Layered transit network: source=0 -> hubs 1..4 -> relays 5..10 -> sink=11 */
    add_edge(0, 1, 10, 2); add_edge(0, 2, 12, 3); add_edge(0, 3, 8, 1); add_edge(0, 4, 10, 4);
    add_edge(1, 5, 7, 3);  add_edge(1, 6, 6, 5);
    add_edge(2, 5, 5, 2);  add_edge(2, 7, 9, 4);
    add_edge(3, 6, 6, 2);  add_edge(3, 8, 7, 6);
    add_edge(4, 7, 6, 1);  add_edge(4, 9, 8, 3);
    add_edge(5, 10, 8, 2); add_edge(6, 10, 7, 3);
    add_edge(7, 10, 9, 2); add_edge(8, 11, 7, 2);
    add_edge(9, 11, 8, 4); add_edge(10, 11, 20, 1);
    add_edge(5, 11, 5, 5); add_edge(6, 8, 4, 1);

    int32_t flow = 0, cost = 0;
    uint64_t c0 = cy_read_cycle64();
    mcf_solve(0, 11, 20, &flow, &cost);
    uint64_t c1 = cy_read_cycle64();

    /* Strict self-check: flow conservation, capacity bounds, flow==20, cost > 0 */
    uint32_t pass = (flow == 20 && cost > 0) ? 1u : 0u;
    int32_t bal[MCF_V];
    uint32_t i;
    for (i = 0; i < MCF_V; ++i) bal[i] = 0;
    for (i = 0; i < g_ecnt; i += 2u) {
        if (g_edges[i].flow < 0 || g_edges[i].flow > g_edges[i].cap) pass = 0u;
        bal[g_edges[i].u] -= g_edges[i].flow;
        bal[g_edges[i].v] += g_edges[i].flow;
    }
    if (bal[0] != -flow || bal[11] != flow) pass = 0u;
    for (i = 1u; i < 11u; ++i) {
        if (bal[i] != 0) pass = 0u;
    }

    cy_report_result(102u, pass, (uint32_t)cost, c1 - c0, (uint32_t)flow, (uint32_t)flow);
    return pass ? 0 : 1;
}
