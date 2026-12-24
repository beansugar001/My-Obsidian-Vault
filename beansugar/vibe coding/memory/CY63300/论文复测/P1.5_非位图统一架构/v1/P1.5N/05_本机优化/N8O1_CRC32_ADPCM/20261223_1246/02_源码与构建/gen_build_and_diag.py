#!/usr/bin/env python3
r"""
N8-O1 Candidate Generator, Cross-Compiler, XSim Snapshot Builder & 2-Round Diagnostic Runner.
All temp/cache dirs forced to D:\CY_SIM\N8O1\20261223_1246\tmp.
"""
import hashlib, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

BASE = Path(r"D:\CY_SIM\N8O1\20261223_1246")
R4_ROOT = BASE / "r4_ref" / "CY63300_P15N_SERVER_R4"
CANDS = BASE / "cands"
SIM_DIR = BASE / "sim"
TMP_DIR = BASE / "tmp"
TMP_DIR.mkdir(parents=True, exist_ok=True)
CANDS.mkdir(parents=True, exist_ok=True)
SIM_DIR.mkdir(parents=True, exist_ok=True)

GCC_BIN = Path(r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin")
GCC = str(GCC_BIN / "riscv-none-embed-gcc.exe")
OBJCOPY = str(GCC_BIN / "riscv-none-embed-objcopy.exe")
OBJDUMP = str(GCC_BIN / "riscv-none-embed-objdump.exe")
SIZE = str(GCC_BIN / "riscv-none-embed-size.exe")

VBIN = Path(r"D:\Xilinx\Vivado\2022.2\bin")
XVLOG = str(VBIN / "xvlog.bat")
XELAB = str(VBIN / "xelab.bat")
XSIM  = str(VBIN / "xsim.bat")

CRC_ORIG_S = Path(r"D:\project\RISCV-63300\_analysis\cy63300_cpu_freq_r2_20261216\crc32_aba\prod\crc32_aba_revC.S")
CRC_PARK_S = Path(r"D:\project\RISCV-63300\_analysis\cy63300_cpu_freq_r2_20261216\crc32_aba\prod\park.S")
ADP_ORIG_S = Path(r"D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\TableVIII_第三批_Blowfish_Stringsearch_ADPCM实物复现\12_ADPCM编码解码离线仿真\adpcm_encdec_revC_r80_n8000.S")

RTL_FILES = [
    "bnbcache.v", "clint.v", "combined.v", "csr_reg.v", "ctrl.v", "div.v",
    "ex.v", "fnld.v", "fnst.v", "gen_dff.v", "hat_core_param.v", "id.v",
    "id_ex.v", "if_id.v", "ldptr.v", "mcu_memory_security.v",
    "mcu_security_system.v", "memory_security_instruction_handler.v",
    "metacache_t4.v", "pc_reg.v", "ram.v", "regs.v", "seu.v", "tcu.v",
    "tinyriscv.v", "rib.v"
]

def check_disks():
    c_gb = shutil.disk_usage("C:\\").free / (1024**3)
    d_gb = shutil.disk_usage("D:\\").free / (1024**3)
    assert c_gb >= 1.0, f"C drive free {c_gb:.2f} GB < 1.0 GB threshold!"
    assert d_gb >= 2.0, f"D drive free {d_gb:.2f} GB < 2.0 GB threshold!"
    return round(c_gb, 3), round(d_gb, 3)

def env_d():
    e = dict(os.environ)
    for k in ("TEMP", "TMP", "TMPDIR", "XILINX_LOCAL_USER_DATA"):
        e[k] = str(TMP_DIR)
    e["PYTHONDONTWRITEBYTECODE"] = "1"
    return e

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for ch in iter(lambda: f.read(65536), b""):
            h.update(ch)
    return h.hexdigest()

def bin_to_hex(bin_p: Path, hex_p: Path):
    data = bin_p.read_bytes()
    if len(data) % 4:
        data += b"\x00" * (4 - len(data) % 4)
    words = [f"{int.from_bytes(data[i:i+4], 'little'):08x}" for i in range(0, len(data), 4)]
    hex_p.write_text("\n".join(words) + "\n", encoding="utf-8")

def build_asm(name: str, src_files: list, ld_text: str, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    ld_p = out_dir / "link.ld"
    ld_p.write_text(ld_text, encoding="utf-8")
    elf_p = out_dir / f"{name}.elf"
    bin_p = out_dir / f"{name}.bin"
    hex_p = out_dir / f"{name}.hex"
    dis_p = out_dir / f"{name}.dis"
    map_p = out_dir / f"{name}.map"
    cmd = [GCC, "-march=rv32im", "-mabi=ilp32", "-nostdlib", "-nostartfiles",
           f"-Wl,-T,{ld_p}", f"-Wl,-Map,{map_p}", "-o", str(elf_p)] + [str(s) for s in src_files]
    subprocess.run(cmd, check=True, env=env_d())
    subprocess.run([OBJCOPY, "-O", "binary", str(elf_p), str(bin_p)], check=True, env=env_d())
    bin_to_hex(bin_p, hex_p)
    dis_txt = subprocess.check_output([OBJDUMP, "-d", str(elf_p)], text=True, errors="replace", env=env_d())
    dis_p.write_text(dis_txt.replace("\r\n", "\n"), encoding="utf-8")
    sz_txt = subprocess.check_output([SIZE, "-A", str(elf_p)], text=True, errors="replace", env=env_d())
    # Find park address (first 0x0000006f inside park_entry/park)
    m_park = re.search(r"(?m)^\s*([0-9a-f]+):\s+0000006f\s+j\s+", dis_txt)
    assert m_park, f"No 0x0000006f park instruction in {name}"
    park_addr = int(m_park.group(1), 16)
    return {
        "name": name, "elf": str(elf_p), "bin": str(bin_p), "hex": str(hex_p),
        "park": park_addr, "park_hex": f"{park_addr:x}",
        "bin_bytes": bin_p.stat().st_size, "bin_sha256": sha256_file(bin_p),
        "size_A": sz_txt.strip()
    }

# --- CRC32 Candidate Generators ---
def make_crc32_src(variant: str, rounds: int, park_addr: int) -> str:
    txt = CRC_ORIG_S.read_text(encoding="utf-8")
    txt = txt.replace("addi t0, s1, 0x3f4", f"addi t0, s1, 0x{park_addr:x}")
    if rounds != 250:
        txt = txt.replace("li s5, 250", f"li s5, {rounds}")
        txt = txt.replace("li a0, 131072", "li a0, 16") # short dwell ONLY for 2-round diag
    old_loop = """wordloop:
    lw a2, 0(a1)
    xor a0, a0, a2
    .rept 4
    andi a3, a0, 255
    slli a3, a3, 2
    add a3, s2, a3
    lw a4, 0(a3)
    srli a0, a0, 8
    xor a0, a0, a4
    .endr
    addi a1, a1, 4
    bne a1, s6, wordloop"""
    assert old_loop.replace("\n", "\r\n") in txt or old_loop in txt
    txt_lf = txt.replace("\r\n", "\n")

    if variant == "C0_reloc":
        new_loop = old_loop
    elif variant == "C1":
        # 2-word unroll (8 bytes/iter)
        new_loop = """wordloop:
    lw a2, 0(a1)
    xor a0, a0, a2
    .rept 4
    andi a3, a0, 255
    slli a3, a3, 2
    add a3, s2, a3
    lw a4, 0(a3)
    srli a0, a0, 8
    xor a0, a0, a4
    .endr
    lw a2, 4(a1)
    xor a0, a0, a2
    .rept 4
    andi a3, a0, 255
    slli a3, a3, 2
    add a3, s2, a3
    lw a4, 0(a3)
    srli a0, a0, 8
    xor a0, a0, a4
    .endr
    addi a1, a1, 8
    bne a1, s6, wordloop"""
    elif variant == "C2":
        # 4-word unroll (16 bytes/iter)
        body = []
        for off in (0, 4, 8, 12):
            body.append(f"""    lw a2, {off}(a1)
    xor a0, a0, a2
    .rept 4
    andi a3, a0, 255
    slli a3, a3, 2
    add a3, s2, a3
    lw a4, 0(a3)
    srli a0, a0, 8
    xor a0, a0, a4
    .endr""")
        new_loop = "wordloop:\n" + "\n".join(body) + "\n    addi a1, a1, 16\n    bne a1, s6, wordloop"
    elif variant == "C3":
        # 4-word unroll + interleaved preload of next word (uses a5)
        def word_step(reg_cur, preload_off=None):
            lines = [f"    xor a0, a0, {reg_cur}"]
            for bi in range(4):
                lines += [
                    "    andi a3, a0, 255",
                    "    slli a3, a3, 2",
                    "    add a3, s2, a3",
                    "    lw a4, 0(a3)",
                    "    srli a0, a0, 8",
                ]
                if bi == 2 and preload_off is not None:
                    lines.append(f"    lw a5, {preload_off}(a1)")
                lines.append("    xor a0, a0, a4")
            return "\n".join(lines)
        new_loop = (
            "wordloop:\n"
            "    lw a2, 0(a1)\n"
            + word_step("a2", 4) + "\n"
            + word_step("a5", None) + "\n"
            + "    lw a2, 8(a1)\n"
            + word_step("a2", 12) + "\n"
            + word_step("a5", None) + "\n"
            + "    addi a1, a1, 16\n"
            + "    bne a1, s6, wordloop"
        )
    else:
        raise ValueError(variant)
    return txt_lf.replace(old_loop, new_loop)

# --- ADPCM Candidate Generators ---
def _adpcm_enc_sample_a1(lbl_prefix: str, is_second: bool) -> str:
    """
    A1: Hot-path branch-inverted encoder for 1 sample (sp holds constant 88):
    - Exact same arithmetic, rounding, saturation [-32768, 32767], index [0, 88], and STEP_TABLE lookup.
    - Eliminates INDEX_TABLE lw completely (delta&4==0 => idx-1, else idx+((delta&3)+1)*2).
    - Moves rare saturation & index-clamp paths out-of-line (cold path) so common path is not-taken (1 cyc)!
    """
    extract = "    srai  t3, a4, 16" if is_second else "    slli  t3, a4, 16\n    srai  t3, t3, 16"
    return f"""{extract}
    sub   t3, t3, a0          # diff = sample - valpred
    srai  a5, t3, 31          # 0 if diff>=0 else -1
    xor   t3, t3, a5
    sub   t3, t3, a5          # diff = abs(diff)
    andi  t4, a5, 8           # delta = 8 if diff<0 else 0
    srli  t5, a2, 3           # vpdiff = step >> 3
    blt   t3, a2, {lbl_prefix}_b2
    ori   t4, t4, 4
    sub   t3, t3, a2
    add   t5, t5, a2
{lbl_prefix}_b2:
    srli  a5, a2, 1
    blt   t3, a5, {lbl_prefix}_b1
    ori   t4, t4, 2
    sub   t3, t3, a5
    add   t5, t5, a5
{lbl_prefix}_b1:
    srli  a5, a2, 2
    blt   t3, a5, {lbl_prefix}_vp
    ori   t4, t4, 1
    add   t5, t5, a5
{lbl_prefix}_vp:
    andi  a5, t4, 8
    beqz  a5, {lbl_prefix}_pos
    sub   a0, a0, t5
    blt   a0, a6, {lbl_prefix}_cl_lo
    j     {lbl_prefix}_idx
{lbl_prefix}_pos:
    add   a0, a0, t5
    blt   a7, a0, {lbl_prefix}_cl_hi
{lbl_prefix}_idx:
    andi  a5, t4, 4
    bnez  a5, {lbl_prefix}_iup
    addi  a1, a1, -1
    bltz  a1, {lbl_prefix}_iz
{lbl_prefix}_st:
    slli  a5, a1, 2
    add   a5, s3, a5
    lw    a2, 0(a5)
"""

def _adpcm_enc_cold_a1(lbl_prefix: str) -> str:
    return f"""{lbl_prefix}_cl_lo:
    mv    a0, a6
    j     {lbl_prefix}_idx
{lbl_prefix}_cl_hi:
    mv    a0, a7
    j     {lbl_prefix}_idx
{lbl_prefix}_iz:
    li    a1, 0
    j     {lbl_prefix}_st
{lbl_prefix}_iup:
    andi  a5, t4, 3
    addi  a5, a5, 1
    slli  a5, a5, 1
    add   a1, a1, a5
    ble   a1, sp, {lbl_prefix}_st
    mv    a1, sp
    j     {lbl_prefix}_st
"""

def make_adpcm_src(variant: str, rounds: int, park_addr: int) -> str:
    txt = ADP_ORIG_S.read_text(encoding="utf-8").replace("\r\n", "\n")
    txt = txt.replace("li    t0, 0x7F4", f"li    t0, 0x{park_addr:x}")
    if rounds != 80:
        txt = txt.replace("li    t1, 80", f"li    t1, {rounds}")
        txt = txt.replace("li    s11, 80", f"li    s11, {rounds}")

    if variant == "A0_diag":
        return txt

    # Locate exact enc_w8_loop .. enc_round_loop end
    m_start = txt.index("enc_w8_loop:")
    m_end = txt.index("    addi  s10, s10, 1\n    blt   s10, s11, enc_round_loop")
    orig_enc_block = txt[m_start:m_end]

    if variant == "A1":
        # Hot-path branch-inverted + tableless index update, keeping same 4-pair loop structure
        new_enc = (
            "    li    sp, 88\n"
            "enc_w8_loop:\n"
            "    li    a3, 0\n"
            "    li    t6, 0\n"
            "enc_pair_loop:\n"
            "    lw    a4, 0(t0)\n"
            "    addi  t0, t0, 4\n"
            + _adpcm_enc_sample_a1("a1s0", False)
            + "    slli  s9, t4, 4\n"
            + _adpcm_enc_sample_a1("a1s1", True)
            + "    or    t4, t4, s9\n"
            + "    sll   t4, t4, t6\n"
            + "    or    a3, a3, t4\n"
            + "    addi  t6, t6, 8\n"
            + "    li    a5, 32\n"
            + "    blt   t6, a5, enc_pair_loop\n"
            + "    sw    a3, 0(t1)\n"
            + "    addi  t1, t1, 4\n"
            + "    addi  t2, t2, -1\n"
            + "    bnez  t2, enc_w8_loop\n"
            + "    j     enc_round_done\n"
            + _adpcm_enc_cold_a1("a1s0")
            + _adpcm_enc_cold_a1("a1s1")
            + "enc_round_done:\n"
        )
        return txt[:m_start] + new_enc + txt[m_end:]

    if variant == "A2":
        # Keep original quantization/index logic intact; unroll 4 pairs (8 samples) to remove inner loop & dynamic sll
        pair_m0 = orig_enc_block.index("    lw    a4, 0(t0)")
        pair_m1 = orig_enc_block.index("    or    t4, t4, s9")
        pair_body_raw = orig_enc_block[pair_m0:pair_m1]
        parts = ["enc_w8_loop:"]
        for p_idx in range(4):
            # Rename local numeric labels 20..27, 30..37 to unique labels per unrolled pair
            pb = re.sub(r"lw\s+a4,\s*0\(t0\)[^\n]*\n\s*addi\s+t0,\s*t0,\s*4", f"lw    a4, {p_idx*4}(t0)", pair_body_raw)
            for num in (20,21,22,23,24,25,26,27,30,31,32,33,34,35,36,37):
                pb = re.sub(rf"(?m)^{num}:$", f"a2p{p_idx}_{num}:", pb)
                pb = re.sub(rf"\b{num}f\b", f"a2p{p_idx}_{num}", pb)
            parts.append(pb)
            parts.append("    or    t4, t4, s9")
            if p_idx == 0:
                parts.append("    mv    a3, t4")
            else:
                parts.append(f"    slli  t4, t4, {p_idx*8}")
                parts.append("    or    a3, a3, t4")
        parts.append("    addi  t0, t0, 16")
        parts.append("    sw    a3, 0(t1)")
        parts.append("    addi  t1, t1, 4")
        parts.append("    addi  t2, t2, -1")
        parts.append("    bnez  t2, enc_w8_loop")
        return txt[:m_start] + "\n".join(parts) + "\n" + txt[m_end:]

    if variant == "A3":
        # Combine A1 + A2 (unrolled 4 pairs + A1 hot-path branch/index optimization)
        parts = ["    li    sp, 88", "enc_w8_loop:"]
        colds = []
        for p_idx in range(4):
            parts.append(f"    lw    a4, {p_idx*4}(t0)")
            parts.append(_adpcm_enc_sample_a1(f"a3p{p_idx}s0", False))
            parts.append("    slli  s9, t4, 4")
            parts.append(_adpcm_enc_sample_a1(f"a3p{p_idx}s1", True))
            parts.append("    or    t4, t4, s9")
            if p_idx == 0:
                parts.append("    mv    a3, t4")
            else:
                parts.append(f"    slli  t4, t4, {p_idx*8}")
                parts.append("    or    a3, a3, t4")
            colds.append(_adpcm_enc_cold_a1(f"a3p{p_idx}s0"))
            colds.append(_adpcm_enc_cold_a1(f"a3p{p_idx}s1"))
        parts += [
            "    addi  t0, t0, 16",
            "    sw    a3, 0(t1)",
            "    addi  t1, t1, 4",
            "    addi  t2, t2, -1",
            "    bnez  t2, enc_w8_loop",
            "    j     enc_round_done",
        ] + colds + ["enc_round_done:"]
        return txt[:m_start] + "\n".join(parts) + "\n" + txt[m_end:]

    raise ValueError(variant)

def ensure_snapshot() -> Path:
    sdir = SIM_DIR / "snap_d3_base"
    if (sdir / "xsim.dir" / "SNAP").exists() and (sdir / ".ok").exists():
        return sdir
    check_disks()
    sdir.mkdir(parents=True, exist_ok=True)
    rtl_dir = R4_ROOT / "engine/rtl"
    tb_src = R4_ROOT / "engine/table08/tb_bench.v"
    x_line = f'-i "{rtl_dir.as_posix()}" -d BASE_MODE "{tb_src.as_posix()}" ' + " ".join(f'"{(rtl_dir / f).as_posix()}"' for f in RTL_FILES)
    (sdir / "x.f").write_text(x_line + "\n", encoding="utf-8")
    (sdir / "e.f").write_text("d3 -relax -debug typical -s SNAP\n", encoding="utf-8")
    for cmd, logn in [(f'"{XVLOG}" -f x.f', "compile.txt"), (f'"{XELAB}" -f e.f', "elab.txt")]:
        t0 = time.time()
        with open(sdir / logn, "w", encoding="utf-8") as fp:
            p = subprocess.run(cmd, cwd=str(sdir), shell=True, env=env_d(), stdout=fp, stderr=subprocess.STDOUT, timeout=600)
        assert p.returncode == 0, f"{cmd} failed rc={p.returncode}"
        print(f"[SNAP] {logn} OK in {time.time()-t0:.2f}s")
    (sdir / ".ok").write_text("ok\n", encoding="utf-8")
    return sdir

def run_xsim(sdir: Path, run_name: str, hex_p: Path, park_hex: str, boot: int = 0) -> dict:
    c_gb, d_gb = check_disks()
    rdir = SIM_DIR / run_name
    if rdir.exists():
        shutil.rmtree(rdir)
    rdir.mkdir(parents=True, exist_ok=True)
    # Create zero-copy directory junction to shared compiled snapshot xsim.dir
    subprocess.run(f'cmd /c mklink /J "{rdir / "xsim.dir"}" "{sdir / "xsim.dir"}"', shell=True, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    go_line = f'SNAP -tempDir "{TMP_DIR.as_posix()}" -testplusarg ROM={hex_p.as_posix()} -testplusarg PARK={park_hex} -testplusarg BOOT={boot} -runall\n'
    (rdir / "go.f").write_text(go_line, encoding="utf-8")
    t0 = time.time()
    log_p = rdir / "run.txt"
    with open(log_p, "w", encoding="utf-8") as fp:
        p = subprocess.run(f'"{XSIM}" -f go.f', cwd=str(rdir), shell=True, env=env_d(), stdout=fp, stderr=subprocess.STDOUT, timeout=10800)
    dt = round(time.time() - t0, 2)
    txt = log_p.read_text(encoding="utf-8", errors="replace")
    assert p.returncode == 0, f"XSim rc={p.returncode} in {run_name}"
    if boot:
        assert "BENCH_BOOT " in txt or "BENCH_END " in txt, f"BOOT fail in {run_name}"
        return {"run": run_name, "boot_ok": True, "wall_sec": dt, "c_gb": c_gb, "d_gb": d_gb}
    m_end = re.search(r"BENCH_END cycles=(\d+) stores=(\d+) loads=(\d+) mmio=(\d+)", txt)
    assert m_end, f"Missing BENCH_END in {run_name}"
    vals = {}
    for m in re.finditer(r"M(\d+)=([0-9a-fA-F]{8}) E(\d+)=([0-9a-fA-F]{8})", txt):
        vals[f"M{m.group(1)}"] = int(m.group(2), 16)
        vals[f"E{m.group(3)}"] = int(m.group(4), 16)
    tot_cyc = int(m_end.group(1))
    return {
        "run": run_name, "wall_sec": dt, "total_cycles": tot_cyc,
        "throughput_cps": round(tot_cyc / max(0.01, dt), 1),
        "stores": int(m_end.group(2)), "loads": int(m_end.group(3)), "mmio": int(m_end.group(4)),
        "vals": vals, "ram_txt": str(rdir / "ram.txt"), "log": str(log_p),
        "c_gb": c_gb, "d_gb": d_gb
    }

def verify_adpcm_ram_exact(ram_txt: Path, ref_words: dict):
    words = [int(x.strip(), 16) for x in ram_txt.read_text(encoding="utf-8").splitlines() if x.strip()]
    # 0x20000400 -> word 256 (4000 words), 0x20004400 -> word 4352 (1000 words), 0x20005400 -> word 5376 (4000 words)
    assert words[256:256+4000] == ref_words["pcm_in_words"], "PCM input SRAM mismatch!"
    assert words[4352:4352+1000] == ref_words["enc_words"], "ADPCM compressed 4000B SRAM mismatch!"
    assert words[5376:5376+4000] == ref_words["dec_words"], "ADPCM decoded 8000-sample PCM SRAM mismatch!"

def main():
    sdir = ensure_snapshot()
    pc_ref = json.loads((BASE / "pc_ref/pc_ref_summary.json").read_text(encoding="utf-8"))
    adp_words = json.loads((BASE / "pc_ref/adpcm_ref_words.json").read_text(encoding="utf-8"))

    crc_ld_7f0 = "ENTRY(_start)\nSECTIONS {\n  . = 0x00000000;\n  .text : { *(.text*) }\n  . = 0x000007f0;\n  .park : { *(.park*) }\n}\n"
    adp_ld_ff0 = "ENTRY(_start)\nSECTIONS {\n  . = 0x00000000;\n  .text : { *(.text) }\n  .rodata.tbl : { *(.rodata.tbl) }\n  . = 0x00000ff0;\n  .text.park : { *(.text.park) }\n}\n"
    adp_ld_13f0 = "ENTRY(_start)\nSECTIONS {\n  . = 0x00000000;\n  .text : { *(.text) }\n  .rodata.tbl : { *(.rodata.tbl) }\n  . = 0x000013f0;\n  .text.park : { *(.text.park) }\n}\n"

    builds = {}
    diag_results = {}

    # 1. Build CRC32 candidates (2-round diag + 250-round formal)
    for var in ("C0_reloc", "C1", "C2", "C3"):
        for rds, tag in [(2, "diag2"), (250, "full250")]:
            name = f"crc_{var}_{tag}"
            cdir = CANDS / name
            cdir.mkdir(parents=True, exist_ok=True)
            sp = cdir / f"{name}.S"
            sp.write_text(make_crc32_src(var, rds, 0x7F4), encoding="utf-8")
            builds[name] = build_asm(name, [sp, CRC_PARK_S], crc_ld_7f0, cdir)

    # 2. Build ADPCM candidates (2-round diag + 80-round formal)
    for var, ld_s, pk in [("A0_diag", adp_ld_ff0, 0xFF4), ("A1", adp_ld_ff0, 0xFF4), ("A2", adp_ld_13f0, 0x13F4), ("A3", adp_ld_13f0, 0x13F4)]:
        for rds, tag in ([(2, "diag2")] if var == "A0_diag" else [(2, "diag2"), (80, "full80")]):
            name = f"adp_{var}_{tag}"
            cdir = CANDS / name
            cdir.mkdir(parents=True, exist_ok=True)
            sp = cdir / f"{name}.S"
            sp.write_text(make_adpcm_src(var, rds, pk), encoding="utf-8")
            builds[name] = build_asm(name, [sp], ld_s, cdir)

    # 3. BOOT=1 smoke check on all formal images + original FW01/FW11
    for bn, hp, pk in [
        ("boot_FW01", R4_ROOT / "engine/table08/images/FW01.hex", "3f4"),
        ("boot_FW11", R4_ROOT / "engine/table08/images/FW11.hex", "7f4"),
    ] + [(f"boot_{k}", Path(v["hex"]), v["park_hex"]) for k, v in builds.items() if "full" in k]:
        run_xsim(sdir, bn, hp, pk, boot=1)
    print("[BOOT] All BOOT=1 checks PASSED!")

    # 4. Run 2-round CRC32 diagnostics
    exp_crc2 = pc_ref["crc32_2"]["final_crc_u32"]
    for var in ("C0_reloc", "C1", "C2", "C3"):
        b = builds[f"crc_{var}_diag2"]
        res = run_xsim(sdir, f"diag_crc_{var}", Path(b["hex"]), b["park_hex"], boot=0)
        v = res["vals"]
        assert v["M0"] == 0x43524333 and v["M5"] == exp_crc2 and v["E0"] == exp_crc2 and v["E5"] == exp_crc2 and v["E10"] == exp_crc2, f"CRC2 mismatch {var}: {v}"
        assert v["M4"] == 2 and v["E4"] == 2 and v["E9"] == 2 and v["E14"] == 2
        cyc_b = v["M8"] / (32768 * 2)
        diag_results[f"CRC_{var}"] = {"M8": v["M8"], "cyc_per_B": round(cyc_b, 6), "wall_sec": res["wall_sec"], "throughput_cps": res["throughput_cps"]}
        print(f"[DIAG CRC {var:8s}] M8={v['M8']:8d} | cyc/B={cyc_b:.6f} | wall={res['wall_sec']}s | {res['throughput_cps']:.0f} cyc/s")

    # 5. Run 2-round ADPCM diagnostics + FULL BIT-EXACT SRAM CHECK!
    for var in ("A0_diag", "A1", "A2", "A3"):
        b = builds[f"adp_{var}_diag2"]
        res = run_xsim(sdir, f"diag_adp_{var}", Path(b["hex"]), b["park_hex"], boot=0)
        v = res["vals"]
        assert v["M0"] == 0x41445032 and v["E0"] == 2 and v["E6"] == 2
        assert v["E4"] == 5717 and v["E5"] == 41 and v["E10"] == 5717 and v["E11"] == 41
        assert v["E12"] == pc_ref["adpcm"]["enc_chk_u32"] and v["E13"] == pc_ref["adpcm"]["dec_chk_u32"] and v["E14"] == pc_ref["adpcm"]["in_chk_u32"]
        verify_adpcm_ram_exact(Path(res["ram_txt"]), adp_words)
        enc_c = v["E3"] / (8000 * 2)
        dec_c = v["E9"] / (8000 * 2)
        diag_results[f"ADP_{var}"] = {
            "E3_enc": v["E3"], "enc_cyc_smp": round(enc_c, 6),
            "E9_dec": v["E9"], "dec_cyc_smp": round(dec_c, 6),
            "ram_exact_match": True, "wall_sec": res["wall_sec"], "throughput_cps": res["throughput_cps"]
        }
        print(f"[DIAG ADP {var:8s}] enc={enc_c:.4f} cyc/smp (E3={v['E3']}) | dec={dec_c:.4f} cyc/smp (E9={v['E9']}) | RAM_EXACT=PASS | wall={res['wall_sec']}s")

    (BASE / "work/diag_summary.json").write_text(json.dumps({"builds": builds, "diag": diag_results}, indent=2, ensure_ascii=False), encoding="utf-8")

if __name__ == "__main__":
    main()
