import concurrent.futures as cf
import json
import os
import subprocess as sp
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import build_and_smoke as bs

ROOT = Path(r"D:\project\RISCV-63300\_analysis\table7_interrupt_repro")


def main():
    fw_meta = json.loads((ROOT / "build/fw_meta.json").read_text(encoding="utf-8"))
    info9 = bs.compile_firmware(9, "sehtag")
    fw_meta["wl9_sehtag"] = info9
    (ROOT / "build/fw_meta.json").write_text(json.dumps(fw_meta, indent=2), encoding="utf-8")
    print(f"[OK] Recompiled fw_wl9_sehtag: entry=0x{info9['isr_entry']:x}, body=0x{info9['isr_body']:x}, mret=0x{info9['isr_mret']:x}")

    # Run s9_mixed_workload for sehtag_v3 and sehtag_v7 + 3 targeted max-latency VCD captures in parallel!
    jobs = [
        ("s9_v3", "sim_v3_sehtag", info9, "sehtag_v3", "s9_mixed_workload",
         2000, 180, 35, 80000 + 9 * 131, 600000,
         str(ROOT / "data/stage3_workloads/s9_mixed_workload_sehtag_v3.csv"),
         None, -1, -1, ROOT / "logs/stage3_workloads/s9_mixed_workload_sehtag_v3.log"),
        ("s9_v7", "sim_v7_sehtag", info9, "sehtag_v7", "s9_mixed_workload",
         2000, 180, 35, 80000 + 9 * 131, 600000,
         str(ROOT / "data/stage3_workloads/s9_mixed_workload_sehtag_v7.csv"),
         None, -1, -1, ROOT / "logs/stage3_workloads/s9_mixed_workload_sehtag_v7.log"),
        # Targeted VCD captures for exact max-latency IRQ samples from batch 0 (seed=70001, period=180, jitter=35)!
        ("vcd_base", "sim_base", fw_meta["wl0_base"], "base", "vcd_max_base",
         8, 180, 35, 70001, 50000,
         str(ROOT / "waveforms/max_base.csv"),
         str(ROOT / "waveforms/max_base_irq5.vcd"), 5, 5, ROOT / "logs/vcd_max_base.log"),
        ("vcd_v3", "sim_v3_sehtag", fw_meta["wl0_sehtag"], "sehtag_v3", "vcd_max_v3",
         66, 180, 35, 70001, 100000,
         str(ROOT / "waveforms/max_v3.csv"),
         str(ROOT / "waveforms/max_v3_irq63.vcd"), 63, 63, ROOT / "logs/vcd_max_v3.log"),
        ("vcd_v7", "sim_v7_sehtag", fw_meta["wl0_sehtag"], "sehtag_v7", "vcd_max_v7",
         33, 180, 35, 70001, 100000,
         str(ROOT / "waveforms/max_v7.csv"),
         str(ROOT / "waveforms/max_v7_irq30.vcd"), 30, 30, ROOT / "logs/vcd_max_v7.log"),
    ]

    def _run(j):
        tag, vvp, fw, cfg, wl, n, per, jit, sd, mc, csv_p, vcd_p, vs, ve, log_p = j
        out, dt = bs.run_sim(vvp, fw, cfg, wl, n, per, jit, sd, mc, csv_p, vcd_p, vs, ve, log_p, timeout=300)
        summ = [l for l in out.splitlines() if l.startswith(("T7_SUMMARY", "T7_MAXCYC_ABORT", "IRQ_TIMEOUT"))]
        return tag, dt, " | ".join(summ)

    with cf.ThreadPoolExecutor(max_workers=5) as ex:
        for tag, dt, summ in ex.map(_run, jobs):
            print(f"[{tag:10s}] ({dt:5.2f}s) -> {summ}")

    # Update stage3_manifest.json with the clean s9_v3 / s9_v7 summaries
    mpath = ROOT / "data/stage3_manifest.json"
    m = json.loads(mpath.read_text(encoding="utf-8"))
    for r in m["runs"]:
        if r["wl_id"] == 9 and r["cfg"] in ("sehtag_v3", "sehtag_v7"):
            log_txt = Path(r["log"]).read_text(encoding="utf-8")
            summ = [l for l in log_txt.splitlines() if l.startswith(("T7_SUMMARY", "T7_MAXCYC_ABORT", "IRQ_TIMEOUT"))]
            r["summary"] = " | ".join(summ)
    mpath.write_text(json.dumps(m, indent=2), encoding="utf-8")
    print("[OK] Updated data/stage3_manifest.json and captured all 3 max-latency VCDs!")


if __name__ == "__main__":
    main()
