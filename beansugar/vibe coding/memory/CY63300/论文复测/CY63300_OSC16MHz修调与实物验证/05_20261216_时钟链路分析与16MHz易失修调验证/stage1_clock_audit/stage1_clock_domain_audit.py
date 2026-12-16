import json
import math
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
    if {$addr == 0x40003400} {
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

# Verify clean baseline before any volatile write
foreach a {0x4002101C 0x40021800 0x40021804 0x40021808 0x4002180C 0x40021810} {
    set v [rd $a]
    if {$v != 0} {
        error [format "baseline mismatch %08X=%08X expected 0" $a $v]
    }
}
if {[rd 0x40021024] != 1} {
    error [format "baseline mismatch 40021024=%08X expected 1" [rd 0x40021024]]
}

proc spi1_probe {tag cp cr0 div ds nwords maxpolls} {
    setcheck 0x40003400 0
    setcheck 0x40003440 1
    setcheck 0x40003444 [expr {0x10 | ($ds & 0xF)}]
    setcheck 0x40003410 $div
    setcheck 0x40003400 5
    set t0 [clock microseconds]
    for {set i 0} {$i < $nwords} {incr i} {
        wr 0x40003408 0x0000AAAA
    }
    set seen 0
    set last 0
    set first 0
    set n 0
    set st 1
    while {$n < $maxpolls} {
        set st [rd 0x40003448]
        set t [expr {[clock microseconds] - $t0}]
        incr n
        if {($st & 1) == 0} {
            set first $t
            break
        }
        set seen 1
        set last $t
    }
    set fifo_end [rd 0x4000340C]
    setcheck 0x40003400 0
    echo [format "SPI1 tag=%s cp=%d cr0=0x%X div=%d ds=%d nw=%d last=%lld first=%lld polls=%d seen=%d st=0x%X fifo=0x%X" \
        $tag $cp $cr0 $div $ds $nwords $last $first $n $seen $st $fifo_end]
}

proc uart0_probe {tag cp bd nbytes maxpolls} {
    # Disable TX, clear INT_STAT, set baud, enable TX + TX_INT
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
    set isv 0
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
    # Flush by setting tiny baud=16 and waiting briefly so shift reg finishes cleanly
    setcheck 0x40003C10 16
    after 10
    wr 0x40003C0C 0xF
    setcheck 0x40003C08 0
    echo [format "UART0 tag=%s cp=%d bd=%d nb=%d st0=0x%X is0=0x%X last=%lld first=%lld polls=%d seen=%d st=0x%X is=0x%X" \
        $tag $cp $bd $nbytes $st0 $is0 $last $first $n $seen $st $isv]
}

set spi_saved 0
set uart_saved 0

set rc [catch {
    # Prime SYSCTRL AHB write path (learned from spi5.tcl / compare2.cfg)
    wr 0x40021800 0
    wr 0x4002180C 0x80
    setcheck 0x4002180C 0x80

    # Save SPI1 original regs
    foreach a {0x40003400 0x40003410 0x40003440 0x40003444} {
        set spi_orig($a) [rd $a]
        echo [format "SPI1_ORIG %08X=%08X" $a $spi_orig($a)]
    }
    echo [format "SPI1_INIT_FIFO=%08X STA=%08X" [rd 0x4000340C] [rd 0x40003448]]
    set spi_saved 1

    # Also read FLS_READ (0x40022004) read-only check by temporarily enabling flsc_hclken? No, test direct read first!
    echo [format "FLS_READ_DIRECT=%08X" [rd 0x40022004]]

    # === TEST 1A: SPI1 multi-div linear fit at cp=0, DS=15 ===
    foreach div {200000 400000 800000 1200000 1800000} {
        spi1_probe T1A_DIV 0 0 $div 15 1 200
    }

    # === TEST 1A2: SPI1 multi-DATA_SIZE at cp=0, div=400000 ===
    foreach ds {3 7 11 15} {
        spi1_probe T1A_DS 0 0 400000 $ds 1 80
    }

    # === TEST 1A3: SPI1 multi-word FIFO burst at cp=0, div=400000, DS=15 ===
    foreach nw {1 2 3} {
        spi1_probe T1A_NW 0 0 400000 15 $nw 160
    }

    # === TEST 1B: SYSCTL_CR0 pclk_div and fclk_div proof (with full readback!) ===
    # Baseline CR0=0
    spi1_probe T1B_CR0_0 0 0 400000 15 1 80
    # pclk_div = /2 (CR0 = 0x1)
    setcheck 0x40021800 0x1
    after 5
    echo [format "T1B_CHECK_CR0_1 cr0=0x%X clken=0x%X spi_ctrl=0x%X" [rd 0x40021800] [rd 0x4002180C] [rd 0x40003400]]
    spi1_probe T1B_PCLK2 0 1 400000 15 1 120
    # fclk_div = /2 (CR0 = 0x4)
    setcheck 0x40021800 0x4
    after 5
    echo [format "T1B_CHECK_CR0_4 cr0=0x%X clken=0x%X spi_ctrl=0x%X" [rd 0x40021800] [rd 0x4002180C] [rd 0x40003400]]
    spi1_probe T1B_FCLK2 0 4 400000 15 1 120
    # Restore CR0 = 0 and verify return to baseline
    setcheck 0x40021800 0x0
    after 5
    spi1_probe T1B_CR0_RESTORE 0 0 400000 15 1 80

    # Restore SPI1 regs before switching to UART0
    foreach a {0x40003410 0x40003440 0x40003444 0x40003400} {
        wr $a $spi_orig($a)
    }

    # === TEST 1C: Independent UART0 (0x40003C00) multi-BAUD linear fit ===
    setcheck 0x4002180C 0x100
    after 5
    foreach a {0x40003C04 0x40003C08 0x40003C0C 0x40003C10} {
        set uart_orig($a) [rd $a]
        echo [format "UART0_ORIG %08X=%08X" $a $uart_orig($a)]
    }
    set uart_saved 1

    # Check 1-byte vs 2-byte Tx_buf_full behavior first at bd=400000
    uart0_probe T1C_1B_400K 0 400000 1 120
    uart0_probe T1C_2B_400K 0 400000 2 180

    # Multi-BAUD linear fit at cp=0 (1 byte)
    foreach bd {200000 400000 600000 800000 1000000} {
        uart0_probe T1C_CP0 0 $bd 1 200
    }

    # Switch to cp=30 (0x1E), test UART0 at 400k, 800k, 1000k
    setcheck 0x4002101C 30
    after 15
    foreach bd {400000 800000 1000000} {
        uart0_probe T1C_CP30 30 $bd 1 150
    }

    # Restore cp=0 and verify UART0 returns to baseline (A-B-A)
    setcheck 0x4002101C 0
    after 15
    uart0_probe T1C_CP0_RET 0 600000 1 150
} msg]

echo "RUN_CODE=$rc MSG=$msg"

# Unconditional restore to baseline
wr 0x4002101C 0
wr 0x40021024 1
wr 0x40021800 0
after 10

if {$uart_saved} {
    wr 0x4002180C 0x100
    after 2
    wr 0x40003C08 0
    wr 0x40003C0C 0xF
    wr 0x40003C10 $uart_orig(0x40003C10)
    wr 0x40003C08 $uart_orig(0x40003C08)
    echo [format "UART0_RESTORED ctrl=%08X baud=%08X stat=%08X" [rd 0x40003C08] [rd 0x40003C10] [rd 0x40003C04]]
}
if {$spi_saved} {
    wr 0x4002180C 0x80
    after 2
    wr 0x40003400 0
    foreach a {0x40003410 0x40003440 0x40003444 0x40003400} {
        wr $a $spi_orig($a)
        echo [format "SPI1_RESTORED %08X=%08X exp=%08X" $a [rd $a] $spi_orig($a)]
    }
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
    cfg = OUT_DIR / f"stage1_clock_audit_{ts}.tcl"
    log_p = OUT_DIR / f"stage1_clock_audit_{ts}.log"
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

    spi_rows = []
    uart_rows = []
    for line in out.splitlines():
        if any(line.startswith(k) for k in ("SNAP_", "SPI1", "UART0", "T1B_", "FLS_", "RUN_CODE=")):
            print(line)
        m = re.match(
            r"SPI1 tag=(\S+) cp=(\d+) cr0=0x([0-9A-Fa-f]+) div=(\d+) ds=(\d+) nw=(\d+) "
            r"last=(\d+) first=(\d+) polls=(\d+) seen=(\d+) st=0x([0-9A-Fa-f]+) fifo=0x([0-9A-Fa-f]+)",
            line
        )
        if m:
            spi_rows.append({
                "tag": m.group(1), "cp": int(m.group(2)), "cr0": int(m.group(3), 16),
                "div": int(m.group(4)), "ds": int(m.group(5)), "nw": int(m.group(6)),
                "last_us": int(m.group(7)), "first_us": int(m.group(8)),
                "mid_us": 0.5 * (int(m.group(7)) + int(m.group(8))),
                "half_err_us": 0.5 * (int(m.group(8)) - int(m.group(7))),
                "polls": int(m.group(9)), "seen": int(m.group(10)),
                "st": int(m.group(11), 16), "fifo": int(m.group(12), 16),
            })
        u = re.match(
            r"UART0 tag=(\S+) cp=(\d+) bd=(\d+) nb=(\d+) st0=0x([0-9A-Fa-f]+) is0=0x([0-9A-Fa-f]+) "
            r"last=(\d+) first=(\d+) polls=(\d+) seen=(\d+) st=0x([0-9A-Fa-f]+) is=0x([0-9A-Fa-f]+)",
            line
        )
        if u:
            uart_rows.append({
                "tag": u.group(1), "cp": int(u.group(2)), "bd": int(u.group(3)),
                "nb": int(u.group(4)), "st0": int(u.group(5), 16), "is0": int(u.group(6), 16),
                "last_us": int(u.group(7)), "first_us": int(u.group(8)),
                "mid_us": 0.5 * (int(u.group(7)) + int(u.group(8))),
                "half_err_us": 0.5 * (int(u.group(8)) - int(u.group(7))),
                "polls": int(u.group(9)), "seen": int(u.group(10)),
                "st": int(u.group(11), 16), "is": int(u.group(12), 16),
            })

    summary = {"ts": ts, "rc": p.returncode, "elapsed_s": elapsed, "spi1": spi_rows, "uart0": uart_rows, "analysis": {}}

    # Analyze T1A_DIV (SPI1 multi-div at DS=15)
    t1a_div = [r for r in spi_rows if r["tag"] == "T1A_DIV" and r["seen"] == 1 and r["st"] == 0]
    if len(t1a_div) >= 3:
        slope, icpt, r2 = linreg([r["div"] + 2 for r in t1a_div], [r["mid_us"] for r in t1a_div])
        summary["analysis"]["spi1_cp0_ds15_div_fit"] = {
            "slope_us_per_div": slope, "intercept_us": icpt, "r2": r2,
            "fpclk_if_16sck_mhz": 16.0 / slope,
            "fpclk_if_17sck_mhz": 17.0 / slope,
            "fpclk_if_18sck_mhz": 18.0 / slope,
        }

    # Analyze T1A_DS (SPI1 multi-DATA_SIZE at div=400k)
    t1a_ds = [r for r in spi_rows if r["tag"] == "T1A_DS" and r["seen"] == 1 and r["st"] == 0]
    if len(t1a_ds) >= 3:
        slope_b, icpt_b, r2_b = linreg([r["ds"] + 1 for r in t1a_ds], [r["mid_us"] for r in t1a_ds])
        fpclk_per_bit = 400002.0 / slope_b
        summary["analysis"]["spi1_cp0_d400k_bits_fit"] = {
            "slope_us_per_bit": slope_b, "intercept_us": icpt_b, "r2": r2_b,
            "fpclk_mhz": fpclk_per_bit,
            "eff_sck_at_ds15": (t1a_ds[-1]["mid_us"] - icpt_b) / slope_b if slope_b > 0 else 0,
        }

    # Analyze T1A_NW (SPI1 multi-word FIFO burst at div=400k, DS=15)
    t1a_nw = [r for r in spi_rows if r["tag"] == "T1A_NW" and r["seen"] == 1 and r["st"] == 0]
    if len(t1a_nw) >= 2:
        slope_w, icpt_w, r2_w = linreg([r["nw"] for r in t1a_nw], [r["mid_us"] for r in t1a_nw])
        summary["analysis"]["spi1_cp0_d400k_nwords_fit"] = {
            "slope_us_per_word": slope_w, "intercept_us": icpt_w, "r2": r2_w,
            "sck_per_word_using_bit_slope": slope_w / summary["analysis"]["spi1_cp0_d400k_bits_fit"]["slope_us_per_bit"]
            if "spi1_cp0_d400k_bits_fit" in summary["analysis"] else None,
            "fpclk_if_16sck_per_word_mhz": 16.0 * 400002.0 / slope_w,
            "fpclk_if_17sck_per_word_mhz": 17.0 * 400002.0 / slope_w,
        }

    # Analyze UART0 multi-BAUD at cp=0 and cp=30
    u0 = [r for r in uart_rows if r["tag"] == "T1C_CP0" and r["seen"] == 1 and r["st"] == 0]
    if len(u0) >= 3:
        s_u0, i_u0, r2_u0 = linreg([r["bd"] for r in u0], [r["mid_us"] for r in u0])
        summary["analysis"]["uart0_cp0_fit"] = {
            "slope_us_per_bd": s_u0, "intercept_us": i_u0, "r2": r2_u0,
            "fpclk_if_10bit_mhz": 10.0 / s_u0,
            "fpclk_if_9bit_mhz": 9.0 / s_u0,
        }
    u30 = [r for r in uart_rows if r["tag"] == "T1C_CP30" and r["seen"] == 1 and r["st"] == 0]
    if len(u30) >= 2:
        s_u30, i_u30, r2_u30 = linreg([r["bd"] for r in u30], [r["mid_us"] for r in u30])
        summary["analysis"]["uart0_cp30_fit"] = {
            "slope_us_per_bd": s_u30, "intercept_us": i_u30, "r2": r2_u30,
            "fpclk_if_10bit_mhz": 10.0 / s_u30,
            "ratio_vs_cp0": (s_u0 / s_u30) if len(u0) >= 3 else None,
        }

    json_p = OUT_DIR / f"stage1_clock_audit_{ts}.json"
    json_p.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\n=== ANALYSIS SUMMARY ===")
    print(json.dumps(summary["analysis"], indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
