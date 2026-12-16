import datetime
import hashlib
import json
import pathlib
import re
import struct
import subprocess as sp
import sys
import time

sys.dont_write_bytecode = True

OCD_BIN = r"D:\project\tools\tinyriscv-master\tools\openocd\openocd.exe"

RAW_SBA_TCL_TEMPLATE = r"""# Zero-resumereq Raw-DMI single-halt SBA sampler (v2, single-session full trace).
# Does NOT define a RISC-V target, does NOT run riscv013_examine,
# does NOT write DMCONTROL=0, does NOT send resumereq, does NOT write DPC or reset.
adapter_khz 100
gdb_port disabled
telnet_port disabled
tcl_port disabled
interface cmsis-dap
transport select jtag
jtag newtap riscv cpu -irlen 5 -expected-id 0x1e200a6f
echo "RAW_PHASE INIT_BEGIN"
init
echo "RAW_PHASE INIT_DONE"

proc dmi_op {addr data op trace_ctrl} {
    set val [expr {(wide($addr) << 34) | ((wide($data) & 0xffffffff) << 2) | ($op & 3)}]
    set hex [format "0x%010llX" $val]
    irscan riscv.cpu 0x11
    set resp [drscan riscv.cpu 40 $hex]
    runtest 12
    if {$trace_ctrl} {
        echo [format "RAW_DMI_TRACE addr=0x%02X data=0x%08X op=%d tx=%s rx=0x%s" $addr $data $op $hex $resp]
    }
    return $resp
}
proc dmi_write {addr data {trace_ctrl 1}} { dmi_op $addr $data 2 $trace_ctrl }
proc dmi_read {addr {trace_ctrl 1}} {
    dmi_op $addr 0 1 $trace_ctrl
    set resp [dmi_op 0 0 0 $trace_ctrl]
    return [expr {(wide("0x$resp") >> 2) & 0xffffffff}]
}
proc read_block_sba {tag base_addr nwords} {
    # SBCS=0x38: sbreadonaddr(20)=1, sbaccess(19:17)=2 (32-bit)
    echo [format "RAW_PHASE READ_%s_BEGIN base=0x%08X nwords=%d" $tag $base_addr $nwords]
    dmi_write 0x38 0x00140000 1
    for {set i 0} {$i < $nwords} {incr i} {
        set a [expr {$base_addr + $i * 4}]
        dmi_write 0x39 $a 0
        set w [dmi_read 0x3C 0]
        echo [format "RAW_%s %d 0x%08X" $tag $i $w]
    }
    echo [format "RAW_PHASE READ_%s_DONE" $tag]
}

# 1. Single haltreq=1, dmactive=1 (ZERO DMCONTROL=0, ZERO resumereq!)
echo "RAW_PHASE HALT_BEGIN"
dmi_write 0x10 0x80000001 1
set dmst [dmi_read 0x11 1]
echo [format "RAW_DMSTATUS=0x%08X" $dmst]
if {($dmst & 0x00000300) != 0x00000300} { error [format "NOT_HALTED:0x%08X" $dmst] }
echo "RAW_PHASE HALT_DONE"

# 2. Read x1 (ra) via abstract register read (transfer=1, write=0, regno=0x1001)
echo "RAW_PHASE READ_RA_BEGIN"
dmi_write 0x17 0x00221001 1
set ra_val [dmi_read 0x04 1]
echo [format "RAW_RA=0x%08X" $ra_val]
echo "RAW_PHASE READ_RA_DONE"

# 3. Single-halt-window SBA reads
__READ_BLOCKS__

# 4. Re-verify still halted at end of window (still ZERO resumereq!)
echo "RAW_PHASE VERIFY_END_BEGIN"
set dmst2 [dmi_read 0x11 1]
echo [format "RAW_DMSTATUS_END=0x%08X" $dmst2]
echo "RAW_SBA_DONE"
echo "RAW_PHASE SHUTDOWN_BEGIN"
shutdown
"""


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def build_tcl(read_specs):
    """read_specs: list of (tag, base_addr, nwords)"""
    lines = [f"read_block_sba {tag} 0x{base:08X} {nwords}" for tag, base, nwords in read_specs]
    return RAW_SBA_TCL_TEMPLATE.replace("__READ_BLOCKS__", "\n".join(lines))


def audit_dmi_trace(log_text: str):
    """Audit all control DMI writes/reads from the exact same formal OpenOCD session."""
    ctrl_ops = []
    dmcontrol_writes = []
    resumereq_count = 0
    dmactive_zero_count = 0
    ndmreset_count = 0
    dpc_write_count = 0
    for m in re.finditer(
        r"RAW_DMI_TRACE addr=0x([0-9A-Fa-f]{2}) data=0x([0-9A-Fa-f]{8}) op=(\d+) tx=(0x[0-9A-Fa-f]+) rx=(0x[0-9A-Fa-f]+)",
        log_text,
    ):
        addr = int(m.group(1), 16)
        data = int(m.group(2), 16)
        op = int(m.group(3))
        ctrl_ops.append({"addr": f"0x{addr:02X}", "data": f"0x{data:08X}", "op": op, "tx": m.group(4), "rx": m.group(5)})
        if addr == 0x10 and op == 2:
            dmcontrol_writes.append(f"0x{data:08X}")
            if data & (1 << 30):
                resumereq_count += 1
            if (data & 1) == 0:
                dmactive_zero_count += 1
            if data & (1 << 1):
                ndmreset_count += 1
        if addr == 0x17 and op == 2:
            # Abstract write to DPC (0x07b1) has bit16=write=1 and regno=0x07b1
            if (data & 0xFFFF) == 0x07B1 and (data & (1 << 16)):
                dpc_write_count += 1
    has_target_create = bool(re.search(r"\btarget create\b", log_text))
    has_examine = bool(re.search(r"Examined RISC-V core", log_text))
    return {
        "ctrl_dmi_ops_count": len(ctrl_ops),
        "dmcontrol_writes": dmcontrol_writes,
        "resumereq_count": resumereq_count,
        "dmactive_zero_count": dmactive_zero_count,
        "ndmreset_count": ndmreset_count,
        "dpc_write_count": dpc_write_count,
        "has_target_create": has_target_create,
        "has_riscv_examine": has_examine,
        "zero_resumereq_verified": (
            dmcontrol_writes == ["0x80000001"]
            and resumereq_count == 0
            and dmactive_zero_count == 0
            and ndmreset_count == 0
            and dpc_write_count == 0
            and not has_target_create
            and not has_examine
        ),
        "ctrl_ops": ctrl_ops,
    }


def parse_raw_sba_log(log_text: str, read_specs):
    blocks = {}
    for tag, _base, nwords in read_specs:
        vals = {}
        for m in re.finditer(rf"^RAW_{tag}\s+(\d+)\s+0x([0-9A-Fa-f]{{8}})", log_text, re.M):
            vals[int(m.group(1))] = int(m.group(2), 16)
        if len(vals) != nwords:
            raise ValueError(f"Incomplete RAW_{tag}: got {len(vals)}/{nwords}")
        blocks[tag] = struct.pack(f"<{nwords}I", *[vals[i] for i in range(nwords)])

    m_dm1 = re.search(r"RAW_DMSTATUS=0x([0-9A-Fa-f]{8})", log_text)
    m_dm2 = re.search(r"RAW_DMSTATUS_END=0x([0-9A-Fa-f]{8})", log_text)
    m_ra = re.search(r"RAW_RA=0x([0-9A-Fa-f]{8})", log_text)
    if not (m_dm1 and m_dm2 and m_ra and "RAW_SBA_DONE" in log_text):
        raise ValueError("RAW SBA capture incomplete!")
    return {
        "dmstatus_start": "0x" + m_dm1.group(1).upper(),
        "dmstatus_end": "0x" + m_dm2.group(1).upper(),
        "raw_ra": "0x" + m_ra.group(1).upper(),
        "blocks": blocks,
        "dmi_audit": audit_dmi_trace(log_text),
    }


def run_raw_sba_session(out_dir: pathlib.Path, read_specs, timeout_sec: int = 180):
    out_dir.mkdir(parents=True, exist_ok=True)
    tcl_p = out_dir / "raw_sba_sample.tcl"
    tcl_text = build_tcl(read_specs)
    tcl_p.write_text(tcl_text, encoding="utf-8")

    raw_log_p = out_dir / "openocd_raw_sba.log"
    ts_log_p = out_dir / "openocd_raw_sba_timestamped.log"

    cmd = [OCD_BIN, "-f", str(tcl_p)]
    t_start_local = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
    t_start_utc = datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
    t0 = time.monotonic()

    proc = sp.Popen(cmd, stdout=sp.PIPE, stderr=sp.STDOUT, text=True, bufsize=1)
    raw_lines = []
    phase_times = {}
    try:
        with raw_log_p.open("w", encoding="utf-8") as rf, ts_log_p.open("w", encoding="utf-8") as tf:
            for line in proc.stdout:
                ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
                rf.write(line)
                tf.write(f"[{ts}] {line}")
                raw_lines.append(line)
                s = line.strip()
                if s.startswith("RAW_PHASE "):
                    phase_key = s.split()[1]
                    phase_times[phase_key] = ts
                if time.monotonic() - t0 > timeout_sec:
                    proc.kill()
                    raise TimeoutError(f"Raw SBA OpenOCD timed out after {timeout_sec}s")
        rc = proc.wait(timeout=15)
    finally:
        if proc.poll() is None:
            proc.kill()

    t_end_local = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
    t_end_utc = datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
    full_log = "".join(raw_lines)

    session_meta = {
        "cmd": cmd,
        "returncode": rc,
        "sample_start_local": t_start_local,
        "sample_start_utc": t_start_utc,
        "sample_end_local": t_end_local,
        "sample_end_utc": t_end_utc,
        "elapsed_sec": round(time.monotonic() - t0, 3),
        "phase_timestamps_local": phase_times,
    }
    (out_dir / "session_meta.json").write_text(json.dumps(session_meta, indent=2, ensure_ascii=False), encoding="utf-8")

    if rc != 0:
        raise RuntimeError(f"Raw SBA OpenOCD failed rc={rc}:\n{full_log[-1000:]}")

    parsed = parse_raw_sba_log(full_log, read_specs)
    parsed["session_meta"] = session_meta
    return parsed


def run_unit_test():
    specs = [("MBA", 0x2000F000, 16), ("MBB", 0x2000F000, 16), ("PAGE", 0x00000000, 128)]
    tcl = build_tcl(specs)
    body = "\n".join(l for l in tcl.splitlines() if not l.strip().startswith("#"))
    assert "target create" not in body and "resume" not in body and "arp_examine" not in body
    assert "0x40000000" not in body and "0x000007b1" not in body.lower()

    syn = [
        "RAW_PHASE INIT_BEGIN",
        "RAW_PHASE INIT_DONE",
        "RAW_DMI_TRACE addr=0x10 data=0x80000001 op=2 tx=0x4200000006 rx=0x0000000000",
        "RAW_DMI_TRACE addr=0x11 data=0x00000000 op=1 tx=0x4400000001 rx=0x0000000000",
        "RAW_DMI_TRACE addr=0x00 data=0x00000000 op=0 tx=0x0000000000 rx=0x00010C0E08",
        "RAW_DMSTATUS=0x00430382",
        "RAW_DMI_TRACE addr=0x17 data=0x00221001 op=2 tx=0x5C00884006 rx=0x0000000000",
        "RAW_RA=0x000001F4",
    ]
    for i in range(16):
        syn.append(f"RAW_MBA {i} 0x{i:08X}")
    for i in range(16):
        syn.append(f"RAW_MBB {i} 0x{i:08X}")
    for i in range(128):
        syn.append(f"RAW_PAGE {i} 0x{i:08X}")
    syn.append("RAW_DMSTATUS_END=0x00430382")
    syn.append("RAW_SBA_DONE")
    p = parse_raw_sba_log("\n".join(syn), specs)
    assert p["dmi_audit"]["zero_resumereq_verified"] is True
    assert p["blocks"]["MBA"] == p["blocks"]["MBB"]
    assert len(p["blocks"]["PAGE"]) == 512
    print("[UNITTEST] raw_sba_sampler_v2 PASS (0 hardware calls).", flush=True)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        run_unit_test()
