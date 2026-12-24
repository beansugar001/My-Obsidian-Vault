#!/usr/bin/env python3
"""
N8-O1 Full-Scale Vivado XSim Runner (Serial, Disk-Guarded, Resumable, Bit-Exact Verified).
Runs:
  1. full_adp_A0 (R4 frozen FW11.hex, 80 rounds x 8000 samples)
  2. full_adp_A1 (Optimized A1, 80 rounds x 8000 samples)
  3. full_crc_C0 (R4 frozen FW01.hex, 3 segments x 250 rounds x 32 KiB)
  4. full_crc_C2 (Optimized C2 4-word unroll, 3 segments x 250 rounds x 32 KiB)
"""
import json, sys, time
from datetime import datetime
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, r"D:\CY_SIM\N8O1\20261223_1246\work")
import gen_build_and_diag as g

BASE = g.BASE
STATUS_P = BASE / "work" / "full_status.json"

def eval_metric(tot_cyc: int, units: int, paper_c: Fraction, paper_rate: Fraction, rate_num: int) -> dict:
    c_frac = Fraction(tot_cyc, units)
    rate_frac = Fraction(rate_num, 1) / c_frac
    c_diff_frac = (c_frac - paper_c) / paper_c * 100
    r_diff_frac = (rate_frac - paper_rate) / paper_rate * 100
    c_in5 = (abs(c_frac - paper_c) * 20 <= abs(paper_c))
    r_in5 = (abs(rate_frac - paper_rate) * 20 <= abs(paper_rate))
    return {
        "tot_cyc": tot_cyc,
        "units": units,
        "cyc_per_unit": round(float(c_frac), 6),
        "cyc_diff_pct": round(float(c_diff_frac), 4),
        "cyc_in_5pct": c_in5,
        "rate_16mhz": round(float(rate_frac), 4),
        "rate_diff_pct": round(float(r_diff_frac), 4),
        "rate_in_5pct": r_in5,
        "both_in_5pct": (c_in5 and r_in5),
    }

def main():
    sdir = g.ensure_snapshot()
    pc_ref = json.loads((BASE / "pc_ref/pc_ref_summary.json").read_text(encoding="utf-8"))
    adp_words = json.loads((BASE / "pc_ref/adpcm_ref_words.json").read_text(encoding="utf-8"))

    status = json.loads(STATUS_P.read_text(encoding="utf-8")) if STATUS_P.exists() else {"runs": {}}

    queue = [
        ("full_adp_A0", "adpcm", g.R4_ROOT / "engine/table08/images/FW11.hex", "7f4"),
        ("full_adp_A1", "adpcm", g.CANDS / "adp_A1_full80/adp_A1_full80.hex", "ff4"),
        ("full_crc_C0", "crc32", g.R4_ROOT / "engine/table08/images/FW01.hex", "3f4"),
        ("full_crc_C2", "crc32", g.CANDS / "crc_C2_full250/crc_C2_full250.hex", "7f4"),
    ]

    only = set(sys.argv[1:])
    for rname, kind, hex_p, park_hex in queue:
        if only and rname not in only:
            continue
        if status["runs"].get(rname, {}).get("verified") is True:
            print(f"[SKIP VERIFIED] {rname}", flush=True)
            continue
        c_gb, d_gb = g.check_disks()
        print(f"[{datetime.now().strftime('%H:%M:%S')}] START {rname} | C={c_gb}GB D={d_gb}GB | ROM={hex_p.name} PARK={park_hex}", flush=True)
        res = g.run_xsim(sdir, rname, hex_p, park_hex, boot=0)
        v = res["vals"]
        rec = {
            "run": rname, "kind": kind, "rom": str(hex_p), "park_hex": park_hex,
            "finished_at": datetime.now().isoformat(),
            "wall_sec": res["wall_sec"], "total_cycles": res["total_cycles"],
            "throughput_cps": res["throughput_cps"],
            "stores": res["stores"], "loads": res["loads"], "mmio": res["mmio"],
            "c_gb_start": res["c_gb"], "d_gb_start": res["d_gb"],
            "c_gb_end": g.check_disks()[0], "d_gb_end": g.check_disks()[1],
            "log": res["log"], "ram_txt": res["ram_txt"],
            "vals": v,
        }
        if kind == "adpcm":
            assert v["M0"] == 0x41445032 and v["M15"] == 0x41445032 and v["E15"] == 0x41445032
            assert v["M2"] == 8000 and v["M3"] == 80 and v["M4"] == 80 and v["E0"] == 80 and v["E6"] == 80
            assert v["E4"] == 5717 and v["E5"] == 41 and v["E10"] == 5717 and v["E11"] == 41
            assert v["E12"] == pc_ref["adpcm"]["enc_chk_u32"] and v["E13"] == pc_ref["adpcm"]["dec_chk_u32"] and v["E14"] == pc_ref["adpcm"]["in_chk_u32"]
            assert ((v["E2"] - v["E1"]) & 0xFFFFFFFF) == v["E3"]
            assert ((v["E8"] - v["E7"]) & 0xFFFFFFFF) == v["E9"]
            g.verify_adpcm_ram_exact(Path(res["ram_txt"]), adp_words)
            rec["ram_exact_match"] = True
            rec["enc_eval"] = eval_metric(v["E3"], 640000, Fraction(45, 1), Fraction(356, 1), 16000)
            rec["dec_eval"] = eval_metric(v["E9"], 640000, Fraction(42, 1), Fraction(381, 1), 16000)
            rec["verified"] = True
            print(f"[DONE {rname}] wall={res['wall_sec']}s ({res['throughput_cps']:.0f} cyc/s) | "
                  f"ENC={rec['enc_eval']['cyc_per_unit']:.4f} cyc/smp ({rec['enc_eval']['rate_16mhz']:.2f} ksps, both_in5={rec['enc_eval']['both_in_5pct']}) | "
                  f"DEC={rec['dec_eval']['cyc_per_unit']:.4f} cyc/smp ({rec['dec_eval']['rate_16mhz']:.2f} ksps, both_in5={rec['dec_eval']['both_in_5pct']})", flush=True)
        else:
            exp_crc = pc_ref["crc32_250"]["final_crc_u32"]
            assert v["M0"] == 0x43524333 and v["M15"] == 0x43524333 and v["E15"] == 0x43524333
            assert v["M2"] == 32768 and v["M3"] == 250 and v["M4"] == 250 and v["E4"] == 250 and v["E9"] == 250 and v["E14"] == 250
            assert v["M5"] == exp_crc and v["E0"] == exp_crc and v["E5"] == exp_crc and v["E10"] == exp_crc
            assert ((v["M7"] - v["M6"]) & 0xFFFFFFFF) == v["M8"] and v["M8"] == v["E3"]
            assert ((v["E2"] - v["E1"]) & 0xFFFFFFFF) == v["E3"]
            assert ((v["E7"] - v["E6"]) & 0xFFFFFFFF) == v["E8"]
            assert ((v["E12"] - v["E11"]) & 0xFFFFFFFF) == v["E13"]
            rec["crc_A1_eval"] = eval_metric(v["M8"], 8192000, Fraction(8, 1), Fraction(2, 1), 16)
            rec["crc_B_cyc"] = v["E8"]
            rec["crc_A2_cyc"] = v["E13"]
            rec["verified"] = True
            print(f"[DONE {rname}] wall={res['wall_sec']}s ({res['throughput_cps']:.0f} cyc/s) | "
                  f"A1={rec['crc_A1_eval']['cyc_per_unit']:.6f} cyc/B ({rec['crc_A1_eval']['rate_16mhz']:.4f} MB/s, both_in5={rec['crc_A1_eval']['both_in_5pct']}) | "
                  f"B={v['E8']} A2={v['E13']}", flush=True)

        status["runs"][rname] = rec
        STATUS_P.write_text(json.dumps(status, indent=2, ensure_ascii=False), encoding="utf-8")

if __name__ == "__main__":
    main()
