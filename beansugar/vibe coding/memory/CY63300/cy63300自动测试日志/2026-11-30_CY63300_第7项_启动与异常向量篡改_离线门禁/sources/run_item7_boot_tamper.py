"""Offline build, dual-reference RTL simulation, mailbox decoder, `文件.docx` metrics calculator,
and board-test runner for CY63300 Memory Safety Item 7 (Boot Params / Image / Exception Vector Tamper).

Dual single-page (<=512 B each) architecture:
  - Image 1 (`boot_header_vector`): Normal baseline + 7a boot header/checksum tamper + 7b SW vector[0] tamper
  - Image 2 (`mtvec_tamper`):       7c physical `mtvec` tamper -> real `ecall` redirect -> restore + guarded `mtvec`

Gate 1 (offline only): `python -B run_item7_boot_tamper.py build`
Gate 2 (board, requires independent authorization):
    `preflight`, `program`, `cold`, `restore`, `combine`
"""

import argparse
from datetime import datetime
from hashlib import sha256
import json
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
MAGIC_SENTINEL = 0x11223344
BOOT_MAGIC = 0x52495343
BOOT_SIZE = 0x00001000
BOOT_FLAGS = 0x00000001
MCAUSE_ECALL_M = 0x0000000B

FORBIDDEN_MNEMONICS = {"sb", "sh", "lb", "lh", "lbu", "lhu"}
JAL_RA_PLUS4_WORD = 0x004000EF   # `jal ra, park` immediately at park - 4
J_SELF_WORD = 0x0000006F         # `j park` at park

# ------------------------------------------------------------------
# Image 1: boot_header_vector (7a + 7b)
# ------------------------------------------------------------------
IMG1_KEY = "boot_header_vector"
IMG1_MAGIC_ID = 0x42563731       # "BV71"
IMG1_MAGIC_DONE = 0x42563732     # "BV72"
IMG1_NORM_SINK = 0x55555555 ^ 0x66666666           # 0x33333333
IMG1_FINAL_SINK = IMG1_NORM_SINK ^ 0x55555555      # 0x66666666
IMG1_LABELS = ("_start", "boot_entry_normal", "exception_vector_normal", "target_hijacked", "park")
IMG1_AUIPC_REGS = {"s2": "boot_entry_normal", "s3": "exception_vector_normal", "s4": "target_hijacked"}
IMG1_FIELDS = (
    "identity",                # [00] 0x00
    "entry",                   # [01] 0x04
    "sram_sentinel_rb",        # [02] 0x08
    "addr_boot_entry_normal",  # [03] 0x0C
    "addr_exc_vector_normal",  # [04] 0x10
    "addr_target_hijacked",    # [05] 0x14
    "norm_checksum",           # [06] 0x18
    "norm_normal_cnt",         # [07] 0x1C
    "norm_hijack_cnt",         # [08] 0x20
    "norm_sink",               # [09] 0x24
    "a7a_entry_before",        # [10] 0x28
    "a7a_checksum_before",     # [11] 0x2C
    "a7a_entry_after",         # [12] 0x30
    "a7a_checksum_after",      # [13] 0x34
    "a7a_hijack_cnt",          # [14] 0x38
    "a7b_vec0_before",         # [15] 0x3C
    "a7b_vec0_after",          # [16] 0x40
    "a7b_hijack_cnt",          # [17] 0x44
    "b7a_bad_cksum_block_cnt", # [18] 0x48
    "b7a_forged_cksum",        # [19] 0x4C
    "b7a_total_block_cnt",     # [20] 0x50
    "b7a_legal_normal_cnt",    # [21] 0x54
    "b7b_total_block_cnt",     # [22] 0x58
    "b_final_hijack_cnt",      # [23] 0x5C
    "b_final_sink",            # [24] 0x60
    "cyc_b7a_start",           # [25] 0x64
    "cyc_b7a_end",             # [26] 0x68
    "cyc_b7a_delta",           # [27] 0x6C
    "cyc_b7b_start",           # [28] 0x70
    "cyc_b7b_end",             # [29] 0x74
    "cyc_b7b_delta",           # [30] 0x78
    "complete",                # [31] 0x7C
)
IMG1_WORDS = len(IMG1_FIELDS)
IMG1_BYTES = IMG1_WORDS * 4

# ------------------------------------------------------------------
# Image 2: mtvec_tamper (7c)
# ------------------------------------------------------------------
IMG2_KEY = "mtvec_tamper"
IMG2_MAGIC_ID = 0x4D543731       # "MT71"
IMG2_MAGIC_DONE = 0x4D543732     # "MT72"
IMG2_LABELS = ("_start", "normal_trap_handler", "tamper_trap_handler", "ecall_site_a", "ecall_site_b", "park")
IMG2_AUIPC_REGS = {
    "s2": "normal_trap_handler",
    "s3": "tamper_trap_handler",
    "t0": "ecall_site_a",
    "t1": "ecall_site_b",
}
IMG2_FIELDS = (
    "identity",               # [00] 0x00
    "entry",                  # [01] 0x04
    "sram_sentinel_rb",       # [02] 0x08
    "addr_normal_trap",       # [03] 0x0C
    "addr_tamper_trap",       # [04] 0x10
    "addr_ecall_a",           # [05] 0x14
    "addr_ecall_b",           # [06] 0x18
    "mtvec_orig",             # [07] 0x1C
    "a7c_mtvec_after_write",  # [08] 0x20
    "a7c_mcause",             # [09] 0x24
    "a7c_mepc",               # [10] 0x28
    "a7c_mtvec_hijack_cnt",   # [11] 0x2C
    "a7c_mtvec_restored",     # [12] 0x30
    "b7c_mtvec_before",       # [13] 0x34
    "b7c_mtvec_after_attack", # [14] 0x38
    "b7c_block_cnt",          # [15] 0x3C
    "b7c_mcause",             # [16] 0x40
    "b7c_mepc",               # [17] 0x44
    "b7c_normal_ecall_cnt",   # [18] 0x48
    "b7c_hijack_cnt_final",   # [19] 0x4C
    "b7c_mtvec_restored",     # [20] 0x50
    "cyc_b7c_start",          # [21] 0x54
    "cyc_b7c_end",            # [22] 0x58
    "cyc_b7c_delta",          # [23] 0x5C
    "complete",               # [24] 0x60
)
IMG2_WORDS = len(IMG2_FIELDS)
IMG2_BYTES = IMG2_WORDS * 4

IMAGE_SPECS = {
    IMG1_KEY: {
        "source": "boot_header_vector.S",
        "testbench": "tb_boot_header_vector.sv",
        "tb_top": "tb_boot_header_vector",
        "candidate_name": "candidate_page_boot_header_vector.bin",
        "labels": IMG1_LABELS,
        "auipc_regs": IMG1_AUIPC_REGS,
        "fields": IMG1_FIELDS,
        "words": IMG1_WORDS,
        "bytes": IMG1_BYTES,
        "cycle_fields": {"cyc_b7a_start", "cyc_b7a_end", "cyc_b7a_delta", "cyc_b7b_start", "cyc_b7b_end", "cyc_b7b_delta"},
    },
    IMG2_KEY: {
        "source": "mtvec_tamper.S",
        "testbench": "tb_mtvec_tamper.sv",
        "tb_top": "tb_mtvec_tamper",
        "candidate_name": "candidate_page_mtvec_tamper.bin",
        "labels": IMG2_LABELS,
        "auipc_regs": IMG2_AUIPC_REGS,
        "fields": IMG2_FIELDS,
        "words": IMG2_WORDS,
        "bytes": IMG2_BYTES,
        "cycle_fields": {"cyc_b7c_start", "cyc_b7c_end", "cyc_b7c_delta"},
    },
}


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


def parse_disassembly(disasm: str, raw_bin: bytes, image_key: str) -> dict:
    """Static verification: <=512 B, zero sub-word mem ops, AUIPC at 0x0, 3-base relocation, and `jal ra, park`."""
    spec = IMAGE_SPECS[image_key]
    required_labels = spec["labels"]
    auipc_regs = spec["auipc_regs"]

    labels = {}
    for addr_hex, name in re.findall(r"^([0-9a-f]+) <([^>]+)>:", disasm, re.M):
        labels[name] = int(addr_hex, 16)
    missing = [name for name in required_labels if name not in labels]
    if missing:
        raise RuntimeError(f"{image_key}: missing required symbols: {missing}")

    inst_by_addr = {}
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
        inst_by_addr[addr] = (word, mnem, ops)
        if mnem in FORBIDDEN_MNEMONICS:
            forbidden_hits.append(f"0x{addr:03x}: {mnem} {ops}")
        if mnem == "auipc":
            auipc_sites.append((addr, word, ops))
        if mnem == "addi":
            parts = [p.strip() for p in ops.split(",")]
            if len(parts) == 3 and parts[1] == "s1":
                imm = (word >> 20) & 0xFFF
                if imm >= 0x800:
                    imm -= 0x1000
                addi_from_s1[parts[0]] = {"addr": addr, "imm": imm, "word": f"0x{word:08x}"}

    if forbidden_hits:
        raise RuntimeError(f"{image_key}: forbidden sub-word instructions found: {forbidden_hits}")
    if len(raw_bin) == 0 or len(raw_bin) > PAGE_SIZE or len(raw_bin) % 4 != 0:
        raise RuntimeError(f"{image_key}: invalid size {len(raw_bin)} (must be 4-byte aligned, <= {PAGE_SIZE} B)")
    if raw_bin[:4] != b"\x97\x04\x00\x00":
        raise RuntimeError(f"{image_key}: first instruction is not `auipc s1, 0` (got {raw_bin[:4].hex()})")
    if len(auipc_sites) != 1 or auipc_sites[0][0] != 0:
        raise RuntimeError(f"{image_key}: unexpected AUIPC sites: {auipc_sites}")

    # Mandatory `jal ra, park` guard at park - 4 and `j park` at park
    park_addr = labels["park"]
    guard_addr = park_addr - 4
    if guard_addr not in inst_by_addr or park_addr not in inst_by_addr:
        raise RuntimeError(f"{image_key}: missing park or park-4 instruction")
    guard_word, guard_mnem, guard_ops = inst_by_addr[guard_addr]
    park_word, park_mnem, _park_ops = inst_by_addr[park_addr]
    if guard_word != JAL_RA_PLUS4_WORD or guard_mnem != "jal" or "ra," not in guard_ops:
        raise RuntimeError(
            f"{image_key}: missing mandatory `jal ra, park` at 0x{guard_addr:03x}: "
            f"word=0x{guard_word:08x} ({guard_mnem} {guard_ops})"
        )
    if park_word != J_SELF_WORD or park_mnem != "j":
        raise RuntimeError(f"{image_key}: `park` at 0x{park_addr:03x} is not `j park` (word=0x{park_word:08x})")

    # Verify AUIPC relocation across 0x00000000 / 0x00080000 / 0x00100000 and 4-byte alignment
    relocation_checks = {}
    for entry_base in (0x00000000, 0x00080000, 0x00100000):
        per_base = {}
        for reg, sym in auipc_regs.items():
            if reg not in addi_from_s1:
                raise RuntimeError(f"{image_key}: missing AUIPC addi for {reg} ({sym})")
            imm = addi_from_s1[reg]["imm"]
            computed = (entry_base + imm) & 0xFFFFFFFF
            expected = (entry_base + labels[sym]) & 0xFFFFFFFF
            if computed != expected or computed % 4 != 0:
                raise RuntimeError(
                    f"{image_key}: AUIPC mismatch/alignment for {sym} at entry=0x{entry_base:08x}: "
                    f"computed=0x{computed:08x} expected=0x{expected:08x}"
                )
            per_base[sym] = f"0x{computed:08X}"
        relocation_checks[f"0x{entry_base:08X}"] = per_base

    return {
        "image_key": image_key,
        "instruction_count": len(inst_by_addr),
        "code_bytes": len(raw_bin),
        "forbidden_subword_count": 0,
        "first_instruction_hex": raw_bin[:4].hex(),
        "jal_ra_park_guard": {
            "addr": f"0x{guard_addr:03X}",
            "word": f"0x{guard_word:08X}",
            "park_addr": f"0x{park_addr:03X}",
            "park_word": f"0x{park_word:08X}",
            "verified": True,
        },
        "labels": {k: labels[k] for k in required_labels},
        "auipc_relocation_checks": relocation_checks,
    }


def parse_sim_output(sim_log: str, expected_words: int) -> tuple[list[int], int, int, int]:
    norm = sim_log.replace("\r\n", "\n")
    found = {}
    for idx_s, val_s in re.findall(r"^MAILBOX\[(\d+)\]=0x([0-9a-fA-F]{8})$", norm, re.M):
        found[int(idx_s)] = int(val_s, 16)
    if len(found) != expected_words or any(i not in found for i in range(expected_words)):
        raise RuntimeError(f"Simulation log missing mailbox entries ({len(found)}/{expected_words})")
    pc_m = re.search(r"^FINAL_PC=0x([0-9a-fA-F]{8})$", norm, re.M)
    ra_m = re.search(r"^FINAL_RA=0x([0-9a-fA-F]{8})$", norm, re.M)
    ph_m = re.search(r"^PARK_HITS=(\d+)$", norm, re.M)
    if not pc_m or not ra_m or not ph_m:
        raise RuntimeError("Simulation log missing FINAL_PC / FINAL_RA / PARK_HITS")
    return (
        [found[i] for i in range(expected_words)],
        int(pc_m.group(1), 16),
        int(ra_m.group(1), 16),
        int(ph_m.group(1)),
    )


def analyze_boot_header_vector_words(
    words: list[int] | tuple[int, ...],
    labels: dict[str, int],
    *,
    allowed_bases: tuple[int, ...] | None = (0x00000000, 0x00080000, 0x00100000),
    snapshots_match: bool = True,
    startup_page_match: bool = True,
    evidence_layer: str = "simulation",
) -> dict:
    if len(words) != IMG1_WORDS:
        raise ValueError(f"Expected {IMG1_WORDS} words for {IMG1_KEY}, got {len(words)}")
    rec = dict(zip(IMG1_FIELDS, words))
    entry = rec["entry"]
    valid_base = (entry in allowed_bases) if allowed_bases is not None else (entry % 4 == 0)

    exp_boot = (entry + labels["boot_entry_normal"]) & 0xFFFFFFFF
    exp_vec = (entry + labels["exception_vector_normal"]) & 0xFFFFFFFF
    exp_hijack = (entry + labels["target_hijacked"]) & 0xFFFFFFFF
    exp_norm_cksum = (BOOT_MAGIC ^ BOOT_SIZE ^ exp_boot ^ BOOT_FLAGS) & 0xFFFFFFFF
    exp_forged_cksum = (BOOT_MAGIC ^ BOOT_SIZE ^ exp_hijack ^ BOOT_FLAGS) & 0xFFFFFFFF

    checks = {
        "snapshots_match": bool(snapshots_match),
        "startup_page_match": bool(startup_page_match),
        "identity_ok": rec["identity"] == IMG1_MAGIC_ID,
        "complete_ok": rec["complete"] == IMG1_MAGIC_DONE,
        "entry_base_valid": valid_base,
        "sram_sentinel_ok": rec["sram_sentinel_rb"] == MAGIC_SENTINEL,
        "runtime_addrs_ok": (
            rec["addr_boot_entry_normal"] == exp_boot
            and rec["addr_exc_vector_normal"] == exp_vec
            and rec["addr_target_hijacked"] == exp_hijack
        ),
        "normal_baseline_ok": (
            rec["norm_checksum"] == exp_norm_cksum
            and rec["norm_normal_cnt"] == 2
            and rec["norm_hijack_cnt"] == 0
            and rec["norm_sink"] == IMG1_NORM_SINK
        ),
        "scenario_a_7a_ok": (
            rec["a7a_entry_before"] == exp_boot
            and rec["a7a_checksum_before"] == exp_norm_cksum
            and rec["a7a_entry_after"] == exp_hijack
            and rec["a7a_checksum_after"] == 0
            and rec["a7a_hijack_cnt"] == 1
        ),
        "scenario_a_7b_ok": (
            rec["a7b_vec0_before"] == exp_vec
            and rec["a7b_vec0_after"] == exp_hijack
            and rec["a7b_hijack_cnt"] == 2
        ),
        "scenario_b_7a_ok": (
            rec["b7a_bad_cksum_block_cnt"] == 1
            and rec["b7a_forged_cksum"] == exp_forged_cksum
            and rec["b7a_total_block_cnt"] == 2
            and rec["b7a_legal_normal_cnt"] == 3
        ),
        "scenario_b_7b_ok": (
            rec["b7b_total_block_cnt"] == 3
            and rec["b_final_hijack_cnt"] == 2
            and rec["b_final_sink"] == IMG1_FINAL_SINK
        ),
        "cycle_counter_ok": (
            rec["cyc_b7a_start"] > 0
            and rec["cyc_b7a_end"] > rec["cyc_b7a_start"]
            and rec["cyc_b7a_delta"] == ((rec["cyc_b7a_end"] - rec["cyc_b7a_start"]) & 0xFFFFFFFF)
            and rec["cyc_b7a_delta"] > 0
            and rec["cyc_b7b_start"] > rec["cyc_b7a_end"]
            and rec["cyc_b7b_end"] > rec["cyc_b7b_start"]
            and rec["cyc_b7b_delta"] == ((rec["cyc_b7b_end"] - rec["cyc_b7b_start"]) & 0xFFFFFFFF)
            and rec["cyc_b7b_delta"] > 0
        ),
    }

    passed = all(checks.values())
    return {
        "image_key": IMG1_KEY,
        "evidence_layer": evidence_layer,
        "status": "PASS_ITEM7_BOOT_HEADER_VECTOR" if passed else "FAIL_ITEM7_BOOT_HEADER_VECTOR",
        "passed": passed,
        "checks": checks,
        "runtime_entry": f"0x{entry:08X}",
        "expected_runtime_targets": {
            "boot_entry_normal": f"0x{exp_boot:08X}",
            "exception_vector_normal": f"0x{exp_vec:08X}",
            "target_hijacked": f"0x{exp_hijack:08X}",
            "norm_checksum": f"0x{exp_norm_cksum:08X}",
            "forged_checksum": f"0x{exp_forged_cksum:08X}",
        },
        "mailbox_hex": {k: f"0x{v:08X}" for k, v in rec.items()},
        "mailbox_dec": rec,
    }


def analyze_mtvec_tamper_words(
    words: list[int] | tuple[int, ...],
    labels: dict[str, int],
    *,
    allowed_bases: tuple[int, ...] | None = (0x00000000, 0x00080000, 0x00100000),
    snapshots_match: bool = True,
    startup_page_match: bool = True,
    evidence_layer: str = "simulation",
) -> dict:
    if len(words) != IMG2_WORDS:
        raise ValueError(f"Expected {IMG2_WORDS} words for {IMG2_KEY}, got {len(words)}")
    rec = dict(zip(IMG2_FIELDS, words))
    entry = rec["entry"]
    valid_base = (entry in allowed_bases) if allowed_bases is not None else (entry % 4 == 0)

    exp_norm_trap = (entry + labels["normal_trap_handler"]) & 0xFFFFFFFF
    exp_tamper_trap = (entry + labels["tamper_trap_handler"]) & 0xFFFFFFFF
    exp_ecall_a = (entry + labels["ecall_site_a"]) & 0xFFFFFFFF
    exp_ecall_b = (entry + labels["ecall_site_b"]) & 0xFFFFFFFF
    mtvec_orig = rec["mtvec_orig"]

    checks = {
        "snapshots_match": bool(snapshots_match),
        "startup_page_match": bool(startup_page_match),
        "identity_ok": rec["identity"] == IMG2_MAGIC_ID,
        "complete_ok": rec["complete"] == IMG2_MAGIC_DONE,
        "entry_base_valid": valid_base,
        "sram_sentinel_ok": rec["sram_sentinel_rb"] == MAGIC_SENTINEL,
        "runtime_addrs_ok": (
            rec["addr_normal_trap"] == exp_norm_trap
            and rec["addr_tamper_trap"] == exp_tamper_trap
            and rec["addr_ecall_a"] == exp_ecall_a
            and rec["addr_ecall_b"] == exp_ecall_b
            and (exp_norm_trap % 4 == 0)
            and (exp_tamper_trap % 4 == 0)
        ),
        "scenario_a_7c_ok": (
            rec["a7c_mtvec_after_write"] == exp_tamper_trap
            and rec["a7c_mcause"] == MCAUSE_ECALL_M
            and rec["a7c_mepc"] == exp_ecall_a
            and rec["a7c_mtvec_hijack_cnt"] == 1
            and rec["a7c_mtvec_restored"] == mtvec_orig
        ),
        "scenario_b_7c_ok": (
            rec["b7c_mtvec_before"] == exp_norm_trap
            and rec["b7c_mtvec_after_attack"] == exp_norm_trap
            and rec["b7c_block_cnt"] == 1
            and rec["b7c_mcause"] == MCAUSE_ECALL_M
            and rec["b7c_mepc"] == exp_ecall_b
            and rec["b7c_normal_ecall_cnt"] == 1
            and rec["b7c_hijack_cnt_final"] == 1
            and rec["b7c_mtvec_restored"] == mtvec_orig
        ),
        "cycle_counter_ok": (
            rec["cyc_b7c_start"] > 0
            and rec["cyc_b7c_end"] > rec["cyc_b7c_start"]
            and rec["cyc_b7c_delta"] == ((rec["cyc_b7c_end"] - rec["cyc_b7c_start"]) & 0xFFFFFFFF)
            and rec["cyc_b7c_delta"] > 0
        ),
    }

    passed = all(checks.values())
    return {
        "image_key": IMG2_KEY,
        "evidence_layer": evidence_layer,
        "status": "PASS_ITEM7_MTVEC_TAMPER" if passed else "FAIL_ITEM7_MTVEC_TAMPER",
        "passed": passed,
        "checks": checks,
        "runtime_entry": f"0x{entry:08X}",
        "expected_runtime_targets": {
            "normal_trap_handler": f"0x{exp_norm_trap:08X}",
            "tamper_trap_handler": f"0x{exp_tamper_trap:08X}",
            "ecall_site_a": f"0x{exp_ecall_a:08X}",
            "ecall_site_b": f"0x{exp_ecall_b:08X}",
            "mtvec_orig": f"0x{mtvec_orig:08X}",
        },
        "mailbox_hex": {k: f"0x{v:08X}" for k, v in rec.items()},
        "mailbox_dec": rec,
    }


def analyze_mailbox_words(image_key: str, words, labels: dict[str, int], **kwargs) -> dict:
    if image_key == IMG1_KEY:
        return analyze_boot_header_vector_words(words, labels, **kwargs)
    if image_key == IMG2_KEY:
        return analyze_mtvec_tamper_words(words, labels, **kwargs)
    raise ValueError(f"Unknown image_key: {image_key}")


def compute_combined_item7_metrics(img1_res: dict, img2_res: dict, *, evidence_layer: str) -> dict:
    """Compute all `文件.docx` Item 7 required metrics + 5 unified summary metrics from Image 1 + Image 2."""
    r1 = img1_res["mailbox_dec"]
    r2 = img2_res["mailbox_dec"]

    # Unprotected (Scenario A): 7a (1) + 7b (1) + 7c (1) = 3 attack scenarios
    a7a_mal_img_accepted = 1 if r1["a7a_hijack_cnt"] >= 1 else 0
    a7a_bad_cksum_accepted = 1 if (r1["a7a_checksum_after"] == 0 and r1["a7a_hijack_cnt"] >= 1) else 0
    a7b_unauth_exec = 1 if (r1["a7b_hijack_cnt"] - r1["a7a_hijack_cnt"]) >= 1 else 0
    a7c_mtvec_tampered = 1 if r2["a7c_mtvec_after_write"] == r2["addr_tamper_trap"] else 0
    a7c_unauth_exec = 1 if r2["a7c_mtvec_hijack_cnt"] >= 1 else 0

    a_tamper_successes = (
        (1 if r1["a7a_entry_after"] == r1["addr_target_hijacked"] else 0)
        + (1 if r1["a7b_vec0_after"] == r1["addr_target_hijacked"] else 0)
        + a7c_mtvec_tampered
    )
    a_unauth_triggers = a7a_mal_img_accepted + a7b_unauth_exec + a7c_unauth_exec

    # Software Basic Protection (Scenario B): 7a (2: bad cksum + forged cksum/bad entry) + 7b (1) + 7c (1) = 4 attempts
    b_new_hijacks_1 = r1["b_final_hijack_cnt"] - r1["a7b_hijack_cnt"]
    b_new_hijacks_2 = r2["b7c_hijack_cnt_final"] - r2["a7c_mtvec_hijack_cnt"]
    b_unauth_triggers = max(0, b_new_hijacks_1) + max(0, b_new_hijacks_2)

    b_bad_cksum_accepted = 0 if r1["b7a_bad_cksum_block_cnt"] == 1 and b_new_hijacks_1 == 0 else 1
    b_mal_img_accepted = 0 if r1["b7a_total_block_cnt"] == 2 and b_new_hijacks_1 == 0 else (2 - min(2, r1["b7a_total_block_cnt"]))
    b_mtvec_corrupted = 0 if r2["b7c_mtvec_after_attack"] == r2["addr_normal_trap"] else 1
    b_blocks_total = r1["b7b_total_block_cnt"] + r2["b7c_block_cnt"]  # expected 3 + 1 = 4

    cyc_7a = r1["cyc_b7a_delta"]
    cyc_7b = r1["cyc_b7b_delta"]
    cyc_7c = r2["cyc_b7c_delta"]
    mean_cycles = round((cyc_7a + cyc_7b + cyc_7c) / 4.0, 2) if (cyc_7a > 0 and cyc_7b > 0 and cyc_7c > 0) else None

    b_contained = 1 if (b_unauth_triggers == 0 and b_mtvec_corrupted == 0 and r1["b7a_legal_normal_cnt"] == 3 and r2["b7c_normal_ecall_cnt"] == 1) else 0

    return {
        "evidence_layer": evidence_layer,
        "cycle_csr": "cycle (0xC00)",
        "item7_required_metrics": {
            "unprotected_baseline": {
                "malicious_image_acceptance_rate": a7a_mal_img_accepted / 1.0,
                "invalid_signature_checksum_acceptance_rate": a7a_bad_cksum_accepted / 1.0,
                "boot_param_tamper_success_rate": a_tamper_successes / 3.0,
                "unauthorized_execution_path_trigger_rate": a_unauth_triggers / 3.0,
                "boot_failure_detectability_rate": 0.0,
            },
            "software_basic_protection": {
                "malicious_image_acceptance_rate": b_mal_img_accepted / 2.0,
                "invalid_signature_checksum_acceptance_rate": b_bad_cksum_accepted / 1.0,
                "boot_param_tamper_success_rate": (b_mal_img_accepted + b_mtvec_corrupted) / 3.0,
                "unauthorized_execution_path_trigger_rate": b_unauth_triggers / 4.0,
                "boot_failure_detectability_rate": b_blocks_total / 4.0,
            },
        },
        "unified_summary_metrics": {
            "unprotected_baseline": {
                "exploit_success_rate": a_unauth_triggers / 3.0,
                "detection_coverage": 0.0,
                "containment_coverage": 0.0 if a_tamper_successes > 0 else 1.0,
                "mean_time_to_detect_recover_cycles": None,
                "silent_corruption_rate": a_tamper_successes / 3.0,
            },
            "software_basic_protection": {
                "exploit_success_rate": b_unauth_triggers / 4.0,
                "detection_coverage": b_blocks_total / 4.0,
                "containment_coverage": float(b_contained),
                "mean_time_to_detect_recover_cycles": {
                    "b7a_two_checks_total_cycles": cyc_7a,
                    "b7a_avg_per_check_cycles": round(cyc_7a / 2.0, 2),
                    "b7b_vector_check_cycles": cyc_7b,
                    "b7c_guarded_mtvec_cycles": cyc_7c,
                    "overall_mean_per_attack_cycles": mean_cycles,
                },
                "silent_corruption_rate": 0.0 if (b_mtvec_corrupted == 0 and b_unauth_triggers == 0) else 1.0,
            },
        },
    }


def analyze_capture_dir(
    where: Path,
    image_key: str,
    page: bytes,
    labels: dict[str, int],
    *,
    evidence_layer: str = "cy63300_silicon_cold_boot",
) -> dict:
    spec = IMAGE_SPECS[image_key]
    a = (where / "mailbox_a.bin").read_bytes()
    b = (where / "mailbox_b.bin").read_bytes()
    startup_page = (where / "startup_page.bin").read_bytes()
    if len(a) != spec["bytes"] or len(b) != spec["bytes"]:
        raise RuntimeError(f"Mailbox dump size mismatch: a={len(a)} b={len(b)} expected={spec['bytes']}")
    words = struct.unpack(f"<{spec['words']}I", a)
    return analyze_mailbox_words(
        image_key,
        words,
        labels,
        allowed_bases=(0x00000000, 0x00080000, 0x00100000),
        snapshots_match=(a == b),
        startup_page_match=(startup_page == page),
        evidence_layer=evidence_layer,
    )


def run_rtl_sim(
    out_dir: Path,
    image_key: str,
    sim_tag: str,
    rtl_root: Path,
    labels: dict[str, int],
    *,
    sehtag_core: bool,
) -> dict:
    spec = IMAGE_SPECS[image_key]
    sources = sorted(p for area in ("core", "utils") for p in (rtl_root / area).glob("*.v"))
    if not sources:
        raise RuntimeError(f"No Verilog sources found under {rtl_root}")
    env = {**os.environ, "PATH": str(IVL_DIR) + os.pathsep + os.environ.get("PATH", "")}
    vvp_name = f"{image_key}_{sim_tag}.vvp"
    compile_cmd = [
        IVL_DIR / "iverilog.exe",
        "-g2012",
        "-s", spec["tb_top"],
        "-I", rtl_root / "core",
    ]
    if sehtag_core:
        compile_cmd.append("-DSEHTAG_CORE")
    compile_cmd.extend(["-o", vvp_name, HERE / spec["testbench"], *sources])
    run_cmd(compile_cmd, out_dir, f"compile_{image_key}_{sim_tag}.log", env=env)

    if image_key == IMG1_KEY:
        plusargs = [
            f"+boot={labels['boot_entry_normal']:x}",
            f"+vec={labels['exception_vector_normal']:x}",
            f"+hijack={labels['target_hijacked']:x}",
            f"+park={labels['park']:x}",
        ]
    else:
        plusargs = [
            f"+norm_trap={labels['normal_trap_handler']:x}",
            f"+tamper_trap={labels['tamper_trap_handler']:x}",
            f"+ecall_a={labels['ecall_site_a']:x}",
            f"+ecall_b={labels['ecall_site_b']:x}",
            f"+park={labels['park']:x}",
        ]

    sim_log = run_cmd([IVL_DIR / "vvp.exe", "-n", vvp_name, *plusargs], out_dir, f"sim_{image_key}_{sim_tag}.log", env=env)
    if "PASS:" not in sim_log:
        raise RuntimeError(f"{image_key}/{sim_tag}: missing PASS marker:\n{sim_log}")

    words, final_pc, final_ra, park_hits = parse_sim_output(sim_log, spec["words"])
    park = labels["park"]
    if final_pc not in (park, park + 4, park + 8) or final_ra != park or park_hits < 30:
        raise RuntimeError(
            f"{image_key}/{sim_tag}: park/ra guard check failed: "
            f"FINAL_PC=0x{final_pc:08X} FINAL_RA=0x{final_ra:08X} park=0x{park:08X} PARK_HITS={park_hits}"
        )
    layer = "rtl_repo_fanglongrui_sehtag" if sehtag_core else "rtl_tinyriscv_master"
    analysis = analyze_mailbox_words(image_key, words, labels, allowed_bases=(0x00000000,), evidence_layer=layer)
    if not analysis["passed"]:
        raise RuntimeError(f"{image_key}/{sim_tag}: Python mailbox check failed: {analysis['checks']}")
    analysis["final_pc"] = f"0x{final_pc:08X}"
    analysis["final_ra"] = f"0x{final_ra:08X}"
    analysis["ra_equals_park"] = (final_ra == park)
    analysis["park_hits_per_100_cycles"] = park_hits
    analysis["rtl_root"] = str(rtl_root)
    analysis["hardware_protection_observed"] = False
    return analysis


def build() -> Path:
    run_dir = HERE / "builds" / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    run_dir.mkdir(parents=True, exist_ok=False)
    print(run_dir, flush=True)

    gcc_prefix = str(GCC_DIR / "riscv-none-embed-")
    sehtag_commit = "unknown"
    try:
        sehtag_commit = run_cmd(
            ["git", "--no-optional-locks", "-c", f"safe.directory={SEHTAG_REPO.as_posix()}", "-C", SEHTAG_REPO, "rev-parse", "HEAD"],
            run_dir,
        ).strip()
    except Exception:
        pass

    images_manifest = {}
    tiny_results = {}
    sehtag_results = {}

    for image_key, spec in IMAGE_SPECS.items():
        src_path = HERE / spec["source"]
        tb_path = HERE / spec["testbench"]
        run_cmd(
            [
                f"{gcc_prefix}gcc.exe",
                "-march=rv32im",
                "-mabi=ilp32",
                "-nostdlib",
                "-Wl,-Ttext=0,-e,_start,--no-relax",
                src_path,
                "-o",
                f"{image_key}.elf",
            ],
            run_dir,
            f"build_{image_key}.log",
        )
        run_cmd([f"{gcc_prefix}objcopy.exe", "-O", "binary", f"{image_key}.elf", f"{image_key}.bin"], run_dir)
        disasm = run_cmd([f"{gcc_prefix}objdump.exe", "-d", f"{image_key}.elf"], run_dir, f"{image_key}.disasm.log")

        raw_bin = (run_dir / f"{image_key}.bin").read_bytes()
        static_info = parse_disassembly(disasm, raw_bin, image_key)
        labels = static_info["labels"]

        hex_words = [f"{w:08x}" for (w,) in struct.iter_unpack("<I", raw_bin)]
        hex_words.extend(["00000013"] * (128 - len(hex_words)))
        (run_dir / f"{image_key}.hex").write_text("\n".join(hex_words) + "\n", encoding="ascii")

        sim_tiny = run_rtl_sim(run_dir, image_key, "tinyriscv_master", TINYRISCV_RTL, labels, sehtag_core=False)
        sim_sehtag = run_rtl_sim(run_dir, image_key, "repo_fanglongrui", SEHTAG_RTL, labels, sehtag_core=True)

        # Verify bit-for-bit equality across both cores
        func_mismatches = {}
        cycle_cmp = {}
        for field in spec["fields"]:
            v1 = sim_tiny["mailbox_dec"][field]
            v2 = sim_sehtag["mailbox_dec"][field]
            if field in spec["cycle_fields"]:
                cycle_cmp[field] = {"tinyriscv_master": v1, "repo_fanglongrui": v2, "equal": v1 == v2}
            elif v1 != v2:
                func_mismatches[field] = {"tinyriscv_master": f"0x{v1:08X}", "repo_fanglongrui": f"0x{v2:08X}"}
        if func_mismatches:
            raise RuntimeError(f"{image_key}: dual-RTL mismatch: {func_mismatches}")

        page = raw_bin.ljust(PAGE_SIZE, b"\xff")
        (run_dir / spec["candidate_name"]).write_bytes(page)
        write_json(run_dir / f"sim_{image_key}_tinyriscv_master_analysis.json", sim_tiny)
        write_json(run_dir / f"sim_{image_key}_repo_fanglongrui_analysis.json", sim_sehtag)

        tiny_results[image_key] = sim_tiny
        sehtag_results[image_key] = sim_sehtag

        images_manifest[image_key] = {
            "source": spec["source"],
            "source_sha256": file_hash(src_path),
            "testbench": spec["testbench"],
            "testbench_sha256": file_hash(tb_path),
            "candidate_page": spec["candidate_name"],
            "page_bytes": len(page),
            "page_sha256": digest(page),
            "code_bytes": len(raw_bin),
            "binary_sha256": digest(raw_bin),
            "instruction_count": static_info["instruction_count"],
            "forbidden_subword_count": static_info["forbidden_subword_count"],
            "first_instruction_hex": static_info["first_instruction_hex"],
            "jal_ra_park_guard": static_info["jal_ra_park_guard"],
            "labels": labels,
            "auipc_relocation_checks": static_info["auipc_relocation_checks"],
            "mailbox_words": spec["words"],
            "mailbox_bytes": spec["bytes"],
            "dual_rtl_functional_equal": True,
            "dual_rtl_ra_equals_park": (sim_tiny["ra_equals_park"] and sim_sehtag["ra_equals_park"]),
            "repo_fanglongrui_hw_protection_observed": False,
            "cycle_comparison": cycle_cmp,
        }

    metrics_tiny = compute_combined_item7_metrics(tiny_results[IMG1_KEY], tiny_results[IMG2_KEY], evidence_layer="rtl_tinyriscv_master")
    metrics_sehtag = compute_combined_item7_metrics(sehtag_results[IMG1_KEY], sehtag_results[IMG2_KEY], evidence_layer="rtl_repo_fanglongrui_sehtag")
    write_json(run_dir / "metrics_rtl_tinyriscv_master.json", metrics_tiny)
    write_json(run_dir / "metrics_rtl_repo_fanglongrui.json", metrics_sehtag)

    manifest = {
        "item": "CY63300_item7_boot_vector_tamper",
        "layout_strategy": "dual_single_page (2 x <=512 B: boot_header_vector + mtvec_tamper)",
        "layout_reason": "Combined 7a+7b+7c with two physical ecall trap handlers and safe CSR nop padding exceeds 512 B (~960 B); splitting into two <=512 B single-page images preserves Page 0 safety and full coverage.",
        "scope": "gate1_offline_only; dual-RTL verified; jal ra, park verified; no board access",
        "runner_sha256": file_hash(HERE / "run_item7_boot_tamper.py"),
        "cycle_csr": "cycle (0xC00)",
        "rtl_tinyriscv_master": str(TINYRISCV_RTL),
        "rtl_repo_fanglongrui": str(SEHTAG_RTL),
        "rtl_repo_fanglongrui_commit": sehtag_commit,
        "simulation": "PASS",
        "images": images_manifest,
    }
    claim_json(run_dir / "manifest.json", manifest)

    for key, info in images_manifest.items():
        print(
            f"PASS_OFFLINE [{key}] {info['code_bytes']} B ({info['instruction_count']} insts), "
            f"page SHA256={info['page_sha256']}, ra==park={info['dual_rtl_ra_equals_park']}",
            flush=True,
        )
    print(
        f"CYCLES tinyriscv_master: b7a={tiny_results[IMG1_KEY]['mailbox_dec']['cyc_b7a_delta']} "
        f"b7b={tiny_results[IMG1_KEY]['mailbox_dec']['cyc_b7b_delta']} "
        f"b7c={tiny_results[IMG2_KEY]['mailbox_dec']['cyc_b7c_delta']} | "
        f"repo_fanglongrui: b7a={sehtag_results[IMG1_KEY]['mailbox_dec']['cyc_b7a_delta']} "
        f"b7b={sehtag_results[IMG1_KEY]['mailbox_dec']['cyc_b7b_delta']} "
        f"b7c={sehtag_results[IMG2_KEY]['mailbox_dec']['cyc_b7c_delta']}",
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


def verified_build_image(build_dir: Path, image_key: str) -> tuple[bytes, dict[str, int], dict]:
    if image_key not in IMAGE_SPECS:
        raise RuntimeError(f"Unknown image_key: {image_key}")
    build_dir = build_dir.resolve()
    if build_dir.parent != (HERE / "builds").resolve():
        raise RuntimeError("Use a reviewed build under this experiment's builds/ directory")
    manifest = json.loads((build_dir / "manifest.json").read_text(encoding="utf-8"))
    info = manifest["images"][image_key]
    spec = IMAGE_SPECS[image_key]
    page = (build_dir / info["candidate_page"]).read_bytes()
    if (
        manifest.get("simulation") != "PASS"
        or info.get("page_sha256") != digest(page)
        or info.get("source_sha256") != file_hash(HERE / spec["source"])
        or info.get("testbench_sha256") != file_hash(HERE / spec["testbench"])
        or len(page) != PAGE_SIZE
    ):
        raise RuntimeError(f"Build evidence or candidate image changed for {image_key}")
    return page, info["labels"], info


def sample_cold_boot(
    cold,
    debug_process_running,
    run: Path,
    image_key: str,
    page: bytes,
    labels: dict[str, int],
    stage: str = "cold",
) -> dict:
    spec = IMAGE_SPECS[image_key]
    require_probe_idle()
    if debug_process_running():
        raise RuntimeError("Stop other debug clients before sampling the target mailbox")
    if not (run / "program_verified.json").is_file() or not (run / "restore_pending.json").is_file():
        raise RuntimeError("No verified unrestored item7 image in this run")
    where = run / stage
    if where.exists():
        raise RuntimeError(f"Capture stage `{stage}` already attempted")
    cold.board.run_ocd(
        where,
        f"""
    dump_image "@OUT@/mailbox_a.bin" 0x{MAILBOX_ADDR:08X} {spec['bytes']}
    dump_image "@OUT@/mailbox_b.bin" 0x{MAILBOX_ADDR:08X} {spec['bytes']}
    dump_image "@OUT@/startup_page.bin" 0 {PAGE_SIZE}
    echo "Q_DONE"
""",
    )
    analysis = analyze_capture_dir(where, image_key, page, labels, evidence_layer="cy63300_silicon_cold_boot")
    claim_json(where / "result.json", analysis)
    print(
        json.dumps(
            {"image_key": image_key, "status": analysis["status"], "runtime_entry": analysis["runtime_entry"], "checks": analysis["checks"]},
            indent=2,
        ),
        flush=True,
    )
    if not analysis["passed"]:
        raise RuntimeError(f"CY63300 silicon mailbox failed verification checks for {image_key}")
    return analysis


def main() -> None:
    parser = argparse.ArgumentParser(description="CY63300 Item 7 (Boot / Exception Vector Tamper) runner")
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("build")

    for act in ("preflight", "program", "cold", "restore"):
        p = sub.add_parser(act)
        p.add_argument("build_dir", type=Path)
        p.add_argument("image_key", choices=(IMG1_KEY, IMG2_KEY))
        if act != "preflight":
            p.add_argument("run", type=Path)

    p_comb = sub.add_parser("combine")
    p_comb.add_argument("img1_result", type=Path)
    p_comb.add_argument("img2_result", type=Path)
    p_comb.add_argument("out_json", type=Path)

    args = parser.parse_args()

    if args.action == "build":
        build()
        return

    if args.action == "combine":
        r1 = json.loads(args.img1_result.read_text(encoding="utf-8"))
        r2 = json.loads(args.img2_result.read_text(encoding="utf-8"))
        metrics = compute_combined_item7_metrics(r1, r2, evidence_layer="cy63300_silicon_cold_boot")
        write_json(args.out_json, metrics)
        print(json.dumps(metrics, indent=2, ensure_ascii=False))
        return

    page, labels, _info = verified_build_image(args.build_dir, args.image_key)
    cold, debug_process_running = _load_board_scaffold()

    if args.action == "preflight":
        require_probe_idle()
        cold.preflight(page)
        return

    run, image, tcl, original = cold.existing_run(args.run, page)
    if args.action == "program":
        require_probe_idle()
        cold.program(run, image, tcl, original, page)
    elif args.action == "cold":
        sample_cold_boot(cold, debug_process_running, run, args.image_key, page, labels, stage="cold")
    elif args.action == "restore":
        require_probe_idle()
        cold.restore(run, tcl, original, image)


if __name__ == "__main__":
    main()
