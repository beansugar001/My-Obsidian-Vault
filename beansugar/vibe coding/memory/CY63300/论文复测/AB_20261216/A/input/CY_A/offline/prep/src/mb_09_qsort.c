#include "cy63300_runtime.h"

/* MiBench Qsort: iterative in-place Quicksort on 128 x int32_t (zero recursion overflow, zero sb/sh) */
#define QS_N 128u
static int32_t g_arr[QS_N];
static int32_t g_stack_lo[64];
static int32_t g_stack_hi[64];

static void qsort_i32(int32_t *a, int32_t n)
{
    int32_t top = 0;
    g_stack_lo[0] = 0;
    g_stack_hi[0] = n - 1;
    top = 1;

    while (top > 0) {
        top--;
        int32_t lo = g_stack_lo[top];
        int32_t hi = g_stack_hi[top];
        if (lo >= hi) continue;

        int32_t pivot = a[(lo + hi) >> 1];
        int32_t i = lo, j = hi;
        while (i <= j) {
            while (a[i] < pivot) i++;
            while (a[j] > pivot) j--;
            if (i <= j) {
                int32_t tmp = a[i]; a[i] = a[j]; a[j] = tmp;
                i++; j--;
            }
        }
        if (lo < j) { g_stack_lo[top] = lo; g_stack_hi[top] = j; top++; }
        if (i < hi) { g_stack_lo[top] = i;  g_stack_hi[top] = hi; top++; }
    }
}

int main(void)
{
    uint32_t i, s = 0xCAFEBABEu;
    uint32_t xor_before = 0u, sum_before = 0u;
    for (i = 0; i < QS_N; ++i) {
        s = s * 1664525u + 1013904223u;
        g_arr[i] = (int32_t)s;
        xor_before ^= (uint32_t)g_arr[i];
        sum_before += (uint32_t)g_arr[i];
    }

    uint64_t c0 = cy_read_cycle64();
    qsort_i32(g_arr, (int32_t)QS_N);
    uint64_t c1 = cy_read_cycle64();

    /* Self-check: strictly non-decreasing + multiset XOR & sum preserved */
    uint32_t pass = 1u, xor_after = 0u, sum_after = 0u;
    for (i = 0; i < QS_N; ++i) {
        xor_after ^= (uint32_t)g_arr[i];
        sum_after += (uint32_t)g_arr[i];
        if (i > 0u && g_arr[i - 1u] > g_arr[i]) pass = 0u;
    }
    if (xor_before != xor_after || sum_before != sum_after) pass = 0u;

    cy_report_result(9u, pass, xor_after ^ (uint32_t)g_arr[0], c1 - c0, QS_N, (uint32_t)g_arr[QS_N - 1u]);
    return pass ? 0 : 1;
}
