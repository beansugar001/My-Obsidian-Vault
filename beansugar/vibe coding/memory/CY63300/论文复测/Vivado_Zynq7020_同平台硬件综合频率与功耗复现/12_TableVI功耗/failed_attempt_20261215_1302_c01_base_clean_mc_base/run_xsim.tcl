run 120ns
open_saif "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/saif/c01_base_clean_mc_base/c01_base_clean_mc_base.saif"
log_saif [get_objects -r /tb_xsim_saif/dut/*]
run all
close_saif
quit
