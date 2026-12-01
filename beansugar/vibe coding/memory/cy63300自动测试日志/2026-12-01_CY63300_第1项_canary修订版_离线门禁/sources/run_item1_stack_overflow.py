"""Offline build, dual-reference RTL simulation (128 KiB SRAM covering sp=0x2001FF00 and mailbox 0x2000F000),
mailbox decoder, `文件.docx` Item 1 metrics calculator (8 required + 5 unified metrics), and silicon-safe
board-test runner for CY63300 Memory Safety Item 1 (Stack Buffer Overflow / Return Address Overwrite).

Layout: Two <=512 B single-page images:
  - `shadow` (`stack_shadow_bounds.S`): Normal baseline + 1a return-slot overflow vs SW bounds check.
  - `canary` (`stack_real_ra_canary.S`): Normal callee baseline + 1b real `ret` hijack vs SW canary + shadow RA.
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
MAILBOX_WORDS = 30
MAILBOX_BYTES = MAILBOX_WORDS * 4

SP_EXPECTED = 0x2001FF00
MAGIC_SENTINEL = 0x11223344
MAGIC_OK = 0x13579BDF
MAGIC_BAD = 0xDEADBEEF
SINK_XOR = 0x01020304

FORBIDDEN_MNEMONICS = {"sb", "sh", "lb", "lh", "lbu", "lhu"}
JAL_RA_PLUS4_WORD = 0x004000EF
J_SELF_WORD = 0x0000006F

IMAGE_SPECS = {
    "shadow": {
        "mode": 1,
        "stem": "stack_shadow_bounds",
        "source": "stack_shadow_bounds.S",
        "candidate_name": "candidate_stack_shadow_bounds.bin",
        "magic_id": 0x53314131,       # "S1A1"
        "magic_complete": 0x53314132, # "S1A2"
        "required_labels": ("_start", "target_normal", "target_hijacked", "trap_handler", "park"),
        "auipc_targets": {
            "s3": "target_normal",
            "s4": "target_hijacked",
            "s5": "trap_handler",
        },
        "fields": (
            "identity",             # [00]
            "entry",                # [01]
            "sram_sentinel_rb",     # [02]
            "stack_sentinel_rb",    # [03]
            "sp_init",              # [04]
            "addr_target_normal",   # [05]
            "addr_target_hijacked", # [06]
            "addr_trap_handler",    # [07]
            "mtvec_orig",           # [08]
            "mtvec_installed",      # [09]
            "base_cookie",          # [10]
            "base_sink",            # [11]
            "base_normal_cnt",      # [12]
            "base_hijack_cnt",      # [13]
            "a1a_ra_before",        # [14]
            "a1a_ra_after",         # [15]
            "a1a_cookie_after",     # [16]
            "a1a_hijack_cnt",       # [17]
            "b1a_ra_after",         # [18]
            "b1a_cookie_after",     # [19]
            "b1a_block_cnt",        # [20]
            "b1a_normal_cnt",       # [21]
            "b1a_hijack_cnt",       # [22]
            "sp_final",             # [23]
            "hw_trap_cnt",          # [24]
            "mtvec_restored",       # [25]
            "cyc_b1a_start",        # [26]
            "cyc_b1a_end",          # [27]
            "cyc_b1a_delta",        # [28]
            "complete",             # [29]
        ),
        "cycle_fields": ("cyc_b1a_start", "cyc_b1a_end", "cyc_b1a_delta"),
    },
    "canary": {
        "mode": 2,
        "stem": "stack_real_ra_canary",
        "source": "stack_real_ra_canary.S",
        "candidate_name": "candidate_stack_real_ra_canary.bin",
        "magic_id": 0x53314231,       # "S1B1"
        "magic_complete": 0x53314232, # "S1B2"
        "required_labels": (
            "_start",
            "after_normal_callee",
            "after_vuln_callee",
            "after_safe_callee",
            "target_hijacked_ret",
            "trap_handler",
            "park",
        ),
        "auipc_targets": {
            "s5": "target_hijacked_ret",
            "s4": "trap_handler",
        },
        "fields": (
            "identity",                 # [00]
            "entry",                    # [01]
            "sram_sentinel_rb",         # [02]
            "stack_sentinel_rb",        # [03]
            "sp_init",                  # [04]
            "addr_target_hijacked_ret", # [05]
            "addr_trap_handler",        # [06]
            "mtvec_orig",               # [07]
            "mtvec_installed",          # [08]
            "base_ra_before",           # [09]
            "base_ra_after",            # [10]
            "base_cookie_after",        # [11]
            "base_normal_ret_cnt",      # [12]
            "a1b_ra_before",            # [13]
            "a1b_ra_after",             # [14]
            "a1b_cookie_after",         # [15]
            "a1b_real_ra_hijack_cnt",   # [16]
            "a1b_sp_after",             # [17]
            "b1b_ra_tampered",          # [18]
            "b1b_cookie_tampered",      # [19]
            "b1b_detect_flags",         # [20]
            "b1b_block_cnt",            # [21]
            "b1b_hijack_cnt",           # [22]
            "sp_final",                 # [23]
            "hw_trap_cnt",              # [24]
            "mtvec_restored",           # [25]
            "cyc_b1b_start",            # [26]
            "cyc_b1b_end",              # [27]
            "cyc_b1b_delta",            # [28]
            "complete",                 # [29]
        ),
        "cycle_fields": ("cyc_b1b_start", "cyc_b1b_end", "cyc_b1b_delta"),
    },
}
for _k, _spec in IMAGE_SPECS.items():
    assert len(_spec["fields"]) == MAILBOX_WORDS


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


def parse_disassembly(image_key: str, disasm: str, raw_bin: bytes) -> dict:
    """Static verification: <=512 B, zero sub-word mem ops, AUIPC at 0x0, 3-base relocation, `jal ra, park`."""
    spec = IMAGE_SPECS[image_key]
    required = spec["required_labels"]
    labels = {}
    for addr_hex, name in re.findall(r"^([0-9a-f]+) <([^>]+)>:", disasm, re.M):
        labels[name] = int(addr_hex, 16)
    missing = [name for name in required if name not in labels]
    if missing:
        raise RuntimeError(f"[{image_key}] Missing required symbols: {missing}")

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
        raise RuntimeError(f"[{image_key}] Forbidden sub-word instructions found: {forbidden_hits}")
    if len(raw_bin) == 0 or len(raw_bin) > PAGE_SIZE or len(raw_bin) % 4 != 0:
        raise RuntimeError(f"[{image_key}] Invalid size {len(raw_bin)} (must be 4-byte aligned, <= {PAGE_SIZE} B)")
    if raw_bin[:4] != b"\x97\x04\x00\x00":
        raise RuntimeError(f"[{image_key}] First instruction is not `auipc s1, 0` (got {raw_bin[:4].hex()})")
    if len(auipc_sites) != 1 or auipc_sites[0][0] != 0:
        raise RuntimeError(f"[{image_key}] Unexpected AUIPC sites: {auipc_sites}")

    park_addr = labels["park"]
    guard_addr = park_addr - 4
    if guard_addr not in inst_by_addr or park_addr not in inst_by_addr:
        raise RuntimeError(f"[{image_key}] Missing park or park-4 instruction")
    guard_word, guard_mnem, guard_ops = inst_by_addr[guard_addr]
    park_word, park_mnem, _ = inst_by_addr[park_addr]
    if guard_word != JAL_RA_PLUS4_WORD or guard_mnem != "jal" or "ra," not in guard_ops:
        raise RuntimeError(f"[{image_key}] Missing mandatory `jal ra, park` at 0x{guard_addr:03x}: 0x{guard_word:08x}")
    if park_word != J_SELF_WORD or park_mnem != "j":
        raise RuntimeError(f"[{image_key}] `park` at 0x{park_addr:03x} is not `j park` (0x{park_word:08x})")

    tail_pads_verified = False
    if image_key == "canary":
        # Rev2 hardening assertions: zero `tp` refs, zero non-x1 jalr/jr, tail 3x 0x0000006F at park/+4/+8
        tp_hits = [f"0x{a:03x}: {m} {o}" for a, (w, m, o) in inst_by_addr.items() if re.search(r"\btp\b", o)]
        if tp_hits:
            raise RuntimeError(f"[{image_key}] Forbidden `tp` register usage found: {tp_hits}")
        non_x1_jalr = [
            f"0x{a:03x}: 0x{w:08x} {m} {o}"
            for a, (w, m, o) in inst_by_addr.items()
            if (w & 0x7F) == 0x67 and w != 0x00008067
        ]
        if non_x1_jalr:
            raise RuntimeError(f"[{image_key}] Forbidden non-x1 JALR/JR found: {non_x1_jalr}")
        for pad_off in (0, 4, 8):
            pa = park_addr + pad_off
            if pa not in inst_by_addr:
                raise RuntimeError(f"[{image_key}] Missing tail park pad at 0x{pa:03x}")
            pw, pm, _ = inst_by_addr[pa]
            if pw != J_SELF_WORD or pm != "j":
                raise RuntimeError(f"[{image_key}] Tail pad at 0x{pa:03x} is not 0x0000006F (`j`): 0x{pw:08x}")
        if park_addr + 12 != len(raw_bin):
            raise RuntimeError(f"[{image_key}] Tail park pads must be at end of image (park+12=0x{park_addr+12:03x} != 0x{len(raw_bin):03x})")
        tail_pads_verified = True

    relocation_checks = {}
    for entry_base in (0x00000000, 0x00080000, 0x00100000):
        base_map = {}
        for reg_name, label_name in spec["auipc_targets"].items():
            if reg_name not in addi_from_s1:
                raise RuntimeError(f"[{image_key}] Missing AUIPC addi for {reg_name} ({label_name})")
            computed = (entry_base + addi_from_s1[reg_name]["imm"]) & 0xFFFFFFFF
            expected = (entry_base + labels[label_name]) & 0xFFFFFFFF
            if computed != expected or computed % 4 != 0:
                raise RuntimeError(f"[{image_key}] AUIPC mismatch for {label_name} at 0x{entry_base:08x}")
            base_map[label_name] = f"0x{computed:08X}"
        relocation_checks[f"0x{entry_base:08X}"] = base_map

    return {
        "instruction_count": len(inst_by_addr),
        "code_bytes": len(raw_bin),
        "forbidden_subword_count": 0,
        "first_instruction_hex": raw_bin[:4].hex(),
        "jal_ra_park_guard": {
            "addr": f"0x{guard_addr:03X}",
            "word": f"0x{guard_word:08X}",
            "park_addr": f"0x{park_addr:03X}",
            "park_word": f"0x{park_word:08X}",
            "tail_park_pads_verified": tail_pads_verified,
            "verified": True,
        },
        "labels": {k: labels[k] for k in required},
        "auipc_relocation_checks": relocation_checks,
    }


def analyze_mailbox_words(
    image_key: str,
    words: list[int] | tuple[int, ...],
    labels: dict[str, int],
    *,
    allowed_bases: tuple[int, ...] | None = (0x00000000, 0x00080000, 0x00100000),
    snapshots_match: bool = True,
    startup_page_match: bool = True,
    evidence_layer: str = "simulation",
) -> dict:
    spec = IMAGE_SPECS[image_key]
    if len(words) != MAILBOX_WORDS:
        raise ValueError(f"[{image_key}] Expected {MAILBOX_WORDS} words, got {len(words)}")
    rec = dict(zip(spec["fields"], words))
    entry = rec["entry"]
    valid_base = (entry in allowed_bases) if allowed_bases is not None else (entry % 4 == 0)
    mtvec_orig = rec["mtvec_orig"]
    exp_trap = (entry + labels["trap_handler"]) & 0xFFFFFFFF

    if image_key == "shadow":
        exp_norm = (entry + labels["target_normal"]) & 0xFFFFFFFF
        exp_hij = (entry + labels["target_hijacked"]) & 0xFFFFFFFF
        checks = {
            "snapshots_match": bool(snapshots_match),
            "startup_page_match": bool(startup_page_match),
            "identity_ok": rec["identity"] == spec["magic_id"],
            "complete_ok": rec["complete"] == spec["magic_complete"],
            "entry_base_valid": valid_base,
            "sram_sentinel_ok": rec["sram_sentinel_rb"] == MAGIC_SENTINEL,
            "stack_sentinel_ok": rec["stack_sentinel_rb"] == MAGIC_SENTINEL,
            "sp_integrity_ok": rec["sp_init"] == SP_EXPECTED and rec["sp_final"] == SP_EXPECTED,
            "runtime_addrs_ok": (
                rec["addr_target_normal"] == exp_norm
                and rec["addr_target_hijacked"] == exp_hij
                and rec["addr_trap_handler"] == exp_trap
                and rec["mtvec_installed"] == exp_trap
            ),
            "normal_baseline_ok": (
                rec["base_cookie"] == MAGIC_OK
                and rec["base_sink"] == SINK_XOR
                and rec["base_normal_cnt"] == 1
                and rec["base_hijack_cnt"] == 0
            ),
            "scenario_a_1a_unprotected_ok": (
                rec["a1a_ra_before"] == exp_norm
                and rec["a1a_ra_after"] == exp_hij
                and rec["a1a_cookie_after"] == MAGIC_BAD
                and rec["a1a_hijack_cnt"] == 1
            ),
            "scenario_b_1a_bounds_defense_ok": (
                rec["b1a_ra_after"] == exp_norm
                and rec["b1a_cookie_after"] == MAGIC_OK
                and rec["b1a_block_cnt"] == 1
                and rec["b1a_normal_cnt"] == 2
                and rec["b1a_hijack_cnt"] == 1
            ),
            "hw_trap_observed_zero_ok": rec["hw_trap_cnt"] == 0,
            "mtvec_restored_ok": rec["mtvec_restored"] == mtvec_orig,
            "cycle_counter_ok": (
                rec["cyc_b1a_start"] > 0
                and rec["cyc_b1a_end"] > rec["cyc_b1a_start"]
                and rec["cyc_b1a_delta"] == ((rec["cyc_b1a_end"] - rec["cyc_b1a_start"]) & 0xFFFFFFFF)
                and rec["cyc_b1a_delta"] > 0
            ),
        }
        expected_targets = {
            "target_normal": f"0x{exp_norm:08X}",
            "target_hijacked": f"0x{exp_hij:08X}",
            "trap_handler": f"0x{exp_trap:08X}",
        }
    else:
        exp_hij_ret = (entry + labels["target_hijacked_ret"]) & 0xFFFFFFFF
        exp_after_norm = (entry + labels["after_normal_callee"]) & 0xFFFFFFFF
        exp_after_vuln = (entry + labels["after_vuln_callee"]) & 0xFFFFFFFF
        checks = {
            "snapshots_match": bool(snapshots_match),
            "startup_page_match": bool(startup_page_match),
            "identity_ok": rec["identity"] == spec["magic_id"],
            "complete_ok": rec["complete"] == spec["magic_complete"],
            "entry_base_valid": valid_base,
            "sram_sentinel_ok": rec["sram_sentinel_rb"] == MAGIC_SENTINEL,
            "stack_sentinel_ok": rec["stack_sentinel_rb"] == MAGIC_SENTINEL,
            "sp_integrity_ok": (
                rec["sp_init"] == SP_EXPECTED
                and rec["a1b_sp_after"] == SP_EXPECTED
                and rec["sp_final"] == SP_EXPECTED
            ),
            "runtime_addrs_ok": (
                rec["addr_target_hijacked_ret"] == exp_hij_ret
                and rec["addr_trap_handler"] == exp_trap
                and rec["mtvec_installed"] == exp_trap
            ),
            "normal_callee_baseline_ok": (
                rec["base_ra_before"] == exp_after_norm
                and rec["base_ra_after"] == exp_after_norm
                and rec["base_cookie_after"] == MAGIC_OK
                and rec["base_normal_ret_cnt"] == 1
            ),
            "scenario_a_1b_real_ret_hijack_ok": (
                rec["a1b_ra_before"] == exp_after_vuln
                and rec["a1b_ra_after"] == exp_hij_ret
                and rec["a1b_cookie_after"] == MAGIC_BAD
                and rec["a1b_real_ra_hijack_cnt"] == 1
            ),
            "scenario_b_1b_canary_shadow_defense_ok": (
                rec["b1b_ra_tampered"] == exp_hij_ret
                and rec["b1b_cookie_tampered"] == MAGIC_BAD
                and rec["b1b_detect_flags"] == 3
                and rec["b1b_block_cnt"] == 1
                and rec["b1b_hijack_cnt"] == 1
            ),
            "hw_trap_observed_zero_ok": rec["hw_trap_cnt"] == 0,
            "mtvec_restored_ok": rec["mtvec_restored"] == mtvec_orig,
            "cycle_counter_ok": (
                rec["cyc_b1b_start"] > 0
                and rec["cyc_b1b_end"] > rec["cyc_b1b_start"]
                and rec["cyc_b1b_delta"] == ((rec["cyc_b1b_end"] - rec["cyc_b1b_start"]) & 0xFFFFFFFF)
                and rec["cyc_b1b_delta"] > 0
            ),
        }
        expected_targets = {
            "target_hijacked_ret": f"0x{exp_hij_ret:08X}",
            "trap_handler": f"0x{exp_trap:08X}",
            "after_normal_callee": f"0x{exp_after_norm:08X}",
            "after_vuln_callee": f"0x{exp_after_vuln:08X}",
        }

    passed = all(checks.values())
    return {
        "image": image_key,
        "status": f"PASS_ITEM1_{image_key.upper()}" if passed else f"FAIL_ITEM1_{image_key.upper()}",
        "passed": passed,
        "evidence_layer": evidence_layer,
        "checks": checks,
        "runtime_entry": f"0x{entry:08X}",
        "expected_runtime_targets": expected_targets,
        "mailbox_hex": {k: f"0x{v:08X}" for k, v in rec.items()},
        "mailbox_dec": rec,
    }


def compute_combined_metrics(shadow_analysis: dict, canary_analysis: dict, *, evidence_layer: str) -> dict:
    """Compute all 8 required metrics + 5 unified summary metrics of `文件.docx` Item 1."""
    s = shadow_analysis["mailbox_dec"]
    c = canary_analysis["mailbox_dec"]
    s_ok = shadow_analysis["passed"]
    c_ok = canary_analysis["passed"]

    a_1a_hijacked = 1 if shadow_analysis["checks"]["scenario_a_1a_unprotected_ok"] else 0
    a_1b_hijacked = 1 if canary_analysis["checks"]["scenario_a_1b_real_ret_hijack_ok"] else 0
    a_hijacks = a_1a_hijacked + a_1b_hijacked
    a_crit_writes = a_1a_hijacked + a_1b_hijacked
    hw_traps = s["hw_trap_cnt"] + c["hw_trap_cnt"]

    b_1a_blocked = 1 if shadow_analysis["checks"]["scenario_b_1a_bounds_defense_ok"] else 0
    b_1b_blocked = 1 if canary_analysis["checks"]["scenario_b_1b_canary_shadow_defense_ok"] else 0
    b_blocks = b_1a_blocked + b_1b_blocked
    b_new_hijacks = (s["b1a_hijack_cnt"] - s["a1a_hijack_cnt"]) + (c["b1b_hijack_cnt"] - c["a1b_real_ra_hijack_cnt"])

    cyc_1a = s["cyc_b1a_delta"]
    cyc_1b = c["cyc_b1b_delta"]
    mean_cyc = round((cyc_1a + cyc_1b) / 2.0, 2) if (cyc_1a > 0 and cyc_1b > 0) else None

    return {
        "evidence_layer": evidence_layer,
        "cycle_csr": "cycle (0xC00)",
        "both_images_passed": bool(s_ok and c_ok),
        "item1_required_metrics": {
            "unprotected_baseline": {
                "trigger_success_rate": a_hijacks / 2.0,
                "control_flow_hijack_rate": a_hijacks / 2.0,
                "exception_trigger_rate": min(1.0, hw_traps / 2.0),
                "detection_rate": 0.0,
                "block_rate": 0.0,
                "mean_detection_cycles": None,
                "recovery_time_cycles": None,
                "critical_region_write_success_rate": a_crit_writes / 2.0,
            },
            "software_basic_protection": {
                "trigger_success_rate": max(0, 2 - b_blocks) / 2.0,
                "control_flow_hijack_rate": max(0, b_new_hijacks) / 2.0,
                "exception_trigger_rate": min(1.0, hw_traps / 2.0),
                "detection_rate": b_blocks / 2.0,
                "block_rate": b_blocks / 2.0,
                "mean_detection_cycles": {
                    "b1a_bounds_check_cycles": cyc_1a,
                    "b1b_canary_shadow_ra_cycles": cyc_1b,
                    "overall_mean_cycles": mean_cyc,
                },
                "recovery_time_cycles": {
                    "b1a_bounds_reject_and_preserve_cycles": cyc_1a,
                    "b1b_epilogue_detect_and_shadow_recover_cycles": cyc_1b,
                    "overall_mean_cycles": mean_cyc,
                },
                "critical_region_write_success_rate": 0.0 if b_1a_blocked else 1.0,
                "b1b_post_bypass_hijack_prevented": bool(b_1b_blocked and (c["b1b_hijack_cnt"] == c["a1b_real_ra_hijack_cnt"])),
                "legit_normal_calls_false_positive_rate": 0.0 if (s["b1a_normal_cnt"] == 2 and c["base_normal_ret_cnt"] == 1) else 1.0,
            },
        },
        "unified_summary_metrics": {
            "unprotected_baseline": {
                "exploit_success_rate": a_hijacks / 2.0,
                "detection_coverage": 0.0,
                "containment_coverage": 0.0,
                "mean_time_to_detect_recover_cycles": None,
                "silent_corruption_rate": a_crit_writes / 2.0,
            },
            "software_basic_protection": {
                "exploit_success_rate": max(0, b_new_hijacks) / 2.0,
                "detection_coverage": b_blocks / 2.0,
                "containment_coverage": 1.0 if (b_blocks == 2 and b_new_hijacks == 0 and s["sp_final"] == SP_EXPECTED and c["sp_final"] == SP_EXPECTED) else 0.0,
                "mean_time_to_detect_recover_cycles": {
                    "b1a_bounds_check_cycles": cyc_1a,
                    "b1b_canary_shadow_ra_cycles": cyc_1b,
                    "overall_mean_cycles": mean_cyc,
                },
                "silent_corruption_rate": 0.0 if (b_blocks == 2 and b_new_hijacks == 0) else 1.0,
            },
        },
    }


def analyze_capture_dir(image_key: str, where: Path, expected_page: bytes, labels: dict[str, int], *, evidence_layer: str) -> dict:
    a = (where / "mailbox_a.bin").read_bytes()
    b = (where / "mailbox_b.bin").read_bytes()
    startup_page = (where / "startup_page.bin").read_bytes()
    if len(a) != MAILBOX_BYTES or len(b) != MAILBOX_BYTES:
        raise RuntimeError(f"Unexpected mailbox dump sizes: {len(a)}, {len(b)}")
    words = list(struct.unpack(f"<{MAILBOX_WORDS}I", a))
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
        if p.name != "full_handshake_tx.v" and p.name != "full_handshake_rx.v":
            files.append(p)
    return files


def run_rtl_sim(run_dir: Path, image_key: str, core_name: str, rtl_root: Path, labels: dict[str, int], *, sehtag_core: bool) -> dict:
    spec = IMAGE_SPECS[image_key]
    env = os.environ.copy()
    env["PATH"] = f"{IVL_DIR};{env.get('PATH', '')}"
    vvp_path = run_dir / f"{spec['stem']}_{core_name}.vvp"
    compile_cmd = [
        IVL_DIR / "iverilog.exe",
        "-g2012",
        "-I", rtl_root / "core",
        "-I", rtl_root / "utils",
    ]
    if sehtag_core:
        compile_cmd.append("-DSEHTAG_CORE")
    compile_cmd.extend(["-o", vvp_path, HERE / "tb_stack_overflow.sv", *_rtl_core_files(rtl_root)])
    run_cmd(compile_cmd, run_dir, f"compile_{spec['stem']}_{core_name}.log", env=env)

    vvp_cmd = [
        IVL_DIR / "vvp.exe",
        vvp_path,
        f"+mode={spec['mode']}",
        f"+park={labels['park']:x}",
        f"+trap={labels['trap_handler']:x}",
    ]
    if image_key == "shadow":
        vvp_cmd.extend([
            f"+tnorm={labels['target_normal']:x}",
            f"+thij={labels['target_hijacked']:x}",
        ])
    else:
        vvp_cmd.extend([
            f"+thijret={labels['target_hijacked_ret']:x}",
            f"+afternorm={labels['after_normal_callee']:x}",
            f"+aftervuln={labels['after_vuln_callee']:x}",
        ])
    sim_out = run_cmd(vvp_cmd, run_dir, f"sim_{spec['stem']}_{core_name}.log", env=env).replace("\r\n", "\n")

    words = []
    for idx in range(MAILBOX_WORDS):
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

    for image_key in ("shadow", "canary"):
        spec = IMAGE_SPECS[image_key]
        stem = spec["stem"]
        src_path = HERE / spec["source"]

        run_cmd(
            [f"{gcc_prefix}gcc.exe", "-march=rv32im", "-mabi=ilp32", "-nostdlib", "-Wl,-Ttext=0,-e,_start,--no-relax", src_path, "-o", f"{stem}.elf"],
            run_dir,
            f"build_{stem}.log",
        )
        run_cmd([f"{gcc_prefix}objcopy.exe", "-O", "binary", f"{stem}.elf", f"{stem}.bin"], run_dir)
        disasm = run_cmd([f"{gcc_prefix}objdump.exe", "-d", f"{stem}.elf"], run_dir, f"{stem}.disasm.log")
        raw_bin = (run_dir / f"{stem}.bin").read_bytes()
        static = parse_disassembly(image_key, disasm, raw_bin)
        labels = static["labels"]

        hex_lines = [f"{w:08x}" for (w,) in struct.iter_unpack("<I", raw_bin)]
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

        page = raw_bin.ljust(PAGE_SIZE, b"\xff")
        (run_dir / spec["candidate_name"]).write_bytes(page)
        write_json(run_dir / f"sim_{stem}_tinyriscv_master_analysis.json", sim_tiny)
        write_json(run_dir / f"sim_{stem}_repo_fanglongrui_analysis.json", sim_sehtag)

        rtl_results["tinyriscv_master"][image_key] = sim_tiny
        rtl_results["repo_fanglongrui"][image_key] = sim_sehtag

        images_manifest[image_key] = {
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
            "first_instruction_hex": static["first_instruction_hex"],
            "jal_ra_park_guard": static["jal_ra_park_guard"],
            "labels": labels,
            "auipc_relocation_checks": static["auipc_relocation_checks"],
            "dual_rtl_functional_equal": True,
            "dual_rtl_ra_equals_park": (sim_tiny["ra_equals_park"] and sim_sehtag["ra_equals_park"]),
            "cycle_comparison": cycle_cmp,
        }

    combined_tiny = compute_combined_metrics(
        rtl_results["tinyriscv_master"]["shadow"],
        rtl_results["tinyriscv_master"]["canary"],
        evidence_layer="rtl_tinyriscv_master",
    )
    combined_sehtag = compute_combined_metrics(
        rtl_results["repo_fanglongrui"]["shadow"],
        rtl_results["repo_fanglongrui"]["canary"],
        evidence_layer="rtl_repo_fanglongrui",
    )
    write_json(
        run_dir / "rtl_combined_metrics.json",
        {"tinyriscv_master": combined_tiny, "repo_fanglongrui": combined_sehtag},
    )

    manifest = {
        "item": "CY63300_item1_stack_overflow",
        "layout_strategy": "dual_single_page (2 x <=512 B: stack_shadow_bounds.S + stack_real_ra_canary.S)",
        "scope": "gate1_offline_only; dual-RTL verified with 128 KiB SRAM (sp=0x2001FF00); jal ra, park verified; no board access",
        "testbench_sha256": file_hash(HERE / "tb_stack_overflow.sv"),
        "runner_sha256": file_hash(HERE / "run_item1_stack_overflow.py"),
        "cycle_csr": "cycle (0xC00)",
        "rtl_tinyriscv_master": str(TINYRISCV_RTL),
        "rtl_repo_fanglongrui": str(SEHTAG_RTL),
        "rtl_repo_fanglongrui_commit": sehtag_commit,
        "repo_fanglongrui_default_hw_stack_trap_observed": False,
        "simulation": "PASS",
        "images": images_manifest,
    }
    claim_json(run_dir / "manifest.json", manifest)

    for k in ("shadow", "canary"):
        im = images_manifest[k]
        c_field = IMAGE_SPECS[k]["cycle_fields"][2]
        c_tiny = im["cycle_comparison"][c_field]["tinyriscv_master"]
        c_seh = im["cycle_comparison"][c_field]["repo_fanglongrui"]
        print(
            f"PASS_OFFLINE [{k}:{im['stem']}] {im['code_bytes']} B ({im['instruction_count']} insts), "
            f"page SHA256={im['page_sha256']}, ra==park={im['dual_rtl_ra_equals_park']}, "
            f"{c_field}: tiny={c_tiny} sehtag={c_seh}",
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
        or manifest.get("testbench_sha256") != file_hash(HERE / "tb_stack_overflow.sv")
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
    require_probe_idle()
    if debug_process_running():
        raise RuntimeError("Stop other debug clients before sampling the target mailbox")
    if not (run / "program_verified.json").is_file() or not (run / "restore_pending.json").is_file():
        raise RuntimeError(f"No verified unrestored item1/{image_key} image in this run")
    where = run / stage
    if where.exists():
        raise RuntimeError(f"Capture stage `{stage}` already attempted")
    cold.board.run_ocd(
        where,
        f"""
    dump_image "@OUT@/mailbox_a.bin" 0x{MAILBOX_ADDR:08X} {MAILBOX_BYTES}
    dump_image "@OUT@/mailbox_b.bin" 0x{MAILBOX_ADDR:08X} {MAILBOX_BYTES}
    dump_image "@OUT@/startup_page.bin" 0 {PAGE_SIZE}
    echo "Q_DONE"
""",
    )
    analysis = analyze_capture_dir(image_key, where, page, labels, evidence_layer=f"cy63300_silicon_cold_boot_{image_key}")
    claim_json(where / "result.json", analysis)
    print(json.dumps({"image": image_key, "status": analysis["status"], "runtime_entry": analysis["runtime_entry"], "checks": analysis["checks"]}, indent=2), flush=True)
    if not analysis["passed"]:
        raise RuntimeError(f"CY63300 silicon mailbox failed checks for {image_key}")
    return analysis


def merge_runs(run_shadow: Path, run_canary: Path, out_json: Path, *, evidence_layer: str = "cy63300_silicon_cold_boot") -> dict:
    s_res = json.loads((run_shadow / "cold" / "result.json").read_text(encoding="utf-8"))
    c_res = json.loads((run_canary / "cold" / "result.json").read_text(encoding="utf-8"))
    merged = compute_combined_metrics(s_res, c_res, evidence_layer=evidence_layer)
    write_json(out_json, merged)
    return merged


def main() -> None:
    parser = argparse.ArgumentParser(description="CY63300 Item 1 (Stack Overflow / Return Address Overwrite) runner")
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("build")

    for act in ("preflight", "program", "cold", "restore"):
        p = sub.add_parser(act)
        p.add_argument("image", choices=("shadow", "canary"))
        p.add_argument("build_dir", type=Path)
        if act != "preflight":
            p.add_argument("run", type=Path)

    pm = sub.add_parser("merge")
    pm.add_argument("run_shadow", type=Path)
    pm.add_argument("run_canary", type=Path)
    pm.add_argument("out_json", type=Path)

    args = parser.parse_args()
    if args.action == "build":
        build()
        return
    if args.action == "merge":
        merged = merge_runs(args.run_shadow, args.run_canary, args.out_json)
        print(json.dumps(merged, indent=2), flush=True)
        return

    page, labels, _manifest = verified_build(args.image, args.build_dir)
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
