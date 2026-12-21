#ifndef SEHTAG_TRAP_RECORD_H
#define SEHTAG_TRAP_RECORD_H

#include <stdint.h>


enum {
    SEHTAG_FAULT_ANY = 0,
    SEHTAG_FAULT_BOUNDS = 1,
    SEHTAG_FAULT_UAF = 2,
    SEHTAG_FAULT_DOUBLE_FREE = 3,
    SEHTAG_FAULT_PROVENANCE = 4,
    SEHTAG_FAULT_ILLEGAL_OP = 5,
    SEHTAG_FAULT_FLOW = 6,
    SEHTAG_FAULT_HAT_FULL = 7,
    SEHTAG_FAULT_GEN_MISMATCH = 8
};

typedef struct {
    volatile uint32_t count;
    volatile uint32_t expected_code;
    volatile uint32_t last_code;
    volatile uint32_t last_mcause;
    volatile uintptr_t last_mepc;
    volatile uint64_t fault_cycle;
    volatile uint64_t handler_entry_cycle;
} sehtag_trap_record_t;

extern sehtag_trap_record_t g_sehtag_trap;

void sehtag_expect_fault(uint32_t code);
uint32_t sehtag_fault_count(void);
uint32_t sehtag_fault_observed_since(uint32_t before, uint32_t code);


void sehtag_record_fault(uint32_t security_code, uint32_t mcause,
                         uintptr_t mepc, uint64_t fault_cycle,
                         uint64_t handler_entry_cycle);

#endif
