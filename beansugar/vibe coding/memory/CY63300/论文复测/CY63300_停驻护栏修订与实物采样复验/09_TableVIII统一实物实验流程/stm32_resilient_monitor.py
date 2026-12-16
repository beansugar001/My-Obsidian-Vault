"""Resilient auto-reconnecting read-only STM32 continuous monitor.

Wraps stm32_monitor_v2.run_capture() in a reconnect loop until <out_dir>/end_stm32.flag exists.
Every reconnect creates a new seg_XX directory and also appends all samples into a unified
merged_samples.csv with segment_id so sampling gaps due to ST-Link USB hub glitches are
minimized (<1 s) and transparently documented.
"""

import datetime
import json
import pathlib
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import stm32_monitor_v2 as mon


def main():
    out_dir = pathlib.Path(sys.argv[1])
    max_total_sec = int(sys.argv[2]) if len(sys.argv) > 2 else 1800
    out_dir.mkdir(parents=True, exist_ok=True)
    stop_flag = out_dir / "end_stm32.flag"
    if stop_flag.exists():
        stop_flag.unlink()

    merged_csv = out_dir / "stm32_merged_samples.csv"
    merged_csv.write_text("host_time,rel_ms,pa0,pb8,pb9,segment\n", encoding="utf-8")
    t0 = time.monotonic()
    seg = 0
    seg_records = []

    while not stop_flag.exists() and (time.monotonic() - t0) < max_total_sec:
        seg += 1
        seg_dir = out_dir / f"seg_{seg:02d}"
        seg_dir.mkdir(parents=True, exist_ok=True)
        seg_stop = seg_dir / "end_stm32.flag"
        if seg_stop.exists():
            seg_stop.unlink()

        # Pass shared stop_flag directly by patching TCL stop flag path
        tcl_p = seg_dir / "stm32_capture.tcl"
        rem_ms = max(5000, int((max_total_sec - (time.monotonic() - t0)) * 1000))
        tcl_p.write_text(
            mon.TCL_TEMPLATE.replace("__STOP_FLAG__", stop_flag.as_posix()).replace("__MAX_MS__", str(rem_ms)),
            encoding="utf-8",
        )
        raw_log = seg_dir / "stm32_capture.log"
        csv_log = seg_dir / "stm32_capture_samples.csv"
        cmd = [
            mon.XPACK_OCD,
            "-f", "interface/stlink.cfg",
            "-f", "target/stm32f1x.cfg",
            "-c", "gdb port disabled; tcl port disabled; telnet port disabled",
            "-f", str(tcl_p),
        ]
        ts_start = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        print(f"[STM32-AUTO] seg={seg:02d} starting at {ts_start}", flush=True)
        import subprocess as sp
        proc = sp.Popen(cmd, stdout=sp.PIPE, stderr=sp.STDOUT, text=True, bufsize=1)
        count = 0
        last_state = None
        with raw_log.open("w", encoding="utf-8") as rf, csv_log.open("w", encoding="utf-8") as cf, merged_csv.open("a", encoding="utf-8") as mf:
            cf.write("host_time,rel_ms,pa0,pb8,pb9\n")
            for line in proc.stdout:
                ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
                rf.write(f"[{ts}] {line}")
                rf.flush()
                s = line.strip()
                if s.startswith("OBS,"):
                    payload = s[4:]
                    cf.write(f"{ts},{payload}\n")
                    cf.flush()
                    mf.write(f"{ts},{payload},{seg}\n")
                    mf.flush()
                    count += 1
                    st = payload.split(",")[1:]
                    if count == 1 or st != last_state:
                        print(f"[STM32-AUTO] seg={seg:02d} {ts} OBS={payload}", flush=True)
                        last_state = st
                elif "STM32_STAGE1_" in s or "OBS_DONE" in s or "Error:" in s:
                    print(f"[STM32-AUTO] seg={seg:02d} {ts} {s}", flush=True)
        rc = proc.wait()
        ts_end = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        seg_records.append({"seg": seg, "start": ts_start, "end": ts_end, "rc": rc, "samples": count})
        if stop_flag.exists():
            break
        time.sleep(0.4)

    summary = mon.analyze_csv(merged_csv)
    summary["segments"] = seg_records
    (out_dir / "stm32_merged_analysis.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[STM32-AUTO] Finished cleanly. segments={len(seg_records)} total_samples={summary.get('sample_count')} gaps={summary.get('gap_count')}", flush=True)


if __name__ == "__main__":
    main()
