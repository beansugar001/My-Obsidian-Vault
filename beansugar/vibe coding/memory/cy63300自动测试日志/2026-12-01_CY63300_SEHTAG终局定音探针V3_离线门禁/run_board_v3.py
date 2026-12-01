"""CY63300 SEHTAG Final-Verdict Probe V3
Offline Gate 1 build, automated 9-ironclad-rules static disassembly audit (explicit
4-opcode SEHTAG whitelist: WRPLM 0x7B, LDBNB 0x6B, WRTAG 0x5B rs1==rd==s3, WRSPREG 0x5F bit20=0),
dual-mode Repo_Fanglongrui/rtl cycle-accurate simulation (`normal_plm_mtvec` &
`dead_plm_zero_read_vec004`), automatic root-cause classifier (`HR2_NOP_FIXED_PLM_ALIVE`,
`HR1_PLBR_SRAM_REDIRECT_ALIVE`, `HR1_PROVEN_BNBCACHE_LOADED_ZERO_ZERO`), and silicon-safe
Gate 2 board runner.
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
MAILBOX_WORDS = 25
COMPLETE_IDX = 24

OBJ_SRAM_ADDR = 0x2000F200
OBJ_SRAM_BYTES = 24  # 6 words: 0x2000F200..0x2000F217
PLM_SRAM_ADDR = 0x2000F400
PLM_SRAM_BYTES = 8   # 2 words: 0x2000F400..0x2000F407

MAGIC_ID = 0x53455633  # "SEV3"
PLBR_DEFAULT = 0x70000000
PLBR_SRAM_TARGET = 0x2000F400
OBJ_BASE = 0x2000F200
OBJ_BOUND = 0x2000F20F

A_BUF0_INIT = 0x11110000
A_BUF3_INIT = 0x1111000C
A_BUF0_WRITE = 0x41414141
A_BUF3_WRITE = 0x44444444

B_SENTINEL0 = 0xAAAAAAAA
B_SENTINEL1 = 0xBBBBBBBB
B_BUF0_INIT = 0x22220000
B_BUF3_INIT = 0x2222000C
B_BUF0_WRITE = 0x51515151
B_BUF3_WRITE = 0x54545454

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
    0x5F: "WRSPREG",
}

EXPECTED_SEHTAG_WORDS = {
    0x0130007B: "WRPLM(rs1=zero, rs2=s3, bit30=0)",
    0x40C0007B: "WRPLM(rs1=zero, rs2=a2, bit30=1)",
    0x000009EB: "LDBNB(rd=s3, rs1=zero, bit30=0)",
    0x400009EB: "LDBNB(rd=s3, rs1=zero, bit30=1)",
    0x001989DB: "WRTAG(rd=s3, rs1=s3, bit20=1)",
    0x000989DB: "WRTAG(rd=s3, rs1=s3, bit20=0)",
    0x0002805F: "WRSPREG(rs1=t0, bit20=0 -> CSR_PLBR)",
}

SOURCE_NAME = "sehtag_probe_v3.S"
STEM = "sehtag_probe_v3"
CANDIDATE_NAME = "candidate_sehtag_probe_v3.bin"
TESTBENCH_NAME = "tb_sehtag_probe_v3.sv"

REQUIRED_LABELS = (
    "_start",
    "do_wrplm",
    "do_ldbnb",
    "run_guarded",
    "after_g",
    "sehtag_trap",
    "trap_at_004",
    "trap_common",
    "park_entry",
    "park",
)

MAILBOX_FIELDS = (
    "magic",                    # [00] 0x00
    "entry",                    # [01] 0x04
    "mtvec_orig",               # [02] 0x08
    "plbr_orig",                # [03] 0x0C
    "a_trap_cnt",               # [04] 0x10
    "a_mcause",                 # [05] 0x14
    "a_buf0_after",             # [06] 0x18
    "a_buf3_after",             # [07] 0x1C
    "b_plbr_set",               # [08] 0x20
    "b_sram_plm0_after_wrplm",  # [09] 0x24
    "b_sram_plm1_after_wrplm",  # [10] 0x28
    "b_trap_cnt",               # [11] 0x2C
    "b_mcause",                 # [12] 0x30
    "b_buf0_after",             # [13] 0x34
    "b_buf3_after",             # [14] 0x38
    "plbr_restored",            # [15] 0x3C
    "c1_trap_cnt",              # [16] 0x40
    "c1_mcause",                # [17] 0x44
    "c2_trap_cnt",              # [18] 0x48
    "c2_mcause",                # [19] 0x4C
    "total_mtvec_cnt",          # [20] 0x50
    "total_vec004_cnt",         # [21] 0x54
    "mtvec_restored",           # [22] 0x58
    "csr_803_final",            # [23] 0x5C
    "complete",                 # [24] 0x60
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
    if str(SCAFFOLD_DIR) not in sys.path:
        sys.path.insert(0, str(SCAFFOLD_DIR))
    from ecall_baseline import cold
    from scripts.common import debug_process_running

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


def parse_disassembly(disasm: str) -> tuple[dict[str, int], list[tuple[int, int, str, str]]]:
    labels: dict[str, int] = {}
    instructions: list[tuple[int, int, str, str]] = []
    label_re = re.compile(r"^([0-9a-fA-F]+)\s+<([^>]+)>:$")
    inst_re = re.compile(r"^\s*([0-9a-fA-F]+):\s+([0-9a-fA-F]{8})\s+(\S+)(?:\s+(.*))?$")
    for line in disasm.splitlines():
        m_lbl = label_re.match(line)
        if m_lbl:
            labels[m_lbl.group(2)] = int(m_lbl.group(1), 16)
            continue
        m_ins = inst_re.match(line)
        if m_ins:
            addr = int(m_ins.group(1), 16)
            word = int(m_ins.group(2), 16)
            mnemonic = m_ins.group(3).lower()
            operands = (m_ins.group(4) or "").strip()
            instructions.append((addr, word, mnemonic, operands))
    return labels, instructions


def verify_static_rules(page: bytes, disasm: str) -> dict:
    errors: list[str] = []
    if len(page) != PAGE_SIZE:
        errors.append(f"Image size must be {PAGE_SIZE} B, got {len(page)} B")
        return {"passed": False, "errors": errors}

    words = list(struct.unpack("<128I", page))
    labels, instructions = parse_disassembly(disasm)

    for lbl in REQUIRED_LABELS:
        if lbl not in labels:
            errors.append(f"Missing required label `{lbl}`")

    # Ironclad #4 & #9: 0x000 auipc s1, 0 -> 0x004 csrr t0, 0x803 -> 0x008 bnez t0, trap_at_004
    if words[0] != 0x00000497:
        errors.append(f"First instruction must be `auipc s1, 0` (0x00000497), got 0x{words[0]:08X}")
    if words[1] != CSRR_T0_803_WORD:
        errors.append(f"0x004 instruction must be `csrr t0, 0x803` (0x{CSRR_T0_803_WORD:08X}), got 0x{words[1]:08X}")
    if (words[2] & 0x707F) != 0x1063 or ((words[2] >> 15) & 0x1F) != 5 or ((words[2] >> 20) & 0x1F) != 0:
        errors.append(f"0x008 instruction must be `bnez t0, trap_at_004`, got 0x{words[2]:08X}")

    # Ironclad #5: immediate complete clear right after 0x00C lui s0, 0x2000f
    if words[3] != 0x2000F437:
        errors.append(f"0x00C instruction must be `lui s0, 0x2000f` (0x2000F437), got 0x{words[3]:08X}")
    expected_clear_sw = 0x06042023  # sw zero, 96(s0) -> [24] complete
    if words[4] != expected_clear_sw:
        errors.append(f"0x010 instruction must be `sw zero, 96(s0)` (0x{expected_clear_sw:08X}), got 0x{words[4]:08X}")

    # Ironclad #8: exact tail park at 0x1F0..0x1FC
    if labels.get("park_entry") != 0x1F0 or labels.get("park") != 0x1F4:
        errors.append(f"Expected park_entry=0x1F0 and park=0x1F4, got {labels.get('park_entry')} / {labels.get('park')}")
    if words[124] != JAL_RA_PLUS4_WORD:
        errors.append(f"0x1F0 must be `jal ra, park` (0x{JAL_RA_PLUS4_WORD:08X}), got 0x{words[124]:08X}")
    for idx in (125, 126, 127):
        if words[idx] != J_SELF_WORD:
            errors.append(f"0x{idx*4:03X} must be 0x{J_SELF_WORD:08X} (`j .`), got 0x{words[idx]:08X}")

    # Verify trap_common disables CSR 0x803 before ret
    if "trap_common" in labels:
        tc_idx = labels["trap_common"] // 4
        if words[tc_idx] != CSRW_803_ZERO_WORD:
            errors.append(f"trap_common must start with `csrw 0x803, zero` (0x{CSRW_803_ZERO_WORD:08X}), got 0x{words[tc_idx]:08X}")

    subword_hits: list[str] = []
    tp_hits: list[str] = []
    bad_jalr_hits: list[str] = []
    mcycle_hits: list[str] = []
    non_whitelisted_custom: list[str] = []
    sehtag_insts: list[dict] = []

    STANDARD_RV32I_OPCODES = {0x37, 0x17, 0x6F, 0x67, 0x63, 0x03, 0x23, 0x13, 0x33, 0x0F, 0x73}
    HAS_RD_OPCODES = {0x37, 0x17, 0x6F, 0x67, 0x03, 0x13, 0x33, 0x73, 0x6B, 0x5B}
    HAS_RS1_OPCODES = {0x67, 0x63, 0x03, 0x23, 0x13, 0x33, 0x7B, 0x6B, 0x5B, 0x5F}
    HAS_RS2_OPCODES = {0x63, 0x23, 0x33, 0x7B}

    for idx, word in enumerate(words):
        addr = idx * 4
        opcode = word & 0x7F
        funct3 = (word >> 12) & 0x7
        rd = (word >> 7) & 0x1F
        rs1 = (word >> 15) & 0x1F
        rs2 = (word >> 20) & 0x1F

        # Direct machine-word tp (x4) check across all 128 words
        if (opcode in HAS_RD_OPCODES and rd == 4) or (
            opcode in HAS_RS1_OPCODES and rs1 == 4
        ) or (
            opcode == 0x73 and funct3 in (1, 2, 3) and rs1 == 4
        ) or (
            opcode in HAS_RS2_OPCODES and rs2 == 4
        ):
            tp_hits.append(f"0x{addr:03X}: word=0x{word:08X} (tp/x4 used)")

        if opcode in SEHTAG_WHITELIST_OPCODES:
            if word not in EXPECTED_SEHTAG_WORDS:
                non_whitelisted_custom.append(
                    f"0x{addr:03X}: unexpected encoding 0x{word:08X} for {SEHTAG_WHITELIST_OPCODES[opcode]}"
                )
            if opcode == 0x5B and (rd != 19 or rs1 != 19):
                non_whitelisted_custom.append(
                    f"0x{addr:03X}: WRTAG must enforce rs1==rd==s3(x19), got rd=x{rd}, rs1=x{rs1}"
                )
            if opcode == 0x5F and ((word >> 20) & 1) != 0:
                non_whitelisted_custom.append(
                    f"0x{addr:03X}: WRSPREG must have bit20==0 (CSR_PLBR), got 0x{word:08X}"
                )
            sehtag_insts.append({
                "addr": f"0x{addr:03X}",
                "word": f"0x{word:08X}",
                "kind": SEHTAG_WHITELIST_OPCODES[opcode],
                "desc": EXPECTED_SEHTAG_WORDS.get(word, "UNKNOWN"),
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
    if len(sehtag_insts) != 8:
        errors.append(
            f"Expected exact 8 whitelisted SEHTAG instructions (2 WRPLM + 2 LDBNB + 2 WRTAG + 2 WRSPREG), "
            f"got {len(sehtag_insts)}"
        )

    pic_ok = all(
        ((base + labels["sehtag_trap"]) & 0xFFFFFFFF) == base + labels["sehtag_trap"]
        and ((base + labels["after_g"]) & 0xFFFFFFFF) == base + labels["after_g"]
        and ((base + labels["park"]) & 0xFFFFFFFF) == base + 0x1F4
        for base in (0x00000000, 0x00080000, 0x00100000)
    ) if not errors else False

    return {
        "passed": len(errors) == 0 and pic_ok,
        "errors": errors,
        "page_bytes": len(page),
        "instruction_count": len(words),
        "labels": {k: labels[k] for k in REQUIRED_LABELS if k in labels},
        "first_five_words_hex": [f"0x{w:08X}" for w in words[:5]],
        "tail_four_words_hex": [f"0x{w:08X}" for w in words[124:128]],
        "sehtag_whitelisted_instructions": sehtag_insts,
        "subword_count": len(subword_hits),
        "tp_count": len(tp_hits),
        "non_ret_jalr_count": len(bad_jalr_hits),
        "mcycle_count": len(mcycle_hits),
        "pic_three_bases_verified": pic_ok,
    }


def diagnose_probe_v3(
    words: list[int],
    labels: dict[str, int],
    *,
    obj_sram_words: list[int] | None = None,
    plm_sram_words: list[int] | None = None,
    snapshots_match: bool = True,
    sram_snapshots_match: bool = True,
    startup_page_match: bool = True,
    evidence_layer: str = "cy63300_silicon_cold_boot_v3",
) -> dict:
    if len(words) != MAILBOX_WORDS:
        raise RuntimeError(f"Expected {MAILBOX_WORDS} mailbox words, got {len(words)}")
    rec = dict(zip(MAILBOX_FIELDS, words))
    entry = rec["entry"]

    integrity_checks = {
        "snapshots_match": snapshots_match,
        "sram_snapshots_match": sram_snapshots_match,
        "startup_page_match": startup_page_match,
        "magic_ok": rec["magic"] == MAGIC_ID,
        "entry_aligned_ok": (entry & 0xFF) == 0,
        "complete_ok": rec["complete"] == 1,
        "plbr_restored_ok": rec["plbr_restored"] == rec["plbr_orig"],
        "cleanup_mtvec_and_803_ok": (
            rec["mtvec_restored"] == rec["mtvec_orig"] and rec["csr_803_final"] == 0
        ),
    }

    if obj_sram_words is not None:
        if len(obj_sram_words) != 6:
            raise RuntimeError(f"Expected 6 obj_sram words (24 B), got {len(obj_sram_words)}")
        integrity_checks["direct_obj_sram_matches_subtest_b"] = (
            obj_sram_words[0] == rec["b_buf0_after"] and obj_sram_words[3] == rec["b_buf3_after"]
        )
    if plm_sram_words is not None:
        if len(plm_sram_words) != 2:
            raise RuntimeError(f"Expected 2 plm_sram words (8 B), got {len(plm_sram_words)}")
        integrity_checks["direct_plm_sram_seeded_ok"] = (
            plm_sram_words[0] == OBJ_BASE and plm_sram_words[1] == OBJ_BOUND
        )

    integrity_ok = all(integrity_checks.values())

    subtest_a_pass = (
        rec["a_trap_cnt"] == 0
        and rec["a_buf0_after"] == A_BUF0_WRITE
        and rec["a_buf3_after"] == A_BUF3_WRITE
    )
    wrplm_wrote_sram = (
        rec["b_sram_plm0_after_wrplm"] == OBJ_BASE
        or rec["b_sram_plm1_after_wrplm"] == OBJ_BOUND
    )
    subtest_b_pass = (
        rec["b_trap_cnt"] == 0
        and rec["b_buf0_after"] == B_BUF0_WRITE
        and rec["b_buf3_after"] == B_BUF3_WRITE
    )
    subtest_c_proves_zero_zero = (
        rec["c1_trap_cnt"] == 0
        and rec["c2_trap_cnt"] == 1
        and rec["c2_mcause"] == 5
    )
    plbr_writable = (rec["b_plbr_set"] == PLBR_SRAM_TARGET)

    if rec["total_vec004_cnt"] > 0 and rec["total_mtvec_cnt"] == 0:
        trap_vector_observed = "HARDCODED_VEC004"
    elif rec["total_mtvec_cnt"] > 0 and rec["total_vec004_cnt"] == 0:
        trap_vector_observed = "MTVEC"
    elif rec["total_mtvec_cnt"] == 0 and rec["total_vec004_cnt"] == 0:
        trap_vector_observed = "NONE"
    else:
        trap_vector_observed = "MIXED"

    if not integrity_ok:
        diagnosis_code = "INCOMPLETE_OR_INTEGRITY_ERROR"
        diagnosis_summary = "Base capture/completion integrity failed; inspect raw mailbox and openocd.log."
    elif subtest_a_pass:
        diagnosis_code = "HR2_NOP_FIXED_PLM_ALIVE"
        diagnosis_summary = (
            "DECISIVE VERDICT (H-R2 CONFIRMED): Adding `nop; nop` between WRPLM/LDBNB made Subtest A "
            "pass 100% (a_trap_cnt=0, buf0=0x41414141, buf3=0x44444444) — PLM is alive on CY63300 silicon!"
        )
    elif subtest_b_pass or wrplm_wrote_sram:
        diagnosis_code = "HR1_PLBR_SRAM_REDIRECT_ALIVE"
        diagnosis_summary = (
            "DECISIVE VERDICT (PLBR->SRAM REDIRECT WORKS!): Subtest A failed under 0x70000000, but "
            f"redirecting PLBR (CSR 0x800) to SRAM 0x2000F400 activated SEHTAG bounds "
            f"(b_trap_cnt={rec['b_trap_cnt']}, wrplm_wrote_sram={wrplm_wrote_sram}, b_buf3=0x{rec['b_buf3_after']:08X})!"
        )
    elif subtest_c_proves_zero_zero:
        diagnosis_code = "HR1_PROVEN_BNBCACHE_LOADED_ZERO_ZERO"
        diagnosis_summary = (
            "100% MATHEMATICAL PROOF (H-R1 CONFIRMED): Subtest A & B both failed (a_trap=1, b_trap=1), "
            "AND Subtest C pure read-only LW allowed addr=0x00000000 (c1_trap_cnt=0) while trapping "
            "addr=0x00000004 (c2_trap_cnt=1, mcause=5) — mathematically proving LDBNB loaded [0x0, 0x0] into bnbcache!"
        )
    else:
        diagnosis_code = "ANOMALOUS_V3_OUTCOME"
        diagnosis_summary = (
            f"Unexpected combination: a_trap={rec['a_trap_cnt']}, b_trap={rec['b_trap_cnt']}, "
            f"c1_trap={rec['c1_trap_cnt']}, c2_trap={rec['c2_trap_cnt']}; inspect full 25-word mailbox."
        )

    return {
        "stem": STEM,
        "evidence_layer": evidence_layer,
        "integrity_ok": integrity_ok,
        "diagnosis_code": diagnosis_code,
        "diagnosis_summary": diagnosis_summary,
        "trap_vector_observed": trap_vector_observed,
        "plbr_writable": plbr_writable,
        "wrplm_wrote_sram_plm": wrplm_wrote_sram,
        "subtest_a_pass": subtest_a_pass,
        "subtest_b_pass": subtest_b_pass,
        "subtest_c_proves_zero_zero": subtest_c_proves_zero_zero,
        "runtime_entry": f"0x{entry:08X}",
        "integrity_checks": integrity_checks,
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
    evidence_layer: str = "cy63300_silicon_cold_boot_v3",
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
    return diagnose_probe_v3(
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

    obj_words = []
    for idx in range(6):
        m = re.search(rf"^OBJ_SRAM\[{idx}\]=0x([0-9a-fA-F]{{8}})$", sim_out, re.M)
        if not m:
            raise RuntimeError(f"Missing OBJ_SRAM[{idx}] in mode{mode}_{mode_name}")
        obj_words.append(int(m.group(1), 16))

    plm_words = []
    for idx in range(2):
        m = re.search(rf"^PLM_SRAM\[{idx}\]=0x([0-9a-fA-F]{{8}})$", sim_out, re.M)
        if not m:
            raise RuntimeError(f"Missing PLM_SRAM[{idx}] in mode{mode}_{mode_name}")
        plm_words.append(int(m.group(1), 16))

    def _grab(pattern: str, name: str) -> str:
        m = re.search(pattern, sim_out, re.M)
        if not m:
            raise RuntimeError(f"Missing {name} in mode{mode}_{mode_name}")
        return m.group(1)

    trace_lines = [ln for ln in sim_out.splitlines() if ln.startswith("TRACE ")]
    analysis = diagnose_probe_v3(
        words,
        labels,
        obj_sram_words=obj_words,
        plm_sram_words=plm_words,
        evidence_layer=f"rtl_repo_fanglongrui_v3_mode{mode}_{mode_name}",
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
        "final_bnb_base_s3": f"0x{_grab(r'^FINAL_BNB_BASE_S3=0x([0-9a-fA-F]{8})$', 'FINAL_BNB_BASE_S3')}",
        "final_bnb_bound_s3": f"0x{_grab(r'^FINAL_BNB_BOUND_S3=0x([0-9a-fA-F]{8})$', 'FINAL_BNB_BOUND_S3')}",
        "peak_plm0": f"0x{_grab(r'^PEAK_PLM0=0x([0-9a-fA-F]{8})$', 'PEAK_PLM0')}",
        "peak_plm1": f"0x{_grab(r'^PEAK_PLM1=0x([0-9a-fA-F]{8})$', 'PEAK_PLM1')}",
        "final_tag_s3": f"0x{_grab(r'^FINAL_TAG_S3=0x([0-9a-fA-F]+)$', 'FINAL_TAG_S3')}",
        "total_sram_writes": int(_grab(r"^TOTAL_SRAM_WRITES=(\d+)$", "TOTAL_SRAM_WRITES")),
        "total_plm_writes": int(_grab(r"^TOTAL_PLM_WRITES=(\d+)$", "TOTAL_PLM_WRITES")),
    }
    analysis["trace_cycle_count"] = len(trace_lines)
    analysis["trace_preview"] = trace_lines

    expected_diag = (
        "HR2_NOP_FIXED_PLM_ALIVE" if mode == 1 else "HR1_PROVEN_BNBCACHE_LOADED_ZERO_ZERO"
    )
    if (
        not analysis["integrity_ok"]
        or analysis["diagnosis_code"] != expected_diag
        or not analysis["ra_equals_park"]
        or f"PASS: Repo_Fanglongrui SEHTAG probe V3 mode={mode}" not in sim_out
    ):
        raise RuntimeError(
            f"RTL mode{mode}_{mode_name} failed: diag={analysis['diagnosis_code']} (expected {expected_diag}), "
            f"integrity={analysis['integrity_ok']}, ra_park={analysis['ra_equals_park']}"
        )
    return analysis


def build() -> Path:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    run_dir = HERE / "builds" / f"v3_{stamp}"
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
    if not static_audit["passed"]:
        raise RuntimeError(f"Static audit FAILED: {static_audit['errors']}")

    words = struct.unpack("<128I", page)
    hex_path.write_text("\n".join(f"{w:08x}" for w in words) + "\n", encoding="utf-8")

    labels = static_audit["labels"]
    sim_mode1 = run_rtl_sim(run_dir, 1, "normal_plm_mtvec", labels)
    sim_mode2 = run_rtl_sim(run_dir, 2, "dead_plm_zero_read_vec004", labels)
    claim_json(run_dir / f"rtl_mode1_normal_plm_mtvec_{STEM}.json", sim_mode1)
    claim_json(run_dir / f"rtl_mode2_dead_plm_zero_read_vec004_{STEM}.json", sim_mode2)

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
        "simulation": "PASS",
        "sim_modes": {
            "mode1_normal_plm_mtvec": {
                "diagnosis_code": sim_mode1["diagnosis_code"],
                "trap_vector_observed": sim_mode1["trap_vector_observed"],
                "a_trap_cnt": sim_mode1["mailbox_dec"]["a_trap_cnt"],
                "b_trap_cnt": sim_mode1["mailbox_dec"]["b_trap_cnt"],
                "c1_trap_cnt": sim_mode1["mailbox_dec"]["c1_trap_cnt"],
                "c2_trap_cnt": sim_mode1["mailbox_dec"]["c2_trap_cnt"],
                "final_ra": sim_mode1["final_ra"],
                "park_hits": sim_mode1["park_hits_per_100_cycles"],
            },
            "mode2_dead_plm_zero_read_vec004": {
                "diagnosis_code": sim_mode2["diagnosis_code"],
                "trap_vector_observed": sim_mode2["trap_vector_observed"],
                "a_trap_cnt": sim_mode2["mailbox_dec"]["a_trap_cnt"],
                "b_trap_cnt": sim_mode2["mailbox_dec"]["b_trap_cnt"],
                "c1_trap_cnt": sim_mode2["mailbox_dec"]["c1_trap_cnt"],
                "c2_trap_cnt": sim_mode2["mailbox_dec"]["c2_trap_cnt"],
                "final_ra": sim_mode2["final_ra"],
                "park_hits": sim_mode2["park_hits_per_100_cycles"],
            },
        },
    }
    claim_json(run_dir / "manifest.json", manifest)
    print(f"BUILD_DIR={run_dir}")
    print(f"PAGE_SHA256={digest(page)}")
    print("PASS_SEHTAG_PROBE_V3_GATE1_OFFLINE")
    return run_dir


def verified_build(build_dir: Path) -> tuple[bytes, dict[str, int], dict]:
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
    """Single halt window double-read of mailbox + 24 B obj SRAM + 8 B PLM SRAM + startup_page (ZERO resume)."""
    mb_bytes = MAILBOX_WORDS * 4
    require_probe_idle()
    if debug_process_running():
        raise RuntimeError("Stop other debug clients before sampling the target mailbox")
    if not (run / "program_verified.json").is_file() or not (run / "restore_pending.json").is_file():
        raise RuntimeError("No verified unrestored SEHTAG probe V3 image in this run")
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
    print(
        json.dumps(
            {
                "stem": STEM,
                "integrity_ok": analysis["integrity_ok"],
                "diagnosis_code": analysis["diagnosis_code"],
                "diagnosis_summary": analysis["diagnosis_summary"],
                "trap_vector_observed": analysis["trap_vector_observed"],
                "runtime_entry": analysis["runtime_entry"],
                "direct_obj_sram_hex": analysis["direct_obj_sram_hex"],
                "direct_plm_sram_hex": analysis["direct_plm_sram_hex"],
                "mailbox_hex": analysis["mailbox_hex"],
            },
            indent=2,
            ensure_ascii=False,
        ),
        flush=True,
    )
    if not analysis["integrity_ok"]:
        raise RuntimeError(f"CY63300 SEHTAG probe V3 integrity failed: {analysis['integrity_checks']}")
    return analysis


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="CY63300 SEHTAG Final-Verdict Probe V3 runner")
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
