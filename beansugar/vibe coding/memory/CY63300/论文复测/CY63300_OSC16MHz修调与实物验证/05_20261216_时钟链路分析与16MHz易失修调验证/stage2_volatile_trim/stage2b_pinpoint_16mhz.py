import json
import math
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

TCL_PINPOINT = r"""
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

proc spi1_meas {tag cp t16 fine div maxpolls} {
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
    echo [format "PIN tag=%s cp=%d t16=%d fine=%d div=%d last=%lld first=%lld polls=%d seen=%d st=0x%X" \
        $tag $cp $t16 $fine $div $last $first $n $seen $st]
}

set spi_saved 0
set rc [catch {
    wr 0x40021800 0
    wr 0x4002180C 0x80
    setcheck 0x4002180C 0x80
    foreach a {0x40003400 0x40003410 0x40003440 0x40003444} { set spi_orig($a) [rd $a] }
    set spi_saved 1

    # High-res 2-div check around CP=30 (0x1E), t16=0..7 (pure official NVR1 fields, fine=0)
    setcheck 0x4002101C 30
    foreach t16 {0 1 2 3 4 5 6 7} {
        set reg24 [expr {(($t16 & 0x7F) << 1) | 1}]
        setcheck 0x40021024 $reg24
        after 10
        spi1_meas T16_LO 30 $t16 0 400000 50
        spi1_meas T16_HI 30 $t16 0 2400000 180
    }

    # Also check CP=31 (0x1F) with t16=0..4
    setcheck 0x4002101C 31
    foreach t16 {0 1 2 3} {
        set reg24 [expr {(($t16 & 0x7F) << 1) | 1}]
        setcheck 0x40021024 $reg24
        after 10
        spi1_meas CP31_LO 31 $t16 0 400000 50
        spi1_meas CP31_HI 31 $t16 0 2400000 180
    }

    # Also check fine_trim at CP=30, t16=2 and t16=3 (since fine_trim is ALSO in NVR1 word13[18:13]!)
    setcheck 0x4002101C 30
    foreach fine {0 4 8 12 16 24 32} {
        set reg24 [expr {(($fine & 0x3F) << 13) | (3 << 1) | 1}]
        setcheck 0x40021024 $reg24
        after 10
        spi1_meas T3_FINE 30 3 $fine 2400000 180
    }
    foreach fine {0 4 8 12 16} {
        set reg24 [expr {(($fine & 0x3F) << 13) | (2 << 1) | 1}]
        setcheck 0x40021024 $reg24
        after 10
        spi1_meas T2_FINE 30 2 $fine 2400000 180
    }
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
    cfg = OUT_DIR / f"stage2b_pinpoint_16mhz_{ts}.tcl"
    log_p = OUT_DIR / f"stage2b_pinpoint_16mhz_{ts}.log"
    cfg.write_text(TCL_PINPOINT, encoding="utf-8")
    t0 = time.time()
    p = subprocess.run([str(OPENOCD), "-f", cfg.as_posix()], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
    out = p.stdout + "\n" + p.stderr
    log_p.write_text(out, encoding="utf-8")
    print(f"rc={p.returncode} elapsed={time.time()-t0:.2f}s log={log_p}")

    rows = []
    for line in out.splitlines():
        if any(line.startswith(k) for k in ("SNAP_", "RUN_CODE=")):
            print(line)
        m = re.match(r"PIN tag=(\S+) cp=(\d+) t16=(\d+) fine=(\d+) div=(\d+) last=(\d+) first=(\d+) polls=(\d+) seen=(\d+) st=0x([0-9A-Fa-f]+)", line)
        if m:
            last_u, first_u = int(m.group(6)), int(m.group(7))
            rows.append({
                "tag": m.group(1), "cp": int(m.group(2)), "t16": int(m.group(3)),
                "fine": int(m.group(4)), "div": int(m.group(5)),
                "last_us": last_u, "first_us": first_u, "mid_us": 0.5 * (last_u + first_u),
                "polls": int(m.group(8)), "seen": int(m.group(9)), "st": int(m.group(10), 16),
            })

    # Compute exact 2-point differential FPCLK (17 SCK / slope) for pairs, and calibrated single-point for fine scan
    by_key = {}
    for r in rows:
        by_key.setdefault((r["cp"], r["t16"], r["fine"]), {})[r["div"]] = r

    print("\n=== PINPOINT TABLE (17 SCK/frame) ===")
    results = []
    for (cp, t16, fine), dmap in sorted(by_key.items()):
        if 400000 in dmap and 2400000 in dmap:
            dt_us = dmap[2400000]["mid_us"] - dmap[400000]["mid_us"]
            fpclk_mhz = (17.0 * 2000000.0) / dt_us
            err_pct = (fpclk_mhz - 16.0) / 16.0 * 100.0
            rec = {"cp": cp, "t16": t16, "fine": fine, "mode": "2pt_diff", "dt_us": dt_us, "fpclk_mhz": round(fpclk_mhz, 4), "err_pct": round(err_pct, 3)}
            results.append(rec)
            print(f"  [2pt] cp={cp:2d} (0x{cp:02X}) t16={t16:2d} fine={fine:2d}  d400k={dmap[400000]['mid_us']:8.0f}us d2.4M={dmap[2400000]['mid_us']:8.0f}us  FPCLK={fpclk_mhz:7.4f} MHz ({err_pct:+6.2f}%)")
        elif 2400000 in dmap:
            mid = dmap[2400000]["mid_us"]
            fpclk_mhz = (17.0 * 2400002.0) / (mid - 31642.0)
            err_pct = (fpclk_mhz - 16.0) / 16.0 * 100.0
            rec = {"cp": cp, "t16": t16, "fine": fine, "mode": "1pt_2.4M", "mid_us": mid, "fpclk_mhz": round(fpclk_mhz, 4), "err_pct": round(err_pct, 3)}
            results.append(rec)
            print(f"  [1pt] cp={cp:2d} (0x{cp:02X}) t16={t16:2d} fine={fine:2d}  d2.4M={mid:8.0f}us  FPCLK={fpclk_mhz:7.4f} MHz ({err_pct:+6.2f}%)")

    (OUT_DIR / f"stage2b_pinpoint_16mhz_{ts}.json").write_text(json.dumps({"ts": ts, "rows": rows, "results": results}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
