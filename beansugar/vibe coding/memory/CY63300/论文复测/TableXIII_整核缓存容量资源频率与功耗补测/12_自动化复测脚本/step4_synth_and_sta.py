import csv
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import qflow_t13 as qf

ROOT = Path(r"D:\project\RISCV-63300\_analysis\t13_fullcore_eval")


def core_vfiles(rtl_sub: str):
    d = ROOT / "02_rtl" / rtl_sub
    # Exclude ram.v / rib.v / combined.v (top is tinyriscv)
    return sorted([p for p in d.glob("*.v") if p.name not in ("defines.v", "ram.v", "rib.v", "combined.v")])


def build_one(job):
    name = job["name"]
    pdir = job["proj_dir"]
    t0 = time.time()
    res = qf.build_quartus_project(
        proj_dir=pdir,
        top_entity=job["top"],
        verilog_files=job["vfiles"],
        include_dirs=[job["inc_dir"]],
        macros=job["macros"],
        period_ns=10.0,
        virtual_ports=job["vports"],
        seed=job["seed"],
        effort="fast",
        run_extra_sta_50_fmax=(job["seed"] == 1 and job["kind"] == "core"),
    )
    res["name"] = name
    res["kind"] = job["kind"]
    res["arch"] = job["arch"]
    res["cap"] = job["cap"]
    res["pol"] = job["pol"]
    sta100 = res.get("sta_100mhz") or {}
    print(
        f"  [{job['kind']:7s}] {name:18s} s={job['seed']:2d} -> {res['status']} "
        f"ALM={res.get('alm')} ALUT={res.get('comb_alut')} FF={res.get('ff')} "
        f"M10K={res.get('m10k')} Fmax={sta100.get('fmax_mhz')}MHz WNS={sta100.get('setup_wns_ns')}ns ({time.time()-t0:.1f}s)",
        flush=True,
    )
    return res


def extract_hier_summary(res):
    """Extract clean named entity metrics from exact project's fit_entities."""
    ents = res.get("fit_entities") or []
    wanted = {
        "top": "|tinyriscv",
        "hat": "mcu_memory_security:u_hat",
        "metacache": "metacache_t4:u_mc_t4",
        "mem_sec_handler": "memory_security_instruction_handler:u_mem_sec_handler",
        "bnbcache": "bnbcache:u_bnbcache",
        "ex": "ex:u_ex",
        "id": "id:u_id",
        "regs": "regs:u_regs",
        "csr_reg": "csr_reg:u_csr_reg",
        "tcu": "tcu:u_tcu",
        "seu": "seu:u_seu",
        "fnld": "fnld:u_fnld",
        "fnst": "fnst:u_fnst",
        "ldptr": "ldptr:u_ldptr",
        "div": "div:u_div",
        "clint": "clint:u_clint",
    }
    out = {}
    for key, pat in wanted.items():
        for row in ents:
            if row["entity"] == pat or row["entity"].endswith("|" + pat):
                out[key] = row
                break
    return out


def main():
    t0 = time.time()
    synth_dir = ROOT / "04_synth"
    jobs = []

    # 1. BASE_CLEAN reference (Seed 1)
    jobs.append({
        "name": "base_clean_s1",
        "kind": "base",
        "arch": "BASE_CLEAN",
        "cap": 0,
        "pol": 0,
        "seed": 1,
        "top": "tinyriscv",
        "vfiles": core_vfiles("base_clean"),
        "inc_dir": ROOT / "02_rtl" / "base_clean",
        "macros": {},
        "vports": ["jtag_reg_data_o[*]"],
        "proj_dir": synth_dir / "base_clean_s1",
    })

    # 2. Main 18 Full-CPU builds: {V3, V7} x {CAP=4, 8, 16} x {Seed 1, 7, 42}
    for arch_low, arch_up in [("v3", "V3"), ("v7", "V7")]:
        vf = core_vfiles(arch_low)
        inc = ROOT / "02_rtl" / arch_low
        for cap in (4, 8, 16):
            for seed in (1, 7, 42):
                jobs.append({
                    "name": f"{arch_low}_mc{cap}_s{seed}",
                    "kind": "core",
                    "arch": arch_up,
                    "cap": cap,
                    "pol": 4,
                    "seed": seed,
                    "top": "tinyriscv",
                    "vfiles": vf,
                    "inc_dir": inc,
                    "macros": {
                        "CAP": cap, "POL": 4, "PIPE": 0, "FREE_PIPE": 1,
                        "HAT_ALLOC_MODE": 3, "HAT_MATCH_MODE": 2, "HAT_MATCH_WIDTH": 16,
                    },
                    "vports": ["jtag_reg_data_o[*]"],
                    "proj_dir": synth_dir / f"{arch_low}_mc{cap}_s{seed}",
                })

    # 3. Single-variable standalone MetaCache controls (for Section XIII error analysis ONLY — strictly separate from full-CPU!)
    mc_vf = [ROOT / "02_rtl" / "v3" / "metacache_t4.v"]
    mc_inc = ROOT / "02_rtl" / "v3"
    for cap, pol in [(4, 4), (8, 4), (16, 4), (8, 3)]:
        jobs.append({
            "name": f"standalone_mc{cap}_p{pol}",
            "kind": "mod",
            "arch": "MC_ONLY",
            "cap": cap,
            "pol": pol,
            "seed": 1,
            "top": "metacache_t4",
            "vfiles": mc_vf,
            "inc_dir": mc_inc,
            "macros": {"CAP": cap, "POL": pol, "PIPE": 0},
            "vports": ["*"],
            "proj_dir": synth_dir / f"standalone_mc{cap}_p{pol}",
        })

    print(f"[SYNTH] Launching {len(jobs)} Quartus Map+Fit+STA builds (workers=2)...", flush=True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(build_one, jobs))

    # Save full raw JSON
    (ROOT / "04_synth" / "all_synth_sta.json").write_text(
        json.dumps({"elapsed_s": round(time.time() - t0, 2), "runs": results}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    # Save concise CSVs for Table 2 (cores), Table 3 (hier), Table 4 (STA)
    sta_rows = []
    hier_all = {}
    for r in results:
        s100 = r.get("sta_100mhz") or {}
        cp = s100.get("critical_path") or {}
        sta_rows.append({
            "name": r["name"], "kind": r["kind"], "arch": r["arch"], "cap": r["cap"],
            "pol": r["pol"], "seed": r["seed"], "status": r["status"],
            "alm": r.get("alm"), "comb_alut": r.get("comb_alut"), "ff": r.get("ff"),
            "m10k": r.get("m10k"), "bram_bits": r.get("bram_bits"), "dsp": r.get("dsp"),
            "alm_util_pct": r.get("alm_util_pct"),
            "fmax_mhz": s100.get("fmax_mhz"),
            "wns_100_ns": s100.get("setup_wns_ns"), "tns_100_ns": s100.get("setup_tns_ns"),
            "hold_wns_ns": s100.get("hold_wns_ns"), "hold_tns_ns": s100.get("hold_tns_ns"),
            "met_100": s100.get("timing_met"),
            "met_50": (r.get("sta_50mhz") or {}).get("timing_met"),
            "wns_50_ns": (r.get("sta_50mhz") or {}).get("setup_wns_ns"),
            "from_node": cp.get("from_node", ""), "to_node": cp.get("to_node", ""),
            "logic_delay_ns": cp.get("logic_delay_ns"), "routing_delay_ns": cp.get("routing_delay_ns"),
            "logic_levels": cp.get("logic_levels_combout"),
            "ucp_in": s100.get("unconstrained_in"), "ucp_out": s100.get("unconstrained_out"),
            "warn_latch": r.get("warnings_latch"), "warn_loop": r.get("warnings_comb_loop"),
            "warn_multidrv": r.get("warnings_multi_driver"),
        })
        if r["kind"] in ("core", "base") and r["seed"] == 1:
            hier_all[r["name"]] = extract_hier_summary(r)

    with (ROOT / "06_sta" / "sta_all_18plus.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(sta_rows[0].keys()))
        w.writeheader(); w.writerows(sta_rows)

    (ROOT / "05_hier" / "hier_entities_seed1.json").write_text(
        json.dumps(hier_all, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"\n[DONE] Step 4 finished {len(results)} builds in {time.time()-t0:.1f}s.", flush=True)


if __name__ == "__main__":
    main()
