import csv
import hashlib
import json
import os
import shutil
import subprocess as sp
import time
import zipfile
from pathlib import Path

ROOT = Path(r"D:\project\RISCV-63300\_analysis\t13_fullcore_eval")
OBS_BASE = Path(r"D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测")
OBS_DST = OBS_BASE / "TableXIII_整核缓存容量资源频率与功耗补测"
PROG_MD = OBS_BASE / "CY63300_SEHTAG_论文复测进度表.md"
REPO_DIR = Path(r"D:\project\RISCV-63300\三方测试\Repo_Fanglongrui")


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_csv_list(p: Path):
    with p.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def write_reports():
    t1 = read_csv_list(ROOT / "00_paper" / "table1_paper_recalc.csv")
    t2 = read_csv_list(ROOT / "04_synth" / "table2_fullcore_resources.csv")
    t3 = read_csv_list(ROOT / "05_hier" / "table3_hier_metacache.csv")
    deltas = read_csv_list(ROOT / "05_hier" / "resource_deltas_and_per_entry.csv")
    sta_all = read_csv_list(ROOT / "06_sta" / "sta_all_18plus.csv")
    sta_stats = read_csv_list(ROOT / "06_sta" / "sta_seed_stats.csv")
    t5 = read_csv_list(ROOT / "07_power" / "table5_power_comparison.csv")
    pow_d = read_csv_list(ROOT / "07_power" / "power_deltas_4_8_16.csv")
    t6 = read_csv_list(ROOT / "09_joint" / "table6_joint_perf_resource_energy.csv")
    gate_e = read_csv_list(ROOT / "09_joint" / "gate_highconf_mc_energy.csv")
    t7 = read_csv_list(ROOT / "10_error" / "table7_error_attribution.csv")
    t14_24 = read_csv_list(ROOT / "03_reg" / "t14_cpu24_results.csv")
    reg_28 = read_csv_list(ROOT / "03_reg" / "reg_bench_results.csv")

    pow_by = {(r["cfg"], r["exp_class"], r["workload"], str(r["freq_mhz"])): r for r in t5}

    # --- 1. 实验报告.md ---
    rep = []
    rep.append("# CY63300 · SEHTAG 论文 Table XIII（不同 MetaCache 容量下完整 CPU 硬件资源、运行频率与功耗）独立复现实验报告\n")
    rep.append("**实验日期**：2026-12-14  \n"
               "**实验范围**：纯电脑端 RTL 仿真（Icarus Verilog v12 / ModelSim-Altera）、RISC-V GCC 8.3.0 交叉编译、Quartus II 13.1（Cyclone V `5CSEMA5F31C6`）综合/布局布线/多随机种子静态时序分析与三类 PowerPlay 功耗分析（**零实物芯片、零开发板操作**）。  \n"
               "**只读保护**：原始开源仓库 `Repo_Fanglongrui` 与此前 `t56_hw_eval` 及全部历史 Obsidian 归档均保持只读，零改动。  \n"
               "**跨平台声明**：本机未安装 Xilinx Vivado（无 Zynq-7020），使用 Intel Quartus II 13.1 Cyclone V 开展跨厂商完整 CPU 对照实验；**严禁将 Cyclone V ALM 直接等同于 Zynq-7020 6-LUT**。\n")

    rep.append("## 1. 实验总览与核心发现\n")
    rep.append("1. **先查清并修复了历史工程的 `CAP` 参数化硬编码缺陷（修复前后分开保存）**：审计发现此前 `t56_hw_eval` 的 `V3/V7` 中 `metacache_t4.v` 虽声明 `parameter N=`CAP`，但第 51–72 行查找与淘汰比较器硬编码为 8 路——传入 `CAP=4` 时越界产生 32 条告警与 `X` 态（`ws4` 重访 `0/4`），传入 `CAP=16` 时完全忽略第 8–15 项（`ws16` 重访 `0/16`）。在独立目录修复为真正参数化 4/8/16 路实现后，零编译告警，`ws4/8/16` 精确命中 `4/4`、`8/8`、`16/16`，且 `CAP=8` 与修复前逐拍零回归。\n"
               "2. **52 组完整 CPU RTL 功能回归 100% PASS（0 故障、0 X/Z）**：`BASE_CLEAN` + `V3_MC4/8/16` + `V7_MC4/8/16` 共 7 核完成 28 组 `CRC32 / AES128 / HAT / MetaCache` 基准回归（`28/28 PASS`），6 组 SEHTAG 核完成全部 24 组 `Table XIV` 等频四顺序（`round / cluster / pairs / shuffle`，WS16，1260 预热 + 10080 正式，种子 63300）整核测试（`24/24 PASS`），命中率与历史 `TableXIV_等频访问顺序对照` 逐笔一致。\n"
               "3. **23 组 Quartus 完整布局布线与多随机种子 STA 全部成功（23/23 OK）**：完成 18 组整核（`V3/V7 × MC4/8/16 × Seed 1/7/42`）+ 1 组 `BASE_CLEAN` + 4 组独立 MetaCache 单变量对照，且 `STA_100MHz / STA_50MHz / STA_45MHz / STA_Fmax` 分目录隔离留档，彻底杜绝覆盖问题与 V3/V7 混用问题。\n"
               "4. **单表项 FF 成本与论文惊人一致（误差 < 1.5%）**：尽管基础整核 FF 总量不同，但每增加 1 项 MetaCache 的整核 FF 增量——论文 `4→8/8→16/4→16` 为 **`50.50 / 47.88 / 48.75 FF/项`**（合计 `+585 FF`），我方 `V3` 实测为 **`49.75 / 48.12 / 48.67 FF/项`**（合计 **`+584 FF`，仅差 1 FF / -0.17%**），`V7` 实测为 **`49.00 / 49.62 / 49.42 FF/项`**（合计 `+593 FF`）。独立模块为 `~82 FF/项`，证实整核内跨层次常量传播折去约 `~33 FF/项` 高位常量，是整核增量精准对齐论文的物理根因。\n"
               "5. **首次实现 6/6 PowerPlay `High` 置信度（99.3%–99.4% 节点覆盖率）**：除完成 81 组无向量 / 固定翻转率（12.5%、25.0% @ 50 MHz & 45 MHz）/ 32 份专属 RTL VCD（`Low` 置信度，覆盖率 `13.3%–16.1%`）外，本轮进一步利用 `quartus_eda` 导出布局布线后门级网表 `q.vo` 并在本机 `ModelSim-Altera` 上完成全部 6 组配置的真实门级 VCD 仿真（`mc_sehtag` 全部 `pass=1`），将节点覆盖率提升至 **`99.3%–99.4%`**（引脚 `100%`、寄存器 `100%`、组合逻辑 `98.9%–99.0%`、未知态 `0.0%`），首次获得 **`High`** 置信度 PowerPlay 功耗报告！`V3` 核心动态功耗（@50 MHz）严格单调增长：**`30.58 → 33.42 (+2.84) → 41.57 (+8.15) mW`**（`0.71–1.02 mW/项 @ 50 MHz`，按时钟频率折算与论文 `1.38–1.50 mW/项 @ 100 MHz` 高度同量级）；`V7` 流水化后核心动态功耗更低：**`27.92 → 29.12 (+1.20) → 35.22 (+6.10) mW`**。\n")

    # Table 1
    rep.append("## 2. 表 1：论文 Table XIII 原始数据核对与复算\n")
    rep.append("核对论文 PDF 第 10、12、13 页（Section VI-A、VI-C、VI-H、Table V、VI、XI、XIII、XIV）：\n"
               "- **固定参数**：Xilinx Zynq-7020、Vivado 2022.2、100 MHz 目标时钟、Tinyriscv RV32IM Machine-mode、HAT 256 项、4-bit 标签、8 项隔离队列、最终标签感知 LRU 策略、Vectorless post-implementation 功耗估算。\n"
               "- **未披露（未知）条件**：精确标签感知权重公式、是否使用 BRAM 存储 HAT、MetaCache 内部确切字段位宽与端口级约束、Vivado 综合/实现具体策略名、4/16 项单独的 Fmax 数值。\n"
               "- **一致性核对**：Table XIII 8 项行（`5004 LUT / 3075 FF / 0.177 W`）与 Table VI 整核及 Table XI 256 项 HAT 行完全一致；Table VI 中 MetaCache 模块分层行（`422 LUT / 380 FF / +0.005 W`）与 Table XIII `4→8` 增量两倍（`358 LUT / 404 FF / 0.012 W`）略有非加性差，符合论文 Section VI-C 对分层统计非严格可加的说明。\n")
    rep.append("| MetaCache容量 | 论文 LUT | 论文 FF | 论文功耗 (W) | ΔLUT (增长率 / 每项) | ΔFF (增长率 / 每项) | Δ功耗 mW (增长率 / 每项) |")
    rep.append("|---:|---:|---:|---:|---:|---:|---:|")
    for r in t1:
        rep.append(f"| {r['mc_entries']} 项 | {r['lut']} | {r['ff']} | {r['power_w']} | +{r['delta_lut_prev']} (+{r['lut_growth_prev_pct']}% / {r['lut_per_entry_prev']}) | +{r['delta_ff_prev']} (+{r['ff_growth_prev_pct']}% / {r['ff_per_entry_prev']}) | +{r['delta_pow_mw_prev']} (+{r['pow_growth_prev_pct']}% / {r['pow_mw_per_entry_prev']}) |")
    rep.append("| **4→16 合计** | **+541** | **+585** | **+0.017** | **+541 (+11.21% / 45.08)** | **+585 (+20.36% / 48.75)** | **+17.0 (+9.94% / 1.417)** |\n")

    # Table 2
    rep.append("## 3. 表 2：完整 CPU 硬件资源与功能回归对照表（Cyclone V `5CSEMA5F31C6`）\n")
    rep.append("| 架构 | 配置 | 缓存容量 | ALM (Seed1 / 3种子均值) | Comb ALUT (Seed1) | FF (Seed1 / 3种子均值) | M10K | DSP | 存储位 (bits) | ALM利用率 | Fmax均值±Std (MHz) | RTL 功能回归 |")
    rep.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for r in t2:
        rep.append(f"| {r['arch']} | `{r['cfg']}` | {r['cap']} | {r['alm_s1']} / {r['alm_mean_3s']} | {r['comb_alut_s1']} | {r['ff_s1']} / {r['ff_mean_3s']} | {r['m10k']} | {r['dsp']} | {r['bram_bits']} | {r['alm_util_pct']}% | {r['fmax_mean_mhz']} ± {r['fmax_std_mhz']} | {r['regression']} |")

    rep.append("\n### 资源增量与单表项成本（Seed 1，对比论文）\n")
    rep.append("| 架构 | 容量跨度 | 整核 ΔALM (增长率 / 每项) | 整核 ΔALUT (增长率 / 每项) | 整核 ΔFF (增长率 / 每项) | 分层 `u_mc_t4` ΔALM / 每项 | 分层 `u_mc_t4` ΔFF / 每项 | 论文 ΔFF / 每项 |")
    rep.append("|---|---|---:|---:|---:|---:|---:|---:|")
    p_ff_map = {"4->8": "+202 (50.50)", "8->16": "+383 (47.88)", "4->16": "+585 (48.75)"}
    for r in deltas:
        rep.append(f"| {r['arch']} | {r['transition']} | +{r['core_delta_alm']} (+{r['core_alm_growth_pct']}% / {r['core_alm_per_entry']}) | +{r['core_delta_alut']} (+{r['core_alut_growth_pct']}% / {r['core_alut_per_entry']}) | +{r['core_delta_ff']} (+{r['core_ff_growth_pct']}% / {r['core_ff_per_entry']}) | +{r['hier_mc_delta_alm']} ({r['hier_mc_alm_per_entry']}) | +{r['hier_mc_delta_ff']} ({r['hier_mc_ff_per_entry']}) | {p_ff_map[r['transition']]} |")
    rep.append("\n![整核资源与单表项FF扩展对照](11_最终结果/figures/fig1_resource_scaling.png)\n")

    # Table 3
    rep.append("## 4. 表 3：MetaCache 分层资源与独立模块对照表（Seed 1，逐工程 `q.fit.rpt` 精确提取）\n")
    rep.append("> 严格区分**整核分层 (`FullCore_Hier`)**与**独立模块综合 (`Standalone_Module`)**，绝不混用。`V3_MC8` 与 `V7_MC8` 均取自各自独立工程目录，杜绝混用。\n")
    rep.append("| 版本 | 容量 | 统计范围 | 整核 ALM / FF | `u_mc_t4` ALM / ALUT / FF | `u_hat` ALM / FF / M10K | 遗留 `u_bnbcache` ALM / FF | 其他模块 ALM / FF | 缓存单项 ALM / FF |")
    rep.append("|---|---:|---|---:|---:|---:|---:|---:|---:|")
    for r in t3:
        c_str = f"{r['core_alm']} / {r['core_ff']}" if r["core_alm"] else "— (独立模块)"
        rep.append(f"| {r['arch']} | {r['cap']} | {r['scope']} | {c_str} | {r['mc_alm']} / {r['mc_alut']} / {r['mc_ff']} | {r['hat_alm']} / {r['hat_ff']} / {r['hat_m10k']} | {r['bnb_alm']} / {r['bnb_ff']} | {r['other_alm']} / {r['other_ff']} | {r['mc_alm_per_entry']} / {r['mc_ff_per_entry']} |")
    rep.append("\n- **单变量验证（标签感知 vs 普通 LRU）**：`standalone_mc8_p4`（`1069 ALM / 1319 ALUT / 792 FF / 113.48 MHz`）对比 `standalone_mc8_p3`（`1034 ALM / 1278 ALUT / 761 FF / 110.74 MHz`），标签感知策略仅增加 **`+35 ALM (+3.4%) / +31 FF (+4.1%)`**。\n"
               "- **跨层次常量折叠实证**：独立模块每项耗 `~82–83 FF`，而接入整核后每项仅耗 `~48–50 FF`，证实 Quartus 跨模块常量传播消去了固定高位地址/大小位。\n")
    rep.append("![独立模块与整核分层资源对比](11_最终结果/figures/fig2_hier_vs_standalone.png)\n")

    # Table 4
    rep.append("## 5. 表 4：静态时序分析总表（18 组多随机种子整核 + BASE_CLEAN + 独立模块）\n")
    rep.append("> 所有 `STA_100MHz`、`STA_50MHz`、`STA_45MHz`、`STA_Fmax` 报告均独立分目录存档，互不覆盖。全部 18 组整核零锁存器、零组合环、零多驱动，未约束输入/输出端口统一为 `118 / 168`。\n")
    rep.append("| 工程 | 架构 | 容量 | Seed | Fmax (MHz) | WNS@100M (ns) | TNS@100M (ns) | Hold WNS (ns) | 50M达标 (WNS) | 45M达标 (WNS) | 逻辑级 | Cell/IC (ns) | 最差关键路径 (`From => To`) |")
    rep.append("|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---|")
    for r in sta_all:
        if r["kind"] not in ("base", "core"):
            continue
        m50 = f"{r['met_50']} ({r['wns_50_ns']})" if r["met_50"] != "" else "—"
        m45 = f"{r['met_45']} ({r['wns_45_ns']})" if r["met_45"] != "" else "—"
        cp = f"`{r['from_node']}` => `{r['to_node']}`" if r["from_node"] else "—"
        rep.append(f"| `{r['name']}` | {r['arch']} | {r['cap']} | {r['seed']} | **{r['fmax_mhz']}** | {r['wns_100_ns']} | {r['tns_100_ns']} | {r['hold_wns_ns']} | {m50} | {m45} | {r['logic_levels']} | {r['logic_delay_ns']}/{r['routing_delay_ns']} | {cp} |")

    rep.append("\n### 时序趋势分析（回答规范第 10 节 5 项核心问题）\n"
               "1. **MetaCache 容量增加是否拉长路径**：**是**。在消除 `u_ex` 乘法瓶颈的 **V7** 架构中，三随机种子均值随容量清晰单调下降：**`72.00 → 68.49 (-4.9%) → 65.80 MHz (-8.6%)`**，逻辑级数由 `10–13` 升至 `15–16`，且 `v7_mc8_s1` 最差关键路径直接落在 `id_ex|inst_ff -> metacache_t4:u_mc_t4|age[0][1]`。\n"
               "2. **替换逻辑是否成为关键路径**：淘汰排序 `rank_n` 已在 V3/V7 中于 miss 周期打拍寄存，故淘汰比较本身不是全核第一关键路径；第一关键路径集中在**命中查询→`age[]` 更新与 `u_ex/u_bnbcache` 写回控制**。\n"
               "3. **4 项是否更容易高频**：**是**（V7 4 项均达 `71.66–72.58 MHz`；V3 4 项最高 `57.10 MHz`，而 V3 16 项 Seed 1 跌至 `49.71 MHz` 略低于 50 MHz，因此所有六组均额外核验了共同可达频率 **`45 MHz`**，6/6 全部通过 `WNS = +2.11 ~ +7.39 ns`）。\n"
               "4. **V7 流水化能否缓解容量降频**：**能显著抬高绝对频率上限**（即使 16 项，V7 均值 `65.80 MHz` 仍高出 V3 `51.17 MHz` 达 `+28.6%`），但 4→16 的相对降幅在 V7（`-6.20 MHz / -8.6%`）与 V3（`-3.59 MHz / -6.6%`）中依然显著。\n"
               "5. **容量效应是否超过种子波动**：在 **V7** 中，4→16 降幅 `-6.20 MHz` 约为种子标准差（`0.50–1.68 MHz`）的 **3.7–12 倍**，统计高度显著；在 **V3** 中 4→8 落在种子波动内，但 8→16（`-4.01 MHz`）显著超过种子标准差（`0.43–1.27 MHz`）。\n")
    rep.append("![18组多随机种子Fmax分布](11_最终结果/figures/fig3_fmax_multiseed.png)\n")

    # Table 5
    rep.append("## 6. 表 5：功耗对照总表（无向量 / 固定翻转 / RTL VCD / 门级 High 置信 VCD）\n")
    rep.append("> **工作条件**：Cyclone V `5CSEMA5F31C6`，`1.10 V`，`85°C`。注意该芯片核心静态漏电高达 **`~411 mW`**（占总热功耗 60%–89%），属于器件固有特性，因此除总功耗外必须重点对比**核心动态功耗 (`Core Dynamic`)**。\n")
    rep.append("| 配置 | 类别 / 负载 | 频率 (MHz) | 核心动态 (mW) | 核心静态 (mW) | I/O (mW) | 总热功耗 (mW) | VCD 覆盖率 (总/引脚/寄存器/组合) | PowerPlay 置信度 |")
    rep.append("|---|---|---:|---:|---:|---:|---:|---|---|")
    show_tags = [
        ("ExpC_GateLevel_VCD_HighConf", "mc_sehtag_gate", "50.0"),
        ("ExpB_Fixed_12.5pct", "fixed_12.5pct", "50.0"),
        ("ExpB_Fixed_25.0pct", "fixed_25.0pct", "50.0"),
        ("ExpB_Fixed_12.5pct", "fixed_12.5pct", "45.0"),
        ("ExpA_Vectorless", "vectorless", "50.0"),
        ("ExpC_RTL_VCD", "round", "50.0"),
        ("ExpC_RTL_VCD", "pairs", "50.0"),
        ("ExpC_RTL_VCD", "shuffle", "50.0"),
        ("ExpC_RTL_VCD", "crc32", "50.0"),
    ]
    for cfg in ["base_clean", "v3_mc4", "v3_mc8", "v3_mc16", "v7_mc4", "v7_mc8", "v7_mc16"]:
        for ec, wl, fm in show_tags:
            r = pow_by.get((cfg, ec, wl, fm))
            if not r:
                continue
            cov_s = f"{r['sim_cov_pct']}% ({r['pin_cov_pct']}/{r['reg_cov_pct']}/{r['comb_cov_pct']})" if float(r["sim_cov_pct"]) > 0 else "0%"
            conf_s = "High" if r["confidence"].startswith("High") else "Low"
            rep.append(f"| `{cfg}` | {ec} / {wl} | {r['freq_mhz']} | **{r['core_dyn_mw']}** | {r['core_static_mw']} | {r['io_mw']} | **{r['total_mw']}** | {cov_s} | **{conf_s}** |")

    rep.append("\n### 功耗随容量增量摘要（@50 MHz，对比论文 `4→8: +6 mW / 8→16: +11 mW / 4→16: +17 mW @ 100 MHz`）\n")
    rep.append("| 架构 | 功耗模式 | 跨度 | 起点→终点总功耗 (mW) | Δ总功耗 (mW / 每项) | 起点→终点核心动态 (mW) | Δ核心动态 (mW / 增长率 / 每项) |")
    rep.append("|---|---|---|---:|---:|---:|---:|")
    for r in pow_d:
        if r["mode"] in ("GateLevel_VCD_HighConf_50MHz", "Fixed_12.5pct_50MHz", "Fixed_25.0pct_50MHz", "Vectorless_50MHz"):
            rep.append(f"| {r['arch']} | {r['mode']} | {r['transition']} | {r['tot_a_mw']} → {r['tot_b_mw']} | {float(r['delta_tot_mw']):+.2f} ({float(r['tot_mw_per_entry']):+.3f}) | {r['dyn_a_mw']} → {r['dyn_b_mw']} | **{float(r['delta_dyn_mw']):+.2f}** ({float(r['dyn_growth_pct']):+.2f}% / {float(r['dyn_mw_per_entry']):+.3f}) |")
    rep.append("\n- **为什么必须以 `High` 置信门级 VCD 和固定翻转率为主看趋势**：低覆盖 RTL VCD（仅匹配 14% 节点、组合逻辑仅 0.3%）与无向量模式中 86%–100% 组合节点依赖毛刺估算，导致不同布局布线间产生数十 mW 波动；一旦切换为 **`99.3%–99.4%` 高覆盖率门级 VCD (`High` 置信度)** 或固定翻转率，V3 与 V7 的总功耗与核心动态功耗均呈现**严格单调增长**，且 V3 核心动态每项增量 `0.71–1.02 mW/项 (@50 MHz)` 按频率折算至 100 MHz 与论文 `1.38–1.50 mW/项` 同量级！\n")
    rep.append("![三类PowerPlay功耗与High置信门级核心动态功耗](11_最终结果/figures/fig4_power_3classes.png)\n")

    # Table 6
    rep.append("## 7. 表 6：资源–性能–能耗联合分析（综合 Table XIII 与 Table XIV）\n")
    rep.append("### 7.1 Table XIV 等频四顺序（WS16，10,080 次正式访问，同频 50 MHz & 各自 Fmax）\n")
    rep.append("> 说明：50 MHz 下列出固定 12.5%（同翻转率干净基准）与配置专属 RTL VCD（Low 置信）两套能耗；**各自 Fmax 下仅报告运行时间与单位 ALM 吞吐，不套用 50 MHz 功耗虚构 Fmax 能耗**。\n")
    rep.append("| 架构 | 容量 | 轨迹 | 命中率 (%) | 净平均周期 | 正式区间总周期 | 50MHz 运行时间 (us) | Fix12.5% 总能耗 (uJ) | Fix12.5% 单次访问能耗 (nJ) | RTL-VCD 总能耗 (uJ) | 50MHz 单位ALM吞吐 (ops/s/ALM) | 各自Fmax时间 (us) | 各自Fmax单位ALM吞吐 |")
    rep.append("|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in t6:
        rep.append(f"| {r['arch']} | {r['cap']} | {r['order']} | {r['hit_pct']} | {r['avg_net_cyc']} | {r['meas_cyc']} | {r['runtime_50m_us']} | {r['e_tot_fix12p5_uj']} | **{r['nj_per_acc_fix12p5_tot']}** | {r['e_tot_vcd_uj']} | {r['ops_per_s_per_alm_50m']} | {r['runtime_fmax_us']} | **{r['ops_per_s_per_alm_fmax']}** |")

    rep.append("\n### 7.2 High 置信度门级 VCD 同任务能耗对照（`mc_sehtag`：4 热 + 10 对象循环，906 次受检访问，@50 MHz）\n")
    rep.append("| 架构 | 容量 | ALM | 命中率 (%) | 执行周期 | 50MHz时间 (us) | 门级总功耗 (mW, High) | 门级核心动态 (mW, High) | 总能耗 (uJ) | 核心动态能耗 (uJ) | 单次访问总能耗 (nJ) | 单位ALM吞吐 (ops/s/ALM) |")
    rep.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in gate_e:
        rep.append(f"| {r['arch']} | {r['cap']} | {r['alm']} | {r['hit_pct']} | {r['csr_cyc']} | {r['runtime_50m_us']} | {r['gate_tot_mw']} | {r['gate_dyn_mw']} | **{r['e_tot_uj']}** | **{r['e_dyn_uj']}** | **{r['nj_per_acc_tot']}** | {r['ops_per_s_per_alm_50m']} |")

    rep.append("\n### 联合权衡结论（不预设 8 项一定最优）\n"
               "- **4 项缓存**：最省硬件资源（相对 8 项省 `297–436 ALM / 196–199 FF`）且 Fmax 最高（V7 达 `72.00 MHz`），在工作集 ≤ 4 对象或纯计算密集负载（如 `CRC32/AES128`）下最节能、综合代价最低；但一旦工作集扩展到 8 对象即在轮询下彻底抖动（命中率 0%）。\n"
               "- **16 项缓存**：只要活跃工作集落在 `9–16` 对象区间（如本轮 WS16 与 10 对象 `mc_sehtag`），16 项以 `+8%–8.5%` 的整核 ALM 与 `+6.1–8.2 mW` 门级动态功耗换取 `100% / 98.9%` 命中率，使运行时间缩短 `25%–45%`、总能耗下降 **`38%–43%`**、连纯核心动态能耗都下降 **`25%–31%`**，且单位 ALM 吞吐最高（V3 达 `2815.8 ops/s/ALM`）！但在工作集 ≤ 8 对象时其额外面积/动态功耗无收益，且会导致 V3 Fmax 跌破 50 MHz（`49.71 MHz`）。\n"
               "- **8 项缓存与论文默认选择评估**：综合本轮与此前 `Fig. 6` 分段缓存容量对照（`64 B` 分段下 4/8/16 项 9 项基准几何平均开销 `8.18% → 3.45% → 2.13%`，8 项已拿到绝大部分收益，16 项边际收益仅 `1.32%`），**8 项在典型裸机 MCU 工作集（WS ≤ 8 + 热点 WS16）下确实处于「硬件成本增幅温和（+3.9%–5.8% ALM、+1.2–2.8 mW 动态功耗）、不触发 16 项 $O(N^2)$ 面积/布线陡增与降频悬崖、同时避免 4 项在 WS8 上剧烈抖动」的折中甜点**；但若应用长期维持 9–16 个高频活跃对象，则 16 项在性能与能耗上全面胜出。\n")
    rep.append("![资源-性能-能耗联合权衡](11_最终结果/figures/fig5_joint_tradeoff_pareto.png)\n")

    # Table 7
    rep.append("## 8. 表 7：论文与实测差异归因总表（详见《误差分析报告.md》）\n")
    rep.append("| 指标 | 论文数据 | 实测数据 | 相对误差 / 差异 | 核心差异原因 | 证据位置 | 可信程度 |")
    rep.append("|---|---|---|---|---|---|---|")
    for r in t7:
        rep.append(f"| {r['metric']} | {r['paper_val']} | {r['measured_val']} | {r['rel_err']} | {r['cause']} | `{r['evidence']}` | **{r['confidence']}** |")

    # Section 9: Ratings
    rep.append("\n## 9. 六项独立最终验收评级\n")
    rep.append("| 验收项目 | 独立评级 | 评级依据（严格遵循跨平台与置信度红线） |")
    rep.append("|---|---|---|")
    rep.append("| 1. Table XIII 整核逻辑资源 | **C（跨平台对照）** | Cyclone V ALM 与 Zynq-7020 LUT 不可直接换算，且整核含遗留模块；但 4→8→16 相对增长率（`+3.88%/+8.45%/+12.66%`）与论文（`+3.71%/+7.23%/+11.21%`）高度一致。 |")
    rep.append("| 2. Table XIII 整核 FF 资源 | **C（增量趋势 B）** | 整核绝对总量因基础核与遗留 `bnbcache` 高于论文；但每表项增量（V3 `49.75/48.12/48.67`，总差 1 FF/-0.17%；V7 `49.00/49.62/49.42`）与论文（`50.50/47.88/48.75`）几乎精准一致。 |")
    rep.append("| 3. Table XIII 功耗 | **C（跨平台对照，6/6 门级 VCD 达 High 置信）** | 受 Cyclone V `411 mW` 芯片静态漏电主导，绝对总功耗无法复现 Zynq-7020 的 `0.171–0.188 W`；但首次借助 ModelSim 门级网表 VCD 达成 `99.3%–99.4%` 覆盖与 `High` 置信度，核动态功耗 `28–42 mW` 真实可信。 |")
    rep.append("| 4. 不同容量资源增长趋势 | **B（重建趋势高度吻合）** | V3/V7 在 4/8/16 项均呈现严格单调且近线性 FF 增长 + 略超线性逻辑增长，并由单变量实验实证跨层次常量折叠与标签感知策略仅增 3–4% 的物理机制。 |")
    rep.append("| 5. 不同容量功耗增长趋势 | **B（High 置信门级 VCD 与固定翻转率一致）** | 6/6 `High` 置信门级 VCD 与 28 组固定翻转率均严格单调增长，V3 核心动态每项 `0.71–1.02 mW/项 (@50MHz)` 按频折算与论文 `1.38–1.50 mW/项 (@100MHz)` 同量级；同时如实揭露无向量/低覆盖 RTL VCD 的毛刺波动缺陷。 |")
    rep.append("| 6. 容量–性能–资源–能耗权衡 | **B（完整联合实证）** | 基于 52 组整核仿真 + 18 组多随机种子 STA + High 置信门级功耗，量化给出不同工作集下的帕累托边界，客观论证了 4/8/16 项各自的最优区间与论文默认 8 项的适用边界。 |")

    rep.append("\n**Table XIII 总评**：**C（跨平台完整 CPU 补测完成；单表项 FF 增量、资源/功耗增长趋势及容量权衡均达 B 级高度吻合，且首次在 Cyclone V 上达成 6/6 High 置信度门级功耗）**。\n")

    (ROOT / "11_final" / "实验报告.md").write_text("\n".join(rep), encoding="utf-8")

    # --- 2. 误差分析报告.md ---
    err_md = """# CY63300 · SEHTAG Table XIII 15 项误差与差异归因分析报告

**日期**：2026-12-14  
本报告逐项排查规范第 13 节列出的全部 15 类潜在差异因素，并严格区分四类证据级别：**[已通过实验验证]**、**[具有源码或工程证据支持]**、**[合理推测]**、**[暂时无法解释]**。

## 1. 器件、工具与统计口径差异（因素 1–3）
1. **Cyclone V 与 Zynq-7020 器件差异 [已通过实验验证]**：本机无 Vivado，采用 Intel Cyclone V `5CSEMA5F31C6`（28 nm，含 HPS，芯片静态漏电 `~411 mW`）；论文采用 Xilinx Zynq-7020（28 nm Artix-7 架构，论文估算整核总功耗仅 `171–188 mW`）。仅器件静态底噪即造成 `~280–300 mW` 级绝对总功耗鸿沟。
2. **Quartus II 13.1 与 Vivado 2022.2 工具差异 [已通过实验验证]**：两者在综合映射、寄存器重定时、布局布线拥塞处理及功耗毛刺模型（Quartus Vectorless vs Vivado Vectorless）上均不相同；在 Cyclone V 上 `BASE_CLEAN` 自身仅 `56.92 MHz`，无法直接对齐论文 Zynq-7020 的 `118 / 104 MHz`。
3. **ALM、ALUT 与 LUT 统计口径差异 [已通过实验验证]**：Cyclone V 1 个 ALM 含 1 个 8 输入自适应查找表（可拆 2 个 4–5 输入 ALUT）+ 4 个 FF，而 Zynq-7020 1 个 LUT 为 6 输入 LUT。因此绝对数量不可换算，本报告严格同时报告 ALM、Comb ALUT 与 FF，并优先以跨厂商可比性最高的 **FF 每项增量**（实测 `48.1–49.8` vs 论文 `47.9–50.5 FF/项`）与**相对增长率**作横向对照。

## 2. CPU 架构与 MetaCache 微架构差异（因素 4–11）
4. **CPU 基础架构与遗留模块差异 [已通过实验验证]**：我方 `BASE_CLEAN` 占 `3,224 ALM / 2,057 FF`（论文 BASE `2,660 LUT / 974 FF`），且 V3/V7 整核仍保留开源仓库历史模块 `u_bnbcache`（`~768 ALM / 1,052 FF`）、`fnld/fnst/ldptr` 等，导致整核 FF 总量高出论文约 `~3,955 FF`，但这些模块不随 MetaCache 容量变化（4/8/16 项下 `u_bnbcache` 恒为 `1,052 FF`，`u_hat` 恒为 `424 FF / 2 M10K`）。
5. **MetaCache 表项位宽与跨层次常量折叠 [已通过实验验证]**：单变量对比 `standalone_mc4/8/16_p4`（`460 / 792 / 1,447 FF`，约 `82.5 FF/项`）与整核分层 `u_mc_t4`（V3 `236 / 428 / 818 FF`，约 `48.5 FF/项`），实证整核接入 `u_hat`（256 项 64B 对齐堆池）后，Quartus 跨层次常量传播折去了每项约 `33 FF` 的恒定高位地址/尺寸位，使单表项净 FF 成本恰好落在 `~48–50 FF/项`，与论文 `47.9–50.5 FF/项` 高度一致。
6. **标签宽度与编码差异 [具有源码或工程证据支持]**：本轮与论文一致固定 4-bit 标签 `{P, T, SL}`，未变更。
7. **替换策略实现差异 [已通过实验验证]**：原 `t56_hw_eval` 的 `metacache_t4.v` 将查找与淘汰硬编码为 8 路（修复前日志 `02_rtl/cap_param_verification.log` 实证 `CAP=4` 报 32 条越界并出 X 态、`CAP=16` 忽略 8–15 项）。修复为通用 $N$ 路并行两两比较（`duel` 矩阵，$O(N^2)$）后，16 项组合比较器开销使 ALM 呈略超线性增长（`4→8` 为 `+74.25 ALM/项`，`8→16` 为 `+84.00 ALM/项`）。论文若采用树状比较器或近似伪 LRU，其 16 项 LUT 增长将更线性（论文 `4→8: 44.75 LUT/项`，`8→16: 45.25 LUT/项`）[合理推测]。
8. **真 LRU 与标签感知 LRU 逻辑资源差 [已通过实验验证]**：单变量对照 `standalone_mc8_p4`（`POL=4`, `1069 ALM / 792 FF`）与 `standalone_mc8_p3`（`POL=3`, `1034 ALM / 761 FF`），实证标签感知逻辑在 8 项规模下仅增加 **`+35 ALM (+3.4%) / +31 FF (+4.1%)`**，并非资源主要来源。
9. **寄存器阵列与 BRAM 实现差异 [已通过实验验证]**：MetaCache 全相联比较要求单拍并行比对全部表项，因此 4/8/16 项均以 FF 寄存器实现（`0 M10K`）；HAT 主表使用 `2 M10K`（`14,336 bits`），在三档缓存下保持绝对恒定。
10. **完整 CPU 与独立模块统计范围差异 [已通过实验验证]**：本轮严格区分独立综合（`577 / 1069 / 2275 ALM`）、整核分层 `u_mc_t4`（V3 `230.9 / 520.5 / 1267.7 ALM`）与整核总计（V3 `7653 / 7950 / 8622 ALM`），并证实跨模块打包可吸收约 `~75 ALM`（如 V3 8→16 分层增 `747.2 ALM` 而整核增 `672 ALM`）。
11. **组合查询与流水线查询差异 [已通过实验验证]**：对比 `V3`（组合命中写回，LDMeta 命中 2 拍、未命中 6 拍）与 `V7`（写回打拍 `wb_valid` + 乘法打拍，LDMeta 命中 3 拍、未命中 7 拍），实证 V7 将整核 Fmax 抬高 `+14.6 ~ +17.2 MHz` 且门级核心动态功耗降低 `8.7%–15.3%`，但单次 `LDMETA` 多 1 拍延迟。

## 3. 综合随机性、功耗模型与论文一致性（因素 12–15）
12. **综合优化与布局布线种子波动 [已通过实验验证]**：18 组多随机种子（Seed 1/7/42）测得整核 Fmax 标准差在 `0.43–2.03 MHz`、ALM 标准差在 `10–25 ALM`。在 V7 中 4→16 降频 `-6.20 MHz` 远超种子噪声，在 V3 中 8→16 降频 `-4.01 MHz` 亦显著超过种子噪声。
13. **静态漏电功耗主导效应 [已通过实验验证]**：Cyclone V `5CSEMA5F31C6` 芯片静态漏电 `410.6–412.3 mW` 不随缓存变化，导致总功耗百分比增幅被严重稀释（如 V3 门级 VCD 核心动态增 `+35.94%`，总功耗仅显 `+2.74%`）。
14. **VCD 活动率覆盖不足与门级 VCD 突破 [已通过实验验证]**：RTL VCD 因综合后组合网表重命名，节点覆盖仅 `13.3%–16.1%`（组合逻辑仅 `0.2%–0.4%`），86% 未匹配节点落回 PowerPlay 无向量毛刺估算，造成 `Low` 置信度且动态功耗虚高至 `140–320 mW` 伴随局部倒挂；借助 `quartus_eda` + `ModelSim-Altera` 生成布局布线后门级 VCD 后，覆盖率跃升至 **`99.3%–99.4%`**（`High` 置信度），核心动态功耗回归真实的 `27.92–41.57 mW` 且呈现完美单调递增。
15. **论文算术/单位/一致性核查 [具有源码或工程证据支持]**：Table XIII 三行数据无明显算术或单位排版错误；8 项行与 Table VI / Table XI 完全一致；Table VI MetaCache 分层 `380 FF` 略小于 Table XIII `4→8` 增量 2 倍（`404 FF`），论文已注明分层增量非严格可加。对于作者精确使用的 Vivado 选项与原始 84% 热点序列，因缺乏作者原始工程而标注为 **[暂时无法解释 / 缺作者原件]**。
"""
    (ROOT / "10_error" / "误差分析报告.md").write_text(err_md, encoding="utf-8")

    # --- 3. 复测流程.md ---
    repro_md = r"""# CY63300 · Table XIII 整核缓存容量资源、频率与功耗一键复测流程

## 1. 环境要求
- Windows PowerShell
- Python 3.10：`D:\python\python.exe`（含 `matplotlib`, `numpy`, `pypdf`）
- Icarus Verilog v12：`D:\project\tools\iverilog-msys2-v12\ucrt64\bin`
- RISC-V GCC 8.3.0：`D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin`
- Quartus II 13.1 (64-Bit)：`D:\quartus\quartus\bin64`（器件 Cyclone V `5CSEMA5F31C6`）
- ModelSim-Altera Starter Edition：`D:\quartus\modelsim_ase\win32aloem`（用于门级后仿 VCD 与 High 置信度功耗）

## 2. 一键顺序执行命令（英文短路径工作目录 `D:\project\RISCV-63300\_analysis\t13_fullcore_eval`）
```powershell
# Step 2: 验证原始硬编码 CAP=8 缺陷、构建参数化 V3/V7 RTL 并提取历史 Table XIV 固件
D:\python\python.exe D:\project\RISCV-63300\_analysis\t13_fullcore_eval\scripts\step2_param_audit_and_rtl.py

# Step 3: 52 组完整 CPU RTL 仿真（28 组基准 + 24 组 Table XIV 四顺序）并采集 32 份专属 RTL VCD
D:\python\python.exe D:\project\RISCV-63300\_analysis\t13_fullcore_eval\scripts\step3_rtl_regression.py

# Step 4: 23 组 Quartus 综合、布局布线与多随机种子 STA（含 STA_100MHz / STA_50MHz / STA_Fmax 隔离归档）
D:\python\python.exe D:\project\RISCV-63300\_analysis\t13_fullcore_eval\scripts\step4_synth_and_sta.py

# Step 5a: 81 组三类 PowerPlay 功耗分析 + STA_45MHz 共同可达频率核验
D:\python\python.exe D:\project\RISCV-63300\_analysis\t13_fullcore_eval\scripts\step5_power_and_vcd.py

# Step 5b: 28 组固定翻转率 (12.5% / 25.0% @ 50 MHz & 45 MHz) 补测与全量分块/分层功耗解析
D:\python\python.exe D:\project\RISCV-63300\_analysis\t13_fullcore_eval\scripts\step5c_fix_expB_and_reparse_pow.py

# Step 5c: 精确重解析分层实体表、关键路径与 STA_45MHz，并运行 6 组 ModelSim 门级网表 VCD (High 置信度)
D:\python\python.exe D:\project\RISCV-63300\_analysis\t13_fullcore_eval\scripts\reparse_step4_hier_sta.py
D:\python\python.exe D:\project\RISCV-63300\_analysis\t13_fullcore_eval\scripts\step5d_modelsim_gate_vcd.py

# Step 6: 生成全部 7 张结果表与 5 张可视化图
D:\python\python.exe D:\project\RISCV-63300\_analysis\t13_fullcore_eval\scripts\step6_joint_analysis_and_plots.py

# Step 7: 生成 3 份报告、归档至 Obsidian 14 个目录、生成 SHA-256 清单与完整证据.zip
D:\python\python.exe D:\project\RISCV-63300\_analysis\t13_fullcore_eval\scripts\step7_reports_and_archive.py
```

## 3. 只读原仓库洁净校验
```powershell
git -C "D:\project\RISCV-63300\三方测试\Repo_Fanglongrui" status --porcelain
```
"""
    (ROOT / "11_final" / "复测流程.md").write_text(repro_md, encoding="utf-8")
    print("[REPORTS] Wrote 实验报告.md, 误差分析报告.md, 复测流程.md cleanly.", flush=True)


def copy_clean_quartus_evidence(src_proj: Path, dst_proj: Path):
    """Copy all configs, logs, reports, STA snapshots, and PowerPlay evidence (skipping huge Quartus binary db/incremental_db)."""
    dst_proj.mkdir(parents=True, exist_ok=True)
    keep_exts = {".qpf", ".qsf", ".sdc", ".tcl", ".log", ".rpt", ".summary", ".smsg", ".v", ".json", ".csv"}
    for item in src_proj.iterdir():
        if item.is_file() and item.suffix.lower() in keep_exts:
            shutil.copy2(item, dst_proj / item.name)
        elif item.is_dir() and item.name in ("STA_100MHz", "STA_50MHz", "STA_45MHz", "STA_Fmax"):
            shutil.copytree(item, dst_proj / item.name, dirs_exist_ok=True)


def archive_to_obsidian():
    if OBS_DST.exists():
        shutil.rmtree(OBS_DST)
    OBS_DST.mkdir(parents=True, exist_ok=True)

    dirs = [
        "00_论文原始数据", "01_工具环境", "02_六版本RTL", "03_功能回归",
        "04_整核综合", "05_分层资源分析", "06_静态时序分析", "07_功耗分析",
        "08_VCD活动文件", "09_资源性能能耗联合分析", "10_误差归因",
        "11_最终结果", "12_自动化复测脚本", "13_完整证据",
    ]
    for d in dirs:
        (OBS_DST / d).mkdir(parents=True, exist_ok=True)

    # 00_论文原始数据
    shutil.copytree(ROOT / "00_paper", OBS_DST / "00_论文原始数据", dirs_exist_ok=True)
    # 01_工具环境
    shutil.copytree(ROOT / "01_env", OBS_DST / "01_工具环境", dirs_exist_ok=True)
    # 02_六版本RTL (source, diffs, param audit, fw, tb)
    for sub in ("base_clean", "v3_orig_snapshot", "v3", "v7"):
        shutil.copytree(ROOT / "02_rtl" / sub, OBS_DST / "02_六版本RTL" / sub, dirs_exist_ok=True)
    for fn in ("metacache_param_fix.diff", "v3_vs_v7.diff", "cap_param_verification.log", "cap_param_audit.json", "tb_cap_bug_check.v"):
        p = ROOT / "02_rtl" / fn
        if p.exists():
            shutil.copy2(p, OBS_DST / "02_六版本RTL" / fn)
    shutil.copytree(ROOT / "fw", OBS_DST / "02_六版本RTL" / "fw", dirs_exist_ok=True)
    shutil.copytree(ROOT / "tb", OBS_DST / "02_六版本RTL" / "tb", dirs_exist_ok=True)

    # 03_功能回归 (logs + csv/json, skip .vvp binaries if huge? keep small .compile.log!)
    for item in (ROOT / "03_reg").iterdir():
        if item.is_file():
            shutil.copy2(item, OBS_DST / "03_功能回归" / item.name)
        elif item.is_dir() and item.name in ("bench_logs", "t14_logs"):
            shutil.copytree(item, OBS_DST / "03_功能回归" / item.name, dirs_exist_ok=True)
        elif item.is_dir() and item.name == "vvp":
            (OBS_DST / "03_功能回归" / "compile_logs").mkdir(exist_ok=True)
            for lg in item.glob("*.log"):
                shutil.copy2(lg, OBS_DST / "03_功能回归" / "compile_logs" / lg.name)

    # 04_整核综合 (all 23 Quartus projects: configs, logs, fit/map reports, STA snapshots)
    for item in (ROOT / "04_synth").iterdir():
        if item.is_file():
            shutil.copy2(item, OBS_DST / "04_整核综合" / item.name)
        elif item.is_dir():
            copy_clean_quartus_evidence(item, OBS_DST / "04_整核综合" / item.name)

    # 05_分层资源分析
    shutil.copytree(ROOT / "05_hier", OBS_DST / "05_分层资源分析", dirs_exist_ok=True)
    # 06_静态时序分析
    shutil.copytree(ROOT / "06_sta", OBS_DST / "06_静态时序分析", dirs_exist_ok=True)
    # 07_功耗分析 (copy all pow rpts, logs, summaries, gate probe json/logs, skip huge .vcd & work/ inside gate_level_msim)
    for item in (ROOT / "07_power").iterdir():
        if item.is_file():
            shutil.copy2(item, OBS_DST / "07_功耗分析" / item.name)
        elif item.is_dir() and item.name not in ("gate_level_msim", "gate_level_probe"):
            shutil.copytree(item, OBS_DST / "07_功耗分析" / item.name, dirs_exist_ok=True)
    # Gate-level probe & ModelSim logs/reports (without 600MB raw gate VCDs in 07_功耗分析; put compressed VCD manifest in 08_VCD活动文件!)
    for gsub in ("gate_level_probe", "gate_level_msim"):
        gsrc = ROOT / "07_power" / gsub
        if gsrc.exists():
            gdst = OBS_DST / "07_功耗分析" / gsub
            gdst.mkdir(parents=True, exist_ok=True)
            for f in gsrc.rglob("*"):
                if f.is_file() and f.suffix.lower() in (".json", ".log", ".rpt", ".summary", ".do", ".v") and "work" not in f.parts:
                    rel = f.relative_to(gsrc)
                    (gdst / rel.parent).mkdir(parents=True, exist_ok=True)
                    shutil.copy2(f, gdst / rel)

    # 08_VCD活动文件: write complete VCD manifest with SHA-256 + sizes for all 32 RTL VCDs + 6 Gate-Level VCDs,
    # AND compress representative VCDs (all 6 High-confidence Gate-Level VCDs + 6 Table XIV round VCDs) into .vcd.gz so disk stays reasonable!
    vcd_manifest = []
    vcd_out = OBS_DST / "08_VCD活动文件"
    for p in sorted((ROOT / "08_vcd").glob("*.vcd")):
        vcd_manifest.append({
            "type": "RTL_VCD", "name": p.name, "source_path": str(p),
            "size_bytes": p.stat().st_size, "sha256": sha256_file(p),
        })
    for p in sorted((ROOT / "07_power" / "gate_level_msim").rglob("*.vcd")):
        vcd_manifest.append({
            "type": "GateLevel_PostFit_VCD", "name": p.name, "source_path": str(p),
            "size_bytes": p.stat().st_size, "sha256": sha256_file(p),
        })
    (vcd_out / "vcd_manifest.json").write_text(json.dumps(vcd_manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    # Save compressed copies of the 6 High-confidence gate-level VCDs + 6 key RTL VCDs in 08_VCD活动文件
    import gzip
    for p in sorted((ROOT / "07_power" / "gate_level_msim").rglob("*.vcd")):
        gz_dst = vcd_out / (p.name + ".gz")
        with p.open("rb") as fi, gzip.open(gz_dst, "wb", compresslevel=3) as fo:
            shutil.copyfileobj(fi, fo)
    for cfg in ("v3_mc4", "v3_mc8", "v3_mc16", "v7_mc4", "v7_mc8", "v7_mc16"):
        p = ROOT / "08_vcd" / f"{cfg}_round.vcd"
        if p.exists():
            gz_dst = vcd_out / (p.name + ".gz")
            with p.open("rb") as fi, gzip.open(gz_dst, "wb", compresslevel=3) as fo:
                shutil.copyfileobj(fi, fo)

    # 09_资源性能能耗联合分析
    shutil.copytree(ROOT / "09_joint", OBS_DST / "09_资源性能能耗联合分析", dirs_exist_ok=True)
    # 10_误差归因
    shutil.copytree(ROOT / "10_error", OBS_DST / "10_误差归因", dirs_exist_ok=True)
    # 11_最终结果
    shutil.copytree(ROOT / "11_final", OBS_DST / "11_最终结果", dirs_exist_ok=True)
    # Also place top-level copies of the 3 main reports at OBS_DST root for easy Obsidian navigation
    shutil.copy2(ROOT / "11_final" / "实验报告.md", OBS_DST / "实验报告.md")
    shutil.copy2(ROOT / "10_error" / "误差分析报告.md", OBS_DST / "误差分析报告.md")
    shutil.copy2(ROOT / "11_final" / "复测流程.md", OBS_DST / "复测流程.md")
    # 12_自动化复测脚本
    shutil.copytree(ROOT / "scripts", OBS_DST / "12_自动化复测脚本", dirs_exist_ok=True)

    # 13_完整证据: create 完整证据.zip (all non-VCD-gz evidence + vcd_manifest.json) and SHA256校验清单.json
    zip_path = OBS_DST / "13_完整证据" / "完整证据.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for f in sorted(OBS_DST.rglob("*")):
            if f.is_file() and f != zip_path and f.suffix.lower() != ".gz":
                zf.write(f, f.relative_to(OBS_DST).as_posix())

    # Generate SHA256校验清单.json covering every file in OBS_DST (including 完整证据.zip and .vcd.gz)
    manifest = {}
    for f in sorted(OBS_DST.rglob("*")):
        if f.is_file() and f.name != "SHA256校验清单.json":
            rel = f.relative_to(OBS_DST).as_posix()
            manifest[rel] = {"size_bytes": f.stat().st_size, "sha256": sha256_file(f)}
    sha_json = OBS_DST / "SHA256校验清单.json"
    sha_json.write_text(json.dumps({"file_count": len(manifest), "files": manifest}, indent=2, ensure_ascii=False), encoding="utf-8")
    shutil.copy2(sha_json, OBS_DST / "13_完整证据" / "SHA256校验清单.json")

    print(f"[ARCHIVE] Archived {len(manifest)} files to {OBS_DST}; 完整证据.zip = {zip_path.stat().st_size/1e6:.2f} MB", flush=True)
    return len(manifest), round(zip_path.stat().st_size / 1e6, 2)


def update_progress_table():
    # 1. Backup first!
    bak_path = OBS_DST / "进度表更新前.md.bak"
    shutil.copy2(PROG_MD, bak_path)
    txt = PROG_MD.read_text(encoding="utf-8")

    # 2. Update ONLY Table XIII row (line starting with '| XIII 缓存容量') and append Table XIV evidence link on XIV latency row,
    #    keeping Table V, Table VI, and Fig. 6 closed status COMPLETELY UNTOUCHED!
    lines = txt.splitlines()
    updated_t13 = False
    updated_t14 = False
    new_lines = []
    for line in lines:
        if line.startswith("| XIII 缓存容量"):
            new_line = (
                "| XIII 缓存容量            | C · 2026-12-14 整核三档补测完成（单表项FF与增长趋势B，6/6门级VCD达High置信） | Quartus 13.1 Cyclone V + ModelSim门级 | "
                "4/8/16 项，256 项 HAT，隔离深度 8（LUT 4825/5004/5366，FF 2873/3075/3458，0.171/0.177/0.188 W） | "
                "[整核补测报告](TableXIII_整核缓存容量资源频率与功耗补测/实验报告.md) · [误差分析](TableXIII_整核缓存容量资源频率与功耗补测/误差分析报告.md) · "
                "[整核资源](TableXIII_整核缓存容量资源频率与功耗补测/04_整核综合/table2_fullcore_resources.csv) · "
                "[分层资源](TableXIII_整核缓存容量资源频率与功耗补测/05_分层资源分析/table3_hier_metacache.csv) · "
                "[18组STA](TableXIII_整核缓存容量资源频率与功耗补测/06_静态时序分析/sta_all_18plus.csv) · "
                "[功耗总表](TableXIII_整核缓存容量资源频率与功耗补测/07_功耗分析/table5_power_comparison.csv) · "
                "[联合能耗](TableXIII_整核缓存容量资源频率与功耗补测/09_资源性能能耗联合分析/table6_joint_perf_resource_energy.csv) · "
                "修复原 `metacache_t4` 硬编码8路缺陷后，52组整核回归全通（28基准+24 Table XIV），23组综合布局布线全成功：V3 整核 ALM `7653/7950/8622`、FF `6831/7030/7415`（单表项 `+49.75/48.12/48.67 FF/项`，总增 `+584` vs 论文 `+585 FF` 仅差1 FF）、3种子 Fmax 均值 `54.76/55.18/51.17 MHz`；V7 整核 ALM `7489/7925/8562`、FF `6871/7067/7464`（`+49.00/49.62/49.42 FF/项`）、3种子 Fmax `72.00/68.49/65.80 MHz`；首次用 ModelSim 门级网表 VCD 达成 `99.3%–99.4%` 覆盖与 `High` 置信度（@50MHz 核心动态 V3 `30.58/33.42/41.57 mW`，V7 `27.92/29.12/35.22 mW`，严格单调增长）。 | "
                "Cyclone V 跨平台 ALM 不等于 LUT，且芯片静态漏电 411 mW 主导绝对总功耗；未达 100 MHz（6/6 通过 45 MHz 共同可达频）。 | "
                "待具备 Vivado Zynq-7020 同器件环境补跑同平台对照 |"
            )
            new_lines.append(new_line)
            updated_t13 = True
        elif line.startswith("| XIV 平均访问延迟") and "TableXIII_整核缓存容量资源频率与功耗补测" not in line:
            parts = line.split("|")
            # Append link to parts[5] (已有观测与证据 column)
            parts[5] = parts[5].rstrip() + " · [2026-12-14 V3/V7 24组整核补测](TableXIII_整核缓存容量资源频率与功耗补测/03_功能回归/t14_cpu24_results.csv) 同步BRAM HAT下 V3 三档 WS16 净周期 `3.33/2.67/3.29`（4项）、`3.33/2.67/3.10`（8项）、`2.00`（16项），V7 写回打拍各加 1 拍（`4.33/3.67/4.29`、`4.33/3.67/4.10`、`3.00`）。 "
            new_lines.append("|".join(parts))
            updated_t14 = True
        else:
            new_lines.append(line)

    # Prepend new run log entry under '## 运行记录'
    run_entry = (
        "- 2026-12-14 · **表 XIII（不同 MetaCache 容量 4/8/16 项下完整 CPU 硬件资源、多随机种子频率、High 置信门级功耗与联合能耗独立补测）**"
        "｜版本：只读原仓 `Repo_Fanglongrui`（`git status` 洁净）＋独立修复原 `t56_hw_eval` 中 `metacache_t4.v` 硬编码 8 路缺陷（修复前后分开留证）构建 `BASE_CLEAN` 与 `V3/V7 × MC4/8/16` 共 7 套完整 CPU（固定 256 项 BRAM HAT、4-bit 标签、8 项隔离队列、`POL=4` 标签感知 LRU、`hat_enable=1`）＋ 4 组独立 MetaCache 单变量对照"
        "｜平台与参数：Quartus II 13.1 (64-Bit) Cyclone V `5CSEMA5F31C6` (`1.10V, 85°C`) + PowerPlay + ModelSim-Altera + Icarus Verilog v12 + RISC-V GCC 8.3.0（零实物芯片操作）；52 组完整 CPU RTL 仿真 `100% PASS`（28 组 `CRC32/AES128/HAT/MC` + 24 组 `Table XIV` 等频四顺序 `round/cluster/pairs/shuffle`，0 故障/0 X/Z）；23 组 Quartus 综合布局布线（含 18 组 `Seed 1/7/42` 整核，独立留档 `STA_100MHz/50MHz/45MHz/Fmax` 防覆盖）+ 81 组三类 PowerPlay + 6 组 ModelSim 布局布线后门级网表 VCD"
        "｜原始证据：[实验报告](TableXIII_整核缓存容量资源频率与功耗补测/实验报告.md)、[15项误差分析](TableXIII_整核缓存容量资源频率与功耗补测/误差分析报告.md)、[复测流程](TableXIII_整核缓存容量资源频率与功耗补测/复测流程.md)、[SHA256清单](TableXIII_整核缓存容量资源频率与功耗补测/SHA256校验清单.json)、[完整证据.zip](TableXIII_整核缓存容量资源频率与功耗补测/13_完整证据/完整证据.zip)"
        "｜核心结果：① **整核资源与单表项 FF**：V3 整核 ALM `7653/7950/8622`（`+3.88%/+8.45%/+12.66%`）、FF `6831/7030/7415`（`+199/+385/+584 FF` = `49.75/48.12/48.67 FF/项`，与论文 `+585 FF / 48.75 FF/项` 仅差 1 FF）；V7 整核 ALM `7489/7925/8562`、FF `6871/7067/7464`（`+196/+397/+593 FF`）；独立模块 `~82 FF/项` 对比整核分层 `~48.5 FF/项` 实证跨层次常量折叠效应，`POL=4` 比 `POL=3` 仅增 `+35 ALM/+31 FF`；"
        "② **多随机种子 Fmax**：V3 3 种子均值 `54.76/55.18/51.17 MHz`（`MC16` Seed 1 `49.71 MHz`），V7 均值单调下降 `72.00/68.49/65.80 MHz`（`-8.6%` 显著超种子波动，`v7_mc8_s1` 关键路径落于 `u_mc_t4|age`），6/6 均通过 `45 MHz` 共同可达频；"
        "③ **High 置信门级功耗突破**：RTL VCD 仅 `13.3%–16.1%` 覆盖（Low），改用 ModelSim 门级网表 `q.vo` VCD 后 6/6 达到 **`99.3%–99.4%` 覆盖与 `High` 置信度**，@50 MHz 核心动态功耗 V3 `30.58 → 33.42 → 41.57 mW`（`0.71–1.02 mW/项`）、V7 `27.92 → 29.12 → 35.22 mW`（严格单调增长，V7 借流水化省 9%–15% 动态功耗）；"
        "④ **联合权衡**：WS16 与 10 对象 `mc_sehtag` 下 16 项将总能耗降 `38%–43%`、门级动态能耗降 `25%–31%`、单位 ALM 吞吐最高；而 WS ≤ 8 / 混合裸机负载下 8 项避免 4 项 WS8 抖动与 16 项面积/降频陡增"
        "｜六项独立评级：整核逻辑 **C（跨平台）**、整核 FF **C（单表项增量 B）**、功耗 **C（跨平台，6/6 门级 High 置信）**、资源增长趋势 **B**、功耗增长趋势 **B**、容量-性能-资源-能耗权衡 **B**（Table V/VI 与 Fig. 6 原结项状态保持不变）。"
    )
    final_lines = []
    inserted = False
    for line in new_lines:
        final_lines.append(line)
        if not inserted and line.strip() == "## 运行记录":
            final_lines.append("")
            final_lines.append(run_entry)
            inserted = True

    PROG_MD.write_text("\n".join(final_lines) + "\n", encoding="utf-8")
    print(f"[PROGRESS] Updated progress table (t13={updated_t13}, t14={updated_t14}, log_inserted={inserted}); backup at {bak_path}", flush=True)


def self_audit():
    # Verify read-only Repo_Fanglongrui is 100% clean
    r_git = sp.run(["git", "-C", str(REPO_DIR), "status", "--porcelain"], stdout=sp.PIPE, stderr=sp.STDOUT, text=True)
    # Verify SHA256 manifest consistency
    sha_data = json.loads((OBS_DST / "SHA256校验清单.json").read_text(encoding="utf-8"))
    bad = 0
    for rel, info in sha_data["files"].items():
        p = OBS_DST / rel
        if not p.exists() or sha256_file(p) != info["sha256"]:
            bad += 1
    # Verify Table V, VI, Fig. 6 closed lines untouched in progress table
    ptxt = PROG_MD.read_text(encoding="utf-8")
    t5_ok = "V 整核与整系统资源 | C · 2026-12-14 已复核，暂时结项" in ptxt
    t6_ok = "VI 模块资源、整核频率与功耗 | C · 2026-12-14 已复核，暂时结项" in ptxt
    f6_ok = "图 6 运行开销 | C · 2026-12-14 暂时结项" in ptxt
    print(f"[AUDIT] Repo_Fanglongrui git status clean: {r_git.stdout.strip() == ''} (rc={r_git.returncode})")
    print(f"[AUDIT] SHA-256 verified {sha_data['file_count']} files, mismatches={bad}")
    print(f"[AUDIT] Progress table closed-items preserved: TableV={t5_ok}, TableVI={t6_ok}, Fig6={f6_ok}")


def main():
    t0 = time.time()
    write_reports()
    archive_to_obsidian()
    update_progress_table()
    self_audit()
    print(f"\n[ALL DONE] Step 7 finished in {time.time()-t0:.1f}s.", flush=True)


if __name__ == "__main__":
    main()
