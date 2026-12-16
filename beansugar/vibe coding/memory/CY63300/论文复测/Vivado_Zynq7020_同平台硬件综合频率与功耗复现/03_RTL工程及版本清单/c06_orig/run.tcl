set_param general.maxThreads 4
set_part xc7z020clg400-1
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig/bnbcache.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig/clint.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig/csr_reg.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig/ctrl.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig/div.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig/ex.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig/fnld.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig/fnst.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig/full_handshake_rx.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig/full_handshake_tx.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig/gen_buf.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig/gen_dff.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig/id.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig/id_ex.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig/if_id.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig/ldptr.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig/mcu_memory_security.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig/mcu_security_system.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig/memory_security_instruction_handler.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig/pc_reg.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig/regs.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig/seu.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig/tcu.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig/tinyriscv.v"
read_xdc "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/c06_orig/constraints.xdc"
puts "=== STAGE: SYNTH ==="
synth_design -top tinyriscv -part xc7z020clg400-1 -mode out_of_context -include_dirs {"D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/orig"}  -flatten_hierarchy rebuilt 
report_utilization -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/c06_orig/util_synth.rpt"
report_utilization -hierarchical -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/c06_orig/util_synth_hier.rpt"
puts "=== STAGE: OPT ==="
opt_design
puts "=== STAGE: PLACE ==="
place_design
puts "=== STAGE: PHYS_OPT ==="
phys_opt_design
puts "=== STAGE: ROUTE ==="
route_design
puts "=== STAGE: REPORTS ==="
report_utilization -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/c06_orig/util_impl.rpt"
report_utilization -hierarchical -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/c06_orig/util_impl_hier.rpt"
report_timing_summary -delay_type min_max -report_unconstrained -check_timing_verbose -max_paths 10 -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/c06_orig/timing_summary.rpt"
report_timing -delay_type max -max_paths 10 -sort_by group -input_pins -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/c06_orig/timing_setup.rpt"
report_timing -delay_type min -max_paths 10 -sort_by group -input_pins -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/c06_orig/timing_hold.rpt"
report_clock_utilization -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/c06_orig/clock_util.rpt"
report_clock_interaction -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/c06_orig/clock_interaction.rpt"
report_drc -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/c06_orig/drc.rpt"
report_methodology -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/c06_orig/methodology.rpt"
report_power -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/c06_orig/power_target.rpt"



# Re-constrain ONLY in-memory clock to 50 MHz (20 ns) for unified 50 MHz power report (placement/routing unchanged!)
create_clock -name clk -period 20.0000 [get_ports clk]
report_power -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/c06_orig/power_50m.rpt"

puts "=== VIVADO_RUN_COMPLETE ==="
exit
