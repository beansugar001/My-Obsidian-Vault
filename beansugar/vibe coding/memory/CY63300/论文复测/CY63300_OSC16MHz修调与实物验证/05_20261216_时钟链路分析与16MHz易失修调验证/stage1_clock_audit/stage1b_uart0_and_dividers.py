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
    if {$addr == 0x40003400 || $addr == 0x40003000} {
        set exp [expr {$val | 2}]
    }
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
    if {[rd $a] != 0} { error [format "baseline mismatch %08X=%08X" $a [rd $a]] }
}
if {[rd 0x40021024] != 1} { error "baseline 40021024 != 1" }

proc uart0_probe {tag cp bd nbytes maxpolls} {
    setcheck 0x40003C08 0
    wr 0x40003C0C 0xF
    setcheck 0x40003C10 $bd
    setcheck 0x40003C08 5
    set st0 [rd 0x40003C04]
    set is0 [rd 0x40003C0C]
    set t0 [clock microseconds]
    for {set i 0} {$i < $nbytes} {incr i} {
        wr 0x40003C00 0x55
    }
    set seen 0
    set last 0
    set first 0
    set n 0
    set st 0
    while {$n < $maxpolls} {
        set st [rd 0x40003C04]
        set t [expr {[clock microseconds] - $t0}]
        incr n
        if {($st & 1) == 0} {
            set first $t
            break
        }
        set seen 1
        set last $t
    }
    set isv [rd 0x40003C0C]
    # Flush cleanly via fast baud=16
    setcheck 0x40003C10 16
    after 15
    wr 0x40003C0C 0xF
    setcheck 0x40003C08 0
    echo [format "UART0 tag=%s cp=%d bd=%d nb=%d st0=0x%X is0=0x%X last=%lld first=%lld polls=%d seen=%d st=0x%X is=0x%X" \
        $tag $cp $bd $nbytes $st0 $is0 $last $first $n $seen $st $isv]
}

proc spi_probe {base tag cp cr0 div ds maxpolls} {
    setcheck $base 0
    setcheck [expr {$base + 0x40}] 1
    setcheck [expr {$base + 0x44}] [expr {0x10 | ($ds & 0xF)}]
    setcheck [expr {$base + 0x10}] $div
    setcheck $base 5
    set t0 [clock microseconds]
    wr [expr {$base + 0x08}] 0x0000AAAA
    set seen 0
    set last 0
    set first 0
    set n 0
    set st 1
    while {$n < $maxpolls} {
        set st [rd [expr {$base + 0x48}]]
        set t [expr {[clock microseconds] - $t0}]
        incr n
        if {($st & 1) == 0} {
            set first $t
            break
        }
        set seen 1
        set last $t
    }
    setcheck $base 0
    echo [format "SPI base=0x%08X tag=%s cp=%d cr0=0x%X div=%d ds=%d last=%lld first=%lld polls=%d seen=%d st=0x%X" \
        $base $tag $cp $cr0 $div $ds $last $first $n $seen $st]
}

set uart_saved 0
set spi0_saved 0
set spi1_saved 0

set rc [catch {
    wr 0x40021800 0

    # === PART A: UART0 (0x40003C00, PERI_CLKEN bit 8 = 0x100) ===
    wr 0x4002180C 0x100
    setcheck 0x4002180C 0x100
    foreach a {0x40003C04 0x40003C08 0x40003C0C 0x40003C10} {
        set uart_orig($a) [rd $a]
        echo [format "UART0_ORIG %08X=%08X" $a $uart_orig($a)]
    }
    set uart_saved 1

    # Compare 1-byte vs 2-byte at bd=300000
    uart0_probe U0_1B 0 300000 1 120
    uart0_probe U0_2B 0 300000 2 180

    # Multi-BAUD linear fit at cp=0 (1-byte)
    foreach bd {100000 200000 400000 600000 800000 1000000} {
        uart0_probe U0_CP0 0 $bd 1 200
    }

    # Switch to cp=30 (0x1E) and test UART0 multi-BAUD
    setcheck 0x4002101C 30
    after 15
    foreach bd {200000 400000 800000 1000000} {
        uart0_probe U0_CP30 30 $bd 1 150
    }

    # Restore cp=0 and A-B-A check UART0
    setcheck 0x4002101C 0
    after 15
    uart0_probe U0_CP0_RET 0 600000 1 150

    # Restore UART0 regs
    wr 0x40003C08 0
    wr 0x40003C0C 0xF
    wr 0x40003C10 $uart_orig(0x40003C10)
    wr 0x40003C08 $uart_orig(0x40003C08)

    # === PART B: SPI0 (0x40003000, bit 6 = 0x40) ===
    setcheck 0x4002180C 0x40
    foreach a {0x40003000 0x40003010 0x40003040 0x40003044} {
        set spi0_orig($a) [rd $a]
        echo [format "SPI0_ORIG %08X=%08X" $a $spi0_orig($a)]
    }
    set spi0_saved 1
    spi_probe 0x40003000 SPI0_400K 0 0 400000 15 80
    spi_probe 0x40003000 SPI0_800K 0 0 800000 15 120
    foreach a {0x40003010 0x40003040 0x40003044 0x40003000} { wr $a $spi0_orig($a) }

    # === PART C: SPI1 + fclk_div=/2 (CR0=0x4) AND pclk_div=/2 with pre-configured SPI1 ===
    setcheck 0x4002180C 0x80
    foreach a {0x40003400 0x40003410 0x40003440 0x40003444} {
        set spi1_orig($a) [rd $a]
    }
    set spi1_saved 1
    spi_probe 0x40003400 FCLK1_400K 0 0 400000 15 80

    # Try fclk_div = /2 (CR0 = 0x4)
    set sub_rc [catch {
        setcheck 0x40021800 0x4
        after 5
        echo [format "AFTER_CR0_4 cr0=0x%X clken=0x%X" [rd 0x40021800] [rd 0x4002180C]]
        spi_probe 0x40003400 FCLK2_400K 0 4 400000 15 120
    } sub_msg]
    echo "SUB_FCLK2 rc=$sub_rc msg=$sub_msg"
    setcheck 0x40021800 0x0
    after 5

    # Try pclk_div = /2 (CR0 = 0x1) by checking if SPI1 write needs double-write or pre-enable
    set sub2_rc [catch {
        setcheck 0x40003400 0
        setcheck 0x40003440 1
        setcheck 0x40003444 31
        setcheck 0x40003410 400000
        setcheck 0x40003400 5
        setcheck 0x40021800 0x1
        after 5
        echo [format "PCLK2_PRECFG cr0=0x%X spi_ctrl=0x%X spi_div=%d" [rd 0x40021800] [rd 0x40003400] [rd 0x40003410]]
        set t0 [clock microseconds]
        wr 0x40003408 0x0000AAAA
        set seen 0; set last 0; set first 0; set n 0; set st 1
        while {$n < 120} {
            set st [rd 0x40003448]
            set t [expr {[clock microseconds] - $t0}]
            incr n
            if {($st & 1) == 0} { set first $t; break }
            set seen 1; set last $t
        }
        echo [format "SPI base=0x40003400 tag=PCLK2_PRECFG cp=0 cr0=0x1 div=400000 ds=15 last=%lld first=%lld polls=%d seen=%d st=0x%X" $last $first $n $seen $st]
    } sub2_msg]
    echo "SUB_PCLK2 rc=$sub2_rc msg=$sub2_msg"
    setcheck 0x40021800 0x0
    after 5
    spi_probe 0x40003400 FCLK1_RET 0 0 400000 15 80
} msg]

echo "RUN_CODE=$rc MSG=$msg"

wr 0x4002101C 0
wr 0x40021024 1
wr 0x40021800 0
after 10
if {$uart_saved} {
    wr 0x4002180C 0x100; after 2
    wr 0x40003C08 0; wr 0x40003C0C 0xF
    wr 0x40003C10 $uart_orig(0x40003C10)
    wr 0x40003C08 $uart_orig(0x40003C08)
}
if {$spi0_saved} {
    wr 0x4002180C 0x40; after 2
    wr 0x40003000 0
    foreach a {0x40003010 0x40003040 0x40003044 0x40003000} { wr $a $spi0_orig($a) }
}
if {$spi1_saved} {
    wr 0x4002180C 0x80; after 2
    wr 0x40003400 0
    foreach a {0x40003410 0x40003440 0x40003444 0x40003400} { wr $a $spi1_orig($a) }
}
wr 0x4002180C 0
wr 0x40021804 0
wr 0x40021808 0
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
    intercept = my - slope * mx
    r2 = (sxy * sxy) / (sxx * syy) if syy > 0 else 1.0
    return slope, intercept, r2


def main():
    ts = time.strftime("%Y%m%d_%H%M%S")
    cfg = OUT_DIR / f"stage1b_uart0_dividers_{ts}.tcl"
    log_p = OUT_DIR / f"stage1b_uart0_dividers_{ts}.log"
    cfg.write_text(TCL, encoding="utf-8")
    t_start = time.time()
    p = subprocess.run(
        [str(OPENOCD), "-f", cfg.as_posix()],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180
    )
    elapsed = time.time() - t_start
    out = p.stdout + "\n" + p.stderr
    log_p.write_text(out, encoding="utf-8")
    print(f"rc={p.returncode} elapsed={elapsed:.2f}s log={log_p}")

    uart_rows, spi_rows = [], []
    for line in out.splitlines():
        if any(line.startswith(k) for k in ("SNAP_", "UART0", "SPI", "SUB_", "AFTER_", "PCLK2_", "RUN_CODE=")):
            print(line)
        u = re.match(
            r"UART0 tag=(\S+) cp=(\d+) bd=(\d+) nb=(\d+) st0=0x([0-9A-Fa-f]+) is0=0x([0-9A-Fa-f]+) "
            r"last=(\d+) first=(\d+) polls=(\d+) seen=(\d+) st=0x([0-9A-Fa-f]+) is=0x([0-9A-Fa-f]+)",
            line
        )
        if u:
            uart_rows.append({
                "tag": u.group(1), "cp": int(u.group(2)), "bd": int(u.group(3)),
                "nb": int(u.group(4)), "last_us": int(u.group(7)), "first_us": int(u.group(8)),
                "mid_us": 0.5 * (int(u.group(7)) + int(u.group(8))),
                "polls": int(u.group(9)), "seen": int(u.group(10)),
                "st": int(u.group(11), 16), "is": int(u.group(12), 16),
            })
        s = re.match(
            r"SPI base=0x([0-9A-Fa-f]+) tag=(\S+) cp=(\d+) cr0=0x([0-9A-Fa-f]+) div=(\d+) ds=(\d+) "
            r"last=(\d+) first=(\d+) polls=(\d+) seen=(\d+) st=0x([0-9A-Fa-f]+)",
            line
        )
        if s:
            spi_rows.append({
                "base": s.group(1), "tag": s.group(2), "cp": int(s.group(3)),
                "cr0": int(s.group(4), 16), "div": int(s.group(5)), "ds": int(s.group(6)),
                "last_us": int(s.group(7)), "first_us": int(s.group(8)),
                "mid_us": 0.5 * (int(s.group(7)) + int(s.group(8))),
                "polls": int(s.group(9)), "seen": int(s.group(10)), "st": int(s.group(11), 16),
            })

    analysis = {}
    u0 = [r for r in uart_rows if r["tag"] == "U0_CP0" and r["seen"] == 1 and r["st"] == 0]
    if len(u0) >= 3:
        sl, ic, r2 = linreg([r["bd"] for r in u0], [r["mid_us"] for r in u0])
        analysis["uart0_cp0_fit"] = {
            "n": len(u0), "slope_us_per_bd": sl, "intercept_us": ic, "r2": r2,
            "fpclk_if_10bit_mhz": 10.0 / sl, "fpclk_if_9bit_mhz": 9.0 / sl,
        }
    u30 = [r for r in uart_rows if r["tag"] == "U0_CP30" and r["seen"] == 1 and r["st"] == 0]
    if len(u30) >= 2:
        sl30, ic30, r2_30 = linreg([r["bd"] for r in u30], [r["mid_us"] for r in u30])
        analysis["uart0_cp30_fit"] = {
            "n": len(u30), "slope_us_per_bd": sl30, "intercept_us": ic30, "r2": r2_30,
            "fpclk_if_10bit_mhz": 10.0 / sl30,
            "ratio_vs_cp0": analysis["uart0_cp0_fit"]["slope_us_per_bd"] / sl30 if "uart0_cp0_fit" in analysis else None,
        }
    json_p = OUT_DIR / f"stage1b_uart0_dividers_{ts}.json"
    json_p.write_text(json.dumps({"ts": ts, "rc": p.returncode, "uart0": uart_rows, "spi": spi_rows, "analysis": analysis}, indent=2), encoding="utf-8")
    print("\n=== ANALYSIS ===")
    print(json.dumps(analysis, indent=2))


if __name__ == "__main__":
    main()
