"""Task 1 Offline Build & Dual-RTL Verification: CY63300 Clock Frequency Benchmark (clkfreq_revC, 512 B, Page 0 ONLY).

Design:
- Single 512 B RevC 3-base-address PIC image (Page 0 only, 0x1F0..0x1FC park guard, zero subword, zero tp, zero mcycle, zero 0xFFFFFFFF).
- Uses silicon-verified boot_marker.S GPIO sequence (0x4002180C |= 1, GPIOC0 base 0x40000200 -> H2-3 -> STM32 PB8).
- Single cold boot produces 3 time scales x 5 intervals = 15 independent measurements back-to-back:
    Scale A (5x): N1 = 625,000 iters (~2.50M cycles, ~2.31 s @ 1.08 MHz)
    Scale B (5x): N2 = 1,875,000 iters (~7.50M cycles, ~6.93 s @ 1.08 MHz)
    Scale C (5x): N3 = 3,750,000 iters (~15.00M cycles, ~13.86 s @ 1.08 MHz)
  Total active measurement span: 125M cycles (~115.5 s) + 1M settle (~0.9 s) = ~116.4 s (~1m56s).
- At EVERY toggle edge (16 edges: idx=0..15), firmware writes the exact hardware CSR cycle (0xC00) to SRAM 0x2000F100 + idx*4,
  and writes exact delta_cyc[i] = ts[i+1] - ts[i] to 0x2000F140 + i*4, plus full RevC mailbox at 0x2000F000 (magic=0x434C4B32 "CLK2").
"""

import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common_rv32im_tools as T

OUT_DIR = T.WORK / "clkfreq"
OUT_DIR.mkdir(parents=True, exist_ok=True)

CLKFREQ_ASM = r""".section .text, "ax"
.option norvc
.option norelax
.globl _start, park_entry, park

# Silicon-verified load-to-use gap subroutine matching boot_marker.S (saves ~180 B -> fits 512 B Page 0!)
.macro upd_call offset, keep, set=0
    addi a0, s2, \offset
    li a1, \keep
    li a2, \set
    jal ra, upd_word
.endm

_start:
    auipc s1, 0
    li s0, 0x2000f000
    sw zero, 0(s0)          # clear complete_magic
    sw zero, 60(s0)         # clear mirror_magic
    sw ra, 52(s0)           # start_ra_snapshot
    lw t0, 36(s0)           # boot_seq++
    addi t0, t0, 1
    sw t0, 36(s0)
    sw s1, 4(s0)            # entry_base
    li t1, 1
    sw t1, 44(s0)           # stage = 1 (boot)
    addi t1, s1, 0x1f4
    sw t1, 48(s0)           # park_addr
    sw zero, 16(s0)         # intervals_done = 0
    li s3, 3
    sw s3, 8(s0)            # num_scales = 3
    li t1, 15
    sw t1, 12(s0)           # total_intervals_target = 15

    # Enable GPIO clock (0x4002180C |= 1) & configure GPIOC0 (0x40000200, H2-3 -> STM32 PB8)
    lui s2, 0x40022
    upd_call -2036, -1, 1
    li s2, 0x40000200
    upd_call 0x04, -2, 0
    upd_call 0x68, -8, 0
    upd_call 0x6c, -4, 0
    upd_call 0x00, -2, 0
    upd_call 0x58, -1, 1
    upd_call 0x5c, -66, 0x40

    # Prepare low/high ODR values in s4 (low) and s8 (high)
    lw s4, 4(s2)
    nop
    nop
    andi s4, s4, -2         # bit0 = 0 (LOW)
    ori s8, s4, 1           # bit0 = 1 (HIGH, next toggle level = Edge 0)

    # Set initial LOW baseline & settle for SETTLE_ITERS
    sw s4, 4(s2)
    li t0, 2
    sw t0, 44(s0)           # stage = 2 (gpio_ready)
    li a0, __SETTLE__
    jal ra, dwell

    # Stage 3: start 15 intervals across 3 scales (toggling s8 bit0 at every boundary)
    sw s3, 44(s0)           # stage = 3 (s3 == 3)
    mv a3, s3               # 3 scales
    addi s3, s0, 0x100      # ts[0..15]
    addi s6, s0, 0x140      # delta[0..14]
    li s7, 0                # interval index 0..14

    # Edge 0 (Start of Interval 0): toggle & capture cycle immediately
    sw s8, 4(s2)
    rdcycle s9              # s9 = first edge cycle (cyc_start)
    sw s9, 0(s3)
    mv s10, s9              # prev_cyc = s9
    xori s8, s8, 1          # flip bit0 between LOW and HIGH

    # Loop over 3 scales via pointer to scale table (3 words: N1, N2, N3)
    li a2, %lo(scales)
    add a2, s1, a2
scale_loop:
    lw a4, 0(a2)            # iter count for this scale
    addi a2, a2, 4
    li a5, 5                # 5 intervals per scale
rep_loop:
    mv a0, a4
    jal ra, dwell
    # Toggle GPIO edge & capture hardware cycle immediately
    sw s8, 4(s2)
    rdcycle t1
    addi s3, s3, 4
    sw t1, 0(s3)            # ts[idx+1]
    sub t2, t1, s10         # delta[idx] = ts[idx+1] - ts[idx]
    sw t2, 0(s6)
    addi s6, s6, 4
    mv s10, t1
    xori s8, s8, 1
    addi s7, s7, 1
    sw s7, 16(s0)           # intervals_done
    addi a5, a5, -1
    bnez a5, rep_loop
    addi a3, a3, -1
    bnez a3, scale_loop

    # Compute total span & checksum of all 15 deltas
    sub t5, s10, s9         # total_cyc_delta = ts[15] - ts[0]
    sw t5, 20(s0)           # result_word = total_cyc_delta
    sw s9, 24(s0)           # cyc_start = ts[0]
    sw s10, 28(s0)          # cyc_end = ts[15]
    sw t5, 32(s0)           # cyc_delta
    lw t1, 36(s0)
    sw t1, 40(s0)           # result_seq = boot_seq
    li t0, 4
    sw t0, 44(s0)           # stage = 4 (done)
    rdcycle t1
    sw t1, 56(s0)           # pre_park_cyc
    li t2, 0x434c4b32       # "CLK2"
    sw t2, 0(s0)            # complete_magic
    sw t2, 60(s0)           # mirror_magic
    j park_entry

upd_word:
    lw t0, 0(a0)
    nop
    nop
    and t0, t0, a1
    or t0, t0, a2
    nop
    sw t0, 0(a0)
    nop
    nop
    ret

dwell:
    addi a0, a0, -1
    bnez a0, dwell
    ret

    .p2align 2
scales:
    .word __N1__
    .word __N2__
    .word __N3__
"""

LINKER_512 = r"""OUTPUT_ARCH(riscv)
ENTRY(_start)
SECTIONS {
    . = 0x0;
    .text : {
        *(.text)
        . = 0x1F0;
        KEEP(*(.park))
    }
    /DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) }
}
"""

PARK_S = r""".section .park, "ax"
.option norvc
.option norelax
.globl park_entry, park
park_entry:
    jal ra, park
park:
    j .
    j .
    j .
"""


def build_variant(name: str, settle: int, n1: int, n2: int, n3: int):
    vdir = OUT_DIR / name
    vdir.mkdir(parents=True, exist_ok=True)
    src = CLKFREQ_ASM.replace("__SETTLE__", str(settle)).replace("__N1__", str(n1)).replace("__N2__", str(n2)).replace("__N3__", str(n3))
    (vdir / f"{name}.S").write_text(src, encoding="utf-8")
    (vdir / "park.S").write_text(PARK_S, encoding="utf-8")
    (vdir / "link.ld").write_text(LINKER_512, encoding="utf-8")

    T.run_cmd([T.PREFIX + "gcc", "-march=rv32im", "-mabi=ilp32", "-nostdlib", "-nostartfiles", "-c", str(vdir / f"{name}.S"), "-o", str(vdir / f"{name}.o")])
    T.run_cmd([T.PREFIX + "gcc", "-march=rv32im", "-mabi=ilp32", "-nostdlib", "-nostartfiles", "-c", str(vdir / "park.S"), "-o", str(vdir / "park.o")])
    T.run_cmd([T.PREFIX + "ld", "-T", str(vdir / "link.ld"), "-Map", str(vdir / f"{name}.map"), str(vdir / f"{name}.o"), str(vdir / "park.o"), "-o", str(vdir / f"{name}.elf")])
    T.run_cmd([T.PREFIX + "objcopy", "-O", "binary", str(vdir / f"{name}.elf"), str(vdir / f"{name}.bin")])
    dis = T.run_cmd([T.PREFIX + "objdump", "-d", "-M", "no-aliases", str(vdir / f"{name}.elf")])
    (vdir / f"{name}.dis").write_text(dis, encoding="utf-8")
    T.write_hex_words((vdir / f"{name}.bin").read_bytes(), vdir / f"{name}.hex", 4096)

    audit = T.static_audit_revc(vdir / f"{name}.bin", vdir / f"{name}.dis", 512)
    return vdir, audit


def main():
    # 1. Build scaled RTL test variant (fast: 100/200/400 iters) + formal physical candidate (250k/625k/1875k/3750k)
    sim_dir, sim_audit = build_variant("clkfreq_sim", settle=50, n1=100, n2=300, n3=600)
    prod_dir, prod_audit = build_variant("clkfreq_revC_prod", settle=0x40000, n1=625000, n2=1875000, n3=3750000)

    print("SIM AUDIT:", json.dumps(sim_audit, indent=2))
    print("PROD AUDIT:", json.dumps(prod_audit, indent=2))
    assert sim_audit["all_ok"], "clkfreq_sim static audit failed!"
    assert prod_audit["all_ok"], "clkfreq_revC_prod static audit failed!"

    # 2. ISS full-scale verification of PROD across 3 bases (0x0, 0x80000, 0x100000)
    iss_results = {}
    for base in (0x0, 0x80000, 0x100000):
        res = T.run_iss(prod_dir / "clkfreq_revC_prod.bin", base, 0x1F4)
        mb = res["mb"]
        ex = res["ex"]
        deltas = [ex[16 + i] for i in range(15)]
        ok = (
            res["err"] == 0
            and mb[0] == 0x434C4B32 and mb[15] == 0x434C4B32
            and mb[1] == base and mb[4] == 15 and mb[9] == mb[10] == 1
            and mb[11] == 4 and mb[12] == base + 0x1F4
            and mb[8] == sum(deltas) and res["gpio_toggles"] == 16
        )
        iss_results[f"0x{base:08X}"] = {
            "ok": ok, "insts": res["insts"], "gpio_toggles": res["gpio_toggles"],
            "cyc_delta_iss": mb[8], "deltas_scale_a": deltas[:5], "deltas_scale_b": deltas[5:10], "deltas_scale_c": deltas[10:15],
        }
        assert ok, f"PROD ISS failed at base {hex(base)}: {res}"
    print("PROD ISS 3-BASE PASS:", json.dumps(iss_results, indent=2))

    # 3. Dual-RTL verification of clkfreq_sim across 3 bases (0x0, 0x80000, 0x100000)
    vvps = T.compile_dual_rtl_vvp()
    rtl_results = {}
    for rtl_name, vvp in vvps.items():
        rtl_results[rtl_name] = {}
        for base in (0x0, 0x80000, 0x100000):
            r = T.run_rtl(vvp, sim_dir / "clkfreq_sim.hex", base, 0x1F4, max_cyc=200000)
            mb, ex = r["mb"], r["ex"]
            deltas = [ex[16 + i] for i in range(15)]
            ok = (
                r["parked"] >= 120 and r["hit_ff"] == 0 and r["post_park_wr"] == 0
                and r["gpio_toggles"] == 16
                and mb[0] == 0x434C4B32 and mb[15] == 0x434C4B32
                and mb[1] == base and mb[4] == 15 and mb[9] == mb[10] == 1
                and mb[11] == 4 and mb[12] == base + 0x1F4
                and mb[8] == sum(deltas)
            )
            rtl_results[rtl_name][f"0x{base:08X}"] = {
                "ok": ok, "total_sim_cyc": r["cyc"], "gpio_toggles": r["gpio_toggles"],
                "cyc_delta": mb[8], "scale_a": deltas[0], "scale_b": deltas[5], "scale_c": deltas[10],
                "all_deltas": deltas,
            }
            assert ok, f"RTL {rtl_name} failed at {hex(base)}: {r}"
    print("DUAL-RTL 6/6 PASS:", json.dumps(rtl_results, indent=2))

    # Derive exact RTL cycles per dwell iteration from steady-state intervals [1], [6], [11]!
    all_d = rtl_results["tinyriscv_std"]["0x00000000"]["all_deltas"]
    d_a, d_b, d_c = all_d[1], all_d[6], all_d[11]
    c_iter = (d_b - d_a) / 200.0
    c_ovh = d_a - 100 * c_iter
    assert abs((c_ovh + 600 * c_iter) - d_c) < 1e-6, f"Non-linear dwell: {d_a}, {d_b}, {d_c}"
    prod_pred_a = int(round(c_ovh + 625000 * c_iter))
    prod_pred_b = int(round(c_ovh + 1875000 * c_iter))
    prod_pred_c = int(round(c_ovh + 3750000 * c_iter))
    prod_pred_total = 5 * (prod_pred_a + prod_pred_b + prod_pred_c)
    summary = {
        "sim_audit": sim_audit,
        "prod_audit": prod_audit,
        "iss_prod_3base": iss_results,
        "dual_rtl_sim_6runs": rtl_results,
        "rtl_cycle_model": {
            "cycles_per_dwell_iter": c_iter,
            "per_interval_overhead_cycles": c_ovh,
            "pred_scale_a_cycles": prod_pred_a,
            "pred_scale_b_cycles": prod_pred_b,
            "pred_scale_c_cycles": prod_pred_c,
            "pred_total_active_cycles": prod_pred_total,
            "est_runtime_sec_at_1p0825MHz": round((prod_pred_total + 250000 * c_iter) / 1082500.0, 2),
        },
    }
    (OUT_DIR / "clkfreq_offline_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("CYCLE MODEL:", json.dumps(summary["rtl_cycle_model"], indent=2))


if __name__ == "__main__":
    main()
