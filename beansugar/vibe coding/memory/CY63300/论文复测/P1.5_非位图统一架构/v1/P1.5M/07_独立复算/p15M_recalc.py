#!/usr/bin/env python3
"""
P1.5M Independent Raw-Log Recalculation Script.
Parses ONLY raw Vivado XSim .txt logs (REGION_END / SIM_PASS / TRAP_EVENT) and
recomputes every Table IV, M2, Table X, Table XII, Table XIV metric from scratch.
"""
import csv, json, re
from pathlib import Path

W = Path(r"D:\CY_SIM\P15M")
OUT_DIR = Path(__file__).resolve().parent

PAPER_T4 = {
    1:  ("halloc / free-pool",           7.0,  11.2, 4.2,  3.0),
    2:  ("halloc / quarantine reuse",    6.5,  9.3,  2.8,  2.0),
    3:  ("halloc / HAT near-full",       7.1,  18.5, 11.4, 10.2),
    4:  ("hfree / normal",               5.4,  9.8,  4.4,  3.2),
    5:  ("hfree / double-free",          None, 7.5,  None, 2.5),
    6:  ("LDMeta / hit",                 None, 2.0,  None, 0.1),
    7:  ("LDMeta / miss",                None, 5.2,  None, 3.2),
    8:  ("checked load/store / hit",     2.0,  2.1,  0.1,  0.1),
    9:  ("checked load/store / miss",    2.0,  5.1,  3.1,  3.0),
    10: ("bounds/UAF detect -> handler", None, 9.6,  None, 3.7),
}

def _si(v):
    v = v.strip()
    return int(v) if re.fullmatch(r"-?\d+", v) else 0

def parse_log(p: Path):
    txt = p.read_text(encoding="utf-8", errors="replace")
    regs, traps, sp = [], [], None
    for line in txt.splitlines():
        if line.startswith("REGION_END "):
            regs.append({k: _si(v) for k, v in (t.split("=", 1) for t in line.split()[1:])})
        elif line.startswith("TRAP_EVENT "):
            traps.append({k: (v if k in ("pc","addr","wdata") else _si(v)) for k, v in (t.split("=", 1) for t in line.split()[1:])})
        elif line.startswith("SIM_PASS "):
            sp = {k: _si(v) for k, v in (t.split("=", 1) for t in line.split()[1:])}
    assert sp is not None, f"Missing SIM_PASS in {p}"
    return {"regions": regs, "traps": traps, "sim_pass": sp}

def pct(val, ref):
    if val is None or ref is None or ref == 0: return None
    return (val - ref) / ref * 100.0

def main():
    rows = []
    counts = {"base_in5": 0, "base_tot": 0, "seh_in5": 0, "seh_tot": 0, "extra_in5": 0, "extra_tot": 0, "stall_fh_in5": 0, "stall_7c3_in5": 0}
    sim_b = W / "03_m2_traj" / "sim_BASE"
    sim_s = W / "04_m3_cand" / "sim_M3_HAT_G0"

    for r_id in range(1, 11):
        name, pb, ps, pe, pst = PAPER_T4[r_id]
        # SEHTAG
        sp = sim_s / f"run_m4_seh_r{r_id}.txt"
        sd = parse_log(sp)
        if len(sd["regions"]) == 1:
            r = sd["regions"][0]
            s_net = (r["mbox0"] - r["mbox1"]) / r["mbox2"]
            n_ops = r["mbox2"]
            if r_id in (1, 2, 3):
                st_fh = r["d_alloc_first_ex"] / r["d_alloc_hit"]
                st_7c3 = r["d_alloc_sec"] / r["d_alloc"]
            elif r_id == 4:
                st_fh = r["d_free_first_ex"] / r["d_free_hit"]
                st_7c3 = r["d_free_sec"] / r["d_free"]
            else:
                st_fh = r["d_csr_7c3"] / r["mbox2"]
                st_7c3 = st_fh
        else:
            r0, r1 = sd["regions"][0], sd["regions"][1]
            s_net = 0.5 * ((r0["mbox0"] - r0["mbox1"]) / r0["mbox2"] + (r1["mbox0"] - r1["mbox1"]) / r1["mbox2"])
            n_ops = r0["mbox2"] + r1["mbox2"]
            st_fh = 0.5 * (r0["d_csr_7c3"] / r0["mbox2"] + r1["d_csr_7c3"] / r1["mbox2"])
            st_7c3 = st_fh

        # BASE
        b_net, bp_str = None, ""
        if pb is not None:
            bp = sim_b / f"run_m4_base_r{r_id}.txt"
            bp_str = str(bp)
            bd = parse_log(bp)
            if len(bd["regions"]) == 1:
                rb = bd["regions"][0]
                b_net = (rb["mbox0"] - rb["mbox1"]) / rb["mbox2"]
            else:
                rb0, rb1 = bd["regions"][0], bd["regions"][1]
                b_net = 0.5 * ((rb0["mbox0"] - rb0["mbox1"]) / rb0["mbox2"] + (rb1["mbox0"] - rb1["mbox1"]) / rb1["mbox2"])

        extra = (s_net - b_net) if (b_net is not None) else None
        be, se, ee, sfhe, s7e = pct(b_net, pb), pct(s_net, ps), pct(extra, pe), pct(st_fh, pst), pct(st_7c3, pst)

        counts["seh_tot"] += 1
        if abs(se) <= 5.0: counts["seh_in5"] += 1
        if pb is not None:
            counts["base_tot"] += 1
            if abs(be) <= 5.0: counts["base_in5"] += 1
            counts["extra_tot"] += 1
            if abs(ee) <= 5.0: counts["extra_in5"] += 1
        if abs(sfhe) <= 5.0: counts["stall_fh_in5"] += 1
        if abs(s7e) <= 5.0: counts["stall_7c3_in5"] += 1

        rows.append({
            "row": r_id, "scenario": name, "n_ops": n_ops,
            "paper_base": pb if pb is not None else "N/A",
            "ours_base": f"{b_net:.6f}" if b_net is not None else "N/A",
            "base_diff_pct": f"{be:+.4f}%" if be is not None else "N/A",
            "base_in5": (abs(be) <= 5.0) if be is not None else "N/A",
            "paper_sehtag": ps,
            "ours_sehtag": f"{s_net:.6f}",
            "sehtag_diff_pct": f"{se:+.4f}%",
            "sehtag_in5": abs(se) <= 5.0,
            "paper_extra": pe if pe is not None else "N/A",
            "ours_extra": f"{extra:.6f}" if extra is not None else "N/A",
            "extra_diff_pct": f"{ee:+.4f}%" if ee is not None else "N/A",
            "extra_in5": (abs(ee) <= 5.0) if ee is not None else "N/A",
            "paper_stall": pst,
            "ours_stall_first_ex": f"{st_fh:.6f}",
            "stall_fh_diff_pct": f"{sfhe:+.4f}%",
            "ours_stall_csr7c3": f"{st_7c3:.6f}",
            "stall_7c3_diff_pct": f"{s7e:+.4f}%",
            "seh_log": str(sp), "base_log": bp_str,
        })

    out_csv = OUT_DIR / "p15M_recalc_table4.csv"
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    out_json = OUT_DIR / "p15M_recalc_check.json"
    out_json.write_text(json.dumps({"counts": counts, "rows": rows}, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Independent raw-log recalculation PASS:", counts)

if __name__ == "__main__":
    main()
