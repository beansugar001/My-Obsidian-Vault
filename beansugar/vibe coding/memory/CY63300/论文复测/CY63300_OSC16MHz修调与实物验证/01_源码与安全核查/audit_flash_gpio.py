#!/usr/bin/env python3
"""Wrap the read-only STM32 Flash dump (0x08000000..0x08001B30) in a minimal ARM ELF32
and disassemble via Keil fromelf to mathematically verify every GPIOA/GPIOB/TIM1 instruction."""
import re
import struct
import subprocess
from pathlib import Path

WORK = Path(r"D:\project\RISCV-63300\_analysis\cy63300_osc16_20261215\stage1_safety")
FROMELF = r"D:\keil5\ARM\ARMCC\bin\fromelf.exe"
raw = (WORK / "stm32_flash_ro_16k.bin").read_bytes()
used = len(raw)
while used > 0 and raw[used - 1] == 0xFF:
    used -= 1
# Round up to 4 bytes
used = (used + 3) & ~3
code = raw[:used]

# Build a minimal valid ARM ELF32 with .text at 0x08000000 + $t mapping symbol so fromelf disassembles Thumb!
shstr = b"\x00.text\x00.symtab\x00.strtab\x00.shstrtab\x00"
strtab = b"\x00$t\x00flash_image\x00"
# Symbols: null, $t at 0x08000100 (after vector table), flash_image at 0x08000100
sym0 = struct.pack("<IIIBBH", 0, 0, 0, 0, 0, 0)
sym1 = struct.pack("<IIIBBH", 1, 0x080000F0, 0, 0x00, 0, 1)  # STB_LOCAL STT_NOTYPE $t
sym2 = struct.pack("<IIIBBH", 4, 0x080000F1, len(code) - 0xF0, 0x12, 0, 1)  # STB_GLOBAL STT_FUNC
symtab = sym0 + sym1 + sym2

ehdr_sz = 52
phdr_sz = 32
off_text = 0x100
off_sym = (off_text + len(code) + 15) & ~15
off_str = (off_sym + len(symtab) + 15) & ~15
off_shstr = (off_str + len(strtab) + 15) & ~15
off_shdr = (off_shstr + len(shstr) + 15) & ~15

ehdr = struct.pack(
    "<16sHHIIIIIHHHHHH",
    b"\x7fELF\x01\x01\x01\x00" + b"\x00" * 8,
    2,           # ET_EXEC
    40,          # EM_ARM
    1,           # EV_CURRENT
    0x0800016D,  # entry
    ehdr_sz,     # e_phoff
    off_shdr,    # e_shoff
    0x05000002,  # EF_ARM_EABI_VER5 | EF_ARM_HASENTRY
    ehdr_sz, phdr_sz, 1,
    40, 5, 4,    # shdr_sz, shnum=5, shstrndx=4
)
phdr = struct.pack("<IIIIIIII", 1, off_text, 0x08000000, 0x08000000, len(code), len(code), 5, 4)

def shdr(name, typ, flags, addr, off, sz, link=0, info=0, align=1, entsz=0):
    return struct.pack("<IIIIIIIIII", name, typ, flags, addr, off, sz, link, info, align, entsz)

shdrs = b"".join([
    shdr(0, 0, 0, 0, 0, 0),
    shdr(1, 1, 6, 0x08000000, off_text, len(code), 0, 0, 4, 0),
    shdr(7, 2, 0, 0, off_sym, len(symtab), 3, 2, 4, 16),
    shdr(15, 3, 0, 0, off_str, len(strtab), 0, 0, 1, 0),
    shdr(23, 3, 0, 0, off_shstr, len(shstr), 0, 0, 1, 0),
])

buf = bytearray(off_shdr + len(shdrs))
buf[0:ehdr_sz] = ehdr
buf[ehdr_sz:ehdr_sz + phdr_sz] = phdr
buf[off_text:off_text + len(code)] = code
buf[off_sym:off_sym + len(symtab)] = symtab
buf[off_str:off_str + len(strtab)] = strtab
buf[off_shstr:off_shstr + len(shstr)] = shstr
buf[off_shdr:off_shdr + len(shdrs)] = shdrs

elf_p = WORK / "stm32_flash_ro.elf"
elf_p.write_bytes(buf)
r = subprocess.run([FROMELF, "--text", "-c", str(elf_p)], capture_output=True, text=True)
dis_p = WORK / "stm32_flash_ro.dis"
dis_p.write_text(r.stdout + "\n" + r.stderr, encoding="utf-8")

lines = r.stdout.splitlines()
print(f"Disassembled {len(lines)} lines (rc={r.returncode})")
# Print sections around every 0x40010c00 or GPIO/RCC write
for idx, ln in enumerate(lines):
    if "40010c00" in ln.lower() or "40010800" in ln.lower() or "40021000" in ln.lower():
        lo = max(0, idx - 18)
        hi = min(len(lines), idx + 4)
        print(f"\n--- Context around line {idx+1}: {ln.strip()} ---")
        for j in range(lo, hi):
            print(lines[j])
