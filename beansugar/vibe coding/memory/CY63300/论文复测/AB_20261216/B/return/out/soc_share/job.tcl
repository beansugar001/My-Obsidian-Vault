set_param general.maxThreads 4
set_part xc7z020clg400-1
read_verilog {C:/Users/learner/Desktop/CY_B/fpga/rtl/v7_xil/bnbcache.v}
read_verilog {C:/Users/learner/Desktop/CY_B/fpga/rtl/v7_xil/clint.v}
read_verilog {C:/Users/learner/Desktop/CY_B/fpga/rtl/v7_xil/csr_reg.v}
read_verilog {C:/Users/learner/Desktop/CY_B/fpga/rtl/v7_xil/ctrl.v}
read_verilog {C:/Users/learner/Desktop/CY_B/fpga/rtl/v7_xil/div.v}
read_verilog {C:/Users/learner/Desktop/CY_B/fpga/rtl/v7_xil/ex.v}
read_verilog {C:/Users/learner/Desktop/CY_B/fpga/rtl/v7_xil/fnld.v}
read_verilog {C:/Users/learner/Desktop/CY_B/fpga/rtl/v7_xil/fnst.v}
read_verilog {C:/Users/learner/Desktop/CY_B/fpga/rtl/v7_xil/gen_dff.v}
read_verilog {C:/Users/learner/Desktop/CY_B/fpga/rtl/v7_xil/id.v}
read_verilog {C:/Users/learner/Desktop/CY_B/fpga/rtl/v7_xil/id_ex.v}
read_verilog {C:/Users/learner/Desktop/CY_B/fpga/rtl/v7_xil/if_id.v}
read_verilog {C:/Users/learner/Desktop/CY_B/fpga/rtl/v7_xil/ldptr.v}
read_verilog {C:/Users/learner/Desktop/CY_B/fpga/rtl/v7_xil/mcu_memory_security.v}
read_verilog {C:/Users/learner/Desktop/CY_B/fpga/rtl/v7_xil/mcu_security_system.v}
read_verilog {C:/Users/learner/Desktop/CY_B/fpga/rtl/v7_xil/memory_security_instruction_handler.v}
read_verilog {C:/Users/learner/Desktop/CY_B/fpga/rtl/v7_xil/metacache_t4.v}
read_verilog {C:/Users/learner/Desktop/CY_B/fpga/rtl/v7_xil/pc_reg.v}
read_verilog {C:/Users/learner/Desktop/CY_B/fpga/rtl/v7_xil/regs.v}
read_verilog {C:/Users/learner/Desktop/CY_B/fpga/rtl/v7_xil/rib.v}
read_verilog {C:/Users/learner/Desktop/CY_B/fpga/rtl/v7_xil/seu.v}
read_verilog {C:/Users/learner/Desktop/CY_B/fpga/rtl/soc_top.v}
read_verilog {C:/Users/learner/Desktop/CY_B/fpga/rtl/v7_xil/tcu.v}
read_verilog {C:/Users/learner/Desktop/CY_B/fpga/rtl/v7_xil/tinyriscv.v}
read_xdc clock.xdc
synth_design  -top soc_top -part xc7z020clg400-1 -mode out_of_context -include_dirs [list {C:/Users/learner/Desktop/CY_B/fpga/rtl/v7_xil} {C:/Users/learner/Desktop/CY_B/fpga/rtl}] -verilog_define CAP=8 -verilog_define FREE_PIPE=1 -verilog_define HAT_ALLOC_MODE=3 -verilog_define HAT_ENTRIES=256 -verilog_define HAT_MATCH_MODE=2 -verilog_define HAT_MATCH_WIDTH=16 -verilog_define PIPE=0 -verilog_define POL=4 -resource_sharing on -flatten_hierarchy rebuilt

report_utilization -hierarchical -file synth_hier.rpt
opt_design
place_design
phys_opt_design 
route_design

report_route_status -file route.rpt
report_utilization -file util.rpt
report_utilization -hierarchical -file hier.rpt
report_timing_summary -delay_type min_max -report_unconstrained -check_timing_verbose -max_paths 10 -file timing.rpt
report_timing -delay_type max -max_paths 20 -input_pins -file setup.rpt
report_timing -delay_type min -max_paths 10 -file hold.rpt
report_drc -file drc.rpt
report_methodology -file methodology.rpt
report_power -file power.rpt
write_checkpoint -force routed.dcp

puts TEAM_DONE
exit
