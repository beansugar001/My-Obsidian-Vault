set_param general.maxThreads 4
set_part xc7z020clg400-1
read_verilog {C:/cy/CY_A_VI_1216/fpga/rtl/base_clean/clint.v}
read_verilog {C:/cy/CY_A_VI_1216/fpga/rtl/base_clean/csr_reg.v}
read_verilog {C:/cy/CY_A_VI_1216/fpga/rtl/base_clean/ctrl.v}
read_verilog {C:/cy/CY_A_VI_1216/fpga/rtl/base_clean/div.v}
read_verilog {C:/cy/CY_A_VI_1216/fpga/rtl/base_clean/ex.v}
read_verilog {C:/cy/CY_A_VI_1216/fpga/rtl/base_clean/gen_dff.v}
read_verilog {C:/cy/CY_A_VI_1216/fpga/rtl/base_clean/id.v}
read_verilog {C:/cy/CY_A_VI_1216/fpga/rtl/base_clean/id_ex.v}
read_verilog {C:/cy/CY_A_VI_1216/fpga/rtl/base_clean/if_id.v}
read_verilog {C:/cy/CY_A_VI_1216/fpga/rtl/base_clean/pc_reg.v}
read_verilog {C:/cy/CY_A_VI_1216/fpga/rtl/base_clean/regs.v}
read_verilog {C:/cy/CY_A_VI_1216/fpga/rtl/base_clean/tinyriscv.v}
read_xdc clock.xdc
synth_design  -top tinyriscv -part xc7z020clg400-1 -mode out_of_context -include_dirs [list {C:/cy/CY_A_VI_1216/fpga/rtl/base_clean} {C:/cy/CY_A_VI_1216/fpga/rtl}]   -flatten_hierarchy rebuilt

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
