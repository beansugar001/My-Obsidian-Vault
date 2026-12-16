set_param general.maxThreads 4
set_part xc7z020clg400-1
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/submodules/quarantine_only.v"
read_xdc "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/m07_quarantine_only/constraints.xdc"
puts "=== STAGE: SYNTH ==="
synth_design -top quarantine_only -part xc7z020clg400-1 -mode out_of_context -include_dirs {"D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/submodules"}  -flatten_hierarchy rebuilt 
report_utilization -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/m07_quarantine_only/util_synth.rpt"
report_utilization -hierarchical -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/m07_quarantine_only/util_synth_hier.rpt"
puts "=== STAGE: OPT ==="
opt_design
puts "=== STAGE: PLACE ==="
place_design
puts "=== STAGE: PHYS_OPT ==="
phys_opt_design
puts "=== STAGE: ROUTE ==="
route_design
puts "=== STAGE: REPORTS ==="
report_utilization -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/m07_quarantine_only/util_impl.rpt"
report_utilization -hierarchical -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/m07_quarantine_only/util_impl_hier.rpt"
report_timing_summary -delay_type min_max -report_unconstrained -check_timing_verbose -max_paths 10 -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/m07_quarantine_only/timing_summary.rpt"
report_timing -delay_type max -max_paths 10 -sort_by group -input_pins -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/m07_quarantine_only/timing_setup.rpt"
report_timing -delay_type min -max_paths 10 -sort_by group -input_pins -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/m07_quarantine_only/timing_hold.rpt"
report_clock_utilization -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/m07_quarantine_only/clock_util.rpt"
report_clock_interaction -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/m07_quarantine_only/clock_interaction.rpt"
report_drc -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/m07_quarantine_only/drc.rpt"
report_methodology -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/m07_quarantine_only/methodology.rpt"
report_power -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/m07_quarantine_only/power_target.rpt"



puts "=== VIVADO_RUN_COMPLETE ==="
exit
