import csv
import json
import math
import re
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True

WORK = Path(r"D:\project\RISCV-63300\_analysis\joint_t10_t12_t7_20261216")
AUDIT_DIR = WORK / "05_independent_audit"
AUDIT_DIR.mkdir(parents=True, exist_ok=True)


def nearest_rank(vals, q):
    s = sorted(vals)
    return s[max(0, min(len(s) - 1, math.ceil(q * len(s)) - 1))]


def hist_stats(h):
    total = sum(h.values())
    if total == 0:
        return None
    keys = sorted(h.keys())
    s_sum = sum(k * v for k, v in h.items())

    def nr(q):
        tgt = max(1, min(total, math.ceil(q * total)))
        acc = 0
        for k in keys:
            acc += h[k]
            if acc >= tgt:
                return k
        return keys[-1]

    return {
        "n": total, "mean": round(s_sum / total, 4),
        "min": keys[0], "p50": nr(0.50), "p95": nr(0.95), "p99": nr(0.99), "p999": nr(0.999), "max": keys[-1],
    }


def check_vcd_valid(p: Path):
    if not p.exists() or p.stat().st_size < 100:
        return {"path": str(p), "ok": False, "reason": "missing_or_empty"}
    head = p.read_text(encoding="utf-8", errors="ignore")[:2048]
    has_def = "$enddefinitions" in head
    return {"path": str(p), "ok": has_def, "bytes": p.stat().st_size}


def audit_table_x():
    t10 = WORK / "02_table_x"
    out = {"configs": {}, "vcds": [], "all_pass": True}
    for cfg in ["V1_serial_wrap", "V2_W4_wrap", "V8A_comb_wrap", "V8A_comb_dir"]:
        csv_p = t10 / "data" / f"{cfg}_r1000.csv"
        log_p = t10 / "logs" / f"{cfg}_r1000.log"
        vcd_p = t10 / "vcd" / f"{cfg}_r0.vcd"
        out["vcds"].append(check_vcd_valid(vcd_p))
        log_txt = log_p.read_text(encoding="utf-8")
        m = re.search(
            r"TX_SUMMARY cfg=(\S+) rounds=(\d+)/(\d+) total_sim_cyc=(\d+) alloc_err=(\d+) fifo_err=(\d+) uaf=(\d+)/(\d+) gen=(\d+)/(\d+) sram_corrupt=(\d+) new_rw_ok=(\d+)/(\d+) xz=(\d+)",
            log_txt,
        )
        assert m, f"Missing TX_SUMMARY in {log_p}"
        by_stage = {"A": [], "B": [], "C": []}
        by_pos = {f"A{i}": [] for i in range(8)}
        bad_rows = 0
        with csv_p.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                st = r["stage"]
                if int(r["fifo_ok"]) != 1 or int(r["alloc_ok"]) != 1:
                    bad_rows += 1
                by_stage[st].append((int(r["ex_lat"]), int(r["commit_lat"]), int(r["t1_hat_lat"]), int(r["full_vis_lat"])))
                if st == "A":
                    by_pos[f"A{r['obj_idx']}"].append((int(r["ex_lat"]), int(r["commit_lat"])))
        st_sum = {}
        for st in ["A", "B", "C"]:
            ex = [x[0] for x in by_stage[st]]
            cm = [x[1] for x in by_stage[st]]
            t1 = [x[2] for x in by_stage[st]]
            fv = [x[3] for x in by_stage[st]]
            st_sum[st] = {
                "n": len(ex),
                "ex_mean": round(sum(ex) / len(ex), 4), "ex_p50": nearest_rank(ex, 0.5), "ex_p95": nearest_rank(ex, 0.95), "ex_p99": nearest_rank(ex, 0.99), "ex_max": max(ex),
                "cm_mean": round(sum(cm) / len(cm), 4), "cm_p50": nearest_rank(cm, 0.5), "cm_p95": nearest_rank(cm, 0.95), "cm_p99": nearest_rank(cm, 0.99), "cm_max": max(cm),
                "t1_mean": round(sum(t1) / len(t1), 4),
                "fv_mean": round(sum(fv) / len(fv), 4),
            }
        pos_sum = {k: {"n": len(v), "ex_mean": round(sum(x[0] for x in v) / len(v), 4), "cm_mean": round(sum(x[1] for x in v) / len(v), 4)} for k, v in by_pos.items()}
        ok = (
            int(m.group(2)) == 1000 and int(m.group(5)) == 0 and int(m.group(6)) == 0
            and int(m.group(7)) == 9000 and int(m.group(9)) == 1000 and int(m.group(11)) == 0
            and int(m.group(12)) == 1000 and int(m.group(14)) == 0 and bad_rows == 0
            and st_sum["A"]["n"] == 8000 and st_sum["B"]["n"] == 1000 and st_sum["C"]["n"] == 1000
        )
        if not ok:
            out["all_pass"] = False
        out["configs"][cfg] = {
            "ok": ok, "bad_csv_rows": bad_rows,
            "rounds": int(m.group(2)), "alloc_err": int(m.group(5)), "fifo_err": int(m.group(6)),
            "uaf": f"{m.group(7)}/{m.group(8)}", "gen": f"{m.group(9)}/{m.group(10)}",
            "sram_corrupt": int(m.group(11)), "new_rw_ok": f"{m.group(12)}/{m.group(13)}", "xz": int(m.group(14)),
            "stages": st_sum, "A_by_pos": pos_sum,
        }
    return out


def audit_table_xii_alloc():
    ad = WORK / "03_table_xii" / "alloc"
    out = {"uniform_48cells": {}, "full_exhaustion_12": {}, "real_vs_preset_cap64": {}, "vcds": [], "all_pass": True}
    for cap in [64, 128, 256, 512]:
        out["vcds"].append(check_vcd_valid(ad / f"vcd_V2_W4_fullcpu_cap{cap}_99.vcd"))
    for arch in ["V2_W4_fullcpu", "V1_serial_fullcpu", "V4_hier_g16_fullcpu"]:
        for cap in [64, 128, 256, 512]:
            # Full exhaustion
            fp = ad / f"full_{arch}_cap{cap}.log"
            m = re.search(r"TXII_ALLOC_SUMMARY cfg=\S+ cap=(\d+) total=(\d+) ok=(\d+) err=(\d+) meta_corrupt=(\d+) total_cyc=(\d+) xz=(\d+)", fp.read_text(encoding="utf-8"))
            fok = bool(m and int(m.group(1)) == cap and int(m.group(3)) == 5 and int(m.group(4)) == 0 and int(m.group(5)) == 0 and int(m.group(7)) == 0)
            out["full_exhaustion_12"][f"{arch}|{cap}"] = {"ok": fok, "cap": int(m.group(1)) if m else -1}
            if not fok:
                out["all_pass"] = False
            # Uniform 1,000
            for occ in ["50", "75", "90", "99"]:
                cp = ad / f"formal_u_{arch}_cap{cap}_{occ}.csv"
                rows = list(csv.DictReader(cp.open(encoding="utf-8")))
                ex = [int(r["ex_lat"]) for r in rows]
                cm = [int(r["commit_lat"]) for r in rows]
                gr = [int(r["search_groups"]) for r in rows]
                caps_seen = set(int(r["cap"]) for r in rows)
                nlives = set(int(r["n_live"]) for r in rows)
                ok_all = all(int(r["alloc_ok"]) == 1 and int(r["hat_err"]) == 0 for r in rows)
                cok = (len(rows) == 1000 and caps_seen == {cap} and len(nlives) == 1 and ok_all)
                if not cok:
                    out["all_pass"] = False
                n_live = next(iter(nlives))
                out["uniform_48cells"][f"{arch}|{cap}|{occ}%"] = {
                    "ok": cok, "n": len(rows), "cap": cap, "n_live": n_live, "n_free": cap - n_live,
                    "actual_occ_pct": round(100.0 * n_live / cap, 4),
                    "ex_mean": round(sum(ex) / len(ex), 4), "ex_p99": nearest_rank(ex, 0.99), "ex_max": max(ex),
                    "cm_mean": round(sum(cm) / len(cm), 4), "cm_p99": nearest_rank(cm, 0.99), "cm_max": max(cm),
                    "grp_mean": round(sum(gr) / len(gr), 4),
                }
        # Real-init vs TB-preset on cap=64
        r_rows = list(csv.DictReader((ad / f"real_init_{arch}_cap64.csv").open(encoding="utf-8")))
        diffs = []
        for i, occ in enumerate(["50", "75", "90", "99"]):
            p_rows = list(csv.DictReader((ad / f"contig_{arch}_cap64_{occ}.csv").open(encoding="utf-8")))
            ed = int(r_rows[i]["ex_lat"]) - int(p_rows[0]["ex_lat"])
            cd = int(r_rows[i]["commit_lat"]) - int(p_rows[0]["commit_lat"])
            diffs.append({"occ": f"{occ}%", "ex_diff": ed, "cm_diff": cd})
            if ed != 0 or cd != 0:
                out["all_pass"] = False
        out["real_vs_preset_cap64"][arch] = diffs
    return out


def audit_table_xii_lookup():
    ld = WORK / "03_table_xii" / "lookup"
    out = {"hist_1024": {}, "seeds_10_cold": {}, "seeds_10_warm": {}, "trajs": {}, "total_logs_checked": 0, "all_pass": True}

    def parse_lkp(log_p: Path, exp_cap: int):
        txt = log_p.read_text(encoding="utf-8")
        m = re.search(r"TXII_LKP_SUMMARY\s+(.*)", txt)
        assert m, f"Missing TXII_LKP_SUMMARY in {log_p}"
        kv = {}
        for tok in m.group(1).split():
            k, v = tok.split("=", 1)
            kv[k] = v if k == "cfg" else (float(v) if "." in v else int(v))
        assert kv["pass"] == 1 and kv["xz"] == 0 and kv["faults"] == 0 and kv["cap"] == exp_cap
        out["total_logs_checked"] += 1
        return kv

    for cap in [64, 128, 256, 512]:
        kv = parse_lkp(ld / f"hist_1024_cap{cap}.log", cap)
        recomp_t5 = kv["net_cyc"] / kv["n_ops"]
        out["hist_1024"][str(cap)] = {
            "n_ops": kv["n_ops"], "hits": kv["mc_hits"], "misses": kv["mc_misses"],
            "net_cyc": kv["net_cyc"], "t5_recomp": round(recomp_t5, 10),
            "hit_lat": kv["hit_lat_mean"], "miss_lat": kv["miss_lat_mean"],
            "per_op_mean": kv["per_op_mean"],
        }
        if abs(recomp_t5 - 4.5771484375) > 1e-9 or kv["mc_hits"] != 144 or kv["mc_misses"] != 880:
            out["all_pass"] = False

        for mode, dst in [("cold", "seeds_10_cold"), ("warm", "seeds_10_warm")]:
            tot_net = tot_ops = tot_h = tot_m = 0
            for s in range(10):
                skv = parse_lkp(ld / f"seed{s}_{mode}_cap{cap}.log", cap)
                tot_net += skv["net_cyc"]
                tot_ops += skv["n_ops"]
                tot_h += skv["mc_hits"]
                tot_m += skv["mc_misses"]
            out[dst][str(cap)] = {
                "total_ops": tot_ops, "hits": tot_h, "misses": tot_m,
                "hit_rate_pct": round(100.0 * tot_h / tot_ops, 4),
                "t5_recomp": round(tot_net / tot_ops, 6),
            }

        for tn in ["traj_uniform_random", "traj_sequential", "traj_hotspot_80_20", "traj_zipf_locality"]:
            tkv = parse_lkp(ld / f"{tn}_cap{cap}.log", cap)
            out["trajs"].setdefault(tn, {})[str(cap)] = {
                "hits": tkv["mc_hits"], "misses": tkv["mc_misses"],
                "hit_rate_pct": round(100.0 * tkv["mc_hits"] / tkv["n_ops"], 4),
                "t5_recomp": round(tkv["net_cyc"] / tkv["n_ops"], 6),
                "hit_lat": tkv["hit_lat_mean"], "miss_lat": tkv["miss_lat_mean"],
            }
    return out


def parse_t7_log(log_p: Path):
    txt = log_p.read_text(encoding="utf-8")
    res = {"hist_t4": {}, "hist_t5": {}}
    for line in txt.splitlines():
        if line.startswith("T7_JOINT_SUMMARY"):
            kv = {}
            for tok in line.split()[1:]:
                k, v = tok.split("=", 1)
                kv[k] = int(v, 16) if v.startswith("0x") else (int(v) if re.fullmatch(r"-?\d+", v) else v)
            res["summary"] = kv
        elif line.startswith("T7_FAULT_EVENT"):
            kv = {}
            for tok in line.split()[1:]:
                k, v = tok.split("=", 1)
                kv[k] = int(v, 16) if v.startswith("0x") else (int(v) if re.fullmatch(r"-?\d+", v) else v)
            res["fault"] = kv
        elif line.startswith("HIST_T4 "):
            _, b, c = line.split()
            res["hist_t4"][int(b)] = int(c)
        elif line.startswith("HIST_T5 "):
            _, b, c = line.split()
            res["hist_t5"][int(b)] = int(c)
    return res


def audit_table_vii():
    t7 = WORK / "04_table_vii"
    out = {"faults_3handlers": {}, "formal_p100k": {}, "accel_long": {}, "vcds": [], "all_pass": True}

    # 1. Faults x 3 handlers
    fd = t7 / "faults_3handlers"
    for sc in ["BND", "UAF", "DF", "PROV", "ILLOP", "FLOW", "GEN"]:
        out["vcds"].append(check_vcd_valid(fd / f"{sc}_h2.vcd"))
        out["faults_3handlers"][sc] = {}
        for hm in [0, 1, 2]:
            p = parse_t7_log(fd / f"{sc}_h{hm}.log")
            s, f = p["summary"], p["fault"]
            ok = (s["fw_pass"] == 1 and s["complete"] == s["target"] and s["lost"] == 0 and s["xz"] == 0 and f["entered"] == 1 and f["recovered"] == 1)
            if not ok:
                out["all_pass"] = False
            out["faults_3handlers"][sc][f"h{hm}"] = {
                "ok": ok, "entry_lat": f["entry_lat"], "recov_lat": f["recov_lat"], "alarm_to_entry": f["alarm_to_entry"],
                "hw_code": hex(f["hw_code"]), "hw_mcause": hex(f["hw_mcause"]), "overlap": f["overlap"],
            }

    rows = ["normal_base", "normal_v7", "BND", "UAF", "DF", "PROV", "ILLOP", "FLOW", "GEN", "normal_v3"]

    # 2. Formal PERIOD=100,000 runs
    fdirs = sorted(t7.glob("formal_p100k_n*"))
    if fdirs:
        fdir = fdirs[-1]
        for r in rows:
            lp = fdir / f"{r}.log"
            if not lp.exists():
                continue
            p = parse_t7_log(lp)
            s, f = p["summary"], p["fault"]
            t4, t5 = hist_stats(p["hist_t4"]), hist_stats(p["hist_t5"])
            # Cross-check against raw CSV
            csv_p = fdir / f"{r}.csv"
            c_rows = list(csv.DictReader(csv_p.open(encoding="utf-8")))
            c_t4 = [int(x["lat_t4"]) for x in c_rows]
            c_t5 = [int(x["lat_t5"]) for x in c_rows]
            csv_match = (len(c_t4) == t4["n"] and nearest_rank(c_t4, 0.99) == t4["p99"] and nearest_rank(c_t5, 0.99) == t5["p99"] and max(c_t5) == t5["max"])
            f_ok = True if r.startswith("normal") else (f["entered"] == 1 and f["recovered"] == 1)
            ok = (s["fw_pass"] == 1 and s["complete"] == s["target"] and s["lost"] == 0 and s["xz"] == 0 and csv_match and f_ok)
            if not ok:
                out["all_pass"] = False
            out["formal_p100k"][r] = {"ok": ok, "csv_match": csv_match, "t4": t4, "t5": t5, "fault": f, "total_cyc": s["total_cyc"]}

    # 3. Accelerated continuous long runs
    adirs = sorted(t7.glob("accel_p*"))
    if adirs:
        adir = adirs[-1]
        for r in rows:
            lp = adir / f"{r}.log"
            if not lp.exists():
                continue
            p = parse_t7_log(lp)
            s, f = p["summary"], p["fault"]
            t4, t5 = hist_stats(p["hist_t4"]), hist_stats(p["hist_t5"])
            f_ok = True if r.startswith("normal") else (f["entered"] == 1 and f["recovered"] == 1)
            ok = (s["fw_pass"] == 1 and s["complete"] == s["target"] == t4["n"] == t5["n"] and s["lost"] == 0 and s["dup"] == 0 and s["timeout"] == 0 and s["xz"] == 0 and f_ok)
            if not ok:
                out["all_pass"] = False
            out["accel_long"][r] = {
                "ok": ok, "t4": t4, "t5": t5, "fault": f, "total_cyc": s["total_cyc"],
                "max_t5_id": s["max_t5_id"], "max_t5_pc": hex(s["max_t5_pc"]), "max_t5_flags": hex(s["max_t5_flags"]),
                "bg_iters": s["bg_iters"], "bg_chk": hex(s["bg_chk"]),
            }
    return out


def main():
    git_st = subprocess.run(
        ["git", "-C", r"D:\project\RISCV-63300\三方测试\Repo_Fanglongrui", "status", "--porcelain"],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    pyc_files = list(WORK.rglob("*.pyc")) + [p for p in WORK.rglob("__pycache__") if p.is_dir()]

    report = {
        "repo_fanglongrui_clean": (git_st == ""),
        "repo_fanglongrui_git_status": git_st,
        "pyc_count": len(pyc_files),
        "table_x": audit_table_x(),
        "table_xii_alloc": audit_table_xii_alloc(),
        "table_xii_lookup": audit_table_xii_lookup(),
        "table_vii": audit_table_vii(),
    }
    report["OVERALL_AUDIT_PASS"] = (
        report["repo_fanglongrui_clean"]
        and report["pyc_count"] == 0
        and report["table_x"]["all_pass"]
        and report["table_xii_alloc"]["all_pass"]
        and report["table_xii_lookup"]["all_pass"]
        and report["table_vii"]["all_pass"]
    )
    out_p = AUDIT_DIR / "independent_audit_report.json"
    out_p.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"=== INDEPENDENT READ-ONLY AUDIT COMPLETE ===")
    print(f"  Repo_Fanglongrui clean : {report['repo_fanglongrui_clean']} ('{git_st}')")
    print(f"  PYC_COUNT              : {report['pyc_count']}")
    print(f"  Table X (40,000 ops)   : {report['table_x']['all_pass']}")
    print(f"  Table XII Alloc (48k+) : {report['table_xii_alloc']['all_pass']}")
    print(f"  Table XII Lookup (100) : {report['table_xii_lookup']['all_pass']} ({report['table_xii_lookup']['total_logs_checked']} logs)")
    print(f"  Table VII (Faults+IRQ) : {report['table_vii']['all_pass']} (p100k={len(report['table_vii']['formal_p100k'])} rows, accel={len(report['table_vii']['accel_long'])} rows)")
    print(f"  OVERALL_AUDIT_PASS     : {report['OVERALL_AUDIT_PASS']}")


if __name__ == "__main__":
    main()
