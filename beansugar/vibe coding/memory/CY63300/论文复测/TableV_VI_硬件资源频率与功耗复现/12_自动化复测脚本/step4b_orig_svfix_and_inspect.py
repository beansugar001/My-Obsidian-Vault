import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import qflow
import step3_t5_modules as s3

ROOT = Path(r"D:\project\RISCV-63300\_analysis\t56_hw_eval")


def inspect_batch_a():
    d = json.loads((ROOT / "06_t6_cores/t6_cores_100mhz.json").read_text(encoding="utf-8"))
    print("=== BATCH A CRITICAL PATHS ===")
    for r in d["runs"]:
        cp = r.get("critical_path", {})
        print(f"  {r['run_name']:16s} | {r['status']:8s} | ALM={str(r.get('alm')):>5s} ALUT={str(r.get('comb_alut')):>5s} "
              f"FF={str(r.get('ff')):>5s} M10K={str(r.get('m10k')):>2s} DSP={str(r.get('dsp')):>2s} Fmax={str(r.get('fmax_mhz')):>6s} MHz | "
              f"logic={cp.get('logic_delay_ns')}ns route={cp.get('routing_delay_ns')}ns lvls={cp.get('logic_levels_combout')}")
        if cp.get("from_node"):
            print(f"      FROM: {cp.get('from_node')}")
            print(f"      TO  : {cp.get('to_node')}")


def make_svfix_hat(src_file: Path, dst_file: Path):
    txt = src_file.read_text(encoding="utf-8", errors="replace")
    old = """            for (i = 0; i < 32; i = i + 1) begin
                if (memory_pool_bitmap[i] == 1'b0) begin
                    find_free_pool_block = i;
                    i = 32;
                end
            end"""
    new = """            for (i = 0; i < 32; i = i + 1) begin
                if (find_free_pool_block == -1 && memory_pool_bitmap[i] == 1'b0) begin
                    find_free_pool_block = i;
                end
            end"""
    assert old in txt, "Loop pattern not found in mcu_memory_security.v"
    txt = txt.replace(old, new)
    dst_file.write_text(txt, encoding="utf-8")


def run_orig_svfix():
    for src_name, dst_name in [("orig", "orig_svfix"), ("orig_on", "orig_on_svfix")]:
        src = ROOT / "rtl" / src_name
        dst = ROOT / "rtl" / dst_name
        dst.mkdir(parents=True, exist_ok=True)
        for f in src.glob("*.v"):
            shutil.copy2(f, dst / f.name)
        make_svfix_hat(src / "mcu_memory_security.v", dst / "mcu_memory_security.v")

    sv_opt = ['set_global_assignment -name VERILOG_INPUT_VERSION SYSTEMVERILOG_2005']
    cpu_vp = ["jtag_reg_data_o[*]"]
    r_os = ROOT / "rtl/orig_svfix"
    r_oos = ROOT / "rtl/orig_on_svfix"

    # 1. Standalone m04b_hat_orig_reg_svfix (original register-array HAT!)
    vports = s3.extract_non_clk_ports(r_os / "mcu_memory_security.v", "mcu_memory_security")
    res_m04b = qflow.build_quartus_project(
        proj_dir=ROOT / "05_t5_modules/m04b_hat_orig_reg_svfix",
        top_entity="mcu_memory_security",
        verilog_files=[r_os / "mcu_memory_security.v"],
        include_dirs=[r_os], macros={}, period_ns=10.0, virtual_ports=vports,
        seed=1, effort="fast", extra_qsf=sv_opt,
    )
    res_m04b["module_name"] = "m04b_hat_orig_reg_svfix"
    res_m04b["top_entity"] = "mcu_memory_security"
    print(f"\n[m04b_hat_orig_reg_svfix] status={res_m04b['status']} ALM={res_m04b.get('alm')} ALUT={res_m04b.get('comb_alut')} "
          f"FF={res_m04b.get('ff')} BRAM={res_m04b.get('bram_bits')} Fmax={res_m04b.get('fmax_mhz')} MHz", flush=True)

    # 2. c03b_orig_svfix (hat_enable = 1'b0 -> proves constant-propagation pruning of u_hat!)
    vfiles_or = [p for p in sorted(r_os.glob("*.v")) if p.name not in ("defines.v", "ram.v", "rib.v")]
    res_c03b = qflow.build_quartus_project(
        proj_dir=ROOT / "06_t6_cores/c03b_orig_svfix",
        top_entity="tinyriscv",
        verilog_files=vfiles_or, include_dirs=[r_os], macros={}, period_ns=10.0,
        virtual_ports=cpu_vp, seed=1, effort="fast", extra_qsf=sv_opt,
    )
    res_c03b["run_name"] = "c03b_orig_svfix"
    print(f"[c03b_orig_svfix]         status={res_c03b['status']} ALM={res_c03b.get('alm')} ALUT={res_c03b.get('comb_alut')} "
          f"FF={res_c03b.get('ff')} BRAM={res_c03b.get('bram_bits')} Fmax={res_c03b.get('fmax_mhz')} MHz", flush=True)

    # 3. c04b_orig_on_svfix (live-wired original register-array u_hat!)
    vfiles_oon = [p for p in sorted(r_oos.glob("*.v")) if p.name not in ("defines.v", "ram.v", "rib.v")]
    res_c04b = qflow.build_quartus_project(
        proj_dir=ROOT / "06_t6_cores/c04b_orig_on_svfix",
        top_entity="tinyriscv",
        verilog_files=vfiles_oon, include_dirs=[r_oos], macros={}, period_ns=10.0,
        virtual_ports=cpu_vp, seed=1, effort="fast", extra_qsf=sv_opt,
    )
    res_c04b["run_name"] = "c04b_orig_on_svfix"
    print(f"[c04b_orig_on_svfix]      status={res_c04b['status']} ALM={res_c04b.get('alm')} ALUT={res_c04b.get('comb_alut')} "
          f"FF={res_c04b.get('ff')} BRAM={res_c04b.get('bram_bits')} Fmax={res_c04b.get('fmax_mhz')} MHz", flush=True)

    out = {"m04b_hat_orig_reg_svfix": res_m04b, "c03b_orig_svfix": res_c03b, "c04b_orig_on_svfix": res_c04b}
    (ROOT / "06_t6_cores/orig_svfix_results.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print("[DONE] Saved 06_t6_cores/orig_svfix_results.json")


if __name__ == "__main__":
    inspect_batch_a()
    if len(sys.argv) > 1 and sys.argv[1] == "run":
        run_orig_svfix()
