"""Unified Batch 3 Physical Chip Runner (Preflight / Multi-Page Program / Zero-resumereq Raw-SBA v2 Sample / Unconditional V2C Restore).

Reuses the exact silicon-proven scaffold from Batch 1 & Batch 2:
  - adpcm        (2,048 B, Pages 0..3,  magic=0x41445032, park=0x7F4, dumps full 4,000 B ENC + full 16,000 B DEC)
  - stringsearch (1,536 B, Pages 0..2,  magic=0x53533238, park=0x5F4)
  - blowfish     (6,144 B, Pages 0..11, magic=0x42463234, park=0x17F4, dumps full 16,384 B ENC + full 16,384 B DEC)
"""

import hashlib
import json
import pathlib
import struct
import sys
import time

sys.dont_write_bytecode = True

DEC14_SCRIPTS = pathlib.Path(r"D:\project\RISCV-63300\_analysis\cy63300_park_fix_20261214\scripts")
DEC15_SCRIPTS = pathlib.Path(r"D:\project\RISCV-63300\_analysis\cy63300_table8_20261215\scripts")
SCAFFOLD_LIB = pathlib.Path(r"C:\Users\24796\Documents\组\CY63300_内存安全首轮\sehtag_behavior_probe_20261201")
sys.path.insert(0, str(DEC14_SCRIPTS))
sys.path.insert(0, str(DEC15_SCRIPTS))

import crc32_r2_runner as c2  # type: ignore
import raw_sba_sampler_v2 as sba  # type: ignore

WORK = pathlib.Path(__file__).resolve().parent
EXPECTED_V2C_SHA = "08e4c87c985e56ce9beb09fd967dd7b4ad3b602dcd62f3a4a1002c64ddb4098a"
HASHES = {"09":0xeeb599e5,"10":0x46d30985,"17":0xa76ce559,"18":0xd1d5debb}
TASKS={}
for k in HASHES:
    p=WORK/k/"board.bin"
    z=p.stat().st_size
    audit=json.loads((p.parent/"audit.json").read_text())
    assert audit["all_ok"] and hashlib.sha256(p.read_bytes()).hexdigest()==audit["sha256"]
    TASKS[k]=dict(bin=p,size=z,pages=z//512,magic=0x54423800+int(k),park_off=z-12,extra_dumps=[])


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def load_scaffold(runs_dir: pathlib.Path, img_size: int):
    sys.path.insert(0, str(SCAFFOLD_LIB))
    import run_board_v5_tcu_flow as ref  # type: ignore
    cold, debug = ref._load_board_scaffold()
    import board  # type: ignore
    cold.ROOT = runs_dir
    runs_dir.mkdir(parents=True, exist_ok=True)
    assert cold.board.PAGE == 512
    assert cold.board.EXPECTED.lower() == EXPECTED_V2C_SHA
    assert sha256_bytes(board.TCL.read_bytes()) == "55b0279b35911da1082885e615f007898ec764ee5d2503f1d5930c93d3bea560"

    assert img_size % 512 == 0 and 512 <= img_size <= 8192
    pages = img_size // 512
    end_hex = f"0x{img_size:08X}"
    base_txt = board.TCL.read_text(encoding="utf-8")
    old_guard = "if {$trigger != 0 && $trigger != 0x200 && $trigger != 0x400 && $trigger != 0x600 && $trigger != 0x800}"
    assert old_guard in base_txt
    new_cond = " && ".join(("$trigger != 0" if p == 0 else f"$trigger != 0x{p*512:x}") for p in range(pages))
    new_guard = f"if {{{new_cond}}}"
    multi = (
        base_txt
        .replace(old_guard, new_guard)
        .replace("0x00000A00", end_hex)
        .replace("0x00000A8C", end_hex)
        .replace("bytes=2700", f"bytes={img_size}")
    )
    assert new_guard in multi
    assert f"V160B_PROGRAM_BEGIN address=0x0 bytes={img_size}" in multi
    return ref, cold, debug, board, multi


def main():
    if len(sys.argv) < 3:
        print("Usage: batch3_board_runner.py <preflight|program|sample|restore> <task> [run_name] [--stm32-dir DIR] [--authorize-write|--authorize-sample]")
        sys.exit(2)
    action, task = sys.argv[1], sys.argv[2]
    assert task in TASKS, f"Unknown task: {task}"
    cfg = TASKS[task]
    img = cfg["bin"].read_bytes()
    sz = cfg["size"]
    pages = cfg["pages"]
    assert len(img) == sz, f"Image size {len(img)} != {sz}"

    runs_dir = WORK / task / "board_runs"
    ref, cold, debug, board, multi_tcl = load_scaffold(runs_dir, sz)
    hw = cold.board

    if action == "preflight":
        ref.require_probe_idle()
        assert not debug(), "Active debug process detected!"
        assert not list(WORK.rglob("restore_pending.json")), "Pending restore found!"
        cold.preflight(img)
        latest = sorted(p for p in runs_dir.iterdir() if p.is_dir())[-1]
        orig = (latest / "preflight_flash" / "readback.bin").read_bytes()
        assert len(orig) == 65536 and sha256_bytes(orig) == EXPECTED_V2C_SHA
        if sz > 512:
            assert orig[512:sz] == b"\xff" * (sz - 512), f"Pages 1..{pages-1} are NOT blank 0xFF!"
        meta = {
            "task": task, "run_id": latest.name, "size": sz, "pages": pages,
            "addr_range": f"0x00000000..0x{sz - 1:08X}",
            "candidate_path": str(cfg["bin"]),
            "candidate_sha256": sha256_bytes(img),
            "v2c_backup_sha256": EXPECTED_V2C_SHA,
            "extra_pages_blank_ff": True,
        }
        (latest / "batch3_preflight_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        print(f"[PREFLIGHT PASS] task={task} run={latest.name} size={sz}B pages=0..{pages-1} cand_sha={meta['candidate_sha256']} v2c_ok=True extra_ff=True", flush=True)
        return

    run_dir = runs_dir / sys.argv[3]
    run, image, _, orig = cold.existing_run(run_dir, img)
    if sz > 512:
        assert orig[512:sz] == b"\xff" * (sz - 512)
    single_tcl = run / "restore512.tcl"
    prog_tcl = run / f"prog_{sz}.tcl"
    journal = run / "restore_pending.json"

    def snapshot(name):
        return hw.run_phase(run, prog_tcl, image, name, "snapshot", 65536)

    def erase_page(offset, cur_prefix):
        assert offset in range(0, sz, 512) and len(cur_prefix) == sz
        j = next(k for k in range(offset, offset + 512, 4) if cur_prefix[k:k+4] != b"\xff" * 4)
        res = hw.run_phase(
            run, prog_tcl, image, f"erase_{offset}", "erase", sz,
            trigger=offset, sentinel=(j, int.from_bytes(cur_prefix[j:j+4], "little")),
        )
        assert res == cur_prefix[:offset] + b"\xff" * 512 + cur_prefix[offset+512:], f"Erase verify mismatch at {offset}"
        return res

    def do_restore():
        assert journal.exists(), "No restore_pending.json!"
        ref.require_probe_idle()
        assert not debug(), "Active debug process before restore!"
        cur = snapshot("before_restore_flash")
        assert cur[sz:] == orig[sz:], f"Bytes outside Pages 0..{pages-1} changed!"
        data = cur[:sz]
        for off in range(sz - 512, 0, -512):
            if data[off:off+512] != b"\xff" * 512:
                data = erase_page(off, data)
        if sz > 512:
            assert data[512:] == orig[512:sz], "Extra pages did not restore to blank 0xFF!"
        cold.recovery.RUN, cold.recovery.JOURNAL = run, journal
        cold.recovery.restore(orig, single_tcl)
        print(f"[RESTORE PASS] task={task} run={run.name} Pages 0..{pages-1} -> V2C 64 KiB & 2/2 baseline DONE.", flush=True)

    if action == "restore":
        do_restore()
        return

    if action == "program":
        full_rtl=cfg["bin"].parent/"tinyriscv_std.json"
        if full_rtl.exists():
            rtl=json.loads(full_rtl.read_text())
            assert rtl["ok"] and rtl["mb"]["0"]==cfg["magic"] and rtl["mb"]["2"]==HASHES[task] and rtl["mb"]["5"]==1 and rtl["mb"]["3"]>0
        else:
            assert task=="10"
            for base in (0,0x80000,0x100000):
                iss=json.loads((cfg["bin"].parent/f"iss_{base:x}.json").read_text())
                assert iss["err"]==0 and [iss["mb"][str(n)] for n in (0,1,2,5)]==[cfg["magic"],base,HASHES[task],1]
            assert "pass=1 res=0x46d30985 csr_cyc=226898689" in (WORK/"b2_rtl.log").read_text()
            for model in ("tinyriscv_std","fanglongrui_tag"):
                rtl=json.loads((WORK/"basicmath_smoke/10"/(model+".json")).read_text())
                assert rtl["ok"] and rtl["mb"]["0"]==cfg["magic"] and rtl["mb"]["2"]==0x0084f3fc and rtl["mb"]["5"]==1 and rtl["mb"]["3"]>0
        backups = sorted(p for p in runs_dir.iterdir() if p.is_dir() and (p/"batch3_preflight_meta.json").exists())
        assert len(backups)>=2 and backups[-1]==run
        for b in backups[-2:]:
            assert (b/"preflight_flash/readback.bin").read_bytes()==orig
        if "--authorize-write" not in sys.argv:
            raise PermissionError("REFUSED: --authorize-write required!")
        ref.require_probe_idle()
        assert not debug(), "Active debug process!"
        assert not list(WORK.rglob("restore_pending.json")), "Pending restore found!"
        prog_tcl.write_text(multi_tcl, encoding="utf-8")
        single_tcl.write_text(board.flash_tcl(512), encoding="utf-8")
        cold.claim(run / "program_started.json", {"image_sha256": sha256_bytes(img), "backup_sha256": sha256_bytes(orig)})
        hw.run_ocd(run / "live_prefix", f'dump_image "@OUT@/prefix.bin" 0 {sz}\necho "Q_DONE"')
        assert (run / "live_prefix" / "prefix.bin").read_bytes() == orig[:sz]
        cold.claim(journal, {"image_sha256": sha256_bytes(img), "backup_sha256": sha256_bytes(orig)})
        try:
            assert erase_page(0, orig[:sz]) == b"\xff" * sz
            assert image.read_bytes() == img
            prog_rb = hw.run_phase(
                run, prog_tcl, image, "programmed", "program", sz,
                sentinel=(0, 0xFFFFFFFF), program_bytes=sz,
            )
            assert prog_rb == img
            full_rb = snapshot("diagnostic_image")
            assert full_rb == img + orig[sz:]
            cold.claim(run / "program_verified.json", {"diagnostic_full_sha256": sha256_bytes(full_rb)})
            print(f"[PROGRAM PASS] task={task} run={run.name} {sz} B (Pages 0..{pages-1}) programmed & full 64 KiB verified cleanly.", flush=True)
        except BaseException:
            if journal.exists():
                do_restore()
            raise
        return

    if action == "sample":
        if "--authorize-sample" not in sys.argv:
            raise PermissionError("REFUSED: --authorize-sample required!")
        assert (run / "program_verified.json").exists() and journal.exists()
        stm32_dir = None
        if "--stm32-dir" in sys.argv:
            stm32_dir = pathlib.Path(sys.argv[sys.argv.index("--stm32-dir") + 1])

        active_stm32 = c2.check_daplink_probe_idle(allow_stlink_stm32=True)
        print(f"[CHECK] DAPLink idle. Concurrent read-only STM32 monitor count: {len(active_stm32)}", flush=True)

        where = run / "cold_raw_sba_v2"
        read_specs = [
            ("MBA", 0x2000F000, 20),
            ("MBB", 0x2000F000, 20),
            ("EXA", 0x2000F100, 32),
            ("IMG", 0x00000000, sz // 4),
        ]
        for tag, addr, nwords, _ in cfg["extra_dumps"]:
            read_specs.append((tag, addr, nwords))

        try:
            parsed = sba.run_raw_sba_session(where, read_specs, timeout_sec=600)
            mba = parsed["blocks"]["MBA"]
            mbb = parsed["blocks"]["MBB"]
            exa = parsed["blocks"]["EXA"]
            img_rb = parsed["blocks"]["IMG"]
            (where / "mailbox_a.bin").write_bytes(mba)
            (where / "mailbox_b.bin").write_bytes(mbb)
            (where / "ext_mailbox.bin").write_bytes(exa)
            (where / f"startup_image_{sz}.bin").write_bytes(img_rb)

            extra_hashes = {}
            for tag, addr, nwords, fname in cfg["extra_dumps"]:
                rb = parsed["blocks"][tag]
                (where / fname).write_bytes(rb)
                extra_hashes[fname] = {
                    "addr": f"0x{addr:08X}",
                    "bytes": len(rb),
                    "sha256": sha256_bytes(rb),
                }

            mb = struct.unpack("<20I", mba)
            ex = struct.unpack("<32I", exa)
            entry = mb[1]
            res = {
                "task": task, "run_id": run.name,
                "dual_read_match": (mba == mbb),
                "startup_image_match": (img_rb == img),
                "candidate_sha256": sha256_bytes(img),
                "startup_image_sha256": sha256_bytes(img_rb),
                "mailbox_a_sha256": sha256_bytes(mba),
                "mailbox_b_sha256": sha256_bytes(mbb),
                "ext_mailbox_sha256": sha256_bytes(exa),
                "extra_dumps": extra_hashes,
                "magic": f"0x{mb[0]:08X}",
                "magic_ok": mb[0] == cfg["magic"],
                "entry": f"0x{entry:08X}",
                "entry_valid": entry in (0,0x80000,0x100000),
                "checksum": f"0x{mb[2]:08x}",
                "inner_cycles": mb[3],
                "result_word": mb[5],
                "valid": (mba==mbb and img_rb==img and mb[0]==cfg["magic"]
                          and entry in (0,0x80000,0x100000) and mb[2]==HASHES[task]
                          and mb[5]==1 and mb[3]>0 and int(parsed["raw_ra"],16)==entry+cfg["park_off"]),
                "raw_mb_words_hex": [f"0x{w:08X}" for w in mb],
                "raw_ex_words_hex": [f"0x{w:08X}" for w in ex],
                "raw_ex_words_u32": list(ex),
                "raw_sba_meta": {
                    "dmstatus_start": parsed["dmstatus_start"],
                    "dmstatus_end": parsed["dmstatus_end"],
                    "raw_ra": parsed["raw_ra"],
                    "dmi_audit": parsed["dmi_audit"],
                },
                "session_meta": parsed["session_meta"],
            }
            (run / f"measurement_{task}_raw_sba.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
            print(json.dumps(res, indent=2), flush=True)
        finally:
            if stm32_dir is not None:
                print("[STM32] Holding 2.5s post-debugger-exit before stopping STM32 capture...", flush=True)
                time.sleep(2.5)
                (stm32_dir / "stop.flag").write_text("stop\n", encoding="utf-8")
                c2.stop_stm32_monitor_if_present(stm32_dir, wait_post_exit_sec=0.5)
            do_restore()
        return

    raise ValueError(f"Unknown action: {action}")


if __name__ == "__main__":
    main()



