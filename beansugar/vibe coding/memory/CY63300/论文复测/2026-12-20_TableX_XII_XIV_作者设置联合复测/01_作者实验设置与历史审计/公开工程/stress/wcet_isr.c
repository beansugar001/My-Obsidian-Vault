#include <stdint.h>
#include "../common/sehtag_instr.h"
#include "../common/perf_counter.h"
#include "../common/test_log.h"

#ifndef N_IRQ
#define N_IRQ 100000u
#endif
#ifndef WCET_SCENARIO
#define WCET_SCENARIO 0
#endif
#ifndef MC_ENTRIES
#define MC_ENTRIES 8u
#endif
#ifndef HAT_ENTRIES
#define HAT_ENTRIES 256u
#endif
#ifndef Q_DEPTH
#define Q_DEPTH 8u
#endif

static volatile uint64_t latency[N_IRQ], exec_cycles[N_IRQ], response[N_IRQ];
static volatile uint32_t nirq, deadline_miss;
static uintptr_t hot, miss_obj[MC_ENTRIES+1u], hat_obj[HAT_ENTRIES], q_obj[Q_DEPTH+1u];
static volatile uint32_t sink;

static void prepare_background(void) {
    hot=sehtag_halloc_const(32,0xF); *(volatile uint32_t *)hot=1;
    for(uint32_t i=0;i<MC_ENTRIES+1u;++i){miss_obj[i]=sehtag_halloc_const(32,0x3);*(volatile uint32_t*)miss_obj[i]=i;}
    if(WCET_SCENARIO==2) for(uint32_t i=0;i<HAT_ENTRIES-2u;++i) hat_obj[i]=sehtag_halloc_const(16,0xF);
    if(WCET_SCENARIO==3) { for(uint32_t i=0;i<Q_DEPTH+1u;++i) q_obj[i]=sehtag_halloc_const(16,0xF); for(uint32_t i=0;i<Q_DEPTH+1u;++i) sehtag_hfree(q_obj[i]); }
}
static inline void scenario_body(uint32_t i) {
    switch(WCET_SCENARIO){
        case 0: sink += *(volatile uint32_t*)hot; break;
        case 1: sink += *(volatile uint32_t*)miss_obj[i%(MC_ENTRIES+1u)]; break;
        case 2: { uintptr_t p=sehtag_halloc_const(16,0xF); if(p) sehtag_hfree(p); break; }
        case 3: { uintptr_t p=sehtag_halloc_const(16,0xF); if(p) sehtag_hfree(p); break; }
        case 4: { uintptr_t p=sehtag_halloc_const(32,0xF); if(p){sink^=(uint32_t)p;sehtag_hfree(p);} break; }
    }
}
void timer_isr(void) {
    uint64_t enter=read_mcycle(); uint32_t i=nirq; uint64_t asserted=platform_irq_assert_cycle();
    if(i<N_IRQ) latency[i]=enter-asserted;
    scenario_body(i); platform_timer_ack();
    uint64_t exit=read_mcycle();
    if(i<N_IRQ){exec_cycles[i]=exit-enter;response[i]=exit-asserted;}
    nirq=i+1u;
}
int main(void) {
    platform_init(); log_csv_header(); prepare_background();
    if(!platform_irq_assert_latch_valid()) log_str("# error=hardware_irq_assert_latch_required_for_valid_wcet\n");
    platform_timer_set_period(1000u); platform_irq_enable();
    perf_snapshot_t s=perf_snapshot();
    while(nirq<N_IRQ) platform_idle();
    perf_snapshot_t d=perf_delta(perf_snapshot(),s);
    log_kv("deadline_miss",deadline_miss); log_kv("irq_latch_valid",platform_irq_assert_latch_valid());
    log_csv_row("wcet_isr",WCET_SCENARIO,0,N_IRQ,d,platform_irq_assert_latch_valid() && deadline_miss==0u);
    platform_store_result((const void*)latency,sizeof(latency));
    platform_store_result((const void*)exec_cycles,sizeof(exec_cycles));
    platform_store_result((const void*)response,sizeof(response));
    platform_finish(platform_irq_assert_latch_valid() && deadline_miss==0u);
}
