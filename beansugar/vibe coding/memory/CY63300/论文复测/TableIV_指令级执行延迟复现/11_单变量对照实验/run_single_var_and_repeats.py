#!/usr/bin/env python3
"""Phase 6: Complete 15 Single-Variable Controlled Experiments + 20-Repeat Variance Study
+ Table X Full-CPU Regression Check on the Table IV Core.
Zero fabricated data; every single run invokes real riscv-none-embed-gcc 8.3.0 + iverilog/vvp!
"""
import csv
import json
import math
import os
import random
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(r"D:\project\RISCV-63300\_analysis\table_iv_instruction_latency")
P5 = ROOT / "05_SEHTAG实验"
P10 = ROOT / "10_空循环及安全停顿统计"
P11 = ROOT / "11_单变量对照实验"
BUILD = ROOT / "build"

sys.path.insert(0, str(P5))
import run_table_iv_benchmarks as bench  # noqa: E402


def gen_exp_size_variant(obj_size=16, k_ops=8):
    return bench.ASM_PREAMBLE + f"""
    li   a0, {obj_size}
    li   a1, 1
    li   t0, {k_ops}
    li   x31, 1
10: addi t0, t0, -1
    bnez t0, 10b
    li   x31, 2
    li   t0, {k_ops}
    li   x31, 3
20: HALLOC s0, a0, a1
    addi t0, t0, -1
    bnez t0, 20b
    li   x31, 4
    snez x29, s0
    li   x28, {k_ops}
    mv   x27, s0
""" + bench.ASM_EPILOGUE


def gen_cold_vs_warm_ldmeta(n_ops=100, warmup=0):
    wblock = ""
    if warmup > 0:
        wblock = f"""
    li   t0, {warmup}
11: LDMETA t2, s0
    addi t0, t0, -1
    bnez t0, 11b
"""
    return bench.ASM_PREAMBLE + f"""
    li   a0, 16
    li   a1, 1
    HALLOC s0, a0, a1
{wblock}
    li   t0, {n_ops}
    li   x31, 1
10: addi t0, t0, -1
    bnez t0, 10b
    li   x31, 2
    li   t0, {n_ops}
    li   x31, 3
20: LDMETA t2, s0
    addi t0, t0, -1
    bnez t0, 20b
    li   x31, 4
    li   x29, 0
    bne  t2, s0, 28f
    li   x29, 1
28: li   x28, {n_ops}
    mv   x27, t2
""" + bench.ASM_EPILOGUE


def gen_table_x_regression_asm():
    """Verify full Table X Round 2 properties on the Table IV core:
    1) Alloc A0..A8 (9 distinct 16B objects);
    2) Free A0..A7 (8-entry quarantine full);
    3) Attempt UAF write & read on A0 -> must fault & NOT corrupt RAM / dest reg;
    4) Free A8 -> FIFO evicts A0;
    5) Reuse halloc -> returns A0 (0x20000000) with bumped gen=2;
    6) Old pointer s0 (gen=1) access -> GEN_MISMATCH fault; new pointer s9 (gen=2) write+read succeeds!
    7) Double free on quarantined A1 -> fault, recovery intact!
    """
    return bench.ASM_PREAMBLE + r"""
    li   a0, 16
    li   a1, 1
    HALLOC s0, a0, a1
    HALLOC s1, a0, a1
    HALLOC s2, a0, a1
    HALLOC s3, a0, a1
    HALLOC s4, a0, a1
    HALLOC s5, a0, a1
    HALLOC s6, a0, a1
    HALLOC s7, a0, a1
    HALLOC s8, a0, a1
    li   a2, 0x12345678
    sw   a2, 0(s0)
    /* Free A0..A7 -> quarantine holds 8 objects */
    HFREE s0
    HFREE s1
    HFREE s2
    HFREE s3
    HFREE s4
    HFREE s5
    HFREE s6
    HFREE s7

    li   x31, 1
    li   x31, 2
    li   x31, 3

    /* UAF write & read on quarantined A0 (2 faults) */
    li   a3, 0xBAD0BEEF
    sw   a3, 0(s0)
    li   a4, 0x55AA55AA
    lw   a4, 0(s0)

    /* Free A8 -> evicts A0 from FIFO quarantine */
    HFREE s8

    /* First reuse halloc -> must reuse A0 (0x20000000) with gen=2 */
    HALLOC s9, a0, a1

    /* Write sentinel 0xCAFEBABE via NEW handle s9 (gen=2), then attempt stale s0 (gen=1) write (1 fault) */
    li   a6, 0xCAFEBABE
    sw   a6, 0(s9)
    sw   a3, 0(s0)

    /* Double-free quarantined s1 (1 fault) */
    HFREE s1

    li   x31, 4

    /* Self-check ALL invariants:
       1) a4 == 0x55AA55AA (UAF load suppressed)
       2) s9 == s0 (FIFO eviction reused A0)
       3) lw(s9) == 0xCAFEBABE (new handle works AND stale GEN_MISMATCH write did NOT overwrite s9!) */
    li   x29, 0
    li   a7, 0x55AA55AA
    bne  a4, a7, 28f
    bne  s9, s0, 28f
    lw   a7, 0(s9)
    bne  a7, a6, 28f
    li   x29, 1
28: li   x28, 4
    mv   x27, a7
""" + bench.ASM_EPILOGUE


def run_case(bench_id, asm_src, vvp_cfg, cfg_label, max_cyc=1500000):
    rom = bench.assemble_to_rom(f"sv_{bench_id}_{cfg_label}", asm_src, P11)
    r = bench.run_cpu(vvp_cfg, bench_id, cfg_label, rom, P11 / f"sv_{bench_id}_{cfg_label}.log", max_cyc=max_cyc)
    return r


def main():
    P11.mkdir(parents=True, exist_ok=True)
    sv_rows = []
    rep_rows = []

    print("=== RUNNING SINGLE-VARIABLE EXPERIMENTS (SV8/SV10/SV12) + 20-REPEAT STUDIES + TABLE X REGRESSION ===", flush=True)

    # 1) Table X Regression Check on the Table IV Core
    r_tx = run_case("table_x_regression", gen_table_x_regression_asm(), "sehtag_wrap", "SEHTAG_WRAP")
    print(f"[TX-REG] pass={r_tx.get('pass')} faults={r_tx.get('faults')} aux={r_tx.get('aux')} xz={r_tx.get('xz')}", flush=True)
    sv_rows.append({"sv_id": "TX_REG", "desc": "Table X Full Regression (UAF+FIFO+GEN_MISMATCH+DF)", **r_tx})

    # 1b) Clean BASE near-full 99% (253/256) steady-state pop without post-check j inside measurement window
    asm_base_nf_clean = bench.ASM_PREAMBLE + bench.gen_base_freelist_init_asm(256, 64) + """
    li   t0, 253
12: lw   t1, 0(s5)
    lw   t2, 0(t1)
    sw   t2, 0(s5)
    addi t0, t0, -1
    bnez t0, 12b
    li   x31, 1
    li   x31, 2
    li   x31, 3
    lw   t1, 0(s5)
    beqz t1, 29f
    lw   t2, 0(t1)
    sw   t2, 0(s5)
    li   x31, 4
    li   x29, 1
    j    28f
29: li   x31, 4
    li   x29, 0
28: li   x28, 1
    mv   x27, t1
""" + bench.ASM_EPILOGUE
    r_bnf = run_case("sv_base_nearfull_clean", asm_base_nf_clean, "base", "BASE")
    print(f"[BNF ] BASE near-full clean 99% | pass={r_bnf.get('pass')} T5={r_bnf.get('t5_cyc_per_op')}", flush=True)
    sv_rows.append({"sv_id": "BASE_NF_CLEAN", "desc": "BASE near-full 99% (253/256) clean window", **r_bnf})

    # 2) SV8: Object size sensitivity (16 B vs 32 B vs 64 B)
    for sz in (16, 32, 64):
        r = run_case(f"sv08_objsize_{sz}B", gen_exp_size_variant(sz, 8), "sehtag_wrap", "SEHTAG_WRAP")
        print(f"[SV8 ] obj_size={sz:2d}B | pass={r.get('pass')} T5={r.get('t5_cyc_per_op')} SecStall={r.get('t6_sec_per_op')}", flush=True)
        sv_rows.append({"sv_id": f"SV08_{sz}B", "desc": f"Object size {sz}B (K=8 halloc)", **r})

    # 3) SV10 & SV12: Cold vs Warm MetaCache (0 warmup vs 100 warmup vs 1000 warmup, N=10 & N=100)
    for n_ops, wu in [(1, 0), (1, 10), (10, 0), (10, 100), (100, 0), (100, 1000)]:
        r = run_case(f"sv10_ldmeta_n{n_ops}_wu{wu}", gen_cold_vs_warm_ldmeta(n_ops, wu), "sehtag_wrap", "SEHTAG_WRAP")
        print(f"[SV10] N={n_ops:3d} wu={wu:4d} | pass={r.get('pass')} T5={r.get('t5_cyc_per_op')} SecStall={r.get('t6_sec_per_op')} H/M={r.get('mc_hits')}/{r.get('mc_misses')}", flush=True)
        sv_rows.append({"sv_id": f"SV10_n{n_ops}_wu{wu}", "desc": f"Cold/Warm LDMeta N={n_ops} warmup={wu}", **r})

    # 4) SV15: Checked LW/SW raw (no empty-loop subtraction) vs subtracted + Security vs Non-Security stalls
    # Already available in table_iv_all_runs.csv; also run N=100, 1000, 10000 for exp08_lw to complete scaling ladder!
    for n_ops in (100, 1000, 10000):
        r = run_case(f"sv13_chk_lw_hit_n{n_ops}", bench.gen_exp8_checked_ls_hit(False, False, n_ops, 100), "sehtag_wrap", "SEHTAG_WRAP")
        print(f"[SV13] chk_lw_hit N={n_ops:5d} | pass={r.get('pass')} T5={r.get('t5_cyc_per_op')} SecStall={r.get('t6_sec_per_op')} NSec={r.get('nsec_stalls')}", flush=True)
        sv_rows.append({"sv_id": f"SV13_lw_n{n_ops}", "desc": f"Checked LW hit scaling N={n_ops}", **r})

    # 5) 20 Independent Repeats (Paper Section VI-B: 20 independent runs!)
    #    5a) Deterministic full-CPU 20-repeat verification on LDMeta/hit (N=1000), Checked LW/hit (N=1000),
    #        LDMeta/miss (N=999), Bounds_sw/trap (N=100), UAF_sw/trap (N=100)
    det_specs = [
        ("rep20_ldmeta_hit_n1000", bench.gen_exp6_ldmeta_hit(1000, 1000), "sehtag_wrap", "SEHTAG_WRAP"),
        ("rep20_ldmeta_miss_n999", bench.gen_exp7_ldmeta_miss(111, 112), "sehtag_wrap", "SEHTAG_WRAP"),
        ("rep20_chk_lw_hit_n1000", bench.gen_exp8_checked_ls_hit(False, False, 1000, 1000), "sehtag_wrap", "SEHTAG_WRAP"),
        ("rep20_chk_sw_miss_n999", bench.gen_exp9_checked_ls_miss(True, False, 111, 112), "sehtag_wrap", "SEHTAG_WRAP"),
        ("rep20_bounds_sw_trap_n100", bench.gen_exp10_fault_detect("bounds_sw", 100, True), "sehtag_trap", "SEHTAG_TRAP"),
        ("rep20_uaf_sw_trap_n100", bench.gen_exp10_fault_detect("uaf_sw", 100, True), "sehtag_trap", "SEHTAG_TRAP"),
    ]
    print("\n=== RUNNING 20 INDEPENDENT REPEATS (DETERMINISTIC + 20-SEED RANDOM NEAR-FULL) ===", flush=True)
    for label, asm_src, vvp_cfg, cfg_label in det_specs:
        rom = bench.assemble_to_rom(label, asm_src, P11)
        vals_t5, vals_t6 = [], []
        for rep in range(1, 21):
            r = bench.run_cpu(vvp_cfg, f"{label}_r{rep:02d}", cfg_label, rom, P11 / f"{label}_r{rep:02d}.log", max_cyc=500000)
            vals_t5.append(float(r["t5_cyc_per_op"]))
            vals_t6.append(float(r["t6_sec_per_op"]))
            rep_rows.append({"group": label, "repeat": rep, "seed": 0, "hole_slot": -1, **r})
        print(f"[REP20] {label:28s} | mean_T5={statistics.mean(vals_t5):.4f} std={statistics.stdev(vals_t5):.4f} | mean_Sec={statistics.mean(vals_t6):.4f}", flush=True)

    #    5b) 20 Independent Random Seeds for HAT Near-Full (96.5% = 247/256 live, 8 quarantined, 1 uniform random hole in [0..247])
    rng = random.Random(20261213)
    hole_slots = [rng.randint(0, 247) for _ in range(20)]
    nf_t5, nf_t6 = [], []
    for rep, slot in enumerate(hole_slots, 1):
        asm_src = bench.gen_exp3_sehtag_nearfull(247, random_free_slot=slot)
        rom = bench.assemble_to_rom(f"rep20_nearfull_r{rep:02d}_slot{slot}", asm_src, P11)
        r = bench.run_cpu("sehtag_wrap", f"rep20_nearfull_r{rep:02d}", "SEHTAG_WRAP", rom, P11 / f"rep20_nearfull_r{rep:02d}_slot{slot}.log", max_cyc=500000)
        nf_t5.append(float(r["t5_cyc_per_op"]))
        nf_t6.append(float(r["t6_sec_per_op"]))
        rep_rows.append({"group": "rep20_nearfull_random_hole", "repeat": rep, "seed": 20261213, "hole_slot": slot, **r})
    print(f"[REP20] rep20_nearfull_random_hole   | holes={hole_slots[:5]}.. | mean_T5={statistics.mean(nf_t5):.2f} median={statistics.median(nf_t5):.2f} min={min(nf_t5):.1f} max={max(nf_t5):.1f} std={statistics.stdev(nf_t5):.2f}", flush=True)

    # Save CSVs + JSONs
    def dump_rows(rows, stem):
        keys = []
        for row in rows:
            for k in row.keys():
                if k not in keys:
                    keys.append(k)
        with (P11 / f"{stem}.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=keys)
            w.writeheader()
            w.writerows(rows)
        (P11 / f"{stem}.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")

    dump_rows(sv_rows, "single_variable_extra_runs")
    dump_rows(rep_rows, "repeats_20_runs")
    print(f"\nCompleted {len(sv_rows)} single-var + {len(rep_rows)} repeat-20 runs cleanly.")


if __name__ == "__main__":
    main()
