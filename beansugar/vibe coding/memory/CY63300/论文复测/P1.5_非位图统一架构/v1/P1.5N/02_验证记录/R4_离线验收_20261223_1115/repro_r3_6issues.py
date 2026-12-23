#!/usr/bin/env python3
"""Minimal reproducible evidence of all 6 R3 defects (NO Vivado/XSim calls)."""
import importlib.util, json, shutil, sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

R3_ROOT = Path(r"D:\CY_SIM\P15N_R4_20261223_1108\r3_ref\CY63300_P15N_SERVER_R3")
OUT_DIR = Path(r"D:\CY_SIM\P15N_R4_20261223_1108\offline_test")
OUT_DIR.mkdir(parents=True, exist_ok=True)
GCC_BIN = Path(r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin")
OBJDUMP = str(GCC_BIN / "riscv-none-embed-objdump.exe")
SIZE_T  = str(GCC_BIN / "riscv-none-embed-size.exe")

sys.path.insert(0, str(R3_ROOT / "engine/common"))
import validators, env_check

def loadmod(p: Path):
    spec = importlib.util.spec_from_file_location(p.stem, p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

report = {}

# Issue 1: Table IV unknown x/X treated as 0 -> false PASS
i1 = {}
for m1, m4 in [("x", "0"), ("0", "x"), ("0", "1"), ("0", "0")]:
    log = f"REGION_END mbox0=200000 mbox1={m1} mbox2=100000 mbox4={m4}\nSIM_PASS cyc=1\nN_DONE\n"
    res = validators.validate_iv(log, 1, True, 100000)
    i1[f"mbox1={m1},mbox4={m4}"] = {"status": res["status"], "measured": res.get("measured"), "note": res.get("note")}
report["issue1_t4_unknown_x"] = i1

# Issue 2: Table IV ex_lat conflated (BASE=0.0, R5-R10=net)
i2 = {}
r_base = validators.validate_iv("REGION_END mbox0=200000 mbox1=0 mbox2=100000 mbox4=0\nSIM_PASS cyc=1\nN_DONE\n", 1, True, 100000)
r_r6 = validators.validate_iv("REGION_END d_sec_stall=0 d_csr_7c3=0 mbox0=200000 mbox1=0 mbox2=100000 mbox4=0\nSIM_PASS cyc=1\nN_DONE\n", 6, False, 100000)
i2["R1_BASE_ex_lat"] = r_base["details"]["ex_lat"]
i2["R6_SEH_ex_lat_equals_net"] = {"net": r_r6["details"]["net"], "ex_lat": r_r6["details"]["ex_lat"]}
report["issue2_t4_ex_lat_conflation"] = i2

# Issue 3: Table IX add instructions dropped + gnu size text vs .text
t9 = loadmod(R3_ROOT / "engine/table09/analyze_t9_fig67.py")
i3 = {}
for fn in ["FW01.elf", "FW02.elf", "FW13.elf"]:
    i3[fn] = t9.analyze_elf(R3_ROOT / "engine/table08/images" / fn, OBJDUMP, SIZE_T)
report["issue3_t9_add_dropped"] = i3

# Issue 4: Fig.7 KeyError on 'static_insns'
fig = loadmod(R3_ROOT / "engine/figures/run_fig6_fig7_byos.py")
with TemporaryDirectory(dir=OUT_DIR) as td:
    tdp = Path(td)
    (tdp / "work/spec_byos").mkdir(parents=True)
    (tdp / "engine/figures").mkdir(parents=True)
    (tdp / "engine/figures/fig6_fig7_manifest.json").write_text(json.dumps({"benchmarks_9": ["unit_pair"]}), encoding="utf-8")
    shutil.copy2(R3_ROOT / "engine/table08/images/FW01.elf", tdp / "work/spec_byos/unit_pair_base.elf")
    shutil.copy2(R3_ROOT / "engine/table08/images/FW01.elf", tdp / "work/spec_byos/unit_pair_sehtag.elf")
    with patch.object(fig, "ROOT", tdp), patch.object(sys, "argv", ["fig7", OBJDUMP, SIZE_T]):
        try:
            fig.main()
            report["issue4_fig7_interface"] = {"error": None}
        except Exception as e:
            report["issue4_fig7_interface"] = {"error_type": type(e).__name__, "error_msg": str(e)}

# Issue 5: +-5% exact boundary float precision error (4.2/4.0 and 3.8/4.0)
i5 = {}
for m, p in [(4.2, 4.0), (3.8, 4.0), (4.2001, 4.0), (3.7999, 4.0), (10.5, 10.0), (9.5, 10.0)]:
    raw, disp, in5 = validators.calc_diff(m, p)
    i5[f"{m}_vs_{p}"] = {"raw": raw, "disp": disp, "within_5pct": in5}
report["issue5_5pct_float_boundary"] = i5

# Issue 6: Editing config/server.json max_workers breaks SHA256SUMS.txt
with TemporaryDirectory(dir=OUT_DIR) as td:
    tdp = Path(td)
    shutil.copytree(R3_ROOT / "config", tdp / "config")
    shutil.copy2(R3_ROOT / "SHA256SUMS.txt", tdp / "SHA256SUMS.txt")
    sp = tdp / "config/server.json"
    sp.write_text(sp.read_text(encoding="utf-8").replace('"max_workers": 4', '"max_workers": 2'), encoding="utf-8")
    with patch.object(env_check, "ROOT", tdp):
        chk = env_check.verify_sha256sums()
        report["issue6_server_json_sha_mismatch"] = [m for m in chk["mismatches"] if "server.json" in m]

out_p = OUT_DIR / "r3_repro_evidence.json"
out_p.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
print(json.dumps(report, indent=2, ensure_ascii=False))
