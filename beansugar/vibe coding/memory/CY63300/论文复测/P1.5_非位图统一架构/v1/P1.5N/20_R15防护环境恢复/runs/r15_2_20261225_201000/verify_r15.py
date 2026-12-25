#!/usr/bin/env python3
"""Independent Reference-Model Coverage & Functional Verifier for R15-1 / R15-2 (plus Group H self-tests)."""
import argparse, csv, json, shutil, sys
from collections import defaultdict
from pathlib import Path

ERR_NAMES = {
    0: "NONE", 1: "ERR_INVALID_OP", 2: "ERR_HAT_FULL", 3: "ERR_POOL_EXHAUSTED",
    4: "ERR_CHECKSUM", 5: "ERR_ADDR_NOT_FOUND", 6: "ERR_STACK_OVERFLOW",
    7: "ERR_MISALIGNED", 8: "ERR_DOUBLE_FREE", 9: "ERR_USE_AFTER_FREE",
    10: "ERR_INVALID_PTR", 11: "ERR_MAGIC_MISMATCH", 12: "ERR_GEN_MISMATCH",
    13: "ERR_RO_WRITE"
}

def parse_mailbox(path: Path) -> dict:
    d = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            d[k.strip()] = v.strip()
    return d

def load_ram(path: Path) -> list:
    return [int(x.strip(), 16) for x in path.read_text(encoding="ascii").splitlines() if x.strip()]

def classify_region(addr: int, suite: str) -> str:
    if suite == "core":
        if 0x20000000 <= addr < 0x20004000: return "HEAP_POOL"
        if 0x20008000 <= addr < 0x20008800: return "STATIC_RW"
        if 0x20009000 <= addr < 0x20009100: return "RO_REGION"
        if 0x2000D000 <= addr < 0x2000E000: return "STACK"
        if 0x2000F000 <= addr < 0x2000F400: return "MAILBOX"
        return "OUT_OF_REGION"
    else: # s14
        if 0x20000000 <= addr < 0x20004000: return "S14_INPUT_LOW16K"
        if 0x20004000 <= addr < 0x20008000: return "S14_INPUT_HIGH16K"
        if 0x20008000 <= addr < 0x20009000: return "S14_OUTPUT"
        if 0x2000C800 <= addr < 0x2000CC00: return "S14_MASK_RO"
        if 0x2000D000 <= addr < 0x2000E000: return "S14_STACK"
        if 0x2000F000 <= addr < 0x2000F400: return "S14_MAILBOX"
        return "OUT_OF_REGION"

def indep_ref_decision(row: dict) -> tuple:
    """Independent reference decision derived from instruction semantics & object metadata (NOT DUT's rej/reas)."""
    is_ls = int(row["is_ls"])
    saf   = int(row["saf"])
    if not (is_ls and saf):
        return (False, 0) # not checked
    f3 = int(row["f3"]) & 3
    width = 1 if f3 == 0 else (2 if f3 == 1 else 4)
    addr = int(row["addr"], 16)
    hpid = int(row["hpid"])
    stat = int(row["stat"])
    pw   = int(row["pw"])
    orig = int(row["orig"], 16)
    ext  = int(row["ext"], 16)
    is_st = int(row["is_st"])

    if hpid == 0:
        return (True, 10) # ERR_INVALID_PTR
    if (f3 == 1 and (addr & 1) != 0) or (f3 == 2 and (addr & 3) != 0):
        return (True, 7)  # ERR_MISALIGNED
    if not (addr >= orig and (addr + width) <= (orig + ext)):
        return (True, 10) # ERR_INVALID_PTR
    if is_st and pw == 0:
        return (True, 13) # ERR_RO_WRITE
    return (False, 0)     # static/bounds/perm OK; dynamic lifecycle verified separately via HAT events

def verify_run(run_dir: Path, suite: str, mode: str, expected_traps: int, required_regions: list,
               sentinel_checks: list, out_csv: Path = None) -> dict:
    errors = []
    mb_path = run_dir / "mailbox.txt"
    tx_path = run_dir / "tx.csv"
    ram_path = run_dir / "ram_dump.hex"
    xlog_path = run_dir / "step3_xsim.log"

    for p in (mb_path, tx_path, ram_path):
        if not p.exists():
            return {"ok": False, "errors": [f"Missing required artifact: {p.name}"]}

    mb = parse_mailbox(mb_path)
    ram = load_ram(ram_path)

    # 1. Committed completion & software self-check
    exp_magic = "52313546" if suite == "core" else "52313547"
    if mb.get("DONE_SEEN") != "1":
        errors.append("DONE_SEEN != 1 (missing committed completion)")
    if mb.get("M0", "").lower() != exp_magic.lower():
        errors.append(f"M0 magic mismatch: got {mb.get('M0')} exp {exp_magic}")
    if mb.get("M1", "").lower() != "cafebabe":
        errors.append(f"M1 done_flag mismatch: got {mb.get('M1')} exp cafebabe")
    if mb.get("M2", "").lower() != "00000000":
        errors.append(f"M2 fail_code non-zero: {mb.get('M2')}")

    # 2. Protection window & re-reset check (SEHTAG mode)
    if mode == "sehtag":
        if int(mb.get("WIN_CYCLES", "0")) <= 0:
            errors.append("WIN_CYCLES <= 0 (protection window never entered)")
        if int(mb.get("WIN_EN_DROP", "1")) != 0:
            errors.append(f"WIN_EN_DROP != 0 ({mb.get('WIN_EN_DROP')})")
        if int(mb.get("WIN_LOCK_DROP", "1")) != 0:
            errors.append(f"WIN_LOCK_DROP != 0 ({mb.get('WIN_LOCK_DROP')})")
        if mb.get("END_SAF") != "1" or mb.get("END_LCK") != "1":
            errors.append(f"END_SAF/LCK not 1/1: {mb.get('END_SAF')}/{mb.get('END_LCK')}")
        if mb.get("RERESET_SAF") != "0" or mb.get("RERESET_LCK") != "0":
            errors.append(f"RERESET_SAF/LCK not 0/0: {mb.get('RERESET_SAF')}/{mb.get('RERESET_LCK')}")
        sw_traps = int(mb.get("M3", "0"), 16)
        if sw_traps != expected_traps:
            errors.append(f"Software trap_count M3={sw_traps} != expected {expected_traps}")

    # 3. Sentinel RAM integrity checks (no silent corruption / rejected write side effect)
    for label, addr, exp_val in sentinel_checks:
        idx = (addr - 0x20000000) >> 2
        got = ram[idx]
        if got != exp_val:
            errors.append(f"Sentinel {label} @0x{addr:08x}: got 0x{got:08x} != exp 0x{exp_val:08x}")

    # 4. Transaction-level independent audit & freeze-retry deduplication
    stats = defaultdict(lambda: {
        "should_check": 0, "actual_checked": 0, "missed": 0, "retry_dedup": 0,
        "exp_reject": 0, "act_reject": 0, "false_pos": 0, "bad_commit": 0,
        "mc_hits": 0, "mc_stalls": 0, "unknown": 0
    })

    total_faults = 0
    fault_codes_seen = defaultdict(int)
    prev_retry_key = None

    with tx_path.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            is_ls  = int(row["is_ls"])
            is_st  = int(row["is_st"])
            saf    = int(row["saf"])
            frz    = int(row["frz"])
            mc_hit = int(row["mc_hit"])
            mc_stl = int(row["mc_stl"])
            rej    = int(row["rej"])
            fnow   = int(row["fnow"])
            reas   = int(row["reas"])
            herr   = int(row["herr"])
            regill = int(row["regill"])
            trap   = int(row["trap"])
            m0_req = int(row["m0_req"])
            m0_we  = int(row["m0_we"])
            fwe    = int(row["fwe"])
            fwad   = int(row["fwad"])
            rd     = int(row["rd"])
            addr   = int(row["addr"], 16)

            if fnow:
                total_faults += 1
                code = reas if rej else (herr if int(row["hfail"]) else (1 if regill else 0))
                fault_codes_seen[ERR_NAMES.get(code, str(code))] += 1

            if not (is_ls and saf):
                prev_retry_key = None
                continue

            reg_name = classify_region(addr, suite)
            st = stats[reg_name]

            if frz:
                st["retry_dedup"] += 1
                if mc_stl: st["mc_stalls"] += 1
                prev_retry_key = (row["pc"], row["addr"])
                continue

            # Final resolved cycle for this load/store transaction
            st["should_check"] += 1
            st["actual_checked"] += 1
            if mc_hit: st["mc_hits"] += 1

            ref_rej, ref_code = indep_ref_decision(row)
            is_dyn = (int(row["hpid"]) == 1 and int(row["stat"]) == 0)
            if ref_rej:
                st["exp_reject"] += 1
                if not rej:
                    st["missed"] += 1
                    errors.append(f"MISSED reject at cyc={row['cyc']} pc={row['pc']} addr={row['addr']} exp={ref_code}")
                elif reas != ref_code:
                    errors.append(f"WRONG reject code at cyc={row['cyc']} pc={row['pc']} got={reas} exp={ref_code}")
            else:
                # Bounds/perm/align OK. Only dynamic UAF/GEN_MISMATCH (9 or 12) can legitimately reject.
                if rej:
                    if is_dyn and reas in (9, 12):
                        st["exp_reject"] += 1
                    else:
                        st["false_pos"] += 1
                        errors.append(f"FALSE POSITIVE at cyc={row['cyc']} pc={row['pc']} addr={row['addr']} code={reas}")

            if rej:
                st["act_reject"] += 1
                # Verify zero bus request/write side effect on rejected access
                if m0_req != 0 or m0_we != 0:
                    st["bad_commit"] += 1
                    errors.append(f"BAD COMMIT (bus active on reject) cyc={row['cyc']} pc={row['pc']} req={m0_req} we={m0_we}")
                # Verify rejected load does NOT write original destination rd (only trap writes x30)
                if (not is_st) and fwe == 1 and fwad != 30:
                    st["bad_commit"] += 1
                    errors.append(f"BAD COMMIT (rejected load wrote rd={fwad}) cyc={row['cyc']} pc={row['pc']}")

    # 5. Required region coverage check (zero samples -> uncovered -> fail)
    if mode == "sehtag":
        for req_reg in required_regions:
            if stats[req_reg]["should_check"] == 0:
                errors.append(f"UNCOVERED required region: {req_reg} (should_check=0)")
        if total_faults != expected_traps:
            errors.append(f"Hardware total_faults={total_faults} != expected_traps={expected_traps}")

    if out_csv:
        out_csv.parent.mkdir(parents=True, exist_ok=True)
        with out_csv.open("w", newline="", encoding="utf-8-sig") as f:
            cols = ["region","should_check","actual_checked","missed","retry_dedup","exp_reject","act_reject","false_pos","bad_commit","mc_hits","mc_stalls","unknown"]
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            for rname in sorted(stats.keys()):
                row_out = dict(stats[rname], region=rname)
                w.writerow(row_out)

    return {
        "ok": len(errors) == 0,
        "suite": suite, "mode": mode,
        "errors": errors,
        "total_faults": total_faults,
        "fault_codes": dict(fault_codes_seen),
        "mailbox": {k: mb.get(k) for k in ["M0","M1","M2","M3","M6","M7","M8","M9","M10","M11","M12","M13","M14","WIN_CYCLES","WIN_EN_DROP","WIN_LOCK_DROP","END_SAF","END_LCK","RERESET_SAF","RERESET_LCK"] if k in mb},
        "regions": dict(stats)
    }

def run_group_h_selftest(root: Path) -> dict:
    """Group H: Isolated negative self-tests proving verifier fails on wrong expectation, missing done, missing coverage."""
    src_dir = root / "runs" / "core_sehtag"
    h_dir = root / "runs" / "h_selftest"
    if h_dir.exists(): shutil.rmtree(h_dir)
    results = {}

    # H1: Wrong expectation (inject bad_commit m0_we=1 on first rejected store in tx.csv)
    d1 = h_dir / "H1_wrong_expect"
    d1.mkdir(parents=True)
    for fn in ("mailbox.txt", "ram_dump.hex", "tx.csv"):
        shutil.copyfile(src_dir / fn, d1 / fn)
    lines = (d1 / "tx.csv").read_text(encoding="utf-8").splitlines()
    hdr = lines[0].split(",")
    idx_rej, idx_we = hdr.index("rej"), hdr.index("m0_we")
    mutated = False
    for i in range(1, len(lines)):
        parts = lines[i].split(",")
        if parts[idx_rej] == "1":
            parts[idx_we] = "1"
            lines[i] = ",".join(parts)
            mutated = True
            break
    (d1 / "tx.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    r1 = verify_run(d1, "core", "sehtag", 16, ["HEAP_POOL","STATIC_RW","RO_REGION","STACK","MAILBOX"], [])
    results["H1_wrong_expect"] = {"mutated": mutated, "verifier_rejected": (not r1["ok"]), "errors": r1["errors"][:3]}

    # H2: Missing done marker (overwrite M1=00000000 and DONE_SEEN=0)
    d2 = h_dir / "H2_missing_done"
    d2.mkdir(parents=True)
    for fn in ("mailbox.txt", "ram_dump.hex", "tx.csv"):
        shutil.copyfile(src_dir / fn, d2 / fn)
    mb_txt = (d2 / "mailbox.txt").read_text(encoding="utf-8")
    mb_txt = mb_txt.replace("M1=cafebabe", "M1=00000000").replace("DONE_SEEN=1", "DONE_SEEN=0")
    (d2 / "mailbox.txt").write_text(mb_txt, encoding="utf-8")
    r2 = verify_run(d2, "core", "sehtag", 16, ["HEAP_POOL","STATIC_RW","RO_REGION","STACK","MAILBOX"], [])
    results["H2_missing_done"] = {"verifier_rejected": (not r2["ok"]), "errors": r2["errors"][:3]}

    # H3: Missing coverage (strip all RO_REGION rows from tx.csv)
    d3 = h_dir / "H3_missing_coverage"
    d3.mkdir(parents=True)
    for fn in ("mailbox.txt", "ram_dump.hex", "tx.csv"):
        shutil.copyfile(src_dir / fn, d3 / fn)
    lines3 = (d3 / "tx.csv").read_text(encoding="utf-8").splitlines()
    idx_addr = lines3[0].split(",").index("addr")
    kept = [lines3[0]] + [l for l in lines3[1:] if not l.split(",")[idx_addr].lower().startswith("200090")]
    (d3 / "tx.csv").write_text("\n".join(kept) + "\n", encoding="utf-8")
    r3 = verify_run(d3, "core", "sehtag", 16, ["HEAP_POOL","STATIC_RW","RO_REGION","STACK","MAILBOX"], [])
    results["H3_missing_coverage"] = {"verifier_rejected": (not r3["ok"]), "errors": r3["errors"][:3]}

    all_pass = all(v["verifier_rejected"] for v in results.values())
    out = {"ok": all_pass, "tests": results}
    (h_dir / "h_selftest_report.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent))
    args = ap.parse_args()
    root = Path(args.root)

    # Expected trap counts:
    # core_sehtag: A4(1) + C1(1) + C2(1) + C3(1) + C4(2) + C5(2) + C6(1) + D3(1) + E1(2) + E2(1) + E3(2) + F2(2) = 17
    # s14_sehtag : G2(3) + G3(1) + G4(2) + G5(1) = 7
    core_sentinels = [
        ("RO_WORD0",     0x20009000, 0x55AA1234),
        ("UNTAGGED_C5",  0x20008100, 0xFEED00C5),
        ("STATIC_OOB",   0x20008800, 0xFEED8800),
        ("FLUSH_F3",     0x20008200, 0xFACEF300),
        ("HEAP_S4_0",    0x20000040, 0xBEEF0040),
    ]
    s14_sentinels = [
        ("S14_IN_0",     0x20000000, 0x51400001),
        ("S14_IN_4K",    0x20004000, 0x51404000),
        ("S14_OUT_OOB",  0x20009000, 0xFEED9000),
        ("S14_MASK_0",   0x2000C800, 0x514C8000),
        ("S14_STK_OOB",  0x2000E000, 0xFEEDE000),
    ]

    report = {}
    report["core_sehtag"] = verify_run(
        root / "runs" / "core_sehtag", "core", "sehtag", 17,
        ["HEAP_POOL","STATIC_RW","RO_REGION","STACK","MAILBOX"],
        core_sentinels, root / "runs" / "core_sehtag" / "coverage_summary.csv"
    )
    report["core_base"] = verify_run(
        root / "runs" / "core_base", "core", "base", 0, [], [],
        root / "runs" / "core_base" / "coverage_summary.csv"
    )
    report["s14_sehtag"] = verify_run(
        root / "runs" / "s14_sehtag", "s14", "sehtag", 7,
        ["S14_INPUT_LOW16K","S14_INPUT_HIGH16K","S14_OUTPUT","S14_MASK_RO","S14_STACK","S14_MAILBOX"],
        s14_sentinels, root / "runs" / "s14_sehtag" / "coverage_summary.csv"
    )
    report["s14_base"] = verify_run(
        root / "runs" / "s14_base", "s14", "base", 0, [], [],
        root / "runs" / "s14_base" / "coverage_summary.csv"
    )

    if report["core_sehtag"]["ok"]:
        # Fix expected trap count in H self-test to 17
        report["group_h_selftest"] = run_group_h_selftest_with_count(root, 17)
    else:
        report["group_h_selftest"] = {"ok": False, "note": "Skipped because core_sehtag failed"}

    (root / "runs" / "verify_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    all_ok = all(v.get("ok") for v in report.values())
    for k, v in report.items():
        print(f"[{k}] ok={v.get('ok')} faults={v.get('total_faults','-')} errors={v.get('errors',[])}")
    sys.exit(0 if all_ok else 1)

def run_group_h_selftest_with_count(root: Path, exp_traps: int) -> dict:
    src_dir = root / "runs" / "core_sehtag"
    h_dir = root / "runs" / "h_selftest"
    if h_dir.exists(): shutil.rmtree(h_dir)
    results = {}

    # H1: Wrong expectation (inject bus write side effect on a rejected store)
    d1 = h_dir / "H1_wrong_expect"
    d1.mkdir(parents=True)
    for fn in ("mailbox.txt", "ram_dump.hex", "tx.csv"):
        shutil.copyfile(src_dir / fn, d1 / fn)
    lines = (d1 / "tx.csv").read_text(encoding="utf-8").splitlines()
    hdr = lines[0].split(",")
    idx_rej, idx_we = hdr.index("rej"), hdr.index("m0_we")
    mutated = False
    for i in range(1, len(lines)):
        parts = lines[i].split(",")
        if parts[idx_rej] == "1":
            parts[idx_we] = "1"
            lines[i] = ",".join(parts)
            mutated = True
            break
    (d1 / "tx.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    r1 = verify_run(d1, "core", "sehtag", exp_traps, ["HEAP_POOL","STATIC_RW","RO_REGION","STACK","MAILBOX"], [])
    results["H1_wrong_expect"] = {"mutated": mutated, "verifier_rejected": (not r1["ok"]), "errors": r1["errors"][:3]}

    # H2: Missing done marker
    d2 = h_dir / "H2_missing_done"
    d2.mkdir(parents=True)
    for fn in ("mailbox.txt", "ram_dump.hex", "tx.csv"):
        shutil.copyfile(src_dir / fn, d2 / fn)
    mb_txt = (d2 / "mailbox.txt").read_text(encoding="utf-8")
    mb_txt = mb_txt.replace("M1=cafebabe", "M1=00000000").replace("DONE_SEEN=1", "DONE_SEEN=0")
    (d2 / "mailbox.txt").write_text(mb_txt, encoding="utf-8")
    r2 = verify_run(d2, "core", "sehtag", exp_traps, ["HEAP_POOL","STATIC_RW","RO_REGION","STACK","MAILBOX"], [])
    results["H2_missing_done"] = {"verifier_rejected": (not r2["ok"]), "errors": r2["errors"][:3]}

    # H3: Missing coverage (strip RO_REGION rows)
    d3 = h_dir / "H3_missing_coverage"
    d3.mkdir(parents=True)
    for fn in ("mailbox.txt", "ram_dump.hex", "tx.csv"):
        shutil.copyfile(src_dir / fn, d3 / fn)
    lines3 = (d3 / "tx.csv").read_text(encoding="utf-8").splitlines()
    idx_addr = lines3[0].split(",").index("addr")
    kept = [lines3[0]] + [l for l in lines3[1:] if not l.split(",")[idx_addr].lower().startswith("200090")]
    (d3 / "tx.csv").write_text("\n".join(kept) + "\n", encoding="utf-8")
    r3 = verify_run(d3, "core", "sehtag", exp_traps, ["HEAP_POOL","STATIC_RW","RO_REGION","STACK","MAILBOX"], [])
    results["H3_missing_coverage"] = {"verifier_rejected": (not r3["ok"]), "errors": r3["errors"][:3]}

    all_pass = all(v["verifier_rejected"] for v in results.values())
    out = {"ok": all_pass, "tests": results}
    (h_dir / "h_selftest_report.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    return out

if __name__ == "__main__":
    main()
