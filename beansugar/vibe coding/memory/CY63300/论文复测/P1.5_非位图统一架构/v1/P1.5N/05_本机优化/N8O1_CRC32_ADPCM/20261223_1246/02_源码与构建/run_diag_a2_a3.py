#!/usr/bin/env python3
"""Finish A2 & A3 2-round diagnostics and save complete diag_summary.json."""
import json, sys
from pathlib import Path

sys.path.insert(0, r"D:\CY_SIM\N8O1\20261223_1246\work")
import gen_build_and_diag as g

BASE = g.BASE
sdir = g.ensure_snapshot()
pc_ref = json.loads((BASE / "pc_ref/pc_ref_summary.json").read_text(encoding="utf-8"))
adp_words = json.loads((BASE / "pc_ref/adpcm_ref_words.json").read_text(encoding="utf-8"))
adp_ld_13f0 = "ENTRY(_start)\nSECTIONS {\n  . = 0x00000000;\n  .text : { *(.text) }\n  .rodata.tbl : { *(.rodata.tbl) }\n  . = 0x000013f0;\n  .text.park : { *(.text.park) }\n}\n"

# Rebuild A2 (diag2 + full80) with fixed pointer increment, and run diag2 for A2 & A3
for rds, tag in [(2, "diag2"), (80, "full80")]:
    name = f"adp_A2_{tag}"
    cdir = g.CANDS / name
    sp = cdir / f"{name}.S"
    sp.write_text(g.make_adpcm_src("A2", rds, 0x13F4), encoding="utf-8")
    g.build_asm(name, [sp], adp_ld_13f0, cdir)

diag = {}
for var in ("A2", "A3"):
    hp = g.CANDS / f"adp_{var}_diag2" / f"adp_{var}_diag2.hex"
    res = g.run_xsim(sdir, f"diag_adp_{var}", hp, "13f4", boot=0)
    v = res["vals"]
    assert v["M0"] == 0x41445032 and v["E0"] == 2 and v["E6"] == 2
    assert v["E4"] == 5717 and v["E5"] == 41 and v["E10"] == 5717 and v["E11"] == 41, f"{var} final state bad: {v}"
    assert v["E12"] == pc_ref["adpcm"]["enc_chk_u32"] and v["E13"] == pc_ref["adpcm"]["dec_chk_u32"] and v["E14"] == pc_ref["adpcm"]["in_chk_u32"]
    g.verify_adpcm_ram_exact(Path(res["ram_txt"]), adp_words)
    enc_c = v["E3"] / 16000.0
    dec_c = v["E9"] / 16000.0
    diag[var] = {"E3_enc": v["E3"], "enc_cyc_smp": round(enc_c, 6), "E9_dec": v["E9"], "dec_cyc_smp": round(dec_c, 6), "ram_exact_match": True, "wall_sec": res["wall_sec"]}
    print(f"[DIAG ADP {var}] enc={enc_c:.4f} cyc/smp (E3={v['E3']}) | dec={dec_c:.4f} cyc/smp (E9={v['E9']}) | RAM_EXACT=PASS | wall={res['wall_sec']}s", flush=True)

(BASE / "work/diag_adp_a2_a3.json").write_text(json.dumps(diag, indent=2), encoding="utf-8")
