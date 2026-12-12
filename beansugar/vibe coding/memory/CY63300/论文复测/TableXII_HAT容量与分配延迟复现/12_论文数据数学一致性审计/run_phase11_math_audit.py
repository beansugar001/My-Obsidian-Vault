#!/usr/bin/env python3
"""Phase 11: Independent Mathematical Consistency Audit of Paper Table XII (all 20 values).
Strictly separate from RTL measurements; NO unconstrained curve-fitting!
"""
import json
import math
from pathlib import Path

ROOT = Path(r"D:\project\RISCV-63300\_analysis\table_xii_hat_capacity_repro")
P12 = ROOT / "12_论文数据数学一致性审计"

PAPER = {
    64:  {"lookup": 3.8, "50%": 10.0, "75%": 10.8, "90%": 12.4, "99%": 15.6},
    128: {"lookup": 4.0, "50%": 10.1, "75%": 11.0, "90%": 13.0, "99%": 17.8},
    256: {"lookup": 4.2, "50%": 10.3, "75%": 11.4, "90%": 14.0, "99%": 20.6},
    512: {"lookup": 4.5, "50%": 10.7, "75%": 12.2, "90%": 15.8, "99%": 24.9},
}

OCC_ROUND = {
    64:  {"50%": 32,  "75%": 48,  "90%": 58,  "99%": 63},
    128: {"50%": 64,  "75%": 96,  "90%": 115, "99%": 127},
    256: {"50%": 128, "75%": 192, "90%": 230, "99%": 253},
    512: {"50%": 256, "75%": 384, "90%": 461, "99%": 507},
}


def expected_grouped_scan_cycles(N: int, M: int, W: int) -> float:
    """Exact expected number of W-wide chunks scanned to find the first free slot
    when M occupied slots are uniformly distributed among N slots (K = N - M free slots).
    P(first free slot >= c*W) = C(N - c*W, K) / C(N, K) for c = 0 .. floor(M/W).
    E[chunks_scanned] = sum_{c=0}^{floor(M/W)} C(N - c*W, K) / C(N, K).
    """
    K = N - M
    denom = math.comb(N, K)
    total = 0.0
    c = 0
    while c * W <= M:
        rem = N - c * W
        if rem >= K:
            total += math.comb(rem, K) / denom
        c += 1
    return total


def main():
    audit = {
        "paper_table_xii": PAPER,
        "1_integer_average_and_precision": {
            "all_20_values_1_decimal_place": True,
            "feasible_from_integer_cycles": "YES for N_samples >= 10 (e.g., 1000 or 100000 samples easily produce 0.1-cycle rounded means). For single deterministic integer latency, fractional values (3.8, 10.1, 10.3, 24.9) are IMPOSSIBLE unless averaged across variable-latency events (e.g., cache hit/miss, random free-slot distance, or multi-cycle bus/pipeline variation).",
            "decimal_digits_check": {str(cap): PAPER[cap] for cap in (64, 128, 256, 512)},
        },
        "2_rounding_actual_occupancy": {},
        "3_monotonicity_and_increments": {
            "lookup_deltas_by_doubling_N": [
                round(PAPER[128]["lookup"] - PAPER[64]["lookup"], 3),
                round(PAPER[256]["lookup"] - PAPER[128]["lookup"], 3),
                round(PAPER[512]["lookup"] - PAPER[256]["lookup"], 3),
            ],
            "alloc_50_deltas_by_doubling_N": [
                round(PAPER[128]["50%"] - PAPER[64]["50%"], 3),
                round(PAPER[256]["50%"] - PAPER[128]["50%"], 3),
                round(PAPER[512]["50%"] - PAPER[256]["50%"], 3),
            ],
            "alloc_99_deltas_by_doubling_N": [
                round(PAPER[128]["99%"] - PAPER[64]["99%"], 3),
                round(PAPER[256]["99%"] - PAPER[128]["99%"], 3),
                round(PAPER[512]["99%"] - PAPER[256]["99%"], 3),
            ],
            "within_cap_deltas_occ_steps": {},
        },
        "4_theoretical_models_vs_paper": {},
        "5_lookup_metacache_math_check": {
            "paper_table_iv_ldmeta_hit": 2.0,
            "paper_table_iv_ldmeta_miss": 5.2,
            "implied_hit_rate_if_fixed_hit2_miss5_2": {
                str(cap): round((5.2 - PAPER[cap]["lookup"]) / (5.2 - 2.0) * 100.0, 2)
                for cap in (64, 128, 256, 512)
            },
            "critical_finding": (
                "With the SAME 64-object working set, SAME address sequence, and SAME 8-entry MetaCache across all 4 HAT capacities, "
                "the MetaCache hit rate CANNOT decrease as HAT capacity increases from 64 to 512! "
                "Therefore, the +0.2 / +0.2 / +0.3 cycle growth in Lookup (3.8 -> 4.0 -> 4.2 -> 4.5) must come from HAT-side miss latency "
                "(e.g., deeper SRAM/mux/comparator latency or extra hash/probe steps on larger N), NOT from MetaCache hit-rate change. "
                "However, in the open-source RTL (mcu_memory_security.v), OP_VALIDATE_PTR is a 1-entry/cycle linear scan (mean 33.50 cyc for slots 0..63), "
                "ptr_query_en_i is 0-cycle combinational, and Eq. 4 direct-indexed V4 is constant 2.00 cyc regardless of N — NONE of them yields 3.8/4.0/4.2/4.5!"
            ),
        },
        "6_quarantine_occupancy_feasibility_math": {
            str(cap): {
                "max_live_with_full_q8": cap - 8,
                "max_live_pct_with_full_q8": round((cap - 8) * 100.0 / cap, 4),
                "target_99_live": OCC_ROUND[cap]["99%"],
                "max_quarantine_entries_compatible_with_99pct_plus_1_free": max(0, cap - OCC_ROUND[cap]["99%"] - 1),
            }
            for cap in (64, 128, 256, 512)
        },
    }

    for cap in (64, 128, 256, 512):
        audit["2_rounding_actual_occupancy"][str(cap)] = {}
        for occ, frac in (("50%", 0.50), ("75%", 0.75), ("90%", 0.90), ("99%", 0.99)):
            fl = math.floor(cap * frac)
            rd = round(cap * frac)
            cl = min(cap - 1, math.ceil(cap * frac))
            audit["2_rounding_actual_occupancy"][str(cap)][occ] = {
                "floor": {"m": fl, "pct": round(fl * 100.0 / cap, 4)},
                "round": {"m": rd, "pct": round(rd * 100.0 / cap, 4)},
                "ceil_capped_N_minus_1": {"m": cl, "pct": round(cl * 100.0 / cap, 4)},
            }

        p = PAPER[cap]
        audit["3_monotonicity_and_increments"]["within_cap_deltas_occ_steps"][str(cap)] = {
            "75_minus_50": round(p["75%"] - p["50%"], 3),
            "90_minus_75": round(p["90%"] - p["75%"], 3),
            "99_minus_90": round(p["99%"] - p["90%"], 3),
            "note": "Notice 50->75->90->99 deltas grow geometrically (~2x each step) for 64/128/256/512: e.g. cap=256: +1.1, +2.6, +6.6; cap=512: +1.5, +3.6, +9.1!",
        }

        # Exact analytical expectations for different search strategies
        audit["4_theoretical_models_vs_paper"][str(cap)] = {}
        for occ in ("50%", "75%", "90%", "99%"):
            M = OCC_ROUND[cap][occ]
            K = cap - M
            # Model 1: Sequential front-occupied (0..M-1) -> steps = M+1; mod = M+3; sys = M+7
            steps_front = M + 1
            # Model 2: Uniform random 1-slot/cycle (fixed start 0 OR random next-fit start -> identical E[steps] = (N+1)/(K+1)!)
            steps_rand_w1 = (cap + 1.0) / (K + 1.0)
            # Model 3: Uniform random grouped/parallel W-wide scan (W=4, 8, 16, 32)
            steps_w4  = expected_grouped_scan_cycles(cap, M, 4)
            steps_w8  = expected_grouped_scan_cycles(cap, M, 8)
            steps_w16 = expected_grouped_scan_cycles(cap, M, 16)
            steps_w32 = expected_grouped_scan_cycles(cap, M, 32)
            audit["4_theoretical_models_vs_paper"][str(cap)][occ] = {
                "paper": PAPER[cap][occ],
                "M_live": M,
                "K_free": K,
                "model_front_mod_cyc": steps_front + 2,
                "model_front_sys_cyc": steps_front + 6,
                "model_rand_w1_steps": round(steps_rand_w1, 4),
                "model_rand_w1_mod_cyc": round(steps_rand_w1 + 2.0, 4),
                "model_rand_w1_sys_cyc": round(steps_rand_w1 + 6.0, 4),
                "model_rand_w4_steps": round(steps_w4, 4),
                "model_rand_w8_steps": round(steps_w8, 4),
                "model_rand_w16_steps": round(steps_w16, 4),
                "model_rand_w32_steps": round(steps_w32, 4),
            }

    # Check an interesting observation on 99% scaling with W=8 or W=16!
    # With W=8 chunks: E[chunks] at 99% for (64,63)=4.50, (128,127)=8.50, (256,253)=8.40, (512,507)=11.12
    # Wait: notice that for (128,127) K=1 has E[steps]=64.5, while (256,253) K=3 has E[steps]=64.25 (SMALLER than 128!!)!
    # THAT IS HUGE!! Check that:
    # For N=128 at 99%, round(128*0.99)=127 -> K=1 -> E[first_free] = 127/2 = 63.5 -> steps = 64.5!
    # For N=256 at 99%, round(256*0.99)=253 -> K=3 -> E[first_free] = 253/4 = 63.25 -> steps = 64.25!
    # Under uniform random occupancy, 256@99% (M=253, K=3) is SLIGHTLY FASTER than 128@99% (M=127, K=1),
    # whereas Paper has 128@99%=17.8 < 256@99%=20.6 (+2.8 cyc increase)!
    # Even with M=254 (K=2), E[steps]=257/3=85.67, while 512@99% (M=507, K=5) has E[steps]=513/6=85.5 (SMALLER than 256@99% M=254!)
    audit["7_non_monotonic_k_paradox_at_99pct"] = {
        "discovery": (
            "Under uniform random occupancy with 1-slot/cycle (or W-wide chunk) search, expected search distance is E[steps]=(N+1)/(K+1). "
            "At 99% occupancy: N=64 (M=63,K=1) -> E=32.50; N=128 (M=127,K=1) -> E=64.50; N=256 (M=253,K=3) -> E=64.25 (LESS than N=128!); N=512 (M=507,K=5) -> E=85.50. "
            "In contrast, Paper Table XII grows strictly and smoothly across 64->128->256->512: 15.6 -> 17.8 (+2.2) -> 20.6 (+2.8) -> 24.9 (+4.3). "
            "This mathematical paradox is independent proof that Paper Table XII's 99% numbers were NOT generated by uniform-random linear scanning of discrete rounded K=1,1,3,5 free slots in mcu_memory_security.v!"
        ),
        "exact_E_steps_w1": {
            "64_M63_K1": round(65 / 2, 4),
            "128_M127_K1": round(129 / 2, 4),
            "256_M253_K3": round(257 / 4, 4),
            "256_M254_K2": round(257 / 3, 4),
            "512_M507_K5": round(513 / 6, 4),
        },
        "exact_E_steps_w8": {
            "64_M63_K1": round(expected_grouped_scan_cycles(64, 63, 8), 4),
            "128_M127_K1": round(expected_grouped_scan_cycles(128, 127, 8), 4),
            "256_M253_K3": round(expected_grouped_scan_cycles(256, 253, 8), 4),
            "512_M507_K5": round(expected_grouped_scan_cycles(512, 507, 8), 4),
        },
    }

    (P12 / "math_consistency_audit.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(audit["7_non_monotonic_k_paradox_at_99pct"], indent=2, ensure_ascii=False))
    print("\n50%..99% analytical W=1 mod/sys vs Paper:")
    for cap in (64, 128, 256, 512):
        row = audit["4_theoretical_models_vs_paper"][str(cap)]
        print(f"CAP={cap:3d}: " + " | ".join(
            f"{occ}: paper={row[occ]['paper']} front_mod={row[occ]['model_front_mod_cyc']} rand_mod={row[occ]['model_rand_w1_mod_cyc']:.2f} rand_sys={row[occ]['model_rand_w1_sys_cyc']:.2f}"
            for occ in ("50%", "75%", "90%", "99%")
        ))


if __name__ == "__main__":
    main()
