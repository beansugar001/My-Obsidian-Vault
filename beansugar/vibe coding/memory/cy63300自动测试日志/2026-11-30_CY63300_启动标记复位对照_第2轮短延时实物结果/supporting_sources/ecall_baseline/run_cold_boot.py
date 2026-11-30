"""Run separate stages of the normal ECALL cold-boot repeatability experiment."""

import argparse
from datetime import datetime
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
from run_ecall import analyze_capture, board, capture, digest, recovery
from board import debug_process_running

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE / "runs/20261124_150335_898413"
ROOT = HERE / "cold_boot_runs"
PAGE_SHA = "f3acadf69421a278d41921de4dae8e28fb41f70710f0aed270663bdc3ff28adb"
SUCCESS = "PASS_ECALL_ENTRY_RECORD_AND_MRET"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def claim(path, data):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2)
        stream.write("\n")


def inputs():
    page = (ARCHIVE / "candidate_page.bin").read_bytes()
    manifest = read_json(ARCHIVE / "manifest.json")
    archived = ARCHIVE / "board_trial/capture"
    if len(page) != board.PAGE or digest(page) != PAGE_SHA or manifest["candidate_sha256"] != PAGE_SHA:
        raise RuntimeError("Unexpected candidate image")
    if manifest["simulation"] != "PASS":
        raise RuntimeError("Candidate simulation did not pass")
    labels = manifest["labels"]["board"]
    if analyze_capture(archived, page, labels)["status"] != SUCCESS:
        raise RuntimeError("Prior ECALL capture did not pass")
    return page, labels


def require_no_pending():
    pending = list(HERE.parent.parent.rglob("restore_pending.json"))
    if pending:
        raise RuntimeError(f"Unresolved restoration: {pending[0]}")


def preflight(page):
    require_no_pending()
    ROOT.mkdir(exist_ok=True)
    run = ROOT / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    run.mkdir()
    print(run, flush=True)
    image = run / "candidate_page.bin"
    image.write_bytes(page)
    tcl = run / "flash_page.tcl"
    tcl.write_text(board.flash_tcl(board.PAGE), encoding="utf-8")
    before = board.run_phase(run, tcl, image, "preflight_flash", "snapshot", 65536)
    if len(before) != 65536 or digest(before) != board.EXPECTED:
        raise RuntimeError("Target Flash differs from the validated V2C baseline")
    baseline = board.read_v2c(run, "preflight_baseline")
    board.write_json(run / "preflight_baseline.json", baseline)
    if not baseline["baseline"]:
        raise RuntimeError("V2C runtime baseline did not match")
    print("PASS_COLD_BOOT_PREFLIGHT", flush=True)


def existing_run(path, page):
    run = path.resolve()
    if run.parent != ROOT or not run.is_dir():
        raise RuntimeError("Select the exact cold-boot run directory")
    image = run / "candidate_page.bin"
    tcl = run / "flash_page.tcl"
    original = (run / "preflight_flash/readback.bin").read_bytes()
    if (image.read_bytes() != page or tcl.read_text(encoding="utf-8") != board.flash_tcl(board.PAGE)
            or len(original) != 65536 or digest(original) != board.EXPECTED
            or not read_json(run / "preflight_baseline.json")["baseline"]):
        raise RuntimeError("Candidate, backup, flash template or baseline changed")
    return run, image, tcl, original


def program(run, image, tcl, original, page):
    require_no_pending()
    claim(run / "program_started.json", {"candidate_sha256": digest(page), "backup_sha256": board.EXPECTED})
    current = board.page_read(run, "immediate_page_check")
    if current != original[:board.PAGE]:
        raise RuntimeError("Startup page changed since preflight")
    claim(run / "restore_pending.json", {"candidate_sha256": digest(page), "backup_sha256": board.EXPECTED})
    board.erase(run, tcl, image, current)
    board.program(run, tcl, image, page)
    verified = board.run_phase(run, tcl, image, "diagnostic_image", "snapshot", len(original))
    if verified != page + original[board.PAGE:]:
        raise RuntimeError("Diagnostic page or bytes outside the approved page differ")
    claim(run / "program_verified.json", {"diagnostic_full_sha256": digest(verified)})
    print("PASS_ECALL_FLASH_AWAIT_MANUAL_COLD_BOOT", flush=True)


def sample(run, page, labels, round_number, power_note):
    if not (run / "program_verified.json").is_file() or not (run / "restore_pending.json").is_file():
        raise RuntimeError("No verified, unrestored ECALL image in this run")
    for number in range(1, round_number):
        previous = run / f"cold_{number}/result.json"
        if not previous.is_file() or read_json(previous)["status"] != SUCCESS:
            raise RuntimeError("Prior round did not pass")
    if debug_process_running():
        raise RuntimeError("Another debug process is already running")
    where = run / f"cold_{round_number}"
    where.mkdir()
    claim(where / "power_observation.json", {"round": round_number, "operator_observation": power_note,
                                             "recorded_local": datetime.now().isoformat()})
    try:
        capture(where, page, labels, allowed_bases=None)
    finally:
        evidence = {
            path.relative_to(where).as_posix(): digest(path.read_bytes())
            for path in sorted(where.rglob("*")) if path.is_file()
        }
        claim(where / "evidence_sha256.json", evidence)
    result = read_json(where / "result.json")
    if result["status"] != SUCCESS:
        raise RuntimeError(f"Cold boot {round_number}: {result['status']}")


def restore(run, tcl, original, image):
    journal = run / "restore_pending.json"
    if not journal.is_file():
        raise RuntimeError("No pending recovery exists for this run")
    claim(run / "restore_started.json", {"backup_sha256": board.EXPECTED})
    current = board.run_phase(run, tcl, image, "before_restore_flash", "snapshot", len(original))
    if current[board.PAGE:] != original[board.PAGE:]:
        raise RuntimeError("Flash outside the approved page differs; retain recovery record")
    recovery.RUN, recovery.JOURNAL = run, journal
    recovery.restore(original, tcl)


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("offline")
    sub.add_parser("preflight")
    for action in ("program", "sample", "restore"):
        command = sub.add_parser(action)
        command.add_argument("run", type=Path)
        if action == "sample":
            command.add_argument("round", type=int, choices=(1, 2, 3))
            command.add_argument("--power-note", required=True)
    args = parser.parse_args()
    page, labels = inputs()
    if args.action == "offline":
        print("PASS_ARCHIVED_ECALL_AND_IMAGE")
    elif args.action == "preflight":
        preflight(page)
    else:
        run, image, tcl, original = existing_run(args.run, page)
        if args.action == "program":
            program(run, image, tcl, original, page)
        elif args.action == "sample":
            if not args.power_note.strip():
                parser.error("--power-note requires an observation")
            sample(run, page, labels, args.round, args.power_note)
        else:
            restore(run, tcl, original, image)


if __name__ == "__main__":
    main()
