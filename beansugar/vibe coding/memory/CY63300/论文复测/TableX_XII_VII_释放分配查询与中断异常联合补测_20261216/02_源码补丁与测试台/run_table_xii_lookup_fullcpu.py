import concurrent.futures as cf
import hashlib
import json
import os
import random
import re
import struct
import subprocess
import time
from pathlib import Path

WORK = Path(r"D:\project\RISCV-63300\_analysis\joint_t10_t12_t7_20261216")
OUT = WORK / "03_table_xii" / "lookup"
OUT.mkdir(parents=True, exist_ok=True)
TRACES_DIR = OUT / "traces"
TRACES_DIR.mkdir(exist_ok=True)
RTL_DIR = WORK / "rtl" / "t10_t12_cpu"
HIST_TRACE = Path(r"D:\project\RISCV-63300\_analysis\metacache_repro\run_20261213\traces\lookup256.txt")

IVERILOG_BIN = r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin"
GCC_BIN = r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin"
GCC = rf"{GCC_BIN}\riscv-none-embed-gcc.exe"
OBJCOPY = rf"{GCC_BIN}\riscv-none-embed-objcopy.exe"
IVERILOG = rf"{IVERILOG_BIN}\iverilog.exe"
VVP = rf"{IVERILOG_BIN}\vvp.exe"
ENV = os.environ.copy()
ENV["PATH"] = f"{IVERILOG_BIN};{GCC_BIN};" + ENV.get("PATH", "")

PAPER_LOOKUP = {64: 3.8, 128: 4.0, 256: 4.2, 512: 4.5}


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(65536), b""):
            h.update(b)
    return h.hexdigest()


def build_lookup_rom(name: str, seq, warmup_seq=None) -> Path:
    """Build Full-CPU lookup ROM allocating 64 x 256B objects (slots 0..63),
    running empty baseline loop (x31=1..2), optional warmup, then measured LDMETA loop (x31=3..4).
    """
    lines = [
        ".option norvc",
        ".section .text",
        ".globl _start",
        "_start:",
        "    li t0, 300",
        "1:  addi t0, t0, -1",
        "    bnez t0, 1b",
        "    li a0, 16",
        "    li a1, 8",
    ]
    # Allocate 64 objects (256B spacing in 0x20000000..0x20003FFF)
    for _ in range(64):
        lines.append("    .insn r 0x0b, 1, 0, x8, a0, a1")
    # 4 base registers covering 64 objects at 256B stride (signed 12-bit imm -2048..+1792)
    for i in range(4):
        lines.append(f"    li x{18+i}, {0x20000800 + i * 4096}")

    # Empty loop baseline (mode 0)
    lines.append("    li x31, 1")
    for v in seq:
        lines.append(f"    addi t1, x{18 + v // 16}, {(v % 16) * 256 - 2048}")
    lines.append("    li x31, 2")

    # Optional warm-up phase (outside x31=3..4 measurement window!)
    if warmup_seq:
        for v in warmup_seq:
            lines.append(f"    addi t1, x{18 + v // 16}, {(v % 16) * 256 - 2048}")
            lines.append("    .insn r 0x0b, 3, 0, t2, t1, x0")

    # Measured LDMETA sequence (mode 1)
    lines.append("    li x31, 3")
    for v in seq:
        lines.append(f"    addi t1, x{18 + v // 16}, {(v % 16) * 256 - 2048}")
        lines.append("    .insn r 0x0b, 3, 0, t2, t1, x0")
    lines.append("    li x31, 4")

    # Self-check: last returned base t2 must equal last target address t1
    lines.extend([
        "    li x29, 0",
        "    bne t1, t2, 28f",
        "    li x29, 1",
        f"28: li x28, {len(seq)}",
        "    li x31, 5",
        "99: j 99b",
    ])

    s_path = OUT / f"{name}.S"
    elf = OUT / f"{name}.elf"
    binf = OUT / f"{name}.bin"
    hexp = OUT / f"{name}.hex"
    s_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    subprocess.run([GCC, "-nostdlib", "-march=rv32im", "-mabi=ilp32", "-Wl,-Ttext=0,-e,_start", "-o", str(elf), str(s_path)], env=ENV, check=True)
    subprocess.run([OBJCOPY, "-O", "binary", str(elf), str(binf)], env=ENV, check=True)
    raw = binf.read_bytes()
    assert len(raw) <= 32768, f"ROM {name} exceeds 32KB: {len(raw)}"
    hexp.write_text("".join(f"{w[0]:08x}\n" for w in struct.iter_unpack("<I", raw)), encoding="utf-8")
    return hexp


def compile_cap(cap: int) -> Path:
    vvp = OUT / f"lookup_cap{cap}.vvp"
    rtl_files = sorted(str(p) for p in RTL_DIR.glob("*.v") if p.name != "defines.v")
    cmd = [
        IVERILOG, "-g2012", "-I", str(RTL_DIR),
        "-DCAP=8", "-DPOL=3",
        f"-DHAT_ENTRIES={cap}", "-DHAT_BLOCK_SIZE=256", "-DHAT_POOL_SHIFT=8",
        "-DHAT_ALLOC_MODE=3", "-DHAT_GROUP_SIZE=16", "-DHAT_PIPE_STAGE=0",
        "-DHAT_MATCH_MODE=2",
        "-s", "tb_table_xii_lookup_fullcpu",
        "-o", str(vvp),
        str(WORK / "03_table_xii" / "tb_table_xii_lookup_fullcpu.v"),
        *rtl_files,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, env=ENV)
    (OUT / f"lookup_cap{cap}_compile.log").write_text(res.stdout + res.stderr, encoding="utf-8")
    if res.returncode != 0:
        raise RuntimeError(f"Compile failed cap={cap}: {res.stderr}")
    return vvp


def run_one(vvp: Path, rom_hex: Path, cfg_label: str, cap: int, dump_csv: bool = False):
    log_p = OUT / f"{cfg_label}.log"
    cmd = [VVP, str(vvp), f"+ROM={rom_hex.as_posix()}", f"+CFG={cfg_label}", "+MAXCYC=120000"]
    csv_p = None
    if dump_csv:
        csv_p = OUT / f"{cfg_label}_ops.csv"
        cmd.append(f"+CSV={csv_p.as_posix()}")
    t0 = time.perf_counter()
    res = subprocess.run(cmd, capture_output=True, text=True, env=ENV, check=True)
    dt = time.perf_counter() - t0
    log_p.write_text(res.stdout + res.stderr, encoding="utf-8")
    m = re.search(r"TXII_LKP_SUMMARY\s+(.*)", res.stdout)
    if not m:
        raise RuntimeError(f"Missing summary for {cfg_label}: {res.stdout}")
    kv = {}
    for tok in m.group(1).split():
        k, v = tok.split("=", 1)
        if k in ("cfg",):
            kv[k] = v
        elif "." in v:
            kv[k] = float(v)
        else:
            kv[k] = int(v)
    assert kv["pass"] == 1 and kv["xz"] == 0 and kv["faults"] == 0 and kv["cap"] == cap, f"Failed {cfg_label}: {kv}"
    kv["elapsed_s"] = round(dt, 3)
    kv["paper"] = PAPER_LOOKUP[cap]
    kv["t5_rel_err_pct"] = round((kv["t5"] - PAPER_LOOKUP[cap]) / PAPER_LOOKUP[cap] * 100.0, 2)
    kv["hit_rate_pct"] = round(100.0 * kv["mc_hits"] / max(1, kv["mc_hits"] + kv["mc_misses"]), 4)
    kv["weighted_avg_check"] = round((kv["op_hits"] * kv["hit_lat_mean"] + kv["op_misses"] * kv["miss_lat_mean"]) / max(1, kv["op_hits"] + kv["op_misses"]), 10)
    kv["log"] = str(log_p)
    if csv_p:
        kv["ops_csv"] = str(csv_p)
    return kv


def gen_traces():
    traces = {}
    # 1. Historical 1,024-op trace
    hist_seq = [int(x) for x in HIST_TRACE.read_text(encoding="utf-8").split()[2:]]
    assert len(hist_seq) == 1024
    ht_copy = TRACES_DIR / "hist_lookup256_1024.txt"
    ht_copy.write_text(" ".join(map(str, hist_seq)) + "\n", encoding="utf-8")
    traces["hist_1024"] = {"seq": hist_seq, "warmup": None, "path": str(ht_copy), "sha256": sha256_file(ht_copy), "orig_sha256": sha256_file(HIST_TRACE)}

    # 2. 10 independent seeds x 1,024 ops (fixed 64-object working set, cold vs warmed-up 256)
    # Use a realistic Zipf/hot-working-set mixture (or uniform? Let's use uniform random for the 10 seeds to mirror hist_1024's ~14% hit rate!)
    for seed in range(10):
        rng = random.Random(20261216 + seed * 777)
        w_seq = [rng.randint(0, 63) for _ in range(256)]
        m_seq = [rng.randint(0, 63) for _ in range(1024)]
        tp = TRACES_DIR / f"seed{seed}_uniform64_1024.txt"
        tp.write_text(" ".join(map(str, m_seq)) + "\n", encoding="utf-8")
        wp = TRACES_DIR / f"seed{seed}_warmup256.txt"
        wp.write_text(" ".join(map(str, w_seq)) + "\n", encoding="utf-8")
        traces[f"seed{seed}_cold"] = {"seq": m_seq, "warmup": None, "path": str(tp), "sha256": sha256_file(tp)}
        traces[f"seed{seed}_warm"] = {"seq": m_seq, "warmup": w_seq, "path": str(tp), "sha256": sha256_file(tp), "warmup_sha256": sha256_file(wp)}

    # 3. 4 representative trajectories (1,024 ops each, fixed 64-object working set)
    # 3a) uniform_random
    rng_u = random.Random(20260001)
    seq_u = [rng_u.randint(0, 63) for _ in range(1024)]
    # 3b) sequential (0..63 repeating 16x)
    seq_s = [i % 64 for i in range(1024)]
    # 3c) hotspot_80_20 (80% in objects 0..7 [8 hot objects], 20% in 8..63)
    rng_h = random.Random(20260002)
    seq_h = [rng_h.randint(0, 7) if rng_h.random() < 0.80 else rng_h.randint(8, 63) for _ in range(1024)]
    # 3d) zipf_locality (s=1.0 over 0..63)
    rng_z = random.Random(20260003)
    weights = [1.0 / (k + 1) for k in range(64)]
    total_w = sum(weights)
    cdf = []
    acc = 0.0
    for w in weights:
        acc += w / total_w
        cdf.append(acc)
    seq_z = []
    for _ in range(1024):
        u = rng_z.random()
        lo, hi = 0, 63
        while lo < hi:
            mid = (lo + hi) // 2
            if cdf[mid] >= u:
                hi = mid
            else:
                lo = mid + 1
        seq_z.append(lo)

    for tname, tseq in [("traj_uniform_random", seq_u), ("traj_sequential", seq_s), ("traj_hotspot_80_20", seq_h), ("traj_zipf_locality", seq_z)]:
        tp = TRACES_DIR / f"{tname}_1024.txt"
        tp.write_text(" ".join(map(str, tseq)) + "\n", encoding="utf-8")
        traces[tname] = {"seq": tseq, "warmup": None, "path": str(tp), "sha256": sha256_file(tp)}

    return traces


def main():
    print("=== Compiling 4 Full-CPU Lookup Binaries (HAT 64/128/256/512) ===", flush=True)
    vvps = {}
    with cf.ThreadPoolExecutor(max_workers=4) as ex:
        futs = {ex.submit(compile_cap, cap): cap for cap in [64, 128, 256, 512]}
        for fut, cap in futs.items():
            vvps[cap] = fut.result()

    traces = gen_traces()
    print(f"=== Building {len(traces)} Lookup ROMs (GCC RV32IM) ===", flush=True)
    roms = {}
    with cf.ThreadPoolExecutor(max_workers=8) as ex:
        futs = {ex.submit(build_lookup_rom, tname, td["seq"], td["warmup"]): tname for tname, td in traces.items()}
        for fut, tname in futs.items():
            roms[tname] = fut.result()

    # Run all traces x 4 caps = 25 x 4 = 100 Full-CPU simulations!
    print(f"=== Running {len(traces) * 4} Full-CPU Lookup Simulations ===", flush=True)
    results = {}
    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        futs = {}
        for tname in traces:
            for cap in [64, 128, 256, 512]:
                dump = (tname in ("hist_1024", "traj_hotspot_80_20", "traj_zipf_locality") and cap == 256)
                futs[ex.submit(run_one, vvps[cap], roms[tname], f"{tname}_cap{cap}", cap, dump)] = (tname, cap)
        for fut in cf.as_completed(futs):
            tname, cap = futs[fut]
            results[f"{tname}|cap{cap}"] = fut.result()

    # Summarize Group 1 (Historical), Group 2 (10-seed cold vs warm), Group 3 (4 trajectories)
    print("\n--- Group 1: Historical 1,024-op Replay (traces/lookup256.txt) ---", flush=True)
    for cap in [64, 128, 256, 512]:
        r = results[f"hist_1024|cap{cap}"]
        print(f"  cap={cap:3d}: hits={r['mc_hits']} misses={r['mc_misses']} net={r['net_cyc']} t5={r['t5']:.10f} per_op={r['per_op_mean']:.6f} hit_lat={r['hit_lat_mean']:.2f} miss_lat={r['miss_lat_mean']:.2f} err={r['t5_rel_err_pct']:+.2f}%", flush=True)

    print("\n--- Group 2: 10 Independent Seeds x 1,024 ops (10,240 ops/cap) ---", flush=True)
    seed_summary = {}
    for mode in ["cold", "warm"]:
        seed_summary[mode] = {}
        for cap in [64, 128, 256, 512]:
            rows = [results[f"seed{s}_{mode}|cap{cap}"] for s in range(10)]
            tot_ops = sum(r["n_ops"] for r in rows)
            tot_net = sum(r["net_cyc"] for r in rows)
            tot_hits = sum(r["mc_hits"] for r in rows)
            tot_miss = sum(r["mc_misses"] for r in rows)
            t5_mean = tot_net / tot_ops
            t5_vals = [r["t5"] for r in rows]
            seed_summary[mode][str(cap)] = {
                "total_ops": tot_ops, "total_net_cyc": tot_net,
                "total_hits": tot_hits, "total_misses": tot_miss,
                "hit_rate_pct": round(100.0 * tot_hits / tot_ops, 4),
                "t5_mean": round(t5_mean, 6),
                "t5_min": round(min(t5_vals), 6), "t5_max": round(max(t5_vals), 6),
                "paper": PAPER_LOOKUP[cap],
                "rel_err_pct": round((t5_mean - PAPER_LOOKUP[cap]) / PAPER_LOOKUP[cap] * 100.0, 2),
            }
        s256 = seed_summary[mode]["256"]
        print(f"  mode={mode:4s}: 64={seed_summary[mode]['64']['t5_mean']:.4f}, 128={seed_summary[mode]['128']['t5_mean']:.4f}, 256={s256['t5_mean']:.4f}, 512={seed_summary[mode]['512']['t5_mean']:.4f} (hit_rate={s256['hit_rate_pct']:.2f}%)", flush=True)

    print("\n--- Group 3: 4 Representative Trajectories x 4 Capacities ---", flush=True)
    for tname in ["traj_uniform_random", "traj_sequential", "traj_hotspot_80_20", "traj_zipf_locality"]:
        r64 = results[f"{tname}|cap64"]
        r512 = results[f"{tname}|cap512"]
        print(f"  {tname:22s}: cap64={r64['t5']:.4f} cap512={r512['t5']:.4f} hits={r64['mc_hits']:4d}/1024 ({r64['hit_rate_pct']:6.2f}%) hit_lat={r64['hit_lat_mean']:.2f} miss_lat={r64['miss_lat_mean']:.2f}", flush=True)

    out_summary = {
        "traces_meta": {k: {mk: mv for mk, mv in v.items() if mk not in ("seq", "warmup")} for k, v in traces.items()},
        "seed_10x1024_summary": seed_summary,
        "all_runs": results,
    }
    (OUT / "table_xii_lookup_fullcpu_summary.json").write_text(json.dumps(out_summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print("[DONE] Saved table_xii_lookup_fullcpu_summary.json!", flush=True)


if __name__ == "__main__":
    main()
