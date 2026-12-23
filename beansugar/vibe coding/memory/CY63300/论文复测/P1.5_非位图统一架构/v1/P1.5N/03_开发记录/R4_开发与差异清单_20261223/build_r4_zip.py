#!/usr/bin/env python3
"""Build CY63300_P15N_SERVER_R4.zip from r4_dev and diff against r3_ref (NO Vivado/XSim)."""
import ast, hashlib, json, shutil, zipfile
from pathlib import Path

BASE = Path(r"D:\CY_SIM\P15N_R4_20261223_1108")
R3 = BASE / "r3_ref" / "CY63300_P15N_SERVER_R3"
R4 = BASE / "r4_dev" / "CY63300_P15N_SERVER_R4"
ZPATH = BASE / "CY63300_P15N_SERVER_R4.zip"

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for ch in iter(lambda: f.read(65536), b""):
            h.update(ch)
    return h.hexdigest()

def main():
    # Clean any stray __pycache__ before validation/packing
    for pc in list(R4.rglob("__pycache__")):
        shutil.rmtree(pc)
    for bad in [R4 / "work", R4 / "RETURN"]:
        assert not bad.exists(), f"Stray directory in R4: {bad}"

    # Pure in-memory AST syntax-check all .py files (writes zero .pyc!) and check .sh LF / .cmd CRLF
    for pf in sorted(R4.rglob("*.py")):
        ast.parse(pf.read_text(encoding="utf-8"), filename=str(pf))
    for sh in sorted(R4.glob("*.sh")):
        raw = sh.read_bytes()
        assert b"\r\n" not in raw, f"CRLF in {sh.name}"
    for cmd in sorted(R4.glob("*.cmd")):
        raw = cmd.read_bytes()
        assert b"\r\n" in raw, f"Missing CRLF in {cmd.name}"

    # Regenerate SHA256SUMS.txt
    sha_lines = []
    for p in sorted(R4.rglob("*")):
        if p.is_file() and p.name != "SHA256SUMS.txt":
            sha_lines.append(f"{sha256_file(p)}  {p.relative_to(R4).as_posix()}")
    (R4 / "SHA256SUMS.txt").write_text("\n".join(sha_lines) + "\n", encoding="utf-8")

    # Diff R3 vs R4
    r3_files = {p.relative_to(R3).as_posix(): sha256_file(p) for p in sorted(R3.rglob("*")) if p.is_file()}
    r4_files = {p.relative_to(R4).as_posix(): sha256_file(p) for p in sorted(R4.rglob("*")) if p.is_file()}
    added = sorted(set(r4_files) - set(r3_files))
    removed = sorted(set(r3_files) - set(r4_files))
    modified = sorted(k for k in (set(r3_files) & set(r4_files)) if r3_files[k] != r4_files[k])

    # Frozen-core guard: RTL, testbenches, firmware, images, tasks.json, manifests must be 100% untouched!
    for m in modified:
        for frozen_prefix in ("engine/rtl/", "engine/table04/", "engine/table07/", "engine/table08/",
                              "engine/table10/", "engine/table12/", "engine/table14/", "engine/firmware/",
                              "engine/hardware/", "config/tasks.json", "manifests/", "engine/common/tb_core.v",
                              "engine/common/model_mc.py"):
            assert not m.startswith(frozen_prefix), f"FROZEN FILE MODIFIED: {m}"

    diff_info = {
        "r3_file_count": len(r3_files),
        "r4_file_count": len(r4_files),
        "added": added,
        "removed": removed,
        "modified": modified,
        "frozen_core_untouched": True
    }
    (BASE / "offline_test" / "r3_vs_r4_diff.json").write_text(json.dumps(diff_info, indent=2, ensure_ascii=False), encoding="utf-8")

    # Build single-root ZIP
    if ZPATH.exists():
        ZPATH.unlink()
    with zipfile.ZipFile(ZPATH, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(R4.rglob("*")):
            if p.is_file():
                zf.write(p, f"CY63300_P15N_SERVER_R4/{p.relative_to(R4).as_posix()}")

    z_sha = sha256_file(ZPATH)
    print(json.dumps({
        "zip": str(ZPATH),
        "size_bytes": ZPATH.stat().st_size,
        "size_mb": round(ZPATH.stat().st_size / (1024 * 1024), 4),
        "sha256": z_sha,
        "diff": diff_info
    }, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()
