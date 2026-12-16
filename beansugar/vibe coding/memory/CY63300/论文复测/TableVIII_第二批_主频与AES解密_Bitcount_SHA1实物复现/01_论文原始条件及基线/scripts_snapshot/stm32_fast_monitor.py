"""Read-only resilient continuous STM32 GPIO monitor with optional zero-sleep high-speed mode (~1.28 ms/sample)
and high-precision host monotonic perf_counter timestamps.

100% read-only on STM32: zero Flash writes, zero register writes, strict before/after config invariance check.
"""

import csv
import datetime
import json
import pathlib
import re
import statistics
import subprocess as sp
import sys
import time

sys.dont_write_bytecode = True

XPACK_OCD = r"D:\project\tools\xpack-openocd-0.12.0-7\bin\openocd.exe"
XPACK_SCRIPTS = r"D:/project/tools/xpack-openocd-0.12.0-7/openocd/scripts"

TCL_TMPL = r"""# Read-only STM32 continuous monitor (zero writes, strict invariance check).
proc read_word {address} {
    return [lindex [read_memory $address 32 1] 0]
}
proc stage1_readonly {} {
    init
    set cpu [read_word 0xE000ED00]
    set chip [read_word 0xE0042000]
    echo [format "STM32_ID CPUID=0x%08X DBGMCU_IDCODE=0x%08X" $cpu $chip]
    if {[target current] ne "stm32f1x.cpu" || ($cpu & 0xff0ffff0) != 0x410fc230 || ($chip & 0xfff) != 0x410} {
        error WRONG_STM32
    }
    set configs {
        RCC_APB2ENR 0x40021018
        RCC_CFGR 0x40021004
        GPIOA_CRL 0x40010800
        GPIOB_CRH 0x40010C04
        ADC1_CR1 0x40012404
        ADC1_CR2 0x40012408
        ADC1_SMPR2 0x40012410
        ADC1_SQR1 0x4001242C
        ADC1_SQR3 0x40012434
    }
    foreach phase {before after} {
        foreach {name address} $configs {
            set value [read_word $address]
            echo [format "STM32_CONFIG %s %s=0x%08X" $phase $name $value]
            if {$phase eq "before"} {
                set initial($name) $value
            } elseif {$value != $initial($name)} {
                error "CONFIG_CHANGED:$name"
            }
        }
        if {$phase eq "before"} {
            if {($initial(RCC_APB2ENR)&12)!=12 || ($initial(GPIOB_CRH)&255)!=68 || ($initial(GPIOA_CRL)&15)!=4} {
                error PIN_MODE
            }
            set start [ms]
            set count 0
            while {([ms]-$start) < __MAX_MS__ && ![file exists "__STOP_FILE__"]} {
                set va [read_word 0x40010808]
                set vb [read_word 0x40010C08]
                echo [format "OBS,%d,%d,%d,%d" [expr {[ms]-$start}] [expr {$va&1}] [expr {($vb>>8)&1}] [expr {($vb>>9)&1}]]
                incr count
                __SLEEP_CMD__
            }
            echo "OBS_DONE=$count"
        }
        set a [read_word 0x40010808]
        set b [read_word 0x40010C08]
        echo [format "STM32_PINS %s PA0=%d PB8=%d PB9=%d GPIOA_IDR=0x%08X GPIOB_IDR=0x%08X" $phase [expr {$a&1}] [expr {($b>>8)&1}] [expr {($b>>9)&1}] $a $b]
    }
    if {$initial(ADC1_CR2) != 0} { error ADC1_NOT_IDLE }
    echo "STM32_STAGE1_COMPLETE PB8_FLOATING ADC1_IDLE CONFIG_UNCHANGED"
}
stage1_readonly
shutdown
"""


def main():
    if len(sys.argv) < 3:
        print("Usage: stm32_fast_monitor.py <out_dir> <max_sec> [sleep_ms=10]")
        sys.exit(2)
    out_dir = pathlib.Path(sys.argv[1])
    max_sec = int(sys.argv[2])
    sleep_ms = int(sys.argv[3]) if len(sys.argv) >= 4 else 10
    out_dir.mkdir(parents=True, exist_ok=True)
    stop_file = out_dir / "stop.flag"
    if stop_file.exists():
        stop_file.unlink()

    sleep_cmd = f"sleep {sleep_ms}" if sleep_ms > 0 else ""
    tcl_p = out_dir / "monitor.tcl"
    tcl_p.write_text(
        TCL_TMPL.replace("__MAX_MS__", str(max_sec * 1000))
        .replace("__STOP_FILE__", stop_file.as_posix())
        .replace("__SLEEP_CMD__", sleep_cmd),
        encoding="utf-8",
    )

    t_origin_perf = time.perf_counter()
    t_origin_wall = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
    meta_rows = []
    seg_idx = 0
    all_csv = out_dir / "stm32_merged_samples.csv"
    f_csv = all_csv.open("w", newline="", encoding="utf-8")
    w = csv.writer(f_csv)
    w.writerow(["seg", "host_local", "perf_sec", "ocd_ms", "PA0", "PB8", "PB9"])

    try:
        while not stop_file.exists() and (time.perf_counter() - t_origin_perf) < max_sec:
            seg_idx += 1
            seg_log = out_dir / f"seg_{seg_idx:02d}.log"
            ts_start = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
            print(f"[STM32-FAST] seg={seg_idx:02d} sleep_ms={sleep_ms} starting at {ts_start}", flush=True)
            proc = sp.Popen(
                [
                    XPACK_OCD, "-s", XPACK_SCRIPTS,
                    "-c", "gdb port disabled", "-c", "telnet port disabled", "-c", "tcl port disabled",
                    "-f", "interface/stlink.cfg", "-c", "transport select swd",
                    "-f", "target/stm32f1x.cfg",
                    "-c", "stm32f1x.cpu configure -event examine-end {}",
                    "-c", "stm32f1x.cpu configure -work-area-size 0",
                    "-f", str(tcl_p),
                ],
                stdout=sp.PIPE, stderr=sp.STDOUT, text=True, bufsize=1,
            )
            seg_samples = 0
            last_state = None
            complete = False
            first_perf = None
            last_perf = None
            dts = []
            prev_perf = None
            with seg_log.open("w", encoding="utf-8") as fl:
                for ln in proc.stdout:
                    t_now_perf = time.perf_counter() - t_origin_perf
                    ts_now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
                    fl.write(f"{ts_now} {t_now_perf:.6f} {ln}")
                    m = re.match(r"OBS,(\d+),([01]),([01]),([01])", ln.strip())
                    if m:
                        ocd_ms, pa0, pb8, pb9 = int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4))
                        w.writerow([seg_idx, ts_now, f"{t_now_perf:.6f}", ocd_ms, pa0, pb8, pb9])
                        if seg_samples % 500 == 0:
                            f_csv.flush()
                        if first_perf is None:
                            first_perf = t_now_perf
                        if prev_perf is not None:
                            dts.append((t_now_perf - prev_perf) * 1000.0)
                        prev_perf = t_now_perf
                        last_perf = t_now_perf
                        seg_samples += 1
                        st = (pa0, pb8, pb9)
                        if st != last_state:
                            print(f"[STM32-FAST] seg={seg_idx:02d} {ts_now} perf={t_now_perf:.4f}s OBS={ocd_ms},{pa0},{pb8},{pb9}", flush=True)
                            last_state = st
                    elif "OBS_DONE=" in ln or "STM32_STAGE1_COMPLETE" in ln:
                        print(f"[STM32-FAST] seg={seg_idx:02d} {ts_now} {ln.strip()}", flush=True)
                        if "STM32_STAGE1_COMPLETE" in ln:
                            complete = True
            proc.wait()
            f_csv.flush()
            meta_rows.append({
                "seg": seg_idx, "samples": seg_samples, "complete": complete,
                "first_perf": first_perf, "last_perf": last_perf,
                "span_sec": round((last_perf - first_perf), 6) if (first_perf is not None and last_perf is not None) else 0.0,
                "mean_dt_ms": round(statistics.mean(dts), 4) if dts else None,
                "median_dt_ms": round(statistics.median(dts), 4) if dts else None,
                "max_dt_ms": round(max(dts), 4) if dts else None,
                "rc": proc.returncode,
            })
            if stop_file.exists():
                break
            time.sleep(0.4)
    finally:
        f_csv.close()

    total_samples = sum(x["samples"] for x in meta_rows)
    gaps = max(0, len([x for x in meta_rows if x["samples"] > 0]) - 1)
    summary = {
        "origin_wall": t_origin_wall,
        "sleep_ms": sleep_ms,
        "segments_total": len(meta_rows),
        "total_samples": total_samples,
        "gaps": gaps,
        "segments": meta_rows,
    }
    (out_dir / "stm32_monitor_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"[STM32-FAST] Finished cleanly. segments={len(meta_rows)} total_samples={total_samples} gaps={gaps}", flush=True)


if __name__ == "__main__":
    main()
