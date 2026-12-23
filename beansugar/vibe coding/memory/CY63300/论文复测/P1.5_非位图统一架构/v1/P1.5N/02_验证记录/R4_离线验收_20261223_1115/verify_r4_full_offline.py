#!/usr/bin/env python3
"""
Independent Offline Verification Suite for CY63300_P15N_SERVER_R4.zip (NO Vivado/XSim/Hardware).
Extracts final ZIP to a brand-new path WITH SPACES and verifies all 6 fixes + full regression.
"""
import collections, csv, hashlib, importlib.util, io, json, os, re, shutil, subprocess, sys, zipfile
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

BASE = Path(r"D:\CY_SIM\P15N_R4_20261223_1108")
ZPATH = BASE / "CY63300_P15N_SERVER_R4.zip"
EXT_PARENT = BASE / "final_extract_test" / "R4 Final Extract With Space"
OUT_DIR = BASE / "offline_test"
ARCH_N = Path(r"D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\P1.5_非位图统一架构\v1\P1.5N")
HIST_P15M = Path(r"D:\CY_SIM\P15M")
GCC_BIN = Path(r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin")
OBJDUMP = str(GCC_BIN / "riscv-none-embed-objdump.exe")
SIZE_T = str(GCC_BIN / "riscv-none-embed-size.exe")
PY = sys.executable

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for ch in iter(lambda: f.read(65536), b""):
            h.update(ch)
    return h.hexdigest()

def loadmod(p: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def main():
    assert ZPATH.exists(), f"Missing {ZPATH}"
    if EXT_PARENT.exists():
        shutil.rmtree(EXT_PARENT)
    EXT_PARENT.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(ZPATH, "r") as zf:
        assert zf.testzip() is None
        zf.extractall(EXT_PARENT)
    roots = [d for d in EXT_PARENT.iterdir() if d.is_dir()]
    assert len(roots) == 1 and roots[0].name == "CY63300_P15N_SERVER_R4", f"Bad roots: {roots}"
    pkg = roots[0]

    # Import ONLY from extracted copy
    sys.path.insert(0, str(pkg / "engine/common"))
    import validators, collector, runner, env_check, model_mc
    t9 = loadmod(pkg / "engine/table09/analyze_t9_fig67.py", "t9_r4")
    fig7 = loadmod(pkg / "engine/figures/run_fig6_fig7_byos.py", "fig7_r4")

    results = {"zip_sha256": sha256_file(ZPATH), "extracted_root": str(pkg), "checks": {}}

    # 0. Package integrity & inventory check
    sha_chk = env_check.verify_sha256sums()
    assert sha_chk["ok"] and sha_chk["checked"] == 526, f"SHA fail: {sha_chk}"
    tasks = json.loads((pkg / "config/tasks.json").read_text(encoding="utf-8"))["tasks"]
    assert len(tasks) == 94 and len({t["id"] for t in tasks}) == 94
    assert sum(bool(t.get("smoke")) for t in tasks) == 16
    hex_files = list((pkg / "engine").rglob("*.hex"))
    assert len(hex_files) == 95
    for hf in hex_files:
        b = b"".join(int(w, 16).to_bytes(4, "little") for w in hf.read_text(encoding="utf-8").split())
        x = hf.with_suffix(".bin").read_bytes()
        assert x == b[:len(x)] and hf.with_suffix(".elf").exists(), f"HEX/BIN mismatch: {hf}"
    raw_csv = list(csv.DictReader((ARCH_N / "03_输入核验.csv").open(encoding="utf-8-sig")))
    ref_ok = sum(sha256_file(Path(row[k])).upper() == row[v] for row in raw_csv
                 for k, v in [("入口源码", "入口SHA256"), ("匹配BIN", "固件SHA256"), ("历史采样JSON", "采样SHA256")])
    assert ref_ok == 54
    results["checks"]["0_package_inventory"] = {"status": "PASS", "sha_checked": sha_chk["checked"], "tasks": 94, "smoke": 16, "hex_bin": 95, "archive_refs": 54}

    # =========================================================================
    # FIX 1: Table IV rejects MISSING / EMPTY / x / X / z / Z / unknown bits /
    #        invalid text / out-of-range, accepts valid 0, allows unused regs,
    #        rejects bad 2nd region on R8-R10, excludes FAIL from summary stats.
    # =========================================================================
    f1_cases = {}
    # Required 4-case BASE R1 matrix
    for m1, m4, exp_st in [("x", "0", "FAIL"), ("0", "x", "FAIL"), ("0", "1", "FAIL"), ("0", "0", "PASS")]:
        log = f"REGION_END mbox0=200000 mbox1={m1} mbox2=100000 mbox4={m4} mbox3=x mbox5=z\nSIM_PASS cyc=1\nN_DONE\n"
        r = validators.validate_iv(log, 1, True, 100000, task_id="IV_R01_BASE")
        assert r["status"] == exp_st, f"Fix1 matrix ({m1},{m4}) got {r}"
        if exp_st == "FAIL":
            assert r.get("measured") is None and "error_detail" in r and r["error_detail"]["task_id"] == "IV_R01_BASE"
        f1_cases[f"BASE_R1_m1={m1}_m4={m4}"] = r["status"]

    # Additional bad values on mandatory fields
    bad_vals = [
        ("missing_mbox1", "REGION_END mbox0=200000 mbox2=100000 mbox4=0\nSIM_PASS cyc=1\n"),
        ("empty_mbox1", "REGION_END mbox0=200000 mbox1= mbox2=100000 mbox4=0\nSIM_PASS cyc=1\n"),
        ("upper_X", "REGION_END mbox0=200000 mbox1=X mbox2=100000 mbox4=0\nSIM_PASS cyc=1\n"),
        ("lower_z", "REGION_END mbox0=200000 mbox1=z mbox2=100000 mbox4=0\nSIM_PASS cyc=1\n"),
        ("upper_Z", "REGION_END mbox0=200000 mbox1=Z mbox2=100000 mbox4=0\nSIM_PASS cyc=1\n"),
        ("mixed_bit_x", "REGION_END mbox0=200000 mbox1=12x4 mbox2=100000 mbox4=0\nSIM_PASS cyc=1\n"),
        ("alpha_text", "REGION_END mbox0=200000 mbox1=abc mbox2=100000 mbox4=0\nSIM_PASS cyc=1\n"),
        ("mbox0_zero", "REGION_END mbox0=0 mbox1=0 mbox2=100000 mbox4=0\nSIM_PASS cyc=1\n"),
        ("mbox1_gt_mbox0", "REGION_END mbox0=200000 mbox1=200001 mbox2=100000 mbox4=0\nSIM_PASS cyc=1\n"),
        ("mbox1_neg", "REGION_END mbox0=200000 mbox1=-1 mbox2=100000 mbox4=0\nSIM_PASS cyc=1\n"),
        ("mbox2_below_min", "REGION_END mbox0=200000 mbox1=0 mbox2=99999 mbox4=0\nSIM_PASS cyc=1\n"),
        ("truncated_no_sim_pass", "REGION_END mbox0=200000 mbox1=0 mbox2=100000 mbox4=0\n"),
    ]
    for name, lg in bad_vals:
        r = validators.validate_iv(lg, 1, True, 100000, task_id="IV_R01_BASE")
        assert r["status"] == "FAIL" and r.get("measured") is None, f"Failed {name}: {r}"
        f1_cases[name] = r["note"]

    # R8, R9, R10 bad 2nd region must FAIL
    for rid in (8, 9, 10):
        lg = (
            "REGION_END d_sec_stall=0 d_csr_7c3=0 mbox0=200000 mbox1=0 mbox2=100000 mbox4=0\n"
            "REGION_END d_sec_stall=x d_csr_7c3=0 mbox0=200000 mbox1=0 mbox2=100000 mbox4=0\n"
            "SIM_PASS cyc=1\n"
        )
        r = validators.validate_iv(lg, rid, False, 100000, task_id=f"IV_R{rid:02d}_SEH")
        assert r["status"] == "FAIL" and r["error_detail"]["region"] == 1 and r["error_detail"]["field"] == "d_sec_stall"
        f1_cases[f"R{rid}_region1_bad_x"] = r["note"]

    # Valid hex 0x prefix NOT misclassified as unknown when allow_hex=True
    assert validators._parse_int_strict("0x1a2b", allow_hex=True) == ("OK", 0x1a2b)
    assert validators._parse_int_strict("0x1a2b", allow_hex=False) == ("UNKNOWN_XZ", None)
    results["checks"]["1_t4_unknown_rejection"] = {"status": "PASS", "cases_verified": len(f1_cases), "sample": f1_cases}

    # =========================================================================
    # FIX 2: Table IV separates software net, independent HW ex_lat (None/N/A),
    #        and 3 stall columns; P1.5M historical log replay check.
    # =========================================================================
    r_b1 = validators.validate_iv("REGION_END mbox0=700000 mbox1=0 mbox2=100000 mbox4=0\nSIM_PASS cyc=1\n", 1, True, 100000, 7.0)
    assert r_b1["status"] == "PASS" and r_b1["details"]["ex_lat"] is None and r_b1["details"]["stall_first_hit_ex"] is None
    r_s6 = validators.validate_iv("REGION_END d_sec_stall=0 d_csr_7c3=0 mbox0=200000 mbox1=0 mbox2=100000 mbox4=0\nSIM_PASS cyc=1\n", 6, False, 100000, 2.0)
    assert r_s6["status"] == "PASS" and r_s6["details"]["ex_lat"] is None and r_s6["details"]["net"] == 2.0
    # Zero hit events -> stall_first_hit_ex must be None (NOT max(1, 0))
    r_s1_nohit = validators.validate_iv(
        "REGION_END d_alloc=100000 d_alloc_ex=1176000 d_alloc_sec=1076000 d_alloc_first_ex=0 d_alloc_hit=0 d_csr_7c3=1940000 mbox0=1174500 mbox1=0 mbox2=100000 mbox4=0\nSIM_PASS cyc=1\n",
        1, False, 100000, 11.2
    )
    assert r_s1_nohit["status"] == "PASS" and r_s1_nohit["details"]["ex_lat"] == 11.76 and r_s1_nohit["details"]["stall_first_hit_ex"] is None

    # Replay P1.5M R1 historical log (read-only verification of 8.76 / 10.76 / 19.40)
    hist_r1 = (HIST_P15M / "04_m3_cand/sim_M3_HAT_G0/run_m4_seh_r1.txt").read_text(encoding="utf-8", errors="replace")
    r_hist1 = validators.validate_iv(hist_r1, 1, False, 100000, 11.2, task_id="HIST_R1_REPLAY_ONLY")
    assert r_hist1["status"] == "PASS"
    assert r_hist1["details"]["stall_first_hit_ex"] == 8.76
    assert r_hist1["details"]["stall_op_freeze"] == 10.76
    assert r_hist1["details"]["stall_csr7c3_window_proxy"] == 19.4
    # Formal threshold 100000 still rejects old P1.5M <100k traces (R3=99999, R4=99968, R7=99999, R9=99999)
    for old_r in (3, 4, 7, 9):
        old_txt = (HIST_P15M / f"04_m3_cand/sim_M3_HAT_G0/run_m4_seh_r{old_r}.txt").read_text(encoding="utf-8", errors="replace")
        rr_old = validators.validate_iv(old_txt, old_r, False, 100000)
        assert rr_old["status"] == "FAIL", f"Old <100k trace R{old_r} should fail formal threshold!"

    # Verify R4 packaged formal ELFs for R3, R4, R7, R9 embed >=100k ops (100002, 100096, 100008, 100008)
    elf_consts = {}
    for elf_n, exp_hex in [("t4_r03_seh.elf", "186a2"), ("t4_r04_seh.elf", "18700"), ("t4_r07_seh.elf", "186a8"), ("t4_r09_seh.elf", "186a8")]:
        dis = subprocess.check_output([OBJDUMP, "-d", str(pkg / "engine/table04/prebuilt" / elf_n)], text=True, errors="replace")
        assert exp_hex in dis.lower(), f"{elf_n} missing {exp_hex}"
        elf_consts[elf_n] = int(exp_hex, 16)
    results["checks"]["2_t4_metric_separation"] = {
        "status": "PASS", "base_ex_lat": r_b1["details"]["ex_lat"], "r6_ex_lat": r_s6["details"]["ex_lat"],
        "hist_r1_stalls_readonly": [8.76, 10.76, 19.4], "formal_elf_ops_verified": elf_consts
    }

    # =========================================================================
    # FIX 3: Table IX fixes `add` drop (233->239, 232->257, 243->252) +
    #        separate GNU size vs .text bytes + all 14 MiBench ELFs inventory.
    # =========================================================================
    t9_single_var = {}
    exp_t9 = {
        "FW01.elf": (239, 972, 956),
        "FW02.elf": (257, 1536, 1536),
        "FW13.elf": (252, 1024, 1008),
    }
    addr_diffs = {}
    for fn, (exp_n, exp_gnu, exp_dot) in exp_t9.items():
        elf = pkg / "engine/table08/images" / fn
        info = t9.analyze_elf(elf, OBJDUMP, SIZE_T)
        assert info["static_insns_rv32im"] == exp_n, f"{fn} count {info['static_insns_rv32im']} != {exp_n}"
        assert info["gnu_size_text_bytes"] == exp_gnu, f"{fn} gnu_size {info['gnu_size_text_bytes']} != {exp_gnu}"
        assert info["elf_dot_text_bytes"] == exp_dot, f"{fn} .text {info['elf_dot_text_bytes']} != {exp_dot}"
        assert info["unrecognized_lines"] == [], f"{fn} unrecognized: {info['unrecognized_lines']}"
        # Compute exact address diff vs old R3 greedy regex
        dis = subprocess.check_output([OBJDUMP, "-d", "-j", ".text", str(elf)], text=True, errors="replace")
        recovered = []
        in_data = False
        for ln in dis.splitlines():
            ms = re.match(r"^[0-9a-fA-F]+\s+<([^>]+)>:", ln)
            if ms:
                in_data = bool(t9.DATA_SYM_PAT.search(ms.group(1)))
                continue
            if in_data:
                continue
            m_new = t9._LINE_TAB_RE.match(ln) or t9._LINE_WORD_RE.match(ln)
            m_old = re.match(r"^\s+[0-9a-f]+:\s+([0-9a-f]+(?:\s+[0-9a-f]+)*)\s+(\S+)", ln)
            if m_new and len(m_new.group(2).replace(" ", "")) == 8 and not m_new.group(3).startswith("0x") and m_new.group(3) not in t9.DATA_MNEM and m_new.group(2) != "00000000":
                if m_old and len(m_old.group(1).replace(" ", "")) != 8:
                    recovered.append(f"0x{m_new.group(1).lower()}: {m_new.group(2)} {m_new.group(3)}")
        addr_diffs[fn] = recovered
        t9_single_var[fn] = info
    assert any("0x50: 00598b33 add" in s for s in addr_diffs["FW01.elf"]), f"0x50 add missing: {addr_diffs['FW01.elf']}"
    assert len(addr_diffs["FW01.elf"]) == 6 and len(addr_diffs["FW02.elf"]) == 25 and len(addr_diffs["FW13.elf"]) == 9

    all_14_t9 = [t9.analyze_elf(pkg / "engine/table08/images" / f"FW{i:02d}.elf", OBJDUMP, SIZE_T) for i in range(1, 15)]
    (OUT_DIR / "r4_table9_all14_and_diffs.json").write_text(
        json.dumps({"single_var_3": t9_single_var, "recovered_add_addresses": addr_diffs, "all_14_mibench_elves": all_14_t9}, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )
    results["checks"]["3_t9_add_and_dot_text"] = {
        "status": "PASS",
        "FW01": [239, 972, 956, 6], "FW02": [257, 1536, 1536, 25], "FW13": [252, 1024, 1008, 9],
        "all_14_elves_analyzed": len(all_14_t9)
    }

    # =========================================================================
    # FIX 4: Fig.7 paired ELF harness (same ELF -> 0%, diff ELF, missing side,
    #        empty dir, zero denominator, missing field, partial vs full 9).
    # =========================================================================
    with TemporaryDirectory(dir=OUT_DIR) as td:
        tdp = Path(td)
        # Empty / missing dir -> SKIPPED
        out_skip = fig7.run_byos(tdp / "nonexistent", ["bzip2"], OBJDUMP, SIZE_T)
        assert out_skip["status"] == "SKIPPED" and out_skip["geomean_static_expansion_pct"] is None

        # Same ELF pair -> 0.0% expansion; Different ELF pair -> exact direction & formula; Missing side -> FAIL
        bdir = tdp / "spec_byos"
        bdir.mkdir()
        shutil.copy2(pkg / "engine/table08/images/FW01.elf", bdir / "same_base.elf")
        shutil.copy2(pkg / "engine/table08/images/FW01.elf", bdir / "same_sehtag.elf")
        shutil.copy2(pkg / "engine/table08/images/FW01.elf", bdir / "diff_base.elf")
        shutil.copy2(pkg / "engine/table08/images/FW02.elf", bdir / "diff_sehtag.elf")
        shutil.copy2(pkg / "engine/table08/images/FW01.elf", bdir / "half_base.elf")
        out_mix = fig7.run_byos(bdir, ["same", "diff", "half"], OBJDUMP, SIZE_T)
        by_b = {r["benchmark"]: r for r in out_mix["benchmarks"]}
        assert by_b["same"]["status"] == "PASS" and by_b["same"]["static_expansion_pct"] == 0.0
        exp_diff_pct = round((257 - 239) / 239 * 100.0, 4)
        assert by_b["diff"]["status"] == "PASS" and by_b["diff"]["static_expansion_pct"] == exp_diff_pct
        assert by_b["half"]["status"] == "FAIL"
        assert out_mix["official_9_complete"] is False and out_mix["geomean_static_expansion_pct"] is None
        assert out_mix["partial_sample_count"] == 2

        # Zero denominator & missing field unit checks
        assert fig7.evaluate_pair("zero_b", {"static_insns_rv32im": 0, "isa": "RV32IM"}, {"static_insns_rv32im": 10, "isa": "RV32IM"})["status"] == "FAIL"
        assert fig7.evaluate_pair("miss_f", {"isa": "RV32IM"}, {"static_insns_rv32im": 10, "isa": "RV32IM"})["status"] == "FAIL"

        # Full 9-pair synthetic test -> official_9_complete=True, geomean=0.0
        bdir9 = tdp / "spec_byos_9"
        bdir9.mkdir()
        b9 = ["bzip2", "libquantum", "lbm", "sjeng", "astar", "hmmer", "mcf", "gobmk", "milc"]
        for bn in b9:
            shutil.copy2(pkg / "engine/table08/images/FW01.elf", bdir9 / f"{bn}_base.elf")
            shutil.copy2(pkg / "engine/table08/images/FW01.elf", bdir9 / f"{bn}_sehtag.elf")
        out_9 = fig7.run_byos(bdir9, b9, OBJDUMP, SIZE_T)
        assert out_9["official_9_complete"] is True and out_9["geomean_static_expansion_pct"] == 0.0
    results["checks"]["4_fig7_paired_interface"] = {"status": "PASS", "same_elf_pct": 0.0, "fw01_vs_fw02_pct": exp_diff_pct, "full9_geomean": 0.0}

    # =========================================================================
    # FIX 5: Exact +-5% boundary checks (Fraction/Decimal, zero float error).
    # =========================================================================
    b_cases = [
        (4.2, 4.0, True, 5.0),
        (3.8, 4.0, True, -5.0),
        (4.2001, 4.0, False, 5.0025),
        (3.7999, 4.0, False, -5.0025),
        (4.1999, 4.0, True, 4.9975),
        (3.8001, 4.0, True, -4.9975),
        (10.5, 10.0, True, 5.0),
        (9.5, 10.0, True, -5.0),
    ]
    b_out = {}
    for m, p, exp_in5, exp_disp in b_cases:
        raw, disp, in5 = validators.calc_diff(m, p)
        assert in5 is exp_in5 and disp == exp_disp, f"Boundary fail ({m},{p}): raw={raw} disp={disp} in5={in5}"
        b_out[f"{m}_vs_{p}"] = {"disp": disp, "within_5pct": in5}
    d_zero = validators.calc_diff_detail(1.25, 0.0)
    assert d_zero["within_5pct"] == "" and d_zero["display_diff_pct"] == "" and d_zero["abs_diff"] == 1.25
    d_none = validators.calc_diff_detail(1.25, None)
    assert d_none["within_5pct"] == "" and d_none["abs_diff"] == ""
    # Rational ratio test: 420000/100000 vs 4.0 -> True; 420010/100000 vs 4.0 -> False
    assert validators.calc_diff(None, 4.0, num=420000, den=100000)[2] is True
    assert validators.calc_diff(None, 4.0, num=420010, den=100000)[2] is False
    results["checks"]["5_exact_5pct_boundary"] = {"status": "PASS", "cases": b_out}

    # =========================================================================
    # FIX 6: Concurrency override via CY63300_MAX_WORKERS / --max-workers
    #        without breaking SHA256SUMS.txt; invalid values rejected; direct
    #        config/server.json edit still caught.
    # =========================================================================
    srv_cfg = json.loads((pkg / "config/server.json").read_text(encoding="utf-8"))
    c_def = runner.resolve_max_workers(srv_cfg, cli_max_workers=None, env={}, cpu_count=16, avail_ram_gb=32.0)
    assert c_def["default_max_workers"] == 4 and c_def["requested_max_workers"] == 4 and c_def["effective_max_workers"] == 4 and c_def["config_source"] == "config/server.json"
    c_env = runner.resolve_max_workers(srv_cfg, cli_max_workers=None, env={"CY63300_MAX_WORKERS": "2"}, cpu_count=16, avail_ram_gb=32.0)
    assert c_env["requested_max_workers"] == 2 and c_env["effective_max_workers"] == 2 and c_env["config_source"] == "env:CY63300_MAX_WORKERS"
    c_cli = runner.resolve_max_workers(srv_cfg, cli_max_workers="2", env={"CY63300_MAX_WORKERS": "8"}, cpu_count=16, avail_ram_gb=32.0)
    assert c_cli["requested_max_workers"] == 2 and c_cli["config_source"] == "cli:--max-workers"
    c_thr = runner.resolve_max_workers(srv_cfg, cli_max_workers="8", env={}, cpu_count=4, avail_ram_gb=32.0)
    assert c_thr["effective_max_workers"] == 2 and "cpu_limit" in c_thr["throttle_reason"]
    for bad_w in ["0", "-1", "2.5", "abc", "999"]:
        raised = False
        try:
            runner.resolve_max_workers(srv_cfg, cli_max_workers=bad_w, env={}, cpu_count=16, avail_ram_gb=32.0)
        except ValueError:
            raised = True
        assert raised, f"Invalid max_workers {bad_w!r} was not rejected!"
    # Direct edit of config/server.json MUST still be caught
    with TemporaryDirectory(dir=OUT_DIR) as td:
        tdp = Path(td)
        shutil.copytree(pkg / "config", tdp / "config")
        shutil.copy2(pkg / "SHA256SUMS.txt", tdp / "SHA256SUMS.txt")
        sp = tdp / "config/server.json"
        sp.write_text(sp.read_text(encoding="utf-8").replace('"max_workers": 4', '"max_workers": 2'), encoding="utf-8")
        with patch.object(env_check, "ROOT", tdp):
            mm = env_check.verify_sha256sums()["mismatches"]
            assert any("config/server.json" in x for x in mm)
    # CLI exit code 5 on invalid CY63300_MAX_WORKERS
    env_bad = dict(os.environ, CY63300_MAX_WORKERS="0")
    p_bad = subprocess.run([PY, "-B", str(pkg / "engine/common/runner.py"), "--mode", "smoke"], env=env_bad, capture_output=True, text=True)
    assert p_bad.returncode == 5, f"Expected rc=5, got {p_bad.returncode}: {p_bad.stdout} {p_bad.stderr}"
    # Valid env override leaves SHA256SUMS untouched
    assert env_check.verify_sha256sums()["ok"]
    results["checks"]["6_concurrency_override_and_sha"] = {
        "status": "PASS", "default": c_def, "env_2": c_env, "throttled": c_thr, "invalid_cli_rc": p_bad.returncode
    }

    # =========================================================================
    # 7. Whole-package regression, heterogeneous Table XII, atomic ZIP failure,
    #    full 10/18/3/20/33 table shapes, and real entry script checks in path WITH SPACES.
    # =========================================================================
    # Table VII duplicate IRQ, Table XIV missing mc.csv, Table VIII zero cycles, Table X incomplete, truncated
    assert validators.validate_irq("N7_READ id=1 delta=20\n" * 5 + "T7_SUMMARY fw_pass=1 target=5 req=5 resp=5 complete=5 lost=0 dup=0 timeout=0 deadline_miss=0 faults=0 xz=0 bg_chk=0x1234\n", 5)["status"] == "FAIL"
    assert validators.validate_mc("REGION_END d_mc_hit=256 d_mc_miss=0 mbox0=512 mbox1=256\nSIM_PASS cyc=1\n", 8, 4, 1, 16, 256, None, OUT_DIR / "absent_mc.csv", model_mc.py_metacache_sim, require_model=True)["status"] == "FAIL"
    assert validators.validate_fifo("REGION_END mbox0=800 mbox1=8\nSIM_PASS cyc=1\nN_DONE\n", 10)["status"] == "FAIL"

    # Real entry scripts on extracted copy WITH SPACES: 05_STATUS.cmd and 04_COLLECT.cmd (empty -> NO_DATA)
    st_proc = subprocess.run(["cmd", "/c", str(pkg / "05_STATUS.cmd")], cwd=str(pkg), capture_output=True, text=True)
    assert st_proc.returncode == 0 and "No run recorded yet" in st_proc.stdout
    col_proc = subprocess.run(["cmd", "/c", str(pkg / "04_COLLECT.cmd")], cwd=str(pkg), capture_output=True, text=True)
    assert col_proc.returncode == 0 and "overall=NO_DATA" in col_proc.stdout
    ret_empty = list((pkg / "RETURN").glob("RETURN_P15N_R4_FULL_NO_DATA_*.zip"))
    assert len(ret_empty) == 1
    v_empty = collector.verify_return_zip(ret_empty[0], OUT_DIR / "verify_empty_ret")
    assert v_empty["overall_status"] == "NO_DATA"

    # Full table shapes (10 / 18 / 3 / 20 / 33) + atomic write failure (UNIT_ONLY in temp dir)
    with TemporaryDirectory(dir=OUT_DIR) as td:
        tdp = Path(td)
        for sub in ("config", "manifests"):
            shutil.copytree(pkg / sub, tdp / sub)
        # Atomic failure test
        with patch.object(collector, "ROOT", tdp), patch.object(zipfile.ZipFile, "writestr", side_effect=OSError("forced_unit_err")):
            try:
                collector.build_return_zip("FULL", "formal")
                raise AssertionError("Should have raised OSError")
            except OSError:
                assert list((tdp / "RETURN").iterdir()) == [], "Partial ZIP left behind!"

        # Full shape test (UNIT_ONLY fixtures, never written to pkg)
        mock_tasks = {}
        for t in tasks:
            if t["mode"] == "iv":
                if t.get("base"):
                    mock_tasks[t["id"]] = validators.validate_iv("REGION_END mbox0=700000 mbox1=0 mbox2=100000 mbox4=0\n" * (2 if t["row"] in (8,9,10) else 1) + "SIM_PASS cyc=1\n", t["row"], True, 100000, t.get("paper"))
                else:
                    line = "REGION_END d_alloc=100000 d_alloc_ex=1176000 d_alloc_sec=1076000 d_alloc_first_ex=876000 d_alloc_hit=100000 d_free=100000 d_free_ex=850000 d_free_sec=750000 d_free_first_ex=550000 d_free_hit=100000 d_sec_stall=0 d_csr_7c3=1940000 mbox0=1120000 mbox1=0 mbox2=100000 mbox4=0\n"
                    mock_tasks[t["id"]] = validators.validate_iv(line * (2 if t["row"] in (8,9,10) else 1) + "SIM_PASS cyc=1\n", t["row"], False, 100000, t.get("paper"))
            elif t["mode"] == "bench":
                items = [{"item": it[0], "field": it[1], "cycles": 100000, "units": it[2], "cyc_per_unit": 10.0, "paper_cyc": it[3], "diff_pct": 0.0, "within_5pct": True, "perf_16mhz": 1.0, "perf_unit": "ops/s", "paper_perf": it[4]} for it in t["items"]]
                mock_tasks[t["id"]] = {"status": "PASS", "func_pass": True, "details": {"items": items}}
            elif t["mode"] == "fifo":
                mock_tasks[t["id"]] = {"status": "PASS", "func_pass": True, "details": {"stage1_fill": {"mean": 9.6}, "stage2_evict": {"mean": 11.2}, "stage3_reuse": {"mean": 8.4}}}
            elif t["mode"] == "lookup":
                mock_tasks[t["id"]] = {"status": "PASS", "func_pass": True, "details": {"mode": "lookup", "cap": t["hat"], "n": 100000, "sw_net": 5.0}}
            elif t["mode"] == "alloc":
                mock_tasks[t["id"]] = {"status": "PASS", "func_pass": True, "details": {"mode": "alloc", "cap": t["hat"], "live_before": t["live"], "q_before": 0, "free_before": t["hat"]-t["live"], "groups": 1, "ex_lat": 10, "sw_cyc": 11}}
            elif t["mode"] == "mc":
                mock_tasks[t["id"]] = {"status": "PASS", "func_pass": True, "details": {"cap": t["mc"], "ws": t["ws"], "hit_rate_pct": 50.0, "cyc_per_acc": 12.0}}
            elif t["mode"] == "hw_synth":
                mock_tasks[t["id"]] = {"status": "SKIPPED", "func_pass": ""}
            else:
                mock_tasks[t["id"]] = {"status": "PASS", "func_pass": True}
        f_form = tdp / "work/formal"
        f_form.mkdir(parents=True)
        (f_form / "state.json").write_text(json.dumps({"env": {"concurrency": c_env}, "tasks": mock_tasks}), encoding="utf-8")
        with patch.object(collector, "ROOT", tdp), redirect_stdout(io.StringIO()):
            z_full = collector.build_return_zip("FULL", "formal")
        v_full = collector.verify_return_zip(z_full, OUT_DIR / "verify_full_shapes")
        rroot = OUT_DIR / "verify_full_shapes" / v_full["root"]
        shapes = {}
        for tb_name, exp_rows in [("table04_summary.csv", 10), ("table08_18items.csv", 18), ("table10_summary.csv", 3), ("table12_summary.csv", 20), ("table14_summary.csv", 33)]:
            rows_tb = list(csv.DictReader((rroot / "tables" / tb_name).open(encoding="utf-8-sig")))
            assert len(rows_tb) == exp_rows, f"{tb_name} rows {len(rows_tb)} != {exp_rows}"
            shapes[tb_name] = len(rows_tb)
        # Verify Table IV CSV has N/A for BASE & R5-R10 ex_lat
        t4_csv = list(csv.DictReader((rroot / "tables/table04_summary.csv").open(encoding="utf-8-sig")))
        assert t4_csv[0]["base_ex_lat"] == "N/A" and t4_csv[5]["sehtag_ex_lat"] == "N/A" and t4_csv[0]["sehtag_ex_lat"] == "11.76"
        # Verify concurrency metadata persisted in RETURN summary.json
        ret_sum = json.loads((rroot / "summary.json").read_text(encoding="utf-8"))
        assert ret_sum["env"]["concurrency"]["requested_max_workers"] == 2
        assert ret_sum["env"]["concurrency"]["config_source"] == "env:CY63300_MAX_WORKERS"

    results["checks"]["7_regression_and_extracted_entries"] = {
        "status": "PASS", "empty_collect_status": v_empty["overall_status"],
        "table_shapes_unit_only": shapes, "atomic_zip_cleanup": True, "concurrency_in_return_json": True
    }

    out_p = OUT_DIR / "r4_full_offline_verification.json"
    out_p.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print("=== ALL R4 INDEPENDENT OFFLINE CHECKS PASSED (ZERO VIVADO CALLS) ===")
    print(json.dumps(results, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()
