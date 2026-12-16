import concurrent.futures
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import time
from pathlib import Path
import numpy as np

sys.dont_write_bytecode = True

WORK = Path(r"D:\project\RISCV-63300\_analysis\table8_fft_ifft_512")
OLD_COMMON = Path(r"D:\project\RISCV-63300\_analysis\new_test_suite\common")
VVP_PATH = WORK / "rtl" / "tb_soc_perf.vvp"

GCC_RV = r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-gcc.exe"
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


def verify_all_8_on_pc():
    """Run all 8 test vectors for V1 (Q14) and V3 (Q31) on PC and verify against NumPy."""
    vec_data = json.loads((WORK / "vectors" / "fft512_vectors.json").read_text(encoding="utf-8"))
    bdir = WORK / "build" / "verify8_pc"
    ldir = WORK / "logs" / "verify8_pc"
    bdir.mkdir(parents=True, exist_ok=True)
    ldir.mkdir(parents=True, exist_ok=True)

    # Also build a tiny round-trip PC checker for all 8 cases
    report = {"V1_Q14": [], "V3_Q31": []}

    for ver, tag in [(1, "V1_Q14"), (3, "V3_Q31")]:
        for idx, case in enumerate(vec_data["cases"]):
            c_rec = {"case_idx": idx, "name": case["name"], "is_real": case["is_real"]}
            for inv, mode in [(0, "fft"), (1, "ifft")]:
                exe = bdir / f"{tag}_c{idx}_{mode}.exe"
                cmd = [
                    "gcc", "-O2", "-Wall", "-Wextra",
                    f"-I{WORK / 'common'}", f"-I{WORK / 'src'}",
                    f"-DFFT_VER={ver}", f"-DFFT_INVERSE={inv}u",
                    f"-DFFT_ONLY_CASE={idx}", "-DFFT_ITERS=1u", "-DHOST_DUMP_OUT",
                    str(WORK / "src" / "fft512_bench.c"), "-o", str(exe)
                ]
                rc = subprocess.run(cmd, capture_output=True, text=True)
                assert rc.returncode == 0, f"PC build failed {tag} c{idx} {mode}: {rc.stderr}"
                rr = subprocess.run([str(exe)], capture_output=True, text=True, timeout=10)
                assert rr.returncode == 0, f"PC run failed {tag} c{idx} {mode}: {rr.stderr}"
                (ldir / f"{tag}_c{idx}_{mode}.log").write_text(rr.stdout + rr.stderr, encoding="utf-8")

                re_out = np.zeros(512, dtype=np.int32)
                im_out = np.zeros(512, dtype=np.int32)
                chk = ""
                for line in rr.stdout.splitlines():
                    if line.startswith("PT "):
                        _, si, sr, sm = line.split()
                        re_out[int(si)] = int(sr)
                        im_out[int(si)] = int(sm)
                    elif line.startswith("BENCH "):
                        m = re.search(r"checksum=(0x[0-9a-fA-F]+)", line)
                        if m:
                            chk = m.group(1)

                ref_re = np.array(case["fft_ref_re" if inv == 0 else "ifft_ref_re"], dtype=np.float64)
                ref_im = np.array(case["fft_ref_im" if inv == 0 else "ifft_ref_im"], dtype=np.float64)
                err_re = np.abs(re_out.astype(np.float64) - ref_re)
                err_im = np.abs(im_out.astype(np.float64) - ref_im)
                max_abs_err = float(max(np.max(err_re), np.max(err_im)))
                rmse = float(np.sqrt(np.mean(err_re**2 + err_im**2)))

                mag_out = np.hypot(re_out.astype(np.float64), im_out.astype(np.float64))
                peak_out = int(np.argmax(mag_out))
                peak_ref = int(case["peak_bin"])

                # Conjugate symmetry check for real inputs on forward FFT
                conj_max_err = 0.0
                if inv == 0 and case["is_real"]:
                    sym_re = np.abs(re_out[1:256] - re_out[511:256:-1])
                    sym_im = np.abs(im_out[1:256] + im_out[511:256:-1])
                    conj_max_err = float(max(np.max(sym_re), np.max(sym_im)))

                # Thresholds derived analytically in gen_fft_assets.py
                if inv == 0:
                    thresh = 2048.0 if case["name"].startswith("near_bound") else 256.0
                else:
                    thresh = 8.0 if case["name"].startswith("near_bound") else 4.0

                peak_ok = True if (inv == 1 or case["name"] in ("all_zero", "impulse")) else (
                    peak_out == peak_ref or peak_out == (512 - peak_ref) % 512
                )
                ok = (max_abs_err <= thresh) and peak_ok and (conj_max_err <= thresh)
                c_rec[mode] = {
                    "checksum": chk,
                    "max_abs_err": round(max_abs_err, 4),
                    "rmse": round(rmse, 4),
                    "thresh": thresh,
                    "peak_out": peak_out,
                    "peak_ref": peak_ref,
                    "peak_ok": peak_ok,
                    "conj_sym_max_err": conj_max_err,
                    "pass": ok,
                }
            report[tag].append(c_rec)

    (WORK / "logs" / "verify8_pc_summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    for tag in ("V1_Q14", "V3_Q31"):
        n_ok = sum(1 for r in report[tag] if r["fft"]["pass"] and r["ifft"]["pass"])
        print(f"[PC 8-case NumPy] {tag}: {n_ok}/8 PASS")
        for r in report[tag]:
            print(f"  c{r['case_idx']} {r['name']:24s} FFT max={r['fft']['max_abs_err']:7.2f} rmse={r['fft']['rmse']:6.2f} sym={r['fft']['conj_sym_max_err']:5.1f} ok={r['fft']['pass']} | "
                  f"IFFT max={r['ifft']['max_abs_err']:5.2f} rmse={r['ifft']['rmse']:5.2f} ok={r['ifft']['pass']}")
    return report


def build_rv32(name: str, src_path: Path, extra_cflags: list, extra_ldflags: list, opt="-O2"):
    bdir = WORK / "build" / "short_rv32"
    ldir = WORK / "logs" / "short_rv32"
    bdir.mkdir(parents=True, exist_ok=True)
    ldir.mkdir(parents=True, exist_ok=True)

    shutil.copy2(OLD_COMMON / "link_cy63300.lds", WORK / "common" / "link_cy63300.lds")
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
        (ldir / f"{name}_build.log").write_text(f"$ {' '.join(c1)}\n{r1.stdout}\n{r1.stderr}\n", encoding="utf-8")
        return {"name": name, "build_ok": False, "error": r1.stderr}

    c2 = [GCC_RV, "-march=rv32im", "-mabi=ilp32", opt, "-nostdlib",
          "-T", str(WORK / "common" / "link_cy63300.lds"), "-Wl,--gc-sections",
          f"-Wl,-Map={mapp}", str(start_o), str(obj)] + extra_ldflags + ["-lgcc", "-o", str(elf)]
    r2 = subprocess.run(c2, capture_output=True, text=True)
    if r2.returncode != 0:
        (ldir / f"{name}_build.log").write_text(f"$ {' '.join(c1)}\n$ {' '.join(c2)}\n{r2.stdout}\n{r2.stderr}\n", encoding="utf-8")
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
        "name": name, "build_ok": True,
        "text": text_b, "data": data_b, "bss": bss_b, "mem_words": nwords,
        "flash_ok": (text_b + data_b) <= 65536, "sram_ok": (data_b + bss_b + 64) <= 65536,
        "sb": sb_cnt, "sh": sh_cnt, "static_mul": mul_s,
        "elf": str(elf), "bin": str(binp), "mem": str(memp), "map": str(mapp),
    }


def run_rtl_one(job: dict):
    ldir = WORK / "logs" / "short_rv32"
    cmd = [VVP, str(VVP_PATH), f"+HEX={job['mem']}", f"+MAXCYC={job.get('maxcyc', 5000000)}"]
    if job.get("dump_re_addr"):
        cmd += [f"+DUMP_ADDR={job['dump_re_addr']:08x}", "+DUMP_WORDS=1024", f"+DUMP_FILE={job['dump_file']}"]
    t0 = time.perf_counter()
    sr = subprocess.run(cmd, capture_output=True, text=True, env=SIM_ENV, timeout=job.get("timeout", 600))
    dt = time.perf_counter() - t0
    (ldir / f"{job['name']}_rtl.log").write_text(
        f"$ {' '.join(cmd)}\nrc={sr.returncode} elapsed_s={dt:.3f}\n{sr.stdout}\n{sr.stderr}\n", encoding="utf-8"
    )
    m = re.search(
        r"RTL_DONE status=(0x[0-9a-fA-F]+) bench_id=(\d+) pass=(\d+) checksum=(0x[0-9a-fA-F]+) cycles=(\d+) units=(\d+) aux0=(0x[0-9a-fA-F]+) sim_total_cyc=(\d+)",
        sr.stdout
    )
    mh = re.search(r"RTL_HEALTH oob=(\d+) xz=(\d+) traps=(\d+) mb9=(0x[0-9a-fA-F]+) mb10=(0x[0-9a-fA-F]+) mb11=(0x[0-9a-fA-F]+) mb12=(0x[0-9a-fA-F]+)", sr.stdout)
    mp_w = re.search(r"RTL_PERF scope=window cycles=(\d+) instret=(\d+) mul=(\d+) div=(\d+) div_stall=(\d+) load=(\d+) store=(\d+) rib_stall=(\d+) br_taken=(\d+)", sr.stdout)
    mp_t = re.search(r"RTL_PERF scope=total cycles=(\d+) instret=(\d+) mul=(\d+) div=(\d+) div_stall=(\d+) load=(\d+) store=(\d+) rib_stall=(\d+) br_taken=(\d+)", sr.stdout)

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
        "elapsed_s": round(dt, 3),
        "done": bool(m),
        "pass": int(m.group(3)) if m else 0,
        "checksum": m.group(4) if m else "",
        "cycles_total": int(m.group(5)) if m else -1,
        "iters": int(m.group(6)) if m else -1,
        "cycles_per_run": round(int(m.group(5)) / max(1, int(m.group(6))), 2) if m else -1,
        "first_iter_cyc": int(m.group(7), 16) if m else -1,
        "sim_total_cyc": int(m.group(8)) if m else -1,
        "oob": int(mh.group(1)) if mh else -1,
        "xz": int(mh.group(2)) if mh else -1,
        "traps": int(mh.group(3)) if mh else -1,
        "timer_ovh": int(mh.group(4), 16) if mh else -1,
        "prep_cyc": int(mh.group(5), 16) if mh else -1,
        "re_addr": mh.group(6) if mh else "",
        "im_addr": mh.group(7) if mh else "",
        "perf_win": parse_perf(mp_w),
        "perf_tot": parse_perf(mp_t),
    })
    return out


def main():
    pc_rep = verify_all_8_on_pc()

    # Build V1 (unoptimized Q14) and V3 (optimized Q31/mulh) for 1x and 10x on Case 4 (multi_tone)
    # Plus V2 (MiBench soft-float) 1x FFT & IFFT!
    jobs = []
    for ver, tag in [(1, "v1_q14"), (3, "v3_opt")]:
        for inv, mode in [(0, "fft"), (1, "ifft")]:
            for iters in (1, 10):
                name = f"{tag}_{mode}_n{iters}"
                b = build_rv32(
                    name, WORK / "src" / "fft512_bench.c",
                    [f"-DFFT_VER={ver}", f"-DFFT_INVERSE={inv}u", "-DFFT_ONLY_CASE=4",
                     f"-DFFT_ITERS={iters}u", "-DENABLE_RTL_PERF_WIN"],
                    [], opt="-O2"
                )
                assert b["build_ok"], f"Build failed {name}: {b.get('error')}"
                b["maxcyc"] = 5000000
                b["pc_expected_chk"] = pc_rep["V1_Q14" if ver == 1 else "V3_Q31"][4][mode]["checksum"]
                jobs.append(b)

    # Also test V2 (official MiBench fourierf.c soft-float) with newlib libm
    for inv, mode in [(0, "fft"), (1, "ifft")]:
        name = f"v2_mibench_float_{mode}_n1"
        b = build_rv32(
            name, WORK / "src" / "fft512_v2_mibench_float.c",
            [f"-DFFT_INVERSE={inv}", "-DENABLE_RTL_PERF_WIN"],
            ["-lm"], opt="-O2"
        )
        print(f"[V2 MiBench float build] {name}: build_ok={b['build_ok']} text={b.get('text')} bss={b.get('bss')} flash_ok={b.get('flash_ok')} err={b.get('error','')[:120]}")
        if b["build_ok"] and b["flash_ok"]:
            b["maxcyc"] = 10000000
            jobs.append(b)

    print(f"\nRunning {len(jobs)} short RTL simulations in parallel...")
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        results = list(ex.map(run_rtl_one, jobs))

    print("\n=== SHORT-RUN 512-PT FFT/IFFT RTL RESULTS ===")
    for r in results:
        chk_ok = (r["checksum"].lower() == r.get("pc_expected_chk", "").lower()) if r.get("pc_expected_chk") else "N/A"
        pw = r.get("perf_win", {})
        print(f"{r['name']:26s} done={r['done']} pass={r['pass']} chk_eq_pc={chk_ok} "
              f"cyc/run={r['cycles_per_run']:10.1f} first={r['first_iter_cyc']:8d} "
              f"win_cyc={pw.get('cycles',0):8d} ins={pw.get('instret',0):8d} cpi={pw.get('cpi',0):.3f} "
              f"mul={pw.get('mul',0):5d} rib={pw.get('rib_stall',0):6d} "
              f"text={r['text']:5d} bss={r['bss']:5d} sb={r['sb']} sh={r['sh']} "
              f"oob={r['oob']} xz={r['xz']} traps={r['traps']} dt={r['elapsed_s']:.1f}s")

    # Export full 512 complex points from RTL SRAM for V1 and V3 (FFT & IFFT, Case 4) and verify 100% point-by-point vs PC!
    dump_jobs = []
    for r in results:
        if r["name"] in ("v1_q14_fft_n1", "v1_q14_ifft_n1", "v3_opt_fft_n1", "v3_opt_ifft_n1"):
            re_a = int(r["re_addr"], 16)
            im_a = int(r["im_addr"], 16)
            # Dump g_re (512 words) and g_im (512 words) — check if contiguous
            j_re = dict(r, name=r["name"] + "_dump_re", dump_re_addr=re_a,
                        dump_file=str(WORK / "logs" / "short_rv32" / f"{r['name']}_sram_re.hex"))
            dump_jobs.append((j_re, re_a, im_a))

    # Quick check: re_a and im_a are adjacent 2048-byte static arrays, let's verify!
    for j, re_a, im_a in dump_jobs:
        if im_a == re_a + 2048:
            print(f"  [Dump] {j['name']}: g_re=0x{re_a:08x}, g_im=0x{im_a:08x} contiguous -> single 1024-word dump")
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        dump_res = list(ex.map(lambda x: run_rtl_one(x[0]), dump_jobs))

    # Point-by-point PC vs RTL check (all 512 Re + 512 Im = 1024 int32 values!)
    pc_rtl_cmp = {}
    for dr, (_, re_a, im_a) in zip(dump_res, dump_jobs):
        base_name = dr["name"].replace("_dump_re", "")
        tag = "V1_Q14" if base_name.startswith("v1") else "V3_Q31"
        mode = "ifft" if "ifft" in base_name else "fft"
        pc_log = (WORK / "logs" / "verify8_pc" / f"{tag}_c4_{mode}.log").read_text(encoding="utf-8")
        pc_re, pc_im = [], []
        for l in pc_log.splitlines():
            if l.startswith("PT "):
                _, _, sr, sm = l.split()
                pc_re.append(int(sr)); pc_im.append(int(sm))
        hex_words = [int(x.strip(), 16) for x in Path(dr["dump_file"]).read_text(encoding="utf-8").splitlines() if x.strip()]
        def s32(u): return u - 0x100000000 if u >= 0x80000000 else u
        rtl_re = [s32(w) for w in hex_words[:512]]
        rtl_im = [s32(w) for w in hex_words[512:1024]] if im_a == re_a + 2048 else []
        re_diff = max(abs(a - b) for a, b in zip(pc_re, rtl_re))
        im_diff = max(abs(a - b) for a, b in zip(pc_im, rtl_im)) if rtl_im else -1
        pc_rtl_cmp[base_name] = {"re_max_diff": re_diff, "im_max_diff": im_diff, "bit_exact": (re_diff == 0 and im_diff == 0)}
        print(f"  [PC vs RTL 512-pt bit-exact] {base_name}: re_max_diff={re_diff}, im_max_diff={im_diff}, bit_exact={pc_rtl_cmp[base_name]['bit_exact']}")

    (WORK / "logs" / "short_rtl_summary.json").write_text(
        json.dumps({"rtl_runs": results, "pc_vs_rtl_512pt": pc_rtl_cmp}, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
