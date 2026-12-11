#include "cy63300_runtime.h"

/* MiBench Patricia Trie (static node pool, ZERO malloc, word-only uint32_t):
 * IPv4 Longest Prefix Match (LPM) routing table verified against brute-force LPM reference.
 */
#define PAT_MAX_NODES 256u
#define PAT_NUM_ROUTES 20u
#define PAT_NUM_QUERIES 32u

typedef struct {
    int32_t  child[2];
    uint32_t has_route;
    uint32_t next_hop;
} pat_node_t;

static pat_node_t g_pool[PAT_MAX_NODES];
static uint32_t g_pool_used;

static int32_t pat_alloc(void)
{
    if (g_pool_used >= PAT_MAX_NODES) return -1;
    int32_t idx = (int32_t)g_pool_used++;
    g_pool[idx].child[0] = -1;
    g_pool[idx].child[1] = -1;
    g_pool[idx].has_route = 0u;
    g_pool[idx].next_hop = 0u;
    return idx;
}

static uint32_t pat_insert(int32_t root, uint32_t prefix, uint32_t plen, uint32_t next_hop)
{
    int32_t cur = root;
    uint32_t i;
    for (i = 0; i < plen; ++i) {
        uint32_t bit = (prefix >> (31u - i)) & 1u;
        if (g_pool[cur].child[bit] < 0) {
            int32_t nxt = pat_alloc();
            if (nxt < 0) return 0u;
            g_pool[cur].child[bit] = nxt;
        }
        cur = g_pool[cur].child[bit];
    }
    g_pool[cur].has_route = 1u;
    g_pool[cur].next_hop = next_hop;
    return 1u;
}

static uint32_t pat_lookup(int32_t root, uint32_t ip)
{
    int32_t cur = root;
    uint32_t best = 0u;
    uint32_t i;
    for (i = 0; i <= 32u && cur >= 0; ++i) {
        if (g_pool[cur].has_route) best = g_pool[cur].next_hop;
        if (i == 32u) break;
        uint32_t bit = (ip >> (31u - i)) & 1u;
        cur = g_pool[cur].child[bit];
    }
    return best;
}

typedef struct { uint32_t pfx; uint32_t plen; uint32_t hop; } route_t;

static const route_t ROUTES[PAT_NUM_ROUTES] = {
    { 0x00000000u,  0u,  1u }, /* default */
    { 0x0A000000u,  8u,  2u }, /* 10.0.0.0/8 */
    { 0x0A010000u, 16u,  3u }, /* 10.1.0.0/16 */
    { 0x0A010200u, 24u,  4u }, /* 10.1.2.0/24 */
    { 0x0A010205u, 32u,  5u }, /* 10.1.2.5/32 */
    { 0x0A020000u, 16u,  6u },
    { 0xAC100000u, 12u,  7u }, /* 172.16.0.0/12 */
    { 0xAC101000u, 20u,  8u },
    { 0xC0A80000u, 16u,  9u }, /* 192.168.0.0/16 */
    { 0xC0A80100u, 24u, 10u }, /* 192.168.1.0/24 */
    { 0xC0A80180u, 25u, 11u }, /* 192.168.1.128/25 */
    { 0xC0A80200u, 24u, 12u },
    { 0x08080800u, 24u, 13u },
    { 0x08080808u, 32u, 14u },
    { 0x01010100u, 24u, 15u },
    { 0x64400000u, 10u, 16u },
    { 0xC6120000u, 15u, 17u },
    { 0xCB007100u, 24u, 18u },
    { 0xE0000000u,  4u, 19u },
    { 0xF0000000u,  4u, 20u }
};

static uint32_t brute_lpm(uint32_t ip)
{
    uint32_t i, best_len = 0u, best_hop = 0u;
    uint32_t found = 0u;
    for (i = 0; i < PAT_NUM_ROUTES; ++i) {
        uint32_t plen = ROUTES[i].plen;
        uint32_t mask = (plen == 0u) ? 0u : (0xFFFFFFFFu << (32u - plen));
        if ((ip & mask) == (ROUTES[i].pfx & mask)) {
            if (!found || plen >= best_len) {
                found = 1u;
                best_len = plen;
                best_hop = ROUTES[i].hop;
            }
        }
    }
    return best_hop;
}

static uint32_t g_queries[PAT_NUM_QUERIES];
static uint32_t g_results[PAT_NUM_QUERIES];

int main(void)
{
    uint32_t i;
    g_pool_used = 0u;
    int32_t root = pat_alloc();
    uint32_t pass = (root == 0) ? 1u : 0u;

    for (i = 0; i < PAT_NUM_ROUTES; ++i) {
        if (!pat_insert(root, ROUTES[i].pfx, ROUTES[i].plen, ROUTES[i].hop)) pass = 0u;
    }

    /* Mix of exact/overlapping/default IPv4 queries */
    for (i = 0; i < PAT_NUM_QUERIES; ++i) {
        if (i < PAT_NUM_ROUTES) g_queries[i] = ROUTES[i].pfx | (i & 3u);
        else g_queries[i] = 0x0A010200u + (i * 0x010101u);
    }
    g_queries[4]  = 0x0A010205u; /* exact /32 -> 5 */
    g_queries[13] = 0x08080808u; /* exact /32 -> 14 */
    g_queries[25] = 0xC0A80199u; /* /25 -> 11 */
    g_queries[26] = 0xC0A80110u; /* /24 -> 10 */
    g_queries[27] = 0x55443322u; /* default /0 -> 1 */

    uint64_t c0 = cy_read_cycle64();
    for (i = 0; i < PAT_NUM_QUERIES; ++i) {
        g_results[i] = pat_lookup(root, g_queries[i]);
    }
    uint64_t c1 = cy_read_cycle64();

    uint32_t chk = 0u;
    for (i = 0; i < PAT_NUM_QUERIES; ++i) {
        uint32_t ref = brute_lpm(g_queries[i]);
        if (g_results[i] != ref) pass = 0u;
        chk = (chk * 33u) ^ g_results[i];
    }

    cy_report_result(18u, pass, chk, c1 - c0, PAT_NUM_QUERIES, g_pool_used);
    return pass ? 0 : 1;
}
