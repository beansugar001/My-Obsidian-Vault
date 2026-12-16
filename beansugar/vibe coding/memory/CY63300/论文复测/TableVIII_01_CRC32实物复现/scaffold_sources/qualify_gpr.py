"""Qualify the debugger's register reads against the existing 436-byte stack image."""
from datetime import datetime
from hashlib import sha256
from pathlib import Path
import json
import re
import struct
import subprocess
import sys
import time


HERE = Path(__file__).resolve().parent
BASELINE = HERE.parent / "stack_check_20261120"
sys.path.insert(0, str(BASELINE / "lib"))
from board import CFG, OCD


IMAGE_SHA256 = "4451545f0678da0546176f27c4659d2ff94daa54fc691ea4676328565ea584cc"
BASELINE_MARK = 0x4D533141
EXPECTED_REGS = {"sp": 0x2001FEE0, "s1": 0x2000F040, "s10": 0x2000F100}
PROBE_SERIAL = "07000001006700343500000a4e57354aa5a5a5a597969908"

INIT = """
    set out [capture {init}]
    echo $out
    if {[regexp -nocase {Error:|scan chain interrogation failed|IR capture error|dtmcontrol is 0} $out] ||
        [jtag names] ne "riscv.cpu" ||
        ![regexp {tap/device found: 0x1e200a6f} $out] ||
        ![regexp {Serial# = PROBE_SERIAL} $out]} {error WRONG_TARGET_OR_INIT_FAILED}
    if {[riscv.cpu curstate] eq "running"} {halt 2000}
    if {[riscv.cpu curstate] ne "halted"} {error CPU_NOT_HALTED}
    echo "Q_HALTED"
""".replace("PROBE_SERIAL", PROBE_SERIAL)

SAMPLE = """
    foreach name $names {
        if {[catch {reg $name force} answer]} {echo "Q_REG=$label,$name,ERROR:$answer"} else {
            echo "Q_REG=$label,$name,$answer"
        }
    }
"""

ABSTRACT_SAMPLE = """
    if {[riscv dmi_read 0x18] != 0} {error ABSTRACT_AUTOEXEC_ENABLED}
    foreach index $indices {
        set state [riscv dmi_read 0x16]
        if {$state & 0x1700} {error [format {ABSTRACT_CS_BEFORE=0x%08X} $state]}
        # Access Register with transfer=1, write=0, postexec=0 and aarsize=32.
        riscv dmi_write 0x17 [format "0x%08X" [expr {0x00221000 + $index}]]
        for {set retry 0} {$retry < 10} {incr retry} {
            set state [riscv dmi_read 0x16]
            if {($state & 0x1000) == 0} {break}
            sleep 10
        }
        if {$state & 0x1700} {error [format {ABSTRACT_CS_AFTER=0x%08X} $state]}
        echo [format "Q_ABSTRACT=%s,x%d,0x%08X" $label $index [expr {[riscv dmi_read 0x04] & 0xffffffff}]]
    }
"""


def run_ocd(directory, body):
    directory.mkdir()
    tcl = directory / "main.tcl"
    source = (
        "proc sample {label names} {\n" + SAMPLE + "}\n"
        "proc abstract_sample {label indices} {\n" + ABSTRACT_SAMPLE + "}\n"
        "proc go {} {\n" + INIT + body + "\n}\n"
        'if {[catch {go} reason]} {echo "Q_ERROR=$reason"}\nshutdown\n'
    )
    tcl.write_text(source.replace("@OUT@", directory.as_posix()), encoding="utf-8")
    args = [str(OCD), "-f", CFG.as_posix(), "-c", "source {" + tcl.as_posix() + "}"]
    (directory / "command.json").write_text(json.dumps(args, indent=2), encoding="utf-8")
    log = directory / "openocd.log"
    with log.open("xb") as stream:
        proc = subprocess.run(args, cwd=OCD.parent, stdout=stream, stderr=subprocess.STDOUT, timeout=55)
    output = log.read_text(encoding="utf-8", errors="replace")
    if proc.returncode or "Q_DONE" not in output or "Q_ERROR=" in output:
        raise RuntimeError(f"Session incomplete: {log}")
    return output


def words(path, count):
    return struct.unpack(f"<{count}I", path.read_bytes())


def read_snapshots(run, session):
    folder = run / session
    output = run_ocd(folder, """
    dump_image "@OUT@/flash.bin" 0x0 512
    dump_image "@OUT@/mbox_a.bin" 0x2000F000 64
    dump_image "@OUT@/frame_a.bin" 0x2001FEE0 32
    dump_image "@OUT@/res_a.bin" 0x2000F100 48
    sample 1 {zero pc sp s1 s10 s8 s9 ra t1}
    sample 2 {t1 ra s9 s8 s10 s1 sp pc zero}
    if {[catch {abstract_sample 1 {0 2 9 26 24 25 1 6}} answer]} {echo "Q_ABSTRACT_ERROR=$answer"}
    if {[catch {abstract_sample 2 {6 1 25 24 26 9 2 0}} answer]} {echo "Q_ABSTRACT_ERROR=$answer"}
    dump_image "@OUT@/mbox_b.bin" 0x2000F000 64
    dump_image "@OUT@/frame_b.bin" 0x2001FEE0 32
    dump_image "@OUT@/res_b.bin" 0x2000F100 48
    resume
    echo "Q_DONE"
""")
    flash = (folder / "flash.bin").read_bytes()
    if len(flash) != 512 or sha256(flash[:436]).hexdigest() != IMAGE_SHA256 or flash[436:] != b"\xff" * 76:
        raise RuntimeError(f"Unexpected flash image in {folder / 'flash.bin'}")
    blocks = {tag: (words(folder / f"{tag}_a.bin", size), words(folder / f"{tag}_b.bin", size))
              for tag, size in (("mbox", 16), ("frame", 8), ("res", 12))}
    reg_rows = re.findall(r"(?m)^Q_REG=([12]),(\w+),(.*)$", output)
    registers = {round_id: {} for round_id in ("1", "2")}
    for round_id, name, value in reg_rows:
        match = re.fullmatch(r"\S+ \(/32\): 0x([a-fA-F0-9]{8})", value.strip())
        registers[round_id][name] = int(match[1], 16) if match else value.strip()
    abstract = {round_id: {} for round_id in ("1", "2")}
    for round_id, reg, value in re.findall(r"(?m)^Q_ABSTRACT=([12]),(x\d+),0x([a-fA-F0-9]{8})$", output):
        abstract[round_id][reg] = int(value, 16)
    expected_flash = 0x4D533141, 0x2001FF00, 0x2001FEE0
    valid = (all(left == right for left, right in blocks.values()) and
             blocks["mbox"][0][:3] == expected_flash and
             blocks["frame"][0][7] == 0xE0 and blocks["res"][0][:2] == (1, 1))
    return {
        "flash_sha256": sha256(flash).hexdigest(), "image_sha256": IMAGE_SHA256,
        "sram_baseline_ok": valid, "snapshots": blocks, "registers": registers,
        "abstract_registers": abstract,
        "abstract_match": all(regs.get(reg) == EXPECTED_REGS[name] for regs in abstract.values()
                              for reg, name in (("x2", "sp"), ("x9", "s1"), ("x26", "s10"))),
        "gpr_match": all(regs.get(name) == value for regs in registers.values()
                         for name, value in EXPECTED_REGS.items()),
    }


def srst(run):
    return run_ocd(run / "srst", """
    proc word {addr} {
        dump_image "@OUT@/scratch.bin" $addr 4
        set fh [open "@OUT@/scratch.bin" rb]
        binary scan [read $fh 4] i v
        close $fh
        return [expr {$v & 0xffffffff}]
    }
    if {[word 0x100] != 0x14128293 || [word 0x1ac] != 0x005d2823 ||
        [word 0x2000f000] != 0x4d533141} {error IDENTITY_OR_MAILBOX_CHANGED}
    # The smoke image owns this one SRAM word and restores it after boot.
    set clear_ok 0
    for {set i 0} {$i < 3} {incr i} {
        if {[catch {mww 0x2000f000 0} answer]} {echo "Q_MAILBOX_WRITE_ERROR=$answer"}
        sleep 20
        set readback [word 0x2000f000]
        echo [format "Q_CLEAR_READBACK=0x%08X" $readback]
        if {$readback == 0} {
            set clear_ok 1
            break
        }
    }
    if {$clear_ok} {echo "Q_MAILBOX_CLEARED"} else {echo "Q_MAILBOX_CLEAR_UNVERIFIED"}
    reset_config srst_only srst_nogate
    if {[catch {reset run} answer]} {
        echo "Q_SRST=RECONNECT_REQUIRED:$answer"
    } else {
        echo "Q_SRST=OK"
    }
    echo "Q_DONE"
""")


def main():
    output = HERE / ("gpr_qualification_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f"))
    output.mkdir()
    print(output, flush=True)
    report = {"run": str(output), "expected_gprs": EXPECTED_REGS}
    try:
        report["before"] = read_snapshots(output, "before")
        if not report["before"]["sram_baseline_ok"]:
            raise RuntimeError("Baseline SRAM observations disagree")
        reset_log = srst(output)
        report["srst_request"] = next(line for line in reset_log.splitlines() if line.startswith("Q_SRST="))
        report["mailbox_clear_confirmed"] = "Q_MAILBOX_CLEARED" in reset_log
        time.sleep(2)
        report["after"] = read_snapshots(output, "after")
        report["fresh_run"] = report["mailbox_clear_confirmed"] and report["after"]["sram_baseline_ok"]
        report["regular_gpr_qualified"] = report["fresh_run"] and all(
            report[phase]["gpr_match"] for phase in ("before", "after")
        )
        report["abstract_gpr_qualified"] = report["fresh_run"] and all(
            report[phase]["abstract_match"] for phase in ("before", "after")
        )
        report["gpr_qualified"] = report["regular_gpr_qualified"] or report["abstract_gpr_qualified"]
    except (OSError, RuntimeError, ValueError, struct.error, subprocess.TimeoutExpired) as error:
        report["error"] = str(error)
    (output / "result.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    for phase in ("before", "after"):
        if phase in report:
            print(phase, report[phase]["sram_baseline_ok"], report[phase]["registers"],
                  report[phase]["abstract_registers"])
    print({key: value for key, value in report.items() if key not in ("before", "after")})
    return 0 if report.get("gpr_qualified") else 1


if __name__ == "__main__":
    sys.exit(main())
