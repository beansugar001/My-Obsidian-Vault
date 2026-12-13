#!/usr/bin/env python3
"""Run Phase 2 (Exp A, B, C, D, E) across 3 strictly separated RTL configurations:
  1) CFG_V0_ORIG: Untouched Repo_Fanglongrui (mcu_memory_security + bnbcache + tcu + ex)
  2) CFG_HIST_REV3_ORIG_DATAPATH: Historical Rev3 + untouched bnbcache + tcu + ex
  3) CFG_REV5_FULL_EQ9: Round 2 Rev5a (Eq.9 HAT) + Rev5b (same-cycle bnbcache) + untouched tcu + ex
Saves all raw logs, CSVs, JSON summaries, and real VCD waveforms (via pure-ASCII build/ paths).
"""
import csv
import json
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(r"D:\project\RISCV-63300\_analysis\table_x_round2")
R1_OBS = Path(r"D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\TableX_隔离队列与内存重用复现")
REPO_RTL = Path(r"D:\project\RISCV-63300\三方测试\Repo_Fanglongrui\rtl\core")
P3 = ROOT / "03_原始RTL实验"
P5 = ROOT / "05_修订版RTL实验"
P6 = ROOT / "06_UAF与代际检查"
BUILD = ROOT / "build"
IVERILOG_BIN = Path(r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin")
IVERILOG = str(IVERILOG_BIN / "iverilog.exe")
VVP = str(IVERILOG_BIN / "vvp.exe")


def run_cmd(cmd, timeout=90):
    e = os.environ.copy()
    e["PATH"] = str(IVERILOG_BIN) + os.pathsep + e.get("PATH", "")
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=e)


def run_cfg(cfg_name, sources, defines, log_dst: Path, vcd_dst: Path):
    vvp_f = BUILD / f"p2_{cfg_name}.vvp"
    vcd_tmp = BUILD / f"p2_{cfg_name}.vcd"
    cmd = [IVERILOG, "-g2012", "-I", str(REPO_RTL)]
    for d in defines:
        cmd.append(f"-D{d}")
    cmd += ["-o", str(vvp_f)] + [str(s) for s in sources]
    c = run_cmd(cmd)
    if c.returncode != 0:
        log_dst.write_text(f"COMPILE FAILED:\n{c.stdout}\n{c.stderr}", encoding="utf-8")
        raise RuntimeError(f"Compile failed {cfg_name}: {c.stderr}")
    s = run_cmd([VVP, str(vvp_f), f"+CFG={cfg_name}", f"+VCD={vcd_tmp}"])
    log_dst.write_text(s.stdout + "\n" + s.stderr, encoding="utf-8")
    if s.returncode != 0:
        raise RuntimeError(f"Sim failed {cfg_name}: {s.stderr}")
    if vcd_tmp.exists():
        shutil.copy2(vcd_tmp, vcd_dst)

    rows, header = [], None
    passes, fails, summary, setup_info = [], [], {}, ""
    for line in s.stdout.splitlines():
        if line.startswith("UAF_GEN_HEADER,"):
            header = line.split(",")[1:]
        elif line.startswith("UAF_GEN_ROW,"):
            rows.append(dict(zip(header, line.split(",")[1:])))
        elif line.startswith("P2_CHECK_PASS,"):
            passes.append(line.split(",")[2])
        elif line.startswith("P2_CHECK_FAIL,"):
            fails.append(line.split(",")[2])
        elif line.startswith("P2_SUMMARY,"):
            for kv in line.split(",")[1:]:
                k, v = kv.split("=")
                summary[k] = v
        elif line.startswith("EXP_D_SETUP_INFO,"):
            setup_info = line
    return {"summary": summary, "setup_info": setup_info, "fails": fails, "rows": rows, "header": header}


def main():
    tb = P6 / "tb_phase2_uaf_gen_sram.v"
    common_orig = [REPO_RTL / "tcu.v", REPO_RTL / "ex.v", tb]

    cfgs = [
        (
            "V0_ORIG",
            [REPO_RTL / "mcu_memory_security.v", REPO_RTL / "bnbcache.v"] + common_orig,
            [],
            P3 / "phase2_v0_orig_uaf_gen.log",
            P3 / "phase2_v0_orig_uaf_gen.vcd",
        ),
        (
            "HIST_REV3_ORIG_DATAPATH",
            [R1_OBS / "revised_rtl" / "rev3_clear_df_cache_on_realloc" / "mcu_memory_security.v", REPO_RTL / "bnbcache.v"] + common_orig,
            [],
            P6 / "phase2_rev3_orig_datapath.log",
            P6 / "phase2_rev3_orig_datapath.vcd",
        ),
        (
            "REV5_FULL_EQ9",
            [P5 / "rev5a_hat_eq9_gen_check" / "mcu_memory_security_rev5.v",
             P5 / "rev5b_bnbcache_comb_check" / "bnbcache_rev5.v"] + common_orig,
            ["REV5_MODE"],
            P6 / "phase2_rev5_full_eq9.log",
            P6 / "phase2_rev5_full_eq9.vcd",
        ),
    ]

    all_res = {}
    all_rows = []
    hdr = None
    for name, srcs, defs, log_p, vcd_p in cfgs:
        r = run_cfg(name, srcs, defs, log_p, vcd_p)
        all_res[name] = {"summary": r["summary"], "setup_info": r["setup_info"], "failed_checks": r["fails"]}
        all_rows.extend(r["rows"])
        hdr = r["header"]
        print(f"=== {name} ===")
        print("  summary:", r["summary"])
        print("  setup:  ", r["setup_info"])
        print("  fails:  ", r["fails"])

    with (P6 / "phase2_uaf_gen_all_rows.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=hdr)
        w.writeheader()
        w.writerows(all_rows)
    (P6 / "phase2_uaf_gen_summary.json").write_text(json.dumps(all_res, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
