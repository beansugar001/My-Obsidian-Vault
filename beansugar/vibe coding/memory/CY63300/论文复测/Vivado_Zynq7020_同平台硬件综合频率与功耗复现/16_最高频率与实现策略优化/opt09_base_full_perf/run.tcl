set_param general.maxThreads 4
set_part xc7z020clg400-1
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/base_clean/clint.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/base_clean/csr_reg.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/base_clean/ctrl.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/base_clean/div.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/base_clean/ex.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/base_clean/gen_dff.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/base_clean/id.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/base_clean/id_ex.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/base_clean/if_id.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/base_clean/pc_reg.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/base_clean/regs.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/base_clean/tinyriscv.v"
read_xdc "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/opt09_base_full_perf/constraints.xdc"
puts "=== STAGE: SYNTH ==="
synth_design -top tinyriscv -part xc7z020clg400-1 -mode out_of_context -include_dirs {"D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/base_clean"}  -flatten_hierarchy rebuilt -directive PerformanceOptimized
report_utilization -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/opt09_base_full_perf/util_synth.rpt"
report_utilization -hierarchical -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/opt09_base_full_perf/util_synth_hier.rpt"
puts "=== STAGE: OPT ==="
opt_design -directive Explore
puts "=== STAGE: PLACE ==="
place_design -directive ExtraNetDelay_high
puts "=== STAGE: PHYS_OPT ==="
phys_opt_design -directive AggressiveExplore
puts "=== STAGE: ROUTE ==="
route_design -directive AggressiveExplore
puts "=== STAGE: REPORTS ==="
report_utilization -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/opt09_base_full_perf/util_impl.rpt"
report_utilization -hierarchical -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/opt09_base_full_perf/util_impl_hier.rpt"
report_timing_summary -delay_type min_max -report_unconstrained -check_timing_verbose -max_paths 10 -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/opt09_base_full_perf/timing_summary.rpt"
report_timing -delay_type max -max_paths 10 -sort_by group -input_pins -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/opt09_base_full_perf/timing_setup.rpt"
report_timing -delay_type min -max_paths 10 -sort_by group -input_pins -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/opt09_base_full_perf/timing_hold.rpt"
report_clock_utilization -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/opt09_base_full_perf/clock_util.rpt"
report_clock_interaction -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/opt09_base_full_perf/clock_interaction.rpt"
report_drc -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/opt09_base_full_perf/drc.rpt"
report_methodology -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/opt09_base_full_perf/methodology.rpt"
report_power -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/opt09_base_full_perf/power_target.rpt"



puts "=== VIVADO_RUN_COMPLETE ==="
exit
