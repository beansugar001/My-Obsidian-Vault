import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import qflow

ROOT = Path(r"D:\project\RISCV-63300\_analysis\t56_hw_eval")


def parse_pow_rpt_full(rpt_path: Path, summ_path: Path):
    rpt = rpt_path.read_text(encoding="utf-8", errors="ignore") if rpt_path.exists() else ""
    summ = summ_path.read_text(encoding="utf-8", errors="ignore") if summ_path.exists() else ""
    both = summ + "\n" + rpt

    def pf(pat, txt):
        m = re.search(pat, txt)
        return float(m.group(1)) if m else None

    total_mw = pf(r"Total Thermal Power Dissipation\s*[:;]\s*([\d.]+)\s*mW", both)
    dyn_mw = pf(r"Core Dynamic Thermal Power Dissipation\s*[:;]\s*([\d.]+)\s*mW", both)
    stat_mw = pf(r"Core Static Thermal Power Dissipation\s*[:;]\s*([\d.]+)\s*mW", both)
    io_mw = pf(r"I/O Thermal Power Dissipation\s*[:;]\s*([\d.]+)\s*mW", both)

    # Exact block-type table breakdown (Total, Block Dynamic, Routing Dynamic)
    blocks = {}
    for btype in ("Combinational cell", "Clock enable block", "Register cell", "M10K block", "DSP block", "I/O"):
        m = re.search(rf";\s*{re.escape(btype)}\s*;\s*([\d.]+)\s*mW\s*;\s*([\d.]+)\s*mW\s*;[^;]*;\s*([\d.]+)\s*mW", rpt)
        if m:
            blocks[btype] = {
                "total_mw": float(m.group(1)),
                "block_dyn_mw": float(m.group(2)),
                "routing_dyn_mw": float(m.group(3)),
            }

    # Exact VCD signal coverage from Confidence Metric Details table
    cov = {"total_pct": 0.0, "pin_pct": 0.0, "reg_pct": 0.0, "comb_pct": 0.0}
    m_cov = re.search(
        r"Number of signals with Toggle Rate from Simulation\s*;\s*\d+\s*\(([\d.]+)%\)\s*;\s*\d+\s*\(([\d.]+)%\)\s*;\s*\d+\s*\(([\d.]+)%\)\s*;\s*\d+\s*\(([\d.]+)%\)",
        rpt,
    )
    if m_cov:
        cov = {
            "total_pct": float(m_cov.group(1)),
            "pin_pct": float(m_cov.group(2)),
            "reg_pct": float(m_cov.group(3)),
            "comb_pct": float(m_cov.group(4)),
        }

    # Hierarchical power breakdown (top-level sub-entities)
    hier = []
    m_h = re.search(r"Thermal Power Dissipation by Hierarchy\s*\n\+-+\+\n(.*?)\n\+-+\+\n\n", rpt, re.S)
    if m_h:
        for line in m_h.group(1).splitlines():
            if not line.startswith(";"):
                continue
            cols = [c.strip() for c in line.strip(";").split(";")]
            if len(cols) >= 5 and cols[1].endswith("mW"):
                hier.append({
                    "entity": cols[0],
                    "total_mw": cols[1],
                    "block_dyn_mw": cols[2],
                    "routing_dyn_mw": cols[4],
                })

    conf_m = re.search(r"Power Estimation Confidence\s*[:;]\s*([^;\n]+)", both)
    return {
        "total_mw": total_mw,
        "core_dyn_mw": dyn_mw,
        "core_static_mw": stat_mw,
        "io_mw": io_mw,
        "blocks": blocks,
        "coverage": cov,
        "confidence": conf_m.group(1).strip() if conf_m else "Unknown",
        "hierarchy_top": hier[:20],
    }


def main():
    pjson = ROOT / "08_power/power_energy_results.json"
    data = json.loads(pjson.read_text(encoding="utf-8"))

    targets = {
        "base_clean":  ROOT / "06_t6_cores/c01_base_clean",
        "base_v3flag": ROOT / "06_t6_cores/c02_base_v3flag",
        "v3":          ROOT / "06_t6_cores/c06_v3",
        "v7":          ROOT / "06_t6_cores/c08_v7",
    }

    # 1. Re-run Class 2 Fixed Toggle Rate with proper "%" unit suffix!
    for ver, pdir in targets.items():
        (pdir / "q.sdc").write_text("create_clock -name clk -period 20.000 [get_ports {clk}]\nderive_clock_uncertainty\n", encoding="utf-8")
        qflow.run_stage([qflow.QSTA, "q"], pdir, pdir / "sta_pow_c2fix.log")
        for tr in (12.5, 25.0):
            tag = f"c2_fix_{str(tr).replace('.','p')}_50m"
            cmd = [
                qflow.QPOW, "q", "--voltage=1100",
                "--use_vectorless_estimation=off",
                f"--default_toggle_rate={tr}%",
                f"--default_input_io_toggle_rate={tr}%",
            ]
            rc, dt = qflow.run_stage(cmd, pdir, pdir / f"pow_{tag}.log")
            for ext in ("rpt", "summary"):
                src = pdir / f"q.pow.{ext}"
                if src.exists():
                    shutil.copy2(src, pdir / f"pow_{tag}.{ext}")
            parsed = parse_pow_rpt_full(pdir / f"pow_{tag}.rpt", pdir / f"pow_{tag}.summary")
            print(f"[FIX C2 {ver:11s} {tr:4.1f}%] rc={rc} ({dt:.1f}s) total={parsed['total_mw']} mW "
                  f"(dyn={parsed['core_dyn_mw']}, stat={parsed['core_static_mw']}, io={parsed['io_mw']})", flush=True)
        (pdir / "q.sdc").write_text("create_clock -name clk -period 10.000 [get_ports {clk}]\nderive_clock_uncertainty\n", encoding="utf-8")

    # 2. Re-parse ALL runs in power_energy_results.json with exact coverage & block/hierarchy breakdown
    for r in data["runs"]:
        pdir = targets[r["ver"]]
        tag = r["tag"]
        parsed = parse_pow_rpt_full(pdir / f"pow_{tag}.rpt", pdir / f"pow_{tag}.summary")
        r["total_mw"] = parsed["total_mw"]
        r["core_dyn_mw"] = parsed["core_dyn_mw"]
        r["core_static_mw"] = parsed["core_static_mw"]
        r["io_mw"] = parsed["io_mw"]
        r["blocks"] = parsed["blocks"]
        r["coverage"] = parsed["coverage"]
        r["sim_coverage_pct"] = parsed["coverage"]["total_pct"]
        r["confidence"] = parsed["confidence"]
        r["hierarchy_top"] = parsed["hierarchy_top"]
        if r.get("class") == "Class3_VCD":
            print(f"[REPARSE C3 {r['ver']:10s} {r['workload']:6s}] total={r['total_mw']} mW dyn={r['core_dyn_mw']} mW "
                  f"cov(tot/pin/reg/comb)={r['coverage']['total_pct']}%/{r['coverage']['pin_pct']}%/{r['coverage']['reg_pct']}%/{r['coverage']['comb_pct']}% "
                  f"E_tot={r.get('total_energy_uj')} uJ E_dyn={r.get('dyn_energy_uj')} uJ")

    pjson.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    print("[DONE] Updated 08_power/power_energy_results.json with Class 2 + exact VCD coverage + block/hierarchy power!")


if __name__ == "__main__":
    main()
