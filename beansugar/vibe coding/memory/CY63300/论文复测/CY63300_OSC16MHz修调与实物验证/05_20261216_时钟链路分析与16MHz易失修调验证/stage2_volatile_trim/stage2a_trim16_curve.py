import json
import pathlib
import re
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
    if {[rd $a] != 0} { error "baseline mismatch" }
}
if {[rd 0x40021024] != 1} { error "40021024 != 1" }

proc spi1_meas {tag cp t16 iref fine div maxpolls} {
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
    echo [format "TRIM tag=%s cp=%d t16=%d iref=%d fine=%d div=%d last=%lld first=%lld polls=%d seen=%d st=0x%X" \
        $tag $cp $t16 $iref $fine $div $last $first $n $seen $st]
}

set spi_saved 0
set rc [catch {
    wr 0x40021800 0
    wr 0x4002180C 0x80
    setcheck 0x4002180C 0x80
    foreach a {0x40003400 0x40003410 0x40003440 0x40003444} { set spi_orig($a) [rd $a] }
    set spi_saved 1

    # Baseline CP=0 reference
    spi1_meas BASE_CP0 0 0 0 0 400000 80

    # Check cap codes around 16M band (staying strictly below 35 MHz, safe for FLS_READ=1)
    # From step3h: 0x1E (30) ~ 14.5M, 0x1F (31) ~ 14M?, 0x1C (28) ~ 16M?, 0x1D (29) ~ 22M
    foreach cp {31 30 28 29} {
        setcheck 0x4002101C $cp
        setcheck 0x40021024 1
        after 10
        spi1_meas CAP_SCAN $cp 0 0 0 800000 100
    }

    # Official datasheet 16M cap = 0x1E (30): sweep OSC_TRIM16[6:0] (bits 7:1 of 0x40021024)
    setcheck 0x4002101C 30
    after 10
    foreach t16 {0 1 2 4 8 16 24 32 48 63 64 80 96 112 127} {
        set reg24 [expr {(($t16 & 0x7F) << 1) | 1}]
        setcheck 0x40021024 $reg24
        after 10
        spi1_meas T16_CP30 30 $t16 0 0 800000 100
    }

    # Also test OSC_FINE_TRIM[5:0] (bits 18:13) and OSC_IREF_TRIM[4:0] (bits 12:8) at CP=30, T16=0
    foreach iref {0 1 2 4 8 16 31} {
        set reg24 [expr {(($iref & 0x1F) << 8) | 1}]
        setcheck 0x40021024 $reg24
        after 10
        spi1_meas IREF_CP30 30 0 $iref 0 800000 100
    }
    foreach fine {0 1 8 16 32 63} {
        set reg24 [expr {(($fine & 0x3F) << 13) | 1}]
        setcheck 0x40021024 $reg24
        after 10
        spi1_meas FINE_CP30 30 0 0 $fine 800000 100
    }

    # Restore CP=0 and confirm baseline
    setcheck 0x4002101C 0
    setcheck 0x40021024 1
    after 10
    spi1_meas BASE_CP0_RET 0 0 0 0 400000 80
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


def main():
    ts = time.strftime("%Y%m%d_%H%M%S")
    cfg = OUT_DIR / f"stage2a_trim16_curve_{ts}.tcl"
    log_p = OUT_DIR / f"stage2a_trim16_curve_{ts}.log"
    cfg.write_text(TCL, encoding="utf-8")
    t0 = time.time()
    p = subprocess.run([str(OPENOCD), "-f", cfg.as_posix()], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
    out = p.stdout + "\n" + p.stderr
    log_p.write_text(out, encoding="utf-8")
    print(f"rc={p.returncode} elapsed={time.time()-t0:.2f}s log={log_p}")

    # Calibrated JTAG write overhead from Stage 1 T1A_DIV = 31642 us, 17.00 SCK per DS=15 frame
    OVERHEAD_US = 31642.0
    rows = []
    for line in out.splitlines():
        if any(line.startswith(k) for k in ("SNAP_", "RUN_CODE=")):
            print(line)
        m = re.match(
            r"TRIM tag=(\S+) cp=(\d+) t16=(\d+) iref=(\d+) fine=(\d+) div=(\d+) "
            r"last=(\d+) first=(\d+) polls=(\d+) seen=(\d+) st=0x([0-9A-Fa-f]+)",
            line
        )
        if m:
            last_us = int(m.group(7))
            first_us = int(m.group(8))
            mid_us = 0.5 * (last_us + first_us)
            div = int(m.group(6))
            seen = int(m.group(10))
            st = int(m.group(11), 16)
            est_mhz = (17.0 * (div + 2)) / (mid_us - OVERHEAD_US) if (seen == 1 and st == 0 and mid_us > OVERHEAD_US) else None
            row = {
                "tag": m.group(1), "cp": int(m.group(2)), "t16": int(m.group(3)),
                "iref": int(m.group(4)), "fine": int(m.group(5)), "div": div,
                "last_us": last_us, "first_us": first_us, "mid_us": mid_us,
                "polls": int(m.group(9)), "seen": seen, "st": st,
                "est_fpclk_mhz": round(est_mhz, 4) if est_mhz else None,
            }
            rows.append(row)
            print(f"  {row['tag']:12s} cp={row['cp']:2d} t16={row['t16']:3d} iref={row['iref']:2d} fine={row['fine']:2d} "
                  f"div={div:7d} mid={mid_us:9.0f}us polls={row['polls']:2d} -> est_FPCLK={row['est_fpclk_mhz']} MHz")

    (OUT_DIR / f"stage2a_trim16_curve_{ts}.json").write_text(json.dumps({"ts": ts, "rows": rows}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
