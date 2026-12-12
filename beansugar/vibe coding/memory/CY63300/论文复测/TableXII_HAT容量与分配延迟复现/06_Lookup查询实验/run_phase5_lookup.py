#!/usr/bin/env python3
"""Phase 5 runner: Generate identical 64-object query traces, run RTL Lookup simulations
across CAP in {64, 128, 256, 512} on V3 serial, V3 ptr_query, V4 direct, and real bnbcache + V4.
"""
import csv
import json
import os
import random
import subprocess
from pathlib import Path

ROOT = Path(r"D:\project\RISCV-63300\_analysis\table_xii_hat_capacity_repro")
REPO_RTL = Path(r"D:\project\RISCV-63300\三方测试\Repo_Fanglongrui\rtl\core")
P4 = ROOT / "04_参数化RTL与修改补丁"
P6 = ROOT / "06_Lookup查询实验"
IVERILOG_BIN = Path(r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin")
IVERILOG = str(IVERILOG_BIN / "iverilog.exe")
VVP = str(IVERILOG_BIN / "vvp.exe")

N_QUERIES = 1024


def run_cmd(cmd, timeout=120):
    e = os.environ.copy()
    e["PATH"] = str(IVERILOG_BIN) + os.pathsep + e.get("PATH", "")
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=e)


def generate_traces():
    traces = {}
    traces["sequential"] = [i % 64 for i in range(N_QUERIES)]
    traces["reverse"] = [63 - (i % 64) for i in range(N_QUERIES)]

    rng_u = random.Random(20261213)
    traces["uniform_random"] = [rng_u.randrange(64) for _ in range(N_QUERIES)]

    rng_h = random.Random(20261214)
    hot = []
    for _ in range(N_QUERIES):
        if rng_h.random() < 0.80:
            hot.append(rng_h.randrange(6))  # 6 hot objects fit in 8-entry MetaCache
        else:
            hot.append(rng_h.randrange(6, 64))
    traces["hotspot_80_20"] = hot

    # Zipf-like locality trace (alpha=1.1, realistic embedded working set)
    rng_z = random.Random(20261215)
    weights = [1.0 / ((k + 1) ** 1.1) for k in range(64)]
    traces["zipf_locality"] = rng_z.choices(range(64), weights=weights, k=N_QUERIES)

    for name, seq in traces.items():
        hex_txt = "\n".join(f"{x:08x}" for x in seq) + "\n"
        (P6 / f"trace_{name}.hex").write_text(hex_txt, encoding="utf-8")
        # Pure-ASCII path in build/ for Icarus Verilog $readmemh compatibility
        (ROOT / "build" / f"trace_{name}.hex").write_text(hex_txt, encoding="utf-8")

    (P6 / "query_traces.json").write_text(
        json.dumps({
            "note": "Reconstructed fixed 64-object query traces (paper does not publish raw trace); identical across 64/128/256/512.",
            "n_queries": N_QUERIES,
            "seeds": {"uniform_random": 20261213, "hotspot_80_20": 20261214, "zipf_locality": 20261215},
            "traces": traces,
        }, indent=2),
        encoding="utf-8",
    )
    return traces


def main():
    traces = generate_traces()
    summary_rows = []

    for cap in (64, 128, 256, 512):
        for scatter in (0, 1):
            vvp_path = ROOT / "build" / f"lookup_cap{cap}_sc{scatter}.vvp"
            comp = run_cmd([
                IVERILOG, "-g2012", "-I", str(REPO_RTL),
                f"-DCAP={cap}", f"-DSCATTER={scatter}",
                "-o", str(vvp_path),
                str(P4 / "v3_param_table_x" / "mcu_memory_security.v"),
                str(P4 / "v4_paper_direct_lookup" / "mcu_memory_security_v4.v"),
                str(REPO_RTL / "bnbcache.v"),
                str(P6 / "tb_lookup_all.v"),
            ])
            if comp.returncode != 0:
                raise RuntimeError(f"Lookup compile failed cap={cap}: {comp.stderr}")

            modes = ["uniform_random", "sequential", "reverse", "hotspot_80_20", "zipf_locality"] if scatter == 0 else ["uniform_random"]
            for mode in modes:
                tag = f"{mode}_scattered" if scatter == 1 else mode
                cmd = [
                    VVP, str(vvp_path),
                    f"+TRACE={ROOT / 'build' / f'trace_{mode}.hex'}",
                    f"+MODE={tag}",
                ]
                vcd_tmp = None
                if scatter == 0 and mode == "uniform_random" and cap in (64, 512):
                    vcd_tmp = ROOT / "build" / f"lookup_cap{cap}_uniform.vcd"
                    cmd.append(f"+VCD={vcd_tmp}")
                sim = run_cmd(cmd)
                if vcd_tmp is not None and vcd_tmp.exists():
                    import shutil
                    shutil.copy2(vcd_tmp, P6 / f"lookup_cap{cap}_uniform.vcd")
                log_file = P6 / f"lookup_cap{cap}_{tag}.log"
                log_file.write_text(sim.stdout + "\n" + sim.stderr, encoding="utf-8")
                if sim.returncode != 0:
                    raise RuntimeError(f"Lookup sim failed cap={cap} mode={tag}: {sim.stderr}")

                for line in sim.stdout.splitlines():
                    if line.startswith("LOOKUP_SUMMARY,"):
                        rec = {}
                        for kv in line.split(",")[1:]:
                            k, v = kv.split("=")
                            rec[k] = v
                        rec["scatter"] = scatter
                        rec["log_file"] = log_file.name
                        summary_rows.append(rec)
                        print(f"CAP={cap:3d} {tag:24s} | V3_serial={rec['v3_mean']:>7s} | V4_direct={rec['v4_mean']:>5s} | MC_hit={rec['mc_hit_pct']:>5s}% MC_mean={rec['mc_mean']:>6s} | ok={rec['ok_v3']}/{rec['ok_v4']}/{rec['ok_mc']}")

    csv_path = P6 / "lookup_summary.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(summary_rows[0].keys()))
        w.writeheader()
        w.writerows(summary_rows)
    (P6 / "lookup_summary.json").write_text(json.dumps(summary_rows, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
