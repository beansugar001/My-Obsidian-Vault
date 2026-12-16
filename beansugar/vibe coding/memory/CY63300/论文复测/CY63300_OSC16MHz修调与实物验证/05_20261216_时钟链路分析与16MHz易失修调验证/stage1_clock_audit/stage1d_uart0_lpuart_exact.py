import json
import pathlib
import re
import subprocess
import sys
import time

sys.dont_write_bytecode = True

OPENOCD = pathlib.Path(r"D:\project\tools\xpack-openocd-0.12.0-7\bin\openocd.exe")
OUT_DIR = pathlib.Path(r"D:\project\RISCV-63300\_analysis\cy63300_osc16_20261216\stage1_clock_audit")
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
    if {![regexp -nocase {0x[0-9a-f]+:\s+([0-9a-f]+)} $out -> v]} {
        error "read invalid addr=[format 0x%08X $addr] out=$out"
    }
    scan $v %x val
    return [expr {$val & 0xffffffff}]
}
proc wr {addr val} { mww [format "0x%08X" $addr] [format "0x%08X" $val] }
proc setcheck {addr val} {
    wr $addr $val
    set got [rd $addr]
    if {$got != $val} { error [format "setcheck mismatch %08X wrote=%08X got=%08X" $addr $val $got] }
}
proc snapshot {tag} {
    echo [format "SNAP_%s prime=0x%08X" $tag [rd 0x4002102C]]
    foreach a {0x40021014 0x40021018 0x4002101C 0x40021020 0x40021024 0x40021800 0x40021804 0x40021808 0x4002180C 0x40021810} {
        echo [format "SNAP_%s %08X=%08X" $tag $a [rd $a]]
    }
}

snapshot PRE
foreach a {0x4002101C 0x40021800 0x40021804 0x40021808 0x4002180C 0x40021810} {
    if {[rd $a] != 0} { error "not baseline" }
}
if {[rd 0x40021024] != 1} { error "40021024 != 1" }

proc uart_tx_measure {base tag cp bd maxpolls} {
    # Set BAUD, enable TX+TX_INT, send Byte 1 (loads baud shadow & starts shift), wait idle, then measure Byte 2!
    setcheck [expr {$base + 0x08}] 0
    setcheck [expr {$base + 0x10}] $bd
    wr [expr {$base + 0x0C}] 0xF
    setcheck [expr {$base + 0x08}] 5
    # Byte 1: load & wait until STAT[0]==0
    set t0a [clock microseconds]
    wr [expr {$base + 0x00}] 0xAA
    set p1 0; set last1 0; set first1 0; set seen1 0
    while {$p1 < $maxpolls} {
        set st1 [rd [expr {$base + 0x04}]]
        set t [expr {[clock microseconds] - $t0a}]
        incr p1
        if {($st1 & 1) == 0} { set first1 $t; break }
        set seen1 1; set last1 $t
    }
    wr [expr {$base + 0x0C}] 0xF
    # Byte 2: now baud divider is guaranteed loaded; measure TX shift time!
    set t0b [clock microseconds]
    wr [expr {$base + 0x00}] 0x55
    set p2 0; set last2 0; set first2 0; set seen2 0; set st2 1
    while {$p2 < $maxpolls} {
        set st2 [rd [expr {$base + 0x04}]]
        set t [expr {[clock microseconds] - $t0b}]
        incr p2
        if {($st2 & 1) == 0} { set first2 $t; break }
        set seen2 1; set last2 $t
    }
    set is2 [rd [expr {$base + 0x0C}]]
    setcheck [expr {$base + 0x08}] 0
    echo [format "UART base=0x%08X tag=%s cp=%d bd=%d b1_last=%lld b1_first=%lld p1=%d b2_last=%lld b2_first=%lld p2=%d seen2=%d st2=0x%X is2=0x%X" \
        $base $tag $cp $bd $last1 $first1 $p1 $last2 $first2 $p2 $seen2 $st2 $is2]
}

set rc [catch {
    wr 0x40021800 0

    # === 1. UART0 (0x40003C00, PERI_CLKEN bit 8 = 0x100) ===
    wr 0x4002180C 0x100
    setcheck 0x4002180C 0x100
    after 5
    foreach bd {200000 400000 600000 800000 1000000} {
        uart_tx_measure 0x40003C00 U0_CP0 0 $bd 220
    }
    setcheck 0x4002101C 30
    after 15
    foreach bd {400000 800000 1000000} {
        uart_tx_measure 0x40003C00 U0_CP30 30 $bd 150
    }
    setcheck 0x4002101C 0
    after 15
    uart_tx_measure 0x40003C00 U0_CP0_RET 0 600000 150
    # Restore UART0
    wr 0x40003C08 0; wr 0x40003C10 0; wr 0x40003C0C 0xF

    # === 2. LPUART (0x40004000, PERI_CLKEN bit 9 = 0x200, SYSCTL_CR1 = 3 -> APB clock) ===
    wr 0x40021804 0x3
    setcheck 0x40021804 0x3
    wr 0x4002180C 0x200
    setcheck 0x4002180C 0x200
    after 5
    foreach bd {200000 400000 600000 800000 1000000} {
        uart_tx_measure 0x40004000 LP_CP0 0 $bd 220
    }
    setcheck 0x4002101C 30
    after 15
    foreach bd {400000 800000 1000000} {
        uart_tx_measure 0x40004000 LP_CP30 30 $bd 150
    }
    setcheck 0x4002101C 0
    after 15
    uart_tx_measure 0x40004000 LP_CP0_RET 0 600000 150
    wr 0x40004008 0; wr 0x40004010 0; wr 0x4000400C 0xF
} msg]

echo "RUN_CODE=$rc MSG=$msg"
wr 0x4002101C 0
wr 0x40021024 1
wr 0x40021800 0
wr 0x40021804 0
wr 0x40021808 0
wr 0x4002180C 0
wr 0x40021810 0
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
    cfg = OUT_DIR / f"stage1d_uart_exact_{ts}.tcl"
    log_p = OUT_DIR / f"stage1d_uart_exact_{ts}.log"
    cfg.write_text(TCL, encoding="utf-8")
    t0 = time.time()
    p = subprocess.run([str(OPENOCD), "-f", cfg.as_posix()], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
    out = p.stdout + "\n" + p.stderr
    log_p.write_text(out, encoding="utf-8")
    print(f"rc={p.returncode} elapsed={time.time()-t0:.2f}s log={log_p}")

    rows = []
    for line in out.splitlines():
        if any(line.startswith(k) for k in ("SNAP_", "UART ", "RUN_CODE=")):
            print(line)
        m = re.match(
            r"UART base=0x([0-9A-Fa-f]+) tag=(\S+) cp=(\d+) bd=(\d+) "
            r"b1_last=(\d+) b1_first=(\d+) p1=(\d+) b2_last=(\d+) b2_first=(\d+) p2=(\d+) seen2=(\d+) st2=0x([0-9A-Fa-f]+) is2=0x([0-9A-Fa-f]+)",
            line
        )
        if m:
            rows.append({
                "base": m.group(1), "tag": m.group(2), "cp": int(m.group(3)), "bd": int(m.group(4)),
                "b1_mid_us": 0.5 * (int(m.group(5)) + int(m.group(6))), "p1": int(m.group(7)),
                "b2_last_us": int(m.group(8)), "b2_first_us": int(m.group(9)),
                "b2_mid_us": 0.5 * (int(m.group(8)) + int(m.group(9))),
                "p2": int(m.group(10)), "seen2": int(m.group(11)),
                "st2": int(m.group(12), 16), "is2": int(m.group(13), 16),
            })

    analysis = {}
    for tag in ("U0_CP0", "U0_CP30", "LP_CP0", "LP_CP30"):
        pts = [r for r in rows if r["tag"] == tag and r["seen2"] == 1 and r["st2"] == 0]
        if len(pts) >= 2:
            sl, ic, r2 = linreg([r["bd"] for r in pts], [r["b2_mid_us"] for r in pts])
            analysis[tag] = {
                "n": len(pts), "slope_us_per_bd": sl, "intercept_us": ic, "r2": r2,
                "fpclk_10bit_mhz": 10.0 / sl, "fpclk_9bit_mhz": 9.0 / sl,
            }
    if "U0_CP0" in analysis and "U0_CP30" in analysis:
        analysis["u0_ratio_cp30_vs_cp0"] = analysis["U0_CP0"]["slope_us_per_bd"] / analysis["U0_CP30"]["slope_us_per_bd"]
    if "LP_CP0" in analysis and "LP_CP30" in analysis:
        analysis["lp_ratio_cp30_vs_cp0"] = analysis["LP_CP0"]["slope_us_per_bd"] / analysis["LP_CP30"]["slope_us_per_bd"]
    (OUT_DIR / f"stage1d_uart_exact_{ts}.json").write_text(json.dumps({"ts": ts, "rows": rows, "analysis": analysis}, indent=2), encoding="utf-8")
    print("\n=== ANALYSIS ===")
    print(json.dumps(analysis, indent=2))


if __name__ == "__main__":
    main()
