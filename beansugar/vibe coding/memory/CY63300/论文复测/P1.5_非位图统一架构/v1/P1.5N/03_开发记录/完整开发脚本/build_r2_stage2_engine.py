"""
P1.5N R2 Stage 2 Builder:
Writes hardened engine/common/{validators.py, collector.py, runner.py},
updates config/{server.json, tasks.json} (Table X episodes=10000, Table XII live field,
Table IV expected_n, Hardware switch wired).
"""
import json
from pathlib import Path

W = Path(r"D:\CY_SIM\P15N")
R2 = W / "staging" / "CY63300_P15N_SERVER_R2"
ENG_COM = R2 / "engine" / "common"

VALIDATORS_PY = r'''#!/usr/bin/env python3
"""
Strict Production Validators & Parsers for CY63300 / SEHTAG P1.5N R2.
Zero false PASS on missing data, truncated counts, missing cycle fields, or model divergence.
"""
import csv, hashlib, json, math, re
from pathlib import Path

def _si(v: str) -> int:
    v = v.strip()
    return int(v) if re.fullmatch(r"-?\d+", v) else 0

def p99_exact(vals: list):
    """Exact 1-indexed ceil(0.99 * N) percentile (0-indexed: ceil(0.99*N) - 1)."""
    if not vals:
        return None
    s = sorted(vals)
    idx = max(0, min(len(s) - 1, math.ceil(0.99 * len(s)) - 1))
    return s[idx]

def convert_16mhz_perf(item_id: int, cyc_per_unit: float):
    """Exact 16 MHz unit-aware performance conversion per Table VIII specification."""
    if cyc_per_unit <= 0:
        return None, ""
    if item_id in (1, 2, 3, 4, 5, 6, 8):
        return round(16.0 / cyc_per_unit, 4), "MB/s"
    if item_id == 7:
        return round(16.0 / cyc_per_unit, 4), "M字/s"
    if item_id == 9:
        return round(cyc_per_unit / 16000000.0, 6), "s/次"
    if item_id == 10:
        return round(16.0 / cyc_per_unit, 4), "M次/s"
    if item_id in (11, 12):
        return round(16000000.0 / cyc_per_unit, 2), "次/s"
    if item_id in (13, 14):
        return round(16000.0 / cyc_per_unit, 2), "ksps"
    if item_id in (15, 16):
        return round(16000000.0 / cyc_per_unit, 2), "帧/s"
    if item_id == 17:
        return round(cyc_per_unit / 16000.0, 4), "ms/次"
    if item_id == 18:
        return round(16000.0 / cyc_per_unit, 2), "k次/s"
    return round(16000000.0 / cyc_per_unit, 4), "ops/s"

def parse_regions(txt: str):
    regs = []
    for line in txt.splitlines():
        if line.startswith("REGION_END "):
            regs.append({k: _si(v) for k, v in (t.split("=", 1) for t in line.split()[1:])})
    return regs

def validate_irq(txt: str, expected_irqs: int, paper_p99=None) -> dict:
    m_sum = re.search(r"T7_SUMMARY (.*)", txt)
    if not m_sum:
        return {"status": "FAIL", "func_pass": False, "note": "Missing T7_SUMMARY"}
    kv = dict(tok.split("=", 1) for tok in m_sum.group(1).split() if "=" in tok)
    deltas = [int(m.group(1)) for m in re.finditer(r"N7_READ id=\d+ delta=(\d+)", txt)]
    reasons = []
    if kv.get("fw_pass") != "1": reasons.append("fw_pass!=1")
    for k in ("target", "req", "resp", "complete"):
        if _si(kv.get(k, "-1")) != expected_irqs:
            reasons.append(f"{k}={kv.get(k)}!=expected({expected_irqs})")
    for k in ("lost", "dup", "timeout", "deadline_miss", "xz", "faults"):
        if _si(kv.get(k, "-1")) != 0:
            reasons.append(f"{k}={kv.get(k)}!=0")
    if len(deltas) != expected_irqs:
        reasons.append(f"n_deltas={len(deltas)}!=expected({expected_irqs})")
    if kv.get("bg_chk") in (None, "0x00000000", "0x0", "0"):
        reasons.append("bg_chk==0")
    if reasons:
        return {"status": "FAIL", "func_pass": False, "note": "; ".join(reasons)}
    p99_v = p99_exact(deltas)
    mx_v = max(deltas)
    mean_v = round(sum(deltas) / len(deltas), 4)
    diff = ((p99_v - paper_p99) / paper_p99 * 100.0) if (paper_p99 and p99_v is not None) else None
    return {
        "status": "PASS", "func_pass": True,
        "within_5pct": (abs(diff) <= 5.0) if diff is not None else "",
        "metric_name": "IRQ_P99_Tread", "measured": p99_v, "paper": paper_p99 or "",
        "diff_pct": round(diff, 2) if diff is not None else "",
        "details": {"n_irqs": len(deltas), "mean": mean_v, "p99": p99_v, "max": mx_v, "summary": kv},
        "note": f"n={len(deltas)} mean={mean_v} p99={p99_v} max={mx_v}"
    }

def validate_iv(txt: str, row_id: int, is_base: bool, min_ops: int, paper_v=None) -> dict:
    if "SIM_PASS " not in txt:
        return {"status": "FAIL", "func_pass": False, "note": "Missing SIM_PASS"}
    regs = parse_regions(txt)
    exp_regs = 2 if row_id in (8, 9, 10) else 1
    if len(regs) != exp_regs:
        return {"status": "FAIL", "func_pass": False, "note": f"Expected {exp_regs} REGION_END, got {len(regs)}"}
    for idx, r in enumerate(regs):
        if r.get("mbox2", 0) < min_ops or r.get("mbox0", 0) <= 0:
            return {"status": "FAIL", "func_pass": False, "note": f"Region {idx} missing/zero cycles or ops (mbox0={r.get('mbox0')}, mbox2={r.get('mbox2')})"}
        if r.get("mbox0", 0) < r.get("mbox1", 0):
            return {"status": "FAIL", "func_pass": False, "note": f"Region {idx} tot_cyc < emp_cyc"}
        if r.get("mbox4", 0) != 0:
            return {"status": "FAIL", "func_pass": False, "note": f"Region {idx} fail_cnt={r.get('mbox4')}!=0"}

    if len(regs) == 1:
        r = regs[0]
        n_ops = r["mbox2"]
        net = (r["mbox0"] - r["mbox1"]) / n_ops
        if is_base:
            st_fh, st_7c3, ex_lat = 0.0, 0.0, 0.0
        elif row_id in (1, 2, 3):
            st_fh = r["d_alloc_first_ex"] / max(1, r["d_alloc_hit"])
            st_7c3 = r["d_alloc_sec"] / max(1, r["d_alloc"])
            ex_lat = r["d_alloc_ex"] / max(1, r["d_alloc"])
        elif row_id == 4:
            st_fh = r["d_free_first_ex"] / max(1, r["d_free_hit"])
            st_7c3 = r["d_free_sec"] / max(1, r["d_free"])
            ex_lat = r["d_free_ex"] / max(1, r["d_free"])
        else:
            st_fh = r["d_csr_7c3"] / n_ops
            st_7c3 = st_fh
            ex_lat = net
    else:
        r0, r1 = regs[0], regs[1]
        n_ops = r0["mbox2"] + r1["mbox2"]
        net = 0.5 * ((r0["mbox0"] - r0["mbox1"]) / r0["mbox2"] + (r1["mbox0"] - r1["mbox1"]) / r1["mbox2"])
        st_fh = 0.0 if is_base else 0.5 * (r0["d_csr_7c3"] / r0["mbox2"] + r1["d_csr_7c3"] / r1["mbox2"])
        st_7c3 = st_fh
        ex_lat = net

    diff = ((net - paper_v) / paper_v * 100.0) if paper_v else None
    return {
        "status": "PASS", "func_pass": True,
        "within_5pct": (abs(diff) <= 5.0) if diff is not None else "",
        "metric_name": "net_cyc_op", "measured": round(net, 4), "paper": paper_v or "",
        "diff_pct": round(diff, 2) if diff is not None else "",
        "details": {"row": row_id, "is_base": is_base, "n_ops": n_ops, "net": round(net, 6),
                    "ex_lat": round(ex_lat, 4), "stall_first_ex": round(st_fh, 4), "stall_csr7c3": round(st_7c3, 4)},
        "note": f"n={n_ops} fh={st_fh:.2f} 7c3={st_7c3:.2f}"
    }

def validate_bench(txt: str, task: dict, is_smoke: bool, ram_path: Path = None) -> dict:
    if is_smoke:
        ok = ("BENCH_BOOT " in txt) or ("BENCH_END " in txt)
        return {"status": "PASS" if ok else "FAIL", "func_pass": ok, "note": "Boot/End smoke check"}
    if "BENCH_END " not in txt:
        return {"status": "FAIL", "func_pass": False, "note": "Missing BENCH_END"}
    vals = {}
    for m in re.finditer(r"M(\d+)=([0-9a-fA-F]{8}) E(\d+)=([0-9a-fA-F]{8})", txt):
        vals[f"M{m.group(1)}"] = int(m.group(2), 16)
        vals[f"E{m.group(3)}"] = int(m.group(4), 16)
    for k, exp in task.get("check", {}).items():
        if vals.get(k) != exp:
            return {"status": "FAIL", "func_pass": False, "note": f"Check mismatch {k}: got={vals.get(k)} exp={exp}"}
    item_res = []
    for idx_it, fld, units, paper_c, paper_perf in task.get("items", []):
        if fld not in vals or vals[fld] <= 0:
            return {"status": "FAIL", "func_pass": False, "note": f"Missing or zero cycle field {fld} for item {idx_it}"}
        cyc_v = vals[fld]
        unit_c = cyc_v / units
        diff = (unit_c - paper_c) / paper_c * 100.0 if paper_c else 0.0
        perf_val, perf_unit = convert_16mhz_perf(idx_it, unit_c)
        item_res.append({
            "item": idx_it, "field": fld, "cycles": cyc_v, "units": units,
            "cyc_per_unit": round(unit_c, 4), "paper_cyc": paper_c, "diff_pct": round(diff, 2),
            "within_5pct": abs(diff) <= 5.0, "perf_16mhz": perf_val, "perf_unit": perf_unit, "paper_perf": paper_perf
        })
    if not item_res:
        return {"status": "FAIL", "func_pass": False, "note": "No items configured"}
    it0 = item_res[0]
    return {
        "status": "PASS", "func_pass": True, "within_5pct": it0["within_5pct"],
        "metric_name": "cyc/unit", "measured": it0["cyc_per_unit"], "paper": it0["paper_cyc"],
        "diff_pct": it0["diff_pct"], "details": {"items": item_res, "vals": vals},
        "note": f"{len(item_res)} MiBench item(s) verified"
    }

def validate_fifo(txt: str, expected_episodes: int) -> dict:
    if "N_DONE" not in txt or "SIM_PASS " not in txt:
        return {"status": "FAIL", "func_pass": False, "note": "Missing N_DONE or SIM_PASS"}
    regs = parse_regions(txt)
    if len(regs) != 3 * expected_episodes:
        return {"status": "FAIL", "func_pass": False, "note": f"Expected {3*expected_episodes} regions, got {len(regs)}"}
    s1, s2, s3 = [], [], []
    for i in range(0, len(regs), 3):
        r1, r2, r3 = regs[i], regs[i+1], regs[i+2]
        if r1["mbox0"] <= 0 or r1["mbox1"] != 8 or r2["mbox0"] <= 0 or r2["mbox1"] != 1 or r3["mbox0"] <= 0 or r3["mbox1"] != 1:
            return {"status": "FAIL", "func_pass": False, "note": f"Episode {i//3} invalid cycle/op count"}
        if r3["mbox2"] != r3["mbox3"]:
            return {"status": "FAIL", "func_pass": False, "note": f"Episode {i//3} FIFO mismatch r0!=old_a0"}
        s1.append(r1["mbox0"] / 8.0)
        s2.append(float(r2["mbox0"]))
        s3.append(float(r3["mbox0"]))
    def stat_stage(arr, paper_avg):
        avg = round(sum(arr) / len(arr), 4)
        p99 = round(p99_exact(arr), 4)
        mx  = round(max(arr), 4)
        diff = round((avg - paper_avg) / paper_avg * 100.0, 2)
        return {"n": len(arr), "mean": avg, "p99": p99, "max": mx, "paper_mean": paper_avg, "diff_pct": diff, "within_5pct": abs(diff) <= 5.0}
    st = {
        "stage1_fill":  stat_stage(s1, 9.6),
        "stage2_evict": stat_stage(s2, 11.2),
        "stage3_reuse": stat_stage(s3, 8.4),
    }
    return {
        "status": "PASS", "func_pass": True, "within_5pct": st["stage1_fill"]["within_5pct"],
        "metric_name": "stage1_mean", "measured": st["stage1_fill"]["mean"], "paper": 9.6,
        "diff_pct": st["stage1_fill"]["diff_pct"], "details": st,
        "note": f"eps={expected_episodes} s1={st['stage1_fill']['mean']} s2={st['stage2_evict']['mean']} s3={st['stage3_reuse']['mean']}"
    }

def validate_t12(txt: str, mode: str, cap: int, expected_live: int, expected_n: int, paper_v, ops_csv: Path = None) -> dict:
    if "SIM_PASS " not in txt:
        return {"status": "FAIL", "func_pass": False, "note": "Missing SIM_PASS"}
    regs = parse_regions(txt)
    if len(regs) != 1:
        return {"status": "FAIL", "func_pass": False, "note": f"Expected 1 REGION_END, got {len(regs)}"}
    r = regs[0]
    if mode == "lookup":
        if r["mbox0"] <= 0 or r["mbox2"] != expected_n or r["mbox0"] < r["mbox1"]:
            return {"status": "FAIL", "func_pass": False, "note": f"Invalid lookup cycles/ops (mbox0={r['mbox0']}, mbox2={r['mbox2']})"}
        val = round((r["mbox0"] - r["mbox1"]) / r["mbox2"], 4)
        diff = round((val - paper_v) / paper_v * 100.0, 2) if paper_v else None
        return {"status": "PASS", "func_pass": True, "within_5pct": abs(diff) <= 5.0 if diff is not None else "",
                "metric_name": "lookup_cyc", "measured": val, "paper": paper_v, "diff_pct": diff,
                "details": {"cap": cap, "n": r["mbox2"], "sw_net": val}, "note": f"cap={cap} lookup={val}"}
    else:
        if r["mbox0"] <= 0 or r["mbox4"] != 0:
            return {"status": "FAIL", "func_pass": False, "note": f"Invalid alloc mbox0={r['mbox0']} fail={r['mbox4']}"}
        if not ops_csv or not ops_csv.exists():
            return {"status": "FAIL", "func_pass": False, "note": "Missing ops.csv for pre-alloc occupancy verification"}
        ops = [o for o in csv.DictReader(ops_csv.open(encoding="utf-8")) if int(o["in_region"]) == 1]
        if len(ops) != 1:
            return {"status": "FAIL", "func_pass": False, "note": f"Expected 1 in-region alloc op, got {len(ops)}"}
        op = ops[0]
        lb, qb, fail = int(op["live_before"]), int(op["q_before"]), int(op["failed"])
        fb = cap - lb - qb
        if fail != 0 or lb != expected_live or qb != 0 or (lb + qb + fb != cap):
            return {"status": "FAIL", "func_pass": False, "note": f"Occupancy mismatch: live={lb}(exp {expected_live}) q={qb} free={fb} fail={fail}"}
        ex_v = int(op["ex_lat_incl"])
        diff = round((ex_v - paper_v) / paper_v * 100.0, 2) if paper_v else None
        return {"status": "PASS", "func_pass": True, "within_5pct": abs(diff) <= 5.0 if diff is not None else "",
                "metric_name": "alloc_ex", "measured": ex_v, "paper": paper_v, "diff_pct": diff,
                "details": {"cap": cap, "live_before": lb, "q_before": qb, "free_before": fb, "groups": int(op["groups"]), "ex_lat": ex_v, "sw_cyc": r["mbox0"]},
                "note": f"live={lb}/{cap} q=0 gr={op['groups']} ex={ex_v}"}

def validate_mc(txt: str, cap: int, pol: int, hot: int, ws: int, expected_n: int, paper_v, mc_csv: Path = None, model_fn=None) -> dict:
    if "SIM_PASS " not in txt:
        return {"status": "FAIL", "func_pass": False, "note": "Missing SIM_PASS"}
    regs = parse_regions(txt)
    if len(regs) != 1:
        return {"status": "FAIL", "func_pass": False, "note": f"Expected 1 REGION_END, got {len(regs)}"}
    r = regs[0]
    hits, misses = r["d_mc_hit"], r["d_mc_miss"]
    if r["mbox0"] <= 0 or r["mbox1"] != expected_n or (hits + misses) != expected_n:
        return {"status": "FAIL", "func_pass": False, "note": f"Count mismatch: mbox0={r['mbox0']} mbox1={r['mbox1']} hits+miss={hits+misses} exp={expected_n}"}
    hit_rate = round(hits / expected_n * 100.0, 4)
    cyc_acc = round(r["mbox0"] / expected_n, 4)
    model_match = "NOT_LOGGED"
    if mc_csv and mc_csv.exists() and model_fn is not None:
        rtl_evs = []
        with open(mc_csv, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if int(row["in_region"]) == 1:
                    rtl_evs.append((int(row["is_hit"]), int(row["query_oid"]), int(row["slot_idx"]),
                                    int(row["evict_valid"]), int(row["evict_oid"]),
                                    (int(row["age0"]), int(row["age1"]), int(row["age2"]), int(row["age3"]))))
        py_evs = list(model_fn(cap, pol, hot, expected_n, ws))
        if len(rtl_evs) != len(py_evs):
            return {"status": "FAIL", "func_pass": False, "note": f"MC event count mismatch rtl={len(rtl_evs)} py={len(py_evs)}"}
        for idx_e, (re_v, pe_v) in enumerate(zip(rtl_evs, py_evs)):
            if re_v != pe_v:
                return {"status": "FAIL", "func_pass": False, "note": f"MC model divergence at ev#{idx_e}: rtl={re_v} py={pe_v}"}
        model_match = "EXACT_0_DIV"
    diff = round((cyc_acc - paper_v) / paper_v * 100.0, 2) if paper_v else None
    return {
        "status": "PASS", "func_pass": True,
        "within_5pct": (abs(diff) <= 5.0) if diff is not None else "",
        "metric_name": "cyc/acc", "measured": cyc_acc, "paper": paper_v or "",
        "diff_pct": diff if diff is not None else "",
        "details": {"cap": cap, "hot": hot, "ws": ws, "n": expected_n, "hits": hits, "misses": misses,
                    "hit_rate_pct": hit_rate, "cyc_per_acc": cyc_acc, "model_match": model_match},
        "note": f"hit={hit_rate:.2f}% cyc={cyc_acc} model={model_match}"
    }
'''

COLLECTOR_PY = r'''#!/usr/bin/env python3
"""
P1.5N R2 Automatic RETURN ZIP Packager & Per-Table Summary Generator.
Fixes:
- SMOKE stage filters strictly to smoke tasks (16/16 PASS -> overall DONE, 0 false INCOMPLETE!)
- Auto-generates table04_summary.csv (with Extra & Sec. stalls), table08_18items.csv (all 18 items + exact 16 MHz units),
  table10_summary.csv (3 stages Mean/P99/Max), table12_summary.csv (pre-alloc live/Q/free), table14_summary.csv (hit rate + model check).
"""
import argparse, csv, hashlib, io, json, shutil, zipfile
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parent.parent.parent

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for ch in iter(lambda: f.read(65536), b""): h.update(ch)
    return h.hexdigest()

def _csv_bytes(rows: list) -> bytes:
    if not rows:
        return b""
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue().encode("utf-8-sig")

def build_return_zip(stage: str = "FULL", work_subdir: str = "formal", out_dir: Path = None) -> Path:
    is_smoke = (stage.upper() == "SMOKE" or work_subdir == "smoke")
    work_dir = ROOT / "work" / work_subdir
    ret_dir = out_dir or (ROOT / "RETURN")
    ret_dir.mkdir(parents=True, exist_ok=True)
    state_file = work_dir / "state.json"
    state = json.loads(state_file.read_text(encoding="utf-8")) if state_file.exists() else {"tasks": {}, "env": {}}
    tasks_cfg = json.loads((ROOT / "config" / "tasks.json").read_text(encoding="utf-8"))
    skipped = json.loads((ROOT / "manifests" / "skipped_items.json").read_text(encoding="utf-8"))

    # Filter tasks by stage! (Fixes R1 smoke 71-INCOMPLETE bug!)
    active_tasks = [t for t in tasks_cfg["tasks"] if (t.get("smoke", False) if is_smoke else True)]

    rows = []
    cnt = {"PASS": 0, "FAIL": 0, "INCOMPLETE": 0, "SKIPPED": 0, "NOT_IMPLEMENTED": 0}
    for t in active_tasks:
        tid = t["id"]
        rec = state.get("tasks", {}).get(tid)
        if rec:
            st = rec.get("status", "INCOMPLETE")
            cnt[st] = cnt.get(st, 0) + 1
            rows.append({
                "task_id": tid, "table": t["table"], "queue": t["queue"], "mode": t["mode"],
                "status": st, "func_pass": rec.get("func_pass", False),
                "within_5pct": rec.get("within_5pct", ""),
                "metric_name": rec.get("metric_name", ""),
                "measured": rec.get("measured", ""),
                "paper": rec.get("paper", ""),
                "diff_pct": rec.get("diff_pct", ""),
                "wall_sec": rec.get("wall_sec", ""),
                "note": rec.get("note", ""),
                "log_rel": rec.get("log_rel", "")
            })
        else:
            cnt["INCOMPLETE"] += 1
            rows.append({
                "task_id": tid, "table": t["table"], "queue": t["queue"], "mode": t["mode"],
                "status": "INCOMPLETE", "func_pass": False, "within_5pct": "",
                "metric_name": "", "measured": "", "paper": "", "diff_pct": "",
                "wall_sec": "", "note": "Not executed yet", "log_rel": ""
            })

    if not is_smoke:
        for sk in skipped["items"]:
            cnt["SKIPPED"] += 1
            rows.append({
                "task_id": sk["id"], "table": sk["table"], "queue": "SKIPPED", "mode": "skipped",
                "status": "SKIPPED", "func_pass": "", "within_5pct": "",
                "metric_name": "", "measured": "", "paper": "", "diff_pct": "",
                "wall_sec": "", "note": sk["reason"], "log_rel": ""
            })

    if cnt["FAIL"] > 0:
        overall = "FAILED"
    elif cnt["INCOMPLETE"] > 0 and cnt["PASS"] == 0:
        overall = "NO_DATA"
    elif cnt["INCOMPLETE"] > 0:
        overall = "INCOMPLETE"
    else:
        overall = "DONE"

    # Auto-build per-table analytical summaries (Table IV Extra/Stalls, Table VIII 18 items, Table X/XII/XIV)
    t_state = state.get("tasks", {})
    t4_rows = []
    paper_t4_extra = {1: 4.2, 2: 2.8, 3: 11.4, 4: 4.4, 8: 0.1, 9: 3.1}
    paper_t4_stall = {1: 3.0, 2: 2.0, 3: 10.2, 4: 3.2, 5: 2.5, 6: 0.1, 7: 3.2, 8: 0.1, 9: 3.0, 10: 3.7}
    for rid in range(1, 11):
        rs = t_state.get(f"IV_R{rid:02d}_SEH", {})
        rb = t_state.get(f"IV_R{rid:02d}_BASE", {})
        sd, bd = rs.get("details", {}), rb.get("details", {})
        s_net = sd.get("net")
        b_net = bd.get("net")
        ext = round(s_net - b_net, 4) if (isinstance(s_net, (int, float)) and isinstance(b_net, (int, float))) else ""
        pe = paper_t4_extra.get(rid, "")
        ext_diff = round((ext - pe) / pe * 100.0, 2) if (isinstance(ext, (int, float)) and isinstance(pe, (int, float))) else ""
        t4_rows.append({
            "row": rid, "base_net": b_net if b_net is not None else "N/A",
            "sehtag_net": s_net if s_net is not None else "",
            "extra": ext if ext != "" else ("N/A" if rid in (5,6,7,10) else ""),
            "paper_extra": pe if pe != "" else "N/A", "extra_diff_pct": ext_diff,
            "paper_stall": paper_t4_stall[rid],
            "stall_first_ex": sd.get("stall_first_ex", ""), "stall_csr7c3": sd.get("stall_csr7c3", ""),
            "n_ops": sd.get("n_ops", "")
        })

    t8_rows = []
    for t in tasks_cfg["tasks"]:
        if t["mode"] == "bench":
            rec = t_state.get(t["id"], {})
            for it in rec.get("details", {}).get("items", []):
                t8_rows.append(dict(task_id=t["id"], **it))

    t10_rows = []
    rec_x = t_state.get("X_NORMAL_FIFO", {})
    for st_name, st_v in rec_x.get("details", {}).items():
        if isinstance(st_v, dict):
            t10_rows.append(dict(stage=st_name, **st_v))

    t12_rows = []
    for t in tasks_cfg["tasks"]:
        if t["table"] == "XII":
            rec = t_state.get(t["id"], {})
            if rec.get("details"):
                t12_rows.append(dict(task_id=t["id"], status=rec.get("status"), **rec["details"]))

    t14_rows = []
    for t in tasks_cfg["tasks"]:
        if t["table"] == "XIV":
            rec = t_state.get(t["id"], {})
            if rec.get("details"):
                t14_rows.append(dict(task_id=t["id"], status=rec.get("status"), **rec["details"]))

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    zname = f"RETURN_P15N_R2_{stage}_{overall}_{ts}.zip"
    zpath = ret_dir / zname
    prefix = f"RETURN_P15N_R2_{stage}_{ts}"

    summary_json = {
        "package": "CY63300_P15N_SERVER_R2", "stage": stage, "overall_status": overall,
        "generated_at": datetime.now().isoformat(), "counts": cnt, "env": state.get("env", {}), "rows": rows
    }

    sha_lines = []
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as zf:
        def add_bytes(rel: str, data: bytes):
            zf.writestr(f"{prefix}/{rel}", data)
            sha_lines.append(f"{sha256_bytes(data)}  {rel}")

        add_bytes("summary.json", json.dumps(summary_json, indent=2, ensure_ascii=False).encode("utf-8"))
        add_bytes("summary.csv", _csv_bytes(rows))
        if t4_rows:  add_bytes("tables/table04_summary.csv", _csv_bytes(t4_rows))
        if t8_rows:  add_bytes("tables/table08_18items.csv", _csv_bytes(t8_rows))
        if t10_rows: add_bytes("tables/table10_summary.csv", _csv_bytes(t10_rows))
        if t12_rows: add_bytes("tables/table12_summary.csv", _csv_bytes(t12_rows))
        if t14_rows: add_bytes("tables/table14_summary.csv", _csv_bytes(t14_rows))
        for mf in ["paper_targets.json", "skipped_items.json", "rtl_macro_manifest.json"]:
            mp = ROOT / "manifests" / mf
            if mp.exists(): add_bytes(f"manifests/{mf}", mp.read_bytes())
        if work_dir.exists():
            for p in sorted(work_dir.rglob("*")):
                if p.is_file() and "xsim.dir" not in p.parts and "temp" not in p.parts and p.suffix not in (".wdb", ".sdb", ".rlx", ".exe", ".dll"):
                    rel = p.relative_to(work_dir).as_posix()
                    add_bytes(f"work/{rel}", p.read_bytes())
        zf.writestr(f"{prefix}/SHA256SUMS.txt", ("\n".join(sha_lines) + "\n").encode("utf-8"))

    print(f"[COLLECT] Created {zpath} ({len(sha_lines)} entries, overall={overall}, counts={cnt})")
    return zpath

def verify_return_zip(zpath: Path, extract_to: Path) -> dict:
    if extract_to.exists(): shutil.rmtree(extract_to)
    extract_to.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zpath, "r") as zf:
        zf.extractall(extract_to)
    roots = [d for d in extract_to.iterdir() if d.is_dir()]
    assert len(roots) == 1, f"Expected single root in RETURN zip, got {roots}"
    rdir = roots[0]
    sf = rdir / "SHA256SUMS.txt"
    assert sf.exists(), "Missing SHA256SUMS.txt inside RETURN zip"
    checked = 0
    for line in sf.read_text(encoding="utf-8").splitlines():
        if not line.strip(): continue
        h_exp, rel = line.split("  ", 1)
        p = rdir / rel
        assert p.exists() and sha256_file(p) == h_exp, f"Bad entry: {rel}"
        checked += 1
    summary = json.loads((rdir / "summary.json").read_text(encoding="utf-8"))
    return {"zip": str(zpath), "root": rdir.name, "files_verified": checked,
            "overall_status": summary["overall_status"], "counts": summary["counts"]}

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="FULL")
    ap.add_argument("--work-subdir", default="formal")
    ap.add_argument("--verify-zip", default="")
    ap.add_argument("--extract-to", default="")
    args = ap.parse_args()
    if args.verify_zip:
        print(json.dumps(verify_return_zip(Path(args.verify_zip), Path(args.extract_to or (ROOT / "work" / "_verify_ret"))), indent=2, ensure_ascii=False))
    else:
        build_return_zip(args.stage, args.work_subdir)
'''

RUNNER_PY = r'''#!/usr/bin/env python3
"""
CY63300 / SEHTAG P1.5N R2 Cross-Platform Concurrent Vivado XSim & Optional HW Synth Runner.
Uses strict production validators in validators.py (zero false PASS on incomplete/missing data).
"""
import argparse, concurrent.futures, hashlib, json, os, re, shutil, subprocess, sys, threading, time
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "engine" / "common"))
import env_check
import collector
import model_mc
import validators

STATE_LOCK = threading.Lock()
SNAP_LOCKS = {}
SNAP_META_LOCK = threading.Lock()

RTL_FILES = [
    "bnbcache.v", "clint.v", "combined.v", "csr_reg.v", "ctrl.v", "div.v",
    "ex.v", "fnld.v", "fnst.v", "gen_dff.v", "hat_core_param.v", "id.v",
    "id_ex.v", "if_id.v", "ldptr.v", "mcu_memory_security.v",
    "mcu_security_system.v", "memory_security_instruction_handler.v",
    "metacache_t4.v", "pc_reg.v", "ram.v", "regs.v", "seu.v", "tcu.v",
    "tinyriscv.v", "rib.v"
]

def get_snap_lock(key: str) -> threading.Lock:
    with SNAP_META_LOCK:
        if key not in SNAP_LOCKS: SNAP_LOCKS[key] = threading.Lock()
        return SNAP_LOCKS[key]

def run_cmd(cmd, cwd: Path, log_file: Path, temp_dir: Path, timeout: int):
    env = dict(os.environ, TEMP=str(temp_dir), TMP=str(temp_dir))
    temp_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    with open(log_file, "w", encoding="utf-8", errors="replace") as fp:
        fp.write(f"CMD: {cmd}\nCWD: {cwd}\nSTART: {datetime.now().isoformat()}\n\n")
        fp.flush()
        proc = subprocess.run(cmd, cwd=str(cwd), shell=True, env=env,
                              stdout=fp, stderr=subprocess.STDOUT, timeout=timeout)
    return proc.returncode, log_file.read_text(encoding="utf-8", errors="replace"), round(time.time() - t0, 2)

def ensure_snapshot(tools: dict, work_dir: Path, tb_rel: str, top: str, defs: list, temp_dir: Path) -> Path:
    key_raw = f"{tb_rel}|{top}|{' '.join(sorted(defs))}"
    skey = hashlib.sha256(key_raw.encode("utf-8")).hexdigest()[:12]
    sdir = work_dir / "snapshots" / f"{top}_{skey}"
    with get_snap_lock(skey):
        if (sdir / "xsim.dir" / "SNAP").exists() and (sdir / ".compiled_ok").exists():
            return sdir
        sdir.mkdir(parents=True, exist_ok=True)
        rtl_dir = ROOT / "engine" / "rtl"
        tb_src = ROOT / tb_rel
        def_str = " ".join(f"-d {d}" for d in defs)
        x_line = f'-i "{rtl_dir.as_posix()}" {def_str} "{tb_src.as_posix()}" ' + " ".join(f'"{(rtl_dir / f).as_posix()}"' for f in RTL_FILES)
        (sdir / "x.f").write_text(x_line + "\n", encoding="utf-8")
        (sdir / "e.f").write_text(f"{top} -relax -debug typical -s SNAP\n", encoding="utf-8")
        rc1, t1, _ = run_cmd(f'"{tools["xvlog"]}" -f x.f', sdir, sdir / "compile.txt", temp_dir, 600)
        if rc1 != 0 or re.search(r"^(ERROR:|Fatal:)", t1, re.M):
            raise RuntimeError(f"xvlog failed in {sdir}: rc={rc1}")
        rc2, t2, _ = run_cmd(f'"{tools["xelab"]}" -f e.f', sdir, sdir / "elab.txt", temp_dir, 600)
        if rc2 != 0 or re.search(r"^(ERROR:|Fatal:)", t2, re.M):
            raise RuntimeError(f"xelab failed in {sdir}: rc={rc2}")
        (sdir / ".compiled_ok").write_text(key_raw + "\n", encoding="utf-8")
        return sdir

def execute_task(task: dict, tools: dict, work_dir: Path, is_smoke: bool, srv_cfg: dict) -> dict:
    tid = task["id"]
    run_dir = work_dir / "runs" / tid
    run_dir.mkdir(parents=True, exist_ok=True)
    temp_dir = work_dir / "temp" / tid
    mode = task["mode"]

    free_gb = shutil.disk_usage(work_dir).free / (1024**3)
    if free_gb < srv_cfg.get("min_free_gb", 2.0):
        return {"status": "INCOMPLETE", "func_pass": False, "note": f"Low disk {free_gb:.2f}GB"}

    try:
        if mode == "offline_t9":
            out_j = run_dir / "t9_static.json"
            elves = [str(ROOT / e) for e in task["elves"]]
            if not tools.get("objdump") or not tools.get("size"):
                return {"status": "SKIPPED", "func_pass": False, "note": "RISC-V objdump/size not found"}
            cmd = f'"{tools["python"]}" -B "{ROOT / "engine/table09/analyze_t9_fig67.py"}" --objdump "{tools["objdump"]}" --size "{tools["size"]}" --out "{out_j}" ' + " ".join(f'"{e}"' for e in elves)
            rc, txt, dt = run_cmd(cmd, run_dir, run_dir / "run.txt", temp_dir, 120)
            ok = (rc == 0 and out_j.exists())
            return {"status": "PASS" if ok else "FAIL", "func_pass": ok, "wall_sec": dt,
                    "log_rel": f"runs/{tid}/run.txt", "note": f"Analyzed {len(elves)} open ELFs (.text only)"}

        if mode == "hw_synth":
            if not srv_cfg.get("enable_hw_synth", False):
                return {"status": "SKIPPED", "func_pass": "", "note": "Optional 100 MHz Vivado synth disabled (enable_hw_synth=false)"}
            if not tools.get("vivado"):
                return {"status": "FAIL", "func_pass": False, "note": "vivado binary not found for hw_synth"}
            tcl = ROOT / "engine/hardware/run_vivado_hw.tcl"
            xdc = ROOT / "engine/hardware/constraints_100mhz.xdc"
            rtl = ROOT / "engine/rtl"
            cmd = f'"{tools["vivado"]}" -mode batch -nojournal -nolog -source "{tcl}" -tclargs "{rtl}" "{xdc}" "{run_dir}" "{task["part"]}" "{task["defs"]}"'
            rc, txt, dt = run_cmd(cmd, run_dir, run_dir / "run.txt", temp_dir, srv_cfg.get("task_timeout_sec", 86400))
            ok = (rc == 0 and (run_dir / "timing_impl.rpt").exists() and (run_dir / "util_impl.rpt").exists())
            return {"status": "PASS" if ok else "FAIL", "func_pass": ok, "wall_sec": dt,
                    "log_rel": f"runs/{tid}/run.txt", "note": "Vivado synth+impl complete" if ok else "Vivado synth/impl failed"}

        if mode == "bench":
            tb_rel, top, defs = "engine/table08/tb_bench.v", "d3", ["BASE_MODE"]
            hex_p = ROOT / "engine/table08/images" / f"{task['img']}.hex"
            plus = [f"ROM={hex_p.as_posix()}", f"PARK={task['park']:x}", f"BOOT={1 if is_smoke else 0}"]
        elif mode == "irq":
            tb_rel, top = "engine/table07/tb_irq.v", "tb_table7_irq"
            defs = ["BASE_MODE"] if task.get("base") else [
                "CAP=8", "POL=4", "HAT_ENTRIES=256", "HAT_BLOCK_SIZE=64", "HAT_POOL_SHIFT=6",
                "HAT_ALLOC_MODE=5", "HAT_PARALLEL_WIDTH=16", "HAT_MATCH_MODE=1", "HAT_MATCH_WIDTH=32",
                "HAT_ALLOC_ARCH=2", "HAT_SPLIT_POLICY=2", "HAT_FREE_TX_MODE=0", "TRAP_HANDLER=1"
            ]
            hex_p = ROOT / "engine/table07/prebuilt" / f"{task['img']}.hex"
            meta = json.loads((ROOT / "engine/table07/prebuilt" / f"{task['img']}.json").read_text(encoding="utf-8"))
            n_irqs = srv_cfg.get("smoke_irqs", 5) if is_smoke else task.get("target_irqs", 100000)
            period = task.get("period", 100000)
            max_cyc = max(500000, period * (n_irqs + 5))
            plus = [
                f"ROM={hex_p.as_posix()}", f"CFG={'base' if task.get('base') else 'sehtag'}",
                f"WL={tid}", f"CSV={(run_dir / 'irq.csv').as_posix()}",
                f"TARGET_IRQS={n_irqs}", f"PERIOD={period}", "JITTER=0", "SEED=20261222",
                f"MAXCYC={max_cyc}", f"ISR_ENTRY={meta['ISR_ENTRY']}",
                f"ISR_BODY={meta['ISR_BODY']}", f"ISR_MRET={meta['ISR_MRET']}"
            ]
        else:
            tb_rel, top = "engine/common/tb_core.v", "d3"
            cap_mc, pol_mc, hat_n = task.get("mc", 8), task.get("pol", 4), task.get("hat", 256)
            defs = ["BASE_MODE"] if task.get("base") else [
                f"CAP={cap_mc}", f"POL={pol_mc}", f"HAT_ENTRIES={hat_n}", "HAT_BLOCK_SIZE=64",
                "HAT_POOL_SHIFT=6", "HAT_ALLOC_MODE=5", "HAT_PARALLEL_WIDTH=16", "HAT_MATCH_MODE=1",
                "HAT_MATCH_WIDTH=32", "HAT_ALLOC_ARCH=2", "HAT_SPLIT_POLICY=2", "HAT_FREE_TX_MODE=0", "TRAP_HANDLER=1"
            ]
            sub = {"iv": "table04", "fifo": "table10", "alloc": "table12", "lookup": "table12", "mc": "table14"}[mode]
            sm_tag = "_sm" if (is_smoke and mode in ("iv", "lookup", "mc")) else ""
            hex_p = ROOT / f"engine/{sub}/prebuilt" / f"{task['img']}{sm_tag}.hex"
            eps = (srv_cfg.get("smoke_episodes", 3) if is_smoke else task.get("episodes", 10000)) if mode == "fifo" else 1
            allow_f = 1 if (mode == "iv" and task.get("row") in (5, 10)) else 0
            log_mc = 1 if (mode == "mc" and (is_smoke or srv_cfg.get("verify_mc_model_formal", False))) else 0
            log_ops = 1 if mode in ("alloc", "fifo") else 0
            plus = [
                f"ROM={hex_p.as_posix()}", "LIMIT=200000000", f"ALLOW_FAULT={allow_f}",
                f"LOG_OPS={log_ops}", f"LOG_MC={log_mc}", "WAVE=0",
                f"OPCSV={(run_dir / 'ops.csv').as_posix()}", f"MCCSV={(run_dir / 'mc.csv').as_posix()}",
                f"EPISODES={eps}"
            ]

        sdir = ensure_snapshot(tools, work_dir, tb_rel, top, defs, temp_dir)
        go_args = ["SNAP", "-xsimdir", (sdir / "xsim.dir").as_posix()] + [x for p in plus for x in ("-testplusarg", p)] + ["-runall"]
        (run_dir / "go.f").write_text(" ".join(go_args) + "\n", encoding="utf-8")
        rc, txt, dt = run_cmd(f'"{tools["xsim"]}" -f go.f', run_dir, run_dir / "run.txt", temp_dir, srv_cfg.get("task_timeout_sec", 86400))

        if rc != 0 or re.search(r"^(ERROR:|Fatal:|SIM_TIMEOUT|SIM_FAIL|ABORT:)", txt, re.M):
            return {"status": "FAIL", "func_pass": False, "wall_sec": dt, "log_rel": f"runs/{tid}/run.txt", "note": "XSim error/timeout"}

        if mode == "bench":
            res = validators.validate_bench(txt, task, is_smoke, run_dir / "ram.txt")
        elif mode == "irq":
            n_irqs = srv_cfg.get("smoke_irqs", 5) if is_smoke else task.get("target_irqs", 100000)
            res = validators.validate_irq(txt, n_irqs, task.get("paper_p99"))
        elif mode == "iv":
            min_ops = 1800 if is_smoke else 100000
            res = validators.validate_iv(txt, task["row"], task.get("base", False), min_ops, task.get("paper"))
        elif mode == "fifo":
            eps = srv_cfg.get("smoke_episodes", 3) if is_smoke else task.get("episodes", 10000)
            res = validators.validate_fifo(txt, eps)
        elif mode in ("alloc", "lookup"):
            exp_n = 256 if is_smoke else 100000
            res = validators.validate_t12(txt, mode, task["hat"], task.get("live", 0), exp_n, task.get("paper"), run_dir / "ops.csv")
        elif mode == "mc":
            exp_n = 256 if is_smoke else 100000
            res = validators.validate_mc(txt, task["mc"], task["pol"], task["hot"], task["ws"], exp_n, task.get("paper"),
                                         (run_dir / "mc.csv") if log_mc else None, model_mc.py_metacache_sim)
        else:
            res = {"status": "FAIL", "func_pass": False, "note": f"Unknown mode {mode}"}

        res["wall_sec"] = dt
        res["log_rel"] = f"runs/{tid}/run.txt"
        return res
    except Exception as e:
        return {"status": "FAIL", "func_pass": False, "note": str(e)[:240], "log_rel": f"runs/{tid}/run.txt"}

def save_state(state_file: Path, state: dict):
    with STATE_LOCK:
        state["updated_at"] = datetime.now().isoformat()
        state_file.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")

def run_queue(mode: str, srv_cfg: dict, tasks_cfg: dict, tools: dict, queues_filter: set):
    is_smoke = (mode == "smoke")
    work_sub = "smoke" if is_smoke else "formal"
    work_dir = ROOT / "work" / work_sub
    work_dir.mkdir(parents=True, exist_ok=True)
    state_file = work_dir / "state.json"

    if mode == "recover" and state_file.exists():
        state = json.loads(state_file.read_text(encoding="utf-8"))
    else:
        state = {"mode": work_sub, "env": env_check.collect_env_info(check_hashes=False), "tasks": {}}
        save_state(state_file, state)

    all_tasks = tasks_cfg["tasks"]
    if is_smoke:
        selected = [t for t in all_tasks if t.get("smoke", False)]
    else:
        selected = [t for t in all_tasks if (not queues_filter or t["queue"] in queues_filter)]

    cpu_n = os.cpu_count() or 1
    _, avail_ram = env_check.detect_ram_gb()
    max_w = min(srv_cfg.get("max_workers", 4), max(1, cpu_n // 2), max(1, int(avail_ram // 2)) if avail_ram > 0 else 2)
    print(f"[{mode.upper()}] Tasks={len(selected)}, dynamic_workers={max_w}")

    todo = []
    for t in selected:
        prev = state["tasks"].get(t["id"])
        if mode == "recover" and prev and prev.get("status") == "PASS":
            print(f"  [SKIP PASS] {t['id']}")
            continue
        todo.append(t)

    with concurrent.futures.ThreadPoolExecutor(max_workers=max_w) as ex:
        futs = {ex.submit(execute_task, t, tools, work_dir, is_smoke, srv_cfg): t for t in todo}
        for fut in concurrent.futures.as_completed(futs):
            t = futs[fut]
            res = fut.result()
            with STATE_LOCK:
                state["tasks"][t["id"]] = res
            save_state(state_file, state)
            print(f"  [{res['status']:10s}] {t['id']:22s} | measured={res.get('measured','')} | {res.get('note','')}")

    collector.build_return_zip(stage=("SMOKE" if is_smoke else "FULL"), work_subdir=work_sub)
    return all(state["tasks"].get(t["id"], {}).get("status") in ("PASS", "SKIPPED") for t in selected)

def show_status():
    for sub in ["smoke", "formal"]:
        sf = ROOT / "work" / sub / "state.json"
        if not sf.exists():
            print(f"[{sub.upper()}] No run recorded yet."); continue
        st = json.loads(sf.read_text(encoding="utf-8"))
        cnt = {}
        for rec in st.get("tasks", {}).values():
            s = rec.get("status", "INCOMPLETE"); cnt[s] = cnt.get(s, 0) + 1
        print(f"[{sub.upper()}] updated={st.get('updated_at')} | counts={cnt}")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["start", "smoke", "formal", "recover", "collect", "status"], required=True)
    ap.add_argument("--queues", default="")
    args = ap.parse_args()
    if args.mode == "status": show_status(); return
    if args.mode == "collect": collector.build_return_zip("FULL", "formal"); return

    srv_cfg = json.loads((ROOT / "config/server.json").read_text(encoding="utf-8"))
    tasks_cfg = json.loads((ROOT / "config/tasks.json").read_text(encoding="utf-8"))
    env_info = env_check.collect_env_info(check_hashes=True)
    if not env_info["sha256_check"]["ok"]:
        print("FATAL: SHA256SUMS failed:", env_info["sha256_check"]["mismatches"]); sys.exit(1)
    if not env_info["vivado_ready"]:
        print("FATAL: Vivado xvlog/xelab/xsim not detected."); sys.exit(2)

    qf = set(x.strip() for x in args.queues.split(",") if x.strip())
    if args.mode == "start":
        if not run_queue("smoke", srv_cfg, tasks_cfg, env_info["tools"], qf):
            print("STOP: Smoke failed."); sys.exit(3)
        sys.exit(0 if run_queue("formal", srv_cfg, tasks_cfg, env_info["tools"], qf) else 4)
    else:
        sys.exit(0 if run_queue(args.mode, srv_cfg, tasks_cfg, env_info["tools"], qf) else 4)

if __name__ == "__main__":
    main()
'''

def main():
    (ENG_COM / "validators.py").write_text(VALIDATORS_PY, encoding="utf-8")
    (ENG_COM / "collector.py").write_text(COLLECTOR_PY, encoding="utf-8")
    (ENG_COM / "runner.py").write_text(RUNNER_PY, encoding="utf-8")

    # Update config/server.json
    srv = json.loads((R2 / "config/server.json").read_text(encoding="utf-8"))
    srv["package_version"] = "P1.5N_SERVER_R2"
    srv["verify_mc_model_formal"] = False
    (R2 / "config/server.json").write_text(json.dumps(srv, indent=2, ensure_ascii=False), encoding="utf-8")

    # Update config/tasks.json:
    # 1. Table X episodes = 10000 (matching plan: 80k/10k/10k)
    # 2. Table XII alloc tasks include exact `live` field for strict pre-alloc verification
    # 3. Append optional Hardware queue (7 configs from hw_matrix.json, gated by enable_hw_synth=false!)
    tcfg = json.loads((R2 / "config/tasks.json").read_text(encoding="utf-8"))
    for t in tcfg["tasks"]:
        if t["id"] == "X_NORMAL_FIFO":
            t["episodes"] = 10000
        elif t["mode"] == "alloc":
            cap, occ = t["hat"], t["occ"]
            t["live"] = min(cap - 1, (cap * occ + 50) // 100)
    hw_m = json.loads((R2 / "engine/hardware/hw_matrix.json").read_text(encoding="utf-8"))
    for hc in hw_m["configs"]:
        tcfg["tasks"].append({
            "id": hc["id"], "table": "/".join(hc["tables"]), "queue": "HW",
            "mode": "hw_synth", "part": hw_m["part"], "defs": hc["defs"], "smoke": False
        })
    tcfg["total_tasks"] = len(tcfg["tasks"])
    (R2 / "config/tasks.json").write_text(json.dumps(tcfg, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"R2 Stage 2 complete: {tcfg['total_tasks']} tasks (87 sim/offline + 7 optional HW synth gated by enable_hw_synth).")

if __name__ == "__main__":
    main()
