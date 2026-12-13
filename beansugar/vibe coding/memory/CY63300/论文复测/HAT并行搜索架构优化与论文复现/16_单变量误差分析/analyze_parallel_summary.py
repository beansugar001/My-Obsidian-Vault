#!/usr/bin/env python3
"""Stage IX/X Analysis: Synthesize all parallel HAT experiment data (Table XII, Table IV,
Table X, Quartus Cyclone V 28nm Synthesis/STA, Physical Time = Cycles/Fmax, Speedups,
and Paper Diffs/Errors) into a single verified master JSON for plotting & reporting.
"""
import csv
import json
import statistics
from pathlib import Path

ROOT = Path(r"D:\project\RISCV-63300\_analysis\hat_parallel_search_repro")
P11 = ROOT / "11_TableIV指令延迟复测"
P12 = ROOT / "12_TableX隔离队列复测"
P13 = ROOT / "13_TableXII容量复测"
P14 = ROOT / "14_TableXI资源与时序"
P15 = ROOT / "15_随机压力与功能回归"
P16 = ROOT / "16_单变量误差分析"


def load_csv(p):
    with p.open("r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main():
    P16.mkdir(parents=True, exist_ok=True)
    txii_alloc = load_csv(P13 / "txii_16groups_parallel_all.csv")
    txii_sweep = load_csv(P13 / "txii_256_width_and_group_sweep.csv")
    txii_lay   = load_csv(P13 / "txii_256_8layouts_99pct.csv")
    txii_lkp   = load_csv(P13 / "txii_lookup_4caps_6trajs.csv")
    t4_runs    = load_csv(P11 / "fullcpu_table_iv_parallel_runs.csv")
    t4_rand    = load_csv(P11 / "fullcpu_nearfull_20random_holes.csv")
    tx_runs    = load_csv(P12 / "fullcpu_table_x_3stage_parallel.csv")
    q_runs     = load_csv(P14 / "quartus_cyclone_v_2tier_synth_sta.csv")
    f_runs     = load_csv(P15 / "stage3_functional_20pt_results.csv")
    s_runs     = load_csv(P15 / "stage4_5seed_stress_results.csv")

    # Map Quartus Fmax for physical execution time calculation (ns = cycles * 1000 / Fmax_MHz)
    q_by_p = {r["proj"]: r for r in q_runs}
    t4_by_k = {(r["arch"], r["bench_id"]): float(r["t5_cyc_per_op"]) for r in t4_runs}

    # Physical execution time comparison at 256-entry 99% contiguous near-full
    phys_pairs = [
        ("V1_serial",     "eng_v1_serial_256",       t4_by_k[("V1_serial", "exp03_nf_99")]),
        ("V2_grp16",      "eng_v2_grp16_256",        t4_by_k[("V2_grp16", "exp03_nf_99")]),
        ("V4_hier16_p0",  "eng_v4_hier_g16_p0_256",  t4_by_k[("V4_hier16_p0", "exp03_nf_99")]),
        ("V4_hier16_p1",  "eng_v4_hier_g16_p1_256",  t4_by_k[("V4_hier16_p1", "exp03_nf_99")]),
        ("V5_freelist",   "eng_v5_freelist_256",     t4_by_k[("V5_freelist", "exp03_nf_99")]),
    ]
    base_cyc = phys_pairs[0][2]
    base_fmax = float(q_by_p["eng_v1_serial_256"]["fmax_mhz"])
    base_ns = base_cyc * 1000.0 / base_fmax
    base_alm = int(q_by_p["eng_v1_serial_256"]["alm"])
    base_ff  = int(q_by_p["eng_v1_serial_256"]["ff"])

    phys_summary = []
    for albl, qproj, cyc in phys_pairs:
        qr = q_by_p[qproj]
        fmax = float(qr["fmax_mhz"])
        alm = int(qr["alm"])
        ff = int(qr["ff"])
        exec_ns = cyc * 1000.0 / fmax
        phys_summary.append({
            "arch": albl, "q_proj": qproj, "cycles_99pct": cyc,
            "cyc_speedup": round(base_cyc / cyc, 2),
            "cyc_reduce_pct": round((base_cyc - cyc) / base_cyc * 100.0, 2),
            "alm": alm, "alm_growth_pct": round((alm - base_alm) / base_alm * 100.0, 2),
            "ff": ff,   "ff_growth_pct":  round((ff - base_ff) / base_ff * 100.0, 2),
            "fmax_mhz": fmax, "fmax_change_pct": round((fmax - base_fmax) / base_fmax * 100.0, 2),
            "meets_100mhz": qr["meets_100mhz"] == "True",
            "exec_time_ns": round(exec_ns, 2),
            "phys_time_change_pct": round((exec_ns - base_ns) / base_ns * 100.0, 2),
            "phys_speedup": round(base_ns / exec_ns, 2),
        })

    # 20-seed random hole summary by arch
    rand_by_a = {}
    for r in t4_rand:
        rand_by_a.setdefault(r["arch"], []).append(float(r["t5_cyc_per_op"]))
    rand_summary = {
        a: {
            "mean": round(statistics.mean(vs), 2),
            "median": round(statistics.median(vs), 2),
            "min": round(min(vs), 1),
            "max": round(max(vs), 1),
            "std": round(statistics.stdev(vs), 2),
        } for a, vs in rand_by_a.items()
    }

    summary = {
        "counts": {
            "functional": len(f_runs),
            "stress_5seed_runs": len(s_runs),
            "stress_total_ops": sum(int(r["steps"]) for r in s_runs),
            "txii_alloc": len(txii_alloc),
            "txii_sweep": len(txii_sweep),
            "txii_layouts": len(txii_lay),
            "txii_lookup": len(txii_lkp),
            "fullcpu_t4": len(t4_runs),
            "fullcpu_nf20": len(t4_rand),
            "fullcpu_tx": len(tx_runs),
            "quartus_synth_sta": len(q_runs),
        },
        "physical_exec_time_256_99pct": phys_summary,
        "fullcpu_nf20_summary": rand_summary,
    }
    (P16 / "parallel_master_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print("=== PHYSICAL EXECUTION TIME (CYCLES / FMAX) AT 256-ENTRY 99% NEAR-FULL ===")
    for p in phys_summary:
        print(f"{p['arch']:15s} | cyc={p['cycles_99pct']:5.1f} ({p['cyc_speedup']:5.2f}x) | "
              f"ALM={p['alm']:4d} ({p['alm_growth_pct']:+6.1f}%) FF={p['ff']:4d} ({p['ff_growth_pct']:+6.1f}%) | "
              f"Fmax={p['fmax_mhz']:6.2f}MHz ({p['fmax_change_pct']:+5.1f}%) | "
              f"ExecTime={p['exec_time_ns']:7.1f}ns ({p['phys_speedup']:5.2f}x real speedup!)")


if __name__ == "__main__":
    main()
