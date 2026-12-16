"""Ready-to-run resumable script to extend any Table VII row at paper-exact PERIOD=100,000, JITTER=0.

Example usage:
  D:\python\python.exe -B resume_t7_formal_p100k.py --rows normal_base normal_v7 --irqs 1000 --workers 2
  D:\python\python.exe -B resume_t7_formal_p100k.py --rows BND UAF DF PROV ILLOP FLOW GEN --irqs 500 --workers 7

Note: Because Icarus Verilog v12 does not support full mid-run simulator state snapshots,
each scene executes as one single continuous Full-CPU run without resetting CPU, MetaCache,
HAT, or timer state (per Section 5.4). Full 100,000 IRQs at PERIOD=100,000 (10^10 cycles/scene)
requires ~12.9-15.1 days per scene on Icarus Verilog (~7.7-9.0 kcps) or a compiled Verilator build.
"""
import argparse
import concurrent.futures as cf
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_table7_long_9rows import BUILD, ROW_SPECS, T7, run_row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", nargs="+", default=[r[0] for r in ROW_SPECS[:9]])
    ap.add_argument("--irqs", type=int, default=100)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--save-csv", action="store_true")
    args = ap.parse_args()

    manifest = json.loads((BUILD / "fw_manifest.json").read_text(encoding="utf-8"))
    out_dir = T7 / f"formal_p100k_n{args.irqs}"
    out_dir.mkdir(parents=True, exist_ok=True)
    selected = [spec for spec in ROW_SPECS if spec[0] in set(args.rows)]
    print(f"Launching {len(selected)} continuous PERIOD=100,000 runs (N={args.irqs} IRQs = {args.irqs*100000:,} cycles/row) -> {out_dir}")

    results = {}
    with cf.ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {
            ex.submit(run_row, rn, vvp, manifest[fk], cfg, seed + 20000, args.irqs, max(2, args.irqs // 10), 100000, 0, out_dir, args.save_csv): rn
            for (rn, vvp, fk, cfg, seed) in selected
        }
        for fut in cf.as_completed(futs):
            rn = futs[fut]
            r = fut.result()
            results[rn] = r
            t4, t5 = r["t4_stats"], r["t5_stats"]
            print(f"  [DONE {rn:12s}] n={t4['n']} T4(mean={t4['mean']},p99={t4['p99']},max={t4['max']}) T5(mean={t5['mean']},p99={t5['p99']},max={t5['max']}) dt={r['elapsed_s']}s")
    (out_dir / "summary.json").write_text(json.dumps(results, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
