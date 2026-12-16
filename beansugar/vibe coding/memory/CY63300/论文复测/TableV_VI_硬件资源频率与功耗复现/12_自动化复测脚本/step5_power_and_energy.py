import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import qflow

ROOT = Path(r"D:\project\RISCV-63300\_analysis\t56_hw_eval")


def main():
    t0 = time.time()
    cores_json = json.loads((ROOT / "06_t6_cores/t6_cores_100mhz.json").read_text(encoding="utf-8"))
    fmax_map = {r["run_name"]: r["fmax_mhz"] for r in cores_json["runs"] if r.get("fmax_mhz")}
    reg_json = json.loads((ROOT / "logs/reg/regression_results.json").read_text(encoding="utf-8"))

    # Parse exact cycle counts from regression results for same-task energy computation
    cyc_map = {}
    for r in reg_json:
        s = r["summary"]
        if "pass=1" in s:
            import re
            m = re.search(r"csr_cyc=(\d+)", s)
            if m:
                cyc_map[(r["ver"], r["wl"])] = int(m.group(1))

    targets = [
        ("base_clean",  ROOT / "06_t6_cores/c01_base_clean"),
        ("base_v3flag", ROOT / "06_t6_cores/c02_base_v3flag"),
        ("v3",          ROOT / "06_t6_cores/c06_v3"),
        ("v7",          ROOT / "06_t6_cores/c08_v7"),
    ]
    run_key = {"base_clean": "c01_base_clean", "base_v3flag": "c02_base_v3flag", "v3": "c06_v3", "v7": "c08_v7"}

    results = []
    # Class 1 (Vectorless @ 50 MHz common + @ own Fmax + @ 100 MHz nominal)
    # Class 2 (Fixed Toggle Rate 12.5% and 25.0% @ 50 MHz common, 1100 mV)
    # Class 3 (Real VCD-driven activity @ 50 MHz common for base_clean, v3, v7 across 4 workloads!)
    for ver, pdir in targets:
        own_fmax = fmax_map.get(run_key[ver], 50.0)
        print(f"\n--- PowerPlay: {ver} (own Fmax={own_fmax} MHz) ---", flush=True)

        # Class 1: Vectorless
        for tag, fmhz in [("c1_vec_50m", 50.0), ("c1_vec_fmax", own_fmax), ("c1_vec_100m", 100.0)]:
            r = qflow.run_powerplay(pdir, tag, mode="vectorless", freq_mhz=fmhz)
            r["ver"] = ver
            r["class"] = "Class1_Vectorless"
            results.append(r)
            print(f"  [{tag:14s} @ {fmhz:5.2f}MHz] total={r['total_mw']} mW (dyn={r['core_dyn_mw']}, stat={r['core_static_mw']}, io={r['io_mw']}) conf={r['confidence']}", flush=True)

        # Class 2: Fixed Toggle Rate @ 50 MHz
        for tr in (12.5, 25.0):
            tag = f"c2_fix_{str(tr).replace('.','p')}_50m"
            r = qflow.run_powerplay(pdir, tag, mode="fixed", toggle_rate=tr, freq_mhz=50.0)
            r["ver"] = ver
            r["class"] = f"Class2_Fixed_{tr}pct"
            results.append(r)
            print(f"  [{tag:14s} @ 50.00MHz] total={r['total_mw']} mW (dyn={r['core_dyn_mw']}, stat={r['core_static_mw']}, io={r['io_mw']}) conf={r['confidence']}", flush=True)

        # Class 3: Real VCD Workload Activity @ 50 MHz (for base_clean, v3, v7)
        if ver in ("base_clean", "v3", "v7"):
            is_base = (ver == "base_clean")
            wls = [
                ("crc32",  "crc32"),
                ("aes128", "aes128"),
                ("hat",    "hat_base" if is_base else "hat_sehtag"),
                ("mc",     "mc_base"  if is_base else "mc_sehtag"),
            ]
            for wl_lbl, wl_file in wls:
                vcd_p = ROOT / "vcd" / f"{ver}_{wl_file}.vcd"
                if not vcd_p.exists():
                    continue
                tag = f"c3_vcd_{wl_lbl}_50m"
                r = qflow.run_powerplay(pdir, tag, mode="vcd", vcd_path=vcd_p, freq_mhz=50.0)
                r["ver"] = ver
                r["workload"] = wl_lbl
                r["class"] = "Class3_VCD"
                cyc = cyc_map.get((ver, wl_file))
                r["exec_cycles"] = cyc
                if cyc and r["total_mw"] is not None:
                    t_sec = cyc / (50.0e6)
                    r["exec_time_us"] = round(t_sec * 1e6, 3)
                    r["total_energy_uj"] = round((r["total_mw"] / 1000.0) * t_sec * 1e6, 4)
                    if r["core_dyn_mw"] is not None:
                        r["dyn_energy_uj"] = round((r["core_dyn_mw"] / 1000.0) * t_sec * 1e6, 4)
                results.append(r)
                print(f"  [{tag:14s} @ 50.00MHz] total={r['total_mw']} mW (dyn={r['core_dyn_mw']}) cov={r['sim_coverage_pct']}% conf={r['confidence']} cyc={cyc} E_tot={r.get('total_energy_uj')} uJ E_dyn={r.get('dyn_energy_uj')} uJ", flush=True)

        # Restore original 100 MHz SDC after power runs so project stays consistent
        (pdir / "q.sdc").write_text("create_clock -name clk -period 10.000 [get_ports {clk}]\nderive_clock_uncertainty\n", encoding="utf-8")

    out_dir = ROOT / "08_power"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "power_energy_results.json").write_text(
        json.dumps({"elapsed_s": round(time.time() - t0, 2), "runs": results}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"\n[DONE] PowerPlay finished in {time.time()-t0:.1f}s -> 08_power/power_energy_results.json")


if __name__ == "__main__":
    main()
