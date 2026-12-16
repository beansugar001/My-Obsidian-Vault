import concurrent.futures as cf
import json
import math
import os
import re
import struct
import subprocess
import time
from pathlib import Path

WORK = Path(r"D:\project\RISCV-63300\_analysis\joint_t10_t12_t7_20261216")
T7 = WORK / "04_table_vii"
BUILD = T7 / "build"
FAULTS_OUT = T7 / "faults_3handlers"
BUILD.mkdir(parents=True, exist_ok=True)
FAULTS_OUT.mkdir(parents=True, exist_ok=True)

IVERILOG_BIN = r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin"
GCC_BIN = r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin"
GCC = rf"{GCC_BIN}\riscv-none-embed-gcc.exe"
OBJCOPY = rf"{GCC_BIN}\riscv-none-embed-objcopy.exe"
OBJDUMP = rf"{GCC_BIN}\riscv-none-embed-objdump.exe"
IVERILOG = rf"{IVERILOG_BIN}\iverilog.exe"
VVP = rf"{IVERILOG_BIN}\vvp.exe"
ENV = os.environ.copy()
ENV["PATH"] = f"{IVERILOG_BIN};{GCC_BIN};" + ENV.get("PATH", "")

SCENES = [
    ("normal_base", 0, True),
    ("normal_v7",   0, False),
    ("BND",         1, False),
    ("UAF",         2, False),
    ("DF",          3, False),
    ("PROV",        4, False),
    ("ILLOP",       5, False),
    ("FLOW",        6, False),
    ("GEN",         7, False),
    ("PROV_PID",    8, False),
]


def compile_sim(name: str, rtl_dir: Path, extra_defs):
    vvp = BUILD / f"{name}.vvp"
    rtl_files = sorted(str(p) for p in rtl_dir.glob("*.v") if p.name != "defines.v")
    cmd = [
        IVERILOG, "-g2012", "-I", str(rtl_dir),
        "-DCAP=8", "-DPOL=4", "-DHAT_ALLOC_MODE=3", "-DHAT_MATCH_MODE=2",
        "-DHAT_MATCH_WIDTH=16", "-DFREE_PIPE=1",
        *extra_defs,
        "-s", "tb_table7_joint",
        "-o", str(vvp),
        str(T7 / "tb_table7_joint.v"),
        *rtl_files,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, env=ENV)
    (BUILD / f"{name}_compile.log").write_text(res.stdout + res.stderr, encoding="utf-8")
    if res.returncode != 0:
        raise RuntimeError(f"Compile {name} failed:\n{res.stderr}\n{res.stdout}")
    return vvp


def build_fw(scene: str, fcase: int, is_base: bool, hmode: int):
    tag = f"fw_{scene}_h{hmode}"
    elf = BUILD / f"{tag}.elf"
    binf = BUILD / f"{tag}.bin"
    hexp = BUILD / f"{tag}.hex"
    dis = BUILD / f"{tag}.dis"
    defs = [f"-DFAULT_CASE={fcase}", f"-DHANDLER_MODE={hmode}"]
    if is_base:
        defs.append("-DBASE_MODE")
    cmd = [GCC, "-nostdlib", "-march=rv32im", "-mabi=ilp32", "-Wl,-Ttext=0,-e,_start,--no-relax", *defs, "-o", str(elf), str(T7 / "t7_joint_fw.S")]
    res = subprocess.run(cmd, capture_output=True, text=True, env=ENV)
    if res.returncode != 0:
        raise RuntimeError(f"GCC {tag} failed:\n{res.stderr}")
    subprocess.run([OBJCOPY, "-O", "binary", str(elf), str(binf)], env=ENV, check=True)
    dis_txt = subprocess.run([OBJDUMP, "-d", str(elf)], capture_output=True, text=True, env=ENV, check=True).stdout
    dis.write_text(dis_txt, encoding="utf-8")
    raw = binf.read_bytes()
    hexp.write_text("".join(f"{w[0]:08x}\n" for w in struct.iter_unpack("<I", raw)), encoding="utf-8")
    syms = {n: int(a, 16) for a, n in re.findall(r"^([0-9a-fA-F]+)\s+<(\w+)>:", dis_txt, re.M)}
    return {
        "tag": tag, "scene": scene, "fcase": fcase, "is_base": is_base, "hmode": hmode,
        "hex": str(hexp), "elf": str(elf), "dis": str(dis), "bytes": len(raw),
        "syms": {k: syms[k] for k in ["isr_entry", "isr_body", "isr_mret", "fault_hat_entry", "fault_tcu_entry", "fault_insn", "fault_recov"] if k in syms},
    }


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


def run_sim(vvp: Path, fw: dict, cfg: str, target_irqs: int, inject_at: int, period: int, jitter: int, seed: int,
            out_dir: Path, run_label: str, vcd_fault: bool = False, save_csv: bool = False, max_cyc: int = None):
    syms = fw["syms"]
    if max_cyc is None:
        max_cyc = max(200000, target_irqs * (period + jitter + 150) + 50000)
    cmd = [
        VVP, str(vvp),
        f"+ROM={Path(fw['hex']).as_posix()}",
        f"+CFG={cfg}",
        f"+SCENE={fw['scene']}",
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
    vcd_p = None
    if vcd_fault and fw["fcase"] != 0:
        vcd_p = out_dir / f"{run_label}.vcd"
        cmd.append(f"+VCD={vcd_p.as_posix()}")
        cmd.append("+VCD_FAULT=1")
    csv_p = None
    if save_csv:
        csv_p = out_dir / f"{run_label}.csv"
        cmd.append(f"+CSV={csv_p.as_posix()}")

    t0 = time.perf_counter()
    res = subprocess.run(cmd, capture_output=True, text=True, env=ENV, check=True)
    dt = time.perf_counter() - t0
    log_p = out_dir / f"{run_label}.log"
    log_p.write_text(res.stdout + res.stderr, encoding="utf-8")
    parsed = parse_t7_output(res.stdout)
    if "summary" not in parsed:
        raise RuntimeError(f"No summary in {run_label}:\n{res.stdout[-800:]}")
    s = parsed["summary"]
    parsed["elapsed_s"] = round(dt, 3)
    parsed["cps"] = round(s["total_cyc"] / max(dt, 1e-6), 1)
    parsed["t4_stats"] = hist_stats(parsed["hist_t4"])
    parsed["t5_stats"] = hist_stats(parsed["hist_t5"])
    parsed["log"] = str(log_p)
    if vcd_p:
        parsed["vcd"] = str(vcd_p)
    if csv_p:
        parsed["csv"] = str(csv_p)
    return parsed


def main():
    print("=== Compiling Table VII Simulators (BASE, SEHTAG V7, SEHTAG V3) ===", flush=True)
    v7_rtl = WORK / "rtl" / "t7_cpu_v7tag"
    v3_rtl = WORK / "rtl" / "t7_cpu_v3tag"
    vvp_base = compile_sim("sim_t7_base", v7_rtl, ["-DBASE_MODE"])
    vvp_v7   = compile_sim("sim_t7_v7",   v7_rtl, ["-DTRAP_HANDLER"])
    vvp_v3   = compile_sim("sim_t7_v3",   v3_rtl, ["-DTRAP_HANDLER"])

    print("=== Building Unified Firmware Matrix (10 scenes x 3 handler modes) ===", flush=True)
    fws = {}
    for scene, fcase, is_base in SCENES:
        modes = [2] if is_base else [0, 1, 2]
        for hm in modes:
            fws[(scene, hm)] = build_fw(scene, fcase, is_base, hm)
    (BUILD / "fw_manifest.json").write_text(json.dumps({f"{k[0]}_h{k[1]}": v for k, v in fws.items()}, indent=2), encoding="utf-8")

    # 1. Smoke + 7-class x 3-handler matrix (N=30 IRQs, inject at IRQ 5, targeted VCD on H_FULL & H_MIN)
    print("=== Running 7-Class x 3-Handler Fault Matrix + Normal BASE/V7/V3 Smoke ===", flush=True)
    jobs = []
    # Normal BASE, V7, V3
    jobs.append(("normal_base_h2", vvp_base, fws[("normal_base", 2)], "base", 30, 5, 200, 35, 10001, False))
    jobs.append(("normal_v7_h2",   vvp_v7,   fws[("normal_v7", 2)],   "sehtag_v7", 30, 5, 200, 35, 10002, False))
    jobs.append(("normal_v3_h2",   vvp_v3,   fws[("normal_v7", 2)],   "sehtag_v3", 30, 5, 200, 35, 10003, False))
    # All 8 fault cases (7 paper + PROV_PID) x 3 handlers (H_MIN=0, H_DIAG=1, H_FULL=2)
    for scene, fcase, is_base in SCENES:
        if fcase == 0:
            continue
        for hm in [0, 1, 2]:
            jobs.append((f"{scene}_h{hm}", vvp_v7, fws[(scene, hm)], "sehtag_v7", 30, 5, 200, 35, 20000 + fcase * 10 + hm, (hm in (0, 2))))

    results = {}
    with cf.ThreadPoolExecutor(max_workers=8) as ex:
        futs = {
            ex.submit(run_sim, vvp, fw, cfg, n_irq, inj, per, jit, seed, FAULTS_OUT, label, vcd, True): label
            for (label, vvp, fw, cfg, n_irq, inj, per, jit, seed, vcd) in jobs
        }
        for fut in cf.as_completed(futs):
            label = futs[fut]
            r = fut.result()
            results[label] = r
            s = r["summary"]
            f = r["fault"]
            print(f"  [{label:16s}] pass={s['fw_pass']} irq={s['complete']}/{s['target']} lost={s['lost']} xz={s['xz']} "
                  f"T4_max={s['max_t4']} T5_max={s['max_t5']} | F(ent={f['entered']},rec={f['recovered']},ent_c={f['entry_lat']},rec_c={f['recov_lat']},alm_e={f['alarm_to_entry']},code=0x{f['hw_code']:x},mc=0x{f['hw_mcause']:x},ovl={f['overlap']}) cps={r['cps']}", flush=True)

    # 2. Paper-exact PERIOD=100,000 throughput probe (N=5 IRQs = 500,000 cycles on BASE and V7)
    print("\n=== Paper-Exact PERIOD=100,000 Smoke & Throughput Benchmark (N=5 IRQs) ===", flush=True)
    p100k_smoke = {}
    for label, vvp, fw, cfg, seed in [
        ("p100k_smoke_base", vvp_base, fws[("normal_base", 2)], "base",      30001),
        ("p100k_smoke_v7",   vvp_v7,   fws[("normal_v7", 2)],   "sehtag_v7", 30002),
    ]:
        r = run_sim(vvp, fw, cfg, 5, 2, 100000, 0, seed, FAULTS_OUT, label, False, True, max_cyc=800000)
        p100k_smoke[label] = r
        eta_100k_hours = (100000 * 100000) / max(r["cps"], 1.0) / 3600.0
        print(f"  [{label}] cyc={r['summary']['total_cyc']} dt={r['elapsed_s']}s cps={r['cps']} | 10^10 cyc ETA = {eta_100k_hours:.1f} hours ({eta_100k_hours/24:.2f} days) per scene!", flush=True)

    (FAULTS_OUT / "faults_3handlers_summary.json").write_text(json.dumps({"matrix": results, "p100k_smoke": p100k_smoke}, indent=2), encoding="utf-8")
    print("[DONE] Saved faults_3handlers_summary.json!", flush=True)


if __name__ == "__main__":
    main()
