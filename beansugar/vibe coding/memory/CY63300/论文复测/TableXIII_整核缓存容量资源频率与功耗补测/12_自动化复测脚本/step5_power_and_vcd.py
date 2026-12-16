import csv
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import qflow_t13 as qf

ROOT = Path(r"D:\project\RISCV-63300\_analysis\t13_fullcore_eval")


def run_config_power(cfg_item):
    cfg = cfg_item["cfg"]
    proj_dir = cfg_item["proj_dir"]
    own_fmax = cfg_item["own_fmax"]
    is_base = cfg_item["is_base"]
    out_dir = ROOT / "07_power" / cfg
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = []

    print(f"\n--- PowerPlay [{cfg}] (own Fmax={own_fmax} MHz) ---", flush=True)
    # First archive STA_45MHz (unified timing-clean achievable frequency < 49.71 MHz for all 6 configs)
    sta45 = qf.snapshot_sta(proj_dir, "STA_45MHz", 1000.0 / 45.0)
    # Restore 100MHz root SDC immediately
    for fn in ["q.sdc", "q.sta.rpt", "q.sta.summary"]:
        src = proj_dir / "STA_100MHz" / fn
        if src.exists():
            import shutil
            shutil.copy2(src, proj_dir / fn)
    print(f"  [{cfg:10s}] STA_45MHz met={sta45['timing_met']} wns={sta45['setup_wns_ns']}ns", flush=True)

    # Exp A: Vectorless @ 50 MHz (historical reference), @ 45 MHz (common achievable), @ own Fmax
    for tag, fmhz in [("expA_vec_50m", 50.0), ("expA_vec_45m", 45.0), ("expA_vec_fmax", own_fmax)]:
        r = qf.run_powerplay(proj_dir, out_dir, tag, mode="vectorless", freq_mhz=fmhz)
        r.update({"cfg": cfg, "exp_class": "ExpA_Vectorless", "workload": "vectorless"})
        rows.append(r)
        print(f"  [{cfg:10s}] {tag:18s} @{fmhz:5.2f}MHz tot={r['total_mw']} dyn={r['core_dyn_mw']} stat={r['core_static_mw']} conf={r['confidence']}", flush=True)

    # Exp B: Fixed Toggle Rate 12.5% and 25.0% @ 50 MHz and 45 MHz
    for fmhz, fsuf in [(50.0, "50m"), (45.0, "45m")]:
        for tr in (12.5, 25.0):
            tag = f"expB_fix_{str(tr).replace('.','p')}_{fsuf}"
            r = qf.run_powerplay(proj_dir, out_dir, tag, mode="fixed", toggle_rate=tr, freq_mhz=fmhz)
            r.update({"cfg": cfg, "exp_class": f"ExpB_Fixed_{tr}pct", "workload": f"fixed_{tr}pct"})
            rows.append(r)
            print(f"  [{cfg:10s}] {tag:18s} @{fmhz:5.2f}MHz tot={r['total_mw']} dyn={r['core_dyn_mw']} stat={r['core_static_mw']} conf={r['confidence']}", flush=True)

    # Exp C: Real config-specific RTL VCD @ 50 MHz
    wls = ["crc32", "aes128"] if is_base else ["crc32", "aes128", "round", "pairs", "shuffle"]
    for wl in wls:
        vcd_p = ROOT / "08_vcd" / f"{cfg}_{wl}.vcd"
        if not vcd_p.exists():
            print(f"  [WARN] Missing VCD {vcd_p}", flush=True)
            continue
        tag = f"expC_vcd_{wl}_50m"
        r = qf.run_powerplay(proj_dir, out_dir, tag, mode="vcd", vcd_path=vcd_p, freq_mhz=50.0)
        r.update({"cfg": cfg, "exp_class": "ExpC_RTL_VCD", "workload": wl})
        rows.append(r)
        print(
            f"  [{cfg:10s}] {tag:18s} @50.00MHz tot={r['total_mw']} dyn={r['core_dyn_mw']} "
            f"cov={r['sim_coverage_pct']}% (pin={r['sim_matched_pins_pct']}% reg={r['sim_matched_regs_pct']}% comb={r['sim_matched_comb_pct']}%) "
            f"conf={r['confidence']}",
            flush=True,
        )
    return rows


def main():
    t0 = time.time()
    synth_json = json.loads((ROOT / "04_synth" / "all_synth_sta.json").read_text(encoding="utf-8"))
    fmax_by_name = {}
    for r in synth_json["runs"]:
        if r.get("status") == "OK":
            fmax_by_name[r["name"]] = (r.get("sta_100mhz") or {}).get("fmax_mhz")

    items = [
        {"cfg": "base_clean", "proj_dir": ROOT / "04_synth" / "base_clean_s1", "own_fmax": fmax_by_name.get("base_clean_s1", 50.0), "is_base": True},
        {"cfg": "v3_mc4",     "proj_dir": ROOT / "04_synth" / "v3_mc4_s1",     "own_fmax": fmax_by_name.get("v3_mc4_s1", 50.0),     "is_base": False},
        {"cfg": "v3_mc8",     "proj_dir": ROOT / "04_synth" / "v3_mc8_s1",     "own_fmax": fmax_by_name.get("v3_mc8_s1", 50.0),     "is_base": False},
        {"cfg": "v3_mc16",    "proj_dir": ROOT / "04_synth" / "v3_mc16_s1",    "own_fmax": fmax_by_name.get("v3_mc16_s1", 50.0),    "is_base": False},
        {"cfg": "v7_mc4",     "proj_dir": ROOT / "04_synth" / "v7_mc4_s1",     "own_fmax": fmax_by_name.get("v7_mc4_s1", 50.0),     "is_base": False},
        {"cfg": "v7_mc8",     "proj_dir": ROOT / "04_synth" / "v7_mc8_s1",     "own_fmax": fmax_by_name.get("v7_mc8_s1", 50.0),     "is_base": False},
        {"cfg": "v7_mc16",    "proj_dir": ROOT / "04_synth" / "v7_mc16_s1",    "own_fmax": fmax_by_name.get("v7_mc16_s1", 50.0),    "is_base": False},
    ]

    all_rows = []
    # Run 2 different project directories in parallel safely
    with ThreadPoolExecutor(max_workers=2) as pool:
        for res_list in pool.map(run_config_power, items):
            all_rows.extend(res_list)

    (ROOT / "07_power" / "power_all_results.json").write_text(
        json.dumps({"elapsed_s": round(time.time() - t0, 2), "runs": all_rows}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    fields = [
        "cfg", "exp_class", "workload", "tag", "mode", "freq_mhz", "voltage_mv", "temp_c",
        "toggle_rate", "total_mw", "core_dyn_mw", "core_static_mw", "io_mw",
        "clk_mw", "comb_mw", "reg_mw", "ram_mw", "dsp_mw", "routing_mw",
        "sim_coverage_pct", "sim_matched_total", "sim_matched_pins_pct",
        "sim_matched_regs_pct", "sim_matched_comb_pct", "unmatched_vectorless_cnt",
        "vcd_unknown_pct", "vcd_toggle_pct", "confidence", "rc", "elapsed_s", "vcd",
    ]
    with (ROOT / "07_power" / "power_all_results.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(all_rows)

    print(f"\n[DONE] Step 5 completed {len(all_rows)} PowerPlay runs in {time.time()-t0:.1f}s.", flush=True)


if __name__ == "__main__":
    main()
