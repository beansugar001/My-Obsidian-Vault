import concurrent.futures as cf
import csv
import json
import math
import os
import re
import struct
import subprocess
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True

WORK = Path(r"D:\project\RISCV-63300\_analysis\joint_t10_t12_t7_20261216")
T10 = WORK / "02_table_x"
RTL_DIR = WORK / "rtl" / "t10_t12_cpu"

IVERILOG_BIN = Path(r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin")
GCC_BIN = Path(r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin")
IVERILOG = str(IVERILOG_BIN / "iverilog.exe")
VVP = str(IVERILOG_BIN / "vvp.exe")
RV_GCC = str(GCC_BIN / "riscv-none-embed-gcc.exe")
RV_OBJCOPY = str(GCC_BIN / "riscv-none-embed-objcopy.exe")
RV_OBJDUMP = str(GCC_BIN / "riscv-none-embed-objdump.exe")

ENV = os.environ.copy()
ENV["PATH"] = f"{IVERILOG_BIN};{GCC_BIN};" + ENV.get("PATH", "")


def nearest_rank(sv, pct):
    n = len(sv)
    return sv[max(1, min(n, math.ceil((pct / 100.0) * n))) - 1] if n else None


def summarize_vals(vals):
    sv = sorted(vals)
    return {
        "n": len(sv),
        "mean": round(sum(sv) / len(sv), 4),
        "min": sv[0],
        "p50": nearest_rank(sv, 50),
        "p95": nearest_rank(sv, 95),
        "p99": nearest_rank(sv, 99),
        "max": sv[-1],
    } if sv else {}


def build_fw():
    bdir = T10 / "build"
    bdir.mkdir(parents=True, exist_ok=True)
    elf = bdir / "tx_fullcpu.elf"
    binp = bdir / "tx_fullcpu.bin"
    hexp = bdir / "tx_fullcpu.hex"
    disp = bdir / "tx_fullcpu.dis"
    subprocess.run([RV_GCC, "-nostdlib", "-march=rv32im", "-mabi=ilp32",
                    "-Wl,-Ttext=0,-e,_start", "-o", str(elf), str(T10 / "tx_fullcpu.S")], check=True, env=ENV)
    subprocess.run([RV_OBJCOPY, "-O", "binary", str(elf), str(binp)], check=True, env=ENV)
    dis = subprocess.run([RV_OBJDUMP, "-d", str(elf)], capture_output=True, text=True, check=True, env=ENV).stdout
    disp.write_text(dis, encoding="utf-8")
    data = binp.read_bytes()
    hexp.write_text("".join(f"{w[0]:08x}\n" for w in struct.iter_unpack("<I", data)), encoding="utf-8")
    return hexp


def compile_and_run(cfg: dict, hexp: Path, rounds: int, do_vcd: bool = False):
    bdir = T10 / "build"
    ldir = T10 / "logs"
    ddir = T10 / "data"
    vdir = T10 / "vcd"
    for d in (bdir, ldir, ddir, vdir):
        d.mkdir(parents=True, exist_ok=True)

    name = cfg["name"]
    vvp = bdir / f"sim_{name}.vvp"
    vfiles = [str(p) for p in sorted(RTL_DIR.glob("*.v")) if p.name != "defines.v"]
    icmd = [IVERILOG, "-g2012", "-I", str(RTL_DIR),
            "-DCAP=8", "-DPOL=4", "-DHAT_ENTRIES=256", "-DHAT_BLOCK_SIZE=16", "-DHAT_POOL_SHIFT=4"] + cfg["macros"] + [
            "-s", "tb_table_x_fullcpu", "-o", str(vvp), str(T10 / "tb_table_x_fullcpu.v")] + vfiles
    cr = subprocess.run(icmd, capture_output=True, text=True, env=ENV)
    (ldir / f"{name}_compile.log").write_text(f"$ {' '.join(icmd)}\nrc={cr.returncode}\n{cr.stdout}{cr.stderr}", encoding="utf-8")
    assert cr.returncode == 0, f"Compile failed {name}: {cr.stderr}"

    csvp = ddir / f"{name}_r{rounds}.csv"
    cmd = [VVP, str(vvp), f"+ROM={hexp}", f"+CSV={csvp}", f"+CFG={name}", f"+ROUNDS={rounds}"]
    if do_vcd:
        cmd += [f"+VCD={vdir / (name + '_r0.vcd')}", "+VCD_ROUND0_ONLY"]
    t0 = time.perf_counter()
    sr = subprocess.run(cmd, capture_output=True, text=True, env=ENV, timeout=600)
    dt = time.perf_counter() - t0
    (ldir / f"{name}_r{rounds}.log").write_text(f"$ {' '.join(cmd)}\nrc={sr.returncode} dt={dt:.3f}s\n{sr.stdout}{sr.stderr}", encoding="utf-8")
    assert sr.returncode == 0, f"Run failed {name}: {sr.stderr}"

    m = re.search(
        r"TX_SUMMARY cfg=(\S+) rounds=(\d+)/(\d+) total_sim_cyc=(\d+) alloc_err=(\d+) fifo_err=(\d+) uaf=(\d+)/(\d+) gen=(\d+)/(\d+) sram_corrupt=(\d+) new_rw_ok=(\d+)/(\d+) xz=(\d+)",
        sr.stdout
    )
    assert m, f"Missing TX_SUMMARY in {name}: {sr.stdout}"
    sim_cyc = int(m.group(4))
    cps = round(sim_cyc / max(dt, 1e-6), 1)

    # Compute exact per-operation statistics from CSV
    rows = list(csv.DictReader(csvp.open("r", encoding="utf-8")))
    stats = {}
    for st in ("A", "B", "C"):
        sr_rows = [r for r in rows if r["stage"] == st]
        stats[st] = {
            "n_ops": len(sr_rows),
            "ex_lat": summarize_vals([int(r["ex_lat"]) for r in sr_rows]),
            "commit_lat": summarize_vals([int(r["commit_lat"]) for r in sr_rows]),
            "t1_hat_lat": summarize_vals([int(r["t1_hat_lat"]) for r in sr_rows]),
            "full_vis_lat": summarize_vals([int(r["full_vis_lat"]) for r in sr_rows]),
        }
    pos_dist = {}
    for pos in range(8):
        pr = [r for r in rows if r["stage"] == "A" and int(r["obj_idx"]) == pos]
        pos_dist[f"A{pos}"] = {
            "ex_lat": summarize_vals([int(r["ex_lat"]) for r in pr]),
            "commit_lat": summarize_vals([int(r["commit_lat"]) for r in pr]),
            "t1_hat_lat": summarize_vals([int(r["t1_hat_lat"]) for r in pr]),
        }

    res = {
        "name": name, "desc": cfg["desc"], "rounds": rounds, "rounds_ok": int(m.group(2)),
        "total_sim_cyc": sim_cyc, "elapsed_s": round(dt, 3), "cycles_per_sec": cps,
        "alloc_err": int(m.group(5)), "fifo_err": int(m.group(6)),
        "uaf_det": int(m.group(7)), "uaf_att": int(m.group(8)),
        "gen_det": int(m.group(9)), "gen_att": int(m.group(10)),
        "sram_corrupt": int(m.group(11)), "new_rw_ok": int(m.group(12)), "xz": int(m.group(14)),
        "stats": stats, "stage_A_by_pos": pos_dist,
    }
    print(f"[T10 r={rounds:4d}] {name:18s} cps={cps:7.1f} dt={dt:5.1f}s "
          f"A_ex={stats['A']['ex_lat']['mean']:.3f}(p99={stats['A']['ex_lat']['p99']}) A_cm={stats['A']['commit_lat']['mean']:.3f} | "
          f"B_ex={stats['B']['ex_lat']['mean']:.3f} B_cm={stats['B']['commit_lat']['mean']:.3f} | "
          f"C_ex={stats['C']['ex_lat']['mean']:.3f} C_cm={stats['C']['commit_lat']['mean']:.3f} | "
          f"err(a={res['alloc_err']},f={res['fifo_err']},sram={res['sram_corrupt']},xz={res['xz']}) "
          f"uaf={res['uaf_det']}/{res['uaf_att']} gen={res['gen_det']}/{res['gen_att']}", flush=True)
    return res


def main():
    hexp = build_fw()
    configs = [
        {"name": "V1_serial_wrap", "desc": "Full-CPU V1 serial alloc/free + Rev4 wrapper (Rev5a-like)",
         "macros": ["-DHAT_ALLOC_MODE=0", "-DHAT_MATCH_MODE=0"]},
        {"name": "V8A_comb_wrap", "desc": "Full-CPU V8-A (V4 hier bitmap + V7 OID direct) + Rev4 wrapper",
         "macros": ["-DHAT_ALLOC_MODE=3", "-DHAT_GROUP_SIZE=16", "-DHAT_PIPE_STAGE=0", "-DHAT_MATCH_MODE=2"]},
        {"name": "V8A_comb_dir", "desc": "Full-CPU V8-A DIRECT (no 4-cycle Rev4 wrapper)",
         "macros": ["-DHAT_ALLOC_MODE=3", "-DHAT_GROUP_SIZE=16", "-DHAT_PIPE_STAGE=0", "-DHAT_MATCH_MODE=2", "-DDIRECT"]},
        {"name": "V2_W4_wrap", "desc": "Full-CPU V2_W4 (4-way alloc + 4-way match) + Rev4 wrapper",
         "macros": ["-DHAT_ALLOC_MODE=1", "-DHAT_PARALLEL_WIDTH=4", "-DHAT_MATCH_MODE=1", "-DHAT_MATCH_WIDTH=4"]},
    ]

    print("=== Table X Smoke Test (10 rounds) ===", flush=True)
    with cf.ThreadPoolExecutor(max_workers=4) as ex:
        smoke_res = list(ex.map(lambda c: compile_and_run(c, hexp, 10, do_vcd=True), configs))
    for r in smoke_res:
        assert r["alloc_err"] == 0 and r["fifo_err"] == 0 and r["sram_corrupt"] == 0 and r["xz"] == 0, f"Smoke failed: {r}"
        assert r["uaf_det"] == r["uaf_att"] and r["gen_det"] == r["gen_att"], f"UAF/GEN check failed: {r}"

    print("\n=== Table X Formal Full-CPU 1,000-Round Suite (4 x 10,000 = 40,000 ops) ===", flush=True)
    with cf.ThreadPoolExecutor(max_workers=4) as ex:
        formal_res = list(ex.map(lambda c: compile_and_run(c, hexp, 1000, do_vcd=False), configs))

    out = {"smoke_10r": smoke_res, "formal_1000r": formal_res}
    (T10 / "table_x_fullcpu_summary.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print("\n[DONE] Saved table_x_fullcpu_summary.json!", flush=True)


if __name__ == "__main__":
    main()
