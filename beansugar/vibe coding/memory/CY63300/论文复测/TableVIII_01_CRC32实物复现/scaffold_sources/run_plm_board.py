"""Boot a positive stack diagnostic, capture its mailbox, and restore V2C."""

import json
import struct
import sys
import time
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from subprocess import TimeoutExpired

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "stack_v2c_20261121"))
from qualify_gpr import run_ocd
from board import flash_tcl, run_phase
from read_v2c import capture as read_v2c

EXPECTED = "08e4c87c985e56ce9beb09fd967dd7b4ad3b602dcd62f3a4a1002c64ddb4098a"
PAGE = 512
ERASED = b"\xff" * PAGE
ROOT = HERE / "live_run"
JOURNAL = ROOT / "restore_pending.json"
FIELDS = (
    "stage", "initial_base", "initial_bound", "saved_base", "saved_bound", "baseline",
    "enabled_csr", "checked_word", "after_store_marker", "trap_cause", "restored_base", "restored_bound",
)


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def log(message):
    print(message, flush=True)


def new_dir(prefix):
    path = ROOT / (prefix + "_" + datetime.now().strftime("%H%M%S_%f"))
    path.mkdir()
    return path


def page_read(run, label):
    where = run / label
    run_ocd(where, 'dump_image "@OUT@/page.bin" 0x0 512\necho "Q_DONE"')
    data = (where / "page.bin").read_bytes()
    if len(data) != PAGE:
        raise RuntimeError(f"Incomplete flash page at {where}")
    return data


def erase(run, tcl, image, current):
    address = next(i for i in range(0, PAGE, 4) if current[i:i+4] != b"\xff" * 4)
    word = int.from_bytes(current[address:address+4], "little")
    if run_phase(run, tcl, image, "erased", "erase", PAGE, sentinel=(address, word)) != ERASED:
        raise RuntimeError("Startup page did not erase to FF")


def program(run, tcl, image, intended):
    actual = run_phase(run, tcl, image, "programmed", "program", PAGE,
                       sentinel=(0, 0xFFFFFFFF), program_bytes=PAGE)
    if actual != intended:
        raise RuntimeError("Immediate page verification differs")


def boot(run):
    run_ocd(run / "boot", """
    reset_config srst_only srst_nogate
    if {[catch {reset run} answer]} {
        echo "Q_SRST=RECONNECT_REQUIRED:$answer"
    } else {echo "Q_SRST=OK"}
    echo "Q_DONE"
""")
    time.sleep(0.4)


def diagnostic_sample(run, name, test_page):
    folder = run / name
    run_ocd(folder, """
    dump_image "@OUT@/page.bin" 0x0 512
    dump_image "@OUT@/mailbox.bin" 0x2000F000 112
    dump_image "@OUT@/frame.bin" 0x2001FEE0 32
    resume
    echo "Q_DONE"
""")
    if (folder / "page.bin").read_bytes() != test_page:
        raise RuntimeError("Unexpected diagnostic page during capture")
    return (folder / "mailbox.bin").read_bytes(), (folder / "frame.bin").read_bytes()


def parse_diagnostic(mailbox, frame):
    magic, plbr, frame_base, csr, *slots = struct.unpack("<28I", mailbox)
    if (magic, plbr, frame_base) != (0x504C4432, 0x70000000, 0x2001FEE0):
        raise RuntimeError("Diagnostic did not publish the expected completed mailbox")
    stack = struct.unpack("<8I", frame)
    objects = []
    for index in range(2):
        obj = dict(zip(FIELDS, slots[index*12:(index+1)*12]))
        base = frame_base + index * 16
        obj.update(id=index, expected_base=base, expected_bound=base + 15, debugger_stack_word=stack[index*4+1])
        obj["registered_bounds"] = (obj["saved_base"], obj["saved_bound"]) == (base, base + 15)
        obj["valid_store"] = (
            obj["registered_bounds"] and obj["stage"] == 4 and obj["baseline"] == 0x11223344
            and obj["enabled_csr"] == 1 and obj["checked_word"] == 0x55667788
            and obj["debugger_stack_word"] == 0x55667788 and obj["after_store_marker"] == base
            and obj["trap_cause"] == 0xFFFFFFFF and not obj["restored_base"] and not obj["restored_bound"]
            and csr == 0
        )
        objects.append(obj)
    return {"completion": magic, "plbr": plbr, "frame_base": frame_base, "final_csr": csr,
            "objects": objects}


def restore(before, journal):
    for attempt in range(1, 4):
        run = new_dir(f"restore_{attempt}")
        log(f"Restore attempt {attempt}: {run.name}")
        try:
            original_page = before[:PAGE]
            image = run / "v2c_page.bin"
            image.write_bytes(original_page)
            tcl = run / "flash_page.tcl"
            tcl.write_text(flash_tcl(PAGE), encoding="utf-8")
            current = page_read(run, "before_restore")
            if current != original_page:
                if current != ERASED:
                    erase(run, tcl, image, current)
                program(run, tcl, image, original_page)
            log("Reading restored 64 KiB Flash")
            after = run_phase(run, tcl, image, "restored_image", "snapshot", len(before))
            if after != before:
                raise RuntimeError("Restored Flash differs from backup")
            boot(run)
            samples = [read_v2c(run, name) for name in ("baseline_first", "baseline_second")]
            write_json(run / "restoration.json", {"restored_flash_sha256": sha256(after).hexdigest(),
                                                   "samples": samples})
            if not all(s.get("baseline") for s in samples):
                raise RuntimeError("Flash matched but V2C boot baseline did not verify")
            journal.unlink()
            log(f"Restored and verified V2C: {run.name}")
            return run
        except (OSError, RuntimeError, ValueError, TimeoutExpired) as error:
            log(f"Restore attempt {attempt} did not complete: {error}")
    raise RuntimeError(f"Restoration was not verified. Recovery record: {journal}")


def main():
    before = (ROOT / "preflight" / "flash.bin").read_bytes()
    if len(before) != 65536 or sha256(before).hexdigest() != EXPECTED:
        raise RuntimeError("Fresh preflight does not match the known V2C Flash image")
    if "FOLLOWUP_DONE" not in (ROOT / "preflight" / "openocd.log").read_text(encoding="utf-8"):
        raise RuntimeError("Fresh preflight did not complete")
    if sys.argv[1:] == ["--restore-only"] and JOURNAL.exists():
        restore(before, JOURNAL)
        return
    if sys.argv[1:] or JOURNAL.exists():
        raise RuntimeError("An outstanding restoration must be resolved before a new test")
    if struct.unpack_from("<II", (ROOT / "preflight" / "result.bin").read_bytes()) != (1, 1):
        raise RuntimeError("Fresh V2C normal-return baseline did not match")
    for test in ("reference", "cleanup"):
        if "PASS" not in (ROOT / "build" / f"{test}.log").read_text(encoding="utf-8").splitlines():
            raise RuntimeError(f"Reference simulation incomplete: {test}")
    firmware = (ROOT / "build" / "board.bin").read_bytes()
    if not firmware or len(firmware) > PAGE or len(firmware) % 4:
        raise RuntimeError("Diagnostic does not fit a single startup page")
    diagnostic = new_dir("diagnostic")
    log(f"Diagnostic evidence: {diagnostic.name}")
    test_page = firmware.ljust(PAGE, b"\xff")
    test_image = diagnostic / "diagnostic_page.bin"
    test_image.write_bytes(test_page)
    tcl = diagnostic / "flash_page.tcl"
    tcl.write_text(flash_tcl(PAGE), encoding="utf-8")
    if page_read(diagnostic, "startup_page_before") != before[:PAGE]:
        raise RuntimeError("Startup page changed after full-image preflight")
    write_json(JOURNAL, {"diagnostic": diagnostic.name, "backup_sha256": EXPECTED})
    try:
        log("Programming the diagnostic startup page")
        erase(diagnostic, tcl, test_image, before[:PAGE])
        program(diagnostic, tcl, test_image, test_page)
        log("Reading diagnostic 64 KiB Flash before boot")
        actual = run_phase(diagnostic, tcl, test_image, "diagnostic_image", "snapshot", len(before))
        if actual != test_page + before[PAGE:]:
            raise RuntimeError("Diagnostic Flash differs from intended page and preserved remainder")
        boot(diagnostic)
        left = diagnostic_sample(diagnostic, "first", test_page)
        right = diagnostic_sample(diagnostic, "second", test_page)
        if left != right:
            raise RuntimeError("Two independent diagnostic captures disagree")
        result = parse_diagnostic(*left)
        result["diagnostic_flash_sha256"] = sha256(actual).hexdigest()
        write_json(diagnostic / "result.json", result)
        log(json.dumps(result, indent=2))
    finally:
        restore(before, JOURNAL)


if __name__ == "__main__":
    main()
