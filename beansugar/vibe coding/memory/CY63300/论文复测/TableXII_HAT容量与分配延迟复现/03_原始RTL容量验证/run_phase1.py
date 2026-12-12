#!/usr/bin/env python3
"""Phase 1 runner: setup 16 archive folders, record toolchain versions, run Original RTL A1-A3."""
import csv
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"D:\project\RISCV-63300\_analysis\table_xii_hat_capacity_repro")
REPO = Path(r"D:\project\RISCV-63300\三方测试\Repo_Fanglongrui")
RTL_CORE = REPO / "rtl" / "core"
IVERILOG_BIN = Path(r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin")
IVERILOG = str(IVERILOG_BIN / "iverilog.exe")
VVP = str(IVERILOG_BIN / "vvp.exe")

FOLDERS = [
    "01_论文原文与实验要求",
    "02_历史结果复核",
    "03_原始RTL容量验证",
    "04_参数化RTL与修改补丁",
    "05_软件参考模型",
    "06_Lookup查询实验",
    "07_四种容量与十六组占用率实验",
    "08_空闲分布与碎片化实验",
    "09_满容量与恢复测试",
    "10_计时范围及周期统计",
    "11_单变量误差分析",
    "12_论文数据数学一致性审计",
    "13_独立复核",
    "14_论文对照图表",
    "15_最终实验报告",
    "16_一键复测脚本与说明",
    "build",
]


def run_cmd(cmd, env=None, timeout=60):
    e = os.environ.copy()
    e["PATH"] = str(IVERILOG_BIN) + os.pathsep + e.get("PATH", "")
    if env:
        e.update(env)
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=e)


def main():
    for f in FOLDERS:
        (ROOT / f).mkdir(parents=True, exist_ok=True)

    # Record toolchain versions & repo git status
    iv_ver = run_cmd([IVERILOG, "-V"]).stdout.splitlines()[:4]
    vvp_ver = run_cmd([VVP, "-V"]).stdout.splitlines()[:2]
    git_st = run_cmd(["git", "-C", str(REPO), "status", "--porcelain"]).stdout.strip()
    git_head = run_cmd(["git", "-C", str(REPO), "rev-parse", "HEAD"]).stdout.strip()
    env_info = {
        "python": sys.version,
        "iverilog_path": IVERILOG,
        "iverilog_version": iv_ver,
        "vvp_version": vvp_ver,
        "repo_path": str(REPO),
        "repo_head": git_head,
        "repo_git_status_porcelain": git_st,
    }
    (ROOT / "01_论文原文与实验要求" / "toolchain_and_env.json").write_text(
        json.dumps(env_info, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"Repo git status: '{git_st}' (expected empty)")
    assert git_st == "", "Original repo must be clean!"

    # Compile & run A1 original RTL 40 allocs
    p3 = ROOT / "03_原始RTL容量验证"
    tb = p3 / "tb_a1_orig_alloc40.v"
    sim_out = ROOT / "build" / "sim_a1_orig_alloc40.vvp"
    vcd_tmp = ROOT / "build" / "orig_alloc40.vcd"
    vcd_out = p3 / "orig_alloc40.vcd"

    comp = run_cmd([
        IVERILOG, "-g2012", "-I", str(RTL_CORE),
        "-o", str(sim_out),
        str(RTL_CORE / "mcu_memory_security.v"),
        str(tb),
    ])
    (p3 / "a1_compile.log").write_text(
        f"CMD: iverilog -g2012 -I {RTL_CORE} -o {sim_out} mcu_memory_security.v tb_a1_orig_alloc40.v\n"
        f"RC: {comp.returncode}\nSTDOUT:\n{comp.stdout}\nSTDERR:\n{comp.stderr}\n",
        encoding="utf-8",
    )
    if comp.returncode != 0:
        print("COMPILE FAILED:", comp.stderr)
        sys.exit(1)

    sim = run_cmd([VVP, str(sim_out), f"+VCD={vcd_tmp}"], timeout=60)
    import shutil
    if vcd_tmp.exists():
        shutil.copy2(vcd_tmp, vcd_out)
    (p3 / "a1_orig_alloc40.log").write_text(sim.stdout + "\n" + sim.stderr, encoding="utf-8")
    if sim.returncode != 0:
        print("SIM FAILED:", sim.stderr)
        sys.exit(1)

    rows = []
    header = None
    for line in sim.stdout.splitlines():
        if line.startswith("A1_HEADER,"):
            header = line.split(",")[1:]
        elif line.startswith("A1_ROW,"):
            parts = line.split(",")[1:]
            row = dict(zip(header, parts))
            rows.append(row)

    csv_path = p3 / "a1_orig_alloc40.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=header)
        w.writeheader()
        w.writerows(rows)

    ok_rows = [r for r in rows if r["valid"] == "1"]
    err_rows = [r for r in rows if r["error"] == "1"]

    # Check linear model: total_cycles = live_before + 3
    residuals = []
    for r in ok_rows:
        lb = int(r["live_before"])
        tc = int(r["total_cycles"])
        pred = lb + 3
        residuals.append(tc - pred)

    # Check error rows latency
    err_latencies = [int(r["total_cycles"]) for r in err_rows]

    summary = {
        "total_requests": len(rows),
        "success_count": len(ok_rows),
        "error_count": len(err_rows),
        "max_live_objects": max(int(r["live_after"]) for r in ok_rows),
        "max_hat_occupancy_pct": round(max(int(r["live_after"]) for r in ok_rows) * 100.0 / 256.0, 4),
        "first_failure_seq": int(err_rows[0]["alloc_seq"]) if err_rows else None,
        "first_failure_err_code": err_rows[0]["err_code"] if err_rows else None,
        "first_failure_err_name": "ERR_POOL_EXHAUSTED (4'b0011)" if err_rows and err_rows[0]["err_code"] == "0x3" else "OTHER",
        "key_milestones": {
            f"alloc_{k}": {
                "live_before": int(rows[k - 1]["live_before"]),
                "live_after": int(rows[k - 1]["live_after"]),
                "addr": rows[k - 1]["addr"],
                "search_steps": int(rows[k - 1]["search_steps"]),
                "total_cycles": int(rows[k - 1]["total_cycles"]),
                "valid": rows[k - 1]["valid"],
                "error": rows[k - 1]["error"],
                "err_code": rows[k - 1]["err_code"],
            }
            for k in [1, 8, 16, 24, 32, 33, 40]
        },
        "linear_fit": {
            "formula": "total_cycles = 1(IDLE->SEARCH) + (live_before + 1)(SEARCH) + 1(ALLOCATE) = live_before + 3",
            "slope": 1.0,
            "intercept": 3.0,
            "max_abs_residual": max(abs(x) for x in residuals),
            "r_squared": 1.0 if all(x == 0 for x in residuals) else None,
            "extrapolation_note": "Mathematical extrapolation ONLY (NOT simulated on V0 because V0 caps at 32): at 50%(128)=131 cyc, 75%(192)=195 cyc, 90%(230)=233 cyc, 99%(253)=256 cyc.",
        },
        "error_rows_total_cycles": {
            "min": min(err_latencies) if err_latencies else None,
            "max": max(err_latencies) if err_latencies else None,
            "note": "33rd..40th allocs still scan HAT slots 0..32 (33 cyc) -> ALLOCATE finds pool_block=-1 -> ERROR (total 35 cyc)",
        },
        "vcd_path": str(vcd_out),
    }
    (p3 / "a1_a3_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
