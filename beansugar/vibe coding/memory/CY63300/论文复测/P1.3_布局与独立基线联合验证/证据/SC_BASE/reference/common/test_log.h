#ifndef TEST_LOG_H
#define TEST_LOG_H

#include <stdint.h>
#include "platform.h"
#include "perf_counter.h"

static inline void log_str(const char *s) { while (*s) platform_putc(*s++); }
static inline void log_u64(uint64_t v) {
    char buf[24]; int i = 0;
    if (v == 0) { platform_putc('0'); return; }
    while (v && i < (int)sizeof(buf)) { buf[i++] = (char)('0' + (v % 10u)); v /= 10u; }
    while (i--) platform_putc(buf[i]);
}
static inline void log_csv_header(void) {
    log_str("test,config,seed,iterations,cycles,instret,mc_hit,mc_miss,hat_refill,hat_alloc_scan,hat_state_update,stall,exceptions,pass\n");
}
static inline void log_csv_row(const char *test, uint32_t config, uint32_t seed,
                               uint32_t iterations, perf_snapshot_t d, uint32_t pass) {
    log_str(test); platform_putc(',');
    log_u64(config); platform_putc(','); log_u64(seed); platform_putc(',');
    log_u64(iterations); platform_putc(','); log_u64(d.cycles); platform_putc(',');
    log_u64(d.instret); platform_putc(','); log_u64(d.mc_hit); platform_putc(',');
    log_u64(d.mc_miss); platform_putc(','); log_u64(d.hat_refill); platform_putc(',');
    log_u64(d.hat_alloc_scan); platform_putc(','); log_u64(d.hat_state_update); platform_putc(',');
    log_u64(d.sec_stall); platform_putc(','); log_u64(d.sec_exc); platform_putc(',');
    log_u64(pass); platform_putc('\n');
}
static inline void log_kv(const char *name, uint64_t value) {
    log_str("# "); log_str(name); platform_putc('='); log_u64(value); platform_putc('\n');
}

#endif
