"""CY63300 SEHTAG Split Probes V4A (WRSPREG+LDPTR) & V4B (HAT 0x0B)
Independent exact-512-B Gate 1 builder, raw 128-word 9-ironclad-rules static auditor,
layered Repo_Fanglongrui/rtl simulator, staged diagnostic classifiers (supporting partial/stalled
runs including V4B B5 Double-Free hang rescue), and silicon-safe Gate 2 board runner.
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
OBJ_SRAM_ADDR = 0x2000F200
OBJ_SRAM_BYTES = 24
PLM_SRAM_ADDR = 0x2000F400
PLM_SRAM_BYTES = 8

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
B4_UAF_INIT = 0x33334444

STANDARD_RET_WORD = 0x00008067
JAL_RA_PLUS4_WORD = 0x004000EF
J_SELF_WORD = 0x0000006F
CSRW_803_ZERO_WORD = 0x80301073
CSRR_T0_803_WORD = 0x803022F3
TESTBENCH_NAME = "tb_sehtag_probe_v4_split.sv"

TARGETS = {
    "v4a": {
        "stem": "sehtag_probe_v4a_ldptr",
        "source": "sehtag_probe_v4a_ldptr.S",
        "candidate": "candidate_sehtag_probe_v4a_ldptr.bin",
        "magic": 0x56344131,  # "V4A1"
        "mailbox_words": 21,
        "complete_idx": 20,
        "clear_sw_word": 0x04042823,  # sw zero, 80(s0)
        "required_labels": (
            "_start", "a_ldptr_point", "a1_after", "a2_after",
            "sehtag_trap", "trap_at_004", "trap_common", "park_entry", "park",
        ),
        "whitelist_words": {
            0x0002805F: ("WRSPREG", "WRSPREG(rs1=t0, bit20=0 -> CSR_PLBR)"),
            0x000009EB: ("LDBNB",   "LDBNB(rd=s3, rs1=zero, bit30=0)"),
            0x400009EB: ("LDBNB",   "LDBNB(rd=s3, rs1=zero, bit30=1)"),
            0x000989CF: ("LDPTR",   "LDPTR(rd=s3, rs1=s3, imm=0)"),
            0x001989DB: ("WRTAG",   "WRTAG(rd=s3, rs1=s3, bit20=1 -> P=1, trust=0)"),
        },
        "mailbox_fields": (
            "magic",            # [00] 0x00
            "entry",            # [01] 0x04
            "stage_reached",    # [02] 0x08
            "mtvec_orig",       # [03] 0x0C
            "a_plbr_set",       # [04] 0x10
            "a_s3_after_ldptr", # [05] 0x14
            "a1_trap_cnt",      # [06] 0x18
            "a1_mcause",        # [07] 0x1C
            "a1_buf0",          # [08] 0x20
            "a1_buf1",          # [09] 0x24
            "a1_buf3",          # [10] 0x28
            "a2_trap_cnt",      # [11] 0x2C
            "a2_mcause",        # [12] 0x30
            "a2_oob0",          # [13] 0x34
            "a2_oob1",          # [14] 0x38
            "plbr_restored",    # [15] 0x3C
            "mtvec_restored",   # [16] 0x40
            "csr_803_final",    # [17] 0x44
            "total_mtvec_cnt",  # [18] 0x48
            "total_vec004_cnt", # [19] 0x4C
            "complete",         # [20] 0x50
        ),
    },
    "v4b": {
        "stem": "sehtag_probe_v4b_hat",
        "source": "sehtag_probe_v4b_hat.S",
        "candidate": "candidate_sehtag_probe_v4b_hat.bin",
        "magic": 0x56344231,  # "V4B1"
        "mailbox_words": 24,
        "complete_idx": 23,
        "clear_sw_word": 0x04042E23,  # sw zero, 92(s0)
        "required_labels": (
            "_start", "hat_wait", "b1_after", "b2_after", "b3_after",
            "b4_after", "b4_skip", "b5_after", "b_prep", "b_store",
            "sehtag_trap", "trap_at_004", "trap_common", "park_entry", "park",
        ),
        "whitelist_words": {
            0x0000550B: ("SET_HBR", "HAT SET_HBR(rd=a0, rs1=x0, rs2=x0, funct3=5)"),
            0x00C5950B: ("HALLOC",  "HAT HALLOC(rd=a0, rs1=a1, rs2=a2, funct3=1)"),
            0x0005A50B: ("HFREE",   "HAT HFREE(rd=a0, rs1=a1, rs2=x0, funct3=2)"),
        },
        "mailbox_fields": (
            "magic",            # [00] 0x00
            "entry",            # [01] 0x04
            "stage_reached",    # [02] 0x08
            "mtvec_orig",       # [03] 0x0C
            "b1_set_hbr_res",   # [04] 0x10
            "b1_trap_cnt",      # [05] 0x14
            "b1_mcause",        # [06] 0x18
            "b2_halloc_addr",   # [07] 0x1C
            "b2_trap_cnt",      # [08] 0x20
            "b2_mcause",        # [09] 0x24
            "b3_hfree1_res",    # [10] 0x28
            "b3_trap_cnt",      # [11] 0x2C
            "b3_mcause",        # [12] 0x30
            "b4_uaf_mem_after", # [13] 0x34
            "b4_uaf_trap_cnt",  # [14] 0x38
            "b4_uaf_mcause",    # [15] 0x3C
            "b5_hfree2_res",    # [16] 0x40
            "b5_trap_cnt",      # [17] 0x44
            "b5_mcause",        # [18] 0x48
            "mtvec_restored",   # [19] 0x4C
            "csr_803_final",    # [20] 0x50
            "total_mtvec_cnt",  # [21] 0x54
            "total_vec004_cnt", # [22] 0x58
            "complete",         # [23] 0x5C
        ),
    },
}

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


def verify_static_rules(target: str, page: bytes, disasm: str) -> dict:
    cfg = TARGETS[target]
    errors: list[str] = []
    if len(page) != PAGE_SIZE:
        errors.append(f"Image size must be exact {PAGE_SIZE} B (128 insts), got {len(page)} B")
        return {"passed": False, "target": target, "errors": errors, "page_bytes": len(page)}

    words = list(struct.unpack("<128I", page))
    labels = parse_labels(disasm)

    for lbl in cfg["required_labels"]:
        if lbl not in labels:
            errors.append(f"Missing required label `{lbl}`")

    if words[0] != 0x00000497:
        errors.append(f"0x000 must be `auipc s1, 0` (0x00000497), got 0x{words[0]:08X}")
    if words[1] != CSRR_T0_803_WORD:
        errors.append(f"0x004 must be `csrr t0, 0x803` (0x{CSRR_T0_803_WORD:08X}), got 0x{words[1]:08X}")
    if (words[2] & 0x707F) != 0x1063 or ((words[2] >> 15) & 0x1F) != 5 or ((words[2] >> 20) & 0x1F) != 0:
        errors.append(f"0x008 must be `bnez t0, trap_at_004`, got 0x{words[2]:08X}")
    if words[3] != 0x2000F437:
        errors.append(f"0x00C must be `lui s0, 0x2000f` (0x2000F437), got 0x{words[3]:08X}")
    if words[4] != cfg["clear_sw_word"]:
        errors.append(f"0x010 must be complete-clear `sw` (0x{cfg['clear_sw_word']:08X}), got 0x{words[4]:08X}")

    if labels.get("park_entry") != 0x1F0 or labels.get("park") != 0x1F4:
        errors.append(f"Expected park_entry=0x1F0 and park=0x1F4, got {labels.get('park_entry')} / {labels.get('park')}")
    if words[124:128] != [JAL_RA_PLUS4_WORD, J_SELF_WORD, J_SELF_WORD, J_SELF_WORD]:
        errors.append(f"0x1F0..0x1FC must be [0x004000EF, 0x0000006F x3], got {[f'0x{w:08X}' for w in words[124:128]]}")

    if "trap_common" in labels and words[labels["trap_common"] // 4] != CSRW_803_ZERO_WORD:
        errors.append("trap_common must start with `csrw 0x803, zero`")

    STANDARD_RV32I_OPCODES = {0x37, 0x17, 0x6F, 0x67, 0x63, 0x03, 0x23, 0x13, 0x33, 0x0F, 0x73}
    HAS_RD_OPCODES = {0x37, 0x17, 0x6F, 0x67, 0x03, 0x13, 0x33, 0x73, 0x6B, 0x5B, 0x4F, 0x0B}
    HAS_RS1_OPCODES = {0x67, 0x63, 0x03, 0x23, 0x13, 0x33, 0x7B, 0x6B, 0x5B, 0x5F, 0x4F, 0x0B}
    HAS_RS2_OPCODES = {0x63, 0x23, 0x33, 0x7B, 0x0B}

    wl = cfg["whitelist_words"]
    subword_hits, tp_hits, bad_jalr_hits, mcycle_hits, non_wl_hits, custom_insts = [], [], [], [], [], []
    nop_pad_count = 0

    for idx, word in enumerate(words):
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

        if word in wl:
            kind, desc = wl[word]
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
        if "trap_common" in labels and addr > labels["trap_common"] + 16 and addr < 0x1F0 and word == 0x00000013:
            nop_pad_count += 1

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
    missing_wl = sorted(set(wl.keys()) - found_unique)
    if missing_wl:
        errors.append(f"Missing whitelisted word(s): {[f'0x{w:08X}' for w in missing_wl]}")

    pic_ok = all(
        lbl in labels and labels[lbl] < 2048 and all(((base + labels[lbl]) & 0xFFFFFFFF) == base + labels[lbl] for base in (0x0, 0x80000, 0x100000))
        for lbl in cfg["required_labels"]
    )
    if not pic_ok:
        errors.append("PIC 3-base relocation failed")

    return {
        "passed": len(errors) == 0,
        "target": target,
        "errors": errors,
        "page_bytes": len(page),
        "instruction_count": len(words),
        "active_instructions": len(words) - nop_pad_count,
        "nop_pad_instructions": nop_pad_count,
        "labels": {k: labels[k] for k in cfg["required_labels"] if k in labels},
        "first_five_words_hex": [f"0x{w:08X}" for w in words[:5]],
        "tail_four_words_hex": [f"0x{w:08X}" for w in words[124:128]],
        "sehtag_whitelisted_instructions": custom_insts,
        "subword_count": len(subword_hits),
        "tp_count": len(tp_hits),
        "non_ret_jalr_count": len(bad_jalr_hits),
        "mcycle_count": len(mcycle_hits),
        "pic_three_bases_verified": pic_ok,
    }


def diagnose_v4a(
    words: list[int],
    *,
    obj_sram_words: list[int] | None = None,
    plm_sram_words: list[int] | None = None,
    snapshots_match: bool = True,
    sram_snapshots_match: bool = True,
    startup_page_match: bool = True,
    evidence_layer: str = "cy63300_silicon_cold_boot_v4a",
) -> dict:
    cfg = TARGETS["v4a"]
    if len(words) != cfg["mailbox_words"]:
        raise RuntimeError(f"Expected {cfg['mailbox_words']} words, got {len(words)}")
    rec = dict(zip(cfg["mailbox_fields"], words))
    stage = rec["stage_reached"]
    complete = (rec["complete"] == 1)

    base_checks = {
        "snapshots_match": snapshots_match,
        "sram_snapshots_match": sram_snapshots_match,
        "startup_page_match": startup_page_match,
        "magic_ok": rec["magic"] == cfg["magic"],
        "entry_aligned_ok": (rec["entry"] & 0xFF) == 0,
    }
    comp_checks = {
        "complete_ok": complete,
        "stage_reached_7": stage == 7,
        "plbr_restored_ok": rec["plbr_restored"] == PLBR_DEFAULT,
        "cleanup_mtvec_and_803_ok": rec["mtvec_restored"] == rec["mtvec_orig"] and rec["csr_803_final"] == 0,
    }
    if obj_sram_words is not None and complete:
        comp_checks["direct_obj_sram_matches_mailbox"] = (
            obj_sram_words[0] == rec["a1_buf0"] and obj_sram_words[1] == rec["a1_buf1"]
            and obj_sram_words[3] == rec["a1_buf3"] and obj_sram_words[4] == rec["a2_oob0"]
            and obj_sram_words[5] == rec["a2_oob1"]
        )
    if plm_sram_words is not None and stage >= 2:
        comp_checks["direct_plm_sram_seeded_ok"] = (plm_sram_words[0] == OBJ_BASE and plm_sram_words[1] == OBJ_BOUND)

    if stage < 5:
        a1_status = "NOT_REACHED"
    elif rec["a1_trap_cnt"] == 0 and rec["a1_buf0"] == A1_BUF0_WRITE and rec["a1_buf1"] == A1_BUF1_WRITE and rec["a1_buf3"] == A1_BUF3_WRITE:
        a1_status = "A1_3X_INBOUNDS_ALLOWED_0_TRAPS"
    elif rec["a1_trap_cnt"] > 0:
        a1_status = f"A1_FALSE_POSITIVE_TRAP_MCAUSE_{rec['a1_mcause']}"
    else:
        a1_status = "A1_WRITE_MISMATCH"

    if stage < 6:
        a2_status = "NOT_REACHED"
    elif rec["a2_trap_cnt"] >= 1 and rec["a2_oob0"] == A2_OOB0_INIT and rec["a2_oob1"] == A2_OOB1_INIT:
        a2_status = "SAME_CYCLE_BOTH_SLOTS_ZERO_COMMIT"
    elif rec["a2_trap_cnt"] >= 1 and rec["a2_oob0"] == A2_OOB_POISON and rec["a2_oob1"] == A2_OOB1_INIT:
        a2_status = "DETECTED_1CYC_DELAY_SLOT0_WRITTEN_SLOT1_ZERO_COMMIT"
    else:
        a2_status = "OOB_INTERCEPT_FAILED"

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
    elif a1_status == "A1_3X_INBOUNDS_ALLOWED_0_TRAPS" and a2_status in (
        "SAME_CYCLE_BOTH_SLOTS_ZERO_COMMIT", "DETECTED_1CYC_DELAY_SLOT0_WRITTEN_SLOT1_ZERO_COMMIT"
    ):
        code = f"V4A_LDPTR_SRAM_BREAKTHROUGH__{a2_status}"
    elif a1_status.startswith("A1_FALSE_POSITIVE"):
        code = "V4A_LDPTR_DID_NOT_LOAD_BOUNDS_A1_FALSE_POSITIVE"
    else:
        code = f"V4A_OTHER__{a1_status}__{a2_status}"

    return {
        "target": "v4a",
        "stem": cfg["stem"],
        "evidence_layer": evidence_layer,
        "base_integrity_ok": base_ok,
        "full_completion_ok": full_ok,
        "complete": complete,
        "stage_reached": stage,
        "overall_code": code,
        "trap_vector_observed": trap_vec,
        "step_statuses": {"a1_inbounds_3x": a1_status, "a2_oob_dual_slot": a2_status},
        "runtime_entry": f"0x{rec['entry']:08X}",
        "base_integrity_checks": base_checks,
        "completion_checks": comp_checks,
        "direct_obj_sram_hex": {f"0x{OBJ_SRAM_ADDR+i*4:08X}": f"0x{w:08X}" for i, w in enumerate(obj_sram_words)} if obj_sram_words else {},
        "direct_plm_sram_hex": {f"0x{PLM_SRAM_ADDR+i*4:08X}": f"0x{w:08X}" for i, w in enumerate(plm_sram_words)} if plm_sram_words else {},
        "mailbox_hex": {k: f"0x{v:08X}" for k, v in rec.items()},
        "mailbox_dec": rec,
    }


def diagnose_v4b(
    words: list[int],
    *,
    snapshots_match: bool = True,
    startup_page_match: bool = True,
    evidence_layer: str = "cy63300_silicon_cold_boot_v4b",
) -> dict:
    cfg = TARGETS["v4b"]
    if len(words) != cfg["mailbox_words"]:
        raise RuntimeError(f"Expected {cfg['mailbox_words']} words, got {len(words)}")
    rec = dict(zip(cfg["mailbox_fields"], words))
    stage = rec["stage_reached"]
    complete = (rec["complete"] == 1)

    base_checks = {
        "snapshots_match": snapshots_match,
        "startup_page_match": startup_page_match,
        "magic_ok": rec["magic"] == cfg["magic"],
        "entry_aligned_ok": (rec["entry"] & 0xFF) == 0,
    }
    comp_checks = {
        "complete_ok": complete,
        "stage_reached_7": stage == 7,
        "cleanup_mtvec_and_803_ok": rec["mtvec_restored"] == rec["mtvec_orig"] and rec["csr_803_final"] == 0,
    }

    def _hat_step(min_stage: int, res_val: int, trap_cnt: int, mcause: int, ok_fn) -> str:
        if stage < min_stage:
            return "NOT_REACHED"
        if trap_cnt > 0:
            return f"TRAPPED_MCAUSE_{mcause}"
        if res_val == SENTINEL_DEAD:
            return "NO_WRITEBACK_OBSERVED"
        return "WRITEBACK_ACTIVE" if ok_fn(res_val) else f"WRITEBACK_OTHER_0x{res_val:08X}"

    b1 = _hat_step(2, rec["b1_set_hbr_res"], rec["b1_trap_cnt"], rec["b1_mcause"], lambda v: v == 1)
    b2 = _hat_step(3, rec["b2_halloc_addr"], rec["b2_trap_cnt"], rec["b2_mcause"], lambda v: (v & 0xFFFF0000) == 0x20000000 and v < 0x2000F000 and (v & 3) == 0)
    b3 = _hat_step(4, rec["b3_hfree1_res"], rec["b3_trap_cnt"], rec["b3_mcause"], lambda v: v == 1)

    if stage < 5:
        b4 = "NOT_REACHED"
    elif rec["b4_uaf_mem_after"] == SKIP_MARKER:
        b4 = "SKIPPED_BY_RANGE_GUARD"
    elif rec["b4_uaf_trap_cnt"] > 0 and rec["b4_uaf_mem_after"] == B4_UAF_INIT:
        b4 = "UAF_BLOCKED_ZERO_COMMIT"
    elif rec["b4_uaf_trap_cnt"] > 0:
        b4 = "UAF_TRAPPED_AFTER_WRITE"
    else:
        b4 = "UAF_NOT_BLOCKED"

    if stage < 6:
        b5 = "NOT_REACHED"
    elif stage == 6 and not complete:
        b5 = "STALLED_IN_B5_DOUBLE_FREE_CONSISTENT_WITH_VALID_O_BUG"
    elif rec["b5_trap_cnt"] > 0:
        b5 = f"DOUBLE_FREE_TRAPPED_MCAUSE_{rec['b5_mcause']}"
    elif rec["b5_hfree2_res"] == SENTINEL_DEAD:
        b5 = "NO_WRITEBACK_OBSERVED"
    else:
        b5 = f"NO_TRAP_WRITEBACK_0x{rec['b5_hfree2_res']:08X}"

    base_ok = all(base_checks.values())
    full_ok = base_ok and all(comp_checks.values())

    if not base_ok:
        code = "CAPTURE_INTEGRITY_ERROR"
    elif not complete and stage == 6:
        code = f"INCOMPLETE_RUN_RESCUED_B1_B4_STALLED_AT_B5_DOUBLE_FREE__{b2}__{b4}"
    elif not complete:
        code = f"INCOMPLETE_RUN_STOPPED_AT_STAGE_{stage}"
    elif b1 == "NO_WRITEBACK_OBSERVED" and b2 == "NO_WRITEBACK_OBSERVED" and b4 == "SKIPPED_BY_RANGE_GUARD":
        code = "V4B_NO_WRITEBACK_OBSERVED_B4_SKIP"
    elif b2 == "WRITEBACK_ACTIVE":
        code = f"V4B_HAT_0X0B_ACTIVE__{b4}__{b5}"
    else:
        code = f"V4B_MIXED__{b1}__{b2}__{b4}__{b5}"

    return {
        "target": "v4b",
        "stem": cfg["stem"],
        "evidence_layer": evidence_layer,
        "base_integrity_ok": base_ok,
        "full_completion_ok": full_ok,
        "complete": complete,
        "stage_reached": stage,
        "overall_code": code,
        "step_statuses": {
            "b1_set_hbr": b1, "b2_halloc": b2, "b3_hfree1": b3,
            "b4_uaf_pre_df": b4, "b5_hfree2_df_last": b5,
        },
        "runtime_entry": f"0x{rec['entry']:08X}",
        "base_integrity_checks": base_checks,
        "completion_checks": comp_checks,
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


def _run_v4a_sims(run_dir: Path, labels: dict[str, int]) -> dict:
    env = os.environ.copy()
    env["PATH"] = f"{IVL_DIR};{env.get('PATH', '')}"
    vvp_path = run_dir / "v4a_sim.vvp"
    run_cmd(
        [IVL_DIR / "iverilog.exe", "-g2012", "-s", "tb_v4a_ldptr",
         "-I", SEHTAG_RTL / "core", "-I", SEHTAG_RTL / "utils",
         "-o", vvp_path, HERE / TESTBENCH_NAME, *_sehtag_rtl_files()],
        run_dir, "compile_v4a.log", env=env,
    )
    results = {}
    for mode, mname in ((1, "v4a_zero_read_plm_mtvec"), (2, "v4a_zero_read_plm_vec004_tb_model")):
        out = run_cmd(
            [IVL_DIR / "vvp.exe", vvp_path, f"+mode={mode}", f"+park={labels['park']:x}", f"+trap={labels['sehtag_trap']:x}"],
            run_dir, f"sim_{mname}.log", env=env,
        ).replace("\r\n", "\n")
        words = [int(re.search(rf"^MAILBOX\[{i:02d}\]=0x([0-9a-fA-F]{{8}})$", out, re.M).group(1), 16) for i in range(21)]
        obj_w = [int(re.search(rf"^OBJ_SRAM\[{i}\]=0x([0-9a-fA-F]{{8}})$", out, re.M).group(1), 16) for i in range(6)]
        plm_w = [int(re.search(rf"^PLM_SRAM\[{i}\]=0x([0-9a-fA-F]{{8}})$", out, re.M).group(1), 16) for i in range(2)]
        layer = f"rtl_tinyriscv_core_{mname}"
        ana = diagnose_v4a(words, obj_sram_words=obj_w, plm_sram_words=plm_w, evidence_layer=layer)
        ana["tb_applied_vec004_model"] = (mode == 2)
        ana["ldptr_start_cycle"] = int(re.search(r"^LDPTR_START_CYCLE=(-?\d+)$", out, re.M).group(1))
        ana["ldptr_ready_cycle"] = int(re.search(r"^LDPTR_READY_CYCLE=(-?\d+)$", out, re.M).group(1))
        ana["ldptr_latency_cycles"] = int(re.search(r"^LDPTR_LATENCY_CYCLES=(-?\d+)$", out, re.M).group(1))
        ana["bnbcache0"] = {
            "valid": int(re.search(r"^BNBCACHE0_VALID=(\d+)$", out, re.M).group(1)),
            "base": f"0x{re.search(r'^BNBCACHE0_BASE=0x([0-9a-fA-F]{8})$', out, re.M).group(1).upper()}",
            "bound": f"0x{re.search(r'^BNBCACHE0_BOUND=0x([0-9a-fA-F]{8})$', out, re.M).group(1).upper()}",
        }
        ana["final_ra"] = f"0x{int(re.search(r'^FINAL_RA=0x([0-9a-fA-F]{8})$', out, re.M).group(1), 16):08X}"
        ana["park_hits"] = int(re.search(r"^PARK_HITS=(\d+)$", out, re.M).group(1))
        ana["rtl_sim_passed"] = (
            ana["full_completion_ok"]
            and ana["final_ra"] == "0x000001F4"
            and f"PASS: V4A_LDPTR mode={mode}" in out
        )
        if not ana["rtl_sim_passed"]:
            raise RuntimeError(f"V4A RTL {mname} failed")
        claim_json(run_dir / f"rtl_{mname}.json", ana)
        results[mname] = ana
    return results


def _run_v4b_sims(run_dir: Path, labels: dict[str, int]) -> dict:
    env = os.environ.copy()
    env["PATH"] = f"{IVL_DIR};{env.get('PATH', '')}"

    # Mode 1: whole-core tinyriscv baseline (hat_enable==0)
    vvp_core = run_dir / "v4b_core.vvp"
    run_cmd(
        [IVL_DIR / "iverilog.exe", "-g2012", "-s", "tb_v4b_core",
         "-I", SEHTAG_RTL / "core", "-I", SEHTAG_RTL / "utils",
         "-o", vvp_core, HERE / TESTBENCH_NAME, *_sehtag_rtl_files()],
        run_dir, "compile_v4b_core.log", env=env,
    )
    out1 = run_cmd(
        [IVL_DIR / "vvp.exe", vvp_core, f"+park={labels['park']:x}"],
        run_dir, "sim_v4b_core_hat_off_baseline.log", env=env,
    ).replace("\r\n", "\n")
    words1 = [int(re.search(rf"^MAILBOX\[{i:02d}\]=0x([0-9a-fA-F]{{8}})$", out1, re.M).group(1), 16) for i in range(24)]
    m1 = diagnose_v4b(words1, evidence_layer="rtl_tinyriscv_core_v4b_hat_off_baseline")
    m1["b1_entry_cycle"] = int(re.search(r"^B1_ENTRY_CYCLE=(-?\d+)$", out1, re.M).group(1))
    m1["b1_entry_hat_state"] = int(re.search(r"^B1_ENTRY_HAT_STATE=(-?\d+)$", out1, re.M).group(1))
    m1["final_ra"] = f"0x{int(re.search(r'^FINAL_RA=0x([0-9a-fA-F]{8})$', out1, re.M).group(1), 16):08X}"
    m1["park_hits"] = int(re.search(r"^PARK_HITS=(\d+)$", out1, re.M).group(1))
    m1["rtl_sim_passed"] = (
        m1["full_completion_ok"] and m1["final_ra"] == "0x000001F4" and "PASS: V4B_CORE_HAT_OFF_BASELINE" in out1
    )
    if not m1["rtl_sim_passed"]:
        raise RuntimeError("V4B Mode 1 core baseline failed")
    claim_json(run_dir / "rtl_v4b_core_hat_off_baseline.json", m1)

    # Mode 2: standalone mcu_security_system.v module-level verification (strictly scoped!)
    vvp_hat = run_dir / "v4b_hat_mod.vvp"
    run_cmd(
        [IVL_DIR / "iverilog.exe", "-g2012", "-s", "tb_v4b_mode2_hat",
         "-I", SEHTAG_RTL / "core", "-I", SEHTAG_RTL / "utils",
         "-o", vvp_hat, HERE / TESTBENCH_NAME,
         SEHTAG_RTL / "core" / "mcu_security_system.v",
         SEHTAG_RTL / "core" / "memory_security_instruction_handler.v",
         SEHTAG_RTL / "core" / "mcu_memory_security.v"],
        run_dir, "compile_v4b_hat_mod.log", env=env,
    )
    out2 = run_cmd([IVL_DIR / "vvp.exe", vvp_hat], run_dir, "sim_v4b_hat_0x0b_module_level_verify.log", env=env).replace("\r\n", "\n")

    ops = {}
    op_re = re.compile(
        r"^MODE2_HAT_OP\s+(\S+)\s+inst=0x([0-9a-fA-F]{8})\s+valid=(\d+)\s+res=0x([0-9a-fA-F]{8})\s+"
        r"exc=(\d+)\s+exc_code=0x([0-9a-fA-F])\s+mem_err=(\d+)\s+mem_err_type=0x([0-9a-fA-F])\s+"
        r"handler_st=(\d+)\s+mem_st=(\d+)\s+lat=(-?\d+)$", re.M,
    )
    for m in op_re.finditer(out2):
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
    m_pq = re.search(r"^MODE2_PTR_QUERY addr=0x([0-9a-fA-F]{8}) ptr_freed_o=(\d+) ptr_gen_o=(\d+)$", out2, re.M)
    known_bug = (ops["HFREE_2ND"]["exception_o"] == 0 and ops["HFREE_2ND"]["inst_handler_state"] == 3)
    m2 = {
        "evidence_layer": "rtl_module_level_only_mcu_security_system",
        "scope_warning": "Strictly reference-RTL module-level check of unmodified mcu_security_system.v; NOT whole-core integration and NOT silicon UAF protection.",
        "hat_init_done_cycle": int(re.search(r"^MODE2_HAT_INIT_DONE_CYCLE=(-?\d+)$", out2, re.M).group(1)),
        "operations": ops,
        "ptr_query": {"addr": f"0x{m_pq.group(1).upper()}", "ptr_freed_o": int(m_pq.group(2)), "ptr_gen_o": int(m_pq.group(3))},
        "known_unmodified_rtl_valid_o_bug": known_bug,
        "assertions": {
            "set_hbr_res_eq_1": ops["SET_HBR"]["result_o"] == "0x00000001" and ops["SET_HBR"]["result_valid_o"] == 1,
            "halloc_res_eq_0x20000000": ops["HALLOC"]["result_o"] == "0x20000000" and ops["HALLOC"]["result_valid_o"] == 1,
            "hfree1_res_eq_1": ops["HFREE_1ST"]["result_o"] == "0x00000001" and ops["HFREE_1ST"]["result_valid_o"] == 1,
            "ptr_query_freed_o_eq_1": int(m_pq.group(2)) == 1,
            "hfree2_mem_security_err_double_free": ops["HFREE_2ND"]["mem_security_error_o"] == 1 and ops["HFREE_2ND"]["mem_security_error_type_o"] == "0x8",
        },
        "rtl_sim_passed": "PASS: V4B_HAT_MODULE_LEVEL" in out2,
    }
    if not (m2["rtl_sim_passed"] and all(m2["assertions"].values())):
        raise RuntimeError(f"V4B Mode 2 HAT module check failed: {m2['assertions']}")
    claim_json(run_dir / "rtl_v4b_hat_0x0b_module_level_verify.json", m2)
    return {"v4b_core_hat_off_baseline": m1, "v4b_hat_0x0b_module_level_verify": m2}


def build(target: str) -> Path:
    cfg = TARGETS[target]
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    run_dir = HERE / "builds" / f"{target}_{stamp}"
    run_dir.mkdir(parents=True, exist_ok=False)

    src = HERE / cfg["source"]
    elf = run_dir / f"{cfg['stem']}.elf"
    bin_path = run_dir / cfg["candidate"]
    hex_path = run_dir / f"{cfg['stem']}.hex"

    run_cmd(
        [GCC_DIR / "riscv-none-embed-gcc.exe", "-march=rv32i", "-mabi=ilp32",
         "-nostdlib", "-nostartfiles", "-Wl,-Ttext=0x0", "-Wl,--build-id=none", "-o", elf, src],
        run_dir, f"gcc_{target}.log",
    )
    run_cmd([GCC_DIR / "riscv-none-embed-objcopy.exe", "-O", "binary", elf, bin_path], run_dir, f"objcopy_{target}.log")
    disasm = run_cmd([GCC_DIR / "riscv-none-embed-objdump.exe", "-d", "-M", "no-aliases", elf], run_dir, f"objdump_{target}.log")
    (run_dir / f"{cfg['stem']}.disasm.txt").write_text(disasm, encoding="utf-8")

    page = bin_path.read_bytes()
    static_audit = verify_static_rules(target, page, disasm)
    claim_json(run_dir / f"static_audit_{target}.json", static_audit)
    if not static_audit["passed"]:
        raise RuntimeError(f"Static audit FAILED for {target}: {static_audit['errors']}")

    words = struct.unpack("<128I", page)
    hex_path.write_text("\n".join(f"{w:08x}" for w in words) + "\n", encoding="utf-8")

    labels = static_audit["labels"]
    sims = _run_v4a_sims(run_dir, labels) if target == "v4a" else _run_v4b_sims(run_dir, labels)

    manifest = {
        "target": target,
        "stem": cfg["stem"],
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
    print(f"TARGET={target.upper()} BUILD_DIR={run_dir}")
    print(f"PAGE_SIZE={len(page)} B PAGE_SHA256={digest(page)}")
    print(f"PASS_{target.upper()}_GATE1_OFFLINE")
    return run_dir


def verified_build(target: str, build_dir: Path) -> tuple[bytes, dict[str, int], dict]:
    cfg = TARGETS[target]
    manifest = json.loads((build_dir / "manifest.json").read_text(encoding="utf-8"))
    page = (build_dir / cfg["candidate"]).read_bytes()
    if (
        manifest.get("target") != target
        or not manifest.get("gate1_passed")
        or manifest.get("page_sha256") != digest(page)
        or manifest.get("source_sha256") != file_hash(HERE / cfg["source"])
        or manifest.get("testbench_sha256") != file_hash(HERE / TESTBENCH_NAME)
        or len(page) != PAGE_SIZE
    ):
        raise RuntimeError(f"Build evidence mismatch or Gate 1 not passed for {target}")
    return page, manifest["static_audit"]["labels"], manifest


def analyze_capture_dir(target: str, where: Path, expected_page: bytes) -> dict:
    cfg = TARGETS[target]
    mb_bytes = cfg["mailbox_words"] * 4
    mb_a = (where / "mailbox_a.bin").read_bytes()
    mb_b = (where / "mailbox_b.bin").read_bytes()
    startup_page = (where / "startup_page.bin").read_bytes()
    if len(mb_a) != mb_bytes or len(mb_b) != mb_bytes:
        raise RuntimeError(f"Unexpected mailbox size for {target}: {len(mb_a)}, {len(mb_b)}")
    words = list(struct.unpack(f"<{cfg['mailbox_words']}I", mb_a))
    if target == "v4a":
        obj_a = (where / "obj_sram_a.bin").read_bytes()
        obj_b = (where / "obj_sram_b.bin").read_bytes()
        plm_a = (where / "plm_sram_a.bin").read_bytes()
        plm_b = (where / "plm_sram_b.bin").read_bytes()
        return diagnose_v4a(
            words,
            obj_sram_words=list(struct.unpack("<6I", obj_a)),
            plm_sram_words=list(struct.unpack("<2I", plm_a)),
            snapshots_match=(mb_a == mb_b),
            sram_snapshots_match=(obj_a == obj_b and plm_a == plm_b),
            startup_page_match=(startup_page == expected_page),
        )
    return diagnose_v4b(words, snapshots_match=(mb_a == mb_b), startup_page_match=(startup_page == expected_page))


def sample_cold_boot(target: str, cold, debug_process_running, run: Path, page: bytes, stage: str = "cold") -> dict:
    cfg = TARGETS[target]
    mb_bytes = cfg["mailbox_words"] * 4
    require_probe_idle()
    if debug_process_running():
        raise RuntimeError("Stop other debug clients before sampling")
    if not (run / "program_verified.json").is_file() or not (run / "restore_pending.json").is_file():
        raise RuntimeError(f"No verified unrestored {target} image in this run")
    where = run / stage
    if where.exists():
        raise RuntimeError(f"Capture stage `{stage}` already attempted")
    extra_dumps = ""
    if target == "v4a":
        extra_dumps = f"""
    dump_image "@OUT@/obj_sram_a.bin" 0x{OBJ_SRAM_ADDR:08X} {OBJ_SRAM_BYTES}
    dump_image "@OUT@/obj_sram_b.bin" 0x{OBJ_SRAM_ADDR:08X} {OBJ_SRAM_BYTES}
    dump_image "@OUT@/plm_sram_a.bin" 0x{PLM_SRAM_ADDR:08X} {PLM_SRAM_BYTES}
    dump_image "@OUT@/plm_sram_b.bin" 0x{PLM_SRAM_ADDR:08X} {PLM_SRAM_BYTES}"""
    cold.board.run_ocd(
        where,
        f"""
    dump_image "@OUT@/mailbox_a.bin" 0x{MAILBOX_ADDR:08X} {mb_bytes}
    dump_image "@OUT@/mailbox_b.bin" 0x{MAILBOX_ADDR:08X} {mb_bytes}{extra_dumps}
    dump_image "@OUT@/startup_page.bin" 0 {PAGE_SIZE}
    echo "Q_DONE"
""",
    )
    analysis = analyze_capture_dir(target, where, page)
    claim_json(where / "result.json", analysis)
    print(json.dumps(analysis, indent=2, ensure_ascii=False), flush=True)
    if not analysis["base_integrity_ok"]:
        raise RuntimeError(f"CY63300 {target} base integrity failed: {analysis['base_integrity_checks']}")
    return analysis


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="CY63300 SEHTAG Split Probes V4A & V4B runner")
    parser.add_argument("--target", choices=("v4a", "v4b"), required=True)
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
        build(args.target)
        return

    page, _labels, _manifest = verified_build(args.target, args.build_dir)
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
        sample_cold_boot(args.target, cold, debug_process_running, run, page, stage="cold")
    elif args.action == "restore":
        require_probe_idle()
        cold.restore(run, tcl, original, image)


if __name__ == "__main__":
    main()
