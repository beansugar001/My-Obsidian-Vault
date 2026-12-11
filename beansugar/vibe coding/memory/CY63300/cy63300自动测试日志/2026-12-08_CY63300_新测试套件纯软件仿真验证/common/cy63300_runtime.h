#ifndef CY63300_RUNTIME_H
#define CY63300_RUNTIME_H

#include <stdint.h>
#include <stddef.h>

/* Fixed 32-bit word mailbox at 0x20000000 for bare-metal RTL & silicon */
typedef struct {
    volatile uint32_t status;    /* 0x5A5A0000=RUN, 0x5A5A0001=PASS, 0x5A5A0002=FAIL */
    volatile uint32_t bench_id;
    volatile uint32_t pass_flag; /* 1=PASS, 0=FAIL */
    volatile uint32_t checksum;
    volatile uint32_t cycles_lo;
    volatile uint32_t cycles_hi;
    volatile uint32_t units;
    volatile uint32_t aux0;
} cy_mailbox_t;

#define CY_MAILBOX_ADDR 0x20000000u
#define CY_STATUS_RUN   0x5A5A0000u
#define CY_STATUS_PASS  0x5A5A0001u
#define CY_STATUS_FAIL  0x5A5A0002u

/* Read real CY63300 / TinyRISC-V 64-bit cycle counter via CSR_CYCLE (0xC00) & CSR_CYCLEH (0xC80) */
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

/* 32-bit word RMW helpers to avoid sb/sh on CY63300 HSIZE=WORD AHB bridge */
static inline void cy_rmw_write_u8(uint32_t *word_buf, uint32_t byte_idx, uint8_t val)
{
    uint32_t widx = byte_idx >> 2;
    uint32_t shift = (byte_idx & 3u) << 3;
    uint32_t w = word_buf[widx];
    w = (w & ~(0xFFu << shift)) | ((uint32_t)val << shift);
    word_buf[widx] = w;
}

static inline uint8_t cy_read_u8_from_u32(const uint32_t *word_buf, uint32_t byte_idx)
{
    return (uint8_t)((word_buf[byte_idx >> 2] >> ((byte_idx & 3u) << 3)) & 0xFFu);
}

static inline void cy_rmw_write_i16(uint32_t *word_buf, uint32_t half_idx, int16_t val)
{
    uint32_t widx = half_idx >> 1;
    uint32_t shift = (half_idx & 1u) << 4;
    uint32_t w = word_buf[widx];
    w = (w & ~(0xFFFFu << shift)) | (((uint32_t)(uint16_t)val) << shift);
    word_buf[widx] = w;
}

static inline int16_t cy_read_i16_from_u32(const uint32_t *word_buf, uint32_t half_idx)
{
    return (int16_t)((word_buf[half_idx >> 1] >> ((half_idx & 1u) << 4)) & 0xFFFFu);
}

static inline void cy_word_zero(uint32_t *dst, uint32_t words)
{
    uint32_t i;
    for (i = 0; i < words; ++i) {
        dst[i] = 0u;
    }
}

static inline void cy_word_copy(uint32_t *dst, const uint32_t *src, uint32_t words)
{
    uint32_t i;
    for (i = 0; i < words; ++i) {
        dst[i] = src[i];
    }
}

#if defined(__riscv)
static inline void cy_report_result(uint32_t bench_id, uint32_t pass, uint32_t checksum,
                                    uint64_t cycles, uint32_t units, uint32_t aux0)
{
    cy_mailbox_t *mb = (cy_mailbox_t *)(uintptr_t)CY_MAILBOX_ADDR;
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

#endif /* CY63300_RUNTIME_H */
