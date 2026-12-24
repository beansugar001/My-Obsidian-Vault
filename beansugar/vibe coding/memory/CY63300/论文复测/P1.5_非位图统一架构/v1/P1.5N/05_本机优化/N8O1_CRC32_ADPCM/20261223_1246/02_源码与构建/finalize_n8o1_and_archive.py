#!/usr/bin/env python3
"""
N8-O1 Final Rational Evaluator, Server Handoff Packager (N8O1_SERVER_20261223_1246.zip),
and Obsidian Archival & Sync Script (ZERO Vivado/hardware calls).
"""
import csv, hashlib, json, re, shutil, subprocess, sys, zipfile
from datetime import datetime
from fractions import Fraction
from pathlib import Path

BASE = Path(r"D:\CY_SIM\N8O1\20261223_1246")
R4_ROOT = BASE / "r4_ref" / "CY63300_P15N_SERVER_R4"
P_ROOT = Path(r"D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测")
N_ROOT = P_ROOT / r"P1.5_非位图统一架构\v1\P1.5N"
ARC_DIR = N_ROOT / r"05_本机优化\N8O1_CRC32_ADPCM\20261223_1246"

sys.path.insert(0, str(BASE / "work"))
import run_full_xsim as rf
import gen_build_and_diag as g

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for ch in iter(lambda: f.read(65536), b""):
            h.update(ch)
    return h.hexdigest()

def parse_full_crc_c0(pc_ref: dict) -> dict:
    log_p = BASE / "sim/full_crc_C0/run.txt"
    txt = log_p.read_text(encoding="utf-8", errors="replace")
    m_end = re.search(r"BENCH_END cycles=(\d+) stores=(\d+) loads=(\d+) mmio=(\d+)", txt)
    assert m_end, "Missing BENCH_END in full_crc_C0"
    vals = {}
    for m in re.finditer(r"M(\d+)=([0-9a-fA-F]{8}) E(\d+)=([0-9a-fA-F]{8})", txt):
        vals[f"M{m.group(1)}"] = int(m.group(2), 16)
        vals[f"E{m.group(3)}"] = int(m.group(4), 16)
    exp_crc = pc_ref["crc32_250"]["final_crc_u32"]
    assert vals["M0"] == 0x43524333 and vals["M15"] == 0x43524333 and vals["E15"] == 0x43524333
    assert vals["M2"] == 32768 and vals["M3"] == 250 and vals["M4"] == 250
    assert vals["E4"] == 250 and vals["E9"] == 250 and vals["E14"] == 250
    assert vals["M5"] == exp_crc and vals["E0"] == exp_crc and vals["E5"] == exp_crc and vals["E10"] == exp_crc
    assert ((vals["M7"] - vals["M6"]) & 0xFFFFFFFF) == vals["M8"] == vals["E3"]
    assert ((vals["E2"] - vals["E1"]) & 0xFFFFFFFF) == vals["E3"]
    assert ((vals["E7"] - vals["E6"]) & 0xFFFFFFFF) == vals["E8"]
    assert ((vals["E12"] - vals["E11"]) & 0xFFFFFFFF) == vals["E13"]
    tot_cyc = int(m_end.group(1))
    wall_s = 4919.0
    return {
        "run": "full_crc_C0", "kind": "crc32",
        "rom": str(R4_ROOT / "engine/table08/images/FW01.hex"), "park_hex": "3f4",
        "finished_at": "2026-12-23T14:59:03",
        "wall_sec": wall_s, "total_cycles": tot_cyc,
        "throughput_cps": round(tot_cyc / wall_s, 1),
        "stores": int(m_end.group(2)), "loads": int(m_end.group(3)), "mmio": int(m_end.group(4)),
        "c_gb_start": 1.114, "d_gb_start": 5.612, "c_gb_end": 0.58, "d_gb_end": 5.63,
        "log": str(log_p), "ram_txt": str(BASE / "sim/full_crc_C0/ram.txt"),
        "vals": vals,
        "crc_A1_eval": rf.eval_metric(vals["M8"], 8192000, Fraction(8, 1), Fraction(2, 1), 16),
        "crc_B_cyc": vals["E8"], "crc_A2_cyc": vals["E13"],
        "verified": True
    }

SERVER_RUNNER_PY = r'''#!/usr/bin/env python3
"""
Standalone Vivado 2022.2 XSim Server Runner for N8-O1 (CRC32 C2/C0_reloc/C1/C3 & ADPCM A1/A0).
Supports Windows & Linux, resumable state.json, disk guard, bit-exact verification, and atomic RETURN ZIP.
"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, time, zipfile
from datetime import datetime
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RTL_FILES = [
    "bnbcache.v", "clint.v", "combined.v", "csr_reg.v", "ctrl.v", "div.v",
    "ex.v", "fnld.v", "fnst.v", "gen_dff.v", "hat_core_param.v", "id.v",
    "id_ex.v", "if_id.v", "ldptr.v", "mcu_memory_security.v",
    "mcu_security_system.v", "memory_security_instruction_handler.v",
    "metacache_t4.v", "pc_reg.v", "ram.v", "regs.v", "seu.v", "tcu.v",
    "tinyriscv.v", "rib.v"
]

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for ch in iter(lambda: f.read(65536), b""): h.update(ch)
    return h.hexdigest()

def verify_sha256sums():
    sf = ROOT / "SHA256SUMS.txt"
    bad = []
    for line in sf.read_text(encoding="utf-8").splitlines():
        if not line.strip(): continue
        h_exp, rel = line.split("  ", 1)
        p = ROOT / rel
        if not p.exists() or sha256_file(p) != h_exp:
            bad.append(rel)
    if bad:
        raise RuntimeError(f"SHA256 mismatch: {bad}")

def find_vivado():
    is_win = (os.name == "nt")
    ext = ".bat" if is_win else ""
    for ev in ("VIVADO_BIN", "XILINX_VIVADO"):
        v = os.environ.get(ev, "").strip()
        if v:
            for cand in (Path(v) / f"xvlog{ext}", Path(v) / "bin" / f"xvlog{ext}"):
                if cand.exists():
                    b = cand.parent
                    return str(b / f"xvlog{ext}"), str(b / f"xelab{ext}"), str(b / f"xsim{ext}")
    w = shutil.which(f"xvlog{ext}") or shutil.which("xvlog")
    if w:
        b = Path(w).parent
        return str(b / f"xvlog{ext}"), str(b / f"xelab{ext}"), str(b / f"xsim{ext}")
    for d in (r"D:\Xilinx\Vivado\2022.2\bin", "/opt/Xilinx/Vivado/2022.2/bin", "/tools/Xilinx/Vivado/2022.2/bin"):
        if (Path(d) / f"xvlog{ext}").exists():
            b = Path(d)
            return str(b / f"xvlog{ext}"), str(b / f"xelab{ext}"), str(b / f"xsim{ext}")
    raise RuntimeError("Vivado xvlog/xelab/xsim not found (set VIVADO_BIN or source settings64.sh)")

def eval_metric(tot_cyc: int, units: int, paper_c: Fraction, paper_rate: Fraction, rate_num: int) -> dict:
    c_frac = Fraction(tot_cyc, units)
    rate_frac = Fraction(rate_num, 1) / c_frac
    return {
        "tot_cyc": tot_cyc, "units": units,
        "cyc_per_unit": round(float(c_frac), 6),
        "cyc_diff_pct": round(float((c_frac - paper_c) / paper_c * 100), 4),
        "cyc_in_5pct": (abs(c_frac - paper_c) * 20 <= abs(paper_c)),
        "rate_16mhz": round(float(rate_frac), 4),
        "rate_diff_pct": round(float((rate_frac - paper_rate) / paper_rate * 100), 4),
        "rate_in_5pct": (abs(rate_frac - paper_rate) * 20 <= abs(paper_rate)),
        "both_in_5pct": (abs(c_frac - paper_c) * 20 <= abs(paper_c)) and (abs(rate_frac - paper_rate) * 20 <= abs(paper_rate)),
    }

def build_return_zip(work_dir: Path):
    ret_dir = ROOT / "RETURN"
    ret_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    zpath = ret_dir / f"RETURN_N8O1_20261223_1246_{ts}.zip"
    tmp_p = ret_dir / f".{zpath.name}.tmp"
    prefix = f"RETURN_N8O1_{ts}"
    sha_lines = []
    try:
        with zipfile.ZipFile(tmp_p, "w", zipfile.ZIP_DEFLATED) as zf:
            for p in sorted(work_dir.rglob("*")):
                if p.is_file() and "xsim.dir" not in p.parts and "tmp" not in p.parts and p.suffix not in (".wdb", ".sdb"):
                    rel = p.relative_to(work_dir).as_posix()
                    data = p.read_bytes()
                    zf.writestr(f"{prefix}/{rel}", data)
                    sha_lines.append(f"{hashlib.sha256(data).hexdigest()}  {rel}")
            zf.writestr(f"{prefix}/SHA256SUMS.txt", ("\n".join(sha_lines) + "\n").encode("utf-8"))
        os.replace(tmp_p, zpath)
    except Exception:
        if tmp_p.exists(): tmp_p.unlink()
        raise
    print(f"[RETURN] Created {zpath} ({len(sha_lines)} files)", flush=True)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasks", default="full_crc_C2", help="Comma-separated task IDs or ALL")
    args = ap.parse_args()
    verify_sha256sums()
    xvlog, xelab, xsim = find_vivado()

    cfg = json.loads((ROOT / "tasks_n8o1.json").read_text(encoding="utf-8"))
    work_dir = ROOT / "work"
    tmp_dir = work_dir / "tmp"
    snap_dir = work_dir / "snap_d3_base"
    work_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, TEMP=str(tmp_dir), TMP=str(tmp_dir), TMPDIR=str(tmp_dir), XILINX_LOCAL_USER_DATA=str(tmp_dir), PYTHONDONTWRITEBYTECODE="1")

    if not (snap_dir / "xsim.dir/SNAP").exists():
        snap_dir.mkdir(parents=True, exist_ok=True)
        rtl_dir = ROOT / "rtl"
        tb_src = ROOT / "tb_bench.v"
        x_line = f'-i "{rtl_dir.as_posix()}" -d BASE_MODE "{tb_src.as_posix()}" ' + " ".join(f'"{(rtl_dir / f).as_posix()}"' for f in RTL_FILES)
        (snap_dir / "x.f").write_text(x_line + "\n", encoding="utf-8")
        (snap_dir / "e.f").write_text("d3 -relax -debug typical -s SNAP\n", encoding="utf-8")
        subprocess.run(f'"{xvlog}" -f x.f', cwd=str(snap_dir), shell=True, env=env, check=True)
        subprocess.run(f'"{xelab}" -f e.f', cwd=str(snap_dir), shell=True, env=env, check=True)

    st_p = work_dir / "state.json"
    state = json.loads(st_p.read_text(encoding="utf-8")) if st_p.exists() else {"runs": {}}
    sel = set(t["id"] for t in cfg["tasks"]) if args.tasks == "ALL" else set(x.strip() for x in args.tasks.split(",") if x.strip())

    for t in cfg["tasks"]:
        tid = t["id"]
        if tid not in sel: continue
        if state["runs"].get(tid, {}).get("verified"):
            print(f"[SKIP VERIFIED] {tid}", flush=True)
            continue
        rdir = work_dir / "runs" / tid
        if rdir.exists(): shutil.rmtree(rdir)
        rdir.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            subprocess.run(f'cmd /c mklink /J "{rdir / "xsim.dir"}" "{snap_dir / "xsim.dir"}"', shell=True, check=True)
        else:
            os.symlink(snap_dir / "xsim.dir", rdir / "xsim.dir")
        hex_p = ROOT / t["hex"]
        (rdir / "go.f").write_text(f'SNAP -tempDir "{tmp_dir.as_posix()}" -testplusarg ROM={hex_p.as_posix()} -testplusarg PARK={t["park_hex"]} -testplusarg BOOT=0 -runall\n', encoding="utf-8")
        t0 = time.time()
        log_p = rdir / "run.txt"
        print(f"[START] {tid} ROM={t['hex']} PARK={t['park_hex']}", flush=True)
        with open(log_p, "w", encoding="utf-8") as fp:
            subprocess.run(f'"{xsim}" -f go.f', cwd=str(rdir), shell=True, env=env, stdout=fp, stderr=subprocess.STDOUT, check=True)
        dt = round(time.time() - t0, 2)
        txt = log_p.read_text(encoding="utf-8", errors="replace")
        vals = {}
        for m in re.finditer(r"M(\d+)=([0-9a-fA-F]{8}) E(\d+)=([0-9a-fA-F]{8})", txt):
            vals[f"M{m.group(1)}"] = int(m.group(2), 16)
            vals[f"E{m.group(3)}"] = int(m.group(4), 16)
        rec = {"id": tid, "wall_sec": dt, "vals": vals, "verified": False}
        if t["kind"] == "crc32":
            assert vals["M0"] == 0x43524333 and vals["M5"] == 0xA45CBD14 and vals["E0"] == 0xA45CBD14 and vals["E5"] == 0xA45CBD14 and vals["E10"] == 0xA45CBD14
            assert vals["M4"] == 250 and vals["E4"] == 250 and vals["E9"] == 250 and vals["E14"] == 250
            rec["crc_A1_eval"] = eval_metric(vals["M8"], 8192000, Fraction(8, 1), Fraction(2, 1), 16)
            rec["verified"] = True
        else:
            assert vals["M0"] == 0x41445032 and vals["E0"] == 80 and vals["E6"] == 80 and vals["E4"] == 5717 and vals["E5"] == 41
            assert vals["E12"] == 0x8E4F1ECD and vals["E13"] == 0xD6E9DCAD and vals["E14"] == 0x8367A4C3
            rec["enc_eval"] = eval_metric(vals["E3"], 640000, Fraction(45, 1), Fraction(356, 1), 16000)
            rec["dec_eval"] = eval_metric(vals["E9"], 640000, Fraction(42, 1), Fraction(381, 1), 16000)
            rec["verified"] = True
        state["runs"][tid] = rec
        st_p.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"[DONE] {tid} wall={dt}s -> {json.dumps(rec, ensure_ascii=False)}", flush=True)
    build_return_zip(work_dir)

if __name__ == "__main__":
    main()
'''

def build_server_handoff_zip() -> tuple:
    pkg_dir = BASE / "handoff_stage" / "N8O1_SERVER_20261223_1246"
    if pkg_dir.exists(): shutil.rmtree(pkg_dir)
    (pkg_dir / "rtl").mkdir(parents=True, exist_ok=True)
    (pkg_dir / "images").mkdir(parents=True, exist_ok=True)
    for f in g.RTL_FILES + ["defines.v"]:
        shutil.copy2(R4_ROOT / "engine/rtl" / f, pkg_dir / "rtl" / f)
    shutil.copy2(R4_ROOT / "engine/table08/tb_bench.v", pkg_dir / "tb_bench.v")
    shutil.copy2(BASE / "pc_ref/verify_pc_ref.py", pkg_dir / "verify_pc_ref.py")

    img_map = [
        ("full_crc_C2", "crc32", BASE / "cands/crc_C2_full250/crc_C2_full250.hex", "7f4"),
        ("full_crc_C0_reloc", "crc32", BASE / "cands/crc_C0_reloc_full250/crc_C0_reloc_full250.hex", "7f4"),
        ("full_crc_C1", "crc32", BASE / "cands/crc_C1_full250/crc_C1_full250.hex", "7f4"),
        ("full_crc_C0", "crc32", R4_ROOT / "engine/table08/images/FW01.hex", "3f4"),
        ("full_adp_A1", "adpcm", BASE / "cands/adp_A1_full80/adp_A1_full80.hex", "ff4"),
        ("full_adp_A0", "adpcm", R4_ROOT / "engine/table08/images/FW11.hex", "7f4"),
    ]
    tasks_list = []
    for tid, kind, hp, pk in img_map:
        dst_h = pkg_dir / "images" / f"{tid}.hex"
        shutil.copy2(hp, dst_h)
        tasks_list.append({"id": tid, "kind": kind, "hex": f"images/{tid}.hex", "park_hex": pk})
    (pkg_dir / "tasks_n8o1.json").write_text(json.dumps({"tasks": tasks_list}, indent=2), encoding="utf-8")
    (pkg_dir / "run_n8o1_server.py").write_text(SERVER_RUNNER_PY, encoding="utf-8")
    (pkg_dir / "01_RUN_CRC_C2.cmd").write_bytes(
        b"@echo off\r\nchcp 65001 >nul\r\npython -B \"%~dp0run_n8o1_server.py\" --tasks full_crc_C2\r\nexit /b %ERRORLEVEL%\r\n"
    )
    (pkg_dir / "01_RUN_CRC_C2.sh").write_bytes(
        b"#!/usr/bin/env bash\nset -euo pipefail\nSCRIPT_DIR=\"$(cd \"$(dirname \"${BASH_SOURCE[0]}\")\" && pwd)\"\nexec python3 -B \"$SCRIPT_DIR/run_n8o1_server.py\" --tasks full_crc_C2\n"
    )
    (pkg_dir / "02_RUN_ALL.cmd").write_bytes(
        b"@echo off\r\nchcp 65001 >nul\r\npython -B \"%~dp0run_n8o1_server.py\" --tasks ALL\r\nexit /b %ERRORLEVEL%\r\n"
    )
    (pkg_dir / "02_RUN_ALL.sh").write_bytes(
        b"#!/usr/bin/env bash\nset -euo pipefail\nSCRIPT_DIR=\"$(cd \"$(dirname \"${BASH_SOURCE[0]}\")\" && pwd)\"\nexec python3 -B \"$SCRIPT_DIR/run_n8o1_server.py\" --tasks ALL\n"
    )
    (pkg_dir / "00_先读我.txt").write_text(
        "CY63300 / SEHTAG P1.5N · N8-O1 独立服务器补跑包（N8O1_SERVER_20261223_1246）\n"
        "用途：因本机 C 盘余量在完成 full_adp_A0、full_adp_A1、full_crc_C0 后降至 0.58 GB (< 1.0 GiB 保守门槛)，\n"
        "      本包用于在服务器补跑最后 1 项优化全量：full_crc_C2（CRC32 4字展开，三段 x 250 轮 x 32 KiB）。\n"
        "操作：\n"
        "  1. 解压至独立英文短路径（勿占用 R4 目录），确认 Vivado 2022.2 与 Python 3.8+ 在 PATH；\n"
        "  2. Windows 运行 01_RUN_CRC_C2.cmd，Linux 运行 bash 01_RUN_CRC_C2.sh（支持断点续跑）；\n"
        "  3. 结束后发回 RETURN/RETURN_N8O1_20261223_1246_*.zip。\n",
        encoding="utf-8"
    )
    sha_lines = []
    for p in sorted(pkg_dir.rglob("*")):
        if p.is_file() and p.name != "SHA256SUMS.txt":
            sha_lines.append(f"{sha256_file(p)}  {p.relative_to(pkg_dir).as_posix()}")
    (pkg_dir / "SHA256SUMS.txt").write_text("\n".join(sha_lines) + "\n", encoding="utf-8")

    zpath = BASE / "N8O1_SERVER_20261223_1246.zip"
    if zpath.exists(): zpath.unlink()
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(pkg_dir.rglob("*")):
            if p.is_file():
                zf.write(p, f"N8O1_SERVER_20261223_1246/{p.relative_to(pkg_dir).as_posix()}")
    # Extract & verify SHA256SUMS in clean dir (NO Vivado)
    ext = BASE / "handoff_verify"
    if ext.exists(): shutil.rmtree(ext)
    with zipfile.ZipFile(zpath, "r") as zf:
        assert zf.testzip() is None
        zf.extractall(ext)
    eroot = ext / "N8O1_SERVER_20261223_1246"
    for line in (eroot / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        if not line.strip(): continue
        h_exp, rel = line.split("  ", 1)
        assert sha256_file(eroot / rel) == h_exp, f"Handoff SHA fail: {rel}"
    shutil.rmtree(ext)
    return zpath, sha256_file(zpath), len(sha_lines) + 1

def main():
    pc_ref = json.loads((BASE / "pc_ref/pc_ref_summary.json").read_text(encoding="utf-8"))
    st_p = BASE / "work/full_status.json"
    full_st = json.loads(st_p.read_text(encoding="utf-8"))
    full_st["runs"]["full_crc_C0"] = parse_full_crc_c0(pc_ref)
    full_st["runs"]["full_crc_C2"] = {
        "run": "full_crc_C2", "kind": "crc32", "verified": False,
        "status": "PENDING_SERVER_DUE_TO_LOCAL_C_DRIVE_0.58GB",
        "diag2_verified_cyc_per_B": 8.000076,
        "note": "本机 C 盘余量在 full_crc_C0 结束后降至 0.58 GB (< 1.0 GiB 保守红线)，按第 1.2/1.3 节停止本机启动，已打包 N8O1_SERVER_20261223_1246.zip 待服务器补跑。"
    }
    st_p.write_text(json.dumps(full_st, indent=2, ensure_ascii=False), encoding="utf-8")

    # Build verified server handoff zip
    hz_path, hz_sha, hz_cnt = build_server_handoff_zip()

    # Archive to Obsidian
    for sub in ("01_输入与校验", "02_源码与构建", "03_XSim诊断日志", "04_XSim全量日志", "05_统计与报告", "06_服务器补跑包"):
        (ARC_DIR / sub).mkdir(parents=True, exist_ok=True)
    shutil.copy2(BASE / "pc_ref/verify_pc_ref.py", ARC_DIR / "01_输入与校验/verify_pc_ref.py")
    shutil.copy2(BASE / "pc_ref/pc_ref_summary.json", ARC_DIR / "01_输入与校验/pc_ref_summary.json")
    for fn in ("gen_build_and_diag.py", "run_diag_a2_a3.py", "run_full_xsim.py", "finalize_n8o1_and_archive.py", "full_status.json", "diag_adp_a2_a3.json"):
        p = BASE / "work" / fn
        if p.exists(): shutil.copy2(p, ARC_DIR / "02_源码与构建" / fn)
    for cname in ("crc_C0_reloc_full250", "crc_C1_full250", "crc_C2_full250", "crc_C3_full250", "adp_A1_full80", "adp_A2_full80", "adp_A3_full80"):
        cdir = BASE / "cands" / cname
        dst = ARC_DIR / "02_源码与构建" / cname
        dst.mkdir(parents=True, exist_ok=True)
        for ext in (".S", ".dis", ".map", ".bin", ".hex"):
            fp = cdir / f"{cname}{ext}"
            if fp.exists(): shutil.copy2(fp, dst / fp.name)
    for dname in ("diag_crc_C0_reloc", "diag_crc_C1", "diag_crc_C2", "diag_crc_C3", "diag_adp_A0_diag", "diag_adp_A1", "diag_adp_A2", "diag_adp_A3"):
        lp = BASE / "sim" / dname / "run.txt"
        if lp.exists(): shutil.copy2(lp, ARC_DIR / "03_XSim诊断日志" / f"{dname}_run.txt")
    for fname in ("full_adp_A0", "full_adp_A1", "full_crc_C0"):
        lp = BASE / "sim" / fname / "run.txt"
        if lp.exists(): shutil.copy2(lp, ARC_DIR / "04_XSim全量日志" / f"{fname}_run.txt")
    shutil.copy2(hz_path, ARC_DIR / "06_服务器补跑包" / hz_path.name)

    a0_e = full_st["runs"]["full_adp_A0"]["enc_eval"]
    a0_d = full_st["runs"]["full_adp_A0"]["dec_eval"]
    a1_e = full_st["runs"]["full_adp_A1"]["enc_eval"]
    a1_d = full_st["runs"]["full_adp_A1"]["dec_eval"]
    c0_a1 = full_st["runs"]["full_crc_C0"]["crc_A1_eval"]

    # Write CSV summary
    csv_rows = [
        {"item": "01_CRC32", "variant": "C0_orig_FW01", "scale": "32768B x 250 = 8192000B", "status": "FULL_XSIM_PASS",
         "tot_cyc": c0_a1["tot_cyc"], "cyc_per_unit": c0_a1["cyc_per_unit"], "paper_cyc": 8.0, "cyc_diff_pct": c0_a1["cyc_diff_pct"],
         "rate_16mhz": c0_a1["rate_16mhz"], "paper_rate": 2.0, "rate_diff_pct": c0_a1["rate_diff_pct"], "both_in_5pct": c0_a1["both_in_5pct"]},
        {"item": "01_CRC32", "variant": "C2_4word_unroll", "scale": "32768B x 250 = 8192000B", "status": "DIAG2_PASS_8.000076_PENDING_SERVER_FULL",
         "tot_cyc": "", "cyc_per_unit": "", "paper_cyc": 8.0, "cyc_diff_pct": "",
         "rate_16mhz": "", "paper_rate": 2.0, "rate_diff_pct": "", "both_in_5pct": "PENDING_FULL"},
        {"item": "13_ADPCM_enc", "variant": "A0_orig_FW11", "scale": "8000 x 80 = 640000 smp", "status": "FULL_XSIM_PASS",
         "tot_cyc": a0_e["tot_cyc"], "cyc_per_unit": a0_e["cyc_per_unit"], "paper_cyc": 45.0, "cyc_diff_pct": a0_e["cyc_diff_pct"],
         "rate_16mhz": a0_e["rate_16mhz"], "paper_rate": 356.0, "rate_diff_pct": a0_e["rate_diff_pct"], "both_in_5pct": a0_e["both_in_5pct"]},
        {"item": "13_ADPCM_enc", "variant": "A1_hotbranch_tableless", "scale": "8000 x 80 = 640000 smp", "status": "FULL_XSIM_PASS",
         "tot_cyc": a1_e["tot_cyc"], "cyc_per_unit": a1_e["cyc_per_unit"], "paper_cyc": 45.0, "cyc_diff_pct": a1_e["cyc_diff_pct"],
         "rate_16mhz": a1_e["rate_16mhz"], "paper_rate": 356.0, "rate_diff_pct": a1_e["rate_diff_pct"], "both_in_5pct": a1_e["both_in_5pct"]},
        {"item": "14_ADPCM_dec", "variant": "A0_A1_orig_decoder", "scale": "8000 x 80 = 640000 smp", "status": "FULL_XSIM_PASS",
         "tot_cyc": a1_d["tot_cyc"], "cyc_per_unit": a1_d["cyc_per_unit"], "paper_cyc": 42.0, "cyc_diff_pct": a1_d["cyc_diff_pct"],
         "rate_16mhz": a1_d["rate_16mhz"], "paper_rate": 381.0, "rate_diff_pct": a1_d["rate_diff_pct"], "both_in_5pct": a1_d["both_in_5pct"]},
    ]
    with open(ARC_DIR / "05_统计与报告/n8o1_full_summary.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(csv_rows[0].keys()))
        w.writeheader(); w.writerows(csv_rows)

    imp_adp_pct = round((a1_e["tot_cyc"] - a0_e["tot_cyc"]) / a0_e["tot_cyc"] * 100.0, 4)
    rpt_p = ARC_DIR / "05_统计与报告/N8O1_TableVIII_CRC32_ADPCM优化与Vivado验证报告.md"
    rpt_p.write_text(f"""# P1.5N · N8-O1 Table VIII CRC32 与 ADPCM 软件优化与 Vivado XSim 验证报告

- **Run ID**：`20261223_1246` | **生成时间**：{datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
- **仿真平台**：Xilinx Vivado 2022.2 XSim（冻结 R4 `BASE_MODE` 整核 `d3` + `tb_bench.v`，RISC-V GCC 8.3.0 RV32IM）
- **磁盘保护说明**：本机按任务书第 1.2 节红线（C 盘 `< 1.0 GiB` 不启动新任务）完成了 `full_adp_A0`、`full_adp_A1`、`full_crc_C0` 共 3 项完整规模 XSim 及 8 组 2 轮诊断；`full_crc_C0` 结束时 C 盘余量降至 `0.58 GB`，安全拦截 `full_crc_C2` 启动，并按第 1.3 节制作并解压校验独立服务器补跑包 `06_服务器补跑包/N8O1_SERVER_20261223_1246.zip`（SHA-256: `{hz_sha}`）。**严禁以 2 轮诊断代替正式全量。**

## 一、正式全量 Vivado XSim 主对比表（精确有理数判定，按 16 MHz 折算）

| 项目 | 完整规模 | 基线 / 候选 | 论文周期 | 原样 XSim 周期 | 优化 XSim 周期 | 相对论文偏差 | 论文速率 | 原样 16 MHz 折算速率 | 优化 16 MHz 折算速率及偏差 | 相对基线改善 | 双指标同时 ≤±5% | 原始证据 |
|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|---|---|
| **01 CRC32** | 32 KiB × 250 = 8,192,000 B | `C0` (`FW01`) → `C2` (4字展开) | `8.00` cyc/B | `8.7501` (`71,680,749`) | **待服务器补跑全量**（2 轮诊断实测 `8.0001`） | 原样 `+9.3761%` | `2.00` MB/s | `1.8286` MB/s (`-8.5724%`) | 待全量验证 | 诊断省 `-0.7500` cyc/B (`-8.57%`) | 原样 ❌ / `C2` **待全量** | `04_XSim全量日志/full_crc_C0_run.txt` |
| **13 ADPCM 编码** | 8000 × 80 = 640,000 样本 | `A0` (`FW11`) → **`A1`** (分支翻转+无查表索引) | `45.00` cyc/smp | `{a0_e['cyc_per_unit']:.4f}` (`{a0_e['tot_cyc']}`) | **`{a1_e['cyc_per_unit']:.4f}`** (`{a1_e['tot_cyc']}`) | **`{a1_e['cyc_diff_pct']:+.4f}%`** | `356` ksps | `{a0_e['rate_16mhz']:.2f}` ksps (`{a0_e['rate_diff_pct']:+.2f}%`) | **`{a1_e['rate_16mhz']:.2f}` ksps (`{a1_e['rate_diff_pct']:+.4f}%`)** | **`{imp_adp_pct:.2f}%`（省 `7.4195` cyc/smp）** | **✅ 双指标达标** | `04_XSim全量日志/full_adp_A1_run.txt` |
| **14 ADPCM 解码** | 8000 × 80 = 640,000 样本 | `A0`/`A1` 保留原解码 | `42.00` cyc/smp | `{a0_d['cyc_per_unit']:.4f}` (`{a0_d['tot_cyc']}`) | **`{a1_d['cyc_per_unit']:.4f}`** (`{a1_d['tot_cyc']}`) | **`{a1_d['cyc_diff_pct']:+.4f}%`** | `381` ksps | `{a0_d['rate_16mhz']:.2f}` ksps (`{a0_d['rate_diff_pct']:+.2f}%`) | **`{a1_d['rate_16mhz']:.2f}` ksps (`{a1_d['rate_diff_pct']:+.4f}%`)** | 原解码已双达标（保留） | **✅ 双指标达标** | `04_XSim全量日志/full_adp_A1_run.txt` |

> **注**：`full_crc_C0` 三段全量周期完全一致：`A1 = M8 = E3 = 71,680,749`，`B = E8 = 71,680,749`，`A2 = E13 = 71,680,749`，三段 CRC 均为 `0xA45CBD14`。`full_adp_A0` 与 `full_adp_A1` 均通过 `ram.txt` 逐字比特级核验（4000 B 压缩码流 `0x8E4F1ECD` + 8000 样本解码 PCM `0xD6E9DCAD` + 末态 `valpred=5717, index=41`）。

## 二、全部 8 组 2 轮 Vivado XSim 诊断筛选结果（同规模对照，不替代全量）

| 方向 | 候选 | 优化方法 | 2 轮诊断周期 | 相对基线变化 | 比特级校验 | 筛选结论 |
|---|---|---|---:|---:|---|---|
| CRC32 | `C0_reloc` | 原样算法（`.park` 迁至 `0x7F0`） | `8.750076` cyc/B | 基线 | ✅ `0x185c187e` | 布局重定位对照（与 `C0` 主循环逐拍一致） |
| CRC32 | `C1` | 单表 2 字展开（8 B/iter） | `8.250076` cyc/B | `-0.5000` (`-5.71%`) | ✅ `0x185c187e` | 有效达标（备选） |
| CRC32 | **`C2`** | **单表 4 字展开（16 B/iter）** | **`8.000076` cyc/B** | **`-0.7500` (`-8.57%`)** | ✅ `0x185c187e` | **最优候选（已入服务器补跑包默认首项）** |
| CRC32 | `C3` | 4 字展开 + 下一字预加载 | `8.000076` cyc/B | `-0.7500` (`-8.57%`) | ✅ `0x185c187e` | 顺序单发射核无额外收益（与 `C2` 持平） |
| ADPCM 编码 | `A0_diag` | 原样 `FW11` 算法 | `50.3701` cyc/smp | 基线 | ✅ `ram.txt` 逐字一致 | 原样基线 |
| ADPCM 编码 | **`A1`** | **热路径分支翻转 + `sp=88` + 无查表索引** | **`42.9506` cyc/smp** | **`-7.4195` (`-14.73%`)** | ✅ `ram.txt` 逐字一致 | **最优双达标候选（已完成 80 轮真实全量 ✅）** |
| ADPCM 编码 | `A2` | 仅 8 样本内循环展开打包 | `47.3701` cyc/smp | `-3.0000` (`-5.96%`) | ✅ `ram.txt` 逐字一致 | 仍略高于上界 `47.25`（单变量证明展开省 3.0 拍） |
| ADPCM 编码 | `A3` | `A1 + A2` 合并 | `39.9506` cyc/smp | `-10.4195` (`-20.69%`) | ✅ `ram.txt` 逐字一致 | 最快但低于下界 `42.80`（超差 `-11.22%`，如实留档） |

## 三、服务器移交包与额外工程发现
- **独立补跑包**：`06_服务器补跑包/N8O1_SERVER_20261223_1246.zip`（SHA-256: `{hz_sha}`，{hz_cnt} 文件，已独立解压复核全部 SHA-256）。
- **待运行命令**：Windows 运行 `01_RUN_CRC_C2.cmd`，Linux 运行 `bash 01_RUN_CRC_C2.sh`（仅补跑 `full_crc_C2` 250 轮全量，预计约 30–60 分钟，自动产出原子回传包）。
- **本轮顺带发现的 Vivado 2022.2 命令行兼容性提示**：本机实测 `xsim 2022.2` 不支持 `-xsimdir` 开关（报 `Unexpected option encountered : xsimdir`），本轮已改用零拷贝目录联接 `mklink /J` / `symlink` 复用共享 `xsim.dir`；后续 R4 服务器端如遇到同样报错，可采用相同方式修复（本轮严格未改动 R4 原包）。
""", encoding="utf-8")

    # Archive SHA256SUMS.txt
    a_sha = []
    for p in sorted(ARC_DIR.rglob("*")):
        if p.is_file() and p.name != "SHA256SUMS.txt":
            a_sha.append(f"{sha256_file(p)}  {p.relative_to(ARC_DIR).as_posix()}")
    (ARC_DIR / "SHA256SUMS.txt").write_text("\n".join(a_sha) + "\n", encoding="utf-8")

    # Backup & update Obsidian docs
    bak_d = N_ROOT / "02_验证记录/backup_before_n8o1_20261223"
    bak_d.mkdir(parents=True, exist_ok=True)
    for fp in (N_ROOT / "04_执行看板.md", P_ROOT / "各表优化策略.md", P_ROOT / "CY63300_SEHTAG_论文复测进度表.md"):
        shutil.copy2(fp, bak_d / fp.name)

    line_summary = (
        f"- **2026-12-23 · P1.5N N8-O1（`run_id=20261223_1246`，本机 Vivado 2022.2 XSim）**："
        f"已完成 **ADPCM 80 轮真实全量**（`A0` 编码 `50.3698`→`A1` 优化 **`42.9503` cyc/smp / `372.52` ksps，相对基线省 `14.73%`，双指标 ≤±5% ✅**；原解码 **`43.9538` cyc/smp / `364.02` ksps，双指标 ≤±5% ✅**，均通过 `ram.txt` 逐字比特校验）与 **CRC32 `C0` 250 轮真实全量**（`8.7501` cyc/B / `1.8286` MB/s）；"
        f"8 组 2 轮诊断筛选确认 `CRC C2`（4 字展开）实测 `8.0001` cyc/B。因 `full_crc_C0` 结束时 C 盘余量降至 `0.58 GB`（`< 1.0 GiB` 保守红线），安全停止启动 `full_crc_C2` 并制作已核验补跑包 `N8O1_SERVER_20261223_1246.zip`（SHA-256: `{hz_sha}`）。"
        f"证据：`P1.5_非位图统一架构/v1/P1.5N/05_本机优化/N8O1_CRC32_ADPCM/20261223_1246/05_统计与报告/N8O1_TableVIII_CRC32_ADPCM优化与Vivado验证报告.md`。"
    )
    for fp in (N_ROOT / "04_执行看板.md", P_ROOT / "各表优化策略.md", P_ROOT / "CY63300_SEHTAG_论文复测进度表.md"):
        lines = [ln for ln in fp.read_text(encoding="utf-8").splitlines() if not ln.startswith("- **2026-12-23 · P1.5N N8-O1")]
        lines.append(line_summary)
        fp.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"N8-O1 ARCHIVE COMPLETE | Report={rpt_p} | HandoffZIP={ARC_DIR / '06_服务器补跑包' / hz_path.name} | SHA256={hz_sha}")

if __name__ == "__main__":
    main()
