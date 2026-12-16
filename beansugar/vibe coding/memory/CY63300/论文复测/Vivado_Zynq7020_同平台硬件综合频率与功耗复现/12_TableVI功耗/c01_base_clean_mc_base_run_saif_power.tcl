set_param general.maxThreads 4
open_checkpoint "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/c01_base_clean/post_route.dcp"
read_saif -strip_path tb_xsim_saif/dut "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/saif/c01_base_clean_mc_base/c01_base_clean_mc_base.saif"
create_clock -name clk -period 20.0000 [get_ports clk]
report_power -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/saif/c01_base_clean_mc_base/power_saif_50m.rpt"
create_clock -name clk -period 10.0000 [get_ports clk]
report_power -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/saif/c01_base_clean_mc_base/power_saif_100m.rpt"
puts "=== SAIF_POWER_DONE ==="
exit
