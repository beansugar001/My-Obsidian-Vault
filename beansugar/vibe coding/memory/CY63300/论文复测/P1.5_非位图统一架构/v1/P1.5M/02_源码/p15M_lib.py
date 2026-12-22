"""
P1.5M Standalone Build & Vivado 2022.2 XSim Library.
All temp/build/sim/wave files strictly inside D:\CY_SIM\P15M.
"""
import os, re, csv, json, time, shutil, struct, hashlib, subprocess
from pathlib import Path
from datetime import datetime

ROOT = Path(r"D:\CY_SIM\P15M")
TEMP_DIR = ROOT / "temp"
RTL_SRC = ROOT / "01_rtl"
MON_DIR = ROOT / "02_m1_monitor"
TB_FILE = MON_DIR / "tb_p15M.v"
OBS_V = Path(r"D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测")
OBS_A = OBS_V / r"P1.5_非位图统一架构\v1\P1.5M"

VIVADO_BIN = Path(r"D:\Xilinx\Vivado\2022.2\bin")
GCC_BIN = Path(r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin")
GCC = GCC_BIN / "riscv-none-embed-gcc.exe"
OBJCOPY = GCC_BIN / "riscv-none-embed-objcopy.exe"
OBJDUMP = GCC_BIN / "riscv-none-embed-objdump.exe"

RTL_FILES = [
    "bnbcache.v", "clint.v", "combined.v", "csr_reg.v", "ctrl.v", "div.v",
    "ex.v", "fnld.v", "fnst.v", "gen_dff.v", "hat_core_param.v", "id.v",
    "id_ex.v", "if_id.v", "ldptr.v", "mcu_memory_security.v",
    "mcu_security_system.v", "memory_security_instruction_handler.v",
    "metacache_t4.v", "pc_reg.v", "ram.v", "regs.v", "seu.v", "tcu.v",
    "tinyriscv.v", "rib.v"
]

M0_L0_DEFS = dict(
    CAP=8, POL=4, HAT_ENTRIES=256, HAT_BLOCK_SIZE=64, HAT_POOL_SHIFT=6,
    HAT_ALLOC_MODE=5, HAT_PARALLEL_WIDTH=16, HAT_MATCH_MODE=1, HAT_MATCH_WIDTH=32,
    HAT_ALLOC_ARCH=2, HAT_SPLIT_POLICY=2, HAT_FREE_TX_MODE=0, TRAP_HANDLER=1
)

BASE_DEFS = dict(BASE_MODE=None)

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for ch in iter(lambda: f.read(65536), b""):
            h.update(ch)
    return h.hexdigest()

def check_disk_guard():
    c_free = shutil.disk_usage("C:\\").free / (1024**3)
    d_free = shutil.disk_usage("D:\\").free / (1024**3)
    if d_free < 8.0:
        raise RuntimeError(f"DISK GUARD: D: free {d_free:.2f} GiB < 8.0 GiB")
    return round(c_free, 2), round(d_free, 2)

def update_status(task_id: str, state: str, note: str = ""):
    c_gb, d_gb = check_disk_guard()
    for sp in [ROOT / "00_audit" / "status.json", OBS_A / "status.json"]:
        sp.parent.mkdir(parents=True, exist_ok=True)
        if sp.exists():
            data = json.loads(sp.read_text(encoding="utf-8"))
        else:
            data = {"project": "P1.5M", "tasks": {}}
        data["updated_at"] = datetime.now().isoformat()
        data["disk_free_gb"] = {"C": c_gb, "D": d_gb}
        data["tasks"][task_id] = {"status": state, "note": note, "updated_at": data["updated_at"]}
        sp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

def run_cmd(cmd, cwd: Path, log_file: Path, timeout=1800):
    check_disk_guard()
    env = dict(os.environ)
    env["TEMP"] = str(TEMP_DIR)
    env["TMP"] = str(TEMP_DIR)
    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    with open(log_file, "w", encoding="utf-8", errors="replace") as fp:
        fp.write(f"CMD: {cmd}\nCWD: {cwd}\n\n")
        fp.flush()
        proc = subprocess.run(
            cmd, cwd=str(cwd), shell=True, env=env,
            stdout=fp, stderr=subprocess.STDOUT, timeout=timeout
        )
    dt = time.time() - t0
    text = log_file.read_text(encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise RuntimeError(f"Command failed (rc={proc.returncode}, {dt:.1f}s): {log_file}\n" + "\n".join(text.splitlines()[-25:]))
    if re.search(r"^(ERROR:|Fatal:)", text, re.M):
        raise RuntimeError(f"Tool error in {log_file}\n" + "\n".join(text.splitlines()[-25:]))
    return text, dt

def build_firmware(c_file: Path, out_dir: Path, name: str, extra_cflags=""):
    out_dir.mkdir(parents=True, exist_ok=True)
    elf = out_dir / f"{name}.elf"
    binf = out_dir / f"{name}.bin"
    hexf = out_dir / f"{name}.hex"
    disf = out_dir / f"{name}.dis"
    cmd = (
        f'"{GCC}" -O2 -march=rv32im -mabi=ilp32 -nostdlib -fno-builtin '
        f'-ffixed-x27 -msmall-data-limit=0 -I"{MON_DIR}" {extra_cflags} '
        f'-Wl,-T,"{MON_DIR / "link.ld"}",--no-relax '
        f'"{MON_DIR / "start.S"}" "{c_file}" -o "{elf}"'
    )
    run_cmd(cmd, out_dir, out_dir / f"build_{name}.log", timeout=120)
    run_cmd(f'"{OBJCOPY}" -O binary "{elf}" "{binf}"', out_dir, out_dir / f"objcopy_{name}.log", timeout=60)
    run_cmd(f'"{OBJDUMP}" -d "{elf}" > "{disf}"', out_dir, out_dir / f"objdump_{name}.log", timeout=60)
    raw = binf.read_bytes()
    if len(raw) % 4 != 0:
        raw += b"\x00" * (4 - (len(raw) % 4))
    hexf.write_text("".join(f"{x:08x}\n" for (x,) in struct.iter_unpack("<I", raw)), encoding="utf-8")
    return {
        "elf": elf, "bin": binf, "hex": hexf, "dis": disf,
        "bin_size": len(binf.read_bytes()), "elf_size": elf.stat().st_size,
        "elf_sha256": sha256_file(elf), "cmd": cmd
    }

def prepare_sim_dir(sim_dir: Path, defines: dict, rtl_src: Path = RTL_SRC, tb_file: Path = TB_FILE, force_rebuild=False):
    sim_dir.mkdir(parents=True, exist_ok=True)
    sig = json.dumps({"defs": defines, "rtl": str(rtl_src), "tb": sha256_file(tb_file)}, sort_keys=True)
    sig_file = sim_dir / ".build_sig.json"
    if not force_rebuild and sig_file.exists() and sig_file.read_text(encoding="utf-8") == sig and (sim_dir / "xsim.dir" / "SEHTAG").exists():
        return sim_dir, False
    rtl_dst = sim_dir / "rtl"
    if rtl_dst.exists():
        shutil.rmtree(rtl_dst)
    shutil.copytree(rtl_src, rtl_dst)
    shutil.copy(tb_file, sim_dir / "tb.v")
    defs = [f"-d {k}" if v is None else f"-d {k}={v}" for k, v in defines.items()]
    x_line = "-i rtl " + " ".join(defs) + " tb.v " + " ".join(f"rtl/{f}" for f in RTL_FILES)
    (sim_dir / "x.f").write_text(x_line + "\n", encoding="utf-8")
    (sim_dir / "e.f").write_text("d3 -relax -debug typical -s SEHTAG\n", encoding="utf-8")
    run_cmd(f'"{VIVADO_BIN / "xvlog.bat"}" -f x.f', sim_dir, sim_dir / "compile.txt", timeout=300)
    run_cmd(f'"{VIVADO_BIN / "xelab.bat"}" -f e.f', sim_dir, sim_dir / "elab.txt", timeout=300)
    sig_file.write_text(sig, encoding="utf-8")
    return sim_dir, True

def _safe_int(v: str) -> int:
    v = v.strip()
    return int(v) if re.fullmatch(r"-?\d+", v) else 0

def parse_sim_log(text: str) -> dict:
    regions, traps = [], []
    sim_pass = None
    for line in text.splitlines():
        if line.startswith("REGION_END "):
            d = {}
            for tok in line.split()[1:]:
                k, v = tok.split("=", 1)
                d[k] = _safe_int(v)
            regions.append(d)
        elif line.startswith("TRAP_EVENT "):
            d = {}
            for tok in line.split()[1:]:
                k, v = tok.split("=", 1)
                d[k] = v if k in ("pc", "addr", "wdata") else _safe_int(v)
            traps.append(d)
        elif line.startswith("SIM_PASS "):
            d = {}
            for tok in line.split()[1:]:
                k, v = tok.split("=", 1)
                d[k] = _safe_int(v)
            sim_pass = d
    return {"passed": sim_pass is not None, "sim_pass": sim_pass, "regions": regions, "traps": traps, "raw": text}

def run_xsim(sim_dir: Path, hex_file: Path, log_name="run.txt", limit=80000000,
             log_ops=0, log_mc=0, allow_fault=0, wave=0, opcsv="ops.csv", mccsv="mc.csv", timeout=3600):
    shutil.copy(hex_file, sim_dir / "fw.hex")
    args = [
        "SEHTAG", "-testplusarg", "ROM=fw.hex", "-testplusarg", f"LIMIT={limit}",
        "-testplusarg", f"LOG_OPS={log_ops}", "-testplusarg", f"LOG_MC={log_mc}",
        "-testplusarg", f"ALLOW_FAULT={allow_fault}",
        "-testplusarg", f"WAVE={wave}", "-testplusarg", f"OPCSV={opcsv}",
        "-testplusarg", f"MCCSV={mccsv}", "-runall"
    ]
    (sim_dir / "go.f").write_text(" ".join(args) + "\n", encoding="utf-8")
    text, dt = run_cmd(f'"{VIVADO_BIN / "xsim.bat"}" -f go.f', sim_dir, sim_dir / log_name, timeout=timeout)
    res = parse_sim_log(text)
    res["wall_sec"] = round(dt, 2)
    return res
