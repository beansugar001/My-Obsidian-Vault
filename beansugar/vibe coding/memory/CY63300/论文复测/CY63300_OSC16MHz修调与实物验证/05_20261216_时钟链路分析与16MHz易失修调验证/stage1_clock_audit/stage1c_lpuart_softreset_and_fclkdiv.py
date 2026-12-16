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

proc wr {addr val} {
    mww [format "0x%08X" $addr] [format "0x%08X" $val]
}

proc setcheck {addr val} {
    wr $addr $val
    set got [rd $addr]
    set exp $val
    if {$addr == 0x40003400} { set exp [expr {$val | 2}] }
    if {$got != $exp} {
        error [format "setcheck mismatch addr=0x%08X wrote=0x%08X got=0x%08X exp=0x%08X" $addr $val $got $exp]
    }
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

proc lpuart_probe {tag cp bd maxpolls} {
    # Clean flush: send 1 dummy byte at BAUD=16 (~25 us) so baud counter & shifter are guaranteed idle!
    setcheck 0x40004008 0
    setcheck 0x40004010 16
    setcheck 0x40004008 1
    wr 0x40004000 0x00
    after 10
    setcheck 0x40004008 0
    wr 0x4000400C 0xF
    # Program target BAUD and enable TX + TX_INT
    setcheck 0x40004010 $bd
    setcheck 0x40004008 5
    set t0 [clock microseconds]
    wr 0x40004000 0x55
    set seen 0; set last 0; set first 0; set n 0; set st 1
    while {$n < $maxpolls} {
        set st [rd 0x40004004]
        set t [expr {[clock microseconds] - $t0}]
        incr n
        if {($st & 1) == 0} { set first $t; break }
        set seen 1; set last $t
    }
    set isv [rd 0x4000400C]
    # Flush any residual shift at BAUD=16
    setcheck 0x40004010 16
    after 10
    wr 0x4000400C 0xF
    setcheck 0x40004008 0
    echo [format "LPUART tag=%s cp=%d bd=%d last=%lld first=%lld polls=%d seen=%d st=0x%X is=0x%X" \
        $tag $cp $bd $last $first $n $seen $st $isv]
}

proc spi1_probe {tag cp cr0 div ds maxpolls} {
    setcheck 0x40003400 0
    setcheck 0x40003440 1
    setcheck 0x40003444 [expr {0x10 | ($ds & 0xF)}]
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
    echo [format "SPI1 tag=%s cp=%d cr0=0x%X div=%d ds=%d last=%lld first=%lld polls=%d seen=%d st=0x%X" \
        $tag $cp $cr0 $div $ds $last $first $n $seen $st]
}

set spi_saved 0
set rc [catch {
    # Prime SYSCTRL
    wr 0x40021800 0
    # === PART 1: LPUART with PERI_RST soft-reset ===
    wr 0x40021804 0x3
    setcheck 0x40021804 0x3
    wr 0x4002180C 0x200
    setcheck 0x4002180C 0x200
    after 5

    foreach bd {200000 400000 600000 800000 1000000} {
        lpuart_probe LP_CP0 0 $bd 220
    }

    setcheck 0x4002101C 30
    after 15
    foreach bd {400000 800000 1000000} {
        lpuart_probe LP_CP30 30 $bd 150
    }

    setcheck 0x4002101C 0
    after 15
    lpuart_probe LP_CP0_RET 0 600000 150

    # Cleanly disable LPUART
    setcheck 0x40004008 0
    wr 0x40004010 0
    wr 0x40021804 0x0; setcheck 0x40021804 0x0

    # === PART 2: SPI1 with fclk_div = /1 (0x0), /2 (0x4), /4 (0x8) ===
    setcheck 0x4002180C 0x80
    foreach a {0x40003400 0x40003410 0x40003440 0x40003444} {
        set spi_orig($a) [rd $a]
    }
    set spi_saved 1
    spi1_probe FDIV_1 0 0 200000 15 60
    setcheck 0x40021800 0x4; after 5
    spi1_probe FDIV_2 0 4 200000 15 100
    setcheck 0x40021800 0x8; after 5
    spi1_probe FDIV_4 0 8 200000 15 180
    setcheck 0x40021800 0x0; after 5
    spi1_probe FDIV_1_RET 0 0 200000 15 60
} msg]

echo "RUN_CODE=$rc MSG=$msg"

wr 0x4002101C 0
wr 0x40021024 1
wr 0x40021800 0
wr 0x40021804 0
wr 0x40021808 0
wr 0x40021810 0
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
    intercept = my - slope * mx
    r2 = (sxy * sxy) / (sxx * syy) if syy > 0 else 1.0
    return slope, intercept, r2


def main():
    ts = time.strftime("%Y%m%d_%H%M%S")
    cfg = OUT_DIR / f"stage1c_lpuart_fclkdiv_{ts}.tcl"
    log_p = OUT_DIR / f"stage1c_lpuart_fclkdiv_{ts}.log"
    cfg.write_text(TCL, encoding="utf-8")
    t0 = time.time()
    p = subprocess.run([str(OPENOCD), "-f", cfg.as_posix()], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
    out = p.stdout + "\n" + p.stderr
    log_p.write_text(out, encoding="utf-8")
    print(f"rc={p.returncode} elapsed={time.time()-t0:.2f}s log={log_p}")

    lp_rows, spi_rows = [], []
    for line in out.splitlines():
        if any(line.startswith(k) for k in ("SNAP_", "LPUART ", "SPI1 ", "RUN_CODE=")):
            print(line)
        m = re.match(r"LPUART tag=(\S+) cp=(\d+) bd=(\d+) last=(\d+) first=(\d+) polls=(\d+) seen=(\d+) st=0x([0-9A-Fa-f]+) is=0x([0-9A-Fa-f]+)", line)
        if m:
            lp_rows.append({
                "tag": m.group(1), "cp": int(m.group(2)), "bd": int(m.group(3)),
                "last_us": int(m.group(4)), "first_us": int(m.group(5)),
                "mid_us": 0.5 * (int(m.group(4)) + int(m.group(5))),
                "polls": int(m.group(6)), "seen": int(m.group(7)),
                "st": int(m.group(8), 16), "is": int(m.group(9), 16),
            })
        s = re.match(r"SPI1 tag=(\S+) cp=(\d+) cr0=0x([0-9A-Fa-f]+) div=(\d+) ds=(\d+) last=(\d+) first=(\d+) polls=(\d+) seen=(\d+) st=0x([0-9A-Fa-f]+)", line)
        if s:
            spi_rows.append({
                "tag": s.group(1), "cp": int(s.group(2)), "cr0": int(s.group(3), 16),
                "div": int(s.group(4)), "ds": int(s.group(5)),
                "last_us": int(s.group(6)), "first_us": int(s.group(7)),
                "mid_us": 0.5 * (int(s.group(6)) + int(s.group(7))),
                "polls": int(s.group(8)), "seen": int(s.group(9)), "st": int(s.group(10), 16),
            })

    analysis = {}
    lp0 = [r for r in lp_rows if r["tag"] == "LP_CP0" and r["seen"] == 1 and r["st"] == 0]
    if len(lp0) >= 3:
        sl, ic, r2 = linreg([r["bd"] for r in lp0], [r["mid_us"] for r in lp0])
        analysis["lpuart_cp0_fit"] = {
            "n": len(lp0), "slope_us_per_bd": sl, "intercept_us": ic, "r2": r2,
            "fpclk_if_10bit_mhz": 10.0 / sl, "fpclk_if_9bit_mhz": 9.0 / sl,
            "fpclk_if_11bit_mhz": 11.0 / sl,
        }
    lp30 = [r for r in lp_rows if r["tag"] == "LP_CP30" and r["seen"] == 1 and r["st"] == 0]
    if len(lp30) >= 2:
        sl30, ic30, r2_30 = linreg([r["bd"] for r in lp30], [r["mid_us"] for r in lp30])
        analysis["lpuart_cp30_fit"] = {
            "n": len(lp30), "slope_us_per_bd": sl30, "intercept_us": ic30, "r2": r2_30,
            "fpclk_if_10bit_mhz": 10.0 / sl30, "fpclk_if_9bit_mhz": 9.0 / sl30,
            "ratio_vs_cp0": analysis["lpuart_cp0_fit"]["slope_us_per_bd"] / sl30 if "lpuart_cp0_fit" in analysis else None,
        }
    json_p = OUT_DIR / f"stage1c_lpuart_fclkdiv_{ts}.json"
    json_p.write_text(json.dumps({"ts": ts, "rc": p.returncode, "lpuart": lp_rows, "spi1": spi_rows, "analysis": analysis}, indent=2), encoding="utf-8")
    print("\n=== ANALYSIS ===")
    print(json.dumps(analysis, indent=2))


if __name__ == "__main__":
    main()
