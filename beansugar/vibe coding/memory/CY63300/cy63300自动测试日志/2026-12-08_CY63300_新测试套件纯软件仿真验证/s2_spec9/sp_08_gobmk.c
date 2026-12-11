#include "cy63300_runtime.h"

/* 445.gobmk (NEW - missing in Repo_Fanglongrui):
 * 9x9 Go board tactical liberty counter, group flood-fill, capture & suicide legality engine (word-only).
 */
#define GO_N 9u
#define GO_SZ (GO_N * GO_N)
#define GO_EMPTY 0
#define GO_BLACK 1
#define GO_WHITE 2

static int32_t g_board[GO_SZ];
static uint32_t g_vis[GO_SZ];
static uint32_t g_lib_mark[GO_SZ];
static uint32_t g_q[GO_SZ];
static uint32_t g_grp[GO_SZ];

static const int32_t G_DR[4] = { -1, 1, 0, 0 };
static const int32_t G_DC[4] = {  0, 0,-1, 1 };

static uint32_t go_group_liberties(uint32_t start, uint32_t *grp_len_out)
{
    int32_t color = g_board[start];
    uint32_t i, head = 0u, tail = 0u, libs = 0u;
    for (i = 0; i < GO_SZ; ++i) { g_vis[i] = 0u; g_lib_mark[i] = 0u; }
    g_vis[start] = 1u;
    g_q[tail++] = start;

    while (head < tail) {
        uint32_t u = g_q[head];
        g_grp[head++] = u;
        int32_t r = (int32_t)(u / GO_N), c = (int32_t)(u % GO_N);
        uint32_t d;
        for (d = 0; d < 4u; ++d) {
            int32_t nr = r + G_DR[d], nc = c + G_DC[d];
            if (nr < 0 || nr >= (int32_t)GO_N || nc < 0 || nc >= (int32_t)GO_N) continue;
            uint32_t v = (uint32_t)(nr * (int32_t)GO_N + nc);
            if (g_board[v] == GO_EMPTY) {
                if (!g_lib_mark[v]) { g_lib_mark[v] = 1u; libs++; }
            } else if (g_board[v] == color && !g_vis[v]) {
                g_vis[v] = 1u;
                g_q[tail++] = v;
            }
        }
    }
    *grp_len_out = tail;
    return libs;
}

/* Returns >=0 captured stones if legal move; -1 if illegal (occupied or suicide) */
static int32_t go_play_move(uint32_t pos, int32_t color)
{
    if (pos >= GO_SZ || g_board[pos] != GO_EMPTY) return -1;
    int32_t opp = (color == GO_BLACK) ? GO_WHITE : GO_BLACK;
    g_board[pos] = color;

    int32_t r = (int32_t)(pos / GO_N), c = (int32_t)(pos % GO_N);
    int32_t captured = 0;
    uint32_t d, k;
    for (d = 0; d < 4u; ++d) {
        int32_t nr = r + G_DR[d], nc = c + G_DC[d];
        if (nr < 0 || nr >= (int32_t)GO_N || nc < 0 || nc >= (int32_t)GO_N) continue;
        uint32_t v = (uint32_t)(nr * (int32_t)GO_N + nc);
        if (g_board[v] == opp) {
            uint32_t glen = 0u;
            if (go_group_liberties(v, &glen) == 0u) {
                for (k = 0; k < glen; ++k) g_board[g_grp[k]] = GO_EMPTY;
                captured += (int32_t)glen;
            }
        }
    }

    uint32_t self_len = 0u;
    if (go_group_liberties(pos, &self_len) == 0u) {
        /* Illegal suicide -> revert */
        g_board[pos] = GO_EMPTY;
        return -1;
    }
    return captured;
}

int main(void)
{
    uint32_t i;
    for (i = 0; i < GO_SZ; ++i) g_board[i] = GO_EMPTY;

    /* Set up deterministic tactical position:
     * White 2-stone group at (4,4) and (4,5) surrounded by Black except 1 liberty at (4,6) -> Atari!
     * Also a single-point Black eye at (0,0) surrounded by Black at (0,1) & (1,0) -> White suicide test!
     */
    g_board[4 * 9 + 4] = GO_WHITE;
    g_board[4 * 9 + 5] = GO_WHITE;
    g_board[3 * 9 + 4] = GO_BLACK;
    g_board[3 * 9 + 5] = GO_BLACK;
    g_board[5 * 9 + 4] = GO_BLACK;
    g_board[5 * 9 + 5] = GO_BLACK;
    g_board[4 * 9 + 3] = GO_BLACK;
    /* Suicide trap at (0,0) for White */
    g_board[0 * 9 + 1] = GO_BLACK;
    g_board[1 * 9 + 0] = GO_BLACK;

    uint32_t glen = 0u;
    uint32_t libs_before = 0u;
    int32_t suicide_res = 0, cap_res = 0, eval_score = 0;
    uint32_t best_pos = 0u;

    /* Timed tactical kernel: evaluate all empty intersections + verify suicide & capture */
    uint64_t c0 = cy_read_cycle64();
    libs_before = go_group_liberties(4 * 9 + 4, &glen);
    suicide_res = go_play_move(0u, GO_WHITE); /* Must be rejected (-1) */

    /* Tactical 1-ply scan for Black: find move maximizing captured opponent stones */
    int32_t best_cap = -1;
    for (i = 0; i < GO_SZ; ++i) {
        if (g_board[i] != GO_EMPTY) continue;
        /* Snapshot & probe (use fast capture check without disturbing board) */
        int32_t saved[GO_SZ];
        uint32_t k;
        for (k = 0; k < GO_SZ; ++k) saved[k] = g_board[k];
        int32_t c = go_play_move(i, GO_BLACK);
        if (c > best_cap) { best_cap = c; best_pos = i; }
        for (k = 0; k < GO_SZ; ++k) g_board[k] = saved[k];
    }
    cap_res = go_play_move(best_pos, GO_BLACK);
    for (i = 0; i < GO_SZ; ++i) {
        if (g_board[i] == GO_BLACK) eval_score += 10;
        else if (g_board[i] == GO_WHITE) eval_score -= 10;
    }
    uint64_t c1 = cy_read_cycle64();

    /* Strict self-check:
     * - White group had 2 stones and 1 liberty before capture
     * - White at (0,0) rejected as suicide (-1)
     * - Black finds capturing move (4,6) == 42 and captures exactly 2 White stones
     * - (4,4) and (4,5) are now empty
     */
    uint32_t pass = (glen == 2u && libs_before == 1u &&
                     suicide_res == -1 && best_pos == (4u * 9u + 6u) &&
                     cap_res == 2 &&
                     g_board[4 * 9 + 4] == GO_EMPTY &&
                     g_board[4 * 9 + 5] == GO_EMPTY) ? 1u : 0u;

    cy_report_result(108u, pass, (uint32_t)eval_score ^ (best_pos << 8), c1 - c0, GO_SZ, (uint32_t)cap_res);
    return pass ? 0 : 1;
}
