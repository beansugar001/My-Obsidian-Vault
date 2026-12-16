"""Post-experiment read-only state verification + full Run 2 (crc32_aba) analysis
and cross-validation synthesis for Exp 01-06.
"""
import csv
import hashlib
import json
import math
import pathlib
import statistics
import subprocess as sp

ROOT = pathlib.Path(r"D:\project\RISCV-63300\_analysis\cy63300_cpu_freq_r2_20261216")
RUN1_ID = "20261216_162654_010355"
RUN2_ID = "20261216_165429_585519"
RUN2_DIR = ROOT / "crc32_aba" / "board_runs" / RUN2_ID
STM2_DIR = ROOT / "runs" / "crc32_aba" / RUN2_ID / "stm32_r2"
OUT_DIR = ROOT / "analysis_all"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# 1. Read-only post-experiment register check on CY63300 via OpenOCD
XPACK_OCD = r"D:\project\tools\tinyriscv-master\tools\openocd\openocd.exe"
POST_TCL = OUT_DIR / "post_state_check.tcl"
POST_TCL.write_text(r"""
adapter driver cmsis-dap
transport select jtag
adapter speed 1000
jtag newtap riscv cpu -irlen 5
target create riscv.cpu riscv -chain-position riscv.cpu
init
halt
set addrs {
    0x40021014 0x40021018 0x4002101C 0x40021020 0x40021024
    0x40021800 0x40021808 0x4002180C 0x40021810 0x40022004
}
foreach a $addrs {
    set v [lindex [read_memory $a 32 1] 0]
    echo [format "POST_REG %s=0x%08X" $a $v]
}
shutdown
""", encoding="utf-8")

p = sp.run([XPACK_OCD, "-f", str(POST_TCL)], capture_output=True, text=True, timeout=30)
post_log = p.stdout + "\n" + p.stderr
(OUT_DIR / "post_state_check.log").write_text(post_log, encoding="utf-8")
post_regs = {}
for line in post_log.splitlines():
    if "POST_REG " in line:
        kv = line.split("POST_REG ", 1)[1].strip()
        k, v = kv.split("=")
        post_regs[k] = v

# 2. Analyze Run 2 (crc32_aba)
sample2 = json.loads((RUN2_DIR / "measurement_crc32_aba_raw_sba.json").read_text(encoding="utf-8"))
stm2_summary = json.loads((STM2_DIR / "stm32_monitor_summary.json").read_text(encoding="utf-8"))
run1 = json.loads((ROOT / "analysis_run1" / "clkfreq_aba_analysis.json").read_text(encoding="utf-8"))
periph = json.loads((ROOT / "phase0_audit" / "sync_periph_baseline.json").read_text(encoding="utf-8"))

ex2 = sample2["raw_ex_words_u32"]
phases_mb = [
    ("A1_default", ex2[0], ex2[1], ex2[2], ex2[3], ex2[4], (ex2[16], ex2[17]), (ex2[16], ex2[17])),
    ("B_trim_16M", ex2[5], ex2[6], ex2[7], ex2[8], ex2[9], (ex2[18], ex2[19]), (ex2[20], ex2[21])),
    ("A2_restored", ex2[10], ex2[11], ex2[12], ex2[13], ex2[14], (ex2[22], ex2[23]), (ex2[22], ex2[23])),
]

# Stream STM32 CSV (2.31M rows) to extract active window (perf 2400..2575s + 3050..3070s) and exact PB8 edges
csv_path = STM2_DIR / "stm32_merged_samples.csv"
h_csv = hashlib.sha256()
edges2 = []
dts_active2 = []
trimmed_rows = []
prev = None
total_rows = 0

with csv_path.open("rb") as fb:
    for chunk in iter(lambda: fb.read(1 << 20), b""):
        h_csv.update(chunk)
csv_sha256 = h_csv.hexdigest()
csv_size = csv_path.stat().st_size

with csv_path.open("r", encoding="utf-8") as f:
    rd = csv.DictReader(f)
    for r in rd:
        total_rows += 1
        perf = float(r["perf_sec"])
        ocd_ms = int(r["ocd_ms"])
        pa0 = int(r["PA0"])
        pb8 = int(r["PB8"])
        pb9 = int(r["PB9"])
        ts = r["host_local"]
        if (2403.0 <= perf <= 2570.0) or (3050.0 <= perf <= 3075.0):
            if prev is not None and (2405.0 <= perf <= 2568.0):
                dts_active2.append(perf - prev[0])
            # Save decimated or edge-focused rows for <90MiB Obsidian archive
            if prev is None or pb8 != prev[3] or pa0 != prev[2] or (total_rows % 50 == 0):
                trimmed_rows.append((r["seg"], ts, r["perf_sec"], r["ocd_ms"], pa0, pb8, pb9))
        if prev is not None and pb8 != prev[3] and (2405.5 <= perf <= 2568.0):
            edges2.append({
                "idx": len(edges2),
                "from": prev[3],
                "to": pb8,
                "t_prev": prev[0],
                "t_curr": perf,
                "t_mid": 0.5 * (prev[0] + perf),
                "half_err_s": 0.5 * (perf - prev[0]),
                "ocd_mid_ms": 0.5 * (prev[1] + ocd_ms),
                "local_ts": ts,
            })
        prev = (perf, ocd_ms, pa0, pb8, pb9, ts)

assert len(edges2) == 6, f"Expected 6 PB8 edges for CRC32 A1/B/A2, got {len(edges2)}"

# Write compact active-window CSV for Obsidian (<5 MB)
compact_csv = OUT_DIR / "crc32_aba_stm32_active_window.csv"
with compact_csv.open("w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["seg", "host_local", "perf_sec", "ocd_ms", "PA0", "PB8", "PB9"])
    w.writerows(trimmed_rows)

TOTAL_BYTES = 32768 * 250  # 8,192,000 B
crc_rows = []
for idx, (pname, crc_u32, c_start, c_end, c_delta, r_done, reg_pre, reg_post) in enumerate(phases_mb):
    e0, e1 = edges2[2 * idx], edges2[2 * idx + 1]
    dt_perf = e1["t_mid"] - e0["t_mid"]
    dt_ocd = (e1["ocd_mid_ms"] - e0["ocd_mid_ms"]) / 1000.0
    dt_err = math.hypot(e0["half_err_s"], e1["half_err_s"])
    f_cyc_from_crc = c_delta / dt_perf
    cyc_per_byte = c_delta / TOTAL_BYTES
    tp_real_mb_s = (TOTAL_BYTES / dt_perf) / 1e6
    tp_real_mib_s = (TOTAL_BYTES / dt_perf) / (1024 * 1024)
    # Using Run 1 F_cycle to convert throughput (to distinguish from direct external time)
    f_run1 = run1["group_stats"][pname]["total_f_cycle_perf_hz"]
    tp_from_run1_f_mb_s = (f_run1 / cyc_per_byte) / 1e6
    tp_16mhz_theory_mb_s = (16e6 / cyc_per_byte) / 1e6
    crc_rows.append({
        "phase": pname,
        "crc_hex": f"0x{crc_u32:08X}",
        "crc_ok": crc_u32 == 0xA45CBD14,
        "rounds_done": r_done,
        "reg_pre": f"CP=0x{reg_pre[0]:02X},REG24=0x{reg_pre[1]:02X}",
        "reg_post": f"CP=0x{reg_post[0]:02X},REG24=0x{reg_post[1]:02X}",
        "cyc_start": c_start,
        "cyc_end": c_end,
        "delta_cycle": c_delta,
        "cycles_per_byte": round(cyc_per_byte, 6),
        "dt_real_perf_s": round(dt_perf, 6),
        "dt_real_ocd_s": round(dt_ocd, 6),
        "dt_edge_err_s": round(dt_err, 6),
        "f_cycle_implied_hz": round(f_cyc_from_crc, 2),
        "f_cycle_run1_hz": round(f_run1, 2),
        "f_cycle_crc_vs_run1_diff_pct": round(100.0 * (f_cyc_from_crc - f_run1) / f_run1, 4),
        "throughput_real_MB_s": round(tp_real_mb_s, 6),
        "throughput_real_MiB_s": round(tp_real_mib_s, 6),
        "throughput_from_run1_f_MB_s": round(tp_from_run1_f_mb_s, 6),
        "throughput_16MHz_theory_MB_s": round(tp_16mhz_theory_mb_s, 6),
    })

t_a1 = crc_rows[0]["dt_real_perf_s"]
t_b = crc_rows[1]["dt_real_perf_s"]
t_a2 = crc_rows[2]["dt_real_perf_s"]

crc_summary = {
    "run_id": RUN2_ID,
    "firmware_sha256": sample2["candidate_sha256"],
    "total_bytes": TOTAL_BYTES,
    "phases": crc_rows,
    "speedup_T_A1_over_T_B": round(t_a1 / t_b, 6),
    "speedup_T_A2_over_T_B": round(t_a2 / t_b, 6),
    "A2_vs_A1_time_diff_pct": round(100.0 * (t_a2 - t_a1) / t_a1, 4),
    "cycle_invariance": (crc_rows[0]["delta_cycle"] == crc_rows[1]["delta_cycle"] == crc_rows[2]["delta_cycle"] == 71680749),
    "vs_batch1_71680750_diff_cycles": crc_rows[0]["delta_cycle"] - 71680750,
    "stm32_raw_csv_local": str(csv_path),
    "stm32_raw_csv_size_bytes": csv_size,
    "stm32_raw_csv_sha256": csv_sha256,
    "stm32_total_rows": total_rows,
    "stm32_active_mean_dt_ms": round(1000.0 * statistics.mean(dts_active2), 4),
    "stm32_active_max_dt_ms": round(1000.0 * max(dts_active2), 4),
    "stm32_gaps": stm2_summary["gaps"],
    "edges": edges2,
    "post_experiment_regs": post_regs,
}

(OUT_DIR / "crc32_aba_analysis.json").write_text(json.dumps(crc_summary, indent=2, ensure_ascii=False), encoding="utf-8")
with (OUT_DIR / "crc32_aba_summary.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(crc_rows[0].keys()))
    w.writeheader()
    w.writerows(crc_rows)

print(json.dumps({
    "post_regs": post_regs,
    "crc_phases": crc_rows,
    "speedup_T_A1_over_T_B": crc_summary["speedup_T_A1_over_T_B"],
    "cycle_invariance": crc_summary["cycle_invariance"],
    "stm32_raw_size_MB": round(csv_size / (1024 * 1024), 2),
    "compact_csv_size_KB": round(compact_csv.stat().st_size / 1024, 1),
}, indent=2, ensure_ascii=False))
