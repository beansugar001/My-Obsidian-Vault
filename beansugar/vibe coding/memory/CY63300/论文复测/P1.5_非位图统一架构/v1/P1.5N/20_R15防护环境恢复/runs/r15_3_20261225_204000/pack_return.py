#!/usr/bin/env python3
"""Pack clean return ZIP with unified paths (rtl/, fw/, tb/, runs/) and SHA256SUMS.txt."""
import hashlib, pathlib, sys, zipfile

ROOT = pathlib.Path(__file__).resolve().parent
SKIP_DIRS = {"xsim.dir", "tmp", "__pycache__", "zip_verify_tmp"}
SKIP_EXTS = {".zip", ".wdb", ".pb", ".jou", ".pyc"}

def collect_files():
    files = []
    for p in sorted(ROOT.rglob("*")):
        if not p.is_file():
            continue
        if any(part in SKIP_DIRS for part in p.relative_to(ROOT).parts):
            continue
        if p.suffix.lower() in SKIP_EXTS or p.name == "SHA256SUMS.txt":
            continue
        files.append(p)
    return files

def main():
    files = collect_files()
    lines = []
    for p in files:
        h = hashlib.sha256(p.read_bytes()).hexdigest()
        lines.append(f"{h}  {p.relative_to(ROOT).as_posix()}")
    manifest = ROOT / "SHA256SUMS.txt"
    manifest.write_text("\n".join(lines) + "\n", encoding="utf-8")

    zip_name = f"RETURN_{ROOT.name}.zip"
    zip_path = ROOT / zip_name
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in files + [manifest]:
            zf.write(p, arcname=f"{ROOT.name}/" + p.relative_to(ROOT).as_posix())
    zsha = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    print(f"PACKED {len(files)} files + SHA256SUMS.txt -> {zip_path} ({zip_path.stat().st_size} B) SHA256={zsha}")

if __name__ == "__main__":
    main()
