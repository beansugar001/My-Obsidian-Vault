#ifndef CY63300_RUNTIME_V2_H
#define CY63300_RUNTIME_V2_H

#include <stdint.h>
#include <stddef.h>

typedef struct {
    volatile uint32_t status;    /* 0x20000000: 0x5A5A0000=RUN, 0x5A5A0001=PASS, 0x5A5A0002=FAIL */
    volatile uint32_t bench_id;  /* 0x20000004 */
    volatile uint32_t pass_flag; /* 0x20000008 */
    volatile uint32_t checksum;  /* 0x2000000C */
    volatile uint32_t cycles_lo; /* 0x20000010 */
    volatile uint32_t cycles_hi; /* 0x20000014 */
    volatile uint32_t units;     /* 0x20000018 */
    volatile uint32_t aux0;      /* 0x2000001C */
    volatile uint32_t perf_ctrl; /* 0x20000020: 0xC0DE0001 start, 0xC0DE0002 stop */
    volatile uint32_t aux1;      /* 0x20000024 */
    volatile uint32_t aux2;      /* 0x20000028 */
    volatile uint32_t aux3;      /* 0x2000002C */
    volatile uint32_t aux4;      /* 0x20000030 */
} cy_mailbox_v2_t;

#define CY_MAILBOX_ADDR 0x20000000u
#define CY_STATUS_RUN   0x5A5A0000u
#define CY_STATUS_PASS  0x5A5A0001u
#define CY_STATUS_FAIL  0x5A5A0002u

static inline uint64_t cy_read_cycle64(void)
{
#if defined(__riscv)
    uint32_t hi1, lo, hi2;
    do {
        __asm__ volatile ("csrr %0, 0xC80" : "=r"(hi1));
        __asm__ volatile ("csrr %0, 0xC00" : "=r"(lo));
        __asm__ volatile ("csrr %0, 0xC80" : "=r"(hi2));
    } while (hi1 != hi2);
    return ((uint64_t)hi1 << 32) | (uint64_t)lo;
#else
    return 0ULL;
#endif
}

static inline void cy_perf_win_start(void)
{
#if defined(__riscv) && defined(ENABLE_RTL_PERF_WIN)
    cy_mailbox_v2_t *mb = (cy_mailbox_v2_t *)(uintptr_t)CY_MAILBOX_ADDR;
    mb->perf_ctrl = 0xC0DE0001u;
#endif
}

static inline void cy_perf_win_stop(void)
{
#if defined(__riscv) && defined(ENABLE_RTL_PERF_WIN)
    cy_mailbox_v2_t *mb = (cy_mailbox_v2_t *)(uintptr_t)CY_MAILBOX_ADDR;
    mb->perf_ctrl = 0xC0DE0002u;
#endif
}

static inline void cy_set_aux(uint32_t a1, uint32_t a2, uint32_t a3, uint32_t a4)
{
#if defined(__riscv)
    cy_mailbox_v2_t *mb = (cy_mailbox_v2_t *)(uintptr_t)CY_MAILBOX_ADDR;
    mb->aux1 = a1;
    mb->aux2 = a2;
    mb->aux3 = a3;
    mb->aux4 = a4;
#else
    (void)a1; (void)a2; (void)a3; (void)a4;
#endif
}

static inline uint32_t cy_fnv1a_words(const uint32_t *p, uint32_t n)
{
    uint32_t h = 2166136261u;
    uint32_t i;
    for (i = 0; i < n; ++i) {
        uint32_t w = p[i];
        h ^= (w & 0xFFu);         h *= 16777619u;
        h ^= ((w >> 8) & 0xFFu);  h *= 16777619u;
        h ^= ((w >> 16) & 0xFFu); h *= 16777619u;
        h ^= ((w >> 24) & 0xFFu); h *= 16777619u;
    }
    return h;
}

#if defined(__riscv)
static inline void cy_report_result(uint32_t bench_id, uint32_t pass, uint32_t checksum,
                                    uint64_t cycles, uint32_t units, uint32_t aux0)
{
    cy_mailbox_v2_t *mb = (cy_mailbox_v2_t *)(uintptr_t)CY_MAILBOX_ADDR;
    mb->bench_id  = bench_id;
    mb->pass_flag = pass ? 1u : 0u;
    mb->checksum  = checksum;
    mb->cycles_lo = (uint32_t)(cycles & 0xFFFFFFFFu);
    mb->cycles_hi = (uint32_t)(cycles >> 32);
    mb->units     = units;
    mb->aux0      = aux0;
    mb->status    = pass ? CY_STATUS_PASS : CY_STATUS_FAIL;
}
#else
#include <stdio.h>
static inline void cy_report_result(uint32_t bench_id, uint32_t pass, uint32_t checksum,
                                    uint64_t cycles, uint32_t units, uint32_t aux0)
{
    printf("BENCH id=%u status=%s checksum=0x%08x units=%u aux0=0x%08x host_cyc=%llu\n",
           bench_id, pass ? "PASS" : "FAIL", checksum, units, aux0,
           (unsigned long long)cycles);
}
#endif

#endif
