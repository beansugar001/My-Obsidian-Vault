#include <stdint.h>

/* Memory-mapped hardware timer / sensor / TB control peripheral on RIB slave_3 (0x30000000) */
#define MMIO_TIMER_ACK      (*(volatile uint32_t *)0x30000000u)
#define MMIO_SENSOR_DATA    (*(volatile uint32_t *)0x30000004u)
#define MMIO_TB_CTRL        (*(volatile uint32_t *)0x30000008u)
#define MMIO_TARGET_IRQS    (*(volatile uint32_t *)0x3000000Cu)
#define MMIO_BG_CHECKSUM    (*(volatile uint32_t *)0x30000010u)
#define MMIO_RING_OVERFLOW  (*(volatile uint32_t *)0x30000014u)
#define MMIO_BG_ITERS       (*(volatile uint32_t *)0x30000018u)

#ifndef WORKLOAD
#define WORKLOAD 0
#endif

#ifndef INIT_MSTATUS
/* Standard RISC-V: MIE=1 (0x08). Use -DINIT_MSTATUS=0x88 only if testing MPIE workaround */
#define INIT_MSTATUS 0x08u
#endif

/* Ring buffer & compact streaming log (matching Paper Section VI-D: 64-entry ring buffer, 8-pt avg) */
#define RING_SIZE 64u
#define RING_MASK (RING_SIZE - 1u)
#define LOG_SIZE  64u
#define LOG_MASK  (LOG_SIZE - 1u)

volatile uint32_t g_ring[RING_SIZE];
volatile uint32_t g_ring_head = 0;
volatile uint32_t g_ring_tail = 0;
volatile uint32_t g_irq_cnt   = 0;
volatile uint32_t g_ring_ovf  = 0;

/* Non-heap static scratchpad for Scene 3 & logging (in 0x20004000..0x2000FFFF) */
uint32_t g_win[8];
uint32_t g_log_avg[LOG_SIZE];
uint32_t g_log_chk[LOG_SIZE];
uint32_t g_mem_arr[64];

/* BASE-mode lightweight bare-metal fixed-block heap allocator over exact same 0x20000000..0x20003FFF pool */
#ifdef FW_BASE
static uint32_t base_pool_used[8]; /* 256 slots * 64 B = 16 KB */
static uint32_t base_next_hint = 0;

static __attribute__((noinline)) uint32_t base_halloc(uint32_t sz, uint32_t tag) {
    (void)sz; (void)tag;
    for (uint32_t k = 0; k < 256u; k++) {
        uint32_t idx = (base_next_hint + k) & 255u;
        uint32_t w = idx >> 5;
        uint32_t b = 1u << (idx & 31u);
        if ((base_pool_used[w] & b) == 0u) {
            base_pool_used[w] |= b;
            base_next_hint = (idx + 1u) & 255u;
            return 0x20000000u + (idx << 6);
        }
    }
    return 0u;
}

static __attribute__((noinline)) void base_hfree(uint32_t ptr) {
    if (ptr >= 0x20000000u && ptr < 0x20004000u) {
        uint32_t idx = (ptr - 0x20000000u) >> 6;
        base_pool_used[idx >> 5] &= ~(1u << (idx & 31u));
    }
}
#endif

/* Inline ASM helpers that keep live SEHTAG heap pointers in callee-saved registers (s2..s11)
 * so standard caller-saved ISR spilling (t0..t6, a0..a7) never clears shadow has_pid[]. */
#ifndef FW_BASE
static inline uint32_t hw_halloc_rw_hfree(uint32_t v0, uint32_t v1, uint32_t v2, uint32_t v3) {
    uint32_t sum;
    register uint32_t r_v0 asm("a0") = v0;
    register uint32_t r_v1 asm("a1") = v1;
    register uint32_t r_v2 asm("a2") = v2;
    register uint32_t r_v3 asm("a3") = v3;
    asm volatile (
        "li   t4, 64\n\t"
        "li   t5, 5\n\t"
        ".insn r 0x0b, 1, 0, s2, t4, t5\n\t"   /* HALLOC s2, 64, tag=5 */
        "sw   %1, 0(s2)\n\t"
        "sw   %2, 4(s2)\n\t"
        "sw   %3, 8(s2)\n\t"
        "sw   %4, 12(s2)\n\t"
        "lw   t4, 0(s2)\n\t"
        "lw   t5, 4(s2)\n\t"
        "add  %0, t4, t5\n\t"
        "lw   t4, 8(s2)\n\t"
        "lw   t5, 12(s2)\n\t"
        "xor  t4, t4, t5\n\t"
        "add  %0, %0, t4\n\t"
        ".insn r 0x0b, 2, 0, x0, s2, x0\n\t"   /* HFREE s2 */
        : "=&r"(sum)
        : "r"(r_v0), "r"(r_v1), "r"(r_v2), "r"(r_v3)
        : "s2", "t4", "t5", "memory"
    );
    return sum;
}
#else
static inline uint32_t hw_halloc_rw_hfree(uint32_t v0, uint32_t v1, uint32_t v2, uint32_t v3) {
    volatile uint32_t *p = (volatile uint32_t *)base_halloc(64u, 5u);
    p[0] = v0;
    p[1] = v1;
    p[2] = v2;
    p[3] = v3;
    uint32_t a = p[0];
    uint32_t b = p[1];
    uint32_t c = p[2];
    uint32_t d = p[3];
    uint32_t sum = (a + b) + (c ^ d);
    base_hfree((uint32_t)p);
    return sum;
}
#endif

/* =========================================================================
 * Machine-Mode Timer Interrupt Service Routine (Real GCC-generated prologue,
 * body, epilogue, and mret -- ZERO hand-tuned artificial wait cycles!)
 * ========================================================================= */
void __attribute__((interrupt("machine"), aligned(4), noinline)) timer_isr(void) {
    /* First body action: acknowledge hardware timer IRQ & latch sensor sample */
    MMIO_TIMER_ACK = 1u;
    uint32_t sample = MMIO_SENSOR_DATA;
    uint32_t head = g_ring_head;
    uint32_t tail = g_ring_tail;
    if ((head - tail) < RING_SIZE) {
        g_ring[head & RING_MASK] = sample;
        g_ring_head = head + 1u;
    } else {
        g_ring_ovf++;
    }
    g_irq_cnt++;
}

static inline void enable_timer_interrupts(void) {
    uint32_t vec = (uint32_t)&timer_isr;
    uint32_t mst = INIT_MSTATUS;
    asm volatile ("csrw mtvec, %0" :: "r"(vec));
    asm volatile ("csrw mstatus, %0" :: "r"(mst));
}

static inline void disable_timer_interrupts(void) {
    asm volatile ("csrw mstatus, zero");
}

/* Drain any newly arrived sensor packet from ring buffer (used by Workload 0 & 9) */
static inline void process_pending_packets(uint32_t *win_idx, uint32_t *win_sum,
                                           uint32_t *chk, uint32_t *pkt_cnt) {
    while (g_ring_tail != g_ring_head) {
        uint32_t tail = g_ring_tail;
        uint32_t s = g_ring[tail & RING_MASK];
        g_ring_tail = tail + 1u;

        /* 8-point moving average */
        uint32_t wi = (*win_idx) & 7u;
        uint32_t old = g_win[wi];
        g_win[wi] = s;
        *win_sum = (*win_sum) - old + s;
        *win_idx = wi + 1u;
        uint32_t avg = (*win_sum) >> 3;

        /* Deterministic checksum */
        uint32_t c = (*chk);
        c = ((c << 5) | (c >> 27)) ^ s ^ avg;
        *chk = c;

        /* Compact RAM-based log */
        uint32_t pi = (*pkt_cnt) & LOG_MASK;
        g_log_avg[pi] = avg;
        g_log_chk[pi] = c;
        *pkt_cnt = (*pkt_cnt) + 1u;
    }
}

int main(void) {
    uint32_t target = MMIO_TARGET_IRQS;
    uint32_t win_idx = 0, win_sum = 0, chk = 0x13579BDFu, pkt_cnt = 0;
    uint32_t bg_iters = 0;

    for (uint32_t i = 0; i < 8u; i++) g_win[i] = 0u;
    for (uint32_t i = 0; i < 64u; i++) g_mem_arr[i] = (i * 0x101u) ^ 0x5A5Au;

    enable_timer_interrupts();

    /* Signal TB that CPU is initialized and interrupts are armed */
    MMIO_TB_CTRL = 1u;

#if WORKLOAD == 0
    /* =====================================================================
     * Formal Table VII Workload (Paper Section VI-D):
     * 64-entry ring buffer + 8-point moving avg + checksum + controlled
     * halloc/hfree heap object lifecycle + RAM-based logging
     * ===================================================================== */
    while (g_irq_cnt < target) {
        process_pending_packets(&win_idx, &win_sum, &chk, &pkt_cnt);
        uint32_t hres = hw_halloc_rw_hfree(chk, win_sum, pkt_cnt, bg_iters);
        chk ^= hres;
        bg_iters++;
    }
    process_pending_packets(&win_idx, &win_sum, &chk, &pkt_cnt);

#elif WORKLOAD == 1
    /* Scene 1: Idle / simple tight polling loop */
    while (g_irq_cnt < target) {
        bg_iters++;
    }
    chk ^= bg_iters;

#elif WORKLOAD == 2
    /* Scene 2: Ordinary integer ALU computation */
    uint32_t a = 0x12345678u, b = 0x9ABCDEF1u, c = 0x55AA33CCu;
    while (g_irq_cnt < target) {
        a = (a + b) ^ (c >> 3);
        b = (b - a) + (c << 2);
        c = (c ^ a) + (b >> 1);
        a = (a + c) ^ (b << 4);
        b = (b + a) - (c >> 2);
        c = (c + b) ^ (a >> 5);
        bg_iters++;
    }
    chk ^= a ^ b ^ c;

#elif WORKLOAD == 3
    /* Scene 3: Continuous memory R/W (non-heap RAM array) */
    uint32_t idx = 0;
    while (g_irq_cnt < target) {
        uint32_t i0 = idx & 63u;
        uint32_t i1 = (idx + 1u) & 63u;
        uint32_t v0 = g_mem_arr[i0];
        uint32_t v1 = g_mem_arr[i1];
        g_mem_arr[i0] = v0 ^ v1 ^ 0xA5A5u;
        g_mem_arr[i1] = v1 + v0 + 1u;
        chk ^= (v0 + v1);
        idx += 2u;
        bg_iters++;
    }

#elif WORKLOAD == 4
    /* Scene 4: Frequent halloc + hfree (single-object alloc/write/read/free) */
    while (g_irq_cnt < target) {
        chk ^= hw_halloc_rw_hfree(bg_iters, chk, 0x11223344u, 0x55667788u);
        bg_iters++;
    }

#elif WORKLOAD == 5
    /* Scene 5: MetaCache HIT accesses (4 live heap objects <= 8 MetaCache ways) */
#ifndef FW_BASE
    asm volatile (
        "li   t4, 64\n\t"
        "li   t5, 5\n\t"
        ".insn r 0x0b, 1, 0, s2, t4, t5\n\t"
        ".insn r 0x0b, 1, 0, s3, t4, t5\n\t"
        ".insn r 0x0b, 1, 0, s4, t4, t5\n\t"
        ".insn r 0x0b, 1, 0, s5, t4, t5\n\t"
        "li   t4, 0x11110001\n\t"
        "sw   t4, 0(s2)\n\t"
        "sw   t4, 0(s3)\n\t"
        "sw   t4, 0(s4)\n\t"
        "sw   t4, 0(s5)\n\t"
        ::: "s2","s3","s4","s5","t4","t5","memory"
    );
    while (g_irq_cnt < target) {
        uint32_t acc;
        asm volatile (
            "lw   t4, 0(s2)\n\t"
            "lw   t5, 0(s3)\n\t"
            "add  %0, t4, t5\n\t"
            "lw   t4, 0(s4)\n\t"
            "lw   t5, 0(s5)\n\t"
            "xor  t4, t4, t5\n\t"
            "add  %0, %0, t4\n\t"
            "sw   %0, 0(s2)\n\t"
            : "=&r"(acc) :: "t4","t5","memory"
        );
        chk ^= acc;
        bg_iters++;
    }
    asm volatile (
        ".insn r 0x0b, 2, 0, x0, s2, x0\n\t"
        ".insn r 0x0b, 2, 0, x0, s3, x0\n\t"
        ".insn r 0x0b, 2, 0, x0, s4, x0\n\t"
        ".insn r 0x0b, 2, 0, x0, s5, x0\n\t"
        ::: "s2","s3","s4","s5","memory"
    );
#else
    volatile uint32_t *p0 = (volatile uint32_t *)base_halloc(64u, 5u);
    volatile uint32_t *p1 = (volatile uint32_t *)base_halloc(64u, 5u);
    volatile uint32_t *p2 = (volatile uint32_t *)base_halloc(64u, 5u);
    volatile uint32_t *p3 = (volatile uint32_t *)base_halloc(64u, 5u);
    p0[0] = 0x11110001u; p1[0] = 0x11110001u; p2[0] = 0x11110001u; p3[0] = 0x11110001u;
    while (g_irq_cnt < target) {
        uint32_t acc = (p0[0] + p1[0]) + (p2[0] ^ p3[0]);
        p0[0] = acc;
        chk ^= acc;
        bg_iters++;
    }
    base_hfree((uint32_t)p0); base_hfree((uint32_t)p1);
    base_hfree((uint32_t)p2); base_hfree((uint32_t)p3);
#endif

#elif WORKLOAD == 6
    /* Scene 6: MetaCache MISS accesses (10 live heap objects > 8 MetaCache ways,
     * round-robin access forces 100% MetaCache miss + 3-cyc refill on every access!) */
#ifndef FW_BASE
    asm volatile (
        "li   t4, 64\n\t"
        "li   t5, 5\n\t"
        ".insn r 0x0b, 1, 0, s2,  t4, t5\n\t"
        ".insn r 0x0b, 1, 0, s3,  t4, t5\n\t"
        ".insn r 0x0b, 1, 0, s4,  t4, t5\n\t"
        ".insn r 0x0b, 1, 0, s5,  t4, t5\n\t"
        ".insn r 0x0b, 1, 0, s6,  t4, t5\n\t"
        ".insn r 0x0b, 1, 0, s7,  t4, t5\n\t"
        ".insn r 0x0b, 1, 0, s8,  t4, t5\n\t"
        ".insn r 0x0b, 1, 0, s9,  t4, t5\n\t"
        ".insn r 0x0b, 1, 0, s10, t4, t5\n\t"
        ".insn r 0x0b, 1, 0, s11, t4, t5\n\t"
        "li   t4, 0x22220001\n\t"
        "sw t4,0(s2)\n\t sw t4,0(s3)\n\t sw t4,0(s4)\n\t sw t4,0(s5)\n\t sw t4,0(s6)\n\t"
        "sw t4,0(s7)\n\t sw t4,0(s8)\n\t sw t4,0(s9)\n\t sw t4,0(s10)\n\t sw t4,0(s11)\n\t"
        ::: "s2","s3","s4","s5","s6","s7","s8","s9","s10","s11","t4","t5","memory"
    );
    while (g_irq_cnt < target) {
        uint32_t acc;
        asm volatile (
            "lw t4, 0(s2)\n\t  lw t5, 0(s3)\n\t  add %0, t4, t5\n\t"
            "lw t4, 0(s4)\n\t  lw t5, 0(s5)\n\t  add %0, %0, t4\n\t  xor %0, %0, t5\n\t"
            "lw t4, 0(s6)\n\t  lw t5, 0(s7)\n\t  add %0, %0, t4\n\t  xor %0, %0, t5\n\t"
            "lw t4, 0(s8)\n\t  lw t5, 0(s9)\n\t  add %0, %0, t4\n\t  xor %0, %0, t5\n\t"
            "lw t4, 0(s10)\n\t lw t5, 0(s11)\n\t add %0, %0, t4\n\t  xor %0, %0, t5\n\t"
            : "=&r"(acc) :: "t4","t5","memory"
        );
        chk ^= acc;
        bg_iters++;
    }
    asm volatile (
        ".insn r 0x0b, 2, 0, x0, s2, x0\n\t  .insn r 0x0b, 2, 0, x0, s3, x0\n\t"
        ".insn r 0x0b, 2, 0, x0, s4, x0\n\t  .insn r 0x0b, 2, 0, x0, s5, x0\n\t"
        ".insn r 0x0b, 2, 0, x0, s6, x0\n\t  .insn r 0x0b, 2, 0, x0, s7, x0\n\t"
        ".insn r 0x0b, 2, 0, x0, s8, x0\n\t  .insn r 0x0b, 2, 0, x0, s9, x0\n\t"
        ".insn r 0x0b, 2, 0, x0, s10, x0\n\t .insn r 0x0b, 2, 0, x0, s11, x0\n\t"
        ::: "s2","s3","s4","s5","s6","s7","s8","s9","s10","s11","memory"
    );
#else
    volatile uint32_t *ps[10];
    for (uint32_t i = 0; i < 10u; i++) {
        ps[i] = (volatile uint32_t *)base_halloc(64u, 5u);
        ps[i][0] = 0x22220001u;
    }
    while (g_irq_cnt < target) {
        uint32_t acc = 0;
        for (uint32_t i = 0; i < 10u; i++) acc = (acc + ps[i][0]) ^ (i + 1u);
        chk ^= acc;
        bg_iters++;
    }
    for (uint32_t i = 0; i < 10u; i++) base_hfree((uint32_t)ps[i]);
#endif

#elif WORKLOAD == 7
    /* Scene 7: HAT active lifecycle contention (tight back-to-back halloc + hfree pairs,
     * maximizing probability that timer IRQ lands right inside HAT FSM execution!) */
#ifndef FW_BASE
    while (g_irq_cnt < target) {
        asm volatile (
            "li   t4, 64\n\t"
            "li   t5, 3\n\t"
            ".insn r 0x0b, 1, 0, s2, t4, t5\n\t"
            ".insn r 0x0b, 1, 0, s3, t4, t5\n\t"
            ".insn r 0x0b, 1, 0, s4, t4, t5\n\t"
            ".insn r 0x0b, 1, 0, s5, t4, t5\n\t"
            ".insn r 0x0b, 2, 0, x0, s2, x0\n\t"
            ".insn r 0x0b, 2, 0, x0, s3, x0\n\t"
            ".insn r 0x0b, 2, 0, x0, s4, x0\n\t"
            ".insn r 0x0b, 2, 0, x0, s5, x0\n\t"
            ::: "s2","s3","s4","s5","t4","t5","memory"
        );
        bg_iters++;
    }
#else
    while (g_irq_cnt < target) {
        uint32_t p0 = base_halloc(64u, 3u);
        uint32_t p1 = base_halloc(64u, 3u);
        uint32_t p2 = base_halloc(64u, 3u);
        uint32_t p3 = base_halloc(64u, 3u);
        base_hfree(p0); base_hfree(p1); base_hfree(p2); base_hfree(p3);
        bg_iters++;
    }
#endif
    chk ^= bg_iters;

#elif WORKLOAD == 8
    /* Scene 8: Ordinary RV32M mul loop (contrasts V3 1-cyc mul vs V7 2-cyc pipelined mul) */
    uint32_t x = 0x12345u, y = 0x6789Bu;
    while (g_irq_cnt < target) {
        uint32_t p0, p1, p2, p3;
        asm volatile (
            "mul %0, %4, %5\n\t"
            "mul %1, %0, %5\n\t"
            "mul %2, %1, %4\n\t"
            "mul %3, %2, %0\n\t"
            : "=&r"(p0), "=&r"(p1), "=&r"(p2), "=&r"(p3)
            : "r"(x), "r"(y)
        );
        x = p0 ^ p2 ^ 0x31415u;
        y = p1 + p3 + 0x27182u;
        bg_iters++;
    }
    chk ^= x ^ y;

#elif WORKLOAD == 9
    /* Scene 9: Mixed full workload (ring buffer + 8-pt avg + mul + halloc/hfree + MetaCache miss) */
#ifndef FW_BASE
    register uint32_t hp0 asm("s3"), hp1 asm("s4"), hp2 asm("s5");
    register uint32_t hp3 asm("s6"), hp4 asm("s7"), hp5 asm("s8");
    register uint32_t hp6 asm("s9"), hp7 asm("s10"), hp8 asm("s11");
    asm volatile (
        "li t4, 64\n\t li t5, 5\n\t"
        ".insn r 0x0b, 1, 0, %0, t4, t5\n\t"
        ".insn r 0x0b, 1, 0, %1, t4, t5\n\t"
        ".insn r 0x0b, 1, 0, %2, t4, t5\n\t"
        ".insn r 0x0b, 1, 0, %3, t4, t5\n\t"
        ".insn r 0x0b, 1, 0, %4, t4, t5\n\t"
        ".insn r 0x0b, 1, 0, %5, t4, t5\n\t"
        ".insn r 0x0b, 1, 0, %6, t4, t5\n\t"
        ".insn r 0x0b, 1, 0, %7, t4, t5\n\t"
        ".insn r 0x0b, 1, 0, %8, t4, t5\n\t"
        "sw t4,0(%0)\n\t sw t4,0(%1)\n\t sw t4,0(%2)\n\t sw t4,0(%3)\n\t"
        "sw t4,0(%4)\n\t sw t4,0(%5)\n\t sw t4,0(%6)\n\t sw t4,0(%7)\n\t sw t4,0(%8)\n\t"
        : "=r"(hp0),"=r"(hp1),"=r"(hp2),"=r"(hp3),"=r"(hp4),"=r"(hp5),"=r"(hp6),"=r"(hp7),"=r"(hp8)
        :: "t4","t5","memory"
    );
    uint32_t mx = 0x1357u, my = 0x2468u;
    while (g_irq_cnt < target) {
        process_pending_packets(&win_idx, &win_sum, &chk, &pkt_cnt);
        uint32_t acc;
        asm volatile (
            "lw t4, 0(%2)\n\t  lw t5, 0(%3)\n\t  add %0, t4, t5\n\t"
            "lw t4, 0(%4)\n\t  lw t5, 0(%5)\n\t  add %0, %0, t4\n\t"
            "lw t4, 0(%6)\n\t  lw t5, 0(%7)\n\t  add %0, %0, t5\n\t"
            "lw t4, 0(%8)\n\t  lw t5, 0(%9)\n\t  xor %0, %0, t4\n\t"
            "lw t4, 0(%10)\n\t mul t5, t4, %1\n\t add %0, %0, t5\n\t"
            : "=&r"(acc)
            : "r"(mx), "r"(hp0),"r"(hp1),"r"(hp2),"r"(hp3),"r"(hp4),"r"(hp5),"r"(hp6),"r"(hp7),"r"(hp8)
            : "t4","t5","memory"
        );
        uint32_t hres = hw_halloc_rw_hfree(acc, mx, my, bg_iters);
        mx = (mx * 33u) ^ hres;
        my = my + acc + 1u;
        chk ^= mx ^ my;
        bg_iters++;
    }
    asm volatile (
        ".insn r 0x0b, 2, 0, x0, %0, x0\n\t  .insn r 0x0b, 2, 0, x0, %1, x0\n\t"
        ".insn r 0x0b, 2, 0, x0, %2, x0\n\t  .insn r 0x0b, 2, 0, x0, %3, x0\n\t"
        ".insn r 0x0b, 2, 0, x0, %4, x0\n\t  .insn r 0x0b, 2, 0, x0, %5, x0\n\t"
        ".insn r 0x0b, 2, 0, x0, %6, x0\n\t  .insn r 0x0b, 2, 0, x0, %7, x0\n\t"
        ".insn r 0x0b, 2, 0, x0, %8, x0\n\t"
        :: "r"(hp0),"r"(hp1),"r"(hp2),"r"(hp3),"r"(hp4),"r"(hp5),"r"(hp6),"r"(hp7),"r"(hp8)
        : "memory"
    );
#else
    volatile uint32_t *ps[9];
    for (uint32_t i = 0; i < 9u; i++) {
        ps[i] = (volatile uint32_t *)base_halloc(64u, 5u);
        ps[i][0] = 64u;
    }
    uint32_t mx = 0x1357u, my = 0x2468u;
    while (g_irq_cnt < target) {
        process_pending_packets(&win_idx, &win_sum, &chk, &pkt_cnt);
        uint32_t acc = 0;
        for (uint32_t i = 0; i < 9u; i++) acc += ps[i][0];
        acc += ps[8][0] * mx;
        uint32_t hres = hw_halloc_rw_hfree(acc, mx, my, bg_iters);
        mx = (mx * 33u) ^ hres;
        my = my + acc + 1u;
        chk ^= mx ^ my;
        bg_iters++;
    }
    for (uint32_t i = 0; i < 9u; i++) base_hfree((uint32_t)ps[i]);
#endif
    process_pending_packets(&win_idx, &win_sum, &chk, &pkt_cnt);
#endif

    disable_timer_interrupts();
    MMIO_BG_CHECKSUM   = chk;
    MMIO_RING_OVERFLOW = g_ring_ovf;
    MMIO_BG_ITERS      = bg_iters;

    /* Verify exact interrupt count & zero ring-buffer overflow (for packet workloads) */
    if (g_irq_cnt == target && (WORKLOAD != 0 && WORKLOAD != 9 ? 1 : (g_ring_ovf == 0u && pkt_cnt == target))) {
        MMIO_TB_CTRL = 2u; /* PASS */
    } else {
        MMIO_TB_CTRL = 0xDEADu; /* FAIL */
    }
    return 0;
}
