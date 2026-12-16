import json
import os
import re
import shutil
import subprocess as sp
from pathlib import Path

ROOT = Path(r"D:\project\RISCV-63300\_analysis\t56_hw_eval")
PAPER_TXT = Path(r"D:\project\RISCV-63300\_analysis\table_xii_hat_capacity_repro\01_论文原文与实验要求\paper_extracted_full.txt")


def discover_tools():
    print("=== 1. EDA TOOL DISCOVERY ===")
    info = {}
    for name in ("vivado", "quartus_sh", "quartus_map", "quartus_fit", "quartus_sta",
                 "quartus_pow", "quartus_eda", "yosys", "iverilog", "vvp", "verilator",
                 "gcc", "riscv-none-embed-gcc"):
        info[f"which_{name}"] = shutil.which(name)

    search_roots = {
        "vivado": [r"C:\Xilinx", r"D:\Xilinx", r"E:\Xilinx", r"C:\AMD", r"D:\AMD"],
        "quartus": [r"D:\quartus\quartus\bin64", r"C:\altera", r"C:\intelFPGA"],
        "yosys": [r"D:\project\tools", r"C:\msys64", r"C:\yosys", r"D:\yosys", r"C:\oss-cad-suite", r"D:\oss-cad-suite"],
        "verilator": [r"D:\project\tools", r"C:\msys64"],
        "iverilog": [r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin"],
    }
    found = {}
    for k, dirs in search_roots.items():
        hits = []
        for d in dirs:
            p = Path(d)
            if p.is_dir():
                for m in p.rglob(f"*{k}*.exe"):
                    hits.append(str(m))
                    if len(hits) >= 12:
                        break
        found[k] = hits
        print(f"  {k:10s}: {hits[:8]}")

    versions = {}
    version_cmds = {
        "quartus_sh":  [r"D:\quartus\quartus\bin64\quartus_sh.exe", "--version"],
        "quartus_pow": [r"D:\quartus\quartus\bin64\quartus_pow.exe", "--version"],
        "iverilog":    [r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin\iverilog.exe", "-V"],
        "riscv_gcc":   [r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-gcc.exe", "--version"],
        "python":      [r"D:\python\python.exe", "--version"],
    }
    env = os.environ.copy()
    env["PATH"] = r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin;D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin;" + env.get("PATH", "")
    for k, cmd in version_cmds.items():
        if Path(cmd[0]).exists():
            r = sp.run(cmd, stdout=sp.PIPE, stderr=sp.STDOUT, text=True, env=env)
            versions[k] = "\n".join(r.stdout.strip().splitlines()[:3])
            print(f"  [VER] {k}: {versions[k].splitlines()[0] if versions[k] else ''}")
    # Also check if yosys exists via scoop/choco/python/conda/msys
    if found["yosys"]:
        r = sp.run([found["yosys"][0], "-V"], stdout=sp.PIPE, stderr=sp.STDOUT, text=True)
        versions["yosys"] = r.stdout.strip()
        print(f"  [VER] yosys: {versions['yosys']}")

    out = {"which": info, "found": found, "versions": versions}
    (ROOT / "01_env" ).mkdir(parents=True, exist_ok=True)
    (ROOT / "01_env/tools.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")


def extract_paper_t56():
    print("\n=== 2. PAPER TABLE V & TABLE VI EXTRACTION ===")
    txt = PAPER_TXT.read_text(encoding="utf-8", errors="replace")
    (ROOT / "00_paper").mkdir(parents=True, exist_ok=True)

    # Extract Section VI-C and TABLE V and TABLE VI and FPGA/Methodology sections
    snippets = []
    for needle in [
        "TABLE V", "TABLE VI", "C. Hardware", "VI. EXPERIMENTAL", "Zynq", "0.145", "647", "5004"
    ]:
        pos = 0
        hits = []
        while True:
            i = txt.find(needle, pos)
            if i == -1:
                break
            hits.append(i)
            pos = i + len(needle)
        print(f"  needle {needle!r:18s}: {len(hits)} hits -> {hits[:6]}")
        for h in hits[:3]:
            snippets.append(f"\n===== NEEDLE {needle!r} @ {h} =====\n" + txt[max(0, h - 300):min(len(txt), h + 2200)])

    (ROOT / "00_paper/paper_t56_extracts.txt").write_text("\n".join(snippets), encoding="utf-8")

    # Print exact TABLE V and TABLE VI sections directly to stdout
    for marker in ("TABLE V\n", "TABLE VI\n", "TABLE V ", "TABLE VI "):
        idx = txt.find(marker)
        if idx != -1:
            print(f"\n--- {marker.strip()} (pos={idx}) ---")
            print(txt[max(0, idx - 150):idx + 1800])

    # Also check Section VI-A experimental setup (FPGA, Vivado, clock, power)
    idx_setup = txt.find("VI. EXPERIMENTAL")
    if idx_setup != -1:
        print(f"\n--- Section VI Experimental Setup (pos={idx_setup}) ---")
        print(txt[idx_setup:idx_setup + 2600])


if __name__ == "__main__":
    discover_tools()
    extract_paper_t56()
