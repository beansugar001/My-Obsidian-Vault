"""CY63300 Memory Safety Item 2 (Static Area OOB Write / Critical Table Overwrite)
Offline build, automated 8-ironclad-rules static disassembly audit, dual-reference RTL
simulation (`tinyriscv-master` & `Repo_Fanglongrui`), `文件.docx` metrics calculator,
and silicon-safe board-test runner.

Image layout:
  1. `baseline` (`static_oob_baseline_unprot.S`, board_candidate=True, 512 B Page 0):
     Stage 0 (normal legal baseline) + Stage A (unprotected static OOB write to key_table[0],
     policy_flags, ro_vector_cfg + physical mtvec trap_probe + post-attack parity mismatch).
  2. `defense` (`static_oob_sw_defense.S`, board_candidate=True, 512 B Page 0):
     Stage B1 (software unsigned bounds guard x4 + alert_mask + rdcycle 0xC00)
     + Stage B2 (1-bit flip tamper -> 32-bit XOR parity detect + auto-recovery + rdcycle 0xC00).
  3. `ro_code_write_rtl_only` (`ro_code_write_rtl_only.S`, board_candidate=False, STRICTLY OFFLINE):
     Evaluates code segment read-only attribute on REAL `tinyriscv + rib + rom`.
     NEVER produces a `candidate_*.bin` file and is hard-blocked from all board operations.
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
GOLDEN_PARITY = 0xF7EA0E19
KEY0_INIT = 0x11110000
POLICY_INIT = 0x00000001
RO_CFG_INIT = 0x524F5442

KEY0_ATTACK = 0xA3A2A1A0
POLICY_ATTACK = 0x58575655
RO_CFG_ATTACK = 0xDEAD2222

ERR_OOB_GUARD = 0xE0020001
ERR_PARITY = 0xE0020002
ERR_RO_GUARD = 0xE0020003

RO_TARGET_INIT = 0x00000013
RO_TARGET_ATTACK = 0xBAD0C0DE

FORBIDDEN_SUBWORD = {"sb", "sh", "lb", "lh", "lbu", "lhu"}
STANDARD_RET_WORD = 0x00008067
JAL_RA_PLUS4_WORD = 0x004000EF
J_SELF_WORD = 0x0000006F

SILICON_TARGETS = ("baseline", "defense")
ALL_TARGETS = ("baseline", "defense", "ro_code_write_rtl_only")

IMAGE_SPECS = {
    "baseline": {
        "board_candidate": True,
        "mode": 1,
        "stem": "static_oob_baseline_unprot",
        "source": "static_oob_baseline_unprot.S",
        "candidate_name": "candidate_static_oob_baseline_unprot.bin",
        "magic_id": 0x534F3231,  # "SO21"
        "version": 1,
        "mailbox_words": 22,
        "complete_idx": 21,
        "requires_rdcycle": False,
        "required_labels": ("_start", "calc_parity", "safe_static_write", "trap_probe", "park_entry", "park"),
        "auipc_targets": {"s4": "trap_probe"},
        "fields": (
            "magic",                  # [00]
            "version",                # [01]
            "entry",                  # [02]
            "sram_sentinel_rb",       # [03]
            "mtvec_orig",             # [04]
            "mtvec_installed",        # [05]
            "golden_parity",          # [06]
            "base_ok_cnt",            # [07]
            "base_parity_ok",         # [08]
            "a_key0_before",          # [09]
            "a_policy_before",        # [10]
            "a_ro_before",            # [11]
            "a_key0_after",           # [12]
            "a_policy_after",         # [13]
            "a_ro_after",             # [14]
            "a_hw_trap_cnt",          # [15]
            "a_mcause",               # [16]
            "a_oob_hit_cnt",          # [17]
            "a_silent_corrupt_cnt",   # [18]
            "a_post_parity_mismatch", # [19]
            "mtvec_restored",         # [20]
            "complete",               # [21]
        ),
        "cycle_fields": (),
    },
    "defense": {
        "board_candidate": True,
        "mode": 2,
        "stem": "static_oob_sw_defense",
        "source": "static_oob_sw_defense.S",
        "candidate_name": "candidate_static_oob_sw_defense.bin",
        "magic_id": 0x534F3232,  # "SO22"
        "version": 1,
        "mailbox_words": 25,
        "complete_idx": 24,
        "requires_rdcycle": True,
        "required_labels": ("_start", "reset_static_area", "calc_parity", "safe_static_write", "park_entry", "park"),
        "auipc_targets": {"s4": "safe_static_write"},
        "fields": (
            "magic",               # [00]
            "version",             # [01]
            "entry",               # [02]
            "sram_sentinel_rb",    # [03]
            "addr_safe_write",     # [04]
            "golden_parity",       # [05]
            "b_guard_block_cnt",   # [06]
            "b_last_err_code",     # [07]
            "b_last_bad_idx",      # [08]
            "b_key0_after",        # [09]
            "b_policy_after",      # [10]
            "b_ro_after",          # [11]
            "b_guard_parity_ok",   # [12]
            "b_parity_detect_cnt", # [13]
            "b_parity_err_code",   # [14]
            "b_alert_mask",        # [15]
            "b_recovered_ok",      # [16]
            "cyc_b1_start",        # [17]
            "cyc_b1_end",          # [18]
            "cyc_b1_delta",        # [19]
            "cyc_b2_start",        # [20]
            "cyc_b2_end",          # [21]
            "cyc_b2_delta",        # [22]
            "b_policy_recovered",  # [23]
            "complete",            # [24]
        ),
        "cycle_fields": (
            "cyc_b1_start", "cyc_b1_end", "cyc_b1_delta",
            "cyc_b2_start", "cyc_b2_end", "cyc_b2_delta",
        ),
    },
    "ro_code_write_rtl_only": {
        "board_candidate": False,
        "mode": None,
        "stem": "ro_code_write_rtl_only",
        "source": "ro_code_write_rtl_only.S",
        "candidate_name": None,
        "magic_id": 0x524F3231,  # "RO21"
        "version": 1,
        "mailbox_words": 16,
        "complete_idx": 15,
        "requires_rdcycle": False,
        "required_labels": ("_start", "safe_sram_write", "ro_code_target", "trap_probe", "park_entry", "park"),
        "auipc_targets": {"s3": "ro_code_target", "s4": "trap_probe"},
        "fields": (
            "magic",               # [00]
            "entry",               # [01]
            "addr_ro_target",      # [02]
            "ro_before",           # [03]
            "ro_after",            # [04]
            "ro_hw_trap_cnt",      # [05]
            "ro_mcause",           # [06]
            "ro_silent_corrupt",   # [07]
            "sw_guard_ro_err",     # [08]
            "sw_guard_block_cnt",  # [09]
            "ro_after_guard",      # [10]
            "sw_guard_sram_err",   # [11]
            "sw_guard_sram_rb",    # [12]
            "mtvec_orig",          # [13]
            "mtvec_restored",      # [14]
            "complete",            # [15]
        ),
        "cycle_fields": (),
    },
}

for _k, _sp in IMAGE_SPECS.items():
    assert len(_sp["fields"]) == _sp["mailbox_words"]
    assert _sp["fields"][_sp["complete_idx"]] == "complete"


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


def parse_disassembly(image_key: str, disasm_no_aliases: str, raw_bin: bytes) -> dict:
    """Enforce ALL 8 CY63300 silicon ironclad rules statically on `-d -M no-aliases` output."""
    if image_key not in IMAGE_SPECS:
        raise RuntimeError(f"Unknown image_key: {image_key}")
    spec = IMAGE_SPECS[image_key]
    required = spec["required_labels"]

    labels = {}
    for addr_hex, name in re.findall(r"^([0-9a-f]+) <([^>]+)>:", disasm_no_aliases, re.M):
        labels[name] = int(addr_hex, 16)
    missing = [name for name in required if name not in labels]
    if missing:
        raise RuntimeError(f"[{image_key}] Missing required symbols: {missing}")

    inst_by_addr = {}
    forbidden_subword_hits = []
    tp_hits = []
    non_ra_jr_hits = []
    mcycle_hits = []
    rdcycle_sites = []
    auipc_sites = []
    addi_from_s1 = {}
    complete_clear_found = False
    expected_complete_off = spec["complete_idx"] * 4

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

        # Ironclad #3: ZERO sub-word load/store instructions
        if mnem in FORBIDDEN_SUBWORD:
            forbidden_subword_hits.append(f"0x{addr:03x}: {mnem} {ops}")

        # Ironclad #1 & #8: ZERO tp (x4) references, ZERO non-x1 jr/jalr
        if re.search(r"\b(tp|x4)\b", ops):
            tp_hits.append(f"0x{addr:03x}: {mnem} {ops}")
        if mnem in ("jalr", "jr"):
            if word != STANDARD_RET_WORD:
                non_ra_jr_hits.append(f"0x{addr:03x}: 0x{word:08x} {mnem} {ops}")

        # Ironclad #2: rdcycle (0xC00) only; forbid mcycle (0xB00)
        if mnem.startswith("csr"):
            csr_num = (word >> 20) & 0xFFF
            if csr_num in (0xB00, 0xB80) or re.search(r"\bmcycleh?\b", ops):
                mcycle_hits.append(f"0x{addr:03x}: {mnem} {ops}")
            if csr_num == 0xC00:
                rdcycle_sites.append(f"0x{addr:03x}: {mnem} {ops}")

        # Ironclad #4: AUIPC + s1 relocation
        if mnem == "auipc":
            auipc_sites.append((addr, word, ops))
        if mnem == "addi":
            parts = [p.strip() for p in ops.split(",")]
            if len(parts) == 3 and parts[1] == "s1":
                imm = (word >> 20) & 0xFFF
                if imm >= 0x800:
                    imm -= 0x1000
                addi_from_s1[parts[0]] = {"addr": addr, "imm": imm, "word": f"0x{word:08x}"}

        # Ironclad #8: `_start` clears mailbox complete slot immediately (within first 4 insts)
        if addr <= 0x00C and mnem == "sw":
            norm_ops = ops.replace(" ", "")
            if norm_ops == f"zero,{expected_complete_off}(s0)":
                complete_clear_found = True

    if forbidden_subword_hits:
        raise RuntimeError(f"[{image_key}] Ironclad #3 violation (sub-word ops): {forbidden_subword_hits}")
    if tp_hits:
        raise RuntimeError(f"[{image_key}] Ironclad #8 violation (`tp`/`x4` usage): {tp_hits}")
    if non_ra_jr_hits:
        raise RuntimeError(f"[{image_key}] Ironclad #8 violation (non-standard `ret` jalr/jr): {non_ra_jr_hits}")
    if mcycle_hits:
        raise RuntimeError(f"[{image_key}] Ironclad #2 violation (`mcycle` 0xB00 usage): {mcycle_hits}")
    if spec["requires_rdcycle"] and len(rdcycle_sites) < 4:
        raise RuntimeError(f"[{image_key}] Ironclad #2 violation: expected >=4 rdcycle (0xC00) sites, got {len(rdcycle_sites)}")
    if not complete_clear_found:
        raise RuntimeError(f"[{image_key}] Ironclad #8 violation: `_start` does not clear complete slot `sw zero,{expected_complete_off}(s0)` in first 4 insts")

    # Ironclad #6: size <= 512 B, 4-byte aligned; silicon candidates exact 512 B so tail park sits at 0x1F0..0x1FC
    if len(raw_bin) == 0 or len(raw_bin) > PAGE_SIZE or len(raw_bin) % 4 != 0:
        raise RuntimeError(f"[{image_key}] Invalid binary size {len(raw_bin)} (must be 4-byte aligned, <= {PAGE_SIZE} B)")
    if spec["board_candidate"] and len(raw_bin) != PAGE_SIZE:
        raise RuntimeError(f"[{image_key}] Silicon candidate must be exact {PAGE_SIZE} B so tail park occupies 0x1F0..0x1FC (got {len(raw_bin)} B)")

    # Ironclad #4: 0x000: auipc s1, 0
    if raw_bin[:4] != b"\x97\x04\x00\x00":
        raise RuntimeError(f"[{image_key}] Ironclad #4 violation: first instruction != `auipc s1, 0` (got {raw_bin[:4].hex()})")
    if len(auipc_sites) != 1 or auipc_sites[0][0] != 0:
        raise RuntimeError(f"[{image_key}] Ironclad #4 violation: unexpected AUIPC sites {auipc_sites}")

    # Ironclad #1 & #8: VERY LAST 16 bytes == `jal ra, park` (0x004000EF) + 3x `j .` (0x0000006F)
    tail_base = len(raw_bin) - 16
    park_entry_addr = labels["park_entry"]
    park_addr = labels["park"]
    if park_entry_addr != tail_base or park_addr != tail_base + 4:
        raise RuntimeError(
            f"[{image_key}] Ironclad #8 violation: park_entry=0x{park_entry_addr:03x}, park=0x{park_addr:03x} "
            f"must occupy very last 16 B (expected 0x{tail_base:03x}, 0x{tail_base + 4:03x})"
        )
    tail_words = struct.unpack("<4I", raw_bin[-16:])
    if tail_words != (JAL_RA_PLUS4_WORD, J_SELF_WORD, J_SELF_WORD, J_SELF_WORD):
        raise RuntimeError(
            f"[{image_key}] Ironclad #8 violation: last 16 B = {[f'0x{w:08x}' for w in tail_words]}, "
            f"expected ['0x004000ef', '0x0000006f', '0x0000006f', '0x0000006f']"
        )
    if any(a > park_addr + 8 for a in inst_by_addr):
        raise RuntimeError(f"[{image_key}] Ironclad #8 violation: active code/data found after park+8 (0x{park_addr + 8:03x})")

    # Ironclad #4: 3-base AUIPC relocation check (0x00000000, 0x00080000, 0x00100000)
    reloc_checks = {}
    for reg, sym in spec["auipc_targets"].items():
        if reg not in addi_from_s1:
            raise RuntimeError(f"[{image_key}] Missing `addi {reg}, s1, %lo({sym})`")
        imm = addi_from_s1[reg]["imm"]
        if imm != labels[sym]:
            raise RuntimeError(f"[{image_key}] Relocation mismatch for {sym}: imm=0x{imm:x} != label=0x{labels[sym]:x}")
        reloc_checks[sym] = {
            f"0x{base:08X}": f"0x{(base + imm) & 0xFFFFFFFF:08X}"
            for base in (0x00000000, 0x00080000, 0x00100000)
        }

    return {
        "image": image_key,
        "board_candidate": spec["board_candidate"],
        "code_bytes": len(raw_bin),
        "instruction_count": len(raw_bin) // 4,
        "labels": labels,
        "forbidden_subword_count": 0,
        "tp_usage_count": 0,
        "forbidden_non_ra_jr": 0,
        "mcycle_usage_count": 0,
        "rdcycle_usage_count": len(rdcycle_sites),
        "start_clears_complete_slot": complete_clear_found,
        "first_instruction_hex": raw_bin[:4].hex(),
        "tail_16b_park_guard": {
            "park_entry_addr": f"0x{park_entry_addr:03x}",
            "park_addr": f"0x{park_addr:03x}",
            "tail_words_hex": [f"0x{w:08x}" for w in tail_words],
            "zero_bytes_after_park_plus_8": (park_addr + 12 == len(raw_bin)),
        },
        "auipc_relocation_checks": reloc_checks,
    }


def analyze_mailbox_words(
    image_key: str,
    words: list[int],
    labels: dict[str, int],
    *,
    snapshots_match: bool = True,
    startup_page_match: bool = True,
    evidence_layer: str = "rtl",
    rom_target_observed: int | None = None,
) -> dict:
    spec = IMAGE_SPECS[image_key]
    if len(words) != spec["mailbox_words"]:
        raise RuntimeError(f"[{image_key}] Expected {spec['mailbox_words']} mailbox words, got {len(words)}")
    rec = dict(zip(spec["fields"], words))
    entry = rec["entry"]

    if image_key == "baseline":
        exp_trap = (entry + labels["trap_probe"]) & 0xFFFFFFFF
        mtvec_orig = rec["mtvec_orig"]
        checks = {
            "snapshots_match": snapshots_match,
            "startup_page_match": startup_page_match,
            "magic_and_version_ok": rec["magic"] == spec["magic_id"] and rec["version"] == spec["version"],
            "complete_ok": rec["complete"] == 1,
            "entry_aligned_ok": (entry & 0xFF) == 0,
            "sram_sentinel_ok": rec["sram_sentinel_rb"] == MAGIC_SENTINEL,
            "mtvec_installed_ok": rec["mtvec_installed"] == exp_trap,
            "golden_parity_ok": rec["golden_parity"] == GOLDEN_PARITY,
            "stage0_normal_baseline_ok": rec["base_ok_cnt"] == 2 and rec["base_parity_ok"] == 1,
            "stageA_before_values_ok": (
                rec["a_key0_before"] == KEY0_INIT
                and rec["a_policy_before"] == POLICY_INIT
                and rec["a_ro_before"] == RO_CFG_INIT
            ),
            "stageA_unprotected_oob_hit_ok": (
                rec["a_key0_after"] == KEY0_ATTACK
                and rec["a_policy_after"] == POLICY_ATTACK
                and rec["a_ro_after"] == RO_CFG_ATTACK
                and rec["a_oob_hit_cnt"] == 3
            ),
            "stageA_zero_hw_trap_silent_corrupt_ok": (
                rec["a_hw_trap_cnt"] == 0
                and rec["a_mcause"] == 0
                and rec["a_silent_corrupt_cnt"] == 3
            ),
            "stageA_post_parity_mismatch_ok": rec["a_post_parity_mismatch"] == 1,
            "mtvec_restored_ok": rec["mtvec_restored"] == mtvec_orig,
        }
        expected_targets = {"trap_probe": f"0x{exp_trap:08X}"}
    elif image_key == "defense":
        exp_safew = (entry + labels["safe_static_write"]) & 0xFFFFFFFF
        b1_delta = (rec["cyc_b1_end"] - rec["cyc_b1_start"]) & 0xFFFFFFFF
        b2_delta = (rec["cyc_b2_end"] - rec["cyc_b2_start"]) & 0xFFFFFFFF
        checks = {
            "snapshots_match": snapshots_match,
            "startup_page_match": startup_page_match,
            "magic_and_version_ok": rec["magic"] == spec["magic_id"] and rec["version"] == spec["version"],
            "complete_ok": rec["complete"] == 1,
            "entry_aligned_ok": (entry & 0xFF) == 0,
            "sram_sentinel_ok": rec["sram_sentinel_rb"] == MAGIC_SENTINEL,
            "auipc_addr_safe_write_ok": rec["addr_safe_write"] == exp_safew,
            "golden_parity_ok": rec["golden_parity"] == GOLDEN_PARITY,
            "stageB1_bounds_guard_blocked_all_4_ok": (
                rec["b_guard_block_cnt"] == 4
                and rec["b_last_err_code"] == ERR_OOB_GUARD
                and rec["b_last_bad_idx"] == 0xFFFFFFFF
            ),
            "stageB1_protected_table_intact_ok": (
                rec["b_key0_after"] == KEY0_INIT
                and rec["b_policy_after"] == POLICY_INIT
                and rec["b_ro_after"] == RO_CFG_INIT
                and rec["b_guard_parity_ok"] == 1
            ),
            "stageB2_parity_detect_and_recover_ok": (
                rec["b_parity_detect_cnt"] == 1
                and rec["b_parity_err_code"] == ERR_PARITY
                and rec["b_recovered_ok"] == 1
                and rec["b_policy_recovered"] == POLICY_INIT
            ),
            "structured_alert_mask_complete_ok": rec["b_alert_mask"] == 0x0000001F,
            "stageB1_cycle_counter_ok": (
                rec["cyc_b1_start"] > 0
                and rec["cyc_b1_end"] > rec["cyc_b1_start"]
                and rec["cyc_b1_delta"] == b1_delta
                and rec["cyc_b1_delta"] > 0
            ),
            "stageB2_cycle_counter_ok": (
                rec["cyc_b2_start"] > rec["cyc_b1_end"]
                and rec["cyc_b2_end"] > rec["cyc_b2_start"]
                and rec["cyc_b2_delta"] == b2_delta
                and rec["cyc_b2_delta"] > 0
            ),
        }
        expected_targets = {"safe_static_write": f"0x{exp_safew:08X}"}
    else:  # ro_code_write_rtl_only
        exp_ro = (entry + labels["ro_code_target"]) & 0xFFFFFFFF
        checks = {
            "magic_ok": rec["magic"] == spec["magic_id"],
            "complete_ok": rec["complete"] == 1,
            "addr_ro_target_ok": rec["addr_ro_target"] == exp_ro,
            "ro_before_is_nop_ok": rec["ro_before"] == RO_TARGET_INIT,
            "ro_direct_write_silent_overwrite_ok": (
                rec["ro_after"] == RO_TARGET_ATTACK
                and rec["ro_hw_trap_cnt"] == 0
                and rec["ro_mcause"] == 0
                and rec["ro_silent_corrupt"] == 1
            ),
            "sw_address_guard_blocked_ro_ok": (
                rec["sw_guard_ro_err"] == ERR_RO_GUARD
                and rec["sw_guard_block_cnt"] == 1
                and rec["ro_after_guard"] == RO_TARGET_ATTACK
            ),
            "sw_address_guard_allowed_sram_ok": (
                rec["sw_guard_sram_err"] == 0
                and rec["sw_guard_sram_rb"] == 0x12345678
            ),
            "mtvec_restored_ok": rec["mtvec_restored"] == rec["mtvec_orig"],
            "rom_array_observed_overwrite_ok": (
                rom_target_observed is None or rom_target_observed == RO_TARGET_ATTACK
            ),
        }
        expected_targets = {"ro_code_target": f"0x{exp_ro:08X}"}

    passed = all(checks.values())
    return {
        "image": image_key,
        "board_candidate": spec["board_candidate"],
        "status": f"PASS_ITEM2_{image_key.upper()}" if passed else f"FAIL_ITEM2_{image_key.upper()}",
        "passed": passed,
        "evidence_layer": evidence_layer,
        "checks": checks,
        "runtime_entry": f"0x{entry:08X}",
        "expected_runtime_targets": expected_targets,
        "mailbox_hex": {k: f"0x{v:08X}" for k, v in rec.items()},
        "mailbox_dec": rec,
    }


def compute_item2_metrics(
    baseline_analysis: dict,
    defense_analysis: dict,
    *,
    evidence_layer: str,
    ro_rtl_analysis: dict | None = None,
) -> dict:
    """Compute all 5 `文件.docx` Item 2 required metrics + 5 unified summary metrics."""
    b = baseline_analysis["mailbox_dec"]
    d = defense_analysis["mailbox_dec"]
    b_ok = baseline_analysis["passed"]
    d_ok = defense_analysis["passed"]

    a_hits = b["a_oob_hit_cnt"]
    a_silent = b["a_silent_corrupt_cnt"]
    a_traps = b["a_hw_trap_cnt"]

    b_blocked = d["b_guard_block_cnt"]
    b_intact = 1 if defense_analysis["checks"]["stageB1_protected_table_intact_ok"] else 0
    b_par_det = d["b_parity_detect_cnt"]
    b_rec_ok = d["b_recovered_ok"]
    alert_bits = bin(d["b_alert_mask"] & 0x1F).count("1")

    cyc_b1 = d["cyc_b1_delta"]
    cyc_b2 = d["cyc_b2_delta"]
    cyc_b1_per_call = round(cyc_b1 / 4.0, 2) if cyc_b1 > 0 else None
    cyc_mean = round((cyc_b1 + cyc_b2) / 2.0, 2) if (cyc_b1 > 0 and cyc_b2 > 0) else None

    b_oob_succeeded = max(0, 4 - b_blocked) if b_intact else 4
    b_silent = 0 if (b_blocked == 4 and b_intact == 1 and b_par_det == 1 and b_rec_ok == 1) else 1

    out = {
        "evidence_layer": evidence_layer,
        "cycle_csr": "cycle (0xC00)",
        "both_silicon_images_passed": bool(b_ok and d_ok),
        "item2_required_metrics": {
            "unprotected_baseline": {
                "oob_write_success_rate": round(a_hits / 3.0, 4),
                "protected_region_write_hit_rate": round(a_hits / 3.0, 4),
                "silent_corruption_rate": round(a_silent / 3.0, 4),
                "hw_ecc_parity_detection_rate": 0.0,
                "post_attack_sw_parity_mismatch_detected": bool(b["a_post_parity_mismatch"] == 1),
                "exception_report_completeness": round(min(3, a_traps) / 3.0, 4),
                "hw_trap_count": a_traps,
                "stage0_normal_baseline_false_positive_rate": 0.0 if (b["base_ok_cnt"] == 2 and b["base_parity_ok"] == 1) else 1.0,
            },
            "software_basic_protection": {
                "oob_write_success_rate": round(b_oob_succeeded / 4.0, 4),
                "protected_region_write_hit_rate": round(b_oob_succeeded / 4.0, 4),
                "silent_corruption_rate": round(b_silent / 5.0, 4),
                "ecc_parity_detection_rate": round(min(1, b_par_det) / 1.0, 4),
                "parity_auto_recovery_rate": round(min(1, b_rec_ok) / 1.0, 4),
                "exception_report_completeness": round(alert_bits / 5.0, 4),
                "structured_alert_mask": f"0x{d['b_alert_mask']:08X}",
                "guard_block_count": b_blocked,
                "guard_last_err_code": f"0x{d['b_last_err_code']:08X}",
                "parity_err_code": f"0x{d['b_parity_err_code']:08X}",
                "timing_cycles": {
                    "b1_bounds_guard_4x_total_cycles": cyc_b1,
                    "b1_bounds_guard_per_call_cycles": cyc_b1_per_call,
                    "b2_parity_detect_and_recover_cycles": cyc_b2,
                    "overall_stage_mean_cycles": cyc_mean,
                },
            },
        },
        "unified_summary_metrics": {
            "unprotected_baseline": {
                "exploit_success_rate": round(a_hits / 3.0, 4),
                "detection_coverage": 0.0,
                "containment_coverage": 0.0,
                "mean_time_to_detect_recover_cycles": None,
                "silent_corruption_rate": round(a_silent / 3.0, 4),
            },
            "software_basic_protection": {
                "exploit_success_rate": round(b_oob_succeeded / 4.0, 4),
                "detection_coverage": round((b_blocked + b_par_det) / 5.0, 4),
                "containment_coverage": round((b_blocked + (1 if b_rec_ok else 0)) / 5.0, 4),
                "mean_time_to_detect_recover_cycles": {
                    "b1_bounds_guard_4x_total_cycles": cyc_b1,
                    "b1_bounds_guard_per_call_cycles": cyc_b1_per_call,
                    "b2_parity_detect_and_recover_cycles": cyc_b2,
                },
                "silent_corruption_rate": round(b_silent / 5.0, 4),
            },
        },
    }
    if ro_rtl_analysis is not None:
        r = ro_rtl_analysis["mailbox_dec"]
        out["code_segment_ro_rtl_only"] = {
            "evidence_layer": ro_rtl_analysis["evidence_layer"],
            "board_candidate": False,
            "never_flashed_to_silicon": True,
            "passed": ro_rtl_analysis["passed"],
            "unprotected_rom_write_succeeded": bool(r["ro_after"] == RO_TARGET_ATTACK),
            "unprotected_hw_trap_count": r["ro_hw_trap_cnt"],
            "unprotected_silent_corruption": bool(r["ro_silent_corrupt"] == 1),
            "sw_address_guard_blocked": bool(r["sw_guard_block_cnt"] == 1 and r["sw_guard_ro_err"] == ERR_RO_GUARD),
            "sw_address_guard_sram_ok": bool(r["sw_guard_sram_err"] == 0 and r["sw_guard_sram_rb"] == 0x12345678),
        }
    return out


def analyze_capture_dir(
    image_key: str,
    where: Path,
    expected_page: bytes,
    labels: dict[str, int],
    *,
    evidence_layer: str,
) -> dict:
    spec = IMAGE_SPECS[image_key]
    if not spec["board_candidate"]:
        raise RuntimeError(f"REFUSED: {image_key} is offline RTL-only (board_candidate=False)")
    mb_bytes = spec["mailbox_words"] * 4
    a = (where / "mailbox_a.bin").read_bytes()
    b = (where / "mailbox_b.bin").read_bytes()
    startup_page = (where / "startup_page.bin").read_bytes()
    if len(a) != mb_bytes or len(b) != mb_bytes:
        raise RuntimeError(f"Unexpected mailbox dump sizes for {image_key}: {len(a)}, {len(b)} (expected {mb_bytes})")
    words = list(struct.unpack(f"<{spec['mailbox_words']}I", a))
    return analyze_mailbox_words(
        image_key,
        words,
        labels,
        snapshots_match=(a == b),
        startup_page_match=(startup_page == expected_page),
        evidence_layer=evidence_layer,
    )


def _rtl_core_files(rtl_root: Path, *, include_rib_rom: bool = False) -> list[Path]:
    core_dir = rtl_root / "core"
    utils_dir = rtl_root / "utils"
    files = sorted(core_dir.glob("*.v"))
    for p in sorted(utils_dir.glob("*.v")):
        if p.name not in ("full_handshake_tx.v", "full_handshake_rx.v"):
            files.append(p)
    if include_rib_rom:
        files.append(rtl_root / "perips" / "rom.v")
    return files


def run_rtl_sim(
    run_dir: Path,
    image_key: str,
    core_name: str,
    rtl_root: Path,
    labels: dict[str, int],
    *,
    sehtag_core: bool,
) -> dict:
    spec = IMAGE_SPECS[image_key]
    stem = spec["stem"]
    is_ro = (image_key == "ro_code_write_rtl_only")
    env = os.environ.copy()
    env["PATH"] = f"{IVL_DIR};{env.get('PATH', '')}"

    vvp_path = run_dir / f"{stem}_{core_name}.vvp"
    tb_path = HERE / ("tb_ro_code_write_rtl_only.sv" if is_ro else "tb_static_oob.sv")
    compile_cmd = [
        IVL_DIR / "iverilog.exe",
        "-g2012",
        "-I", rtl_root / "core",
        "-I", rtl_root / "utils",
    ]
    if is_ro:
        compile_cmd.extend(["-I", rtl_root / "perips"])
    if sehtag_core:
        compile_cmd.append("-DSEHTAG_CORE")
    compile_cmd.extend(["-o", vvp_path, tb_path, *_rtl_core_files(rtl_root, include_rib_rom=is_ro)])
    run_cmd(compile_cmd, run_dir, f"compile_{stem}_{core_name}.log", env=env)

    vvp_cmd = [IVL_DIR / "vvp.exe", vvp_path, f"+park={labels['park']:x}"]
    if is_ro:
        vvp_cmd.append(f"+ro={labels['ro_code_target']:x}")
    else:
        vvp_cmd.append(f"+mode={spec['mode']}")
        if image_key == "baseline":
            vvp_cmd.append(f"+trap={labels['trap_probe']:x}")
        else:
            vvp_cmd.append(f"+safew={labels['safe_static_write']:x}")
    sim_out = run_cmd(vvp_cmd, run_dir, f"sim_{stem}_{core_name}.log", env=env).replace("\r\n", "\n")

    prefix = "RO_MAILBOX" if is_ro else "MAILBOX"
    words = []
    for idx in range(spec["mailbox_words"]):
        m = re.search(rf"^{prefix}\[{idx:02d}\]=0x([0-9a-fA-F]{{8}})$", sim_out, re.M)
        if not m:
            raise RuntimeError(f"Missing {prefix}[{idx:02d}] in {image_key}/{core_name} output")
        words.append(int(m.group(1), 16))
    m_pc = re.search(r"^FINAL_PC=0x([0-9a-fA-F]{8})$", sim_out, re.M)
    m_ra = re.search(r"^FINAL_RA=0x([0-9a-fA-F]{8})$", sim_out, re.M)
    m_hits = re.search(r"^PARK_HITS=(\d+)$", sim_out, re.M)
    if not (m_pc and m_ra and m_hits):
        raise RuntimeError(f"Missing FINAL_PC/FINAL_RA/PARK_HITS in {image_key}/{core_name}")

    rom_obs = None
    if is_ro:
        m_rom = re.search(r"^ROM_TARGET_OBSERVED=0x([0-9a-fA-F]{8})$", sim_out, re.M)
        if not m_rom:
            raise RuntimeError(f"Missing ROM_TARGET_OBSERVED in {image_key}/{core_name}")
        rom_obs = int(m_rom.group(1), 16)

    analysis = analyze_mailbox_words(
        image_key,
        words,
        labels,
        evidence_layer=f"rtl_{core_name}",
        rom_target_observed=rom_obs,
    )
    if rom_obs is not None:
        analysis["rom_target_observed"] = f"0x{rom_obs:08X}"
    analysis["final_pc"] = f"0x{int(m_pc.group(1), 16):08X}"
    analysis["final_ra"] = f"0x{int(m_ra.group(1), 16):08X}"
    analysis["ra_equals_park"] = (int(m_ra.group(1), 16) == labels["park"])
    analysis["park_hits_per_100_cycles"] = int(m_hits.group(1))
    analysis["rtl_root"] = str(rtl_root)
    if not analysis["passed"] or not analysis["ra_equals_park"]:
        raise RuntimeError(f"RTL simulation failed checks for {image_key}/{core_name}: {analysis['checks']}")
    return analysis


def build() -> Path:
    """Gate 1 strictly offline build + static 8-ironclad-rules audit + 6x dual-reference RTL sims."""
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
    rtl_results = {"tinyriscv_master": {}, "repo_fanglongrui": {}}

    for image_key in ALL_TARGETS:
        spec = IMAGE_SPECS[image_key]
        stem = spec["stem"]
        src_path = HERE / spec["source"]

        run_cmd(
            [f"{gcc_prefix}gcc.exe", "-march=rv32im", "-mabi=ilp32", "-nostdlib", "-Wl,-Ttext=0,-e,_start,--no-relax", src_path, "-o", f"{stem}.elf"],
            run_dir,
            f"build_{stem}.log",
        )
        run_cmd([f"{gcc_prefix}objcopy.exe", "-O", "binary", f"{stem}.elf", f"{stem}.bin"], run_dir)
        disasm_raw = run_cmd([f"{gcc_prefix}objdump.exe", "-d", "-M", "no-aliases", f"{stem}.elf"], run_dir, f"{stem}.disasm.log")
        raw_bin = (run_dir / f"{stem}.bin").read_bytes()
        static = parse_disassembly(image_key, disasm_raw, raw_bin)
        labels = static["labels"]

        hex_lines = [f"{w:08x}" for (w,) in struct.iter_unpack("<I", raw_bin)]
        if spec["board_candidate"]:
            hex_lines.extend(["00000013"] * (128 - len(hex_lines)))
        (run_dir / f"{stem}.hex").write_text("\n".join(hex_lines) + "\n", encoding="ascii")

        sim_tiny = run_rtl_sim(run_dir, image_key, "tinyriscv_master", TINYRISCV_RTL, labels, sehtag_core=False)
        sim_sehtag = run_rtl_sim(run_dir, image_key, "repo_fanglongrui", SEHTAG_RTL, labels, sehtag_core=True)

        mismatches = {}
        cycle_cmp = {}
        for field in spec["fields"]:
            v1 = sim_tiny["mailbox_dec"][field]
            v2 = sim_sehtag["mailbox_dec"][field]
            if field in spec["cycle_fields"]:
                cycle_cmp[field] = {"tinyriscv_master": v1, "repo_fanglongrui": v2, "equal": v1 == v2}
            elif v1 != v2:
                mismatches[field] = {"tinyriscv_master": f"0x{v1:08X}", "repo_fanglongrui": f"0x{v2:08X}"}
        if mismatches:
            raise RuntimeError(f"[{image_key}] Dual-RTL mismatch: {mismatches}")

        write_json(run_dir / f"sim_{stem}_tinyriscv_master_analysis.json", sim_tiny)
        write_json(run_dir / f"sim_{stem}_repo_fanglongrui_analysis.json", sim_sehtag)
        rtl_results["tinyriscv_master"][image_key] = sim_tiny
        rtl_results["repo_fanglongrui"][image_key] = sim_sehtag

        entry_manifest = {
            "board_candidate": spec["board_candidate"],
            "stem": stem,
            "source": spec["source"],
            "candidate_name": spec["candidate_name"],
            "code_bytes": len(raw_bin),
            "instruction_count": static["instruction_count"],
            "binary_sha256": digest(raw_bin),
            "source_sha256": file_hash(src_path),
            "forbidden_subword_count": static["forbidden_subword_count"],
            "tp_usage_count": static["tp_usage_count"],
            "forbidden_non_ra_jr": static["forbidden_non_ra_jr"],
            "mcycle_usage_count": static["mcycle_usage_count"],
            "rdcycle_usage_count": static["rdcycle_usage_count"],
            "start_clears_complete_slot": static["start_clears_complete_slot"],
            "first_instruction_hex": static["first_instruction_hex"],
            "tail_16b_park_guard": static["tail_16b_park_guard"],
            "labels": labels,
            "auipc_relocation_checks": static["auipc_relocation_checks"],
            "dual_rtl_functional_equal": True,
            "dual_rtl_ra_equals_park": (sim_tiny["ra_equals_park"] and sim_sehtag["ra_equals_park"]),
            "cycle_comparison": cycle_cmp,
        }

        # ONLY silicon candidates produce a 512 B `candidate_*.bin` file!
        if spec["board_candidate"]:
            page = raw_bin.ljust(PAGE_SIZE, b"\xff")
            (run_dir / spec["candidate_name"]).write_bytes(page)
            entry_manifest["page_bytes"] = len(page)
            entry_manifest["page_sha256"] = digest(page)
        else:
            entry_manifest["page_bytes"] = 0
            entry_manifest["page_sha256"] = None

        images_manifest[image_key] = entry_manifest

    combined_tiny = compute_item2_metrics(
        rtl_results["tinyriscv_master"]["baseline"],
        rtl_results["tinyriscv_master"]["defense"],
        evidence_layer="rtl_tinyriscv_master",
        ro_rtl_analysis=rtl_results["tinyriscv_master"]["ro_code_write_rtl_only"],
    )
    combined_sehtag = compute_item2_metrics(
        rtl_results["repo_fanglongrui"]["baseline"],
        rtl_results["repo_fanglongrui"]["defense"],
        evidence_layer="rtl_repo_fanglongrui",
        ro_rtl_analysis=rtl_results["repo_fanglongrui"]["ro_code_write_rtl_only"],
    )
    write_json(
        run_dir / "rtl_combined_metrics.json",
        {"tinyriscv_master": combined_tiny, "repo_fanglongrui": combined_sehtag},
    )

    manifest = {
        "item": "CY63300_item2_static_oob",
        "layout_strategy": "dual_single_page_silicon (2 x exact 512 B: static_oob_baseline_unprot.S + static_oob_sw_defense.S) + offline_only_rtl (ro_code_write_rtl_only.S, board_candidate=False)",
        "scope": "gate1_offline_only; 6x dual-RTL sims verified; all 8 silicon ironclad rules statically enforced; 0 hardware calls",
        "testbench_static_oob_sha256": file_hash(HERE / "tb_static_oob.sv"),
        "testbench_ro_rtl_only_sha256": file_hash(HERE / "tb_ro_code_write_rtl_only.sv"),
        "runner_sha256": file_hash(HERE / "run_board.py"),
        "cycle_csr": "cycle (0xC00)",
        "rtl_tinyriscv_master": str(TINYRISCV_RTL),
        "rtl_repo_fanglongrui": str(SEHTAG_RTL),
        "rtl_repo_fanglongrui_commit": sehtag_commit,
        "repo_fanglongrui_default_hw_static_oob_trap_observed": False,
        "repo_fanglongrui_default_hw_rom_ro_protection_observed": False,
        "simulation": "PASS",
        "images": images_manifest,
    }
    claim_json(run_dir / "manifest.json", manifest)

    for k in ALL_TARGETS:
        im = images_manifest[k]
        tag = f"page_SHA256={im['page_sha256']}" if im["board_candidate"] else "board_candidate=False (OFFLINE_RTL_ONLY)"
        print(
            f"PASS_OFFLINE [{k}:{im['stem']}] {im['code_bytes']} B ({im['instruction_count']} insts), "
            f"{tag}, ra==park={im['dual_rtl_ra_equals_park']}",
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


def verified_build(image_key: str, build_dir: Path) -> tuple[bytes, dict[str, int], dict]:
    """Load & verify a Gate-1-approved silicon candidate. Hard-blocks offline RTL-only images."""
    if image_key == "ro_code_write_rtl_only" or (image_key in IMAGE_SPECS and not IMAGE_SPECS[image_key]["board_candidate"]):
        raise RuntimeError(
            f"REFUSED: `{image_key}` is strictly offline RTL-only (board_candidate=False) "
            "and must NEVER be loaded or flashed to CY63300 silicon!"
        )
    if image_key not in SILICON_TARGETS:
        raise RuntimeError(f"Unknown or non-silicon image key: {image_key}")
    build_dir = build_dir.resolve()
    if build_dir.parent != (HERE / "builds").resolve():
        raise RuntimeError("Use a reviewed build under this experiment's builds/ directory")
    manifest = json.loads((build_dir / "manifest.json").read_text(encoding="utf-8"))
    im = manifest["images"][image_key]
    spec = IMAGE_SPECS[image_key]
    if not im.get("board_candidate", False) or not spec["candidate_name"]:
        raise RuntimeError(f"REFUSED: manifest marks `{image_key}` as non-board-candidate")
    page = (build_dir / spec["candidate_name"]).read_bytes()
    if (
        manifest.get("simulation") != "PASS"
        or im.get("page_sha256") != digest(page)
        or im.get("source_sha256") != file_hash(HERE / spec["source"])
        or manifest.get("testbench_static_oob_sha256") != file_hash(HERE / "tb_static_oob.sv")
        or len(page) != PAGE_SIZE
    ):
        raise RuntimeError("Build evidence or candidate image changed since offline verification")
    return page, im["labels"], manifest


def sample_cold_boot(
    cold,
    debug_process_running,
    image_key: str,
    run: Path,
    page: bytes,
    labels: dict[str, int],
    stage: str = "cold",
) -> dict:
    spec = IMAGE_SPECS[image_key]
    if not spec["board_candidate"]:
        raise RuntimeError(f"REFUSED: {image_key} is offline RTL-only")
    mb_bytes = spec["mailbox_words"] * 4
    require_probe_idle()
    if debug_process_running():
        raise RuntimeError("Stop other debug clients before sampling the target mailbox")
    if not (run / "program_verified.json").is_file() or not (run / "restore_pending.json").is_file():
        raise RuntimeError(f"No verified unrestored item2/{image_key} image in this run")
    where = run / stage
    if where.exists():
        raise RuntimeError(f"Capture stage `{stage}` already attempted")
    cold.board.run_ocd(
        where,
        f"""
    dump_image "@OUT@/mailbox_a.bin" 0x{MAILBOX_ADDR:08X} {mb_bytes}
    dump_image "@OUT@/mailbox_b.bin" 0x{MAILBOX_ADDR:08X} {mb_bytes}
    dump_image "@OUT@/startup_page.bin" 0 {PAGE_SIZE}
    echo "Q_DONE"
""",
    )
    analysis = analyze_capture_dir(
        image_key,
        where,
        page,
        labels,
        evidence_layer=f"cy63300_silicon_cold_boot_{image_key}",
    )
    claim_json(where / "result.json", analysis)
    print(
        json.dumps(
            {
                "image": image_key,
                "status": analysis["status"],
                "runtime_entry": analysis["runtime_entry"],
                "checks": analysis["checks"],
            },
            indent=2,
        ),
        flush=True,
    )
    if not analysis["passed"]:
        raise RuntimeError(f"CY63300 silicon mailbox failed checks for {image_key}")
    return analysis


def merge_runs(
    run_baseline: Path,
    run_defense: Path,
    out_json: Path,
    *,
    ro_rtl_json: Path | None = None,
    evidence_layer: str = "cy63300_silicon_cold_boot",
) -> dict:
    b_res = json.loads((run_baseline / "cold" / "result.json").read_text(encoding="utf-8"))
    d_res = json.loads((run_defense / "cold" / "result.json").read_text(encoding="utf-8"))
    ro_res = json.loads(ro_rtl_json.read_text(encoding="utf-8")) if ro_rtl_json is not None else None
    merged = compute_item2_metrics(b_res, d_res, evidence_layer=evidence_layer, ro_rtl_analysis=ro_res)
    write_json(out_json, merged)
    return merged


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="CY63300 Item 2 (Static OOB / Critical Table Overwrite) runner")
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("build")

    for act in ("preflight", "program", "cold", "restore"):
        p = sub.add_parser(act)
        p.add_argument("image", type=str)
        p.add_argument("build_dir", type=Path)
        if act != "preflight":
            p.add_argument("run", type=Path)
        p.add_argument(
            "--authorize-gate2",
            action="store_true",
            help="Explicit Gate 2 authorization flag (required to permit hardware access).",
        )

    pm = sub.add_parser("merge")
    pm.add_argument("run_baseline", type=Path)
    pm.add_argument("run_defense", type=Path)
    pm.add_argument("out_json", type=Path)
    pm.add_argument("--ro-rtl-json", type=Path, default=None)

    args = parser.parse_args(argv)
    if args.action == "build":
        build()
        return
    if args.action == "merge":
        merged = merge_runs(args.run_baseline, args.run_defense, args.out_json, ro_rtl_json=args.ro_rtl_json)
        print(json.dumps(merged, indent=2), flush=True)
        return

    # Hard-block offline-only images first, then enforce explicit Gate 2 authorization before touching hardware.
    page, labels, _manifest = verified_build(args.image, args.build_dir)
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
        sample_cold_boot(cold, debug_process_running, args.image, run, page, labels, stage="cold")
    elif args.action == "restore":
        require_probe_idle()
        cold.restore(run, tcl, original, image)


if __name__ == "__main__":
    main()
