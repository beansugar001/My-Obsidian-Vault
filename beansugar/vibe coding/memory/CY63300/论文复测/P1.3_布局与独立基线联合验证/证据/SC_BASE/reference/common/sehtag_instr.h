#ifndef SEHTAG_INSTR_H
#define SEHTAG_INSTR_H

#include <stdint.h>
#include <stddef.h>


#ifndef SEHTAG_NATIVE
#define SEHTAG_NATIVE 0
#endif
#ifndef SEHTAG_HOST_EMULATION
#define SEHTAG_HOST_EMULATION 0
#endif

#if SEHTAG_NATIVE


#define SEHTAG_HALLOC_CASE(TAG_LITERAL)                                      \
    case TAG_LITERAL:                                                        \
        __asm__ volatile ("halloc %0, %1, " #TAG_LITERAL                    \
                          : "=r"(rd) : "r"(size) : "memory");              \
        break

static inline uintptr_t sehtag_halloc_const(uint32_t size, uint32_t imm_tag) {
    uintptr_t rd = 0;
    switch (imm_tag & 0xFu) {
        SEHTAG_HALLOC_CASE(0);  SEHTAG_HALLOC_CASE(1);
        SEHTAG_HALLOC_CASE(2);  SEHTAG_HALLOC_CASE(3);
        SEHTAG_HALLOC_CASE(4);  SEHTAG_HALLOC_CASE(5);
        SEHTAG_HALLOC_CASE(6);  SEHTAG_HALLOC_CASE(7);
        SEHTAG_HALLOC_CASE(8);  SEHTAG_HALLOC_CASE(9);
        SEHTAG_HALLOC_CASE(10); SEHTAG_HALLOC_CASE(11);
        SEHTAG_HALLOC_CASE(12); SEHTAG_HALLOC_CASE(13);
        SEHTAG_HALLOC_CASE(14); SEHTAG_HALLOC_CASE(15);
        default: __builtin_unreachable();
    }
    return rd;
}
#undef SEHTAG_HALLOC_CASE

static inline void sehtag_hfree(uintptr_t ptr) {
    __asm__ volatile ("hfree %0" :: "r"(ptr) : "memory");
}

static inline uint32_t sehtag_ldmeta(uintptr_t ptr) {
    uint32_t rd;
    __asm__ volatile ("LDMeta %0, %1" : "=r"(rd) : "r"(ptr) : "memory");
    return rd;
}

static inline void sehtag_setsl(uintptr_t ptr, uint32_t sl) {
    switch (sl & 0x3u) {
        case 0: __asm__ volatile ("setsl %0, 0" :: "r"(ptr) : "memory"); break;
        case 1: __asm__ volatile ("setsl %0, 1" :: "r"(ptr) : "memory"); break;
        case 2: __asm__ volatile ("setsl %0, 2" :: "r"(ptr) : "memory"); break;
        default: __asm__ volatile ("setsl %0, 3" :: "r"(ptr) : "memory"); break;
    }
}

static inline void sehtag_setrust(uintptr_t ptr, uint32_t trust) {
    if (trust & 1u) {
        __asm__ volatile ("setrust %0, 1" :: "r"(ptr) : "memory");
    } else {
        __asm__ volatile ("setrust %0, 0" :: "r"(ptr) : "memory");
    }
}

#elif SEHTAG_HOST_EMULATION

#include <stdlib.h>
static inline uintptr_t sehtag_halloc_const(uint32_t size, uint32_t imm_tag) {
    (void)imm_tag;
    return (uintptr_t)malloc(size);
}
static inline void sehtag_hfree(uintptr_t ptr) { free((void *)ptr); }
static inline uint32_t sehtag_ldmeta(uintptr_t ptr) { return ptr ? 0xA5u : 0u; }
static inline void sehtag_setsl(uintptr_t ptr, uint32_t sl) { (void)ptr; (void)sl; }
static inline void sehtag_setrust(uintptr_t ptr, uint32_t trust) { (void)ptr; (void)trust; }

#else


uintptr_t platform_sehtag_halloc(uint32_t size, uint32_t imm_tag);
void platform_sehtag_hfree(uintptr_t ptr);
uint32_t platform_sehtag_ldmeta(uintptr_t ptr);
void platform_sehtag_setsl(uintptr_t ptr, uint32_t sl);
void platform_sehtag_setrust(uintptr_t ptr, uint32_t trust);

static inline uintptr_t sehtag_halloc_const(uint32_t size, uint32_t imm_tag) {
    return platform_sehtag_halloc(size, imm_tag);
}
static inline void sehtag_hfree(uintptr_t ptr) { platform_sehtag_hfree(ptr); }
static inline uint32_t sehtag_ldmeta(uintptr_t ptr) { return platform_sehtag_ldmeta(ptr); }
static inline void sehtag_setsl(uintptr_t ptr, uint32_t sl) { platform_sehtag_setsl(ptr, sl); }
static inline void sehtag_setrust(uintptr_t ptr, uint32_t trust) { platform_sehtag_setrust(ptr, trust); }

#endif

#endif
