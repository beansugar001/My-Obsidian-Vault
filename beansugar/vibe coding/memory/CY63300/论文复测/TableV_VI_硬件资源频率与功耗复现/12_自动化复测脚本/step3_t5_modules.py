import concurrent.futures as cf
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import qflow

ROOT = Path(r"D:\project\RISCV-63300\_analysis\t56_hw_eval")


def extract_non_clk_ports(vfile: Path, module_name: str):
    """Parse Verilog module port names and return all ports except 'clk' (for VIRTUAL_PIN ON)."""
    txt = vfile.read_text(encoding="utf-8", errors="replace")
    txt = re.sub(r"//.*", "", txt)
    txt = re.sub(r"/\*.*?\*/", "", txt, flags=re.S)
    m = re.search(rf"\bmodule\s+{re.escape(module_name)}\b.*?\((.*?)\)\s*;", txt, re.S)
    if not m:
        return []
    header = m.group(1)
    ports = []
    for item in header.split(","):
        item = item.strip()
        if not item:
            continue
        # Last identifier in ANSI port declaration
        ids = re.findall(r"[A-Za-z_][A-Za-z0-9_]*", item)
        if ids:
            pname = ids[-1]
            if pname not in ("clk", "clock"):
                ports.append(f"{pname}")
    # Also wildcard vector ports nicely
    return [f"{p}" for p in dict.fromkeys(ports)]


def run_module(spec):
    name, top, vfiles, inc_dirs, macros = spec
    proj = ROOT / "05_t5_modules" / name
    # Extract ports from the file defining `top`
    vports = []
    for vf in vfiles:
        p = Path(vf)
        if f"module {top}" in p.read_text(encoding="utf-8", errors="replace"):
            vports = extract_non_clk_ports(p, top)
            break
    # Note: for vector ports in Quartus QSF, virtual pin on port name works cleanly for both scalar and bus!
    res = qflow.build_quartus_project(
        proj_dir=proj,
        top_entity=top,
        verilog_files=vfiles,
        include_dirs=inc_dirs,
        macros=macros,
        period_ns=10.0,
        virtual_ports=vports,
        seed=1,
        effort="fast",
    )
    res["module_name"] = name
    res["top_entity"] = top
    print(f"[T5 {name:18s}] status={res['status']:8s} ALM={str(res.get('alm')):>6s} ALUT={str(res.get('comb_alut')):>6s} "
          f"FF={str(res.get('ff')):>6s} BRAM={str(res.get('bram_bits')):>7s} M10K={str(res.get('m10k')):>3s} "
          f"Fmax={str(res.get('fmax_mhz')):>7s} MHz ({res['timings']})", flush=True)
    return res


def main():
    v3 = ROOT / "rtl/v3"
    orig = ROOT / "rtl/orig"
    sub = ROOT / "rtl/submodules"
    v3_macros = dict(CAP=8, POL=4, PIPE=0, FREE_PIPE=1, HAT_ALLOC_MODE=3, HAT_MATCH_MODE=2, HAT_MATCH_WIDTH=16)

    specs = [
        ("m01_tcu",             "tcu",                                 [v3 / "tcu.v"],                                                     [v3],   v3_macros),
        ("m02_seu",             "seu",                                 [v3 / "seu.v"],                                                     [v3],   v3_macros),
        ("m03a_ldptr",          "ldptr",                               [v3 / "ldptr.v"],                                                   [v3],   v3_macros),
        ("m03b_fnst",           "fnst",                                [v3 / "fnst.v"],                                                    [v3],   v3_macros),
        ("m03c_fnld",           "fnld",                                [v3 / "fnld.v"],                                                    [v3],   v3_macros),
        ("m04_hat_orig_reg",    "mcu_memory_security",                 [orig / "mcu_memory_security.v"],                                   [orig], {}),
        ("m05_hat_bram_v3",     "mcu_memory_security",                 [v3 / "mcu_memory_security.v"],                                     [v3],   v3_macros),
        ("m06_metacache_v3",    "metacache_t4",                        [v3 / "metacache_t4.v"],                                            [v3],   v3_macros),
        ("m07_bnbcache_orig",   "bnbcache",                            [v3 / "bnbcache.v"],                                                [v3],   v3_macros),
        ("m08_handler_rev4",    "memory_security_instruction_handler", [v3 / "memory_security_instruction_handler.v"],                     [v3],   v3_macros),
        ("m09_hat_mc_combined", "combined",                            [v3 / "metacache_t4.v", v3 / "mcu_memory_security.v", v3 / "combined.v"], [v3], v3_macros),
        ("m10_quarantine_only", "quarantine_only",                     [sub / "quarantine_only.v"],                                        [],     {}),
        ("m11_metaindex_only",  "metaindex_only",                      [sub / "metaindex_only.v"],                                         [],     {}),
    ]

    print(f"Launching {len(specs)} Table V standalone Quartus P&R jobs across 4 workers...", flush=True)
    results = []
    with cf.ThreadPoolExecutor(max_workers=4) as ex:
        for res in ex.map(run_module, specs):
            results.append(res)

    out_p = ROOT / "05_t5_modules/t5_standalone.json"
    out_p.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[DONE] Saved {out_p}")


if __name__ == "__main__":
    main()
