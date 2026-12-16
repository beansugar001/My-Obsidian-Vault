import concurrent.futures
import json
import os
import re
import struct
import subprocess
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True

WORK = Path(r"D:\project\RISCV-63300\_analysis\table8_gsm_full")
PORT_INC = WORK / "src" / "libgsm_port" / "inc"
PORT_SRC = WORK / "src" / "libgsm_port" / "src"
VVP_PATH = WORK / "rtl" / "tb_soc_perf.vvp"

GCC_RV = r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-gcc.exe"
SIZE_RV = r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-size.exe"
OBJDUMP_RV = r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-objdump.exe"
OBJCOPY_RV = r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-objcopy.exe"
IVERILOG_BIN = r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin"
VVP = os.path.join(IVERILOG_BIN, "vvp.exe")
SIM_ENV = os.environ.copy()
SIM_ENV["PATH"] = IVERILOG_BIN + os.pathsep + SIM_ENV.get("PATH", "")

LIB_FILES = [
    "add.c", "code.c", "decode.c", "gsm_decode.c", "gsm_encode.c",
    "long_term.c", "lpc.c", "preprocess.c", "rpe.c", "short_term.c",
    "table.c", "gsm_bm_support.c",
]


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


def build_gsm_rv32(name: str, mode: int, frames: int, rounds: int, reset_per_round: int = 1, opt: str = "-O2", perf_win: bool = True):
    bdir = WORK / "build" / "short_rv32"
    ldir = WORK / "logs" / "short_rv32"
    bdir.mkdir(parents=True, exist_ok=True)
    ldir.mkdir(parents=True, exist_ok=True)

    # 1. Host PC verify first
    exe = bdir / f"{name}_host.exe"
    lib_paths = [str(PORT_SRC / f) for f in LIB_FILES]
    defs = [
        "-DSASR", "-DNeedFunctionPrototypes=1", "-DNDEBUG",
        f"-DGSM_MODE={mode}", f"-DGSM_FRAMES={frames}u",
        f"-DGSM_ROUNDS={rounds}u", f"-DGSM_RESET_PER_ROUND={reset_per_round}u",
    ]
    hcmd = ["gcc", opt, f"-I{WORK / 'common'}", f"-I{WORK / 'src'}", f"-I{PORT_INC}"] + defs + [
        str(WORK / "src" / "gsm_full_bench.c")] + lib_paths + ["-o", str(exe)]
    hc = subprocess.run(hcmd, capture_output=True, text=True)
    assert hc.returncode == 0, f"Host compile failed {name}: {hc.stderr}"
    hr = subprocess.run([str(exe)], capture_output=True, text=True, timeout=15)
    assert hr.returncode == 0 and "status=PASS" in hr.stdout, f"Host run failed {name}: {hr.stdout} {hr.stderr}"
    (ldir / f"{name}_host.log").write_text(f"$ {' '.join(hcmd)}\n{hr.stdout}{hr.stderr}", encoding="utf-8")
    m_h = re.search(r"checksum=(0x[0-9a-fA-F]+)", hr.stdout)
    host_chk = m_h.group(1) if m_h else ""

    # 2. RV32IM cross-compile lib objects (cached by opt)
    start_o = bdir / "start_clean.o"
    if not start_o.exists():
        subprocess.run([GCC_RV, "-march=rv32im", "-mabi=ilp32", "-c",
                        str(WORK / "common" / "start_clean.S"), "-o", str(start_o)], check=True)

    lib_objs = []
    for f in LIB_FILES:
        o = bdir / f"lib_{opt.strip('-')}_{f[:-2]}.o"
        if not o.exists():
            c = [GCC_RV, "-march=rv32im", "-mabi=ilp32", opt, "-ffunction-sections", "-fdata-sections",
                 "-DSASR", "-DNeedFunctionPrototypes=1", "-DNDEBUG",
                 f"-I{PORT_INC}", "-c", str(PORT_SRC / f), "-o", str(o)]
            r = subprocess.run(c, capture_output=True, text=True)
            assert r.returncode == 0, f"RV32 lib compile failed {f}: {r.stderr}"
        lib_objs.append(str(o))

    main_o = bdir / f"{name}.o"
    elf = bdir / f"{name}.elf"
    binp = bdir / f"{name}.bin"
    memp = bdir / f"{name}.mem"
    mapp = bdir / f"{name}.map"

    rv_defs = defs + (["-DENABLE_RTL_PERF_WIN"] if perf_win else [])
    c1 = [GCC_RV, "-march=rv32im", "-mabi=ilp32", opt, "-ffunction-sections", "-fdata-sections",
          f"-I{WORK / 'common'}", f"-I{WORK / 'src'}", f"-I{PORT_INC}"] + rv_defs + [
        "-c", str(WORK / "src" / "gsm_full_bench.c"), "-o", str(main_o)]
    r1 = subprocess.run(c1, capture_output=True, text=True)
    assert r1.returncode == 0, f"RV32 main compile failed {name}: {r1.stderr}"

    c2 = [GCC_RV, "-march=rv32im", "-mabi=ilp32", opt, "-nostdlib",
          "-T", str(WORK / "common" / "link_cy63300.lds"), "-Wl,--gc-sections",
          f"-Wl,-Map={mapp}", str(start_o), str(main_o)] + lib_objs + ["-lgcc", "-o", str(elf)]
    r2 = subprocess.run(c2, capture_output=True, text=True)
    if r2.returncode != 0:
        (ldir / f"{name}_build.log").write_text(f"$ {' '.join(c1)}\n$ {' '.join(c2)}\n{r2.stdout}{r2.stderr}", encoding="utf-8")
        return {"name": name, "build_ok": False, "error": r2.stderr}

    rsz = subprocess.run([SIZE_RV, str(elf)], capture_output=True, text=True)
    subprocess.run([OBJCOPY_RV, "-O", "binary", str(elf), str(binp)], check=True)
    nwords = bin_to_hex32(binp, memp)
    rdis = subprocess.run([OBJDUMP_RV, "-d", str(elf)], capture_output=True, text=True)
    (ldir / f"{name}_disasm.log").write_text(rdis.stdout, encoding="utf-8")
    sb_cnt = len(re.findall(r"\tsb\t", rdis.stdout))
    sh_cnt = len(re.findall(r"\tsh\t", rdis.stdout))
    parts = rsz.stdout.strip().splitlines()[-1].split()
    text_b, data_b, bss_b = int(parts[0]), int(parts[1]), int(parts[2])
    (ldir / f"{name}_build.log").write_text(
        f"$ {' '.join(c1)}\n$ {' '.join(c2)}\n{rsz.stdout}\nwords={nwords} sb={sb_cnt} sh={sh_cnt}\n", encoding="utf-8"
    )
    return {
        "name": name, "build_ok": True, "mode": mode, "frames": frames, "rounds": rounds,
        "host_chk": host_chk, "text": text_b, "data": data_b, "bss": bss_b, "mem_words": nwords,
        "flash_ok": (text_b + data_b) <= 65536, "sram_ok": (data_b + bss_b + 64) <= 65536,
        "sb": sb_cnt, "sh": sh_cnt,
        "elf": str(elf), "bin": str(binp), "mem": str(memp), "map": str(mapp),
    }


def run_rtl(job: dict):
    ldir = WORK / "logs" / "short_rv32"
    cmd = [VVP, str(VVP_PATH), f"+HEX={job['mem']}", f"+MAXCYC={job.get('maxcyc', 50000000)}"]
    t0 = time.perf_counter()
    sr = subprocess.run(cmd, capture_output=True, text=True, env=SIM_ENV, timeout=job.get("timeout", 1800))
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

    pw = {}
    if mp_w:
        cyc, ins = int(mp_w.group(1)), int(mp_w.group(2))
        pw = {
            "cycles": cyc, "instret": ins, "cpi": round(cyc / ins, 4) if ins else 0.0,
            "mul": int(mp_w.group(3)), "div": int(mp_w.group(4)), "div_stall": int(mp_w.group(5)),
            "load": int(mp_w.group(6)), "store": int(mp_w.group(7)),
            "rib_stall": int(mp_w.group(8)), "br_taken": int(mp_w.group(9)),
        }

    out = dict(job)
    out.update({
        "elapsed_s": round(dt, 3), "done": bool(m),
        "pass": int(m.group(3)) if m else 0,
        "checksum": m.group(4) if m else "",
        "chk_eq_pc": bool(m and m.group(4).lower() == job["host_chk"].lower()),
        "cycles_total": int(m.group(5)) if m else -1,
        "frames_done": int(m.group(6)) if m else -1,
        "cycles_per_frame": round(int(m.group(5)) / max(1, int(m.group(6))), 2) if m else -1,
        "first_frame_cyc": int(m.group(7), 16) if m else -1,
        "sim_total_cyc": int(m.group(8)) if m else -1,
        "oob": int(mh.group(1)) if mh else -1,
        "xz": int(mh.group(2)) if mh else -1,
        "traps": int(mh.group(3)) if mh else -1,
        "timer_ovh": int(mh.group(4), 16) if mh else -1,
        "prep_cyc": int(mh.group(5), 16) if mh else -1,
        "frame_cyc_addr": mh.group(6) if mh else "",
        "out_buf_addr": mh.group(7) if mh else "",
        "perf_win": pw,
    })
    return out


def main():
    specs = [
        ("gsm_enc_f1_r1",  0, 1,  1, 5000000),
        ("gsm_dec_f1_r1",  1, 1,  1, 5000000),
        ("gsm_enc_f5_r1",  0, 5,  1, 10000000),
        ("gsm_dec_f5_r1",  1, 5,  1, 10000000),
    ]
    jobs = []
    for name, mode, f, r, mc in specs:
        b = build_gsm_rv32(name, mode, f, r, reset_per_round=1, opt="-O2", perf_win=True)
        assert b["build_ok"], f"Build failed {name}: {b.get('error')}"
        b["maxcyc"] = mc
        jobs.append(b)
        print(f"[BUILD] {name:16s} text={b['text']:5d} data={b['data']:4d} bss={b['bss']:5d} "
              f"flash_ok={b['flash_ok']} sram_ok={b['sram_ok']} sb={b['sb']} sh={b['sh']} host_chk={b['host_chk']}")

    print(f"\nRunning {len(jobs)} short GSM RTL simulations in parallel...")
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        results = list(ex.map(run_rtl, jobs))

    print("\n=== SHORT-RUN FULL GSM 06.10 RTL RESULTS ===")
    for r in results:
        pw = r["perf_win"]
        print(f"{r['name']:16s} done={r['done']} pass={r['pass']} chk_eq_pc={r['chk_eq_pc']} "
              f"cyc/fr={r['cycles_per_frame']:10.1f} first={r['first_frame_cyc']:8d} "
              f"win_cyc={pw.get('cycles',0):8d} ins={pw.get('instret',0):8d} cpi={pw.get('cpi',0):.3f} "
              f"mul={pw.get('mul',0):5d} div={pw.get('div',0):3d} rib={pw.get('rib_stall',0):6d} "
              f"oob={r['oob']} xz={r['xz']} traps={r['traps']} dt={r['elapsed_s']:.1f}s")

    (WORK / "logs" / "short_rtl_summary.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
