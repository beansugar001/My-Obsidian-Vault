import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np

ROOT = Path(r"D:\project\RISCV-63300\_analysis\table7_interrupt_repro")
PLOTS = ROOT / "plots"
PLOTS.mkdir(parents=True, exist_ok=True)

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 150

COLORS = {
    "base": "#2E86AB",
    "sehtag_v3": "#D9534F",
    "sehtag_v7": "#F0AD4E",
    "paper": "#333333",
}
LABELS = {
    "base": "BASE (无防护)",
    "sehtag_v3": "SEHTAG V3 (BRAM HAT+MetaCache)",
    "sehtag_v7": "SEHTAG V7 (流水化检查+乘法)",
}


def save_fig(fig, stem):
    fig.savefig(PLOTS / f"{stem}.png", dpi=300, bbox_inches="tight")
    fig.savefig(PLOTS / f"{stem}.svg", bbox_inches="tight")
    plt.close(fig)
    print(f"[OK] Saved {stem}.png & .svg")


def plot_fig1_hist(s2):
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.2), sharey=False)
    panels = [
        (axes[0], "ex_entry_t0_t4", "纯硬件入口延迟 T0 -> T4 (cycles)", None),
        (axes[1], "body_entry_t0_t5b", "含真实 GCC 中断序言延迟 T0 -> T5_body (cycles)", (24, 29, 27, 35)),
    ]
    for ax, key, title, paper_ref in panels:
        for cfg in ("base", "sehtag_v3", "sehtag_v7"):
            hist = {int(k): v for k, v in s2[cfg]["metrics"][key]["hist"].items()}
            xs = sorted(hist.keys())
            ys = [100.0 * hist[x] / s2[cfg]["n"] for x in xs]
            offset = {"base": -0.25, "sehtag_v3": 0.0, "sehtag_v7": 0.25}[cfg]
            ax.bar([x + offset for x in xs], ys, width=0.26, alpha=0.85,
                   color=COLORS[cfg], label=f"{LABELS[cfg]} (P99={s2[cfg]['metrics'][key]['p99']}, Max={s2[cfg]['metrics'][key]['max']})")
        if paper_ref:
            bp99, bmax, sp99, smax = paper_ref
            ax.axvline(bp99, color=COLORS["base"], linestyle="--", linewidth=1.2, alpha=0.7, label=f"论文 BASE P99={bp99} / Max={bmax}")
            ax.axvline(bmax, color=COLORS["base"], linestyle=":", linewidth=1.2, alpha=0.7)
            ax.axvline(sp99, color=COLORS["sehtag_v3"], linestyle="--", linewidth=1.4, alpha=0.8, label=f"论文 SEHTAG P99={sp99} / Max={smax}")
            ax.axvline(smax, color=COLORS["sehtag_v3"], linestyle=":", linewidth=1.4, alpha=0.8)
        ax.set_title(title, fontsize=11, fontweight="bold")
        ax.set_xlabel("中断响应延迟 (处理器时钟周期)", fontsize=10)
        ax.set_ylabel("占比 (%)", fontsize=10)
        ax.set_yscale("log")
        ax.set_ylim(1e-3, 120)
        ax.grid(True, linestyle="--", alpha=0.35)
        ax.legend(fontsize=8.2, loc="upper right")
    fig.suptitle("Table VII 正式实验 (N=100,000/平台)：中断响应延迟分布直方图 (对数纵轴)", fontsize=12.5, fontweight="bold", y=1.02)
    save_fig(fig, "fig1_irq_latency_hist")


def plot_fig2_cdf(s2):
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.2), sharey=True)
    panels = [
        (axes[0], "ex_entry_t0_t4", "纯硬件入口延迟 T0 -> T4 CDF"),
        (axes[1], "body_entry_t0_t5b", "含 GCC 中断序言延迟 T0 -> T5_body CDF"),
    ]
    for ax, key, title in panels:
        for cfg in ("base", "sehtag_v3", "sehtag_v7"):
            hist = {int(k): v for k, v in s2[cfg]["metrics"][key]["hist"].items()}
            xs = sorted(hist.keys())
            cum = np.cumsum([hist[x] for x in xs]) / s2[cfg]["n"]
            # Step CDF
            x_plot = [xs[0] - 1] + xs
            y_plot = [0.0] + list(cum)
            ax.step(x_plot, y_plot, where="post", linewidth=2.2, color=COLORS[cfg],
                    label=f"{LABELS[cfg]} (mean={s2[cfg]['metrics'][key]['mean']:.2f}, P99={s2[cfg]['metrics'][key]['p99']}, Max={s2[cfg]['metrics'][key]['max']})")
        ax.axhline(0.99, color="#666666", linestyle="--", linewidth=1.0, label="P99 (0.99)")
        ax.axhline(0.90, color="#999999", linestyle=":", linewidth=1.0, label="P90 (0.90)")
        ax.set_title(title, fontsize=11, fontweight="bold")
        ax.set_xlabel("中断响应延迟 (cycles)", fontsize=10)
        ax.grid(True, linestyle="--", alpha=0.35)
        ax.legend(fontsize=8.3, loc="lower right")
    axes[0].set_ylabel("累积分布概率 CDF", fontsize=10)
    axes[0].set_ylim(0, 1.03)
    fig.suptitle("Table VII 正式实验 (N=100,000/平台)：中断延迟经验累积分布曲线 (CDF)", fontsize=12.5, fontweight="bold", y=1.02)
    save_fig(fig, "fig2_irq_latency_cdf")


def plot_fig3_comparison(s2):
    fig, axes = plt.subplots(1, 2, figsize=(13.2, 5.2))
    # Left panel: Absolute P99 & Max across metrics and Paper
    cats = ["论文 Table VII\n(FPGA)", "本地 T0->T5_body\n(含GCC序言)", "本地 T0->T4\n(纯硬件入口)"]
    x = np.arange(len(cats))
    w = 0.18

    base_p99 = [24, s2["base"]["metrics"]["body_entry_t0_t5b"]["p99"], s2["base"]["metrics"]["ex_entry_t0_t4"]["p99"]]
    base_max = [29, s2["base"]["metrics"]["body_entry_t0_t5b"]["max"], s2["base"]["metrics"]["ex_entry_t0_t4"]["max"]]
    v3_p99   = [27, s2["sehtag_v3"]["metrics"]["body_entry_t0_t5b"]["p99"], s2["sehtag_v3"]["metrics"]["ex_entry_t0_t4"]["p99"]]
    v3_max   = [35, s2["sehtag_v3"]["metrics"]["body_entry_t0_t5b"]["max"], s2["sehtag_v3"]["metrics"]["ex_entry_t0_t4"]["max"]]

    ax = axes[0]
    b1 = ax.bar(x - 1.5*w, base_p99, w, color="#4EA8DE", label="BASE P99")
    b2 = ax.bar(x - 0.5*w, base_max, w, color="#1D3557", label="BASE Max")
    b3 = ax.bar(x + 0.5*w, v3_p99,   w, color="#E76F51", label="SEHTAG (V3) P99")
    b4 = ax.bar(x + 1.5*w, v3_max,   w, color="#9B2226", label="SEHTAG (V3) Max")
    for bars in (b1, b2, b3, b4):
        for bar in bars:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2, h + 0.5, f"{int(h)}", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(cats, fontsize=9.5)
    ax.set_ylabel("延迟 (cycles)", fontsize=10)
    ax.set_ylim(0, 41)
    ax.set_title("绝对延迟对比 (BASE vs SEHTAG V3 vs 论文)", fontsize=11, fontweight="bold")
    ax.grid(True, axis="y", linestyle="--", alpha=0.35)
    ax.legend(fontsize=8.5, ncol=2)

    # Right panel: Incremental overhead over BASE (Delta P99 & Delta Max) + V7
    ax2 = axes[1]
    groups = ["论文 Table VII\n(SEHTAG - BASE)", "本地 V3 WL0\n(高频halloc)", "本地 V3 Scene9\n(低占空混合)", "本地 V7 WL0\n(流水化检查)"]
    d_p99 = [
        27 - 24,
        s2["sehtag_v3"]["metrics"]["ex_entry_t0_t4"]["p99"] - s2["base"]["metrics"]["ex_entry_t0_t4"]["p99"],
        16 - 9,  # Scene 9 V3 vs BASE
        s2["sehtag_v7"]["metrics"]["ex_entry_t0_t4"]["p99"] - s2["base"]["metrics"]["ex_entry_t0_t4"]["p99"],
    ]
    d_max = [
        35 - 29,
        s2["sehtag_v3"]["metrics"]["ex_entry_t0_t4"]["max"] - s2["base"]["metrics"]["ex_entry_t0_t4"]["max"],
        19 - 9,  # Scene 9 V3 vs BASE
        s2["sehtag_v7"]["metrics"]["ex_entry_t0_t4"]["max"] - s2["base"]["metrics"]["ex_entry_t0_t4"]["max"],
    ]
    x2 = np.arange(len(groups))
    r1 = ax2.bar(x2 - 0.18, d_p99, 0.34, color="#E76F51", label="相对 BASE 的 ΔP99 (cycles)")
    r2 = ax2.bar(x2 + 0.18, d_max, 0.34, color="#9B2226", label="相对 BASE 的 ΔMax (cycles)")
    for bars in (r1, r2):
        for bar in bars:
            h = bar.get_height()
            ax2.text(bar.get_x() + bar.get_width()/2, h + 0.3, f"+{int(h)}", ha="center", va="bottom", fontsize=9, fontweight="bold")
    ax2.set_xticks(x2)
    ax2.set_xticklabels(groups, fontsize=9)
    ax2.set_ylabel("相对 BASE 额外增量 (cycles)", fontsize=10)
    ax2.set_ylim(0, 14)
    ax2.set_title("相对 BASE 增量对比 (消除序言差异后)", fontsize=11, fontweight="bold")
    ax2.grid(True, axis="y", linestyle="--", alpha=0.35)
    ax2.legend(fontsize=8.8)

    fig.suptitle("BASE / SEHTAG V3 / SEHTAG V7 与论文 Table VII 对比分析", fontsize=12.5, fontweight="bold", y=1.02)
    save_fig(fig, "fig3_base_sehtag_v7_paper")


def plot_fig4_workloads(s3):
    order = [
        ("s1_idle_loop",             "S1 空闲循环"),
        ("s2_int_alu",               "S2 整数运算"),
        ("s3_mem_rw",                "S3 内存读写"),
        ("s8_mul_loop",              "S8 乘法运算"),
        ("s5_metacache_hit",         "S5 缓存命中"),
        ("s6_metacache_miss",        "S6 缓存未命中"),
        ("s9_mixed_workload",        "S9 混合负载"),
        ("s4_freq_halloc_hfree",     "S4 频繁分配释放"),
        ("s7_hat_active_contention", "S7 HAT争用"),
    ]
    x = np.arange(len(order))
    w = 0.25
    fig, axes = plt.subplots(2, 1, figsize=(13.5, 8.2), sharex=True)

    for ax, metric, mlabel in [(axes[0], "p99", "P99 延迟 (T0->T5_body, cycles)"),
                               (axes[1], "max", "Max 最大延迟 (T0->T5_body, cycles)")]:
        for idx, cfg in enumerate(("base", "sehtag_v3", "sehtag_v7")):
            vals = [s3[slug]["cfgs"][cfg]["t0_t5b"][metric] for slug, _ in order]
            bars = ax.bar(x + (idx - 1) * w, vals, w, color=COLORS[cfg], label=LABELS[cfg])
            for bar in bars:
                h = bar.get_height()
                ax.text(bar.get_x() + bar.get_width()/2, h + 0.4, f"{int(h)}", ha="center", va="bottom", fontsize=7.8)
        if metric == "p99":
            ax.axhline(24, color=COLORS["base"], linestyle="--", alpha=0.6, label="论文 BASE P99=24")
            ax.axhline(27, color=COLORS["sehtag_v3"], linestyle="--", alpha=0.7, label="论文 SEHTAG P99=27")
        else:
            ax.axhline(29, color=COLORS["base"], linestyle="--", alpha=0.6, label="论文 BASE Max=29")
            ax.axhline(35, color=COLORS["sehtag_v3"], linestyle="--", alpha=0.7, label="论文 SEHTAG Max=35")
        ax.set_ylabel(mlabel, fontsize=10)
        ax.set_ylim(0, 39)
        ax.grid(True, axis="y", linestyle="--", alpha=0.35)
        ax.legend(fontsize=8.2, ncol=3, loc="upper left")

    axes[1].set_xticks(x)
    axes[1].set_xticklabels([lbl for _, lbl in order], fontsize=9.5, rotation=15, ha="right")
    fig.suptitle("阶段 3 单变量后台负载对照 (N=2,000/场景)：不同指令与安全部件争用对中断延迟的影响", fontsize=12.5, fontweight="bold", y=0.99)
    save_fig(fig, "fig4_9workloads_comparison")


def plot_fig5_vcd(vcd):
    fig, axes = plt.subplots(3, 1, figsize=(14, 9.2), sharex=False)
    specs = [
        (axes[0], "base",      "BASE 最大延迟样本 (Batch 0, IRQ #5: T0->T4=9, T0->T5_body=19; 根因: jal 跳转冲刷延迟 +1 cyc)", 14),
        (axes[1], "sehtag_v3", "SEHTAG V3 最大延迟样本 (Batch 0, IRQ #63: T0->T4=19, T0->T5_body=29; 根因: HALLOC 7cyc + 冷MetaCache未命中 4cyc 串联)", 22),
        (axes[2], "sehtag_v7", "SEHTAG V7 最大延迟样本 (Batch 0, IRQ #30: T0->T4=20, T0->T5_body=30; 根因: 同V3 + wb_valid 寄存检查级 +1cyc)", 23),
    ]
    sig_list = [
        ("irq",          "timer_irq (int_i[0])", "#1D3557"),
        ("if_int",       "if_int_flag_o",        "#457B9D"),
        ("freeze",       "dut.freeze",           "#D9534F"),
        ("lifecycle",    "HALLOC/HFREE",         "#E76F51"),
        ("mc_stall",     "MetaCache mc_stall",   "#F4A261"),
        ("jump",         "ex_jump_flag_o",       "#2A9D8F"),
        ("clint_assert", "clint_int_assert_o",   "#6A4C93"),
    ]

    for ax, cfg, title, max_rel in specs:
        cycs = [r for r in vcd[cfg]["cycles"] if -1 <= r["rel"] <= max_rel]
        rels = [r["rel"] for r in cycs]
        n_sigs = len(sig_list)
        for s_idx, (key, label, col) in enumerate(sig_list):
            y0 = (n_sigs - 1 - s_idx) * 1.35
            vals = [1 if str(r[key]) == "1" else 0 for r in cycs]
            x_step = rels + [rels[-1] + 1]
            y_step = [y0 + 0.8 * v for v in vals] + [y0 + 0.8 * vals[-1]]
            ax.step(x_step, y_step, where="post", color=col, linewidth=1.8)
            ax.fill_between(x_step, y0, y_step, step="post", color=col, alpha=0.22)
            ax.text(rels[0] - 0.25, y0 + 0.35, label, ha="right", va="center", fontsize=8.3, fontweight="bold", color=col)

        # Annotate CLINT states and key milestones along the top
        y_top = n_sigs * 1.35 + 0.25
        for r in cycs:
            if r["csr_state"] != "IDLE":
                ax.text(r["rel"] + 0.5, y_top, r["csr_state"], ha="center", va="center",
                        fontsize=7.3, fontweight="bold", bbox=dict(boxstyle="round,pad=0.18", fc="#EFEFEF", ec="#666666"))
            if r["rel"] == 0:
                ax.axvline(0, color="#1D3557", linestyle="--", linewidth=1.1, alpha=0.7)
            if r["ex_pc"] in ("0x000000ac", "0x00000068") and r["rel"] > 2:
                ax.axvline(r["rel"], color="#2A9D8F", linestyle="--", linewidth=1.2)
                ax.text(r["rel"] + 0.1, y_top + 0.55, f"T4(EX@ISR)\n+{r['rel']-1}cyc", color="#2A9D8F", fontsize=7.8, fontweight="bold")
        ax.set_xlim(rels[0], rels[-1] + 1)
        ax.set_ylim(-0.3, y_top + 1.2)
        ax.set_yticks([])
        ax.set_xticks(range(rels[0], rels[-1] + 1))
        ax.set_title(title, fontsize=10.2, fontweight="bold", loc="left")
        ax.grid(True, axis="x", linestyle=":", alpha=0.45)

    axes[-1].set_xlabel("相对 T0 的时钟周期偏移 (cycles; VCD 采样点在 posedge+1ns)", fontsize=10)
    fig.suptitle("真实 VCD 波形提取：BASE / SEHTAG V3 / SEHTAG V7 最大中断延迟样本逐周期根因分析", fontsize=12.5, fontweight="bold", y=0.995)
    plt.tight_layout()
    save_fig(fig, "fig5_max_latency_vcd_waveform")


def main():
    s2 = json.loads((ROOT / "data/stage2_stats.json").read_text(encoding="utf-8"))
    s3 = json.loads((ROOT / "data/stage3_stats.json").read_text(encoding="utf-8"))
    vcd = json.loads((ROOT / "data/vcd_cycle_traces.json").read_text(encoding="utf-8"))
    plot_fig1_hist(s2)
    plot_fig2_cdf(s2)
    plot_fig3_comparison(s2)
    plot_fig4_workloads(s3)
    plot_fig5_vcd(vcd)


if __name__ == "__main__":
    main()
