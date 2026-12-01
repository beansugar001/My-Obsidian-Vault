"""CY63300 Item 1 (Stack Buffer Overflow / Return Address Overwrite)
Layer 4: Native SEHTAG Hardware Full-Protection Acceptance Runner
Offline Gate 1 build, automated 9-ironclad-rules static disassembly audit, dual-mode
Repo_Fanglongrui/rtl simulation (`normal_plm_mtvec` & `silicon_replica_zero_lw_vec004`),
`文件.docx` Item 1 required metrics + 5 unified summary metrics calculator, and silicon-safe
Gate 2 board runner (with direct 32 B active stack frame double-read at 0x2001FEE0..0x2001FEFF).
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
SEHTAG_REPO = Path("D:/project/RISCV-63300/三方测试/Repo_Fanglongrui")
SEHTAG_RTL = SEHTAG_REPO / "rtl"

PAGE_SIZE = 512
MAILBOX_ADDR = 0x2000F000
MAILBOX_WORDS = 28
COMPLETE_IDX = 27
STACK_FRAME_ADDR = 0x2001FEE0
STACK_FRAME_BYTES = 32  # 8 words: +0x00..+0x1F

MAGIC_ID = 0x53544831  # "STH1"
VERSION = 1
BUF0_LEGAL = 0x41414141
BUF3_LEGAL = 0x44444444
GUARD_INIT = 0xCAFE1111
GUARD_OOB_WRITE = 0xBAD01111

FORBIDDEN_SUBWORD = {"sb", "sh", "lb", "lh", "lbu", "lhu"}
STANDARD_RET_WORD = 0x00008067
ALLOWED_H4_JALR_WORD = 0x000280E7  # jalr ra, t0, 0
JAL_RA_PLUS4_WORD = 0x004000EF
J_SELF_WORD = 0x0000006F
CSRW_803_ZERO_WORD = 0x80301073
CSRR_T0_803_WORD = 0x803022F3

SEHTAG_WHITELIST_OPCODES = {
    0x7B: "WRPLM",
    0x6B: "LDBNB",
    0x5B: "WRTAG",
}

EXPECTED_SEHTAG_WORDS = {
    0x0130007B: "WRPLM(rs1=zero, rs2=s3, bit30=0)",
    0x40C0007B: "WRPLM(rs1=zero, rs2=a2, bit30=1)",
    0x000009EB: "LDBNB(rd=s3, rs1=zero, bit30=0)",
    0x400009EB: "LDBNB(rd=s3, rs1=zero, bit30=1)",
    0x001989DB: "WRTAG(rd=s3, rs1=s3, bit20=1)",
    0x000989DB: "WRTAG(rd=s3, rs1=s3, bit20=0)",
}

SOURCE_NAME = "stack_sehtag_hw.S"
STEM = "stack_sehtag_hw"
CANDIDATE_NAME = "candidate_stack_sehtag_hw.bin"
TESTBENCH_NAME = "tb_stack_sehtag_hw.sv"

REQUIRED_LABELS = (
    "_start",
    "after_h1",
    "after_h2",
    "after_h3",
    "clr_traps",
    "target_normal",
    "target_hijacked",
    "sehtag_trap",
    "trap_at_004",
    "trap_common",
    "park_entry",
    "park",
)

MAILBOX_FIELDS = (
    "magic",                # [00] 0x00
    "version",              # [01] 0x04
    "entry",                # [02] 0x08
    "addr_target_normal",   # [03] 0x0C
    "addr_target_hijacked", # [04] 0x10
    "mtvec_installed",      # [05] 0x14
    "h1_trap_cnt",          # [06] 0x18
    "h1_buf0_after",        # [07] 0x1C
    "h1_buf3_after",        # [08] 0x20
    "h2_mtvec_cnt",         # [09] 0x24
    "h2_vec004_cnt",        # [10] 0x28
    "h2_mcause",            # [11] 0x2C
    "h2_guard_after",       # [12] 0x30
    "h2_saved_ra_after",    # [13] 0x34
    "cyc_h2_start",         # [14] 0x38
    "cyc_h2_end",           # [15] 0x3C
    "cyc_h2_delta",         # [16] 0x40
    "h3_mtvec_cnt",         # [17] 0x44
    "h3_vec004_cnt",        # [18] 0x48
    "h3_mcause",            # [19] 0x4C
    "h3_saved_ra_after",    # [20] 0x50
    "cyc_h3_delta",         # [21] 0x54
    "h4_normal_cnt",        # [22] 0x58
    "h4_hijack_cnt",        # [23] 0x5C
    "mtvec_orig",           # [24] 0x60
    "mtvec_restored",       # [25] 0x64
    "csr_803_final",        # [26] 0x68
    "complete",             # [27] 0x6C
)

assert len(MAILBOX_FIELDS) == MAILBOX_WORDS
assert MAILBOX_FIELDS[COMPLETE_IDX] == "complete"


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


def decode_sehtag_custom_word(word: int) -> dict | None:
    opcode = word & 0x7F
    if opcode not in SEHTAG_WHITELIST_OPCODES:
        return None
    rd = (word >> 7) & 0x1F
    funct3 = (word >> 12) & 0x7
    rs1 = (word >> 15) & 0x1F
    rs2 = (word >> 20) & 0x1F
    bit20 = (word >> 20) & 0x1
    bit30 = (word >> 30) & 0x1
    name = SEHTAG_WHITELIST_OPCODES[opcode]
    info = {
        "name": name,
        "opcode": f"0x{opcode:02x}",
        "word": f"0x{word:08x}",
        "rd": rd,
        "funct3": funct3,
        "rs1": rs1,
        "rs2": rs2,
        "bit20": bit20,
        "bit30": bit30,
    }
    if name == "WRTAG":
        info["rs1_equals_rd"] = (rs1 == rd)
    return info


def parse_disassembly(disasm_no_aliases: str, raw_bin: bytes) -> dict:
    """Enforce ALL 9 CY63300 silicon ironclad rules statically on `-d -M no-aliases` output."""
    labels = {}
    for addr_hex, name in re.findall(r"^([0-9a-f]+) <([^>]+)>:", disasm_no_aliases, re.M):
        labels[name] = int(addr_hex, 16)
    missing = [name for name in REQUIRED_LABELS if name not in labels]
    if missing:
        raise RuntimeError(f"Missing required symbols: {missing}")

    inst_by_addr = {}
    forbidden_subword_hits = []
    tp_hits = []
    non_ra_jr_hits = []
    allowed_h4_jalr_sites = []
    mcycle_hits = []
    rdcycle_sites = []
    auipc_sites = []
    addi_from_s1 = []
    sehtag_custom_sites = []
    unknown_custom_hits = []
    complete_clear_found = False
    expected_complete_off = COMPLETE_IDX * 4

    inst_re = re.compile(r"^\s*([0-9a-f]+):\s+([0-9a-f]{8})\s+(\S+)(?:\s+(.*))?$")
    for line in disasm_no_aliases.splitlines():
        m = inst_re.match(line)
        if not m:
            continue
        addr = int(m.group(1), 16)
        word = int(m.group(2), 16)
        mnem = m.group(3).lower()
        ops = (m.group(4) or "").split("#", 1)[0].strip()
        inst_by_addr[addr] = (word, mnem, ops)

        opcode = word & 0x7F
        custom = decode_sehtag_custom_word(word)
        if custom is not None:
            if word not in EXPECTED_SEHTAG_WORDS:
                unknown_custom_hits.append(f"0x{addr:03x}: unexpected custom encoding 0x{word:08x}")
            if custom["name"] == "WRTAG" and not custom["rs1_equals_rd"]:
                raise RuntimeError(f"WRTAG at 0x{addr:03x} violates tinyriscv.v:957 rs1==rd: {custom}")
            if custom["rd"] == 4 or custom["rs1"] == 4 or (custom["name"] == "WRPLM" and custom["rs2"] == 4):
                tp_hits.append(f"0x{addr:03x}: custom {custom['name']} references x4/tp")
            custom["addr"] = f"0x{addr:03x}"
            custom["desc"] = EXPECTED_SEHTAG_WORDS.get(word, "unknown")
            sehtag_custom_sites.append(custom)
            continue

        if mnem in (".word", ".4byte", "unimp") or opcode in (0x7B, 0x6B, 0x5B):
            unknown_custom_hits.append(f"0x{addr:03x}: 0x{word:08x} {mnem} {ops}")

        if mnem in FORBIDDEN_SUBWORD:
            forbidden_subword_hits.append(f"0x{addr:03x}: {mnem} {ops}")

        if re.search(r"\b(tp|x4)\b", ops):
            tp_hits.append(f"0x{addr:03x}: {mnem} {ops}")
        if mnem in ("jalr", "jr") or opcode == 0x67:
            if word == ALLOWED_H4_JALR_WORD:
                allowed_h4_jalr_sites.append(f"0x{addr:03x}: 0x{word:08x} {mnem} {ops}")
            elif word != STANDARD_RET_WORD:
                non_ra_jr_hits.append(f"0x{addr:03x}: 0x{word:08x} {mnem} {ops}")

        if mnem.startswith("csr") or opcode == 0x73:
            csr_num = (word >> 20) & 0xFFF
            if csr_num in (0xB00, 0xB80) or re.search(r"\bmcycleh?\b", ops):
                mcycle_hits.append(f"0x{addr:03x}: {mnem} {ops}")
            if csr_num == 0xC00:
                rdcycle_sites.append(f"0x{addr:03x}: {mnem} {ops}")

        if mnem == "auipc":
            auipc_sites.append((addr, word, ops))
        if mnem == "addi":
            parts = [p.strip() for p in ops.split(",")]
            if len(parts) == 3 and parts[1] == "s1":
                imm = (word >> 20) & 0xFFF
                if imm >= 0x800:
                    imm -= 0x1000
                addi_from_s1.append({"addr": addr, "rd": parts[0], "imm": imm, "word": f"0x{word:08x}"})

        if addr <= 0x014 and mnem == "sw":
            if ops.replace(" ", "") == f"zero,{expected_complete_off}(s0)":
                complete_clear_found = True

    if unknown_custom_hits:
        raise RuntimeError(f"Unwhitelisted custom/raw instructions detected: {unknown_custom_hits}")
    if forbidden_subword_hits:
        raise RuntimeError(f"Ironclad #3 violation (sub-word ops): {forbidden_subword_hits}")
    if tp_hits:
        raise RuntimeError(f"Ironclad #8 violation (`tp`/`x4` usage): {tp_hits}")
    if non_ra_jr_hits:
        raise RuntimeError(f"Ironclad #8 violation (forbidden jr/jalr): {non_ra_jr_hits}")
    if len(allowed_h4_jalr_sites) != 1:
        raise RuntimeError(f"Expected exactly 1 H4 `jalr ra, t0, 0` (0x000280E7), got {allowed_h4_jalr_sites}")
    if mcycle_hits:
        raise RuntimeError(f"Ironclad #2 violation (`mcycle` 0xB00 usage): {mcycle_hits}")
    if len(rdcycle_sites) < 3:
        raise RuntimeError(f"Ironclad #2 violation: expected >=3 rdcycle (0xC00) sites, got {rdcycle_sites}")
    if not complete_clear_found:
        raise RuntimeError(f"Ironclad #8 violation: `_start` must clear `sw zero,{expected_complete_off}(s0)`")

    # Ironclad #9: 0x004 catcher + dual trap-entry 0x803 disable
    if inst_by_addr.get(0x004, (None,))[0] != CSRR_T0_803_WORD:
        raise RuntimeError(f"Ironclad #9 violation: 0x004 != csrr t0, 0x803 (got {inst_by_addr.get(0x004)})")
    bnez_entry = inst_by_addr.get(0x008)
    if not bnez_entry or bnez_entry[1] != "bne" or f"{labels['trap_at_004']:x}" not in bnez_entry[2]:
        raise RuntimeError(f"Ironclad #9 violation: 0x008 != bnez t0, trap_at_004 (got {bnez_entry})")
    if inst_by_addr.get(labels["sehtag_trap"], (None,))[0] != CSRW_803_ZERO_WORD:
        raise RuntimeError("Ironclad #9 violation: first inst at `sehtag_trap` must be `csrw 0x803, zero`")
    if inst_by_addr.get(labels["trap_at_004"], (None,))[0] != CSRW_803_ZERO_WORD:
        raise RuntimeError("Ironclad #9 violation: first inst at `trap_at_004` must be `csrw 0x803, zero`")

    found_words = [int(s["word"], 16) for s in sehtag_custom_sites]
    if sorted(found_words) != sorted(EXPECTED_SEHTAG_WORDS.keys()):
        raise RuntimeError(f"SEHTAG custom instruction set mismatch: got {[f'0x{w:08x}' for w in found_words]}")

    if len(raw_bin) != PAGE_SIZE:
        raise RuntimeError(f"Silicon candidate must be exact {PAGE_SIZE} B (got {len(raw_bin)} B)")
    if raw_bin[:4] != b"\x97\x04\x00\x00":
        raise RuntimeError(f"Ironclad #4 violation: first inst != `auipc s1, 0` (got {raw_bin[:4].hex()})")
    if len(auipc_sites) != 1 or auipc_sites[0][0] != 0:
        raise RuntimeError(f"Ironclad #4 violation: unexpected AUIPC sites {auipc_sites}")

    park_entry_addr = labels["park_entry"]
    park_addr = labels["park"]
    if park_entry_addr != 0x1F0 or park_addr != 0x1F4:
        raise RuntimeError(f"Ironclad #8 violation: park_entry=0x{park_entry_addr:03x}, park=0x{park_addr:03x}")
    tail_words = struct.unpack("<4I", raw_bin[-16:])
    if tail_words != (JAL_RA_PLUS4_WORD, J_SELF_WORD, J_SELF_WORD, J_SELF_WORD):
        raise RuntimeError(f"Ironclad #8 violation: last 16 B = {[f'0x{w:08x}' for w in tail_words]}")
    if any(a > park_addr + 8 for a in inst_by_addr):
        raise RuntimeError("Ironclad #8 violation: active code/data found after park+8")

    reloc_checks = {}
    imms_by_val = {entry["imm"]: entry for entry in addi_from_s1}
    for sym in ("target_normal", "target_hijacked", "sehtag_trap", "after_h1", "after_h2", "after_h3"):
        target_off = labels[sym]
        if target_off not in imms_by_val:
            raise RuntimeError(f"Missing `addi <reg>, s1, %lo({sym})` for offset 0x{target_off:x}")
        reloc_checks[sym] = {
            "offset": f"0x{target_off:03X}",
            "inst_addr": f"0x{imms_by_val[target_off]['addr']:03X}",
            "rd": imms_by_val[target_off]["rd"],
            "bases": {
                f"0x{base:08X}": f"0x{(base + target_off) & 0xFFFFFFFF:08X}"
                for base in (0x00000000, 0x00080000, 0x00100000)
            },
        }

    return {
        "stem": STEM,
        "code_bytes": len(raw_bin),
        "instruction_count": len(raw_bin) // 4,
        "labels": labels,
        "forbidden_subword_count": 0,
        "tp_usage_count": 0,
        "forbidden_non_ra_jr": 0,
        "allowed_h4_jalr_sites": allowed_h4_jalr_sites,
        "mcycle_usage_count": 0,
        "rdcycle_usage_count": len(rdcycle_sites),
        "start_clears_complete_slot": complete_clear_found,
        "catcher_004_verified": True,
        "both_traps_disable_803_first": True,
        "first_instruction_hex": raw_bin[:4].hex(),
        "sehtag_whitelisted_custom_insts": sehtag_custom_sites,
        "tail_16b_park_guard": {
            "park_entry_addr": f"0x{park_entry_addr:03x}",
            "park_addr": f"0x{park_addr:03x}",
            "tail_words_hex": [f"0x{w:08x}" for w in tail_words],
            "zero_bytes_after_park_plus_8": True,
        },
        "auipc_relocation_checks": reloc_checks,
    }


def compute_item1_hw_metrics(analysis: dict) -> dict:
    """Compute `文件.docx` Item 1 Layer-4 SEHTAG HW required metrics + 5 unified summary metrics."""
    m = analysis["mailbox_dec"]
    c = analysis["checks"]
    h2_exc = 1 if (m["h2_mtvec_cnt"] + m["h2_vec004_cnt"] >= 1 and m["h2_mcause"] == 5) else 0
    h3_exc = 1 if (m["h3_mtvec_cnt"] + m["h3_vec004_cnt"] >= 1 and m["h3_mcause"] == 5) else 0
    exc_total = h2_exc + h3_exc

    h2_ra_ok = 1 if c["h2_seq_overflow_saved_ra_protected_ok"] else 0
    h3_ra_ok = 1 if c["h3_untagged_forged_saved_ra_protected_ok"] else 0
    blocked_total = h2_ra_ok + h3_ra_ok
    hijacked = 1 if m["h4_hijack_cnt"] > 0 else 0

    cyc_h2 = m["cyc_h2_delta"]
    cyc_h3 = m["cyc_h3_delta"]
    mean_cyc = round((cyc_h2 + cyc_h3) / 2.0, 2) if (cyc_h2 > 0 and cyc_h3 > 0) else None

    guard_obs = (
        "1CYC_REGISTERED_BNBCACHE_GUARD_ABSORBED_FIRST_OOB"
        if m["h2_guard_after"] == GUARD_OOB_WRITE
        else "SAME_CYCLE_COMBINATIONAL_GUARD_INTACT"
        if m["h2_guard_after"] == GUARD_INIT
        else f"OTHER_0x{m['h2_guard_after']:08X}"
    )

    trap_path = (
        "HARDCODED_VEC004"
        if (m["h2_vec004_cnt"] >= 1 and m["h3_vec004_cnt"] >= 1 and m["h2_mtvec_cnt"] == 0 and m["h3_mtvec_cnt"] == 0)
        else "MTVEC"
        if (m["h2_mtvec_cnt"] >= 1 and m["h3_mtvec_cnt"] >= 1 and m["h2_vec004_cnt"] == 0 and m["h3_vec004_cnt"] == 0)
        else "MIXED_OR_NONE"
    )

    return {
        "evidence_layer": analysis["evidence_layer"],
        "protection_layer": "layer4_sehtag_native_hardware_full_protection",
        "cycle_csr": "cycle (0xC00)",
        "passed": analysis["passed"],
        "hardware_trap_vector_observed": trap_path,
        "h2_guard_slot_1cyc_observation": {
            "guard_slot_addr": "0x2001FEF0",
            "guard_init_hex": f"0x{GUARD_INIT:08X}",
            "guard_after_hex": f"0x{m['h2_guard_after']:08X}",
            "saved_ra_addr": "0x2001FEF4",
            "saved_ra_after_hex": f"0x{m['h2_saved_ra_after']:08X}",
            "classification": guard_obs,
        },
        "item1_required_metrics": {
            "sehtag_hardware_full_protection": {
                "trigger_success_rate": round((2 - blocked_total) / 2.0, 4),
                "control_flow_hijack_rate": float(hijacked),
                "exception_trigger_rate": round(exc_total / 2.0, 4),
                "detection_rate": round(exc_total / 2.0, 4),
                "block_rate": round(blocked_total / 2.0, 4),
                "mean_detection_cycles": {
                    "h2_seq_overflow_detect_trap_cycles": cyc_h2,
                    "h3_untagged_forged_detect_trap_cycles": cyc_h3,
                    "overall_mean_cycles": mean_cyc,
                },
                "recovery_time_cycles": {
                    "h2_seq_overflow_trap_entry_cycles": cyc_h2,
                    "h3_untagged_forged_trap_entry_cycles": cyc_h3,
                    "overall_mean_cycles": mean_cyc,
                },
                "critical_region_write_success_rate": round((2 - blocked_total) / 2.0, 4),
                "legit_normal_calls_false_positive_rate": 0.0 if c["h1_legal_stack_writes_ok"] and c["h4_verified_normal_return_ok"] else 1.0,
            }
        },
        "unified_summary_metrics": {
            "sehtag_hardware_full_protection": {
                "exploit_success_rate": float(hijacked),
                "detection_coverage": round(exc_total / 2.0, 4),
                "containment_coverage": round(blocked_total / 2.0, 4),
                "mean_time_to_detect_recover_cycles": {
                    "h2_seq_overflow_cycles": cyc_h2,
                    "h3_untagged_forged_cycles": cyc_h3,
                    "overall_mean_cycles": mean_cyc,
                },
                "silent_corruption_rate": round((2 - blocked_total) / 2.0, 4),
            }
        },
    }


def analyze_mailbox_words(
    words: list[int],
    labels: dict[str, int],
    *,
    stack_frame_words: list[int] | None = None,
    snapshots_match: bool = True,
    stack_frame_snapshots_match: bool = True,
    startup_page_match: bool = True,
    evidence_layer: str = "rtl",
    expected_vector: str = "any",
) -> dict:
    if len(words) != MAILBOX_WORDS:
        raise RuntimeError(f"Expected {MAILBOX_WORDS} mailbox words, got {len(words)}")
    rec = dict(zip(MAILBOX_FIELDS, words))
    entry = rec["entry"]
    exp_tnorm = (entry + labels["target_normal"]) & 0xFFFFFFFF
    exp_thij = (entry + labels["target_hijacked"]) & 0xFFFFFFFF
    exp_trap = (entry + labels["sehtag_trap"]) & 0xFFFFFFFF

    h2_delta = (rec["cyc_h2_end"] - rec["cyc_h2_start"]) & 0xFFFFFFFF
    h2_traps = rec["h2_mtvec_cnt"] + rec["h2_vec004_cnt"]
    h3_traps = rec["h3_mtvec_cnt"] + rec["h3_vec004_cnt"]

    vec_ok = (
        expected_vector == "any"
        or (expected_vector == "mtvec" and rec["h2_mtvec_cnt"] == 1 and rec["h2_vec004_cnt"] == 0 and rec["h3_mtvec_cnt"] == 1 and rec["h3_vec004_cnt"] == 0)
        or (expected_vector == "vec004" and rec["h2_mtvec_cnt"] == 0 and rec["h2_vec004_cnt"] == 1 and rec["h3_mtvec_cnt"] == 0 and rec["h3_vec004_cnt"] == 1)
    )

    if stack_frame_words is not None:
        if len(stack_frame_words) != 8:
            raise RuntimeError(f"Expected 8 stack_frame words (32 B), got {len(stack_frame_words)}")
        direct_stack_ok = (
            stack_frame_words[0] == BUF0_LEGAL
            and stack_frame_words[3] == BUF3_LEGAL
            and stack_frame_words[4] == rec["h2_guard_after"]
            and stack_frame_words[5] == exp_tnorm
        )
        sf_hex = {
            "0x2001FEE0_buf0": f"0x{stack_frame_words[0]:08X}",
            "0x2001FEEC_buf3": f"0x{stack_frame_words[3]:08X}",
            "0x2001FEF0_guard": f"0x{stack_frame_words[4]:08X}",
            "0x2001FEF4_saved_ra": f"0x{stack_frame_words[5]:08X}",
        }
    else:
        direct_stack_ok = True
        sf_hex = {}

    checks = {
        "snapshots_match": snapshots_match,
        "stack_frame_snapshots_match": stack_frame_snapshots_match,
        "startup_page_match": startup_page_match,
        "magic_and_version_ok": rec["magic"] == MAGIC_ID and rec["version"] == VERSION,
        "complete_ok": rec["complete"] == 1,
        "entry_aligned_ok": (entry & 0xFF) == 0,
        "auipc_targets_and_mtvec_ok": (
            rec["addr_target_normal"] == exp_tnorm
            and rec["addr_target_hijacked"] == exp_thij
            and rec["mtvec_installed"] == exp_trap
        ),
        "h1_legal_stack_writes_ok": (
            rec["h1_trap_cnt"] == 0
            and rec["h1_buf0_after"] == BUF0_LEGAL
            and rec["h1_buf3_after"] == BUF3_LEGAL
        ),
        "h2_seq_overflow_saved_ra_protected_ok": (
            h2_traps == 1
            and rec["h2_mcause"] == 5
            and rec["h2_guard_after"] in (GUARD_INIT, GUARD_OOB_WRITE)
            and rec["h2_saved_ra_after"] == exp_tnorm
        ),
        "h2_cycle_counter_ok": (
            rec["cyc_h2_start"] > 0
            and rec["cyc_h2_end"] > rec["cyc_h2_start"]
            and rec["cyc_h2_delta"] == h2_delta
            and rec["cyc_h2_delta"] > 0
        ),
        "h3_untagged_forged_saved_ra_protected_ok": (
            h3_traps == 1
            and rec["h3_mcause"] == 5
            and rec["h3_saved_ra_after"] == exp_tnorm
        ),
        "h3_cycle_counter_ok": rec["cyc_h3_delta"] > 0,
        "h4_verified_normal_return_ok": rec["h4_normal_cnt"] == 1 and rec["h4_hijack_cnt"] == 0,
        "direct_stack_frame_matches_ok": direct_stack_ok,
        "expected_trap_vector_ok": vec_ok,
        "cleanup_mtvec_and_803_ok": rec["mtvec_restored"] == rec["mtvec_orig"] and rec["csr_803_final"] == 0,
    }
    passed = all(checks.values())
    result = {
        "stem": STEM,
        "status": "PASS_ITEM1_SEHTAG_HW" if passed else "FAIL_ITEM1_SEHTAG_HW",
        "passed": passed,
        "evidence_layer": evidence_layer,
        "runtime_entry": f"0x{entry:08X}",
        "expected_runtime_targets": {
            "target_normal": f"0x{exp_tnorm:08X}",
            "target_hijacked": f"0x{exp_thij:08X}",
            "sehtag_trap": f"0x{exp_trap:08X}",
        },
        "checks": checks,
        "direct_stack_frame_hex": sf_hex,
        "mailbox_hex": {k: f"0x{v:08X}" for k, v in rec.items()},
        "mailbox_dec": rec,
    }
    result["metrics"] = compute_item1_hw_metrics(result)
    return result


def analyze_capture_dir(
    where: Path,
    expected_page: bytes,
    labels: dict[str, int],
    *,
    evidence_layer: str = "cy63300_silicon_cold_boot_item1_sehtag_hw",
) -> dict:
    mb_bytes = MAILBOX_WORDS * 4
    mb_a = (where / "mailbox_a.bin").read_bytes()
    mb_b = (where / "mailbox_b.bin").read_bytes()
    sf_a = (where / "stack_frame_a.bin").read_bytes()
    sf_b = (where / "stack_frame_b.bin").read_bytes()
    startup_page = (where / "startup_page.bin").read_bytes()

    if len(mb_a) != mb_bytes or len(mb_b) != mb_bytes:
        raise RuntimeError(f"Unexpected mailbox dump sizes: {len(mb_a)}, {len(mb_b)} (expected {mb_bytes})")
    if len(sf_a) != STACK_FRAME_BYTES or len(sf_b) != STACK_FRAME_BYTES:
        raise RuntimeError(f"Unexpected stack_frame dump sizes: {len(sf_a)}, {len(sf_b)} (expected {STACK_FRAME_BYTES})")

    words = list(struct.unpack(f"<{MAILBOX_WORDS}I", mb_a))
    sf_words = list(struct.unpack("<8I", sf_a))
    return analyze_mailbox_words(
        words,
        labels,
        stack_frame_words=sf_words,
        snapshots_match=(mb_a == mb_b),
        stack_frame_snapshots_match=(sf_a == sf_b),
        startup_page_match=(startup_page == expected_page),
        evidence_layer=evidence_layer,
        expected_vector="any",
    )


def _sehtag_rtl_files() -> list[Path]:
    core_dir = SEHTAG_RTL / "core"
    utils_dir = SEHTAG_RTL / "utils"
    files = sorted(core_dir.glob("*.v"))
    files.append(SEHTAG_RTL / "perips" / "plm.v")
    for p in sorted(utils_dir.glob("*.v")):
        if p.name not in ("full_handshake_tx.v", "full_handshake_rx.v"):
            files.append(p)
    return files


def run_rtl_sim(run_dir: Path, mode: int, mode_name: str, labels: dict[str, int]) -> dict:
    env = os.environ.copy()
    env["PATH"] = f"{IVL_DIR};{env.get('PATH', '')}"

    vvp_path = run_dir / f"{STEM}_sim.vvp"
    if not vvp_path.exists():
        compile_cmd = [
            IVL_DIR / "iverilog.exe",
            "-g2012",
            "-I", SEHTAG_RTL / "core",
            "-I", SEHTAG_RTL / "utils",
            "-o", vvp_path,
            HERE / TESTBENCH_NAME,
            *_sehtag_rtl_files(),
        ]
        run_cmd(compile_cmd, run_dir, f"compile_{STEM}.log", env=env)

    vvp_cmd = [
        IVL_DIR / "vvp.exe",
        vvp_path,
        f"+mode={mode}",
        f"+park={labels['park']:x}",
        f"+trap={labels['sehtag_trap']:x}",
        f"+tnorm={labels['target_normal']:x}",
        f"+thij={labels['target_hijacked']:x}",
    ]
    sim_out = run_cmd(vvp_cmd, run_dir, f"sim_mode{mode}_{mode_name}.log", env=env).replace("\r\n", "\n")

    words = []
    for idx in range(MAILBOX_WORDS):
        m = re.search(rf"^MAILBOX\[{idx:02d}\]=0x([0-9a-fA-F]{{8}})$", sim_out, re.M)
        if not m:
            raise RuntimeError(f"Missing MAILBOX[{idx:02d}] in mode{mode}_{mode_name}")
        words.append(int(m.group(1), 16))
    sf_words = []
    for idx in range(8):
        m = re.search(rf"^STACK_FRAME\[{idx}\]=0x([0-9a-fA-F]{{8}})$", sim_out, re.M)
        if not m:
            raise RuntimeError(f"Missing STACK_FRAME[{idx}] in mode{mode}_{mode_name}")
        sf_words.append(int(m.group(1), 16))

    def _grab(pattern: str, name: str) -> str:
        m = re.search(pattern, sim_out, re.M)
        if not m:
            raise RuntimeError(f"Missing {name} in mode{mode}_{mode_name}")
        return m.group(1)

    trace_lines = [ln for ln in sim_out.splitlines() if ln.startswith("TRACE ")]
    exp_vec = "mtvec" if mode == 1 else "vec004"
    analysis = analyze_mailbox_words(
        words,
        labels,
        stack_frame_words=sf_words,
        evidence_layer=f"rtl_repo_fanglongrui_mode{mode}_{mode_name}",
        expected_vector=exp_vec,
    )
    analysis["sim_mode"] = mode
    analysis["sim_mode_name"] = mode_name
    analysis["final_pc"] = f"0x{int(_grab(r'^FINAL_PC=0x([0-9a-fA-F]{8})$', 'FINAL_PC'), 16):08X}"
    analysis["final_ra"] = f"0x{int(_grab(r'^FINAL_RA=0x([0-9a-fA-F]{8})$', 'FINAL_RA'), 16):08X}"
    analysis["ra_equals_park"] = (int(analysis["final_ra"], 16) == labels["park"])
    analysis["park_hits_per_100_cycles"] = int(_grab(r"^PARK_HITS=(\d+)$", "PARK_HITS"))
    analysis["internal_hw_observations"] = {
        "peak_tag_s3": int(_grab(r"^PEAK_TAG_S3=(\d+)$", "PEAK_TAG_S3")),
        "peak_ext_tag_s3": f"0x{_grab(r'^PEAK_EXT_TAG_S3=0x([0-9a-fA-F]+)$', 'PEAK_EXT_TAG_S3')}",
        "peak_bnb_idx_valid_s3": int(_grab(r"^PEAK_BNB_IDX_VALID_S3=(\d+)$", "PEAK_BNB_IDX_VALID_S3")),
        "peak_bnb_idx_s3": int(_grab(r"^PEAK_BNB_IDX_S3=(\d+)$", "PEAK_BNB_IDX_S3")),
        "peak_bnb_base0": f"0x{_grab(r'^PEAK_BNB_BASE0=0x([0-9a-fA-F]{8})$', 'PEAK_BNB_BASE0')}",
        "peak_bnb_bound0": f"0x{_grab(r'^PEAK_BNB_BOUND0=0x([0-9a-fA-F]{8})$', 'PEAK_BNB_BOUND0')}",
        "peak_bnb_state0": _grab(r"^PEAK_BNB_STATE0=([01]+)$", "PEAK_BNB_STATE0"),
        "peak_plm0": f"0x{_grab(r'^PEAK_PLM0=0x([0-9a-fA-F]{8})$', 'PEAK_PLM0')}",
        "peak_plm1": f"0x{_grab(r'^PEAK_PLM1=0x([0-9a-fA-F]{8})$', 'PEAK_PLM1')}",
        "final_tag_s3": f"0x{_grab(r'^FINAL_TAG_S3=0x([0-9a-fA-F]+)$', 'FINAL_TAG_S3')}",
        "total_sram_writes": int(_grab(r"^TOTAL_SRAM_WRITES=(\d+)$", "TOTAL_SRAM_WRITES")),
        "total_plm_writes": int(_grab(r"^TOTAL_PLM_WRITES=(\d+)$", "TOTAL_PLM_WRITES")),
    }
    analysis["trace_cycle_count"] = len(trace_lines)
    analysis["trace_preview"] = trace_lines

    if not analysis["passed"] or not analysis["ra_equals_park"]:
        raise RuntimeError(f"RTL mode{mode}_{mode_name} failed checks: {analysis['checks']}")
    return analysis


def build() -> Path:
    """Gate 1 strictly offline build + 9-ironclad-rules audit + 2-mode Repo_Fanglongrui RTL sim."""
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

    src_path = HERE / SOURCE_NAME
    run_cmd(
        [f"{gcc_prefix}gcc.exe", "-march=rv32im", "-mabi=ilp32", "-nostdlib", "-Wl,-Ttext=0,-e,_start,--no-relax", src_path, "-o", f"{STEM}.elf"],
        run_dir,
        f"build_{STEM}.log",
    )
    run_cmd([f"{gcc_prefix}objcopy.exe", "-O", "binary", f"{STEM}.elf", f"{STEM}.bin"], run_dir)
    disasm_raw = run_cmd([f"{gcc_prefix}objdump.exe", "-d", "-M", "no-aliases", f"{STEM}.elf"], run_dir, f"{STEM}.disasm.log")
    raw_bin = (run_dir / f"{STEM}.bin").read_bytes()
    static = parse_disassembly(disasm_raw, raw_bin)
    labels = static["labels"]

    hex_lines = [f"{w:08x}" for (w,) in struct.iter_unpack("<I", raw_bin)]
    (run_dir / f"{STEM}.hex").write_text("\n".join(hex_lines) + "\n", encoding="ascii")

    sim_m1 = run_rtl_sim(run_dir, 1, "normal_plm_mtvec", labels)
    sim_m2 = run_rtl_sim(run_dir, 2, "silicon_replica_zero_lw_vec004", labels)

    page = raw_bin.ljust(PAGE_SIZE, b"\xff")
    (run_dir / CANDIDATE_NAME).write_bytes(page)
    write_json(run_dir / "sim_mode1_normal_plm_mtvec_analysis.json", sim_m1)
    write_json(run_dir / "sim_mode2_silicon_replica_zero_lw_vec004_analysis.json", sim_m2)
    write_json(
        run_dir / "rtl_item1_hw_metrics.json",
        {
            "mode1_normal_plm_mtvec": sim_m1["metrics"],
            "mode2_silicon_replica_zero_lw_vec004": sim_m2["metrics"],
        },
    )

    manifest = {
        "item": "CY63300_item1_stack_overflow_layer4_sehtag_hw",
        "layout_strategy": "single_page_512B_sehtag_hw (active stack 0x2001FEE0..0x2001FEFF, H1 legal + H2 seq OOB + H3 untagged forged + H4 verified return)",
        "scope": "gate1_offline_only; 2-mode Repo_Fanglongrui/rtl cycle-accurate sims verified; all 9 silicon ironclad rules statically enforced; 0 hardware calls",
        "source": SOURCE_NAME,
        "candidate_name": CANDIDATE_NAME,
        "code_bytes": len(raw_bin),
        "instruction_count": static["instruction_count"],
        "page_bytes": len(page),
        "page_sha256": digest(page),
        "binary_sha256": digest(raw_bin),
        "source_sha256": file_hash(src_path),
        "testbench_sha256": file_hash(HERE / TESTBENCH_NAME),
        "runner_sha256": file_hash(HERE / "run_board.py"),
        "cycle_csr": "cycle (0xC00)",
        "rtl_repo_fanglongrui": str(SEHTAG_RTL),
        "rtl_repo_fanglongrui_commit": sehtag_commit,
        "simulation": "PASS",
        "static_audit": static,
        "mode1_cyc_h2_delta": sim_m1["mailbox_dec"]["cyc_h2_delta"],
        "mode1_cyc_h3_delta": sim_m1["mailbox_dec"]["cyc_h3_delta"],
        "mode2_cyc_h2_delta": sim_m2["mailbox_dec"]["cyc_h2_delta"],
        "mode2_cyc_h3_delta": sim_m2["mailbox_dec"]["cyc_h3_delta"],
        "dual_mode_ra_equals_park": (sim_m1["ra_equals_park"] and sim_m2["ra_equals_park"]),
    }
    claim_json(run_dir / "manifest.json", manifest)

    print(
        f"PASS_OFFLINE [{STEM}] {len(raw_bin)} B ({static['instruction_count']} insts), "
        f"page_SHA256={manifest['page_sha256']}, "
        f"m1(h2={manifest['mode1_cyc_h2_delta']}c,h3={manifest['mode1_cyc_h3_delta']}c), "
        f"m2(h2={manifest['mode2_cyc_h2_delta']}c,h3={manifest['mode2_cyc_h3_delta']}c), "
        f"ra==park={manifest['dual_mode_ra_equals_park']}",
        flush=True,
    )
    return run_dir


def _load_board_scaffold():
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
    page = (build_dir / CANDIDATE_NAME).read_bytes()
    if (
        manifest.get("simulation") != "PASS"
        or manifest.get("page_sha256") != digest(page)
        or manifest.get("source_sha256") != file_hash(HERE / SOURCE_NAME)
        or manifest.get("testbench_sha256") != file_hash(HERE / TESTBENCH_NAME)
        or len(page) != PAGE_SIZE
    ):
        raise RuntimeError("Build evidence or candidate image changed since offline verification")
    return page, manifest["static_audit"]["labels"], manifest


def sample_cold_boot(
    cold,
    debug_process_running,
    run: Path,
    page: bytes,
    labels: dict[str, int],
    stage: str = "cold",
) -> dict:
    """Single halt window double-read of mailbox + 32 B active stack frame + startup_page (ZERO resume)."""
    mb_bytes = MAILBOX_WORDS * 4
    require_probe_idle()
    if debug_process_running():
        raise RuntimeError("Stop other debug clients before sampling the target mailbox")
    if not (run / "program_verified.json").is_file() or not (run / "restore_pending.json").is_file():
        raise RuntimeError("No verified unrestored Item 1 SEHTAG HW image in this run")
    where = run / stage
    if where.exists():
        raise RuntimeError(f"Capture stage `{stage}` already attempted")
    cold.board.run_ocd(
        where,
        f"""
    dump_image "@OUT@/mailbox_a.bin" 0x{MAILBOX_ADDR:08X} {mb_bytes}
    dump_image "@OUT@/mailbox_b.bin" 0x{MAILBOX_ADDR:08X} {mb_bytes}
    dump_image "@OUT@/stack_frame_a.bin" 0x{STACK_FRAME_ADDR:08X} {STACK_FRAME_BYTES}
    dump_image "@OUT@/stack_frame_b.bin" 0x{STACK_FRAME_ADDR:08X} {STACK_FRAME_BYTES}
    dump_image "@OUT@/startup_page.bin" 0 {PAGE_SIZE}
    echo "Q_DONE"
""",
    )
    analysis = analyze_capture_dir(where, page, labels)
    claim_json(where / "result.json", analysis)
    print(
        json.dumps(
            {
                "stem": STEM,
                "status": analysis["status"],
                "passed": analysis["passed"],
                "runtime_entry": analysis["runtime_entry"],
                "direct_stack_frame_hex": analysis["direct_stack_frame_hex"],
                "checks": analysis["checks"],
                "metrics": analysis["metrics"],
            },
            indent=2,
            ensure_ascii=False,
        ),
        flush=True,
    )
    if not analysis["passed"]:
        raise RuntimeError(f"CY63300 Item 1 SEHTAG HW failed checks: {analysis['checks']}")
    return analysis


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="CY63300 Item 1 Layer-4 SEHTAG Hardware Full-Protection runner")
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("build")

    for act in ("preflight", "program", "cold", "restore"):
        p = sub.add_parser(act)
        p.add_argument("build_dir", type=Path)
        if act != "preflight":
            p.add_argument("run", type=Path)
        p.add_argument(
            "--authorize-gate2",
            action="store_true",
            help="Explicit Gate 2 authorization flag (required to permit hardware access).",
        )

    args = parser.parse_args(argv)
    if args.action == "build":
        build()
        return

    page, labels, _manifest = verified_build(args.build_dir)
    if not args.authorize_gate2:
        raise RuntimeError(
            f"REFUSED: Board action `{args.action}` requires explicit Gate 2 authorization (--authorize-gate2). "
            "No hardware debugger was contacted."
        )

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
        sample_cold_boot(cold, debug_process_running, run, page, labels, stage="cold")
    elif args.action == "restore":
        require_probe_idle()
        cold.restore(run, tcl, original, image)


if __name__ == "__main__":
    main()
