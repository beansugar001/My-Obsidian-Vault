"""Read v2c progress and trap markers before OpenOCD disconnects."""
from datetime import datetime
from hashlib import sha256
from pathlib import Path
import json
import re
import struct
import sys

from qualify_gpr import run_ocd, words


HERE = Path(__file__).resolve().parent
IMAGE_SHA256 = "ebddad828725983714dba01aae16e53179313cdb095f0b6236e6a6cd540c34cd"
RESULT_FIELDS = ("ra_matches", "leaf_calls", "mcause_slot", "mepc_slot", "m1", "m2", "m3",
                 "trap_done", "handler_frame8", "r9", "r10", "normal_done")
PHASE_X24 = {
    "53520000": "before_enable_disable_control",
    "53521000": "immediately_before_test_store",
    "53522000": "past_test_store",
    "53523000": "past_disable_instruction",
}


def capture(run, name):
    folder = run / name
    log = run_ocd(folder, """
    sample 1 {s8 s9 sp pc}
    if {[catch {abstract_sample 1 {24 25}} answer]} {echo "Q_ABSTRACT_ERROR=$answer"}
    dump_image "@OUT@/flash_prefix.bin" 0x0 512
    foreach label {a b} {
        dump_image "@OUT@/mailbox_${label}.bin" 0x2000F000 64
        dump_image "@OUT@/result_${label}.bin" 0x2000F100 48
        dump_image "@OUT@/frame_${label}.bin" 0x2001FEE0 32
    }
    sample 2 {pc sp s9 s8}
    if {[catch {abstract_sample 2 {25 24}} answer]} {echo "Q_ABSTRACT_ERROR=$answer"}
    resume
    echo "Q_DONE"
""")
    verified_image = sha256((folder / "flash_prefix.bin").read_bytes()).hexdigest() == IMAGE_SHA256
    regions = {label: [words(folder / f"{label}_{suffix}.bin", count) for suffix in ("a", "b")]
               for label, count in (("mailbox", 16), ("result", 12), ("frame", 8))}
    regular = re.findall(r"(?m)^Q_REG=([12]),(s8|s9|sp|pc),\w+ \(/32\): 0x([0-9A-Fa-f]{8})$", log)
    abstract = re.findall(r"(?m)^Q_ABSTRACT=([12]),(x24|x25),0x([0-9A-Fa-f]{8})$", log)
    regs = {f"{channel}:{sample}:{reg}": value.upper()
            for channel, rows in (("regular", regular), ("abstract", abstract))
            for sample, reg, value in rows}
    stable = {label: first == second for label, (first, second) in regions.items()}
    mailbox = regions["mailbox"][0]
    frame = regions["frame"][0]
    result = regions["result"][0]
    passed_baseline = (verified_image and stable["mailbox"] and stable["frame"] and
                       mailbox[:8] == (0x4D533147, 0x2001FF00, 0x2001FEE0, 0x11112222, 0x33334444,
                                       0, 0x13579BDF, 0x2468ACE0) and
                       mailbox[10:16] == (1, 0x13579BDF, 0x2468ACE0, 1, 0x13579BDF, 0x2468ACE0) and
                       result[:2] == (1, 1) and frame[7] == 0xE8)
    summary = {"verified_image": verified_image, "sram_reads_equal": stable,
               "baseline": passed_baseline, "registers": regs,
               "result": {field: f"{value:08X}" for field, value in zip(RESULT_FIELDS, result)},
               "frame8": f"{frame[2]:08X}", "saved_ra": f"{frame[7]:08X}"}
    for name, suffixes in (("x24", ("s8", "x24")), ("x25", ("s9", "x25"))):
        values = [value for key, value in regs.items() if key.endswith(suffixes)]
        summary[name] = values[0] if len(values) == 4 and len(set(values)) == 1 else None
    return summary


def main():
    run = HERE / ("board_v2c_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f"))
    run.mkdir()
    print(run, flush=True)
    shots = {}
    for name in ("first", "reconnected"):
        try:
            shots[name] = capture(run, name)
        except (OSError, RuntimeError, struct.error) as error:
            shots[name] = {"error": str(error)}
    report = {"shots": shots, "phase": "inconclusive", "trap_entry": "inconclusive"}
    first, second = shots.values()
    if all(shot.get("baseline") for shot in shots.values()):
        if first["x24"] == second["x24"]:
            report["phase"] = PHASE_X24.get(first["x24"], "inconclusive")
        if first["x25"] == second["x25"] == "53531000":
            report["trap_entry"] = "entry_marker_observed"
        elif first["x25"] == second["x25"] == "53530000":
            report["trap_entry"] = "entry_marker_not_observed"
    (run / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if all(shot.get("baseline") for shot in shots.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
