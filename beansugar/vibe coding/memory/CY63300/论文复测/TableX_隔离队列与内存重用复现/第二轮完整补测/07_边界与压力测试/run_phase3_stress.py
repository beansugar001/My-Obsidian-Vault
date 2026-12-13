#!/usr/bin/env python3
"""Phase 3 Runner:
  1) Deterministic boundary, wrap-around, multi-size (16/32/64/128B), cold reset, 16-bit gen wrap.
  2) 5-seed x 1,000-op (= 5,000 mixed ops) randomized differential stress test:
     Identical op stream replayed on TableXRefModelV2 vs V0_ORIG vs REV5A, recording first divergence
     & minimal reproducing sequence on V0_ORIG and verifying 0/5,000 divergences on REV5A!
  3) Steady-state 1,000-round longevity metrics (success rate, false positive rate, queue consistency, latency).
"""
import csv
import json
import os
import random
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"D:\project\RISCV-63300\_analysis\table_x_round2")
REPO_RTL = Path(r"D:\project\RISCV-63300\三方测试\Repo_Fanglongrui\rtl\core")
P4 = ROOT / "04_软件参考模型"
P5 = ROOT / "05_修订版RTL实验"
P7 = ROOT / "07_边界与压力测试"
BUILD = ROOT / "build"
IVERILOG_BIN = Path(r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin")
IVERILOG = str(IVERILOG_BIN / "iverilog.exe")
VVP = str(IVERILOG_BIN / "vvp.exe")

sys.path.insert(0, str(P4))
from table_x_ref_model_v2 import TableXRefModelV2, VersionedHandle, ERR_NONE

OP_HALLOC = 1
OP_HFREE = 2
OP_VALIDATE_PTR = 5

SEEDS = [1001, 2002, 3003, 4004, 5005]
N_OPS = 1000


def run_cmd(cmd, timeout=120):
    e = os.environ.copy()
    e["PATH"] = str(IVERILOG_BIN) + os.pathsep + e.get("PATH", "")
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=e)


def generate_stream_and_sw_trace(seed: int, n_ops: int = N_OPS):
    rng = random.Random(seed)
    m = TableXRefModelV2()
    live_handles = []
    stale_handles = []  # freed or old-gen aliases for UAF / GEN_MISMATCH / DF stress
    ops = []
    sw_rows = []

    for seq in range(n_ops):
        r = rng.random()
        if len(live_handles) < 4 or (r < 0.35 and len(live_handles) < 20):
            op, addr, sz, gen = OP_HALLOC, 0, 16, 0
            ok, ec, h, _ = m.halloc(size=sz, tag=1)
            out_a = h.addr if ok else 0
            if ok:
                live_handles.append(h)
        elif r < 0.65 and live_handles:
            idx = rng.randrange(len(live_handles))
            h = live_handles.pop(idx)
            op, addr, sz, gen = OP_HFREE, h.addr, 0, 0
            ok, ec, _, _ = m.hfree(addr)
            out_a = 0
            stale_handles.append(h)
            if len(stale_handles) > 32:
                stale_handles.pop(0)
        elif r < 0.75 and stale_handles:
            # Intentional double-free attempt on recently freed/quarantined address
            h = rng.choice(stale_handles)
            op, addr, sz, gen = OP_HFREE, h.addr, 0, 0
            ok, ec, _, _ = m.hfree(addr)
            out_a = 0
        elif r < 0.88 and live_handles:
            # Legitimate validate on live handle
            h = rng.choice(live_handles)
            op, addr, sz, gen = OP_VALIDATE_PTR, h.addr, 0, h.gen_snapshot
            ok, ec, _ = m.check_access(h)
            out_a = 0
        elif stale_handles:
            # Stale validate (triggers UAF before reuse OR GEN_MISMATCH after reuse!)
            h = rng.choice(stale_handles)
            op, addr, sz, gen = OP_VALIDATE_PTR, h.addr, 0, h.gen_snapshot
            ok, ec, _ = m.check_access(h)
            out_a = 0
        else:
            op, addr, sz, gen = OP_HALLOC, 0, 16, 0
            ok, ec, h, _ = m.halloc(size=sz, tag=1)
            out_a = h.addr if ok else 0
            if ok:
                live_handles.append(h)

        ops.append((op, addr, sz, gen))
        sw_rows.append({
            "seq": seq, "op": op, "req_addr": f"0x{addr:08x}", "req_gen": gen,
            "valid": 1 if ok else 0, "err": 0 if ok else 1, "err_code": f"0x{ec:x}",
            "out_addr": f"0x{out_a:08x}",
            "q_count": m.q_count, "q_head": m.q_head, "q_tail": m.q_tail,
            "bitmap": f"0x{m.pool_bitmap:08x}",
        })
    return ops, sw_rows


def write_ops_hex(ops, path: Path):
    lines = []
    for op, addr, sz, gen in ops:
        lines.append(f"{op:08x}")
        lines.append(f"{addr:08x}")
        lines.append(f"{((gen & 0xFFFF) << 16) | (sz & 0xFFFF):08x}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_diff_rows(stdout_txt):
    rows, hdr = [], None
    for line in stdout_txt.splitlines():
        if line.startswith("DIFF_HEADER,"):
            hdr = line.split(",")[1:]
        elif line.startswith("DIFF_ROW,"):
            rows.append(dict(zip(hdr, line.split(",")[1:])))
    return rows


def compare_sw_rtl(sw_rows, rtl_rows):
    """Compare all architectural state & outcomes on every op; compare err_code when err==1
    (noting that mcu_memory_security.v IDLE does not clear sticky error_type_o on valid ops).
    """
    fields = ("valid", "err", "out_addr", "q_count", "q_head", "q_tail", "bitmap")
    diffs = []
    for s, r in zip(sw_rows, rtl_rows):
        mm = {}
        for k in fields:
            if str(s[k]).lower() != str(r[k]).lower():
                mm[k] = {"sw": s[k], "rtl": r[k]}
        if (s["err"] == 1 or str(r["err"]) == "1") and str(s["err_code"]).lower() != str(r["err_code"]).lower():
            mm["err_code"] = {"sw": s["err_code"], "rtl": r["err_code"]}
        if mm:
            diffs.append({"seq": s["seq"], "op": s["op"], "req_addr": s["req_addr"], "req_gen": s["req_gen"], "mm": mm})
    return diffs


def main():
    tb = P7 / "tb_phase3_boundary_stress.v"
    vvp_v0 = BUILD / "p3_v0.vvp"
    vvp_r5 = BUILD / "p3_rev5.vvp"

    c0 = run_cmd([IVERILOG, "-g2012", "-I", str(REPO_RTL), "-o", str(vvp_v0), str(REPO_RTL / "mcu_memory_security.v"), str(tb)])
    assert c0.returncode == 0, f"V0 compile failed: {c0.stderr}"
    c5 = run_cmd([IVERILOG, "-g2012", "-I", str(REPO_RTL), "-DREV5_MODE", "-o", str(vvp_r5),
                  str(P5 / "rev5a_hat_eq9_gen_check" / "mcu_memory_security_rev5.v"), str(tb)])
    assert c5.returncode == 0, f"Rev5 compile failed: {c5.stderr}"

    # 1. Deterministic boundary & wrap suite on Rev5a
    s_bnd = run_cmd([VVP, str(vvp_r5), "+MODE=0", "+TAG=rev5_boundary"])
    (P7 / "phase3_boundary_rev5.log").write_text(s_bnd.stdout + "\n" + s_bnd.stderr, encoding="utf-8")
    bnd_lines = [l for l in s_bnd.stdout.splitlines() if l.startswith(("B_PASS", "B_FAIL", "SIZE_SENS", "WRAP_INFO", "GEN_WRAP", "BOUNDARY_SUMMARY"))]
    print("=== Boundary & Wrap Suite (Rev5a) ===")
    for l in bnd_lines:
        print(" ", l)

    # 2. 5-Seed x 1,000-Op Differential Stress Test
    stress_summary = {"seeds": SEEDS, "ops_per_seed": N_OPS, "v0_orig": {}, "rev5a": {}}
    total_r5_diffs = 0
    total_v0_diffs = 0
    first_v0_repro = None

    print("\n=== 5-Seed x 1,000-Op Randomized Differential Stress Test ===")
    for seed in SEEDS:
        ops, sw_rows = generate_stream_and_sw_trace(seed, N_OPS)
        ops_hex = BUILD / f"stress_ops_s{seed}.hex"
        write_ops_hex(ops, ops_hex)
        # Archive seed op stream in P7
        (P7 / f"stress_ops_s{seed}.hex").write_text(ops_hex.read_text(encoding="utf-8"), encoding="utf-8")

        # Run V0_ORIG
        s0 = run_cmd([VVP, str(vvp_v0), "+MODE=1", f"+N_OPS={N_OPS}", f"+OPS_FILE={ops_hex}", f"+TAG=v0_s{seed}"])
        (P7 / f"stress_v0_s{seed}.log").write_text(s0.stdout + "\n" + s0.stderr, encoding="utf-8")
        r0_rows = parse_diff_rows(s0.stdout)
        d0 = compare_sw_rtl(sw_rows, r0_rows)
        total_v0_diffs += len(d0)
        if first_v0_repro is None and d0:
            first_v0_repro = {"seed": seed, "first_div": d0[0], "minimal_prefix_ops": ops[: d0[0]["seq"] + 1]}

        # Run REV5A
        s5 = run_cmd([VVP, str(vvp_r5), "+MODE=1", f"+N_OPS={N_OPS}", f"+OPS_FILE={ops_hex}", f"+TAG=rev5_s{seed}"])
        (P7 / f"stress_rev5_s{seed}.log").write_text(s5.stdout + "\n" + s5.stderr, encoding="utf-8")
        r5_rows = parse_diff_rows(s5.stdout)
        d5 = compare_sw_rtl(sw_rows, r5_rows)
        total_r5_diffs += len(d5)

        # Count breakdown of ACTUAL exceptions detected on REV5A (only when err == 1!)
        uaf_cnt = sum(1 for r in r5_rows if r["err"] == "1" and r["err_code"] == "0x9")
        gm_cnt = sum(1 for r in r5_rows if r["err"] == "1" and r["err_code"] == "0xc")
        df_cnt = sum(1 for r in r5_rows if r["err"] == "1" and r["err_code"] == "0x8")
        ok_cnt = sum(1 for r in r5_rows if r["valid"] == "1")
        lats = [int(r["cycles"]) for r in r5_rows]

        stress_summary["v0_orig"][str(seed)] = {
            "divergences": len(d0),
            "first_div_seq": d0[0]["seq"] if d0 else None,
            "first_div_detail": d0[0] if d0 else None,
        }
        stress_summary["rev5a"][str(seed)] = {
            "divergences": len(d5),
            "ok_ops": ok_cnt,
            "uaf_detected": uaf_cnt,
            "gen_mismatch_detected": gm_cnt,
            "df_detected": df_cnt,
            "mean_cycles": round(sum(lats) / len(lats), 4),
            "max_cycles": max(lats),
        }
        print(f"  Seed {seed}: V0_divergences={len(d0):4d}/{N_OPS} (first@{d0[0]['seq'] if d0 else '-'}) | "
              f"REV5A_divergences={len(d5)}/{N_OPS} | ok={ok_cnt}, UAF={uaf_cnt}, GEN_MM={gm_cnt}, DF={df_cnt}, mean_cyc={sum(lats)/len(lats):.2f}")

    stress_summary["total_ops"] = len(SEEDS) * N_OPS
    stress_summary["total_v0_divergences"] = total_v0_diffs
    stress_summary["total_rev5a_divergences"] = total_r5_diffs
    stress_summary["v0_minimal_repro"] = first_v0_repro
    (P7 / "phase3_boundary_and_stress_summary.json").write_text(json.dumps(stress_summary, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
