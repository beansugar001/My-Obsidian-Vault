#ifndef SEHTAG_PLATFORM_H
#define SEHTAG_PLATFORM_H

#include <stdint.h>
#include <stddef.h>


void platform_putc(char c);
void platform_init(void);
void platform_idle(void);
void platform_finish(uint32_t pass);

uint64_t platform_irq_assert_cycle(void);
uint32_t platform_irq_assert_latch_valid(void);
void platform_timer_ack(void);
void platform_timer_set_period(uint32_t cycles);
void platform_irq_enable(void);

int32_t platform_sensor_read(void);
uint32_t platform_untrusted_input(void);
void platform_store_result(const void *data, size_t size);


void platform_metacache_invalidate_all(void);

#endif
