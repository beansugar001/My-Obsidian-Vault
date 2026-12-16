#!/usr/bin/env python3
"""Reusable Vivado 2022.2 Batch Flow Engine (Non-Project Mode) + Full Report Parsers.
- Runs full synth_design -> opt_design -> place_design -> phys_opt_design -> route_design.
- Produces complete post-synth & post-route utilization, hierarchical utilization,
  timing summary, setup/hold critical paths, clock utilization/interaction, DRC, methodology,
  and multi-frequency (100 MHz + 50 MHz) post-route power reports!
- Supports optional Vivado xsim SAIF generation on post-route functional netlist for
  activity-driven high-coverage power analysis.
- Redirects TEMP/TMP to D: workspace so C: drive stays clean.
- Supports full checkpoint-based resume.
"""
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

WORK = Path(r"D:\project\RISCV-63300\_analysis\vivado_sehtag_20261215")
ARCHIVE = Path(r"D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\Vivado_Zynq7020_同平台硬件综合频率与功耗复现")
VIVADO_BAT = r"D:\Xilinx\Vivado\2022.2\bin\vivado.bat"
XILINX_BIN = Path(r"D:\Xilinx\Vivado\2022.2\bin")


def tcl_posix(p: Path) -> str:
    """Convert any Path to forward-slash POSIX string safe for Tcl / Vivado / XSim."""
    return p.resolve().as_posix() if p.is_absolute() else p.as_posix()


def run_cmd_safe(
    cmd: list[str],
    cwd: Path,
    env: dict,
    stdout_log: Path,
    timeout_s: int,
) -> tuple[int, bool, str]:
    """Run a subprocess with stdin=DEVNULL, direct file logging (no pipe deadlock),
    and full Windows process-tree termination on timeout (only killing this child PID)."""
    stdout_log.parent.mkdir(parents=True, exist_ok=True)
    timed_out = False
    with stdout_log.open("w", encoding="utf-8", errors="replace") as lf:
        proc = subprocess.Popen(
            cmd,
            cwd=str(cwd),
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=lf,
            stderr=subprocess.STDOUT,
        )
        try:
            rc = proc.wait(timeout=timeout_s)
        except subprocess.TimeoutExpired:
            timed_out = True
            subprocess.run(
                ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=30,
            )
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()
            rc = -124
    text = stdout_log.read_text(encoding="utf-8", errors="replace")
    return rc, timed_out, text


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def hash_sources(files: list[Path], defines: dict, extra: dict) -> str:
    h = hashlib.sha256()
    for p in sorted(files, key=lambda x: x.name):
        h.update(p.name.encode("utf-8"))
        h.update(p.read_bytes())
    h.update(json.dumps(defines, sort_keys=True).encode("utf-8"))
    h.update(json.dumps(extra, sort_keys=True).encode("utf-8"))
    return h.hexdigest()


def parse_utilization(rpt_path: Path) -> dict:
    """Parse Vivado report_utilization table cleanly."""
    if not rpt_path.exists():
        return {}
    txt = rpt_path.read_text(encoding="utf-8", errors="ignore")
    out = {}
    patterns = {
        "slice_luts":      r"\|\s*Slice LUTs\*?\s*\|\s*(\d+)\s*\|\s*\d+\s*\|\s*\d+\s*\|\s*(\d+)\s*\|\s*([0-9.<]+)\s*\|",
        "lut_as_logic":    r"\|\s*LUT as Logic\s*\|\s*(\d+)\s*\|",
        "lut_as_memory":   r"\|\s*LUT as Memory\s*\|\s*(\d+)\s*\|",
        "slice_regs":      r"\|\s*Slice Registers\s*\|\s*(\d+)\s*\|\s*\d+\s*\|\s*\d+\s*\|\s*(\d+)\s*\|\s*([0-9.<]+)\s*\|",
        "reg_as_ff":       r"\|\s*Register as Flip Flop\s*\|\s*(\d+)\s*\|",
        "reg_as_latch":    r"\|\s*Register as Latch\s*\|\s*(\d+)\s*\|",
        "f7_muxes":        r"\|\s*F7 Muxes\s*\|\s*(\d+)\s*\|",
        "f8_muxes":        r"\|\s*F8 Muxes\s*\|\s*(\d+)\s*\|",
        "slice":           r"\|\s*Slice\s*\|\s*(\d+)\s*\|\s*\d+\s*\|\s*\d+\s*\|\s*(\d+)\s*\|\s*([0-9.<]+)\s*\|",
        "bram_tile":       r"\|\s*Block RAM Tile\s*\|\s*([0-9.]+)\s*\|\s*\d+\s*\|\s*\d+\s*\|\s*(\d+)\s*\|\s*([0-9.<]+)\s*\|",
        "ramb36":          r"\|\s*RAMB36/FIFO\*?\s*\|\s*(\d+)\s*\|",
        "ramb18":          r"\|\s*RAMB18\s*\|\s*(\d+)\s*\|",
        "dsp":             r"\|\s*DSPs\s*\|\s*(\d+)\s*\|\s*\d+\s*\|\s*\d+\s*\|\s*(\d+)\s*\|\s*([0-9.<]+)\s*\|",
        "bufg":            r"\|\s*BUFGCTRL\s*\|\s*(\d+)\s*\|",
        "iob":             r"\|\s*Bonded IOB\s*\|\s*(\d+)\s*\|",
    }
    for k, pat in patterns.items():
        m = re.search(pat, txt)
        if m:
            v = m.group(1)
            out[k] = float(v) if "." in v else int(v)
            if m.lastindex and m.lastindex >= 3:
                out[f"{k}_avail"] = int(m.group(2))
                out[f"{k}_pct"] = m.group(3)
    return out


def parse_hier_utilization(rpt_path: Path) -> list[dict]:
    """Parse Vivado report_utilization -hierarchical table."""
    if not rpt_path.exists():
        return []
    rows = []
    in_tbl = False
    for ln in rpt_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        if ln.startswith("|") and "Instance" in ln and "Total LUTs" in ln:
            in_tbl = True
            continue
        if in_tbl:
            if ln.startswith("+---"):
                continue
            if not ln.startswith("|"):
                if rows:
                    break
                continue
            parts = [p.strip() for p in ln.strip().strip("|").split("|")]
            if len(parts) >= 9:
                inst_raw = ln.split("|")[1]
                indent = len(inst_raw) - len(inst_raw.lstrip(" "))
                try:
                    rows.append({
                        "instance": parts[0],
                        "module": parts[1],
                        "indent": indent,
                        "total_luts": int(parts[2]),
                        "logic_luts": int(parts[3]),
                        "lutrams": int(parts[4]),
                        "srls": int(parts[5]),
                        "ffs": int(parts[6]),
                        "ramb36": int(parts[7]),
                        "ramb18": int(parts[8]),
                        "dsp": int(parts[9]) if len(parts) > 9 else 0,
                    })
                except ValueError:
                    pass
    return rows


def parse_timing(summary_path: Path, setup_path: Path, period_ns: float) -> dict:
    """Parse Vivado timing summary & worst setup path."""
    out = {"target_period_ns": period_ns, "target_mhz": round(1000.0 / period_ns, 3)}
    if summary_path.exists():
        txt = summary_path.read_text(encoding="utf-8", errors="ignore")
        m = re.search(
            r"WNS\(ns\)\s+TNS\(ns\).*?\n\s*[\-\s]+\n\s*([\-0-9.NA]+)\s+([\-0-9.NA]+)\s+(\d+)\s+(\d+)\s+([\-0-9.NA]+)\s+([\-0-9.NA]+)\s+(\d+)\s+(\d+)",
            txt, re.S,
        )
        if m:
            wns = None if m.group(1) == "NA" else float(m.group(1))
            tns = None if m.group(2) == "NA" else float(m.group(2))
            whs = None if m.group(5) == "NA" else float(m.group(5))
            ths = None if m.group(6) == "NA" else float(m.group(6))
            out.update({
                "wns_ns": wns, "tns_ns": tns,
                "setup_failing_ep": int(m.group(3)), "setup_total_ep": int(m.group(4)),
                "whs_ns": whs, "ths_ns": ths,
                "hold_failing_ep": int(m.group(7)), "hold_total_ep": int(m.group(8)),
            })
            if wns is not None and (period_ns - wns) > 0:
                out["fmax_est_mhz"] = round(1000.0 / (period_ns - wns), 2)
                out["setup_met"] = (wns >= 0.0)
                out["hold_met"] = (whs is None or whs >= 0.0)
        # Unconstrained checks
        for pat_k, pat in [
            ("no_clock", r"no_clock\s*\((\d+)\)"),
            ("no_input_delay", r"no_input_delay\s*\((\d+)\)"),
            ("no_output_delay", r"no_output_delay\s*\((\d+)\)"),
            ("unconstrained_internal", r"unconstrained_internal_endpoints\s*\((\d+)\)"),
            ("latches_check", r"Register/Latch pins with no clock driven.*?:\s*(\d+)"),
        ]:
            mm = re.search(pat, txt)
            if mm:
                out[pat_k] = int(mm.group(1))

    if setup_path.exists():
        st = setup_path.read_text(encoding="utf-8", errors="ignore")
        for k, pat in [
            ("crit_source", r"Source:\s+(.+)"),
            ("crit_dest",   r"Destination:\s+(.+)"),
            ("crit_levels", r"Logic Levels:\s+(\d+)"),
            ("crit_data_path_ns", r"Data Path Delay:\s+([0-9.]+)ns\s+\(logic\s+([0-9.]+)ns.*?route\s+([0-9.]+)ns"),
        ]:
            mm = re.search(pat, st)
            if mm:
                if k == "crit_levels":
                    out[k] = int(mm.group(1))
                elif k == "crit_data_path_ns":
                    out["crit_data_path_ns"] = float(mm.group(1))
                    out["crit_logic_delay_ns"] = float(mm.group(2))
                    out["crit_route_delay_ns"] = float(mm.group(3))
                else:
                    out[k] = mm.group(1).strip()
    return out


def parse_power(rpt_path: Path) -> dict:
    """Parse Vivado report_power."""
    if not rpt_path.exists():
        return {}
    txt = rpt_path.read_text(encoding="utf-8", errors="ignore")
    out = {}
    for k, pat in [
        ("total_on_chip_w", r"\|\s*Total On-Chip Power \(W\)\s*\|\s*([0-9.]+)\s*\|"),
        ("dynamic_w",       r"\|\s*Dynamic \(W\)\s*\|\s*([0-9.]+)\s*\|"),
        ("static_w",        r"\|\s*Device Static \(W\)\s*\|\s*([0-9.]+)\s*\|"),
        ("junction_temp_c", r"\|\s*Junction Temperature \(C\)\s*\|\s*([0-9.]+)\s*\|"),
        ("confidence",      r"\|\s*Confidence Level\s*\|\s*([A-Za-z]+)\s*\|"),
        ("clocks_w",        r"\|\s*Clocks\s*\|\s*([0-9.<]+)\s*\|"),
        ("slice_logic_w",   r"\|\s*Slice Logic\s*\|\s*([0-9.<]+)\s*\|"),
        ("signals_w",       r"\|\s*Signals\s*\|\s*([0-9.<]+)\s*\|"),
        ("bram_w",          r"\|\s*Block RAM\s*\|\s*([0-9.<]+)\s*\|"),
        ("dsp_w",           r"\|\s*DSPs\s*\|\s*([0-9.<]+)\s*\|"),
        ("io_w",            r"\|\s*I/O\s*\|\s*([0-9.<]+)\s*\|"),
    ]:
        m = re.search(pat, txt)
        if m:
            v = m.group(1).strip()
            if k == "confidence":
                out[k] = v
            else:
                out[k] = 0.0 if v.startswith("<") else float(v)
    return out


def parse_drc_methodology(drc_path: Path, meth_path: Path) -> dict:
    out = {}
    for prefix, p in [("drc", drc_path), ("meth", meth_path)]:
        if p.exists():
            txt = p.read_text(encoding="utf-8", errors="ignore")
            m_err = re.search(r"(\d+)\s+Errors", txt)
            m_cw = re.search(r"(\d+)\s+Critical Warnings", txt)
            m_w = re.search(r"(\d+)\s+Warnings", txt)
            out[f"{prefix}_errors"] = int(m_err.group(1)) if m_err else 0
            out[f"{prefix}_crit_warnings"] = int(m_cw.group(1)) if m_cw else 0
            out[f"{prefix}_warnings"] = int(m_w.group(1)) if m_w else 0
            # Latch / comb loop check in DRC
            m_lp = re.search(r"\|\s*LUTLP-1\s*\|[^|]+\|[^|]+\|\s*(\d+)\s*\|", txt)
            out[f"{prefix}_lutlp_comb_loop"] = int(m_lp.group(1)) if m_lp else 0
            out[f"{prefix}_pdrc_latch"] = len(re.findall(r"(?:PDRC-153|TIMING-20)#\d+", txt))
    return out


def run_vivado_impl(
    run_id: str,
    top_module: str,
    rtl_files: list[Path],
    inc_dirs: list[Path],
    archive_dir: Path,
    part: str = "xc7z020clg400-1",
    period_ns: float = 10.0,
    ooc_mode: bool = True,
    defines: dict = None,
    synth_args: str = "",
    opt_directive: str = "Default",
    place_directive: str = "Default",
    phys_opt_directive: str = "Default",
    route_directive: str = "Default",
    flatten_hierarchy: str = "rebuilt",
    has_clock: bool = True,
    write_funcsim: bool = False,
    save_dcp: bool = True,
    do_power_50m: bool = True,
    threads: int = 4,
    timeout_s: int = 1200,
) -> dict:
    """Execute one complete Vivado 2022.2 non-project synthesis + P&R + STA + Power run."""
    defines = defines or {}
    run_dir = WORK / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    archive_dir.mkdir(parents=True, exist_ok=True)
    ckpt_path = run_dir / "summary.json"

    cfg_extra = {
        "top": top_module, "part": part, "period_ns": period_ns, "ooc_mode": ooc_mode,
        "synth_args": synth_args, "opt_d": opt_directive, "place_d": place_directive,
        "phys_d": phys_opt_directive, "route_d": route_directive,
        "flatten": flatten_hierarchy, "has_clock": has_clock, "write_funcsim": write_funcsim,
        "do_power_50m": do_power_50m,
    }
    src_hash = hash_sources(rtl_files, defines, cfg_extra)

    # Checkpoint resume
    if ckpt_path.exists():
        try:
            old = json.loads(ckpt_path.read_text(encoding="utf-8"))
            if old.get("status") == "OK" and old.get("src_hash") == src_hash:
                if (not write_funcsim) or (run_dir / f"{run_id}_funcsim.v").exists():
                    print(f"[RESUME] {run_id:34s} | LUT={old['util_impl'].get('slice_luts')} FF={old['util_impl'].get('slice_regs')} BRAM={old['util_impl'].get('bram_tile')} Fmax={old['timing'].get('fmax_est_mhz')} WNS={old['timing'].get('wns_ns')}", flush=True)
                    return old
        except Exception:
            pass

    # Disk space guardrail
    d_free = shutil.disk_usage("D:\\").free / 1024**3
    if d_free < 5.0:
        raise RuntimeError(f"Low D: disk space ({d_free:.2f} GiB < 5 GiB)")

    # Write XDC
    xdc_path = run_dir / "constraints.xdc"
    if has_clock:
        xdc_txt = (
            f"create_clock -name clk -period {period_ns:.4f} [get_ports clk]\n"
            + ("set_property HD.CLK_SRC BUFGCTRL_X0Y0 [get_ports clk]\n" if ooc_mode else "")
        )
    else:
        xdc_txt = "# Combinational module (no clock port)\n"
    xdc_path.write_text(xdc_txt, encoding="utf-8")

    # Build Tcl script
    def tcl_p(p: Path) -> str:
        return str(p).replace("\\", "/")

    read_cmds = []
    for f in sorted(rtl_files, key=lambda x: x.name):
        if f.name == "defines.v":
            continue
        read_cmds.append(f'read_verilog "{tcl_p(f)}"')

    inc_str = " ".join(f'"{tcl_p(d)}"' for d in inc_dirs)
    def_str = " ".join(f"-verilog_define {k}={v}" for k, v in sorted(defines.items()))
    mode_str = "-mode out_of_context" if ooc_mode else ""
    synth_cmd = (
        f"synth_design -top {top_module} -part {part} {mode_str} "
        f"-include_dirs {{{inc_str}}} {def_str} -flatten_hierarchy {flatten_hierarchy} {synth_args}"
    )

    opt_cmd = f"opt_design -directive {opt_directive}" if opt_directive != "Default" else "opt_design"
    place_cmd = f"place_design -directive {place_directive}" if place_directive != "Default" else "place_design"
    phys_cmd = f"phys_opt_design -directive {phys_opt_directive}" if phys_opt_directive != "Default" else "phys_opt_design"
    route_cmd = f"route_design -directive {route_directive}" if route_directive != "Default" else "route_design"

    dcp_cmd = f'write_checkpoint -force "{tcl_p(run_dir / "post_route.dcp")}"' if save_dcp else ""
    funcsim_cmd = (
        f'write_verilog -force -mode funcsim "{tcl_p(run_dir / f"{run_id}_funcsim.v")}"'
        if write_funcsim else ""
    )

    pow_50_block = ""
    if has_clock and do_power_50m:
        pow_50_block = f'''
# Re-constrain ONLY in-memory clock to 50 MHz (20 ns) for unified 50 MHz power report (placement/routing unchanged!)
create_clock -name clk -period 20.0000 [get_ports clk]
report_power -file "{tcl_p(run_dir / "power_50m.rpt")}"
'''

    tcl_lines = [
        f"set_param general.maxThreads {threads}",
        f"set_part {part}",
        *read_cmds,
        f'read_xdc "{tcl_p(xdc_path)}"',
        'puts "=== STAGE: SYNTH ==="',
        synth_cmd,
        f'report_utilization -file "{tcl_p(run_dir / "util_synth.rpt")}"',
        f'report_utilization -hierarchical -file "{tcl_p(run_dir / "util_synth_hier.rpt")}"',
        'puts "=== STAGE: OPT ==="',
        opt_cmd,
        'puts "=== STAGE: PLACE ==="',
        place_cmd,
        'puts "=== STAGE: PHYS_OPT ==="',
        phys_cmd,
        'puts "=== STAGE: ROUTE ==="',
        route_cmd,
        'puts "=== STAGE: REPORTS ==="',
        f'report_utilization -file "{tcl_p(run_dir / "util_impl.rpt")}"',
        f'report_utilization -hierarchical -file "{tcl_p(run_dir / "util_impl_hier.rpt")}"',
        f'report_timing_summary -delay_type min_max -report_unconstrained -check_timing_verbose -max_paths 10 -file "{tcl_p(run_dir / "timing_summary.rpt")}"',
        f'report_timing -delay_type max -max_paths 10 -sort_by group -input_pins -file "{tcl_p(run_dir / "timing_setup.rpt")}"',
        f'report_timing -delay_type min -max_paths 10 -sort_by group -input_pins -file "{tcl_p(run_dir / "timing_hold.rpt")}"',
        f'report_clock_utilization -file "{tcl_p(run_dir / "clock_util.rpt")}"',
        f'report_clock_interaction -file "{tcl_p(run_dir / "clock_interaction.rpt")}"',
        f'report_drc -file "{tcl_p(run_dir / "drc.rpt")}"',
        f'report_methodology -file "{tcl_p(run_dir / "methodology.rpt")}"',
        f'report_power -file "{tcl_p(run_dir / "power_target.rpt")}"',
        dcp_cmd,
        funcsim_cmd,
        pow_50_block,
        'puts "=== VIVADO_RUN_COMPLETE ==="',
        "exit",
    ]
    tcl_path = run_dir / "run.tcl"
    tcl_path.write_text("\n".join(x for x in tcl_lines if x is not None) + "\n", encoding="utf-8")

    log_path = run_dir / "vivado.log"
    stdout_path = run_dir / "vivado_stdout.log"
    env = os.environ.copy()
    env["TEMP"] = str(WORK / "tmp")
    env["TMP"] = str(WORK / "tmp")

    start_iso = datetime.datetime.now().isoformat(timespec="seconds")
    t0 = time.perf_counter()
    rc, timed_out, out_txt = run_cmd_safe(
        [VIVADO_BAT, "-mode", "batch", "-nojournal", "-log", "vivado.log", "-source", "run.tcl"],
        cwd=run_dir,
        env=env,
        stdout_log=stdout_path,
        timeout_s=timeout_s,
    )
    elapsed = round(time.perf_counter() - t0, 2)
    if timed_out:
        done_marker = False
        err_lines = [f"TIMEOUT after {timeout_s}s"]
    else:
        done_marker = "=== VIVADO_RUN_COMPLETE ===" in out_txt
        err_lines = [ln for ln in out_txt.splitlines() if ln.startswith("ERROR:")]

    end_iso = datetime.datetime.now().isoformat(timespec="seconds")
    status = "OK" if (rc == 0 and done_marker) else "FAIL"

    res = {
        "run_id": run_id,
        "status": status,
        "returncode": rc,
        "errors": err_lines[:20],
        "start_time": start_iso,
        "end_time": end_iso,
        "elapsed_s": elapsed,
        "src_hash": src_hash,
        "config": cfg_extra,
        "defines": defines,
        "work_dir": str(run_dir),
        "archive_dir": str(archive_dir / run_id),
        "util_synth": parse_utilization(run_dir / "util_synth.rpt"),
        "util_impl": parse_utilization(run_dir / "util_impl.rpt"),
        "hier_impl": parse_hier_utilization(run_dir / "util_impl_hier.rpt"),
        "timing": parse_timing(run_dir / "timing_summary.rpt", run_dir / "timing_setup.rpt", period_ns),
        "power_target": parse_power(run_dir / "power_target.rpt"),
        "power_50m": parse_power(run_dir / "power_50m.rpt") if (has_clock and do_power_50m) else {},
        "drc_meth": parse_drc_methodology(run_dir / "drc.rpt", run_dir / "methodology.rpt"),
    }
    ckpt_path.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")

    # Archive concise reports/logs/scripts (NOT large .dcp / _funcsim.v!) into Obsidian
    arch_sub = archive_dir / run_id
    arch_sub.mkdir(parents=True, exist_ok=True)
    for fn in [
        "run.tcl", "constraints.xdc", "vivado.log", "summary.json",
        "util_synth.rpt", "util_synth_hier.rpt", "util_impl.rpt", "util_impl_hier.rpt",
        "timing_summary.rpt", "timing_setup.rpt", "timing_hold.rpt",
        "clock_util.rpt", "clock_interaction.rpt", "drc.rpt", "methodology.rpt",
        "power_target.rpt", "power_50m.rpt",
    ]:
        fp = run_dir / fn
        if fp.exists():
            shutil.copy2(fp, arch_sub / fn)

    ui = res["util_impl"]
    tm = res["timing"]
    pw = res["power_target"]
    print(
        f"[{status:4s}] {run_id:34s} | LUT={str(ui.get('slice_luts','-')):>5s} FF={str(ui.get('slice_regs','-')):>5s} "
        f"BRAM={str(ui.get('bram_tile','-')):>4s} DSP={str(ui.get('dsp','-')):>2s} | "
        f"Fmax={str(tm.get('fmax_est_mhz','-')):>6s} WNS={str(tm.get('wns_ns','-')):>7s} | "
        f"P={str(pw.get('total_on_chip_w','-')):>5s}W | {elapsed:5.1f}s",
        flush=True,
    )
    return res
