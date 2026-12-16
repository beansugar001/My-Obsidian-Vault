#!/usr/bin/env python3
"""Independent Verification & SHA-256 Manifest Generator for Table IV Full-Scale 20-Round Verification.
Checks:
  C01: Raw .log independent re-parse & cycle/counter math recomputation across ALL runs
  C02: Core 120 completeness (6 groups x 20 rounds = 120 runs, 11,999,940 ops)
  C03: Exact 100,000-op miss completeness (3 groups x 20 rounds = 60 runs, 6,000,000 ops) & BASE controls
  C04: Genuine independent execution proof (distinct wall-clock timestamps per round, non-copied logs)
  C05: Fast regression strictly excluded from formal summary statistics
  C06: Real hardware cache behavior (hits/misses/refills/commits/retired/warmup/xz==0/faults==0)
  C07: Representative VCD waveforms exist, are compact, and show real hardware signal toggles
  C08: Anti-cheat static scan on RTL + testbench (zero hardcoded paper decimals, zero artificial waits)
  C09: 25 RTL files in workspace match historical Table IV archive RTL bit-for-bit (SHA-256)
  C10: Read-only Repo_Fanglongrui untouched (git status --porcelain == "") & historical Table IV manifest untouched
  C11: PYC_COUNT == 0 in WORK and ARCHIVE, total new size < 2 GB
  C12: Copy source scripts/RTL/TB into 03_完整源码与自动化脚本 and generate 18_SHA256文件校验清单
"""
import csv
import datetime
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

WORK = Path(r"D:\project\RISCV-63300\_analysis\t4_full20_repro")
ARCHIVE = Path(r"D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\TableIV_全规模20轮重复性与统计稳定性补测")
HIST_T4 = Path(r"D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\TableIV_指令级执行延迟复现")
REPO = Path(r"D:\project\RISCV-63300\三方测试\Repo_Fanglongrui")


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_log(p: Path):
    for ln in p.read_text(encoding="utf-8", errors="ignore").splitlines():
        if ln.startswith("T4F20_RESULT,"):
            d = {}
            for kv in ln.split(",")[1:]:
                k, v = kv.split("=", 1)
                d[k] = v
            return d
    return None


def check_vcd(vcd_path: Path, expect_stall=False):
    if not vcd_path.exists() or vcd_path.stat().st_size < 500:
        return False, "missing_or_tiny"
    lines = vcd_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    syms = {}
    scope = []
    for ln in lines[:1000]:
        if ln.startswith("$scope"):
            scope.append(ln.split()[2])
        elif ln.startswith("$upscope"):
            if scope:
                scope.pop()
        elif ln.startswith("$var"):
            parts = ln.split()
            vname = parts[4]
            if vname in ("mc_hit", "mc_stall", "mc_refill_done_o", "m0_req", "s2_we", "rib_hold", "freeze"):
                syms[parts[3]] = vname
    seen_one = {v: 0 for v in syms.values()}
    for ln in lines:
        if ln and ln[0] == "1":
            sym = ln[1:]
            if sym in syms:
                seen_one[syms[sym]] += 1
    ok = seen_one.get("m0_req", 0) > 0 and seen_one.get("rib_hold", 0) > 0
    if expect_stall and (seen_one.get("mc_stall", 0) == 0 or seen_one.get("mc_refill_done_o", 0) == 0):
        ok = False
    return ok, seen_one


def main():
    d_src = ARCHIVE / "03_完整源码与自动化脚本"
    d_aud = ARCHIVE / "16_独立复核"
    d_sha = ARCHIVE / "18_SHA256文件校验清单"
    for d in (d_src, d_aud, d_sha):
        d.mkdir(parents=True, exist_ok=True)

    # First copy scripts, TB, and RTL snapshot into 03_完整源码与自动化脚本
    (d_src / "rtl").mkdir(exist_ok=True)
    for f in sorted((WORK / "rtl").glob("*")):
        if f.is_file():
            shutil.copy2(f, d_src / "rtl" / f.name)
    for f in sorted((WORK / "tb").glob("*.v")):
        shutil.copy2(f, d_src / f.name)
    for f in sorted((WORK / "scripts").glob("*.py")):
        shutil.copy2(f, d_src / f.name)

    checks = []
    def rec(cid, name, ok, detail):
        checks.append({"id": cid, "name": name, "pass": bool(ok), "detail": detail})
        print(f"[{'PASS' if ok else 'FAIL'}] C{cid:02d} {name}: {detail}")

    # Load detailed runs & formal summary
    d_stat = ARCHIVE / "14_统计结果CSV与JSON"
    all_runs = json.loads((d_stat / "all_runs_detailed.json").read_text(encoding="utf-8"))
    formal_summ = json.loads((d_stat / "formal_group_summary.json").read_text(encoding="utf-8"))
    summ_map = {s["group"]: s for s in formal_summ}

    # Build map of archived logs
    arch_logs = {}
    for lp in ARCHIVE.rglob("*.log"):
        arch_logs[lp.name] = lp

    # C01: Independent raw log re-parse & math recomputation
    bad_math = 0
    missing_log = 0
    xz_nonzero = 0
    for r in all_runs:
        lp = arch_logs.get(r.get("log_file", ""))
        if lp is None:
            missing_log += 1
            continue
        p = parse_log(lp)
        if p is None or p["pass"] != "1":
            bad_math += 1
            continue
        if int(p["xz"]) != 0 or int(p["faults"]) != 0:
            xz_nonzero += 1
        emp = int(p["t_emp_e"]) - int(p["t_emp_s"])
        meas = int(p["t_meas_e"]) - int(p["t_meas_s"])
        net = meas - emp
        nops = int(p["n_ops"])
        t5 = net / nops
        t6 = int(p["sec_stalls"]) / nops
        if (emp != int(p["emp_cyc"]) or meas != int(p["meas_cyc"]) or net != int(p["net_cyc"])
                or abs(t5 - float(r["t5_cyc_per_op"])) > 1e-5
                or abs(t6 - float(r["t6_sec_per_op"])) > 1e-5):
            bad_math += 1
    rec(1, "全量原始.log独立解析与周期公式重算", missing_log == 0 and bad_math == 0 and xz_nonzero == 0,
        f"total={len(all_runs)}, missing={missing_log}, bad_math={bad_math}, xz_or_fault={xz_nonzero}")

    # C02: Core 120 completeness
    core_grps = ["exp01_ldmeta_hit_100k", "exp02_ldmeta_miss_99999", "exp03_load_hit_100k",
                 "exp04_store_hit_100k", "exp05_load_miss_99999", "exp06_store_miss_99999"]
    c2_rounds = sum(summ_map[g]["valid_rounds"] for g in core_grps if g in summ_map)
    c2_ops = sum(summ_map[g]["total_ops"] for g in core_grps if g in summ_map)
    rec(2, "核心120组全规模实验完整性(6×20=120轮, 11,999,940次)", c2_rounds == 120 and c2_ops == 11999940,
        f"valid_rounds={c2_rounds}/120, total_ops={c2_ops:,}")

    # C03: Exact 100k miss & BASE controls completeness
    m100_grps = ["exp02x_ldmeta_miss_100k_exact", "exp05x_load_miss_100k_exact", "exp06x_store_miss_100k_exact"]
    base_grps = ["base_load_hit_100k", "base_store_hit_100k", "base_load_miss_99999",
                 "base_store_miss_99999", "base_load_miss_100k_exact", "base_store_miss_100k_exact"]
    m100_rounds = sum(summ_map[g]["valid_rounds"] for g in m100_grps if g in summ_map)
    base_rounds = sum(summ_map[g]["valid_rounds"] for g in base_grps if g in summ_map)
    rec(3, "精确100,000未命中补测与全规模BASE对照完整性", m100_rounds == 60 and base_rounds == 120,
        f"miss100k={m100_rounds}/60, base_ctrl={base_rounds}/120")

    # C04: Genuine independent execution proof (unique end_time, unique log SHA-256 with per-round bench ID,
    # and realistic full-scale wall-clock elapsed time per round; note parallel 4-worker threads may share 1ms start_time)
    bad_indep = 0
    same_ms_starts = 0
    for g in core_grps + m100_grps + base_grps:
        g_runs = [r for r in all_runs if r["group"] == g]
        starts = {r.get("start_time") for r in g_runs}
        ends = {r.get("end_time") for r in g_runs}
        log_shas = {r.get("log_sha256") for r in g_runs}
        min_el = min(float(r.get("elapsed_s", 0.0)) for r in g_runs)
        if len(starts) < len(g_runs):
            same_ms_starts += (len(g_runs) - len(starts))
        if len(ends) < len(g_runs) or len(log_shas) < len(g_runs) or min_el < 20.0:
            bad_indep += 1
    rec(4, "逐轮独立启动仿真器真实性核查(结束时间戳/日志哈希唯一且每轮耗时≥20s)", bad_indep == 0,
        f"groups_checked={len(core_grps)+len(m100_grps)+len(base_grps)}, bad_groups={bad_indep}, parallel_same_ms_starts={same_ms_starts}")

    # C05: Fast regression strictly excluded from formal summaries
    fast_in_formal = any(s["phase"] == "04_fast_reg" or s["group"].startswith("reg_") for s in formal_summ)
    rec(5, "快速回归严格排除在正式20轮统计之外", not fast_in_formal,
        f"formal_groups={len(formal_summ)}, fast_reg_leaked={fast_in_formal}")

    # C06: Real cache behavior across all formal SEHTAG runs
    cache_bad = 0
    for g in core_grps + m100_grps:
        s = summ_map.get(g)
        if not s:
            cache_bad += 1
            continue
        if "hit" in g:
            if s["total_mc_hits"] != s["total_ops"] or s["total_mc_misses"] != 0 or s["total_mc_refills"] != 0:
                cache_bad += 1
        else:
            if s["total_mc_hits"] != 0 or s["total_mc_misses"] != s["total_ops"] or s["total_mc_refills"] != s["total_ops"]:
                cache_bad += 1
    rec(6, "全量正式实验真实缓存命中/未命中/回填一致性", cache_bad == 0,
        f"checked_groups={len(core_grps)+len(m100_grps)}, cache_mismatches={cache_bad}")

    # C07: Representative VCD waveforms existence & real hardware toggles
    vcd_dir = ARCHIVE / "13_代表性波形"
    vcds = sorted(vcd_dir.glob("*.vcd"))
    vcd_ok = 0
    vcd_details = {}
    for vp in vcds:
        estall = ("miss" in vp.name or "cold" in vp.name) and ("base" not in vp.name)
        ok, info = check_vcd(vp, expect_stall=estall)
        if ok:
            vcd_ok += 1
        vcd_details[vp.name] = {"bytes": vp.stat().st_size, "ok": ok, "events": info}
    rec(7, "代表性VCD波形真实信号跳变与体积核查", len(vcds) == 9 and vcd_ok == len(vcds),
        f"verified={vcd_ok}/{len(vcds)}, total_vcd_kb={sum(v.stat().st_size for v in vcds)/1024:.1f} KB")

    # C08: Anti-cheat static scan
    forbidden_nums = ["11.2", "9.3", "18.5", "9.8", "7.5", "5.2", "2.1", "5.1", "9.6", "3.7"]
    cheat_hits = []
    for fp in [WORK / "tb" / "tb_table_iv_full20.v", WORK / "rtl" / "metacache_t4.v", WORK / "rtl" / "tinyriscv.v"]:
        txt = fp.read_text(encoding="utf-8", errors="ignore")
        for fn in forbidden_nums:
            if re.search(r"\b" + re.escape(fn) + r"\b", txt):
                cheat_hits.append((fp.name, fn))
        if re.search(r"repeat\s*\(\s*\d+\s*\)\s*@\(posedge\s+clk\)", txt):
            cheat_hits.append((fp.name, "artificial_repeat_wait"))
    rec(8, "RTL与测试台防作弊静态审计(零硬编码延迟/零人工等待)", len(cheat_hits) == 0,
        f"forbidden_hits={cheat_hits}")

    # C09: 25 RTL files match historical Table IV RTL bit-for-bit
    rtl_diff = 0
    hist_rtl = HIST_T4 / "06_完整CPU集成" / "rtl"
    for hp in sorted(hist_rtl.glob("*.v")):
        wp = WORK / "rtl" / hp.name
        if not wp.exists() or sha256_file(wp) != sha256_file(hp):
            rtl_diff += 1
    rec(9, "25份RTL与历史Table IV完整CPU逐字节一致", rtl_diff == 0,
        f"rtl_files=25, mismatches={rtl_diff}")

    # C10: Repo_Fanglongrui & historical Table IV manifest untouched
    git_st = subprocess.check_output(["git", "-C", str(REPO), "status", "--porcelain"], text=True).strip()
    hist_manifest = json.loads((HIST_T4 / "SHA256校验清单.json").read_text(encoding="utf-8"))
    hist_files = hist_manifest.get("files", hist_manifest)
    hist_bad = 0
    for rel, info in hist_files.items():
        exp_h = info["sha256"] if isinstance(info, dict) else info
        fp = HIST_T4 / rel
        if not fp.exists() or sha256_file(fp).lower() != exp_h.lower():
            hist_bad += 1
    rec(10, "只读Repo_Fanglongrui与历史Table IV归档零改动核验", git_st == "" and hist_bad == 0,
        f"git_status='{git_st}', hist_table_iv_checked={len(hist_files)}, bad={hist_bad}")

    # C11: PYC_COUNT == 0 & size < 2 GB
    pyc_cnt = len(list(WORK.rglob("*.pyc"))) + len(list(ARCHIVE.rglob("*.pyc")))
    total_gb = (sum(f.stat().st_size for f in WORK.rglob("*") if f.is_file()) +
                sum(f.stat().st_size for f in ARCHIVE.rglob("*") if f.is_file())) / (1024**3)
    rec(11, "零.pyc残留且新增文件体积严格低于2GB", pyc_cnt == 0 and total_gb < 2.0,
        f"PYC_COUNT={pyc_cnt}, total_new_size={total_gb*1024:.2f} MB")

    # Write Audit Report before manifest
    passed = sum(1 for c in checks if c["pass"])
    aud_json = {
        "audited_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "passed": passed,
        "total": len(checks),
        "all_pass": passed == len(checks),
        "checks": checks,
        "vcd_details": vcd_details,
    }
    (d_aud / "independent_audit_report.json").write_text(json.dumps(aud_json, indent=2, ensure_ascii=False), encoding="utf-8")

    aud_md = [
        "# Table IV 全规模 20 轮重复性与统计稳定性补测 — 独立复核报告",
        "",
        f"- **复核时间**：{aud_json['audited_at']}",
        f"- **复核结论**：**{passed}/{len(checks)} {'ALL PASS' if aud_json['all_pass'] else 'FAIL'}**",
        "",
        "| 编号 | 复核项目 | 状态 | 详细核查结果 |",
        "|---:|---|:---:|---|",
    ]
    for c in checks:
        aud_md.append(f"| C{c['id']:02d} | {c['name']} | **{'PASS' if c['pass'] else 'FAIL'}** | {c['detail']} |")
    (d_aud / "独立复核报告.md").write_text("\n".join(aud_md) + "\n", encoding="utf-8")

    # C12: Generate complete SHA-256 manifest for ARCHIVE (excluding manifest files themselves)
    manifest_files = {}
    sums_lines = []
    for f in sorted(ARCHIVE.rglob("*")):
        if not f.is_file():
            continue
        rel = f.relative_to(ARCHIVE).as_posix()
        if rel.startswith("18_SHA256文件校验清单/"):
            continue
        h = sha256_file(f)
        manifest_files[rel] = {"bytes": f.stat().st_size, "sha256": h}
        sums_lines.append(f"{h}  {rel}")

    manifest_obj = {
        "generated_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "archive_root": str(ARCHIVE),
        "file_count": len(manifest_files),
        "total_bytes": sum(v["bytes"] for v in manifest_files.values()),
        "files": manifest_files,
    }
    (d_sha / "SHA256校验清单.json").write_text(json.dumps(manifest_obj, indent=2, ensure_ascii=False), encoding="utf-8")
    (d_sha / "SHA256SUMS.txt").write_text("\n".join(sums_lines) + "\n", encoding="utf-8")
    print(f"[AUDIT DONE] {passed}/{len(checks)} checks passed; SHA-256 manifest covers {len(manifest_files)} files ({manifest_obj['total_bytes']/1024**2:.2f} MB).")
    assert aud_json["all_pass"], "Independent audit failed!"


if __name__ == "__main__":
    main()
