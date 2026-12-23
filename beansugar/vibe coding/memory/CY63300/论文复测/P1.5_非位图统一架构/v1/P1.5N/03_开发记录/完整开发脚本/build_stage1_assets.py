"""
P1.5N Stage 1 Asset Builder:
Populates CY63300_P15N_SERVER_R1/engine/{rtl,common,firmware,table04,table07,table08,table09,table10,table12,table14,hardware,figures}
and compiles + verifies all generated RV32IM firmware ELF/BIN/HEX (ZERO Vivado calls!).
"""
import csv, difflib, hashlib, json, os, re, shutil, struct, subprocess, sys
from pathlib import Path

W = Path(r"D:\CY_SIM\P15N")
PKG = W / "staging" / "CY63300_P15N_SERVER_R1"
ENG = PKG / "engine"
P15M = Path(r"D:\CY_SIM\P15M")
P15L = Path(r"D:\CY_SIM\P15L")
N23_N1 = Path(r"D:\CY_SIM\N23\N1")
OBS_N = Path(r"D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\P1.5_非位图统一架构\v1\P1.5N")

GCC_BIN = Path(r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin")
GCC = str(GCC_BIN / "riscv-none-embed-gcc.exe")
OBJCOPY = str(GCC_BIN / "riscv-none-embed-objcopy.exe")
OBJDUMP = str(GCC_BIN / "riscv-none-embed-objdump.exe")

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for ch in iter(lambda: f.read(65536), b""): h.update(ch)
    return h.hexdigest()

def bin_to_hex(bin_path: Path, hex_path: Path):
    raw = bin_path.read_bytes()
    pad = raw + bytes((-len(raw)) % 4)
    hex_path.write_text("".join(f"{x:08x}\n" for (x,) in struct.iter_unpack("<I", pad)), encoding="utf-8")

def compile_fw(flags, out_base: Path, max_bytes=32768):
    elf = out_base.with_suffix(".elf")
    binf = out_base.with_suffix(".bin")
    hexf = out_base.with_suffix(".hex")
    disf = out_base.with_suffix(".dis")
    env = dict(os.environ, TEMP=str(W / "temp"), TMP=str(W / "temp"))
    subprocess.run([GCC] + flags + ["-o", str(elf)], check=True, env=env)
    subprocess.run([OBJCOPY, "-O", "binary", str(elf), str(binf)], check=True, env=env)
    raw = binf.read_bytes()
    assert 0 < len(raw) <= max_bytes, f"{out_base.name}: bin size {len(raw)} > {max_bytes}"
    bin_to_hex(binf, hexf)
    dis = subprocess.check_output([OBJDUMP, "-d", str(elf)], env=env).decode("utf-8", errors="replace").replace("\r\n", "\n")
    disf.write_text(dis, encoding="utf-8", newline="\n")
    # Verify HEX round-trip matches BIN exactly
    hex_words = [int(l.strip(), 16) for l in hexf.read_text(encoding="utf-8").splitlines() if l.strip()]
    expected_words = [x for (x,) in struct.iter_unpack("<I", raw + bytes((-len(raw)) % 4))]
    assert hex_words == expected_words, f"HEX/BIN mismatch for {out_base.name}"
    return {"elf": elf, "bin": binf, "hex": hexf, "dis": disf, "bin_bytes": len(raw), "sha256_bin": sha256_file(binf)}

def main():
    if PKG.exists():
        shutil.rmtree(PKG)
    for d in [
        "config", "docs", "manifests", "work", "RETURN",
        "engine/common", "engine/rtl", "engine/firmware",
        "engine/table04/prebuilt", "engine/table07/prebuilt",
        "engine/table08/images", "engine/table08/sources", "engine/table08/opt_prebuilt",
        "engine/table09", "engine/table10/prebuilt",
        "engine/table12/prebuilt", "engine/table14/prebuilt",
        "engine/hardware", "engine/figures"
    ]:
        (PKG / d).mkdir(parents=True, exist_ok=True)

    # 1. Unified RTL (M3_HAT_G0_COMMIT + 2-line standard RISC-V IRQ fix in clint.v & tinyriscv.v)
    rtl_src = P15M / "04_m3_cand" / "rtl_m3"
    rtl_dst = ENG / "rtl"
    for f in rtl_src.iterdir():
        if f.is_file(): shutil.copy2(f, rtl_dst / f.name)

    cp = rtl_dst / "clint.v"
    c_old = cp.read_text(encoding="utf-8", errors="replace")
    c_new = c_old.replace(
        "data_o <= {csr_mstatus[31:4], 1'b0, csr_mstatus[2:0]};",
        "data_o <= {csr_mstatus[31:8], csr_mstatus[3], csr_mstatus[6:4], 1'b0, csr_mstatus[2:0]};",
        1
    )
    assert c_new != c_old, "clint.v patch target not found"
    cp.write_text(c_new, encoding="utf-8")

    tp = rtl_dst / "tinyriscv.v"
    t_old = tp.read_text(encoding="utf-8", errors="replace")
    t_new = t_old.replace(
        ".int_flag_i(if_int_flag_o),\n        .inst_i(id_inst_o),",
        ".int_flag_i(freeze ? `INT_NONE : if_int_flag_o),\n        .inst_i(freeze ? `INST_NOP : id_inst_o),",
        1
    )
    assert t_new != t_old, "tinyriscv.v patch target not found"
    tp.write_text(t_new, encoding="utf-8")

    # Save RTL patch diff for full traceability
    diff_txt = "".join(difflib.unified_diff(c_old.splitlines(True), c_new.splitlines(True), "M3/clint.v", "P15N/clint.v")) + \
               "".join(difflib.unified_diff(t_old.splitlines(True), t_new.splitlines(True), "M3/tinyriscv.v", "P15N/tinyriscv.v"))
    (ENG / "rtl" / "p15n_irq_unify.patch.diff").write_text(diff_txt, encoding="utf-8")
    shutil.copy2(P15M / "04_m3_cand" / "m3_hat_g0.patch.diff", ENG / "rtl" / "m3_hat_g0.patch.diff")
    print(f"[1/7] Unified RTL ready: {len(list(rtl_dst.glob('*.v')))} Verilog files")

    # 2. Common firmware headers/linkers & testbenches
    fw_com = ENG / "firmware"
    for fn in ["link.ld", "start.S", "p15j_common.h"]:
        shutil.copy2(P15M / "02_m1_monitor" / fn, fw_com / fn)
    t7_pkg = P15M / "07_m5_table7" / "P15M_TableVII_ServerPkg" / "firmware"
    for fn in ["crt0.S", "link.lds"]:
        shutil.copy2(t7_pkg / fn, fw_com / fn)

    # tb_core.v (upgraded tb_p15M.v with multi-EPISODES reset loop)
    shutil.copy2(N23_N1 / "engine" / "tb" / "core.v", ENG / "common" / "tb_core.v")
    shutil.copy2(N23_N1 / "engine" / "model.py", ENG / "common" / "model_mc.py")
    shutil.copy2(N23_N1 / "engine" / "tb" / "bench.v", ENG / "table08" / "tb_bench.v")

    # tb_irq.v (64-bit max_cyc + irq_stamp + T0/T4/Tread/T5_body/T6, clean normal-only without attack hooks)
    t7_tb = (P15M / "07_m5_table7" / "P15M_TableVII_ServerPkg" / "tb" / "tb_table7_irq.v").read_text(encoding="utf-8")
    t7_tb = t7_tb.replace(
        "integer      period, jitter, seed, max_cyc,",
        "reg [63:0]   max_cyc;\n    integer      period, jitter, seed,"
    ).replace(
        "timer_cnt <= next_period(prng_state);",
        "timer_cnt <= period - 1;"
    ).replace(
        "if ((t5b_cyc - t0_cyc) > deadline_cyc)",
        "if ((t5b_cyc - t0_cyc) >= deadline_cyc)"
    ).replace(
        "timer_irq <= 1'b1;",
        "timer_irq <= 1'b1;\n                        irq_stamp <= dut.u_csr_reg.cycle[31:0];"
    ).replace(
        "/* Combinational MMIO",
        "reg [31:0] irq_stamp;\n    /* Combinational MMIO"
    ).replace(
        "8'h04: s3_rdata = sensor_val;",
        "8'h1c: s3_rdata = irq_stamp;\n            8'h04: s3_rdata = sensor_val;"
    ).replace(
        "8'h10: bg_checksum",
        "8'h20: $display(\"N7_READ id=%0d delta=%0d\", cur_irq_id, s3_wdata);\n                    8'h10: bg_checksum"
    )
    (ENG / "table07" / "tb_irq.v").write_text(t7_tb, encoding="utf-8")
    print("[2/7] Testbenches (tb_core.v, tb_irq.v, tb_bench.v) ready")

    # 3. Table VIII: Copy & verify all 14 frozen board FW01..FW14 + sources + P1.5L opt controls
    rows_v8 = list(csv.DictReader((OBS_N / "03_输入核验.csv").open(encoding="utf-8-sig")))
    fw14_seen = set()
    for r in rows_v8:
        name = r["镜像任务"]
        if name in fw14_seen: continue
        fw14_seen.add(name)
        for ext in [".bin", ".hex", ".elf"]:
            src_f = N23_N1 / "engine" / "images" / f"{name}{ext}"
            dst_f = ENG / "table08" / "images" / f"{name}{ext}"
            shutil.copy2(src_f, dst_f)
        assert sha256_file(ENG / "table08" / "images" / f"{name}.bin") == r["固件SHA256"].lower(), f"SHA256 mismatch on {name}.bin"
        src_dir = N23_N1 / "engine" / "src" / name
        if src_dir.exists():
            shutil.copytree(src_dir, ENG / "table08" / "sources" / name, dirs_exist_ok=True)
    # Also include P1.5L offline-optimized CRC32 & ADPCM controls (N8-O)
    for fn in ["fw_l08_crc32.c", "fw_l08_adpcm.c"]:
        src_c = P15L / "08_l08_table8" / fn
        if src_c.exists():
            shutil.copy2(src_c, ENG / "table08" / "sources" / fn)
    print(f"[3/7] Table VIII 14 frozen board images (covering all 18 MiBench items) SHA-256 verified")

    # 4. Table IV firmware + prebuilt verified ELFs (both formal 100k+ and smoke)
    shutil.copy2(P15M / "05_m4_table4" / "fw_m4_table4.c", ENG / "table04" / "fw_t4.c")
    built_count = 0
    base_flags_core = ["-O2", "-march=rv32im", "-mabi=ilp32", "-nostdlib", "-fno-builtin",
                       "-ffixed-x27", "-msmall-data-limit=0", f"-I{fw_com}",
                       f"-Wl,-T,{fw_com / 'link.ld'},--no-relax", str(fw_com / "start.S")]
    for rid in range(1, 11):
        quantum = {1: 200, 2: 8, 3: 3, 4: 128, 7: 9, 9: 9}.get(rid, 1)
        n_formal = ((100000 + quantum - 1) // quantum) * quantum
        n_smoke = ((1800 + quantum - 1) // quantum) * quantum
        for is_base in ([False, True] if rid in (1, 2, 3, 4, 8, 9) else [False]):
            ak = 2 if is_base else 0
            for suffix, wn, on in [("", 1000, n_formal), ("_sm", 20, n_smoke)]:
                tag = f"t4_r{rid:02d}_{'base' if is_base else 'seh'}{suffix}"
                compile_fw(base_flags_core + [str(ENG / "table04" / "fw_t4.c"),
                           f"-DALLOC_KIND={ak}", f"-DT4_ROW={rid}", f"-DWARMUP_N={wn}u", f"-DOPS_N={on}u"],
                           ENG / "table04" / "prebuilt" / tag)
                built_count += 1
    print(f"[4/7] Table IV prebuilt & verified {built_count} ELFs (formal >=100k + smoke)")

    # 5. Table VII Normal BASE (BASE_DIRECT!) + Normal SEHTAG firmware (NO attack injection!)
    irq_src = (t7_pkg / "table7_fw.c").read_text(encoding="utf-8")
    idx_s = irq_src.index("static uint32_t base_pool_used")
    idx_e = irq_src.index("#endif", idx_s)
    direct_alloc_code = """static uintptr_t base_free_head = 0u;
static void base_pool_init(void) {
    for (uint32_t i = 0; i < 255u; i++) {
        *(volatile uintptr_t *)(0x20000000u + (i << 6)) = 0x20000000u + ((i + 1u) << 6);
    }
    *(volatile uintptr_t *)(0x20000000u + (255u << 6)) = 0u;
    base_free_head = 0x20000000u;
}
static __attribute__((noinline)) uint32_t base_halloc(uint32_t sz, uint32_t tag) {
    (void)sz; (void)tag;
    uintptr_t p = base_free_head;
    if (!p) return 0u;
    base_free_head = *(volatile uintptr_t *)p;
    return (uint32_t)p;
}
static __attribute__((noinline)) void base_hfree(uint32_t ptr) {
    if (ptr < 0x20000000u || ptr >= 0x20004000u || (ptr & 63u)) return;
    *(volatile uintptr_t *)ptr = base_free_head;
    base_free_head = ptr;
}
"""
    irq_src = irq_src[:idx_s] + direct_alloc_code + irq_src[idx_e:]
    irq_src = irq_src.replace(
        "    enable_timer_interrupts();",
        "#ifdef FW_BASE\n    base_pool_init();\n#endif\n    enable_timer_interrupts();"
    ).replace(
        "    /* First body action: acknowledge hardware timer IRQ & latch sensor sample */\n    MMIO_TIMER_ACK = 1u;",
        "    /* Author-aligned ISR order: read cycle counter FIRST, then latched irq_stamp, then sensor & ACK */\n    uint32_t tick;\n    asm volatile(\"csrr %0, 0xc00\" : \"=r\"(tick) :: \"memory\");\n    uint32_t asserted = *(volatile uint32_t *)0x3000001Cu;"
    ).replace(
        "    g_irq_cnt++;",
        "    MMIO_TIMER_ACK = 1u;\n    *(volatile uint32_t *)0x30000020u = tick - asserted;\n    g_irq_cnt++;"
    )
    t7_c = ENG / "table07" / "fw_t7_normal.c"
    t7_c.write_text(irq_src, encoding="utf-8")

    t7_flags_base = ["-O2", "-march=rv32im", "-mabi=ilp32", "-nostdlib", "-fno-builtin",
                     "-DWORKLOAD=0", f"-Wl,-T,{fw_com / 'link.lds'},--no-relax", str(fw_com / "crt0.S"), str(t7_c)]
    for tag, extra in [("t7_normal_base", ["-DFW_BASE"]), ("t7_normal_sehtag", [])]:
        info = compile_fw(t7_flags_base + extra, ENG / "table07" / "prebuilt" / tag)
        dis_txt = info["dis"].read_text(encoding="utf-8").replace("\r", "")
        isr_sec = dis_txt.split("<timer_isr>:")[1].split("\n\n")[0]
        m_ent = re.search(r"(?m)^([a-f0-9]+)\s+<timer_isr>:", dis_txt)
        m_rd  = re.search(r"(?m)^\s*([a-f0-9]+):\s+c0002", isr_sec)
        m_mret = re.search(r"(?m)^\s*([a-f0-9]+):\s+30200073", isr_sec)
        meta = {"ISR_ENTRY": m_ent.group(1), "ISR_BODY": m_rd.group(1), "ISR_MRET": m_mret.group(1)}
        (ENG / "table07" / "prebuilt" / f"{tag}.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("[5/7] Table VII Normal BASE (BASE_DIRECT) & Normal SEHTAG compiled & ISR symbols extracted")

    # 6. Table X Normal Lifecycle/FIFO/Reuse firmware (NO fault-injection!)
    t10_c = ENG / "table10" / "fw_t10_normal.c"
    t10_c.write_text("""#include "p15j_common.h"

/* Table X Normal Quarantine Saturation & FIFO Reuse Performance Firmware
 * (Clean normal lifecycle only; fault-injection tests are registered separately in skipped_items.json)
 * - Allocates 9 x 16-B objects (A0..A8)
 * - Stage 1: free A0..A7 (fill Q=8)
 * - Stage 2: free A8 (Q full -> evict A0, enqueue A8)
 * - Stage 3: first halloc reuse -> verify r0 == old_a0 and valid R/W payload!
 * - Supports multi-EPISODES reset loop in tb_core.v for empirical Mean / P99 / Max!
 */
static volatile uintptr_t objs[16];

int main(void) {
    for (uint32_t i = 0; i < 9u; i++) {
        objs[i] = halloc_hw(16, 0xF);
        if (!objs[i]) { MARK_FAIL(); for (;;) {} }
        ((volatile uint32_t *)objs[i])[0] = 0xAA000000u | i;
    }

    /* Stage 1: fill Q=8 (free A0..A7) */
    MARK_START();
    uint32_t t0 = rdcycle();
    for (uint32_t i = 0; i < 8u; i++) {
        hfree_hw(objs[i]);
        asm volatile("" ::: "memory");
    }
    uint32_t dt_s1 = rdcycle() - t0;
    MBOX[0] = dt_s1; MBOX[1] = 8u; MBOX[2] = 0u; MBOX[3] = 0u; MBOX[4] = 0u; MBOX[5] = 0u;
    MARK_END();

    /* Stage 2: full-queue free A8 (evict A0, enqueue A8) */
    uintptr_t a8 = objs[8];
    MARK_START();
    t0 = rdcycle();
    hfree_hw(a8);
    uint32_t dt_s2 = rdcycle() - t0;
    MBOX[0] = dt_s2; MBOX[1] = 1u; MBOX[2] = 0u; MBOX[3] = 0u; MBOX[4] = 0u; MBOX[5] = 0u;
    MARK_END();

    /* Stage 3: first halloc reuse (must return A0) */
    uintptr_t old_a0 = objs[0];
    MARK_START();
    t0 = rdcycle();
    uintptr_t r0 = halloc_hw(16, 0xF);
    uint32_t dt_s3 = rdcycle() - t0;
    MBOX[0] = dt_s3; MBOX[1] = 1u; MBOX[2] = (uint32_t)r0; MBOX[3] = (uint32_t)old_a0; MBOX[4] = 0u; MBOX[5] = 0u;
    MARK_END();

    /* Verify FIFO order (r0 == old_a0) and valid payload write/read on reused block */
    if (r0 != old_a0) { MARK_FAIL(); for (;;) {} }
    ((volatile uint32_t *)r0)[0] = 0x13572468u;
    if (((volatile uint32_t *)r0)[0] != 0x13572468u) { MARK_FAIL(); for (;;) {} }

    MARK_PASS();
    for (;;) {}
}
""", encoding="utf-8")
    compile_fw(base_flags_core + [str(t10_c)], ENG / "table10" / "prebuilt" / "t10_normal")

    # 7. Table XII (4 capacities x (lookup + 4 occupancies)) & Table XIV (WS 1/4/8/16/32/64 x sc a/b)
    t12_c = ENG / "table12" / "fw_t12.c"
    t12_c.write_text((P15M / "06_m4_cross" / "fw_m4_table12.c").read_text(encoding="utf-8").replace("2048u", "ACCESS_N"), encoding="utf-8")
    t12_cnt = 0
    for cap in [64, 128, 256, 512]:
        for suffix, acc_n in [("", 100000), ("_sm", 256)]:
            compile_fw(base_flags_core + [str(t12_c), f"-DCAP_N={cap}u", "-DLOOKUP_MODE=1", f"-DACCESS_N={acc_n}u"],
                       ENG / "table12" / "prebuilt" / f"t12_c{cap}_lookup{suffix}")
            t12_cnt += 1
        for occ in [50, 75, 90, 99]:
            live = min(cap - 1, (cap * occ + 50) // 100)
            compile_fw(base_flags_core + [str(t12_c), f"-DCAP_N={cap}u", f"-DLIVE_TARGET={live}u", "-DLOOKUP_MODE=0", "-DACCESS_N=1u"],
                       ENG / "table12" / "prebuilt" / f"t12_c{cap}_o{occ}")
            t12_cnt += 1

    t14_c = ENG / "table14" / "fw_t14.c"
    t14_raw = (P15M / "06_m4_cross" / "fw_m4_table14_ev.c").read_text(encoding="utf-8")
    t14_raw = t14_raw.replace("objs[16]", "objs[WS]").replace("i < 16u", "i < WS").replace(">= 14u", ">= (WS - 2u)").replace("k & 15u", "k & (WS - 1u)")
    t14_raw = "#ifndef WS\n#define WS 16u\n#endif\n" + t14_raw
    t14_c.write_text(t14_raw, encoding="utf-8")
    t14_cnt = 0
    for ws in [1, 4, 8, 16, 32, 64]:
        for sc_b in ([0] if ws == 1 else [0, 1]):
            for suffix, acc_n in [("", 100000), ("_sm", 256)]:
                compile_fw(base_flags_core + [str(t14_c), f"-DWS={ws}u", f"-DSC_B={sc_b}", f"-DACCESS_N={acc_n}u"],
                           ENG / "table14" / "prebuilt" / f"t14_ws{ws}_sc{sc_b}{suffix}")
                t14_cnt += 1

    print(f"[6/7] Table X (1), Table XII ({t12_cnt}), Table XIV ({t14_cnt}) ELFs compiled & HEX-verified")

    # 8. Table IX / Fig. 6-7 offline ELF analyzer & Hardware Vivado Tcl (optional, default OFF)
    (ENG / "table09" / "analyze_t9_fig67.py").write_text(r'''#!/usr/bin/env python3
"""
Table IX & Fig. 6/7 Offline Static Code-Size (.text bytes) & Static Instruction Count Analyzer.
Strictly separates ELF .text bytes, objdump executable instruction count, and dynamic minstret.
"""
import argparse, json, re, subprocess
from pathlib import Path

def analyze_elf(elf: Path, objdump: str, size_tool: str):
    dis = subprocess.check_output([objdump, "-d", str(elf)], text=True, errors="replace")
    insns = [l for l in dis.splitlines() if re.match(r"^\s+[0-9a-f]+:\s+[0-9a-f]{4,8}\s+\S+", l)]
    sz_out = subprocess.check_output([size_tool, str(elf)], text=True, errors="replace").splitlines()
    text_b = int(sz_out[1].split()[0]) if len(sz_out) > 1 else 0
    return {"elf": str(elf), "text_bytes": text_b, "static_insns": len(insns)}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--objdump", default="riscv-none-embed-objdump")
    ap.add_argument("--size", default="riscv-none-embed-size")
    ap.add_argument("--out", required=True)
    ap.add_argument("elves", nargs="+")
    args = ap.parse_args()
    res = [analyze_elf(Path(e), args.objdump, args.size) for e in args.elves]
    Path(args.out).write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(f"Analyzed {len(res)} ELFs -> {args.out}")

if __name__ == "__main__":
    main()
''', encoding="utf-8")

    # Hardware synthesis/implementation Tcl (optional, default OFF)
    (ENG / "hardware" / "constraints_100mhz.xdc").write_text(
        "create_clock -period 10.000 -name clk [get_ports clk]\n", encoding="utf-8"
    )
    (ENG / "hardware" / "run_vivado_hw.tcl").write_text(r'''# Optional Vivado Synthesis & Implementation Script (Table V, VI, XI, XIII)
# Default OFF in 01_START unless explicitly enabled in config/server.json (enable_hw_synth=true)
# Usage: vivado -mode batch -source run_vivado_hw.tcl -tclargs <rtl_dir> <xdc> <out_dir> <part> <defines_str>
set rtl_dir [lindex $argv 0]
set xdc_file [lindex $argv 1]
set out_dir [lindex $argv 2]
set part [lindex $argv 3]
set defs [lindex $argv 4]

file mkdir $out_dir
create_project -in_memory -part $part
foreach f [glob -nocomplain "$rtl_dir/*.v"] {
    if {[file tail $f] ne "defines.v"} { read_verilog $f }
}
set_property include_dirs [list $rtl_dir] [current_fileset]
if {$defs ne ""} { set_property verilog_define [split $defs " "] [current_fileset] }
read_xdc $xdc_file
synth_design -top tinyriscv -part $part -flatten_hierarchy rebuilt
report_utilization -hierarchical -file "$out_dir/util_synth.rpt"
opt_design
place_design
route_design
report_utilization -hierarchical -file "$out_dir/util_impl.rpt"
report_timing_summary -file "$out_dir/timing_impl.rpt"
report_power -file "$out_dir/power_impl.rpt"
exit 0
''', encoding="utf-8")

    # Hardware matrix manifest (9 unique configs sharing 256/8 anchor)
    hw_matrix = {
        "part": "xc7z020clg400-1",
        "clock_ns": 10.0,
        "default_enabled": False,
        "note": "100 MHz PnR is an optional server task (default OFF). Shares HAT=256/MC=8 anchor across Table VI, XI, XIII.",
        "configs": [
            {"id": "HW_BASE_CORE",   "tables": ["V", "VI"],        "defs": "BASE_MODE"},
            {"id": "HW_SEH_H256_M8", "tables": ["V", "VI", "XI", "XIII"], "defs": "CAP=8 POL=4 HAT_ENTRIES=256 HAT_BLOCK_SIZE=64 HAT_POOL_SHIFT=6 HAT_ALLOC_MODE=5 HAT_PARALLEL_WIDTH=16 HAT_MATCH_MODE=1 HAT_MATCH_WIDTH=32 HAT_ALLOC_ARCH=2 HAT_FREE_TX_MODE=0 TRAP_HANDLER=1"},
            {"id": "HW_SEH_H64_M8",  "tables": ["XI"],             "defs": "CAP=8 POL=4 HAT_ENTRIES=64 HAT_BLOCK_SIZE=64 HAT_POOL_SHIFT=6 HAT_ALLOC_MODE=5 HAT_PARALLEL_WIDTH=16 HAT_MATCH_MODE=1 HAT_MATCH_WIDTH=32 HAT_ALLOC_ARCH=2 HAT_FREE_TX_MODE=0 TRAP_HANDLER=1"},
            {"id": "HW_SEH_H128_M8", "tables": ["XI"],             "defs": "CAP=8 POL=4 HAT_ENTRIES=128 HAT_BLOCK_SIZE=64 HAT_POOL_SHIFT=6 HAT_ALLOC_MODE=5 HAT_PARALLEL_WIDTH=16 HAT_MATCH_MODE=1 HAT_MATCH_WIDTH=32 HAT_ALLOC_ARCH=2 HAT_FREE_TX_MODE=0 TRAP_HANDLER=1"},
            {"id": "HW_SEH_H512_M8", "tables": ["XI"],             "defs": "CAP=8 POL=4 HAT_ENTRIES=512 HAT_BLOCK_SIZE=64 HAT_POOL_SHIFT=6 HAT_ALLOC_MODE=5 HAT_PARALLEL_WIDTH=16 HAT_MATCH_MODE=1 HAT_MATCH_WIDTH=32 HAT_ALLOC_ARCH=2 HAT_FREE_TX_MODE=0 TRAP_HANDLER=1"},
            {"id": "HW_SEH_H256_M4", "tables": ["XIII"],           "defs": "CAP=4 POL=4 HAT_ENTRIES=256 HAT_BLOCK_SIZE=64 HAT_POOL_SHIFT=6 HAT_ALLOC_MODE=5 HAT_PARALLEL_WIDTH=16 HAT_MATCH_MODE=1 HAT_MATCH_WIDTH=32 HAT_ALLOC_ARCH=2 HAT_FREE_TX_MODE=0 TRAP_HANDLER=1"},
            {"id": "HW_SEH_H256_M16","tables": ["XIII"],           "defs": "CAP=16 POL=4 HAT_ENTRIES=256 HAT_BLOCK_SIZE=64 HAT_POOL_SHIFT=6 HAT_ALLOC_MODE=5 HAT_PARALLEL_WIDTH=16 HAT_MATCH_MODE=1 HAT_MATCH_WIDTH=32 HAT_ALLOC_ARCH=2 HAT_FREE_TX_MODE=0 TRAP_HANDLER=1"},
        ]
    }
    (ENG / "hardware" / "hw_matrix.json").write_text(json.dumps(hw_matrix, indent=2, ensure_ascii=False), encoding="utf-8")
    print("[7/7] Stage 1 assets complete!")

if __name__ == "__main__":
    main()
