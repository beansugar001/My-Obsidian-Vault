import concurrent.futures as cf
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import qflow

ROOT = Path(r"D:\project\RISCV-63300\_analysis\t56_hw_eval")

V3_MACROS = dict(CAP=8, POL=4, PIPE=0, FREE_PIPE=1, HAT_ALLOC_MODE=3, HAT_MATCH_MODE=2, HAT_MATCH_WIDTH=16)


def core_files(rdir: Path):
    return [p for p in sorted(rdir.glob("*.v")) if p.name not in ("defines.v", "combined.v", "ram.v", "rib.v")]


def soc_files(rdir: Path):
    return [ROOT / "rtl/soc/soc_top.v"] + [p for p in sorted(rdir.glob("*.v")) if p.name not in ("defines.v", "combined.v", "ram.v")]


def run_job(spec):
    out_sub, name, top, vfiles, inc_dirs, macros, period_ns, vports, seed, effort, extra_qsf = spec
    proj = ROOT / out_sub / name
    res = qflow.build_quartus_project(
        proj_dir=proj,
        top_entity=top,
        verilog_files=vfiles,
        include_dirs=inc_dirs,
        macros=macros,
        period_ns=period_ns,
        virtual_ports=vports,
        seed=seed,
        effort=effort,
        extra_qsf=extra_qsf,
    )
    res["run_name"] = name
    res["group"] = out_sub
    res["seed"] = seed
    res["effort"] = effort
    cp = res.get("critical_path", {})
    print(f"[{out_sub:12s} | {name:20s}] {res['status']:8s} ALM={str(res.get('alm')):>6s} FF={str(res.get('ff')):>5s} "
          f"M10K={str(res.get('m10k')):>3s} BRAM={str(res.get('bram_bits')):>7s} DSP={str(res.get('dsp')):>2s} "
          f"Fmax={str(res.get('fmax_mhz')):>6s} MHz WNS={str(res.get('setup_wns_ns')):>7s} ({res['timings']})", flush=True)
    return res


def run_batch(label, specs, out_json: Path, workers=4):
    t0 = time.time()
    print(f"\n=== {label}: {len(specs)} Quartus P&R jobs ({workers} workers) ===", flush=True)
    results = []
    with cf.ThreadPoolExecutor(max_workers=workers) as ex:
        for res in ex.map(run_job, specs):
            results.append(res)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps({"elapsed_s": round(time.time() - t0, 2), "runs": results}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[DONE] {label} in {time.time()-t0:.1f}s -> {out_json}", flush=True)
    return results


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"
    cpu_vp = ["jtag_reg_data_o[*]"]

    r_bc = ROOT / "rtl/base_clean"
    r_bv = ROOT / "rtl/base_v3flag"
    r_or = ROOT / "rtl/orig"
    r_oo = ROOT / "rtl/orig_on"
    r_v2 = ROOT / "rtl/v2"
    r_v3 = ROOT / "rtl/v3"
    r_v6 = ROOT / "rtl/v6"
    r_v7 = ROOT / "rtl/v7"

    if mode in ("all", "cores"):
        # Batch A: All 8 Core Versions @ 100 MHz (10.0 ns), Seed=1, effort=fast
        sv_opt = ['set_global_assignment -name VERILOG_INPUT_VERSION SYSTEMVERILOG_2005']
        specs_a = [
            ("06_t6_cores", "c01_base_clean",  "tinyriscv", core_files(r_bc), [r_bc], {},                               10.0, cpu_vp, 1, "fast", None),
            ("06_t6_cores", "c02_base_v3flag", "tinyriscv", core_files(r_bv), [r_bv], {**V3_MACROS, "BASE_MODE": None}, 10.0, cpu_vp, 1, "fast", None),
            ("06_t6_cores", "c03_orig",        "tinyriscv", core_files(r_or), [r_or], {},                               10.0, cpu_vp, 1, "fast", sv_opt),
            ("06_t6_cores", "c04_orig_on",     "tinyriscv", core_files(r_oo), [r_oo], {},                               10.0, cpu_vp, 1, "fast", sv_opt),
            ("06_t6_cores", "c05_v2",          "tinyriscv", core_files(r_v2), [r_v2], V3_MACROS,                        10.0, cpu_vp, 1, "fast", None),
            ("06_t6_cores", "c06_v3",          "tinyriscv", core_files(r_v3), [r_v3], V3_MACROS,                        10.0, cpu_vp, 1, "fast", None),
            ("06_t6_cores", "c07_v6",          "tinyriscv", core_files(r_v6), [r_v6], V3_MACROS,                        10.0, cpu_vp, 1, "fast", None),
            ("06_t6_cores", "c08_v7",          "tinyriscv", core_files(r_v7), [r_v7], V3_MACROS,                        10.0, cpu_vp, 1, "fast", None),
        ]
        run_batch("Batch A: 8 Core Versions @ 100 MHz", specs_a, ROOT / "06_t6_cores/t6_cores_100mhz.json", workers=4)

    if mode in ("all", "sta"):
        # Batch B: Multi-Clock Constraint Sweep + Multi-Seed Repeatability (Seeds 7, 42)
        specs_b = []
        # Multi-clock for base_clean (50, 75, 90, 104, 118 MHz), v3 & v7 (50, 75, 104 MHz)
        for mhz in (50, 75, 90, 104, 118):
            specs_b.append(("07_sta_sweep", f"clk_base_clean_{mhz}m", "tinyriscv", core_files(r_bc), [r_bc], {}, 1000.0/mhz, cpu_vp, 1, "fast", None))
        for mhz in (50, 75, 104):
            specs_b.append(("07_sta_sweep", f"clk_v3_{mhz}m", "tinyriscv", core_files(r_v3), [r_v3], V3_MACROS, 1000.0/mhz, cpu_vp, 1, "fast", None))
            specs_b.append(("07_sta_sweep", f"clk_v7_{mhz}m", "tinyriscv", core_files(r_v7), [r_v7], V3_MACROS, 1000.0/mhz, cpu_vp, 1, "fast", None))
        # Multi-seed @ 100 MHz (seeds 7 & 42; seed 1 already in Batch A)
        for sd in (7, 42):
            specs_b.append(("07_sta_sweep", f"seed_base_clean_s{sd}", "tinyriscv", core_files(r_bc), [r_bc], {}, 10.0, cpu_vp, sd, "fast", None))
            specs_b.append(("07_sta_sweep", f"seed_v3_s{sd}", "tinyriscv", core_files(r_v3), [r_v3], V3_MACROS, 10.0, cpu_vp, sd, "fast", None))
            specs_b.append(("07_sta_sweep", f"seed_v7_s{sd}", "tinyriscv", core_files(r_v7), [r_v7], V3_MACROS, 10.0, cpu_vp, sd, "fast", None))
        run_batch("Batch B: Multi-Clock & Multi-Seed STA", specs_b, ROOT / "07_sta_sweep/sta_sweep_results.json", workers=4)

    if mode in ("all", "ablation"):
        # Batch C: Single-Variable Ablations (Whole-System SoC, BRAM OFF vs ON, Effort=standard, Speed Opt)
        specs_c = [
            ("09_ablation", "a01_soc_base_clean", "soc_top",   soc_files(r_bc),  [r_bc], {},        10.0, [],     1, "fast", None),
            ("09_ablation", "a02_soc_v3",         "soc_top",   soc_files(r_v3),  [r_v3], V3_MACROS, 10.0, [],     1, "fast", None),
            ("09_ablation", "a03_soc_v7",         "soc_top",   soc_files(r_v7),  [r_v7], V3_MACROS, 10.0, [],     1, "fast", None),
            ("09_ablation", "a04_v7_std_effort",  "tinyriscv", core_files(r_v7), [r_v7], V3_MACROS, 10.0, cpu_vp, 1, "standard", None),
            ("09_ablation", "a05_v7_speed_opt",   "tinyriscv", core_files(r_v7), [r_v7], V3_MACROS, 10.0, cpu_vp, 1, "fast",
             ['set_global_assignment -name CYCLONEII_OPTIMIZATION_TECHNIQUE SPEED',
              'set_global_assignment -name PHYSICAL_SYNTHESIS_COMBO_LOGIC ON']),
            ("09_ablation", "a06_v3_no_bram_hat", "tinyriscv", core_files(r_v3), [r_v3], V3_MACROS, 10.0, cpu_vp, 1, "fast",
             ['set_global_assignment -name AUTO_RAM_RECOGNITION OFF']),
        ]
        run_batch("Batch C: Single-Variable Ablations", specs_c, ROOT / "09_ablation/ablation_results.json", workers=4)


if __name__ == "__main__":
    main()
