#include "trap_record.h"

sehtag_trap_record_t g_sehtag_trap;

void sehtag_expect_fault(uint32_t code) {
    g_sehtag_trap.expected_code = code;
}
uint32_t sehtag_fault_count(void) { return g_sehtag_trap.count; }
uint32_t sehtag_fault_observed_since(uint32_t before, uint32_t code) {
    if (g_sehtag_trap.count == before) return 0u;
    return (code == SEHTAG_FAULT_ANY) || (g_sehtag_trap.last_code == code);
}
void sehtag_record_fault(uint32_t security_code, uint32_t mcause,
                         uintptr_t mepc, uint64_t fault_cycle,
                         uint64_t handler_entry_cycle) {
    g_sehtag_trap.last_code = security_code;
    g_sehtag_trap.last_mcause = mcause;
    g_sehtag_trap.last_mepc = mepc;
    g_sehtag_trap.fault_cycle = fault_cycle;
    g_sehtag_trap.handler_entry_cycle = handler_entry_cycle;
    g_sehtag_trap.count++;
}
