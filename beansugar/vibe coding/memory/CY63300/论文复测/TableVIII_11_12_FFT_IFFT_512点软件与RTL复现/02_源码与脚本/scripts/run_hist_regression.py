import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True

REPO = Path(r"D:\project\RISCV-63300\三方测试\Repo_Fanglongrui")
OLD_SUITE = Path(r"D:\project\RISCV-63300\_analysis\new_test_suite")
FFT_WORK = Path(r"D:\project\RISCV-63300\_analysis\table8_fft_ifft_512")
GSM_WORK = Path(r"D:\project\RISCV-63300\_analysis\table8_gsm_full")

GCC_RV = r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-gcc.exe"
SIZE_RV = r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-size.exe"
OBJDUMP_RV = r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-objdump.exe"
OBJCOPY_RV = r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-objcopy.exe"
IVERILOG_BIN = r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin"
IVERILOG = os.path.join(IVERILOG_BIN, "iverilog.exe")
VVP = os.path.join(IVERILOG_BIN, "vvp.exe")

SIM_ENV = os.environ.copy()
SIM_ENV["PATH"] = IVERILOG_BIN + os.pathsep + SIM_ENV.get("PATH", "")


def bin_to_hex32(bin_path: Path, hex_path: Path) -> int:
    data = bin_path.read_bytes()
    pad = (-len(data)) % 4
    if pad:
        data += b"\x00" * pad
    words = len(data) // 4
    with hex_path.open("w", encoding="utf-8") as f:
        for i in range(0, len(data), 4):
            w = struct.unpack_from("<I", data, i)[0]
            f.write(f"{w:08x}\n")
    return words


def compile_rtl(tb_v: Path, vvp_out: Path, log_path: Path):
    rtl_core = REPO / "rtl" / "core"
    rtl_utils = REPO / "rtl" / "utils"
    rtl_perips = REPO / "rtl" / "perips"
    core_v = [str(p) for p in sorted(rtl_core.glob("*.v")) if p.name != "defines.v"]
    util_v = [str(p) for p in sorted(rtl_utils.glob("*.v"))]
    cmd = [IVERILOG, "-g2012", "-I", str(rtl_core), "-I", str(rtl_utils), "-I", str(rtl_perips),
           "-o", str(vvp_out)] + core_v + util_v + [str(tb_v)]
    r = subprocess.run(cmd, capture_output=True, text=True, env=SIM_ENV)
    log_path.write_text(f"$ {' '.join(cmd)}\nrc={r.returncode}\n{r.stdout}\n{r.stderr}\n", encoding="utf-8")
    if r.returncode != 0:
        raise RuntimeError(f"iverilog failed: {r.stderr}")


def run_one(work: Path, vvp_path: Path, name: str, src_rel: str, hdrs: list, expected: dict):
    reg_dir = work / "hist_regression"
    (reg_dir / "src").mkdir(parents=True, exist_ok=True)
    (reg_dir / "build").mkdir(parents=True, exist_ok=True)
    (reg_dir / "logs").mkdir(parents=True, exist_ok=True)

    # Copy common + source read-only into local replica
    for f in ["cy63300_runtime.h", "link_cy63300.lds", "start.S"]:
        shutil.copy2(OLD_SUITE / "common" / f, reg_dir / "src" / f)
    shutil.copy2(OLD_SUITE / "s1_mibench" / src_rel, reg_dir / "src" / src_rel)
    for h in hdrs:
        shutil.copy2(OLD_SUITE / "s1_mibench" / h, reg_dir / "src" / h)

    src_dir = reg_dir / "src"
    bdir = reg_dir / "build"
    ldir = reg_dir / "logs"

    # 1. Host build & run
    exe = bdir / f"{name}_host.exe"
    hcmd = ["gcc", "-O2", "-Wall", "-Wextra", f"-I{src_dir}", str(src_dir / src_rel), "-o", str(exe)]
    hc = subprocess.run(hcmd, capture_output=True, text=True)
    hr = subprocess.run([str(exe)], capture_output=True, text=True, timeout=10) if hc.returncode == 0 else None
    hlog = f"$ {' '.join(hcmd)}\nrc={hc.returncode}\n{hc.stdout}\n{hc.stderr}\n"
    if hr:
        hlog += f"$ {exe}\nrc={hr.returncode}\n{hr.stdout}\n{hr.stderr}\n"
    (ldir / f"{name}_host.log").write_text(hlog, encoding="utf-8")

    # 2. RV32IM build
    start_o = bdir / "start.o"
    subprocess.run([GCC_RV, "-march=rv32im", "-mabi=ilp32", "-c", str(src_dir / "start.S"), "-o", str(start_o)], check=True)
    obj = bdir / f"{name}.o"
    elf = bdir / f"{name}.elf"
    binp = bdir / f"{name}.bin"
    memp = bdir / f"{name}.mem"
    mapp = bdir / f"{name}.map"

    rcmd1 = [GCC_RV, "-march=rv32im", "-mabi=ilp32", "-O2", "-ffunction-sections", "-fdata-sections",
             f"-I{src_dir}", "-c", str(src_dir / src_rel), "-o", str(obj)]
    r1 = subprocess.run(rcmd1, capture_output=True, text=True)
    rcmd2 = [GCC_RV, "-march=rv32im", "-mabi=ilp32", "-O2", "-nostdlib",
             "-T", str(src_dir / "link_cy63300.lds"), "-Wl,--gc-sections",
             f"-Wl,-Map={mapp}", str(start_o), str(obj), "-lgcc", "-o", str(elf)]
    r2 = subprocess.run(rcmd2, capture_output=True, text=True) if r1.returncode == 0 else None
    rsz = subprocess.run([SIZE_RV, str(elf)], capture_output=True, text=True)
    subprocess.run([OBJCOPY_RV, "-O", "binary", str(elf), str(binp)], check=True)
    nwords = bin_to_hex32(binp, memp)
    rdis = subprocess.run([OBJDUMP_RV, "-d", str(elf)], capture_output=True, text=True)
    (ldir / f"{name}_disasm.log").write_text(rdis.stdout, encoding="utf-8")
    sb_cnt = len(re.findall(r"\tsb\t", rdis.stdout))
    sh_cnt = len(re.findall(r"\tsh\t", rdis.stdout))
    parts = rsz.stdout.strip().splitlines()[-1].split()
    text_b, data_b, bss_b = int(parts[0]), int(parts[1]), int(parts[2])
    (ldir / f"{name}_rv32.log").write_text(
        f"$ {' '.join(rcmd1)}\nrc={r1.returncode}\n{r1.stdout}{r1.stderr}\n"
        f"$ {' '.join(rcmd2)}\nrc={r2.returncode}\n{r2.stdout}{r2.stderr}\n"
        f"{rsz.stdout}\nwords={nwords} sb={sb_cnt} sh={sh_cnt}\n", encoding="utf-8"
    )

    # 3. Full CPU RTL run
    t0 = time.perf_counter()
    sr = subprocess.run([VVP, str(vvp_path), f"+HEX={memp}", "+MAXCYC=2000000"],
                        capture_output=True, text=True, env=SIM_ENV, timeout=60)
    dt = time.perf_counter() - t0
    (ldir / f"{name}_rtl.log").write_text(
        f"rc={sr.returncode} elapsed_s={dt:.3f}\n{sr.stdout}\n{sr.stderr}\n", encoding="utf-8"
    )

    m = re.search(
        r"RTL_DONE status=(0x[0-9a-fA-F]+) bench_id=(\d+) pass=(\d+) checksum=(0x[0-9a-fA-F]+) cycles=(\d+) units=(\d+) aux0=(0x[0-9a-fA-F]+) sim_total_cyc=(\d+)",
        sr.stdout
    )
    mh = re.search(r"RTL_HEALTH oob=(\d+) xz=(\d+) traps=(\d+)", sr.stdout)
    mp = re.search(r"RTL_PERF scope=total cycles=(\d+) instret=(\d+) mul=(\d+) div=(\d+) div_stall=(\d+) load=(\d+) store=(\d+) rib_stall=(\d+) br_taken=(\d+)", sr.stdout)

    rec = {
        "name": name,
        "host_out": hr.stdout.strip() if hr else "ERR",
        "text": text_b, "data": data_b, "bss": bss_b, "mem_words": nwords,
        "sb": sb_cnt, "sh": sh_cnt,
        "elapsed_s": round(dt, 3),
        "rtl_status": m.group(1) if m else "ERR",
        "bench_id": int(m.group(2)) if m else -1,
        "pass": int(m.group(3)) if m else 0,
        "checksum": m.group(4) if m else "",
        "cycles": int(m.group(5)) if m else -1,
        "units": int(m.group(6)) if m else -1,
        "aux0": m.group(7) if m else "",
        "sim_total_cyc": int(m.group(8)) if m else -1,
        "oob": int(mh.group(1)) if mh else -1,
        "xz": int(mh.group(2)) if mh else -1,
        "traps": int(mh.group(3)) if mh else -1,
        "perf_total": {
            "instret": int(mp.group(2)), "mul": int(mp.group(3)), "div": int(mp.group(4)),
            "div_stall": int(mp.group(5)), "load": int(mp.group(6)), "store": int(mp.group(7)),
            "rib_stall": int(mp.group(8)), "br_taken": int(mp.group(9))
        } if mp else {},
        "expected": expected,
        "exact_match_dec8": bool(
            m and int(m.group(5)) == expected["cycles"]
            and m.group(4).lower() == expected["checksum"].lower()
            and int(m.group(2)) == expected["bench_id"]
            and int(m.group(6)) == expected["units"]
            and int(m.group(3)) == 1
        ),
    }
    return rec


def main():
    (GSM_WORK / "rtl").mkdir(parents=True, exist_ok=True)
    shutil.copy2(FFT_WORK / "rtl" / "tb_soc_perf.v", GSM_WORK / "rtl" / "tb_soc_perf.v")

    fft_vvp = FFT_WORK / "rtl" / "tb_soc_perf.vvp"
    gsm_vvp = GSM_WORK / "rtl" / "tb_soc_perf.vvp"
    compile_rtl(FFT_WORK / "rtl" / "tb_soc_perf.v", fft_vvp, FFT_WORK / "rtl" / "tb_soc_perf_compile.log")
    compile_rtl(GSM_WORK / "rtl" / "tb_soc_perf.v", gsm_vvp, GSM_WORK / "rtl" / "tb_soc_perf_compile.log")

    specs = [
        (FFT_WORK, fft_vvp, "mb_11_fft", "mb_11_fft.c", ["fft_common.h"],
         {"bench_id": 11, "cycles": 17071, "units": 64, "checksum": "0x00018003"}),
        (FFT_WORK, fft_vvp, "mb_12_ifft", "mb_12_ifft.c", ["fft_common.h"],
         {"bench_id": 12, "cycles": 19509, "units": 64, "checksum": "0xffffffa0"}),
        (GSM_WORK, gsm_vvp, "mb_15_gsm_enc", "mb_15_gsm_enc.c", ["gsm_common.h"],
         {"bench_id": 15, "cycles": 65179, "units": 160, "checksum": "0xffff60d5"}),
        (GSM_WORK, gsm_vvp, "mb_16_gsm_dec", "mb_16_gsm_dec.c", ["gsm_common.h"],
         {"bench_id": 16, "cycles": 37821, "units": 160, "checksum": "0xffffe120"}),
    ]
    results = []
    for work, vvp, name, src_rel, hdrs, exp in specs:
        rec = run_one(work, vvp, name, src_rel, hdrs, exp)
        results.append(rec)
        print(f"{name:15s} match_dec8={rec['exact_match_dec8']} cyc={rec['cycles']} (exp {exp['cycles']}) "
              f"chk={rec['checksum']} text={rec['text']} bss={rec['bss']} sb={rec['sb']} sh={rec['sh']} "
              f"oob={rec['oob']} xz={rec['xz']} traps={rec['traps']} dt={rec['elapsed_s']}s")

    (FFT_WORK / "hist_regression" / "hist_regression_summary.json").write_text(
        json.dumps([r for r in results if "fft" in r["name"]], indent=2) + "\n", encoding="utf-8"
    )
    (GSM_WORK / "hist_regression" / "hist_regression_summary.json").write_text(
        json.dumps([r for r in results if "gsm" in r["name"]], indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
