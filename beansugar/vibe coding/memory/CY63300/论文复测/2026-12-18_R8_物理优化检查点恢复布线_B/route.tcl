set_param general.maxThreads 4
open_checkpoint phys.dcp
puts R8_PHYS_OPEN_OK
proc nets {file} {
 set f [open $file w]
 foreach n [get_nets -hier -filter {NAME =~ *query_target* || NAME =~ *bank_addr* || NAME =~ *query_bank*}] {
 puts $f "[get_property NAME $n] [get_property FLAT_PIN_COUNT $n]"
 }
 close $f
}
route_design -directive Explore
write_checkpoint route_finished.dcp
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

