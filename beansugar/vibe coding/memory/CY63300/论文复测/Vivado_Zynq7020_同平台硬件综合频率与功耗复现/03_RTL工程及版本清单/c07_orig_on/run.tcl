set_param general.maxThreads 4
set_part xc7z020clg400-1
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig_on/bnbcache.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig_on/clint.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig_on/csr_reg.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig_on/ctrl.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig_on/div.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig_on/ex.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig_on/fnld.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig_on/fnst.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig_on/gen_dff.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig_on/id.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig_on/id_ex.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig_on/if_id.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig_on/ldptr.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig_on/mcu_memory_security.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig_on/mcu_security_system.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig_on/memory_security_instruction_handler.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig_on/pc_reg.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig_on/regs.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig_on/seu.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig_on/tcu.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig_on/tinyriscv.v"
read_xdc "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/c07_orig_on/constraints.xdc"
puts "=== STAGE: SYNTH ==="
synth_design -top tinyriscv -part xc7z020clg400-1 -mode out_of_context -include_dirs {"D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig_on"}  -flatten_hierarchy rebuilt 
report_utilization -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/c07_orig_on/util_synth.rpt"
report_utilization -hierarchical -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/c07_orig_on/util_synth_hier.rpt"
puts "=== STAGE: OPT ==="
opt_design
puts "=== STAGE: PLACE ==="
place_design
puts "=== STAGE: PHYS_OPT ==="
phys_opt_design
puts "=== STAGE: ROUTE ==="
route_design
puts "=== STAGE: REPORTS ==="
report_utilization -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/c07_orig_on/util_impl.rpt"
report_utilization -hierarchical -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/c07_orig_on/util_impl_hier.rpt"
report_timing_summary -delay_type min_max -report_unconstrained -check_timing_verbose -max_paths 10 -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/c07_orig_on/timing_summary.rpt"
report_timing -delay_type max -max_paths 10 -sort_by group -input_pins -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/c07_orig_on/timing_setup.rpt"
report_timing -delay_type min -max_paths 10 -sort_by group -input_pins -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/c07_orig_on/timing_hold.rpt"
report_clock_utilization -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/c07_orig_on/clock_util.rpt"
report_clock_interaction -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/c07_orig_on/clock_interaction.rpt"
report_drc -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/c07_orig_on/drc.rpt"
report_methodology -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/c07_orig_on/methodology.rpt"
report_power -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/c07_orig_on/power_target.rpt"



# Re-constrain ONLY in-memory clock to 50 MHz (20 ns) for unified 50 MHz power report (placement/routing unchanged!)
create_clock -name clk -period 20.0000 [get_ports clk]
report_power -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/c07_orig_on/power_50m.rpt"

puts "=== VIVADO_RUN_COMPLETE ==="
exit
