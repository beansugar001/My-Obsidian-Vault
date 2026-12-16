import csv
import json
import re
import statistics
from pathlib import Path

ROOT = Path(r"D:\project\RISCV-63300\_analysis\t13_fullcore_eval")


def _first_float(s):
    m = re.search(r"([-\d.]+)", str(s).replace(",", ""))
    return float(m.group(1)) if m else None


def parse_fit_entity_table(fit_rpt_text: str):
    """Parse exact '; Fitter Resource Utilization by Entity ;' table using Full Hierarchy Name column."""
    idx = fit_rpt_text.find("; Fitter Resource Utilization by Entity")
    if idx < 0:
        return []
    sub = fit_rpt_text[idx:]
    # Read lines starting after the header separator until blank line
    lines = sub.splitlines()
    rows = []
    in_body = False
    sep_count = 0
    for line in lines[1:]:
        if line.startswith("+---"):
            sep_count += 1
            if sep_count == 2:
                in_body = True
            elif sep_count >= 3:
                break
            continue
        if not in_body or not line.startswith(";"):
            continue
        cols = [c.strip() for c in line.strip(";").split(";")]
        if len(cols) < 15:
            continue
        if cols[0].startswith("Compilation Hierarchy") or cols[0] == "":
            continue
        def inc_self(s):
            m2 = re.match(r"([\d.,]+)\s*\(([\d.,]+)\)", s)
            if m2:
                return float(m2.group(1).replace(",", "")), float(m2.group(2).replace(",", ""))
            v = _first_float(s)
            return v, v

        alm_inc, alm_self = inc_self(cols[1])
        alut_inc, alut_self = inc_self(cols[6])
        ff_inc, ff_self = inc_self(cols[7])
        bmem = _first_float(cols[9])
        m10k = _first_float(cols[10])
        dsp = _first_float(cols[11])
        full_name = cols[14].strip()
        rows.append({
            "node": cols[0],
            "full_name": full_name,
            "alm_inc": alm_inc, "alm_self": alm_self,
            "comb_alut_inc": alut_inc, "comb_alut_self": alut_self,
            "ff_inc": ff_inc, "ff_self": ff_self,
            "block_mem_bits": int(bmem) if bmem is not None else 0,
            "m10k": int(m10k) if m10k is not None else 0,
            "dsp": int(dsp) if dsp is not None else 0,
        })
    return rows


def parse_critical_setup(crit_text: str):
    if not crit_text:
        return {}
    info = {}
    idx = crit_text.find("; Summary of Paths")
    if idx >= 0:
        lines = crit_text[idx:].splitlines()
        sep_count = 0
        for line in lines[1:]:
            if line.startswith("+---"):
                sep_count += 1
                continue
            if sep_count == 2 and line.startswith(";"):
                cols = [c.strip() for c in line.strip(";").split(";")]
                if len(cols) >= 8:
                    info["slack_ns"] = float(cols[0])
                    info["from_node"] = cols[1]
                    info["to_node"] = cols[2]
                    info["data_delay_ns"] = float(cols[7])
                break
    # Extract ONLY the 'data path' section of Path #1 (between '; data path' and 'Data Required Path')
    m_p1 = re.search(r";\s*data path\s*;(.*?)Data Required Path", crit_text, re.S)
    if m_p1:
        blk = m_p1.group(1)
        cells = [float(x) for x in re.findall(r";\s*[-\d.]+\s*;\s*([-\d.]+)\s*;\s*[RF]{2}\s*;\s*CELL\s*;", blk)]
        ics   = [float(x) for x in re.findall(r";\s*[-\d.]+\s*;\s*([-\d.]+)\s*;\s*[RF]{2}\s*;\s*IC\s*;", blk)]
        luts  = len(re.findall(r"combout", blk))
        info["logic_delay_ns"] = round(sum(cells), 3)
        info["routing_delay_ns"] = round(sum(ics), 3)
        info["logic_levels_combout"] = luts
    return info


def main():
    synth_data = json.loads((ROOT / "04_synth" / "all_synth_sta.json").read_text(encoding="utf-8"))
    hier_all = {}
    sta_rows = []

    for r in synth_data["runs"]:
        pdir = Path(r["proj_dir"])
        fit_rpt = (pdir / "q.fit.rpt").read_text(encoding="utf-8", errors="ignore") if (pdir / "q.fit.rpt").exists() else ""
        ents = parse_fit_entity_table(fit_rpt)
        r["fit_entities"] = ents

        crit_txt = (pdir / "STA_100MHz" / "critical_setup.rpt").read_text(encoding="utf-8", errors="ignore") if (pdir / "STA_100MHz" / "critical_setup.rpt").exists() else ""
        cp = parse_critical_setup(crit_txt)
        if r.get("sta_100mhz"):
            r["sta_100mhz"]["critical_path"] = cp

        # Also check STA_45MHz if it exists yet
        sta45_met = None
        sta45_wns = None
        s45_sum = pdir / "STA_45MHz" / "q.sta.summary"
        if s45_sum.exists():
            txt45 = s45_sum.read_text(encoding="utf-8", errors="ignore")
            sp45 = [float(a) for a in re.findall(r"Setup 'clk'\s+Slack\s*:\s*([-\d.]+)", txt45)]
            if sp45:
                sta45_wns = min(sp45)
                sta45_met = (sta45_wns >= 0.0)

        s100 = r.get("sta_100mhz") or {}
        s50  = r.get("sta_50mhz") or {}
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
            "met_50": s50.get("timing_met"), "wns_50_ns": s50.get("setup_wns_ns"),
            "met_45": sta45_met, "wns_45_ns": sta45_wns,
            "from_node": cp.get("from_node", ""), "to_node": cp.get("to_node", ""),
            "data_delay_ns": cp.get("data_delay_ns"),
            "logic_delay_ns": cp.get("logic_delay_ns"), "routing_delay_ns": cp.get("routing_delay_ns"),
            "logic_levels": cp.get("logic_levels_combout"),
            "ucp_in": s100.get("unconstrained_in"), "ucp_out": s100.get("unconstrained_out"),
            "warn_latch": r.get("warnings_latch"), "warn_loop": r.get("warnings_comb_loop"),
            "warn_multidrv": r.get("warnings_multi_driver"),
        })

        if r["kind"] in ("core", "base") and r["seed"] == 1:
            by_full = {e["full_name"]: e for e in ents}
            hier_all[r["name"]] = {
                "proj_dir": r["proj_dir"],
                "top": by_full.get("|tinyriscv"),
                "metacache": by_full.get("|tinyriscv|metacache_t4:u_mc_t4"),
                "hat": by_full.get("|tinyriscv|mcu_memory_security:u_hat"),
                "mem_sec_handler": by_full.get("|tinyriscv|memory_security_instruction_handler:u_mem_sec_handler"),
                "bnbcache": by_full.get("|tinyriscv|bnbcache:u_bnbcache"),
                "ex": by_full.get("|tinyriscv|ex:u_ex"),
                "id": by_full.get("|tinyriscv|id:u_id"),
                "regs": by_full.get("|tinyriscv|regs:u_regs"),
                "csr_reg": by_full.get("|tinyriscv|csr_reg:u_csr_reg"),
                "tcu": by_full.get("|tinyriscv|tcu:u_tcu"),
                "seu": by_full.get("|tinyriscv|seu:u_seu"),
                "fnld": by_full.get("|tinyriscv|fnld:u_fnld"),
                "fnst": by_full.get("|tinyriscv|fnst:u_fnst"),
                "ldptr": by_full.get("|tinyriscv|ldptr:u_ldptr"),
                "div": by_full.get("|tinyriscv|div:u_div"),
                "clint": by_full.get("|tinyriscv|clint:u_clint"),
                "all_top_children": [e for e in ents if e["full_name"].count("|") == 2],
            }

    (ROOT / "04_synth" / "all_synth_sta.json").write_text(json.dumps(synth_data, indent=2, ensure_ascii=False), encoding="utf-8")
    (ROOT / "05_hier" / "hier_entities_seed1.json").write_text(json.dumps(hier_all, indent=2, ensure_ascii=False), encoding="utf-8")
    with (ROOT / "06_sta" / "sta_all_18plus.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(sta_rows[0].keys()))
        w.writeheader(); w.writerows(sta_rows)

    print("=== HIERARCHICAL ENTITIES (SEED 1, EXACT PER-PROJECT PARSE) ===")
    for cfg in ["base_clean_s1", "v3_mc4_s1", "v3_mc8_s1", "v3_mc16_s1", "v7_mc4_s1", "v7_mc8_s1", "v7_mc16_s1"]:
        h = hier_all[cfg]
        t, mc, hat, bnb, msh = h["top"] or {}, h["metacache"] or {}, h["hat"] or {}, h["bnbcache"] or {}, h["mem_sec_handler"] or {}
        print(f"{cfg:14s} | TOP={t.get('alm_inc')}/{t.get('ff_inc')} | MC={mc.get('alm_inc')} ALM / {mc.get('comb_alut_inc')} ALUT / {mc.get('ff_inc')} FF | HAT={hat.get('alm_inc')}/{hat.get('ff_inc')}/{hat.get('m10k')}M10K | BNB={bnb.get('alm_inc')}/{bnb.get('ff_inc')} | MSH={msh.get('alm_inc')}/{msh.get('ff_inc')}")

    print("\n=== CRITICAL PATHS (18 CORE BUILDS + BASE) ===")
    for row in sta_rows:
        if row["kind"] in ("base", "core"):
            print(f"{row['name']:14s} | Fmax={row['fmax_mhz']:5.2f} | lv={row['logic_levels']:2} | cell={row['logic_delay_ns']} ic={row['routing_delay_ns']} | {row['from_node']}  =>  {row['to_node']}")


if __name__ == "__main__":
    main()
