"""Build, verify and stage the normal boot marker experiment."""

import argparse
from datetime import datetime
import json
import ntpath
import os
from pathlib import Path
import re
import struct
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import run_cold_boot as cold
from run_ecall import ref
from board import debug_process_running

cold.ROOT = HERE / "board_runs"
SIM_RTL = Path("D:/project/tools/tinyriscv-master/rtl")


def require_probe_idle(allow_stm32_capture=False):
    query = (
        "[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false); "
        "@(Get-CimInstance Win32_Process -ErrorAction Stop | "
        "Where-Object { $_.Name -match '(?i)openocd|pyocd|probe-rs|gdb' } | "
        "Select-Object ProcessId,Name,ExecutablePath,CommandLine) | ConvertTo-Json -Compress"
    )
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", query],
            capture_output=True, text=True, encoding="utf-8", check=True, timeout=20,
        )
        processes = json.loads(result.stdout.strip() or "[]")
    except (OSError, subprocess.SubprocessError, ValueError) as error:
        raise RuntimeError("Cannot verify debug process ownership") from error
    if isinstance(processes, dict):
        processes = [processes]
    if not isinstance(processes, list):
        raise RuntimeError("Unexpected debug process snapshot")
    print("PROBE_PROCESS_SNAPSHOT=" + json.dumps(processes, ensure_ascii=True), flush=True)
    expected = ntpath.normcase(ntpath.normpath(
        "D:/project/tools/xpack-openocd-0.12.0-7/bin/openocd.exe"
    ))
    for process in processes:
        if not isinstance(process, dict):
            raise RuntimeError("Invalid debug process record")
        name = (process.get("Name") or "").casefold()
        executable = ntpath.normcase(ntpath.normpath(process.get("ExecutablePath") or ""))
        command = (process.get("CommandLine") or "").replace("\\", "/").casefold()
        forbidden = re.search(
            r'cmsis[-_]dap|bbx_v76a_100k\.cfg|'
            r'(?:^|[/\s{"])cy63300[^/\s}"]*\.(?:cfg|tcl)(?=[\s}"]|$)',
            command,
        )
        stm32 = re.search(
            r'(?:^|[/\s{"])stm32_boot_capture\.tcl(?=[\s}"]|$)|'
            r'(?:^|[/\s"])stlink(?:-v2)?\.cfg(?=[\s}"]|$)',
            command,
        )
        if (not allow_stm32_capture or name != "openocd.exe" or executable != expected
                or not command or forbidden or not stm32):
            raise RuntimeError(
                f"Conflicting or unidentified debug process PID={process.get('ProcessId')} "
                f"name={name} executable={executable}"
            )


def build():
    run = HERE / "builds" / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    run.mkdir(parents=True)
    print(run, flush=True)
    gcc = ref.GCC_DIR / "riscv-none-embed-"
    labels = []
    for variant, flags in (("board", []), ("simulation", ["-DBOOT_DELAY=16"])):
        ref.run([f"{gcc}gcc.exe", *flags, "-march=rv32im", "-mabi=ilp32", "-nostdlib",
                 "-Wl,-Ttext=0,-e,_start,--no-relax", HERE / "boot_marker.S", "-o", f"{variant}.elf"],
                run, f"{variant}_build.log")
        ref.run([f"{gcc}objcopy.exe", "-O", "binary", f"{variant}.elf", f"{variant}.bin"], run)
        disasm = ref.run([f"{gcc}objdump.exe", "-d", f"{variant}.elf"], run, f"{variant}.disasm.log")
        labels.append(int(re.search(r"^([a-f0-9]+) <secondary_anchor>:", disasm, re.M)[1], 16))
    if labels[0] != labels[1]:
        raise RuntimeError("Board and simulation anchor offsets differ")
    raw = (run / "simulation.bin").read_bytes()
    words = [f"{n:08x}" for (n,) in struct.iter_unpack("<I", raw)]
    words.extend(["00000013"] * (128 - len(words)))
    (run / "simulation.hex").write_text("\n".join(words) + "\n", encoding="ascii")
    sources = sorted(p for area in ("core", "utils") for p in (SIM_RTL / area).glob("*.v"))
    env = {**os.environ, "PATH": str(ref.IVL) + os.pathsep + os.environ["PATH"]}
    ref.run([ref.IVL / "iverilog.exe", "-g2012", "-s", "tb_boot_marker", "-I", SIM_RTL / "core",
             "-o", "marker.vvp", HERE / "tb_boot_marker.sv", *sources], run, "compile.log", env)
    log = ref.run([ref.IVL / "vvp.exe", "-n", "marker.vvp", f"+anchor={labels[0]:x}"], run, "simulation.log", env)
    print(log, end="")
    if log.count("PASS:") != 4:
        raise RuntimeError("Boot marker controls incomplete")
    board_image = (run / "board.bin").read_bytes()
    if not 0 < len(board_image) <= cold.board.PAGE or len(board_image) % 4:
        raise RuntimeError("Board image does not fit a startup page")
    if board_image[:4] != b"\x97\x04\x00\x00":
        raise RuntimeError("Initial AUIPC not at offset zero")
    page = board_image.ljust(cold.board.PAGE, b"\xff")
    (run / "candidate_page.bin").write_bytes(page)
    cold.claim(run / "manifest.json", {
        "page_sha256": cold.digest(page),
        "source_sha256": cold.digest((HERE / "boot_marker.S").read_bytes()),
        "testbench_sha256": cold.digest((HERE / "tb_boot_marker.sv").read_bytes()),
        "code_bytes": len(board_image),
        "secondary_anchor_offset": labels[0],
        "reference_rtl": str(SIM_RTL),
        "simulation": "PASS",
    })
    print(f"PASS_OFFLINE {len(board_image)} bytes, page SHA256={cold.digest(page)}")


def verified(build_dir):
    build_dir = build_dir.resolve()
    if build_dir.parent != HERE / "builds":
        raise RuntimeError("Use a reviewed build from this experiment")
    manifest = cold.read_json(build_dir / "manifest.json")
    page = (build_dir / "candidate_page.bin").read_bytes()
    if (manifest["simulation"] != "PASS" or manifest["page_sha256"] != cold.digest(page)
            or manifest["source_sha256"] != cold.digest((HERE / "boot_marker.S").read_bytes())
            or manifest["testbench_sha256"] != cold.digest((HERE / "tb_boot_marker.sv").read_bytes())
            or len(page) != cold.board.PAGE):
        raise RuntimeError("Build evidence changed")
    return page, manifest["secondary_anchor_offset"]


def read_result(run, stage, page, offset):
    if debug_process_running():
        raise RuntimeError("Stop other debug clients before sampling the target mailbox")
    where = run / stage
    if where.exists():
        raise RuntimeError("Capture already attempted")
    cold.board.run_ocd(where, """
    dump_image "@OUT@/mailbox_a.bin" 0x2000F000 16
    dump_image "@OUT@/mailbox_b.bin" 0x2000F000 16
    dump_image "@OUT@/startup_page.bin" 0 512
    echo "Q_DONE"
""")
    a, b = [(where / f"mailbox_{suffix}.bin").read_bytes() for suffix in ("a", "b")]
    identity, entry, anchor, complete = struct.unpack("<4I", a)
    passed = ((where / "startup_page.bin").read_bytes() == page and a == b
              and identity == 0x42544D31 and complete == 0x42544D32
              and entry % 4 == 0 and entry + offset == anchor)
    out = {"status": "PASS_CPU_MARKER" if passed else "INVALID_CPU_MARKER",
           "entry": f"0x{entry:08X}", "secondary_anchor": f"0x{anchor:08X}",
           "snapshots_match": a == b, "complete": f"0x{complete:08X}"}
    cold.claim(where / "result.json", out)
    print(out, flush=True)
    if not passed:
        raise RuntimeError("CPU mailbox did not meet the marker criteria")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("build", "preflight", "program", "cold", "manual", "srst",
                                           "no_reset_control", "assert_srst", "restore"))
    parser.add_argument("build_dir", type=Path, nargs="?")
    parser.add_argument("run", type=Path, nargs="?")
    args = parser.parse_args()
    if args.action == "build":
        build()
        return
    if args.build_dir is None:
        parser.error("pass the verified build directory")
    page, offset = verified(args.build_dir)
    if args.action == "preflight":
        cold.preflight(page)
        return
    if args.run is None:
        parser.error("pass the board run directory")
    run, image, tcl, original = cold.existing_run(args.run, page)
    if args.action == "program":
        cold.program(run, image, tcl, original, page)
    elif args.action == "restore":
        cold.restore(run, tcl, original, image)
    else:
        if not (run / "program_verified.json").is_file() or not (run / "restore_pending.json").is_file():
            raise RuntimeError("No verified marker image in this run")
        if args.action == "no_reset_control":
            require_probe_idle(allow_stm32_capture=True)
            cold.board.run_ocd(run / "no_reset_control", 'echo "Q_NO_RESET_CONTROL"\necho "Q_DONE"')
        elif args.action == "assert_srst":
            require_probe_idle(allow_stm32_capture=True)
            cold.board.run_ocd(run / "assert_srst", """
    reset_config srst_only srst_nogate
    echo "Q_SRST_REQUESTED"
    if {[catch {reset run} answer]} {
        echo "Q_SRST=RECONNECT_REQUIRED:$answer"
    } else {echo "Q_SRST=OK"}
    echo "Q_DONE"
""")
        else:
            read_result(run, args.action, page, offset)


if __name__ == "__main__":
    main()
