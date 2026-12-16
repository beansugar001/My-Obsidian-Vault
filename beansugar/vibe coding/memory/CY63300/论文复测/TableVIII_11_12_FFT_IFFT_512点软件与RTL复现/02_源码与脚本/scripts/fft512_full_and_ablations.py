import concurrent.futures
import csv
import json
import math
import os
import re
import statistics
import struct
import subprocess
import sys
import time
from pathlib import Path
import numpy as np

sys.dont_write_bytecode = True

WORK = Path(r"D:\project\RISCV-63300\_analysis\table8_fft_ifft_512")
VVP_PATH = WORK / "rtl" / "tb_soc_perf.vvp"

GCC_RV = r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-gcc.exe"
NM_RV = r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-nm.exe"
SIZE_RV = r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-size.exe"
OBJDUMP_RV = r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-objdump.exe"
OBJCOPY_RV = r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-objcopy.exe"
IVERILOG_BIN = r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin"
VVP = os.path.join(IVERILOG_BIN, "vvp.exe")
SIM_ENV = os.environ.copy()
SIM_ENV["PATH"] = IVERILOG_BIN + os.pathsep + SIM_ENV.get("PATH", "")


def bin_to_hex32(bin_path: Path, hex_path: Path) -> int:
    data = bin_path.read_bytes()
    pad = (-len(data)) % 4
    if pad:
        data += b"\x00" * pad
    with hex_path.open("w", encoding="utf-8") as f:
        for i in range(0, len(data), 4):
            w = struct.unpack_from("<I", data, i)[0]
            f.write(f"{w:08x}\n")
    return len(data) // 4


def parse_elf_symbol(elf_path: Path, sym: str) -> int:
    r = subprocess.run([NM_RV, str(elf_path)], capture_output=True, text=True, check=True)
    for line in r.stdout.splitlines():
        parts = line.split()
        if len(parts) >= 3 and parts[2] == sym:
            return int(parts[0], 16)
    return 0


def read_hex_words(path: Path):
    return [int(x.strip(), 16) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def s32(u: int) -> int:
    return u - 0x100000000 if u >= 0x80000000 else u


def summarize_series(vals):
    s = sorted(vals)
    n = len(s)
    def pct(p):
        idx = min(n - 1, max(0, int(round((p / 100.0) * (n - 1)))))
        return s[idx]
    return {
        "count": n, "sum": sum(vals),
        "mean": round(statistics.mean(vals), 4),
        "stdev": round(statistics.pstdev(vals), 4),
        "min": s[0], "p50": pct(50), "p95": pct(95), "p99": pct(99), "max": s[-1],
    }


def build_rv32(bdir: Path, ldir: Path, name: str, src_path: Path, extra_cflags: list, extra_ldflags: list, opt="-O2"):
    bdir.mkdir(parents=True, exist_ok=True)
    ldir.mkdir(parents=True, exist_ok=True)
    start_o = bdir / "start_clean.o"
    if not start_o.exists():
        subprocess.run([GCC_RV, "-march=rv32im", "-mabi=ilp32", "-c",
                        str(WORK / "common" / "start_clean.S"), "-o", str(start_o)], check=True)
    obj = bdir / f"{name}.o"
    elf = bdir / f"{name}.elf"
    binp = bdir / f"{name}.bin"
    memp = bdir / f"{name}.mem"
    mapp = bdir / f"{name}.map"

    c1 = [GCC_RV, "-march=rv32im", "-mabi=ilp32", opt, "-ffunction-sections", "-fdata-sections",
          f"-I{WORK / 'common'}", f"-I{WORK / 'src'}"] + extra_cflags + ["-c", str(src_path), "-o", str(obj)]
    r1 = subprocess.run(c1, capture_output=True, text=True)
    if r1.returncode != 0:
        (ldir / f"{name}_build.log").write_text(f"$ {' '.join(c1)}\n{r1.stdout}{r1.stderr}\n", encoding="utf-8")
        return {"name": name, "build_ok": False, "error": r1.stderr}

    c2 = [GCC_RV, "-march=rv32im", "-mabi=ilp32", opt, "-nostdlib",
          "-T", str(WORK / "common" / "link_cy63300.lds"), "-Wl,--gc-sections",
          f"-Wl,-Map={mapp}", str(start_o), str(obj)] + extra_ldflags + ["-lgcc", "-o", str(elf)]
    r2 = subprocess.run(c2, capture_output=True, text=True)
    if r2.returncode != 0:
        (ldir / f"{name}_build.log").write_text(f"$ {' '.join(c1)}\n$ {' '.join(c2)}\n{r2.stdout}{r2.stderr}\n", encoding="utf-8")
        return {"name": name, "build_ok": False, "error": r2.stderr}

    rsz = subprocess.run([SIZE_RV, str(elf)], capture_output=True, text=True)
    subprocess.run([OBJCOPY_RV, "-O", "binary", str(elf), str(binp)], check=True)
    nwords = bin_to_hex32(binp, memp)
    rdis = subprocess.run([OBJDUMP_RV, "-d", str(elf)], capture_output=True, text=True)
    (ldir / f"{name}_disasm.log").write_text(rdis.stdout, encoding="utf-8")
    sb_cnt = len(re.findall(r"\tsb\t", rdis.stdout))
    sh_cnt = len(re.findall(r"\tsh\t", rdis.stdout))
    mul_s = len(re.findall(r"\tmulh?\t", rdis.stdout))
    parts = rsz.stdout.strip().splitlines()[-1].split()
    text_b, data_b, bss_b = int(parts[0]), int(parts[1]), int(parts[2])
    (ldir / f"{name}_build.log").write_text(
        f"$ {' '.join(c1)}\n$ {' '.join(c2)}\n{rsz.stdout}\nwords={nwords} sb={sb_cnt} sh={sh_cnt}\n", encoding="utf-8"
    )
    return {
        "name": name, "build_ok": True, "opt": opt,
        "text": text_b, "data": data_b, "bss": bss_b, "mem_words": nwords,
        "flash_ok": (text_b + data_b) <= 65536, "sram_ok": (data_b + bss_b + 64) <= 65536,
        "sb": sb_cnt, "sh": sh_cnt, "static_mul": mul_s,
        "sym_re": parse_elf_symbol(elf, "g_re"),
        "sym_im": parse_elf_symbol(elf, "g_im"),
        "sym_icyc": parse_elf_symbol(elf, "g_iter_cyc"),
        "sym_ichk": parse_elf_symbol(elf, "g_iter_chk"),
        "elf": str(elf), "bin": str(binp), "mem": str(memp), "map": str(mapp),
    }


def run_rtl(job: dict):
    ldir = Path(job["ldir"])
    run_id = job["run_id"]
    cmd = [VVP, str(VVP_PATH), f"+HEX={job['mem']}", f"+MAXCYC={job.get('maxcyc', 5000000)}"]
    if job.get("dump1_addr"):
        cmd += [f"+DUMP_ADDR={job['dump1_addr']:08x}", f"+DUMP_WORDS={job['dump1_words']}", f"+DUMP_FILE={job['dump1_file']}"]
    if job.get("dump2_addr"):
        cmd += [f"+DUMP2_ADDR={job['dump2_addr']:08x}", f"+DUMP2_WORDS={job['dump2_words']}", f"+DUMP2_FILE={job['dump2_file']}"]
    if job.get("vcd_file"):
        cmd += [f"+VCD={job['vcd_file']}"]

    t0 = time.perf_counter()
    try:
        sr = subprocess.run(cmd, capture_output=True, text=True, env=SIM_ENV, timeout=job.get("timeout", 3600))
        dt = time.perf_counter() - t0
        stdout, stderr, rc = sr.stdout, sr.stderr, sr.returncode
        timed_out = False
    except subprocess.TimeoutExpired as e:
        dt = time.perf_counter() - t0
        stdout = (e.stdout or b"").decode("utf-8", errors="ignore") if isinstance(e.stdout, bytes) else (e.stdout or "")
        stderr = (e.stderr or b"").decode("utf-8", errors="ignore") if isinstance(e.stderr, bytes) else (e.stderr or "")
        rc = -999
        timed_out = True

    (ldir / f"{run_id}_rtl.log").write_text(
        f"$ {' '.join(cmd)}\nrc={rc} timed_out={timed_out} elapsed_s={dt:.3f}\n{stdout}\n{stderr}\n", encoding="utf-8"
    )
    m = re.search(
        r"RTL_DONE status=(0x[0-9a-fA-F]+) bench_id=(\d+) pass=(\d+) checksum=(0x[0-9a-fA-F]+) cycles=(\d+) units=(\d+) aux0=(0x[0-9a-fA-F]+) sim_total_cyc=(\d+)",
        stdout
    )
    mh = re.search(r"RTL_HEALTH oob=(\d+) xz=(\d+) traps=(\d+) mb9=(0x[0-9a-fA-F]+) mb10=(0x[0-9a-fA-F]+) mb11=(0x[0-9a-fA-F]+) mb12=(0x[0-9a-fA-F]+)", stdout)
    mp_w = re.search(r"RTL_PERF scope=window cycles=(\d+) instret=(\d+) mul=(\d+) div=(\d+) div_stall=(\d+) load=(\d+) store=(\d+) rib_stall=(\d+) br_taken=(\d+)", stdout)
    mp_t = re.search(r"RTL_PERF scope=total cycles=(\d+) instret=(\d+) mul=(\d+) div=(\d+) div_stall=(\d+) load=(\d+) store=(\d+) rib_stall=(\d+) br_taken=(\d+)", stdout)

    def parse_perf(mp):
        if not mp:
            return {}
        cyc, ins = int(mp.group(1)), int(mp.group(2))
        return {
            "cycles": cyc, "instret": ins, "cpi": round(cyc / ins, 4) if ins else 0.0,
            "mul": int(mp.group(3)), "div": int(mp.group(4)), "div_stall": int(mp.group(5)),
            "load": int(mp.group(6)), "store": int(mp.group(7)),
            "rib_stall": int(mp.group(8)), "br_taken": int(mp.group(9)),
        }

    out = dict(job)
    out.update({
        "elapsed_s": round(dt, 3), "rc": rc, "timed_out": timed_out,
        "done": bool(m),
        "pass": int(m.group(3)) if m else 0,
        "checksum": m.group(4) if m else "",
        "cycles_total": int(m.group(5)) if m else -1,
        "iters": int(m.group(6)) if m else -1,
        "cycles_per_run": round(int(m.group(5)) / max(1, int(m.group(6))), 4) if m else -1,
        "aux0": int(m.group(7), 16) if m else -1,
        "sim_total_cyc": int(m.group(8)) if m else -1,
        "oob": int(mh.group(1)) if mh else -1,
        "xz": int(mh.group(2)) if mh else -1,
        "traps": int(mh.group(3)) if mh else -1,
        "mb9": int(mh.group(4), 16) if mh else -1,
        "mb10": int(mh.group(5), 16) if mh else -1,
        "perf_win": parse_perf(mp_w),
        "perf_tot": parse_perf(mp_t),
    })
    print(f"[RTL] {run_id:30s} done={out['done']} pass={out['pass']} cyc/run={out['cycles_per_run']:10.2f} "
          f"win_ins={out['perf_win'].get('instret',0):7d} cpi={out['perf_win'].get('cpi',0):.3f} "
          f"mul={out['perf_win'].get('mul',0):5d} rib={out['perf_win'].get('rib_stall',0):6d} "
          f"oob={out['oob']} xz={out['xz']} traps={out['traps']} dt={dt:.1f}s", flush=True)
    return out


def run_pc_roundtrip_and_parseval():
    """Verify FFT -> IFFT round-trip and Parseval energy conservation across all 8 test cases on PC."""
    vec_data = json.loads((WORK / "vectors" / "fft512_vectors.json").read_text(encoding="utf-8"))
    bdir = WORK / "build" / "roundtrip_pc"
    ldir = WORK / "logs" / "roundtrip_pc"
    bdir.mkdir(parents=True, exist_ok=True)
    ldir.mkdir(parents=True, exist_ok=True)

    rt_rep = {"V1_Q14": [], "V3_Q31": []}
    for var, tag in [(0, "V1_Q14"), (3, "V3_Q31")]:
        for idx, case in enumerate(vec_data["cases"]):
            exe = bdir / f"{tag}_rt_c{idx}.exe"
            cmd = [
                "gcc", "-O2", f"-I{WORK / 'common'}", f"-I{WORK / 'src'}",
                f"-DFFT_N=512u", f"-DFFT_VARIANT={var}", f"-DFFT_ONLY_CASE={idx}",
                "-DFFT_ROUNDTRIP=1u", "-DHOST_DUMP_OUT",
                str(WORK / "src" / "fft_param_ablation.c"), "-o", str(exe)
            ]
            subprocess.run(cmd, check=True)
            rr = subprocess.run([str(exe)], capture_output=True, text=True, check=True)
            (ldir / f"{tag}_rt_c{idx}.log").write_text(rr.stdout, encoding="utf-8")

            re_out, im_out = [], []
            for l in rr.stdout.splitlines():
                if l.startswith("PT "):
                    _, _, sr, sm = l.split()
                    re_out.append(int(sr)); im_out.append(int(sm))
            x_re = np.array(case["re_in"], dtype=np.float64)
            x_im = np.array(case["im_in"], dtype=np.float64)
            y_re = np.array(re_out, dtype=np.float64)
            y_im = np.array(im_out, dtype=np.float64)
            rt_max = float(max(np.max(np.abs(y_re - x_re)), np.max(np.abs(y_im - x_im))))
            rt_rmse = float(np.sqrt(np.mean((y_re - x_re)**2 + (y_im - x_im)**2)))

            # Parseval check from PC forward FFT log
            fwd_log = (WORK / "logs" / "verify8_pc" / f"{tag}_c{idx}_fft.log").read_text(encoding="utf-8")
            X_re, X_im = [], []
            for l in fwd_log.splitlines():
                if l.startswith("PT "):
                    _, _, sr, sm = l.split()
                    X_re.append(float(sr)); X_im.append(float(sm))
            e_time = float(np.sum(x_re**2 + x_im**2))
            e_freq = float(np.sum(np.array(X_re)**2 + np.array(X_im)**2)) / 512.0
            parseval_rel = 0.0 if e_time == 0.0 else abs(e_freq - e_time) / e_time

            rt_rep[tag].append({
                "case_idx": idx, "name": case["name"],
                "roundtrip_max_abs_err": round(rt_max, 4),
                "roundtrip_rmse": round(rt_rmse, 4),
                "parseval_time_energy": round(e_time, 2),
                "parseval_freq_energy_div_N": round(e_freq, 2),
                "parseval_rel_err": round(parseval_rel, 8),
                "pass": (rt_max <= 4.0) and (parseval_rel < 1e-3),
            })
    (WORK / "logs" / "roundtrip_parseval_pc.json").write_text(json.dumps(rt_rep, indent=2) + "\n", encoding="utf-8")
    for tag in ("V1_Q14", "V3_Q31"):
        n_ok = sum(1 for r in rt_rep[tag] if r["pass"])
        max_e = max(r["roundtrip_max_abs_err"] for r in rt_rep[tag])
        max_p = max(r["parseval_rel_err"] for r in rt_rep[tag])
        print(f"[PC Round-Trip & Parseval] {tag}: {n_ok}/8 PASS | max_rt_err={max_e:.2f} | max_parseval_rel={max_p:.2e}", flush=True)
    return rt_rep


def main():
    run_pc_roundtrip_and_parseval()
    pc_rep = json.loads((WORK / "logs" / "verify8_pc_summary.json").read_text(encoding="utf-8"))

    # =========================================================================
    # PHASE A: Fast RTL verification (512-pt bit-exact SRAM dump, VCD, roundtrip,
    #          point-count scaling 64/128/256/512, -O1/-O2/-O3/-Os, single-var variants)
    # =========================================================================
    ab_bdir = WORK / "build" / "ablations_rv32"
    ab_ldir = WORK / "logs" / "ablations_rv32"
    vcd_dir = WORK / "vcd"
    ab_bdir.mkdir(parents=True, exist_ok=True)
    ab_ldir.mkdir(parents=True, exist_ok=True)
    vcd_dir.mkdir(parents=True, exist_ok=True)

    phase_a_jobs = []

    # A1. 1x V1 & V3 FFT/IFFT with full 512-pt SRAM dump (re+im) & VCD for V3
    for ver, tag in [(1, "v1_q14"), (3, "v3_opt")]:
        for inv, mode in [(0, "fft"), (1, "ifft")]:
            nm = f"verify512_{tag}_{mode}_n1"
            b = build_rv32(ab_bdir, ab_ldir, nm, WORK / "src" / "fft512_bench.c",
                           [f"-DFFT_VER={ver}", f"-DFFT_INVERSE={inv}u", "-DFFT_ONLY_CASE=4",
                            "-DFFT_ITERS=1u", "-DENABLE_RTL_PERF_WIN"], [], opt="-O2")
            assert b["build_ok"] and b["sym_re"] and b["sym_im"], f"Missing re/im symbols in {nm}"
            j = dict(b, run_id=nm, ldir=str(ab_ldir), maxcyc=5000000,
                     category="verify512_sram_dump", ver=tag, mode=mode,
                     pc_expected_chk=pc_rep["V1_Q14" if ver == 1 else "V3_Q31"][4][mode]["checksum"],
                     dump1_addr=b["sym_re"], dump1_words=512, dump1_file=str(ab_ldir / f"{nm}_re.hex"),
                     dump2_addr=b["sym_im"], dump2_words=512, dump2_file=str(ab_ldir / f"{nm}_im.hex"))
            if ver == 3:
                j["vcd_file"] = str(vcd_dir / f"fft512_{tag}_{mode}_n1.vcd")
            phase_a_jobs.append(j)

    # A2. RTL Round-Trip FFT->IFFT on Case 4 (V1 & V3)
    for var, tag in [(0, "v1_q14"), (3, "v3_opt")]:
        nm = f"rtl_roundtrip_{tag}_c4"
        b = build_rv32(ab_bdir, ab_ldir, nm, WORK / "src" / "fft_param_ablation.c",
                       ["-DFFT_N=512u", f"-DFFT_VARIANT={var}", "-DFFT_ONLY_CASE=4",
                        "-DFFT_ROUNDTRIP=1u", "-DENABLE_RTL_PERF_WIN"], [], opt="-O2")
        assert b["build_ok"]
        phase_a_jobs.append(dict(b, run_id=nm, ldir=str(ab_ldir), maxcyc=5000000, category="rtl_roundtrip", ver=tag))

    # A3. Point-count scaling: N = 64, 128, 256, 512 (V1=variant 0, V3=variant 3) x (FFT, IFFT)
    for npts in (64, 128, 256, 512):
        for var, tag in [(0, "v1_q14"), (3, "v3_opt")]:
            for inv, mode in [(0, "fft"), (1, "ifft")]:
                nm = f"scale_N{npts}_{tag}_{mode}"
                b = build_rv32(ab_bdir, ab_ldir, nm, WORK / "src" / "fft_param_ablation.c",
                               [f"-DFFT_N={npts}u", f"-DFFT_VARIANT={var}", "-DFFT_ONLY_CASE=4",
                                f"-DFFT_INVERSE={inv}u", "-DENABLE_RTL_PERF_WIN"], [], opt="-O2")
                assert b["build_ok"]
                phase_a_jobs.append(dict(b, run_id=nm, ldir=str(ab_ldir), maxcyc=5000000,
                                         category="scale_N", npts=npts, ver=tag, mode=mode))

    # A4. Compiler optimization sweep: -O1, -O2, -O3, -Os on 512-pt V1 & V3 (FFT & IFFT)
    for opt in ("-O1", "-O2", "-O3", "-Os"):
        for ver, tag in [(1, "v1_q14"), (3, "v3_opt")]:
            for inv, mode in [(0, "fft"), (1, "ifft")]:
                nm = f"opt_{opt.strip('-')}_{tag}_{mode}"
                b = build_rv32(ab_bdir, ab_ldir, nm, WORK / "src" / "fft512_bench.c",
                               [f"-DFFT_VER={ver}", f"-DFFT_INVERSE={inv}u", "-DFFT_ONLY_CASE=4",
                                "-DFFT_ITERS=1u", "-DENABLE_RTL_PERF_WIN"], [], opt=opt)
                assert b["build_ok"]
                phase_a_jobs.append(dict(b, run_id=nm, ldir=str(ab_ldir), maxcyc=5000000,
                                         category="opt_sweep", ver=tag, mode=mode))

    # A5. Single-variable architecture ablation (N=512, -O2, variants 0..4)
    var_names = {
        0: "v1_q14_base",
        1: "v1b_q14_bitrevLUT",
        2: "v1c_q14_layoutS12",
        3: "v3_q31_mulh",
        4: "v3b_q14_mul32safe",
    }
    for var, vname in var_names.items():
        for inv, mode in [(0, "fft"), (1, "ifft")]:
            nm = f"var_{vname}_{mode}"
            b = build_rv32(ab_bdir, ab_ldir, nm, WORK / "src" / "fft_param_ablation.c",
                           ["-DFFT_N=512u", f"-DFFT_VARIANT={var}", "-DFFT_ONLY_CASE=4",
                            f"-DFFT_INVERSE={inv}u", "-DENABLE_RTL_PERF_WIN"], [], opt="-O2")
            assert b["build_ok"]
            phase_a_jobs.append(dict(b, run_id=nm, ldir=str(ab_ldir), maxcyc=5000000,
                                     category="variant_ablation", variant=var, vname=vname, mode=mode))

    print(f"\n[Phase A] Running {len(phase_a_jobs)} FFT/IFFT verification & ablation RTL runs across 6 workers...", flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        phase_a_res = list(ex.map(run_rtl, phase_a_jobs))

    # Check 512-pt SRAM dumps bit-for-bit vs PC!
    pc_rtl_512 = {}
    for r in phase_a_res:
        if r.get("category") == "verify512_sram_dump":
            tag_pc = "V1_Q14" if r["ver"] == "v1_q14" else "V3_Q31"
            pc_log = (WORK / "logs" / "verify8_pc" / f"{tag_pc}_c4_{r['mode']}.log").read_text(encoding="utf-8")
            pc_re, pc_im = [], []
            for l in pc_log.splitlines():
                if l.startswith("PT "):
                    _, _, sr, sm = l.split()
                    pc_re.append(int(sr)); pc_im.append(int(sm))
            rtl_re = [s32(w) for w in read_hex_words(Path(r["dump1_file"]))]
            rtl_im = [s32(w) for w in read_hex_words(Path(r["dump2_file"]))]
            re_diff = max(abs(a - b) for a, b in zip(pc_re, rtl_re))
            im_diff = max(abs(a - b) for a, b in zip(pc_im, rtl_im))
            pc_rtl_512[r["run_id"]] = {
                "re_max_diff": re_diff, "im_max_diff": im_diff,
                "bit_exact": (re_diff == 0 and im_diff == 0),
                "chk_eq_pc": (r["checksum"].lower() == r["pc_expected_chk"].lower()),
            }
            print(f"  [512-pt PC vs RTL] {r['run_id']}: re_diff={re_diff} im_diff={im_diff} bit_exact={pc_rtl_512[r['run_id']]['bit_exact']}", flush=True)

    (WORK / "logs" / "fft512_phase_a_summary.json").write_text(
        json.dumps({"pc_vs_rtl_512pt": pc_rtl_512, "runs": phase_a_res}, indent=2) + "\n", encoding="utf-8"
    )
    print("[Phase A] Saved fft512_phase_a_summary.json!", flush=True)

    # =========================================================================
    # PHASE B: Genuine FULL-SCALE 250-iteration RTL runs (V3 continuous 250x,
    #          V1 10x25=250x batched + V2 MiBench soft-float 1x exact cycles)
    # =========================================================================
    fb_bdir = WORK / "build" / "full_rv32"
    fb_ldir = WORK / "logs" / "full_rv32"
    fb_bdir.mkdir(parents=True, exist_ok=True)
    fb_ldir.mkdir(parents=True, exist_ok=True)

    phase_b_jobs = []

    # B1. V3 (optimized Q31/mulh) SINGLE CONTINUOUS ELF for full 250 iterations (FFT & IFFT)
    for inv, mode in [(0, "fft"), (1, "ifft")]:
        nm = f"v3_opt_{mode}_full250"
        b = build_rv32(fb_bdir, fb_ldir, nm, WORK / "src" / "fft512_bench.c",
                       [f"-DFFT_VER=3", f"-DFFT_INVERSE={inv}u", "-DFFT_ONLY_CASE=4",
                        "-DFFT_ITERS=250u", "-DENABLE_RTL_PERF_WIN"], [], opt="-O2")
        assert b["build_ok"] and b["sym_icyc"] and b["sym_ichk"], f"Missing iter symbols in {nm}"
        phase_b_jobs.append(dict(
            b, run_id=nm, ldir=str(fb_ldir), maxcyc=40000000, timeout=7200,
            category="full250_v3_single", ver="v3_opt", mode=mode,
            pc_expected_chk=pc_rep["V3_Q31"][4][mode]["checksum"],
            dump1_addr=b["sym_icyc"], dump1_words=250, dump1_file=str(fb_ldir / f"{nm}_icyc.hex"),
            dump2_addr=b["sym_ichk"], dump2_words=250, dump2_file=str(fb_ldir / f"{nm}_ichk.hex"),
        ))

    # B2. V2 (Official MiBench fourierf.c soft-float) 1x FFT & IFFT with generous timeout (3600s, 30M cyc)
    for inv, mode in [(0, "fft"), (1, "ifft")]:
        nm = f"v2_mibench_float_{mode}_n1"
        b = build_rv32(fb_bdir, fb_ldir, nm, WORK / "src" / "fft512_v2_mibench_float.c",
                       [f"-DFFT_INVERSE={inv}", "-DENABLE_RTL_PERF_WIN"], ["-lm"], opt="-O2")
        assert b["build_ok"] and b["flash_ok"]
        phase_b_jobs.append(dict(
            b, run_id=nm, ldir=str(fb_ldir), maxcyc=35000000, timeout=4500,
            category="v2_mibench_float", ver="v2_mibench_float", mode=mode,
        ))

    # B3. V1 (unoptimized Q14) 250 real iterations = 10 batches x 25 iterations each (FFT & IFFT)
    for inv, mode in [(0, "fft"), (1, "ifft")]:
        nm_elf = f"v1_q14_{mode}_n25"
        b = build_rv32(fb_bdir, fb_ldir, nm_elf, WORK / "src" / "fft512_bench.c",
                       [f"-DFFT_VER=1", f"-DFFT_INVERSE={inv}u", "-DFFT_ONLY_CASE=4",
                        "-DFFT_ITERS=25u", "-DENABLE_RTL_PERF_WIN"], [], opt="-O2")
        assert b["build_ok"]
        for batch in range(10):
            rid = f"v1_q14_{mode}_250_b{batch}"
            phase_b_jobs.append(dict(
                b, run_id=rid, ldir=str(fb_ldir), maxcyc=10000000, timeout=2400,
                category="full250_v1_batch", ver="v1_q14", mode=mode, batch=batch,
                pc_expected_chk=pc_rep["V1_Q14"][4][mode]["checksum"],
                dump1_addr=b["sym_icyc"], dump1_words=25, dump1_file=str(fb_ldir / f"{rid}_icyc.hex"),
                dump2_addr=b["sym_ichk"], dump2_words=25, dump2_file=str(fb_ldir / f"{rid}_ichk.hex"),
            ))

    print(f"\n[Phase B] Running {len(phase_b_jobs)} full-scale 250x + V2 soft-float RTL jobs across 6 workers...", flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        phase_b_res = list(ex.map(run_rtl, phase_b_jobs))

    # Assemble per-iteration CSVs (250 rows each) for V3 FFT, V3 IFFT, V1 FFT, V1 IFFT
    full_summary = {"V3_opt": {}, "V1_Q14": {}, "V2_MiBench_float": {}, "runs": phase_b_res}
    for mode, target in [("fft", 110000), ("ifft", 120000)]:
        # V3 single ELF
        r3 = next(r for r in phase_b_res if r["run_id"] == f"v3_opt_{mode}_full250")
        c3 = read_hex_words(Path(r3["dump1_file"])) if r3["done"] else []
        k3 = read_hex_words(Path(r3["dump2_file"])) if r3["done"] else []
        with (fb_ldir / f"v3_opt_{mode}_250_per_iter.csv").open("w", newline="", encoding="utf-8") as cf:
            w = csv.writer(cf)
            w.writerow(["iter", "cycles", "checksum", "match_pc"])
            exp = r3["pc_expected_chk"].lower()
            for idx, (cc, kk) in enumerate(zip(c3, k3)):
                w.writerow([idx, cc, f"0x{kk:08x}", f"0x{kk:08x}" == exp])
        st3 = summarize_series(c3) if c3 else {}
        full_summary["V3_opt"][mode] = {
            "paper_target_cyc": target,
            "stats_250": st3,
            "rel_err_pct": round((st3["mean"] - target) / target * 100.0, 2) if st3 else None,
            "abs_diff_cyc": round(st3["mean"] - target, 2) if st3 else None,
            "ratio_vs_paper": round(st3["mean"] / target, 4) if st3 else None,
            "ops_per_sec_16mhz": round(16000000.0 / st3["mean"], 2) if st3 else None,
            "prep_cyc_total": r3["mb10"],
            "timer_ovh": r3["mb9"],
            "perf_win": r3["perf_win"],
            "all_250_chk_match_pc": all(f"0x{kk:08x}" == r3["pc_expected_chk"].lower() for kk in k3) if k3 else False,
        }

        # V1 10 x 25 batches
        c1, k1 = [], []
        exp1 = pc_rep["V1_Q14"][4][mode]["checksum"].lower()
        for b_idx in range(10):
            rb = next(r for r in phase_b_res if r["run_id"] == f"v1_q14_{mode}_250_b{b_idx}")
            if rb["done"]:
                c1.extend(read_hex_words(Path(rb["dump1_file"])))
                k1.extend(read_hex_words(Path(rb["dump2_file"])))
        with (fb_ldir / f"v1_q14_{mode}_250_per_iter.csv").open("w", newline="", encoding="utf-8") as cf:
            w = csv.writer(cf)
            w.writerow(["iter", "batch", "cycles", "checksum", "match_pc"])
            for idx, (cc, kk) in enumerate(zip(c1, k1)):
                w.writerow([idx, idx // 25, cc, f"0x{kk:08x}", f"0x{kk:08x}" == exp1])
        st1 = summarize_series(c1) if c1 else {}
        r1_b0 = next(r for r in phase_b_res if r["run_id"] == f"v1_q14_{mode}_250_b0")
        full_summary["V1_Q14"][mode] = {
            "paper_target_cyc": target,
            "stats_250": st1,
            "rel_err_pct": round((st1["mean"] - target) / target * 100.0, 2) if st1 else None,
            "abs_diff_cyc": round(st1["mean"] - target, 2) if st1 else None,
            "ratio_vs_paper": round(st1["mean"] / target, 4) if st1 else None,
            "ops_per_sec_16mhz": round(16000000.0 / st1["mean"], 2) if st1 else None,
            "perf_win": r1_b0["perf_win"],
            "all_250_chk_match_pc": (len(k1) == 250) and all(f"0x{kk:08x}" == exp1 for kk in k1),
        }

        # V2 soft-float
        r2 = next(r for r in phase_b_res if r["run_id"] == f"v2_mibench_float_{mode}_n1")
        full_summary["V2_MiBench_float"][mode] = {
            "done": r2["done"], "timed_out": r2["timed_out"], "pass": r2["pass"],
            "cycles": r2["cycles_total"], "sim_total_cyc": r2["sim_total_cyc"],
            "ratio_vs_paper": round(r2["cycles_total"] / target, 2) if r2["done"] else None,
            "perf_win": r2["perf_win"],
            "text": r2["text"], "bss": r2["bss"], "sb": r2["sb"], "sh": r2["sh"],
        }

    (WORK / "logs" / "fft512_full250_summary.json").write_text(json.dumps(full_summary, indent=2) + "\n", encoding="utf-8")
    print("\n=== FULL-SCALE 512-PT FFT / IFFT (250 REAL ITERATIONS) SUMMARY ===", flush=True)
    for ver in ("V3_opt", "V1_Q14"):
        for mode in ("fft", "ifft"):
            d = full_summary[ver][mode]
            st = d["stats_250"]
            if st:
                print(f"{ver:8s} {mode:4s}: n={st['count']} mean={st['mean']:.2f} min={st['min']} p50={st['p50']} max={st['max']} "
                      f"err={d['rel_err_pct']:+.2f}% 16MHz={d['ops_per_sec_16mhz']} ops/s chk250={d['all_250_chk_match_pc']}", flush=True)
    for mode in ("fft", "ifft"):
        d2 = full_summary["V2_MiBench_float"][mode]
        print(f"V2_float {mode:4s}: done={d2['done']} pass={d2['pass']} cyc={d2['cycles']} ratio_vs_paper={d2['ratio_vs_paper']}x", flush=True)


if __name__ == "__main__":
    main()
