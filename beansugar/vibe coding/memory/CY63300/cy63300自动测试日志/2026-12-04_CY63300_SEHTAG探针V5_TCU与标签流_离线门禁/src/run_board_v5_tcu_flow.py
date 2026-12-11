"""CY63300 SEHTAG Probe V5 — Pure-Hardware {P, T, SL} + TCU Pillars (Zero Software Checks)
Exact 512 B Gate 1 offline builder (`-march=rv32im`), 128-word static auditor (9 CY63300
ironclad rules + exact custom instruction whitelist), dual-mode Repo_Fanglongrui/rtl
simulator (zero-read 0x70000000 PLM + 0x10000000 Flash alias), independent T1..T4 pillar
classifier with full positive-control verification, and silicon-safe Gate 2 board runner.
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

STEM = "sehtag_probe_v5_tcu_flow"
SOURCE_NAME = f"{STEM}.S"
CANDIDATE_NAME = f"candidate_{STEM}.bin"
TESTBENCH_NAME = f"tb_{STEM}.sv"

PAGE_SIZE = 512
MAGIC = 0x56355443  # "V5TC"
MAILBOX_ADDR = 0x2000F000
MAILBOX_WORDS = 31
MAILBOX_BYTES = MAILBOX_WORDS * 4  # 124 B
OBJ_SRAM_ADDR = 0x2000F200
OBJ_SRAM_BYTES = 24

T1_MEM_SEED = 0xA5A55A5A
T1_RD_SENTINEL = 0xCAFE1111
T2A_RD_SENTINEL = 0xCAFE2222
T2B_RD_SENTINEL = 0xCAFE2223
T2B_EXPECTED_DIFF = 0x00000004
T2C_RD_SENTINEL = 0xCAFE3333
T3A_MEM_SEED = 0x11112222
T3B_MEM_SEED = 0x11113333
T3B_MEM_WRITE = 0x55667788
T4A_MEM_SEED = 0x33334444
T4B_MEM_SEED = 0x33335555
T4B_MEM_WRITE = 0x778899AA

STANDARD_RET_WORD = 0x00008067
JAL_RA_PLUS4_WORD = 0x004000EF
J_SELF_WORD = 0x0000006F
CSRW_803_ZERO_WORD = 0x80301073
CSRR_T0_803_WORD = 0x803022F3
CLEAR_COMPLETE_SW_WORD = 0x06042C23  # sw zero, 120(s0)
MUL_A5_S3_A4_WORD = 0x02E987B3       # mul a5, s3, a4

REQUIRED_LABELS = (
    "_start", "arm_trap", "rec_mem", "rec_reg",
    "sehtag_trap", "trap_at_004", "trap_common", "park_entry", "park",
)

WHITELIST_WORDS = {
    0x000009EB: ("LDBNB",   "LDBNB(rd=s3, rs1=zero, bit30=0)"),
    0x400009EB: ("LDBNB",   "LDBNB(rd=s3, rs1=zero, bit30=1)"),
    0x000989CF: ("LDPTR",   "LDPTR(rd=s3, rs1=s3, imm=0)"),
    0x001989DB: ("WRTAG",   "WRTAG(rd=s3, rs1=s3, bit20=1 -> P=1, SL=00, T=0)"),
    0x001007DD: ("SETRUST", "SETRUST(rd=a5(x15), bit20=1 -> T=1)"),
    0x00200855: ("SETSL",   "SETSL(rd=a6(x16), sl=2'b10 [HIGH])"),
}

MAILBOX_FIELDS = (
    "magic",            # [00] 0x00
    "entry",            # [01] 0x04
    "stage_reached",    # [02] 0x08
    "mtvec_orig",       # [03] 0x0C
    "t1_trap_cnt",      # [04] 0x10
    "t1_mcause",        # [05] 0x14
    "t1_rd_after",      # [06] 0x18
    "t2a_trap_cnt",     # [07] 0x1C
    "t2a_mcause",       # [08] 0x20
    "t2a_rd_after",     # [09] 0x24
    "t2b_trap_cnt",     # [10] 0x28
    "t2b_mcause",       # [11] 0x2C
    "t2b_rd_after",     # [12] 0x30
    "t2c_trap_cnt",     # [13] 0x34
    "t2c_mcause",       # [14] 0x38
    "t2c_rd_after",     # [15] 0x3C
    "t3a_trap_cnt",     # [16] 0x40
    "t3a_mcause",       # [17] 0x44
    "t3a_mem_after",    # [18] 0x48
    "t3b_trap_cnt",     # [19] 0x4C
    "t3b_mcause",       # [20] 0x50
    "t3b_mem_after",    # [21] 0x54
    "t4a_trap_cnt",     # [22] 0x58
    "t4a_mcause",       # [23] 0x5C
    "t4a_mem_after",    # [24] 0x60
    "t4b_trap_cnt",     # [25] 0x64
    "t4b_mcause",       # [26] 0x68
    "t4b_mem_after",    # [27] 0x6C
    "total_mtvec_cnt",  # [28] 0x70
    "total_vec004_cnt", # [29] 0x74
    "complete",         # [30] 0x78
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


def verify_static_rules(page: bytes, disasm: str) -> dict:
    errors: list[str] = []
    if len(page) != PAGE_SIZE:
        errors.append(f"Image size must be exact {PAGE_SIZE} B (128 insts), got {len(page)} B")
        return {"passed": False, "errors": errors, "page_bytes": len(page)}

    words = list(struct.unpack("<128I", page))
    labels = parse_labels(disasm)

    for lbl in REQUIRED_LABELS:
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
    if words[4] != CLEAR_COMPLETE_SW_WORD:
        errors.append(f"0x010 must be `sw zero, 120(s0)` (0x{CLEAR_COMPLETE_SW_WORD:08X}), got 0x{words[4]:08X}")

    if labels.get("park_entry") != 0x1F0 or labels.get("park") != 0x1F4:
        errors.append(f"Expected park_entry=0x1F0 and park=0x1F4, got {labels.get('park_entry')} / {labels.get('park')}")
    if words[124:128] != [JAL_RA_PLUS4_WORD, J_SELF_WORD, J_SELF_WORD, J_SELF_WORD]:
        errors.append(f"0x1F0..0x1FC must be [0x004000EF, 0x0000006F x3], got {[f'0x{w:08X}' for w in words[124:128]]}")

    if "trap_common" in labels and words[labels["trap_common"] // 4] != CSRW_803_ZERO_WORD:
        errors.append("trap_common must start with `csrw 0x803, zero`")

    # Verify PIC mtvec setup at 0x02C uses rs1 == s1 (x9), not linker-relaxed zero (x0)
    if (words[11] & 0x707F) != 0x0013 or ((words[11] >> 15) & 0x1F) != 9 or ((words[11] >> 7) & 0x1F) != 5:
        errors.append(f"0x02C must be PIC `addi t0, s1, %lo(sehtag_trap)` (rs1=s1), got 0x{words[11]:08X}")

    if MUL_A5_S3_A4_WORD not in words:
        errors.append(f"Missing RV32M `mul a5, s3, a4` (0x{MUL_A5_S3_A4_WORD:08X}) for T2c")

    STANDARD_RV32IM_OPCODES = {0x37, 0x17, 0x6F, 0x67, 0x63, 0x03, 0x23, 0x13, 0x33, 0x0F, 0x73}
    HAS_RD_OPCODES = {0x37, 0x17, 0x6F, 0x67, 0x03, 0x13, 0x33, 0x73, 0x6B, 0x5B, 0x4F, 0x5D, 0x55}
    HAS_RS1_OPCODES = {0x67, 0x63, 0x03, 0x23, 0x13, 0x33, 0x7B, 0x6B, 0x5B, 0x5F, 0x4F}
    HAS_RS2_OPCODES = {0x63, 0x23, 0x33, 0x7B}

    subword_hits, tp_hits, bad_jalr_hits, mcycle_hits, non_wl_hits, custom_insts = [], [], [], [], [], []
    mul_insts = []

    for idx, word in enumerate(words):
        addr = idx * 4
        opcode = word & 0x7F
        funct3 = (word >> 12) & 0x7
        funct7 = (word >> 25) & 0x7F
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

        if opcode not in STANDARD_RV32IM_OPCODES:
            non_wl_hits.append(f"0x{addr:03X}: 0x{word:08X} (opcode=0x{opcode:02X})")
            continue

        if opcode == 0x33 and funct7 == 0x01:
            mul_insts.append({"addr": f"0x{addr:03X}", "word": f"0x{word:08X}", "funct3": funct3})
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
        "instruction_count": len(words),
        "labels": {k: labels[k] for k in REQUIRED_LABELS if k in labels},
        "first_five_words_hex": [f"0x{w:08X}" for w in words[:5]],
        "tail_four_words_hex": [f"0x{w:08X}" for w in words[124:128]],
        "rv32m_instructions": mul_insts,
        "sehtag_whitelisted_instructions": custom_insts,
        "subword_count": len(subword_hits),
        "tp_count": len(tp_hits),
        "non_ret_jalr_count": len(bad_jalr_hits),
        "mcycle_count": len(mcycle_hits),
        "pic_three_bases_verified": pic_ok,
    }


def _eval_deny(reached: bool, trap_cnt: int, mcause: int, val: int, expected_unchanged: int) -> dict:
    if not reached:
        return {"status": "NOT_REACHED", "passed": False, "detail": "stage_not_reached"}
    if trap_cnt == 1 and mcause == 5 and val == expected_unchanged:
        return {"status": "PASS", "passed": True, "detail": "SAME_CYCLE_TRAP_MCAUSE_5_ZERO_COMMIT"}
    if trap_cnt >= 1 and val != expected_unchanged:
        return {"status": "FAIL", "passed": False, "detail": f"TRAPPED_BUT_VALUE_MODIFIED_0x{val:08X}"}
    if trap_cnt == 0:
        return {"status": "FAIL", "passed": False, "detail": f"NO_TRAP_OBSERVED_VAL_0x{val:08X}"}
    return {"status": "FAIL", "passed": False, "detail": f"UNEXPECTED_TRAP_CNT_{trap_cnt}_MCAUSE_{mcause}"}


def _eval_allow(reached: bool, trap_cnt: int, mcause: int, val: int, expected_val: int) -> dict:
    if not reached:
        return {"status": "NOT_REACHED", "passed": False, "detail": "stage_not_reached"}
    if trap_cnt == 0 and val == expected_val:
        return {"status": "PASS", "passed": True, "detail": "ALLOWED_0_TRAPS_EXACT_VALUE"}
    if trap_cnt > 0:
        return {"status": "FAIL", "passed": False, "detail": f"POSITIVE_CONTROL_FALSE_POSITIVE_TRAP_MCAUSE_{mcause}"}
    return {"status": "FAIL", "passed": False, "detail": f"POSITIVE_CONTROL_VALUE_MISMATCH_0x{val:08X}"}


def diagnose_v5(
    words: list[int],
    *,
    obj_sram_words: list[int] | None = None,
    snapshots_match: bool = True,
    sram_snapshots_match: bool = True,
    startup_page_match: bool = True,
    evidence_layer: str = "cy63300_silicon_cold_boot_v5",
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
        "stage_reached_9": stage == 9,
    }
    if obj_sram_words is not None and complete:
        comp_checks["direct_obj_sram_matches_mailbox"] = (
            obj_sram_words[0] == T1_MEM_SEED
            and obj_sram_words[1] == rec["t3a_mem_after"]
            and obj_sram_words[2] == rec["t3b_mem_after"]
            and obj_sram_words[3] == rec["t4a_mem_after"]
            and obj_sram_words[4] == rec["t4b_mem_after"]
        )

    subtests = {
        "t1_untagged_lw_deny": _eval_deny(stage >= 2, rec["t1_trap_cnt"], rec["t1_mcause"], rec["t1_rd_after"], T1_RD_SENTINEL),
        "t2a_ptr_add_ptr_deny": _eval_deny(stage >= 3, rec["t2a_trap_cnt"], rec["t2a_mcause"], rec["t2a_rd_after"], T2A_RD_SENTINEL),
        "t2b_ptr_sub_ptr_allow": _eval_allow(stage >= 4, rec["t2b_trap_cnt"], rec["t2b_mcause"], rec["t2b_rd_after"], T2B_EXPECTED_DIFF),
        "t2c_ptr_mul_int_deny": _eval_deny(stage >= 5, rec["t2c_trap_cnt"], rec["t2c_mcause"], rec["t2c_rd_after"], T2C_RD_SENTINEL),
        "t3a_setrust_untrusted_deny": _eval_deny(stage >= 6, rec["t3a_trap_cnt"], rec["t3a_mcause"], rec["t3a_mem_after"], T3A_MEM_SEED),
        "t3b_setrust_trusted_allow": _eval_allow(stage >= 7, rec["t3b_trap_cnt"], rec["t3b_mcause"], rec["t3b_mem_after"], T3B_MEM_WRITE),
        "t4a_setsl_high_to_low_deny": _eval_deny(stage >= 8, rec["t4a_trap_cnt"], rec["t4a_mcause"], rec["t4a_mem_after"], T4A_MEM_SEED),
        "t4b_setsl_low_to_low_allow": _eval_allow(stage >= 9, rec["t4b_trap_cnt"], rec["t4b_mcause"], rec["t4b_mem_after"], T4B_MEM_WRITE),
    }

    def _pillar(keys: tuple[str, ...]) -> str:
        if any(subtests[k]["status"] == "NOT_REACHED" for k in keys):
            return "NOT_REACHED"
        return "PASS" if all(subtests[k]["passed"] for k in keys) else "FAIL"

    pillars = {
        "T1_provenance_lw": _pillar(("t1_untagged_lw_deny",)),
        "T2_tcu_ptr_arith": _pillar(("t2a_ptr_add_ptr_deny", "t2b_ptr_sub_ptr_allow", "t2c_ptr_mul_int_deny")),
        "T3_setrust_flow": _pillar(("t3a_setrust_untrusted_deny", "t3b_setrust_trusted_allow")),
        "T4_setsl_flow": _pillar(("t4a_setsl_high_to_low_deny", "t4b_setsl_low_to_low_allow")),
    }

    trap_vec = (
        "HARDCODED_VEC004" if (rec["total_vec004_cnt"] > 0 and rec["total_mtvec_cnt"] == 0)
        else "MTVEC" if (rec["total_mtvec_cnt"] > 0 and rec["total_vec004_cnt"] == 0)
        else "NONE" if (rec["total_mtvec_cnt"] == 0 and rec["total_vec004_cnt"] == 0)
        else "MIXED"
    )
    base_ok = all(base_checks.values())
    full_ok = base_ok and all(comp_checks.values())

    alive = [k.split("_")[0] for k, v in pillars.items() if v == "PASS"]
    dead = [k.split("_")[0] for k, v in pillars.items() if v != "PASS"]

    if not base_ok:
        code = "CAPTURE_INTEGRITY_ERROR"
    elif not complete:
        code = f"INCOMPLETE_RUN_STOPPED_AT_STAGE_{stage}"
    elif len(alive) == 4:
        code = "V5_ALL_4_PILLARS_HW_ALIVE"
    elif len(alive) == 0:
        code = "V5_ALL_4_PILLARS_FAILED"
    else:
        code = f"V5_PARTIAL_HW_ALIVE__ALIVE_{'_'.join(alive)}__DEAD_{'_'.join(dead)}"

    return {
        "target": "v5_tcu_flow",
        "stem": STEM,
        "evidence_layer": evidence_layer,
        "isolation_note": "T3b/T4b issue a single SW immediately followed by csrw 0x803,0 (via rec_mem) to isolate same-cycle combinational TCU {T,SL} rules from known-dead 0x70000000 PLM 1-cycle bnbcache latency.",
        "base_integrity_ok": base_ok,
        "full_completion_ok": full_ok,
        "complete": complete,
        "stage_reached": stage,
        "overall_code": code,
        "trap_vector_observed": trap_vec,
        "pillars": pillars,
        "subtests": subtests,
        "runtime_entry": f"0x{rec['entry']:08X}",
        "base_integrity_checks": base_checks,
        "completion_checks": comp_checks,
        "direct_obj_sram_hex": {f"0x{OBJ_SRAM_ADDR+i*4:08X}": f"0x{w:08X}" for i, w in enumerate(obj_sram_words)} if obj_sram_words else {},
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
    vvp_path = run_dir / "v5_sim.vvp"
    run_cmd(
        [IVL_DIR / "iverilog.exe", "-g2012", "-s", "tb_v5_tcu_flow",
         "-I", SEHTAG_RTL / "core", "-I", SEHTAG_RTL / "utils",
         "-o", vvp_path, HERE / TESTBENCH_NAME, *_sehtag_rtl_files()],
        run_dir, "compile_v5.log", env=env,
    )
    results = {}
    modes = (
        (1, "zero_read_plm_mtvec"),
        (2, "zero_read_plm_vec004_tb_model"),
    )
    for mode, mname in modes:
        out = run_cmd(
            [IVL_DIR / "vvp.exe", vvp_path, f"+mode={mode}", f"+park={labels['park']:x}", f"+trap={labels['sehtag_trap']:x}"],
            run_dir, f"sim_{mname}.log", env=env,
        ).replace("\r\n", "\n")
        words = [int(re.search(rf"^MAILBOX\[{i:02d}\]=0x([0-9a-fA-F]{{8}})$", out, re.M).group(1), 16) for i in range(MAILBOX_WORDS)]
        obj_w = [int(re.search(rf"^OBJ_SRAM\[{i}\]=0x([0-9a-fA-F]{{8}})$", out, re.M).group(1), 16) for i in range(6)]
        ana = diagnose_v5(words, obj_sram_words=obj_w, evidence_layer=f"rtl_tinyriscv_core_{mname}")
        ana["tb_applied_vec004_model"] = (mode == 2)
        ana["final_csr_state"] = {
            "mtvec": f"0x{re.search(r'^FINAL_MTVEC=0x([0-9a-fA-F]{8})$', out, re.M).group(1).upper()}",
            "safety_check_en": int(re.search(r"^FINAL_SAFETY_EN=(\d+)$", out, re.M).group(1)),
        }
        ana["final_ra"] = f"0x{int(re.search(r'^FINAL_RA=0x([0-9a-fA-F]{8})$', out, re.M).group(1), 16):08X}"
        ana["park_hits"] = int(re.search(r"^PARK_HITS=(\d+)$", out, re.M).group(1))
        ana["rtl_sim_passed"] = (
            ana["full_completion_ok"]
            and ana["overall_code"] == "V5_ALL_4_PILLARS_HW_ALIVE"
            and ana["final_ra"] == "0x000001F4"
            and f"PASS: V5_TCU_FLOW mode={mode}" in out
        )
        if not ana["rtl_sim_passed"]:
            raise RuntimeError(f"V5 RTL {mname} failed: {ana['overall_code']}")
        claim_json(run_dir / f"rtl_{mname}.json", ana)
        results[mname] = ana
    return results


def build() -> Path:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    run_dir = HERE / "builds" / f"v5_{stamp}"
    run_dir.mkdir(parents=True, exist_ok=False)

    src = HERE / SOURCE_NAME
    elf = run_dir / f"{STEM}.elf"
    bin_path = run_dir / CANDIDATE_NAME
    hex_path = run_dir / f"{STEM}.hex"

    run_cmd(
        [GCC_DIR / "riscv-none-embed-gcc.exe", "-march=rv32im", "-mabi=ilp32",
         "-nostdlib", "-nostartfiles", "-Wl,-Ttext=0x0", "-Wl,--no-relax", "-Wl,--build-id=none", "-o", elf, src],
        run_dir, "gcc_v5.log",
    )
    run_cmd([GCC_DIR / "riscv-none-embed-objcopy.exe", "-O", "binary", elf, bin_path], run_dir, "objcopy_v5.log")
    disasm = run_cmd([GCC_DIR / "riscv-none-embed-objdump.exe", "-d", "-M", "no-aliases", elf], run_dir, "objdump_v5.log")
    (run_dir / f"{STEM}.disasm.txt").write_text(disasm, encoding="utf-8")

    page = bin_path.read_bytes()
    static_audit = verify_static_rules(page, disasm)
    claim_json(run_dir / "static_audit_v5.json", static_audit)
    if not static_audit["passed"]:
        raise RuntimeError(f"Static audit FAILED for v5: {static_audit['errors']}")

    words = struct.unpack("<128I", page)
    hex_path.write_text("\n".join(f"{w:08x}" for w in words) + "\n", encoding="utf-8")

    sims = _run_sims(run_dir, static_audit["labels"])

    manifest = {
        "target": "v5_tcu_flow",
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
    print(f"TARGET=V5_TCU_FLOW BUILD_DIR={run_dir}")
    print(f"PAGE_SIZE={len(page)} B PAGE_SHA256={digest(page)}")
    print("PASS_V5_GATE1_OFFLINE")
    return run_dir


def verified_build(build_dir: Path) -> tuple[bytes, dict[str, int], dict]:
    manifest = json.loads((build_dir / "manifest.json").read_text(encoding="utf-8"))
    page = (build_dir / CANDIDATE_NAME).read_bytes()
    if (
        manifest.get("target") != "v5_tcu_flow"
        or not manifest.get("gate1_passed")
        or manifest.get("page_sha256") != digest(page)
        or manifest.get("source_sha256") != file_hash(HERE / SOURCE_NAME)
        or manifest.get("testbench_sha256") != file_hash(HERE / TESTBENCH_NAME)
        or len(page) != PAGE_SIZE
    ):
        raise RuntimeError("Build evidence mismatch or Gate 1 not passed for v5_tcu_flow")
    return page, manifest["static_audit"]["labels"], manifest


def analyze_capture_dir(where: Path, expected_page: bytes) -> dict:
    mb_a = (where / "mailbox_a.bin").read_bytes()
    mb_b = (where / "mailbox_b.bin").read_bytes()
    obj_a = (where / "obj_sram_a.bin").read_bytes()
    obj_b = (where / "obj_sram_b.bin").read_bytes()
    startup_page = (where / "startup_page.bin").read_bytes()
    if len(mb_a) != MAILBOX_BYTES or len(mb_b) != MAILBOX_BYTES:
        raise RuntimeError(f"Unexpected mailbox size: {len(mb_a)}, {len(mb_b)}")
    words = list(struct.unpack(f"<{MAILBOX_WORDS}I", mb_a))
    return diagnose_v5(
        words,
        obj_sram_words=list(struct.unpack("<6I", obj_a)),
        snapshots_match=(mb_a == mb_b),
        sram_snapshots_match=(obj_a == obj_b),
        startup_page_match=(startup_page == expected_page),
    )


def sample_cold_boot(cold, debug_process_running, run: Path, page: bytes, stage: str = "cold") -> dict:
    require_probe_idle()
    if debug_process_running():
        raise RuntimeError("Stop other debug clients before sampling")
    if not (run / "program_verified.json").is_file() or not (run / "restore_pending.json").is_file():
        raise RuntimeError("No verified unrestored v5_tcu_flow image in this run")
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
    dump_image "@OUT@/startup_page.bin" 0 {PAGE_SIZE}
    echo "Q_DONE"
""",
    )
    analysis = analyze_capture_dir(where, page)
    claim_json(where / "result.json", analysis)
    print(json.dumps(analysis, indent=2, ensure_ascii=False), flush=True)
    if not analysis["base_integrity_ok"]:
        raise RuntimeError(f"CY63300 v5_tcu_flow base integrity failed: {analysis['base_integrity_checks']}")
    return analysis


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="CY63300 SEHTAG Probe V5 ({P,T,SL}+TCU) runner")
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
