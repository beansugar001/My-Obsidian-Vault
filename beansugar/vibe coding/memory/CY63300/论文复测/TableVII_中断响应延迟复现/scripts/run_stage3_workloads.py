import concurrent.futures as cf
import json
import os
import subprocess as sp
import time
from pathlib import Path

ROOT = Path(r"D:\project\RISCV-63300\_analysis\table7_interrupt_repro")
IVERILOG_BIN = Path(r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin")
GCC_BIN = Path(r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin")
VVP = str(IVERILOG_BIN / "vvp.exe")
ENV = os.environ.copy()
ENV["PATH"] = f"{IVERILOG_BIN};{GCC_BIN};" + ENV.get("PATH", "")

WORKLOAD_NAMES = {
    1: "s1_idle_loop",
    2: "s2_int_alu",
    3: "s3_mem_rw",
    4: "s4_freq_halloc_hfree",
    5: "s5_metacache_hit",
    6: "s6_metacache_miss",
    7: "s7_hat_active_contention",
    8: "s8_mul_loop",
    9: "s9_mixed_workload",
}


def run_wl(job):
    wl_id, vvp_name, fw_info, cfg, n_irqs, period, jitter, seed = job
    wl_slug = WORKLOAD_NAMES[wl_id]
    data_dir = ROOT / "data/stage3_workloads"
    log_dir = ROOT / "logs/stage3_workloads"
    data_dir.mkdir(parents=True, exist_ok=True)
    log_dir.mkdir(parents=True, exist_ok=True)

    csv_p = data_dir / f"{wl_slug}_{cfg}.csv"
    log_p = log_dir / f"{wl_slug}_{cfg}.log"
    max_cyc = max(n_irqs * (period + jitter + 140), 500000)

    cmd = [
        VVP, str(ROOT / "build" / f"{vvp_name}.vvp"),
        f"+ROM={fw_info['hex']}",
        f"+CFG={cfg}",
        f"+WL={wl_slug}",
        f"+ISR_ENTRY={fw_info['isr_entry']:x}",
        f"+ISR_BODY={fw_info['isr_body']:x}",
        f"+ISR_MRET={fw_info['isr_mret']:x}",
        f"+TARGET_IRQS={n_irqs}",
        f"+PERIOD={period}",
        f"+JITTER={jitter}",
        f"+SEED={seed}",
        f"+MAXCYC={max_cyc}",
        f"+CSV={csv_p}",
    ]
    t0 = time.time()
    proc = sp.run(cmd, stdout=sp.PIPE, stderr=sp.STDOUT, text=True, timeout=600, env=ENV)
    dt = time.time() - t0
    log_p.write_text(f"# CMD: {' '.join(cmd)}\n# ELAPSED: {dt:.3f}s\n# RC: {proc.returncode}\n" + proc.stdout, encoding="utf-8")
    summary_lines = [l for l in proc.stdout.splitlines() if l.startswith(("T7_SUMMARY", "T7_MAXCYC_ABORT", "IRQ_TIMEOUT", "ABORT"))]
    return {
        "wl_id": wl_id,
        "wl_slug": wl_slug,
        "cfg": cfg,
        "n_irqs": n_irqs,
        "period": period,
        "jitter": jitter,
        "seed": seed,
        "elapsed_s": round(dt, 3),
        "rc": proc.returncode,
        "csv": str(csv_p),
        "log": str(log_p),
        "summary": " | ".join(summary_lines),
    }


def main():
    fw_meta = json.loads((ROOT / "build/fw_meta.json").read_text(encoding="utf-8"))
    t_start = time.time()

    n_irqs = 2000
    period = 180
    jitter = 35
    jobs = []
    for wl_id in range(1, 10):
        seed = 80000 + wl_id * 131
        jobs.append((wl_id, "sim_base",      fw_meta[f"wl{wl_id}_base"],   "base",      n_irqs, period, jitter, seed))
        jobs.append((wl_id, "sim_v3_sehtag", fw_meta[f"wl{wl_id}_sehtag"], "sehtag_v3", n_irqs, period, jitter, seed))
        jobs.append((wl_id, "sim_v7_sehtag", fw_meta[f"wl{wl_id}_sehtag"], "sehtag_v7", n_irqs, period, jitter, seed))

    print(f"Launching {len(jobs)} single-variable workload jobs (9 scenes x 3 platforms x {n_irqs} IRQs)...", flush=True)
    results = []
    with cf.ThreadPoolExecutor(max_workers=10) as ex:
        futs = [ex.submit(run_wl, j) for j in jobs]
        for fut in cf.as_completed(futs):
            r = fut.result()
            results.append(r)
            print(f"[{r['wl_slug']:24s}] {r['cfg']:9s} ({r['elapsed_s']:5.2f}s) -> {r['summary']}", flush=True)

    results.sort(key=lambda x: (x["wl_id"], x["cfg"]))
    out = {"total_wall_s": round(time.time() - t_start, 2), "runs": results}
    (ROOT / "data/stage3_manifest.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"\n[DONE] Stage 3 finished in {out['total_wall_s']}s. Saved data/stage3_manifest.json")


if __name__ == "__main__":
    main()
