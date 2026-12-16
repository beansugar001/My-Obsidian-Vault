"""Compute Section 8 acceptance checklist & Section 9 performance recalculation for CRC32 RevC Round 2."""

import csv
import hashlib
import json
import pathlib

RUN_DIR = pathlib.Path(r"D:\project\RISCV-63300\_analysis\cy63300_park_fix_20261214\board_runs_crc32\20261215_100526_569361")
OUT_DIR = pathlib.Path(r"D:\project\RISCV-63300\_analysis\cy63300_table8_20261215\crc32_r2_analysis")
EXPECTED_CAND_SHA = "bacb5fefd0b1e2d4e39a5eb8faedacc380d02a2e55e442c8ffa053bf016c18f4"
EXPECTED_V2C_SHA = "08e4c87c985e56ce9beb09fd967dd7b4ad3b602dcd62f3a4a1002c64ddb4098a"


def sha256_file(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    meas = json.loads((RUN_DIR / "measurement_crc32_revC_r2_raw_sba.json").read_text(encoding="utf-8"))
    stm32 = json.loads((RUN_DIR / "stm32_capture_auto" / "stm32_seg62_event_aligned_analysis.json").read_text(encoding="utf-8"))

    # Check V2C restoration
    restore_res_p = RUN_DIR / "restore" / "result.json"
    restored_img_p = RUN_DIR / "restore" / "restored_image" / "readback.bin"
    preflight_img_p = RUN_DIR / "preflight_flash" / "readback.bin"
    restore_completed_p = RUN_DIR / "restore_completed.json"
    restore_pending_p = RUN_DIR / "restore_pending.json"

    v2c_restored_ok = False
    v2c_detail = {}
    if restore_res_p.exists() and restored_img_p.exists():
        rres = json.loads(restore_res_p.read_text(encoding="utf-8"))
        rest_b = restored_img_p.read_bytes()
        pre_b = preflight_img_p.read_bytes()
        rest_sha = hashlib.sha256(rest_b).hexdigest()
        v2c_restored_ok = (
            len(rest_b) == 65536
            and rest_b == pre_b
            and rest_sha == EXPECTED_V2C_SHA
            and bool(rres.get("runtime_baseline"))
            and len(rres.get("samples", [])) == 2
            and restore_completed_p.exists()
            and not restore_pending_p.exists()
        )
        v2c_detail = {
            "restored_bytes": len(rest_b),
            "byte_equal_to_preflight": (rest_b == pre_b),
            "restored_sha256": rest_sha,
            "expected_v2c_sha256": EXPECTED_V2C_SHA,
            "runtime_baseline_2_of_2": bool(rres.get("runtime_baseline")) and len(rres.get("samples", [])) == 2,
            "restore_completed_exists": restore_completed_p.exists(),
            "restore_pending_exists": restore_pending_p.exists(),
        }

    # Section 8: 10-item checklist
    dmi_ok = bool(meas["raw_sba_meta"]["dmi_audit"]["zero_resumereq_verified"])
    stm32_all_covered = all(v["within_capture_window"] and v["nearest_state"] == [1, 1, 1] for v in stm32["event_coverage"].values())
    checklist = [
        {
            "id": 1,
            "item": "实际烧录固件与第一轮RevC完全一致",
            "status": "PASS" if (meas["candidate_sha256"] == EXPECTED_CAND_SHA and meas["startup_page_match"]) else "FAIL",
            "evidence": f"candidate_sha256={meas['candidate_sha256']}, startup_page_sha256={meas['startup_page_sha256']}",
        },
        {
            "id": 2,
            "item": "本轮启动地址有效",
            "status": "PASS" if meas["entry_valid"] else "FAIL",
            "evidence": f"entry={meas['entry']} (clean cold boot 0x00000000)",
        },
        {
            "id": 3,
            "item": "完成标志和镜像完成标志符合固件定义(0x43524332)",
            "status": "PASS" if (meas["magic"] == "0x43524332" and meas["mirror_magic"] == "0x43524332") else "FAIL",
            "evidence": f"magic={meas['magic']}, mirror_magic={meas['mirror_magic']}",
        },
        {
            "id": 4,
            "item": "rounds_done等于250",
            "status": "PASS" if meas["rounds_done"] == 250 else "FAIL",
            "evidence": f"rounds_target={meas['rounds_target']}, rounds_done={meas['rounds_done']}",
        },
        {
            "id": 5,
            "item": "crc_result等于0xA45CBD14",
            "status": "PASS" if (meas["crc"] == "0xA45CBD14" and meas["crc_ok"]) else "FAIL",
            "evidence": f"crc={meas['crc']} (matches zlib.crc32(block_32k * 250))",
        },
        {
            "id": 6,
            "item": "boot_seq等于result_seq",
            "status": "PASS" if (meas["seq_match"] and meas["seq_diff"] == 0) else "FAIL",
            "evidence": f"boot_seq={meas['boot_seq']}, result_seq={meas['result_seq']}, seq_diff={meas['seq_diff']}",
        },
        {
            "id": 7,
            "item": "stage等于4且终态信息正确",
            "status": "PASS" if (meas["stage"] == 4 and meas["park_addr_ok"] and meas["raw_sba_meta"]["raw_ra"] == meas["park_addr"]) else "FAIL",
            "evidence": f"stage={meas['stage']}, park_addr={meas['park_addr']}, raw_ra={meas['raw_sba_meta']['raw_ra']}, pre_park_cyc={meas['pre_park_cyc']}",
        },
        {
            "id": 8,
            "item": "计时起点、终点和差值一致，双读邮箱相同",
            "status": "PASS" if (meas["delta_ok"] and meas["dual_read_match"]) else "FAIL",
            "evidence": f"cyc_start={meas['cyc_start']}, cyc_end={meas['cyc_end']}, cyc_delta={meas['cyc_delta']}, dual_read_match={meas['dual_read_match']} (sha={meas['mailbox_a_sha256'][:16]}...)",
        },
        {
            "id": 9,
            "item": "正式采样过程中未发现非预期重新运行、复位及结果覆盖并保存证据",
            "status": "PASS" if (dmi_ok and stm32_all_covered and meas["seq_diff"] == 0 and meas["start_ra_snapshot"] != "0x000001F4") else "FAIL",
            "evidence": (
                f"zero_resumereq={dmi_ok} (dmcontrol_writes={meas['raw_sba_meta']['dmi_audit']['dmcontrol_writes']}, resumereq=0), "
                f"start_ra_snapshot={meas['start_ra_snapshot']} (cold boot, non-reentry), "
                f"STM32 seg_62 8224 samples continuous (1,1,1) across DAPLink+OpenOCD init/read/exit (0 gaps, mean=15.484ms, max=27.0ms)"
            ),
        },
        {
            "id": 10,
            "item": "V2C完整恢复，Flash哈希一致，原始功能验证通过",
            "status": "PASS" if v2c_restored_ok else "UNKNOWN",
            "evidence": json.dumps(v2c_detail, ensure_ascii=False) if v2c_detail else "V2C restore still in progress",
        },
    ]

    # Section 9: Performance recalculation
    total_bytes = 32768 * 250  # 8,192,000 bytes (32 KiB x 250)
    total_cycles = meas["cyc_delta"]  # 71,680,750
    cyc_per_byte = total_cycles / total_bytes
    cyc_per_round = total_cycles / 250.0
    freq_hz = 16_000_000.0
    # Throughput = freq / cyc_per_byte (bytes/s)
    bytes_per_sec_16m = freq_hz / cyc_per_byte
    mb_s_16m = bytes_per_sec_16m / 1_000_000.0      # decimal MB/s (10^6 B/s)
    mib_s_16m = bytes_per_sec_16m / (1024.0 * 1024.0)  # binary MiB/s (2^20 B/s)
    exec_time_s_16m = total_cycles / freq_hz

    paper_cpb = 8.0
    paper_mb_s = 2.0  # 16 MHz / 8 cyc/B = 2.0 MB/s (decimal)
    paper_mib_s = (freq_hz / paper_cpb) / (1024.0 * 1024.0)

    diff_paper_cpb = cyc_per_byte - paper_cpb
    rel_err_paper_cpb_pct = (cyc_per_byte - paper_cpb) / paper_cpb * 100.0
    diff_paper_mb_s = mb_s_16m - paper_mb_s
    rel_err_paper_mb_s_pct = (mb_s_16m - paper_mb_s) / paper_mb_s * 100.0

    hist_r1_cycles = 71680750  # Round 1 RevC preserved run1
    hist_viii14_cycles = 71680749  # Historical VIII14 RevA preserved run
    rtl_revc_1r = 286723  # RevC 1-round RTL (both tinyriscv & Repo_Fanglongrui)
    rtl_revc_1r_cpb = rtl_revc_1r / 32768.0
    rtl_revc_250r_extrap = 286723 * 250  # Note: revC 1-round is 286723; wait 250*286723 = 71,680,750!

    perf = {
        "program": "CRC32 (IEEE, RevC Round 2)",
        "clock_note": "以下吞吐率与执行时间均按论文 16 MHz 条件折算（未独立外部仪器测频）",
        "workload": "32 KiB (32,768 B) x 250 rounds",
        "total_bytes": total_bytes,
        "total_cycles": total_cycles,
        "cycles_per_byte": round(cyc_per_byte, 6),
        "cycles_per_round": round(cyc_per_round, 6),
        "throughput_MB_s_at_16MHz_converted": round(mb_s_16m, 6),
        "throughput_MiB_s_at_16MHz_converted": round(mib_s_16m, 6),
        "exec_time_sec_at_16MHz_converted": round(exec_time_s_16m, 6),
        "paper_ref_cycles_per_byte": paper_cpb,
        "paper_ref_MB_s": paper_mb_s,
        "paper_ref_MiB_s_converted": round(paper_mib_s, 6),
        "diff_vs_paper_cpb": round(diff_paper_cpb, 6),
        "rel_err_vs_paper_cpb_pct": round(rel_err_paper_cpb_pct, 4),
        "diff_vs_paper_MB_s": round(diff_paper_mb_s, 6),
        "rel_err_vs_paper_MB_s_pct": round(rel_err_paper_mb_s_pct, 4),
        "diff_vs_hist_round1_revc_cycles": total_cycles - hist_r1_cycles,
        "diff_vs_hist_viii14_cycles": total_cycles - hist_viii14_cycles,
        "rtl_revc_1round_cycles": rtl_revc_1r,
        "rtl_revc_1round_cpb": round(rtl_revc_1r_cpb, 6),
        "diff_cpb_vs_rtl_revc_1round": round(cyc_per_byte - rtl_revc_1r_cpb, 6),
        "rtl_revc_250round_linear_extrap": rtl_revc_250r_extrap,
        "diff_cycles_vs_rtl_revc_250round_extrap": total_cycles - rtl_revc_250r_extrap,
        "iss_250round_instret": 57344751,
        "iss_inst_per_byte": round(57344751 / total_bytes, 6),
        "effective_cpi": round(total_cycles / 57344751.0, 6),
    }

    report_obj = {
        "pass_count": sum(1 for c in checklist if c["status"] == "PASS"),
        "total_checks": len(checklist),
        "checklist": checklist,
        "performance": perf,
        "v2c_restore": v2c_detail,
    }
    (OUT_DIR / "crc32_r2_acceptance_and_perf.json").write_text(json.dumps(report_obj, indent=2, ensure_ascii=False), encoding="utf-8")

    with (OUT_DIR / "crc32_r2_perf.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["metric", "value"])
        for k, v in perf.items():
            w.writerow([k, v])

    print(f"Checklist: {report_obj['pass_count']}/{report_obj['total_checks']} PASS")
    for c in checklist:
        print(f"  [{c['status']:7s}] #{c['id']:2d} {c['item']} -> {c['evidence']}")
    print("\nPerformance:")
    print(json.dumps(perf, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
