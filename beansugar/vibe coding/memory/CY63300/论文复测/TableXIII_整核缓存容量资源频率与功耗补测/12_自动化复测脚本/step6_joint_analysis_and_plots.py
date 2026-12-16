import csv
import json
import math
import statistics
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

ROOT = Path(r"D:\project\RISCV-63300\_analysis\t13_fullcore_eval")


def write_csv(path: Path, rows: list):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        return
    keys = list(rows[0].keys())
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def main():
    paper = json.loads((ROOT / "00_paper" / "paper_table13_audit.json").read_text(encoding="utf-8"))
    reg_bench = json.loads((ROOT / "03_reg" / "reg_bench_results.json").read_text(encoding="utf-8"))
    t14_cpu24 = json.loads((ROOT / "03_reg" / "t14_cpu24_results.json").read_text(encoding="utf-8"))
    synth_all = json.loads((ROOT / "04_synth" / "all_synth_sta.json").read_text(encoding="utf-8"))
    hier_s1   = json.loads((ROOT / "05_hier" / "hier_entities_seed1.json").read_text(encoding="utf-8"))
    pow_all   = json.loads((ROOT / "07_power" / "power_all_results.json").read_text(encoding="utf-8"))
    gate_pow  = json.loads((ROOT / "07_power" / "gate_level_msim" / "gate_msim_summary.json").read_text(encoding="utf-8"))
    gate_by_cfg = {g["cfg"]: g for g in gate_pow if g.get("status") == "OK"}

    # Also read refreshed sta_all_18plus.csv
    sta_rows = []
    with (ROOT / "06_sta" / "sta_all_18plus.csv").open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            sta_rows.append(row)
    sta_by_name = {r["name"]: r for r in sta_rows}

    # --- TABLE 1: Paper Table XIII Recalculation ---
    t1_rows = []
    p_entries = paper["paper_table_xiii"]
    for i, item in enumerate(p_entries):
        prev = p_entries[i - 1] if i > 0 else None
        dlut = item["lut"] - prev["lut"] if prev else 0
        dff  = item["ff"] - prev["ff"] if prev else 0
        dpow = round((item["power_w"] - prev["power_w"]) * 1000, 2) if prev else 0.0
        dn   = item["mc_entries"] - prev["mc_entries"] if prev else 0
        t1_rows.append({
            "mc_entries": item["mc_entries"],
            "lut": item["lut"],
            "ff": item["ff"],
            "power_w": item["power_w"],
            "delta_lut_prev": dlut,
            "lut_growth_prev_pct": round(dlut / prev["lut"] * 100, 2) if prev else 0.0,
            "lut_per_entry_prev": round(dlut / dn, 2) if dn else 0.0,
            "delta_ff_prev": dff,
            "ff_growth_prev_pct": round(dff / prev["ff"] * 100, 2) if prev else 0.0,
            "ff_per_entry_prev": round(dff / dn, 2) if dn else 0.0,
            "delta_pow_mw_prev": dpow,
            "pow_growth_prev_pct": round(dpow / (prev["power_w"] * 1000) * 100, 2) if prev else 0.0,
            "pow_mw_per_entry_prev": round(dpow / dn, 3) if dn else 0.0,
        })
    write_csv(ROOT / "00_paper" / "table1_paper_recalc.csv", t1_rows)

    # --- Regression pass map ---
    reg_pass_map = {}
    for cfg in ["base_clean", "v3_mc4", "v3_mc8", "v3_mc16", "v7_mc4", "v7_mc8", "v7_mc16"]:
        rb = [r for r in reg_bench if r["cfg"] == cfg]
        rt = [r for r in t14_cpu24 if r["cfg"] == cfg]
        reg_pass_map[cfg] = f"Bench {sum(r['pass'] for r in rb)}/{len(rb)}" + (f" + T14 {sum(r['pass'] for r in rt)}/{len(rt)}" if rt else "")

    # --- TABLE 2: Full-CPU Resources (Seed 1 + 3-seed mean) & Deltas ---
    t2_rows = []
    seed_stats = []
    core_cfgs = [
        ("BASE_CLEAN", 0,  "base_clean", [1]),
        ("V3",         4,  "v3_mc4",     [1, 7, 42]),
        ("V3",         8,  "v3_mc8",     [1, 7, 42]),
        ("V3",         16, "v3_mc16",    [1, 7, 42]),
        ("V7",         4,  "v7_mc4",     [1, 7, 42]),
        ("V7",         8,  "v7_mc8",     [1, 7, 42]),
        ("V7",         16, "v7_mc16",    [1, 7, 42]),
    ]
    core_s1_map = {}
    for arch, cap, cfg, seeds in core_cfgs:
        s1 = sta_by_name[f"{cfg}_s1"]
        core_s1_map[cfg] = s1
        alms = [int(sta_by_name[f"{cfg}_s{s}"]["alm"]) for s in seeds]
        ffs  = [int(sta_by_name[f"{cfg}_s{s}"]["ff"]) for s in seeds]
        fmaxs = [float(sta_by_name[f"{cfg}_s{s}"]["fmax_mhz"]) for s in seeds]
        t2_rows.append({
            "arch": arch, "cfg": cfg, "cap": cap,
            "alm_s1": int(s1["alm"]), "alm_mean_3s": round(statistics.mean(alms), 2),
            "comb_alut_s1": int(s1["comb_alut"]),
            "ff_s1": int(s1["ff"]), "ff_mean_3s": round(statistics.mean(ffs), 2),
            "m10k": int(s1["m10k"]), "dsp": int(s1["dsp"]),
            "bram_bits": int(s1["bram_bits"]), "alm_util_pct": s1["alm_util_pct"],
            "fmax_s1_mhz": float(s1["fmax_mhz"]),
            "fmax_mean_mhz": round(statistics.mean(fmaxs), 2),
            "fmax_min_mhz": round(min(fmaxs), 2),
            "fmax_max_mhz": round(max(fmaxs), 2),
            "fmax_std_mhz": round(statistics.stdev(fmaxs), 2) if len(fmaxs) > 1 else 0.0,
            "regression": reg_pass_map[cfg],
        })
        seed_stats.append({
            "arch": arch, "cfg": cfg, "cap": cap, "n_seeds": len(seeds),
            "fmax_mean": round(statistics.mean(fmaxs), 2),
            "fmax_min": round(min(fmaxs), 2),
            "fmax_max": round(max(fmaxs), 2),
            "fmax_std": round(statistics.stdev(fmaxs), 2) if len(fmaxs) > 1 else 0.0,
            "alm_mean": round(statistics.mean(alms), 2),
            "alm_std": round(statistics.stdev(alms), 2) if len(alms) > 1 else 0.0,
            "ff_mean": round(statistics.mean(ffs), 2),
            "ff_std": round(statistics.stdev(ffs), 2) if len(ffs) > 1 else 0.0,
        })
    write_csv(ROOT / "04_synth" / "table2_fullcore_resources.csv", t2_rows)
    write_csv(ROOT / "06_sta" / "sta_seed_stats.csv", seed_stats)

    # --- Resource Delta & Per-Entry Cost Table (Full-Core + Hierarchical MC + Standalone MC) ---
    delta_rows = []
    for arch_low, arch_up in [("v3", "V3"), ("v7", "V7")]:
        for c_a, c_b in [(4, 8), (8, 16), (4, 16)]:
            ra = core_s1_map[f"{arch_low}_mc{c_a}"]
            rb = core_s1_map[f"{arch_low}_mc{c_b}"]
            ha = hier_s1[f"{arch_low}_mc{c_a}_s1"]["metacache"]
            hb = hier_s1[f"{arch_low}_mc{c_b}_s1"]["metacache"]
            dn = c_b - c_a
            dalm = int(rb["alm"]) - int(ra["alm"])
            dalut = int(rb["comb_alut"]) - int(ra["comb_alut"])
            dff = int(rb["ff"]) - int(ra["ff"])
            h_dalm = round(hb["alm_inc"] - ha["alm_inc"], 1)
            h_dalut = round(hb["comb_alut_inc"] - ha["comb_alut_inc"], 1)
            h_dff = round(hb["ff_inc"] - ha["ff_inc"], 1)
            delta_rows.append({
                "arch": arch_up, "transition": f"{c_a}->{c_b}", "delta_entries": dn,
                "core_delta_alm": dalm, "core_alm_growth_pct": round(dalm / int(ra["alm"]) * 100, 2),
                "core_alm_per_entry": round(dalm / dn, 2),
                "core_delta_alut": dalut, "core_alut_growth_pct": round(dalut / int(ra["comb_alut"]) * 100, 2),
                "core_alut_per_entry": round(dalut / dn, 2),
                "core_delta_ff": dff, "core_ff_growth_pct": round(dff / int(ra["ff"]) * 100, 2),
                "core_ff_per_entry": round(dff / dn, 2),
                "hier_mc_delta_alm": h_dalm, "hier_mc_alm_per_entry": round(h_dalm / dn, 2),
                "hier_mc_delta_alut": h_dalut, "hier_mc_alut_per_entry": round(h_dalut / dn, 2),
                "hier_mc_delta_ff": h_dff, "hier_mc_ff_per_entry": round(h_dff / dn, 2),
            })
    write_csv(ROOT / "05_hier" / "resource_deltas_and_per_entry.csv", delta_rows)

    # --- TABLE 3: Hierarchical MetaCache & Other Modules Breakdown (Seed 1) ---
    t3_rows = []
    for arch_low, arch_up in [("v3", "V3"), ("v7", "V7")]:
        for cap in (4, 8, 16):
            key = f"{arch_low}_mc{cap}_s1"
            h = hier_s1[key]
            top = h["top"]
            mc  = h["metacache"]
            hat = h["hat"]
            bnb = h["bnbcache"]
            ex  = h["ex"]
            regs = h["regs"]
            other_alm = round(top["alm_inc"] - mc["alm_inc"] - hat["alm_inc"], 1)
            other_ff  = round(top["ff_inc"]  - mc["ff_inc"]  - hat["ff_inc"], 1)
            t3_rows.append({
                "arch": arch_up, "cap": cap, "scope": "FullCore_Hier",
                "core_alm": top["alm_inc"], "core_ff": int(top["ff_inc"]),
                "mc_alm": mc["alm_inc"], "mc_alut": int(mc["comb_alut_inc"]), "mc_ff": int(mc["ff_inc"]),
                "hat_alm": hat["alm_inc"], "hat_ff": int(hat["ff_inc"]), "hat_m10k": hat["m10k"],
                "bnb_alm": bnb["alm_inc"], "bnb_ff": int(bnb["ff_inc"]),
                "ex_alm": ex["alm_inc"], "regs_ff": int(regs["ff_inc"]),
                "other_alm": other_alm, "other_ff": int(other_ff),
                "mc_alm_per_entry": round(mc["alm_inc"] / cap, 2),
                "mc_ff_per_entry": round(mc["ff_inc"] / cap, 2),
            })
    # Append Standalone MC_ONLY rows cleanly tagged as Standalone_Module (NOT mixed with full-core!)
    for cap, pol in [(4, 4), (8, 4), (16, 4), (8, 3)]:
        s = sta_by_name[f"standalone_mc{cap}_p{pol}"]
        t3_rows.append({
            "arch": f"MC_ONLY_P{pol}", "cap": cap, "scope": "Standalone_Module",
            "core_alm": None, "core_ff": None,
            "mc_alm": int(s["alm"]), "mc_alut": int(s["comb_alut"]), "mc_ff": int(s["ff"]),
            "hat_alm": 0, "hat_ff": 0, "hat_m10k": 0,
            "bnb_alm": 0, "bnb_ff": 0, "ex_alm": 0, "regs_ff": 0,
            "other_alm": 0, "other_ff": 0,
            "mc_alm_per_entry": round(int(s["alm"]) / cap, 2),
            "mc_ff_per_entry": round(int(s["ff"]) / cap, 2),
        })
    write_csv(ROOT / "05_hier" / "table3_hier_metacache.csv", t3_rows)

    # --- TABLE 5: Power Comparison & Power Deltas (81 RTL/Vec/Fix + 6 High-Confidence Post-Fit Gate-Level VCD) ---
    pow_runs = pow_all["runs"]
    pow_idx = {(r["cfg"], r["tag"]): r for r in pow_runs}
    t5_rows = [
        {
            "cfg": r["cfg"], "exp_class": r["exp_class"], "workload": r["workload"],
            "freq_mhz": r["freq_mhz"], "toggle_rate": r.get("toggle_rate"),
            "core_dyn_mw": r["core_dyn_mw"], "core_static_mw": r["core_static_mw"],
            "io_mw": r["io_mw"], "total_mw": r["total_mw"],
            "comb_mw": r.get("comb_mw"), "reg_mw": r.get("reg_mw"),
            "ram_mw": r.get("ram_mw"), "routing_mw": r.get("routing_mw"),
            "mc_hier_mw": r.get("mc_hier_mw"),
            "sim_cov_pct": r["sim_coverage_pct"],
            "pin_cov_pct": r["sim_matched_pins_pct"],
            "reg_cov_pct": r["sim_matched_regs_pct"],
            "comb_cov_pct": r["sim_matched_comb_pct"],
            "confidence": r["confidence"],
        }
        for r in pow_runs
    ]
    for cfg in ["v3_mc4", "v3_mc8", "v3_mc16", "v7_mc4", "v7_mc8", "v7_mc16"]:
        if cfg in gate_by_cfg:
            gp = gate_by_cfg[cfg]["powerplay"]
            pow_idx[(cfg, "expC_gate_mc_50m")] = gp
            t5_rows.append({
                "cfg": cfg, "exp_class": "ExpC_GateLevel_VCD_HighConf", "workload": "mc_sehtag_gate",
                "freq_mhz": gp["freq_mhz"], "toggle_rate": None,
                "core_dyn_mw": gp["core_dyn_mw"], "core_static_mw": gp["core_static_mw"],
                "io_mw": gp["io_mw"], "total_mw": gp["total_mw"],
                "comb_mw": gp.get("comb_mw"), "reg_mw": gp.get("reg_mw"),
                "ram_mw": gp.get("ram_mw"), "routing_mw": gp.get("routing_mw"),
                "mc_hier_mw": gp.get("mc_hier_mw"),
                "sim_cov_pct": gp["sim_coverage_pct"],
                "pin_cov_pct": gp["sim_matched_pins_pct"],
                "reg_cov_pct": gp["sim_matched_regs_pct"],
                "comb_cov_pct": gp["sim_matched_comb_pct"],
                "confidence": gp["confidence"],
            })
    write_csv(ROOT / "07_power" / "table5_power_comparison.csv", t5_rows)

    # Power growth across 4 -> 8 -> 16 per architecture & power mode
    pow_delta_rows = []
    for arch_low, arch_up in [("v3", "V3"), ("v7", "V7")]:
        for tag, lbl in [
            ("expC_gate_mc_50m", "GateLevel_VCD_HighConf_50MHz"),
            ("expA_vec_50m", "Vectorless_50MHz"),
            ("expA_vec_45m", "Vectorless_45MHz"),
            ("expB_fix_12p5_50m", "Fixed_12.5pct_50MHz"),
            ("expB_fix_25p0_50m", "Fixed_25.0pct_50MHz"),
            ("expB_fix_12p5_45m", "Fixed_12.5pct_45MHz"),
            ("expB_fix_25p0_45m", "Fixed_25.0pct_45MHz"),
            ("expC_vcd_crc32_50m", "VCD_CRC32_50MHz"),
            ("expC_vcd_aes128_50m", "VCD_AES128_50MHz"),
            ("expC_vcd_round_50m", "VCD_round_50MHz"),
            ("expC_vcd_pairs_50m", "VCD_pairs_50MHz"),
            ("expC_vcd_shuffle_50m", "VCD_shuffle_50MHz"),
        ]:
            p4  = pow_idx[(f"{arch_low}_mc4", tag)]
            p8  = pow_idx[(f"{arch_low}_mc8", tag)]
            p16 = pow_idx[(f"{arch_low}_mc16", tag)]
            for a_n, b_n, pa, pb in [(4, 8, p4, p8), (8, 16, p8, p16), (4, 16, p4, p16)]:
                dn = b_n - a_n
                dtot = round(pb["total_mw"] - pa["total_mw"], 2)
                ddyn = round(pb["core_dyn_mw"] - pa["core_dyn_mw"], 2)
                pow_delta_rows.append({
                    "arch": arch_up, "mode": lbl, "transition": f"{a_n}->{b_n}",
                    "tot_a_mw": pa["total_mw"], "tot_b_mw": pb["total_mw"],
                    "delta_tot_mw": dtot, "tot_growth_pct": round(dtot / pa["total_mw"] * 100, 2),
                    "tot_mw_per_entry": round(dtot / dn, 3),
                    "dyn_a_mw": pa["core_dyn_mw"], "dyn_b_mw": pb["core_dyn_mw"],
                    "delta_dyn_mw": ddyn, "dyn_growth_pct": round(ddyn / pa["core_dyn_mw"] * 100, 2),
                    "dyn_mw_per_entry": round(ddyn / dn, 3),
                })
    write_csv(ROOT / "07_power" / "power_deltas_4_8_16.csv", pow_delta_rows)

    # --- TABLE 6: Joint Resource-Performance-Energy Analysis (Table XIII + Table XIV) ---
    t14_map = {(r["cfg"], r["order"]): r for r in t14_cpu24}
    reg_map = {(r["cfg"], r["wl"]): r for r in reg_bench}
    t6_rows = []
    # Part A: Table XIV WS16 orders (round, pairs, shuffle) at 50 MHz (exact VCD power + Fixed 12.5% power) and own Fmax (runtime/throughput ONLY!)
    for arch_low, arch_up in [("v3", "V3"), ("v7", "V7")]:
        for order in ["round", "pairs", "shuffle"]:
            for cap in (4, 8, 16):
                cfg = f"{arch_low}_mc{cap}"
                perf = t14_map[(cfg, order)]
                core = core_s1_map[cfg]
                alm = int(core["alm"])
                fmax_s1 = float(core["fmax_mhz"])
                pvcd = pow_idx[(cfg, f"expC_vcd_{order}_50m")]
                pfix = pow_idx[(cfg, "expB_fix_12p5_50m")]
                pvec = pow_idx[(cfg, "expA_vec_50m")]

                n_ops = perf["n_ops"]  # 10,080
                meas_cyc = perf["meas_cyc"]
                net_cyc = perf["net_cyc"]
                # Same-window runtime at 50 MHz (formal measured window = meas_cyc; net workload = net_cyc)
                t_meas_50_us = meas_cyc / 50.0  # us (since cycles / 50e6 * 1e6)
                t_net_50_us  = net_cyc / 50.0
                # Energy using config-specific VCD power @ 50 MHz: E (uJ) = P (mW) * t (us) / 1000
                e_tot_vcd_uj = pvcd["total_mw"] * t_meas_50_us / 1000.0
                e_dyn_vcd_uj = pvcd["core_dyn_mw"] * t_meas_50_us / 1000.0
                e_tot_fix_uj = pfix["total_mw"] * t_meas_50_us / 1000.0
                e_dyn_fix_uj = pfix["core_dyn_mw"] * t_meas_50_us / 1000.0
                # Per-access energy (nJ/access) = uJ * 1000 / n_ops
                nj_acc_vcd_tot = e_tot_vcd_uj * 1000.0 / n_ops
                nj_acc_vcd_dyn = e_dyn_vcd_uj * 1000.0 / n_ops
                nj_acc_fix_tot = e_tot_fix_uj * 1000.0 / n_ops
                # Effective throughput & throughput per ALM @ 50 MHz
                ops_per_s_50 = n_ops / (t_meas_50_us * 1e-6)
                ops_per_s_per_alm_50 = ops_per_s_50 / alm
                # Own Fmax runtime & throughput per ALM ONLY (NO fabricated VCD energy at own Fmax!)
                t_meas_fmax_us = meas_cyc / fmax_s1
                ops_per_s_fmax = n_ops / (t_meas_fmax_us * 1e-6)
                ops_per_s_per_alm_fmax = ops_per_s_fmax / alm

                t6_rows.append({
                    "arch": arch_up, "cap": cap, "order": order,
                    "alm": alm, "ff": int(core["ff"]), "fmax_s1_mhz": fmax_s1,
                    "hit_pct": perf["hit_pct"], "miss_cnt": perf["miss"],
                    "avg_net_cyc": perf["avg_net_cyc"],
                    "miss_extra_cyc": perf["miss"] * 4,
                    "meas_cyc": meas_cyc, "net_cyc": net_cyc,
                    "runtime_50m_us": round(t_meas_50_us, 2),
                    "vcd_tot_mw_50m": pvcd["total_mw"], "vcd_dyn_mw_50m": pvcd["core_dyn_mw"],
                    "fix12p5_tot_mw_50m": pfix["total_mw"], "fix12p5_dyn_mw_50m": pfix["core_dyn_mw"],
                    "e_tot_vcd_uj": round(e_tot_vcd_uj, 3), "e_dyn_vcd_uj": round(e_dyn_vcd_uj, 3),
                    "nj_per_acc_vcd_tot": round(nj_acc_vcd_tot, 2),
                    "nj_per_acc_vcd_dyn": round(nj_acc_vcd_dyn, 2),
                    "e_tot_fix12p5_uj": round(e_tot_fix_uj, 3),
                    "nj_per_acc_fix12p5_tot": round(nj_acc_fix_tot, 2),
                    "ops_per_s_per_alm_50m": round(ops_per_s_per_alm_50, 1),
                    "runtime_fmax_us": round(t_meas_fmax_us, 2),
                    "ops_per_s_per_alm_fmax": round(ops_per_s_per_alm_fmax, 1),
                })
    write_csv(ROOT / "09_joint" / "table6_joint_perf_resource_energy.csv", t6_rows)

    # Also save CRC32 / AES128 / MC-bench joint summary for non-LDMeta workloads
    bench_joint = []
    for cfg in ["base_clean", "v3_mc4", "v3_mc8", "v3_mc16", "v7_mc4", "v7_mc8", "v7_mc16"]:
        core = core_s1_map[cfg]
        alm = int(core["alm"])
        fmax_s1 = float(core["fmax_mhz"])
        for wl in ["crc32", "aes128"]:
            rb = reg_map[(cfg, wl)]
            pvcd = pow_idx[(cfg, f"expC_vcd_{wl}_50m")]
            pfix = pow_idx[(cfg, "expB_fix_12p5_50m")]
            cyc = rb["csr_cyc"]
            t50_us = cyc / 50.0
            bench_joint.append({
                "cfg": cfg, "wl": wl, "alm": alm, "fmax_s1_mhz": fmax_s1,
                "csr_cyc": cyc, "runtime_50m_us": round(t50_us, 2),
                "vcd_tot_mw": pvcd["total_mw"], "vcd_dyn_mw": pvcd["core_dyn_mw"],
                "e_tot_vcd_uj": round(pvcd["total_mw"] * t50_us / 1000.0, 2),
                "e_dyn_vcd_uj": round(pvcd["core_dyn_mw"] * t50_us / 1000.0, 2),
                "fix12p5_tot_mw": pfix["total_mw"],
                "e_tot_fix12p5_uj": round(pfix["total_mw"] * t50_us / 1000.0, 2),
                "runtime_fmax_us": round(cyc / fmax_s1, 2),
            })
    write_csv(ROOT / "09_joint" / "bench_crc_aes_energy.csv", bench_joint)

    # High-confidence gate-level mc_sehtag energy table
    gate_energy_rows = []
    for arch_low, arch_up in [("v3", "V3"), ("v7", "V7")]:
        for cap in (4, 8, 16):
            cfg = f"{arch_low}_mc{cap}"
            core = core_s1_map[cfg]
            alm = int(core["alm"])
            fmax_s1 = float(core["fmax_mhz"])
            rb = reg_map[(cfg, "mc")]
            gp = pow_idx[(cfg, "expC_gate_mc_50m")]
            cyc = rb["csr_cyc"]
            n_acc = rb["mc_hits"] + rb["mc_miss"]
            t50_us = cyc / 50.0
            e_tot = gp["total_mw"] * t50_us / 1000.0
            e_dyn = gp["core_dyn_mw"] * t50_us / 1000.0
            gate_energy_rows.append({
                "arch": arch_up, "cap": cap, "cfg": cfg, "alm": alm, "fmax_s1_mhz": fmax_s1,
                "mc_hits": rb["mc_hits"], "mc_miss": rb["mc_miss"],
                "hit_pct": round(rb["mc_hits"] / n_acc * 100.0, 2),
                "csr_cyc": cyc, "runtime_50m_us": round(t50_us, 2),
                "gate_tot_mw": gp["total_mw"], "gate_dyn_mw": gp["core_dyn_mw"],
                "gate_cov_pct": gp["sim_coverage_pct"], "confidence": gp["confidence"],
                "e_tot_uj": round(e_tot, 3), "e_dyn_uj": round(e_dyn, 3),
                "nj_per_acc_tot": round(e_tot * 1000.0 / n_acc, 2),
                "nj_per_acc_dyn": round(e_dyn * 1000.0 / n_acc, 2),
                "ops_per_s_per_alm_50m": round((n_acc / (t50_us * 1e-6)) / alm, 1),
                "runtime_fmax_us": round(cyc / fmax_s1, 2),
            })
    write_csv(ROOT / "09_joint" / "gate_highconf_mc_energy.csv", gate_energy_rows)

    # --- TABLE 7: Error Attribution Table ---
    v3_4, v3_8, v3_16 = core_s1_map["v3_mc4"], core_s1_map["v3_mc8"], core_s1_map["v3_mc16"]
    v7_4, v7_8, v7_16 = core_s1_map["v7_mc4"], core_s1_map["v7_mc8"], core_s1_map["v7_mc16"]
    t7_rows = [
        {
            "metric": "整核逻辑资源绝对值 (4/8/16项)",
            "paper_val": "4825 / 5004 / 5366 LUT (Zynq-7020)",
            "measured_val": f"V3: {v3_4['alm']}/{v3_8['alm']}/{v3_16['alm']} ALM; V7: {v7_4['alm']}/{v7_8['alm']}/{v7_16['alm']} ALM",
            "rel_err": "不可直接换算 (ALM != 6-LUT)",
            "cause": "Cyclone V 8-input ALM 与 Zynq-7020 6-input LUT 结构不同；开源整核含遗留 bnbcache(768 ALM)/fnld/fnst/ldptr 等历史模块",
            "evidence": "04_synth/table2_fullcore_resources.csv, 05_hier/table3_hier_metacache.csv",
            "confidence": "已通过实验验证",
        },
        {
            "metric": "整核逻辑增长率 (4->8 / 8->16 / 4->16)",
            "paper_val": "+3.71% / +7.23% / +11.21%",
            "measured_val": f"V3: +{(int(v3_8['alm'])-int(v3_4['alm']))/int(v3_4['alm'])*100:.2f}% / +{(int(v3_16['alm'])-int(v3_8['alm']))/int(v3_8['alm'])*100:.2f}% / +{(int(v3_16['alm'])-int(v3_4['alm']))/int(v3_4['alm'])*100:.2f}% (ALM)",
            "rel_err": "+0.17 / +1.22 / +1.45 pp",
            "cause": "V3/V7 缓存淘汰采用 O(N^2) 两两比较器 duel，16项时组合比较开销略超线性增长，整体趋势与论文高度吻合",
            "evidence": "05_hier/resource_deltas_and_per_entry.csv, 02_rtl/v3/metacache_t4.v",
            "confidence": "已通过实验验证",
        },
        {
            "metric": "整核 FF 绝对值 (4/8/16项)",
            "paper_val": "2873 / 3075 / 3458 FF",
            "measured_val": f"V3: {v3_4['ff']}/{v3_8['ff']}/{v3_16['ff']} FF; V7: {v7_4['ff']}/{v7_8['ff']}/{v7_16['ff']} FF",
            "rel_err": "+137.8% / +128.6% / +114.4% (V3)",
            "cause": "基础整核本身 FF 远大于论文（BASE_CLEAN 2057 vs 974 FF，且含遗留 bnbcache 1052 FF、regs/tags 及顶层控制寄存器）",
            "evidence": "04_synth/table2_fullcore_resources.csv, 05_hier/hier_entities_seed1.json",
            "confidence": "已通过实验验证",
        },
        {
            "metric": "每增加1项 MetaCache 的 FF 增量",
            "paper_val": "50.50 (4->8) / 47.88 (8->16) / 48.75 (4->16) FF/项",
            "measured_val": f"V3: {(int(v3_8['ff'])-int(v3_4['ff']))/4:.2f} / {(int(v3_16['ff'])-int(v3_8['ff']))/8:.2f} / {(int(v3_16['ff'])-int(v3_4['ff']))/12:.2f}; V7: {(int(v7_8['ff'])-int(v7_4['ff']))/4:.2f} / {(int(v7_16['ff'])-int(v7_8['ff']))/8:.2f} / {(int(v7_16['ff'])-int(v7_4['ff']))/12:.2f}",
            "rel_err": "V3总增量 -0.17% (584 vs 585 FF); V7 +1.37% (593 vs 585 FF)",
            "cause": "整核内跨层次常量传播折去固定高位地址/大小位后，每表项有效寄存器约 48-50 FF（独立模块为 82-83 FF/项），与论文完全同量级",
            "evidence": "05_hier/resource_deltas_and_per_entry.csv, 05_hier/table3_hier_metacache.csv",
            "confidence": "已通过实验验证",
        },
        {
            "metric": "标签感知 LRU (POL=4) 相对普通 LRU (POL=3) 资源差",
            "paper_val": "论文仅报最终 tag-aware LRU，未单列两者差值",
            "measured_val": "独立 8 项对照：1069 vs 1034 ALM (+35, +3.4%), 792 vs 761 FF (+31, +4.1%)",
            "rel_err": "单变量实测量化",
            "cause": "tag[0:N-1] 4-bit 存储及 rank 减法权重在 8 项规模下仅带来约 3-4% 的额外开销",
            "evidence": "04_synth/standalone_mc8_p4 vs standalone_mc8_p3",
            "confidence": "已通过实验验证",
        },
        {
            "metric": "最高运行频率 Fmax (100 MHz 目标)",
            "paper_val": "104 MHz (8项, Zynq-7020, 4/16项未单列)",
            "measured_val": "V3均值 54.76/55.18/51.17 MHz; V7均值 72.00/68.49/65.80 MHz",
            "rel_err": "V3 -46.9% / V7 -34.1% (@8项)",
            "cause": "Cyclone V 5CSEMA5F31C6 速度等级与 Zynq-7020 不同；V3 受限于组合乘/写回路径，V7 流水化后仍暴露 u_id_ex->u_mc_t4|age 与 u_bnbcache 关键路径",
            "evidence": "06_sta/sta_all_18plus.csv, 06_sta/sta_seed_stats.csv",
            "confidence": "已通过实验验证",
        },
        {
            "metric": "总功耗绝对值 (4/8/16项)",
            "paper_val": "171 / 177 / 188 mW (Vivado Zynq-7020 Vectorless @100MHz)",
            "measured_val": f"Fixed12.5%@50MHz V3: {pow_idx[('v3_mc4','expB_fix_12p5_50m')]['total_mw']}/{pow_idx[('v3_mc8','expB_fix_12p5_50m')]['total_mw']}/{pow_idx[('v3_mc16','expB_fix_12p5_50m')]['total_mw']} mW; V7: {pow_idx[('v7_mc4','expB_fix_12p5_50m')]['total_mw']}/{pow_idx[('v7_mc8','expB_fix_12p5_50m')]['total_mw']}/{pow_idx[('v7_mc16','expB_fix_12p5_50m')]['total_mw']} mW",
            "rel_err": "+200% 以上 (受 Cyclone V 411 mW 静态漏电主导)",
            "cause": "Cyclone V SoC (5CSEMA5F31C6) 整片核心静态漏电高达 ~411 mW（远高于 Zynq-7020 论文整核估算 177 mW）；且无 Vivado 跨厂商工具差异",
            "evidence": "07_power/table5_power_comparison.csv",
            "confidence": "已通过实验验证",
        },
        {
            "metric": "功耗随容量增长趋势 (4->8->16项)",
            "paper_val": "+6 mW (+3.51%) / +11 mW (+6.21%) / +17 mW (+9.94%)",
            "measured_val": f"High置信门级VCD@50MHz V3核心动态 +{pow_idx[('v3_mc8','expC_gate_mc_50m')]['core_dyn_mw']-pow_idx[('v3_mc4','expC_gate_mc_50m')]['core_dyn_mw']:.2f}/+{pow_idx[('v3_mc16','expC_gate_mc_50m')]['core_dyn_mw']-pow_idx[('v3_mc8','expC_gate_mc_50m')]['core_dyn_mw']:.2f} mW (总功耗 +2.56/+10.11 mW); Fixed12.5% V3总功耗 +2.45/+4.93 mW",
            "rel_err": "门级High置信与Fixed12.5%/25%均严格单调递增，每项动态增量(0.71-1.02 mW/项@50MHz)与论文(1.38-1.50 mW/项@100MHz)按频率折算高度同量级",
            "cause": "门级高覆盖(99.3%)与固定翻转率消除了未匹配组合节点的毛刺估算噪声；而无向量与14%覆盖RTL VCD因86%组合节点缺实测活动率导致局部波动",
            "evidence": "07_power/power_deltas_4_8_16.csv, 07_power/gate_level_msim/gate_msim_summary.json",
            "confidence": "已通过实验验证",
        },
        {
            "metric": "PowerPlay 置信度突破 (Low -> High)",
            "paper_val": "论文注明 Vectorless post-implementation estimate（无 SAIF/VCD）",
            "measured_val": "RTL VCD(iverilog) 覆盖13.3%-16.1% 全部Low；改用 ModelSim-Altera 门级网表(q.vo) VCD 后 6/6 达到 99.3%-99.4% 覆盖率与 High 置信度",
            "rel_err": "首次实现 High 置信度 (pin 100%, reg 100%, comb 98.9-99.0%, unknown 0.0%)",
            "cause": "iverilog 缺失 Quartus 加密原语(cyclonev_clkena_encrypted/mac_encrypted/generic_m10k)，而本机 ModelSim-Altera 完整支持 Cyclone V 门级网表仿真，消除了低覆盖 RTL VCD 86% 未匹配节点造成的动态功耗虚高(从160-320mW回归真实28-42mW)",
            "evidence": "07_power/gate_level_probe/gate_probe_summary.json, 07_power/gate_level_msim/gate_msim_summary.json",
            "confidence": "已通过实验验证",
        },
        {
            "metric": "作者原始 RTL 版本 / 权重 / 热点轨迹细节",
            "paper_val": "论文未公开精确 tag-aware 权重公式与 84% 命中率逐笔序列",
            "measured_val": "本轮采用固定等频 4 顺序 (round/cluster/pairs/shuffle) 与 P=4,W=1",
            "rel_err": "pairs 达 83.33% (-0.67pp)，round 为 66.67% (-17.33pp)",
            "cause": "开源仓库缺少论文最终 MetaCache/HAT 实现及原始评估脚本",
            "evidence": "03_reg/t14_cpu24_results.csv, TableXIV_等频访问顺序对照/实验报告.md",
            "confidence": "具有源码或工程证据支持",
        },
    ]
    write_csv(ROOT / "10_error" / "table7_error_attribution.csv", t7_rows)

    # --- GENERATE 5 PLOTS ---
    fig_dir = ROOT / "11_final" / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)

    # Fig 1: Full-CPU Resource Scaling & Per-Entry FF vs Paper
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.6))
    caps = [4, 8, 16]
    x = np.arange(len(caps))
    w = 0.26
    axes[0].bar(x - w, [4825, 5004, 5366], w, label="论文 LUT (Zynq-7020)", color="#4C72B0")
    axes[0].bar(x,     [int(v3_4["alm"]), int(v3_8["alm"]), int(v3_16["alm"])], w, label="V3 ALM (Cyclone V)", color="#DD8452")
    axes[0].bar(x + w, [int(v7_4["alm"]), int(v7_8["alm"]), int(v7_16["alm"])], w, label="V7 ALM (Cyclone V)", color="#55A868")
    axes[0].set_xticks(x); axes[0].set_xticklabels(["4 项", "8 项", "16 项"])
    axes[0].set_title("整核逻辑资源 (跨平台不可直接换算)")
    axes[0].set_ylabel("LUT / ALM"); axes[0].legend(fontsize=8); axes[0].grid(axis="y", alpha=0.3)

    axes[1].bar(x - w, [2873, 3075, 3458], w, label="论文 FF", color="#4C72B0")
    axes[1].bar(x,     [int(v3_4["ff"]), int(v3_8["ff"]), int(v3_16["ff"])], w, label="V3 整核 FF", color="#DD8452")
    axes[1].bar(x + w, [int(v7_4["ff"]), int(v7_8["ff"]), int(v7_16["ff"])], w, label="V7 整核 FF", color="#55A868")
    axes[1].set_xticks(x); axes[1].set_xticklabels(["4 项", "8 项", "16 项"])
    axes[1].set_title("整核寄存器 (FF) 总量")
    axes[1].set_ylabel("FF"); axes[1].legend(fontsize=8); axes[1].grid(axis="y", alpha=0.3)

    trans = ["4→8", "8→16", "4→16"]
    xt = np.arange(3)
    p_ff_pe  = [202/4, 383/8, 585/12]
    v3_ff_pe = [(int(v3_8["ff"])-int(v3_4["ff"]))/4, (int(v3_16["ff"])-int(v3_8["ff"]))/8, (int(v3_16["ff"])-int(v3_4["ff"]))/12]
    v7_ff_pe = [(int(v7_8["ff"])-int(v7_4["ff"]))/4, (int(v7_16["ff"])-int(v7_8["ff"]))/8, (int(v7_16["ff"])-int(v7_4["ff"]))/12]
    axes[2].bar(xt - w, p_ff_pe,  w, label="论文 FF/项", color="#4C72B0")
    axes[2].bar(xt,     v3_ff_pe, w, label="V3 整核 FF/项", color="#DD8452")
    axes[2].bar(xt + w, v7_ff_pe, w, label="V7 整核 FF/项", color="#55A868")
    for i in range(3):
        axes[2].text(xt[i]-w, p_ff_pe[i]+0.8, f"{p_ff_pe[i]:.1f}", ha="center", fontsize=8)
        axes[2].text(xt[i],   v3_ff_pe[i]+0.8, f"{v3_ff_pe[i]:.1f}", ha="center", fontsize=8)
        axes[2].text(xt[i]+w, v7_ff_pe[i]+0.8, f"{v7_ff_pe[i]:.1f}", ha="center", fontsize=8)
    axes[2].set_xticks(xt); axes[2].set_xticklabels(trans)
    axes[2].set_ylim(0, 62); axes[2].set_title("单表项 FF 增量高度吻合 (~48-50 FF/项)")
    axes[2].set_ylabel("FF / Entry"); axes[2].legend(fontsize=8); axes[2].grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(fig_dir / "fig1_resource_scaling.png", dpi=160)
    plt.close(fig)

    # Fig 2: Hierarchical MetaCache vs Standalone Module
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.5))
    h_v3_alm = [hier_s1[f"v3_mc{c}_s1"]["metacache"]["alm_inc"] for c in caps]
    h_v7_alm = [hier_s1[f"v7_mc{c}_s1"]["metacache"]["alm_inc"] for c in caps]
    s_mc_alm = [int(sta_by_name[f"standalone_mc{c}_p4"]["alm"]) for c in caps]
    h_v3_ff  = [hier_s1[f"v3_mc{c}_s1"]["metacache"]["ff_inc"] for c in caps]
    h_v7_ff  = [hier_s1[f"v7_mc{c}_s1"]["metacache"]["ff_inc"] for c in caps]
    s_mc_ff  = [int(sta_by_name[f"standalone_mc{c}_p4"]["ff"]) for c in caps]
    axes[0].plot(caps, s_mc_alm, "o--", label="独立综合 MC_ONLY (P4)", color="#C44E52", lw=2)
    axes[0].plot(caps, h_v3_alm, "s-",  label="V3 整核分层 u_mc_t4", color="#DD8452", lw=2)
    axes[0].plot(caps, h_v7_alm, "^-",  label="V7 整核分层 u_mc_t4", color="#55A868", lw=2)
    axes[0].set_xticks(caps); axes[0].set_xlabel("MetaCache 容量 (项)"); axes[0].set_ylabel("ALM")
    axes[0].set_title("MetaCache ALM：独立综合 vs 整核分层")
    axes[0].legend(fontsize=8); axes[0].grid(alpha=0.3)

    axes[1].plot(caps, s_mc_ff, "o--", label="独立综合 MC_ONLY (~82 FF/项)", color="#C44E52", lw=2)
    axes[1].plot(caps, h_v3_ff, "s-",  label="V3 整核分层 (~48 FF/项)", color="#DD8452", lw=2)
    axes[1].plot(caps, h_v7_ff, "^-",  label="V7 整核分层 (~49 FF/项)", color="#55A868", lw=2)
    axes[1].set_xticks(caps); axes[1].set_xlabel("MetaCache 容量 (项)"); axes[1].set_ylabel("FF")
    axes[1].set_title("MetaCache FF：跨层次常量折叠效应实证")
    axes[1].legend(fontsize=8); axes[1].grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(fig_dir / "fig2_hier_vs_standalone.png", dpi=160)
    plt.close(fig)

    # Fig 3: 3-Seed Fmax Distribution
    fig, ax = plt.subplots(figsize=(8.5, 4.6))
    for arch_low, lbl, col, mk in [("v3", "V3 整核 (3种子均值±std)", "#DD8452", "s"), ("v7", "V7 整核 (3种子均值±std)", "#55A868", "^")]:
        means, stds = [], []
        for c in caps:
            vals = [float(sta_by_name[f"{arch_low}_mc{c}_s{s}"]["fmax_mhz"]) for s in (1, 7, 42)]
            means.append(statistics.mean(vals)); stds.append(statistics.stdev(vals))
            ax.scatter([c]*3, vals, color=col, alpha=0.45, s=35)
        ax.errorbar(caps, means, yerr=stds, fmt=f"-{mk}", color=col, capsize=5, lw=2, markersize=7, label=lbl)
    ax.axhline(56.92, ls=":", color="#4C72B0", label="BASE_CLEAN (56.92 MHz)")
    ax.axhline(50.0, ls="--", color="#888888", alpha=0.7, label="50 MHz 参照线")
    ax.axhline(45.0, ls="-.", color="#222222", alpha=0.6, label="45 MHz 六组共同可达线")
    ax.set_xticks(caps); ax.set_xticklabels(["4 项", "8 项", "16 项"])
    ax.set_ylabel("最慢角 Fmax (MHz)"); ax.set_ylim(40, 80)
    ax.set_title("18 组多随机种子 (Seed 1/7/42) 整核最高运行频率分布")
    ax.legend(fontsize=8, loc="lower left"); ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(fig_dir / "fig3_fmax_multiseed.png", dpi=160)
    plt.close(fig)

    # Fig 4: 3-Class PowerPlay Comparison @ 50 MHz (including High-Confidence Gate-Level VCD!)
    fig, axes = plt.subplots(1, 3, figsize=(15.5, 4.8))
    modes = [
        ("expC_gate_mc_50m",  "门级VCD(High)", "#2CA02C"),
        ("expB_fix_12p5_50m", "固定12.5%(Low)", "#4C72B0"),
        ("expB_fix_25p0_50m", "固定25.0%(Low)", "#8172B3"),
        ("expA_vec_50m",      "无向量(Low)",    "#CCB974"),
        ("expC_vcd_round_50m","RTL VCD(Low)",   "#DD8452"),
    ]
    for ax_i, (arch_low, title) in enumerate([("v3", "V3 整核总功耗 (@50MHz, 含411mW静态)"), ("v7", "V7 整核总功耗 (@50MHz, 含411mW静态)")]):
        ax = axes[ax_i]
        bw = 0.15
        for mi, (tag, mlbl, col) in enumerate(modes):
            vals = [pow_idx[(f"{arch_low}_mc{c}", tag)]["total_mw"] for c in caps]
            ax.bar(x + (mi - 2) * bw, vals, bw, label=mlbl, color=col)
        ax.set_xticks(x); ax.set_xticklabels(["4 项", "8 项", "16 项"])
        ax.set_ylabel("总热功耗 (mW)"); ax.set_ylim(0, 950)
        ax.set_title(title); ax.legend(fontsize=7.5, ncol=2); ax.grid(axis="y", alpha=0.3)
    # 3rd subplot: High-confidence Core Dynamic Power (mW) vs Paper delta
    ax = axes[2]
    v3_gdyn = [pow_idx[(f"v3_mc{c}", "expC_gate_mc_50m")]["core_dyn_mw"] for c in caps]
    v7_gdyn = [pow_idx[(f"v7_mc{c}", "expC_gate_mc_50m")]["core_dyn_mw"] for c in caps]
    v3_fdyn = [pow_idx[(f"v3_mc{c}", "expB_fix_12p5_50m")]["core_dyn_mw"] for c in caps]
    v7_fdyn = [pow_idx[(f"v7_mc{c}", "expB_fix_12p5_50m")]["core_dyn_mw"] for c in caps]
    ax.plot(caps, v3_gdyn, "s-", color="#DD8452", lw=2.2, label="V3 门级VCD核心动态 (High, 99.3%)")
    ax.plot(caps, v7_gdyn, "^-", color="#55A868", lw=2.2, label="V7 门级VCD核心动态 (High, 99.3%)")
    ax.plot(caps, v3_fdyn, "s--", color="#DD8452", alpha=0.55, label="V3 固定12.5%核心动态 (Low)")
    ax.plot(caps, v7_fdyn, "^--", color="#55A868", alpha=0.55, label="V7 固定12.5%核心动态 (Low)")
    for c, v3v, v7v in zip(caps, v3_gdyn, v7_gdyn):
        ax.text(c, v3v + 2.0, f"{v3v:.1f}", ha="center", fontsize=8, color="#B05520")
        ax.text(c, v7v - 4.5, f"{v7v:.1f}", ha="center", fontsize=8, color="#2D6A3E")
    ax.set_xticks(caps); ax.set_xticklabels(["4 项", "8 项", "16 项"])
    ax.set_ylabel("核心动态功耗 (mW @ 50 MHz)"); ax.set_ylim(15, 100)
    ax.set_title("核心动态功耗单调增长 (High置信门级VCD)")
    ax.legend(fontsize=7.5); ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(fig_dir / "fig4_power_3classes.png", dpi=160)
    plt.close(fig)

    # Fig 5: Joint Resource-Performance-Energy Trade-off (WS16 round / pairs / shuffle)
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.6))
    for order, col, ls in [("round", "#4C72B0", "-"), ("pairs", "#55A868", "--"), ("shuffle", "#DD8452", "-.")]:
        sub_v3 = [r for r in t6_rows if r["arch"] == "V3" and r["order"] == order]
        sub_v7 = [r for r in t6_rows if r["arch"] == "V7" and r["order"] == order]
        axes[0].plot(caps, [r["hit_pct"] for r in sub_v3], f"o{ls}", color=col, lw=2, label=f"{order} (V3/V7同)")
        axes[1].plot(caps, [r["nj_per_acc_fix12p5_tot"] for r in sub_v3], f"s{ls}", color=col, lw=2, label=f"V3 {order} (Fix12.5%)")
        axes[1].plot(caps, [r["nj_per_acc_fix12p5_tot"] for r in sub_v7], f"^{ls}", color=col, lw=1.4, alpha=0.65, label=f"V7 {order} (Fix12.5%)")
        axes[2].plot(caps, [r["ops_per_s_per_alm_fmax"] for r in sub_v3], f"s{ls}", color=col, lw=2, label=f"V3 {order} (@Fmax)")
        axes[2].plot(caps, [r["ops_per_s_per_alm_fmax"] for r in sub_v7], f"^{ls}", color=col, lw=1.4, alpha=0.65, label=f"V7 {order} (@Fmax)")

    axes[0].set_xticks(caps); axes[0].set_xticklabels(["4", "8", "16"])
    axes[0].set_xlabel("MetaCache 容量"); axes[0].set_ylabel("命中率 (%)"); axes[0].set_ylim(55, 105)
    axes[0].set_title("WS16 等频轨迹命中率"); axes[0].legend(fontsize=8); axes[0].grid(alpha=0.3)

    axes[1].set_xticks(caps); axes[1].set_xticklabels(["4", "8", "16"])
    axes[1].set_xlabel("MetaCache 容量"); axes[1].set_ylabel("单次访问能耗 (nJ/op, @50MHz)")
    axes[1].set_title("单次有效访问总能耗 (Fixed 12.5% 同口径)"); axes[1].legend(fontsize=7, ncol=2); axes[1].grid(alpha=0.3)

    axes[2].set_xticks(caps); axes[2].set_xticklabels(["4", "8", "16"])
    axes[2].set_xlabel("MetaCache 容量"); axes[2].set_ylabel("有效访问速率 / ALM (ops/s/ALM)")
    axes[2].set_title("各自 Fmax 下单位 ALM 有效吞吐"); axes[2].legend(fontsize=7, ncol=2); axes[2].grid(alpha=0.3)

    fig.tight_layout()
    fig.savefig(fig_dir / "fig5_joint_tradeoff_pareto.png", dpi=160)
    plt.close(fig)

    print("[DONE] Step 6 generated all 7 tables + 5 plots cleanly!", flush=True)


if __name__ == "__main__":
    main()
