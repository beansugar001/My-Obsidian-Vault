from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import subprocess


HERE = Path(__file__).resolve().parent
REPO = Path("D:/project/RISCV-63300/三方测试/Repo_Fanglongrui")
RTL = REPO / "rtl"
REVISION = "189fff578a44b61a328af08e32e60ac890b19a91"
GCC_DIR = Path("D:/project/tools/xpack-riscv-none-embed-gcc-8.3.0-2.3/bin")
IVL = Path("D:/project/tools/iverilog-msys2-v12/ucrt64/bin")
V2C_SHA256 = "08e4c87c985e56ce9beb09fd967dd7b4ad3b602dcd62f3a4a1002c64ddb4098a"
PAGE_SIZE = 512


def run(args, cwd, log=None, env=None):
    result = subprocess.run(
        [str(arg) for arg in args], cwd=cwd, env=env, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, timeout=40,
    )
    if log is not None:
        (cwd / log).write_bytes(result.stdout)
    if result.returncode:
        raise RuntimeError(result.stdout.decode("utf-8", errors="replace"))
    return result.stdout.decode("utf-8", errors="replace")


def make_binary(out, name, definitions):
    prefix = "riscv-none-embed-"
    run([GCC_DIR / (prefix + "gcc.exe"), *definitions, "-march=rv32im", "-mabi=ilp32",
         "-nostdlib", "-Wl,-Ttext=0,-e,_start,--no-relax",
         "../../registration.S", "-o", f"{name}.elf"], out, f"{name}_build.log")
    run([GCC_DIR / (prefix + "objcopy.exe"), "-O", "binary",
         f"{name}.elf", f"{name}.bin"], out)
    run([GCC_DIR / (prefix + "objdump.exe"), "-d", f"{name}.elf"],
        out, f"{name}.disasm.log")
    data = (out / f"{name}.bin").read_bytes()
    if not data or len(data) > PAGE_SIZE or len(data) % 4:
        raise ValueError(f"{name}: invalid startup page length {len(data)}")
    return data


def main():
    git = ["git", "-c", f"safe.directory={REPO.as_posix()}", "-C", REPO]
    commit = run([*git, "rev-parse", "HEAD"], HERE).strip()
    status = run([*git, "status", "--porcelain", "--untracked-files=all", "--", "rtl"], HERE)
    if commit != REVISION or status.strip():
        raise ValueError("Reference RTL does not match the reviewed revision")

    v2c_file = HERE.parent / "stack_sram_handshake_20261124/preflight/flash.bin"
    v2c = v2c_file.read_bytes()
    if len(v2c) != 65536 or sha256(v2c).hexdigest() != V2C_SHA256:
        raise ValueError("Archived V2C image does not match the verified baseline")

    out = HERE / "runs" / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    out.mkdir(parents=True, exist_ok=False)
    print(out, flush=True)
    board = make_binary(out, "board", [])
    reference = make_binary(out, "reference", ["-DREFERENCE_SOC"])
    words = [f"{word:08x}" for (word,) in struct.iter_unpack("<I", reference)]
    words += ["00000013"] * (256 - len(words))
    (out / "reference.hex").write_text("\n".join(words) + "\n", encoding="ascii")
    modules = sorted(path for group in ("core", "utils", "perips", "debug", "soc")
                     for path in (RTL / group).glob("*.v"))
    env = {**os.environ, "PATH": str(IVL) + os.pathsep + os.environ["PATH"]}
    run([IVL / "iverilog.exe", "-g2012", "-s", "tb_registration", "-I", RTL / "core",
         "-o", "reference.vvp", "../../tb_registration.sv", *modules],
        out, "compile.log", env)
    result = run([IVL / "vvp.exe", "-n", "reference.vvp"], out, "simulation.log", env)
    if "PASS: registration held until explicit cleanup" not in result:
        raise ValueError("Reference simulation lacks its completion marker")

    page = board.ljust(PAGE_SIZE, b"\xff")
    offsets = [i for i, (old, new) in enumerate(zip(v2c[:PAGE_SIZE], page)) if old != new]
    (out / "candidate_page.bin").write_bytes(page)
    manifest = {
        "scope": "offline; legal PLM entry bounds only; no board access",
        "reference_rtl": commit,
        "source_sha256": sha256((HERE / "registration.S").read_bytes()).hexdigest(),
        "testbench_sha256": sha256((HERE / "tb_registration.sv").read_bytes()).hexdigest(),
        "board_binary_bytes": len(board),
        "board_binary_sha256": sha256(board).hexdigest(),
        "page_bytes": len(page),
        "candidate_page_sha256": sha256(page).hexdigest(),
        "v2c_sha256": V2C_SHA256,
        "page_change_count": len(offsets),
        "first_changed_offset": offsets[0],
        "last_changed_offset": offsets[-1],
        "expected_full_flash_sha256_if_loaded": sha256(page + v2c[PAGE_SIZE:]).hexdigest(),
        "reference_simulation": "PASS",
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(result, end="")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
