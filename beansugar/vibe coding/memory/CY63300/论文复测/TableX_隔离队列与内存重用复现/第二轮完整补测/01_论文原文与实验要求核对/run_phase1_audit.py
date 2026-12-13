#!/usr/bin/env python3
"""Phase 1: Setup table_x_round2 workspace (13 folders + build/), verify Round 1 hashes &
original Repo_Fanglongrui cleanliness, independently reproduce Round 1 V0 (13/19) & Rev3 (19/19)
without modifying any Round 1 files, and write coverage matrix + Round 1 audit docs.
"""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"D:\project\RISCV-63300\_analysis\table_x_round2")
R1_OBS = Path(r"D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\TableX_隔离队列与内存重用复现")
R1_WORK = Path(r"D:\project\RISCV-63300\_analysis\table_x_quarantine_repro")
REPO = Path(r"D:\project\RISCV-63300\三方测试\Repo_Fanglongrui")
RTL_CORE = REPO / "rtl" / "core"
IVERILOG_BIN = Path(r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin")
IVERILOG = str(IVERILOG_BIN / "iverilog.exe")
VVP = str(IVERILOG_BIN / "vvp.exe")

FOLDERS = [
    "01_论文原文与实验要求核对",
    "02_历史实验复核",
    "03_原始RTL实验",
    "04_软件参考模型",
    "05_修订版RTL实验",
    "06_UAF与代际检查",
    "07_边界与压力测试",
    "08_周期延迟统计",
    "09_单变量对照实验",
    "10_误差原因分析",
    "11_独立复核",
    "12_最终实验报告",
    "13_一键复测脚本与使用说明",
    "build",
]


def run_cmd(cmd, timeout=90):
    e = os.environ.copy()
    e["PATH"] = str(IVERILOG_BIN) + os.pathsep + e.get("PATH", "")
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=e)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    for f in FOLDERS:
        (ROOT / f).mkdir(parents=True, exist_ok=True)

    # 1. Toolchain & Read-only repo check
    git_st = run_cmd(["git", "-C", str(REPO), "status", "--porcelain"]).stdout.strip()
    git_head = run_cmd(["git", "-C", str(REPO), "rev-parse", "HEAD"]).stdout.strip()
    iv_ver = run_cmd([IVERILOG, "-V"]).stdout.splitlines()[:4]
    vvp_ver = run_cmd([VVP, "-V"]).stdout.splitlines()[:2]
    assert git_st == "", f"Repo_Fanglongrui is dirty: {git_st}"

    # 2. Verify Round 1 SHA-256 manifest
    r1_manifest_path = R1_OBS / "SHA256校验清单.json"
    r1_manifest = json.loads(r1_manifest_path.read_text(encoding="utf-8"))
    files_dict = r1_manifest.get("files", r1_manifest)
    r1_ok, r1_bad = 0, []
    for rel, info in files_dict.items():
        expected = info["sha256"] if isinstance(info, dict) else info
        fp = R1_OBS / rel
        if fp.exists() and sha256_file(fp) == expected:
            r1_ok += 1
        else:
            r1_bad.append(rel)

    # 3. Independently re-run Round 1 tb_table_x_suite.v on V0 and Historical Rev3 in isolated build/
    tb_r1 = R1_OBS / "tb" / "tb_table_x_suite.v"
    rev3_r1 = R1_OBS / "revised_rtl" / "rev3_clear_df_cache_on_realloc" / "mcu_memory_security.v"

    def run_r1_tb(tag, rtl_path):
        vvp_f = ROOT / "build" / f"r1_baseline_{tag}.vvp"
        c = run_cmd([IVERILOG, "-g2012", "-I", str(RTL_CORE), "-o", str(vvp_f), str(rtl_path), str(tb_r1)])
        assert c.returncode == 0, f"Compile failed {tag}: {c.stderr}"
        s = run_cmd([VVP, str(vvp_f)])
        assert s.returncode == 0, f"Sim failed {tag}: {s.stderr}"
        (ROOT / "02_历史实验复核" / f"r1_rerun_{tag}.log").write_text(s.stdout + "\n" + s.stderr, encoding="utf-8")
        summ = [l for l in s.stdout.splitlines() if "SUITE_SUMMARY" in l]
        return summ[0] if summ else ""

    v0_summ = run_r1_tb("v0_orig", RTL_CORE / "mcu_memory_security.v")
    rev3_summ = run_r1_tb("rev3_hist", rev3_r1)

    # 4. Version provenance map (SHA-256 of V0, Rev1, Rev2, Rev3, Rev4)
    ver_map = {}
    candidates = {
        "V0_orig_mcu_memory_security.v": RTL_CORE / "mcu_memory_security.v",
        "V0_orig_handler.v": RTL_CORE / "memory_security_instruction_handler.v",
        "V0_orig_bnbcache.v": RTL_CORE / "bnbcache.v",
        "V0_orig_tcu.v": RTL_CORE / "tcu.v",
        "V0_orig_ex.v": RTL_CORE / "ex.v",
        "V0_orig_tinyriscv.v": RTL_CORE / "tinyriscv.v",
        "Rev1_search_no_quarantine": R1_OBS / "revised_rtl" / "rev1_search_no_quarantine" / "mcu_memory_security.v",
        "Rev2_fifo_evict_and_bitmap": R1_OBS / "revised_rtl" / "rev2_fifo_evict_and_bitmap" / "mcu_memory_security.v",
        "Rev3_clear_df_cache_on_realloc": rev3_r1,
        "Rev4_handler_handshake_fix": R1_OBS / "revised_rtl" / "rev4_handler_handshake_fix" / "memory_security_instruction_handler.v",
    }
    for name, p in candidates.items():
        ver_map[name] = {
            "path": str(p),
            "exists": p.exists(),
            "size_bytes": p.stat().st_size if p.exists() else 0,
            "sha256": sha256_file(p) if p.exists() else None,
        }

    summary = {
        "python": sys.version,
        "iverilog_version": iv_ver,
        "vvp_version": vvp_ver,
        "repo_head": git_head,
        "repo_git_status_porcelain": git_st,
        "round1_hash_verified": r1_ok,
        "round1_hash_total": len(files_dict),
        "round1_hash_mismatches": r1_bad,
        "round1_baseline_rerun_v0": v0_summ,
        "round1_baseline_rerun_rev3": rev3_summ,
        "version_provenance": ver_map,
    }
    (ROOT / "01_论文原文与实验要求核对" / "toolchain_and_phase1_audit.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps({
        "repo_git_status": git_st,
        "round1_hashes": f"{r1_ok}/{len(files_dict)} OK",
        "v0_rerun": v0_summ,
        "rev3_rerun": rev3_summ,
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
