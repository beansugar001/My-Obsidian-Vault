import csv
import datetime
import json
import pathlib
import statistics
import subprocess as sp
import sys

sys.dont_write_bytecode = True

XPACK_OCD = r"D:\project\tools\xpack-openocd-0.12.0-7\bin\openocd.exe"

TCL_TEMPLATE = r"""# Read-only STM32 independent sampler (v2). No halt, resume, reset, peripheral or Flash writes.
proc read_word {address} {
    return [lindex [read_memory $address 32 1] 0]
}
proc run_capture {} {
    init
    set cpu [read_word 0xE000ED00]
    set chip [read_word 0xE0042000]
    echo [format "STM32_ID CPUID=0x%08X DBGMCU_IDCODE=0x%08X" $cpu $chip]
    if {[target current] ne "stm32f1x.cpu" || ($cpu & 0xff0ffff0) != 0x410fc230 ||
        ($chip & 0xfff) != 0x410} {error WRONG_STM32}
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
            if {($initial(RCC_APB2ENR)&12)!=12 || ($initial(GPIOB_CRH)&255)!=68 || ($initial(GPIOA_CRL)&15)!=4} {error PIN_MODE}
            set start [ms]
            set count 0
            echo "STM32_CAPTURE_STARTED"
            while {([ms]-$start)<__MAX_MS__ && ![file exists "__STOP_FLAG__"]} {
                set va [read_word 0x40010808]
                set vb [read_word 0x40010C08]
                echo [format "OBS,%d,%d,%d,%d" [expr {[ms]-$start}] [expr {$va&1}] [expr {($vb>>8)&1}] [expr {($vb>>9)&1}]]
                incr count
                sleep 10
            }
            echo "OBS_DONE=$count"
        }
        set a [read_word 0x40010808]
        set b [read_word 0x40010C08]
        echo [format "STM32_PINS %s PA0=%d PB8=%d PB9=%d GPIOA_IDR=0x%08X GPIOB_IDR=0x%08X" $phase [expr {$a & 1}] [expr {($b >> 8) & 1}] [expr {($b >> 9) & 1}] $a $b]
    }
    if {($initial(RCC_APB2ENR) & 8) == 0} {error GPIOB_CLOCK_OFF}
    if {($initial(GPIOB_CRH) & 0xf) != 4} {error PB8_NOT_FLOATING_INPUT}
    if {$initial(ADC1_CR2) != 0} {error ADC1_NOT_IDLE}
    echo "STM32_STAGE1_COMPLETE PB8_FLOATING ADC1_IDLE CONFIG_UNCHANGED"
}
if {[catch {run_capture} message]} {echo "STM32_STAGE1_ERROR=$message"}
shutdown
"""


def parse_ts(s: str) -> datetime.datetime:
    return datetime.datetime.strptime(s, "%Y-%m-%d %H:%M:%S.%f")


def analyze_csv(csv_path: pathlib.Path, gap_threshold_ms: float = 100.0, events: dict = None):
    rows = []
    with csv_path.open("r", encoding="utf-8") as f:
        r = csv.DictReader(f)
        for row in r:
            rows.append((
                row["host_time"],
                parse_ts(row["host_time"]),
                int(row["rel_ms"]),
                (int(row["pa0"]), int(row["pb8"]), int(row["pb9"])),
            ))
    if not rows:
        return {"error": "empty_csv", "sample_count": 0}

    intervals_ms = []
    gaps = []
    transitions = []
    prev_t = rows[0][1]
    prev_state = rows[0][3]
    transitions.append({"host_time": rows[0][0], "rel_ms": rows[0][2], "state": list(prev_state), "event": "START"})

    for i in range(1, len(rows)):
        ts_str, dt, rel_ms, st = rows[i]
        delta_ms = (dt - prev_t).total_seconds() * 1000.0
        intervals_ms.append(delta_ms)
        if delta_ms >= gap_threshold_ms:
            gaps.append({
                "from_time": rows[i - 1][0],
                "to_time": ts_str,
                "gap_ms": round(delta_ms, 2),
                "state_before": list(prev_state),
                "state_after": list(st),
            })
        if st != prev_state:
            transitions.append({
                "host_time": ts_str,
                "rel_ms": rel_ms,
                "from_state": list(prev_state),
                "to_state": list(st),
            })
        prev_t = dt
        prev_state = st

    total_span_sec = (rows[-1][1] - rows[0][1]).total_seconds()
    sorted_iv = sorted(intervals_ms) if intervals_ms else [0.0]
    p95 = sorted_iv[int(0.95 * (len(sorted_iv) - 1))] if sorted_iv else 0.0

    summary = {
        "csv_path": str(csv_path),
        "sample_count": len(rows),
        "first_sample_time": rows[0][0],
        "last_sample_time": rows[-1][0],
        "total_coverage_sec": round(total_span_sec, 3),
        "mean_interval_ms": round(statistics.mean(intervals_ms), 3) if intervals_ms else 0.0,
        "median_interval_ms": round(statistics.median(intervals_ms), 3) if intervals_ms else 0.0,
        "p95_interval_ms": round(p95, 3),
        "max_interval_ms": round(max(intervals_ms), 3) if intervals_ms else 0.0,
        "min_interval_ms": round(min(intervals_ms), 3) if intervals_ms else 0.0,
        "gap_threshold_ms": gap_threshold_ms,
        "gap_count": len(gaps),
        "gaps": gaps[:50],
        "transition_count": len(transitions) - 1,
        "transitions": transitions,
        "limitation_note": (
            "STM32 polling records digital GPIO levels (PA0/PB8/PB9) over SWD at ~15-20 ms intervals; "
            "low-frequency digital sampling cannot exclude sub-millisecond transient voltage sags or glitches "
            "shorter than the sampling interval."
        ),
    }

    if events:
        event_check = {}
        for k, ts_s in events.items():
            if not ts_s:
                continue
            dt_e = parse_ts(ts_s if "." in ts_s else ts_s + ".000")
            covered = (rows[0][1] <= dt_e <= rows[-1][1])
            nearest = min(rows, key=lambda x: abs((x[1] - dt_e).total_seconds()))
            event_check[k] = {
                "event_time": ts_s,
                "within_capture_window": covered,
                "nearest_sample_time": nearest[0],
                "delta_ms": round((nearest[1] - dt_e).total_seconds() * 1000.0, 2),
                "nearest_state": list(nearest[3]),
            }
        summary["event_coverage"] = event_check

    return summary


def run_capture(out_dir: pathlib.Path, max_ms: int = 1800000):
    out_dir.mkdir(parents=True, exist_ok=True)
    stop_flag = out_dir / "end_stm32.flag"
    if stop_flag.exists():
        stop_flag.unlink()
    tcl_p = out_dir / "stm32_capture.tcl"
    tcl_p.write_text(
        TCL_TEMPLATE.replace("__STOP_FLAG__", stop_flag.as_posix()).replace("__MAX_MS__", str(max_ms)),
        encoding="utf-8",
    )
    raw_log = out_dir / "stm32_capture.log"
    csv_log = out_dir / "stm32_capture_samples.csv"

    cmd = [
        XPACK_OCD,
        "-f", "interface/stlink.cfg",
        "-f", "target/stm32f1x.cfg",
        "-c", "gdb port disabled; tcl port disabled; telnet port disabled",
        "-f", str(tcl_p),
    ]
    proc = sp.Popen(cmd, stdout=sp.PIPE, stderr=sp.STDOUT, text=True, bufsize=1)
    first_obs = False
    with raw_log.open("w", encoding="utf-8") as rf, csv_log.open("w", encoding="utf-8") as cf:
        cf.write("host_time,rel_ms,pa0,pb8,pb9\n")
        for line in proc.stdout:
            ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
            rf.write(f"[{ts}] {line}")
            rf.flush()
            s = line.strip()
            if s.startswith("OBS,"):
                cf.write(f"{ts},{s[4:]}\n")
                cf.flush()
                if not first_obs:
                    first_obs = True
                    print(f"[STM32] LIVE SAMPLING ACTIVE: {ts} {s}", flush=True)
            elif "STM32_" in s or "OBS_DONE" in s or "Error" in s:
                print(f"[STM32] {ts} {s}", flush=True)
    rc = proc.wait()
    print(f"[STM32] Capture exited rc={rc}", flush=True)
    summary = analyze_csv(csv_log)
    (out_dir / "stm32_analysis.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[STM32] Summary: samples={summary.get('sample_count')} span={summary.get('total_coverage_sec')}s mean={summary.get('mean_interval_ms')}ms max={summary.get('max_interval_ms')}ms gaps={summary.get('gap_count')}", flush=True)


def main():
    if len(sys.argv) < 3:
        print("Usage: stm32_monitor_v2.py <capture|preflight|analyze> <out_dir_or_csv> [max_ms]")
        sys.exit(2)
    mode = sys.argv[1]
    if mode == "preflight":
        run_capture(pathlib.Path(sys.argv[2]), max_ms=300)
    elif mode == "capture":
        max_ms = int(sys.argv[3]) if len(sys.argv) > 3 else 1800000
        run_capture(pathlib.Path(sys.argv[2]), max_ms=max_ms)
    elif mode == "analyze":
        p = pathlib.Path(sys.argv[2])
        s = analyze_csv(p)
        print(json.dumps(s, indent=2, ensure_ascii=False))
    else:
        raise ValueError(f"Unknown mode: {mode}")


if __name__ == "__main__":
    main()
