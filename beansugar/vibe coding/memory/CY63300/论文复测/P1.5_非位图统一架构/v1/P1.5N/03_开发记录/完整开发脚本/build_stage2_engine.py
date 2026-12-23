"""
P1.5N Stage 2 Builder:
Writes config/{server.json, tasks.json}, manifests/{paper_targets.json, skipped_items.json, rtl_macro_manifest.json},
and engine/common/{env_check.py, collector.py, runner.py} into CY63300_P15N_SERVER_R1.
"""
import csv, json
from pathlib import Path

W = Path(r"D:\CY_SIM\P15N")
PKG = W / "staging" / "CY63300_P15N_SERVER_R1"
N23_JOBS = json.loads(Path(r"D:\CY_SIM\N23\N1\engine\jobs.json").read_text(encoding="utf-8"))

ENV_CHECK_PY = r'''#!/usr/bin/env python3
"""Cross-platform (Windows/Linux) environment, resource, tool & SHA-256 integrity checker."""
import hashlib, json, os, platform, shutil, subprocess, sys
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parent.parent.parent

def detect_ram_gb():
    try:
        if os.name == "nt":
            import ctypes
            class MEMSTAT(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            m = MEMSTAT(); m.dwLength = ctypes.sizeof(MEMSTAT)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            return round(m.ullTotalPhys / (1024**3), 2), round(m.ullAvailPhys / (1024**3), 2)
        else:
            info = {}
            for line in Path("/proc/meminfo").read_text().splitlines():
                k, v = line.split(":", 1)
                info[k.strip()] = int(v.strip().split()[0])
            return round(info.get("MemTotal", 0) / (1024**2), 2), round(info.get("MemAvailable", 0) / (1024**2), 2)
    except Exception:
        return 0.0, 0.0

def find_tool(names, env_vars, fallback_dirs):
    for ev in env_vars:
        val = os.environ.get(ev, "").strip()
        if val:
            for n in names:
                for cand in [Path(val) / n, Path(val) / "bin" / n]:
                    if cand.exists(): return str(cand)
    for n in names:
        w = shutil.which(n)
        if w: return w
    for d in fallback_dirs:
        for n in names:
            p = Path(d) / n
            if p.exists(): return str(p)
    return None

def detect_tools():
    is_win = (os.name == "nt")
    xvlog = find_tool(["xvlog.bat", "xvlog"] if is_win else ["xvlog"],
                      ["VIVADO_BIN", "XILINX_VIVADO"],
                      [r"D:\Xilinx\Vivado\2022.2\bin", r"C:\Xilinx\Vivado\2022.2\bin",
                       "/opt/Xilinx/Vivado/2022.2/bin", "/tools/Xilinx/Vivado/2022.2/bin"])
    vbin = str(Path(xvlog).parent) if xvlog else None
    ext = ".bat" if is_win else ""
    xelab  = str(Path(vbin) / f"xelab{ext}")  if vbin else None
    xsim   = str(Path(vbin) / f"xsim{ext}")   if vbin else None
    vivado = str(Path(vbin) / f"vivado{ext}") if vbin else None

    gcc = find_tool(["riscv-none-embed-gcc.exe", "riscv32-unknown-elf-gcc.exe"] if is_win
                    else ["riscv-none-embed-gcc", "riscv32-unknown-elf-gcc"],
                    ["RISCV_GCC_BIN"],
                    [r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin", "/opt/riscv/bin", "/usr/bin"])
    objdump = None; size_t = None
    if gcc:
        gp = Path(gcc).parent
        pref = Path(gcc).name.replace("gcc.exe", "").replace("gcc", "")
        gext = ".exe" if is_win else ""
        objdump = str(gp / f"{pref}objdump{gext}")
        size_t  = str(gp / f"{pref}size{gext}")
    return {
        "xvlog": xvlog, "xelab": xelab, "xsim": xsim, "vivado": vivado,
        "gcc": gcc, "objdump": objdump, "size": size_t, "python": sys.executable
    }

def verify_sha256sums():
    sf = ROOT / "SHA256SUMS.txt"
    if not sf.exists():
        return {"ok": False, "checked": 0, "mismatches": ["SHA256SUMS.txt missing"]}
    mismatches = []
    checked = 0
    for line in sf.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line: continue
        h_exp, rel = line.split("  ", 1)
        p = ROOT / rel
        if not p.exists():
            mismatches.append(f"MISSING: {rel}")
            continue
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for ch in iter(lambda: f.read(65536), b""): h.update(ch)
        if h.hexdigest() != h_exp:
            mismatches.append(f"MISMATCH: {rel}")
        checked += 1
    return {"ok": len(mismatches) == 0, "checked": checked, "mismatches": mismatches}

def collect_env_info(check_hashes=True):
    tot_ram, avail_ram = detect_ram_gb()
    du = shutil.disk_usage(ROOT)
    tools = detect_tools()
    info = {
        "timestamp": datetime.now().isoformat(),
        "os": platform.platform(),
        "os_name": os.name,
        "python_version": platform.python_version(),
        "cpu_count": os.cpu_count() or 1,
        "ram_total_gb": tot_ram,
        "ram_avail_gb": avail_ram,
        "disk_free_gb": round(du.free / (1024**3), 2),
        "root_dir": str(ROOT),
        "tools": tools,
        "vivado_ready": bool(tools["xvlog"] and tools["xelab"] and tools["xsim"]),
        "sha256_check": verify_sha256sums() if check_hashes else {"skipped": True}
    }
    return info

if __name__ == "__main__":
    print(json.dumps(collect_env_info("--no-hash" not in sys.argv), indent=2, ensure_ascii=False))
'''

COLLECTOR_PY = r'''#!/usr/bin/env python3
"""
P1.5N Automatic RETURN ZIP Packager & Verifier.
Generates RETURN/RETURN_P15N_R1_<STAGE>_<STATUS>_<YYYYMMDD_HHMMSS>.zip
containing summary CSV/JSON, raw logs, env info, skipped manifest, and SHA256SUMS.txt.
"""
import argparse, csv, hashlib, json, sys, zipfile
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parent.parent.parent

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for ch in iter(lambda: f.read(65536), b""): h.update(ch)
    return h.hexdigest()

def build_return_zip(stage: str = "FULL", work_subdir: str = "formal", out_dir: Path = None) -> Path:
    work_dir = ROOT / "work" / work_subdir
    ret_dir = out_dir or (ROOT / "RETURN")
    ret_dir.mkdir(parents=True, exist_ok=True)
    state_file = work_dir / "state.json"
    state = json.loads(state_file.read_text(encoding="utf-8")) if state_file.exists() else {"tasks": {}, "env": {}}
    tasks_cfg = json.loads((ROOT / "config" / "tasks.json").read_text(encoding="utf-8"))
    skipped = json.loads((ROOT / "manifests" / "skipped_items.json").read_text(encoding="utf-8"))

    rows = []
    cnt = {"PASS": 0, "FAIL": 0, "INCOMPLETE": 0, "SKIPPED": 0, "NOT_IMPLEMENTED": 0}
    for t in tasks_cfg["tasks"]:
        tid = t["id"]
        rec = state.get("tasks", {}).get(tid)
        if rec:
            st = rec.get("status", "INCOMPLETE")
            cnt[st] = cnt.get(st, 0) + 1
            rows.append({
                "task_id": tid, "table": t["table"], "queue": t["queue"], "mode": t["mode"],
                "status": st, "func_pass": rec.get("func_pass", False),
                "within_5pct": rec.get("within_5pct", ""),
                "metric_name": rec.get("metric_name", ""),
                "measured": rec.get("measured", ""),
                "paper": rec.get("paper", ""),
                "diff_pct": rec.get("diff_pct", ""),
                "wall_sec": rec.get("wall_sec", ""),
                "note": rec.get("note", ""),
                "log_rel": rec.get("log_rel", "")
            })
        else:
            cnt["INCOMPLETE"] += 1
            rows.append({
                "task_id": tid, "table": t["table"], "queue": t["queue"], "mode": t["mode"],
                "status": "INCOMPLETE", "func_pass": False, "within_5pct": "",
                "metric_name": "", "measured": "", "paper": "", "diff_pct": "",
                "wall_sec": "", "note": "Not executed yet", "log_rel": ""
            })

    for sk in skipped["items"]:
        cnt["SKIPPED"] += 1
        rows.append({
            "task_id": sk["id"], "table": sk["table"], "queue": "SKIPPED", "mode": "skipped",
            "status": "SKIPPED", "func_pass": "", "within_5pct": "",
            "metric_name": "", "measured": "", "paper": "", "diff_pct": "",
            "wall_sec": "", "note": sk["reason"], "log_rel": ""
        })

    if cnt["FAIL"] > 0:
        overall = "FAILED"
    elif cnt["INCOMPLETE"] > 0 and cnt["PASS"] == 0:
        overall = "NO_DATA"
    elif cnt["INCOMPLETE"] > 0:
        overall = "INCOMPLETE"
    else:
        overall = "DONE"

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    zname = f"RETURN_P15N_R1_{stage}_{overall}_{ts}.zip"
    zpath = ret_dir / zname
    prefix = f"RETURN_P15N_R1_{stage}_{ts}"

    summary_json = {
        "stage": stage, "overall_status": overall, "generated_at": datetime.now().isoformat(),
        "counts": cnt, "env": state.get("env", {}), "rows": rows
    }

    sha_lines = []
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as zf:
        def add_bytes(rel: str, data: bytes):
            zf.writestr(f"{prefix}/{rel}", data)
            sha_lines.append(f"{sha256_bytes(data)}  {rel}")

        # summary.json
        add_bytes("summary.json", json.dumps(summary_json, indent=2, ensure_ascii=False).encode("utf-8"))
        # summary.csv
        import io
        buf = io.StringIO()
        if rows:
            w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
            w.writeheader(); w.writerows(rows)
        add_bytes("summary.csv", buf.getvalue().encode("utf-8-sig"))
        # manifests
        for mf in ["paper_targets.json", "skipped_items.json", "rtl_macro_manifest.json"]:
            mp = ROOT / "manifests" / mf
            if mp.exists(): add_bytes(f"manifests/{mf}", mp.read_bytes())
        # raw logs & task outputs from work_dir (exclude xsim.dir / huge temp binaries)
        if work_dir.exists():
            for p in sorted(work_dir.rglob("*")):
                if p.is_file() and "xsim.dir" not in p.parts and "temp" not in p.parts and p.suffix not in (".wdb", ".sdb", ".rlx", ".exe", ".dll"):
                    rel = p.relative_to(work_dir).as_posix()
                    data = p.read_bytes()
                    add_bytes(f"work/{rel}", data)
        zf.writestr(f"{prefix}/SHA256SUMS.txt", ("\n".join(sha_lines) + "\n").encode("utf-8"))

    print(f"[COLLECT] Created {zpath} ({len(sha_lines)} entries, overall={overall}, counts={cnt})")
    return zpath

def verify_return_zip(zpath: Path, extract_to: Path) -> dict:
    if extract_to.exists():
        import shutil; shutil.rmtree(extract_to)
    extract_to.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zpath, "r") as zf:
        zf.extractall(extract_to)
    roots = [d for d in extract_to.iterdir() if d.is_dir()]
    assert len(roots) == 1, f"Expected single root in RETURN zip, got {roots}"
    rdir = roots[0]
    sf = rdir / "SHA256SUMS.txt"
    assert sf.exists(), "Missing SHA256SUMS.txt inside RETURN zip"
    checked = 0
    for line in sf.read_text(encoding="utf-8").splitlines():
        if not line.strip(): continue
        h_exp, rel = line.split("  ", 1)
        p = rdir / rel
        assert p.exists(), f"Missing file in RETURN zip: {rel}"
        assert sha256_file(p) == h_exp, f"SHA256 mismatch in RETURN zip: {rel}"
        checked += 1
    summary = json.loads((rdir / "summary.json").read_text(encoding="utf-8"))
    return {"zip": str(zpath), "root": rdir.name, "files_verified": checked, "overall_status": summary["overall_status"], "counts": summary["counts"]}

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="FULL")
    ap.add_argument("--work-subdir", default="formal")
    ap.add_argument("--verify-zip", default="")
    ap.add_argument("--extract-to", default="")
    args = ap.parse_args()
    if args.verify_zip:
        res = verify_return_zip(Path(args.verify_zip), Path(args.extract_to or (ROOT / "work" / "_verify_ret")))
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        build_return_zip(args.stage, args.work_subdir)
'''

RUNNER_PY = r'''#!/usr/bin/env python3
"""
CY63300 / SEHTAG P1.5N Cross-Platform Concurrent Vivado XSim Runner.
- Modes: start (env -> smoke -> formal -> collect), smoke, formal, recover, collect, status
- Dynamic concurrency based on CPU cores, available RAM, and disk free space
- Per-(tb, defines) snapshot cache compiled once, isolated per-task run directories
- Strict functional & numeric validation; never overwrites logs; checkpoint recovery after crash
"""
import argparse, concurrent.futures, hashlib, json, os, re, shutil, subprocess, sys, threading, time
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "engine" / "common"))
import env_check
import collector
import model_mc

STATE_LOCK = threading.Lock()
SNAP_LOCKS = {}
SNAP_META_LOCK = threading.Lock()

RTL_FILES = [
    "bnbcache.v", "clint.v", "combined.v", "csr_reg.v", "ctrl.v", "div.v",
    "ex.v", "fnld.v", "fnst.v", "gen_dff.v", "hat_core_param.v", "id.v",
    "id_ex.v", "if_id.v", "ldptr.v", "mcu_memory_security.v",
    "mcu_security_system.v", "memory_security_instruction_handler.v",
    "metacache_t4.v", "pc_reg.v", "ram.v", "regs.v", "seu.v", "tcu.v",
    "tinyriscv.v", "rib.v"
]

def get_snap_lock(key: str) -> threading.Lock:
    with SNAP_META_LOCK:
        if key not in SNAP_LOCKS:
            SNAP_LOCKS[key] = threading.Lock()
        return SNAP_LOCKS[key]

def run_cmd(cmd, cwd: Path, log_file: Path, temp_dir: Path, timeout: int):
    env = dict(os.environ)
    env["TEMP"] = str(temp_dir)
    env["TMP"]  = str(temp_dir)
    temp_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    with open(log_file, "w", encoding="utf-8", errors="replace") as fp:
        fp.write(f"CMD: {cmd}\nCWD: {cwd}\nSTART: {datetime.now().isoformat()}\n\n")
        fp.flush()
        proc = subprocess.run(cmd, cwd=str(cwd), shell=True, env=env,
                              stdout=fp, stderr=subprocess.STDOUT, timeout=timeout)
    dt = round(time.time() - t0, 2)
    txt = log_file.read_text(encoding="utf-8", errors="replace")
    return proc.returncode, txt, dt

def ensure_snapshot(tools: dict, work_dir: Path, tb_rel: str, top: str, defs: list, temp_dir: Path) -> Path:
    key_raw = f"{tb_rel}|{top}|{' '.join(sorted(defs))}"
    skey = hashlib.sha256(key_raw.encode("utf-8")).hexdigest()[:12]
    sdir = work_dir / "snapshots" / f"{top}_{skey}"
    with get_snap_lock(skey):
        if (sdir / "xsim.dir" / "SNAP").exists() and (sdir / ".compiled_ok").exists():
            return sdir
        sdir.mkdir(parents=True, exist_ok=True)
        rtl_dir = ROOT / "engine" / "rtl"
        tb_src = ROOT / tb_rel
        def_str = " ".join(f"-d {d}" for d in defs)
        x_line = f'-i "{rtl_dir.as_posix()}" {def_str} "{tb_src.as_posix()}" ' + " ".join(f'"{(rtl_dir / f).as_posix()}"' for f in RTL_FILES)
        (sdir / "x.f").write_text(x_line + "\n", encoding="utf-8")
        (sdir / "e.f").write_text(f"{top} -relax -debug typical -s SNAP\n", encoding="utf-8")
        rc1, t1, _ = run_cmd(f'"{tools["xvlog"]}" -f x.f', sdir, sdir / "compile.txt", temp_dir, 600)
        if rc1 != 0 or re.search(r"^(ERROR:|Fatal:)", t1, re.M):
            raise RuntimeError(f"xvlog failed in {sdir}: rc={rc1}")
        rc2, t2, _ = run_cmd(f'"{tools["xelab"]}" -f e.f', sdir, sdir / "elab.txt", temp_dir, 600)
        if rc2 != 0 or re.search(r"^(ERROR:|Fatal:)", t2, re.M):
            raise RuntimeError(f"xelab failed in {sdir}: rc={rc2}")
        (sdir / ".compiled_ok").write_text(key_raw + "\n", encoding="utf-8")
        return sdir

def _si(v: str) -> int:
    v = v.strip()
    return int(v) if re.fullmatch(r"-?\d+", v) else 0

def execute_task(task: dict, tools: dict, work_dir: Path, is_smoke: bool, srv_cfg: dict) -> dict:
    tid = task["id"]
    run_dir = work_dir / "runs" / tid
    run_dir.mkdir(parents=True, exist_ok=True)
    temp_dir = work_dir / "temp" / tid
    mode = task["mode"]

    # Check free disk before launching
    free_gb = shutil.disk_usage(work_dir).free / (1024**3)
    if free_gb < srv_cfg.get("min_free_gb", 2.0):
        return {"status": "INCOMPLETE", "func_pass": False, "note": f"Low disk {free_gb:.2f}GB < {srv_cfg.get('min_free_gb', 2.0)}GB"}

    try:
        # Mode: offline ELF static analysis (Table IX / Fig. 6-7)
        if mode == "offline_t9":
            out_j = run_dir / "t9_static.json"
            elves = [str(ROOT / e) for e in task["elves"]]
            if not tools.get("objdump") or not tools.get("size"):
                return {"status": "SKIPPED", "func_pass": False, "note": "RISC-V objdump/size not found in PATH"}
            cmd = f'"{tools["python"]}" -B "{ROOT / "engine/table09/analyze_t9_fig67.py"}" --objdump "{tools["objdump"]}" --size "{tools["size"]}" --out "{out_j}" ' + " ".join(f'"{e}"' for e in elves)
            rc, txt, dt = run_cmd(cmd, run_dir, run_dir / "run.txt", temp_dir, 120)
            ok = (rc == 0 and out_j.exists())
            return {"status": "PASS" if ok else "FAIL", "func_pass": ok, "wall_sec": dt,
                    "log_rel": f"runs/{tid}/run.txt", "note": f"Analyzed {len(elves)} ELFs"}

        # Determine TB, top, defines, hex path, and plusargs
        if mode == "bench":
            tb_rel, top, defs = "engine/table08/tb_bench.v", "d3", ["BASE_MODE"]
            hex_p = ROOT / "engine/table08/images" / f"{task['img']}.hex"
            plus = [f"ROM={hex_p.as_posix()}", f"PARK={task['park']:x}", f"BOOT={1 if is_smoke else 0}"]
        elif mode == "irq":
            tb_rel, top = "engine/table07/tb_irq.v", "tb_table7_irq"
            defs = ["BASE_MODE"] if task.get("base") else [
                "CAP=8", "POL=4", "HAT_ENTRIES=256", "HAT_BLOCK_SIZE=64", "HAT_POOL_SHIFT=6",
                "HAT_ALLOC_MODE=5", "HAT_PARALLEL_WIDTH=16", "HAT_MATCH_MODE=1", "HAT_MATCH_WIDTH=32",
                "HAT_ALLOC_ARCH=2", "HAT_SPLIT_POLICY=2", "HAT_FREE_TX_MODE=0", "TRAP_HANDLER=1"
            ]
            hex_p = ROOT / "engine/table07/prebuilt" / f"{task['img']}.hex"
            meta = json.loads((ROOT / "engine/table07/prebuilt" / f"{task['img']}.json").read_text(encoding="utf-8"))
            n_irqs = srv_cfg.get("smoke_irqs", 5) if is_smoke else task.get("target_irqs", 100000)
            period = task.get("period", 100000)
            max_cyc = max(500000, period * (n_irqs + 5))
            plus = [
                f"ROM={hex_p.as_posix()}", f"CFG={'base' if task.get('base') else 'sehtag'}",
                f"WL={tid}", f"CSV={(run_dir / 'irq.csv').as_posix()}",
                f"TARGET_IRQS={n_irqs}", f"PERIOD={period}", "JITTER=0", "SEED=20261222",
                f"MAXCYC={max_cyc}", f"ISR_ENTRY={meta['ISR_ENTRY']}",
                f"ISR_BODY={meta['ISR_BODY']}", f"ISR_MRET={meta['ISR_MRET']}"
            ]
        else:
            tb_rel, top = "engine/common/tb_core.v", "d3"
            cap_mc = task.get("mc", 8)
            pol_mc = task.get("pol", 4)
            hat_n  = task.get("hat", 256)
            defs = ["BASE_MODE"] if task.get("base") else [
                f"CAP={cap_mc}", f"POL={pol_mc}", f"HAT_ENTRIES={hat_n}", "HAT_BLOCK_SIZE=64",
                "HAT_POOL_SHIFT=6", "HAT_ALLOC_MODE=5", "HAT_PARALLEL_WIDTH=16", "HAT_MATCH_MODE=1",
                "HAT_MATCH_WIDTH=32", "HAT_ALLOC_ARCH=2", "HAT_SPLIT_POLICY=2", "HAT_FREE_TX_MODE=0", "TRAP_HANDLER=1"
            ]
            sub = {"iv": "table04", "fifo": "table10", "alloc": "table12", "lookup": "table12", "mc": "table14"}[mode]
            sm_tag = "_sm" if (is_smoke and mode in ("iv", "lookup", "mc")) else ""
            hex_p = ROOT / f"engine/{sub}/prebuilt" / f"{task['img']}{sm_tag}.hex"
            eps = (srv_cfg.get("smoke_episodes", 3) if is_smoke else task.get("episodes", 100)) if mode == "fifo" else 1
            allow_f = 1 if (mode == "iv" and task.get("row") in (5, 10)) else 0
            log_mc = 1 if (mode == "mc" and is_smoke) else 0
            log_ops = 1 if mode in ("alloc", "fifo") else 0
            plus = [
                f"ROM={hex_p.as_posix()}", "LIMIT=120000000", f"ALLOW_FAULT={allow_f}",
                f"LOG_OPS={log_ops}", f"LOG_MC={log_mc}", "WAVE=0",
                f"OPCSV={(run_dir / 'ops.csv').as_posix()}", f"MCCSV={(run_dir / 'mc.csv').as_posix()}",
                f"EPISODES={eps}"
            ]

        sdir = ensure_snapshot(tools, work_dir, tb_rel, top, defs, temp_dir)
        go_args = ["SNAP", "-xsimdir", (sdir / "xsim.dir").as_posix()] + [x for p in plus for x in ("-testplusarg", p)] + ["-runall"]
        (run_dir / "go.f").write_text(" ".join(go_args) + "\n", encoding="utf-8")
        timeout_s = srv_cfg.get("task_timeout_sec", 86400)
        rc, txt, dt = run_cmd(f'"{tools["xsim"]}" -f go.f', run_dir, run_dir / "run.txt", temp_dir, timeout_s)

        if rc != 0 or re.search(r"^(ERROR:|Fatal:|SIM_TIMEOUT|SIM_FAIL|ABORT:)", txt, re.M):
            return {"status": "FAIL", "func_pass": False, "wall_sec": dt, "log_rel": f"runs/{tid}/run.txt", "note": "XSim error/timeout"}

        # Strict per-mode result parsing & functional verification
        if mode == "bench":
            if is_smoke:
                ok = ("BENCH_BOOT " in txt) or ("BENCH_END " in txt)
                return {"status": "PASS" if ok else "FAIL", "func_pass": ok, "wall_sec": dt, "log_rel": f"runs/{tid}/run.txt", "note": "Boot/End smoke check"}
            ok = ("BENCH_END " in txt)
            vals = {}
            for m in re.finditer(r"M(\d+)=([0-9a-fA-F]{8}) E(\d+)=([0-9a-fA-F]{8})", txt):
                vals[f"M{m.group(1)}"] = int(m.group(2), 16)
                vals[f"E{m.group(3)}"] = int(m.group(4), 16)
            for k, exp in task.get("check", {}).items():
                if vals.get(k) != exp:
                    ok = False
            # Compute first item unit cycles for summary (all items saved in metrics.json)
            item_res = []
            for idx_it, fld, units, paper_c, paper_perf in task.get("items", []):
                cyc_v = vals.get(fld, 0)
                unit_c = cyc_v / units if units else 0.0
                diff = (unit_c - paper_c) / paper_c * 100.0 if paper_c else 0.0
                item_res.append({"item": idx_it, "cycles": cyc_v, "units": units, "cyc_per_unit": round(unit_c, 4),
                                 "paper": paper_c, "diff_pct": round(diff, 2), "within_5pct": abs(diff) <= 5.0,
                                 "perf_16mhz": round(16e6 / unit_c, 2) if unit_c > 0 else 0.0})
            (run_dir / "metrics.json").write_text(json.dumps({"vals": vals, "items": item_res}, indent=2), encoding="utf-8")
            it0 = item_res[0] if item_res else {}
            return {"status": "PASS" if ok else "FAIL", "func_pass": ok, "within_5pct": it0.get("within_5pct", ""),
                    "metric_name": "cyc/unit", "measured": it0.get("cyc_per_unit", ""), "paper": it0.get("paper", ""),
                    "diff_pct": it0.get("diff_pct", ""), "wall_sec": dt, "log_rel": f"runs/{tid}/run.txt",
                    "note": f"{len(item_res)} MiBench metric(s)"}

        elif mode == "irq":
            m_sum = re.search(r"T7_SUMMARY (.*)", txt)
            ok = False
            if m_sum:
                kv = dict(tok.split("=", 1) for tok in m_sum.group(1).split() if "=" in tok)
                ok = (kv.get("fw_pass") == "1" and kv.get("req") == kv.get("complete") and
                      kv.get("lost") == "0" and kv.get("dup") == "0" and kv.get("timeout") == "0" and
                      kv.get("deadline_miss") == "0" and kv.get("xz") == "0" and kv.get("faults") == "0")
            deltas = [int(m.group(1)) for m in re.finditer(r"N7_READ id=\d+ delta=(\d+)", txt)]
            p99 = sorted(deltas)[min(len(deltas)-1, int(0.99 * len(deltas)))] if deltas else ""
            mx  = max(deltas) if deltas else ""
            paper_p99 = task.get("paper_p99")
            diff = ((p99 - paper_p99) / paper_p99 * 100.0) if (isinstance(p99, int) and paper_p99) else None
            return {"status": "PASS" if ok else "FAIL", "func_pass": ok,
                    "within_5pct": (abs(diff) <= 5.0) if diff is not None else "",
                    "metric_name": "IRQ_P99_Tread", "measured": p99, "paper": paper_p99 or "",
                    "diff_pct": round(diff, 2) if diff is not None else "", "wall_sec": dt,
                    "log_rel": f"runs/{tid}/run.txt", "note": f"n={len(deltas)} max={mx}"}

        else:
            ok = ("SIM_PASS " in txt)
            regs = []
            for line in txt.splitlines():
                if line.startswith("REGION_END "):
                    regs.append({k: _si(v) for k, v in (t.split("=", 1) for t in line.split()[1:])})
            measured, paper_v, diff = "", task.get("paper"), None
            if mode == "iv" and regs:
                if len(regs) == 1:
                    r = regs[0]
                    measured = round((r["mbox0"] - r["mbox1"]) / max(1, r["mbox2"]), 4)
                else:
                    measured = round(0.5 * ((regs[0]["mbox0"] - regs[0]["mbox1"]) / max(1, regs[0]["mbox2"]) +
                                            (regs[1]["mbox0"] - regs[1]["mbox1"]) / max(1, regs[1]["mbox2"])), 4)
            elif mode == "lookup" and regs:
                r = regs[0]
                measured = round((r["mbox0"] - r["mbox1"]) / max(1, r["mbox2"]), 4)
            elif mode == "alloc" and regs:
                measured = regs[0]["mbox0"]
            elif mode == "mc" and regs:
                r = regs[0]
                measured = round(r["mbox0"] / max(1, r["mbox1"]), 4)
            elif mode == "fifo" and len(regs) >= 3:
                s1 = [regs[i]["mbox0"] / max(1, regs[i]["mbox1"]) for i in range(0, len(regs), 3)]
                measured = round(sum(s1) / len(s1), 4)
            if isinstance(measured, (int, float)) and paper_v:
                diff = (measured - paper_v) / paper_v * 100.0
            return {"status": "PASS" if ok else "FAIL", "func_pass": ok,
                    "within_5pct": (abs(diff) <= 5.0) if diff is not None else "",
                    "metric_name": mode, "measured": measured, "paper": paper_v or "",
                    "diff_pct": round(diff, 2) if diff is not None else "", "wall_sec": dt,
                    "log_rel": f"runs/{tid}/run.txt", "note": f"regions={len(regs)}"}

    except Exception as e:
        return {"status": "FAIL", "func_pass": False, "note": str(e)[:240], "log_rel": f"runs/{tid}/run.txt"}

def save_state(state_file: Path, state: dict):
    with STATE_LOCK:
        state["updated_at"] = datetime.now().isoformat()
        state_file.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")

def run_queue(mode: str, srv_cfg: dict, tasks_cfg: dict, tools: dict, queues_filter: set):
    is_smoke = (mode == "smoke")
    work_sub = "smoke" if is_smoke else "formal"
    work_dir = ROOT / "work" / work_sub
    work_dir.mkdir(parents=True, exist_ok=True)
    state_file = work_dir / "state.json"

    if mode == "recover" and state_file.exists():
        state = json.loads(state_file.read_text(encoding="utf-8"))
    else:
        state = {"mode": work_sub, "env": env_check.collect_env_info(check_hashes=False), "tasks": {}}
        save_state(state_file, state)

    all_tasks = tasks_cfg["tasks"]
    if is_smoke:
        selected = [t for t in all_tasks if t.get("smoke", False)]
    else:
        selected = [t for t in all_tasks if (not queues_filter or t["queue"] in queues_filter)]

    # Dynamic concurrency
    cpu_n = os.cpu_count() or 1
    _, avail_ram = env_check.detect_ram_gb()
    max_w = min(srv_cfg.get("max_workers", 4), max(1, cpu_n // 2), max(1, int(avail_ram // 2)) if avail_ram > 0 else 2)
    print(f"[{mode.upper()}] Tasks={len(selected)}, dynamic_workers={max_w} (cpu={cpu_n}, avail_ram={avail_ram}GB)")

    todo = []
    for t in selected:
        prev = state["tasks"].get(t["id"])
        if mode == "recover" and prev and prev.get("status") == "PASS":
            print(f"  [SKIP PASS] {t['id']}")
            continue
        todo.append(t)

    with concurrent.futures.ThreadPoolExecutor(max_workers=max_w) as ex:
        futs = {ex.submit(execute_task, t, tools, work_dir, is_smoke, srv_cfg): t for t in todo}
        for fut in concurrent.futures.as_completed(futs):
            t = futs[fut]
            res = fut.result()
            with STATE_LOCK:
                state["tasks"][t["id"]] = res
            save_state(state_file, state)
            print(f"  [{res['status']:10s}] {t['id']:22s} | measured={res.get('measured','')} | diff={res.get('diff_pct','')}% | {res.get('wall_sec','')}s")

    stage = "SMOKE" if is_smoke else "FULL"
    collector.build_return_zip(stage=stage, work_subdir=work_sub)
    failed = sum(1 for t in selected if state["tasks"].get(t["id"], {}).get("status") != "PASS")
    return failed == 0

def show_status():
    for sub in ["smoke", "formal"]:
        sf = ROOT / "work" / sub / "state.json"
        if not sf.exists():
            print(f"[{sub.upper()}] No run recorded yet.")
            continue
        st = json.loads(sf.read_text(encoding="utf-8"))
        cnt = {}
        for rec in st.get("tasks", {}).values():
            s = rec.get("status", "INCOMPLETE")
            cnt[s] = cnt.get(s, 0) + 1
        print(f"[{sub.upper()}] updated={st.get('updated_at')} | counts={cnt}")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["start", "smoke", "formal", "recover", "collect", "status"], required=True)
    ap.add_argument("--queues", default="", help="Optional comma-separated queue filter, e.g. A,B,C,D")
    args = ap.parse_args()

    if args.mode == "status":
        show_status(); return
    if args.mode == "collect":
        collector.build_return_zip(stage="FULL", work_subdir="formal"); return

    srv_cfg = json.loads((ROOT / "config" / "server.json").read_text(encoding="utf-8"))
    tasks_cfg = json.loads((ROOT / "config" / "tasks.json").read_text(encoding="utf-8"))
    env_info = env_check.collect_env_info(check_hashes=True)
    if not env_info["sha256_check"]["ok"]:
        print("FATAL: Package SHA256SUMS integrity check failed:", env_info["sha256_check"]["mismatches"])
        sys.exit(1)
    if not env_info["vivado_ready"]:
        print("FATAL: Vivado xvlog/xelab/xsim not detected. Set VIVADO_BIN or add Vivado/2022.2/bin to PATH.")
        sys.exit(2)

    q_filter = set(x.strip() for x in args.queues.split(",") if x.strip())
    if args.mode == "start":
        print("=== STEP 1/2: Automated Smoke Verification ===")
        ok_sm = run_queue("smoke", srv_cfg, tasks_cfg, env_info["tools"], q_filter)
        if not ok_sm:
            print("STOP: Smoke verification failed. Inspect work/smoke/ and RETURN/ before running formal.")
            sys.exit(3)
        print("=== STEP 2/2: Formal Full-Scale Parallel Execution ===")
        ok_fm = run_queue("formal", srv_cfg, tasks_cfg, env_info["tools"], q_filter)
        sys.exit(0 if ok_fm else 4)
    else:
        ok = run_queue(args.mode, srv_cfg, tasks_cfg, env_info["tools"], q_filter)
        sys.exit(0 if ok else 4)

if __name__ == "__main__":
    main()
'''

def main():
    (PKG / "engine/common/env_check.py").write_text(ENV_CHECK_PY, encoding="utf-8")
    (PKG / "engine/common/collector.py").write_text(COLLECTOR_PY, encoding="utf-8")
    (PKG / "engine/common/runner.py").write_text(RUNNER_PY, encoding="utf-8")

    # config/server.json
    server_cfg = {
        "package_version": "P1.5N_SERVER_R1",
        "max_workers": 4,
        "min_free_gb": 2.0,
        "task_timeout_sec": 86400,
        "smoke_irqs": 5,
        "smoke_episodes": 3,
        "formal_rounds": 1,
        "formal_rounds_note": "Single full-scale round per P1.5N requirement (paper uses 20 rounds for Table IV/IX; configurable via formal_rounds).",
        "enable_hw_synth": False,
        "enable_hw_synth_note": "100 MHz Vivado PnR (Table V/VI/XI/XIII) is optional and OFF by default."
    }
    (PKG / "config/server.json").write_text(json.dumps(server_cfg, indent=2, ensure_ascii=False), encoding="utf-8")

    # config/tasks.json (4 queues A/B/C/D)
    tasks = []
    # Queue A: Table VII Normal BASE & Normal SEHTAG (100,000 IRQs x 100,000 cyc)
    tasks.append({"id": "VII_0_BASE_NORMAL",   "table": "VII", "queue": "A", "mode": "irq", "img": "t7_normal_base",   "base": True,  "period": 100000, "target_irqs": 100000, "paper_p99": 24, "smoke": True})
    tasks.append({"id": "VII_1_SEHTAG_NORMAL", "table": "VII", "queue": "A", "mode": "irq", "img": "t7_normal_sehtag", "base": False, "period": 100000, "target_irqs": 100000, "paper_p99": 27, "smoke": True})

    # Queue B: Table VIII all 14 frozen board MiBench images (18 items)
    for j in N23_JOBS:
        if j["mode"] == "bench":
            tasks.append({
                "id": j["id"], "table": "VIII", "queue": "B", "mode": "bench",
                "img": j["img"], "check": j["check"], "items": j["items"],
                "park": j["park"], "ram": j.get("ram"),
                "smoke": j["img"] in ("FW01", "FW11", "FW13")
            })

    # Queue C: Table IV (16 jobs) + Table X normal (1 job) + Table XII (20 jobs)
    paper_t4 = {
        1: (7.0, 11.2), 2: (6.5, 9.3), 3: (7.1, 18.5), 4: (5.4, 9.8), 5: (None, 7.5),
        6: (None, 2.0), 7: (None, 5.2), 8: (2.0, 2.1), 9: (2.0, 5.1), 10: (None, 9.6)
    }
    for rid in range(1, 11):
        for is_base in ([False, True] if rid in (1, 2, 3, 4, 8, 9) else [False]):
            pv = paper_t4[rid][0] if is_base else paper_t4[rid][1]
            tasks.append({
                "id": f"IV_R{rid:02d}_{'BASE' if is_base else 'SEH'}", "table": "IV", "queue": "C",
                "mode": "iv", "img": f"t4_r{rid:02d}_{'base' if is_base else 'seh'}",
                "base": is_base, "row": rid, "paper": pv,
                "smoke": rid in (1, 3, 6)
            })
    tasks.append({"id": "X_NORMAL_FIFO", "table": "X", "queue": "C", "mode": "fifo", "img": "t10_normal", "episodes": 100, "paper": 9.6, "smoke": True})
    paper_t12_lu = {64: 3.8, 128: 4.0, 256: 4.2, 512: 4.5}
    paper_t12_al = {
        (64,50):10.0, (64,75):10.8, (64,90):12.4, (64,99):15.6,
        (128,50):10.1,(128,75):11.0,(128,90):13.0,(128,99):17.8,
        (256,50):10.3,(256,75):11.4,(256,90):14.0,(256,99):20.6,
        (512,50):10.7,(512,75):12.2,(512,90):15.8,(512,99):24.9
    }
    for h in [64, 128, 256, 512]:
        tasks.append({"id": f"XII_H{h}_LOOKUP", "table": "XII", "queue": "C", "mode": "lookup", "img": f"t12_c{h}_lookup", "hat": h, "paper": paper_t12_lu[h], "smoke": (h == 256)})
        for occ in [50, 75, 90, 99]:
            tasks.append({"id": f"XII_H{h}_O{occ}", "table": "XII", "queue": "C", "mode": "alloc", "img": f"t12_c{h}_o{occ}", "hat": h, "occ": occ, "paper": paper_t12_al[(h, occ)], "smoke": (h == 256 and occ == 90)})

    # Queue D: Table XIV (33 jobs) + Table IX offline static analysis (1 job)
    paper_t14_ws16 = {(4,0):5.1, (4,1):3.15, (8,0):5.1, (8,1):2.58, (16,0):2.1, (16,1):2.10}
    for mc in [4, 8, 16]:
        for hot in [0, 1]:
            for ws in [1, 4, 8, 16, 32, 64]:
                if hot == 1 and ws == 1: continue
                tasks.append({
                    "id": f"XIV_MC{mc}_SC{'B' if hot else 'A'}_WS{ws}", "table": "XIV", "queue": "D",
                    "mode": "mc", "img": f"t14_ws{ws}_sc{hot}", "mc": mc, "pol": 3 + hot, "ws": ws, "hot": hot,
                    "paper": paper_t14_ws16.get((mc, hot)) if ws == 16 else None,
                    "smoke": (mc == 8 and ws == 16)
                })
    tasks.append({
        "id": "IX_OFFLINE_STATIC", "table": "IX", "queue": "D", "mode": "offline_t9",
        "elves": ["engine/table08/images/FW01.elf", "engine/table08/images/FW02.elf", "engine/table08/images/FW13.elf"],
        "smoke": True
    })

    (PKG / "config/tasks.json").write_text(json.dumps({"total_tasks": len(tasks), "tasks": tasks}, indent=2, ensure_ascii=False), encoding="utf-8")

    # Manifests
    skipped = {
        "updated_at": "2026-12-23",
        "items": [
            {"id": "VII_2_TO_8_ATTACKS", "table": "VII", "reason": "受限安全异常/攻击注入测试，按 P1.5N 安全边界跳过，不纳入服务器发布包，不标记为通过。"},
            {"id": "X_FAULT_INJECTION", "table": "X", "reason": "受限异常注入回归（UAF/GEN_MISMATCH）不纳入本轮发布包，历史 P1.5M 已独立归档只读证据。"},
            {"id": "SPEC_CPU2006_FULL", "table": "IX / Fig.6 / Fig.7", "reason": "SPEC CPU2006 (bzip2/mcf/libquantum/lbm/sjeng/astar/hmmer/gobmk/milc) 涉及商业授权，未经授权不得打包分发源码。"},
            {"id": "EXT_BASELINES", "table": "I / Fig.5 / XV", "reason": "外部对比方案（ASan--/PTAuth/PACMem/SHORE/HWST128）缺少同环境源码与平台部署条件，仅引用文献对比。"},
            {"id": "HW_100MHZ_PNR_DEFAULT", "table": "V / VI / XI / XIII", "reason": "100 MHz Vivado 布局布线为独立可选任务（默认关闭），须确认服务器资源与授权后单独开启。"},
            {"id": "FPGA_BOARD_RUN", "table": "VII / IV / X (FPGA)", "reason": "无实板约束/引脚/上板授权，本包仅限纯 Vivado XSim 仿真。"}
        ]
    }
    (PKG / "manifests/skipped_items.json").write_text(json.dumps(skipped, indent=2, ensure_ascii=False), encoding="utf-8")
    (PKG / "manifests/paper_targets.json").write_text(json.dumps({
        "table04": paper_t4, "table12_lookup": paper_t12_lu, "table14_ws16": {f"{k[0]}_{k[1]}": v for k, v in paper_t14_ws16.items()}
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    (PKG / "manifests/rtl_macro_manifest.json").write_text(json.dumps({
        "rtl_version": "P1.5N_UNIFIED (M3_HAT_G0_COMMIT + 2-line standard RISC-V IRQ fix)",
        "non_bitmap": True,
        "default_defines": {"CAP": 8, "POL": 4, "HAT_ENTRIES": 256, "HAT_BLOCK_SIZE": 64, "HAT_POOL_SHIFT": 6,
                            "HAT_ALLOC_MODE": 5, "HAT_PARALLEL_WIDTH": 16, "HAT_MATCH_MODE": 1, "HAT_MATCH_WIDTH": 32,
                            "HAT_ALLOC_ARCH": 2, "HAT_SPLIT_POLICY": 2, "HAT_FREE_TX_MODE": 0, "TRAP_HANDLER": 1},
        "base_allocator": "BASE_DIRECT (intrusive direct-pointer free list, zero bitmap)"
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    (PKG / "engine/figures/qualitative_map.json").write_text(json.dumps({
        "Table_I": "Qualitative security taxonomy; hardware checks map to Table IV/VII/X; external schemes literature-only.",
        "Table_II": "Custom ISA encodings verified in engine/rtl/id.v, seu.v, tcu.v, hat_core_param.v.",
        "Table_III": "Architecture parameters frozen in manifests/rtl_macro_manifest.json.",
        "Table_XV": "Security capability matrix; restricted fault-injection items skipped per P1.5N policy."
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Stage 2 complete: {len(tasks)} executable tasks + {len(skipped['items'])} skipped items registered.")

if __name__ == "__main__":
    main()
