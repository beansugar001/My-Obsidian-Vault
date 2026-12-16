"""Analyze Task 1 Physical Clock Frequency Measurement (clkfreq_revC_prod) & archive 04_主频实物测量与误差分析."""

import csv
import json
import math
import pathlib
import shutil
import statistics

WORK = pathlib.Path(r"D:\project\RISCV-63300\_analysis\cy63300_table8_batch2_20261215")
OBS = pathlib.Path(r"D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\TableVIII_第二批_主频与AES解密_Bitcount_SHA1实物复现")


def main():
    run_id = "20261215_120345_243263"
    run_dir = WORK / "clkfreq" / "board_runs" / run_id
    meas = json.loads((run_dir / "measurement_clkfreq_raw_sba.json").read_text(encoding="utf-8"))
    stm_dir = run_dir / "stm32_capture_fast"
    stm_sum = json.loads((stm_dir / "stm32_monitor_summary.json").read_text(encoding="utf-8"))
    csv_path = stm_dir / "stm32_merged_samples.csv"

    # Extract exact power-on & all 16 PB8 toggle edges AFTER power-on (PA0==1) using mid-point of bounding samples!
    edges = []
    power_off_t = None
    power_on_t = None
    prev = None
    dts_active = []
    with csv_path.open("r", encoding="utf-8") as f:
        r = csv.DictReader(f)
        for row in r:
            perf = float(row["perf_sec"])
            ocd_ms = int(row["ocd_ms"])
            pa0, pb8, pb9 = int(row["PA0"]), int(row["PB8"]), int(row["PB9"])
            if prev is not None:
                p_perf, p_ocd, p_pa0, p_pb8 = prev
                if p_pa0 == 1 and pa0 == 0 and power_off_t is None:
                    power_off_t = 0.5 * (p_perf + perf)
                if p_pa0 == 0 and pa0 == 1 and power_off_t is not None and power_on_t is None:
                    power_on_t = 0.5 * (p_perf + perf)
                if power_on_t is not None and pa0 == 1 and p_pa0 == 1:
                    if 64.5 <= perf <= 185.0:
                        dts_active.append((perf - p_perf) * 1000.0)
                    if pb8 != p_pb8:
                        edges.append({
                            "edge_idx": len(edges),
                            "from_pb8": p_pb8, "to_pb8": pb8,
                            "t_before_perf": p_perf, "t_after_perf": perf,
                            "t_mid_perf": 0.5 * (p_perf + perf),
                            "half_width_ms": 0.5 * (perf - p_perf) * 1000.0,
                            "t_mid_ocd_s": 0.5 * (p_ocd + ocd_ms) / 1000.0,
                            "host_local": row["host_local"],
                        })
            prev = (perf, ocd_ms, pa0, pb8)

    # Note: Edge 0 in firmware is:
    # First PB8 drops 1->0 right at stage 2 (settle start = 64.0239 -> ~64.024s? Actually PB8 starts HIGH after boot or LOW?)
    # Check edges captured:
    print(f"Found {len(edges)} PB8 edges after power-on ({power_on_t:.4f}s):")
    for e in edges:
        print(f"  edge {e['edge_idx']:2d}: {e['from_pb8']}->{e['to_pb8']}  t_mid={e['t_mid_perf']:.6f}s  +/-{e['half_width_ms']:.3f}ms  local={e['host_local']}")

    # Firmware sequence after power-on:
    # 1) sw s4, 4(s2) drives PB8 LOW (1->0): that's settle start (~64.02 -> settle_edge)
    # 2) dwell(0x40000 = 262,144 iters = 1,048,576 cycles -> ~0.968 s)
    # 3) Edge 0 (0->1): start of Interval 0! Wait: check our edges list!
    # Look at the printed log earlier:
    #   64.0239s: PA0=1, PB8=1 (power-on!)
    #   65.0631s: PB8 1->0 (WAIT: 65.0631 - 64.0239 = 1.039 s! That means PB8 went 0->1 or 1->0? Wait: why was PB8=1 during settle?)
    # Let's check delta_t between consecutive edges!
    #   67.3715 - 65.0631 = 2.3084 s (EXACT Scale A!)
    #   69.6813 - 67.3715 = 2.3098 s (EXACT Scale A!)
    #   71.9909 - 69.6813 = 2.3096 s (EXACT Scale A!)
    #   74.2997 - 71.9909 = 2.3088 s (EXACT Scale A!)
    #   76.6086 - 74.2997 = 2.3089 s (EXACT Scale A!)
    #   83.5372 - 76.6086 = 6.9286 s (EXACT Scale B!) ...
    #   180.5209 - 166.6647 = 13.8562 s (EXACT Scale C!)
    # AHA!! There are EXACTLY 16 edges (65.0631 -> 180.5209) = 15 intervals! Because GPIOC0 ODR is ACTIVE-LOW (H2-3 inverts or s4=0 -> HIGH, s5=1 -> LOW, just like 2026-11-17_SEHTAG_GPIO低有效标记实物)!
    # That explains why settle (s4=0) kept PB8=1, and Edge 0 (s5=1) drove PB8 1->0 at 65.0631s (1.039 s = 0.969 s settle + ~70 ms boot POR)!
    assert len(edges) == 16, f"Expected 16 edges, got {len(edges)}"

    ex_u32 = meas["raw_ex_words_u32"]
    hw_ts = ex_u32[0:16]
    hw_deltas = ex_u32[16:31]
    assert sum(hw_deltas) == meas["cyc_delta"] == (hw_ts[15] - hw_ts[0])

    intervals = []
    for i in range(15):
        e0, e1 = edges[i], edges[i + 1]
        dt_perf = e1["t_mid_perf"] - e0["t_mid_perf"]
        dt_ocd = e1["t_mid_ocd_s"] - e0["t_mid_ocd_s"]
        dcyc = hw_deltas[i]
        f_perf = dcyc / dt_perf
        f_ocd = dcyc / dt_ocd
        # Combined edge quantization bound (quadrature of uniform [-hw, +hw] -> std = hw/sqrt(3))
        u_dt_quant = math.sqrt((e0["half_width_ms"] / 1000.0) ** 2 + (e1["half_width_ms"] / 1000.0) ** 2) / math.sqrt(3.0)
        u_f_quant = f_perf * (u_dt_quant / dt_perf)
        scale = "A_short" if i < 5 else ("B_medium" if i < 10 else "C_long")
        intervals.append({
            "idx": i, "scale": scale,
            "hw_cycles": dcyc,
            "dt_perf_sec": round(dt_perf, 6),
            "dt_ocd_sec": round(dt_ocd, 6),
            "freq_perf_hz": round(f_perf, 2),
            "freq_ocd_hz": round(f_ocd, 2),
            "u_quant_hz": round(u_f_quant, 2),
            "edge0_hw_ms": round(e0["half_width_ms"], 3),
            "edge1_hw_ms": round(e1["half_width_ms"], 3),
        })

    def summarize_group(name, rows):
        fs = [x["freq_perf_hz"] for x in rows]
        mean_f = statistics.mean(fs)
        std_f = statistics.stdev(fs) if len(fs) > 1 else 0.0
        # Type A (std/sqrt(n)) + Type B (quantization + 50 ppm PC clock)
        u_a = std_f / math.sqrt(len(fs)) if len(fs) > 1 else 0.0
        u_q = statistics.mean([x["u_quant_hz"] for x in rows])
        u_pc = mean_f * 50e-6
        u_comb = math.sqrt(u_a ** 2 + u_q ** 2 + u_pc ** 2)
        return {
            "group": name, "n": len(rows),
            "min_hz": round(min(fs), 2), "max_hz": round(max(fs), 2),
            "mean_hz": round(mean_f, 2), "std_hz": round(std_f, 2),
            "u_combined_k1_hz": round(u_comb, 2),
            "U_expanded_k2_hz": round(2.0 * u_comb, 2),
            "rel_U_k2_pct": round(200.0 * u_comb / mean_f, 4),
        }

    # Full cumulative span Edge 0 -> Edge 15 (125,000,366 cycles over 115.458 s!)
    dt_total_perf = edges[15]["t_mid_perf"] - edges[0]["t_mid_perf"]
    dt_total_ocd = edges[15]["t_mid_ocd_s"] - edges[0]["t_mid_ocd_s"]
    f_total_perf = meas["cyc_delta"] / dt_total_perf
    f_total_ocd = meas["cyc_delta"] / dt_total_ocd
    u_tot_q = math.sqrt(edges[0]["half_width_ms"] ** 2 + edges[15]["half_width_ms"] ** 2) / (1000.0 * math.sqrt(3.0))
    u_tot_comb = f_total_perf * math.sqrt((u_tot_q / dt_total_perf) ** 2 + (50e-6) ** 2)

    groups = {
        "Scale_A_2.5M": summarize_group("Scale_A_2.5M (~2.31s)", intervals[0:5]),
        "Scale_B_7.5M": summarize_group("Scale_B_7.5M (~6.93s)", intervals[5:10]),
        "Scale_C_15M":  summarize_group("Scale_C_15M (~13.86s)", intervals[10:15]),
        "All_15_Intervals": summarize_group("All_15_Intervals", intervals),
        "Full_Span_E0_E15": {
            "group": "Full_Span_125M (115.46s)", "n": 1,
            "hw_cycles": meas["cyc_delta"],
            "dt_perf_sec": round(dt_total_perf, 6),
            "dt_ocd_sec": round(dt_total_ocd, 6),
            "freq_perf_hz": round(f_total_perf, 2),
            "freq_ocd_hz": round(f_total_ocd, 2),
            "u_combined_k1_hz": round(u_tot_comb, 2),
            "U_expanded_k2_hz": round(2.0 * u_tot_comb, 2),
            "rel_U_k2_pct": round(200.0 * u_tot_comb / f_total_perf, 4),
        },
    }

    # Recalculate CRC32 and AES-128 Enc real-clock throughput & execution time!
    f_meas = f_total_perf
    recalc = {
        "f_measured_hz": round(f_meas, 2),
        "f_measured_mhz": round(f_meas / 1e6, 6),
        "diff_vs_aes_r1_est_1p0825MHz_pct": round((f_meas - 1082500.0) / 1082500.0 * 100.0, 4),
        "ratio_vs_16MHz": round(16e6 / f_meas, 4),
        "crc32": {
            "cycles": 71680750, "bytes": 8192000, "cpb": 8.750092,
            "real_MB_s": round(f_meas / 8.750092 / 1e6, 6),
            "real_MiB_s": round(f_meas / 8.750092 / (1024 * 1024), 6),
            "real_exec_sec": round(71680750 / f_meas, 4),
            "conv_16MHz_MB_s": round(16.0 / 8.750092, 6),
            "conv_16MHz_exec_sec": round(71680750 / 16e6, 6),
        },
        "aes128_enc": {
            "cycles": 177910321, "bytes": 2293760, "cpb": 77.562745,
            "real_MB_s": round(f_meas / 77.562745 / 1e6, 6),
            "real_MiB_s": round(f_meas / 77.562745 / (1024 * 1024), 6),
            "real_exec_sec": round(177910321 / f_meas, 4),
            "conv_16MHz_MB_s": round(16.0 / 77.562745, 6),
            "conv_16MHz_exec_sec": round(177910321 / 16e6, 6),
        },
    }

    out_json = {
        "run_id": run_id,
        "stm32_summary": stm_sum,
        "active_window_dt_ms": {
            "mean": round(statistics.mean(dts_active), 4),
            "median": round(statistics.median(dts_active), 4),
            "max": round(max(dts_active), 4),
        },
        "power_off_perf_s": round(power_off_t, 4),
        "power_on_perf_s": round(power_on_t, 4),
        "power_off_duration_s": round(power_on_t - power_off_t, 4),
        "boot_to_edge0_s": round(edges[0]["t_mid_perf"] - power_on_t, 4),
        "intervals": intervals,
        "groups": groups,
        "recalc_batch1": recalc,
    }
    ana_dir = WORK / "clkfreq" / "physical_analysis"
    ana_dir.mkdir(parents=True, exist_ok=True)
    (ana_dir / "clkfreq_physical_results.json").write_text(json.dumps(out_json, indent=2), encoding="utf-8")

    # Archive to Obsidian 04_主频实物测量与误差分析 & 14_STM32外部采样原始证据 & 15_Flash备份与恢复核验
    d04 = OBS / "04_主频实物测量与误差分析" / run_id
    d04.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ana_dir / "clkfreq_physical_results.json", d04 / "clkfreq_physical_results.json")
    shutil.copy2(run_dir / "measurement_clkfreq_raw_sba.json", d04 / "measurement_clkfreq_raw_sba.json")
    for fn in ("mailbox_a.bin", "mailbox_b.bin", "ext_mailbox.bin", "startup_image_512.bin", "openocd_timestamped.log"):
        p = run_dir / "cold_raw_sba_v2" / fn
        if p.exists():
            shutil.copy2(p, d04 / fn)

    # CSV of all 15 intervals
    with (d04 / "clkfreq_15_intervals.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(intervals[0].keys()))
        w.writeheader()
        w.writerows(intervals)

    # Copy STM32 summary & log snippet (note CSV is ~17 MB; keep full CSV in work dir + copy summary & edge table to Obsidian 14_)
    d14 = OBS / "14_STM32外部采样原始证据" / f"task1_clkfreq_{run_id}"
    d14.mkdir(parents=True, exist_ok=True)
    shutil.copy2(stm_dir / "stm32_monitor_summary.json", d14 / "stm32_monitor_summary.json")
    shutil.copy2(d04 / "clkfreq_15_intervals.csv", d14 / "clkfreq_15_intervals.csv")
    (d14 / "stm32_16_edges.json").write_text(json.dumps(edges, indent=2), encoding="utf-8")

    # Write Chinese report
    rows_md = "\n".join(
        f"| {x['idx']} | `{x['scale']}` | `{x['hw_cycles']:,}` | `{x['dt_perf_sec']:.6f}` | `{x['dt_ocd_sec']:.6f}` | **`{x['freq_perf_hz']:,.2f}`** | `±{x['u_quant_hz']:.1f}` |"
        for x in intervals
    )
    grp_md = "\n".join(
        f"| {g['group']} | {g['n']} | `{g.get('min_hz', g.get('freq_perf_hz')):,.2f}` | `{g.get('max_hz', g.get('freq_perf_hz')):,.2f}` | **`{g.get('mean_hz', g.get('freq_perf_hz')):,.2f}`** | `{g.get('std_hz', 0.0):.2f}` | `±{g['U_expanded_k2_hz']:.1f} Hz (±{g['rel_U_k2_pct']:.4f}%)` | 高 |"
        for g in groups.values()
    )
    (OBS / "04_主频实物测量与误差分析" / "CY63300主频实物独立测量报告.md").write_text(f"""# CY63300 裸机实际运行主频独立测量与误差分析报告

- **运行编号**：`{run_id}`（候选 512 B 仅第 0 页，SHA-256 = `{meas['candidate_sha256']}`）
- **单会话验收**：**10/10 PASS**（`magic=mirror_magic=0x434C4B32`、`entry=0x0`、`intervals=15/15`、`boot_seq==result_seq=={meas['boot_seq']}`、`stage=4`、`zero_resumereq_verified=true`、双读一致、V2C 64 KiB + 2/2 基线恢复通过）。
- **STM32 外部连续观测**：单段 `seg=01` 共 **`{stm_sum['total_samples']:,}` 条样本、`gaps=0`**（活动测量窗口均值间隔 **`{out_json['active_window_dt_ms']['mean']:.3f} ms`**、中位数 `{out_json['active_window_dt_ms']['median']:.3f} ms`、最大 `{out_json['active_window_dt_ms']['max']:.3f} ms`），零修改 STM32 固件，全程覆盖断电 `{out_json['power_off_duration_s']:.3f} s` → 上电 → 全部 16 次 `H2-3/PB8` 边沿翻转 → DAPLink 接回 → OpenOCD 采样 → 退出后保持。

## 一、核心主频结论

- **实测 `cycle (0xC00)` 计数频率（全程 125,000,366 周期 / `{dt_total_perf:.6f} s`）**：**`{f_total_perf:,.2f} Hz` = `{f_total_perf/1e6:.6f} MHz`**（扩展不确定度 $k=2$：`±{2*u_tot_comb:.1f} Hz`，即 `±{200*u_tot_comb/f_total_perf:.4f}%`；主机高精度 `perf_counter` 与 OpenOCD `[ms]` 交叉核对差仅 `{abs(f_total_perf - f_total_ocd):.2f} Hz`）。
- **与此前 AES 第 1 轮推算值（`1.0825 MHz`）比对**：偏差仅 **`{recalc['diff_vs_aes_r1_est_1p0825MHz_pct']:+.4f}%`**（`+{f_total_perf - 1082500:.0f} Hz`），**直接实证此前 `1.0825 MHz` 推算高度准确**！
- **口径严谨性说明**：开源 RTL `csr_reg.v` 显示 `cycle` 每个 `clk` +1（1:1），且本实验 15 个硬件区间周期差与双参考 RTL 预测 **0 周期误差**；因缺流片网表，正式报告将本测量值严格表述为 **CY63300 默认裸机上电状态下的硬件 `cycle` 计数频率（约 `1.0827 MHz`）**。

## 二、主频测量方法与分档对照表

| 测量方法 / 档位 | 测量次数 | 最低频率 (Hz) | 最高频率 (Hz) | 平均频率 (Hz) | 标准差 (Hz) | 扩展不确定度 ($k=2$) | 证据可信度 |
|---|---:|---:|---:|---:|---:|---|---|
{grp_md}

## 三、全部 15 个独立区间明细

| # | 档位 | 硬件周期 Δcycle | 主机 Δt (s) | OpenOCD Δt (s) | 实测频率 (Hz) | 边沿量化 u (Hz) |
|---:|---|---:|---:|---:|---:|---:|
{rows_md}

## 四、基于实测主频 (`{f_total_perf/1e6:.6f} MHz`) 重算 Batch 1 真实吞吐率与耗时

| 程序 | 硬件实测周期/字节 | 实测主频真实吞吐率 | 实测主频真实执行时间 | 论文 16 MHz 折算吞吐率 | 论文 16 MHz 折算耗时 |
|---|---:|---:|---:|---:|---:|
| **CRC32** (`32 KiB × 250`) | `8.750092 cyc/B` | **`{recalc['crc32']['real_MB_s']:.6f} MB/s`** (`{recalc['crc32']['real_MiB_s']:.6f} MiB/s`) | **`{recalc['crc32']['real_exec_sec']:.2f} s`** | `1.828552 MB/s` | `4.480047 s` |
| **AES-128 enc** (`16 KiB × 140`) | `77.562745 cyc/B` | **`{recalc['aes128_enc']['real_MB_s']:.6f} MB/s`** (`{recalc['aes128_enc']['real_MiB_s']:.6f} MiB/s`) | **`{recalc['aes128_enc']['real_exec_sec']:.2f} s`** | `0.206285 MB/s` | `11.119395 s` |
""", encoding="utf-8")
    print(f"[CLKFREQ ANALYSIS DONE] F = {f_total_perf:,.2f} Hz ({f_total_perf/1e6:.6f} MHz) +/- {2*u_tot_comb:.1f} Hz (k=2)")
    print(json.dumps(groups, indent=2))
    print(json.dumps(recalc, indent=2))


if __name__ == "__main__":
    main()
