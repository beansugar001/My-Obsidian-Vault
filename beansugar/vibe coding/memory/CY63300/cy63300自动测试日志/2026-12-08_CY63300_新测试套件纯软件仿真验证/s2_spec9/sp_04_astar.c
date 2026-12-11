#include "cy63300_runtime.h"

/* 473.astar: A* grid pathfinding on 16x16 obstacle map vs exact BFS reference (word-only int32_t) */
#define AS_W 16u
#define AS_N (AS_W * AS_W)
#define AS_INF 0x3FFFFFFF

static uint32_t g_wall[AS_N];
static int32_t  g_g[AS_N];
static int32_t  g_f[AS_N];
static uint32_t g_closed[AS_N];
static uint32_t g_in_open[AS_N];
static int32_t  g_parent[AS_N];
static int32_t  g_bfs_dist[AS_N];
static uint32_t g_bfs_q[AS_N];

static inline int32_t manhattan(uint32_t a, uint32_t b)
{
    int32_t dx = (int32_t)(a & 15u) - (int32_t)(b & 15u);
    int32_t dy = (int32_t)(a >> 4)  - (int32_t)(b >> 4);
    if (dx < 0) dx = -dx;
    if (dy < 0) dy = -dy;
    return dx + dy;
}

static int32_t astar_solve(uint32_t start, uint32_t goal)
{
    uint32_t i;
    for (i = 0; i < AS_N; ++i) {
        g_g[i] = AS_INF; g_f[i] = AS_INF;
        g_closed[i] = 0u; g_in_open[i] = 0u; g_parent[i] = -1;
    }
    g_g[start] = 0;
    g_f[start] = manhattan(start, goal);
    g_in_open[start] = 1u;

    const int32_t dr[4] = { -1, 1, 0, 0 };
    const int32_t dc[4] = {  0, 0,-1, 1 };

    while (1) {
        int32_t best = AS_INF;
        uint32_t u = AS_N;
        for (i = 0; i < AS_N; ++i) {
            if (g_in_open[i] && g_f[i] < best) { best = g_f[i]; u = i; }
        }
        if (u == AS_N) return -1;
        if (u == goal) return g_g[goal];
        g_in_open[u] = 0u;
        g_closed[u] = 1u;

        int32_t ur = (int32_t)(u >> 4), uc = (int32_t)(u & 15u);
        uint32_t d;
        for (d = 0; d < 4u; ++d) {
            int32_t nr = ur + dr[d], nc = uc + dc[d];
            if (nr < 0 || nr >= (int32_t)AS_W || nc < 0 || nc >= (int32_t)AS_W) continue;
            uint32_t v = (uint32_t)(nr * (int32_t)AS_W + nc);
            if (g_wall[v] || g_closed[v]) continue;
            int32_t ng = g_g[u] + 1;
            if (ng < g_g[v]) {
                g_g[v] = ng;
                g_f[v] = ng + manhattan(v, goal);
                g_parent[v] = (int32_t)u;
                g_in_open[v] = 1u;
            }
        }
    }
}

static int32_t bfs_ref(uint32_t start, uint32_t goal)
{
    uint32_t i, head = 0u, tail = 0u;
    for (i = 0; i < AS_N; ++i) g_bfs_dist[i] = -1;
    g_bfs_dist[start] = 0;
    g_bfs_q[tail++] = start;
    const int32_t dr[4] = { -1, 1, 0, 0 };
    const int32_t dc[4] = {  0, 0,-1, 1 };
    while (head < tail) {
        uint32_t u = g_bfs_q[head++];
        if (u == goal) return g_bfs_dist[goal];
        int32_t ur = (int32_t)(u >> 4), uc = (int32_t)(u & 15u);
        uint32_t d;
        for (d = 0; d < 4u; ++d) {
            int32_t nr = ur + dr[d], nc = uc + dc[d];
            if (nr < 0 || nr >= (int32_t)AS_W || nc < 0 || nc >= (int32_t)AS_W) continue;
            uint32_t v = (uint32_t)(nr * (int32_t)AS_W + nc);
            if (!g_wall[v] && g_bfs_dist[v] < 0) {
                g_bfs_dist[v] = g_bfs_dist[u] + 1;
                g_bfs_q[tail++] = v;
            }
        }
    }
    return -1;
}

int main(void)
{
    uint32_t i;
    for (i = 0; i < AS_N; ++i) g_wall[i] = 0u;
    /* Deterministic maze walls with guaranteed navigable corridors */
    for (i = 0; i < 12u; ++i) g_wall[i * 16u + 4u] = 1u;
    for (i = 4u; i < 16u; ++i) g_wall[i * 16u + 9u] = 1u;
    for (i = 0; i < 11u; ++i) g_wall[i * 16u + 13u] = 1u;

    uint64_t c0 = cy_read_cycle64();
    int32_t dist = astar_solve(0u, AS_N - 1u);
    uint64_t c1 = cy_read_cycle64();

    int32_t ref = bfs_ref(0u, AS_N - 1u);
    uint32_t pass = (dist > 0 && dist == ref) ? 1u : 0u;

    /* Walk parent chain back to start and verify every step is valid & wall-free */
    uint32_t steps = 0u;
    int32_t cur = (int32_t)(AS_N - 1u);
    while (cur > 0 && steps <= AS_N) {
        if (g_wall[cur]) { pass = 0u; break; }
        cur = g_parent[cur];
        steps++;
    }
    if (cur != 0 || (int32_t)steps != dist) pass = 0u;

    cy_report_result(104u, pass, (uint32_t)dist, c1 - c0, AS_N, (uint32_t)ref);
    return pass ? 0 : 1;
}
