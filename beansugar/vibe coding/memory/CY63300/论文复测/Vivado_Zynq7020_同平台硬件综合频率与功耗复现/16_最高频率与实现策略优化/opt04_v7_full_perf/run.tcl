set_param general.maxThreads 4
set_part xc7z020clg400-1
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/v7_xil/bnbcache.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/v7_xil/clint.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/v7_xil/csr_reg.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/v7_xil/ctrl.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/v7_xil/div.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/v7_xil/ex.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/v7_xil/fnld.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/v7_xil/fnst.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/v7_xil/gen_dff.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/v7_xil/id.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/v7_xil/id_ex.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/v7_xil/if_id.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/v7_xil/ldptr.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/v7_xil/mcu_memory_security.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/v7_xil/mcu_security_system.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/v7_xil/memory_security_instruction_handler.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/v7_xil/metacache_t4.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/v7_xil/pc_reg.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/v7_xil/regs.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/v7_xil/seu.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/v7_xil/tcu.v"
read_verilog "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/v7_xil/tinyriscv.v"
read_xdc "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/opt04_v7_full_perf/constraints.xdc"
puts "=== STAGE: SYNTH ==="
synth_design -top tinyriscv -part xc7z020clg400-1 -mode out_of_context -include_dirs {"D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/rtl/v7_xil"} -verilog_define CAP=8 -verilog_define FREE_PIPE=1 -verilog_define HAT_ALLOC_MODE=3 -verilog_define HAT_ENTRIES=256 -verilog_define HAT_MATCH_MODE=2 -verilog_define HAT_MATCH_WIDTH=16 -verilog_define PIPE=0 -verilog_define POL=4 -flatten_hierarchy rebuilt -directive PerformanceOptimized
report_utilization -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/opt04_v7_full_perf/util_synth.rpt"
report_utilization -hierarchical -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/opt04_v7_full_perf/util_synth_hier.rpt"
puts "=== STAGE: OPT ==="
opt_design -directive Explore
puts "=== STAGE: PLACE ==="
place_design -directive ExtraNetDelay_high
puts "=== STAGE: PHYS_OPT ==="
phys_opt_design -directive AggressiveExplore
puts "=== STAGE: ROUTE ==="
route_design -directive AggressiveExplore
puts "=== STAGE: REPORTS ==="
report_utilization -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/opt04_v7_full_perf/util_impl.rpt"
report_utilization -hierarchical -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/opt04_v7_full_perf/util_impl_hier.rpt"
report_timing_summary -delay_type min_max -report_unconstrained -check_timing_verbose -max_paths 10 -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/opt04_v7_full_perf/timing_summary.rpt"
report_timing -delay_type max -max_paths 10 -sort_by group -input_pins -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/opt04_v7_full_perf/timing_setup.rpt"
report_timing -delay_type min -max_paths 10 -sort_by group -input_pins -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/opt04_v7_full_perf/timing_hold.rpt"
report_clock_utilization -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/opt04_v7_full_perf/clock_util.rpt"
report_clock_interaction -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/opt04_v7_full_perf/clock_interaction.rpt"
report_drc -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/opt04_v7_full_perf/drc.rpt"
report_methodology -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/opt04_v7_full_perf/methodology.rpt"
report_power -file "D:/project/RISCV-63300/_analysis/vivado_sehtag_20261215/runs/opt04_v7_full_perf/power_target.rpt"



puts "=== VIVADO_RUN_COMPLETE ==="
exit
