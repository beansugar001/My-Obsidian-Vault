from pathlib import Path
import subprocess
import struct

root = Path(__file__).resolve().parent
source = root / "CY63300_P15N_SERVER_R4" / "engine"
out = root / "t10"
out.mkdir(exist_ok=True)
fw = source / "firmware"
tools = Path(r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin")
flags = ["-O2", "-march=rv32im", "-mabi=ilp32", "-nostdlib", "-fno-builtin",
         "-ffixed-x27", "-msmall-data-limit=0", "-I../firmware",
         "-Wl,-T,../firmware/link.ld,--no-relax", "../firmware/start.S", "fw_t10_normal.c"]


def compile_image():
    name = "t10_normal"
    def call(tool, *args):
        return subprocess.check_output([tools / ("riscv-none-embed-" + tool + ".exe"), *args], cwd=out)
    call("gcc", *flags, "-o", name+".elf")
    call("objcopy", "-O", "binary", name+".elf", name+".bin")
    code = (out / (name+".bin")).read_bytes()
    (out / (name+".hex")).write_text("".join(f"{word:08x}\n" for word, in struct.iter_unpack("<I",code)),encoding="ascii")
    (out / (name+".dis")).write_bytes(call("objdump","-d",name+".elf"))
    return code


if __name__ == "__main__":
    import shutil
    shutil.copytree(fw,root/"firmware",dirs_exist_ok=True)
    c = out/"fw_t10_normal.c"
    orig = (source/"table10"/c.name).read_text(encoding="utf8")
    c.write_text(orig,encoding="utf8")
    old = compile_image()
    assert old == (source/"table10/prebuilt/t10_normal.bin").read_bytes()
    c.write_text(orig.replace("if (r0 != old_a0)", """/* Observe numeric equality separately. The CPU tracks each pointer's generation. */
    uint32_t address_diff;
    asm volatile("xor %0, %1, %2" : "=r"(address_diff) : "r"(r0), "r"(old_a0));
    if (address_diff != 0)"""),encoding="utf8")
    new = compile_image()
    print("Identical R4 machine code through third MARK_END:",old[:0x12c]==new[:0x12c])
    print((out/"t10_normal.dis").read_text()[-1230:])
    (out/"rebuild.txt").write_text("xPack GCC 8.3.0 / engine/table10\nriscv-none-embed-gcc "+" ".join(flags)+
        " -o prebuilt/t10_normal.elf\nriscv-none-embed-objcopy -O binary prebuilt/t10_normal.elf prebuilt/t10_normal.bin\n"
        "riscv-none-embed-objdump -d prebuilt/t10_normal.elf > prebuilt/t10_normal.dis\n"
        "HEX: little-endian uint32, one eight-digit word per line.\n",encoding="ascii")
