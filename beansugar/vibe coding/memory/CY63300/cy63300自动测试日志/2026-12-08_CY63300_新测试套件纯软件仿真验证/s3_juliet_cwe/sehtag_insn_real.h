#ifndef SEHTAG_INSN_REAL_H
#define SEHTAG_INSN_REAL_H

#include <stdint.h>

/* Real SEHTAG custom RISC-V instruction encoders matching Repo_Fanglongrui/rtl/core/{defines,id,seu}.v
 * Standard riscv-none-embed-gcc 8.3.0 does NOT recognize custom mnemonics (halloc/setsl/setrust),
 * so we emit exact 32-bit machine words via .word with deterministic register bindings!
 *
 * Verified RTL opcodes (defines.v:174-205, id.v:330-438, seu.v:158-231):
 *   SETSL   : opcode = 0x55 (7'b1010101), rd = [11:7], sl[1:0]  = [21:20]
 *   SETRUST : opcode = 0x5D (7'b1011101), rd = [11:7], trust[0] = [20]
 *   WRTAG   : opcode = 0x5B (7'b1011011), rd = [11:7], ptag[0]  = [20]
 *   WRSPREG : opcode = 0x5F (7'b1011111), rs1 = [19:15], sel[0] = [20] (0=PLBR 0x800, 1=BNBSP 0x801)
 *   LDPTR   : opcode = 0x4F (7'b1001111), rd = [11:7], rs1 = [19:15], imm12 = [31:20]
 */

#define SEHTAG_ENC_SETSL(rd, sl) \
    ((((uint32_t)(sl) & 3u) << 20) | (((uint32_t)(rd) & 31u) << 7) | 0x55u)

#define SEHTAG_ENC_SETRUST(rd, tr) \
    ((((uint32_t)(tr) & 1u) << 20) | (((uint32_t)(rd) & 31u) << 7) | 0x5Du)

#define SEHTAG_ENC_WRTAG(rd, pbit) \
    ((((uint32_t)(pbit) & 1u) << 20) | (((uint32_t)(rd) & 31u) << 7) | 0x5Bu)

#define SEHTAG_ENC_WRSPREG(rs1, sel_bnbsp) \
    ((((uint32_t)(sel_bnbsp) & 1u) << 20) | (((uint32_t)(rs1) & 31u) << 15) | 0x5Fu)

#define SEHTAG_ENC_LDPTR(rd, rs1, imm12) \
    ((((uint32_t)(imm12) & 0xFFFu) << 20) | (((uint32_t)(rs1) & 31u) << 15) | (((uint32_t)(rd) & 31u) << 7) | 0x4Fu)

/* Register numbers used by inline helpers: s2=x18, s3=x19, s4=x20 */
#if defined(__riscv)

#define SEHTAG_WORD_STR2(x) #x
#define SEHTAG_WORD_STR(x) SEHTAG_WORD_STR2(x)

/* Emit WRTAG rd=x19 (s3), pbit in {0,1} */
#define sehtag_wrtag_s3(pbit) \
    __asm__ volatile (".word " SEHTAG_WORD_STR(SEHTAG_ENC_WRTAG(19, pbit)) ::: "memory")

/* Emit SETSL rd=x19 (s3), sl in {0,1,2,3} */
#define sehtag_setsl_s3(sl) \
    __asm__ volatile (".word " SEHTAG_WORD_STR(SEHTAG_ENC_SETSL(19, sl)) ::: "memory")

/* Emit SETRUST rd=x19 (s3), tr in {0,1} */
#define sehtag_setrust_s3(tr) \
    __asm__ volatile (".word " SEHTAG_WORD_STR(SEHTAG_ENC_SETRUST(19, tr)) ::: "memory")

/* Emit WRSPREG rs1=x18 (s2), sel=0 (PLBR) or 1 (BNBSP) */
static inline void sehtag_write_plbr(uint32_t val)
{
    register uint32_t _s2 __asm__("s2") = val;
    __asm__ volatile (".word 0x0009005F" :: "r"(_s2) : "memory"); /* WRSPREG PLBR, x18 */
}

static inline void sehtag_write_bnbsp(uint32_t val)
{
    register uint32_t _s2 __asm__("s2") = val;
    __asm__ volatile (".word 0x0019005F" :: "r"(_s2) : "memory"); /* WRSPREG BNBSP, x18 */
}

/* Emit LDPTR rd=x19 (s3), rs1=x18 (s2), imm=0: 0x000909CF? Check: rd=19 (0x13<<7=0x980), rs1=18 (0x12<<15=0x90000), op=0x4F -> 0x000909CF! */
static inline uint32_t sehtag_ldptr_s3_from_s2(uint32_t desc_addr)
{
    register uint32_t _s2 __asm__("s2") = desc_addr;
    register uint32_t _s3 __asm__("s3") = 0u;
    __asm__ volatile (".word 0x000909CF" : "=r"(_s3) : "r"(_s2) : "memory");
    return _s3;
}

static inline uint32_t sehtag_read_plbr(void)
{
    uint32_t v;
    __asm__ volatile ("csrr %0, 0x800" : "=r"(v));
    return v;
}

static inline uint32_t sehtag_read_bnbsp(void)
{
    uint32_t v;
    __asm__ volatile ("csrr %0, 0x801" : "=r"(v));
    return v;
}

static inline void sehtag_write_safety_ctrl(uint32_t v)
{
    __asm__ volatile ("csrw 0x803, %0" :: "r"(v) : "memory");
}

static inline uint32_t sehtag_read_safety_ctrl(void)
{
    uint32_t v;
    __asm__ volatile ("csrr %0, 0x803" : "=r"(v));
    return v;
}

#endif /* __riscv */
#endif /* SEHTAG_INSN_REAL_H */
