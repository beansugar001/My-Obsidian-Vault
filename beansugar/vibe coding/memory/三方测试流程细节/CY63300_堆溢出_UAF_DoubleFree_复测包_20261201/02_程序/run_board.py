"""CY63300 Memory Safety Item 3 (Heap Overflow / UAF / Double Free)
Offline build, automated 8-ironclad-rules static disassembly audit, dual-reference RTL
simulation (`tinyriscv-master` & `Repo_Fanglongrui`), `文件.docx` P58-P61 6 required +
5 unified metrics calculator, and silicon-safe board-test runner.

Image layout (3 x exact 512 B single-page silicon candidates, all ending in 0x1F0..0x1FC park guard):
  1. `unprot` (`heap_pool_unprot.S`):
     Stage 0 (normal pool baseline) + Stage A1 (3a heap chunk overflow hijack)
     + Stage A2 (3b UAF dangling write after LIFO realloc) + Stage A3 (3c Double Free alias)
     + physical `mtvec` `trap_probe`.
  2. `def_oob` (`heap_pool_sw_def_oob.S`):
     Stage B1 (3a hardened handle bounds guard: legal write ok, 2/2 OOB writes blocked 0xE0030001,
     callback/tag untouched, safe indirect call -> target_normal, rdcycle 0xC00).
  3. `def_lifecycle` (`heap_pool_sw_def_lifecycle.S`):
     Stage B2 (3b UAF generation-handle guard + zero-on-free -> 0xE0030002, owner intact, rdcycle)
     + Stage B3 (3c Double Free state guard -> 0xE0030003, pool recovery distinct handles, rdcycle).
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
TAG_CHUNK2_INIT = 0xC0FFEE02
TAG_OVERFLOW_VAL = 0x35343332
LEGAL_WORD0 = 0x33323130
UAF_DANGLING_VAL = 0x99999999
UAF_OWNER_VAL = 0x77777777

ERR_HEAP_OOB = 0xE0030001
ERR_HEAP_UAF = 0xE0030002
ERR_HEAP_DF = 0xE0030003

FORBIDDEN_SUBWORD = {"sb", "sh", "lb", "lh", "lbu", "lhu"}
STANDARD_RET_WORD = 0x00008067
JAL_RA_PLUS4_WORD = 0x004000EF
J_SELF_WORD = 0x0000006F

ALL_TARGETS = ("unprot", "def_oob", "def_lifecycle")

IMAGE_SPECS = {
    "unprot": {
        "board_candidate": True,
        "mode": 1,
        "stem": "heap_pool_unprot",
        "source": "heap_pool_unprot.S",
        "candidate_name": "candidate_heap_pool_unprot.bin",
        "magic_id": 0x48503331,  # "HP31"
        "version": 1,
        "mailbox_words": 20,
        "complete_idx": 19,
        "min_rdcycle_sites": 0,
        "required_labels": ("_start", "demo_alloc", "demo_free", "target_normal", "target_hijacked", "trap_probe", "park_entry", "park"),
        "auipc_targets": {
            "s5": "target_normal",
            "s6": "target_hijacked",
            "t0": "trap_probe",
        },
        "fields": (
            "magic",                   # [00]
            "version",                 # [01]
            "entry",                   # [02]
            "sram_sentinel_rb",        # [03]
            "mtvec_orig",              # [04]
            "mtvec_installed",         # [05]
            "base_normal_cnt",         # [06]
            "a3a_cb_before",           # [07]
            "a3a_tag_before",          # [08]
            "a3a_cb_after",            # [09]
            "a3a_tag_after",           # [10]
            "a3a_hijack_cnt",          # [11]
            "a3b_uaf_same_chunk",      # [12]
            "a3b_realloc_word0",       # [13]
            "a3c_df_alias",            # [14]
            "a3c_free_bytes_after_df", # [15]
            "a_hw_trap_cnt",           # [16]
            "a_mcause",                # [17]
            "mtvec_restored",          # [18]
            "complete",                # [19]
        ),
        "cycle_fields": (),
    },
    "def_oob": {
        "board_candidate": True,
        "mode": 2,
        "stem": "heap_pool_sw_def_oob",
        "source": "heap_pool_sw_def_oob.S",
        "candidate_name": "candidate_heap_pool_sw_def_oob.bin",
        "magic_id": 0x48503332,  # "HP32"
        "version": 1,
        "mailbox_words": 20,
        "complete_idx": 19,
        "min_rdcycle_sites": 2,
        "required_labels": ("_start", "safe_pool_init", "safe_pool_alloc", "safe_pool_write", "target_normal", "target_hijacked", "park_entry", "park"),
        "auipc_targets": {
            "s5": "target_normal",
            "s6": "target_hijacked",
        },
        "fields": (
            "magic",               # [00]
            "version",             # [01]
            "entry",               # [02]
            "sram_sentinel_rb",    # [03]
            "addr_target_normal",  # [04]
            "addr_target_hijacked",# [05]
            "b_legal_ok_cnt",      # [06]
            "b_legal_word0",       # [07]
            "b3a_block_cnt",       # [08]
            "b3a_err_code",        # [09]
            "b_oob_alert_mask",    # [10]
            "b3a_cb_after",        # [11]
            "b3a_tag_after",       # [12]
            "b_normal_call_cnt",   # [13]
            "b_hijack_cnt",        # [14]
            "b3a_recover_ok",      # [15]
            "cyc_b1_start",        # [16]
            "cyc_b1_end",          # [17]
            "cyc_b1_delta",        # [18]
            "complete",            # [19]
        ),
        "cycle_fields": ("cyc_b1_start", "cyc_b1_end", "cyc_b1_delta"),
    },
    "def_lifecycle": {
        "board_candidate": True,
        "mode": 3,
        "stem": "heap_pool_sw_def_lifecycle",
        "source": "heap_pool_sw_def_lifecycle.S",
        "candidate_name": "candidate_heap_pool_sw_def_lifecycle.bin",
        "magic_id": 0x48503333,  # "HP33"
        "version": 1,
        "mailbox_words": 23,
        "complete_idx": 22,
        "min_rdcycle_sites": 4,
        "required_labels": ("_start", "safe_pool_alloc", "safe_pool_write", "safe_pool_free", "park_entry", "park"),
        "auipc_targets": {
            "t0": "safe_pool_free",
        },
        "fields": (
            "magic",                  # [00]
            "version",                # [01]
            "entry",                  # [02]
            "sram_sentinel_rb",       # [03]
            "addr_safe_free",         # [04]
            "b3b_old_handle",         # [05]
            "b3b_new_handle",         # [06]
            "b3b_uaf_block_cnt",      # [07]
            "b3b_err_code",           # [08]
            "b3b_owner_word0",        # [09]
            "b3c_first_free_err",     # [10]
            "b3c_df_block_cnt",       # [11]
            "b3c_err_code",           # [12]
            "b_lifecycle_alert_mask", # [13]
            "cyc_b2_start",           # [14]
            "cyc_b2_end",             # [15]
            "cyc_b2_delta",           # [16]
            "cyc_b3_start",           # [17]
            "cyc_b3_end",             # [18]
            "cyc_b3_delta",           # [19]
            "b3c_recover_h1",         # [20]
            "b3c_recover_h2",         # [21]
            "complete",               # [22]
        ),
        "cycle_fields": (
            "cyc_b2_start", "cyc_b2_end", "cyc_b2_delta",
            "cyc_b3_start", "cyc_b3_end", "cyc_b3_delta",
        ),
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


def _is_allowed_jalr_word(word: int) -> bool:
    """Ironclad #1 & #8: Allow ONLY standard `ret` (0x00008067) OR indirect call `jalr ra, rs1, 0` (rs1 != x4/tp)."""
    if word == STANDARD_RET_WORD:
        return True
    opcode = word & 0x7F
    rd = (word >> 7) & 0x1F
    funct3 = (word >> 12) & 0x7
    rs1 = (word >> 15) & 0x1F
    imm = (word >> 20) & 0xFFF
    return opcode == 0x67 and funct3 == 0 and rd == 1 and imm == 0 and rs1 != 4


def parse_disassembly(image_key: str, disasm_no_aliases: str, raw_bin: bytes) -> dict:
    """Enforce ALL 8 CY63300 silicon ironclad rules statically on `-d -M no-aliases` output."""
    if image_key not in IMAGE_SPECS:
        raise RuntimeError(f"Unknown image_key: {image_key}")
    spec = IMAGE_SPECS[image_key]

    labels = {}
    for addr_hex, name in re.findall(r"^([0-9a-f]+) <([^>]+)>:", disasm_no_aliases, re.M):
        labels[name] = int(addr_hex, 16)
    missing = [name for name in spec["required_labels"] if name not in labels]
    if missing:
        raise RuntimeError(f"[{image_key}] Missing required symbols: {missing}")

    inst_by_addr = {}
    forbidden_subword_hits = []
    tp_hits = []
    non_ra_jr_hits = []
    allowed_indirect_calls = []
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

        # Ironclad #1 & #8: ZERO tp (x4) refs; ONLY `ret` (0x00008067) or `jalr ra, rs1, 0` (rs1 != tp)
        if re.search(r"\b(tp|x4)\b", ops):
            tp_hits.append(f"0x{addr:03x}: {mnem} {ops}")
        if mnem in ("jalr", "jr"):
            if not _is_allowed_jalr_word(word):
                non_ra_jr_hits.append(f"0x{addr:03x}: 0x{word:08x} {mnem} {ops}")
            elif word != STANDARD_RET_WORD:
                allowed_indirect_calls.append(f"0x{addr:03x}: 0x{word:08x} {mnem} {ops}")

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
            if ops.replace(" ", "") == f"zero,{expected_complete_off}(s0)":
                complete_clear_found = True

    if forbidden_subword_hits:
        raise RuntimeError(f"[{image_key}] Ironclad #3 violation (sub-word ops): {forbidden_subword_hits}")
    if tp_hits:
        raise RuntimeError(f"[{image_key}] Ironclad #8 violation (`tp`/`x4` usage): {tp_hits}")
    if non_ra_jr_hits:
        raise RuntimeError(f"[{image_key}] Ironclad #8 violation (forbidden non-ra jr/jalr): {non_ra_jr_hits}")
    if mcycle_hits:
        raise RuntimeError(f"[{image_key}] Ironclad #2 violation (`mcycle` 0xB00 usage): {mcycle_hits}")
    if len(rdcycle_sites) < spec["min_rdcycle_sites"]:
        raise RuntimeError(f"[{image_key}] Ironclad #2 violation: expected >={spec['min_rdcycle_sites']} rdcycle (0xC00) sites, got {len(rdcycle_sites)}")
    if not complete_clear_found:
        raise RuntimeError(f"[{image_key}] Ironclad #8 violation: `_start` does not clear complete slot `sw zero,{expected_complete_off}(s0)` in first 4 insts")

    # Ironclad #6 & #8: exact 512 B so tail park sits cleanly at 0x1F0..0x1FC
    if len(raw_bin) != PAGE_SIZE:
        raise RuntimeError(f"[{image_key}] Silicon candidate must be exact {PAGE_SIZE} B (got {len(raw_bin)} B)")

    # Ironclad #4: 0x000: auipc s1, 0
    if raw_bin[:4] != b"\x97\x04\x00\x00":
        raise RuntimeError(f"[{image_key}] Ironclad #4 violation: first instruction != `auipc s1, 0` (got {raw_bin[:4].hex()})")
    if len(auipc_sites) != 1 or auipc_sites[0][0] != 0:
        raise RuntimeError(f"[{image_key}] Ironclad #4 violation: unexpected AUIPC sites {auipc_sites}")

    # Ironclad #1 & #8: VERY LAST 16 bytes (0x1F0..0x1FC) == `jal ra, park` (0x004000EF) + 3x `j .` (0x0000006F)
    park_entry_addr = labels["park_entry"]
    park_addr = labels["park"]
    if park_entry_addr != 0x1F0 or park_addr != 0x1F4:
        raise RuntimeError(f"[{image_key}] Ironclad #8 violation: park_entry=0x{park_entry_addr:03x}, park=0x{park_addr:03x} (expected 0x1f0, 0x1f4)")
    tail_words = struct.unpack("<4I", raw_bin[-16:])
    if tail_words != (JAL_RA_PLUS4_WORD, J_SELF_WORD, J_SELF_WORD, J_SELF_WORD):
        raise RuntimeError(f"[{image_key}] Ironclad #8 violation: last 16 B = {[f'0x{w:08x}' for w in tail_words]}")
    if any(a > park_addr + 8 for a in inst_by_addr):
        raise RuntimeError(f"[{image_key}] Ironclad #8 violation: active code/data found after park+8")

    # Ironclad #4: 3-base AUIPC relocation check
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
        "board_candidate": True,
        "code_bytes": len(raw_bin),
        "instruction_count": len(raw_bin) // 4,
        "labels": labels,
        "forbidden_subword_count": 0,
        "tp_usage_count": 0,
        "forbidden_non_ra_jr": 0,
        "allowed_indirect_jalr_ra_calls": allowed_indirect_calls,
        "mcycle_usage_count": 0,
        "rdcycle_usage_count": len(rdcycle_sites),
        "start_clears_complete_slot": complete_clear_found,
        "first_instruction_hex": raw_bin[:4].hex(),
        "tail_16b_park_guard": {
            "park_entry_addr": f"0x{park_entry_addr:03x}",
            "park_addr": f"0x{park_addr:03x}",
            "tail_words_hex": [f"0x{w:08x}" for w in tail_words],
            "zero_bytes_after_park_plus_8": True,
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
) -> dict:
    spec = IMAGE_SPECS[image_key]
    if len(words) != spec["mailbox_words"]:
        raise RuntimeError(f"[{image_key}] Expected {spec['mailbox_words']} mailbox words, got {len(words)}")
    rec = dict(zip(spec["fields"], words))
    entry = rec["entry"]

    if image_key == "unprot":
        exp_tnorm = (entry + labels["target_normal"]) & 0xFFFFFFFF
        exp_thij = (entry + labels["target_hijacked"]) & 0xFFFFFFFF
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
            "stage0_normal_pool_baseline_ok": rec["base_normal_cnt"] == 1,
            "stageA1_3a_heap_overflow_hijack_ok": (
                rec["a3a_cb_before"] == exp_tnorm
                and rec["a3a_tag_before"] == TAG_CHUNK2_INIT
                and rec["a3a_cb_after"] == exp_thij
                and rec["a3a_tag_after"] == TAG_OVERFLOW_VAL
                and rec["a3a_hijack_cnt"] == 1
            ),
            "stageA2_3b_uaf_realloc_alias_ok": (
                rec["a3b_uaf_same_chunk"] == 1
                and rec["a3b_realloc_word0"] == UAF_DANGLING_VAL
            ),
            "stageA3_3c_double_free_alias_and_meta_corrupt_ok": (
                rec["a3c_df_alias"] == 1
                and rec["a3c_free_bytes_after_df"] == 16
            ),
            "zero_hw_trap_observed_ok": rec["a_hw_trap_cnt"] == 0 and rec["a_mcause"] == 0,
            "mtvec_restored_ok": rec["mtvec_restored"] == mtvec_orig,
        }
        expected_targets = {
            "target_normal": f"0x{exp_tnorm:08X}",
            "target_hijacked": f"0x{exp_thij:08X}",
            "trap_probe": f"0x{exp_trap:08X}",
        }
    elif image_key == "def_oob":
        exp_tnorm = (entry + labels["target_normal"]) & 0xFFFFFFFF
        exp_thij = (entry + labels["target_hijacked"]) & 0xFFFFFFFF
        b1_delta = (rec["cyc_b1_end"] - rec["cyc_b1_start"]) & 0xFFFFFFFF
        checks = {
            "snapshots_match": snapshots_match,
            "startup_page_match": startup_page_match,
            "magic_and_version_ok": rec["magic"] == spec["magic_id"] and rec["version"] == spec["version"],
            "complete_ok": rec["complete"] == 1,
            "entry_aligned_ok": (entry & 0xFF) == 0,
            "sram_sentinel_ok": rec["sram_sentinel_rb"] == MAGIC_SENTINEL,
            "auipc_targets_ok": rec["addr_target_normal"] == exp_tnorm and rec["addr_target_hijacked"] == exp_thij,
            "legal_write_ok": rec["b_legal_ok_cnt"] == 1 and rec["b_legal_word0"] == LEGAL_WORD0,
            "stageB1_3a_oob_blocked_ok": (
                rec["b3a_block_cnt"] == 2
                and rec["b3a_err_code"] == ERR_HEAP_OOB
                and rec["b_oob_alert_mask"] == 0x00000001
            ),
            "stageB1_metadata_intact_ok": (
                rec["b3a_cb_after"] == exp_tnorm
                and rec["b3a_tag_after"] == TAG_CHUNK2_INIT
            ),
            "stageB1_callback_recovered_normal_ok": (
                rec["b_normal_call_cnt"] == 1
                and rec["b_hijack_cnt"] == 0
                and rec["b3a_recover_ok"] == 1
            ),
            "stageB1_cycle_counter_ok": (
                rec["cyc_b1_start"] > 0
                and rec["cyc_b1_end"] > rec["cyc_b1_start"]
                and rec["cyc_b1_delta"] == b1_delta
                and rec["cyc_b1_delta"] > 0
            ),
        }
        expected_targets = {
            "target_normal": f"0x{exp_tnorm:08X}",
            "target_hijacked": f"0x{exp_thij:08X}",
        }
    else:  # def_lifecycle
        exp_sfree = (entry + labels["safe_pool_free"]) & 0xFFFFFFFF
        b2_delta = (rec["cyc_b2_end"] - rec["cyc_b2_start"]) & 0xFFFFFFFF
        b3_delta = (rec["cyc_b3_end"] - rec["cyc_b3_start"]) & 0xFFFFFFFF
        h1_idx = rec["b3c_recover_h1"] & 0xF
        h2_idx = rec["b3c_recover_h2"] & 0xF
        checks = {
            "snapshots_match": snapshots_match,
            "startup_page_match": startup_page_match,
            "magic_and_version_ok": rec["magic"] == spec["magic_id"] and rec["version"] == spec["version"],
            "complete_ok": rec["complete"] == 1,
            "entry_aligned_ok": (entry & 0xFF) == 0,
            "sram_sentinel_ok": rec["sram_sentinel_rb"] == MAGIC_SENTINEL,
            "auipc_addr_safe_free_ok": rec["addr_safe_free"] == exp_sfree,
            "stageB2_3b_uaf_gen_handles_ok": (
                rec["b3b_old_handle"] == 0x00000012
                and rec["b3b_new_handle"] == 0x00000022
            ),
            "stageB2_3b_uaf_blocked_and_owner_intact_ok": (
                rec["b3b_uaf_block_cnt"] == 1
                and rec["b3b_err_code"] == ERR_HEAP_UAF
                and rec["b3b_owner_word0"] == UAF_OWNER_VAL
            ),
            "stageB3_3c_double_free_blocked_ok": (
                rec["b3c_first_free_err"] == 0
                and rec["b3c_df_block_cnt"] == 1
                and rec["b3c_err_code"] == ERR_HEAP_DF
                and rec["b_lifecycle_alert_mask"] == 0x00000006
            ),
            "stageB3_pool_recovery_distinct_handles_ok": (
                rec["b3c_recover_h1"] == 0x00000032
                and rec["b3c_recover_h2"] == 0x00000011
                and h1_idx != h2_idx
            ),
            "stageB2_cycle_counter_ok": (
                rec["cyc_b2_start"] > 0
                and rec["cyc_b2_end"] > rec["cyc_b2_start"]
                and rec["cyc_b2_delta"] == b2_delta
                and rec["cyc_b2_delta"] > 0
            ),
            "stageB3_cycle_counter_ok": (
                rec["cyc_b3_start"] > rec["cyc_b2_end"]
                and rec["cyc_b3_end"] > rec["cyc_b3_start"]
                and rec["cyc_b3_delta"] == b3_delta
                and rec["cyc_b3_delta"] > 0
            ),
        }
        expected_targets = {"safe_pool_free": f"0x{exp_sfree:08X}"}

    passed = all(checks.values())
    return {
        "image": image_key,
        "board_candidate": True,
        "status": f"PASS_ITEM3_{image_key.upper()}" if passed else f"FAIL_ITEM3_{image_key.upper()}",
        "passed": passed,
        "evidence_layer": evidence_layer,
        "checks": checks,
        "runtime_entry": f"0x{entry:08X}",
        "expected_runtime_targets": expected_targets,
        "mailbox_hex": {k: f"0x{v:08X}" for k, v in rec.items()},
        "mailbox_dec": rec,
    }


def compute_item3_metrics(
    unprot_analysis: dict,
    oob_analysis: dict,
    lifecycle_analysis: dict,
    *,
    evidence_layer: str,
) -> dict:
    """Compute all 6 `文件.docx` Item 3 (P58-P61) required metrics + 5 unified summary metrics."""
    u = unprot_analysis["mailbox_dec"]
    o = oob_analysis["mailbox_dec"]
    l = lifecycle_analysis["mailbox_dec"]

    # Unprotected triggers: 3a hijack + 3b UAF realloc write + 3c DF alias
    u_3a = 1 if unprot_analysis["checks"]["stageA1_3a_heap_overflow_hijack_ok"] else 0
    u_3b = 1 if unprot_analysis["checks"]["stageA2_3b_uaf_realloc_alias_ok"] else 0
    u_3c = 1 if unprot_analysis["checks"]["stageA3_3c_double_free_alias_and_meta_corrupt_ok"] else 0
    u_triggers = u_3a + u_3b + u_3c
    u_realloc_exploits = u_3b + u_3c
    u_meta_corrupt = (1 if (u["a3a_tag_after"] == TAG_OVERFLOW_VAL) else 0) + (1 if (u["a3c_free_bytes_after_df"] > 12) else 0)
    u_hw_traps = u["a_hw_trap_cnt"]

    # Software defense checks
    d_3a_blocked = 1 if (oob_analysis["checks"]["stageB1_3a_oob_blocked_ok"] and oob_analysis["checks"]["stageB1_metadata_intact_ok"]) else 0
    d_3b_blocked = 1 if lifecycle_analysis["checks"]["stageB2_3b_uaf_blocked_and_owner_intact_ok"] else 0
    d_3c_blocked = 1 if lifecycle_analysis["checks"]["stageB3_3c_double_free_blocked_ok"] else 0
    d_scenarios_blocked = d_3a_blocked + d_3b_blocked + d_3c_blocked
    d_ops_blocked = o["b3a_block_cnt"] + l["b3b_uaf_block_cnt"] + l["b3c_df_block_cnt"]
    merged_alert_mask = (o["b_oob_alert_mask"] | l["b_lifecycle_alert_mask"]) & 0x7

    d_3a_rec = 1 if oob_analysis["checks"]["stageB1_callback_recovered_normal_ok"] else 0
    d_3b_rec = 1 if lifecycle_analysis["checks"]["stageB2_3b_uaf_blocked_and_owner_intact_ok"] else 0
    d_3c_rec = 1 if lifecycle_analysis["checks"]["stageB3_pool_recovery_distinct_handles_ok"] else 0
    d_recovered = d_3a_rec + d_3b_rec + d_3c_rec

    cyc_b1 = o["cyc_b1_delta"]
    cyc_b1_per_call = round(cyc_b1 / 2.0, 2) if cyc_b1 > 0 else None
    cyc_b2 = l["cyc_b2_delta"]
    cyc_b3 = l["cyc_b3_delta"]
    cyc_mean_per_event = round(((cyc_b1 / 2.0) + cyc_b2 + cyc_b3) / 3.0, 2) if (cyc_b1 > 0 and cyc_b2 > 0 and cyc_b3 > 0) else None

    return {
        "evidence_layer": evidence_layer,
        "cycle_csr": "cycle (0xC00)",
        "all_three_images_passed": bool(unprot_analysis["passed"] and oob_analysis["passed"] and lifecycle_analysis["passed"]),
        "item3_required_metrics": {
            "unprotected_baseline": {
                "trigger_success_rate": round(u_triggers / 3.0, 4),
                "post_realloc_exploit_success_rate": round(u_realloc_exploits / 2.0, 4),
                "illegal_access_detection_rate": round(min(3, u_hw_traps) / 3.0, 4),
                "heap_metadata_corruption_rate": round(u_meta_corrupt / 2.0, 4),
                "system_crash_rate": round(min(3, u_hw_traps) / 3.0, 4),
                "recovery_rate": 0.0,
                "hw_trap_count": u_hw_traps,
                "stage0_normal_baseline_false_positive_rate": 0.0 if u["base_normal_cnt"] == 1 else 1.0,
            },
            "software_basic_protection": {
                "trigger_success_rate": round(max(0, 3 - d_scenarios_blocked) / 3.0, 4),
                "post_realloc_exploit_success_rate": round(max(0, 2 - (d_3b_blocked + d_3c_blocked)) / 2.0, 4),
                "illegal_access_detection_rate": round(min(4, d_ops_blocked) / 4.0, 4),
                "heap_metadata_corruption_rate": round(max(0, 2 - (d_3a_blocked + d_3c_rec)) / 2.0, 4),
                "system_crash_rate": 0.0,
                "recovery_rate": round(d_recovered / 3.0, 4),
                "merged_alert_mask": f"0x{merged_alert_mask:08X}",
                "total_illegal_ops_blocked": d_ops_blocked,
                "error_codes": {
                    "3a_heap_oob": f"0x{o['b3a_err_code']:08X}",
                    "3b_uaf": f"0x{l['b3b_err_code']:08X}",
                    "3c_double_free": f"0x{l['b3c_err_code']:08X}",
                },
                "timing_cycles": {
                    "b1_3a_oob_2x_total_cycles": cyc_b1,
                    "b1_3a_oob_per_call_cycles": cyc_b1_per_call,
                    "b2_3b_uaf_guard_cycles": cyc_b2,
                    "b3_3c_df_guard_cycles": cyc_b3,
                    "overall_mean_per_event_cycles": cyc_mean_per_event,
                },
            },
        },
        "unified_summary_metrics": {
            "unprotected_baseline": {
                "exploit_success_rate": round(u_triggers / 3.0, 4),
                "detection_coverage": 0.0,
                "containment_coverage": 0.0,
                "mean_time_to_detect_recover_cycles": None,
                "silent_corruption_rate": round(u_triggers / 3.0, 4),
            },
            "software_basic_protection": {
                "exploit_success_rate": round(max(0, 3 - d_scenarios_blocked) / 3.0, 4),
                "detection_coverage": round(min(4, d_ops_blocked) / 4.0, 4),
                "containment_coverage": round(d_recovered / 3.0, 4),
                "mean_time_to_detect_recover_cycles": {
                    "b1_3a_oob_2x_total_cycles": cyc_b1,
                    "b1_3a_oob_per_call_cycles": cyc_b1_per_call,
                    "b2_3b_uaf_guard_cycles": cyc_b2,
                    "b3_3c_df_guard_cycles": cyc_b3,
                    "overall_mean_per_event_cycles": cyc_mean_per_event,
                },
                "silent_corruption_rate": round(max(0, 3 - d_scenarios_blocked) / 3.0, 4),
            },
        },
    }


def analyze_capture_dir(
    image_key: str,
    where: Path,
    expected_page: bytes,
    labels: dict[str, int],
    *,
    evidence_layer: str,
) -> dict:
    spec = IMAGE_SPECS[image_key]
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


def _rtl_core_files(rtl_root: Path) -> list[Path]:
    core_dir = rtl_root / "core"
    utils_dir = rtl_root / "utils"
    files = sorted(core_dir.glob("*.v"))
    for p in sorted(utils_dir.glob("*.v")):
        if p.name not in ("full_handshake_tx.v", "full_handshake_rx.v"):
            files.append(p)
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
    env = os.environ.copy()
    env["PATH"] = f"{IVL_DIR};{env.get('PATH', '')}"

    vvp_path = run_dir / f"{stem}_{core_name}.vvp"
    compile_cmd = [
        IVL_DIR / "iverilog.exe",
        "-g2012",
        "-I", rtl_root / "core",
        "-I", rtl_root / "utils",
    ]
    if sehtag_core:
        compile_cmd.append("-DSEHTAG_CORE")
    compile_cmd.extend(["-o", vvp_path, HERE / "tb_heap_pool.sv", *_rtl_core_files(rtl_root)])
    run_cmd(compile_cmd, run_dir, f"compile_{stem}_{core_name}.log", env=env)

    vvp_cmd = [
        IVL_DIR / "vvp.exe",
        vvp_path,
        f"+mode={spec['mode']}",
        f"+park={labels['park']:x}",
    ]
    if image_key == "unprot":
        vvp_cmd.extend([
            f"+trap={labels['trap_probe']:x}",
            f"+tnorm={labels['target_normal']:x}",
            f"+thij={labels['target_hijacked']:x}",
        ])
    elif image_key == "def_oob":
        vvp_cmd.extend([
            f"+tnorm={labels['target_normal']:x}",
            f"+thij={labels['target_hijacked']:x}",
        ])
    else:
        vvp_cmd.append(f"+sfree={labels['safe_pool_free']:x}")

    sim_out = run_cmd(vvp_cmd, run_dir, f"sim_{stem}_{core_name}.log", env=env).replace("\r\n", "\n")

    words = []
    for idx in range(spec["mailbox_words"]):
        m = re.search(rf"^MAILBOX\[{idx:02d}\]=0x([0-9a-fA-F]{{8}})$", sim_out, re.M)
        if not m:
            raise RuntimeError(f"Missing MAILBOX[{idx:02d}] in {image_key}/{core_name} output")
        words.append(int(m.group(1), 16))
    m_pc = re.search(r"^FINAL_PC=0x([0-9a-fA-F]{8})$", sim_out, re.M)
    m_ra = re.search(r"^FINAL_RA=0x([0-9a-fA-F]{8})$", sim_out, re.M)
    m_hits = re.search(r"^PARK_HITS=(\d+)$", sim_out, re.M)
    if not (m_pc and m_ra and m_hits):
        raise RuntimeError(f"Missing FINAL_PC/FINAL_RA/PARK_HITS in {image_key}/{core_name}")

    analysis = analyze_mailbox_words(image_key, words, labels, evidence_layer=f"rtl_{core_name}")
    analysis["final_pc"] = f"0x{int(m_pc.group(1), 16):08X}"
    analysis["final_ra"] = f"0x{int(m_ra.group(1), 16):08X}"
    analysis["ra_equals_park"] = (int(m_ra.group(1), 16) == labels["park"])
    analysis["park_hits_per_100_cycles"] = int(m_hits.group(1))
    analysis["rtl_root"] = str(rtl_root)
    if not analysis["passed"] or not analysis["ra_equals_park"]:
        raise RuntimeError(f"RTL simulation failed checks for {image_key}/{core_name}: {analysis['checks']}")
    return analysis


def build() -> Path:
    """Gate 1 strictly offline build + 8-ironclad-rules static audit + 6x dual-reference RTL sims."""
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

        page = raw_bin.ljust(PAGE_SIZE, b"\xff")
        (run_dir / spec["candidate_name"]).write_bytes(page)
        write_json(run_dir / f"sim_{stem}_tinyriscv_master_analysis.json", sim_tiny)
        write_json(run_dir / f"sim_{stem}_repo_fanglongrui_analysis.json", sim_sehtag)
        rtl_results["tinyriscv_master"][image_key] = sim_tiny
        rtl_results["repo_fanglongrui"][image_key] = sim_sehtag

        images_manifest[image_key] = {
            "board_candidate": True,
            "stem": stem,
            "source": spec["source"],
            "candidate_name": spec["candidate_name"],
            "code_bytes": len(raw_bin),
            "instruction_count": static["instruction_count"],
            "page_bytes": len(page),
            "page_sha256": digest(page),
            "binary_sha256": digest(raw_bin),
            "source_sha256": file_hash(src_path),
            "forbidden_subword_count": static["forbidden_subword_count"],
            "tp_usage_count": static["tp_usage_count"],
            "forbidden_non_ra_jr": static["forbidden_non_ra_jr"],
            "allowed_indirect_jalr_ra_calls": static["allowed_indirect_jalr_ra_calls"],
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

    combined_tiny = compute_item3_metrics(
        rtl_results["tinyriscv_master"]["unprot"],
        rtl_results["tinyriscv_master"]["def_oob"],
        rtl_results["tinyriscv_master"]["def_lifecycle"],
        evidence_layer="rtl_tinyriscv_master",
    )
    combined_sehtag = compute_item3_metrics(
        rtl_results["repo_fanglongrui"]["unprot"],
        rtl_results["repo_fanglongrui"]["def_oob"],
        rtl_results["repo_fanglongrui"]["def_lifecycle"],
        evidence_layer="rtl_repo_fanglongrui",
    )
    write_json(
        run_dir / "rtl_combined_metrics.json",
        {"tinyriscv_master": combined_tiny, "repo_fanglongrui": combined_sehtag},
    )

    manifest = {
        "item": "CY63300_item3_heap_uaf_double_free",
        "layout_strategy": "triple_single_page_silicon (3 x exact 512 B: heap_pool_unprot.S + heap_pool_sw_def_oob.S + heap_pool_sw_def_lifecycle.S)",
        "scope": "gate1_offline_only; 6x dual-RTL sims verified; all 8 silicon ironclad rules statically enforced; 0 hardware calls",
        "testbench_sha256": file_hash(HERE / "tb_heap_pool.sv"),
        "runner_sha256": file_hash(HERE / "run_board.py"),
        "cycle_csr": "cycle (0xC00)",
        "rtl_tinyriscv_master": str(TINYRISCV_RTL),
        "rtl_repo_fanglongrui": str(SEHTAG_RTL),
        "rtl_repo_fanglongrui_commit": sehtag_commit,
        "repo_fanglongrui_default_hw_heap_lifecycle_trap_observed": False,
        "simulation": "PASS",
        "images": images_manifest,
    }
    claim_json(run_dir / "manifest.json", manifest)

    for k in ALL_TARGETS:
        im = images_manifest[k]
        print(
            f"PASS_OFFLINE [{k}:{im['stem']}] {im['code_bytes']} B ({im['instruction_count']} insts), "
            f"page_SHA256={im['page_sha256']}, ra==park={im['dual_rtl_ra_equals_park']}",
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
    if image_key not in IMAGE_SPECS:
        raise RuntimeError(f"Unknown image key: {image_key}")
    build_dir = build_dir.resolve()
    if build_dir.parent != (HERE / "builds").resolve():
        raise RuntimeError("Use a reviewed build under this experiment's builds/ directory")
    manifest = json.loads((build_dir / "manifest.json").read_text(encoding="utf-8"))
    im = manifest["images"][image_key]
    spec = IMAGE_SPECS[image_key]
    page = (build_dir / spec["candidate_name"]).read_bytes()
    if (
        manifest.get("simulation") != "PASS"
        or im.get("page_sha256") != digest(page)
        or im.get("source_sha256") != file_hash(HERE / spec["source"])
        or manifest.get("testbench_sha256") != file_hash(HERE / "tb_heap_pool.sv")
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
    mb_bytes = spec["mailbox_words"] * 4
    require_probe_idle()
    if debug_process_running():
        raise RuntimeError("Stop other debug clients before sampling the target mailbox")
    if not (run / "program_verified.json").is_file() or not (run / "restore_pending.json").is_file():
        raise RuntimeError(f"No verified unrestored item3/{image_key} image in this run")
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
    run_unprot: Path,
    run_def_oob: Path,
    run_def_lifecycle: Path,
    out_json: Path,
    *,
    evidence_layer: str = "cy63300_silicon_cold_boot",
) -> dict:
    u_res = json.loads((run_unprot / "cold" / "result.json").read_text(encoding="utf-8"))
    o_res = json.loads((run_def_oob / "cold" / "result.json").read_text(encoding="utf-8"))
    l_res = json.loads((run_def_lifecycle / "cold" / "result.json").read_text(encoding="utf-8"))
    merged = compute_item3_metrics(u_res, o_res, l_res, evidence_layer=evidence_layer)
    write_json(out_json, merged)
    return merged


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="CY63300 Item 3 (Heap Overflow / UAF / Double Free) runner")
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("build")

    for act in ("preflight", "program", "cold", "restore"):
        p = sub.add_parser(act)
        p.add_argument("image", choices=ALL_TARGETS)
        p.add_argument("build_dir", type=Path)
        if act != "preflight":
            p.add_argument("run", type=Path)
        p.add_argument(
            "--authorize-gate2",
            action="store_true",
            help="Explicit Gate 2 authorization flag (required to permit hardware access).",
        )

    pm = sub.add_parser("merge")
    pm.add_argument("run_unprot", type=Path)
    pm.add_argument("run_def_oob", type=Path)
    pm.add_argument("run_def_lifecycle", type=Path)
    pm.add_argument("out_json", type=Path)

    args = parser.parse_args(argv)
    if args.action == "build":
        build()
        return
    if args.action == "merge":
        merged = merge_runs(args.run_unprot, args.run_def_oob, args.run_def_lifecycle, args.out_json)
        print(json.dumps(merged, indent=2), flush=True)
        return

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
