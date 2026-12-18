set_param general.maxThreads 4
open_checkpoint synth.dcp
opt_design
place_design -directive AltSpreadLogic_high
write_checkpoint placed.dcp
report_design_analysis -congestion -file congestion.rpt
phys_opt_design -directive AggressiveFanoutOpt
report_high_fanout_nets -max_nets 100 -file fanout.rpt
puts "BANK_DRIVERS [llength [get_cells -hier -filter {NAME =~ *query_bank*drv*}]]"
write_checkpoint phys.dcp

proc nets {file} {
 set f [open $file w]
 foreach n [get_nets -hier -filter {NAME =~ *query_target* || NAME =~ *bank_addr* || NAME =~ *query_bank*}] {
 puts $f "[get_property NAME $n] [get_property FLAT_PIN_COUNT $n]"
 }
 close $f
}
nets pre.txt
report_timing_summary -file pre.rpt
report_utilization -file pre_util.rpt
route_design -directive Explore
nets post.txt
report_high_fanout_nets -max_nets 200 -file postfan.rpt
report_route_status -file route.rpt
report_utilization -file routed.rpt
report_utilization -hierarchical -file hierarchy.rpt
report_timing_summary -report_unconstrained -file timing.rpt
report_timing -max_paths 10 -file paths.rpt
check_timing -verbose -file check.rpt
report_drc -file drc.rpt
report_power -file vectorless.rpt
write_checkpoint core.dcp

puts DONE_IMPL
