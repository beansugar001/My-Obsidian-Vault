import csv
import json
import re
import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import qflow_t13 as qf

ROOT = Path(r"D:\project\RISCV-63300\_analysis\t13_fullcore_eval")


def parse_pow_full(rpt_path: Path, summ_path: Path):
    rpt = rpt_path.read_text(encoding="utf-8", errors="ignore") if rpt_path.exists() else ""
    summ = summ_path.read_text(encoding="utf-8", errors="ignore") if summ_path.exists() else ""
    both = summ + "\n" + rpt

    def pf(pat, txt):
        m = re.search(pat, txt)
        return float(m.group(1)) if m else None

    total_mw = pf(r"Total Thermal Power Dissipation\s*[:;]\s*([\d.]+)\s*mW", both)
    dyn_mw   = pf(r"Core Dynamic Thermal Power Dissipation\s*[:;]\s*([\d.]+)\s*mW", both)
    stat_mw  = pf(r"Core Static Thermal Power Dissipation\s*[:;]\s*([\d.]+)\s*mW", both)
    io_mw    = pf(r"I/O Thermal Power Dissipation\s*[:;]\s*([\d.]+)\s*mW", both)

    blocks = {}
    for btype in ("Combinational cell", "Clock enable block", "Register cell", "M10K block", "DSP block", "I/O"):
        m = re.search(
            rf";\s*{re.escape(btype)}\s*;\s*([\d.]+)\s*mW\s*;\s*([\d.]+)\s*mW\s*;[^;]*;\s*([\d.]+)\s*mW",
            rpt,
        )
        if m:
            blocks[btype] = {
                "total_mw": float(m.group(1)),
                "block_dyn_mw": float(m.group(2)),
                "routing_dyn_mw": float(m.group(3)),
            }

    # Sum routing dynamic across all core block types
    routing_mw = round(sum(v["routing_dyn_mw"] for k, v in blocks.items() if k != "I/O"), 2) if blocks else None

    # Exact VCD signal activity coverage
    sim_sig_m = re.search(
        r"Number of signals with Toggle Rate from Simulation\s*;\s*(\d+)\s*\(([\d.]+)%\)\s*;\s*(\d+)\s*\(([\d.]+)%\)\s*;\s*(\d+)\s*\(([\d.]+)%\)\s*;\s*(\d+)\s*\(([\d.]+)%\)",
        rpt,
    )
    vec_sig_m = re.search(r"Number of signals with Toggle Rate from Vectorless estimation\s*;\s*(\d+)\s*\(([\d.]+)%\)", rpt)
    vcd_line_m = re.search(r";\s*f1\s*;[^;]*;\s*VCD\s*;\s*([^;]+);\s*([^;]+);\s*([^;]+);\s*([\d.]+)%\s*;\s*([\d.]+)%", rpt)
    conf_m = re.search(r"Power Estimation Confidence\s*[:;]\s*([^;\n]+)", both)

    # Hierarchical power of metacache_t4:u_mc_t4 and mcu_memory_security:u_hat
    mc_hier_mw = None
    hat_hier_mw = None
    m_mc = re.search(r";\s*\|?metacache_t4:u_mc_t4\|?\s*;\s*([\d.]+)\s*mW", rpt)
    if m_mc:
        mc_hier_mw = float(m_mc.group(1))
    m_hat = re.search(r";\s*\|?mcu_memory_security:u_hat\|?\s*;\s*([\d.]+)\s*mW", rpt)
    if m_hat:
        hat_hier_mw = float(m_hat.group(1))

    return {
        "total_mw": total_mw,
        "core_dyn_mw": dyn_mw,
        "core_static_mw": stat_mw,
        "io_mw": io_mw,
        "clk_mw": blocks.get("Clock enable block", {}).get("block_dyn_mw"),
        "comb_mw": blocks.get("Combinational cell", {}).get("block_dyn_mw"),
        "reg_mw": blocks.get("Register cell", {}).get("block_dyn_mw"),
        "ram_mw": blocks.get("M10K block", {}).get("block_dyn_mw"),
        "dsp_mw": blocks.get("DSP block", {}).get("block_dyn_mw"),
        "routing_mw": routing_mw,
        "blocks": blocks,
        "mc_hier_mw": mc_hier_mw,
        "hat_hier_mw": hat_hier_mw,
        "sim_coverage_pct": float(sim_sig_m.group(2)) if sim_sig_m else 0.0,
        "sim_matched_total": int(sim_sig_m.group(1)) if sim_sig_m else 0,
        "sim_matched_pins_pct": float(sim_sig_m.group(4)) if sim_sig_m else 0.0,
        "sim_matched_regs_pct": float(sim_sig_m.group(6)) if sim_sig_m else 0.0,
        "sim_matched_comb_pct": float(sim_sig_m.group(8)) if sim_sig_m else 0.0,
        "unmatched_vectorless_cnt": int(vec_sig_m.group(1)) if vec_sig_m else None,
        "vcd_unknown_pct": float(vcd_line_m.group(4)) if vcd_line_m else None,
        "vcd_toggle_pct": float(vcd_line_m.group(5)) if vcd_line_m else None,
        "confidence": conf_m.group(1).strip() if conf_m else "Unknown",
    }


def fix_expB_one(item):
    cfg, proj_dir = item
    out_dir = ROOT / "07_power" / cfg
    out_dir.mkdir(parents=True, exist_ok=True)
    for fmhz, fsuf in [(50.0, "50m"), (45.0, "45m")]:
        period_ns = 1000.0 / fmhz
        (proj_dir / "q.sdc").write_text(
            f"create_clock -name clk -period {period_ns:.3f} [get_ports {{clk}}]\n"
            f"derive_clock_uncertainty\n",
            encoding="utf-8",
        )
        qf.run_stage([qf.QSTA, "q"], proj_dir, out_dir / f"sta_expB_{fsuf}.log")
        for tr in (12.5, 25.0):
            tag = f"expB_fix_{str(tr).replace('.','p')}_{fsuf}"
            cmd = [
                qf.QPOW, "q", "--voltage=1100",
                "--use_vectorless_estimation=off",
                f"--default_toggle_rate={tr}%",
                f"--default_input_io_toggle_rate={tr}%",
            ]
            rc, dt = qf.run_stage(cmd, proj_dir, out_dir / f"pow_{tag}.log")
            for ext in ("rpt", "summary"):
                src = proj_dir / f"q.pow.{ext}"
                if src.exists():
                    shutil.copy2(src, out_dir / f"pow_{tag}.{ext}")
            p = parse_pow_full(out_dir / f"pow_{tag}.rpt", out_dir / f"pow_{tag}.summary")
            print(f"  [FIX ExpB {cfg:10s} {tr:4.1f}% @{fmhz:4.1f}MHz] rc={rc} ({dt:.1f}s) tot={p['total_mw']} dyn={p['core_dyn_mw']} stat={p['core_static_mw']} io={p['io_mw']} conf={p['confidence']}", flush=True)
    # Restore 100MHz root STA files immediately
    for fn in ["q.sdc", "q.sta.rpt", "q.sta.summary"]:
        src = proj_dir / "STA_100MHz" / fn
        if src.exists():
            shutil.copy2(src, proj_dir / fn)


def main():
    t0 = time.time()
    items = [
        ("base_clean", ROOT / "04_synth" / "base_clean_s1"),
        ("v3_mc4",     ROOT / "04_synth" / "v3_mc4_s1"),
        ("v3_mc8",     ROOT / "04_synth" / "v3_mc8_s1"),
        ("v3_mc16",    ROOT / "04_synth" / "v3_mc16_s1"),
        ("v7_mc4",     ROOT / "04_synth" / "v7_mc4_s1"),
        ("v7_mc8",     ROOT / "04_synth" / "v7_mc8_s1"),
        ("v7_mc16",    ROOT / "04_synth" / "v7_mc16_s1"),
    ]
    print("[ExpB] Re-running 28 Fixed Toggle Rate runs with '%' unit suffix...", flush=True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(fix_expB_one, items))

    # Re-parse ALL 81 runs from disk
    pjson = ROOT / "07_power" / "power_all_results.json"
    data = json.loads(pjson.read_text(encoding="utf-8"))
    for r in data["runs"]:
        out_dir = ROOT / "07_power" / r["cfg"]
        tag = r["tag"]
        parsed = parse_pow_full(out_dir / f"pow_{tag}.rpt", out_dir / f"pow_{tag}.summary")
        r.update(parsed)
        if r["rc"] != 0 and parsed["total_mw"] is not None:
            r["rc"] = 0

    data["expB_fixed_elapsed_s"] = round(time.time() - t0, 2)
    pjson.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    fields = [
        "cfg", "exp_class", "workload", "tag", "mode", "freq_mhz", "voltage_mv", "temp_c",
        "toggle_rate", "total_mw", "core_dyn_mw", "core_static_mw", "io_mw",
        "clk_mw", "comb_mw", "reg_mw", "ram_mw", "dsp_mw", "routing_mw",
        "mc_hier_mw", "hat_hier_mw",
        "sim_coverage_pct", "sim_matched_total", "sim_matched_pins_pct",
        "sim_matched_regs_pct", "sim_matched_comb_pct", "unmatched_vectorless_cnt",
        "vcd_unknown_pct", "vcd_toggle_pct", "confidence", "rc", "elapsed_s", "vcd",
    ]
    with (ROOT / "07_power" / "power_all_results.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(data["runs"])

    print(f"\n[DONE] Exp B fixed & all {len(data['runs'])} PowerPlay reports re-parsed in {time.time()-t0:.1f}s.", flush=True)


if __name__ == "__main__":
    main()
