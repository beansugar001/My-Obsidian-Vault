import json
import pathlib
import re
import statistics
import subprocess
import sys
import time

sys.dont_write_bytecode = True

OPENOCD = pathlib.Path(r"D:\project\tools\xpack-openocd-0.12.0-7\bin\openocd.exe")
OUT_DIR = pathlib.Path(r"D:\project\RISCV-63300\_analysis\cy63300_osc16_20261216\stage2_volatile_trim")
OUT_DIR.mkdir(parents=True, exist_ok=True)

TCL = r"""
adapter speed 100
gdb_port disabled
telnet_port disabled
tcl_port disabled
interface cmsis-dap
transport select jtag
jtag newtap riscv cpu -irlen 5 -expected-id 0x1e200a6f
target create riscv.cpu riscv -chain-position riscv.cpu
riscv set_mem_access sysbus
init
halt

proc rd {addr} {
    set out [capture [format "mdw 0x%08X" $addr]]
    if {![regexp -nocase {0x[0-9a-f]+:\s+([0-9a-f]+)} $out -> v]} { error "read invalid $out" }
    scan $v %x val
    return [expr {$val & 0xffffffff}]
}
proc wr {addr val} { mww [format "0x%08X" $addr] [format "0x%08X" $val] }
proc setcheck {addr val} {
    wr $addr $val
    set got [rd $addr]
    set exp $val
    if {$addr == 0x40003400} { set exp [expr {$val | 2}] }
    if {$got != $exp} { error [format "setcheck mismatch %08X wrote=%08X got=%08X exp=%08X" $addr $val $got $exp] }
}
proc snapshot {tag} {
    echo [format "SNAP_%s prime=0x%08X" $tag [rd 0x4002102C]]
    foreach a {0x40021014 0x40021018 0x4002101C 0x40021020 0x40021024 0x40021800 0x40021804 0x40021808 0x4002180C 0x40021810} {
        echo [format "SNAP_%s %08X=%08X" $tag $a [rd $a]]
    }
}

snapshot PRE
foreach a {0x4002101C 0x40021800 0x40021804 0x40021808 0x4002180C 0x40021810} {
    if {[rd $a] != 0} { error "baseline mismatch" }
}
if {[rd 0x40021024] != 1} { error "40021024 != 1" }

proc spi1_meas {tag rep cp reg24 div maxpolls} {
    setcheck 0x40003400 0
    setcheck 0x40003440 1
    setcheck 0x40003444 31
    setcheck 0x40003410 $div
    setcheck 0x40003400 5
    set t0 [clock microseconds]
    wr 0x40003408 0x0000AAAA
    set seen 0; set last 0; set first 0; set n 0; set st 1
    while {$n < $maxpolls} {
        set st [rd 0x40003448]
        set t [expr {[clock microseconds] - $t0}]
        incr n
        if {($st & 1) == 0} { set first $t; break }
        set seen 1; set last $t
    }
    setcheck 0x40003400 0
    echo [format "SPI1 tag=%s rep=%d cp=%d reg24=0x%X div=%d last=%lld first=%lld polls=%d seen=%d st=0x%X" \
        $tag $rep $cp $reg24 $div $last $first $n $seen $st]
}

proc uart0_2byte {tag cp reg24 bd maxpolls} {
    setcheck 0x40003C08 0
    setcheck 0x40003C10 $bd
    wr 0x40003C0C 0xF
    setcheck 0x40003C08 5
    wr 0x40003C00 0xAA
    set p1 0
    while {$p1 < $maxpolls} {
        if {([rd 0x40003C04] & 1) == 0} { break }
        incr p1
    }
    wr 0x40003C0C 0xF
    set t0 [clock microseconds]
    wr 0x40003C00 0x55
    set p2 0; set last2 0; set first2 0; set seen2 0; set st2 1
    while {$p2 < $maxpolls} {
        set st2 [rd 0x40003C04]
        set t [expr {[clock microseconds] - $t0}]
        incr p2
        if {($st2 & 1) == 0} { set first2 $t; break }
        set seen2 1; set last2 $t
    }
    setcheck 0x40003C08 0
    echo [format "UART0 tag=%s cp=%d reg24=0x%X bd=%d last=%lld first=%lld polls=%d seen=%d st=0x%X" \
        $tag $cp $reg24 $bd $last2 $first2 $p2 $seen2 $st2]
}

set spi_saved 0
set rc [catch {
    wr 0x40021800 0
    wr 0x4002180C 0x80
    setcheck 0x4002180C 0x80
    foreach a {0x40003400 0x40003410 0x40003440 0x40003444} { set spi_orig($a) [rd $a] }
    set spi_saved 1

    # A (Before): Baseline CP=0
    foreach div {400000 1800000} { spi1_meas BASE_PRE 0 0 0x1 $div 180 }

    # B1 (Primary Official Candidate): CP=30 (0x1E), T16=2, FINE=0 -> reg24 = 0x00000005
    # 5 independent repeated 4-point linear regressions (400k, 1.2M, 2.4M, 3.6M)
    setcheck 0x4002101C 30
    setcheck 0x40021024 0x00000005
    after 15
    for {set rep 1} {$rep <= 5} {incr rep} {
        foreach div {400000 1200000 2400000 3600000} {
            spi1_meas CAND_T2 $rep 30 0x5 $div 220
        }
    }

    # B2 (Fine-tuned Candidate): CP=30 (0x1E), T16=3, FINE=28 -> reg24 = (28<<13)|(3<<1)|1 = 0x38007
    # 3 independent repeated 3-point linear regressions (400k, 1.8M, 3.6M)
    setcheck 0x40021024 0x00038007
    after 15
    for {set rep 1} {$rep <= 3} {incr rep} {
        foreach div {400000 1800000 3600000} {
            spi1_meas CAND_T3F28 $rep 30 0x38007 $div 220
        }
    }

    # Independent UART0 cross-check on Primary Candidate (CP=30, T16=2, FINE=0)
    foreach a {0x40003410 0x40003440 0x40003444 0x40003400} { wr $a $spi_orig($a) }
    setcheck 0x4002180C 0x100
    setcheck 0x4002101C 30
    setcheck 0x40021024 0x00000005
    after 15
    foreach bd {200000 500000 800000 1000000} {
        uart0_2byte UART0_T2 30 0x5 $bd 120
    }
    wr 0x40003C08 0; wr 0x40003C10 0; wr 0x40003C0C 0xF

    # A (After): Restore CP=0 and confirm SPI1 returns to exact baseline
    setcheck 0x4002101C 0
    setcheck 0x40021024 0x00000001
    setcheck 0x4002180C 0x80
    after 15
    foreach div {400000 1800000} { spi1_meas BASE_POST 0 0 0x1 $div 180 }
} msg]

echo "RUN_CODE=$rc MSG=$msg"
wr 0x4002101C 0
wr 0x40021024 1
wr 0x40021800 0
after 10
if {$spi_saved} {
    wr 0x4002180C 0x80; after 2
    wr 0x40003400 0
    foreach a {0x40003410 0x40003440 0x40003444 0x40003400} { wr $a $spi_orig($a) }
}
wr 0x4002180C 0
snapshot POST
shutdown
""".strip() + "\n"


def linreg(xs, ys):
    n = len(xs)
    mx = sum(xs) / n
    my = sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    syy = sum((y - my) ** 2 for y in ys)
    slope = sxy / sxx
    ic = my - slope * mx
    r2 = (sxy * sxy) / (sxx * syy) if syy > 0 else 1.0
    return slope, ic, r2


def main():
    ts = time.strftime("%Y%m%d_%H%M%S")
    cfg = OUT_DIR / f"stage2c_repeat5_16mhz_{ts}.tcl"
    log_p = OUT_DIR / f"stage2c_repeat5_16mhz_{ts}.log"
    cfg.write_text(TCL, encoding="utf-8")
    t0 = time.time()
    p = subprocess.run([str(OPENOCD), "-f", cfg.as_posix()], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=240)
    out = p.stdout + "\n" + p.stderr
    log_p.write_text(out, encoding="utf-8")
    print(f"rc={p.returncode} elapsed={time.time()-t0:.2f}s log={log_p}")

    spi_rows, u_rows = [], []
    for line in out.splitlines():
        if any(line.startswith(k) for k in ("SNAP_", "RUN_CODE=")):
            print(line)
        m = re.match(r"SPI1 tag=(\S+) rep=(\d+) cp=(\d+) reg24=0x([0-9A-Fa-f]+) div=(\d+) last=(\d+) first=(\d+) polls=(\d+) seen=(\d+) st=0x([0-9A-Fa-f]+)", line)
        if m:
            spi_rows.append({
                "tag": m.group(1), "rep": int(m.group(2)), "cp": int(m.group(3)),
                "reg24": int(m.group(4), 16), "div": int(m.group(5)),
                "last_us": int(m.group(6)), "first_us": int(m.group(7)),
                "mid_us": 0.5 * (int(m.group(6)) + int(m.group(7))),
                "polls": int(m.group(8)), "seen": int(m.group(9)), "st": int(m.group(10), 16),
            })
        u = re.match(r"UART0 tag=(\S+) cp=(\d+) reg24=0x([0-9A-Fa-f]+) bd=(\d+) last=(\d+) first=(\d+) polls=(\d+) seen=(\d+) st=0x([0-9A-Fa-f]+)", line)
        if u:
            u_rows.append({
                "tag": u.group(1), "cp": int(u.group(2)), "reg24": int(u.group(3), 16),
                "bd": int(u.group(4)), "last_us": int(u.group(5)), "first_us": int(u.group(6)),
                "mid_us": 0.5 * (int(u.group(5)) + int(u.group(6))),
                "polls": int(u.group(7)), "seen": int(u.group(8)), "st": int(u.group(9), 16),
            })

    summary = {"ts": ts, "spi1": spi_rows, "uart0": u_rows, "stats": {}}
    for tag in ("BASE_PRE", "BASE_POST"):
        pts = [r for r in spi_rows if r["tag"] == tag and r["seen"] == 1 and r["st"] == 0]
        if len(pts) == 2:
            sl, ic, r2 = linreg([r["div"] + 2 for r in pts], [r["mid_us"] for r in pts])
            summary["stats"][tag] = {"fpclk_mhz": 17.0 / sl, "slope_us_per_div": sl, "intercept_us": ic}

    for tag in ("CAND_T2", "CAND_T3F28"):
        reps = sorted(set(r["rep"] for r in spi_rows if r["tag"] == tag))
        rep_freqs = []
        rep_details = []
        for rep in reps:
            pts = [r for r in spi_rows if r["tag"] == tag and r["rep"] == rep and r["seen"] == 1 and r["st"] == 0]
            sl, ic, r2 = linreg([r["div"] + 2 for r in pts], [r["mid_us"] for r in pts])
            f_mhz = 17.0 / sl
            rep_freqs.append(f_mhz)
            rep_details.append({"rep": rep, "fpclk_mhz": f_mhz, "err_pct": (f_mhz - 16.0) / 16.0 * 100.0, "slope": sl, "intercept_us": ic, "r2": r2})
        mean_f = statistics.mean(rep_freqs)
        std_f = statistics.stdev(rep_freqs) if len(rep_freqs) > 1 else 0.0
        summary["stats"][tag] = {
            "n_reps": len(rep_freqs),
            "mean_mhz": mean_f, "min_mhz": min(rep_freqs), "max_mhz": max(rep_freqs),
            "std_mhz": std_f, "rel_err_pct": (mean_f - 16.0) / 16.0 * 100.0,
            "within_1pct": abs(mean_f - 16.0) / 16.0 <= 0.01,
            "reps": rep_details,
        }

    if len(u_rows) >= 3:
        sl, ic, r2 = linreg([r["bd"] for r in u_rows], [r["mid_us"] for r in u_rows])
        summary["stats"]["UART0_T2"] = {
            "n": len(u_rows), "slope_us_per_bd": sl, "intercept_us": ic, "r2": r2,
            "fpclk_10bit_mhz": 10.0 / sl, "rel_err_pct": (10.0 / sl - 16.0) / 16.0 * 100.0,
        }

    (OUT_DIR / f"stage2c_repeat5_16mhz_{ts}.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("\n=== STAGE 2C VERIFICATION STATS ===")
    print(json.dumps(summary["stats"], indent=2))


if __name__ == "__main__":
    main()
