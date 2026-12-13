import concurrent.futures as cf
import difflib
import json
import os
import re
import struct
import subprocess as sp
import sys
import time
from pathlib import Path

ROOT = Path(r"D:\project\RISCV-63300\_analysis\table7_interrupt_repro")
GCC_BIN = Path(r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin")
IVERILOG_BIN = Path(r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin")

GCC = str(GCC_BIN / "riscv-none-embed-gcc.exe")
OBJCOPY = str(GCC_BIN / "riscv-none-embed-objcopy.exe")
OBJDUMP = str(GCC_BIN / "riscv-none-embed-objdump.exe")
SIZE = str(GCC_BIN / "riscv-none-embed-size.exe")
IVERILOG = str(IVERILOG_BIN / "iverilog.exe")
VVP = str(IVERILOG_BIN / "vvp.exe")


ENV = os.environ.copy()
ENV["PATH"] = f"{IVERILOG_BIN};{GCC_BIN};" + ENV.get("PATH", "")


def run_cmd(cmd, log_path=None, timeout=180):
    t0 = time.time()
    proc = sp.run(cmd, stdout=sp.PIPE, stderr=sp.STDOUT, text=True, timeout=timeout, env=ENV)
    dt = time.time() - t0
    if log_path:
        Path(log_path).write_text(f"# CMD: {' '.join(cmd)}\n# ELAPSED: {dt:.3f}s\n# RC: {proc.returncode}\n" + proc.stdout, encoding="utf-8")
    if proc.returncode != 0:
        raise RuntimeError(f"Command failed (rc={proc.returncode}): {' '.join(cmd)}\n{proc.stdout[-2000:]}")
    return proc.stdout, dt


def generate_patches():
    for tag in ("v3", "v7"):
        orig_dir = ROOT / "rtl" / f"{tag}_orig"
        fix_dir = ROOT / "rtl" / f"{tag}_irq"
        diffs = []
        for fn in ("clint.v", "tinyriscv.v"):
            a = (orig_dir / fn).read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
            b = (fix_dir / fn).read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
            diffs.extend(difflib.unified_diff(a, b, fromfile=f"{tag}_orig/{fn}", tofile=f"{tag}_irq/{fn}", n=3))
        (ROOT / "rtl" / f"{tag}_irq.patch.diff").write_text("".join(diffs), encoding="utf-8")
    print("[OK] Generated rtl/v3_irq.patch.diff and rtl/v7_irq.patch.diff")


def compile_simulators():
    specs = [
        ("sim_v3_orig_base",   ROOT / "rtl/v3_orig", ["-DBASE_MODE"]),
        ("sim_v3_orig_sehtag", ROOT / "rtl/v3_orig", []),
        ("sim_base",           ROOT / "rtl/v3_irq",  ["-DBASE_MODE"]),
        ("sim_v3_sehtag",      ROOT / "rtl/v3_irq",  []),
        ("sim_v7_sehtag",      ROOT / "rtl/v7_irq",  []),
    ]
    base_flags = [
        "-g2012", "-DCAP=8", "-DPOL=4",
        "-DHAT_ALLOC_MODE=3", "-DHAT_MATCH_MODE=2", "-DHAT_MATCH_WIDTH=16", "-DFREE_PIPE=1",
        "-s", "tb_table7_irq",
    ]
    for name, rtl_dir, extra in specs:
        vfiles = [str(p) for p in sorted(rtl_dir.glob("*.v")) if p.name != "defines.v"]
        out_vvp = ROOT / "build" / f"{name}.vvp"
        cmd = [IVERILOG] + base_flags + ["-I", str(rtl_dir)] + extra + ["-o", str(out_vvp), str(ROOT / "tb/tb_table7_irq.v")] + vfiles
        _, dt = run_cmd(cmd, ROOT / "logs" / f"compile_{name}.log")
        print(f"[OK] Compiled {name}.vvp in {dt:.2f}s")


def parse_isr_symbols(dis_text):
    """Extract exact timer_isr entry PC, first post-prologue body PC, prologue store count, and mret PC."""
    lines = dis_text.splitlines()
    in_isr = False
    isr_insns = []
    for line in lines:
        if re.match(r"^[0-9a-f]+\s+<timer_isr>:", line):
            in_isr = True
            continue
        if in_isr:
            if re.match(r"^[0-9a-f]+\s+<[^>]+>:", line):
                break
            m = re.match(r"^\s*([0-9a-f]+):\s+([0-9a-f]+)\s+(.+)$", line)
            if m:
                pc = int(m.group(1), 16)
                word = m.group(2)
                asm = m.group(3).strip()
                isr_insns.append((pc, word, asm))
    if not isr_insns:
        raise RuntimeError("Could not find <timer_isr> in disassembly!")
    isr_entry = isr_insns[0][0]
    isr_mret = None
    isr_body = None
    prologue_sw_cnt = 0
    # Prologue consists of initial sp decrement (addi sp,sp,-N) followed by stack saves (sw reg, off(sp)).
    # First instruction after prologue is the first non-sp-save instruction after index 0!
    for idx, (pc, word, asm) in enumerate(isr_insns):
        if asm.startswith("mret"):
            isr_mret = pc
        if isr_body is None and idx > 0:
            if re.match(r"^sw\s+\w+,\s*\d+\(sp\)", asm):
                prologue_sw_cnt += 1
            else:
                isr_body = pc
    if isr_body is None or isr_mret is None:
        raise RuntimeError(f"Failed to parse isr_body/mret from timer_isr: {isr_insns}")
    return {
        "isr_entry": isr_entry,
        "isr_body": isr_body,
        "isr_mret": isr_mret,
        "prologue_sw_cnt": prologue_sw_cnt,
        "isr_insn_cnt": len(isr_insns),
        "isr_disasm": [f"{pc:08x}: {word}  {asm}" for pc, word, asm in isr_insns],
    }


def compile_firmware(wl, mode, extra_defs=None, suffix=""):
    name = f"fw_wl{wl}_{mode}{suffix}"
    elf = ROOT / "build" / f"{name}.elf"
    binf = ROOT / "build" / f"{name}.bin"
    hexf = ROOT / "build" / f"{name}.hex"
    disf = ROOT / "build" / f"{name}.dis"
    defs = [f"-DWORKLOAD={wl}"]
    if mode == "base":
        defs.append("-DFW_BASE")
    if extra_defs:
        defs.extend(extra_defs)
    cmd = [
        GCC, "-nostdlib", "-ffreestanding", "-march=rv32im", "-mabi=ilp32", "-O2",
        "-Wall", "-Wextra", "-T", str(ROOT / "firmware/link.lds"),
    ] + defs + [
        "-o", str(elf),
        str(ROOT / "firmware/crt0.S"),
        str(ROOT / "firmware/table7_fw.c"),
    ]
    run_cmd(cmd, ROOT / "logs" / f"gcc_{name}.log")
    run_cmd([OBJCOPY, "-O", "binary", str(elf), str(binf)])
    dis, _ = run_cmd([OBJDUMP, "-d", str(elf)])
    disf.write_text(dis, encoding="utf-8")
    sz_out, _ = run_cmd([SIZE, str(elf)])

    raw = binf.read_bytes()
    if len(raw) % 4 != 0:
        raw += b"\x00" * (4 - (len(raw) % 4))
    words = [f"{w[0]:08x}\n" for w in struct.iter_unpack("<I", raw)]
    hexf.write_text("".join(words), encoding="utf-8")

    info = parse_isr_symbols(dis)
    info["name"] = name
    info["wl"] = wl
    info["mode"] = mode
    info["hex"] = str(hexf)
    info["bin_bytes"] = len(raw)
    info["size_text"] = sz_out.strip()
    return info


def run_sim(vvp_name, fw_info, cfg_label, wl_label, target_irqs, period=240, jitter=40, seed=10001,
            max_cyc=5000000, csv_path=None, vcd_path=None, vcd_start=-1, vcd_end=-1, log_path=None, timeout=180):
    cmd = [
        VVP, str(ROOT / "build" / f"{vvp_name}.vvp"),
        f"+ROM={fw_info['hex']}",
        f"+CFG={cfg_label}",
        f"+WL={wl_label}",
        f"+ISR_ENTRY={fw_info['isr_entry']:x}",
        f"+ISR_BODY={fw_info['isr_body']:x}",
        f"+ISR_MRET={fw_info['isr_mret']:x}",
        f"+TARGET_IRQS={target_irqs}",
        f"+PERIOD={period}",
        f"+JITTER={jitter}",
        f"+SEED={seed}",
        f"+MAXCYC={max_cyc}",
    ]
    if csv_path:
        cmd.append(f"+CSV={csv_path}")
    if vcd_path:
        cmd.append(f"+VCD={vcd_path}")
        if vcd_start >= 0:
            cmd.append(f"+VCD_START_IRQ={vcd_start}")
            cmd.append(f"+VCD_END_IRQ={vcd_end}")
    out, dt = run_cmd(cmd, log_path=log_path, timeout=timeout)
    return out, dt


def main():
    generate_patches()
    compile_simulators()

    fw_meta = {}
    for wl in range(10):
        for mode in ("base", "sehtag"):
            info = compile_firmware(wl, mode)
            fw_meta[f"wl{wl}_{mode}"] = info
            if wl == 0:
                print(f"[FW] {info['name']}: {info['bin_bytes']} B, entry=0x{info['isr_entry']:x}, "
                      f"body=0x{info['isr_body']:x}, mret=0x{info['isr_mret']:x}, prologue_sw={info['prologue_sw_cnt']}")

    # Extra firmware with INIT_MSTATUS=0x88 to isolate untouched-V3 mid-freeze bug separately from MPIE bug
    fw_orig_mpie = compile_firmware(0, "sehtag", extra_defs=["-DINIT_MSTATUS=0x88u"], suffix="_mpie88")
    fw_meta["wl0_sehtag_mpie88"] = fw_orig_mpie

    (ROOT / "build" / "fw_meta.json").write_text(json.dumps(fw_meta, indent=2), encoding="utf-8")
    print("\n--- timer_isr disassembly (wl0_sehtag) ---")
    for line in fw_meta["wl0_sehtag"]["isr_disasm"]:
        print(" ", line)

    print("\n=== STAGE 0: Untouched Original V3 RTL Interrupt Audit ===")
    # 0a: Untouched V3 BASE with standard mstatus=0x08 (MIE=1, MPIE=0) -> proves MPIE bug causes 2nd IRQ hang!
    out0a, dt0a = run_sim(
        "sim_v3_orig_base", fw_meta["wl0_base"], "v3_orig_base", "wl0_mpie_bug",
        target_irqs=10, period=240, jitter=40, seed=101, max_cyc=20000,
        log_path=ROOT / "logs/stage0a_orig_base_mpie_bug.log",
    )
    print(f"[Stage 0a orig_base mstatus=0x08] ({dt0a:.2f}s):", out0a.strip().splitlines()[-1])

    # 0b: Untouched V3 SEHTAG with mstatus=0x88 (bypassing MPIE bug) -> exposes mid-freeze CLINT corruption!
    out0b, dt0b = run_sim(
        "sim_v3_orig_sehtag", fw_meta["wl0_sehtag_mpie88"], "v3_orig_sehtag", "wl0_freeze_bug",
        target_irqs=200, period=120, jitter=40, seed=102, max_cyc=100000,
        csv_path=str(ROOT / "data/stage0b_orig_sehtag_freeze_bug.csv"),
        log_path=ROOT / "logs/stage0b_orig_sehtag_freeze_bug.log",
    )
    print(f"[Stage 0b orig_sehtag mstatus=0x88] ({dt0b:.2f}s):", out0b.strip().splitlines()[-1])

    print("\n=== STAGE 1: Smoke Tests (100 & 1,000 IRQs) on Patched IRQ-Safe RTL ===")
    smoke_jobs = [
        ("sim_base",      "wl0_base",   "base",      100,  240, 40, 2001),
        ("sim_v3_sehtag", "wl0_sehtag", "sehtag_v3", 100,  240, 40, 2001),
        ("sim_v7_sehtag", "wl0_sehtag", "sehtag_v7", 100,  240, 40, 2001),
        ("sim_base",      "wl0_base",   "base",      1000, 240, 40, 2002),
        ("sim_v3_sehtag", "wl0_sehtag", "sehtag_v3", 1000, 240, 40, 2002),
        ("sim_v7_sehtag", "wl0_sehtag", "sehtag_v7", 1000, 240, 40, 2002),
    ]
    def _run_smoke(job):
        vvp, fk, cfg, n, per, jit, sd = job
        csv_p = ROOT / "data" / f"smoke_{cfg}_n{n}.csv"
        log_p = ROOT / "logs" / f"smoke_{cfg}_n{n}.log"
        out, dt = run_sim(vvp, fw_meta[fk], cfg, "wl0", n, per, jit, sd, max_cyc=n*500, csv_path=str(csv_p), log_path=log_p)
        return cfg, n, dt, out.strip().splitlines()[-1]

    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        for cfg, n, dt, summary in ex.map(_run_smoke, smoke_jobs):
            print(f"[Smoke {cfg:9s} N={n:4d}] ({dt:5.2f}s): {summary}")


if __name__ == "__main__":
    main()
