import argparse
import concurrent.futures as cf
import json
import math
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True

WORK = Path(r"D:\project\RISCV-63300\_analysis\joint_t10_t12_t7_20261216")
T7 = WORK / "04_table_vii"
BUILD = T7 / "build"

IVERILOG_BIN = r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin"
GCC_BIN = r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin"
VVP = rf"{IVERILOG_BIN}\vvp.exe"
ENV = os.environ.copy()
ENV["PATH"] = f"{IVERILOG_BIN};{GCC_BIN};" + ENV.get("PATH", "")

# 9 Paper Table VII rows + V3 normal regression (10 independent continuous runs, H_FULL handler)
ROW_SPECS = [
    ("normal_base", "sim_t7_base", "normal_base_h2", "base",      50001),
    ("normal_v7",   "sim_t7_v7",   "normal_v7_h2",   "sehtag_v7", 50002),
    ("BND",         "sim_t7_v7",   "BND_h2",         "sehtag_v7", 50003),
    ("UAF",         "sim_t7_v7",   "UAF_h2",         "sehtag_v7", 50004),
    ("DF",          "sim_t7_v7",   "DF_h2",          "sehtag_v7", 50005),
    ("PROV",        "sim_t7_v7",   "PROV_h2",        "sehtag_v7", 50006),
    ("ILLOP",       "sim_t7_v7",   "ILLOP_h2",       "sehtag_v7", 50007),
    ("FLOW",        "sim_t7_v7",   "FLOW_h2",        "sehtag_v7", 50008),
    ("GEN",         "sim_t7_v7",   "GEN_h2",         "sehtag_v7", 50009),
    ("normal_v3",   "sim_t7_v3",   "normal_v7_h2",   "sehtag_v3", 50010),
]


def parse_t7_output(txt: str):
    out = {"hist_t4": {}, "hist_t5": {}}
    for line in txt.splitlines():
        if line.startswith("T7_JOINT_SUMMARY"):
            kv = {}
            for tok in line.split()[1:]:
                k, v = tok.split("=", 1)
                kv[k] = int(v, 16) if v.startswith("0x") else (int(v) if re.fullmatch(r"-?\d+", v) else v)
            out["summary"] = kv
        elif line.startswith("T7_FAULT_EVENT"):
            kv = {}
            for tok in line.split()[1:]:
                k, v = tok.split("=", 1)
                kv[k] = int(v, 16) if v.startswith("0x") else (int(v) if re.fullmatch(r"-?\d+", v) else v)
            out["fault"] = kv
        elif line.startswith("HIST_T4 "):
            _, b, c = line.split()
            out["hist_t4"][int(b)] = int(c)
        elif line.startswith("HIST_T5 "):
            _, b, c = line.split()
            out["hist_t5"][int(b)] = int(c)
    return out


def hist_stats(h):
    if not h:
        return None
    total = sum(h.values())
    s_sum = sum(k * v for k, v in h.items())
    keys = sorted(h.keys())

    def nr(q):
        target = max(1, min(total, math.ceil(q * total)))
        acc = 0
        for k in keys:
            acc += h[k]
            if acc >= target:
                return k
        return keys[-1]

    return {
        "n": total, "mean": round(s_sum / total, 4),
        "min": keys[0], "p50": nr(0.50), "p95": nr(0.95), "p99": nr(0.99), "p999": nr(0.999), "max": keys[-1],
    }


def run_row(row_name, vvp_name, fw, cfg, seed, target_irqs, inject_at, period, jitter, out_dir: Path, save_csv: bool):
    syms = fw["syms"]
    max_cyc = max(500000, target_irqs * (period + jitter + 120) + 100000)
    cmd = [
        VVP, str(BUILD / f"{vvp_name}.vvp"),
        f"+ROM={Path(fw['hex']).as_posix()}",
        f"+CFG={cfg}",
        f"+SCENE={row_name}",
        f"+ISR_ENTRY={syms['isr_entry']:x}",
        f"+ISR_BODY={syms['isr_body']:x}",
        f"+ISR_MRET={syms['isr_mret']:x}",
        f"+FAULT_HAT_ENTRY={syms['fault_hat_entry']:x}",
        f"+FAULT_TCU_ENTRY={syms['fault_tcu_entry']:x}",
        f"+TARGET_IRQS={target_irqs}",
        f"+INJECT_AT_IRQ={inject_at}",
        f"+PERIOD={period}",
        f"+JITTER={jitter}",
        f"+SEED={seed}",
        f"+MAXCYC={max_cyc}",
        f"+DEADLINE_CYC={max(180, period - jitter)}",
    ]
    if fw["fcase"] != 0:
        cmd.append(f"+FAULT_PC={syms['fault_insn']:x}")
        cmd.append(f"+FAULT_RECOV={syms['fault_recov']:x}")
    csv_p = None
    if save_csv:
        csv_p = out_dir / f"{row_name}.csv"
        cmd.append(f"+CSV={csv_p.as_posix()}")

    t0 = time.perf_counter()
    res = subprocess.run(cmd, capture_output=True, text=True, env=ENV, check=True)
    dt = time.perf_counter() - t0
    log_p = out_dir / f"{row_name}.log"
    log_p.write_text(res.stdout + res.stderr, encoding="utf-8")
    parsed = parse_t7_output(res.stdout)
    if "summary" not in parsed:
        raise RuntimeError(f"No summary in {row_name}:\n{res.stdout[-800:]}")
    s = parsed["summary"]
    parsed["row"] = row_name
    parsed["cfg"] = cfg
    parsed["seed"] = seed
    parsed["period"] = period
    parsed["jitter"] = jitter
    parsed["target_irqs"] = target_irqs
    parsed["inject_at"] = inject_at
    parsed["elapsed_s"] = round(dt, 3)
    parsed["cps"] = round(s["total_cyc"] / max(dt, 1e-6), 1)
    parsed["t4_stats"] = hist_stats(parsed["hist_t4"])
    parsed["t5_stats"] = hist_stats(parsed["hist_t5"])
    parsed["log"] = str(log_p)
    if csv_p:
        parsed["csv"] = str(csv_p)
    return parsed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["accel", "formal", "both"], default="both")
    ap.add_argument("--accel-irqs", type=int, default=100000)
    ap.add_argument("--accel-period", type=int, default=200)
    ap.add_argument("--accel-jitter", type=int, default=35)
    ap.add_argument("--formal-irqs", type=int, default=50)
    ap.add_argument("--workers", type=int, default=9)
    args = ap.parse_args()

    manifest = json.loads((BUILD / "fw_manifest.json").read_text(encoding="utf-8"))

    if args.mode in ("formal", "both"):
        fdir = T7 / f"formal_p100k_n{args.formal_irqs}"
        fdir.mkdir(parents=True, exist_ok=True)
        print(f"=== Tier A: Paper-Exact PERIOD=100,000 Continuous Runs (N={args.formal_irqs} IRQs/row x 11 rows) ===", flush=True)
        f_res = {}
        with cf.ThreadPoolExecutor(max_workers=args.workers) as ex:
            futs = {}
            for rname, vvp_n, fw_k, cfg, seed in ROW_SPECS:
                futs[ex.submit(run_row, rname, vvp_n, manifest[fw_k], cfg, seed + 10000, args.formal_irqs, max(2, args.formal_irqs // 5), 100000, 0, fdir, True)] = rname
            for fut in cf.as_completed(futs):
                rname = futs[fut]
                r = fut.result()
                f_res[rname] = r
                s, f, t4, t5 = r["summary"], r["fault"], r["t4_stats"], r["t5_stats"]
                print(f"  [P100K {rname:12s}] n={t4['n']:4d} lost={s['lost']} xz={s['xz']} T4(mean={t4['mean']:.2f},p99={t4['p99']},max={t4['max']}) T5(mean={t5['mean']:.2f},p99={t5['p99']},max={t5['max']}) | F(ent={f['entered']},rec={f['recovered']},e={f['entry_lat']},r={f['recov_lat']}) ({r['elapsed_s']:.1f}s, {r['cps']:.0f}cps)", flush=True)
        (fdir / "formal_p100k_summary.json").write_text(json.dumps(f_res, indent=2), encoding="utf-8")

    if args.mode in ("accel", "both"):
        adir = T7 / f"accel_p{args.accel_period}_n{args.accel_irqs}"
        adir.mkdir(parents=True, exist_ok=True)
        print(f"\n=== Tier B: Accelerated Continuous Control (PERIOD={args.accel_period}+/-{args.accel_jitter}, N={args.accel_irqs} IRQs/row x 11 rows) ===", flush=True)
        a_res = {}
        with cf.ThreadPoolExecutor(max_workers=args.workers) as ex:
            futs = {}
            for rname, vvp_n, fw_k, cfg, seed in ROW_SPECS:
                futs[ex.submit(run_row, rname, vvp_n, manifest[fw_k], cfg, seed, args.accel_irqs, min(100, max(5, args.accel_irqs // 100)), args.accel_period, args.accel_jitter, adir, False)] = rname
            for fut in cf.as_completed(futs):
                rname = futs[fut]
                r = fut.result()
                a_res[rname] = r
                s, f, t4, t5 = r["summary"], r["fault"], r["t4_stats"], r["t5_stats"]
                print(f"  [ACCEL {rname:12s}] n={t4['n']:6d} lost={s['lost']} xz={s['xz']} T4(mean={t4['mean']:.3f},p99={t4['p99']},max={t4['max']}) T5(mean={t5['mean']:.3f},p99={t5['p99']},max={t5['max']}) | F(ent={f['entered']},rec={f['recovered']},e={f['entry_lat']},r={f['recov_lat']},ovl={f['overlap']}) ({r['elapsed_s']:.1f}s, {r['cps']:.0f}cps)", flush=True)
        (adir / "accel_summary.json").write_text(json.dumps(a_res, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
