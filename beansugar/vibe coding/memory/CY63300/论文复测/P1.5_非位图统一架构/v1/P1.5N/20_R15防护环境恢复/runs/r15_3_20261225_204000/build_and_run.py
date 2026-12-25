#!/usr/bin/env python3
"""R15.3 Unified Build & Vivado XSim Runner (6 suites: core, s14, coexist x sehtag/base)."""
import hashlib, json, os, shutil, subprocess, sys, time
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parent
GCC_BIN = Path(os.environ.get("RISCV_GCC_BIN", r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin"))
VIVADO_ROOT = Path(os.environ.get("VIVADO_ROOT", r"D:\Xilinx\Vivado\2022.2"))

GCC = GCC_BIN / "riscv-none-embed-gcc.exe"
OBJCOPY = GCC_BIN / "riscv-none-embed-objcopy.exe"
OBJDUMP = GCC_BIN / "riscv-none-embed-objdump.exe"

BUILDS = [
    ("core_sehtag",    "fw_core_matrix.S", [],               False),
    ("core_base",      "fw_core_matrix.S", ["-DBASE_ONLY=1"], True),
    ("s14_sehtag",     "fw_s14_layout.S",  [],               False),
    ("s14_base",       "fw_s14_layout.S",  ["-DBASE_ONLY=1"], True),
    ("coexist_sehtag", "fw_coexist.S",     [],               False),
    ("coexist_base",   "fw_coexist.S",     ["-DBASE_ONLY=1"], True),
]

def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()

def bin_to_hex32(bin_path: Path, hex_path: Path):
    data = bin_path.read_bytes()
    if len(data) % 4 != 0:
        data += b"\x00" * (4 - len(data) % 4)
    lines = [f"{int.from_bytes(data[i:i+4], 'little'):08x}" for i in range(0, len(data), 4)]
    hex_path.write_text("\n".join(lines) + "\n", encoding="ascii")

def build_firmware(name: str, src_name: str, extra_defs: list, out_dir: Path):
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    src = ROOT / "fw" / src_name
    ld  = ROOT / "fw" / "board.ld"
    elf = out_dir / f"{name}.elf"
    binf = out_dir / f"{name}.bin"
    hexf = out_dir / f"{name}.hex"
    disf = out_dir / f"{name}.dis"
    mapf = out_dir / f"{name}.map"

    cmd_cc = [
        str(GCC), "-march=rv32im", "-mabi=ilp32", "-nostdlib", "-nostartfiles",
        "-x", "assembler-with-cpp", *extra_defs,
        f"-Wl,-Map={mapf}", "-T", str(ld), str(src), "-o", str(elf)
    ]
    r = subprocess.run(cmd_cc, capture_output=True, text=True)
    (out_dir / "gcc.log").write_text(r.stdout + r.stderr, encoding="utf-8")
    if r.returncode != 0:
        raise RuntimeError(f"GCC failed for {name}: {r.stderr}")

    subprocess.run([str(OBJCOPY), "-O", "binary", str(elf), str(binf)], check=True)
    bin_to_hex32(binf, hexf)
    r_dis = subprocess.run([str(OBJDUMP), "-d", str(elf)], capture_output=True, text=True, check=True)
    disf.write_text(r_dis.stdout, encoding="utf-8")
    return {
        "elf": elf.relative_to(ROOT).as_posix(),
        "bin": binf.relative_to(ROOT).as_posix(),
        "hex": hexf.relative_to(ROOT).as_posix(),
        "dis": disf.relative_to(ROOT).as_posix(),
        "map": mapf.relative_to(ROOT).as_posix(),
        "bin_bytes": binf.stat().st_size,
        "hex_sha256": sha256_file(hexf),
    }

def compile_snapshot(snap_dir: Path, snap_name: str, is_base: bool):
    if snap_dir.exists():
        shutil.rmtree(snap_dir)
    snap_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir = snap_dir / "tmp"
    xud_dir = tmp_dir / "xud"
    xud_dir.mkdir(parents=True, exist_ok=True)

    rtl_dir = ROOT / "rtl"
    tb_file = ROOT / "tb" / "tb_r15_verify.v"
    rtl_files = sorted(p for p in rtl_dir.glob("*.v") if p.name != "defines.v")
    defs = ["-d", "HAT_ENTRIES=256", "-d", "HAT_BLOCK_SIZE=64", "-d", "HAT_POOL_SHIFT=6"]
    if is_base:
        defs += ["-d", "BASE_MODE=1"]
    else:
        defs += ["-d", "TRAP_HANDLER=1"]

    xf_parts = [f'-i "{rtl_dir.as_posix()}"'] + defs + [f'"{tb_file.as_posix()}"'] + [f'"{p.as_posix()}"' for p in rtl_files]
    (snap_dir / "x.f").write_text(" ".join(xf_parts) + "\n", encoding="ascii")

    bat = f"""@echo off
setlocal
set "TEMP={tmp_dir}"
set "TMP={tmp_dir}"
set "TMPDIR={tmp_dir}"
set "XILINX_LOCAL_USER_DATA={xud_dir}"
call "{VIVADO_ROOT}\\settings64.bat" > "{snap_dir}\\step0_settings64.log" 2>&1
if errorlevel 1 exit /b 10
pushd "{snap_dir}"
call "{VIVADO_ROOT}\\bin\\xvlog.bat" -f x.f > "{snap_dir}\\step1_xvlog.log" 2>&1
if errorlevel 1 (popd & exit /b 11)
call "{VIVADO_ROOT}\\bin\\xelab.bat" tb_r15_verify -relax -debug typical -s {snap_name} > "{snap_dir}\\step2_xelab.log" 2>&1
if errorlevel 1 (popd & exit /b 12)
popd
exit /b 0
"""
    (snap_dir / "build_snap.cmd").write_text(bat, encoding="ascii")
    t0 = time.time()
    r = subprocess.run(["cmd.exe", "/d", "/c", str(snap_dir / "build_snap.cmd")], capture_output=True, text=True)
    dt = round(time.time() - t0, 2)
    if r.returncode != 0:
        raise RuntimeError(f"Snapshot {snap_name} build failed rc={r.returncode}")
    return {"snap_dir": snap_dir.relative_to(ROOT).as_posix(), "snap_name": snap_name, "defs": defs, "build_sec": dt}

def run_sim(run_dir: Path, snap_dir: Path, snap_name: str, hex_path: Path, max_cyc: int, save_vcd: bool):
    if run_dir.exists():
        shutil.rmtree(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir = run_dir / "tmp"
    xud_dir = tmp_dir / "xud"
    xud_dir.mkdir(parents=True, exist_ok=True)

    shutil.copyfile(hex_path, run_dir / "prog.hex")
    shutil.copytree(snap_dir / "xsim.dir", run_dir / "xsim.dir")

    plus = [
        "-testplusarg ROM=prog.hex",
        f"-testplusarg MAXCYC={max_cyc}",
        "-testplusarg TXLOG=tx.csv",
        "-testplusarg MBLOG=mailbox.txt",
        "-testplusarg RAMDUMP=ram_dump.hex",
        "-testplusarg RERESET=1",
    ]
    if save_vcd:
        plus.append("-testplusarg DUMP_VCD")
    (run_dir / "go.f").write_text(f"{snap_name} " + " ".join(plus) + " -runall\n", encoding="ascii")

    bat = f"""@echo off
setlocal
set "TEMP={tmp_dir}"
set "TMP={tmp_dir}"
set "TMPDIR={tmp_dir}"
set "XILINX_LOCAL_USER_DATA={xud_dir}"
call "{VIVADO_ROOT}\\settings64.bat" > "{run_dir}\\step0_settings64.log" 2>&1
if errorlevel 1 exit /b 10
pushd "{run_dir}"
call "{VIVADO_ROOT}\\bin\\xsim.bat" -f go.f > "{run_dir}\\step3_xsim.log" 2>&1
set "RC=%ERRORLEVEL%"
popd
exit /b %RC%
"""
    (run_dir / "run_sim.cmd").write_text(bat, encoding="ascii")
    t0 = time.time()
    r = subprocess.run(["cmd.exe", "/d", "/c", str(run_dir / "run_sim.cmd")], capture_output=True, text=True)
    dt = round(time.time() - t0, 2)
    return {"run_dir": run_dir.relative_to(ROOT).as_posix(), "rc": r.returncode, "sim_sec": dt}

def main():
    gcc_ver = subprocess.run([str(GCC), "--version"], capture_output=True, text=True).stdout.splitlines()[0]
    summary = {
        "run_id": ROOT.name,
        "timestamp": datetime.now().isoformat(),
        "gcc_version": gcc_ver,
        "vivado_root": str(VIVADO_ROOT),
        "builds": {}, "snapshots": {}, "runs": {}
    }
    print(f"=== [1/3] Building 6 Firmware Images ({ROOT.name}) ===")
    for name, src, defs, is_base in BUILDS:
        info = build_firmware(name, src, defs, ROOT / "fw" / "out" / name)
        summary["builds"][name] = info
        print(f"  {name}: {info['bin_bytes']} B, sha256={info['hex_sha256'][:16]}...")

    print("=== [2/3] Compiling Frozen XSim Snapshots (SEHTAG 256-HAT & BASE) ===")
    summary["snapshots"]["sehtag"] = compile_snapshot(ROOT / "runs" / "snap_sehtag", "SNAP_SEHTAG", is_base=False)
    print(f"  SNAP_SEHTAG built in {summary['snapshots']['sehtag']['build_sec']} s")
    summary["snapshots"]["base"] = compile_snapshot(ROOT / "runs" / "snap_base", "SNAP_BASE", is_base=True)
    print(f"  SNAP_BASE built in {summary['snapshots']['base']['build_sec']} s")

    print("=== [3/3] Running 6 Vivado XSim Simulations ===")
    any_fail = False
    for name, src, defs, is_base in BUILDS:
        snap_key = "base" if is_base else "sehtag"
        snap_dir = ROOT / summary["snapshots"][snap_key]["snap_dir"]
        snap_name = summary["snapshots"][snap_key]["snap_name"]
        hex_path = ROOT / summary["builds"][name]["hex"]
        res = run_sim(ROOT / "runs" / name, snap_dir, snap_name, hex_path, max_cyc=25000, save_vcd=(not is_base))
        summary["runs"][name] = res
        xlog = (ROOT / "runs" / name / "step3_xsim.log").read_text(encoding="utf-8", errors="replace")
        tail = [l for l in xlog.splitlines() if "R15_" in l or "Fatal" in l or "ERROR" in l]
        print(f"  {name}: rc={res['rc']} ({res['sim_sec']} s) | {' ; '.join(tail)}")
        if res["rc"] != 0 or "R15_FW_DONE" not in xlog:
            any_fail = True

    (ROOT / "runs" / "run_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    sys.exit(1 if any_fail else 0)

if __name__ == "__main__":
    main()
