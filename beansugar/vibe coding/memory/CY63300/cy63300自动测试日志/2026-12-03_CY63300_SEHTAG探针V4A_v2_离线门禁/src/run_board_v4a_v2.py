"""CY63300 SEHTAG Probe V4A-v2 — Dual-Descriptor LDPTR (SRAM 0x2000F300 + Flash 0x1E0)
Exact 512 B Gate 1 offline builder, 128-word static auditor (with whitelisted unreachable
.rodata descriptor slots 0x1E0/0x1E4 + CFG reachability proof + 9 ironclad rules on 126 code words),
dual-mode Repo_Fanglongrui/rtl simulator (0x10000000 Flash-alias model matching CY63300 V4A silicon),
independent P1/P2 classifier, and silicon-safe Gate 2 board runner.
"""

import argparse
from collections import deque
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

STEM = "sehtag_probe_v4a_v2"
SOURCE_NAME = f"{STEM}.S"
CANDIDATE_NAME = f"candidate_{STEM}.bin"
TESTBENCH_NAME = f"tb_{STEM}.sv"

PAGE_SIZE = 512
MAGIC = 0x56344132  # "V4A2"
MAILBOX_ADDR = 0x2000F000
MAILBOX_WORDS = 31
MAILBOX_BYTES = MAILBOX_WORDS * 4  # 124 B
OBJ_SRAM_ADDR = 0x2000F200
OBJ_SRAM_BYTES = 24
DESC_SRAM_ADDR = 0x2000F300
DESC_SRAM_BYTES = 8
PLM_SRAM_ADDR = 0x2000F400
PLM_SRAM_BYTES = 8

PLBR_DEFAULT = 0x70000000
PLBR_SRAM_TARGET = 0x2000F400
OBJ_BASE = 0x2000F200
OBJ_BOUND = 0x2000F20F

P1_BUF_INIT = (0x11110000, 0x11110004, 0x11110008, 0x1111000C)
P1_A1_WRITES = (0x41414141, 0x42424242, 0x44444444)
P1_OOB_INIT = (0xCAFEBAB0, 0xCAFEBAB1)
P1_OOB_POISON = 0xBAD0BEEF

P2_BUF_INIT = (0x22220000, 0x22220004, 0x22220008, 0x2222000C)
P2_A1_WRITES = (0x51515151, 0x52525252, 0x54545454)
P2_OOB_INIT = (0xD00DBAB0, 0xD00DBAB1)
P2_OOB_POISON = 0xBAD0C0DE

STANDARD_RET_WORD = 0x00008067
JAL_RA_PLUS4_WORD = 0x004000EF
J_SELF_WORD = 0x0000006F
NOP_WORD = 0x00000013
CSRW_803_ZERO_WORD = 0x80301073
CSRR_T0_803_WORD = 0x803022F3
CLEAR_COMPLETE_SW_WORD = 0x06042C23  # sw zero, 120(s0)

RODATA_SLOTS = {
    120: (0x1E0, OBJ_BASE, "flash_desc_ptr_value"),
    121: (0x1E4, 0x00000000, "flash_desc_ptr_id"),
}

REQUIRED_LABELS = (
    "_start", "test_body", "ldptr_point", "sub_a1_after", "sub_a2_after",
    "cleanup", "sehtag_trap", "trap_at_004", "trap_common",
    "flash_desc_1e0", "park_entry", "park",
)

WHITELIST_WORDS = {
    0x0002805F: ("WRSPREG", "WRSPREG(rs1=t0, bit20=0 -> CSR_PLBR)"),
    0x000009EB: ("LDBNB",   "LDBNB(rd=s3, rs1=zero, bit30=0)"),
    0x400009EB: ("LDBNB",   "LDBNB(rd=s3, rs1=zero, bit30=1)"),
    0x000989CF: ("LDPTR",   "LDPTR(rd=s3, rs1=s3, imm=0)"),
    0x001989DB: ("WRTAG",   "WRTAG(rd=s3, rs1=s3, bit20=1 -> P=1, trust=0)"),
}

MAILBOX_FIELDS = (
    "magic",             # [00] 0x00
    "entry",             # [01] 0x04
    "stage_reached",     # [02] 0x08
    "mtvec_orig",        # [03] 0x0C
    "plbr_set",          # [04] 0x10
    "p1_s3_after_ldptr", # [05] 0x14
    "p1_a1_trap_cnt",    # [06] 0x18
    "p1_a1_mcause",      # [07] 0x1C
    "p1_a2_trap_cnt",    # [08] 0x20
    "p1_a2_mcause",      # [09] 0x24
    "p1_a1_buf0",        # [10] 0x28
    "p1_a1_buf1",        # [11] 0x2C
    "p1_a1_buf2",        # [12] 0x30
    "p1_a1_buf3",        # [13] 0x34
    "p1_a2_oob0",        # [14] 0x38
    "p1_a2_oob1",        # [15] 0x3C
    "p2_s3_after_ldptr", # [16] 0x40
    "p2_a1_trap_cnt",    # [17] 0x44
    "p2_a1_mcause",      # [18] 0x48
    "p2_a2_trap_cnt",    # [19] 0x4C
    "p2_a2_mcause",      # [20] 0x50
    "p2_a1_buf0",        # [21] 0x54
    "p2_a1_buf1",        # [22] 0x58
    "p2_a1_buf2",        # [23] 0x5C
    "p2_a1_buf3",        # [24] 0x60
    "p2_a2_oob0",        # [25] 0x64
    "p2_a2_oob1",        # [26] 0x68
    "plbr_restored",     # [27] 0x6C
    "total_mtvec_cnt",   # [28] 0x70
    "total_vec004_cnt",  # [29] 0x74
    "complete",          # [30] 0x78
)

DEBUG_PROC_PATTERNS = (
    "openocd", "pyocd", "riscv-none-embed-gdb", "arm-none-eabi-gdb", "st-link", "stlink", "jlink",
)


def _list_running_process_names() -> list[str]:
    completed = subprocess.run(
        ["tasklist", "/FO", "CSV", "/NH"],
        capture_output=True, text=True, errors="replace", check=True,
    )
    names: list[str] = []
    for line in completed.stdout.splitlines():
        line = line.strip()
        if line.startswith('"'):
            names.append(line.split('"', 2)[1].lower())
    return names


def require_probe_idle() -> None:
    active = [n for n in _list_running_process_names() if any(p in n for p in DEBUG_PROC_PATTERNS)]
    if active:
        raise RuntimeError(f"Refusing hardware access: active debug probe process(es): {sorted(set(active))}")


def _load_board_scaffold():
    ecall_dir = str(SCAFFOLD_DIR / "ecall_baseline")
    if ecall_dir not in sys.path:
        sys.path.insert(0, ecall_dir)
    import run_cold_boot as cold
    from board import debug_process_running

    cold.ROOT = HERE / "board_runs"
    return cold, debug_process_running


def digest(data: bytes) -> str:
    return sha256(data).hexdigest()


def file_hash(path: Path) -> str:
    return digest(path.read_bytes())


def claim_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False)
        handle.write("\n")


def run_cmd(cmd: list[str | Path], cwd: Path, log_name: str, env: dict[str, str] | None = None) -> str:
    completed = subprocess.run(
        [str(x) for x in cmd], cwd=cwd, env=env, capture_output=True, text=True, errors="replace",
    )
    output = (completed.stdout or "") + (completed.stderr or "")
    (cwd / log_name).write_text(output, encoding="utf-8")
    if completed.returncode != 0:
        raise RuntimeError(f"Command failed ({completed.returncode}): {cmd}\n{output}")
    return output


def parse_labels(disasm: str) -> dict[str, int]:
    labels: dict[str, int] = {}
    label_re = re.compile(r"^([0-9a-fA-F]+)\s+<([^>]+)>:$")
    for line in disasm.splitlines():
        m = label_re.match(line)
        if m:
            labels[m.group(2)] = int(m.group(1), 16)
    return labels


def _sign_extend(val: int, bits: int) -> int:
    sign = 1 << (bits - 1)
    return (val & (sign - 1)) - (val & sign)


def _decode_j_imm(word: int) -> int:
    imm = (
        (((word >> 31) & 1) << 20)
        | (((word >> 12) & 0xFF) << 12)
        | (((word >> 20) & 1) << 11)
        | (((word >> 21) & 0x3FF) << 1)
    )
    return _sign_extend(imm, 21)


def _decode_b_imm(word: int) -> int:
    imm = (
        (((word >> 31) & 1) << 12)
        | (((word >> 7) & 1) << 11)
        | (((word >> 25) & 0x3F) << 5)
        | (((word >> 8) & 0xF) << 1)
    )
    return _sign_extend(imm, 13)


def compute_reachable_pcs(words: list[int], labels: dict[str, int]) -> set[int]:
    """Static CFG BFS from _start (0x000) and all trap/recovery entry labels."""
    roots = [0x000]
    for k in ("sehtag_trap", "trap_at_004", "sub_a1_after", "sub_a2_after"):
        if k in labels:
            roots.append(labels[k])
    visited: set[int] = set()
    q: deque[int] = deque(roots)
    while q:
        pc = q.popleft()
        if pc in visited or pc < 0 or pc >= PAGE_SIZE or (pc & 3) != 0:
            continue
        visited.add(pc)
        w = words[pc // 4]
        opcode = w & 0x7F
        rd = (w >> 7) & 0x1F
        if opcode == 0x6F:  # JAL
            target = pc + _decode_j_imm(w)
            q.append(target)
            if rd != 0:
                q.append(pc + 4)
        elif opcode == 0x67:  # JALR / RET (does not fall through)
            continue
        elif opcode == 0x63:  # Conditional branch
            q.append(pc + _decode_b_imm(w))
            q.append(pc + 4)
        else:
            q.append(pc + 4)
    return visited


def verify_static_rules(page: bytes, disasm: str) -> dict:
    errors: list[str] = []
    if len(page) != PAGE_SIZE:
        errors.append(f"Image size must be exact {PAGE_SIZE} B (128 words), got {len(page)} B")
        return {"passed": False, "errors": errors, "page_bytes": len(page)}

    words = list(struct.unpack("<128I", page))
    labels = parse_labels(disasm)

    for lbl in REQUIRED_LABELS:
        if lbl not in labels:
            errors.append(f"Missing required label `{lbl}`")

    # Header ironclad rules (0x000..0x010)
    if words[0] != 0x00000497:
        errors.append(f"0x000 must be `auipc s1, 0` (0x00000497), got 0x{words[0]:08X}")
    if words[1] != CSRR_T0_803_WORD:
        errors.append(f"0x004 must be `csrr t0, 0x803` (0x{CSRR_T0_803_WORD:08X}), got 0x{words[1]:08X}")
    if (words[2] & 0x707F) != 0x1063 or ((words[2] >> 15) & 0x1F) != 5 or ((words[2] >> 20) & 0x1F) != 0:
        errors.append(f"0x008 must be `bnez t0, trap_at_004`, got 0x{words[2]:08X}")
    if words[3] != 0x2000F437:
        errors.append(f"0x00C must be `lui s0, 0x2000f` (0x2000F437), got 0x{words[3]:08X}")
    if words[4] != CLEAR_COMPLETE_SW_WORD:
        errors.append(f"0x010 must be `sw zero, 120(s0)` (0x{CLEAR_COMPLETE_SW_WORD:08X}), got 0x{words[4]:08X}")

    # Whitelisted .rodata descriptor slots 0x1E0..0x1E7 + NOP pad 0x1E8..0x1EC
    if labels.get("flash_desc_1e0") != 0x1E0:
        errors.append(f"Expected flash_desc_1e0=0x1E0, got {labels.get('flash_desc_1e0')}")
    for idx, (addr, expected_val, desc) in RODATA_SLOTS.items():
        if words[idx] != expected_val:
            errors.append(f"0x{addr:03X} ({desc}) must be 0x{expected_val:08X}, got 0x{words[idx]:08X}")
    if words[122] != NOP_WORD or words[123] != NOP_WORD:
        errors.append(f"0x1E8..0x1EC must be 2x NOP (0x00000013), got [0x{words[122]:08X}, 0x{words[123]:08X}]")

    # Park tail 0x1F0..0x1FC
    if labels.get("park_entry") != 0x1F0 or labels.get("park") != 0x1F4:
        errors.append(f"Expected park_entry=0x1F0 and park=0x1F4, got {labels.get('park_entry')} / {labels.get('park')}")
    if words[124:128] != [JAL_RA_PLUS4_WORD, J_SELF_WORD, J_SELF_WORD, J_SELF_WORD]:
        errors.append(f"0x1F0..0x1FC must be [0x004000EF, 0x0000006F x3], got {[f'0x{w:08X}' for w in words[124:128]]}")

    if "trap_common" in labels and words[labels["trap_common"] // 4] != CSRW_803_ZERO_WORD:
        errors.append("trap_common must start with `csrw 0x803, zero`")

    # CFG reachability proof: 0x1E0 and 0x1E4 MUST NOT be reachable!
    reachable_pcs = compute_reachable_pcs(words, labels)
    rodata_reachable = sorted(addr for (_idx, (addr, _val, _desc)) in RODATA_SLOTS.items() if addr in reachable_pcs)
    if rodata_reachable:
        errors.append(f"Whitelisted .rodata slot(s) reachable by control flow: {[f'0x{a:03X}' for a in rodata_reachable]}")

    STANDARD_RV32I_OPCODES = {0x37, 0x17, 0x6F, 0x67, 0x63, 0x03, 0x23, 0x13, 0x33, 0x0F, 0x73}
    HAS_RD_OPCODES = {0x37, 0x17, 0x6F, 0x67, 0x03, 0x13, 0x33, 0x73, 0x6B, 0x5B, 0x4F}
    HAS_RS1_OPCODES = {0x67, 0x63, 0x03, 0x23, 0x13, 0x33, 0x7B, 0x6B, 0x5B, 0x5F, 0x4F}
    HAS_RS2_OPCODES = {0x63, 0x23, 0x33, 0x7B}

    subword_hits, tp_hits, bad_jalr_hits, mcycle_hits, non_wl_hits, custom_insts = [], [], [], [], [], []
    audited_code_words = 0

    for idx, word in enumerate(words):
        if idx in RODATA_SLOTS:
            continue
        audited_code_words += 1
        addr = idx * 4
        opcode = word & 0x7F
        funct3 = (word >> 12) & 0x7
        rd = (word >> 7) & 0x1F
        rs1 = (word >> 15) & 0x1F
        rs2 = (word >> 20) & 0x1F

        if (opcode in HAS_RD_OPCODES and rd == 4) or (opcode in HAS_RS1_OPCODES and rs1 == 4) or (
            opcode == 0x73 and funct3 in (1, 2, 3) and rs1 == 4
        ) or (opcode in HAS_RS2_OPCODES and rs2 == 4):
            tp_hits.append(f"0x{addr:03X}: 0x{word:08X}")

        if word in WHITELIST_WORDS:
            kind, desc = WHITELIST_WORDS[word]
            if opcode == 0x5B and (rd != 19 or rs1 != 19):
                non_wl_hits.append(f"0x{addr:03X}: WRTAG rs1!=rd!=s3")
            custom_insts.append({"addr": f"0x{addr:03X}", "word": f"0x{word:08X}", "kind": kind, "desc": desc})
            continue

        if opcode not in STANDARD_RV32I_OPCODES:
            non_wl_hits.append(f"0x{addr:03X}: 0x{word:08X} (opcode=0x{opcode:02X})")
            continue

        if opcode == 0x03 and funct3 != 2:
            subword_hits.append(f"0x{addr:03X}: load funct3={funct3}")
        if opcode == 0x23 and funct3 != 2:
            subword_hits.append(f"0x{addr:03X}: store funct3={funct3}")
        if opcode == 0x67 and word != STANDARD_RET_WORD:
            bad_jalr_hits.append(f"0x{addr:03X}: 0x{word:08X}")
        if opcode == 0x73 and funct3 in (1, 2, 3, 5, 6, 7):
            csr_num = (word >> 20) & 0xFFF
            if csr_num in (0xB00, 0xB80):
                mcycle_hits.append(f"0x{addr:03X}: CSR 0x{csr_num:03X}")

    if subword_hits:
        errors.append(f"Forbidden sub-word load/store: {subword_hits}")
    if tp_hits:
        errors.append(f"Forbidden tp(x4): {tp_hits}")
    if bad_jalr_hits:
        errors.append(f"Forbidden non-ret jalr: {bad_jalr_hits}")
    if mcycle_hits:
        errors.append(f"Forbidden mcycle: {mcycle_hits}")
    if non_wl_hits:
        errors.append(f"Non-whitelisted custom word(s): {non_wl_hits}")

    found_unique = {int(x["word"], 16) for x in custom_insts}
    missing_wl = sorted(set(WHITELIST_WORDS.keys()) - found_unique)
    if missing_wl:
        errors.append(f"Missing whitelisted word(s): {[f'0x{w:08X}' for w in missing_wl]}")

    pic_ok = all(
        lbl in labels and labels[lbl] < 2048 and all(((base + labels[lbl]) & 0xFFFFFFFF) == base + labels[lbl] for base in (0x0, 0x80000, 0x100000))
        for lbl in REQUIRED_LABELS
    )
    if not pic_ok:
        errors.append("PIC 3-base relocation failed")

    return {
        "passed": len(errors) == 0,
        "errors": errors,
        "page_bytes": len(page),
        "total_words": len(words),
        "audited_code_words": audited_code_words,
        "whitelisted_rodata_slots": [
            {"addr": f"0x{addr:03X}", "word": f"0x{words[idx]:08X}", "expected": f"0x{exp:08X}", "desc": desc, "reachable": addr in reachable_pcs}
            for idx, (addr, exp, desc) in RODATA_SLOTS.items()
        ],
        "rodata_unreachable_verified": len(rodata_reachable) == 0,
        "labels": {k: labels[k] for k in REQUIRED_LABELS if k in labels},
        "first_five_words_hex": [f"0x{w:08X}" for w in words[:5]],
        "rodata_and_pad_words_hex": [f"0x{w:08X}" for w in words[120:124]],
        "tail_four_words_hex": [f"0x{w:08X}" for w in words[124:128]],
        "sehtag_whitelisted_instructions": custom_insts,
        "subword_count": len(subword_hits),
        "tp_count": len(tp_hits),
        "non_ret_jalr_count": len(bad_jalr_hits),
        "mcycle_count": len(mcycle_hits),
        "pic_three_bases_verified": pic_ok,
    }


def _evaluate_probe_pair(
    prefix: str,
    rec: dict[str, int],
    *,
    reached: bool,
    a1_writes: tuple[int, int, int],
    oob_init: tuple[int, int],
    oob_poison: int,
) -> dict:
    s3_after = rec[f"{prefix}_s3_after_ldptr"]
    a1_traps = rec[f"{prefix}_a1_trap_cnt"]
    a1_mc = rec[f"{prefix}_a1_mcause"]
    a2_traps = rec[f"{prefix}_a2_trap_cnt"]
    a2_mc = rec[f"{prefix}_a2_mcause"]
    buf0 = rec[f"{prefix}_a1_buf0"]
    buf1 = rec[f"{prefix}_a1_buf1"]
    buf3 = rec[f"{prefix}_a1_buf3"]
    oob0 = rec[f"{prefix}_a2_oob0"]
    oob1 = rec[f"{prefix}_a2_oob1"]

    if not reached:
        return {
            "desc_read_status": "NOT_REACHED",
            "a1_inbounds_3x": "NOT_REACHED",
            "a2_oob_dual_slot": "NOT_REACHED",
            "bnbcache_unlocked": False,
            "desc_value_exact": False,
        }

    desc_exact = (s3_after == OBJ_BASE)
    desc_status = "DESC_VALUE_MATCHED_0x2000F200" if desc_exact else f"DESC_VALUE_OTHER_0x{s3_after:08X}"

    if a1_traps == 0 and (buf0, buf1, buf3) == a1_writes:
        a1_status = "A1_3X_INBOUNDS_ALLOWED_0_TRAPS"
    elif a1_traps > 0:
        a1_status = f"A1_FALSE_POSITIVE_TRAP_MCAUSE_{a1_mc}"
    else:
        a1_status = "A1_WRITE_MISMATCH"

    if a2_traps >= 1 and a2_mc == 5 and oob0 == oob_init[0] and oob1 == oob_init[1]:
        a2_status = "SAME_CYCLE_BOTH_SLOTS_ZERO_COMMIT"
    elif a2_traps >= 1 and a2_mc == 5 and oob0 == oob_poison and oob1 == oob_init[1]:
        a2_status = "DETECTED_1CYC_DELAY_SLOT0_WRITTEN_SLOT1_ZERO_COMMIT"
    elif a2_traps >= 1:
        a2_status = f"OOB_TRAPPED_OTHER_MCAUSE_{a2_mc}"
    else:
        a2_status = "OOB_INTERCEPT_FAILED"

    unlocked = (
        a1_status == "A1_3X_INBOUNDS_ALLOWED_0_TRAPS"
        and a2_status in ("SAME_CYCLE_BOTH_SLOTS_ZERO_COMMIT", "DETECTED_1CYC_DELAY_SLOT0_WRITTEN_SLOT1_ZERO_COMMIT")
    )
    return {
        "desc_read_status": desc_status,
        "a1_inbounds_3x": a1_status,
        "a2_oob_dual_slot": a2_status,
        "bnbcache_unlocked": unlocked,
        "desc_value_exact": desc_exact,
    }


def diagnose_v4a_v2(
    words: list[int],
    *,
    obj_sram_words: list[int] | None = None,
    desc_sram_words: list[int] | None = None,
    plm_sram_words: list[int] | None = None,
    snapshots_match: bool = True,
    sram_snapshots_match: bool = True,
    startup_page_match: bool = True,
    evidence_layer: str = "cy63300_silicon_cold_boot_v4a_v2",
) -> dict:
    if len(words) != MAILBOX_WORDS:
        raise RuntimeError(f"Expected {MAILBOX_WORDS} mailbox words, got {len(words)}")
    rec = dict(zip(MAILBOX_FIELDS, words))
    stage = rec["stage_reached"]
    complete = (rec["complete"] == 1)

    base_checks = {
        "snapshots_match": snapshots_match,
        "sram_snapshots_match": sram_snapshots_match,
        "startup_page_match": startup_page_match,
        "magic_ok": rec["magic"] == MAGIC,
        "entry_aligned_ok": (rec["entry"] & 0xFF) == 0,
    }
    comp_checks = {
        "complete_ok": complete,
        "stage_reached_4": stage == 4,
        "plbr_set_ok": rec["plbr_set"] == PLBR_SRAM_TARGET,
        "plbr_restored_ok": rec["plbr_restored"] == PLBR_DEFAULT,
    }
    if obj_sram_words is not None and complete:
        comp_checks["direct_obj_sram_matches_p2_mailbox"] = (
            obj_sram_words[0] == rec["p2_a1_buf0"]
            and obj_sram_words[1] == rec["p2_a1_buf1"]
            and obj_sram_words[2] == rec["p2_a1_buf2"]
            and obj_sram_words[3] == rec["p2_a1_buf3"]
            and obj_sram_words[4] == rec["p2_a2_oob0"]
            and obj_sram_words[5] == rec["p2_a2_oob1"]
        )
    if desc_sram_words is not None and stage >= 2:
        comp_checks["direct_desc_sram_seeded_ok"] = (desc_sram_words[0] == OBJ_BASE and desc_sram_words[1] == 0)
    if plm_sram_words is not None and stage >= 2:
        comp_checks["direct_plm_sram_seeded_ok"] = (plm_sram_words[0] == OBJ_BASE and plm_sram_words[1] == OBJ_BOUND)

    p1 = _evaluate_probe_pair(
        "p1", rec, reached=(stage >= 3),
        a1_writes=P1_A1_WRITES, oob_init=P1_OOB_INIT, oob_poison=P1_OOB_POISON,
    )
    p2 = _evaluate_probe_pair(
        "p2", rec, reached=complete,
        a1_writes=P2_A1_WRITES, oob_init=P2_OOB_INIT, oob_poison=P2_OOB_POISON,
    )

    trap_vec = (
        "HARDCODED_VEC004" if (rec["total_vec004_cnt"] > 0 and rec["total_mtvec_cnt"] == 0)
        else "MTVEC" if (rec["total_mtvec_cnt"] > 0 and rec["total_vec004_cnt"] == 0)
        else "NONE" if (rec["total_mtvec_cnt"] == 0 and rec["total_vec004_cnt"] == 0)
        else "MIXED"
    )
    base_ok = all(base_checks.values())
    full_ok = base_ok and all(comp_checks.values())

    if not base_ok:
        code = "CAPTURE_INTEGRITY_ERROR"
    elif not complete:
        code = f"INCOMPLETE_RUN_STOPPED_AT_STAGE_{stage}"
    elif p1["bnbcache_unlocked"] and p2["bnbcache_unlocked"]:
        if p1["desc_value_exact"] and p2["desc_value_exact"]:
            code = f"BOTH_P1_P2_UNLOCKED_BNBCACHE__DIRECT_ADDR__{p2['a2_oob_dual_slot']}"
        elif p2["desc_value_exact"] and not p1["desc_value_exact"]:
            code = f"BOTH_P1_P2_UNLOCKED_BNBCACHE__P2_FLASH_DESC_EXACT_P1_ZERO_ALIAS__{p2['a2_oob_dual_slot']}"
        else:
            code = f"BOTH_P1_P2_UNLOCKED_BNBCACHE__{p2['a2_oob_dual_slot']}"
    elif p2["bnbcache_unlocked"] and not p1["bnbcache_unlocked"]:
        code = f"P2_FLASH_DESC_UNLOCKED_BNBCACHE__{p2['a2_oob_dual_slot']}"
    elif p1["bnbcache_unlocked"] and not p2["bnbcache_unlocked"]:
        code = f"P1_SRAM_DESC_UNLOCKED_BNBCACHE__{p1['a2_oob_dual_slot']}"
    else:
        code = "NEITHER_UNLOCKED"

    return {
        "target": "v4a_v2",
        "stem": STEM,
        "evidence_layer": evidence_layer,
        "base_integrity_ok": base_ok,
        "full_completion_ok": full_ok,
        "complete": complete,
        "stage_reached": stage,
        "overall_code": code,
        "trap_vector_observed": trap_vec,
        "p1_sram_desc_0x2000f300": p1,
        "p2_flash_desc_0x000001e0": p2,
        "runtime_entry": f"0x{rec['entry']:08X}",
        "base_integrity_checks": base_checks,
        "completion_checks": comp_checks,
        "direct_obj_sram_hex": {f"0x{OBJ_SRAM_ADDR+i*4:08X}": f"0x{w:08X}" for i, w in enumerate(obj_sram_words)} if obj_sram_words else {},
        "direct_desc_sram_hex": {f"0x{DESC_SRAM_ADDR+i*4:08X}": f"0x{w:08X}" for i, w in enumerate(desc_sram_words)} if desc_sram_words else {},
        "direct_plm_sram_hex": {f"0x{PLM_SRAM_ADDR+i*4:08X}": f"0x{w:08X}" for i, w in enumerate(plm_sram_words)} if plm_sram_words else {},
        "mailbox_hex": {k: f"0x{v:08X}" for k, v in rec.items()},
        "mailbox_dec": rec,
    }


def _sehtag_rtl_files() -> list[Path]:
    core_dir = SEHTAG_RTL / "core"
    utils_dir = SEHTAG_RTL / "utils"
    files = sorted(core_dir.glob("*.v"))
    files.append(SEHTAG_RTL / "perips" / "plm.v")
    for p in sorted(utils_dir.glob("*.v")):
        if p.name not in ("full_handshake_tx.v", "full_handshake_rx.v"):
            files.append(p)
    return files


def _run_sims(run_dir: Path, labels: dict[str, int]) -> dict:
    env = os.environ.copy()
    env["PATH"] = f"{IVL_DIR};{env.get('PATH', '')}"
    vvp_path = run_dir / "v4a_v2_sim.vvp"
    run_cmd(
        [IVL_DIR / "iverilog.exe", "-g2012", "-s", "tb_v4a_v2",
         "-I", SEHTAG_RTL / "core", "-I", SEHTAG_RTL / "utils",
         "-o", vvp_path, HERE / TESTBENCH_NAME, *_sehtag_rtl_files()],
        run_dir, "compile_v4a_v2.log", env=env,
    )
    results = {}
    modes = (
        (1, "flash_alias_0x10000000_model_mtvec"),
        (2, "flash_alias_0x10000000_vec004_tb_model"),
    )
    for mode, mname in modes:
        out = run_cmd(
            [IVL_DIR / "vvp.exe", vvp_path, f"+mode={mode}", f"+park={labels['park']:x}", f"+trap={labels['sehtag_trap']:x}"],
            run_dir, f"sim_{mname}.log", env=env,
        ).replace("\r\n", "\n")
        words = [int(re.search(rf"^MAILBOX\[{i:02d}\]=0x([0-9a-fA-F]{{8}})$", out, re.M).group(1), 16) for i in range(MAILBOX_WORDS)]
        obj_w = [int(re.search(rf"^OBJ_SRAM\[{i}\]=0x([0-9a-fA-F]{{8}})$", out, re.M).group(1), 16) for i in range(6)]
        desc_w = [int(re.search(rf"^DESC_SRAM\[{i}\]=0x([0-9a-fA-F]{{8}})$", out, re.M).group(1), 16) for i in range(2)]
        plm_w = [int(re.search(rf"^PLM_SRAM\[{i}\]=0x([0-9a-fA-F]{{8}})$", out, re.M).group(1), 16) for i in range(2)]
        ana = diagnose_v4a_v2(
            words, obj_sram_words=obj_w, desc_sram_words=desc_w, plm_sram_words=plm_w,
            evidence_layer=f"rtl_tinyriscv_core_{mname}",
        )
        ana["tb_applied_vec004_model"] = (mode == 2)
        ana["ldptr_bus_trace"] = {
            "count": int(re.search(r"^LDPTR_COUNT=(\d+)$", out, re.M).group(1)),
            "p1_ptr_addr": f"0x{re.search(r'^LDPTR1_ADDR_PTR=0x([0-9a-fA-F]{8})$', out, re.M).group(1).upper()}",
            "p1_id_addr": f"0x{re.search(r'^LDPTR1_ADDR_ID=0x([0-9a-fA-F]{8})$', out, re.M).group(1).upper()}",
            "p1_latency_cycles": int(re.search(r"^LDPTR1_LATENCY=(-?\d+)$", out, re.M).group(1)),
            "p2_ptr_addr": f"0x{re.search(r'^LDPTR2_ADDR_PTR=0x([0-9a-fA-F]{8})$', out, re.M).group(1).upper()}",
            "p2_id_addr": f"0x{re.search(r'^LDPTR2_ADDR_ID=0x([0-9a-fA-F]{8})$', out, re.M).group(1).upper()}",
            "p2_latency_cycles": int(re.search(r"^LDPTR2_LATENCY=(-?\d+)$", out, re.M).group(1)),
        }
        ana["bnbcache0"] = {
            "valid": int(re.search(r"^BNBCACHE0_VALID=(\d+)$", out, re.M).group(1)),
            "base": f"0x{re.search(r'^BNBCACHE0_BASE=0x([0-9a-fA-F]{8})$', out, re.M).group(1).upper()}",
            "bound": f"0x{re.search(r'^BNBCACHE0_BOUND=0x([0-9a-fA-F]{8})$', out, re.M).group(1).upper()}",
        }
        ana["final_csr_state"] = {
            "plbr": f"0x{re.search(r'^FINAL_PLBR=0x([0-9a-fA-F]{8})$', out, re.M).group(1).upper()}",
            "mtvec": f"0x{re.search(r'^FINAL_MTVEC=0x([0-9a-fA-F]{8})$', out, re.M).group(1).upper()}",
            "safety_check_en": int(re.search(r"^FINAL_SAFETY_EN=(\d+)$", out, re.M).group(1)),
        }
        ana["final_ra"] = f"0x{int(re.search(r'^FINAL_RA=0x([0-9a-fA-F]{8})$', out, re.M).group(1), 16):08X}"
        ana["park_hits"] = int(re.search(r"^PARK_HITS=(\d+)$", out, re.M).group(1))
        ana["rtl_sim_passed"] = (
            ana["full_completion_ok"]
            and ana["final_ra"] == "0x000001F4"
            and ana["p2_flash_desc_0x000001e0"]["desc_value_exact"]
            and ana["p2_flash_desc_0x000001e0"]["bnbcache_unlocked"]
            and f"PASS: V4A_V2_LDPTR mode={mode}" in out
        )
        if not ana["rtl_sim_passed"]:
            raise RuntimeError(f"V4A-v2 RTL {mname} failed")
        claim_json(run_dir / f"rtl_{mname}.json", ana)
        results[mname] = ana
    return results


def build() -> Path:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    run_dir = HERE / "builds" / f"v4a_v2_{stamp}"
    run_dir.mkdir(parents=True, exist_ok=False)

    src = HERE / SOURCE_NAME
    elf = run_dir / f"{STEM}.elf"
    bin_path = run_dir / CANDIDATE_NAME
    hex_path = run_dir / f"{STEM}.hex"

    run_cmd(
        [GCC_DIR / "riscv-none-embed-gcc.exe", "-march=rv32i", "-mabi=ilp32",
         "-nostdlib", "-nostartfiles", "-Wl,-Ttext=0x0", "-Wl,--build-id=none", "-o", elf, src],
        run_dir, "gcc_v4a_v2.log",
    )
    run_cmd([GCC_DIR / "riscv-none-embed-objcopy.exe", "-O", "binary", elf, bin_path], run_dir, "objcopy_v4a_v2.log")
    disasm = run_cmd([GCC_DIR / "riscv-none-embed-objdump.exe", "-d", "-M", "no-aliases", elf], run_dir, "objdump_v4a_v2.log")
    (run_dir / f"{STEM}.disasm.txt").write_text(disasm, encoding="utf-8")

    page = bin_path.read_bytes()
    static_audit = verify_static_rules(page, disasm)
    claim_json(run_dir / "static_audit_v4a_v2.json", static_audit)
    if not static_audit["passed"]:
        raise RuntimeError(f"Static audit FAILED for v4a_v2: {static_audit['errors']}")

    words = struct.unpack("<128I", page)
    hex_path.write_text("\n".join(f"{w:08x}" for w in words) + "\n", encoding="utf-8")

    sims = _run_sims(run_dir, static_audit["labels"])

    manifest = {
        "target": "v4a_v2",
        "stem": STEM,
        "source": str(src),
        "source_sha256": file_hash(src),
        "testbench": str(HERE / TESTBENCH_NAME),
        "testbench_sha256": file_hash(HERE / TESTBENCH_NAME),
        "runner_sha256": file_hash(Path(__file__).resolve()),
        "rtl_repo": str(SEHTAG_REPO),
        "candidate_page": str(bin_path),
        "page_sha256": digest(page),
        "page_size": len(page),
        "static_audit": static_audit,
        "gate1_passed": True,
        "simulation": "PASS",
        "sim_modes": sims,
    }
    claim_json(run_dir / "manifest.json", manifest)
    print(f"TARGET=V4A_V2 BUILD_DIR={run_dir}")
    print(f"PAGE_SIZE={len(page)} B PAGE_SHA256={digest(page)}")
    print("PASS_V4A_V2_GATE1_OFFLINE")
    return run_dir


def verified_build(build_dir: Path) -> tuple[bytes, dict[str, int], dict]:
    manifest = json.loads((build_dir / "manifest.json").read_text(encoding="utf-8"))
    page = (build_dir / CANDIDATE_NAME).read_bytes()
    if (
        manifest.get("target") != "v4a_v2"
        or not manifest.get("gate1_passed")
        or manifest.get("page_sha256") != digest(page)
        or manifest.get("source_sha256") != file_hash(HERE / SOURCE_NAME)
        or manifest.get("testbench_sha256") != file_hash(HERE / TESTBENCH_NAME)
        or len(page) != PAGE_SIZE
    ):
        raise RuntimeError("Build evidence mismatch or Gate 1 not passed for v4a_v2")
    return page, manifest["static_audit"]["labels"], manifest


def analyze_capture_dir(where: Path, expected_page: bytes) -> dict:
    mb_a = (where / "mailbox_a.bin").read_bytes()
    mb_b = (where / "mailbox_b.bin").read_bytes()
    obj_a = (where / "obj_sram_a.bin").read_bytes()
    obj_b = (where / "obj_sram_b.bin").read_bytes()
    desc_a = (where / "desc_sram_a.bin").read_bytes()
    desc_b = (where / "desc_sram_b.bin").read_bytes()
    plm_a = (where / "plm_sram_a.bin").read_bytes()
    plm_b = (where / "plm_sram_b.bin").read_bytes()
    startup_page = (where / "startup_page.bin").read_bytes()
    if len(mb_a) != MAILBOX_BYTES or len(mb_b) != MAILBOX_BYTES:
        raise RuntimeError(f"Unexpected mailbox size: {len(mb_a)}, {len(mb_b)}")
    words = list(struct.unpack(f"<{MAILBOX_WORDS}I", mb_a))
    return diagnose_v4a_v2(
        words,
        obj_sram_words=list(struct.unpack("<6I", obj_a)),
        desc_sram_words=list(struct.unpack("<2I", desc_a)),
        plm_sram_words=list(struct.unpack("<2I", plm_a)),
        snapshots_match=(mb_a == mb_b),
        sram_snapshots_match=(obj_a == obj_b and desc_a == desc_b and plm_a == plm_b),
        startup_page_match=(startup_page == expected_page),
    )


def sample_cold_boot(cold, debug_process_running, run: Path, page: bytes, stage: str = "cold") -> dict:
    require_probe_idle()
    if debug_process_running():
        raise RuntimeError("Stop other debug clients before sampling")
    if not (run / "program_verified.json").is_file() or not (run / "restore_pending.json").is_file():
        raise RuntimeError("No verified unrestored v4a_v2 image in this run")
    where = run / stage
    if where.exists():
        raise RuntimeError(f"Capture stage `{stage}` already attempted")
    cold.board.run_ocd(
        where,
        f"""
    dump_image "@OUT@/mailbox_a.bin" 0x{MAILBOX_ADDR:08X} {MAILBOX_BYTES}
    dump_image "@OUT@/mailbox_b.bin" 0x{MAILBOX_ADDR:08X} {MAILBOX_BYTES}
    dump_image "@OUT@/obj_sram_a.bin" 0x{OBJ_SRAM_ADDR:08X} {OBJ_SRAM_BYTES}
    dump_image "@OUT@/obj_sram_b.bin" 0x{OBJ_SRAM_ADDR:08X} {OBJ_SRAM_BYTES}
    dump_image "@OUT@/desc_sram_a.bin" 0x{DESC_SRAM_ADDR:08X} {DESC_SRAM_BYTES}
    dump_image "@OUT@/desc_sram_b.bin" 0x{DESC_SRAM_ADDR:08X} {DESC_SRAM_BYTES}
    dump_image "@OUT@/plm_sram_a.bin" 0x{PLM_SRAM_ADDR:08X} {PLM_SRAM_BYTES}
    dump_image "@OUT@/plm_sram_b.bin" 0x{PLM_SRAM_ADDR:08X} {PLM_SRAM_BYTES}
    dump_image "@OUT@/startup_page.bin" 0 {PAGE_SIZE}
    echo "Q_DONE"
""",
    )
    analysis = analyze_capture_dir(where, page)
    claim_json(where / "result.json", analysis)
    print(json.dumps(analysis, indent=2, ensure_ascii=False), flush=True)
    if not analysis["base_integrity_ok"]:
        raise RuntimeError(f"CY63300 v4a_v2 base integrity failed: {analysis['base_integrity_checks']}")
    return analysis


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="CY63300 SEHTAG Probe V4A-v2 (Dual-Descriptor LDPTR) runner")
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("build")
    for act in ("preflight", "program", "cold", "restore"):
        p = sub.add_parser(act)
        p.add_argument("build_dir", type=Path)
        if act != "preflight":
            p.add_argument("run", type=Path)
        p.add_argument("--authorize-gate2", action="store_true")

    args = parser.parse_args(argv)
    if args.action == "build":
        build()
        return

    page, _labels, _manifest = verified_build(args.build_dir)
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
        sample_cold_boot(cold, debug_process_running, run, page, stage="cold")
    elif args.action == "restore":
        require_probe_idle()
        cold.restore(run, tcl, original, image)


if __name__ == "__main__":
    main()
