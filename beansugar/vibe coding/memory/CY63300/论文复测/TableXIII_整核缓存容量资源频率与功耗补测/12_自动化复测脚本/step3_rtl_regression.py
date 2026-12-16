import csv
import json
import os
import pathlib
import re
import struct
import subprocess as sp
import time
from concurrent.futures import ThreadPoolExecutor

os.environ["PATH"] = (
    r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin;"
    r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin;"
    + os.environ.get("PATH", "")
)

ROOT = pathlib.Path(r"D:\project\RISCV-63300\_analysis\t13_fullcore_eval")
GCC  = r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-gcc.exe"
OBJC = r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-objcopy.exe"
OBJD = r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-objdump.exe"
IV   = r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin\iverilog.exe"
VVP  = r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin\vvp.exe"


def run_cmd(cmd, log_path: pathlib.Path, timeout=300):
    t0 = time.time()
    r = sp.run(cmd, stdout=sp.PIPE, stderr=sp.STDOUT, text=True, timeout=timeout)
    log_path.write_text(f"# CMD: {' '.join(cmd)}\n" + r.stdout, encoding="utf-8")
    return r.returncode, r.stdout, round(time.time() - t0, 2)


def compile_bench_fw():
    fw_dir = ROOT / "fw"
    out_dir = fw_dir / "build"
    out_dir.mkdir(parents=True, exist_ok=True)
    specs = [
        ("crc32",      ["-DWORKLOAD=0"]),
        ("aes128",     ["-DWORKLOAD=1"]),
        ("hat_base",   ["-DWORKLOAD=2", "-DFW_BASE=1"]),
        ("hat_sehtag", ["-DWORKLOAD=2"]),
        ("mc_base",    ["-DWORKLOAD=3", "-DFW_BASE=1"]),
        ("mc_sehtag",  ["-DWORKLOAD=3"]),
    ]
    for name, defs in specs:
        elf = out_dir / f"{name}.elf"
        b   = out_dir / f"{name}.bin"
        hx  = out_dir / f"{name}.hex"
        dis = out_dir / f"{name}.dis"
        rc, out, _ = run_cmd(
            [GCC, "-march=rv32im", "-mabi=ilp32", "-O2", "-nostdlib", "-ffreestanding",
             "-T", str(fw_dir / "link.lds"), *defs,
             str(fw_dir / "crt0.S"), str(fw_dir / "bench.c"), "-o", str(elf)],
            out_dir / f"{name}.gcc.log",
        )
        assert rc == 0, f"GCC failed for {name}: {out}"
        sp.run([OBJC, "-O", "binary", str(elf), str(b)], check=True)
        raw = b.read_bytes()
        if len(raw) % 4:
            raw += b"\x00" * (4 - len(raw) % 4)
        hx.write_text("".join(f"{w:08x}\n" for (w,) in struct.iter_unpack("<I", raw)), encoding="utf-8")
        r_d = sp.run([OBJD, "-d", str(elf)], stdout=sp.PIPE, stderr=sp.STDOUT, text=True)
        dis.write_text(r_d.stdout, encoding="utf-8")
    print("[FW] Compiled 6 bench firmwares cleanly.", flush=True)


def compile_sim_binaries():
    sim_dir = ROOT / "03_reg" / "vvp"
    sim_dir.mkdir(parents=True, exist_ok=True)
    configs = [
        ("base_clean", "base_clean", None, True),
        ("v3_mc4",     "v3",         4,    False),
        ("v3_mc8",     "v3",         8,    False),
        ("v3_mc16",    "v3",         16,   False),
        ("v7_mc4",     "v7",         4,    False),
        ("v7_mc8",     "v7",         8,    False),
        ("v7_mc16",    "v7",         16,   False),
    ]
    for cfg, rtl_sub, cap, is_base in configs:
        rtl_dir = ROOT / "02_rtl" / rtl_sub
        vfiles = [str(p) for p in sorted(rtl_dir.glob("*.v")) if p.name != "defines.v"]
        defs = ["-I", str(rtl_dir)]
        if is_base:
            defs.append("-DNO_FAULT_PORTS")
        else:
            defs.extend([
                f"-DCAP={cap}", "-DPOL=4", "-DPIPE=0", "-DFREE_PIPE=1",
                "-DHAT_ALLOC_MODE=3", "-DHAT_MATCH_MODE=2", "-DHAT_MATCH_WIDTH=16",
            ])
        # Bench TB
        rc, out, _ = run_cmd(
            [IV, "-g2012", *defs, "-s", "tb_reg_vcd", "-o", str(sim_dir / f"{cfg}_reg.vvp"),
             str(ROOT / "tb" / "tb_reg_vcd.v"), *vfiles],
            sim_dir / f"{cfg}_reg.compile.log",
        )
        assert rc == 0, f"iverilog reg failed for {cfg}: {out}"
        # Table XIV TB (for 6 SEHTAG configs)
        if not is_base:
            rc2, out2, _ = run_cmd(
                [IV, "-g2012", *defs, "-s", "tb_t14_cpu", "-o", str(sim_dir / f"{cfg}_t14.vvp"),
                 str(ROOT / "tb" / "tb_t14_cpu.v"), *vfiles],
                sim_dir / f"{cfg}_t14.compile.log",
            )
            assert rc2 == 0, f"iverilog t14 failed for {cfg}: {out2}"
    print("[SIM] Compiled all 13 iverilog full-CPU binaries cleanly.", flush=True)


def run_job(job):
    kind = job["kind"]
    cfg = job["cfg"]
    wl = job["wl"]
    vvp_bin = job["vvp"]
    rom = job["rom"]
    log_p = job["log"]
    vcd_p = job.get("vcd")
    cmd = [VVP, str(vvp_bin), f"+ROM={rom}", f"+VER={cfg}", "+HALF_NS=10"]
    if kind == "reg":
        cmd.append(f"+WL={wl}")
        cmd.append("+MAXCYC=300000")
        if vcd_p:
            cmd.append(f"+VCD={vcd_p}")
            cmd.append("+VCD_MAXCYC=20000")
    else:
        cmd.append(f"+ORDER={wl}")
        cmd.append("+MAXCYC=500000")
        if vcd_p:
            cmd.append(f"+VCD={vcd_p}")
            cmd.append("+VCD_MAXCYC=6000")
    rc, out, dt = run_cmd(cmd, log_p, timeout=300)
    summary_line = ""
    for line in out.splitlines():
        if line.startswith("REG_SUMMARY") or line.startswith("T14_SUMMARY") or "TIMEOUT" in line:
            summary_line = line.strip()
            break
    print(f"  [{kind:3s}] {cfg:10s} {wl:10s} ({dt:5.1f}s) -> {summary_line}", flush=True)
    return {"kind": kind, "cfg": cfg, "wl": wl, "rc": rc, "elapsed_s": dt, "summary": summary_line, "vcd": str(vcd_p) if vcd_p else None}


def parse_kv(line):
    d = {}
    for tok in line.split()[1:]:
        if "=" in tok:
            k, v = tok.split("=", 1)
            d[k] = v
    return d


def main():
    t0 = time.time()
    compile_bench_fw()
    compile_sim_binaries()

    sim_dir = ROOT / "03_reg" / "vvp"
    reg_log_dir = ROOT / "03_reg" / "bench_logs"
    t14_log_dir = ROOT / "03_reg" / "t14_logs"
    vcd_dir = ROOT / "08_vcd"
    for d in (reg_log_dir, t14_log_dir, vcd_dir):
        d.mkdir(parents=True, exist_ok=True)

    jobs = []
    # 1. Normal/Security regression across base_clean + 6 SEHTAG configs
    for cfg in ["base_clean", "v3_mc4", "v3_mc8", "v3_mc16", "v7_mc4", "v7_mc8", "v7_mc16"]:
        is_base = (cfg == "base_clean")
        wls = [
            ("crc32",  "crc32",  True),
            ("aes128", "aes128", True),
            ("hat",    "hat_base" if is_base else "hat_sehtag", False),
            ("mc",     "mc_base"  if is_base else "mc_sehtag",  False),
        ]
        for wl_lbl, fw_name, dump_vcd in wls:
            jobs.append({
                "kind": "reg",
                "cfg": cfg,
                "wl": wl_lbl,
                "vvp": sim_dir / f"{cfg}_reg.vvp",
                "rom": ROOT / "fw" / "build" / f"{fw_name}.hex",
                "log": reg_log_dir / f"{cfg}_{wl_lbl}.log",
                "vcd": (vcd_dir / f"{cfg}_{wl_lbl}.vcd") if dump_vcd else None,
            })

    # 2. Table XIV 24 full-CPU equal-frequency access-order runs (+ VCDs for round, pairs, shuffle)
    for cfg in ["v3_mc4", "v3_mc8", "v3_mc16", "v7_mc4", "v7_mc8", "v7_mc16"]:
        for order in ["round", "cluster", "pairs", "shuffle"]:
            dump_vcd = order in ("round", "pairs", "shuffle")
            jobs.append({
                "kind": "t14",
                "cfg": cfg,
                "wl": order,
                "vvp": sim_dir / f"{cfg}_t14.vvp",
                "rom": ROOT / "fw" / "t14_orders" / f"{order}.hex",
                "log": t14_log_dir / f"{cfg}_{order}.log",
                "vcd": (vcd_dir / f"{cfg}_{order}.vcd") if dump_vcd else None,
            })

    print(f"[RUN] Launching {len(jobs)} full-CPU simulations in parallel...", flush=True)
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(run_job, jobs))

    reg_rows = []
    t14_rows = []
    for r in results:
        kv = parse_kv(r["summary"])
        if r["kind"] == "reg":
            reg_rows.append({
                "cfg": r["cfg"], "wl": r["wl"], "pass": int(kv.get("pass", 0)),
                "res": kv.get("res", ""), "csr_cyc": int(kv.get("csr_cyc", 0)),
                "tb_cyc": int(kv.get("tb_cyc", 0)), "mc_hits": int(kv.get("mc_hits", 0)),
                "mc_miss": int(kv.get("mc_miss", 0)), "faults": int(kv.get("faults", 0)),
                "xz": int(kv.get("xz", 0)), "total_cyc": int(kv.get("total_cyc", 0)),
                "vcd": r["vcd"] or "",
            })
        else:
            arch, mc_s = r["cfg"].split("_mc")
            t14_rows.append({
                "cfg": r["cfg"], "arch": arch.upper(), "cap": int(mc_s), "order": r["wl"],
                "pass": int(kv.get("pass", 0)), "n_ops": int(kv.get("n_ops", 0)),
                "hits": int(kv.get("hits", 0)), "miss": int(kv.get("miss", 0)),
                "hit_pct": float(kv.get("hit_pct", 0.0)),
                "empty_cyc": int(kv.get("empty_cyc", 0)), "meas_cyc": int(kv.get("meas_cyc", 0)),
                "net_cyc": int(kv.get("net_cyc", 0)), "avg_net_cyc": float(kv.get("avg_net_cyc", 0.0)),
                "last_addr": kv.get("last_addr", ""), "faults": int(kv.get("faults", 0)),
                "xz": int(kv.get("xz", 0)), "total_cyc": int(kv.get("total_cyc", 0)),
                "vcd": r["vcd"] or "",
            })

    (ROOT / "03_reg" / "reg_bench_results.json").write_text(json.dumps(reg_rows, indent=2), encoding="utf-8")
    (ROOT / "03_reg" / "t14_cpu24_results.json").write_text(json.dumps(t14_rows, indent=2), encoding="utf-8")

    with (ROOT / "03_reg" / "reg_bench_results.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(reg_rows[0].keys()))
        w.writeheader(); w.writerows(reg_rows)
    with (ROOT / "03_reg" / "t14_cpu24_results.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(t14_rows[0].keys()))
        w.writeheader(); w.writerows(t14_rows)

    reg_pass = sum(r["pass"] for r in reg_rows)
    t14_pass = sum(r["pass"] for r in t14_rows)
    print(f"\n[DONE] Step 3 completed in {time.time()-t0:.1f}s: REG={reg_pass}/{len(reg_rows)} PASS, T14={t14_pass}/{len(t14_rows)} PASS", flush=True)


if __name__ == "__main__":
    main()
