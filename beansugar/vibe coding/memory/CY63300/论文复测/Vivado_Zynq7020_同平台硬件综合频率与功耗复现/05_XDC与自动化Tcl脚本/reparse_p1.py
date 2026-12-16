import json, sys
from pathlib import Path
sys.path.insert(0, r"D:\project\RISCV-63300\_analysis\vivado_sehtag_20261215\scripts")
import vivado_flow as vf

for rid in ["c01_base_clean", "c02_v3_direct", "c03_v3_xil_h256_m8", "c04_v7_direct", "c05_v7_xil_h256_m8", "c06_orig", "c07_orig_on"]:
    rd = vf.WORK / "runs" / rid
    s = json.loads((rd / "summary.json").read_text(encoding="utf-8"))
    if s["status"] == "OK":
        s["timing"] = vf.parse_timing(rd / "timing_summary.rpt", rd / "timing_setup.rpt", s["config"]["period_ns"])
        (rd / "summary.json").write_text(json.dumps(s, indent=2, ensure_ascii=False), encoding="utf-8")
        arch_s = Path(s["archive_dir"]) / "summary.json"
        if arch_s.parent.exists():
            arch_s.write_text(json.dumps(s, indent=2, ensure_ascii=False), encoding="utf-8")
        tm = s["timing"]
        u = s["util_impl"]
        p = s["power_target"]
        p5 = s["power_50m"]
        print(
            f"{rid:20s} | LUT={u.get('slice_luts'):5d} FF={u.get('slice_regs'):5d} "
            f"BRAM={str(u.get('bram_tile')):4s} DSP={u.get('dsp'):2d} | "
            f"Fmax={tm.get('fmax_est_mhz'):6.2f} WNS={tm.get('wns_ns'):7.3f} WHS={tm.get('whs_ns'):6.3f} "
            f"Lv={tm.get('crit_levels')} | P100={p.get('total_on_chip_w')}W P50={p5.get('total_on_chip_w')}W"
        )
        print(f"    CRIT: {tm.get('crit_source')} => {tm.get('crit_dest')}")
    else:
        print(f"{rid:20s} | FAIL: {s.get('errors')[:3]}")
