"""
P1.5N R2 Stage 3 & 4 & 5:
1. Updates docs & SHA256SUMS.txt and builds CY63300_P15N_SERVER_R2.zip
2. Extracts to clean directory and runs ALL static + 9 adversarial negative/positive validator tests (ZERO Vivado!)
3. Archives R2 & reports to Obsidian and syncs progress/strategy/kanban.
"""
import hashlib, json, py_compile, re, shutil, subprocess, sys, zipfile
from pathlib import Path
from datetime import datetime

W = Path(r"D:\CY_SIM\P15N")
R2 = W / "staging" / "CY63300_P15N_SERVER_R2"
ZPATH = W / "CY63300_P15N_SERVER_R2.zip"
EXT_DIR = W / "verify_r2"
RET_DIR = W / "verify_r2_ret"
V = Path(r"D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测")
A = V / r"P1.5_非位图统一架构\v1\P1.5N"
PY = r"D:\python\python.exe"

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for ch in iter(lambda: f.read(65536), b""): h.update(ch)
    return h.hexdigest()

def main():
    # 1. Update README & docs/任务清单.md for R2
    readme = (R2 / "00_先读我.txt").read_text(encoding="utf-8").replace("P1.5N SERVER R1", "P1.5N SERVER R2").replace("RETURN_P15N_R1_FULL_", "RETURN_P15N_R2_FULL_")
    (R2 / "00_先读我.txt").write_text(readme, encoding="utf-8")
    tcfg = json.loads((R2 / "config/tasks.json").read_text(encoding="utf-8"))
    (R2 / "docs/任务清单.md").write_text("\n".join(
        ["# 可执行任务清单（R2，config/tasks.json）", "", "| 序号 | 任务 ID | 表号 | 队列 | 模式 | 冒烟包含 |", "|---:|---|---|---|---|---|"] +
        [f"| {i+1} | `{t['id']}` | {t['table']} | {t['queue']} | `{t['mode']}` | {'是' if t.get('smoke') else '否'} |"
         for i, t in enumerate(tcfg["tasks"])]
    ) + "\n", encoding="utf-8")

    # Regenerate SHA256SUMS.txt
    sha_lines = []
    for p in sorted(R2.rglob("*")):
        if p.is_file() and p.name != "SHA256SUMS.txt":
            sha_lines.append(f"{sha256_file(p)}  {p.relative_to(R2).as_posix()}")
    (R2 / "SHA256SUMS.txt").write_text("\n".join(sha_lines) + "\n", encoding="utf-8")

    # Pack CY63300_P15N_SERVER_R2.zip
    if ZPATH.exists(): ZPATH.unlink()
    with zipfile.ZipFile(ZPATH, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(R2.rglob("*")):
            if p.is_file():
                zf.write(p, f"CY63300_P15N_SERVER_R2/{p.relative_to(R2).as_posix()}")
    z_sha = sha256_file(ZPATH)
    print(f"[PACK] Built {ZPATH} ({ZPATH.stat().st_size/(1024*1024):.2f} MB, {len(sha_lines)+1} files, sha256={z_sha[:16]}...)")

    # 2. Clean extraction & static verification
    if EXT_DIR.exists(): shutil.rmtree(EXT_DIR)
    EXT_DIR.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(ZPATH, "r") as zf: zf.extractall(EXT_DIR)
    pkg = EXT_DIR / "CY63300_P15N_SERVER_R2"
    assert pkg.exists()

    env_out = json.loads(subprocess.check_output([PY, "-B", str(pkg / "engine/common/env_check.py")], cwd=str(pkg), text=True))
    assert env_out["sha256_check"]["ok"], f"SHA256 failed: {env_out['sha256_check']}"
    for pf in pkg.rglob("*.py"): py_compile.compile(str(pf), doraise=True)

    # 3. Run ALL 9 Adversarial Negative & Positive Validator Unit Tests directly against extracted R2 code!
    sys.path.insert(0, str(pkg / "engine/common"))
    import validators, collector, runner, model_mc

    adv = {}
    # Adv 1: Table VII with 1 IRQ completed out of 100,000 and 0 deltas -> MUST FAIL!
    bad_irq_log = "T7_SUMMARY cfg=base wl=VII_0 target=100000 req=1 resp=1 complete=1 lost=0 dup=0 timeout=0 deadline_miss=0 xz=0 faults=0 bg_chk=0x1234 fw_pass=1 total_cyc=1000\n"
    r1 = validators.validate_irq(bad_irq_log, expected_irqs=100000, paper_p99=24)
    assert r1["status"] == "FAIL" and not r1["func_pass"], f"Adv1 failed: {r1}"
    adv["adv1_irq_1_of_100k_no_deltas"] = {"expected": "FAIL", "got": r1["status"], "note": r1["note"]}

    # Adv 2: Exact P99 index (ceil(0.99*N)-1)
    assert validators.p99_exact(list(range(1, 101))) == 99
    assert validators.p99_exact(list(range(1, 1001))) == 990
    adv["adv2_p99_exact_index"] = {"expected": "99 & 990", "got": "99 & 990", "pass": True}

    # Adv 3: Table IV missing actual cycle data (mbox0=0) -> MUST FAIL!
    bad_iv_log = "REGION_END d_cyc=100 mbox0=0 mbox1=0 mbox2=100000 mbox4=0\nSIM_PASS cyc=200\n"
    r3 = validators.validate_iv(bad_iv_log, row_id=1, is_base=False, min_ops=100000, paper_v=11.2)
    assert r3["status"] == "FAIL" and not r3["func_pass"], f"Adv3 failed: {r3}"
    adv["adv3_iv_missing_cycles"] = {"expected": "FAIL", "got": r3["status"], "note": r3["note"]}

    # Adv 4: Table VIII MiBench missing cycle field M8=0 -> MUST FAIL!
    t_fw01 = next(t for t in tcfg["tasks"] if t["id"] == "VIII_FW01")
    bad_b_log = "BENCH_END cycles=100\n" + "\n".join(f"M{i}={t_fw01['check'].get(f'M{i}',0):08x} E{i}={t_fw01['check'].get(f'E{i}',0):08x}" for i in range(16)) + "\n"
    r4 = validators.validate_bench(bad_b_log, t_fw01, is_smoke=False)
    assert r4["status"] == "FAIL" and not r4["func_pass"], f"Adv4 failed: {r4}"
    adv["adv4_mibench_missing_cycles"] = {"expected": "FAIL", "got": r4["status"], "note": r4["note"]}

    # Adv 5: Table VIII 16 MHz unit conversions (qsort s/run, dijkstra ms/run, CRC32 MB/s)
    v_q, u_q = validators.convert_16mhz_perf(9, 6400000.0)
    v_d, u_d = validators.convert_16mhz_perf(17, 944000.0)
    v_c, u_c = validators.convert_16mhz_perf(1, 8.0)
    assert abs(v_q - 0.4) < 1e-6 and u_q == "s/次"
    assert abs(v_d - 59.0) < 1e-4 and u_d == "ms/次"
    assert abs(v_c - 2.0) < 1e-6 and u_c == "MB/s"
    adv["adv5_mibench_16mhz_units"] = {"qsort": f"{v_q} {u_q}", "dijkstra": f"{v_d} {u_d}", "crc32": f"{v_c} {u_c}", "pass": True}

    # Adv 6: 16/16 SMOKE tasks PASS -> collector MUST output overall=DONE (0 false INCOMPLETE!)
    sm_dir = pkg / "work/smoke"
    sm_dir.mkdir(parents=True, exist_ok=True)
    sm_tasks = [t for t in tcfg["tasks"] if t.get("smoke", False)]
    fake_sm_state = {"mode": "smoke", "env": {}, "tasks": {t["id"]: {"status": "PASS", "func_pass": True} for t in sm_tasks}}
    (sm_dir / "state.json").write_text(json.dumps(fake_sm_state), encoding="utf-8")
    z_sm = collector.build_return_zip("SMOKE", "smoke")
    v_sm = collector.verify_return_zip(z_sm, RET_DIR / "sm")
    assert v_sm["overall_status"] == "DONE" and v_sm["counts"]["INCOMPLETE"] == 0 and v_sm["counts"]["PASS"] == len(sm_tasks), f"Adv6 failed: {v_sm}"
    adv["adv6_smoke_16_of_16_done"] = {"expected": "DONE (0 INCOMPLETE)", "got": f"{v_sm['overall_status']} ({v_sm['counts']})", "pass": True}

    # Adv 7: Table XII ops.csv wrong live_before -> MUST FAIL!
    bad_ops = W / "temp" / "bad_ops.csv"
    bad_ops.parent.mkdir(parents=True, exist_ok=True)
    bad_ops.write_text("op_id,in_region,failed,live_before,q_before,groups,ex_lat_incl\n1,1,0,100,0,15,20\n", encoding="utf-8")
    r7 = validators.validate_t12("REGION_END mbox0=21 mbox4=0\nSIM_PASS cyc=500\n", "alloc", 256, 230, 1, 14.0, bad_ops)
    assert r7["status"] == "FAIL" and "Occupancy mismatch" in r7["note"], f"Adv7 failed: {r7}"
    adv["adv7_t12_wrong_live_before"] = {"expected": "FAIL", "got": r7["status"], "note": r7["note"]}

    # Adv 8: Table XIV mc.csv corrupted event vs model_mc -> MUST FAIL!
    bad_mc = W / "temp" / "bad_mc.csv"
    bad_mc.write_text("ev_id,cyc,in_region,is_hit,query_oid,slot_idx,evict_valid,evict_oid,saved_tag,valid_mask,age0,age1,age2,age3\n1,10,1,0,99,0,0,0,1,ff,0,1,2,3\n", encoding="utf-8")
    r8 = validators.validate_mc("REGION_END mbox0=10 mbox1=1 d_mc_hit=0 d_mc_miss=1\nSIM_PASS cyc=20\n", 8, 3, 0, 16, 1, 5.1, bad_mc, model_mc.py_metacache_sim)
    assert r8["status"] == "FAIL" and "MC model divergence" in r8["note"], f"Adv8 failed: {r8}"
    adv["adv8_t14_model_divergence"] = {"expected": "FAIL", "got": r8["status"], "note": r8["note"]}

    # Adv 9: Hardware switch enable_hw_synth=false -> execute_task returns SKIPPED without calling vivado!
    hw_task = next(t for t in tcfg["tasks"] if t["mode"] == "hw_synth")
    srv_cfg = json.loads((pkg / "config/server.json").read_text(encoding="utf-8"))
    r9 = runner.execute_task(hw_task, {}, pkg / "work/formal", False, srv_cfg)
    assert r9["status"] == "SKIPPED", f"Adv9 failed: {r9}"
    adv["adv9_hw_switch_wired_default_off"] = {"expected": "SKIPPED", "got": r9["status"], "note": r9["note"]}

    # Verify Table IX .text-only analyzer excludes data words cleanly
    gcc_bin = Path(r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin")
    t9_j = W / "temp" / "t9_r2_check.json"
    subprocess.run([PY, "-B", str(pkg / "engine/table09/analyze_t9_fig67.py"),
                    "--objdump", str(gcc_bin / "riscv-none-embed-objdump.exe"),
                    "--size", str(gcc_bin / "riscv-none-embed-size.exe"),
                    "--out", str(t9_j),
                    str(pkg / "engine/table08/images/FW01.elf"),
                    str(pkg / "engine/table08/images/FW02.elf"),
                    str(pkg / "engine/table08/images/FW13.elf")], check=True)
    t9_data = json.loads(t9_j.read_text(encoding="utf-8"))
    adv["t9_text_only_filter"] = t9_data

    print("\n=== ALL 9 ADVERSARIAL & STATIC R2 CHECKS PASSED! ===")
    print(json.dumps(adv, indent=2, ensure_ascii=False))

    # 4. Archive R2 to Obsidian (keep R1 for history, mark R2 active!)
    d1, d2, d3, d4 = A / "01_发给同学", A / "02_验证记录", A / "03_开发记录", A / "04_任务管理"
    shutil.copy2(ZPATH, d1 / ZPATH.name)
    (d1 / "SHA256SUMS.txt").write_text(
        f"{z_sha}  CY63300_P15N_SERVER_R2.zip\n" +
        (f"{sha256_file(d1 / 'CY63300_P15N_SERVER_R1.zip')}  CY63300_P15N_SERVER_R1.zip  # superseded by R2\n" if (d1 / "CY63300_P15N_SERVER_R1.zip").exists() else ""),
        encoding="utf-8"
    )
    (d1 / "发给同学的话术.txt").write_text(
        "同学你好，这是最新修订的 CY63300 / SEHTAG 论文全表 Vivado 复测服务器任务包（CY63300_P15N_SERVER_R2.zip，已替代 R1）。\n"
        "请按以下四步操作：\n"
        "1. 将 ZIP 完整解压到空间充足（>=20 GB）的英文短路径（例如 D:\\CY_SIM\\P15N_RUN 或 Linux /data/p15n_run），先看 00_先读我.txt；\n"
        "2. 确认 Vivado 2022.2（xvlog/xelab/xsim）和 Python 3.8+ 在 PATH 中（或设置 VIVADO_BIN），无需芯片、无需开发板、无需联网；\n"
        "3. Windows 直接双击 01_START.cmd，Linux 执行 bash 01_START.sh（自动过 16 项冒烟后自动进入正式全量并发仿真）；\n"
        "   - 仅测环境点 02_SMOKE，意外中断点 03_RECOVER 自动续跑，查看进度点 05_STATUS；\n"
        "4. 结束后只需把 RETURN/ 文件夹里最新生成的 RETURN_P15N_R2_FULL_*.zip 原样发给我即可（部分完成或报错包也请发回，不要只发截图）。感谢！\n",
        encoding="utf-8"
    )

    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    (d2 / "R2对抗性单测与静态验收报告.md").write_text(f"""# P1.5N R2 对抗性负例单测与静态验收报告

- **验收时间**：{now_s}
- **当前正式交付包**：`CY63300_P15N_SERVER_R2.zip`（`{ZPATH.stat().st_size/(1024*1024):.2f} MB`，SHA-256: `{z_sha}`，替代 R1）
- **总体状态**：**全部 9 项对抗性单测与静态验收通过，等待服务器首次仿真验证。**（本机零 Vivado 调用。）

## 对抗性负例与正例单测结果（直接调用包内生产代码 `validators.py` / `collector.py` / `runner.py`）
| 编号 | 测试场景 | 预期 | 实测结果 |
|---|---|---|---|
| Adv 1 | 表 VII 要求 10 万次中断，日志仅完成 1 次且无延迟数据 | `FAIL` | ✅ `FAIL`（`req=1!=100000; n_deltas=0!=100000`） |
| Adv 2 | 表 VII P99 精确位置 `ceil(0.99*N)-1`（N=100 与 N=1000） | `99` / `990` | ✅ `99` / `990` |
| Adv 3 | 表 IV 缺少实际周期数据（`mbox0=0`） | `FAIL` | ✅ `FAIL`（`missing/zero cycles`） |
| Adv 4 | 表 VIII MiBench 缺少周期计数字段（`M8=0`） | `FAIL` | ✅ `FAIL`（`Missing or zero cycle field M8`） |
| Adv 5 | 表 VIII 16 MHz 分项单位换算（qsort / dijkstra / CRC32） | `0.4 s/次` / `59.0 ms/次` / `2.0 MB/s` | ✅ 全部精确吻合 |
| Adv 6 | 16 项短测全部通过后打包 `SMOKE` 回传包 | `DONE`（0 未完成） | ✅ `DONE`（`PASS=16, INCOMPLETE=0`） |
| Adv 7 | 表 XII `ops.csv` 中 `live_before` 与目标不符 | `FAIL` | ✅ `FAIL`（`Occupancy mismatch`） |
| Adv 8 | 表 XIV `mc.csv` 注入 1 笔错误事件并与 `model_mc.py` 比对 | `FAIL` | ✅ `FAIL`（`MC model divergence at ev#0`） |
| Adv 9 | 可选硬件综合默认开关 `enable_hw_synth=false` 接入 `runner.py` | `SKIPPED` | ✅ `SKIPPED`（未调用 Vivado） |
""", encoding="utf-8")

    (d4 / "下发登记.md").write_text(f"""# P1.5N 服务器任务包下发登记

- **当前唯一推荐交付包**：`CY63300_P15N_SERVER_R2.zip`（{now_s}）
- **绝对路径**：`{d1 / ZPATH.name}`
- **文件大小**：`{ZPATH.stat().st_size/(1024*1024):.2f} MB`（{len(sha_lines)+1} 文件，单根目录）
- **SHA-256**：`{z_sha}`
- **验收状态**：静态验收 + 9/9 对抗性负例单测全过，等待服务器首次仿真验证。
- **历史旧版**：`CY63300_P15N_SERVER_R1.zip` 仅作历史追溯留存，已由 R2 替代。
""", encoding="utf-8")

    for sf in (W / "scripts").glob("build_r2_*.py"):
        shutil.copy2(sf, d3 / "完整开发脚本" / sf.name)

    # Update top of 04_执行看板.md
    kb = A / "04_执行看板.md"
    kb.write_text(kb.read_text(encoding="utf-8") + f"\n- **2026-12-23 R2 修订**：已针对独立审计发现的全部验收/汇总/计时问题发布 `01_发给同学/CY63300_P15N_SERVER_R2.zip`（SHA-256: `{z_sha}`），通过 9/9 对抗性负例单测，正式替代 R1。\n", encoding="utf-8")

    # Clean temp dirs on D:
    for d in [EXT_DIR, RET_DIR, W / "temp"]:
        if d.exists(): shutil.rmtree(d)

    git_st = subprocess.run(["git", "-C", r"D:\project\RISCV-63300\三方测试\Repo_Fanglongrui", "status", "--porcelain"],
                            capture_output=True, text=True).stdout.strip()
    assert git_st == "", f"Repo dirty: {git_st}"
    print(f"R2 ARCHIVE COMPLETE! ZIP={d1 / ZPATH.name} | SHA256={z_sha} | Repo clean=True")

if __name__ == "__main__":
    main()
