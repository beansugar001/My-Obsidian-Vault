#!/usr/bin/env python3
"""Generate 5 publication-grade Chinese figures (PNG 260dpi + SVG) from verified
HAT parallel search simulation CSVs, real VCD waveforms, and Quartus Cyclone V STA logs.
"""
import csv
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

ROOT = Path(r"D:\project\RISCV-63300\_analysis\hat_parallel_search_repro")
P11 = ROOT / "11_TableIV指令延迟复测"
P13 = ROOT / "13_TableXII容量复测"
P14 = ROOT / "14_TableXI资源与时序"
P18 = ROOT / "18_论文对照图表"


def load_csv(p):
    with p.open("r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def save_fig(fig, stem):
    fig.savefig(P18 / f"{stem}.png", dpi=260, bbox_inches="tight")
    fig.savefig(P18 / f"{stem}.svg", bbox_inches="tight")
    plt.close(fig)


def parse_vcd_sig(vcd_path: Path, sig_name: str, c_start, c_end):
    lines = vcd_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    sym = None
    scope = []
    for ln in lines[:2000]:
        if ln.startswith("$scope"): scope.append(ln.split()[2])
        elif ln.startswith("$upscope"): scope.pop() if scope else None
        elif ln.startswith("$var"):
            parts = ln.split()
            name = ".".join(scope + [parts[4]])
            if name == "tb_table_iv_cpu.dut." + sig_name or name == "tb_table_iv_cpu." + sig_name:
                sym = parts[3]
                break
    cycs, vals = [], []
    cur = 0
    t = 0
    for ln in lines:
        if ln.startswith("#"):
            if t % 10000 == 5000:
                c = t // 10000
                if c_start <= c <= c_end:
                    cycs.append(c)
                    vals.append(cur)
            t = int(ln[1:])
        elif sym and ln == f"1{sym}": cur = 1
        elif sym and ln == f"0{sym}": cur = 0
    return cycs, vals


def main():
    P18.mkdir(parents=True, exist_ok=True)
    txii = load_csv(P13 / "txii_16groups_parallel_all.csv")
    lay  = load_csv(P13 / "txii_256_8layouts_99pct.csv")
    lkp  = load_csv(P13 / "txii_lookup_4caps_6trajs.csv")
    t4   = load_csv(P11 / "fullcpu_table_iv_parallel_runs.csv")
    qsta = load_csv(P14 / "quartus_cyclone_v_2tier_synth_sta.csv")

    # ------------------------------------------------------------------
    # Fig 1: Table XII 99% Allocation Latency across 64/128/256/512
    # ------------------------------------------------------------------
    fig, ax = plt.subplots(figsize=(11.5, 5.2))
    caps = [64, 128, 256, 512]
    x = np.arange(len(caps))
    by_ac = {(r["arch"], int(r["cap"]), r["occ_lbl"]): float(r["t2_mean"]) for r in txii}
    series = [
        ("V1 串行基线 (W=1)",      [by_ac[("V1_serial", c, "99%")] for c in caps],      "#cb181d", "o-", 2.2),
        ("V2 分组并行 (W=4)",      [by_ac[("V2_grp_w4", c, "99%")] for c in caps],      "#fd8d3c", "s-", 2.2),
        ("论文 Table XII (99%)",   [15.6, 17.8, 20.6, 24.9],                            "#000000", "D--",2.2),
        ("V2 分组并行 (W=16)",     [by_ac[("V2_grp_w16", c, "99%")] for c in caps],     "#3182bd", "^-", 2.0),
        ("V4 分层位图 (G=16, P0)", [by_ac[("V4_hier_g16_p0", c, "99%")] for c in caps], "#31a354", "v-", 2.4),
        ("V5 硬件空闲链表 (FIFO)", [by_ac[("V5_freelist", c, "99%")] for c in caps],    "#756bb1", "p-", 2.0),
    ]
    for lbl, ys, col, fmt, lw in series:
        ax.plot(x, ys, fmt, color=col, lw=lw, ms=7, label=lbl)
        for xi, yi in zip(x, ys):
            if "V1" in lbl or "论文" in lbl or "V4" in lbl or "W=4" in lbl:
                ax.annotate(f"{yi:.1f}", (xi, yi), textcoords="offset points", xytext=(0, 6), ha="center", fontsize=8, color=col)
    ax.set_xticks(x)
    ax.set_xticklabels([f"{c} 项" for c in caps], fontsize=10)
    ax.set_ylabel("99% 存活占用率平均分配延迟 T2 (cycles)", fontsize=10.5)
    ax.set_title("Table XII 四档容量 99% 占用分配延迟：串行 vs 并行架构 vs 论文宣称值 (1,000 随机样本/点)", fontsize=11.5, fontweight="bold")
    ax.set_ylim(0, 108)
    ax.grid(True, linestyle="--", alpha=0.4)
    ax.legend(loc="upper left", ncol=2, fontsize=9)
    save_fig(fig, "fig1_table_xii_4caps_99pct_parallel")

    # ------------------------------------------------------------------
    # Fig 2: Full-CPU Table IV Near-Full (75%-N-1) + 8-Layout Sensitivity
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.0, 5.2))
    t4_m = {(r["arch"], r["bench_id"]): float(r["t5_cyc_per_op"]) for r in t4}
    benches = ["exp03_nf_75", "exp03_nf_90", "exp03_nf_95", "exp03_nf_99", "exp03_nf_255"]
    blbls = ["75%\n(192)", "90%\n(230)", "95%\n(243)", "99%\n(253)", "N-1\n(255)"]
    xb = np.arange(len(benches))
    for albl, col, nm in [("V1_serial", "#cb181d", "V1 串行 (261)"), ("V2_grp16", "#3182bd", "V2 分组W=16 (23)"),
                          ("V4_hier16_p0", "#31a354", "V4 分层位图/V8-A (8)"), ("V5_freelist", "#756bb1", "V5 空闲链表 (7)")]:
        ys = [t4_m[(albl, b)] for b in benches]
        ax1.plot(xb, ys, "o-", color=col, lw=2.2, ms=6.5, label=nm)
    ax1.axhline(18.5, color="k", ls="--", lw=1.8, label="论文 Table IV 近满 (18.5)")
    ax1.set_xticks(xb); ax1.set_xticklabels(blbls, fontsize=9)
    ax1.set_ylabel("完整 CPU 单次 halloc 延迟 T5 (cycles)", fontsize=10)
    ax1.set_title("Table IV 完整 CPU 近满占用扫描 (256 项 HAT 连续前占)", fontsize=11, fontweight="bold")
    ax1.set_ylim(0, 285); ax1.grid(True, ls="--", alpha=0.4); ax1.legend(loc="center left", fontsize=8.5)

    # Panel 2: 8 layouts at 256 entries 99%
    lay_order = ["contiguous_front", "holes_back", "holes_mid", "uniform_random", "strided_frag", "natural_lifecycle", "holes_front", "contiguous_back"]
    lay_cn = ["连续前占", "后部空洞", "中部空洞", "均匀随机", "间隔碎片", "自然分布", "前部空洞", "连续后占"]
    lm = {(r["arch"], r["layout"]): float(r["t2_mean"]) for r in lay}
    xl = np.arange(len(lay_order))
    w = 0.25
    ax2.bar(xl - w, [lm[("V1_serial", l)] for l in lay_order], w, label="V1 串行 (7-260)", color="#cb181d")
    ax2.bar(xl,     [lm[("V2_grp_w16", l)] for l in lay_order], w, label="V2 分组W=16 (7-22)", color="#3182bd")
    ax2.bar(xl + w, [lm[("V4_hier_g16_p0", l)] for l in lay_order], w, label="V4 分层位图 (恒定7.0!)", color="#31a354")
    ax2.axhline(20.6, color="k", ls="--", lw=1.6, label="论文 256@99% (20.6)")
    ax2.set_xticks(xl); ax2.set_xticklabels(lay_cn, fontsize=8.5, rotation=20)
    ax2.set_ylabel("分配延迟 T2 (cycles)", fontsize=10)
    ax2.set_title("256 项 99% 占用下 8 种空闲布局敏感度对比", fontsize=11, fontweight="bold")
    ax2.set_ylim(0, 285); ax2.grid(axis="y", ls="--", alpha=0.4); ax2.legend(loc="upper right", fontsize=8.5)
    save_fig(fig, "fig2_table_iv_nearfull_and_8layouts")

    # ------------------------------------------------------------------
    # Fig 3: HAT Lookup across 4 capacities (Scattered + Zipf + MetaCache)
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 4.9))
    lk_m = {(r["arch"], int(r["cap"]), r["traj"]): (float(r["hat_t1_mean"]), float(r["mc_comb_mean"])) for r in lkp}
    for anm, col, lbl in [("V1_serial_lkp", "#cb181d", "V1 串行查询"), ("V6_match16", "#fd8d3c", "V6 16路并行匹配"),
                          ("V6_match64", "#3182bd", "V6 64路并行匹配"), ("V7_oid_direct", "#31a354", "V7 对象ID直索引")]:
        ax1.plot(x, [lk_m[(anm, c, "uniform_random_scattered")][0] for c in caps], "o-", color=col, lw=2.2, label=lbl)
    ax1.set_xticks(x); ax1.set_xticklabels([f"{c}" for c in caps]); ax1.set_xlabel("HAT 容量 (项)")
    ax1.set_ylabel("纯 HAT 查询延迟 T1 (cycles)"); ax1.set_title("分散布局 (64 对象) 纯 HAT 查询延迟", fontweight="bold")
    ax1.set_yscale("log"); ax1.grid(True, which="both", ls="--", alpha=0.4); ax1.legend(fontsize=8.5)

    for anm, col, lbl in [("V6_match16", "#fd8d3c", "V6_16 + 8项MetaCache (Zipf)"),
                          ("V6_match64", "#3182bd", "V6_64 + 8项MetaCache (分散)"),
                          ("V7_oid_direct", "#31a354", "V7_OID + 8项MetaCache (均匀)"),
                          ("V7_oid_direct", "#756bb1", "V7_OID + 8项MetaCache (Zipf)")]:
        tr = "zipf_locality" if "Zipf" in lbl else ("uniform_random_scattered" if "分散" in lbl else "uniform_random")
        ax2.plot(x, [lk_m[(anm, c, tr)][1] for c in caps], "s-", color=col, lw=2.1, label=lbl)
    ax2.plot(x, [3.8, 4.0, 4.2, 4.5], "D--", color="k", lw=2.2, label="论文 Table XII Lookup (3.8-4.5)")
    ax2.set_xticks(x); ax2.set_xticklabels([f"{c}" for c in caps]); ax2.set_xlabel("HAT 容量 (项)")
    ax2.set_ylabel("组合平均查询延迟 (cycles)"); ax2.set_title("真实 8 项 LRU MetaCache + 并行 HAT 组合查询延迟", fontweight="bold")
    ax2.set_ylim(2.0, 9.0); ax2.grid(True, ls="--", alpha=0.4); ax2.legend(fontsize=8.2)
    save_fig(fig, "fig3_lookup_parallel_and_oid")

    # ------------------------------------------------------------------
    # Fig 4: Quartus II 13.1 Cyclone V 28nm Real ALM / FF / Fmax Pareto
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.0, 5.2))
    qm = {r["proj"]: r for r in qsta if r["status"] == "STA_OK"}
    sel_256 = [
        ("eng_v1_serial_256",       "V1 串行"),
        ("eng_v2_grp4_256",         "V2 W=4"),
        ("eng_v2_grp16_256",        "V2 W=16"),
        ("eng_v2_grp64_256",        "V2 W=64"),
        ("eng_v3_full_p0_256",      "V3 全并行P0"),
        ("eng_v3_full_p1_256",      "V3 全并行P1"),
        ("eng_v4_hier_g16_p0_256",  "V4 分层P0"),
        ("eng_v4_hier_g16_p1_256",  "V4 分层P1"),
        ("eng_v5_freelist_256",     "V5 空闲链表"),
    ]
    xs = np.arange(len(sel_256))
    alms = [int(qm[k]["alm"]) for k, _ in sel_256]
    fmaxs = [float(qm[k]["fmax_mhz"]) for k, _ in sel_256]
    cols = ["#31a354" if fm >= 100.0 else "#cb181d" for fm in fmaxs]
    b1 = ax1.bar(xs, alms, 0.58, color="#6baed6", edgecolor="#08519c")
    for bar, v in zip(b1, alms):
        ax1.text(bar.get_x() + bar.get_width()/2, v + 20, str(v), ha="center", fontsize=8)
    ax1.set_xticks(xs); ax1.set_xticklabels([l for _, l in sel_256], rotation=22, fontsize=8.5)
    ax1.set_ylabel("Cyclone V 实测 ALM 资源消耗"); ax1.set_title("256 项搜索引擎真实布局布线资源 (Quartus 13.1)", fontweight="bold")
    ax1.grid(axis="y", ls="--", alpha=0.4)

    b2 = ax2.bar(xs, fmaxs, 0.58, color=cols, edgecolor="#222222")
    ax2.axhline(100.0, color="k", ls="--", lw=1.8, label="100 MHz 目标时钟")
    for bar, v in zip(b2, fmaxs):
        ax2.text(bar.get_x() + bar.get_width()/2, v + 2.5, f"{v:.1f}", ha="center", fontsize=8, fontweight="bold")
    ax2.set_xticks(xs); ax2.set_xticklabels([l for _, l in sel_256], rotation=22, fontsize=8.5)
    ax2.set_ylabel("TimeQuest 静态时序 Fmax (MHz)"); ax2.set_ylim(0, 165)
    ax2.set_title("256 项搜索引擎真实 Fmax 与 100 MHz 时序收敛 (绿=通过, 红=不满足)", fontweight="bold")
    ax2.grid(axis="y", ls="--", alpha=0.4); ax2.legend(loc="upper right", fontsize=9)
    save_fig(fig, "fig4_quartus_alm_ff_fmax_pareto")

    # ------------------------------------------------------------------
    # Fig 5: Real VCD Waveform Comparison: V1 Serial (261 cyc) vs V8A (8 cyc)
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(13.5, 4.8))
    # Find meas_start for V1 and V8A from their logs!
    def get_meas_start(log_p):
        for ln in log_p.read_text(encoding="utf-8", errors="ignore").splitlines():
            if ln.startswith("T4_RESULT,"):
                kv = dict(x.split("=") for x in ln.split(",")[1:])
                return int(kv["t_meas_s"])
        return 1000

    s_v1 = get_meas_start(P11 / "exp03_nf_99_V1_serial.log")
    s_v8 = get_meas_start(P11 / "exp03_nf_99_V8A_comb_wrap.log")
    c1, f1 = parse_vcd_sig(P11 / "exp03_nf_99_V1_serial.vcd", "freeze", s_v1 - 5, s_v1 + 275)
    c8, f8 = parse_vcd_sig(P11 / "exp03_nf_99_V8A_comb_wrap.vcd", "freeze", s_v8 - 5, s_v8 + 275)
    ax1.step([c - s_v1 for c in c1], f1, where="post", color="#cb181d", lw=1.8)
    ax1.fill_between([c - s_v1 for c in c1], 0, f1, step="post", color="#cb181d", alpha=0.25)
    ax1.set_title("实测 VCD 波形对比（256 项 99% 近满分配）：V1 串行基线流水线冻结 260 拍 (T5 = 261 cyc)", fontweight="bold")
    ax1.set_yticks([0, 1]); ax1.set_yticklabels(["运行", "freeze=1"]); ax1.set_xlim(-5, 275); ax1.grid(axis="x", ls="--", alpha=0.4)

    ax2.step([c - s_v8 for c in c8], f8, where="post", color="#31a354", lw=1.8)
    ax2.fill_between([c - s_v8 for c in c8], 0, f8, step="post", color="#31a354", alpha=0.25)
    ax2.set_title("同条件下 V8-A 组合并行架构 (V4 分层位图 G=16)：仅冻结 7 拍 (T5 = 8 cyc，实测加速 32.63×!)", fontweight="bold")
    ax2.set_yticks([0, 1]); ax2.set_yticklabels(["运行", "freeze=1"]); ax2.set_xlim(-5, 275)
    ax2.set_xlabel("相对测量窗口起点偏移时钟周期 (cycles)"); ax2.grid(axis="x", ls="--", alpha=0.4)
    plt.tight_layout()
    save_fig(fig, "fig5_real_vcd_v1_vs_v8a_nearfull")

    print("Generated all 5 publication-grade Chinese figures (PNG + SVG) in", P18)


if __name__ == "__main__":
    main()
