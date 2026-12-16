#include "cy63300_runtime_v2.h"

#ifndef FFT_ONLY_CASE
#define FFT_ONLY_CASE 4
#endif
#include "fft512_vectors.h"

#ifndef FFT_VER
#define FFT_VER 1
#endif

#if FFT_VER == 1
#include "fft512_v1_q14.h"
#define FFT_FN(r, i, inv) fft512_v1_q14((r), (i), (inv))
#elif FFT_VER == 3
#include "fft512_v3_opt.h"
#define FFT_FN(r, i, inv) fft512_v3_opt((r), (i), (inv))
#else
#error "Unsupported FFT_VER"
#endif

#ifndef FFT_INVERSE
#define FFT_INVERSE 0u
#endif

#ifndef FFT_ITERS
#define FFT_ITERS 1u
#endif

/* Helper macros to pick the compiled-in test case */
#define CAT3_(a, b, c) a##b##c
#define CAT3(a, b, c) CAT3_(a, b, c)
#if FFT_INVERSE == 0u
#define SRC_RE CAT3(FFT_C, FFT_ONLY_CASE, _RE_IN)
#define SRC_IM CAT3(FFT_C, FFT_ONLY_CASE, _IM_IN)
#define BENCH_ID 11u
#else
#define SRC_RE CAT3(FFT_C, FFT_ONLY_CASE, _IFFT_IN_RE)
#define SRC_IM CAT3(FFT_C, FFT_ONLY_CASE, _IFFT_IN_IM)
#define BENCH_ID 12u
#endif

/* Place output arrays at deterministic SRAM base (right after 64B mailbox) for optional RTL SRAM dump */
int32_t g_re[FFT512_N];
int32_t g_im[FFT512_N];
/* Per-iteration cycle & checksum log (up to 256 entries = 1024 bytes each) */
volatile uint32_t g_iter_cyc[256];
volatile uint32_t g_iter_chk[256];

static __attribute__((noinline)) void restore_input(int32_t *dst_re, int32_t *dst_im)
{
    uint32_t i;
    for (i = 0; i < FFT512_N; ++i) {
        dst_re[i] = SRC_RE[i];
        dst_im[i] = SRC_IM[i];
    }
}

int main(void)
{
    uint32_t it;
    uint64_t total_kernel_cyc = 0ULL;
    uint64_t total_prep_cyc   = 0ULL;
    uint32_t first_chk = 0u;
    uint32_t all_match = 1u;

    /* Measure timer read overhead (back-to-back cy_read_cycle64) */
    uint64_t t_ov0 = cy_read_cycle64();
    uint64_t t_ov1 = cy_read_cycle64();
    uint32_t timer_ovh = (uint32_t)(t_ov1 - t_ov0);

    for (it = 0; it < FFT_ITERS; ++it) {
        uint64_t p0 = cy_read_cycle64();
        restore_input(g_re, g_im);
        uint64_t p1 = cy_read_cycle64();
        total_prep_cyc += (p1 - p0);

        /* Prevent compiler from hoisting/eliminating repeated FFT calls */
        __asm__ volatile ("" : : "r"(g_re), "r"(g_im) : "memory");
        if (it == 0u) cy_perf_win_start();
        uint64_t c0 = cy_read_cycle64();
        FFT_FN(g_re, g_im, FFT_INVERSE);
        uint64_t c1 = cy_read_cycle64();
        if (it == 0u) cy_perf_win_stop();
        __asm__ volatile ("" : : "r"(g_re), "r"(g_im) : "memory");

        uint64_t dc = c1 - c0;
        total_kernel_cyc += dc;

        uint32_t chk = cy_fnv1a_words((const uint32_t *)g_re, FFT512_N)
                     ^ (cy_fnv1a_words((const uint32_t *)g_im, FFT512_N) << 1);
        if (it < 256u) {
            g_iter_cyc[it] = (uint32_t)dc;
            g_iter_chk[it] = chk;
        }
        if (it == 0u) first_chk = chk;
        else if (chk != first_chk) all_match = 0u;
    }

#if !defined(__riscv)
    /* On host PC, optionally dump all 512 (re, im) points for Python NumPy comparison */
    #ifdef HOST_DUMP_OUT
    for (uint32_t i = 0; i < FFT512_N; ++i) {
        printf("PT %u %d %d\n", i, g_re[i], g_im[i]);
    }
    #endif
#endif

    cy_set_aux(timer_ovh, (uint32_t)total_prep_cyc, (uint32_t)(uintptr_t)g_re, (uint32_t)(uintptr_t)g_im);
    cy_report_result(BENCH_ID, all_match, first_chk, total_kernel_cyc, FFT_ITERS, (uint32_t)g_iter_cyc[0]);
    return all_match ? 0 : 1;
}
