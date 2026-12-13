import csv
import json
import math
from collections import Counter
from pathlib import Path

ROOT = Path(r"D:\project\RISCV-63300\_analysis\table7_interrupt_repro")


def nearest_rank(s, q):
    n = len(s)
    idx = max(0, min(n - 1, math.ceil(q * n) - 1))
    return s[idx]


def linear_pct(s, q):
    n = len(s)
    pos = q * (n - 1)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return float(s[lo])
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def summarize(vals):
    s = sorted(vals)
    n = len(s)
    mean = sum(s) / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in s) / n)
    return {
        "n": n,
        "min": s[0],
        "mean": round(mean, 4),
        "median": linear_pct(s, 0.5),
        "std": round(sd, 4),
        "p50": nearest_rank(s, 0.50),
        "p90": nearest_rank(s, 0.90),
        "p95": nearest_rank(s, 0.95),
        "p99": nearest_rank(s, 0.99),
        "p99_9": nearest_rank(s, 0.999),
        "max": s[-1],
        "hist": dict(sorted(Counter(s).items())),
    }


def main():
    metrics = [
        ("accept_t0_t1", "t1"),
        ("assert_t0_t2", "t2"),
        ("fetch_t0_t3", "t3"),
        ("ex_entry_t0_t4", "t4"),
        ("first_exec_t0_t5e", "t5_exec"),
        ("body_entry_t0_t5b", "t5_body"),
        ("isr_mret_t0_t6m", "t6_mret"),
        ("isr_resume_t0_t6r", "t6_resume"),
    ]
    out = {}
    for cfg in ("base", "sehtag_v3", "sehtag_v7"):
        rows = []
        per_batch = []
        for b in range(10):
            b_rows = []
            with (ROOT / "data/formal_100k" / f"{cfg}_b{b:02d}.csv").open() as f:
                for r in csv.DictReader(f):
                    r["batch"] = b
                    b_rows.append(r)
                    rows.append(r)
            b_t4 = [int(r["t4"]) - int(r["t0"]) for r in b_rows]
            b_t5b = [int(r["t5_body"]) - int(r["t0"]) for r in b_rows]
            s4 = summarize(b_t4)
            s5 = summarize(b_t5b)
            per_batch.append({
                "batch": b,
                "n": len(b_rows),
                "t4_mean": s4["mean"], "t4_p99": s4["p99"], "t4_max": s4["max"],
                "t5b_mean": s5["mean"], "t5b_p99": s5["p99"], "t5b_max": s5["max"],
            })

        cfg_stats = {"n": len(rows), "metrics": {}, "per_batch": per_batch}
        print(f"\n=== FORMAL 100K: {cfg} (N={len(rows)}) ===")
        for key, col in metrics:
            d = [int(r[col]) - int(r["t0"]) for r in rows]
            st = summarize(d)
            cfg_stats["metrics"][key] = st
            print(f"  {key:18s}: min={st['min']:2d} mean={st['mean']:7.3f} sd={st['std']:6.3f} "
                  f"p50={st['p50']:2d} p90={st['p90']:2d} p95={st['p95']:2d} p99={st['p99']:2d} p99.9={st['p99_9']:2d} max={st['max']:2d}")

        # Derived intervals: handler total (T6_mret - T4), return overhead (T6_resume - T6_mret), prologue (T5_body - T4)
        for key, a, b in [
            ("prologue_t4_t5b", "t5_body", "t4"),
            ("handler_t4_t6m", "t6_mret", "t4"),
            ("return_t6m_t6r", "t6_resume", "t6_mret"),
            ("entry_t1_t4", "t4", "t1"),
        ]:
            d = [int(r[a]) - int(r[b]) for r in rows]
            cfg_stats["metrics"][key] = summarize(d)

        # Max latency sample & T0 state breakdown
        mx = max(rows, key=lambda r: (int(r["t4"]) - int(r["t0"]), int(r["t5_body"]) - int(r["t0"])))
        t0_states = Counter(
            (int(r["t0_freeze"]), int(r["t0_life"]), int(r["t0_mcstall"]), int(r["t0_rib"]), int(r["t0_jump"]))
            for r in rows
        )
        cfg_stats["max_sample"] = {
            "batch": mx["batch"],
            "irq_id": int(mx["irq_id"]),
            "t0": int(mx["t0"]),
            "t1": int(mx["t1"]),
            "t4": int(mx["t4"]),
            "t5_body": int(mx["t5_body"]),
            "t6_resume": int(mx["t6_resume"]),
            "lat_t0_t4": int(mx["t4"]) - int(mx["t0"]),
            "lat_t0_t5b": int(mx["t5_body"]) - int(mx["t0"]),
            "t0_freeze": int(mx["t0_freeze"]),
            "t0_life": int(mx["t0_life"]),
            "t0_mcstall": int(mx["t0_mcstall"]),
            "t0_rib": int(mx["t0_rib"]),
            "t0_jump": int(mx["t0_jump"]),
            "t0_pc": mx["t0_pc"],
            "t0_inst": mx["t0_inst"],
            "mepc": mx["mepc"],
        }
        cfg_stats["t0_freeze_rate"] = round(sum(int(r["t0_freeze"]) for r in rows) / len(rows), 5)
        cfg_stats["t0_life_rate"] = round(sum(int(r["t0_life"]) for r in rows) / len(rows), 5)
        cfg_stats["t0_mcstall_rate"] = round(sum(int(r["t0_mcstall"]) for r in rows) / len(rows), 5)
        cfg_stats["t0_jump_rate"] = round(sum(int(r["t0_jump"]) for r in rows) / len(rows), 5)
        cfg_stats["t0_rib_rate"] = round(sum(int(r["t0_rib"]) for r in rows) / len(rows), 5)
        print(f"  MAX sample: batch={mx['batch']} irq_id={mx['irq_id']} T0->T4={cfg_stats['max_sample']['lat_t0_t4']} "
              f"T0->T5b={cfg_stats['max_sample']['lat_t0_t5b']} frz={mx['t0_freeze']} life={mx['t0_life']} "
              f"mcs={mx['t0_mcstall']} rib={mx['t0_rib']} jmp={mx['t0_jump']} pc=0x{mx['t0_pc']} inst=0x{mx['t0_inst']}")
        print(f"  T0 rates: freeze={cfg_stats['t0_freeze_rate']:.2%}, life={cfg_stats['t0_life_rate']:.2%}, "
              f"mcstall={cfg_stats['t0_mcstall_rate']:.2%}, rib={cfg_stats['t0_rib_rate']:.2%}, jump={cfg_stats['t0_jump_rate']:.2%}")
        out[cfg] = cfg_stats

    # Also summarize controls (fixed p211 & paper p100k)
    controls = {}
    for tag in ("ctrl_fixed_p211", "ctrl_paper_p100k"):
        controls[tag] = {}
        print(f"\n=== CONTROL: {tag} ===")
        for cfg in ("base", "sehtag_v3", "sehtag_v7"):
            p = ROOT / "data" / tag / f"{cfg}_b00.csv"
            rows = list(csv.DictReader(p.open()))
            s4 = summarize([int(r["t4"]) - int(r["t0"]) for r in rows])
            s5 = summarize([int(r["t5_body"]) - int(r["t0"]) for r in rows])
            controls[tag][cfg] = {"n": len(rows), "ex_entry_t0_t4": s4, "body_entry_t0_t5b": s5}
            print(f"  {cfg:9s} (N={len(rows):4d}): T0->T4 min={s4['min']} mean={s4['mean']:.2f} p99={s4['p99']} max={s4['max']} | "
                  f"T0->T5b min={s5['min']} mean={s5['mean']:.2f} p99={s5['p99']} max={s5['max']}")
    out["controls"] = controls
    (ROOT / "data/stage2_stats.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("\n[OK] Saved data/stage2_stats.json")


if __name__ == "__main__":
    main()
