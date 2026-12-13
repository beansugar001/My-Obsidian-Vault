import concurrent.futures as cf
import csv
import json
import os
import subprocess as sp
import sys
import time
from pathlib import Path

ROOT = Path(r"D:\project\RISCV-63300\_analysis\table7_interrupt_repro")
IVERILOG_BIN = Path(r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin")
GCC_BIN = Path(r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin")
VVP = str(IVERILOG_BIN / "vvp.exe")
ENV = os.environ.copy()
ENV["PATH"] = f"{IVERILOG_BIN};{GCC_BIN};" + ENV.get("PATH", "")


def run_batch(job):
    vvp_name, fw_info, cfg, batch_id, n_irqs, period, jitter, seed, tag = job
    data_dir = ROOT / "data" / tag
    log_dir = ROOT / "logs" / tag
    data_dir.mkdir(parents=True, exist_ok=True)
    log_dir.mkdir(parents=True, exist_ok=True)

    csv_p = data_dir / f"{cfg}_b{batch_id:02d}.csv"
    log_p = log_dir / f"{cfg}_b{batch_id:02d}.log"
    max_cyc = max(n_irqs * (period + jitter + 120), 500000)

    cmd = [
        VVP, str(ROOT / "build" / f"{vvp_name}.vvp"),
        f"+ROM={fw_info['hex']}",
        f"+CFG={cfg}",
        f"+WL={tag}_b{batch_id:02d}",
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
        "cfg": cfg,
        "tag": tag,
        "batch_id": batch_id,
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

    # 10 batches x 10,000 IRQs = 100,000 IRQs per platform (BASE, SEHTAG V3, SEHTAG V7)
    n_batches = 10
    n_per_batch = 10000
    period = 180
    jitter = 35
    seeds = [70001 + b * 1009 for b in range(n_batches)]

    platforms = [
        ("sim_base",      "wl0_base",   "base"),
        ("sim_v3_sehtag", "wl0_sehtag", "sehtag_v3"),
        ("sim_v7_sehtag", "wl0_sehtag", "sehtag_v7"),
    ]

    jobs = []
    for vvp_name, fk, cfg in platforms:
        for b in range(n_batches):
            jobs.append((vvp_name, fw_meta[fk], cfg, b, n_per_batch, period, jitter, seeds[b], "formal_100k"))

    # Supplemental control checks:
    # (A) Fixed prime period = 211 cycles, jitter = 0, N = 2,000
    for vvp_name, fk, cfg in platforms:
        jobs.append((vvp_name, fw_meta[fk], cfg, 0, 2000, 211, 0, 91001, "ctrl_fixed_p211"))

    # (B) Paper-exact 100,000-cycle timer period spot check, N = 20 (= 2,000,000 cycles)
    for vvp_name, fk, cfg in platforms:
        jobs.append((vvp_name, fw_meta[fk], cfg, 0, 20, 100000, 0, 92001, "ctrl_paper_p100k"))

    print(f"Launching {len(jobs)} simulation jobs across 10 workers (300,000 formal IRQs + 6 controls)...", flush=True)
    results = []
    with cf.ThreadPoolExecutor(max_workers=10) as ex:
        futs = [ex.submit(run_batch, j) for j in jobs]
        for fut in cf.as_completed(futs):
            r = fut.result()
            results.append(r)
            print(f"[{r['tag']:16s}] {r['cfg']:9s} b{r['batch_id']:02d} N={r['n_irqs']:5d} ({r['elapsed_s']:6.2f}s) -> {r['summary']}", flush=True)

    results.sort(key=lambda x: (x["tag"], x["cfg"], x["batch_id"]))
    meta_out = {
        "total_wall_s": round(time.time() - t_start, 2),
        "formal_config": {
            "n_batches": n_batches,
            "n_per_batch": n_per_batch,
            "total_irqs_per_platform": n_batches * n_per_batch,
            "period": period,
            "jitter": jitter,
            "seeds": seeds,
            "batch_reset": "independent hardware reset per batch",
        },
        "runs": results,
    }
    (ROOT / "data/stage2_manifest.json").write_text(json.dumps(meta_out, indent=2), encoding="utf-8")
    print(f"\n[DONE] Stage 2 finished in {meta_out['total_wall_s']}s. Saved data/stage2_manifest.json")


if __name__ == "__main__":
    main()
