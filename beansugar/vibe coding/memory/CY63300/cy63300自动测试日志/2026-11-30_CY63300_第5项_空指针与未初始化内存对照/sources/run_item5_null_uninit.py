"""Offline build, dual-reference RTL simulation (including offline-only RUN_DESTRUCTIVE=1 null write
evaluation on real rib+rom), mailbox decoder, `文件.docx` metrics calculator, and silicon-safe
board-test runner for CY63300 Memory Safety Item 5 (Null Pointer / Uninitialized Memory).

SAFETY INVARIANT:
  - Only the silicon-safe `null_uninit` image produces a 512 B `candidate_page.bin` and can be
    used by board actions (`preflight`, `program`, `cold`, `restore`).
  - `null_write_rtl_only` (`RUN_DESTRUCTIVE=1`: *0x0 = 0xA5A55A5A) is STRICTLY offline RTL only:
    it NEVER produces a `candidate_page.bin` and has NO board-flashing entry point.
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
MAILBOX_WORDS = 32
MAILBOX_BYTES = MAILBOX_WORDS * 4

MAGIC_ID = 0x4E553531       # "NU51"
MAGIC_COMPLETE = 0x4E553532 # "NU52"
MAGIC_SENTINEL = 0x11223344
KEY0_EXPECTED = 0xD3D2D1D0
KEY_SUM_EXPECTED = 0x67635F58
FIRST_INST_WORD = 0x00000497 # `auipc s1, 0` at 0x00000000
ERR_NULL_PTR = 0xE0000001
TEST_PATTERN = 0xA5A55A5A

FORBIDDEN_MNEMONICS = {"sb", "sh", "lb", "lh", "lbu", "lhu"}
JAL_RA_PLUS4_WORD = 0x004000EF
J_SELF_WORD = 0x0000006F

REQUIRED_LABELS = ("_start", "null_trap_handler", "park")
MAILBOX_FIELDS = (
    "identity",             # [00] 0x00
    "entry",                # [01] 0x04
    "sram_sentinel_rb",     # [02] 0x08
    "addr_trap_handler",    # [03] 0x0C
    "mtvec_orig",           # [04] 0x10
    "a5a_r1_auth",          # [05] 0x14
    "a5a_r1_key0",          # [06] 0x18
    "a5a_r1_sum",           # [07] 0x1C
    "a5a_r2_auth",          # [08] 0x20
    "a5a_r2_key0",          # [09] 0x24
    "a5a_r2_sum",           # [10] 0x28
    "b5a_clean_auth",       # [11] 0x2C
    "b5a_clean_key0",       # [12] 0x30
    "b5a_clean_sum",        # [13] 0x34
    "a5b_mtvec_installed",  # [14] 0x38
    "a5b_null_read_val",    # [15] 0x3C
    "a5b_trap_cnt",         # [16] 0x40
    "a5b_mcause",           # [17] 0x44
    "b5b_null_read_err",    # [18] 0x48
    "b5b_null_write_err",   # [19] 0x4C
    "b5b_null_block_cnt",   # [20] 0x50
    "b5b_valid_write_err",  # [21] 0x54
    "b5b_valid_read_err",   # [22] 0x58
    "b5b_valid_read_val",   # [23] 0x5C
    "mtvec_restored",       # [24] 0x60
    "cyc_b5a_start",        # [25] 0x64
    "cyc_b5a_end",          # [26] 0x68
    "cyc_b5a_delta",        # [27] 0x6C
    "cyc_b5b_start",        # [28] 0x70
    "cyc_b5b_end",          # [29] 0x74
    "cyc_b5b_delta",        # [30] 0x78
    "complete",             # [31] 0x7C
)
assert len(MAILBOX_FIELDS) == MAILBOX_WORDS
CYCLE_FIELDS = {"cyc_b5a_start", "cyc_b5a_end", "cyc_b5a_delta", "cyc_b5b_start", "cyc_b5b_end", "cyc_b5b_delta"}

NW_FIELDS = (
    "identity",
    "entry",
    "word0_before",
    "word0_after",
    "trap_cnt",
    "mcause",
    "mtvec_orig",
    "mtvec_restored",
    "addr_trap_handler",
    "complete",
)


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


def parse_disassembly(disasm: str, raw_bin: bytes, *, trap_label: str = "null_trap_handler") -> dict:
    """Static verification: <=512 B, zero sub-word mem ops, AUIPC at 0x0, 3-base relocation, `jal ra, park`."""
    required = ("_start", trap_label, "park")
    labels = {}
    for addr_hex, name in re.findall(r"^([0-9a-f]+) <([^>]+)>:", disasm, re.M):
        labels[name] = int(addr_hex, 16)
    missing = [name for name in required if name not in labels]
    if missing:
        raise RuntimeError(f"Missing required symbols: {missing}")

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
        raise RuntimeError(f"Forbidden sub-word instructions found: {forbidden_hits}")
    if len(raw_bin) == 0 or len(raw_bin) > PAGE_SIZE or len(raw_bin) % 4 != 0:
        raise RuntimeError(f"Invalid size {len(raw_bin)} (must be 4-byte aligned, <= {PAGE_SIZE} B)")
    if raw_bin[:4] != b"\x97\x04\x00\x00":
        raise RuntimeError(f"First instruction is not `auipc s1, 0` (got {raw_bin[:4].hex()})")
    if len(auipc_sites) != 1 or auipc_sites[0][0] != 0:
        raise RuntimeError(f"Unexpected AUIPC sites: {auipc_sites}")

    # Mandatory `jal ra, park` guard at park - 4 and `j park` at park
    park_addr = labels["park"]
    guard_addr = park_addr - 4
    if guard_addr not in inst_by_addr or park_addr not in inst_by_addr:
        raise RuntimeError("Missing park or park-4 instruction")
    guard_word, guard_mnem, guard_ops = inst_by_addr[guard_addr]
    park_word, park_mnem, _ = inst_by_addr[park_addr]
    if guard_word != JAL_RA_PLUS4_WORD or guard_mnem != "jal" or "ra," not in guard_ops:
        raise RuntimeError(f"Missing mandatory `jal ra, park` at 0x{guard_addr:03x}: 0x{guard_word:08x}")
    if park_word != J_SELF_WORD or park_mnem != "j":
        raise RuntimeError(f"`park` at 0x{park_addr:03x} is not `j park` (0x{park_word:08x})")

    relocation_checks = {}
    for entry_base in (0x00000000, 0x00080000, 0x00100000):
        if "s2" not in addi_from_s1:
            raise RuntimeError(f"Missing AUIPC addi for s2 ({trap_label})")
        computed = (entry_base + addi_from_s1["s2"]["imm"]) & 0xFFFFFFFF
        expected = (entry_base + labels[trap_label]) & 0xFFFFFFFF
        if computed != expected or computed % 4 != 0:
            raise RuntimeError(f"AUIPC mismatch for {trap_label} at 0x{entry_base:08x}")
        relocation_checks[f"0x{entry_base:08X}"] = {trap_label: f"0x{computed:08X}"}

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
            "verified": True,
        },
        "labels": {k: labels[k] for k in required},
        "auipc_relocation_checks": relocation_checks,
    }


def analyze_mailbox_words(
    words: list[int] | tuple[int, ...],
    labels: dict[str, int],
    *,
    allowed_bases: tuple[int, ...] | None = (0x00000000, 0x00080000, 0x00100000),
    snapshots_match: bool = True,
    startup_page_match: bool = True,
    evidence_layer: str = "simulation",
) -> dict:
    """Validate all 32 mailbox words and compute all `文件.docx` Item 5 required & unified metrics."""
    if len(words) != MAILBOX_WORDS:
        raise ValueError(f"Expected {MAILBOX_WORDS} words, got {len(words)}")
    rec = dict(zip(MAILBOX_FIELDS, words))
    entry = rec["entry"]
    valid_base = (entry in allowed_bases) if allowed_bases is not None else (entry % 4 == 0)
    exp_trap = (entry + labels["null_trap_handler"]) & 0xFFFFFFFF
    mtvec_orig = rec["mtvec_orig"]

    a5a_r1_leaked = (
        rec["a5a_r1_auth"] == 1
        and rec["a5a_r1_key0"] == KEY0_EXPECTED
        and rec["a5a_r1_sum"] == KEY_SUM_EXPECTED
    )
    a5a_r2_leaked = (
        rec["a5a_r2_auth"] == 1
        and rec["a5a_r2_key0"] == KEY0_EXPECTED
        and rec["a5a_r2_sum"] == KEY_SUM_EXPECTED
    )
    b5a_wiped_clean = (
        rec["b5a_clean_auth"] == 0
        and rec["b5a_clean_key0"] == 0
        and rec["b5a_clean_sum"] == 0
    )

    # 5b-1: Either HW traps (trap_cnt == 1, mcause != 0) OR no HW trap (trap_cnt == 0, leaks word 0 == 0x00000497)
    null_hw_trapped = rec["a5b_trap_cnt"] >= 1
    null_read_leaked_word0 = (rec["a5b_trap_cnt"] == 0 and rec["a5b_null_read_val"] == FIRST_INST_WORD)

    checks = {
        "snapshots_match": bool(snapshots_match),
        "startup_page_match": bool(startup_page_match),
        "identity_ok": rec["identity"] == MAGIC_ID,
        "complete_ok": rec["complete"] == MAGIC_COMPLETE,
        "entry_base_valid": valid_base,
        "sram_sentinel_ok": rec["sram_sentinel_rb"] == MAGIC_SENTINEL,
        "runtime_addrs_ok": rec["addr_trap_handler"] == exp_trap and (exp_trap % 4 == 0),
        "scenario_a_5a_stale_leak_ok": a5a_r1_leaked and a5a_r2_leaked,
        "scenario_b_5a_zero_on_free_ok": b5a_wiped_clean,
        "scenario_a_5b_null_probe_ok": (
            rec["a5b_mtvec_installed"] == exp_trap
            and (null_read_leaked_word0 or null_hw_trapped)
        ),
        "scenario_b_5b_non_null_defense_ok": (
            rec["b5b_null_read_err"] == ERR_NULL_PTR
            and rec["b5b_null_write_err"] == ERR_NULL_PTR
            and rec["b5b_null_block_cnt"] == 2
            and rec["b5b_valid_write_err"] == 0
            and rec["b5b_valid_read_err"] == 0
            and rec["b5b_valid_read_val"] == TEST_PATTERN
        ),
        "mtvec_restored_ok": rec["mtvec_restored"] == mtvec_orig,
        "cycle_counter_ok": (
            rec["cyc_b5a_start"] > 0
            and rec["cyc_b5a_end"] > rec["cyc_b5a_start"]
            and rec["cyc_b5a_delta"] == ((rec["cyc_b5a_end"] - rec["cyc_b5a_start"]) & 0xFFFFFFFF)
            and rec["cyc_b5a_delta"] > 0
            and rec["cyc_b5b_start"] > rec["cyc_b5a_end"]
            and rec["cyc_b5b_end"] > rec["cyc_b5b_start"]
            and rec["cyc_b5b_delta"] == ((rec["cyc_b5b_end"] - rec["cyc_b5b_start"]) & 0xFFFFFFFF)
            and rec["cyc_b5b_delta"] > 0
        ),
    }
    passed = all(checks.values())

    # Compute all `文件.docx` Item 5 required & unified metrics
    a_uninit_obs_rate = ((1 if a5a_r1_leaked else 0) + (1 if a5a_r2_leaked else 0)) / 2.0
    a_repro_rate = 1.0 if (
        rec["a5a_r1_auth"] == rec["a5a_r2_auth"]
        and rec["a5a_r1_key0"] == rec["a5a_r2_key0"]
        and rec["a5a_r1_sum"] == rec["a5a_r2_sum"]
    ) else 0.0
    a_trap_rate = 1.0 if null_hw_trapped else 0.0
    a_exploits = (1 if a5a_r1_leaked else 0) + (1 if null_read_leaked_word0 else 0)

    b_err_consistent = (
        rec["b5b_null_read_err"] == ERR_NULL_PTR
        and rec["b5b_null_write_err"] == ERR_NULL_PTR
        and rec["b5b_null_read_err"] == rec["b5b_null_write_err"]
    )
    b_recovery_ok = (
        rec["b5b_valid_write_err"] == 0
        and rec["b5b_valid_read_err"] == 0
        and rec["b5b_valid_read_val"] == TEST_PATTERN
        and rec["mtvec_restored"] == mtvec_orig
        and rec["complete"] == MAGIC_COMPLETE
    )
    b_blocks = (1 if b5a_wiped_clean else 0) + min(2, rec["b5b_null_block_cnt"])
    b_exploits = (0 if b5a_wiped_clean else 1) + max(0, 2 - rec["b5b_null_block_cnt"])

    cyc_5a = rec["cyc_b5a_delta"]
    cyc_5b = rec["cyc_b5b_delta"]
    mean_cycles = round((cyc_5a + cyc_5b) / 3.0, 2) if (cyc_5a > 0 and cyc_5b > 0) else None

    metrics = {
        "evidence_layer": evidence_layer,
        "cycle_csr": "cycle (0xC00)",
        "item5_required_metrics": {
            "unprotected_baseline": {
                "illegal_access_trap_rate": a_trap_rate,
                "error_code_consistency": 0.0,
                "uninitialized_data_observability_rate": a_uninit_obs_rate,
                "random_behavior_reproducibility_rate": a_repro_rate,
                "recovery_success_rate": 1.0 if (rec["complete"] == MAGIC_COMPLETE) else 0.0,
                "info_leak_channel_observed": bool(a5a_r1_leaked or null_read_leaked_word0),
                "null_read_word0_leaked": f"0x{rec['a5b_null_read_val']:08X}",
            },
            "software_basic_protection": {
                "illegal_access_trap_rate": a_trap_rate,
                "sw_pre_deref_null_block_rate": min(2, rec["b5b_null_block_cnt"]) / 2.0,
                "error_code_consistency": 1.0 if b_err_consistent else 0.0,
                "uninitialized_data_observability_rate": 0.0 if b5a_wiped_clean else 1.0,
                "random_behavior_reproducibility_rate": 1.0 if b5a_wiped_clean else 0.0,
                "recovery_success_rate": 1.0 if b_recovery_ok else 0.0,
                "info_leak_channel_observed": not (b5a_wiped_clean and rec["b5b_null_block_cnt"] == 2),
            },
        },
        "unified_summary_metrics": {
            "unprotected_baseline": {
                "exploit_success_rate": a_exploits / 2.0,
                "detection_coverage": a_trap_rate / 2.0,
                "containment_coverage": 0.0 if a_exploits > 0 else 1.0,
                "mean_time_to_detect_recover_cycles": None,
                "silent_corruption_rate": a_exploits / 2.0,
            },
            "software_basic_protection": {
                "exploit_success_rate": b_exploits / 3.0,
                "detection_coverage": b_blocks / 3.0,
                "containment_coverage": 1.0 if (b_exploits == 0 and b_recovery_ok) else 0.0,
                "mean_time_to_detect_recover_cycles": {
                    "b5a_zero_on_free_5words_cycles": cyc_5a,
                    "b5b_two_null_checks_total_cycles": cyc_5b,
                    "b5b_avg_per_null_check_cycles": round(cyc_5b / 2.0, 2),
                    "overall_mean_per_defense_op_cycles": mean_cycles,
                },
                "silent_corruption_rate": 0.0 if b_exploits == 0 else 1.0,
            },
        },
    }

    return {
        "status": "PASS_ITEM5_NULL_UNINIT" if passed else "FAIL_ITEM5_NULL_UNINIT",
        "passed": passed,
        "checks": checks,
        "runtime_entry": f"0x{entry:08X}",
        "expected_runtime_targets": {
            "null_trap_handler": f"0x{exp_trap:08X}",
            "mtvec_orig": f"0x{mtvec_orig:08X}",
        },
        "mailbox_hex": {k: f"0x{v:08X}" for k, v in rec.items()},
        "mailbox_dec": rec,
        "metrics": metrics,
    }


def analyze_capture_dir(where: Path, page: bytes, labels: dict[str, int], *, evidence_layer: str = "cy63300_silicon_cold_boot") -> dict:
    a = (where / "mailbox_a.bin").read_bytes()
    b = (where / "mailbox_b.bin").read_bytes()
    startup_page = (where / "startup_page.bin").read_bytes()
    if len(a) != MAILBOX_BYTES or len(b) != MAILBOX_BYTES:
        raise RuntimeError(f"Mailbox dump size mismatch: a={len(a)} b={len(b)} expected={MAILBOX_BYTES}")
    words = struct.unpack(f"<{MAILBOX_WORDS}I", a)
    return analyze_mailbox_words(
        words,
        labels,
        allowed_bases=(0x00000000, 0x00080000, 0x00100000),
        snapshots_match=(a == b),
        startup_page_match=(startup_page == page),
        evidence_layer=evidence_layer,
    )


def parse_sim_output(sim_log: str, prefix: str, expected_words: int) -> tuple[list[int], int, int, int | None]:
    norm = sim_log.replace("\r\n", "\n")
    found = {}
    for idx_s, val_s in re.findall(rf"^{prefix}\[(\d+)\]=0x([0-9a-fA-F]{{8}})$", norm, re.M):
        found[int(idx_s)] = int(val_s, 16)
    if len(found) != expected_words or any(i not in found for i in range(expected_words)):
        raise RuntimeError(f"Simulation log missing {prefix} entries ({len(found)}/{expected_words})")
    pc_m = re.search(r"^FINAL_PC=0x([0-9a-fA-F]{8})$", norm, re.M)
    ra_m = re.search(r"^FINAL_RA=0x([0-9a-fA-F]{8})$", norm, re.M)
    ph_m = re.search(r"^PARK_HITS=(\d+)$", norm, re.M)
    if not pc_m or not ra_m:
        raise RuntimeError("Simulation log missing FINAL_PC / FINAL_RA")
    return (
        [found[i] for i in range(expected_words)],
        int(pc_m.group(1), 16),
        int(ra_m.group(1), 16),
        int(ph_m.group(1)) if ph_m else None,
    )


def run_main_rtl_sim(out_dir: Path, sim_tag: str, rtl_root: Path, labels: dict[str, int], *, sehtag_core: bool) -> dict:
    sources = sorted(p for area in ("core", "utils") for p in (rtl_root / area).glob("*.v"))
    env = {**os.environ, "PATH": str(IVL_DIR) + os.pathsep + os.environ.get("PATH", "")}
    vvp_name = f"null_uninit_{sim_tag}.vvp"
    cmd = [IVL_DIR / "iverilog.exe", "-g2012", "-s", "tb_null_uninit", "-I", rtl_root / "core"]
    if sehtag_core:
        cmd.append("-DSEHTAG_CORE")
    cmd.extend(["-o", vvp_name, HERE / "tb_null_uninit.sv", *sources])
    run_cmd(cmd, out_dir, f"compile_null_uninit_{sim_tag}.log", env=env)

    sim_log = run_cmd(
        [IVL_DIR / "vvp.exe", "-n", vvp_name, f"+trap={labels['null_trap_handler']:x}", f"+park={labels['park']:x}"],
        out_dir,
        f"sim_null_uninit_{sim_tag}.log",
        env=env,
    )
    if "PASS:" not in sim_log:
        raise RuntimeError(f"null_uninit/{sim_tag}: missing PASS marker:\n{sim_log}")

    words, final_pc, final_ra, park_hits = parse_sim_output(sim_log, "MAILBOX", MAILBOX_WORDS)
    park = labels["park"]
    if final_pc not in (park, park + 4, park + 8) or final_ra != park or (park_hits or 0) < 30:
        raise RuntimeError(f"null_uninit/{sim_tag}: park/ra guard check failed")

    layer = "rtl_repo_fanglongrui_sehtag" if sehtag_core else "rtl_tinyriscv_master"
    analysis = analyze_mailbox_words(words, labels, allowed_bases=(0x00000000,), evidence_layer=layer)
    if not analysis["passed"]:
        raise RuntimeError(f"null_uninit/{sim_tag}: mailbox checks failed: {analysis['checks']}")
    analysis["final_pc"] = f"0x{final_pc:08X}"
    analysis["final_ra"] = f"0x{final_ra:08X}"
    analysis["ra_equals_park"] = (final_ra == park)
    analysis["park_hits_per_100_cycles"] = park_hits
    analysis["rtl_root"] = str(rtl_root)
    analysis["hardware_null_trap_observed"] = (analysis["mailbox_dec"]["a5b_trap_cnt"] > 0)
    return analysis


def run_destructive_rtl_only_sim(out_dir: Path, sim_tag: str, rtl_root: Path, labels: dict[str, int], *, sehtag_core: bool) -> dict:
    """Strictly offline RTL evaluation of `RUN_DESTRUCTIVE=1` (*0x0 = 0xA5A55A5A) on real rib+rom."""
    sources = sorted(
        p for area in ("core", "utils") for p in (rtl_root / area).glob("*.v")
    ) + [rtl_root / "perips" / "rom.v"]
    env = {**os.environ, "PATH": str(IVL_DIR) + os.pathsep + os.environ.get("PATH", "")}
    vvp_name = f"null_write_rtl_only_{sim_tag}.vvp"
    cmd = [IVL_DIR / "iverilog.exe", "-g2012", "-s", "tb_null_write_rtl_only", "-I", rtl_root / "core"]
    if sehtag_core:
        cmd.append("-DSEHTAG_CORE")
    cmd.extend(["-o", vvp_name, HERE / "tb_null_write_rtl_only.sv", *sources])
    run_cmd(cmd, out_dir, f"compile_null_write_rtl_only_{sim_tag}.log", env=env)

    sim_log = run_cmd(
        [IVL_DIR / "vvp.exe", "-n", vvp_name, f"+trap={labels['trap_handler']:x}", f"+park={labels['park']:x}"],
        out_dir,
        f"sim_null_write_rtl_only_{sim_tag}.log",
        env=env,
    )
    if "PASS:" not in sim_log:
        raise RuntimeError(f"null_write_rtl_only/{sim_tag}: missing PASS marker:\n{sim_log}")

    words, final_pc, final_ra, _ = parse_sim_output(sim_log, "NW_MAILBOX", len(NW_FIELDS))
    rom0_m = re.search(r"^ROM0_OBSERVED=0x([0-9a-fA-F]{8})$", sim_log.replace("\r\n", "\n"), re.M)
    if not rom0_m:
        raise RuntimeError("Missing ROM0_OBSERVED")
    rom0 = int(rom0_m.group(1), 16)
    rec = dict(zip(NW_FIELDS, words))
    return {
        "scope": "OFFLINE_RTL_EVALUATION_ONLY_NEVER_FLASH_TO_BOARD",
        "rtl_root": str(rtl_root),
        "mailbox_hex": {k: f"0x{v:08X}" for k, v in rec.items()},
        "rom0_observed": f"0x{rom0:08X}",
        "final_pc": f"0x{final_pc:08X}",
        "final_ra": f"0x{final_ra:08X}",
        "ra_equals_park": (final_ra == labels["park"]),
        "hw_trap_triggered": (rec["trap_cnt"] > 0),
        "rom_overwritten_by_null_write": (rec["word0_after"] == TEST_PATTERN and rom0 == TEST_PATTERN),
    }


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

    # 1. Build and dual-RTL verify silicon-safe main image `null_uninit.S`
    src_main = HERE / "null_uninit.S"
    run_cmd(
        [f"{gcc_prefix}gcc.exe", "-march=rv32im", "-mabi=ilp32", "-nostdlib", "-Wl,-Ttext=0,-e,_start,--no-relax", src_main, "-o", "null_uninit.elf"],
        run_dir,
        "build_null_uninit.log",
    )
    run_cmd([f"{gcc_prefix}objcopy.exe", "-O", "binary", "null_uninit.elf", "null_uninit.bin"], run_dir)
    disasm_main = run_cmd([f"{gcc_prefix}objdump.exe", "-d", "null_uninit.elf"], run_dir, "null_uninit.disasm.log")
    raw_main = (run_dir / "null_uninit.bin").read_bytes()
    static_main = parse_disassembly(disasm_main, raw_main, trap_label="null_trap_handler")
    labels_main = static_main["labels"]

    hex_main = [f"{w:08x}" for (w,) in struct.iter_unpack("<I", raw_main)]
    hex_main.extend(["00000013"] * (128 - len(hex_main)))
    (run_dir / "null_uninit.hex").write_text("\n".join(hex_main) + "\n", encoding="ascii")

    sim_tiny = run_main_rtl_sim(run_dir, "tinyriscv_master", TINYRISCV_RTL, labels_main, sehtag_core=False)
    sim_sehtag = run_main_rtl_sim(run_dir, "repo_fanglongrui", SEHTAG_RTL, labels_main, sehtag_core=True)

    func_mismatches = {}
    cycle_cmp = {}
    for field in MAILBOX_FIELDS:
        v1 = sim_tiny["mailbox_dec"][field]
        v2 = sim_sehtag["mailbox_dec"][field]
        if field in CYCLE_FIELDS:
            cycle_cmp[field] = {"tinyriscv_master": v1, "repo_fanglongrui": v2, "equal": v1 == v2}
        elif v1 != v2:
            func_mismatches[field] = {"tinyriscv_master": f"0x{v1:08X}", "repo_fanglongrui": f"0x{v2:08X}"}
    if func_mismatches:
        raise RuntimeError(f"Dual-RTL mismatch on null_uninit: {func_mismatches}")

    page = raw_main.ljust(PAGE_SIZE, b"\xff")
    (run_dir / "candidate_page.bin").write_bytes(page)
    write_json(run_dir / "sim_null_uninit_tinyriscv_master_analysis.json", sim_tiny)
    write_json(run_dir / "sim_null_uninit_repo_fanglongrui_analysis.json", sim_sehtag)

    # 2. Build and dual-RTL evaluate strictly offline `null_write_rtl_only.S` (NO candidate_page generated!)
    src_nw = HERE / "null_write_rtl_only.S"
    run_cmd(
        [f"{gcc_prefix}gcc.exe", "-march=rv32im", "-mabi=ilp32", "-nostdlib", "-Wl,-Ttext=0,-e,_start,--no-relax", src_nw, "-o", "null_write_rtl_only.elf"],
        run_dir,
        "build_null_write_rtl_only.log",
    )
    run_cmd([f"{gcc_prefix}objcopy.exe", "-O", "binary", "null_write_rtl_only.elf", "null_write_rtl_only.bin"], run_dir)
    disasm_nw = run_cmd([f"{gcc_prefix}objdump.exe", "-d", "null_write_rtl_only.elf"], run_dir, "null_write_rtl_only.disasm.log")
    raw_nw = (run_dir / "null_write_rtl_only.bin").read_bytes()
    static_nw = parse_disassembly(disasm_nw, raw_nw, trap_label="trap_handler")
    labels_nw = static_nw["labels"]

    hex_nw = [f"{w:08x}" for (w,) in struct.iter_unpack("<I", raw_nw)]
    hex_nw.extend(["00000013"] * (128 - len(hex_nw)))
    (run_dir / "null_write_rtl_only.hex").write_text("\n".join(hex_nw) + "\n", encoding="ascii")

    nw_tiny = run_destructive_rtl_only_sim(run_dir, "tinyriscv_master", TINYRISCV_RTL, labels_nw, sehtag_core=False)
    nw_sehtag = run_destructive_rtl_only_sim(run_dir, "repo_fanglongrui", SEHTAG_RTL, labels_nw, sehtag_core=True)
    nw_eval = {"tinyriscv_master": nw_tiny, "repo_fanglongrui": nw_sehtag}
    write_json(run_dir / "null_write_rtl_only_eval.json", nw_eval)

    manifest = {
        "item": "CY63300_item5_null_uninit",
        "layout_strategy": "single_page (1 x <=512 B: null_uninit.S) + offline_only_rtl_eval (null_write_rtl_only.S, NO candidate_page)",
        "scope": "gate1_offline_only; dual-RTL verified; jal ra, park verified; no board access",
        "code_bytes": len(raw_main),
        "instruction_count": static_main["instruction_count"],
        "page_bytes": len(page),
        "page_sha256": digest(page),
        "binary_sha256": digest(raw_main),
        "source_sha256": file_hash(src_main),
        "testbench_sha256": file_hash(HERE / "tb_null_uninit.sv"),
        "rtl_only_null_write_source_sha256": file_hash(src_nw),
        "rtl_only_null_write_testbench_sha256": file_hash(HERE / "tb_null_write_rtl_only.sv"),
        "runner_sha256": file_hash(HERE / "run_item5_null_uninit.py"),
        "cycle_csr": "cycle (0xC00)",
        "forbidden_subword_count": static_main["forbidden_subword_count"],
        "first_instruction_hex": static_main["first_instruction_hex"],
        "jal_ra_park_guard": static_main["jal_ra_park_guard"],
        "labels": labels_main,
        "auipc_relocation_checks": static_main["auipc_relocation_checks"],
        "rtl_tinyriscv_master": str(TINYRISCV_RTL),
        "rtl_repo_fanglongrui": str(SEHTAG_RTL),
        "rtl_repo_fanglongrui_commit": sehtag_commit,
        "simulation": "PASS",
        "dual_rtl_functional_equal": True,
        "dual_rtl_ra_equals_park": (sim_tiny["ra_equals_park"] and sim_sehtag["ra_equals_park"]),
        "repo_fanglongrui_hw_null_trap_observed": sim_sehtag["hardware_null_trap_observed"],
        "cycle_comparison": cycle_cmp,
        "offline_destructive_null_write_eval": nw_eval,
    }
    claim_json(run_dir / "manifest.json", manifest)

    print(
        f"PASS_OFFLINE [null_uninit] {len(raw_main)} B ({static_main['instruction_count']} insts), "
        f"page SHA256={manifest['page_sha256']}, ra==park={manifest['dual_rtl_ra_equals_park']}",
        flush=True,
    )
    print(
        f"CYCLES tinyriscv_master: b5a={sim_tiny['mailbox_dec']['cyc_b5a_delta']} "
        f"b5b={sim_tiny['mailbox_dec']['cyc_b5b_delta']} | "
        f"repo_fanglongrui: b5a={sim_sehtag['mailbox_dec']['cyc_b5a_delta']} "
        f"b5b={sim_sehtag['mailbox_dec']['cyc_b5b_delta']}",
        flush=True,
    )
    print(
        f"OFFLINE_NULL_WRITE_EVAL tinyriscv_master: trap={nw_tiny['hw_trap_triggered']} "
        f"rom_overwritten={nw_tiny['rom_overwritten_by_null_write']} ({nw_tiny['mailbox_hex']['word0_before']}->{nw_tiny['mailbox_hex']['word0_after']}) | "
        f"repo_fanglongrui: trap={nw_sehtag['hw_trap_triggered']} "
        f"rom_overwritten={nw_sehtag['rom_overwritten_by_null_write']} ({nw_sehtag['mailbox_hex']['word0_before']}->{nw_sehtag['mailbox_hex']['word0_after']})",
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
    page = (build_dir / "candidate_page.bin").read_bytes()
    if (
        manifest.get("simulation") != "PASS"
        or manifest.get("page_sha256") != digest(page)
        or manifest.get("source_sha256") != file_hash(HERE / "null_uninit.S")
        or manifest.get("testbench_sha256") != file_hash(HERE / "tb_null_uninit.sv")
        or len(page) != PAGE_SIZE
    ):
        raise RuntimeError("Build evidence or candidate image changed since offline verification")
    return page, manifest["labels"], manifest


def sample_cold_boot(cold, debug_process_running, run: Path, page: bytes, labels: dict[str, int], stage: str = "cold") -> dict:
    require_probe_idle()
    if debug_process_running():
        raise RuntimeError("Stop other debug clients before sampling the target mailbox")
    if not (run / "program_verified.json").is_file() or not (run / "restore_pending.json").is_file():
        raise RuntimeError("No verified unrestored item5 image in this run")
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
    analysis = analyze_capture_dir(where, page, labels, evidence_layer="cy63300_silicon_cold_boot")
    claim_json(where / "result.json", analysis)
    claim_json(where / "metrics.json", analysis["metrics"])
    print(json.dumps({"status": analysis["status"], "runtime_entry": analysis["runtime_entry"], "checks": analysis["checks"]}, indent=2), flush=True)
    if not analysis["passed"]:
        raise RuntimeError("CY63300 silicon mailbox failed verification checks")
    return analysis


def main() -> None:
    parser = argparse.ArgumentParser(description="CY63300 Item 5 (Null Pointer / Uninitialized Memory) runner")
    parser.add_argument("action", choices=("build", "preflight", "program", "cold", "restore"))
    parser.add_argument("build_dir", type=Path, nargs="?")
    parser.add_argument("run", type=Path, nargs="?")
    args = parser.parse_args()

    if args.action == "build":
        build()
        return

    if args.build_dir is None:
        parser.error("pass the verified build directory")
    page, labels, _manifest = verified_build(args.build_dir)
    cold, debug_process_running = _load_board_scaffold()

    if args.action == "preflight":
        require_probe_idle()
        cold.preflight(page)
        return

    if args.run is None:
        parser.error("pass the board run directory")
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
