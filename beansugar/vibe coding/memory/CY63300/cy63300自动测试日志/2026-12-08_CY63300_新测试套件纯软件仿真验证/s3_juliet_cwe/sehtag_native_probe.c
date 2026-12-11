#include "cy63300_runtime.h"
#include "sehtag_insn_real.h"

/* Native RV32IM SEHTAG .word instruction probe:
 * Compiles cleanly under standard riscv-none-embed-gcc 8.3.0 (<=64 KB Flash/SRAM, 0 sb/sh).
 * Emits all 5 real RTL custom opcodes:
 *   WRSPREG(0x5F), WRTAG(0x5B), SETSL(0x55), SETRUST(0x5D), LDPTR(0x4F)
 * and verifies CSR PLBR(0x800), BNBSP(0x801), SAFETY_CTRL(0x803) readback.
 */
static uint32_t g_ptr_desc[2]; /* { ptr_val, ptr_id } */
static uint32_t g_target_obj[4];

int main(void)
{
    uint32_t pass = 1u;
    uint32_t plbr_rd = 0u, bnbsp_rd = 0u, ctrl_rd = 0u, loaded_ptr = 0u;

    g_target_obj[0] = 0x11223344u;
    g_ptr_desc[0] = (uint32_t)(uintptr_t)&g_target_obj[0];
    g_ptr_desc[1] = 0u; /* ptr_id = 0 */

#if defined(__riscv)
    uint64_t c0 = cy_read_cycle64();

    /* 1. WRSPREG PLBR (0x0009005F) & WRSPREG BNBSP (0x0019005F) */
    sehtag_write_plbr(0x2000F400u);
    sehtag_write_bnbsp(0x2000F800u);
    plbr_rd  = sehtag_read_plbr();
    bnbsp_rd = sehtag_read_bnbsp();

    /* 2. SETSL (0x002009D5 = sl=2, rd=s3), SETRUST (0x001009DD = tr=1, rd=s3), WRTAG (0x001009DB = p=1, rd=s3) */
    __asm__ volatile (".word 0x002009D5" ::: "memory"); /* SETSL s3, 2 */
    __asm__ volatile (".word 0x001009DD" ::: "memory"); /* SETRUST s3, 1 */
    __asm__ volatile (".word 0x001009DB" ::: "memory"); /* WRTAG s3, 1 */
    __asm__ volatile (".word 0x000009DB" ::: "memory"); /* WRTAG s3, 0 (clear) */

    /* 3. LDPTR s3, 0(s2) (0x000909CF) */
    loaded_ptr = sehtag_ldptr_s3_from_s2((uint32_t)(uintptr_t)&g_ptr_desc[0]);

    /* 4. SAFETY_CTRL (0x803) toggle test (enable then disable so clean exit) */
    sehtag_write_safety_ctrl(1u);
    ctrl_rd = sehtag_read_safety_ctrl();
    sehtag_write_safety_ctrl(0u);

    uint64_t c1 = cy_read_cycle64();

    if (plbr_rd != 0x2000F400u || bnbsp_rd != 0x2000F800u || (ctrl_rd & 1u) != 1u) {
        pass = 0u;
    }
    if (loaded_ptr != g_ptr_desc[0]) {
        pass = 0u;
    }

    cy_report_result(202u, pass, plbr_rd ^ bnbsp_rd ^ loaded_ptr, c1 - c0, 5u, loaded_ptr);
#else
    /* Host-only compile sanity check: verify encoder macros produce exact expected 32-bit opcodes */
    uint32_t w_wrtag1 = SEHTAG_ENC_WRTAG(19u, 1u);
    uint32_t w_wrtag0 = SEHTAG_ENC_WRTAG(19u, 0u);
    uint32_t w_setsl2 = SEHTAG_ENC_SETSL(19u, 2u);
    uint32_t w_setr1  = SEHTAG_ENC_SETRUST(19u, 1u);
    uint32_t w_plbr   = SEHTAG_ENC_WRSPREG(18u, 0u);
    uint32_t w_bnbsp  = SEHTAG_ENC_WRSPREG(18u, 1u);
    uint32_t w_ldptr  = SEHTAG_ENC_LDPTR(19u, 18u, 0u);
    pass = (w_wrtag1 == 0x001009DBu && w_wrtag0 == 0x000009DBu &&
            w_setsl2 == 0x002009D5u && w_setr1  == 0x001009DDu &&
            w_plbr   == 0x0009005Fu && w_bnbsp  == 0x0019005Fu &&
            w_ldptr  == 0x000909CFu) ? 1u : 0u;
    cy_report_result(202u, pass, w_ldptr, 0ULL, 5u, w_setsl2);
#endif
    return pass ? 0 : 1;
}
