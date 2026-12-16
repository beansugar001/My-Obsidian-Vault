import json
import os
import re
import shutil
import subprocess as sp
import time
from pathlib import Path

QBIN = Path(r"D:\quartus\quartus\bin64")
QMAP = str(QBIN / "quartus_map.exe")
QFIT = str(QBIN / "quartus_fit.exe")
QSTA = str(QBIN / "quartus_sta.exe")
QPOW = str(QBIN / "quartus_pow.exe")
QEDA = str(QBIN / "quartus_eda.exe")

CRIT_TCL = r"""
project_open q
create_timing_netlist
read_sdc
update_timing_netlist
report_timing -setup -npaths 5 -detail full_path -file critical_setup.rpt
report_timing -hold  -npaths 3 -detail full_path -file critical_hold.rpt
report_ucp -file unconstrained.rpt
delete_timing_netlist
project_close
"""


def run_stage(cmd, cwd: Path, log_path: Path, timeout=1800):
    t0 = time.time()
    with log_path.open("w", encoding="utf-8") as log:
        log.write(f"# CMD: {' '.join(cmd)}\n")
        log.flush()
        try:
            r = sp.run(cmd, cwd=cwd, stdout=log, stderr=sp.STDOUT, timeout=timeout)
            rc = r.returncode
        except sp.TimeoutExpired:
            log.write("\n# TIMEOUT\n")
            rc = -999
    return rc, round(time.time() - t0, 2)


def _re_num(pat, text):
    m = re.search(pat, text)
    return int(m.group(1).replace(",", "")) if m else None


def _first_float(s):
    m = re.search(r"([-\d.]+)", str(s))
    return float(m.group(1)) if m else None


def parse_critical_path(crit_text: str):
    if not crit_text:
        return {}
    info = {}
    for k, pat in [
        ("slack_ns", r"Slack\s*:\s*([-\d.]+)"),
        ("from_node", r"From Node\s*:\s*(.+)"),
        ("to_node", r"To Node\s*:\s*(.+)"),
        ("data_delay_ns", r"Data Delay\s*:\s*([-\d.]+)"),
    ]:
        m = re.search(pat, crit_text)
        if m:
            v = m.group(1).strip()
            info[k] = float(v) if k.endswith("_ns") else v
    m_p1 = re.search(r"Data Arrival Path(.*?)Data Required Path", crit_text, re.S)
    if m_p1:
        blk = m_p1.group(1)
        cells = [float(x) for x in re.findall(r";\s*([-\d.]+)\s*;\s*CELL\s*;", blk)]
        ics = [float(x) for x in re.findall(r";\s*([-\d.]+)\s*;\s*IC\s*;", blk)]
        luts = len(re.findall(r"combout", blk))
        info["logic_delay_ns"] = round(sum(cells), 3)
        info["routing_delay_ns"] = round(sum(ics), 3)
        info["logic_levels_combout"] = luts
    return info


def parse_fit_entity_table(fit_rpt_text: str):
    """Parse Quartus 'Fitter Resource Utilization by Entity' accurately with named fields."""
    if not fit_rpt_text:
        return []
    m = re.search(
        r"Fitter Resource Utilization by Entity\s*\n\+-+\+\n(.*?)\n\+-+\+\n\n",
        fit_rpt_text,
        re.S,
    )
    if not m:
        return []
    rows = []
    for line in m.group(1).splitlines():
        if not line.startswith(";"):
            continue
        cols = [c.strip() for c in line.strip(";").split(";")]
        if len(cols) < 11:
            continue
        ent = cols[0]
        if not ent or ent.startswith("Compilation Hierarchy") or ent.startswith("Node"):
            continue
        # Cyclone V Fitter Resource Utilization by Entity columns:
        # 0: Entity | 1: ALMs needed [=A-B+C] | 2: [A] | 3: [B] | 4: [C] | 5: ALMs for mem |
        # 6: Comb ALUTs | 7: Dedicated Logic Regs | 8: I/O Regs | 9: Block Mem Bits | 10: M10Ks | 11: DSP
        def inc_self(s):
            m2 = re.match(r"([\d.,]+)\s*\(([\d.,]+)\)", s)
            if m2:
                return float(m2.group(1).replace(",", "")), float(m2.group(2).replace(",", ""))
            v = _first_float(s.replace(",", ""))
            return v, v

        alm_inc, alm_self = inc_self(cols[1])
        alut_inc, alut_self = inc_self(cols[6])
        ff_inc, ff_self = inc_self(cols[7])
        bmem = _first_float(cols[9].replace(",", ""))
        m10k = _first_float(cols[10].replace(",", ""))
        dsp = _first_float(cols[11].replace(",", "")) if len(cols) > 11 else 0.0
        rows.append({
            "entity": ent,
            "alm_inc": alm_inc, "alm_self": alm_self,
            "comb_alut_inc": alut_inc, "comb_alut_self": alut_self,
            "ff_inc": ff_inc, "ff_self": ff_self,
            "block_mem_bits": int(bmem) if bmem is not None else 0,
            "m10k": int(m10k) if m10k is not None else 0,
            "dsp": int(dsp) if dsp is not None else 0,
        })
    return rows


def snapshot_sta(proj_dir: Path, snap_name: str, period_ns: float):
    """Run STA + critical path report at exact period_ns and archive into proj_dir/snap_name without overwriting other snapshots."""
    snap_dir = proj_dir / snap_name
    snap_dir.mkdir(parents=True, exist_ok=True)
    sdc_txt = (
        f"create_clock -name clk -period {period_ns:.3f} [get_ports {{clk}}]\n"
        f"derive_clock_uncertainty\n"
    )
    (proj_dir / "q.sdc").write_text(sdc_txt, encoding="utf-8")
    rc_sta, dt_sta = run_stage([QSTA, "q"], proj_dir, snap_dir / "sta.log")
    rc_cr, dt_cr = run_stage([QSTA, "-t", "crit.tcl"], proj_dir, snap_dir / "crit.log")

    for fn in ["q.sdc", "q.sta.rpt", "q.sta.summary", "critical_setup.rpt", "critical_hold.rpt", "unconstrained.rpt"]:
        src = proj_dir / fn
        if src.exists():
            shutil.copy2(src, snap_dir / fn)

    def rd(fn):
        p = snap_dir / fn
        return p.read_text(encoding="utf-8", errors="ignore") if p.exists() else ""

    sta_sum = rd("q.sta.summary")
    sta_rpt = rd("q.sta.rpt")
    crit_rpt = rd("critical_setup.rpt")
    ucp_rpt = rd("unconstrained.rpt")

    fmax_all = [float(x) for x in re.findall(r"(?m)^;\s*([\d.]+)\s*MHz\s*;.*?; clk\s*;", sta_rpt)]
    setup_pairs = [(float(a), float(b)) for a, b in re.findall(r"Setup 'clk'\s+Slack\s*:\s*([-\d.]+)\s+TNS\s*:\s*([-\d.]+)", sta_sum)]
    hold_pairs = [(float(a), float(b)) for a, b in re.findall(r"Hold 'clk'\s+Slack\s*:\s*([-\d.]+)\s+TNS\s*:\s*([-\d.]+)", sta_sum)]
    ucp_in = _re_num(r"Unconstrained Input Ports\s*;\s*([\d,]+)", ucp_rpt)
    ucp_out = _re_num(r"Unconstrained Output Ports\s*;\s*([\d,]+)", ucp_rpt)

    return {
        "snap_name": snap_name,
        "rc_sta": rc_sta,
        "rc_crit": rc_cr,
        "sta_s": dt_sta,
        "crit_s": dt_cr,
        "target_period_ns": round(period_ns, 3),
        "target_mhz": round(1000.0 / period_ns, 2),
        "fmax_mhz": min(fmax_all) if fmax_all else None,
        "fmax_corners": fmax_all,
        "setup_wns_ns": min(p[0] for p in setup_pairs) if setup_pairs else None,
        "setup_tns_ns": min(p[1] for p in setup_pairs) if setup_pairs else None,
        "hold_wns_ns": min(p[0] for p in hold_pairs) if hold_pairs else None,
        "hold_tns_ns": min(p[1] for p in hold_pairs) if hold_pairs else None,
        "timing_met": bool(setup_pairs and hold_pairs and min(p[0] for p in setup_pairs) >= 0 and min(p[0] for p in hold_pairs) >= 0),
        "critical_path": parse_critical_path(crit_rpt),
        "unconstrained_in": ucp_in,
        "unconstrained_out": ucp_out,
    }


def build_quartus_project(proj_dir: Path, top_entity: str, verilog_files, include_dirs=None,
                          macros=None, period_ns=10.0, virtual_ports=None, seed=1,
                          effort="fast", extra_qsf=None, run_extra_sta_50_fmax=False):
    proj_dir.mkdir(parents=True, exist_ok=True)
    local_files = []
    for vf in verilog_files:
        p = Path(vf)
        shutil.copy2(p, proj_dir / p.name)
        local_files.append(p.name)
    for inc in (include_dirs or []):
        def_p = Path(inc) / "defines.v"
        if def_p.exists():
            shutil.copy2(def_p, proj_dir / "defines.v")

    (proj_dir / "q.qpf").write_text('PROJECT_REVISION = "q"\n', encoding="utf-8")
    (proj_dir / "q.sdc").write_text(
        f"create_clock -name clk -period {period_ns:.3f} [get_ports {{clk}}]\n"
        f"derive_clock_uncertainty\n",
        encoding="utf-8",
    )

    qsf_lines = [
        'set_global_assignment -name FAMILY "Cyclone V"',
        'set_global_assignment -name DEVICE 5CSEMA5F31C6',
        f'set_global_assignment -name TOP_LEVEL_ENTITY {top_entity}',
        'set_global_assignment -name SDC_FILE q.sdc',
        'set_global_assignment -name NUM_PARALLEL_PROCESSORS 2',
        'set_global_assignment -name AUTO_RAM_RECOGNITION ON',
        f'set_global_assignment -name SEED {seed}',
    ]
    for lf in local_files:
        if lf != "defines.v":
            qsf_lines.append(f'set_global_assignment -name VERILOG_FILE {lf}')
    for k, v in (macros or {}).items():
        if v is None:
            qsf_lines.append(f'set_global_assignment -name VERILOG_MACRO "{k}"')
        else:
            qsf_lines.append(f'set_global_assignment -name VERILOG_MACRO "{k}={v}"')
    for vp in (virtual_ports or []):
        qsf_lines.append(f'set_instance_assignment -name VIRTUAL_PIN ON -to {vp}')
    for ex in (extra_qsf or []):
        qsf_lines.append(ex)

    (proj_dir / "q.qsf").write_text("\n".join(qsf_lines) + "\n", encoding="utf-8")
    (proj_dir / "crit.tcl").write_text(CRIT_TCL, encoding="utf-8")

    timings = {}
    rc_map, timings["map_s"] = run_stage([QMAP, "q"], proj_dir, proj_dir / "map.log")
    if rc_map != 0:
        return {"status": "MAP_FAIL", "proj_dir": str(proj_dir), "rc_map": rc_map, "timings": timings}

    fit_cmd = [QFIT] + ([f"--effort={effort}"] if effort else []) + ["q"]
    rc_fit, timings["fit_s"] = run_stage(fit_cmd, proj_dir, proj_dir / "fit.log")
    if rc_fit != 0:
        return {"status": "FIT_FAIL", "proj_dir": str(proj_dir), "rc_fit": rc_fit, "timings": timings}

    # Always archive STA_100MHz first
    sta_100 = snapshot_sta(proj_dir, "STA_100MHz", period_ns)
    timings["sta_100_s"] = sta_100["sta_s"] + sta_100["crit_s"]

    sta_50 = None
    sta_fmax = None
    if run_extra_sta_50_fmax and sta_100.get("fmax_mhz"):
        sta_50 = snapshot_sta(proj_dir, "STA_50MHz", 20.0)
        fmax_period = round(1000.0 / sta_100["fmax_mhz"] + 0.005, 3)
        sta_fmax = snapshot_sta(proj_dir, "STA_Fmax", fmax_period)
        # Restore 100 MHz SDC & summary in root so root matches STA_100MHz
        for fn in ["q.sdc", "q.sta.rpt", "q.sta.summary", "critical_setup.rpt", "critical_hold.rpt", "unconstrained.rpt"]:
            src = proj_dir / "STA_100MHz" / fn
            if src.exists():
                shutil.copy2(src, proj_dir / fn)

    def rd(fn):
        p = proj_dir / fn
        return p.read_text(encoding="utf-8", errors="ignore") if p.exists() else ""

    map_sum = rd("q.map.summary")
    fit_sum = rd("q.fit.summary")
    fit_rpt = rd("q.fit.rpt")
    map_rpt = rd("q.map.rpt")

    alm = _re_num(r"in ALMs\)\s*:\s*([\d,]+)", fit_sum)
    alm_map = _re_num(r"in ALMs\)\s*:\s*([\d,]+)", map_sum)
    comb_alut = _re_num(r"Combinational ALUT usage for logic\s*;\s*([\d,]+)", fit_rpt) or _re_num(r"Combinational ALUT usage for logic\s*;\s*([\d,]+)", map_rpt)
    ff = _re_num(r"Total registers\s*:\s*([\d,]+)", fit_sum) or _re_num(r"Total registers\s*:\s*([\d,]+)", map_sum)
    bram_bits = _re_num(r"Total block memory bits\s*:\s*([\d,]+)", fit_sum)
    if bram_bits is None:
        bram_bits = _re_num(r"Total block memory bits\s*:\s*([\d,]+)", map_sum)
    m10k = _re_num(r"M10K blocks\s*;\s*([\d,]+)", fit_rpt)
    if m10k is None:
        m10k = _re_num(r"M10K block\s*;\s*([\d,]+)", fit_rpt)
    dsp = _re_num(r"Total DSP Blocks\s*:\s*([\d,]+)", fit_sum)
    if dsp is None:
        dsp = _re_num(r"Total DSP Blocks\s*:\s*([\d,]+)", map_sum)
    util_m = re.search(r"in ALMs\)\s*:\s*[\d,]+\s*/\s*[\d,]+\s*\(\s*([\d.<]+)\s*%\s*\)", fit_sum)
    alm_util_pct = util_m.group(1) if util_m else ""

    latches = len(re.findall(r"Warning.*inferred latch", map_rpt, re.I))
    comb_loops = len(re.findall(r"combinational loop", map_rpt + rd("STA_100MHz/q.sta.rpt"), re.I))
    multi_drv = len(re.findall(r"multiple drivers", map_rpt, re.I))

    return {
        "status": "OK" if sta_100["rc_sta"] == 0 else "STA_FAIL",
        "proj_dir": str(proj_dir),
        "seed": seed,
        "alm": alm,
        "alm_map": alm_map,
        "comb_alut": comb_alut,
        "ff": ff,
        "m10k": m10k if m10k is not None else (0 if (bram_bits or 0) == 0 else None),
        "bram_bits": bram_bits,
        "dsp": dsp,
        "alm_util_pct": alm_util_pct,
        "warnings_latch": latches,
        "warnings_comb_loop": comb_loops,
        "warnings_multi_driver": multi_drv,
        "sta_100mhz": sta_100,
        "sta_50mhz": sta_50,
        "sta_fmax": sta_fmax,
        "fit_entities": parse_fit_entity_table(fit_rpt),
        "timings": timings,
    }


def run_powerplay(proj_dir: Path, out_pow_dir: Path, tag: str, mode="vectorless",
                  toggle_rate=12.5, vcd_path=None, freq_mhz=50.0, voltage_mv=1100):
    """Run PowerPlay without corrupting STA_100MHz archive! Restores STA_100MHz root files after run."""
    out_pow_dir.mkdir(parents=True, exist_ok=True)
    period_ns = 1000.0 / freq_mhz
    (proj_dir / "q.sdc").write_text(
        f"create_clock -name clk -period {period_ns:.3f} [get_ports {{clk}}]\n"
        f"derive_clock_uncertainty\n",
        encoding="utf-8",
    )
    run_stage([QSTA, "q"], proj_dir, out_pow_dir / f"sta_{tag}.log")

    cmd = [QPOW, "q", f"--voltage={voltage_mv}"]
    if mode == "vectorless":
        cmd.append("--use_vectorless_estimation=on")
    elif mode == "fixed":
        cmd.extend([
            "--use_vectorless_estimation=off",
            f"--default_toggle_rate={toggle_rate}",
            f"--default_input_io_toggle_rate={toggle_rate}",
        ])
    elif mode == "vcd":
        assert vcd_path is not None
        cmd.extend([
            "--use_vectorless_estimation=on",
            f"--input_vcd={vcd_path}",
            "--vcd_filter_glitches=on",
        ])

    rc, dt = run_stage(cmd, proj_dir, out_pow_dir / f"pow_{tag}.log")
    for ext in ("rpt", "summary"):
        src = proj_dir / f"q.pow.{ext}"
        if src.exists():
            shutil.copy2(src, out_pow_dir / f"pow_{tag}.{ext}")

    # Immediately restore root STA_100MHz files so STA_100MHz is NEVER overwritten
    for fn in ["q.sdc", "q.sta.rpt", "q.sta.summary"]:
        src = proj_dir / "STA_100MHz" / fn
        if src.exists():
            shutil.copy2(src, proj_dir / fn)

    rpt = (out_pow_dir / f"pow_{tag}.rpt").read_text(encoding="utf-8", errors="ignore") if (out_pow_dir / f"pow_{tag}.rpt").exists() else ""
    summ = (out_pow_dir / f"pow_{tag}.summary").read_text(encoding="utf-8", errors="ignore") if (out_pow_dir / f"pow_{tag}.summary").exists() else ""

    def pf(pat, txt):
        m = re.search(pat, txt)
        return float(m.group(1)) if m else None

    total_mw = pf(r"Total Thermal Power Dissipation\s*[:;]\s*([\d.]+)\s*mW", summ + "\n" + rpt)
    dyn_mw   = pf(r"Core Dynamic Thermal Power Dissipation\s*[:;]\s*([\d.]+)\s*mW", summ + "\n" + rpt)
    stat_mw  = pf(r"Core Static Thermal Power Dissipation\s*[:;]\s*([\d.]+)\s*mW", summ + "\n" + rpt)
    io_mw    = pf(r"I/O Thermal Power Dissipation\s*[:;]\s*([\d.]+)\s*mW", summ + "\n" + rpt)

    clk_mw  = pf(r";\s*Clock\s*;[^;]*;\s*([\d.]+)\s*mW", rpt)
    comb_mw = pf(r";\s*Combinational cell\s*;[^;]*;\s*([\d.]+)\s*mW", rpt)
    reg_mw  = pf(r";\s*Register cell\s*;[^;]*;\s*([\d.]+)\s*mW", rpt)
    ram_mw  = pf(r";\s*M10K block\s*;[^;]*;\s*([\d.]+)\s*mW", rpt)
    dsp_mw  = pf(r";\s*DSP block\s*;[^;]*;\s*([\d.]+)\s*mW", rpt)
    rout_mw = pf(r";\s*Routing\s*;[^;]*;\s*([\d.]+)\s*mW", rpt)
    if clk_mw is None:
        clk_mw = pf(r"Clock\s*;\s*([\d.]+)\s*mW", rpt)
    if comb_mw is None:
        comb_mw = pf(r"Combinational cell\s*;\s*([\d.]+)\s*mW", rpt)
    if reg_mw is None:
        reg_mw = pf(r"Register cell\s*;\s*([\d.]+)\s*mW", rpt)
    if ram_mw is None:
        ram_mw = pf(r"M10K block\s*;\s*([\d.]+)\s*mW", rpt)

    conf_m = re.search(r"Power Estimation Confidence\s*[:;]\s*([^;\n]+)", summ + "\n" + rpt)
    # Detailed signal activity coverage
    sim_sig_m = re.search(r"Number of signals with Toggle Rate from Simulation\s*;\s*(\d+)\s*\(([\d.]+)%\)\s*;\s*(\d+)\s*\(([\d.]+)%\)\s*;\s*(\d+)\s*\(([\d.]+)%\)\s*;\s*(\d+)\s*\(([\d.]+)%\)", rpt)
    vec_sig_m = re.search(r"Number of signals with Toggle Rate from Vectorless estimation\s*;\s*(\d+)\s*\(([\d.]+)%\)", rpt)
    vcd_line_m = re.search(r";\s*f1\s*;[^;]*;\s*VCD\s*;\s*([^;]+);\s*([^;]+);\s*([^;]+);\s*([\d.]+)%\s*;\s*([\d.]+)%", rpt)

    return {
        "tag": tag,
        "mode": mode,
        "freq_mhz": freq_mhz,
        "voltage_mv": voltage_mv,
        "temp_c": 85,
        "toggle_rate": toggle_rate if mode == "fixed" else None,
        "vcd": str(vcd_path) if vcd_path else None,
        "rc": rc,
        "elapsed_s": dt,
        "total_mw": total_mw,
        "core_dyn_mw": dyn_mw,
        "core_static_mw": stat_mw,
        "io_mw": io_mw,
        "clk_mw": clk_mw,
        "comb_mw": comb_mw,
        "reg_mw": reg_mw,
        "ram_mw": ram_mw,
        "dsp_mw": dsp_mw,
        "routing_mw": rout_mw,
        "sim_coverage_pct": float(sim_sig_m.group(2)) if sim_sig_m else 0.0,
        "sim_matched_total": int(sim_sig_m.group(1)) if sim_sig_m else 0,
        "sim_matched_pins_pct": float(sim_sig_m.group(4)) if sim_sig_m else 0.0,
        "sim_matched_regs_pct": float(sim_sig_m.group(6)) if sim_sig_m else 0.0,
        "sim_matched_comb_pct": float(sim_sig_m.group(8)) if sim_sig_m else 0.0,
        "unmatched_vectorless_cnt": int(vec_sig_m.group(1)) if vec_sig_m else None,
        "vcd_unknown_pct": float(vcd_line_m.group(4)) if vcd_line_m else None,
        "vcd_toggle_pct": float(vcd_line_m.group(5)) if vcd_line_m else None,
        "confidence": conf_m.group(1).strip() if conf_m else "Unknown",
    }
