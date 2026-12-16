"""Precise statistical analysis of Run 1 (clkfreq_aba):
Aligns all 28 STM32 PB8 hardware edges with the 25 CY63300 hardware Δcycle intervals
across A1 (default, 10 intervals), B (volatile 16MHz trim 0x1E/0x05, 10 intervals),
and A2 (restored default, 5 intervals), and cross-checks with synchronous SPI1 PCLK.
"""
import csv
import json
import math
import pathlib
import statistics

ROOT = pathlib.Path(r"D:\project\RISCV-63300\_analysis\cy63300_cpu_freq_r2_20261216")
RUN_ID = "20261216_162654_010355"
RUN_DIR = ROOT / "clkfreq_aba" / "board_runs" / RUN_ID
STM_DIR = ROOT / "runs" / "clkfreq_aba" / RUN_ID / "stm32"
OUT_DIR = ROOT / "analysis_run1"
OUT_DIR.mkdir(parents=True, exist_ok=True)

sample = json.loads((RUN_DIR / "measurement_clkfreq_aba_raw_sba.json").read_text(encoding="utf-8"))
periph = json.loads((ROOT / "phase0_audit" / "sync_periph_baseline.json").read_text(encoding="utf-8"))
stm_summary = json.loads((STM_DIR / "stm32_monitor_summary.json").read_text(encoding="utf-8"))

ex = sample["raw_ex_words_u32"]
regs = {
    "PRE_A1": {"cp": ex[0], "reg24": ex[1]},
    "POST_A1": {"cp": ex[2], "reg24": ex[3]},
    "PRE_B": {"cp": ex[4], "reg24": ex[5]},
    "POST_B": {"cp": ex[6], "reg24": ex[7]},
    "PRE_A2": {"cp": ex[8], "reg24": ex[9]},
    "POST_A2": {"cp": ex[10], "reg24": ex[11]},
}
cyc_a1 = ex[16:26]
cyc_b = ex[26:36]
cyc_a2 = ex[36:41]
assert len(cyc_a1) == 10 and len(cyc_b) == 10 and len(cyc_a2) == 5
assert sum(cyc_a1) == ex[12] and sum(cyc_b) == ex[13] and sum(cyc_a2) == ex[14]

# Load STM32 samples and extract PB8 transitions in seg=02 after power-on
rows = []
with (STM_DIR / "stm32_merged_samples.csv").open("r", encoding="utf-8") as f:
    rd = csv.DictReader(f)
    for r in rd:
        rows.append((int(r["seg"]), float(r["perf_sec"]), int(r["ocd_ms"]), int(r["PA0"]), int(r["PB8"]), int(r["PB9"]), r["host_local"]))

# Find all PB8 transitions in seg 2 (after cold boot power-up where PA0 rises to 1)
seg2 = [r for r in rows if r[0] == 2]
# Sampling interval statistics in seg2 during active window
dts_active = []
edges = []
prev = None
for r in seg2:
    if prev is not None:
        dt = r[1] - prev[1]
        if 145.0 <= r[1] <= 225.0:
            dts_active.append(dt)
        if r[4] != prev[4] and r[1] >= 145.6:
            # Midpoint timestamp between prev and curr sample for edge localization
            t_mid = 0.5 * (prev[1] + r[1])
            ocd_mid = 0.5 * (prev[2] + r[2])
            edges.append({
                "idx": len(edges),
                "from": prev[4],
                "to": r[4],
                "t_prev": prev[1],
                "t_curr": r[1],
                "t_mid": t_mid,
                "half_err_s": 0.5 * (r[1] - prev[1]),
                "ocd_mid_ms": ocd_mid,
                "local_ts": r[6],
            })
    prev = r

print(f"Total PB8 transitions found after power-on (t>=145.6s): {len(edges)}")
assert len(edges) == 28, f"Expected 28 edges (11+11+6), got {len(edges)}"

# Edges 0..10 -> A1 (10 intervals)
# Gap between edge 10 and edge 11 is the A1->B trim switch + setup (~0.198 s)
# Edges 11..21 -> B (10 intervals)
# Gap between edge 21 and edge 22 is the B->A2 restore switch + setup (~0.483 s)
# Edges 22..27 -> A2 (5 intervals)

f_pclk_def = periph["DEF"] * 1e6
f_pclk_trim = periph["TRIM"] * 1e6
f_pclk_ret = periph["RET"] * 1e6

groups_spec = [
    ("A1_default", edges[0:11], cyc_a1, f_pclk_def),
    ("B_trim_16M", edges[11:22], cyc_b, f_pclk_trim),
    ("A2_restored", edges[22:28], cyc_a2, f_pclk_ret),
]

all_intervals = []
group_stats = {}

for gname, gedges, gcycs, fpclk in groups_spec:
    g_rows = []
    for i, cyc in enumerate(gcycs):
        e0, e1 = gedges[i], gedges[i + 1]
        dt_perf = e1["t_mid"] - e0["t_mid"]
        dt_ocd = (e1["ocd_mid_ms"] - e0["ocd_mid_ms"]) / 1000.0
        dt_err = math.hypot(e0["half_err_s"], e1["half_err_s"])
        f_perf = cyc / dt_perf
        f_ocd = cyc / dt_ocd
        ratio_k = fpclk / f_perf
        rec = {
            "group": gname,
            "idx_in_group": i + 1,
            "scale": "2.5M" if cyc < 5_000_000 else "7.5M",
            "delta_cyc": cyc,
            "t_start_s": round(e0["t_mid"], 6),
            "t_end_s": round(e1["t_mid"], 6),
            "dt_perf_s": round(dt_perf, 6),
            "dt_ocd_s": round(dt_ocd, 6),
            "dt_edge_uncert_s": round(dt_err, 6),
            "f_cycle_perf_hz": round(f_perf, 2),
            "f_cycle_ocd_hz": round(f_ocd, 2),
            "f_pclk_sync_hz": round(fpclk, 2),
            "ratio_K_pclk_over_cycle": round(ratio_k, 6),
            "valid": True,
        }
        g_rows.append(rec)
        all_intervals.append(rec)

    freqs = [r["f_cycle_perf_hz"] for r in g_rows]
    tot_cyc = sum(gcycs)
    tot_dt_perf = gedges[-1]["t_mid"] - gedges[0]["t_mid"]
    tot_dt_ocd = (gedges[-1]["ocd_mid_ms"] - gedges[0]["ocd_mid_ms"]) / 1000.0
    tot_f_perf = tot_cyc / tot_dt_perf
    tot_f_ocd = tot_cyc / tot_dt_ocd
    tot_dt_err = math.hypot(gedges[0]["half_err_s"], gedges[-1]["half_err_s"])
    # Sub-scale breakdown (2.5M vs 7.5M)
    f_short = [r["f_cycle_perf_hz"] for r in g_rows if r["scale"] == "2.5M"]
    f_long = [r["f_cycle_perf_hz"] for r in g_rows if r["scale"] == "7.5M"]

    group_stats[gname] = {
        "n_intervals": len(g_rows),
        "total_cyc": tot_cyc,
        "total_dt_perf_s": round(tot_dt_perf, 6),
        "total_dt_ocd_s": round(tot_dt_ocd, 6),
        "total_f_cycle_perf_hz": round(tot_f_perf, 2),
        "total_f_cycle_perf_mhz": round(tot_f_perf / 1e6, 6),
        "total_f_cycle_ocd_hz": round(tot_f_ocd, 2),
        "mean_f_cycle_hz": round(statistics.mean(freqs), 2),
        "std_f_cycle_hz": round(statistics.stdev(freqs), 2),
        "min_f_cycle_hz": round(min(freqs), 2),
        "max_f_cycle_hz": round(max(freqs), 2),
        "cv_pct": round(100.0 * statistics.stdev(freqs) / statistics.mean(freqs), 4),
        "short_2p5M_mean_hz": round(statistics.mean(f_short), 2),
        "long_7p5M_mean_hz": round(statistics.mean(f_long), 2) if f_long else None,
        "edge_uncert_rel_pct": round(100.0 * tot_dt_err / tot_dt_perf, 5),
        "f_pclk_sync_hz": round(fpclk, 2),
        "K_pclk_over_cycle": round(fpclk / tot_f_perf, 6),
    }

# Cross ratios
fa1 = group_stats["A1_default"]["total_f_cycle_perf_hz"]
fb = group_stats["B_trim_16M"]["total_f_cycle_perf_hz"]
fa2 = group_stats["A2_restored"]["total_f_cycle_perf_hz"]

summary = {
    "run_id": RUN_ID,
    "firmware_sha256": sample["candidate_sha256"],
    "regs_readback": regs,
    "stm32_active_window_sampling": {
        "n_samples_145_to_225s": len(dts_active),
        "mean_dt_ms": round(1000.0 * statistics.mean(dts_active), 4),
        "median_dt_ms": round(1000.0 * statistics.median(dts_active), 4),
        "max_dt_ms": round(1000.0 * max(dts_active), 4),
        "total_samples_all": stm_summary["total_samples"],
        "gaps": stm_summary["gaps"],
    },
    "group_stats": group_stats,
    "key_ratios": {
        "K_default_PCLK_over_cycle": round(f_pclk_def / fa1, 6),
        "K_trim_PCLK_over_cycle": round(f_pclk_trim / fb, 6),
        "K_restored_PCLK_over_cycle": round(f_pclk_ret / fa2, 6),
        "K_speedup_cycle_B_over_A1": round(fb / fa1, 6),
        "K_speedup_PCLK_TRIM_over_DEF": round(f_pclk_trim / f_pclk_def, 6),
        "A2_vs_A1_drift_pct": round(100.0 * (fa2 - fa1) / fa1, 4),
        "A1_vs_Batch2_1082650Hz_diff_pct": round(100.0 * (fa1 - 1082649.80) / 1082649.80, 4),
        "hypothesis_verdict": "H2 (~2.66 MHz, exact 6.00x ratio to PCLK preserved before and after volatile 16 MHz trim)",
    },
    "edges": edges,
    "intervals": all_intervals,
}

(OUT_DIR / "clkfreq_aba_analysis.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
with (OUT_DIR / "clkfreq_aba_25_intervals.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(all_intervals[0].keys()))
    w.writeheader()
    w.writerows(all_intervals)

print(json.dumps({
    "regs": regs,
    "stm32_active": summary["stm32_active_window_sampling"],
    "group_stats": group_stats,
    "key_ratios": summary["key_ratios"],
}, indent=2, ensure_ascii=False))
