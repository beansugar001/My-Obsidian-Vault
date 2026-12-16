#ifndef BENCHMARK_H
#define BENCHMARK_H

#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>
#include <string.h>
#include "xprintf.h"
#include "risc_time.h"
#include "uart.h"
#include "riscv_irq.h"

#define BENCH_START(name) \
    uint32_t _bench_start = Get_counter(); \
    xprintf("  [%s] start...\r\n", name)

#define BENCH_END(name) \
    do { \
        uint32_t _bench_end = Get_counter(); \
        xprintf("  [%s] done, elapsed: %lu\r\n", name, _bench_end - _bench_start); \
    } while(0)

void bench_crc32(void);
void bench_aes_enc(void);
void bench_aes_dec(void);
void bench_blowfish_enc(void);
void bench_blowfish_dec(void);
void bench_sha1(void);
void bench_bitcount(void);
void bench_stringsearch(void);
void bench_qsort(void);
void bench_basicmath(void);
void bench_fft(void);
void bench_ifft(void);
void bench_adpcm_enc(void);
void bench_adpcm_dec(void);
void bench_gsm_enc(void);
void bench_gsm_dec(void);
void bench_dijkstra(void);
void bench_patricia(void);

#endif
