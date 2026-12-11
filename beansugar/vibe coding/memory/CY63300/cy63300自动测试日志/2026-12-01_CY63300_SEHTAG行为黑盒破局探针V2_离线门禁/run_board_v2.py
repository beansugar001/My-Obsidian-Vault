"""CY63300 SEHTAG Behavior Black-Box Breakthrough Probe V2
Offline Gate 1 build, automated 8-ironclad-rules static disassembly audit (with explicit
3-opcode SEHTAG whitelist 0x7B/0x6B/0x5B + 0x004 catcher verification), 3-mode
Repo_Fanglongrui/rtl cycle-accurate simulation (`normal_plm`, `zero_lw_plm_model`,
`hardcoded_vec004_model`), comprehensive diagnostic classifier (including direct SRAM
zero-commit hard-freeze detection), and silicon-safe Gate 2 board runner.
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
MAILBOX_WORDS = 24
COMPLETE_IDX = 23

PROBE_A_SLOT_ADDR = 0x2000F180
PROBE_A_SLOT_BYTES = 4
PROBE_B_SLOTS_ADDR = 0x2000F200
PROBE_B_SLOTS_BYTES = 24  # 6 words: +0x00, +0x04(B1), +0x08, +0x0C, +0x10(B2_0), +0x14(B2_1)

MAGIC_ID = 0x53454832  # "SEH2"
VERSION = 2
PROBE_A_INIT = 0x11223344
PROBE_A_POISON = 0xDEADBEEF
PROBE_B1_INIT = 0x11112222
PROBE_B1_WRITE = 0x55667788
PROBE_B2_INIT0 = 0xCAFEBABE
PROBE_B2_INIT1 = 0xCAFEBABF
PROBE_B2_WRITE = 0xBAD0BEEF
OBJ_BASE = 0x2000F200
OBJ_BOUND = 0x2000F20F

FORBIDDEN_SUBWORD = {"sb", "sh", "lb", "lh", "lbu", "lhu"}
STANDARD_RET_WORD = 0x00008067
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

SOURCE_NAME = "sehtag_behavior_probe_v2.S"
STEM = "sehtag_behavior_probe_v2"
CANDIDATE_NAME = "candidate_sehtag_behavior_probe_v2.bin"
TESTBENCH_NAME = "tb_sehtag_probe_v2.sv"

REQUIRED_LABELS = (
    "_start",
    "after_b1",
    "after_b2",
    "after_a",
    "sehtag_trap",
    "trap_at_004",
    "trap_common",
    "park_entry",
    "park",
)

MAILBOX_FIELDS = (
    "magic",           # [00] 0x00
    "version",         # [01] 0x04
    "entry",           # [02] 0x08
    "mtvec_installed", # [03] 0x0C
    "stage_reached",   # [04] 0x10
    "plm_lw_base",     # [05] 0x14
    "plm_lw_bound",    # [06] 0x18
    "b1_mtvec_cnt",    # [07] 0x1C
    "b1_vec004_cnt",   # [08] 0x20
    "b1_mcause",       # [09] 0x24
    "b1_word_after",   # [10] 0x28
    "b2_mtvec_cnt",    # [11] 0x2C
    "b2_vec004_cnt",   # [12] 0x30
    "b2_mcause",       # [13] 0x34
    "b2_word0_after",  # [14] 0x38
    "b2_word1_after",  # [15] 0x3C
    "a_mtvec_cnt",     # [16] 0x40
    "a_vec004_cnt",    # [17] 0x44
    "a_mcause",        # [18] 0x48
    "a_slot_after",    # [19] 0x4C
    "mtvec_orig",      # [20] 0x50
    "mtvec_restored",  # [21] 0x54
    "csr_803_final",   # [22] 0x58
    "complete",        # [23] 0x5C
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
    """Enforce ALL 8 CY63300 silicon ironclad rules + 3-opcode SEHTAG whitelist + V2 0x004 catcher."""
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
    mcycle_hits = []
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
                raise RuntimeError(f"WRTAG at 0x{addr:03x} violates tinyriscv.v:957 rs1==rd requirement: {custom}")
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
            if word != STANDARD_RET_WORD:
                non_ra_jr_hits.append(f"0x{addr:03x}: 0x{word:08x} {mnem} {ops}")

        if mnem.startswith("csr") or opcode == 0x73:
            csr_num = (word >> 20) & 0xFFF
            if csr_num in (0xB00, 0xB80) or re.search(r"\bmcycleh?\b", ops):
                mcycle_hits.append(f"0x{addr:03x}: {mnem} {ops}")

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
        raise RuntimeError(f"Ironclad #8 violation (non-standard ret jr/jalr): {non_ra_jr_hits}")
    if mcycle_hits:
        raise RuntimeError(f"Ironclad #2 violation (`mcycle` 0xB00 usage): {mcycle_hits}")
    if not complete_clear_found:
        raise RuntimeError(f"Ironclad #8 violation: `_start` must clear `sw zero,{expected_complete_off}(s0)` right after 0x004 catcher")

    # V2-specific 0x004 catcher & dual trap-entry safety verification
    if inst_by_addr.get(0x004, (None,))[0] != CSRR_T0_803_WORD:
        raise RuntimeError(f"V2 catcher violation: 0x004 != csrr t0, 0x803 (got {inst_by_addr.get(0x004)})")
    bnez_entry = inst_by_addr.get(0x008)
    if not bnez_entry or bnez_entry[1] != "bne" or f"{labels['trap_at_004']:x}" not in bnez_entry[2]:
        raise RuntimeError(f"V2 catcher violation: 0x008 != bnez t0, trap_at_004 (got {bnez_entry})")
    if inst_by_addr.get(labels["sehtag_trap"], (None,))[0] != CSRW_803_ZERO_WORD:
        raise RuntimeError("Safety violation: first inst at `sehtag_trap` must be `csrw 0x803, zero` (0x80301073)")
    if inst_by_addr.get(labels["trap_at_004"], (None,))[0] != CSRW_803_ZERO_WORD:
        raise RuntimeError("Safety violation: first inst at `trap_at_004` must be `csrw 0x803, zero` (0x80301073)")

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
    for sym in ("sehtag_trap", "after_b1", "after_b2", "after_a"):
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
        "mcycle_usage_count": 0,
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


def diagnose_probe_v2(
    words: list[int],
    labels: dict[str, int],
    *,
    direct_sram: dict[str, int] | None = None,
    snapshots_match: bool = True,
    sram_snapshots_match: bool = True,
    startup_page_match: bool = True,
    evidence_layer: str = "rtl",
) -> dict:
    """Classify V2 24-word mailbox + direct SRAM target slots into decisive SEHTAG diagnosis."""
    if len(words) != MAILBOX_WORDS:
        raise RuntimeError(f"Expected {MAILBOX_WORDS} mailbox words, got {len(words)}")
    rec = dict(zip(MAILBOX_FIELDS, words))
    entry = rec["entry"]
    exp_trap = (entry + labels["sehtag_trap"]) & 0xFFFFFFFF

    # Direct SRAM target slots (authoritative even if CPU froze before updating mailbox!)
    if direct_sram is None:
        direct_sram = {
            "sram_probe_a": rec["a_slot_after"],
            "sram_b1": rec["b1_word_after"],
            "sram_b2_0": rec["b2_word0_after"],
            "sram_b2_1": rec["b2_word1_after"],
        }

    base_integrity_checks = {
        "snapshots_match": snapshots_match,
        "sram_snapshots_match": sram_snapshots_match,
        "startup_page_match": startup_page_match,
        "magic_and_version_ok": rec["magic"] == MAGIC_ID and rec["version"] == VERSION,
        "entry_aligned_ok": (entry & 0xFF) == 0,
        "mtvec_installed_ok": rec["mtvec_installed"] == exp_trap,
    }
    full_completion_checks = {
        "stage_reached_5": rec["stage_reached"] == 5,
        "complete_ok": rec["complete"] == 1,
        "mtvec_restored_ok": rec["mtvec_restored"] == rec["mtvec_orig"],
        "csr_803_final_zero": rec["csr_803_final"] == 0,
    }
    base_ok = all(base_integrity_checks.values())
    completed_ok = base_ok and all(full_completion_checks.values())

    stage = rec["stage_reached"]

    # PLM LW observation (non-gating)
    if stage >= 2:
        if rec["plm_lw_base"] == OBJ_BASE and rec["plm_lw_bound"] == OBJ_BOUND:
            plm_lw_obs = "PLM_LW_READABLE"
        elif rec["plm_lw_base"] == 0 and rec["plm_lw_bound"] == 0:
            plm_lw_obs = "PLM_LW_ZERO_MODEL"
        else:
            plm_lw_obs = "PLM_LW_OTHER"
    else:
        plm_lw_obs = "PLM_LW_NOT_REACHED"

    # Direct SRAM facts
    sram_b1_written = (direct_sram["sram_b1"] == PROBE_B1_WRITE)
    sram_b1_intact = (direct_sram["sram_b1"] == PROBE_B1_INIT)
    sram_b2_same_cycle_blocked = (
        direct_sram["sram_b2_0"] == PROBE_B2_INIT0 and direct_sram["sram_b2_1"] == PROBE_B2_INIT1
    )
    sram_b2_1cyc_blocked = (
        direct_sram["sram_b2_0"] == PROBE_B2_WRITE and direct_sram["sram_b2_1"] == PROBE_B2_INIT1
    )
    sram_b2_both_written = (
        direct_sram["sram_b2_0"] == PROBE_B2_WRITE and direct_sram["sram_b2_1"] == PROBE_B2_WRITE
    )
    sram_a_intact = (direct_sram["sram_probe_a"] == PROBE_A_INIT)
    sram_a_poisoned = (direct_sram["sram_probe_a"] == PROBE_A_POISON)

    b2_timing_mode = (
        "SAME_CYCLE_COMBINATIONAL" if sram_b2_same_cycle_blocked else
        "1CYC_REGISTERED_BNBCACHE" if sram_b2_1cyc_blocked else
        "UNBLOCKED" if sram_b2_both_written else
        "OTHER"
    )

    # Decisive branch classification
    if not base_ok:
        diagnosis_code = "TRANSPORT_OR_BOOT_INTEGRITY_FAIL"
        diagnosis_summary = "Mailbox/SRAM double-read, startup_page, magic, or mtvec_installed check failed."
    elif completed_ok:
        b1_allowed = (rec["b1_mtvec_cnt"] == 0 and rec["b1_vec004_cnt"] == 0 and sram_b1_written)
        b1_rejected = ((rec["b1_mtvec_cnt"] >= 1 or rec["b1_vec004_cnt"] >= 1) and sram_b1_intact)
        b2_via_mtvec = (rec["b2_mtvec_cnt"] >= 1 and rec["b2_vec004_cnt"] == 0 and rec["b2_mcause"] == 5 and (sram_b2_same_cycle_blocked or sram_b2_1cyc_blocked))
        b2_via_vec004 = (rec["b2_vec004_cnt"] >= 1 and rec["b2_mtvec_cnt"] == 0 and rec["b2_mcause"] == 5 and (sram_b2_same_cycle_blocked or sram_b2_1cyc_blocked))
        a_rejected = ((rec["a_mtvec_cnt"] >= 1 or rec["a_vec004_cnt"] >= 1) and rec["a_mcause"] == 5 and sram_a_intact)

        if b1_allowed and b2_via_mtvec and a_rejected:
            diagnosis_code = "B1_ALLOWED_B2_REJECTED_VIA_MTVEC"
            diagnosis_summary = (
                f"FULL SEHTAG BREAKTHROUGH via mtvec ({b2_timing_mode}): B1 legal write allowed, "
                "B2 OOB write rejected (mcause=5), Probe A untagged write rejected (mcause=5), all 5 stages completed."
            )
        elif b1_allowed and b2_via_vec004 and a_rejected:
            diagnosis_code = "B1_ALLOWED_B2_REJECTED_VIA_VEC004"
            diagnosis_summary = (
                f"FULL SEHTAG BREAKTHROUGH via 0x004 hardcoded catcher ({b2_timing_mode}): B1 legal write allowed, "
                "B2 OOB write & Probe A untagged write jumped to 0x004 (mcause=5), safely caught & completed all 5 stages!"
            )
        elif b1_rejected:
            diagnosis_code = "B1_REJECTED_REG_MISMATCH_ZERO_COMMIT"
            diagnosis_summary = (
                "SEHTAG checker alive and returned via trap catcher, but B1 legal in-bounds write was rejected with zero commit "
                "(WRPLM/LDBNB/WRTAG registration chain or PLM mapping differs on silicon)."
            )
        elif b1_allowed and sram_b2_both_written and a_rejected:
            diagnosis_code = "B1_ALLOWED_B2_UNBLOCKED_A_REJECTED"
            diagnosis_summary = "B1 allowed and Probe A rejected, but B2 OOB writes both committed without trap."
        elif sram_a_poisoned and rec["a_mtvec_cnt"] == 0 and rec["a_vec004_cnt"] == 0:
            diagnosis_code = "CHECKER_NOT_TRIGGERED"
            diagnosis_summary = "All 5 stages completed, but Probe A wrote 0xDEADBEEF with 0 traps — CSR 0x803 did not trigger."
        else:
            diagnosis_code = "ANOMALOUS_COMPLETED_STATE"
            diagnosis_summary = "All 5 stages completed with mixed/unexpected trap or SRAM outcomes; inspect raw words."
    else:
        # Did not reach complete==1 -> use stage_reached + direct SRAM zero-commit proof!
        if stage == 3 and sram_b1_written and (sram_b2_same_cycle_blocked or sram_b2_1cyc_blocked):
            diagnosis_code = "B1_ALLOWED_B2_HARD_FREEZE_ZERO_COMMIT"
            diagnosis_summary = (
                f"DECISIVE SILICON PROOF ({b2_timing_mode}): Registration + B1 legal write SUCCEEDED (0x2000F204=0x55667788, "
                "stage_reached=3), then B2 OOB write triggered hardware violation freeze with ZERO COMMIT to blocked OOB slot!"
            )
        elif stage == 4 and sram_b1_written and sram_b2_both_written and sram_a_intact:
            diagnosis_code = "B1_ALLOWED_B2_UNBLOCKED_A_HARD_FREEZE_ZERO_COMMIT"
            diagnosis_summary = (
                "B1 allowed (stage_reached=4), B2 OOB unblocked, and Probe A untagged write froze hardware with ZERO COMMIT (0x2000F180=0x11223344)."
            )
        elif stage == 2 and sram_b1_intact:
            diagnosis_code = "B1_REJECTED_REG_MISMATCH_ZERO_COMMIT"
            diagnosis_summary = (
                "Registration reached stage_reached=2, then B1 under CSR 0x803=1 triggered hardware freeze with ZERO COMMIT "
                "(0x2000F204 remained 0x11112222) — checker alive, registration chain differs on silicon."
            )
        elif stage == 1:
            diagnosis_code = "HALTED_IN_STAGE2_REGISTRATION"
            diagnosis_summary = "Reached stage_reached=1 (all 4 slots prefilled), halted inside Stage 2 WRPLM/LDBNB/WRTAG chain."
        else:
            diagnosis_code = "ANOMALOUS_PARTIAL_HALT"
            diagnosis_summary = f"Halted at stage_reached={stage} before complete=1; inspect mailbox and direct SRAM words."

    return {
        "stem": STEM,
        "evidence_layer": evidence_layer,
        "base_integrity_ok": base_ok,
        "completed_ok": completed_ok,
        "stage_reached": stage,
        "diagnosis_code": diagnosis_code,
        "diagnosis_summary": diagnosis_summary,
        "b2_timing_mode": b2_timing_mode,
        "plm_lw_observation": plm_lw_obs,
        "runtime_entry": f"0x{entry:08X}",
        "expected_runtime_targets": {
            "sehtag_trap": f"0x{exp_trap:08X}",
            "trap_at_004": f"0x{(entry + labels['trap_at_004']) & 0xFFFFFFFF:08X}",
            "after_b1": f"0x{(entry + labels['after_b1']) & 0xFFFFFFFF:08X}",
            "after_b2": f"0x{(entry + labels['after_b2']) & 0xFFFFFFFF:08X}",
            "after_a": f"0x{(entry + labels['after_a']) & 0xFFFFFFFF:08X}",
        },
        "base_integrity_checks": base_integrity_checks,
        "full_completion_checks": full_completion_checks,
        "direct_sram_hex": {k: f"0x{v:08X}" for k, v in direct_sram.items()},
        "direct_sram_dec": direct_sram,
        "mailbox_hex": {k: f"0x{v:08X}" for k, v in rec.items()},
        "mailbox_dec": rec,
    }


def analyze_capture_dir(
    where: Path,
    expected_page: bytes,
    labels: dict[str, int],
    *,
    evidence_layer: str = "cy63300_silicon_cold_boot_v2",
) -> dict:
    mb_bytes = MAILBOX_WORDS * 4
    mb_a = (where / "mailbox_a.bin").read_bytes()
    mb_b = (where / "mailbox_b.bin").read_bytes()
    pa_a = (where / "probe_a_slot_a.bin").read_bytes()
    pa_b = (where / "probe_a_slot_b.bin").read_bytes()
    pb_a = (where / "probe_b_slots_a.bin").read_bytes()
    pb_b = (where / "probe_b_slots_b.bin").read_bytes()
    startup_page = (where / "startup_page.bin").read_bytes()

    if len(mb_a) != mb_bytes or len(mb_b) != mb_bytes:
        raise RuntimeError(f"Unexpected mailbox dump sizes: {len(mb_a)}, {len(mb_b)} (expected {mb_bytes})")
    if len(pa_a) != PROBE_A_SLOT_BYTES or len(pa_b) != PROBE_A_SLOT_BYTES:
        raise RuntimeError(f"Unexpected probe_a_slot sizes: {len(pa_a)}, {len(pa_b)}")
    if len(pb_a) != PROBE_B_SLOTS_BYTES or len(pb_b) != PROBE_B_SLOTS_BYTES:
        raise RuntimeError(f"Unexpected probe_b_slots sizes: {len(pb_a)}, {len(pb_b)}")

    words = list(struct.unpack(f"<{MAILBOX_WORDS}I", mb_a))
    (sram_a,) = struct.unpack("<I", pa_a)
    pb_words = struct.unpack("<6I", pb_a)
    direct_sram = {
        "sram_probe_a": sram_a,
        "sram_b1": pb_words[1],    # 0x2000F204
        "sram_b2_0": pb_words[4],  # 0x2000F210
        "sram_b2_1": pb_words[5],  # 0x2000F214
    }

    return diagnose_probe_v2(
        words,
        labels,
        direct_sram=direct_sram,
        snapshots_match=(mb_a == mb_b),
        sram_snapshots_match=(pa_a == pa_b and pb_a == pb_b),
        startup_page_match=(startup_page == expected_page),
        evidence_layer=evidence_layer,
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
    ]
    sim_out = run_cmd(vvp_cmd, run_dir, f"sim_mode{mode}_{mode_name}.log", env=env).replace("\r\n", "\n")

    words = []
    for idx in range(MAILBOX_WORDS):
        m = re.search(rf"^MAILBOX\[{idx:02d}\]=0x([0-9a-fA-F]{{8}})$", sim_out, re.M)
        if not m:
            raise RuntimeError(f"Missing MAILBOX[{idx:02d}] in mode{mode}_{mode_name}")
        words.append(int(m.group(1), 16))

    def _grab(pattern: str, name: str) -> str:
        m = re.search(pattern, sim_out, re.M)
        if not m:
            raise RuntimeError(f"Missing {name} in mode{mode}_{mode_name}")
        return m.group(1)

    direct_sram = {
        "sram_probe_a": int(_grab(r"^SRAM_PROBE_A=0x([0-9a-fA-F]{8})$", "SRAM_PROBE_A"), 16),
        "sram_b1": int(_grab(r"^SRAM_B1=0x([0-9a-fA-F]{8})$", "SRAM_B1"), 16),
        "sram_b2_0": int(_grab(r"^SRAM_B2_0=0x([0-9a-fA-F]{8})$", "SRAM_B2_0"), 16),
        "sram_b2_1": int(_grab(r"^SRAM_B2_1=0x([0-9a-fA-F]{8})$", "SRAM_B2_1"), 16),
    }

    trace_lines = [ln for ln in sim_out.splitlines() if ln.startswith("TRACE ")]
    analysis = diagnose_probe_v2(
        words,
        labels,
        direct_sram=direct_sram,
        evidence_layer=f"rtl_repo_fanglongrui_v2_mode{mode}_{mode_name}",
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

    expected_diag = (
        "B1_ALLOWED_B2_REJECTED_VIA_VEC004" if mode == 3 else "B1_ALLOWED_B2_REJECTED_VIA_MTVEC"
    )
    expected_lw = "PLM_LW_ZERO_MODEL" if mode == 2 else "PLM_LW_READABLE"
    if (
        not analysis["completed_ok"]
        or not analysis["ra_equals_park"]
        or analysis["diagnosis_code"] != expected_diag
        or analysis["plm_lw_observation"] != expected_lw
    ):
        raise RuntimeError(
            f"RTL mode{mode}_{mode_name} failed verification: "
            f"diag={analysis['diagnosis_code']} (exp {expected_diag}), plm_lw={analysis['plm_lw_observation']}"
        )
    return analysis


def build() -> Path:
    """Gate 1 strictly offline V2 build + 8-ironclad-rules audit + 3-mode Repo_Fanglongrui RTL sim."""
    run_dir = HERE / "builds" / ("v2_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f"))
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

    sim_m1 = run_rtl_sim(run_dir, 1, "normal_plm", labels)
    sim_m2 = run_rtl_sim(run_dir, 2, "zero_lw_plm_model", labels)
    sim_m3 = run_rtl_sim(run_dir, 3, "hardcoded_vec004_model", labels)

    page = raw_bin.ljust(PAGE_SIZE, b"\xff")
    (run_dir / CANDIDATE_NAME).write_bytes(page)
    write_json(run_dir / "sim_mode1_normal_plm_analysis.json", sim_m1)
    write_json(run_dir / "sim_mode2_zero_lw_plm_model_analysis.json", sim_m2)
    write_json(run_dir / "sim_mode3_hardcoded_vec004_model_analysis.json", sim_m3)

    manifest = {
        "item": "CY63300_SEHTAG_behavior_blackbox_probe_v2",
        "layout_strategy": "single_page_512B_v2 (0x004 catcher + prefill-all + B1->B2->A + stepping stage_reached)",
        "scope": "gate1_offline_only; 3-mode Repo_Fanglongrui/rtl cycle-accurate sims verified; 0 hardware calls",
        "source": SOURCE_NAME,
        "candidate_name": CANDIDATE_NAME,
        "code_bytes": len(raw_bin),
        "instruction_count": static["instruction_count"],
        "page_bytes": len(page),
        "page_sha256": digest(page),
        "binary_sha256": digest(raw_bin),
        "source_sha256": file_hash(src_path),
        "testbench_sha256": file_hash(HERE / TESTBENCH_NAME),
        "runner_sha256": file_hash(HERE / "run_board_v2.py"),
        "rtl_repo_fanglongrui": str(SEHTAG_RTL),
        "rtl_repo_fanglongrui_commit": sehtag_commit,
        "simulation": "PASS",
        "static_audit": static,
        "mode1_normal_plm_diagnosis": sim_m1["diagnosis_code"],
        "mode2_zero_lw_plm_model_diagnosis": sim_m2["diagnosis_code"],
        "mode3_hardcoded_vec004_model_diagnosis": sim_m3["diagnosis_code"],
        "tri_mode_ra_equals_park": (sim_m1["ra_equals_park"] and sim_m2["ra_equals_park"] and sim_m3["ra_equals_park"]),
    }
    claim_json(run_dir / "manifest.json", manifest)

    print(
        f"PASS_OFFLINE_V2 [{STEM}] {len(raw_bin)} B ({static['instruction_count']} insts), "
        f"page_SHA256={manifest['page_sha256']}, "
        f"m1={sim_m1['diagnosis_code']}, m2={sim_m2['diagnosis_code']}, m3={sim_m3['diagnosis_code']}, "
        f"ra==park={manifest['tri_mode_ra_equals_park']}",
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
    """Single halt window double-read of mailbox + direct SRAM target slots + startup_page (ZERO resume)."""
    mb_bytes = MAILBOX_WORDS * 4
    require_probe_idle()
    if debug_process_running():
        raise RuntimeError("Stop other debug clients before sampling the target mailbox")
    if not (run / "program_verified.json").is_file() or not (run / "restore_pending.json").is_file():
        raise RuntimeError("No verified unrestored SEHTAG probe V2 image in this run")
    where = run / stage
    if where.exists():
        raise RuntimeError(f"Capture stage `{stage}` already attempted")
    cold.board.run_ocd(
        where,
        f"""
    dump_image "@OUT@/mailbox_a.bin" 0x{MAILBOX_ADDR:08X} {mb_bytes}
    dump_image "@OUT@/mailbox_b.bin" 0x{MAILBOX_ADDR:08X} {mb_bytes}
    dump_image "@OUT@/probe_a_slot_a.bin" 0x{PROBE_A_SLOT_ADDR:08X} {PROBE_A_SLOT_BYTES}
    dump_image "@OUT@/probe_a_slot_b.bin" 0x{PROBE_A_SLOT_ADDR:08X} {PROBE_A_SLOT_BYTES}
    dump_image "@OUT@/probe_b_slots_a.bin" 0x{PROBE_B_SLOTS_ADDR:08X} {PROBE_B_SLOTS_BYTES}
    dump_image "@OUT@/probe_b_slots_b.bin" 0x{PROBE_B_SLOTS_ADDR:08X} {PROBE_B_SLOTS_BYTES}
    dump_image "@OUT@/startup_page.bin" 0 {PAGE_SIZE}
    echo "Q_DONE"
""",
    )
    analysis = analyze_capture_dir(where, page, labels, evidence_layer="cy63300_silicon_cold_boot_v2")
    claim_json(where / "result.json", analysis)
    print(
        json.dumps(
            {
                "stem": STEM,
                "base_integrity_ok": analysis["base_integrity_ok"],
                "completed_ok": analysis["completed_ok"],
                "stage_reached": analysis["stage_reached"],
                "diagnosis_code": analysis["diagnosis_code"],
                "diagnosis_summary": analysis["diagnosis_summary"],
                "b2_timing_mode": analysis["b2_timing_mode"],
                "plm_lw_observation": analysis["plm_lw_observation"],
                "direct_sram_hex": analysis["direct_sram_hex"],
            },
            indent=2,
            ensure_ascii=False,
        ),
        flush=True,
    )
    if not analysis["base_integrity_ok"]:
        raise RuntimeError(f"CY63300 V2 capture failed base integrity checks: {analysis['base_integrity_checks']}")
    return analysis


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="CY63300 SEHTAG Behavior Black-Box Probe V2 runner")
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
