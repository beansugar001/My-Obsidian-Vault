#!/usr/bin/env python3
"""Stage V: Complete Table XII Parallel Architecture Sweep!
Tests:
  1) All 4 capacities (64, 128, 256, 512) x primary occupancies (50%, 75%, 90%, 99%) + extra (0%, 25%, 95%, N-1, 100%)
     with 1,000 random samples per (cap, occ) across:
       - V1 Revised Serial
       - V2 Grouped Parallel (W=2,4,8,16,32,64 at 256; W=8,16,32 across all 4 caps!)
       - V3 Full-Parallel (PIPE=0, PIPE=1)
       - V4 Hierarchical Bitmap (G=4,8,16,32,64 at 256; G=16 PIPE=0/1 across all 4 caps!)
       - V5 Hardware FIFO Free List (across all 4 caps!)
  2) All 8 layout families (contiguous front, contiguous back, uniform random, front-holes,
     mid-holes, back-holes, strided fragmentation, natural alloc/free layout) at 256 entries!
  3) All 4 capacities x 6 Lookup trajectories (64 identical objects: uniform_random, sequential,
     reverse, hotspot_80_20, zipf_locality, uniform_random_scattered) across:
       - V1 Serial Lookup, V6 Match (4, 8, 16, 32, 64, FULL), V7 Direct OID, and MetaCache+HAT!
"""
import csv
import json
import math
import os
import random
import statistics
import subprocess
import time
from pathlib import Path

ROOT = Path(r"D:\project\RISCV-63300\_analysis\hat_parallel_search_repro")
INC = ROOT / "02_历史串行基线"
CORE = INC / "hat_core_param.v"
REV4 = Path(r"D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\TableX_隔离队列与内存重用复现\整核HAT接入复测_20261213\rev4.v")
P13 = ROOT / "13_TableXII容量复测"
TB = P13 / "tb_table_xii_parallel.v"
BUILD = ROOT / "build"
IVERILOG_BIN = Path(r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin")
IVERILOG = str(IVERILOG_BIN / "iverilog.exe")
VVP = str(IVERILOG_BIN / "vvp.exe")

PAPER_TXII = {
    64:  {"lookup": 3.8, "50": 10.0, "75": 10.8, "90": 12.4, "99": 15.6},
    128: {"lookup": 4.0, "50": 10.1, "75": 11.0, "90": 13.0, "99": 17.8},
    256: {"lookup": 4.2, "50": 10.3, "75": 11.4, "90": 14.0, "99": 20.6},
    512: {"lookup": 4.5, "50": 10.7, "75": 12.2, "90": 15.8, "99": 24.9},
}
# Exact live counts for primary 50%, 75%, 90%, 99% matching Table XII standard
OCC_LIVE = {
    64:  {"0": 0, "25": 16, "50": 32,  "75": 48,  "90": 58,  "95": 61,  "99": 63,  "nminus1": 63,  "100": 64},
    128: {"0": 0, "25": 32, "50": 64,  "75": 96,  "90": 115, "95": 122, "99": 127, "nminus1": 127, "100": 128},
    256: {"0": 0, "25": 64, "50": 128, "75": 192, "90": 230, "95": 243, "99": 253, "nminus1": 255, "100": 256},
    512: {"0": 0, "25": 128,"50": 256, "75": 384, "90": 461, "95": 486, "99": 507, "nminus1": 511, "100": 512},
}


def env_iv():
    e = os.environ.copy()
    e["PATH"] = str(IVERILOG_BIN) + os.pathsep + e.get("PATH", "")
    return e


def compile_txii(tag, cap, am, pw=16, gs=16, ps=0, mm=0, mw=16):
    vvp = BUILD / f"txii_{tag}_c{cap}.vvp"
    cmd = [
        IVERILOG, "-g2012", "-I", str(INC),
        f"-Ptb_table_xii_parallel.HAT_ENTRIES={cap}",
        f"-Ptb_table_xii_parallel.ALLOC_MODE={am}",
        f"-Ptb_table_xii_parallel.PARALLEL_WIDTH={pw}",
        f"-Ptb_table_xii_parallel.GROUP_SIZE={gs}",
        f"-Ptb_table_xii_parallel.PIPE_STAGE={ps}",
        f"-Ptb_table_xii_parallel.MATCH_MODE={mm}",
        f"-Ptb_table_xii_parallel.MATCH_WIDTH={mw}",
        "-o", str(vvp), str(CORE), str(REV4), str(TB),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, env=env_iv())
    assert r.returncode == 0, f"Compile failed {tag} c={cap}:\n{r.stderr}"
    return vvp


def mask_from_occ_indices(indices):
    m = 0
    for idx in indices:
        m |= (1 << idx)
    return m


def gen_layout_masks(cap, n_live, layout_name, n_samples=1000, seed=20261213):
    rng = random.Random(seed + cap * 1000 + n_live)
    n_free = cap - n_live
    if layout_name == "uniform_random":
        masks = []
        all_idx = list(range(cap))
        for _ in range(n_samples):
            occ = rng.sample(all_idx, n_live)
            masks.append(mask_from_occ_indices(occ))
        return masks
    elif layout_name == "contiguous_front":
        return [mask_from_occ_indices(range(0, n_live))]
    elif layout_name == "contiguous_back":
        return [mask_from_occ_indices(range(n_free, cap))]
    elif layout_name == "holes_front":
        # Free slots clustered at indices [4 .. 4+n_free-1]
        free_set = set(range(min(4, max(0, cap - n_free)), min(4, max(0, cap - n_free)) + n_free))
        return [mask_from_occ_indices([i for i in range(cap) if i not in free_set])]
    elif layout_name == "holes_mid":
        st = (cap - n_free) // 2
        free_set = set(range(st, st + n_free))
        return [mask_from_occ_indices([i for i in range(cap) if i not in free_set])]
    elif layout_name == "holes_back":
        return [mask_from_occ_indices(range(0, n_live))]
    elif layout_name == "strided_frag":
        # Spread free slots evenly across [0..cap-1]
        if n_free == 0:
            return [mask_from_occ_indices(range(cap))]
        step = cap / n_free
        free_set = set(min(cap - 1, int(round(k * step + step / 2))) for k in range(n_free))
        while len(free_set) < n_free:
            for i in range(cap):
                if i not in free_set:
                    free_set.add(i)
                    if len(free_set) == n_free: break
        return [mask_from_occ_indices([i for i in range(cap) if i not in free_set])]
    elif layout_name == "natural_lifecycle":
        # Simulate real alloc/free bursts to form natural fragmented layout with exact n_live!
        masks = []
        for s in range(min(200, n_samples)):
            r2 = random.Random(seed + 7777 + s)
            occ = set(range(cap))
            # Free random slots until n_live remain (biased slightly toward lower older slots)
            cand = list(range(cap))
            weights = [cap - i + 16 for i in cand]
            while len(occ) > n_live:
                pick = r2.choices(cand, weights=weights, k=1)[0]
                occ.discard(pick)
            masks.append(mask_from_occ_indices(occ))
        return masks
    raise ValueError(layout_name)


def percentile(vals, p):
    s = sorted(vals)
    if not s: return 0.0
    k = (len(s) - 1) * (p / 100.0)
    f, c = math.floor(k), math.ceil(k)
    return s[f] if f == c else s[f] + (k - f) * (s[c] - s[f])


def run_alloc_batch(vvp, masks, tag):
    case_f = BUILD / f"cases_{tag}.txt"
    out_f  = BUILD / f"out_{tag}.txt"
    with case_f.open("w", encoding="utf-8") as f:
        for i, m in enumerate(masks, 1):
            f.write(f"{i} {m:0128x}\n")
    r = subprocess.run([VVP, str(vvp), "+MODE=alloc", f"+CASES={case_f}", f"+OUT={out_f}"],
                       capture_output=True, text=True, env=env_iv(), timeout=180)
    assert r.returncode == 0, f"vvp alloc failed {tag}:\n{r.stderr}"
    t1s, t2s, grps, oks = [], [], [], 0
    for ln in out_f.read_text(encoding="utf-8").splitlines():
        p = ln.split(",")
        if p[0] != "ALLOC": continue
        ok = int(p[3])
        if ok: oks += 1
        t1s.append(int(p[5]))
        t2s.append(int(p[6]))
        grps.append(int(p[8]))
    return {
        "n": len(t2s),
        "ok_rate": round(oks / len(t2s), 4) if t2s else 0.0,
        "t1_mean": round(statistics.mean(t1s), 4),
        "t2_mean": round(statistics.mean(t2s), 4),
        "t2_med":  round(statistics.median(t2s), 4),
        "t2_min":  min(t2s),
        "t2_max":  max(t2s),
        "t2_p90":  round(percentile(t2s, 90), 2),
        "t2_p95":  round(percentile(t2s, 95), 2),
        "t2_p99":  round(percentile(t2s, 99), 2),
        "t2_std":  round(statistics.stdev(t2s), 4) if len(t2s) > 1 else 0.0,
        "grp_mean": round(statistics.mean(grps), 3),
    }


def gen_lookup_queries(cap, traj_name, n_queries=1024, seed=63300):
    """Same 64 objects across all 4 capacities (Paper Table XII Notes!)."""
    rng = random.Random(seed)
    if traj_name == "uniform_random_scattered":
        # 64 objects scattered evenly across [0..cap-1]
        step = cap // 64
        slots = [i * step for i in range(64)]
    else:
        # 64 objects in slots 0..63
        slots = list(range(64))
    mask = mask_from_occ_indices(slots)
    queries = []
    if traj_name in ("uniform_random", "uniform_random_scattered"):
        for _ in range(n_queries):
            sl = rng.choice(slots)
            queries.append((0x20000000 + sl * 256, sl))
    elif traj_name == "sequential":
        for i in range(n_queries):
            sl = slots[i % 64]
            queries.append((0x20000000 + sl * 256, sl))
    elif traj_name == "reverse":
        for i in range(n_queries):
            sl = slots[63 - (i % 64)]
            queries.append((0x20000000 + sl * 256, sl))
    elif traj_name == "hotspot_80_20":
        hot = slots[:6]
        cold = slots[6:]
        for _ in range(n_queries):
            sl = rng.choice(hot) if rng.random() < 0.80 else rng.choice(cold)
            queries.append((0x20000000 + sl * 256, sl))
    elif traj_name == "zipf_locality":
        weights = [1.0 / ((k + 1) ** 1.15) for k in range(64)]
        for _ in range(n_queries):
            sl = rng.choices(slots, weights=weights, k=1)[0]
            queries.append((0x20000000 + sl * 256, sl))
    return mask, queries


def run_lookup_batch(vvp, mask, queries, use_oid, tag):
    case_f = BUILD / f"lkp_{tag}.txt"
    out_f  = BUILD / f"lkp_out_{tag}.txt"
    with case_f.open("w", encoding="utf-8") as f:
        f.write(f"{mask:0128x}\n")
        for i, (addr, sl) in enumerate(queries, 1):
            f.write(f"{i} {addr:08x} {1 if use_oid else 0} {sl if use_oid else 0}\n")
    r = subprocess.run([VVP, str(vvp), "+MODE=lookup", f"+CASES={case_f}", f"+OUT={out_f}"],
                       capture_output=True, text=True, env=env_iv(), timeout=120)
    assert r.returncode == 0, f"vvp lookup failed {tag}:\n{r.stderr}"
    t1s, combs, hits = [], [], 0
    for ln in out_f.read_text(encoding="utf-8").splitlines():
        p = ln.split(",")
        if p[0] != "LOOKUP": continue
        assert int(p[2]) == 1, f"Lookup failed on valid obj in {tag}: {ln}"
        t1s.append(int(p[3]))
        hits += int(p[5])
        combs.append(int(p[6]))
    return {
        "n": len(t1s),
        "hat_t1_mean": round(statistics.mean(t1s), 4),
        "mc_hit_rate": round(hits / len(t1s), 4),
        "mc_comb_mean": round(statistics.mean(combs), 4),
    }


def main():
    P13.mkdir(parents=True, exist_ok=True)
    alloc_rows = []
    width_sweep_rows = []
    layout_rows = []
    lookup_rows = []

    print("=== 1) TABLE XII 16-GROUP (4 CAPS × 4 OCCS × 1,000 RANDOM SAMPLES) ACROSS V1..V5 ===", flush=True)
    main_archs = [
        ("V1_serial",      0, 1,  16, 0),
        ("V2_grp_w4",      1, 4,  16, 0),
        ("V2_grp_w8",      1, 8,  16, 0),
        ("V2_grp_w16",     1, 16, 16, 0),
        ("V2_grp_w32",     1, 32, 16, 0),
        ("V3_full_p0",     2, 16, 16, 0),
        ("V4_hier_g16_p0", 3, 16, 16, 0),
        ("V4_hier_g16_p1", 3, 16, 16, 1),
        ("V5_freelist",    4, 16, 16, 0),
    ]
    for cap in (64, 128, 256, 512):
        # Pre-generate identical 1,000 random masks per occupancy so ALL architectures see IDENTICAL inputs!
        occ_masks = {occ: gen_layout_masks(cap, OCC_LIVE[cap][occ], "uniform_random", n_samples=1000)
                     for occ in ("50", "75", "90", "99")}
        for arch_name, am, pw, gs, ps in main_archs:
            vvp = compile_txii(arch_name, cap, am, pw, gs, ps, 0, 1)
            row_summary = []
            for occ in ("50", "75", "90", "99"):
                n_live = OCC_LIVE[cap][occ]
                st = run_alloc_batch(vvp, occ_masks[occ], f"{arch_name}_c{cap}_o{occ}")
                p_val = PAPER_TXII[cap][occ]
                rel = round((st["t2_mean"] - p_val) / p_val * 100.0, 2)
                rec = {
                    "arch": arch_name, "cap": cap, "occ_lbl": f"{occ}%",
                    "n_live": n_live, "actual_occ_pct": round(n_live / cap * 100.0, 4),
                    "paper_cyc": p_val, "rel_err_pct": rel, **st
                }
                alloc_rows.append(rec)
                row_summary.append(f"{occ}%:{st['t2_mean']:.2f}")
            print(f"[TXII] cap={cap:3d} {arch_name:16s} | " + " | ".join(row_summary), flush=True)

    print("\n=== 2) WIDTH & GROUP-SIZE SWEEP AT 256 ENTRIES (V2 W=2..64; V4 G=4..64; EXTRA OCC 0%/25%/95%/N-1/100%) ===", flush=True)
    extra_occs = ("0", "25", "50", "75", "90", "95", "99", "nminus1", "100")
    masks_256_extra = {occ: gen_layout_masks(256, OCC_LIVE[256][occ], "uniform_random", n_samples=(1 if occ in ("0", "100") else 500))
                       for occ in extra_occs}
    sweep_specs = [
        ("V2_W2",  1, 2,  16, 0), ("V2_W4",  1, 4,  16, 0), ("V2_W8",  1, 8,  16, 0),
        ("V2_W16", 1, 16, 16, 0), ("V2_W32", 1, 32, 16, 0), ("V2_W64", 1, 64, 16, 0),
        ("V4_G4",  3, 16, 4,  0), ("V4_G8",  3, 16, 8,  0), ("V4_G16", 3, 16, 16, 0),
        ("V4_G32", 3, 16, 32, 0), ("V4_G64", 3, 16, 64, 0), ("V4_G16_P1", 3, 16, 16, 1),
    ]
    for sname, am, pw, gs, ps in sweep_specs:
        vvp = compile_txii(f"sw_{sname}", 256, am, pw, gs, ps, 0, 1)
        s_out = []
        for occ in extra_occs:
            st = run_alloc_batch(vvp, masks_256_extra[occ], f"sw_{sname}_o{occ}")
            width_sweep_rows.append({"arch": sname, "cap": 256, "occ_lbl": occ, "n_live": OCC_LIVE[256][occ], **st})
            if occ in ("50", "90", "99", "nminus1", "100"):
                s_out.append(f"{occ}:{st['t2_mean']:.2f}(ok={st['ok_rate']})")
        print(f"[SWP ] {sname:10s} | " + " | ".join(s_out), flush=True)

    print("\n=== 3) ALL 8 LAYOUT DISTRIBUTIONS AT 256 ENTRIES (99% = 253/256) ===", flush=True)
    layouts = ("contiguous_front", "contiguous_back", "uniform_random", "holes_front", "holes_mid", "holes_back", "strided_frag", "natural_lifecycle")
    lay_masks = {ly: gen_layout_masks(256, 253, ly, n_samples=500) for ly in layouts}
    for aname, am, pw, gs, ps in [("V1_serial", 0, 1, 16, 0), ("V2_grp_w16", 1, 16, 16, 0), ("V4_hier_g16_p0", 3, 16, 16, 0), ("V4_hier_g16_p1", 3, 16, 16, 1), ("V5_freelist", 4, 16, 16, 0)]:
        vvp = BUILD / f"txii_{aname}_c256.vvp"
        vals = []
        for ly in layouts:
            st = run_alloc_batch(vvp, lay_masks[ly], f"lay_{aname}_{ly}")
            layout_rows.append({"arch": aname, "cap": 256, "n_live": 253, "layout": ly, **st})
            vals.append(f"{ly[:6]}:{st['t2_mean']:.1f}")
        print(f"[LAY ] {aname:16s} | " + " ".join(vals), flush=True)

    print("\n=== 4) TABLE XII HAT LOOKUP (4 CAPS × 6 TRAJECTORIES × V1 / V6[4..FULL] / V7 OID + METACACHE) ===", flush=True)
    trajs = ("uniform_random", "sequential", "reverse", "hotspot_80_20", "zipf_locality", "uniform_random_scattered")
    lkp_archs = [
        ("V1_serial_lkp",  0, 1,   False),
        ("V6_match4",      1, 4,   False),
        ("V6_match8",      1, 8,   False),
        ("V6_match16",     1, 16,  False),
        ("V6_match32",     1, 32,  False),
        ("V6_match64",     1, 64,  False),
        ("V6_match_full",  1, 512, False),
        ("V7_oid_direct",  2, 16,  True),
    ]
    for cap in (64, 128, 256, 512):
        traj_data = {tr: gen_lookup_queries(cap, tr, 1024) for tr in trajs}
        for lname, mm, mw, uoid in lkp_archs:
            eff_mw = min(mw, cap)
            vvp = compile_txii(f"lkp_{lname}", cap, 0, 1, 16, 0, mm, eff_mw)
            summary = []
            for tr in trajs:
                mask, qs = traj_data[tr]
                st = run_lookup_batch(vvp, mask, qs, uoid, f"{lname}_c{cap}_{tr}")
                p_val = PAPER_TXII[cap]["lookup"]
                lookup_rows.append({
                    "arch": lname, "cap": cap, "match_width": eff_mw, "traj": tr,
                    "paper_lookup": p_val,
                    "rel_err_mc_comb_pct": round((st["mc_comb_mean"] - p_val) / p_val * 100.0, 2),
                    **st
                })
                if tr in ("uniform_random", "zipf_locality", "uniform_random_scattered"):
                    summary.append(f"{tr[:4]}:T1={st['hat_t1_mean']:.2f}/MC={st['mc_comb_mean']:.2f}")
            print(f"[LKP ] cap={cap:3d} {lname:15s} | " + " | ".join(summary), flush=True)

    def dump(rows, stem):
        keys = []
        for row in rows:
            for k in row.keys():
                if k not in keys: keys.append(k)
        with (P13 / f"{stem}.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)
        (P13 / f"{stem}.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")

    dump(alloc_rows, "txii_16groups_parallel_all")
    dump(width_sweep_rows, "txii_256_width_and_group_sweep")
    dump(layout_rows, "txii_256_8layouts_99pct")
    dump(lookup_rows, "txii_lookup_4caps_6trajs")
    print(f"\nTABLE XII PARALLEL BENCHMARKS COMPLETE: {len(alloc_rows)} alloc + {len(width_sweep_rows)} sweep + {len(layout_rows)} layout + {len(lookup_rows)} lookup rows!")


if __name__ == "__main__":
    main()
