#!/usr/bin/env python3
"""Fix lifecycle CSV index ([6] = lat, not [5] = qcnt) from existing raw logs,
AND regenerate all key VCD waveforms using pure-ASCII paths in build/ then copy to archive folders.
"""
import csv
import json
import math
import os
import shutil
import statistics
import subprocess
from pathlib import Path

ROOT = Path(r"D:\project\RISCV-63300\_analysis\table_xii_hat_capacity_repro")
P3 = ROOT / "03_原始RTL容量验证"
P7 = ROOT / "07_四种容量与十六组占用率实验"
P8 = ROOT / "08_空闲分布与碎片化实验"
P9 = ROOT / "09_满容量与恢复测试"
BUILD = ROOT / "build"
IVERILOG_BIN = Path(r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin")
VVP = str(IVERILOG_BIN / "vvp.exe")


def run_cmd(cmd, timeout=120):
    e = os.environ.copy()
    e["PATH"] = str(IVERILOG_BIN) + os.pathsep + e.get("PATH", "")
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=e)


def calc_stats(vals):
    s = sorted(vals)
    n = len(s)
    mean = sum(s) / n
    def pct(p):
        return s[min(n - 1, max(0, math.ceil(p * n) - 1))]
    return {"n": n, "mean": round(mean, 4), "min": s[0], "p99": pct(0.99), "max": s[-1]}


def main():
    # 1. Re-parse existing lifecycle logs using column [6] (actual latency!)
    frag_path = P8 / "frag_9dists_summary.json"
    frag = json.loads(frag_path.read_text(encoding="utf-8"))
    for row in frag:
        if row["dist"] == "D5_D9_real_lifecycle_q8" and row["mod_mean"] is not None:
            occ_key = row["occ"].replace("%", "pct")
            log_file = P8 / f"lifecycle_cap{row['cap']}_{occ_key}.log"
            lines = log_file.read_text(encoding="utf-8").splitlines()
            samples = [int(l.split(",")[6]) for l in lines if l.startswith("LC_SAMPLE,")]
            st = calc_stats(samples)
            row["mod_mean"] = st["mean"]
            row["sys_mean"] = round(st["mean"] + 4.0, 4)
            row["search_steps"] = round(st["mean"] - 2.0, 4)
            row["note"] = f"200 pure alloc/free steady-state rounds with depth-8 quarantine active (min={st['min']}, p99={st['p99']}, max={st['max']})"
            print(f"FIXED Lifecycle CAP={row['cap']:3d} {row['occ']:4s}: mod_mean={st['mean']:.2f} (min={st['min']}, p99={st['p99']}, max={st['max']})")

    frag_path.write_text(json.dumps(frag, indent=2, ensure_ascii=False), encoding="utf-8")
    with (P8 / "frag_9dists_summary.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(frag[0].keys()))
        w.writeheader()
        w.writerows(frag)

    # 2. Also fix run_phase6_7_8.py so future re-runs use column [6] and ASCII VCD paths
    p678 = P7 / "run_phase6_7_8.py"
    txt = p678.read_text(encoding="utf-8")
    txt = txt.replace('l.split(",")[5]', 'l.split(",")[6]')
    p678.write_text(txt, encoding="utf-8")

    # 3. Regenerate real VCDs via pure-ASCII build/ paths and copy cleanly to destination folders
    vcd_jobs = [
        (BUILD / "sim_a1_orig_alloc40.vvp", [], BUILD / "orig_alloc40.vcd", P3 / "orig_alloc40.vcd"),
        (BUILD / "v3_cap_64.vvp", [], BUILD / "v3_cap_64_full_recovery.vcd", P9 / "v3_cap_64_full_recovery.vcd"),
        (BUILD / "v3_cap_512.vvp", [], BUILD / "v3_cap_512_full_recovery.vcd", P9 / "v3_cap_512_full_recovery.vcd"),
    ]
    for cap, occ_key, m_live in [
        (64, "50pct", 32), (64, "99pct", 63),
        (256, "50pct", 128), (256, "99pct", 253),
        (512, "50pct", 256), (512, "99pct", 507),
    ]:
        vvp_f = BUILD / f"alloc_sweep_cap{cap}_sp0_pb{cap}_bs256_std.vvp"
        pat_f = BUILD / f"pat_{cap}_front_cap{cap}_{occ_key}.hex"
        vcd_jobs.append((
            vvp_f,
            ["+N_PAT=1", f"+M_LIVE={m_live}", "+OBJ_SZ=64", "+VERIFY_EQUIV=0", f"+TAG=vcd_{cap}_{occ_key}", f"+PAT_FILE={pat_f}"],
            BUILD / f"v3_cap{cap}_{occ_key}_front.vcd",
            P7 / f"v3_cap{cap}_{occ_key}_front.vcd",
        ))

    for vvp_f, extra_args, tmp_vcd, dst_vcd in vcd_jobs:
        res = run_cmd([VVP, str(vvp_f)] + extra_args + [f"+VCD={tmp_vcd}"])
        assert res.returncode == 0 and tmp_vcd.exists() and tmp_vcd.stat().st_size > 1000, f"VCD failed for {dst_vcd.name}"
        shutil.copy2(tmp_vcd, dst_vcd)
        print(f"VCD OK: {dst_vcd.name} ({dst_vcd.stat().st_size:,} bytes)")

    # Remove stray dump.vcd in CWD if any
    if Path("dump.vcd").exists():
        Path("dump.vcd").unlink()


if __name__ == "__main__":
    main()
