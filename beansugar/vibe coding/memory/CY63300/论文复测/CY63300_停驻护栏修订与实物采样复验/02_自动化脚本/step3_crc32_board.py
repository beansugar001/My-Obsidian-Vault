import hashlib
import json
import os
import pathlib
import re
import struct
import subprocess as sp
import sys
import time

sys.dont_write_bytecode = True

ROOT = pathlib.Path(r"D:\project\RISCV-63300\_analysis\cy63300_park_fix_20261214")
CRC_REVC_PAGE = ROOT / "crc32" / "revC_r250" / "candidate_crc32_revC_r250.bin"
CRC_AUDIT_JSON = ROOT / "crc32" / "revC_r250" / "static_audit.json"
BOARD_RUNS = ROOT / "board_runs_crc32"
SCAFFOLD_LIB = pathlib.Path(r"C:\Users\24796\Documents\组\CY63300_内存安全首轮\sehtag_behavior_probe_20261201")
OCD_BIN = r"D:\project\tools\tinyriscv-master\tools\openocd\openocd.exe"
EXPECTED_V2C_SHA = "08e4c87c985e56ce9beb09fd967dd7b4ad3b602dcd62f3a4a1002c64ddb4098a"
EXPECTED_CRC250 = 0xA45CBD14
EXPECTED_MAGIC = 0x43524332

RAW_SBA_TCL_TEMPLATE = r"""# Zero-resumereq Raw-DMI single-halt SBA sampler for CY63300.
# Does NOT define a RISC-V target, does NOT run riscv013_examine,
# does NOT write DMCONTROL=0, does NOT send resumereq, does NOT write DPC or reset!
adapter_khz 100
gdb_port disabled
telnet_port disabled
tcl_port disabled
interface cmsis-dap
transport select jtag
jtag newtap riscv cpu -irlen 5 -expected-id 0x1e200a6f
init

proc dmi_op {addr data op} {
    set val [expr {(wide($addr) << 34) | ((wide($data) & 0xffffffff) << 2) | ($op & 3)}]
    set hex [format "0x%010llX" $val]
    irscan riscv.cpu 0x11
    set resp [drscan riscv.cpu 40 $hex]
    runtest 12
    return $resp
}
proc dmi_write {addr data} { dmi_op $addr $data 2 }
proc dmi_read {addr} {
    dmi_op $addr 0 1
    set resp [dmi_op 0 0 0]
    return [expr {(wide("0x$resp") >> 2) & 0xffffffff}]
}
proc read_block_sba {tag base_addr nwords} {
    # SBCS=0x38: sbreadonaddr(20)=1, sbaccess(19:17)=2 (32-bit), no autoinc/readondata ambiguity
    dmi_write 0x38 0x00140000
    for {set i 0} {$i < $nwords} {incr i} {
        set a [expr {$base_addr + $i * 4}]
        dmi_write 0x39 $a
        set w [dmi_read 0x3C]
        echo [format "RAW_%s %d 0x%08X" $tag $i $w]
    }
}

# 1. Single haltreq=1, dmactive=1 (ZERO DMCONTROL=0, ZERO resumereq!)
dmi_write 0x10 0x80000001
set dmst [dmi_read 0x11]
echo [format "RAW_DMSTATUS=0x%08X" $dmst]
if {($dmst & 0x00000300) != 0x00000300} { error [format "NOT_HALTED:0x%08X" $dmst] }

# 2. Read x1 (ra) via abstract register read (transfer=1, write=0, regno=0x1001)
dmi_write 0x17 0x00221001
set ra_val [dmi_read 0x04]
echo [format "RAW_RA=0x%08X" $ra_val]

# 3. Dual-read 64 B mailbox (16 words x 2) + 512 B startup page (128 words) in ONE single halt window
read_block_sba MBA 0x2000F000 16
read_block_sba MBB 0x2000F000 16
read_block_sba PAGE 0x00000000 128

# 4. Re-verify still halted at end of window
set dmst2 [dmi_read 0x11]
echo [format "RAW_DMSTATUS_END=0x%08X" $dmst2]
echo "RAW_SBA_DONE"
shutdown
"""


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def parse_raw_sba_log(log_text: str):
    def grab_block(tag, nwords):
        vals = {}
        for m in re.finditer(rf"^RAW_{tag}\s+(\d+)\s+0x([0-9A-Fa-f]{{8}})", log_text, re.M):
            vals[int(m.group(1))] = int(m.group(2), 16)
        if len(vals) != nwords:
            raise ValueError(f"Incomplete RAW_{tag}: got {len(vals)}/{nwords}")
        return struct.pack(f"<{nwords}I", *[vals[i] for i in range(nwords)])

    m_dm1 = re.search(r"RAW_DMSTATUS=0x([0-9A-Fa-f]{8})", log_text)
    m_dm2 = re.search(r"RAW_DMSTATUS_END=0x([0-9A-Fa-f]{8})", log_text)
    m_ra  = re.search(r"RAW_RA=0x([0-9A-Fa-f]{8})", log_text)
    if not (m_dm1 and m_dm2 and m_ra and "RAW_SBA_DONE" in log_text):
        raise ValueError("RAW SBA capture incomplete!")
    return {
        "dmstatus_start": "0x" + m_dm1.group(1).upper(),
        "dmstatus_end":   "0x" + m_dm2.group(1).upper(),
        "raw_ra":         "0x" + m_ra.group(1).upper(),
        "mailbox_a":      grab_block("MBA", 16),
        "mailbox_b":      grab_block("MBB", 16),
        "startup_page":   grab_block("PAGE", 128),
    }


def decode_mailbox(a: bytes, b: bytes, page_readback: bytes, expected_page: bytes):
    if len(a) != 64 or len(b) != 64:
        raise ValueError(f"Bad mailbox size: {len(a)}, {len(b)}")
    dual_match = (a == b)
    page_match = (page_readback == expected_page)
    w = struct.unpack("<16I", a)
    magic, entry, n_bytes, k_target, k_done, crc_val, c_start, c_end, c_delta, boot_seq, res_seq, stage, park_addr, start_ra, pre_park_cyc, mirror_magic = w
    delta_ok = (((c_end - c_start) & 0xFFFFFFFF) == c_delta) and (c_delta > 0)
    entry_valid = entry in (0x00000000, 0x00080000, 0x00100000)
    seq_match = (boot_seq == res_seq)
    seq_diff = (boot_seq - res_seq) & 0xFFFFFFFF
    magic_ok = (magic == EXPECTED_MAGIC and mirror_magic == EXPECTED_MAGIC)
    algo_ok = (n_bytes == 32768 and k_target == 250 and k_done == 250 and crc_val == EXPECTED_CRC250)
    park_addr_ok = (park_addr == ((entry + 0x1F4) & 0xFFFFFFFF))
    stage_ok = (stage == 4)
    all_pass = all([dual_match, page_match, entry_valid, magic_ok, seq_match, algo_ok, delta_ok, park_addr_ok, stage_ok])

    diagnosis = "PASS_CLEAN_SINGLE_BOOT"
    if not dual_match:
        diagnosis = "FAIL_DUAL_READ_MISMATCH"
    elif not page_match:
        diagnosis = "FAIL_STARTUP_PAGE_MISMATCH"
    elif magic == 0 and mirror_magic == 0 and seq_diff == 1 and algo_ok and delta_ok:
        diagnosis = "ANOMALY_RESTART_AFTER_COMPLETE_PRESERVED_RUN1"
    elif not magic_ok:
        diagnosis = f"ANOMALY_INCOMPLETE_OR_CLEARED_MAGIC_0x{magic:08X}_STAGE_{stage}"
    elif not seq_match:
        diagnosis = f"ANOMALY_SEQ_MISMATCH_DIFF_{seq_diff}"
    elif not algo_ok:
        diagnosis = f"ANOMALY_ALGO_OR_CRC_MISMATCH_0x{crc_val:08X}"

    total_bytes = n_bytes * k_done if k_done else 0
    return {
        "all_pass": all_pass,
        "diagnosis": diagnosis,
        "dual_read_match": dual_match,
        "startup_page_match": page_match,
        "magic": f"0x{magic:08X}",
        "mirror_magic": f"0x{mirror_magic:08X}",
        "entry": f"0x{entry:08X}",
        "entry_valid": entry_valid,
        "bytes_per_block": n_bytes,
        "rounds_target": k_target,
        "rounds_done": k_done,
        "crc": f"0x{crc_val:08X}",
        "crc_ok": (crc_val == EXPECTED_CRC250),
        "cyc_start": c_start,
        "cyc_end": c_end,
        "cyc_delta": c_delta,
        "delta_ok": delta_ok,
        "cycles_per_byte": round(c_delta / total_bytes, 6) if total_bytes else None,
        "MB_s_at_16MHz": round((16.0 * total_bytes) / c_delta, 6) if (total_bytes and c_delta) else None,
        "boot_seq": f"0x{boot_seq:08X}",
        "result_seq": f"0x{res_seq:08X}",
        "seq_match": seq_match,
        "seq_diff": seq_diff,
        "stage": stage,
        "park_addr": f"0x{park_addr:08X}",
        "park_addr_ok": park_addr_ok,
        "start_ra_snapshot": f"0x{start_ra:08X}",
        "pre_park_cyc": pre_park_cyc,
        "raw_words_hex": [f"0x{x:08X}" for x in w],
    }


def run_offline_unit_tests():
    page = CRC_REVC_PAGE.read_bytes()
    assert len(page) == 512
    # Check raw SBA Tcl has NO target create, NO resume, NO DMCONTROL=0, NO DPC write
    body = "\n".join(l for l in RAW_SBA_TCL_TEMPLATE.splitlines() if not l.strip().startswith("#"))
    assert "target create" not in body and "resume" not in body and "arp_examine" not in body
    assert "0x40000000" not in body and "0x000007b1" not in body.lower()

    good = struct.pack("<16I", EXPECTED_MAGIC, 0x00000000, 32768, 250, 250, EXPECTED_CRC250,
                       85038, 71765788, 71680750, 0x67D5431D, 0x67D5431D, 4, 0x000001F4, 0x0, 71765805, EXPECTED_MAGIC)
    r = decode_mailbox(good, good, page, page)
    assert r["all_pass"] and r["diagnosis"] == "PASS_CLEAN_SINGLE_BOOT"

    # Test raw SBA parser
    gw = struct.unpack("<16I", good)
    pw = struct.unpack("<128I", page)
    syn_log = "RAW_DMSTATUS=0x00430382\nRAW_RA=0x000001F4\n"
    syn_log += "".join(f"RAW_MBA {i} 0x{w:08X}\n" for i, w in enumerate(gw))
    syn_log += "".join(f"RAW_MBB {i} 0x{w:08X}\n" for i, w in enumerate(gw))
    syn_log += "".join(f"RAW_PAGE {i} 0x{w:08X}\n" for i, w in enumerate(pw))
    syn_log += "RAW_DMSTATUS_END=0x00430382\nRAW_SBA_DONE\n"
    parsed = parse_raw_sba_log(syn_log)
    assert parsed["mailbox_a"] == good and parsed["mailbox_b"] == good and parsed["startup_page"] == page
    print("[UNITTEST] ALL offline Zero-resumereq Raw-SBA & decoder tests PASS (0 hardware calls).", flush=True)


def load_scaffold():
    sys.path.insert(0, str(SCAFFOLD_LIB))
    import run_board_v5_tcu_flow as ref
    cold, debug = ref._load_board_scaffold()
    cold.ROOT = BOARD_RUNS
    BOARD_RUNS.mkdir(parents=True, exist_ok=True)
    assert cold.board.PAGE == 512
    assert cold.board.EXPECTED.lower() == EXPECTED_V2C_SHA
    return ref, cold, debug


def main():
    if len(sys.argv) < 2:
        print("Usage: step3_crc32_board.py <test|preflight|program|sample-raw-sba|restore> [run_dir] [--authorize-crc32-write]")
        sys.exit(2)
    action = sys.argv[1]
    if action == "test":
        run_offline_unit_tests()
        return

    page = CRC_REVC_PAGE.read_bytes()
    audit = json.loads(CRC_AUDIT_JSON.read_text(encoding="utf-8"))
    assert len(page) == 512 and sha256_bytes(page) == audit["sha256_page"], "Candidate page SHA mismatch!"
    assert audit["strict_revc_tail_pass"], "Candidate page failed RevC tail check!"

    ref, cold, debug = load_scaffold()
    ref.require_probe_idle()
    assert not debug(), "Active debug process detected!"

    if action == "preflight":
        assert not list(BOARD_RUNS.rglob("restore_pending.json")), "Unresolved restore_pending.json!"
        cold.preflight(page)
        print("[PREFLIGHT] Completed read-only 64 KiB Flash backup & V2C baseline verification.", flush=True)
        return

    run_dir = BOARD_RUNS / sys.argv[2]
    run, image, tcl, original = cold.existing_run(run_dir, page)

    def do_restore():
        cold.restore(run, tcl, original, image)
        print("[RESTORE] Unconditional V2C 64 KiB restore & 2/2 baseline verification DONE.", flush=True)

    if action == "restore":
        do_restore()
        return

    if "--authorize-crc32-write" not in sys.argv:
        raise PermissionError("REFUSED: --authorize-crc32-write flag required after explicit user authorization!")

    if action == "program":
        assert not list(BOARD_RUNS.rglob("restore_pending.json")), "Unresolved restore_pending.json!"
        try:
            cold.program(run, image, tcl, original, page)
            print("[PROGRAM] Page 0 programmed & full 64 KiB verified cleanly.", flush=True)
        except BaseException:
            if (run / "restore_pending.json").exists():
                do_restore()
            raise
        return

    if action == "sample-raw-sba":
        assert (run / "program_verified.json").exists() and (run / "restore_pending.json").exists()
        where = run / "cold_raw_sba"
        where.mkdir(parents=True, exist_ok=True)
        tcl_p = where / "raw_sba_sample.tcl"
        tcl_p.write_text(RAW_SBA_TCL_TEMPLATE, encoding="utf-8")
        log_p = where / "openocd_raw_sba.log"
        ts = {"sample_start_local": time.strftime("%Y-%m-%d %H:%M:%S")}
        try:
            r = sp.run([OCD_BIN, "-f", str(tcl_p)], stdout=sp.PIPE, stderr=sp.STDOUT, text=True, timeout=60)
            ts["ocd_done_local"] = time.strftime("%Y-%m-%d %H:%M:%S")
            log_p.write_text(r.stdout, encoding="utf-8")
            if r.returncode != 0:
                raise RuntimeError(f"Raw SBA OpenOCD failed rc={r.returncode}:\n{r.stdout[-800:]}")
            parsed = parse_raw_sba_log(r.stdout)
            (where / "mailbox_a.bin").write_bytes(parsed["mailbox_a"])
            (where / "mailbox_b.bin").write_bytes(parsed["mailbox_b"])
            (where / "startup_page.bin").write_bytes(parsed["startup_page"])
            res = decode_mailbox(parsed["mailbox_a"], parsed["mailbox_b"], parsed["startup_page"], page)
            res["raw_sba_meta"] = {
                "dmstatus_start": parsed["dmstatus_start"],
                "dmstatus_end": parsed["dmstatus_end"],
                "raw_ra": parsed["raw_ra"],
                "zero_resumereq_protocol": True,
            }
            res["timestamps"] = ts
            res["candidate_sha256"] = sha256_bytes(page)
            (run / "measurement_crc32_revC_raw_sba.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
            print(json.dumps(res, indent=2, ensure_ascii=False), flush=True)
        finally:
            do_restore()


if __name__ == "__main__":
    main()
