#!/usr/bin/env python3
"""Run Phase 2 (V1 single-variable proof), Phase 3 (V2/V3 4-capacity functional verification),
and Phase 9 (Full capacity 100%, 4 distinct failure states, quarantine recovery & Table X regression).
"""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"D:\project\RISCV-63300\_analysis\table_xii_hat_capacity_repro")
REPO_RTL = Path(r"D:\project\RISCV-63300\三方测试\Repo_Fanglongrui\rtl\core")
IVERILOG_BIN = Path(r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin")
IVERILOG = str(IVERILOG_BIN / "iverilog.exe")
VVP = str(IVERILOG_BIN / "vvp.exe")


def run_cmd(cmd, timeout=90):
    e = os.environ.copy()
    e["PATH"] = str(IVERILOG_BIN) + os.pathsep + e.get("PATH", "")
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=e)


def run_sim(name, sources, defines, log_path, vcd_path=None):
    vvp_file = ROOT / "build" / f"{name}.vvp"
    cmd = [IVERILOG, "-g2012", "-I", str(REPO_RTL)]
    for k, v in defines.items():
        cmd.append(f"-D{k}={v}")
    cmd += ["-o", str(vvp_file)] + [str(s) for s in sources]
    comp = run_cmd(cmd)
    if comp.returncode != 0:
        log_path.write_text(f"COMPILE FAILED:\n{comp.stdout}\n{comp.stderr}", encoding="utf-8")
        raise RuntimeError(f"Compile failed for {name}: {comp.stderr}")
    vcmd = [VVP, str(vvp_file)]
    if vcd_path is not None:
        vcmd.append(f"+VCD={vcd_path}")
    sim = run_cmd(vcmd)
    log_path.write_text(sim.stdout + "\n" + sim.stderr, encoding="utf-8")
    if sim.returncode != 0:
        raise RuntimeError(f"Sim failed for {name}: {sim.stderr}")
    return sim.stdout


def parse_cap_log(txt):
    res = {"checks_pass": [], "checks_fail": [], "summary": {}, "details": []}
    for line in txt.splitlines():
        if line.startswith("CHECK_PASS,"):
            res["checks_pass"].append(line.split(",", 1)[1].strip())
        elif line.startswith("CHECK_FAIL,"):
            res["checks_fail"].append(line.split(",", 1)[1].strip())
        elif line.startswith("CAP_FUNC_SUMMARY,"):
            for kv in line.split(",")[1:]:
                k, v = kv.split("=")
                res["summary"][k] = int(v)
        elif line.startswith(("FULL_REJECT_DETAIL,", "QUAR_ONLY_ALLOC,", "RECOVERY_ALLOC,")):
            res["details"].append(line)
    return res


def main():
    p4 = ROOT / "04_参数化RTL与修改补丁"
    p9 = ROOT / "09_满容量与恢复测试"
    results = {}

    # 1. V1 single-variable bitmap-only proof
    v1_out = run_sim(
        "v1_bitmap_only",
        [p4 / "v1_bitmap_only" / "mcu_memory_security.v", p4 / "tb_v1_bitmap_only.v"],
        {},
        p4 / "v1_bitmap_only.log",
    )
    results["v1_bitmap_only"] = [l for l in v1_out.splitlines() if l.startswith(("V1_MILESTONE", "V1_SUMMARY"))]
    print("=== V1 Bitmap-Only ===")
    for l in results["v1_bitmap_only"]:
        print(" ", l)

    # 2. V2 (parameterized without Table X fix) across 64/128/256/512
    results["v2_capacities"] = {}
    for cap in (64, 128, 256, 512):
        out = run_sim(
            f"v2_cap_{cap}",
            [p4 / "v2_param_hat" / "mcu_memory_security.v", p9 / "tb_cap_func_and_full.v"],
            {"CAP": cap, "POOL_BLKS": cap},
            p9 / f"v2_cap_{cap}_func.log",
        )
        parsed = parse_cap_log(out)
        results["v2_capacities"][str(cap)] = parsed
        print(f"V2 cap={cap}: pass={parsed['summary']['pass']} fail={parsed['summary']['fail']} failed_checks={parsed['checks_fail']}")

    # 3. V3 (parameterized + Table X Rev3) across 64/128/256/512 (save VCDs for 64 & 512)
    results["v3_capacities"] = {}
    for cap in (64, 128, 256, 512):
        vcd = (p9 / f"v3_cap_{cap}_full_recovery.vcd") if cap in (64, 512) else None
        out = run_sim(
            f"v3_cap_{cap}",
            [p4 / "v3_param_table_x" / "mcu_memory_security.v", p9 / "tb_cap_func_and_full.v"],
            {"CAP": cap, "POOL_BLKS": cap},
            p9 / f"v3_cap_{cap}_func.log",
            vcd_path=vcd,
        )
        parsed = parse_cap_log(out)
        results["v3_capacities"][str(cap)] = parsed
        print(f"V3 cap={cap}: pass={parsed['summary']['pass']} fail={parsed['summary']['fail']} failed_checks={parsed['checks_fail']}")

    # 4. Distinguish Pool Exhausted vs HAT Full (Phase 9 requirement)
    out_pool_lt_hat = run_sim(
        "v3_pool48_hat64",
        [p4 / "v3_param_table_x" / "mcu_memory_security.v", p9 / "tb_cap_func_and_full.v"],
        {"CAP": 64, "POOL_BLKS": 48},
        p9 / "v3_pool48_hat64_distinction.log",
    )
    out_pool_gt_hat = run_sim(
        "v3_pool80_hat64",
        [p4 / "v3_param_table_x" / "mcu_memory_security.v", p9 / "tb_cap_func_and_full.v"],
        {"CAP": 64, "POOL_BLKS": 80},
        p9 / "v3_pool80_hat64_distinction.log",
    )
    results["distinction_pool48_hat64"] = parse_cap_log(out_pool_lt_hat)
    results["distinction_pool80_hat64"] = parse_cap_log(out_pool_gt_hat)
    print("Distinction pool48<hat64:", results["distinction_pool48_hat64"]["details"], "fail=", results["distinction_pool48_hat64"]["summary"]["fail"])
    print("Distinction pool80>hat64:", results["distinction_pool80_hat64"]["details"], "fail=", results["distinction_pool80_hat64"]["summary"]["fail"])

    (p9 / "phase2_3_9_summary.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
