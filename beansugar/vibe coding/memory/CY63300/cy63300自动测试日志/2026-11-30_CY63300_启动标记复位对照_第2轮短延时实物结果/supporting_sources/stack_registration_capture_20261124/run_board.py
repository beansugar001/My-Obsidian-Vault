from hashlib import sha256
import json
from pathlib import Path
import re
import sys


HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent / "stack_registration_followup_20261123_153304999"))
import run_plm_board as board


RUN = HERE / "trial_01"
BUILD = HERE / "runs/20261124_101542_266480"
PAGE = BUILD / "candidate_page.bin"
PAGE_HASH = "069d4104c7936dd04d3c4d10ee367800738ffb33501a275053045d56f21f5d3b"
JOURNAL = RUN / "restore_pending.json"
MARKER = RUN / "stage_started"
EXPECTED_BOUNDS = (0x2001FEE0, 0x2001FEEF)
EXPECTED_DIAGNOSTIC = "f3292deaa840b8118e2b8eb9435c6ba40e2d22d387a307529f40ebd628b8706c"


def capture_source():
    original = HERE.parent / "stack_plm_live_readback_20261123/capture_live.tcl"
    source, separator, _unused = original.read_text(encoding="utf-8").partition("proc watch_phase")
    if not separator or source.count("    riscv dmi_write 0x38 [format 0x%08X $initial]") != 1:
        raise RuntimeError("Prior read-only SBA helper changed")
    source = source.replace(
        "    riscv dmi_write 0x38 [format 0x%08X $initial]",
        "    watch_idle\n    riscv dmi_write 0x38 [format 0x%08X $initial]",
    )
    source += (HERE / "capture_registration.tcl").read_text(encoding="utf-8")
    return source + '\nregistration_run {@OUT@} {' + PAGE.as_posix() + '}\n'


def record_capture(error):
    evidence = RUN / "capture/openocd.log"
    lines = evidence.read_text(encoding="utf-8", errors="replace") if evidence.exists() else ""
    pattern = (r"^REG_STAGE (\w+) phase=0x([0-9A-F]{8}) cpu=0x([0-9A-F]{8})/0x([0-9A-F]{8}) "
               r"direct=0x([0-9A-F]{8})/0x([0-9A-F]{8})$")
    samples = {}
    for label, phase, cpu_low, cpu_high, direct_low, direct_high in re.findall(pattern, lines, re.M):
        samples[label] = {"phase": int(phase, 16), "cpu": [int(cpu_low, 16), int(cpu_high, 16)],
                          "direct": [int(direct_low, 16), int(direct_high, 16)]}
    a, b = samples.get("live_a"), samples.get("live_b")
    result = "CAPTURE_INCOMPLETE"
    if a is not None and a == b:
        cpu = tuple(a["cpu"]) == EXPECTED_BOUNDS
        direct = tuple(a["direct"]) == EXPECTED_BOUNDS
        if cpu and direct:
            result = "BOUNDS_CONFIRMED_BOTH"
        elif cpu:
            result = "CPU_BOUNDS_CONFIRMED_DIRECT_UNRESOLVED"
        elif direct:
            result = "DIRECT_BOUNDS_CONFIRMED_CPU_UNRESOLVED"
        else:
            result = "BOUNDS_NOT_CONFIRMED"
    board.write_json(RUN / "registration_result.json", {
        "status": result, "samples": samples, "capture_error": error,
        "bnb_association_and_tag": "NOT_MEASURED",
    })
    print("REGISTRATION_RESULT", result, flush=True)


def restore(before, tcl):
    restore_run = RUN / "restore"
    restore_run.mkdir()
    original = restore_run / "v2c_page.bin"
    original.write_bytes(before[:board.PAGE])
    current = board.page_read(restore_run, "before_restore")
    if current != before[:board.PAGE]:
        if current != board.ERASED:
            board.erase(restore_run, tcl, original, current)
        board.program(restore_run, tcl, original, before[:board.PAGE])
    readback = board.run_phase(restore_run, tcl, original, "restored_image", "snapshot", len(before))
    if readback != before:
        raise RuntimeError("Restored Flash differs from the fresh 64 KiB backup")
    board.boot(restore_run)
    samples = [board.read_v2c(restore_run, name) for name in ("baseline_first", "baseline_second")]
    passed = all(sample["baseline"] for sample in samples)
    board.write_json(restore_run / "result.json", {
        "sha256": sha256(readback).hexdigest(), "byte_equal": True,
        "runtime_baseline": passed, "samples": samples,
    })
    if not passed:
        raise RuntimeError("V2C Flash verified but runtime baseline did not match")
    JOURNAL.rename(RUN / "restore_completed.json")
    print("PASS_V2C_RESTORED", flush=True)


def main():
    if sys.argv[1:] != ["--authorized-first-page"]:
        raise SystemExit("Use the explicitly authorized entry point")
    before = (RUN / "preflight_flash/readback.bin").read_bytes()
    page = PAGE.read_bytes()
    if len(before) != 65536 or sha256(before).hexdigest() != board.EXPECTED:
        raise RuntimeError("Fresh V2C backup did not verify")
    if not json.loads((RUN / "preflight_baseline.json").read_text(encoding="utf-8"))["baseline"]:
        raise RuntimeError("Fresh V2C runtime baseline did not verify")
    combined = page + before[board.PAGE:]
    if len(page) != board.PAGE or sha256(page).hexdigest() != PAGE_HASH or sha256(combined).hexdigest() != EXPECTED_DIAGNOSTIC:
        raise RuntimeError("Candidate startup page or intended 64 KiB digest changed")
    tcl = RUN / "flash_page.tcl"
    if tcl.read_text(encoding="utf-8") != board.flash_tcl(board.PAGE):
        raise RuntimeError("First-page Flash driver differs from the reviewed template")
    if (RUN / "restore_completed.json").exists() or list(HERE.parent.rglob("restore_pending.json")):
        raise RuntimeError("Stage has already completed or recovery is outstanding")
    capture = capture_source()
    with MARKER.open("x", encoding="ascii") as stream:
        stream.write(PAGE_HASH + "\n")
    if board.page_read(RUN, "immediate_page_check") != before[:board.PAGE]:
        raise RuntimeError("Startup page changed since the latest backup")
    board.write_json(JOURNAL, {"backup_sha256": board.EXPECTED, "diagnostic_page_sha256": PAGE_HASH})
    try:
        board.erase(RUN, tcl, PAGE, before[:board.PAGE])
        board.program(RUN, tcl, PAGE, page)
        diagnostic = board.run_phase(RUN, tcl, PAGE, "diagnostic_image", "snapshot", len(before))
        if diagnostic != combined:
            raise RuntimeError("Diagnostic image or bytes outside the authorized page differ")
        print("PASS_DIAGNOSTIC_FLASH", flush=True)
        board.boot(RUN)
        try:
            board.run_ocd(RUN / "capture", capture)
        except Exception as error:
            record_capture(str(error))
            raise
        record_capture(None)
    finally:
        print("Restoring the original startup page once", flush=True)
        restore(before, tcl)


if __name__ == "__main__":
    main()
