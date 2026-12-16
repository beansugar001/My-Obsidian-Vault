import os, struct, subprocess, sys
from pathlib import Path
sys.dont_write_bytecode = True
w = Path(r"D:\project\RISCV-63300\_analysis\table8_gsm_full")
gcc = r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-gcc.exe"
oc = r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-objcopy.exe"
vvp = r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin\vvp.exe"
env = os.environ.copy()
env["PATH"] = r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin;" + env["PATH"]
bd = w / "build" / "ablations_rv32"
ld = w / "logs" / "ablations_rv32"
subprocess.run([gcc, "-march=rv32im", "-mabi=ilp32", "-O2",
                f"-I{w / 'common'}", f"-I{w / 'src'}", f"-I{w / 'build' / 'pc_ref'}",
                "-c", str(w / "src" / "gsm_ulaw_boundary.c"), "-o", str(bd / "gsm_ulaw_boundary.o")], check=True)
subprocess.run([gcc, "-march=rv32im", "-mabi=ilp32", "-O2", "-nostdlib",
                "-T", str(w / "common" / "link_cy63300.lds"), "-Wl,--gc-sections",
                str(bd / "start_clean.o"), str(bd / "gsm_ulaw_boundary.o"), "-lgcc",
                "-o", str(bd / "gsm_ulaw_boundary.elf")], check=True)
subprocess.run([oc, "-O", "binary", str(bd / "gsm_ulaw_boundary.elf"), str(bd / "gsm_ulaw_boundary.bin")], check=True)
b = (bd / "gsm_ulaw_boundary.bin").read_bytes()
b += b"\x00" * ((-len(b)) % 4)
(bd / "gsm_ulaw_boundary.mem").write_text("".join(f"{struct.unpack_from('<I', b, i)[0]:08x}\n" for i in range(0, len(b), 4)))
r = subprocess.run([vvp, str(w / "rtl" / "tb_soc_perf.vvp"), f"+HEX={bd / 'gsm_ulaw_boundary.mem'}", "+MAXCYC=500000"],
                   capture_output=True, text=True, env=env, check=True)
(ld / "gsm_ulaw_boundary_rtl.log").write_text(r.stdout + r.stderr, encoding="utf-8")
print(r.stdout)
