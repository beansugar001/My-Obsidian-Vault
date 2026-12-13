import csv
import json
import math
from collections import Counter
from pathlib import Path

ROOT = Path(r"D:\project\RISCV-63300\_analysis\table7_interrupt_repro")

WORKLOADS = [
    (1, "s1_idle_loop",             "1. 空闲/简单轮询循环"),
    (2, "s2_int_alu",               "2. 普通整数运算"),
    (3, "s3_mem_rw",                "3. 连续内存读写"),
    (4, "s4_freq_halloc_hfree",     "4. 频繁内存分配与释放"),
    (5, "s5_metacache_hit",         "5. MetaCache 命中访问"),
    (6, "s6_metacache_miss",        "6. MetaCache 未命中访问"),
    (7, "s7_hat_active_contention", "7. HAT 合法内存管理争用"),
    (8, "s8_mul_loop",              "8. 普通乘法运算 (RV32M)"),
    (9, "s9_mixed_workload",        "9. 混合计算工作负载"),
]


def nearest_rank(s, q):
    n = len(s)
    idx = max(0, min(n - 1, math.ceil(q * n) - 1))
    return s[idx]


def summarize(vals):
    s = sorted(vals)
    n = len(s)
    mean = sum(s) / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in s) / n)
    return {
        "n": n,
        "min": s[0],
        "mean": round(mean, 3),
        "median": nearest_rank(s, 0.50),
        "std": round(sd, 3),
        "p90": nearest_rank(s, 0.90),
        "p95": nearest_rank(s, 0.95),
        "p99": nearest_rank(s, 0.99),
        "p99_9": nearest_rank(s, 0.999),
        "max": s[-1],
    }


def analyze_stage3():
    out = {}
    print("=== STAGE 3: 9 SINGLE-VARIABLE WORKLOADS (N=2000 each) ===")
    hdr = f"{'Workload':26s} | {'CFG':9s} | {'T0->T4 mean/p99/max':19s} | {'T0->T5b mean/p99/max':20s} | {'frz%':6s} {'life%':6s} {'mcs%':6s} {'jmp%':6s}"
    print(hdr)
    print("-" * len(hdr))
    for wl_id, slug, cn in WORKLOADS:
        out[slug] = {"wl_id": wl_id, "cn": cn, "cfgs": {}}
        for cfg in ("base", "sehtag_v3", "sehtag_v7"):
            p = ROOT / "data/stage3_workloads" / f"{slug}_{cfg}.csv"
            rows = list(csv.DictReader(p.open()))
            s4 = summarize([int(r["t4"]) - int(r["t0"]) for r in rows])
            s5 = summarize([int(r["t5_body"]) - int(r["t0"]) for r in rows])
            s6 = summarize([int(r["t6_resume"]) - int(r["t0"]) for r in rows])
            frz = 100.0 * sum(int(r["t0_freeze"]) for r in rows) / len(rows)
            lif = 100.0 * sum(int(r["t0_life"]) for r in rows) / len(rows)
            mcs = 100.0 * sum(int(r["t0_mcstall"]) for r in rows) / len(rows)
            jmp = 100.0 * sum(int(r["t0_jump"]) for r in rows) / len(rows)
            out[slug]["cfgs"][cfg] = {
                "t0_t4": s4, "t0_t5b": s5, "t0_t6r": s6,
                "t0_freeze_pct": round(frz, 2),
                "t0_life_pct": round(lif, 2),
                "t0_mcstall_pct": round(mcs, 2),
                "t0_jump_pct": round(jmp, 2),
            }
            print(f"{slug:26s} | {cfg:9s} | {s4['mean']:6.2f} / {s4['p99']:2d} / {s4['max']:2d}   | "
                  f"{s5['mean']:6.2f} / {s5['p99']:2d} / {s5['max']:2d}    | {frz:5.1f}% {lif:5.1f}% {mcs:5.1f}% {jmp:5.1f}%")
    (ROOT / "data/stage3_stats.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    return out


def parse_vcd_trace(vcd_path, target_signals, cyc_start, cyc_end):
    """Parse an Icarus Verilog VCD file and sample target signals at every posedge clk (+1ns, i.e., t % 10000 == 6000)."""
    scope = []
    sym_to_name = {}
    want = set(target_signals)
    cur_vals = {}
    samples = []  # list of (time_ps, dict)
    cur_time = 0

    with open(vcd_path, "r", encoding="utf-8", errors="replace") as f:
        in_defs = True
        for line in f:
            line = line.strip()
            if not line:
                continue
            if in_defs:
                if line.startswith("$scope"):
                    parts = line.split()
                    scope.append(parts[2])
                elif line.startswith("$upscope"):
                    if scope:
                        scope.pop()
                elif line.startswith("$var"):
                    parts = line.split()
                    sym = parts[3]
                    ref = parts[4]
                    full = ".".join(scope + [ref])
                    if full in want:
                        sym_to_name[sym] = full
                elif line.startswith("$enddefinitions"):
                    in_defs = False
                continue

            if line.startswith("#"):
                new_time = int(line[1:])
                # Sample whenever we pass a posedge+1ns (clk has #5 -> posedge at 5000, 15000, 25000 ps...; +1ns = 6000, 16000...)
                if cur_time > 0:
                    cyc_val = cur_vals.get("tb_table7_irq.cyc")
                    if cyc_val is not None:
                        try:
                            c_int = int(cyc_val, 2)
                            if cyc_start <= c_int <= cyc_end and (not samples or samples[-1]["cyc"] != c_int):
                                row = {"time_ps": cur_time, "cyc": c_int}
                                for k, v in cur_vals.items():
                                    if k != "tb_table7_irq.cyc":
                                        row[k.split(".")[-1]] = v
                                samples.append(row)
                        except ValueError:
                            pass
                cur_time = new_time
            elif line[0] in ("0", "1", "x", "z", "X", "Z"):
                val = line[0]
                sym = line[1:]
                if sym in sym_to_name:
                    cur_vals[sym_to_name[sym]] = val
            elif line[0] in ("b", "B"):
                parts = line[1:].split()
                if len(parts) == 2 and parts[1] in sym_to_name:
                    cur_vals[sym_to_name[parts[1]]] = parts[0]

    # Flush final timestamp
    cyc_val = cur_vals.get("tb_table7_irq.cyc")
    if cyc_val is not None:
        try:
            c_int = int(cyc_val, 2)
            if cyc_start <= c_int <= cyc_end and (not samples or samples[-1]["cyc"] != c_int):
                row = {"time_ps": cur_time, "cyc": c_int}
                for k, v in cur_vals.items():
                    if k != "tb_table7_irq.cyc":
                        row[k.split(".")[-1]] = v
                samples.append(row)
        except ValueError:
            pass
    return samples


def fmt_hex(bstr):
    if not bstr or "x" in bstr.lower() or "z" in bstr.lower():
        return bstr or "?"
    return f"0x{int(bstr, 2):08x}"


def fmt_bit(bstr):
    if not bstr:
        return "?"
    return bstr[-1]


def decode_csr_state(bstr):
    m = {
        "00001": "IDLE",
        "00010": "MSTATUS",
        "00100": "MEPC",
        "01000": "MRET",
        "10000": "MCAUSE",
    }
    if not bstr:
        return "?"
    b5 = bstr.zfill(5)[-5:]
    return m.get(b5, b5)


def analyze_vcds():
    base_sigs = [
        "tb_table7_irq.cyc",
        "tb_table7_irq.timer_irq",
        "tb_table7_irq.rib_hold",
        "tb_table7_irq.dut.if_int_flag_o",
        "tb_table7_irq.dut.freeze",
        "tb_table7_irq.dut.lifecycle",
        "tb_table7_irq.dut.finish_op",
        "tb_table7_irq.dut.mc_stall",
        "tb_table7_irq.dut.ex_jump_flag_o",
        "tb_table7_irq.dut.clint_int_assert_o",
        "tb_table7_irq.dut.pc_pc_o",
        "tb_table7_irq.dut.ie_inst_addr_o",
        "tb_table7_irq.dut.ie_inst_o",
        "tb_table7_irq.dut.hat_enable",
        "tb_table7_irq.dut.hat_valid",
        "tb_table7_irq.dut.u_clint.csr_state",
        "tb_table7_irq.dut.mul_wait",
        "tb_table7_irq.dut.wb_valid",
    ]

    vcd_specs = [
        ("base",      ROOT / "waveforms/max_base.csv", ROOT / "waveforms/max_base_irq5.vcd", 5),
        ("sehtag_v3", ROOT / "waveforms/max_v3.csv",   ROOT / "waveforms/max_v3_irq63.vcd",  63),
        ("sehtag_v7", ROOT / "waveforms/max_v7.csv",   ROOT / "waveforms/max_v7_irq30.vcd",  30),
    ]

    traces = {}
    for cfg, csv_p, vcd_p, irq_id in vcd_specs:
        rows = list(csv.DictReader(csv_p.open()))
        rec = [r for r in rows if int(r["irq_id"]) == irq_id][0]
        t0 = int(rec["t0"])
        t4 = int(rec["t4"])
        t5b = int(rec["t5_body"])
        samples = parse_vcd_trace(vcd_p, base_sigs, t0 - 2, t5b + 2)
        clean = []
        print(f"\n=== VCD CYCLE TRACE: {cfg} (irq_id={irq_id}, t0={t0}, T0->T4={t4-t0}, T0->T5b={t5b-t0}) ===")
        print("rel |   cyc | irq ifI | frz lif mcs rib jmp | clint   ass | pc_o       | ex_pc      | ex_inst    | v7(mw/wb)")
        for s in samples:
            c = s["cyc"]
            rel = c - t0
            if_i = 1 if (s.get("if_int_flag_o", "0").endswith("1")) else 0
            row = {
                "rel": rel, "cyc": c,
                "irq": fmt_bit(s.get("timer_irq")),
                "if_int": if_i,
                "freeze": fmt_bit(s.get("freeze")),
                "lifecycle": fmt_bit(s.get("lifecycle")),
                "mc_stall": fmt_bit(s.get("mc_stall")),
                "rib_hold": fmt_bit(s.get("rib_hold")),
                "jump": fmt_bit(s.get("ex_jump_flag_o")),
                "csr_state": decode_csr_state(s.get("csr_state")),
                "clint_assert": fmt_bit(s.get("clint_int_assert_o")),
                "pc": fmt_hex(s.get("pc_pc_o")),
                "ex_pc": fmt_hex(s.get("ie_inst_addr_o")),
                "ex_inst": fmt_hex(s.get("ie_inst_o")),
                "hat_en": fmt_bit(s.get("hat_enable")),
                "hat_val": fmt_bit(s.get("hat_valid")),
                "mul_wait": fmt_bit(s.get("mul_wait", "-")),
                "wb_valid": fmt_bit(s.get("wb_valid", "-")),
            }
            clean.append(row)
            print(f"{rel:+3d} | {c:5d} |  {row['irq']}   {row['if_int']}  |  {row['freeze']}   {row['lifecycle']}   {row['mc_stall']}   {row['rib_hold']}   {row['jump']}  | "
                  f"{row['csr_state']:7s}  {row['clint_assert']}  | {row['pc']} | {row['ex_pc']} | {row['ex_inst']} | {row['mul_wait']}/{row['wb_valid']}")
        traces[cfg] = {"irq_id": irq_id, "meta": rec, "cycles": clean}

    (ROOT / "data/vcd_cycle_traces.json").write_text(json.dumps(traces, indent=2), encoding="utf-8")
    print("\n[OK] Saved data/vcd_cycle_traces.json")


if __name__ == "__main__":
    analyze_stage3()
    analyze_vcds()
