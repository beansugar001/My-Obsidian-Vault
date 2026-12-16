import concurrent.futures as cf
import csv
import hashlib
import json
import math
import os
import random
import re
import struct
import subprocess
import time
from pathlib import Path

WORK = Path(r"D:\project\RISCV-63300\_analysis\joint_t10_t12_t7_20261216")
OUT = WORK / "03_table_xii" / "alloc"
OUT.mkdir(parents=True, exist_ok=True)
RTL_DIR = WORK / "rtl" / "t10_t12_cpu"
IVERILOG_BIN = r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin"
GCC_BIN = r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin"
GCC = rf"{GCC_BIN}\riscv-none-embed-gcc.exe"
OBJCOPY = rf"{GCC_BIN}\riscv-none-embed-objcopy.exe"
OBJDUMP = rf"{GCC_BIN}\riscv-none-embed-objdump.exe"
IVERILOG = rf"{IVERILOG_BIN}\iverilog.exe"
VVP = rf"{IVERILOG_BIN}\vvp.exe"
ENV = os.environ.copy()
ENV["PATH"] = f"{IVERILOG_BIN};{GCC_BIN};" + ENV.get("PATH", "")

PAPER_ALLOC = {
    (64, "50%"): 10.0, (64, "75%"): 10.8, (64, "90%"): 12.4, (64, "99%"): 15.6,
    (128, "50%"): 10.1, (128, "75%"): 11.0, (128, "90%"): 13.0, (128, "99%"): 17.8,
    (256, "50%"): 10.3, (256, "75%"): 11.4, (256, "90%"): 14.0, (256, "99%"): 20.6,
    (512, "50%"): 10.7, (512, "75%"): 12.2, (512, "90%"): 15.8, (512, "99%"): 24.9,
}

# Exact historical rounding from txii_16groups_parallel_all.csv
LIVE_MAP = {
    (64, "50%"): 32, (64, "75%"): 48, (64, "90%"): 58, (64, "99%"): 63,
    (128, "50%"): 64, (128, "75%"): 96, (128, "90%"): 115, (128, "99%"): 127,
    (256, "50%"): 128, (256, "75%"): 192, (256, "90%"): 230, (256, "99%"): 253,
    (512, "50%"): 256, (512, "75%"): 384, (512, "90%"): 461, (512, "99%"): 507,
}

ARCHS = [
    ("V2_W4_fullcpu",        "Full-CPU 4-way grouped parallel (ALLOC_MODE=1, W=4)",   ["-DHAT_ALLOC_MODE=1", "-DHAT_PARALLEL_WIDTH=4", "-DHAT_MATCH_MODE=2"]),
    ("V1_serial_fullcpu",    "Full-CPU serial baseline (ALLOC_MODE=0)",               ["-DHAT_ALLOC_MODE=0", "-DHAT_MATCH_MODE=0"]),
    ("V4_hier_g16_fullcpu",  "Full-CPU 2-level hier bitmap (ALLOC_MODE=3, G=16, P=0)",["-DHAT_ALLOC_MODE=3", "-DHAT_GROUP_SIZE=16", "-DHAT_PIPE_STAGE=0", "-DHAT_MATCH_MODE=2"]),
]


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(65536), b""):
            h.update(b)
    return h.hexdigest()


def nearest_rank(vals, q):
    s = sorted(vals)
    idx = max(0, min(len(s) - 1, math.ceil(q * len(s)) - 1))
    return s[idx]


def summarize(vals):
    s = sorted(vals)
    n = len(s)
    return {
        "n": n,
        "mean": round(sum(s) / n, 6),
        "min": s[0],
        "p50": nearest_rank(s, 0.50),
        "p95": nearest_rank(s, 0.95),
        "p99": nearest_rank(s, 0.99),
        "max": s[-1],
    }


def build_fw(src: Path, stem: str) -> Path:
    elf = OUT / f"{stem}.elf"
    binf = OUT / f"{stem}.bin"
    hexp = OUT / f"{stem}.hex"
    dis = OUT / f"{stem}.dis"
    subprocess.run([GCC, "-nostdlib", "-march=rv32im", "-mabi=ilp32", "-Wl,-Ttext=0,-e,_start", "-o", str(elf), str(src)], env=ENV, check=True)
    subprocess.run([OBJCOPY, "-O", "binary", str(elf), str(binf)], env=ENV, check=True)
    with dis.open("w", encoding="utf-8") as f:
        subprocess.run([OBJDUMP, "-d", str(elf)], stdout=f, env=ENV, check=True)
    raw = binf.read_bytes()
    hexp.write_text("".join(f"{w[0]:08x}\n" for w in struct.iter_unpack("<I", raw)), encoding="utf-8")
    return hexp


def compile_arch_cap(arch_name, defs, cap):
    vvp = OUT / f"{arch_name}_cap{cap}.vvp"
    rtl_files = sorted(str(p) for p in RTL_DIR.glob("*.v") if p.name != "defines.v")
    cmd = [
        IVERILOG, "-g2012", "-I", str(RTL_DIR),
        "-DCAP=8", "-DPOL=3",
        f"-DHAT_ENTRIES={cap}", "-DHAT_BLOCK_SIZE=64", "-DHAT_POOL_SHIFT=6",
        *defs,
        "-s", "tb_table_xii_alloc_fullcpu",
        "-o", str(vvp),
        str(WORK / "03_table_xii" / "tb_table_xii_alloc_fullcpu.v"),
        *rtl_files,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, env=ENV)
    (OUT / f"{arch_name}_cap{cap}_compile.log").write_text(res.stdout + res.stderr, encoding="utf-8")
    if res.returncode != 0:
        raise RuntimeError(f"Compile failed {arch_name} cap={cap}: {res.stderr}")
    return vvp


def write_layout_file(path: Path, masks):
    lines = [f"{m:0128x}\n" for m in masks]
    path.write_text("".join(lines), encoding="utf-8")
    return sha256_file(path)


def generate_all_layouts():
    ldir = OUT / "layouts"
    ldir.mkdir(exist_ok=True)
    meta = {}
    for cap in [64, 128, 256, 512]:
        for occ in ["50%", "75%", "90%", "99%"]:
            n_live = LIVE_MAP[(cap, occ)]
            n_free = cap - n_live
            # 1) 1,000 uniform random layouts (deterministic seed per cell)
            rng = random.Random(20261216 + cap * 100 + int(occ.rstrip("%")))
            u_masks = []
            for _ in range(1000):
                live_slots = rng.sample(range(cap), n_live)
                m = 0
                for s in live_slots:
                    m |= (1 << s)
                u_masks.append(m)
            up = ldir / f"uniform_cap{cap}_{occ.rstrip('%')}.hex"
            uh = write_layout_file(up, u_masks)

            # 2) Contiguous prefix (1 layout: slots 0..n_live-1 occupied, first_free = n_live)
            cm = (1 << n_live) - 1
            cp = ldir / f"contig_cap{cap}_{occ.rstrip('%')}.hex"
            ch = write_layout_file(cp, [cm])

            # 3) 100 clustered-hole layouts (all n_free holes contiguous at a random start position)
            rng_c = random.Random(20269900 + cap * 100 + int(occ.rstrip("%")))
            cl_masks = []
            full_mask = (1 << cap) - 1
            for _ in range(100):
                hstart = rng_c.randint(0, cap - n_free)
                hole_bits = ((1 << n_free) - 1) << hstart
                cl_masks.append(full_mask ^ hole_bits)
            clp = ldir / f"clustered_cap{cap}_{occ.rstrip('%')}.hex"
            clh = write_layout_file(clp, cl_masks)

            meta[f"{cap}_{occ}"] = {
                "cap": cap, "occ": occ, "n_live": n_live, "n_free": n_free,
                "actual_occ_pct": round(100.0 * n_live / cap, 4),
                "uniform_path": str(up), "uniform_sha256": uh,
                "contig_path": str(cp), "contig_sha256": ch,
                "clustered_path": str(clp), "clustered_sha256": clh,
            }
        # 4) Full exhaustion (100% full, 5 independent tests)
        fm = (1 << cap) - 1
        fp = ldir / f"full_cap{cap}.hex"
        fh = write_layout_file(fp, [fm] * 5)
        meta[f"{cap}_100%"] = {"cap": cap, "occ": "100%", "n_live": cap, "n_free": 0, "full_path": str(fp), "full_sha256": fh}
    return meta


def run_job(vvp: Path, rom_hex: Path, layout_hex: Path, n_layouts: int, cfg_label: str,
            full_expect: int = 0, real_init: int = 0, vcd_path: Path = None):
    csv_p = OUT / f"{cfg_label}.csv"
    log_p = OUT / f"{cfg_label}.log"
    cmd = [
        VVP, str(vvp),
        f"+ROM={rom_hex.as_posix()}",
        f"+CSV={csv_p.as_posix()}",
        f"+CFG={cfg_label}",
        f"+NLAYOUTS={n_layouts}",
        f"+FULL_EXPECT={full_expect}",
        f"+REAL_INIT={real_init}",
    ]
    if layout_hex is not None:
        cmd.append(f"+LAYOUTS={layout_hex.as_posix()}")
    if vcd_path is not None:
        cmd.append(f"+VCD={vcd_path.as_posix()}")
    t0 = time.perf_counter()
    res = subprocess.run(cmd, capture_output=True, text=True, env=ENV, check=True)
    dt = time.perf_counter() - t0
    log_p.write_text(res.stdout + res.stderr, encoding="utf-8")
    m = re.search(
        r"TXII_ALLOC_SUMMARY cfg=(\S+) cap=(\d+) total=(\d+) ok=(\d+) err=(\d+) meta_corrupt=(\d+) total_cyc=(\d+) xz=(\d+)",
        res.stdout
    )
    if not m:
        raise RuntimeError(f"Missing summary in {cfg_label}: {res.stdout}")
    total_cyc = int(m.group(7))
    rows = list(csv.DictReader(csv_p.open(encoding="utf-8")))
    ex_vals = [int(r["ex_lat"]) for r in rows]
    cm_vals = [int(r["commit_lat"]) for r in rows]
    t1_vals = [int(r["t1_hat_lat"]) for r in rows]
    grp_vals = [int(r["search_groups"]) for r in rows]
    return {
        "cfg": cfg_label,
        "cap": int(m.group(2)),
        "total": int(m.group(3)),
        "ok": int(m.group(4)),
        "err": int(m.group(5)),
        "meta_corrupt": int(m.group(6)),
        "total_cyc": total_cyc,
        "xz": int(m.group(8)),
        "elapsed_s": round(dt, 3),
        "cps": round(total_cyc / max(dt, 1e-6), 1),
        "ex_lat": summarize(ex_vals),
        "commit_lat": summarize(cm_vals),
        "t1_hat_lat": summarize(t1_vals),
        "search_groups": summarize(grp_vals),
        "csv": str(csv_p),
        "log": str(log_p),
    }


def main():
    rom_hex = build_fw(WORK / "03_table_xii" / "txii_alloc_fw.S", "txii_alloc_fw")
    real_hex = build_fw(WORK / "03_table_xii" / "txii_real_init_check.S", "txii_real_init_check")
    lmeta = generate_all_layouts()

    print("=== Compiling 3 Full-CPU Architectures x 4 Capacities (12 vvp binaries) ===", flush=True)
    vvps = {}
    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        futs = {}
        for aname, adesc, adefs in ARCHS:
            for cap in [64, 128, 256, 512]:
                futs[ex.submit(compile_arch_cap, aname, adefs, cap)] = (aname, cap)
        for fut in cf.as_completed(futs):
            aname, cap = futs[fut]
            vvps[(aname, cap)] = fut.result()

    # 1. Smoke test (10 layouts on V2_W4 cap=256 99%)
    print("=== Smoke Test (10 layouts V2_W4 cap=256 99%) ===", flush=True)
    sm = run_job(vvps[("V2_W4_fullcpu", 256)], rom_hex, Path(lmeta["256_99%"]["uniform_path"]), 10, "smoke_v2w4_256_99")
    print(f"[SMOKE] ok={sm['ok']}/{sm['total']} err={sm['err']} corrupt={sm['meta_corrupt']} xz={sm['xz']} cps={sm['cps']} ex={sm['ex_lat']['mean']:.3f} cm={sm['commit_lat']['mean']:.3f}", flush=True)
    assert sm["ok"] == 10 and sm["err"] == 0 and sm["meta_corrupt"] == 0 and sm["xz"] == 0

    # 2. Real-instruction-init cross-check (no TB preset) vs TB-preset contiguous prefix on cap=64 for all 3 archs
    print("=== Real-Instruction-Init Cross-Check (CAP=64, zero TB preset) ===", flush=True)
    real_checks = {}
    for aname, _, _ in ARCHS:
        rc = run_job(vvps[(aname, 64)], real_hex, None, 4, f"real_init_{aname}_cap64", full_expect=0, real_init=1)
        rows = list(csv.DictReader(Path(rc["csv"]).open(encoding="utf-8")))
        real_checks[aname] = {"summary": rc, "rows": rows}
        print(f"  [REAL_INIT] {aname}: ok={rc['ok']}/4 ex={[int(r['ex_lat']) for r in rows]} cm={[int(r['commit_lat']) for r in rows]}", flush=True)

    # 3. Formal 16-cell Uniform Random (1,000 layouts/cell = 16,000 ops/arch x 3 archs = 48,000 Full-CPU HALLOCs!)
    print("=== Formal 16-Cell Uniform Random (3 archs x 16,000 = 48,000 Full-CPU HALLOCs) ===", flush=True)
    uniform_results = {}
    jobs = []
    for aname, _, _ in ARCHS:
        for cap in [64, 128, 256, 512]:
            for occ in ["50%", "75%", "90%", "99%"]:
                vcd = (OUT / f"vcd_{aname}_cap{cap}_{occ.rstrip('%')}.vcd") if (aname == "V2_W4_fullcpu" and occ == "99%") else None
                jobs.append((aname, cap, occ, vcd))

    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        futs = {
            ex.submit(
                run_job,
                vvps[(aname, cap)], rom_hex,
                Path(lmeta[f"{cap}_{occ}"]["uniform_path"]), 1000,
                f"formal_u_{aname}_cap{cap}_{occ.rstrip('%')}", 0, 0, vcd
            ): (aname, cap, occ)
            for (aname, cap, occ, vcd) in jobs
        }
        for fut in cf.as_completed(futs):
            aname, cap, occ = futs[fut]
            r = fut.result()
            p = PAPER_ALLOC[(cap, occ)]
            r["paper"] = p
            r["n_live"] = LIVE_MAP[(cap, occ)]
            r["n_free"] = cap - LIVE_MAP[(cap, occ)]
            r["actual_occ_pct"] = round(100.0 * LIVE_MAP[(cap, occ)] / cap, 4)
            r["ex_rel_err_pct"] = round((r["ex_lat"]["mean"] - p) / p * 100.0, 2)
            r["cm_rel_err_pct"] = round((r["commit_lat"]["mean"] - p) / p * 100.0, 2)
            uniform_results[f"{aname}|{cap}|{occ}"] = r
            assert r["ok"] == 1000 and r["err"] == 0 and r["meta_corrupt"] == 0 and r["xz"] == 0 and r["cap"] == cap, f"Failed {aname} {cap} {occ}: {r}"
            print(f"  [{aname:20s} cap={cap:3d} {occ:3s}] ex={r['ex_lat']['mean']:7.3f}({r['ex_rel_err_pct']:+6.2f}%) cm={r['commit_lat']['mean']:7.3f}({r['cm_rel_err_pct']:+6.2f}%) p99_cm={r['commit_lat']['p99']:3d} grp={r['search_groups']['mean']:6.3f} ({r['elapsed_s']:.1f}s)", flush=True)

    # 4. Contiguous prefix (16 cells x 3 archs) + Clustered holes (100 layouts x 16 cells on V2_W4) + Full exhaustion (100% full x 4 caps x 3 archs)
    print("=== Contiguous Prefix, Clustered Holes, and 100% Full Exhaustion ===", flush=True)
    contig_results = {}
    clustered_results = {}
    full_results = {}
    with cf.ThreadPoolExecutor(max_workers=8) as ex:
        f_contig, f_clust, f_full = {}, {}, {}
        for aname, _, _ in ARCHS:
            for cap in [64, 128, 256, 512]:
                f_full[ex.submit(run_job, vvps[(aname, cap)], rom_hex, Path(lmeta[f"{cap}_100%"]["full_path"]), 5, f"full_{aname}_cap{cap}", 1, 0, None)] = (aname, cap)
                for occ in ["50%", "75%", "90%", "99%"]:
                    f_contig[ex.submit(run_job, vvps[(aname, cap)], rom_hex, Path(lmeta[f"{cap}_{occ}"]["contig_path"]), 1, f"contig_{aname}_cap{cap}_{occ.rstrip('%')}", 0, 0, None)] = (aname, cap, occ)
                    if aname == "V2_W4_fullcpu":
                        f_clust[ex.submit(run_job, vvps[(aname, cap)], rom_hex, Path(lmeta[f"{cap}_{occ}"]["clustered_path"]), 100, f"clust_{aname}_cap{cap}_{occ.rstrip('%')}", 0, 0, None)] = (aname, cap, occ)
        for fut, key in f_contig.items():
            r = fut.result()
            assert r["ok"] == 1 and r["err"] == 0 and r["meta_corrupt"] == 0 and r["xz"] == 0
            contig_results["|".join(map(str, key))] = r
        for fut, key in f_clust.items():
            r = fut.result()
            assert r["ok"] == 100 and r["err"] == 0 and r["meta_corrupt"] == 0 and r["xz"] == 0
            clustered_results["|".join(map(str, key))] = r
        for fut, key in f_full.items():
            r = fut.result()
            assert r["ok"] == 5 and r["err"] == 0 and r["meta_corrupt"] == 0 and r["xz"] == 0
            full_results["|".join(map(str, key))] = r

    # Verify 0-cycle discrepancy between real-instruction-init and TB-preset contiguous prefix on cap=64!
    cross_check_diffs = {}
    for aname, _, _ in ARCHS:
        real_rows = real_checks[aname]["rows"]
        diffs = []
        for i, occ in enumerate(["50%", "75%", "90%", "99%"]):
            cr = contig_results[f"{aname}|64|{occ}"]
            ex_d = int(real_rows[i]["ex_lat"]) - int(cr["ex_lat"]["mean"])
            cm_d = int(real_rows[i]["commit_lat"]) - int(cr["commit_lat"]["mean"])
            diffs.append({"occ": occ, "real_ex": int(real_rows[i]["ex_lat"]), "preset_ex": int(cr["ex_lat"]["mean"]), "ex_diff": ex_d, "real_cm": int(real_rows[i]["commit_lat"]), "preset_cm": int(cr["commit_lat"]["mean"]), "cm_diff": cm_d})
        cross_check_diffs[aname] = diffs
        print(f"  [REAL_VS_PRESET CAP=64] {aname}: ex_diffs={[d['ex_diff'] for d in diffs]} cm_diffs={[d['cm_diff'] for d in diffs]}", flush=True)

    summary = {
        "layout_meta": lmeta,
        "smoke": sm,
        "real_init_cross_check": cross_check_diffs,
        "uniform_1000": uniform_results,
        "contiguous_prefix": contig_results,
        "clustered_holes_100": clustered_results,
        "full_exhaustion_100pct": full_results,
    }
    (OUT / "table_xii_alloc_fullcpu_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print("[DONE] Saved table_xii_alloc_fullcpu_summary.json!", flush=True)


if __name__ == "__main__":
    main()
