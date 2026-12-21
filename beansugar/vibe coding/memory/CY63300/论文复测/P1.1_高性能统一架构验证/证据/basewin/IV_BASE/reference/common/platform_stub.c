#include "platform.h"
#include "perf_counter.h"

#if defined(SEHTAG_HOST_STDIO) && SEHTAG_HOST_STDIO
#include <stdio.h>
#endif

__attribute__((weak)) void platform_putc(char c) {
#if defined(SEHTAG_HOST_STDIO) && SEHTAG_HOST_STDIO
    putchar((unsigned char)c);
#else
    (void)c;
#endif
}
__attribute__((weak)) void platform_init(void) { }
__attribute__((weak)) void platform_idle(void) { __asm__ volatile ("" ::: "memory"); }
__attribute__((weak)) void platform_finish(uint32_t pass) { (void)pass; for (;;) { platform_idle(); } }
__attribute__((weak)) uint64_t platform_irq_assert_cycle(void) { return read_mcycle(); }
__attribute__((weak)) uint32_t platform_irq_assert_latch_valid(void) { return 0u; }
__attribute__((weak)) void platform_timer_ack(void) { }
__attribute__((weak)) void platform_timer_set_period(uint32_t cycles) { (void)cycles; }
__attribute__((weak)) void platform_irq_enable(void) { }
__attribute__((weak)) int32_t platform_sensor_read(void) { static int32_t x; return x++; }
__attribute__((weak)) uint32_t platform_untrusted_input(void) { return (uint32_t)platform_sensor_read(); }
__attribute__((weak)) void platform_store_result(const void *data, size_t size) { (void)data; (void)size; }
__attribute__((weak)) void platform_metacache_invalidate_all(void) { }

#if !SEHTAG_NATIVE && !SEHTAG_HOST_EMULATION
__attribute__((weak)) uintptr_t platform_sehtag_halloc(uint32_t size, uint32_t imm_tag) { (void)size; (void)imm_tag; return 0; }
__attribute__((weak)) void platform_sehtag_hfree(uintptr_t ptr) { (void)ptr; }
__attribute__((weak)) uint32_t platform_sehtag_ldmeta(uintptr_t ptr) { (void)ptr; return 0; }
__attribute__((weak)) void platform_sehtag_setsl(uintptr_t ptr, uint32_t sl) { (void)ptr; (void)sl; }
__attribute__((weak)) void platform_sehtag_setrust(uintptr_t ptr, uint32_t trust) { (void)ptr; (void)trust; }
#endif
