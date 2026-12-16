"""CRC32 RevC Round 2 board runner using Zero-resumereq Raw-DMI SBA v2 single-session full trace.

Allows the independent read-only STM32 ST-Link monitor (xpack-openocd) to remain running continuously
across DAPLink insertion, Raw-SBA OpenOCD init, mailbox dual-read, and Raw-SBA OpenOCD exit,
while still strictly forbidding any concurrent CMSIS-DAP / tinyriscv OpenOCD / GDB / pyOCD process.
After Raw-SBA OpenOCD exits and STM32 stops cleanly, unconditionally restores V2C 64 KiB Flash.
"""

import json
import pathlib
import subprocess as sp
import sys
import time

sys.dont_write_bytecode = True

DEC14_SCRIPTS = pathlib.Path(r"D:\project\RISCV-63300\_analysis\cy63300_park_fix_20261214\scripts")
DEC15_SCRIPTS = pathlib.Path(r"D:\project\RISCV-63300\_analysis\cy63300_table8_20261215\scripts")
sys.path.insert(0, str(DEC14_SCRIPTS))
sys.path.insert(0, str(DEC15_SCRIPTS))

import raw_sba_sampler_v2 as sba
import step3_crc32_board as r1


def check_daplink_probe_idle(allow_stlink_stm32: bool = True):
    """Ensure no other CMSIS-DAP/GDB/pyOCD process is running. Optionally allow our read-only ST-Link STM32 monitor."""
    ps_cmd = (
        "Get-CimInstance Win32_Process | "
        "Where-Object { $_.Name -match 'openocd|pyocd|probe-rs|daplink|cmsis-dap|gdb' } | "
        "Select-Object ProcessId, Name, CommandLine | ConvertTo-Json -Compress"
    )
    out = sp.run(["powershell", "-NoProfile", "-Command", ps_cmd], capture_output=True, text=True, check=True, timeout=20).stdout.strip()
    if not out:
        return []
    data = json.loads(out)
    if isinstance(data, dict):
        data = [data]
    disallowed = []
    allowed_stm32 = []
    for p in data:
        cmd = (p.get("CommandLine") or "").lower()
        name = (p.get("Name") or "").lower()
        if allow_stlink_stm32 and "xpack-openocd" in cmd and "stlink.cfg" in cmd and "stm32f1x.cfg" in cmd:
            allowed_stm32.append(p)
        else:
            disallowed.append({"pid": p.get("ProcessId"), "name": name, "cmd": cmd})
    if disallowed:
        raise RuntimeError(f"Refusing DAPLink access: active conflicting debug process(es): {disallowed}")
    return allowed_stm32


def stop_stm32_monitor_if_present(stm32_dir: pathlib.Path, wait_post_exit_sec: float = 2.0):
    """Signal STM32 monitor to exit cleanly after debugger exit and wait for xpack-openocd to finish."""
    if not stm32_dir:
        return
    if wait_post_exit_sec > 0:
        time.sleep(wait_post_exit_sec)
    flag = stm32_dir / "end_stm32.flag"
    flag.write_text("stop\n", encoding="utf-8")
    deadline = time.monotonic() + 15.0
    while time.monotonic() < deadline:
        procs = check_daplink_probe_idle(allow_stlink_stm32=True)
        if not procs:
            return
        time.sleep(0.3)


def sample_raw_sba_v2(run_name: str, stm32_dir: pathlib.Path = None):
    page = r1.CRC_REVC_PAGE.read_bytes()
    audit = json.loads(r1.CRC_AUDIT_JSON.read_text(encoding="utf-8"))
    assert len(page) == 512 and r1.sha256_bytes(page) == audit["sha256_page"], "Candidate page SHA mismatch!"
    assert audit["strict_revc_tail_pass"], "Candidate page failed RevC tail check!"

    ref, cold, debug = r1.load_scaffold()
    active_stm32 = check_daplink_probe_idle(allow_stlink_stm32=True)
    print(f"[CHECK] DAPLink idle. Concurrent read-only STM32 ST-Link monitor count: {len(active_stm32)}", flush=True)

    run_dir = r1.BOARD_RUNS / run_name
    run, image, tcl, original = cold.existing_run(run_dir, page)
    assert (run / "program_verified.json").exists() and (run / "restore_pending.json").exists(), "Run not programmed!"

    where = run / "cold_raw_sba_v2"
    read_specs = [
        ("MBA", 0x2000F000, 16),
        ("MBB", 0x2000F000, 16),
        ("PAGE", 0x00000000, 128),
    ]
    res = None
    try:
        parsed = sba.run_raw_sba_session(where, read_specs, timeout_sec=120)
        mba = parsed["blocks"]["MBA"]
        mbb = parsed["blocks"]["MBB"]
        spage = parsed["blocks"]["PAGE"]
        (where / "mailbox_a.bin").write_bytes(mba)
        (where / "mailbox_b.bin").write_bytes(mbb)
        (where / "startup_page.bin").write_bytes(spage)

        res = r1.decode_mailbox(mba, mbb, spage, page)
        res["run_id"] = run_name
        res["candidate_sha256"] = r1.sha256_bytes(page)
        res["mailbox_a_sha256"] = r1.sha256_bytes(mba)
        res["mailbox_b_sha256"] = r1.sha256_bytes(mbb)
        res["startup_page_sha256"] = r1.sha256_bytes(spage)
        res["raw_sba_meta"] = {
            "dmstatus_start": parsed["dmstatus_start"],
            "dmstatus_end": parsed["dmstatus_end"],
            "raw_ra": parsed["raw_ra"],
            "dmi_audit": parsed["dmi_audit"],
        }
        res["session_meta"] = parsed["session_meta"]
        (run / "measurement_crc32_revC_r2_raw_sba.json").write_text(
            json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        print(json.dumps(res, indent=2, ensure_ascii=False), flush=True)
    finally:
        # Keep STM32 recording for 2s after sampling debugger exits, then stop STM32 cleanly before V2C restore
        if stm32_dir is not None:
            print("[STM32] Holding 2.5s post-debugger-exit before stopping STM32 capture...", flush=True)
            stop_stm32_monitor_if_present(stm32_dir, wait_post_exit_sec=2.5)
        ref.require_probe_idle()
        assert not debug(), "Active debug process detected before V2C restore!"
        cold.restore(run, tcl, original, image)
        print("[RESTORE] Unconditional V2C 64 KiB restore & 2/2 baseline verification DONE.", flush=True)
    return res


def main():
    if len(sys.argv) < 2:
        print("Usage: crc32_r2_runner.py <test|sample> [run_name] [--stm32-dir DIR] [--authorize-crc32-r2-sample]")
        sys.exit(2)
    action = sys.argv[1]
    if action == "test":
        sba.run_unit_test()
        r1.run_offline_unit_tests()
        check_daplink_probe_idle(allow_stlink_stm32=True)
        print("[UNITTEST] crc32_r2_runner PASS.", flush=True)
        return
    if action == "sample":
        if "--authorize-crc32-r2-sample" not in sys.argv:
            raise PermissionError("REFUSED: --authorize-crc32-r2-sample required!")
        run_name = sys.argv[2]
        stm32_dir = None
        if "--stm32-dir" in sys.argv:
            idx = sys.argv.index("--stm32-dir")
            stm32_dir = pathlib.Path(sys.argv[idx + 1])
        sample_raw_sba_v2(run_name, stm32_dir=stm32_dir)
        return
    raise ValueError(f"Unknown action: {action}")


if __name__ == "__main__":
    main()
