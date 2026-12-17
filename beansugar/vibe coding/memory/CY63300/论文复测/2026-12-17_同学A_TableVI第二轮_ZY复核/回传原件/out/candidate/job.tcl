set_param general.maxThreads 4
set_part xc7z020clg400-1
read_verilog {C:/cy/CY_A_VI_1216/fpga/rtl/candidate/bnbcache.v}
read_verilog {C:/cy/CY_A_VI_1216/fpga/rtl/candidate/clint.v}
read_verilog {C:/cy/CY_A_VI_1216/fpga/rtl/candidate/csr_reg.v}
read_verilog {C:/cy/CY_A_VI_1216/fpga/rtl/candidate/ctrl.v}
read_verilog {C:/cy/CY_A_VI_1216/fpga/rtl/candidate/div.v}
read_verilog {C:/cy/CY_A_VI_1216/fpga/rtl/candidate/ex.v}
read_verilog {C:/cy/CY_A_VI_1216/fpga/rtl/candidate/fnld.v}
read_verilog {C:/cy/CY_A_VI_1216/fpga/rtl/candidate/fnst.v}
read_verilog {C:/cy/CY_A_VI_1216/fpga/rtl/candidate/gen_dff.v}
read_verilog {C:/cy/CY_A_VI_1216/fpga/rtl/candidate/id.v}
read_verilog {C:/cy/CY_A_VI_1216/fpga/rtl/candidate/id_ex.v}
read_verilog {C:/cy/CY_A_VI_1216/fpga/rtl/candidate/if_id.v}
read_verilog {C:/cy/CY_A_VI_1216/fpga/rtl/candidate/ldptr.v}
read_verilog {C:/cy/CY_A_VI_1216/fpga/rtl/candidate/mcu_memory_security.v}
read_verilog {C:/cy/CY_A_VI_1216/fpga/rtl/candidate/mcu_security_system.v}
read_verilog {C:/cy/CY_A_VI_1216/fpga/rtl/candidate/memory_security_instruction_handler.v}
read_verilog {C:/cy/CY_A_VI_1216/fpga/rtl/candidate/metacache_t4.v}
read_verilog {C:/cy/CY_A_VI_1216/fpga/rtl/candidate/pc_reg.v}
read_verilog {C:/cy/CY_A_VI_1216/fpga/rtl/candidate/regs.v}
read_verilog {C:/cy/CY_A_VI_1216/fpga/rtl/candidate/seu.v}
read_verilog {C:/cy/CY_A_VI_1216/fpga/rtl/candidate/tcu.v}
read_verilog {C:/cy/CY_A_VI_1216/fpga/rtl/candidate/tinyriscv.v}
read_xdc clock.xdc
synth_design  -top tinyriscv -part xc7z020clg400-1 -mode out_of_context -include_dirs [list {C:/cy/CY_A_VI_1216/fpga/rtl/candidate} {C:/cy/CY_A_VI_1216/fpga/rtl}] -verilog_define CAP=8 -verilog_define FREE_PIPE=1 -verilog_define HAT_ALLOC_MODE=3 -verilog_define HAT_ENTRIES=256 -verilog_define HAT_MATCH_MODE=2 -verilog_define HAT_MATCH_WIDTH=16 -verilog_define PIPE=0 -verilog_define POL=4  -flatten_hierarchy rebuilt

report_utilization -hierarchical -file synth_hier.rpt
opt_design
place_design
phys_opt_design 
route_design

report_route_status -file route.rpt
if {[catch {report_utilization -hierarchical -hierarchical_depth 20 -hierarchical_min_primitive_count 0 -file deep.rpt} msg]} {puts "OPTIONAL $msg"}
set fh [open cells.tsv w]
puts $fh "instance	ref	orig"
foreach c [get_cells -hierarchical] {
 puts $fh "$c	[get_property REF_NAME $c]	[get_property -quiet ORIG_REF_NAME $c]"
}
close $fh
report_utilization -file util.rpt
report_utilization -hierarchical -file hier.rpt
report_timing_summary -delay_type min_max -report_unconstrained -check_timing_verbose -max_paths 10 -file timing.rpt
report_timing -delay_type max -max_paths 20 -input_pins -file setup.rpt
report_timing -delay_type min -max_paths 10 -file hold.rpt
report_drc -file drc.rpt
report_methodology -file methodology.rpt
report_power -file power.rpt
write_checkpoint -force routed.dcp
write_verilog -force -mode funcsim routed.v

puts TEAM_DONE
exit
