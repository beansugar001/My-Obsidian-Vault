#include "cy63300_runtime.h"

/* 458.sjeng: 8x8 Chess Alpha-Beta search with FULL quiet + capture move generator (word-only int32_t).
 * Fixes original sjeng.c bug where only captures were generated so opening position produced total_moves==0!
 */
#define EMPTY 0
#define WP 1
#define WN 2
#define WB 3
#define WR 4
#define WQ 5
#define WK 6
#define BP -1
#define BN -2
#define BB -3
#define BR -4
#define BQ -5
#define BK -6

static int32_t g_board[64];
static uint32_t g_nodes;

static const int32_t PIECE_VAL[7] = { 0, 100, 320, 330, 500, 900, 10000 };
static const int32_t KN_DR[8] = { -2,-2,-1,-1, 1, 1, 2, 2 };
static const int32_t KN_DC[8] = { -1, 1,-2, 2,-2, 2,-1, 1 };
static const int32_t SL_DR[8] = { -1, 1, 0, 0,-1,-1, 1, 1 };
static const int32_t SL_DC[8] = {  0, 0,-1, 1,-1, 1,-1, 1 };

static void sj_init(void)
{
    uint32_t i;
    for (i = 0; i < 64u; ++i) g_board[i] = EMPTY;
    const int32_t back[8] = { WR, WN, WB, WQ, WK, WB, WN, WR };
    for (i = 0; i < 8u; ++i) {
        g_board[i] = back[i];
        g_board[8u + i] = WP;
        g_board[48u + i] = BP;
        g_board[56u + i] = -back[i];
    }
}

static int32_t sj_eval(int32_t side)
{
    int32_t score = 0;
    uint32_t sq;
    for (sq = 0; sq < 64u; ++sq) {
        int32_t p = g_board[sq];
        if (p == EMPTY) continue;
        int32_t ap = (p > 0) ? p : -p;
        int32_t r = (int32_t)(sq >> 3);
        int32_t c = (int32_t)(sq & 7u);
        int32_t center = (r >= 2 && r <= 5 && c >= 2 && c <= 5) ? 15 : 0;
        int32_t v = PIECE_VAL[ap] + center;
        score += (p > 0) ? v : -v;
    }
    return (side > 0) ? score : -score;
}

static uint32_t sj_gen_moves(int32_t side, uint32_t *moves, uint32_t max_m)
{
    uint32_t cnt = 0u, sq;
    for (sq = 0; sq < 64u && cnt < max_m; ++sq) {
        int32_t p = g_board[sq];
        if (p == EMPTY || (side > 0 && p < 0) || (side < 0 && p > 0)) continue;
        int32_t r = (int32_t)(sq >> 3), c = (int32_t)(sq & 7u);
        int32_t ap = (p > 0) ? p : -p;

        if (ap == WP) {
            int32_t dir = (side > 0) ? 1 : -1;
            int32_t nr = r + dir;
            if (nr >= 0 && nr < 8) {
                uint32_t dst = (uint32_t)(nr * 8 + c);
                if (g_board[dst] == EMPTY && cnt < max_m) {
                    moves[cnt++] = (sq << 8) | dst;
                    /* Double push from start rank */
                    if ((side > 0 && r == 1) || (side < 0 && r == 6)) {
                        uint32_t dst2 = (uint32_t)((r + 2 * dir) * 8 + c);
                        if (g_board[dst2] == EMPTY && cnt < max_m) moves[cnt++] = (sq << 8) | dst2;
                    }
                }
                if (c > 0 && cnt < max_m) {
                    uint32_t cd = (uint32_t)(nr * 8 + (c - 1));
                    if (g_board[cd] * side < 0) moves[cnt++] = (sq << 8) | cd;
                }
                if (c < 7 && cnt < max_m) {
                    uint32_t cd = (uint32_t)(nr * 8 + (c + 1));
                    if (g_board[cd] * side < 0) moves[cnt++] = (sq << 8) | cd;
                }
            }
        } else if (ap == WN) {
            uint32_t k;
            for (k = 0; k < 8u && cnt < max_m; ++k) {
                int32_t nr = r + KN_DR[k], nc = c + KN_DC[k];
                if (nr >= 0 && nr < 8 && nc >= 0 && nc < 8) {
                    uint32_t dst = (uint32_t)(nr * 8 + nc);
                    if (g_board[dst] * side <= 0) moves[cnt++] = (sq << 8) | dst;
                }
            }
        } else {
            uint32_t d0 = (ap == WB) ? 4u : 0u;
            uint32_t d1 = (ap == WR) ? 4u : 8u;
            uint32_t max_step = (ap == WK) ? 1u : 7u;
            uint32_t d, s;
            for (d = d0; d < d1 && cnt < max_m; ++d) {
                for (s = 1u; s <= max_step && cnt < max_m; ++s) {
                    int32_t nr = r + SL_DR[d] * (int32_t)s;
                    int32_t nc = c + SL_DC[d] * (int32_t)s;
                    if (nr < 0 || nr >= 8 || nc < 0 || nc >= 8) break;
                    uint32_t dst = (uint32_t)(nr * 8 + nc);
                    if (g_board[dst] == EMPTY) {
                        moves[cnt++] = (sq << 8) | dst;
                    } else {
                        if (g_board[dst] * side < 0) moves[cnt++] = (sq << 8) | dst;
                        break;
                    }
                }
            }
        }
    }
    return cnt;
}

static int32_t sj_negamax(int32_t depth, int32_t alpha, int32_t beta, int32_t side)
{
    g_nodes++;
    if (depth == 0) return sj_eval(side);
    uint32_t moves[48];
    uint32_t n = sj_gen_moves(side, moves, 48u);
    if (n == 0u) return sj_eval(side);
    uint32_t i;
    for (i = 0; i < n; ++i) {
        uint32_t from = moves[i] >> 8, to = moves[i] & 0xFFu;
        int32_t cap = g_board[to];
        g_board[to] = g_board[from];
        g_board[from] = EMPTY;
        int32_t sc = -sj_negamax(depth - 1, -beta, -alpha, -side);
        g_board[from] = g_board[to];
        g_board[to] = cap;
        if (sc >= beta) return beta;
        if (sc > alpha) alpha = sc;
    }
    return alpha;
}

int main(void)
{
    sj_init();
    g_nodes = 0u;
    uint32_t total_moves = 0u;
    int32_t side = 1;
    uint32_t ply, chk = 0u;

    uint64_t c0 = cy_read_cycle64();
    for (ply = 0; ply < 4u; ++ply) {
        uint32_t moves[48];
        uint32_t n = sj_gen_moves(side, moves, 48u);
        int32_t best_sc = -1000000;
        uint32_t best_m = 0u, i;
        if (n == 0u) break;
        for (i = 0; i < n; ++i) {
            uint32_t from = moves[i] >> 8, to = moves[i] & 0xFFu;
            int32_t cap = g_board[to];
            g_board[to] = g_board[from]; g_board[from] = EMPTY;
            int32_t sc = -sj_negamax(1, -1000000, -best_sc, -side);
            g_board[from] = g_board[to]; g_board[to] = cap;
            if (sc > best_sc) { best_sc = sc; best_m = moves[i]; }
        }
        uint32_t bf = best_m >> 8, bt = best_m & 0xFFu;
        g_board[bt] = g_board[bf]; g_board[bf] = EMPTY;
        total_moves++;
        chk = (chk << 8) ^ (best_m & 0xFFFFu);
        side = -side;
    }
    uint64_t c1 = cy_read_cycle64();

    /* Must execute all 4 plies (>0 moves) and search substantial tree nodes */
    uint32_t pass = (total_moves == 4u && g_nodes > 50u) ? 1u : 0u;
    cy_report_result(103u, pass, chk ^ g_nodes, c1 - c0, total_moves, g_nodes);
    return pass ? 0 : 1;
}
