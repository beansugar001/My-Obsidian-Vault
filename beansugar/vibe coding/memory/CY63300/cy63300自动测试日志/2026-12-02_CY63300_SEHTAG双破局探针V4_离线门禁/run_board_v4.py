"""CY63300 SEHTAG Dual-Breakthrough Probe V4
Offline Gate 1 build, raw 32-bit machine-word static audit (enforcing ALL 9 CY63300 silicon
ironclad rules including exact 512 B single-page budget — NEVER silently truncating or relaxing
assertions), 3-mode Repo_Fanglongrui/rtl simulation:
  - Mode 1 (`zero_read_plm_ldptr_mtvec`): full tinyriscv core, 0x70000000 & 0x10000000 zero-read
  - Mode 2 (`zero_read_plm_ldptr_vec004_tb_model`): full tinyriscv core + TB-applied 0x004 model
  - Mode 3 (`hat_0x0b_module_level_verify`): standalone mcu_security_system.v module-level check
staged diagnostic classifier (`diagnose_probe_v4`), and silicon-safe Gate 2 board runner.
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
MAILBOX_WORDS = 36
COMPLETE_IDX = 35

OBJ_SRAM_ADDR = 0x2000F200
OBJ_SRAM_BYTES = 24  # 6 words: 0x2000F200..0x2000F217
PLM_SRAM_ADDR = 0x2000F400
PLM_SRAM_BYTES = 8   # 2 words: 0x2000F400..0x2000F407

MAGIC_ID = 0x53455634  # "SEV4"
SENTINEL_DEAD = 0xDEADBEEF
SKIP_MARKER = 0x534B4950  # "SKIP"
PLBR_DEFAULT = 0x70000000
PLBR_SRAM_TARGET = 0x2000F400
OBJ_BASE = 0x2000F200
OBJ_BOUND = 0x2000F20F

A1_BUF0_WRITE = 0x41414141
A1_BUF1_WRITE = 0x42424242
A1_BUF3_WRITE = 0x44444444
A2_OOB0_INIT = 0xCAFEBAB0
A2_OOB1_INIT = 0xCAFEBAB1
A2_OOB_POISON = 0xBAD0BEEF
B5_UAF_INIT = 0x33334444
B5_UAF_POISON = 0xBAD05555

STANDARD_RET_WORD = 0x00008067
JAL_RA_PLUS4_WORD = 0x004000EF
J_SELF_WORD = 0x0000006F
CSRW_803_ZERO_WORD = 0x80301073
CSRR_T0_803_WORD = 0x803022F3

SEHTAG_WHITELIST_WORDS = {
    0x0002805F: ("WRSPREG", "WRSPREG(rs1=t0, bit20=0 -> CSR_PLBR)"),
    0x000009EB: ("LDBNB",   "LDBNB(rd=s3, rs1=zero, bit30=0)"),
    0x400009EB: ("LDBNB",   "LDBNB(rd=s3, rs1=zero, bit30=1)"),
    0x000989CF: ("LDPTR",   "LDPTR(rd=s3, rs1=s3, imm=0)"),
    0x001989DB: ("WRTAG",   "WRTAG(rd=s3, rs1=s3, bit20=1 -> P=1, trust=0)"),
    0x0000550B: ("SET_HBR", "HAT SET_HBR(rd=a0, rs1=x0, rs2=x0, funct3=5)"),
    0x00C5950B: ("HALLOC",  "HAT HALLOC(rd=a0, rs1=a1, rs2=a2, funct3=1)"),
    0x0005A50B: ("HFREE",   "HAT HFREE(rd=a0, rs1=a1, rs2=x0, funct3=2)"),
}

SOURCE_NAME = "sehtag_probe_v4.S"
STEM = "sehtag_probe_v4"
CANDIDATE_NAME = "candidate_sehtag_probe_v4.bin"
TESTBENCH_NAME = "tb_sehtag_probe_v4.sv"

REQUIRED_LABELS = (
    "_start",
    "hat_wait",
    "subprobe_b_start",
    "b1_after",
    "b2_after",
    "b34_loop",
    "b34_after",
    "b5_start",
    "b5_after",
    "b5_skip",
    "subprobe_a_start",
    "a_ldptr_point",
    "a1_after",
    "a2_after",
    "cleanup_start",
    "b_prep",
    "b_store",
    "sehtag_trap",
    "trap_at_004",
    "trap_common",
    "park_entry",
    "park",
)

MAILBOX_FIELDS = (
    "magic",             # [00] 0x00
    "entry",             # [01] 0x04
    "stage_reached",     # [02] 0x08
    "mtvec_orig",        # [03] 0x0C
    "b1_set_hbr_res",    # [04] 0x10
    "b1_trap_cnt",       # [05] 0x14
    "b1_mcause",         # [06] 0x18
    "b2_halloc_addr",    # [07] 0x1C
    "b2_trap_cnt",       # [08] 0x20
    "b2_mcause",         # [09] 0x24
    "b3_hfree1_res",     # [10] 0x28
    "b3_trap_cnt",       # [11] 0x2C
    "b3_mcause",         # [12] 0x30
    "b4_hfree2_res",     # [13] 0x34
    "b4_trap_cnt",       # [14] 0x38
    "b4_mcause",         # [15] 0x3C
    "b5_uaf_mem_after",  # [16] 0x40
    "b5_uaf_trap_cnt",   # [17] 0x44
    "b5_uaf_mcause",     # [18] 0x48
    "a_plbr_set",        # [19] 0x4C
    "a_s3_after_ldptr",  # [20] 0x50
    "a1_trap_cnt",       # [21] 0x54
    "a1_mcause",         # [22] 0x58
    "a1_buf0",           # [23] 0x5C
    "a1_buf1",           # [24] 0x60
    "a1_buf3",           # [25] 0x64
    "a2_trap_cnt",       # [26] 0x68
    "a2_mcause",         # [27] 0x6C
    "a2_oob0",           # [28] 0x70
    "a2_oob1",           # [29] 0x74
    "plbr_restored",     # [30] 0x78
    "mtvec_restored",    # [31] 0x7C
    "csr_803_final",     # [32] 0x80
    "total_mtvec_cnt",   # [33] 0x84
    "total_vec004_cnt",  # [34] 0x88
    "complete",          # [35] 0x8C
)

assert len(MAILBOX_FIELDS) == MAILBOX_WORDS
assert MAILBOX_FIELDS[COMPLETE_IDX] == "complete"

DEBUG_PROC_PATTERNS = (
    "openocd",
    "pyocd",
    "riscv-none-embed-gdb",
    "arm-none-eabi-gdb",
    "st-link",
    "stlink",
    "jlink",
)


def _list_running_process_names() -> list[str]:
    completed = subprocess.run(
        ["tasklist", "/FO", "CSV", "/NH"],
        capture_output=True,
        text=True,
        errors="replace",
        check=True,
    )
    names: list[str] = []
    for line in completed.stdout.splitlines():
        line = line.strip()
        if not line or not line.startswith('"'):
            continue
        names.append(line.split('"', 2)[1].lower())
    return names


def require_probe_idle() -> None:
    active = [
        name for name in _list_running_process_names()
        if any(pat in name for pat in DEBUG_PROC_PATTERNS)
    ]
    if active:
        raise RuntimeError(
            f"Refusing hardware access: active debug probe process(es) detected: {sorted(set(active))}"
        )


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
        [str(x) for x in cmd],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        errors="replace",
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


def compute_section_breakdown(labels: dict[str, int], total_bytes: int) -> dict[str, dict]:
    ordered = [
        ("header", "_start", "hat_wait"),
        ("hat_init_wait", "hat_wait", "subprobe_b_start"),
        ("subprobe_b_hat_0x0b", "subprobe_b_start", "subprobe_a_start"),
        ("subprobe_a_wrspreg_ldptr", "subprobe_a_start", "cleanup_start"),
        ("cleanup_and_exit", "cleanup_start", "b_prep"),
        ("helpers_and_traps", "b_prep", "park_entry"),
        ("park_tail", "park_entry", None),
    ]
    out: dict[str, dict] = {}
    for name, start_lbl, end_lbl in ordered:
        if start_lbl not in labels:
            continue
        s = labels[start_lbl]
        e = total_bytes if end_lbl is None else labels.get(end_lbl, total_bytes)
        sz = max(0, e - s)
        out[name] = {
            "start": f"0x{s:03X}",
            "end": f"0x{e:03X}",
            "bytes": sz,
            "instructions": sz // 4,
        }
    return out


def verify_static_rules(page: bytes, disasm: str) -> dict:
    """Strictly audits ALL 9 CY63300 silicon ironclad rules directly on raw 32-bit words.
    Never truncates or relaxes the 512 B single-page rule; reports exact overflow breakdown if >512 B.
    """
    errors: list[str] = []
    if len(page) % 4 != 0 or len(page) == 0:
        errors.append(f"Image size must be a positive multiple of 4 B, got {len(page)} B")
        return {"passed": False, "size_512b_passed": False, "errors": errors, "page_bytes": len(page)}

    n_words = len(page) // 4
    words = list(struct.unpack(f"<{n_words}I", page))
    labels = parse_labels(disasm)

    size_512b_ok = (len(page) == PAGE_SIZE)
    overflow_bytes = len(page) - PAGE_SIZE
    overflow_insts = n_words - (PAGE_SIZE // 4)
    if not size_512b_ok:
        errors.append(
            f"Rule #1/#8 VIOLATION: Image size must be exact {PAGE_SIZE} B (128 insts), "
            f"got {len(page)} B ({n_words} insts; delta={overflow_bytes:+d} B / {overflow_insts:+d} insts)"
        )

    for lbl in REQUIRED_LABELS:
        if lbl not in labels:
            errors.append(f"Missing required label `{lbl}`")

    # Ironclad #4 & #9: 0x000 auipc s1,0 -> 0x004 csrr t0,0x803 -> 0x008 bnez t0,trap_at_004 -> 0x00C lui s0,0x2000f -> 0x010 sw zero,140(s0)
    if words[0] != 0x00000497:
        errors.append(f"0x000 must be `auipc s1, 0` (0x00000497), got 0x{words[0]:08X}")
    if words[1] != CSRR_T0_803_WORD:
        errors.append(f"0x004 must be `csrr t0, 0x803` (0x{CSRR_T0_803_WORD:08X}), got 0x{words[1]:08X}")
    if (words[2] & 0x707F) != 0x1063 or ((words[2] >> 15) & 0x1F) != 5 or ((words[2] >> 20) & 0x1F) != 0:
        errors.append(f"0x008 must be `bnez t0, trap_at_004`, got 0x{words[2]:08X}")
    if words[3] != 0x2000F437:
        errors.append(f"0x00C must be `lui s0, 0x2000f` (0x2000F437), got 0x{words[3]:08X}")
    expected_clear_sw = 0x08042623  # sw zero, 140(s0) -> [35] complete
    if words[4] != expected_clear_sw:
        errors.append(f"0x010 must be `sw zero, 140(s0)` (0x{expected_clear_sw:08X}), got 0x{words[4]:08X}")

    # Park tail check: last 4 words MUST be 0x004000EF + 3x 0x0000006F, AND for 512 B must sit at 0x1F0..0x1FC
    tail_four = words[-4:]
    tail_pattern_ok = (tail_four == [JAL_RA_PLUS4_WORD, J_SELF_WORD, J_SELF_WORD, J_SELF_WORD])
    if not tail_pattern_ok:
        errors.append(f"Tail 4 words must be [0x004000EF, 0x0000006F x3], got {[f'0x{w:08X}' for w in tail_four]}")
    if size_512b_ok and (labels.get("park_entry") != 0x1F0 or labels.get("park") != 0x1F4):
        errors.append(f"Expected park_entry=0x1F0 and park=0x1F4, got {labels.get('park_entry')} / {labels.get('park')}")

    if "trap_common" in labels:
        tc_idx = labels["trap_common"] // 4
        if words[tc_idx] != CSRW_803_ZERO_WORD:
            errors.append(f"trap_common must start with `csrw 0x803, zero` (0x{CSRW_803_ZERO_WORD:08X}), got 0x{words[tc_idx]:08X}")

    STANDARD_RV32I_OPCODES = {0x37, 0x17, 0x6F, 0x67, 0x63, 0x03, 0x23, 0x13, 0x33, 0x0F, 0x73}
    HAS_RD_OPCODES = {0x37, 0x17, 0x6F, 0x67, 0x03, 0x13, 0x33, 0x73, 0x6B, 0x5B, 0x4F, 0x0B}
    HAS_RS1_OPCODES = {0x67, 0x63, 0x03, 0x23, 0x13, 0x33, 0x7B, 0x6B, 0x5B, 0x5F, 0x4F, 0x0B}
    HAS_RS2_OPCODES = {0x63, 0x23, 0x33, 0x7B, 0x0B}

    subword_hits: list[str] = []
    tp_hits: list[str] = []
    bad_jalr_hits: list[str] = []
    mcycle_hits: list[str] = []
    non_whitelisted_custom: list[str] = []
    sehtag_insts: list[dict] = []

    for idx, word in enumerate(words):
        addr = idx * 4
        opcode = word & 0x7F
        funct3 = (word >> 12) & 0x7
        rd = (word >> 7) & 0x1F
        rs1 = (word >> 15) & 0x1F
        rs2 = (word >> 20) & 0x1F

        if (opcode in HAS_RD_OPCODES and rd == 4) or (
            opcode in HAS_RS1_OPCODES and rs1 == 4
        ) or (
            opcode == 0x73 and funct3 in (1, 2, 3) and rs1 == 4
        ) or (
            opcode in HAS_RS2_OPCODES and rs2 == 4
        ):
            tp_hits.append(f"0x{addr:03X}: word=0x{word:08X} (tp/x4 used)")

        if word in SEHTAG_WHITELIST_WORDS:
            kind, desc = SEHTAG_WHITELIST_WORDS[word]
            if opcode == 0x5B and (rd != 19 or rs1 != 19):
                non_whitelisted_custom.append(f"0x{addr:03X}: WRTAG must enforce rs1==rd==s3(x19)")
            sehtag_insts.append({
                "addr": f"0x{addr:03X}",
                "word": f"0x{word:08X}",
                "kind": kind,
                "desc": desc,
            })
            continue

        if opcode not in STANDARD_RV32I_OPCODES:
            non_whitelisted_custom.append(
                f"0x{addr:03X}: non-whitelisted custom word 0x{word:08X} (opcode=0x{opcode:02X})"
            )
            continue

        if opcode == 0x03 and funct3 != 2:
            subword_hits.append(f"0x{addr:03X}: sub-word load word=0x{word:08X} funct3={funct3}")
        if opcode == 0x23 and funct3 != 2:
            subword_hits.append(f"0x{addr:03X}: sub-word store word=0x{word:08X} funct3={funct3}")
        if opcode == 0x67 and word != STANDARD_RET_WORD:
            bad_jalr_hits.append(f"0x{addr:03X}: non-ret jalr word=0x{word:08X}")
        if opcode == 0x73 and funct3 in (1, 2, 3, 5, 6, 7):
            csr_num = (word >> 20) & 0xFFF
            if csr_num in (0xB00, 0xB80):
                mcycle_hits.append(f"0x{addr:03X}: CSR 0x{csr_num:03X} word=0x{word:08X}")

    if subword_hits:
        errors.append(f"Forbidden sub-word load/store: {subword_hits}")
    if tp_hits:
        errors.append(f"Forbidden tp(x4) usage: {tp_hits}")
    if bad_jalr_hits:
        errors.append(f"Forbidden non-ret jalr/jr: {bad_jalr_hits}")
    if mcycle_hits:
        errors.append(f"Forbidden mcycle (0xB00/0xB80) access: {mcycle_hits}")
    if non_whitelisted_custom:
        errors.append(f"Non-whitelisted custom instruction(s): {non_whitelisted_custom}")

    found_unique = {int(x["word"], 16) for x in sehtag_insts}
    missing_wl = sorted(set(SEHTAG_WHITELIST_WORDS.keys()) - found_unique)
    if missing_wl:
        errors.append(f"Missing expected whitelisted custom word(s): {[f'0x{w:08X}' for w in missing_wl]}")

    # Check PIC three bases (all %lo offsets must fit signed 12-bit < 2048)
    pic_labels = ("sehtag_trap", "b1_after", "b2_after", "b34_after", "b5_after", "a1_after", "a2_after", "park")
    pic_ok = all(
        lbl in labels and labels[lbl] < 2048 and all(((base + labels[lbl]) & 0xFFFFFFFF) == base + labels[lbl] for base in (0x0, 0x80000, 0x100000))
        for lbl in pic_labels
    )
    if not pic_ok:
        errors.append("PIC 3-base relocation check failed (label missing or >= 2048)")

    non_size_errors = [e for e in errors if not e.startswith("Rule #1/#8 VIOLATION:")]
    return {
        "passed": len(errors) == 0,
        "size_512b_passed": size_512b_ok,
        "non_size_rules_passed": len(non_size_errors) == 0,
        "errors": errors,
        "page_bytes": len(page),
        "instruction_count": n_words,
        "overflow_bytes": overflow_bytes,
        "overflow_instructions": overflow_insts,
        "section_breakdown": compute_section_breakdown(labels, len(page)),
        "labels": {k: labels[k] for k in REQUIRED_LABELS if k in labels},
        "first_five_words_hex": [f"0x{w:08X}" for w in words[:5]],
        "tail_four_words_hex": [f"0x{w:08X}" for w in tail_four],
        "tail_pattern_ok": tail_pattern_ok,
        "sehtag_whitelisted_instructions": sehtag_insts,
        "subword_count": len(subword_hits),
        "tp_count": len(tp_hits),
        "non_ret_jalr_count": len(bad_jalr_hits),
        "mcycle_count": len(mcycle_hits),
        "pic_three_bases_verified": pic_ok,
    }


def diagnose_probe_v4(
    words: list[int],
    labels: dict[str, int] | None = None,
    *,
    obj_sram_words: list[int] | None = None,
    plm_sram_words: list[int] | None = None,
    snapshots_match: bool = True,
    sram_snapshots_match: bool = True,
    startup_page_match: bool = True,
    evidence_layer: str = "cy63300_silicon_cold_boot_v4",
) -> dict:
    """Staged diagnostic classifier for Probe V4.
    Reports independent verdicts for stage_reached, complete, B1..B5, A1, and A2 dual-slot,
    supporting partial/incomplete runs without discarding already-captured Sub-probe B evidence,
    and strictly distinguishing NO_WRITEBACK_OBSERVED from unimplemented hardware claims.
    """
    if len(words) != MAILBOX_WORDS:
        raise RuntimeError(f"Expected {MAILBOX_WORDS} mailbox words, got {len(words)}")
    rec = dict(zip(MAILBOX_FIELDS, words))
    entry = rec["entry"]
    stage = rec["stage_reached"]
    complete = (rec["complete"] == 1)

    base_integrity_checks = {
        "snapshots_match": snapshots_match,
        "sram_snapshots_match": sram_snapshots_match,
        "startup_page_match": startup_page_match,
        "magic_ok": rec["magic"] == MAGIC_ID,
        "entry_aligned_ok": (entry & 0xFF) == 0,
    }
    completion_checks = {
        "complete_ok": complete,
        "stage_reached_9": stage == 9,
        "plbr_restored_ok": rec["plbr_restored"] == PLBR_DEFAULT,
        "cleanup_mtvec_and_803_ok": (
            rec["mtvec_restored"] == rec["mtvec_orig"] and rec["csr_803_final"] == 0
        ),
    }
    if obj_sram_words is not None and complete:
        if len(obj_sram_words) != 6:
            raise RuntimeError(f"Expected 6 obj_sram words (24 B), got {len(obj_sram_words)}")
        completion_checks["direct_obj_sram_matches_mailbox"] = (
            obj_sram_words[0] == rec["a1_buf0"]
            and obj_sram_words[1] == rec["a1_buf1"]
            and obj_sram_words[3] == rec["a1_buf3"]
            and obj_sram_words[4] == rec["a2_oob0"]
            and obj_sram_words[5] == rec["a2_oob1"]
        )
    if plm_sram_words is not None and stage >= 6:
        if len(plm_sram_words) != 2:
            raise RuntimeError(f"Expected 2 plm_sram words (8 B), got {len(plm_sram_words)}")
        completion_checks["direct_plm_sram_seeded_ok"] = (
            plm_sram_words[0] == OBJ_BASE and plm_sram_words[1] == OBJ_BOUND
        )

    base_integrity_ok = all(base_integrity_checks.values())
    full_completion_ok = base_integrity_ok and all(completion_checks.values())

    # Independent Sub-probe B step verdicts (honestly distinguish NO_WRITEBACK_OBSERVED)
    def _classify_hat_step(reached_min: int, res_val: int, trap_cnt: int, mcause: int, expected_ok_fn) -> str:
        if stage < reached_min:
            return "NOT_REACHED"
        if trap_cnt > 0:
            return f"TRAPPED_MCAUSE_{mcause}"
        if res_val == SENTINEL_DEAD:
            return "NO_WRITEBACK_OBSERVED"
        if expected_ok_fn(res_val):
            return "WRITEBACK_ACTIVE"
        return f"WRITEBACK_OTHER_0x{res_val:08X}"

    b1_status = _classify_hat_step(2, rec["b1_set_hbr_res"], rec["b1_trap_cnt"], rec["b1_mcause"], lambda v: v == 1)
    b2_status = _classify_hat_step(
        3, rec["b2_halloc_addr"], rec["b2_trap_cnt"], rec["b2_mcause"],
        lambda v: (v & 0xFFFF0000) == 0x20000000 and v < 0x2000F000 and (v & 3) == 0,
    )
    b3_status = _classify_hat_step(4, rec["b3_hfree1_res"], rec["b3_trap_cnt"], rec["b3_mcause"], lambda v: v == 1)
    if stage < 5:
        b4_status = "NOT_REACHED"
    elif rec["b4_trap_cnt"] > 0:
        b4_status = f"DOUBLE_FREE_TRAPPED_MCAUSE_{rec['b4_mcause']}"
    elif rec["b4_hfree2_res"] == SENTINEL_DEAD:
        b4_status = "NO_WRITEBACK_OBSERVED"
    else:
        b4_status = f"NO_TRAP_WRITEBACK_0x{rec['b4_hfree2_res']:08X}"

    if stage < 5:
        b5_status = "NOT_REACHED"
    elif rec["b5_uaf_mem_after"] == SKIP_MARKER:
        b5_status = "SKIPPED_BY_RANGE_GUARD"
    elif rec["b5_uaf_trap_cnt"] > 0 and rec["b5_uaf_mem_after"] == B5_UAF_INIT:
        b5_status = "UAF_BLOCKED_ZERO_COMMIT"
    elif rec["b5_uaf_trap_cnt"] > 0:
        b5_status = "UAF_TRAPPED_AFTER_WRITE"
    else:
        b5_status = "UAF_NOT_BLOCKED"

    # Independent Sub-probe A step verdicts (strict dual-slot A2 taxonomy)
    if stage < 7:
        a1_status = "NOT_REACHED"
    elif (
        rec["a1_trap_cnt"] == 0
        and rec["a1_buf0"] == A1_BUF0_WRITE
        and rec["a1_buf1"] == A1_BUF1_WRITE
        and rec["a1_buf3"] == A1_BUF3_WRITE
    ):
        a1_status = "A1_3X_INBOUNDS_ALLOWED_0_TRAPS"
    elif rec["a1_trap_cnt"] > 0:
        a1_status = f"A1_FALSE_POSITIVE_TRAP_MCAUSE_{rec['a1_mcause']}"
    else:
        a1_status = "A1_WRITE_MISMATCH"

    if stage < 8:
        a2_status = "NOT_REACHED"
    elif rec["a2_trap_cnt"] >= 1 and rec["a2_oob0"] == A2_OOB0_INIT and rec["a2_oob1"] == A2_OOB1_INIT:
        a2_status = "SAME_CYCLE_BOTH_SLOTS_ZERO_COMMIT"
    elif rec["a2_trap_cnt"] >= 1 and rec["a2_oob0"] == A2_OOB_POISON and rec["a2_oob1"] == A2_OOB1_INIT:
        a2_status = "DETECTED_1CYC_DELAY_SLOT0_WRITTEN_SLOT1_ZERO_COMMIT"
    else:
        a2_status = "OOB_INTERCEPT_FAILED"

    if rec["total_vec004_cnt"] > 0 and rec["total_mtvec_cnt"] == 0:
        trap_vector_observed = "HARDCODED_VEC004"
    elif rec["total_mtvec_cnt"] > 0 and rec["total_vec004_cnt"] == 0:
        trap_vector_observed = "MTVEC"
    elif rec["total_mtvec_cnt"] == 0 and rec["total_vec004_cnt"] == 0:
        trap_vector_observed = "NONE"
    else:
        trap_vector_observed = "MIXED"

    # Sub-probe B composite summary (valid whenever stage >= 5 even if Sub-probe A later stalled!)
    if stage < 5:
        subprobe_b_verdict = f"B_INCOMPLETE_AT_STAGE_{stage}"
    elif b1_status == "NO_WRITEBACK_OBSERVED" and b2_status == "NO_WRITEBACK_OBSERVED" and b5_status == "SKIPPED_BY_RANGE_GUARD":
        subprobe_b_verdict = "B_NO_WRITEBACK_OBSERVED_B5_SKIP"
    elif b2_status == "WRITEBACK_ACTIVE":
        subprobe_b_verdict = f"B_HAT_ACTIVE_{b4_status}_{b5_status}"
    else:
        subprobe_b_verdict = f"B_MIXED_{b1_status}_{b2_status}"

    # Overall verdict preserving partial Sub-probe B evidence if complete == 0
    if not base_integrity_ok:
        overall_code = "CAPTURE_INTEGRITY_ERROR"
    elif not complete:
        overall_code = "INCOMPLETE_RUN"
    elif a1_status == "A1_3X_INBOUNDS_ALLOWED_0_TRAPS" and a2_status in (
        "SAME_CYCLE_BOTH_SLOTS_ZERO_COMMIT",
        "DETECTED_1CYC_DELAY_SLOT0_WRITTEN_SLOT1_ZERO_COMMIT",
    ):
        overall_code = f"LDPTR_SRAM_BREAKTHROUGH__{a2_status}__{subprobe_b_verdict}"
    elif a1_status.startswith("A1_FALSE_POSITIVE"):
        overall_code = f"LDPTR_A1_FALSE_POSITIVE__{subprobe_b_verdict}"
    else:
        overall_code = f"V4_OTHER__{a1_status}__{a2_status}__{subprobe_b_verdict}"

    return {
        "stem": STEM,
        "evidence_layer": evidence_layer,
        "base_integrity_ok": base_integrity_ok,
        "full_completion_ok": full_completion_ok,
        "complete": complete,
        "stage_reached": stage,
        "overall_code": overall_code,
        "trap_vector_observed": trap_vector_observed,
        "subprobe_b_verdict": subprobe_b_verdict,
        "step_statuses": {
            "b1_set_hbr": b1_status,
            "b2_halloc": b2_status,
            "b3_hfree1": b3_status,
            "b4_hfree2": b4_status,
            "b5_uaf": b5_status,
            "a1_inbounds_3x": a1_status,
            "a2_oob_dual_slot": a2_status,
        },
        "runtime_entry": f"0x{entry:08X}",
        "base_integrity_checks": base_integrity_checks,
        "completion_checks": completion_checks,
        "direct_obj_sram_hex": (
            {f"0x{OBJ_SRAM_ADDR + i*4:08X}": f"0x{w:08X}" for i, w in enumerate(obj_sram_words)}
            if obj_sram_words is not None else {}
        ),
        "direct_plm_sram_hex": (
            {f"0x{PLM_SRAM_ADDR + i*4:08X}": f"0x{w:08X}" for i, w in enumerate(plm_sram_words)}
            if plm_sram_words is not None else {}
        ),
        "mailbox_hex": {k: f"0x{v:08X}" for k, v in rec.items()},
        "mailbox_dec": rec,
    }


def analyze_capture_dir(
    where: Path,
    expected_page: bytes,
    labels: dict[str, int],
    *,
    evidence_layer: str = "cy63300_silicon_cold_boot_v4",
) -> dict:
    mb_bytes = MAILBOX_WORDS * 4
    mb_a = (where / "mailbox_a.bin").read_bytes()
    mb_b = (where / "mailbox_b.bin").read_bytes()
    obj_a = (where / "obj_sram_a.bin").read_bytes()
    obj_b = (where / "obj_sram_b.bin").read_bytes()
    plm_a = (where / "plm_sram_a.bin").read_bytes()
    plm_b = (where / "plm_sram_b.bin").read_bytes()
    startup_page = (where / "startup_page.bin").read_bytes()

    if len(mb_a) != mb_bytes or len(mb_b) != mb_bytes:
        raise RuntimeError(f"Unexpected mailbox dump sizes: {len(mb_a)}, {len(mb_b)} (expected {mb_bytes})")
    if len(obj_a) != OBJ_SRAM_BYTES or len(obj_b) != OBJ_SRAM_BYTES:
        raise RuntimeError(f"Unexpected obj_sram dump sizes: {len(obj_a)}, {len(obj_b)}")
    if len(plm_a) != PLM_SRAM_BYTES or len(plm_b) != PLM_SRAM_BYTES:
        raise RuntimeError(f"Unexpected plm_sram dump sizes: {len(plm_a)}, {len(plm_b)}")

    words = list(struct.unpack(f"<{MAILBOX_WORDS}I", mb_a))
    obj_words = list(struct.unpack("<6I", obj_a))
    plm_words = list(struct.unpack("<2I", plm_a))
    return diagnose_probe_v4(
        words,
        labels,
        obj_sram_words=obj_words,
        plm_sram_words=plm_words,
        snapshots_match=(mb_a == mb_b),
        sram_snapshots_match=(obj_a == obj_b and plm_a == plm_b),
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


def run_rtl_core_sim(run_dir: Path, mode: int, mode_name: str, labels: dict[str, int]) -> dict:
    env = os.environ.copy()
    env["PATH"] = f"{IVL_DIR};{env.get('PATH', '')}"

    vvp_path = run_dir / f"{STEM}_core_sim.vvp"
    if not vvp_path.exists():
        compile_cmd = [
            IVL_DIR / "iverilog.exe",
            "-g2012",
            "-s", "tb_sehtag_probe_v4",
            "-I", SEHTAG_RTL / "core",
            "-I", SEHTAG_RTL / "utils",
            "-o", vvp_path,
            HERE / TESTBENCH_NAME,
            *_sehtag_rtl_files(),
        ]
        run_cmd(compile_cmd, run_dir, f"compile_{STEM}_core.log", env=env)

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
    obj_words = [
        int(re.search(rf"^OBJ_SRAM\[{idx}\]=0x([0-9a-fA-F]{{8}})$", sim_out, re.M).group(1), 16)
        for idx in range(6)
    ]
    plm_words = [
        int(re.search(rf"^PLM_SRAM\[{idx}\]=0x([0-9a-fA-F]{{8}})$", sim_out, re.M).group(1), 16)
        for idx in range(2)
    ]

    def _grab(pattern: str, name: str) -> str:
        m = re.search(pattern, sim_out, re.M)
        if not m:
            raise RuntimeError(f"Missing {name} in mode{mode}_{mode_name}")
        return m.group(1)

    layer = (
        "rtl_tinyriscv_core_mode1_zero_read_plm_ldptr_mtvec"
        if mode == 1
        else "rtl_tinyriscv_core_mode2_zero_read_plm_ldptr_vec004_tb_model"
    )
    analysis = diagnose_probe_v4(
        words,
        labels,
        obj_sram_words=obj_words,
        plm_sram_words=plm_words,
        evidence_layer=layer,
    )
    analysis["sim_mode"] = mode
    analysis["sim_mode_name"] = mode_name
    analysis["tb_applied_vec004_model"] = (mode == 2)
    analysis["timing_and_hw_measurements"] = {
        "b1_entry_cycle": int(_grab(r"^B1_ENTRY_CYCLE=(-?\d+)$", "B1_ENTRY_CYCLE")),
        "b1_entry_hat_state": int(_grab(r"^B1_ENTRY_HAT_STATE=(-?\d+)$", "B1_ENTRY_HAT_STATE")),
        "ldptr_start_cycle": int(_grab(r"^LDPTR_START_CYCLE=(-?\d+)$", "LDPTR_START_CYCLE")),
        "ldptr_ready_cycle": int(_grab(r"^LDPTR_READY_CYCLE=(-?\d+)$", "LDPTR_READY_CYCLE")),
        "ldptr_latency_cycles": int(_grab(r"^LDPTR_LATENCY_CYCLES=(-?\d+)$", "LDPTR_LATENCY_CYCLES")),
        "bnbcache0_valid": int(_grab(r"^BNBCACHE0_VALID=(\d+)$", "BNBCACHE0_VALID")),
        "bnbcache0_base": f"0x{_grab(r'^BNBCACHE0_BASE=0x([0-9a-fA-F]{8})$', 'BNBCACHE0_BASE').upper()}",
        "bnbcache0_bound": f"0x{_grab(r'^BNBCACHE0_BOUND=0x([0-9a-fA-F]{8})$', 'BNBCACHE0_BOUND').upper()}",
        "bnbcache_s3_idx": int(_grab(r"^BNBCACHE_S3_IDX=(\d+)$", "BNBCACHE_S3_IDX")),
        "final_tag_s3": f"0x{_grab(r'^FINAL_TAG_S3=0x([0-9a-fA-F]+)$', 'FINAL_TAG_S3')}",
        "total_sram_writes": int(_grab(r"^TOTAL_SRAM_WRITES=(\d+)$", "TOTAL_SRAM_WRITES")),
    }
    analysis["final_pc"] = f"0x{int(_grab(r'^FINAL_PC=0x([0-9a-fA-F]{8})$', 'FINAL_PC'), 16):08X}"
    analysis["final_ra"] = f"0x{int(_grab(r'^FINAL_RA=0x([0-9a-fA-F]{8})$', 'FINAL_RA'), 16):08X}"
    analysis["ra_equals_park"] = (int(analysis["final_ra"], 16) == labels["park"])
    analysis["park_hits_per_100_cycles"] = int(_grab(r"^PARK_HITS=(\d+)$", "PARK_HITS"))
    trace_lines = [ln for ln in sim_out.splitlines() if ln.startswith("TRACE ")]
    analysis["trace_cycle_count"] = len(trace_lines)
    analysis["trace_preview"] = trace_lines[:120]
    analysis["rtl_sim_passed"] = (
        analysis["full_completion_ok"]
        and analysis["ra_equals_park"]
        and f"PASS: Repo_Fanglongrui SEHTAG probe V4 mode={mode}" in sim_out
    )
    return analysis


def run_rtl_mode3_hat_sim(run_dir: Path) -> dict:
    """Strictly module-level reference RTL check of mcu_security_system.v using the exact 3 `0x0B`
    words extracted from the compiled candidate binary. Honestly reports every assertion outcome.
    """
    env = os.environ.copy()
    env["PATH"] = f"{IVL_DIR};{env.get('PATH', '')}"

    vvp_path = run_dir / f"{STEM}_mode3_hat.vvp"
    compile_cmd = [
        IVL_DIR / "iverilog.exe",
        "-g2012",
        "-s", "tb_sehtag_probe_v4_mode3_hat",
        "-I", SEHTAG_RTL / "core",
        "-I", SEHTAG_RTL / "utils",
        "-o", vvp_path,
        HERE / TESTBENCH_NAME,
        SEHTAG_RTL / "core" / "mcu_security_system.v",
        SEHTAG_RTL / "core" / "memory_security_instruction_handler.v",
        SEHTAG_RTL / "core" / "mcu_memory_security.v",
    ]
    run_cmd(compile_cmd, run_dir, f"compile_{STEM}_mode3_hat.log", env=env)
    sim_out = run_cmd([IVL_DIR / "vvp.exe", vvp_path], run_dir, f"sim_mode3_hat_0x0b_module_level_verify.log", env=env).replace("\r\n", "\n")

    ops = {}
    op_re = re.compile(
        r"^MODE3_OP\s+(\S+)\s+inst=0x([0-9a-fA-F]{8})\s+valid=(\d+)\s+res=0x([0-9a-fA-F]{8})\s+"
        r"exc=(\d+)\s+exc_code=0x([0-9a-fA-F])\s+mem_err=(\d+)\s+mem_err_type=0x([0-9a-fA-F])\s+"
        r"handler_st=(\d+)\s+mem_st=(\d+)\s+lat=(-?\d+)$",
        re.M,
    )
    for m in op_re.finditer(sim_out):
        ops[m.group(1)] = {
            "inst": f"0x{m.group(2).upper()}",
            "result_valid_o": int(m.group(3)),
            "result_o": f"0x{m.group(4).upper()}",
            "exception_o": int(m.group(5)),
            "exception_code_o": f"0x{m.group(6).upper()}",
            "mem_security_error_o": int(m.group(7)),
            "mem_security_error_type_o": f"0x{m.group(8).upper()}",
            "inst_handler_state": int(m.group(9)),
            "mem_security_state": int(m.group(10)),
            "latency_cycles": int(m.group(11)),
        }

    m_init = re.search(r"^MODE3_HAT_INIT_DONE_CYCLE=(-?\d+)$", sim_out, re.M)
    m_pq = re.search(r"^MODE3_PTR_QUERY addr=0x([0-9a-fA-F]{8}) ptr_freed_o=(\d+) ptr_gen_o=(\d+)$", sim_out, re.M)
    m_ex = re.search(r"^MODE3_EXTRACTED_0B count=(\d+) SET_HBR=0x([0-9a-fA-F]{8}) HALLOC=0x([0-9a-fA-F]{8}) HFREE=0x([0-9a-fA-F]{8})$", sim_out, re.M)

    assertions = {
        "extracted_all_3_0b_words": bool(m_ex and int(m_ex.group(1)) >= 3),
        "set_hbr_res_eq_1": ops.get("SET_HBR", {}).get("result_valid_o") == 1 and ops.get("SET_HBR", {}).get("result_o") == "0x00000001",
        "halloc_res_eq_0x20000000": ops.get("HALLOC", {}).get("result_valid_o") == 1 and ops.get("HALLOC", {}).get("result_o") == "0x20000000",
        "hfree1_res_eq_1": ops.get("HFREE_1ST", {}).get("result_valid_o") == 1 and ops.get("HFREE_1ST", {}).get("result_o") == "0x00000001",
        "hfree2_exception_o_eq_1": ops.get("HFREE_2ND", {}).get("exception_o") == 1,
        "hfree2_mem_security_error_o_eq_1_err_double_free": (
            ops.get("HFREE_2ND", {}).get("mem_security_error_o") == 1
            and ops.get("HFREE_2ND", {}).get("mem_security_error_type_o") == "0x8"
        ),
        "ptr_query_freed_o_eq_1": bool(m_pq and int(m_pq.group(2)) == 1),
    }

    return {
        "evidence_layer": "rtl_module_level_only_mcu_security_system",
        "scope_warning": "Strictly reference-RTL module-level verification of mcu_security_system.v; NOT whole-core integration and NOT silicon UAF protection.",
        "hat_init_done_cycle": int(m_init.group(1)) if m_init else -1,
        "extracted_0b_words": {
            "count": int(m_ex.group(1)) if m_ex else 0,
            "SET_HBR": f"0x{m_ex.group(2).upper()}" if m_ex else None,
            "HALLOC": f"0x{m_ex.group(3).upper()}" if m_ex else None,
            "HFREE": f"0x{m_ex.group(4).upper()}" if m_ex else None,
        },
        "operations": ops,
        "ptr_query": {
            "addr": f"0x{m_pq.group(1).upper()}" if m_pq else None,
            "ptr_freed_o": int(m_pq.group(2)) if m_pq else None,
            "ptr_gen_o": int(m_pq.group(3)) if m_pq else None,
        },
        "assertions": assertions,
        "all_requested_assertions_passed": all(assertions.values()),
    }


def build() -> Path:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    run_dir = HERE / "builds" / f"v4_{stamp}"
    run_dir.mkdir(parents=True, exist_ok=False)

    src = HERE / SOURCE_NAME
    elf = run_dir / f"{STEM}.elf"
    bin_path = run_dir / CANDIDATE_NAME
    hex_path = run_dir / f"{STEM}.hex"

    run_cmd(
        [
            GCC_DIR / "riscv-none-embed-gcc.exe",
            "-march=rv32i",
            "-mabi=ilp32",
            "-nostdlib",
            "-nostartfiles",
            "-Wl,-Ttext=0x0",
            "-Wl,--build-id=none",
            "-o", elf,
            src,
        ],
        run_dir,
        f"gcc_{STEM}.log",
    )
    run_cmd(
        [GCC_DIR / "riscv-none-embed-objcopy.exe", "-O", "binary", elf, bin_path],
        run_dir,
        f"objcopy_{STEM}.log",
    )
    disasm = run_cmd(
        [GCC_DIR / "riscv-none-embed-objdump.exe", "-d", "-M", "no-aliases", elf],
        run_dir,
        f"objdump_{STEM}.log",
    )
    (run_dir / f"{STEM}.disasm.txt").write_text(disasm, encoding="utf-8")

    page = bin_path.read_bytes()
    static_audit = verify_static_rules(page, disasm)
    claim_json(run_dir / f"static_audit_{STEM}.json", static_audit)

    # Write hex padded to 256 words (1024 B) strictly for offline RTL diagnostic verification
    n_words = len(page) // 4
    words = list(struct.unpack(f"<{n_words}I", page))
    hex_words = words + [0x00000013] * max(0, 256 - n_words)
    hex_path.write_text("\n".join(f"{w:08x}" for w in hex_words[:256]) + "\n", encoding="utf-8")

    labels = static_audit["labels"]
    sim_mode1 = run_rtl_core_sim(run_dir, 1, "zero_read_plm_ldptr_mtvec", labels)
    sim_mode2 = run_rtl_core_sim(run_dir, 2, "zero_read_plm_ldptr_vec004_tb_model", labels)
    sim_mode3 = run_rtl_mode3_hat_sim(run_dir)
    claim_json(run_dir / f"rtl_mode1_zero_read_plm_ldptr_mtvec_{STEM}.json", sim_mode1)
    claim_json(run_dir / f"rtl_mode2_zero_read_plm_ldptr_vec004_tb_model_{STEM}.json", sim_mode2)
    claim_json(run_dir / f"rtl_mode3_hat_0x0b_module_level_verify_{STEM}.json", sim_mode3)

    gate1_passed = (
        static_audit["passed"]
        and sim_mode1["rtl_sim_passed"]
        and sim_mode2["rtl_sim_passed"]
        and sim_mode3["all_requested_assertions_passed"]
    )
    failure_reasons = []
    if not static_audit["size_512b_passed"]:
        failure_reasons.append(
            f"SIZE_OVERFLOW_512B ({len(page)} B / {n_words} insts; overflow={len(page)-PAGE_SIZE:+d} B / {n_words-128:+d} insts)"
        )
    if not static_audit["non_size_rules_passed"]:
        failure_reasons.append("STATIC_AUDIT_NON_SIZE_FAILURE")
    if not sim_mode1["rtl_sim_passed"]:
        failure_reasons.append("RTL_MODE1_FAILED")
    if not sim_mode2["rtl_sim_passed"]:
        failure_reasons.append("RTL_MODE2_FAILED")
    if not sim_mode3["all_requested_assertions_passed"]:
        failed_m3 = [k for k, v in sim_mode3["assertions"].items() if not v]
        failure_reasons.append(f"RTL_MODE3_ASSERTIONS_FAILED: {failed_m3}")

    manifest = {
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
        "gate1_passed": gate1_passed,
        "gate1_status": "PASS_SEHTAG_PROBE_V4_GATE1_OFFLINE" if gate1_passed else "STOP_GATE1_FAILED",
        "failure_reasons": failure_reasons,
        "simulation": "PASS" if (sim_mode1["rtl_sim_passed"] and sim_mode2["rtl_sim_passed"] and sim_mode3["all_requested_assertions_passed"]) else "PARTIAL_OR_FAIL",
        "sim_modes": {
            "mode1_zero_read_plm_ldptr_mtvec": {
                "rtl_sim_passed": sim_mode1["rtl_sim_passed"],
                "overall_code": sim_mode1["overall_code"],
                "trap_vector_observed": sim_mode1["trap_vector_observed"],
                "timing_and_hw_measurements": sim_mode1["timing_and_hw_measurements"],
                "step_statuses": sim_mode1["step_statuses"],
                "final_ra": sim_mode1["final_ra"],
                "park_hits": sim_mode1["park_hits_per_100_cycles"],
            },
            "mode2_zero_read_plm_ldptr_vec004_tb_model": {
                "rtl_sim_passed": sim_mode2["rtl_sim_passed"],
                "tb_applied_vec004_model": True,
                "overall_code": sim_mode2["overall_code"],
                "trap_vector_observed": sim_mode2["trap_vector_observed"],
                "timing_and_hw_measurements": sim_mode2["timing_and_hw_measurements"],
                "step_statuses": sim_mode2["step_statuses"],
                "final_ra": sim_mode2["final_ra"],
                "park_hits": sim_mode2["park_hits_per_100_cycles"],
            },
            "mode3_hat_0x0b_module_level_verify": {
                "evidence_layer": sim_mode3["evidence_layer"],
                "hat_init_done_cycle": sim_mode3["hat_init_done_cycle"],
                "assertions": sim_mode3["assertions"],
                "all_requested_assertions_passed": sim_mode3["all_requested_assertions_passed"],
                "operations": sim_mode3["operations"],
                "ptr_query": sim_mode3["ptr_query"],
            },
        },
    }
    claim_json(run_dir / "manifest.json", manifest)
    print(f"BUILD_DIR={run_dir}")
    print(f"PAGE_SIZE={len(page)} B ({n_words} insts)")
    print(f"PAGE_SHA256={digest(page)}")
    print(f"GATE1_STATUS={manifest['gate1_status']}")
    if failure_reasons:
        print(f"FAILURE_REASONS={json.dumps(failure_reasons, ensure_ascii=False)}")
    return run_dir


def verified_build(build_dir: Path) -> tuple[bytes, dict[str, int], dict]:
    manifest = json.loads((build_dir / "manifest.json").read_text(encoding="utf-8"))
    page = (build_dir / CANDIDATE_NAME).read_bytes()
    if (
        not manifest.get("gate1_passed")
        or manifest.get("page_sha256") != digest(page)
        or manifest.get("source_sha256") != file_hash(HERE / SOURCE_NAME)
        or manifest.get("testbench_sha256") != file_hash(HERE / TESTBENCH_NAME)
        or len(page) != PAGE_SIZE
    ):
        raise RuntimeError(
            f"REFUSED: Build is not Gate-1-passed exact-512B verified "
            f"(gate1_passed={manifest.get('gate1_passed')}, page_size={len(page)}, reasons={manifest.get('failure_reasons')})"
        )
    return page, manifest["static_audit"]["labels"], manifest


def sample_cold_boot(
    cold,
    debug_process_running,
    run: Path,
    page: bytes,
    labels: dict[str, int],
    stage: str = "cold",
) -> dict:
    """Single halt window double-read of mailbox + 24 B obj SRAM + 8 B PLM SRAM + startup_page (ZERO resume)."""
    mb_bytes = MAILBOX_WORDS * 4
    require_probe_idle()
    if debug_process_running():
        raise RuntimeError("Stop other debug clients before sampling the target mailbox")
    if not (run / "program_verified.json").is_file() or not (run / "restore_pending.json").is_file():
        raise RuntimeError("No verified unrestored SEHTAG probe V4 image in this run")
    where = run / stage
    if where.exists():
        raise RuntimeError(f"Capture stage `{stage}` already attempted")
    cold.board.run_ocd(
        where,
        f"""
    dump_image "@OUT@/mailbox_a.bin" 0x{MAILBOX_ADDR:08X} {mb_bytes}
    dump_image "@OUT@/mailbox_b.bin" 0x{MAILBOX_ADDR:08X} {mb_bytes}
    dump_image "@OUT@/obj_sram_a.bin" 0x{OBJ_SRAM_ADDR:08X} {OBJ_SRAM_BYTES}
    dump_image "@OUT@/obj_sram_b.bin" 0x{OBJ_SRAM_ADDR:08X} {OBJ_SRAM_BYTES}
    dump_image "@OUT@/plm_sram_a.bin" 0x{PLM_SRAM_ADDR:08X} {PLM_SRAM_BYTES}
    dump_image "@OUT@/plm_sram_b.bin" 0x{PLM_SRAM_ADDR:08X} {PLM_SRAM_BYTES}
    dump_image "@OUT@/startup_page.bin" 0 {PAGE_SIZE}
    echo "Q_DONE"
""",
    )
    analysis = analyze_capture_dir(where, page, labels)
    claim_json(where / "result.json", analysis)
    print(json.dumps(analysis, indent=2, ensure_ascii=False), flush=True)
    if not analysis["base_integrity_ok"]:
        raise RuntimeError(f"CY63300 SEHTAG probe V4 base integrity failed: {analysis['base_integrity_checks']}")
    return analysis


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="CY63300 SEHTAG Dual-Breakthrough Probe V4 runner")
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
