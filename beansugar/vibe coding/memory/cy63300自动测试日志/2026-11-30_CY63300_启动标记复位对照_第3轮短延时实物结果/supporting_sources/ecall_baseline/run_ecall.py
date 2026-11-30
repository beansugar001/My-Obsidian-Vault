from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import struct
import sys

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent))
import build_offline as ref
import run_board as recovery

board = recovery.board
FIELDS = ("identity", "terminal", "expected_ecall", "expected_return", "expected_handler",
          "mtvec_readback", "handler_pc", "ecall_from_auipc", "mcause", "mepc_first",
          "mepc_second", "mepc_before_mret", "returned_pc", "phase", "scratch", "scratch_readback")
FAILURES = {0xE1: "MTVEC_MISMATCH", 0xE2: "SRAM_CONTROL_FAILED", 0xE3: "MCAUSE_MISMATCH",
            0xE4: "LIVE_PC_MISMATCH", 0xE5: "RETURN_NOT_CONFIRMED", 0xE6: "MEPC_MISMATCH_MRET_SKIPPED",
            0xE7: "RETURN_ADDRESS_READBACK_MISMATCH", 0xE8: "UNEXPECTED_TRAP_ENTRY"}


def digest(value):
    return sha256(value).hexdigest()


def file_hash(path):
    return digest(path.read_bytes())


def build():
    git = ["git", "--no-optional-locks", "-c", f"safe.directory={ref.REPO.as_posix()}", "-C", ref.REPO]
    if ref.run([*git, "rev-parse", "HEAD"], HERE).strip() != ref.REVISION or ref.run(
            [*git, "status", "--porcelain", "--untracked-files=all", "--", "rtl"], HERE).strip():
        raise RuntimeError("Reference RTL differs from the reviewed revision")
    out = HERE / "runs" / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    out.mkdir(parents=True, exist_ok=False)
    print(out, flush=True)
    gcc = ref.GCC_DIR / "riscv-none-embed-"
    labels = {}
    for name, defs in (("board", []), ("reference", ["-DREFERENCE_SOC"])):
        ref.run([f"{gcc}gcc.exe", *defs, "-march=rv32im", "-mabi=ilp32", "-nostdlib",
                 "-Wl,-Ttext=0,-e,_start,--no-relax", "../../ecall.S", "-o", f"{name}.elf"],
                out, f"{name}_build.log")
        ref.run([f"{gcc}objcopy.exe", "-O", "binary", f"{name}.elf", f"{name}.bin"], out)
        text = ref.run([f"{gcc}objdump.exe", "-d", f"{name}.elf"], out, f"{name}.disasm.log")
        raw = (out / f"{name}.bin").read_bytes()
        if not 0 < len(raw) <= board.PAGE or len(raw) % 4:
            raise RuntimeError(f"{name}: image does not fit the authorized page")
        marks = {name: int(address, 16) for address, name in re.findall(
            r"^([0-9a-f]+) <(ecall_site|return_site|trap_entry)>:", text, re.M)}
        if (len(marks) != 3 or marks["return_site"] != marks["ecall_site"] + 4 or
                marks["trap_entry"] % 4 or raw[marks["ecall_site"]:marks["return_site"]] != b"\x73\x00\x00\x00"):
            raise RuntimeError("Compiled entry and return labels are inconsistent")
        labels[name] = marks
    raw = (out / "reference.bin").read_bytes()
    words = [f"{word:08x}" for (word,) in struct.iter_unpack("<I", raw)]
    words += ["00000013"] * (256 - len(words))
    (out / "reference.hex").write_text("\n".join(words) + "\n", encoding="ascii")
    modules = sorted(p for area in ("core", "utils", "perips", "debug", "soc")
                     for p in (ref.RTL / area).glob("*.v"))
    env = {**os.environ, "PATH": str(ref.IVL) + os.pathsep + os.environ["PATH"]}
    ref.run([ref.IVL / "iverilog.exe", "-g2012", "-s", "tb_ecall", "-I", ref.RTL / "core",
             "-o", "reference.vvp", "../../tb_ecall.sv", *modules], out, "compile.log", env)
    log = ref.run([ref.IVL / "vvp.exe", "-n", "reference.vvp"], out, "simulation.log", env)
    print(log, end="", flush=True)
    if "PASS: standard ECALL entry and MRET return" not in log:
        raise RuntimeError("Missing reference completion marker")
    binary = (out / "board.bin").read_bytes()
    page = binary.ljust(board.PAGE, b"\xff")
    (out / "candidate_page.bin").write_bytes(page)
    board.write_json(out / "manifest.json", {
        "rtl": ref.REVISION, "simulation": "PASS", "source_sha256": file_hash(HERE / "ecall.S"),
        "testbench_sha256": file_hash(HERE / "tb_ecall.sv"), "board_code_bytes": len(binary),
        "candidate_sha256": digest(page), "labels": labels,
    })


def analyze_capture(where, page, labels, *, allowed_bases=(0, 0x00100000)):
    if (where / "startup_page.bin").read_bytes() != page:
        raise RuntimeError("Candidate Flash page differs during capture")
    first, second = [(where / f"mailbox_{suffix}.bin").read_bytes() for suffix in ("a", "b")]
    record = dict(zip(FIELDS, struct.unpack("<16I", first)))
    stable = first == second
    identity = record["identity"] == 0x45434130
    names = ("ecall_site", "return_site", "trap_entry")
    linked = tuple(labels[name] for name in names)
    # Sample record from this build: AUIPC measures runtime in the 0x00100000
    # window although OpenOCD programs the backing startup page at offset zero.
    base = record["expected_ecall"] - linked[0]
    site, target, handler = (value + base for value in linked)
    planned = (record["expected_ecall"], record["expected_return"], record["expected_handler"])
    valid_base = base in allowed_bases if allowed_bases is not None else base >= 0 and base % 4 == 0
    layout = valid_base and planned == (site, target, handler)
    controls = record["scratch"] == record["scratch_readback"] == 0x11223344
    entry = layout and record["handler_pc"] == record["mtvec_readback"] == handler
    cause = record["mcause"] == 11
    actual_site = record["ecall_from_auipc"] == site
    epc = record["mepc_first"] == record["mepc_second"] == site
    resumed = record["mepc_before_mret"] == record["returned_pc"] == target
    terminal = record["terminal"]
    status = "CAPTURE_INCOMPLETE_OR_INCONSISTENT"
    if stable and identity:
        if (terminal == 0x45434131 and record["phase"] == 2 and entry and cause and
                actual_site and epc and resumed and controls):
            status = "PASS_ECALL_ENTRY_RECORD_AND_MRET"
        elif terminal >> 8 == 0x454341:
            status = FAILURES.get(terminal & 0xFF, status)
    return {
        "status": status, "snapshots_match": stable, "layout_matches_disassembly": layout,
        "linked_labels": {name: f"0x{val:08X}" for name, val in labels.items()},
        "runtime_base": f"0x{base:08X}" if base >= 0 else str(base),
        "runtime_addresses": {name: f"0x{val:08X}" for name, val in zip(names, (site, target, handler))},
        "normal_sram_control": controls, "handler_entry_matches": entry, "mcause_matches": cause,
        "independent_trigger_pc_matches": actual_site, "recorded_mepc_matches": epc,
        "return_pc_matches": resumed, "values": {k: f"0x{v:08X}" for k, v in record.items()},
        "scope": "normal exception handling and return",
    }


def capture(run, page, labels, *, allowed_bases=(0, 0x00100000)):
    where = run / "capture"
    board.run_ocd(where, """
    dump_image "@OUT@/mailbox_a.bin" 0x2000F000 64
    dump_image "@OUT@/mailbox_b.bin" 0x2000F000 64
    dump_image "@OUT@/startup_page.bin" 0 512
    echo "Q_DONE"
""")
    result = analyze_capture(where, page, labels, allowed_bases=allowed_bases)
    board.write_json(run / "result.json", result)
    print(result["status"], flush=True)


def review(build_dir):
    manifest = json.loads((build_dir / "manifest.json").read_text(encoding="utf-8"))
    page = (build_dir / "candidate_page.bin").read_bytes()
    if digest(page) != manifest["candidate_sha256"]:
        raise RuntimeError("Archived diagnostic page and manifest differ")
    run = build_dir / "board_trial"
    result = analyze_capture(run / "capture", page, manifest["labels"]["board"])
    with (run / "result_runtime_addresses.json").open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps(result, indent=2))


def execute(build_dir):
    if build_dir.resolve().parent != (HERE / "runs").resolve():
        raise RuntimeError("Select a verified diagnostic from this runner")
    manifest = json.loads((build_dir / "manifest.json").read_text(encoding="utf-8"))
    image = build_dir / "candidate_page.bin"
    page = image.read_bytes()
    if (manifest["simulation"] != "PASS" or manifest["source_sha256"] != file_hash(HERE / "ecall.S") or
            manifest["testbench_sha256"] != file_hash(HERE / "tb_ecall.sv") or
            manifest["candidate_sha256"] != digest(page) or len(page) != board.PAGE):
        raise RuntimeError("Build evidence and candidate image differ")
    if list(HERE.parent.parent.rglob("restore_pending.json")):
        raise RuntimeError("Unresolved recovery record exists")
    run = build_dir / "board_trial"
    run.mkdir(exist_ok=False)
    print(run, flush=True)
    tcl = run / "flash_page.tcl"
    tcl.write_text(board.flash_tcl(board.PAGE), encoding="utf-8")
    original = board.run_phase(run, tcl, image, "preflight_flash", "snapshot", 65536)
    if digest(original) != board.EXPECTED:
        raise RuntimeError("Target Flash differs from V2C")
    baseline = board.read_v2c(run, "preflight_baseline")
    board.write_json(run / "preflight_baseline.json", baseline)
    if not baseline["baseline"] or board.page_read(run, "immediate_page_check") != original[:board.PAGE]:
        raise RuntimeError("V2C baseline or startup page mismatch")
    journal = run / "restore_pending.json"
    board.write_json(journal, {"backup_sha256": digest(original), "candidate_sha256": digest(page)})
    try:
        board.erase(run, tcl, image, original[:board.PAGE])
        board.program(run, tcl, image, page)
        flash = board.run_phase(run, tcl, image, "diagnostic_image", "snapshot", len(original))
        if flash != page + original[board.PAGE:]:
            raise RuntimeError("Diagnostic 64 KiB readback mismatch")
        print("PASS_ECALL_DIAGNOSTIC_FLASH", flush=True)
        board.boot(run)
        capture(run, page, manifest["labels"]["board"])
    finally:
        recovery.RUN, recovery.JOURNAL = run, journal
        recovery.restore(original, tcl)


if __name__ == "__main__":
    if sys.argv[1:] == ["--offline"]:
        build()
    elif len(sys.argv) == 3 and sys.argv[1] == "--authorized-first-page":
        execute(Path(sys.argv[2]).resolve())
    elif len(sys.argv) == 3 and sys.argv[1] == "--review":
        review(Path(sys.argv[2]).resolve())
    else:
        raise SystemExit("Use --offline, --authorized-first-page <verified build>, or --review <archived build>")
