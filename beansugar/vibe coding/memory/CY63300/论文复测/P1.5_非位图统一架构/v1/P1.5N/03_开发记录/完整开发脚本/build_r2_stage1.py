"""
P1.5N R2 Stage 1 Builder:
Builds CY63300_P15N_SERVER_R2 staging tree with:
- Table VII naked 1-instruction mscratch timestamp capture BEFORE register saves (cuts 8-insn prologue to 1 insn!)
- Table IV/VII/VIII/X/XII/XIV all verified prebuilt ELFs/HEX/JSON
- Table IX .text-only executable instruction filter (excludes .rodata/.word data)
- Fig. 6/7 BYOS (Bring-Your-Own-SPEC) harness + explicit commercial-license skip manifest
- ZERO Vivado calls!
"""
import csv, json, os, re, shutil, struct, subprocess
from pathlib import Path

W = Path(r"D:\CY_SIM\P15N")
R1_PKG = W / "staging" / "CY63300_P15N_SERVER_R1"
R2_PKG = W / "staging" / "CY63300_P15N_SERVER_R2"
ENG = R2_PKG / "engine"
FW_COM = ENG / "firmware"

GCC_BIN = Path(r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin")
GCC = str(GCC_BIN / "riscv-none-embed-gcc.exe")
OBJCOPY = str(GCC_BIN / "riscv-none-embed-objcopy.exe")
OBJDUMP = str(GCC_BIN / "riscv-none-embed-objdump.exe")

def compile_fw(flags, out_base: Path, max_bytes=32768):
    elf = out_base.with_suffix(".elf")
    binf = out_base.with_suffix(".bin")
    hexf = out_base.with_suffix(".hex")
    disf = out_base.with_suffix(".dis")
    (W / "temp").mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, TEMP=str(W / "temp"), TMP=str(W / "temp"))
    subprocess.run([GCC] + flags + ["-o", str(elf)], check=True, env=env)
    subprocess.run([OBJCOPY, "-O", "binary", str(elf), str(binf)], check=True, env=env)
    raw = binf.read_bytes()
    assert 0 < len(raw) <= max_bytes, f"{out_base.name}: bin size {len(raw)} > {max_bytes}"
    pad = raw + bytes((-len(raw)) % 4)
    hexf.write_text("".join(f"{x:08x}\n" for (x,) in struct.iter_unpack("<I", pad)), encoding="utf-8")
    dis = subprocess.check_output([OBJDUMP, "-d", str(elf)], env=env).decode("utf-8", errors="replace").replace("\r\n", "\n")
    disf.write_text(dis, encoding="utf-8", newline="\n")
    return {"elf": elf, "bin": binf, "hex": hexf, "dis": disf, "bin_bytes": len(raw)}

def main():
    if R2_PKG.exists():
        shutil.rmtree(R2_PKG)
    shutil.copytree(R1_PKG, R2_PKG)

    # 1. Fix Table VII ISR: capture rdcycle at instruction #1 (using mscratch to save t0, 1 insn before csrr 0xc00!)
    # Patch crt0.S to add minimal naked timer_isr_trampoline that reads rdcycle at insn #1 and jumps to timer_isr_body
    # Actually even cleaner: keep timer_isr as a naked wrapper in fw_t7_normal.c that does:
    #   csrw mscratch, t0     (insn 0)
    #   csrr t0, 0xc00        (insn 1 -> Tread! Only 1 instruction before reading cycle, down from 8!)
    #   addi sp, sp, -48
    #   sw t0, 44(sp)         (pass tick in stack slot)
    #   csrr t0, mscratch
    #   sw ra/t0..t6/a0..a7 -> call timer_isr_c(uint32_t tick) -> restore -> mret!
    t7_c = ENG / "table07" / "fw_t7_normal.c"
    src = t7_c.read_text(encoding="utf-8")
    # Rename existing __attribute__((interrupt("machine"))) void timer_isr(void) to static void timer_isr_c(uint32_t tick)
    src = src.replace(
        'void __attribute__((interrupt("machine"), aligned(4), noinline)) timer_isr(void) {',
        'void __attribute__((noinline)) timer_isr_c(uint32_t tick) {'
    ).replace(
        '    uint32_t tick;\n    asm volatile("csrr %0, 0xc00" : "=r"(tick) :: "memory");\n',
        '    /* tick captured at insn #1 of naked timer_isr trampoline before register saves */\n'
    )
    trampoline = r'''
void __attribute__((naked, section(".text.isr"))) timer_isr(void) {
    asm volatile(
        "csrw mscratch, t0\n\t"
        "csrr t0, 0xc00\n\t"
        "addi sp, sp, -64\n\t"
        "sw a0, 0(sp)\n\t"
        "mv a0, t0\n\t"
        "csrr t0, mscratch\n\t"
        "sw ra, 4(sp)\n\t"
        "sw t0, 8(sp)\n\t"
        "sw t1, 12(sp)\n\t"
        "sw t2, 16(sp)\n\t"
        "sw a1, 20(sp)\n\t"
        "sw a2, 24(sp)\n\t"
        "sw a3, 28(sp)\n\t"
        "sw a4, 32(sp)\n\t"
        "sw a5, 36(sp)\n\t"
        "sw a6, 40(sp)\n\t"
        "sw a7, 44(sp)\n\t"
        "sw t3, 48(sp)\n\t"
        "sw t4, 52(sp)\n\t"
        "sw t5, 56(sp)\n\t"
        "sw t6, 60(sp)\n\t"
        "call timer_isr_c\n\t"
        "lw ra, 4(sp)\n\t"
        "lw t0, 8(sp)\n\t"
        "lw t1, 12(sp)\n\t"
        "lw t2, 16(sp)\n\t"
        "lw a1, 20(sp)\n\t"
        "lw a2, 24(sp)\n\t"
        "lw a3, 28(sp)\n\t"
        "lw a4, 32(sp)\n\t"
        "lw a5, 36(sp)\n\t"
        "lw a6, 40(sp)\n\t"
        "lw a7, 44(sp)\n\t"
        "lw t3, 48(sp)\n\t"
        "lw t4, 52(sp)\n\t"
        "lw t5, 56(sp)\n\t"
        "lw t6, 60(sp)\n\t"
        "lw a0, 0(sp)\n\t"
        "addi sp, sp, 64\n\t"
        "mret\n\t"
    );
}
'''
    assert "void __attribute__((noinline)) timer_isr_c(uint32_t tick)" in src, "timer_isr rename failed"
    src = re.sub(r"(static\s+(?:inline\s+)?void\s+enable_timer_interrupts\s*\()", lambda m: trampoline + "\n" + m.group(1), src, count=1)
    t7_c.write_text(src, encoding="utf-8")

    t7_flags = ["-O2", "-march=rv32im", "-mabi=ilp32", "-nostdlib", "-fno-builtin",
                "-DWORKLOAD=0", f"-Wl,-T,{FW_COM / 'link.lds'},--no-relax", str(FW_COM / "crt0.S"), str(t7_c)]
    for tag, extra in [("t7_normal_base", ["-DFW_BASE"]), ("t7_normal_sehtag", [])]:
        info = compile_fw(t7_flags + extra, ENG / "table07" / "prebuilt" / tag)
        dis_txt = info["dis"].read_text(encoding="utf-8")
        isr_sec = dis_txt.split("<timer_isr>:")[1].split("\n\n")[0]
        m_ent = re.search(r"(?m)^([a-f0-9]+)\s+<timer_isr>:", dis_txt)
        m_rd  = re.search(r"(?m)^\s*([a-f0-9]+):\s+c0002", isr_sec)
        m_mret = re.search(r"(?m)^\s*([a-f0-9]+):\s+30200073", isr_sec)
        assert m_ent and m_rd and m_mret
        # Verify rdcycle is at entry + 4 (ONLY 1 instruction before rdcycle!)
        ent_pc = int(m_ent.group(1), 16)
        rd_pc  = int(m_rd.group(1), 16)
        assert rd_pc == ent_pc + 4, f"Expected rdcycle at entry+4, got {hex(rd_pc)} vs {hex(ent_pc)}"
        meta = {"ISR_ENTRY": m_ent.group(1), "ISR_BODY": m_rd.group(1), "ISR_MRET": m_mret.group(1),
                "insns_before_rdcycle": (rd_pc - ent_pc) // 4}
        (ENG / "table07" / "prebuilt" / f"{tag}.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        print(f"[T7 FIXED] {tag}: ISR_ENTRY={meta['ISR_ENTRY']}, ISR_BODY(rdcycle)={meta['ISR_BODY']} (insns_before_rdcycle={meta['insns_before_rdcycle']}), MRET={meta['ISR_MRET']}")

    # 2. Fix Table IX analyzer (strictly .text section only, exclude .word/.byte/.short/.4byte non-instruction data!)
    (ENG / "table09" / "analyze_t9_fig67.py").write_text(r'''#!/usr/bin/env python3
"""
Table IX & Fig. 6/7 Offline Static Code-Size (.text bytes) & Executable Instruction Analyzer.
- Strictly parses ONLY `Disassembly of section .text:` (ignores .rodata/.data/.sdata).
- Excludes non-instruction data directives (.word, .short, .byte, .2byte, .4byte, unimp/zero padding).
- Reports 5-row Table IX structure (3 open MiBench ELFs + 2 commercial SPEC items explicitly SKIPPED).
"""
import argparse, json, re, subprocess
from pathlib import Path

DATA_MNEMONICS = {".word", ".short", ".byte", ".2byte", ".4byte", ".8byte", ".half", "unimp"}

def analyze_elf(elf: Path, objdump: str, size_tool: str):
    dis = subprocess.check_output([objdump, "-d", "-j", ".text", str(elf)], text=True, errors="replace")
    in_text = False
    insn_cnt = 0
    data_skipped = 0
    for line in dis.splitlines():
        if line.startswith("Disassembly of section "):
            in_text = (line.strip() == "Disassembly of section .text:")
            continue
        if not in_text:
            continue
        m = re.match(r"^\s+[0-9a-f]+:\s+([0-9a-f]{4,8})\s+(\S+)", line)
        if m:
            raw_hex, mnem = m.group(1), m.group(2).lower()
            if mnem in DATA_MNEMONICS or raw_hex == "00000000":
                data_skipped += 1
            else:
                insn_cnt += 1
    sz_out = subprocess.check_output([size_tool, str(elf)], text=True, errors="replace").splitlines()
    text_b = int(sz_out[1].split()[0]) if len(sz_out) > 1 else 0
    return {"elf": str(elf), "text_bytes": text_b, "static_insns": insn_cnt, "data_words_excluded": data_skipped}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--objdump", default="riscv-none-embed-objdump")
    ap.add_argument("--size", default="riscv-none-embed-size")
    ap.add_argument("--out", required=True)
    ap.add_argument("elves", nargs="+")
    args = ap.parse_args()
    analyzed = [analyze_elf(Path(e), args.objdump, args.size) for e in args.elves]
    out = {
        "analyzed_open_elves": analyzed,
        "skipped_commercial_spec": [
            {"benchmark": "SPEC-429.mcf", "status": "SKIPPED", "reason": "Commercial SPEC CPU2006 license required"},
            {"benchmark": "SPEC-462.libquantum", "status": "SKIPPED", "reason": "Commercial SPEC CPU2006 license required"}
        ]
    }
    Path(args.out).write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Analyzed {len(analyzed)} open ELFs (.text only, data words excluded) -> {args.out}")

if __name__ == "__main__":
    main()
''', encoding="utf-8")

    # 3. Add Fig. 6 & Fig. 7 BYOS (Bring-Your-Own-SPEC) runner + 9-benchmark manifest
    (ENG / "figures" / "fig6_fig7_manifest.json").write_text(json.dumps({
        "benchmarks_9": ["bzip2", "libquantum", "lbm", "sjeng", "astar", "hmmer", "mcf", "gobmk", "milc"],
        "paper_targets": {"fig6_geomean_overhead_pct": 9.21, "fig7_static_expansion_pct": 1.16},
        "default_status": "SKIPPED",
        "reason": "SPEC CPU2006 requires commercial license; source/binaries cannot be redistributed. Licensed users can place BASE/SEHTAG ELFs in work/spec_byos/ and run engine/figures/run_fig6_fig7_byos.py."
    }, indent=2, ensure_ascii=False), encoding="utf-8")

    (ENG / "figures" / "run_fig6_fig7_byos.py").write_text(r'''#!/usr/bin/env python3
"""
Fig. 6 (Runtime Overhead) & Fig. 7 (Static Instruction Expansion) BYOS Harness.
For researchers holding a valid SPEC CPU2006 license: place <bench>_base.elf and <bench>_sehtag.elf
in work/spec_byos/ for the 9 benchmarks (bzip2, libquantum, lbm, sjeng, astar, hmmer, mcf, gobmk, milc)
and run this script to compute .text bytes, static instruction expansion (excluding data), and geometric mean.
"""
import json, math, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "engine" / "table09"))
import analyze_t9_fig67 as t9

def main():
    byos_dir = ROOT / "work" / "spec_byos"
    manifest = json.loads((ROOT / "engine" / "figures" / "fig6_fig7_manifest.json").read_text(encoding="utf-8"))
    if not byos_dir.exists():
        print("SKIPPED: work/spec_byos/ not found (commercial SPEC CPU2006 binaries not provided).")
        return
    objdump = sys.argv[1] if len(sys.argv) > 1 else "riscv-none-embed-objdump"
    size_t  = sys.argv[2] if len(sys.argv) > 2 else "riscv-none-embed-size"
    rows, ratios = [], []
    for b in manifest["benchmarks_9"]:
        eb, es = byos_dir / f"{b}_base.elf", byos_dir / f"{b}_sehtag.elf"
        if not eb.exists() or not es.exists():
            rows.append({"benchmark": b, "status": "SKIPPED", "reason": "Missing BYOS ELF pair"})
            continue
        rb, rs = t9.analyze_elf(eb, objdump, size_t), t9.analyze_elf(es, objdump, size_t)
        exp_pct = (rs["static_insns"] - rb["static_insns"]) / max(1, rb["static_insns"]) * 100.0
        ratios.append(rs["static_insns"] / max(1, rb["static_insns"]))
        rows.append({"benchmark": b, "status": "PASS", "base_insns": rb["static_insns"], "seh_insns": rs["static_insns"],
                     "static_expansion_pct": round(exp_pct, 4)})
    geomean = (math.prod(ratios) ** (1.0 / len(ratios)) - 1.0) * 100.0 if ratios else None
    out = {"benchmarks": rows, "geomean_static_expansion_pct": round(geomean, 4) if geomean is not None else None}
    (byos_dir / "fig7_byos_summary.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))

if __name__ == "__main__":
    main()
''', encoding="utf-8")
    print("R2 Stage 1 complete!")

if __name__ == "__main__":
    main()
