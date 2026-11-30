"""Classify recorded STM32 power and boot-pin samples."""

import argparse
from datetime import datetime
from itertools import groupby
import json
from pathlib import Path
import re


SAMPLE = re.compile(r"^(\S+ \S+) BOOT_SAMPLE (\d+) RAW=(\d+) PB8=([01])$", re.M)


def groups(rows, condition):
    return [list(values) for matched, values in groupby(rows, condition) if matched]


def width(group):
    return (group[-1][0] - group[0][0]).total_seconds()


def analyze(log, stage):
    raw = log.read_text(encoding="utf-8-sig")
    rows = [(datetime.fromisoformat(t), int(n), int(v), int(b)) for t, n, v, b in SAMPLE.findall(raw)]
    complete = "ADC_COMPLETE STM32_CONFIG_RESTORED" in raw and "ADC_ERROR" not in raw
    complete = (complete and len(rows) > 1
                and all(right[1] == left[1] + 1 for left, right in zip(rows, rows[1:])))
    if not complete:
        raise ValueError("STM32 capture incomplete")
    power_low = groups(rows, lambda row: row[2] <= 63)
    cold_off = max((width(low) for low in power_low), default=0)
    if stage == "cold" and cold_off < 2:
        raise ValueError("Cold power-off not established")
    warm_power_stable = all(row[2] >= 3500 for row in rows)
    if stage != "cold" and not warm_power_stable:
        raise ValueError("Warm control did not maintain VDD_IO")
    start_after = max((low[-1][0] for low in power_low if width(low) >= 2), default=rows[0][0])
    powered = [row for row in rows if row[0] >= start_after and row[2] >= 3500]
    first_high = next((i for i, row in enumerate(powered) if row[3]), None)
    if first_high is None:
        raise ValueError("Marker idle high was never observed")
    if stage == "cold":
        powered = powered[first_high:]
    lows = groups(powered, lambda row: row[3] == 0)
    pulses = [{
        "start": low[0][0].isoformat(),
        "last": low[-1][0].isoformat(),
        "sampled_width_seconds": width(low),
    } for low in lows if width(low) >= 0.15 and low[-1][1] < powered[-1][1]]
    tail_high = powered[-1][3] == 1
    low_seen = any(not row[3] for row in powered)
    if stage == "no_reset_control":
        passed = tail_high and not low_seen and width(powered) >= 3
    else:
        passed = tail_high and len(lows) == len(pulses) == 2 and powered[0][3] == 1
    return {"stage": stage, "status": "PASS" if passed else "MARKER_NOT_CONFIRMED",
            "logged_samples": len(rows),
            "trace_seconds": width(rows), "min_rail_adc": min(row[2] for row in rows),
            "max_rail_adc": max(row[2] for row in rows),
            "longest_power_off_seconds": cold_off,
            "final_marker_high": tail_high, "pulses": pulses}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("log", type=Path)
    parser.add_argument("stage", choices=("cold", "no_reset_control", "manual", "srst"))
    args = parser.parse_args()
    try:
        result = analyze(args.log, args.stage)
    except (OSError, ValueError) as error:
        result = {"stage": args.stage, "status": "INVALID_CAPTURE", "error": str(error)}
    output = args.log.parent / "trace_result.json"
    with output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps(result, indent=2))
    if result["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
