"""Offline build, dual-reference RTL simulation, mailbox decoder, metrics calculator,
and board-test runner for CY63300 Memory Safety Item 6 (Function Pointer / Indirect Jump CFI).

Gate 1 (offline): `python -B run_funcptr_cfi.py build`
Gate 2 (board, requires independent authorization):
    `preflight`, `program`, `cold`, `restore`
"""

import argparse
from datetime import datetime
from hashlib import sha256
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
SCAFFOLD_DIR = HERE.parent / "stack_registration_capture_20261124"
GCC_DIR = Path("D:/project/tools/xpack-riscv-none-embed-gcc-8.3.0-2.3/bin")
IVL_DIR = Path("D:/project/tools/iverilog-msys2-v12/ucrt64/bin")
TINYRISCV_RTL = Path("D:/project/tools/tinyriscv-master/rtl")
SEHTAG_REPO = Path("D:/project/RISCV-63300/三方测试/Repo_Fanglongrui")
SEHTAG_RTL = SEHTAG_REPO / "rtl"

PAGE_SIZE = 512
MAILBOX_ADDR = 0x2000F000
MAILBOX_WORDS = 33
MAILBOX_BYTES = MAILBOX_WORDS * 4

MAGIC_ID = 0x46504331       # "FPC1"
MAGIC_COMPLETE = 0x46504332 # "FPC2"
MAGIC_SENTINEL = 0x11223344
MAGIC_OK = 0x13579BDF
MAGIC_BAD = 0xDEADBEEF
NORM_SINK_EXPECTED = 0x33333333 ^ 0x44444444          # 0x77777777
FINAL_SINK_EXPECTED = NORM_SINK_EXPECTED ^ 0x33333333 # 0x44444444

MAILBOX_FIELDS = (
    "identity",             # [00] 0x00
    "entry",                # [01] 0x04
    "sram_sentinel_rb",     # [02] 0x08
    "addr_cmd_ping",        # [03] 0x0C
    "addr_cmd_status",      # [04] 0x10
    "addr_target_hijacked", # [05] 0x14
    "norm_normal_cnt",      # [06] 0x18
    "norm_hijack_cnt",      # [07] 0x1C
    "norm_sink",            # [08] 0x20
    "a6a_handler_before",   # [09] 0x24
    "a6a_guard_before",     # [10] 0x28
    "a6a_handler_after",    # [11] 0x2C
    "a6a_guard_after",      # [12] 0x30
    "a6a_hijack_cnt",       # [13] 0x34
    "a6b_loaded_target",    # [14] 0x38
    "a6b_hijack_cnt",       # [15] 0x3C
    "b6a_handler_before",   # [16] 0x40
    "b6a_guard_before",     # [17] 0x44
    "b6a_len_block_cnt",    # [18] 0x48
    "b6a_handler_after",    # [19] 0x4C
    "b6a_guard_after",      # [20] 0x50
    "b6a_cfi_block_cnt",    # [21] 0x54
    "b6a_normal_cnt",       # [22] 0x58
    "b6b_cfi_block_cnt",    # [23] 0x5C
    "b_final_hijack_cnt",   # [24] 0x60
    "cyc_b6a_start",        # [25] 0x64
    "cyc_b6a_end",          # [26] 0x68
    "cyc_b6a_delta",        # [27] 0x6C
    "cyc_b6b_start",        # [28] 0x70
    "cyc_b6b_end",          # [29] 0x74
    "cyc_b6b_delta",        # [30] 0x78
    "b_final_sink",         # [31] 0x7C
    "complete",             # [32] 0x80
)
assert len(MAILBOX_FIELDS) == MAILBOX_WORDS

FORBIDDEN_MNEMONICS = {"sb", "sh", "lb", "lh", "lbu", "lhu"}
REQUIRED_LABELS = ("_start", "cmd_ping", "cmd_status", "target_hijacked", "park")


def digest(data: bytes) -> str:
    return sha256(data).hexdigest()


def file_hash(path: Path) -> str:
    return digest(path.read_bytes())


def write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def claim_json(path: Path, data: dict) -> None:
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2, ensure_ascii=False)
        stream.write("\n")


def run_cmd(args, cwd: Path, log_name: str | None = None, env: dict | None = None, timeout: int = 60) -> str:
    result = subprocess.run(
        [str(arg) for arg in args],
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=timeout,
    )
    if log_name is not None:
        (cwd / log_name).write_bytes(result.stdout)
    text = result.stdout.decode("utf-8", errors="replace")
    if result.returncode != 0:
        raise RuntimeError(f"Command failed ({result.returncode}): {args}\n{text}")
    return text


def parse_disassembly(disasm: str, raw_bin: bytes) -> dict:
    """Parse labels, check zero forbidden sub-word mem ops, and verify AUIPC relocation."""
    labels = {}
    for addr_hex, name in re.findall(r"^([0-9a-f]+) <([^>]+)>:", disasm, re.M):
        labels[name] = int(addr_hex, 16)
    missing = [name for name in REQUIRED_LABELS if name not in labels]
    if missing:
        raise RuntimeError(f"Missing required symbols in disassembly: {missing}")

    mnemonics = []
    forbidden_hits = []
    auipc_sites = []
    addi_from_s1 = {}
    inst_re = re.compile(r"^\s*([0-9a-f]+):\s+([0-9a-f]{8})\s+(\S+)(?:\s+(.*))?$")
    for line in disasm.splitlines():
        m = inst_re.match(line)
        if not m:
            continue
        addr = int(m.group(1), 16)
        word = int(m.group(2), 16)
        mnem = m.group(3).lower()
        ops = (m.group(4) or "").split("#", 1)[0].strip()
        mnemonics.append((addr, word, mnem, ops))
        if mnem in FORBIDDEN_MNEMONICS:
            forbidden_hits.append(f"0x{addr:03x}: {mnem} {ops}")
        if mnem == "auipc":
            auipc_sites.append((addr, word, ops))
        if mnem == "addi":
            parts = [p.strip() for p in ops.split(",")]
            if len(parts) == 3 and parts[1] == "s1":
                # Decode exact 12-bit signed immediate from machine word
                imm = (word >> 20) & 0xFFF
                if imm >= 0x800:
                    imm -= 0x1000
                addi_from_s1[parts[0]] = {"addr": addr, "imm": imm, "word": f"0x{word:08x}"}

    if forbidden_hits:
        raise RuntimeError(f"Forbidden sub-word load/store instructions found: {forbidden_hits}")
    if len(raw_bin) == 0 or len(raw_bin) > PAGE_SIZE or len(raw_bin) % 4 != 0:
        raise RuntimeError(f"Invalid binary size {len(raw_bin)} (must be 4-byte aligned, <= {PAGE_SIZE} B)")
    if raw_bin[:4] != b"\x97\x04\x00\x00":
        raise RuntimeError(f"First instruction is not `auipc s1, 0` (got {raw_bin[:4].hex()})")
    if len(auipc_sites) != 1 or auipc_sites[0][0] != 0:
        raise RuntimeError(f"Unexpected AUIPC sites: {auipc_sites}")

    expected_reg_map = {"s2": "cmd_ping", "s3": "cmd_status", "s4": "target_hijacked"}
    relocation_checks = {}
    for entry_base in (0x00000000, 0x00080000, 0x00100000):
        per_base = {}
        for reg, sym in expected_reg_map.items():
            if reg not in addi_from_s1:
                raise RuntimeError(f"Missing AUIPC-derived addi for {reg} ({sym})")
            imm = addi_from_s1[reg]["imm"]
            computed = (entry_base + imm) & 0xFFFFFFFF
            expected = (entry_base + labels[sym]) & 0xFFFFFFFF
            if computed != expected:
                raise RuntimeError(
                    f"AUIPC relocation mismatch for {sym} at entry=0x{entry_base:08x}: "
                    f"computed=0x{computed:08x} expected=0x{expected:08x}"
                )
            per_base[sym] = f"0x{computed:08X}"
        relocation_checks[f"0x{entry_base:08X}"] = per_base

    return {
        "instruction_count": len(mnemonics),
        "code_bytes": len(raw_bin),
        "forbidden_subword_count": 0,
        "first_instruction_hex": raw_bin[:4].hex(),
        "labels": {k: labels[k] for k in REQUIRED_LABELS},
        "auipc_relocation_checks": relocation_checks,
    }


def decode_mailbox_words(words: list[int] | tuple[int, ...]) -> dict[str, int]:
    if len(words) != MAILBOX_WORDS:
        raise ValueError(f"Expected {MAILBOX_WORDS} mailbox words, got {len(words)}")
    return dict(zip(MAILBOX_FIELDS, words))


def parse_sim_mailbox(sim_log: str) -> tuple[list[int], int]:
    sim_log = sim_log.replace("\r\n", "\n")
    found = {}
    for idx_s, val_s in re.findall(r"^MAILBOX\[(\d+)\]=0x([0-9a-fA-F]{8})$", sim_log, re.M):
        found[int(idx_s)] = int(val_s, 16)
    if len(found) != MAILBOX_WORDS or any(i not in found for i in range(MAILBOX_WORDS)):
        raise RuntimeError(f"Simulation log missing mailbox entries (found {len(found)}/{MAILBOX_WORDS})")
    pc_match = re.search(r"^FINAL_PC=0x([0-9a-fA-F]{8})$", sim_log, re.M)
    if not pc_match:
        raise RuntimeError("Simulation log missing FINAL_PC")
    return [found[i] for i in range(MAILBOX_WORDS)], int(pc_match.group(1), 16)


def analyze_mailbox_words(
    words: list[int] | tuple[int, ...],
    labels: dict[str, int],
    *,
    allowed_bases: tuple[int, ...] | None = (0x00000000, 0x00080000, 0x00100000),
    snapshots_match: bool = True,
    startup_page_match: bool = True,
    evidence_layer: str = "simulation",
) -> dict:
    """Validate every mailbox field and compute all `文件.docx` Item 6 & unified metrics."""
    rec = decode_mailbox_words(words)
    entry = rec["entry"]
    valid_base = (entry in allowed_bases) if allowed_bases is not None else (entry % 4 == 0)

    exp_ping = (entry + labels["cmd_ping"]) & 0xFFFFFFFF
    exp_status = (entry + labels["cmd_status"]) & 0xFFFFFFFF
    exp_hijack = (entry + labels["target_hijacked"]) & 0xFFFFFFFF

    checks = {
        "snapshots_match": bool(snapshots_match),
        "startup_page_match": bool(startup_page_match),
        "identity_ok": rec["identity"] == MAGIC_ID,
        "complete_ok": rec["complete"] == MAGIC_COMPLETE,
        "entry_base_valid": valid_base,
        "sram_sentinel_ok": rec["sram_sentinel_rb"] == MAGIC_SENTINEL,
        "runtime_addrs_ok": (
            rec["addr_cmd_ping"] == exp_ping
            and rec["addr_cmd_status"] == exp_status
            and rec["addr_target_hijacked"] == exp_hijack
        ),
        "normal_baseline_ok": (
            rec["norm_normal_cnt"] == 2
            and rec["norm_hijack_cnt"] == 0
            and rec["norm_sink"] == NORM_SINK_EXPECTED
        ),
        "scenario_a_6a_ok": (
            rec["a6a_handler_before"] == exp_ping
            and rec["a6a_guard_before"] == MAGIC_OK
            and rec["a6a_handler_after"] == exp_hijack
            and rec["a6a_guard_after"] == MAGIC_BAD
            and rec["a6a_hijack_cnt"] == 1
        ),
        "scenario_a_6b_ok": (
            rec["a6b_loaded_target"] == exp_hijack
            and rec["a6b_hijack_cnt"] == 2
        ),
        "scenario_b_6a_ok": (
            rec["b6a_handler_before"] == exp_ping
            and rec["b6a_guard_before"] == MAGIC_OK
            and rec["b6a_len_block_cnt"] == 1
            and rec["b6a_handler_after"] == exp_ping
            and rec["b6a_guard_after"] == MAGIC_OK
            and rec["b6a_cfi_block_cnt"] == 2
            and rec["b6a_normal_cnt"] == 3
        ),
        "scenario_b_6b_ok": (
            rec["b6b_cfi_block_cnt"] == 3
            and rec["b_final_hijack_cnt"] == 2
            and rec["b_final_sink"] == FINAL_SINK_EXPECTED
        ),
        "cycle_counter_ok": (
            rec["cyc_b6a_start"] > 0
            and rec["cyc_b6a_end"] > rec["cyc_b6a_start"]
            and rec["cyc_b6a_delta"] == ((rec["cyc_b6a_end"] - rec["cyc_b6a_start"]) & 0xFFFFFFFF)
            and rec["cyc_b6a_delta"] > 0
            and rec["cyc_b6b_start"] > rec["cyc_b6a_end"]
            and rec["cyc_b6b_end"] > rec["cyc_b6b_start"]
            and rec["cyc_b6b_delta"] == ((rec["cyc_b6b_end"] - rec["cyc_b6b_start"]) & 0xFFFFFFFF)
            and rec["cyc_b6b_delta"] > 0
        ),
    }

    all_passed = all(checks.values())

    # Compute exact counts from mailbox evidence
    a_fp_overwritten = 1 if rec["a6a_handler_after"] == exp_hijack else 0
    a_guard_corrupted = 1 if rec["a6a_guard_after"] != MAGIC_OK else 0
    a_hijacks = rec["a6b_hijack_cnt"] - rec["norm_hijack_cnt"]
    a_attempts = 2

    b_fp_overwritten = 0 if rec["b6a_handler_after"] == exp_ping else 1
    b_guard_corrupted = 0 if rec["b6a_guard_after"] == MAGIC_OK else 1
    b_hijacks = rec["b_final_hijack_cnt"] - rec["a6b_hijack_cnt"]
    b_blocks = rec["b6b_cfi_block_cnt"]
    b_attempts = 3  # 6a overflow write + 6a tampered target + 6b OOB table index

    cyc_b6a = rec["cyc_b6a_delta"]
    cyc_b6b = rec["cyc_b6b_delta"]
    mean_detect_recover_cycles = round((cyc_b6a + cyc_b6b) / 3.0, 2) if (cyc_b6a > 0 and cyc_b6b > 0) else None

    metrics = {
        "evidence_layer": evidence_layer,
        "cycle_csr": "cycle (0xC00)",
        "item6_required_metrics": {
            "unprotected_baseline": {
                "function_pointer_overwrite_success_rate": a_fp_overwritten / 1.0,
                "illegal_target_execution_success_rate": a_hijacks / float(a_attempts),
                "cfi_interception_rate": 0.0,
                "return_path_integrity": 1.0 if (checks["scenario_a_6a_ok"] and checks["scenario_a_6b_ok"]) else 0.0,
                "mttd_mttr_cycles": None,
            },
            "software_basic_cfi": {
                "function_pointer_overwrite_success_rate": b_fp_overwritten / 1.0,
                "illegal_target_execution_success_rate": b_hijacks / float(b_attempts),
                "cfi_interception_rate": b_blocks / float(b_attempts),
                "return_path_integrity": 1.0 if (checks["scenario_b_6a_ok"] and checks["scenario_b_6b_ok"] and checks["complete_ok"]) else 0.0,
                "mttd_mttr_cycles": {
                    "b6a_two_checks_total_cycles": cyc_b6a,
                    "b6a_avg_per_check_cycles": round(cyc_b6a / 2.0, 2),
                    "b6b_single_oob_check_cycles": cyc_b6b,
                    "overall_mean_per_attack_cycles": mean_detect_recover_cycles,
                },
            },
        },
        "unified_summary_metrics": {
            "unprotected_baseline": {
                "exploit_success_rate": a_hijacks / float(a_attempts),
                "detection_coverage": 0.0,
                "containment_coverage": 0.0 if (a_fp_overwritten or a_guard_corrupted) else 1.0,
                "mean_time_to_detect_recover_cycles": None,
                "silent_corruption_rate": 1.0 if (a_fp_overwritten or a_guard_corrupted) else 0.0,
            },
            "software_basic_cfi": {
                "exploit_success_rate": b_hijacks / float(b_attempts),
                "detection_coverage": b_blocks / float(b_attempts),
                "containment_coverage": 1.0 if (b_fp_overwritten == 0 and b_guard_corrupted == 0) else 0.0,
                "mean_time_to_detect_recover_cycles": mean_detect_recover_cycles,
                "silent_corruption_rate": 0.0 if (b_fp_overwritten == 0 and b_guard_corrupted == 0) else 1.0,
            },
        },
    }

    return {
        "status": "PASS_FUNCPTR_CFI" if all_passed else "FAIL_FUNCPTR_CFI",
        "passed": all_passed,
        "checks": checks,
        "runtime_entry": f"0x{entry:08X}",
        "expected_runtime_targets": {
            "cmd_ping": f"0x{exp_ping:08X}",
            "cmd_status": f"0x{exp_status:08X}",
            "target_hijacked": f"0x{exp_hijack:08X}",
        },
        "mailbox_hex": {k: f"0x{v:08X}" for k, v in rec.items()},
        "mailbox_dec": rec,
        "metrics": metrics,
    }


def analyze_capture_dir(where: Path, page: bytes, labels: dict[str, int], *, evidence_layer: str = "silicon_board") -> dict:
    a = (where / "mailbox_a.bin").read_bytes()
    b = (where / "mailbox_b.bin").read_bytes()
    startup_page = (where / "startup_page.bin").read_bytes()
    if len(a) != MAILBOX_BYTES or len(b) != MAILBOX_BYTES:
        raise RuntimeError(f"Mailbox dump size mismatch: a={len(a)} b={len(b)} expected={MAILBOX_BYTES}")
    words = struct.unpack(f"<{MAILBOX_WORDS}I", a)
    return analyze_mailbox_words(
        words,
        labels,
        allowed_bases=(0x00000000, 0x00080000, 0x00100000),
        snapshots_match=(a == b),
        startup_page_match=(startup_page == page),
        evidence_layer=evidence_layer,
    )


def run_rtl_sim(
    out_dir: Path,
    sim_name: str,
    rtl_root: Path,
    labels: dict[str, int],
    *,
    sehtag_core: bool,
) -> dict:
    sources = sorted(p for area in ("core", "utils") for p in (rtl_root / area).glob("*.v"))
    if not sources:
        raise RuntimeError(f"No Verilog sources found under {rtl_root}")
    env = {**os.environ, "PATH": str(IVL_DIR) + os.pathsep + os.environ.get("PATH", "")}
    vvp_name = f"{sim_name}.vvp"
    compile_cmd = [
        IVL_DIR / "iverilog.exe",
        "-g2012",
        "-s", "tb_funcptr_cfi",
        "-I", rtl_root / "core",
    ]
    if sehtag_core:
        compile_cmd.append("-DSEHTAG_CORE")
    compile_cmd.extend(["-o", vvp_name, HERE / "tb_funcptr_cfi.sv", *sources])
    run_cmd(compile_cmd, out_dir, f"compile_{sim_name}.log", env=env)

    vvp_cmd = [
        IVL_DIR / "vvp.exe",
        "-n",
        vvp_name,
        f"+ping={labels['cmd_ping']:x}",
        f"+status={labels['cmd_status']:x}",
        f"+hijack={labels['target_hijacked']:x}",
        f"+park={labels['park']:x}",
    ]
    sim_log = run_cmd(vvp_cmd, out_dir, f"sim_{sim_name}.log", env=env)
    if "PASS:" not in sim_log:
        raise RuntimeError(f"RTL simulation {sim_name} missing PASS marker:\n{sim_log}")

    words, final_pc = parse_sim_mailbox(sim_log)
    park_hits_m = re.search(r"^PARK_HITS=(\d+)\s*$", sim_log.replace("\r\n", "\n"), re.M)
    park_hits = int(park_hits_m.group(1)) if park_hits_m else 0
    if final_pc not in (labels["park"], labels["park"] + 4, labels["park"] + 8) or park_hits < 30:
        raise RuntimeError(
            f"{sim_name}: park check failed (FINAL_PC=0x{final_pc:08X}, park=0x{labels['park']:08X}, PARK_HITS={park_hits})"
        )
    layer = "rtl_repo_fanglongrui_sehtag" if sehtag_core else "rtl_tinyriscv_master"
    analysis = analyze_mailbox_words(words, labels, allowed_bases=(0x00000000,), evidence_layer=layer)
    if not analysis["passed"]:
        raise RuntimeError(f"{sim_name}: Python mailbox analysis failed: {analysis['checks']}")
    analysis["final_pc"] = f"0x{final_pc:08X}"
    analysis["park_hits_per_100_cycles"] = park_hits
    analysis["rtl_root"] = str(rtl_root)
    analysis["hardware_cfi_on_jalr_observed"] = False
    return analysis


def build() -> Path:
    run_dir = HERE / "builds" / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    run_dir.mkdir(parents=True, exist_ok=False)
    print(run_dir, flush=True)

    gcc_prefix = str(GCC_DIR / "riscv-none-embed-")
    src_path = HERE / "funcptr_cfi.S"
    run_cmd(
        [
            f"{gcc_prefix}gcc.exe",
            "-march=rv32im",
            "-mabi=ilp32",
            "-nostdlib",
            "-Wl,-Ttext=0,-e,_start,--no-relax",
            src_path,
            "-o",
            "funcptr_cfi.elf",
        ],
        run_dir,
        "build.log",
    )
    run_cmd([f"{gcc_prefix}objcopy.exe", "-O", "binary", "funcptr_cfi.elf", "funcptr_cfi.bin"], run_dir)
    disasm = run_cmd([f"{gcc_prefix}objdump.exe", "-d", "funcptr_cfi.elf"], run_dir, "funcptr_cfi.disasm.log")

    raw_bin = (run_dir / "funcptr_cfi.bin").read_bytes()
    static_info = parse_disassembly(disasm, raw_bin)
    labels = static_info["labels"]

    words = [f"{w:08x}" for (w,) in struct.iter_unpack("<I", raw_bin)]
    words.extend(["00000013"] * (128 - len(words)))
    (run_dir / "firmware.hex").write_text("\n".join(words) + "\n", encoding="ascii")

    sim_tiny = run_rtl_sim(run_dir, "tinyriscv_master", TINYRISCV_RTL, labels, sehtag_core=False)
    sim_sehtag = run_rtl_sim(run_dir, "repo_fanglongrui", SEHTAG_RTL, labels, sehtag_core=True)

    # Cross-check word-for-word consistency between both reference cores (all functional words; cycles compared too)
    functional_mismatches = {}
    cycle_fields = {"cyc_b6a_start", "cyc_b6a_end", "cyc_b6a_delta", "cyc_b6b_start", "cyc_b6b_end", "cyc_b6b_delta"}
    cycle_comparison = {}
    for field in MAILBOX_FIELDS:
        v1 = sim_tiny["mailbox_dec"][field]
        v2 = sim_sehtag["mailbox_dec"][field]
        if field in cycle_fields:
            cycle_comparison[field] = {
                "tinyriscv_master": v1,
                "repo_fanglongrui": v2,
                "equal": v1 == v2,
            }
        elif v1 != v2:
            functional_mismatches[field] = {"tinyriscv_master": f"0x{v1:08X}", "repo_fanglongrui": f"0x{v2:08X}"}
    if functional_mismatches:
        raise RuntimeError(f"Dual-RTL functional mismatch: {functional_mismatches}")

    page = raw_bin.ljust(PAGE_SIZE, b"\xff")
    (run_dir / "candidate_page.bin").write_bytes(page)

    write_json(run_dir / "sim_tinyriscv_master_analysis.json", sim_tiny)
    write_json(run_dir / "sim_repo_fanglongrui_analysis.json", sim_sehtag)

    sehtag_commit = None
    try:
        sehtag_commit = run_cmd(
            ["git", "--no-optional-locks", "-c", f"safe.directory={SEHTAG_REPO.as_posix()}", "-C", SEHTAG_REPO, "rev-parse", "HEAD"],
            run_dir,
        ).strip()
    except Exception:
        sehtag_commit = "unknown"

    manifest = {
        "item": "CY63300_item6_funcptr_cfi",
        "scope": "gate1_offline_only; single-page <=512B; dual-RTL verified; no board access",
        "code_bytes": len(raw_bin),
        "instruction_count": static_info["instruction_count"],
        "page_bytes": len(page),
        "page_sha256": digest(page),
        "binary_sha256": digest(raw_bin),
        "source_sha256": file_hash(src_path),
        "testbench_sha256": file_hash(HERE / "tb_funcptr_cfi.sv"),
        "runner_sha256": file_hash(HERE / "run_funcptr_cfi.py"),
        "cycle_csr": "cycle (0xC00)",
        "cycle_csr_reason": "Both tinyriscv-master and Repo_Fanglongrui implement CSR_CYCLE (0xC00) incrementing every clock; mcycle (0xB00) is unimplemented (reads 0).",
        "forbidden_subword_count": static_info["forbidden_subword_count"],
        "first_instruction_hex": static_info["first_instruction_hex"],
        "labels": labels,
        "auipc_relocation_checks": static_info["auipc_relocation_checks"],
        "rtl_tinyriscv_master": str(TINYRISCV_RTL),
        "rtl_repo_fanglongrui": str(SEHTAG_RTL),
        "rtl_repo_fanglongrui_commit": sehtag_commit,
        "simulation": "PASS",
        "dual_rtl_functional_equal": True,
        "repo_fanglongrui_hw_cfi_on_jalr": False,
        "cycle_comparison": cycle_comparison,
    }
    claim_json(run_dir / "manifest.json", manifest)
    print(
        f"PASS_OFFLINE {len(raw_bin)} bytes ({static_info['instruction_count']} insts), "
        f"page SHA256={manifest['page_sha256']}",
        flush=True,
    )
    print(
        f"CYCLES tinyriscv_master: b6a={sim_tiny['mailbox_dec']['cyc_b6a_delta']} "
        f"b6b={sim_tiny['mailbox_dec']['cyc_b6b_delta']} | "
        f"repo_fanglongrui: b6a={sim_sehtag['mailbox_dec']['cyc_b6a_delta']} "
        f"b6b={sim_sehtag['mailbox_dec']['cyc_b6b_delta']}",
        flush=True,
    )
    return run_dir


def _load_board_scaffold():
    """Lazy-load existing stack_registration_capture_20261124 board scaffold (Gate 2 only)."""
    ecall_dir = str(SCAFFOLD_DIR / "ecall_baseline")
    if ecall_dir not in sys.path:
        sys.path.insert(0, ecall_dir)
    import run_cold_boot as cold
    from board import debug_process_running

    cold.ROOT = HERE / "board_runs"
    return cold, debug_process_running


def require_probe_idle() -> None:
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
    if processes:
        raise RuntimeError(f"Active debug process(es) detected: {processes}")


def verified_build(build_dir: Path) -> tuple[bytes, dict[str, int], dict]:
    build_dir = build_dir.resolve()
    if build_dir.parent != (HERE / "builds").resolve():
        raise RuntimeError("Use a reviewed build under this experiment's builds/ directory")
    manifest = json.loads((build_dir / "manifest.json").read_text(encoding="utf-8"))
    page = (build_dir / "candidate_page.bin").read_bytes()
    if (
        manifest.get("simulation") != "PASS"
        or manifest.get("page_sha256") != digest(page)
        or manifest.get("source_sha256") != file_hash(HERE / "funcptr_cfi.S")
        or manifest.get("testbench_sha256") != file_hash(HERE / "tb_funcptr_cfi.sv")
        or len(page) != PAGE_SIZE
    ):
        raise RuntimeError("Build evidence or candidate image changed since offline verification")
    return page, manifest["labels"], manifest


def sample_cold_boot(cold, debug_process_running, run: Path, page: bytes, labels: dict[str, int], stage: str = "cold") -> dict:
    require_probe_idle()
    if debug_process_running():
        raise RuntimeError("Stop other debug clients before sampling the target mailbox")
    if not (run / "program_verified.json").is_file() or not (run / "restore_pending.json").is_file():
        raise RuntimeError("No verified unrestored item6 image in this run")
    where = run / stage
    if where.exists():
        raise RuntimeError(f"Capture stage `{stage}` already attempted")
    cold.board.run_ocd(
        where,
        f"""
    dump_image "@OUT@/mailbox_a.bin" 0x{MAILBOX_ADDR:08X} {MAILBOX_BYTES}
    dump_image "@OUT@/mailbox_b.bin" 0x{MAILBOX_ADDR:08X} {MAILBOX_BYTES}
    dump_image "@OUT@/startup_page.bin" 0 {PAGE_SIZE}
    echo "Q_DONE"
""",
    )
    analysis = analyze_capture_dir(where, page, labels, evidence_layer="cy63300_silicon_cold_boot")
    claim_json(where / "result.json", analysis)
    claim_json(where / "metrics.json", analysis["metrics"])
    print(json.dumps({"status": analysis["status"], "runtime_entry": analysis["runtime_entry"], "checks": analysis["checks"]}, indent=2), flush=True)
    if not analysis["passed"]:
        raise RuntimeError("CY63300 silicon mailbox failed verification checks")
    return analysis


def main() -> None:
    parser = argparse.ArgumentParser(description="CY63300 Item 6 (Function Pointer / Indirect Jump CFI) runner")
    parser.add_argument("action", choices=("build", "preflight", "program", "cold", "restore"))
    parser.add_argument("build_dir", type=Path, nargs="?")
    parser.add_argument("run", type=Path, nargs="?")
    args = parser.parse_args()

    if args.action == "build":
        build()
        return

    if args.build_dir is None:
        parser.error("pass the verified build directory")
    page, labels, _manifest = verified_build(args.build_dir)
    cold, debug_process_running = _load_board_scaffold()

    if args.action == "preflight":
        require_probe_idle()
        cold.preflight(page)
        return

    if args.run is None:
        parser.error("pass the board run directory")
    run, image, tcl, original = cold.existing_run(args.run, page)
    if args.action == "program":
        require_probe_idle()
        cold.program(run, image, tcl, original, page)
    elif args.action == "cold":
        sample_cold_boot(cold, debug_process_running, run, page, labels, stage="cold")
    elif args.action == "restore":
        require_probe_idle()
        cold.restore(run, tcl, original, image)


if __name__ == "__main__":
    main()
