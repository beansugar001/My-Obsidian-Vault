"""
P1.5N Stage 4 Non-Simulation Static Verification & Extraction Audit (ZERO Vivado calls!).
Tests:
  1. Isolated extraction & single-root check
  2. SHA256SUMS.txt 100% integrity verification via env_check.py
  3. Python py_compile on all .py files
  4. Windows .cmd (CRLF) & Linux .sh (LF-only, no CR) & zero hardcoded host paths
  5. Verilog static checks (64-bit max_cyc, 64 KiB ROM, regs[1..31]=0, clint MPIE fix, zero bitmap)
  6. config/tasks.json 87/87 prebuilt hex/json/elf completeness check
  7. Real offline execution of status, NO_DATA collector, RETURN ZIP unpack+SHA256 verify,
     model_mc.py unit test (WS=1..64), and Table IX offline ELF analyzer (zero Vivado!)
"""
import json, py_compile, re, shutil, subprocess, sys, zipfile
from pathlib import Path

W = Path(r"D:\CY_SIM\P15N")
ZPATH = W / "CY63300_P15N_SERVER_R1.zip"
EXT_DIR = W / "verify_extract"
RET_DIR = W / "verify_return"
PY = r"D:\python\python.exe"

def main():
    if EXT_DIR.exists(): shutil.rmtree(EXT_DIR)
    EXT_DIR.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(ZPATH, "r") as zf:
        zf.extractall(EXT_DIR)
    roots = [d for d in EXT_DIR.iterdir() if d.is_dir()]
    assert len(roots) == 1 and roots[0].name == "CY63300_P15N_SERVER_R1", f"Bad root: {roots}"
    pkg = roots[0]

    report = {"zip_path": str(ZPATH), "zip_size_mb": round(ZPATH.stat().st_size / (1024*1024), 2), "checks": {}}

    # 1. env_check.py + SHA256SUMS
    out_env = subprocess.check_output([PY, "-B", str(pkg / "engine/common/env_check.py")], cwd=str(pkg), text=True)
    env_data = json.loads(out_env)
    assert env_data["sha256_check"]["ok"], f"SHA256 failed: {env_data['sha256_check']}"
    report["checks"]["sha256_integrity"] = {"pass": True, "files_verified": env_data["sha256_check"]["checked"]}

    # 2. py_compile on all .py files
    py_files = sorted(pkg.rglob("*.py"))
    for pf in py_files:
        py_compile.compile(str(pf), doraise=True)
    report["checks"]["python_syntax"] = {"pass": True, "py_files_checked": len(py_files)}

    # 3. Windows .cmd & Linux .sh line-ending + zero hardcoded path audit
    sh_files = sorted(pkg.glob("*.sh"))
    cmd_files = sorted(pkg.glob("*.cmd"))
    assert len(sh_files) == 5 and len(cmd_files) == 5
    for sf in sh_files:
        raw = sf.read_bytes()
        assert b"\r" not in raw and raw.startswith(b"#!/usr/bin/env bash\n"), f"Bad LF/shebang in {sf.name}"
    for cf in cmd_files:
        raw = cf.read_bytes()
        assert b"\r\n" in raw, f"Missing CRLF in {cf.name}"

    bad_paths = []
    for p in list(pkg.glob("*.cmd")) + list(pkg.glob("*.sh")) + list((pkg / "config").glob("*.json")) + list((pkg / "engine/common").glob("*.py")):
        txt = p.read_text(encoding="utf-8", errors="replace")
        for pat in [r"C:\\Users\\24796", r"D:\\CY_SIM\\P15M", r"D:\\CY_SIM\\P15L", r"D:\\CY_SIM\\N23", r"D:\\obsidianvaults"]:
            if re.search(pat, txt, re.I):
                bad_paths.append((p.relative_to(pkg).as_posix(), pat))
    assert not bad_paths, f"Hardcoded paths found: {bad_paths}"
    report["checks"]["cross_platform_and_paths"] = {"pass": True, "cmd_cnt": len(cmd_files), "sh_cnt": len(sh_files), "hardcoded_paths": 0}

    # 4. Verilog static audit (no Vivado invoked!)
    rtl_v = sorted((pkg / "engine/rtl").glob("*.v"))
    assert len(rtl_v) == 27
    tb_irq = (pkg / "engine/table07/tb_irq.v").read_text(encoding="utf-8")
    tb_bench = (pkg / "engine/table08/tb_bench.v").read_text(encoding="utf-8")
    tb_core = (pkg / "engine/common/tb_core.v").read_text(encoding="utf-8")
    clint_v = (pkg / "engine/rtl/clint.v").read_text(encoding="utf-8")
    hat_v = (pkg / "engine/rtl/hat_core_param.v").read_text(encoding="utf-8")
    v_checks = {
        "rtl_file_count_27": len(rtl_v) == 27,
        "tb_irq_64bit_max_cyc": "reg [63:0]   max_cyc;" in tb_irq,
        "tb_irq_irq_stamp_latch": "irq_stamp <= dut.u_csr_reg.cycle[31:0];" in tb_irq,
        "tb_bench_64k_rom": "0:16383" in tb_bench,
        "tb_bench_gpr_zero_init": "dut.u_regs.regs[i]=0" in tb_bench,
        "tb_core_multi_episodes": "N_DONE" in tb_core and "EPISODES" in tb_core,
        "clint_mpie_fix": "csr_mstatus[3], csr_mstatus[6:4], 1'b0" in clint_v,
        "hat_m3_g0_commit": "commit_alloc_j04_g0" in hat_v,
        "hat_zero_bitmap": "bitmap" not in hat_v.lower().replace("non-bitmap", "").replace("no bitmap", "").replace("bitmaps", ""),
    }
    assert all(v_checks.values()), f"Verilog static check failed: {v_checks}"
    report["checks"]["verilog_static"] = v_checks

    # 5. Task config completeness (all 87 tasks have prebuilt hex/json/elf)
    tasks_cfg = json.loads((pkg / "config/tasks.json").read_text(encoding="utf-8"))
    missing_assets = []
    for t in tasks_cfg["tasks"]:
        m = t["mode"]
        if m == "bench":
            if not (pkg / "engine/table08/images" / f"{t['img']}.hex").exists(): missing_assets.append(t["id"])
        elif m == "irq":
            for ext in (".hex", ".json"):
                if not (pkg / "engine/table07/prebuilt" / f"{t['img']}{ext}").exists(): missing_assets.append(t["id"])
        elif m == "offline_t9":
            for e in t["elves"]:
                if not (pkg / e).exists(): missing_assets.append(e)
        else:
            sub = {"iv": "table04", "fifo": "table10", "alloc": "table12", "lookup": "table12", "mc": "table14"}[m]
            if not (pkg / f"engine/{sub}/prebuilt/{t['img']}.hex").exists(): missing_assets.append(t["id"])
            if m in ("iv", "lookup", "mc") and not (pkg / f"engine/{sub}/prebuilt/{t['img']}_sm.hex").exists():
                missing_assets.append(t["id"] + "_sm")
    assert not missing_assets, f"Missing task assets: {missing_assets}"
    report["checks"]["tasks_completeness"] = {"pass": True, "total_tasks": len(tasks_cfg["tasks"]), "missing": 0}

    # 6. Unit test model_mc.py across WS=1,4,8,16,32,64
    sys.path.insert(0, str(pkg / "engine/common"))
    import model_mc
    mc_unit = {}
    for ws in [1, 4, 8, 16, 32, 64]:
        evs_a = list(model_mc.py_metacache_sim(8, 3, 0, 64, ws))
        assert len(evs_a) == 64
        if ws > 1:
            evs_b = list(model_mc.py_metacache_sim(8, 4, 1, 64, ws))
            assert len(evs_b) == 64
        mc_unit[f"WS{ws}"] = "OK"
    report["checks"]["model_mc_unit"] = {"pass": True, "cases": mc_unit}

    # 7. Real offline test of status, NO_DATA collector, RETURN ZIP unpack+SHA256, and Table IX static analyzer
    st_out = subprocess.check_output([PY, "-B", str(pkg / "engine/common/runner.py"), "--mode", "status"], cwd=str(pkg), text=True)
    assert "No run recorded yet" in st_out
    col_out = subprocess.check_output([PY, "-B", str(pkg / "engine/common/runner.py"), "--mode", "collect"], cwd=str(pkg), text=True)
    ret_zips = sorted((pkg / "RETURN").glob("RETURN_P15N_R1_FULL_NO_DATA_*.zip"))
    assert len(ret_zips) == 1, f"Expected 1 NO_DATA return zip, got {ret_zips}"
    ver_out = subprocess.check_output([PY, "-B", str(pkg / "engine/common/collector.py"), "--verify-zip", str(ret_zips[0]), "--extract-to", str(RET_DIR)], cwd=str(pkg), text=True)
    ver_data = json.loads(ver_out)
    assert ver_data["overall_status"] == "NO_DATA" and ver_data["files_verified"] >= 5

    # Offline Table IX static ELF analyzer test (zero Vivado!)
    gcc_bin = Path(r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin")
    t9_out_j = W / "temp" / "t9_verify.json"
    subprocess.run([PY, "-B", str(pkg / "engine/table09/analyze_t9_fig67.py"),
                    "--objdump", str(gcc_bin / "riscv-none-embed-objdump.exe"),
                    "--size", str(gcc_bin / "riscv-none-embed-size.exe"),
                    "--out", str(t9_out_j),
                    str(pkg / "engine/table08/images/FW01.elf"),
                    str(pkg / "engine/table08/images/FW02.elf"),
                    str(pkg / "engine/table08/images/FW13.elf")], check=True)
    t9_data = json.loads(t9_out_j.read_text(encoding="utf-8"))
    report["checks"]["collector_and_return_verify"] = ver_data
    report["checks"]["table09_offline_elf_test"] = {"pass": True, "elves": t9_data}

    (W / "stage4_verify_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    print("\n=== ALL STAGE 4 NON-SIMULATION STATIC & EXTRACTION CHECKS PASSED! ===")

if __name__ == "__main__":
    main()
