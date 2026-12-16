import hashlib
import json
import os
import pathlib
import re
import struct
import subprocess as sp
import zlib

ROOT = pathlib.Path(r"D:\project\RISCV-63300\_analysis\cy63300_park_fix_20261214")
CRC_DIR = ROOT / "crc32"
ORIG_VIII14 = pathlib.Path(r"C:\Users\24796\Documents\组\VIII14")
PREFIX = r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-"

CRC_REVB_TEMPLATE = r""".section .text
.option norvc
.option norelax
.globl _start,park,begin_crc,rounds
_start:
 auipc s1,0
 li s0,0x2000f000
 sw zero,0(s0)
 sw s1,4(s0)
 li s2,0x20000400
 li s3,0x20001000
 li s4,32768
 li s5,__ROUNDS__
 sw s4,8(s0)
 sw s5,12(s0)
 li t0,0
 li t1,0xedb88320
 mv t2,s2
table:
 mv t3,t0
 li t4,8
bitloop:
 andi t5,t3,1
 srli t3,t3,1
 beqz t5,skip
 xor t3,t3,t1
skip:
 addi t4,t4,-1
 bnez t4,bitloop
 sw t3,0(t2)
 addi t2,t2,4
 addi t0,t0,1
 li t6,256
 bne t0,t6,table
 li t0,0
 li t1,0x04030201
 li t2,0xa55a1234
 mv t3,s3
 add s6,s3,s4
fill:
 xor t4,t0,t2
 sw t4,0(t3)
 add t0,t0,t1
 addi t3,t3,4
 bne t3,s6,fill
 li a0,-1
 li s7,0
begin_crc:
 rdcycle s8
rounds:
 mv a1,s3
wordloop:
 lw a2,0(a1)
 xor a0,a0,a2
 .rept 4
 andi a3,a0,255
 slli a3,a3,2
 add a3,s2,a3
 lw a4,0(a3)
 srli a0,a0,8
 xor a0,a0,a4
 .endr
 addi a1,a1,4
 bne a1,s6,wordloop
 addi s7,s7,1
 bne s7,s5,rounds
 rdcycle s9
 not a0,a0
 sub t0,s9,s8
 sw s7,16(s0)
 sw a0,20(s0)
 sw s8,24(s0)
 sw s9,28(s0)
 sw t0,32(s0)
 li t1,0x43524331
 sw t1,0(s0)
 jal ra,park
park:
 .word 0x0000006f
 .word 0x0000006f
 .word 0x0000006f
"""

CRC_REVC_TEMPLATE = r""".section .text
.option norvc
.option norelax
.globl _start,park_entry,park,begin_crc,rounds
_start:
 auipc s1,0
 li s0,0x2000f000
 sw zero,0(s0)
 sw zero,60(s0)
 sw ra,52(s0)
 lw s10,36(s0)
 addi s10,s10,1
 sw s10,36(s0)
 sw s1,4(s0)
 li t0,1
 sw t0,44(s0)
 addi t0,s1,0x1f4
 sw t0,48(s0)
 li s2,0x20000400
 li s3,0x20001000
 li s4,32768
 li s5,__ROUNDS__
 sw s4,8(s0)
 sw s5,12(s0)
 li t0,0
 li t1,0xedb88320
 mv t2,s2
table:
 mv t3,t0
 li t4,8
bitloop:
 andi t5,t3,1
 srli t3,t3,1
 beqz t5,skip
 xor t3,t3,t1
skip:
 addi t4,t4,-1
 bnez t4,bitloop
 sw t3,0(t2)
 addi t2,t2,4
 addi t0,t0,1
 li t6,256
 bne t0,t6,table
 li t0,0
 li t1,0x04030201
 li t2,0xa55a1234
 mv t3,s3
 add s6,s3,s4
fill:
 xor t4,t0,t2
 sw t4,0(t3)
 add t0,t0,t1
 addi t3,t3,4
 bne t3,s6,fill
 li t0,2
 sw t0,44(s0)
 li a0,-1
 li s7,0
 li t0,3
 sw t0,44(s0)
begin_crc:
 rdcycle s8
rounds:
 mv a1,s3
wordloop:
 lw a2,0(a1)
 xor a0,a0,a2
 .rept 4
 andi a3,a0,255
 slli a3,a3,2
 add a3,s2,a3
 lw a4,0(a3)
 srli a0,a0,8
 xor a0,a0,a4
 .endr
 addi a1,a1,4
 bne a1,s6,wordloop
 addi s7,s7,1
 bne s7,s5,rounds
 rdcycle s9
 not a0,a0
 sub t0,s9,s8
 sw s7,16(s0)
 sw a0,20(s0)
 sw s8,24(s0)
 sw s9,28(s0)
 sw t0,32(s0)
 sw s10,40(s0)
 li t0,4
 sw t0,44(s0)
 rdcycle t1
 sw t1,56(s0)
 li t1,0x43524332
 sw t1,0(s0)
 sw t1,60(s0)
 j park_entry
 .p2align 2
 .org 0x1f0, 0x00
park_entry:
 jal ra,park
park:
 .word 0x0000006f
 .word 0x0000006f
 .word 0x0000006f
"""


def run_cmd(cmd, log_p: pathlib.Path):
    r = sp.run(cmd, stdout=sp.PIPE, stderr=sp.STDOUT, text=True)
    log_p.write_text(f"# CMD: {' '.join(cmd)}\n" + r.stdout, encoding="utf-8")
    if r.returncode != 0:
        raise RuntimeError(f"Command failed ({r.returncode}): {' '.join(cmd)}\n{r.stdout}")
    return r.stdout


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def build_variant(rev: str, rounds: int, src_text: str):
    out_dir = CRC_DIR / f"{rev}_r{rounds}"
    out_dir.mkdir(parents=True, exist_ok=True)
    s_path = out_dir / f"crc32_{rev}_r{rounds}.S"
    elf_p  = out_dir / f"crc32_{rev}_r{rounds}.elf"
    bin_p  = out_dir / f"crc32_{rev}_r{rounds}.bin"
    page_p = out_dir / f"candidate_crc32_{rev}_r{rounds}.bin"
    hex_p  = out_dir / f"crc32_{rev}_r{rounds}.hex"
    dis_p  = out_dir / f"crc32_{rev}_r{rounds}.dis"

    # For RevC, fill gap between `j park_entry` and 0x1f0 with NOP (0x00000013) cleanly
    if rev == "revC":
        # Replace `.org 0x1f0, 0x00` with exact .rept of `nop` after measuring pre-gap size, or assemble once to find offset
        tmp_s = out_dir / "_tmp.S"
        tmp_elf = out_dir / "_tmp.elf"
        tmp_bin = out_dir / "_tmp.bin"
        pre = src_text.split(" .p2align 2")[0]
        tmp_s.write_text(pre + "\npark_entry:\n", encoding="utf-8")
        run_cmd([PREFIX + "gcc", "-march=rv32im", "-mabi=ilp32", "-nostdlib",
                 "-Wl,-Ttext=0,-e,_start,--no-relax", str(tmp_s), "-o", str(tmp_elf)], out_dir / "_tmp.gcc.log")
        run_cmd([PREFIX + "objcopy", "-O", "binary", str(tmp_elf), str(tmp_bin)], out_dir / "_tmp.obj.log")
        pre_len = tmp_bin.stat().st_size
        assert pre_len <= 0x1F0 and pre_len % 4 == 0, f"RevC pre-park code too large: {pre_len} > 496"
        n_nops = (0x1F0 - pre_len) // 4
        nop_block = f" .rept {n_nops}\n nop\n .endr\n"
        src_text = pre + nop_block + "park_entry:\n jal ra,park\npark:\n .word 0x0000006f\n .word 0x0000006f\n .word 0x0000006f\n"
        for p in (tmp_s, tmp_elf, tmp_bin, out_dir / "_tmp.gcc.log", out_dir / "_tmp.obj.log"):
            if p.exists():
                p.unlink()

    s_path.write_text(src_text, encoding="utf-8")
    run_cmd([PREFIX + "gcc", "-march=rv32im", "-mabi=ilp32", "-nostdlib",
             "-Wl,-Ttext=0,-e,_start,--no-relax", str(s_path), "-o", str(elf_p)], out_dir / "gcc.log")
    dis = run_cmd([PREFIX + "objdump", "-d", "-M", "no-aliases", str(elf_p)], dis_p)
    run_cmd([PREFIX + "objcopy", "-O", "binary", str(elf_p), str(bin_p)], out_dir / "objcopy.log")
    raw = bin_p.read_bytes()
    assert len(raw) <= 512 and len(raw) % 4 == 0, f"Bad raw size: {len(raw)}"
    page = raw.ljust(512, b"\xff")
    page_p.write_bytes(page)
    words = struct.unpack("<128I", page)
    hex_p.write_text("".join(f"{w:08x}\n" for w in words), encoding="utf-8")

    # Static audit
    subwords = re.findall(r"\b(lb|lh|lbu|lhu|sb|sh)\b", dis)
    tp_refs  = re.findall(r"\btp\b", dis)
    mcycle_refs = re.findall(r"\bmcycle\b|0xb00", dis, re.I)
    jalr_lines = [l.strip() for l in dis.splitlines() if re.search(r"\bjalr\b|\bjr\b", l)]
    bad_jalr = [l for l in jalr_lines if "00008067" not in l]

    # Locate park label in dis
    m_park = re.search(r"^([0-9a-f]+)\s+<park>:", dis, re.M)
    park_addr = int(m_park.group(1), 16) if m_park else None
    p_idx = park_addr // 4
    guard_words = [f"0x{words[p_idx + k]:08X}" for k in range(-1, 3) if 0 <= p_idx + k < 128]
    tail4_words = [f"0x{words[124 + k]:08X}" for k in range(4)]

    audit = {
        "rev": rev, "rounds": rounds, "raw_bytes": len(raw), "page_bytes": len(page),
        "sha256_page": sha256_bytes(page),
        "first_word": f"0x{words[0]:08X}",
        "park_addr": f"0x{park_addr:03X}",
        "guard_words_around_park": guard_words,
        "tail_0x1f0_0x1fc": tail4_words,
        "subword_cnt": len(subwords),
        "tp_cnt": len(tp_refs),
        "mcycle_cnt": len(mcycle_refs),
        "bad_jalr_cnt": len(bad_jalr),
        "ff_words_count": sum(1 for w in words if w == 0xFFFFFFFF),
        "strict_revc_tail_pass": (tail4_words == ["0x004000EF", "0x0000006F", "0x0000006F", "0x0000006F"]),
    }
    assert audit["first_word"] == "0x00000497", f"First word must be auipc s1,0: {audit['first_word']}"
    assert audit["subword_cnt"] == 0, f"Forbidden subword instructions: {subwords}"
    assert audit["tp_cnt"] == 0, f"Forbidden tp refs: {tp_refs}"
    assert audit["mcycle_cnt"] == 0, f"Forbidden mcycle refs"
    assert audit["bad_jalr_cnt"] == 0, f"Forbidden jalr: {bad_jalr}"
    if rev == "revC":
        assert audit["raw_bytes"] == 512 and audit["park_addr"] == "0x1F4" and audit["strict_revc_tail_pass"]
        assert audit["ff_words_count"] == 0

    (out_dir / "static_audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    return audit


def main():
    CRC_DIR.mkdir(parents=True, exist_ok=True)
    # Reference CRC32 calculation
    data = b"".join(struct.pack("<I", ((i * 0x04030201) & 0xFFFFFFFF) ^ 0xA55A1234) for i in range(8192))
    (CRC_DIR / "block_32k.bin").write_bytes(data)
    crc_r1   = zlib.crc32(data)
    crc_r250 = zlib.crc32(data * 250)
    assert crc_r250 == 0xA45CBD14, f"CRC mismatch: {hex(crc_r250)}"

    orig_src = (ORIG_VIII14 / "crc250.S").read_text(encoding="utf-8")
    orig_page_sha = sha256_bytes((ORIG_VIII14 / "candidate_page.bin").read_bytes())

    audits = []
    for rounds in (250, 1):
        revA_src = orig_src.replace("li s5,250", f"li s5,{rounds}")
        revB_src = CRC_REVB_TEMPLATE.replace("__ROUNDS__", str(rounds))
        revC_src = CRC_REVC_TEMPLATE.replace("__ROUNDS__", str(rounds))
        for rev, src in [("revA", revA_src), ("revB", revB_src), ("revC", revC_src)]:
            a = build_variant(rev, rounds, src)
            audits.append(a)
            print(
                f"[{rev:4s} r={rounds:3d}] raw={a['raw_bytes']:3d}B park={a['park_addr']} "
                f"guard={a['guard_words_around_park']} tail1F0={a['tail_0x1f0_0x1fc']} "
                f"ff={a['ff_words_count']:2d} sha={a['sha256_page'][:16]}...",
                flush=True,
            )

    # Verify RevA r=250 matches VIII14/candidate_page.bin bit-for-bit!
    revA_250 = [a for a in audits if a["rev"] == "revA" and a["rounds"] == 250][0]
    assert revA_250["sha256_page"] == orig_page_sha, f"RevA mismatch vs VIII14: {revA_250['sha256_page']} != {orig_page_sha}"
    print(f"\n[OK] RevA(r=250) matches VIII14/candidate_page.bin BIT-FOR-BIT (SHA={orig_page_sha})")
    print(f"[OK] Expected CRC32: r=1 -> 0x{crc_r1:08X}, r=250 -> 0x{crc_r250:08X}")
    (CRC_DIR / "crc32_build_audits.json").write_text(
        json.dumps({"crc_r1": f"0x{crc_r1:08X}", "crc_r250": f"0x{crc_r250:08X}", "audits": audits}, indent=2),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
