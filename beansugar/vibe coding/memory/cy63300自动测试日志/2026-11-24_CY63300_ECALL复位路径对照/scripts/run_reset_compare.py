"""Compare the normal ECALL result after a reset button and OpenOCD SRST."""

import argparse
from pathlib import Path

import run_cold_boot as cold
from board import debug_process_running

cold.ROOT = cold.HERE / "reset_compare_runs"

MAILBOX_CLEAR = """
    dump_image "@OUT@/startup_page.bin" 0 512
    set fp [open "@OUT@/startup_page.bin" rb]
    set actual [read $fp]
    close $fp
    set fp [open "@OUT@/../../candidate_page.bin" rb]
    set expected [read $fp]
    close $fp
    if {$actual ne $expected} {error UNEXPECTED_DIAGNOSTIC_PAGE}
    dump_image "@OUT@/prior_completion.bin" 0x2000F004 4
    set fp [open "@OUT@/prior_completion.bin" rb]
    set data [read $fp 4]
    close $fp
    if {[binary scan $data i value] != 1 || $value != 0x45434131} {error MISSING_PRIOR_ECALL_COMPLETION}
    mww 0x2000F004 0
    dump_image "@OUT@/clear_a.bin" 0x2000F004 4
    dump_image "@OUT@/clear_b.bin" 0x2000F004 4
    echo "Q_DONE"
"""

SRST = """
    dump_image "@OUT@/pre_reset_completion.bin" 0x2000F004 4
    set fp [open "@OUT@/pre_reset_completion.bin" rb]
    set data [read $fp 4]
    close $fp
    if {[binary scan $data i value] != 1 || $value != 0} {error COMPLETION_CHANGED_BEFORE_RESET}
    adapter_nsrst_assert_width 500
    reset_config srst_only srst_nogate
    echo "Q_SRST_REQUESTED 500"
    if {[catch {reset run} answer]} {
        echo "Q_SRST=RECONNECT_REQUIRED:$answer"
    } else {echo "Q_SRST=OK"}
    echo "Q_DONE"
"""

SBA_CLEAR = """
    set dm [expr {[riscv dmi_read 0x11] & 0xffffffff}]
    set before [expr {[riscv dmi_read 0x38] & 0xffffffff}]
    echo [format "CLEAR_PRE DMSTATUS=0x%08X SBCS=0x%08X" $dm $before]
    if {($dm & 0xf00) != 0x300 || ($before & 0x00607000)} {error TARGET_NOT_READY}
    riscv dmi_write 0x38 0x00040000
    set mode [expr {[riscv dmi_read 0x38] & 0xffffffff}]
    if {($mode & 0x007ff000) != 0x00040000} {error UNEXPECTED_SBA_WRITE_MODE}
    echo "CLEAR_REQUEST 0x2000F004 0x00000000"
    riscv dmi_write 0x39 0x2000F004
    riscv dmi_write 0x3c 0x00000000
    sleep 2
    set busy 1
    for {set n 0} {$n < 50} {incr n} {
        set state [expr {[riscv dmi_read 0x38] & 0xffffffff}]
        echo [format "CLEAR_POLL %d SBCS=0x%08X" $n $state]
        if {$state & 0x00407000} {error SBA_ERROR_AFTER_CLEAR}
        if {($state & 0x00200000) == 0} {set busy 0; break}
        sleep 1
    }
    if {$busy} {error SBA_BUSY_AFTER_CLEAR}
"""


def passed(run, stage):
    record = run / stage / "result.json"
    return record.is_file() and cold.read_json(record)["status"] == cold.SUCCESS


def confirmed_clear(folder):
    return all((folder / f"clear_{s}.bin").read_bytes() == bytes(4) for s in ("a", "b"))


def capture_result(run, stage, page, labels):
    if debug_process_running():
        raise RuntimeError("Close the STM32 capture before opening the CY63300 read session")
    folder = run / stage
    folder.mkdir()
    cold.capture(folder, page, labels, allowed_bases=None)
    if not passed(run, stage):
        raise RuntimeError(f"ECALL did not pass in {stage}")


def require_program(run):
    if not (run / "program_verified.json").is_file() or not (run / "restore_pending.json").is_file():
        raise RuntimeError("Verified ECALL image required")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("offline", "preflight", "program", "cold", "clear_manual",
                                           "clear_manual_sba", "manual", "clear_srst", "assert_srst",
                                           "srst", "restore"))
    parser.add_argument("run", type=Path, nargs="?")
    args = parser.parse_args()
    page, labels = cold.inputs()
    if args.action == "offline":
        print("PASS_ARCHIVED_ECALL_AND_IMAGE")
        return
    if args.action == "preflight":
        cold.preflight(page)
        return
    if args.run is None:
        parser.error("a run directory is required")
    run, image, tcl, original = cold.existing_run(args.run, page)
    if args.action == "program":
        cold.program(run, image, tcl, original, page)
        return
    if args.action == "restore":
        cold.restore(run, tcl, original, image)
        return
    require_program(run)
    if args.action == "cold":
        capture_result(run, "cold", page, labels)
        return
    if not passed(run, "cold"):
        raise RuntimeError("No passing cold baseline in this run")
    mode = "manual" if "manual" in args.action else "srst"
    if mode == "srst" and not passed(run, "manual"):
        raise RuntimeError("No passing manual reset result in this run")
    sba = args.action in ("clear_manual_sba", "clear_srst")
    manual_sba = run / "prepare_manual_sba"
    prepare = manual_sba if mode == "manual" and (sba or manual_sba.exists()) else run / f"prepare_{mode}"
    where = prepare / "capture"
    if args.action.startswith("clear_"):
        if debug_process_running():
            raise RuntimeError("Another debug process is already running")
        prepare.mkdir()
        if args.action == "clear_manual_sba" and confirmed_clear(run / "prepare_manual/capture"):
            raise RuntimeError("Manual completion word was already cleared")
        body = MAILBOX_CLEAR.replace("    mww 0x2000F004 0\n", SBA_CLEAR) if sba else MAILBOX_CLEAR
        cold.board.run_ocd(where, body)
        if not confirmed_clear(where):
            raise RuntimeError("Clear did not read back twice")
        print(f"PASS_OLD_COMPLETION_CLEARED {mode}")
        return
    if not confirmed_clear(where):
        raise RuntimeError("Fresh completion must be distinguishable from the previous one")
    if args.action == "assert_srst":
        cold.board.run_ocd(run / "assert_srst", SRST)
        return
    if mode == "srst" and not (run / "assert_srst/openocd.log").is_file():
        raise RuntimeError("No recorded SRST request")
    capture_result(run, mode, page, labels)


if __name__ == "__main__":
    main()
