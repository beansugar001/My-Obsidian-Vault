import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import qflow
import step3_t5_modules as s3

ROOT = Path(r"D:\project\RISCV-63300\_analysis\t56_hw_eval")
orig = ROOT / "rtl/orig"

# 1. Re-run m04_hat_orig_reg with SYSTEMVERILOG_2005 (needed for 0-arg functions in original Repo_Fanglongrui!)
vports = s3.extract_non_clk_ports(orig / "mcu_memory_security.v", "mcu_memory_security")
res_m04 = qflow.build_quartus_project(
    proj_dir=ROOT / "05_t5_modules/m04_hat_orig_reg",
    top_entity="mcu_memory_security",
    verilog_files=[orig / "mcu_memory_security.v"],
    include_dirs=[orig],
    macros={},
    period_ns=10.0,
    virtual_ports=vports,
    seed=1,
    effort="fast",
    extra_qsf=['set_global_assignment -name VERILOG_INPUT_VERSION SYSTEMVERILOG_2005'],
)
res_m04["module_name"] = "m04_hat_orig_reg"
res_m04["top_entity"] = "mcu_memory_security"
print(f"[m04_hat_orig_reg SV2005] status={res_m04['status']} ALM={res_m04.get('alm')} ALUT={res_m04.get('comb_alut')} "
      f"FF={res_m04.get('ff')} BRAM={res_m04.get('bram_bits')} Fmax={res_m04.get('fmax_mhz')} MHz", flush=True)

# 2. Re-parse all 13 modules with updated comb_alut regex
t5_p = ROOT / "05_t5_modules/t5_standalone.json"
data = json.loads(t5_p.read_text(encoding="utf-8"))
new_data = []
for row in data:
    if row["module_name"] == "m04_hat_orig_reg":
        new_data.append(res_m04)
    else:
        r2 = qflow.parse_quartus_reports(Path(row["proj_dir"]), 10.0)
        r2["status"] = row["status"]
        r2["timings"] = row["timings"]
        r2["module_name"] = row["module_name"]
        r2["top_entity"] = row["top_entity"]
        new_data.append(r2)
t5_p.write_text(json.dumps(new_data, indent=2, ensure_ascii=False), encoding="utf-8")
for r in new_data:
    print(f"  {r['module_name']:20s}: status={r['status']:8s} ALM={str(r.get('alm')):>6s} ALUT={str(r.get('comb_alut')):>6s} "
          f"FF={str(r.get('ff')):>6s} M10K={str(r.get('m10k')):>3s} Fmax={str(r.get('fmax_mhz')):>7s}")
