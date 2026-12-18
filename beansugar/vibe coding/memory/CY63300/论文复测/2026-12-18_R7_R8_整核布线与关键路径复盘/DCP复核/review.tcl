set_param general.maxThreads 4
foreach m {R7 R8} {
 open_checkpoint $m.dcp
 report_high_fanout_nets -max_nets 200 -file $m.fan.rpt
 set f [open $m.nets w]
 foreach n [get_nets -hier -filter {NAME =~ *query_target* || NAME =~ *bank_addr* || NAME =~ *query_bank* || NAME =~ *group_cursor* || NAME =~ *pm_free_alloc*}] {puts $f "$n [get_property FLAT_PIN_COUNT $n]"}
 close $f
 set f [open $m.paths w]
 foreach p [get_timing_paths -max_paths 1000 -nworst 1] {puts $f "[get_property SLACK $p] [get_property STARTPOINT_PIN $p] [get_property ENDPOINT_PIN $p]"}
 close $f
 foreach {id pat} {query *query_target* bank *query_bank* clear *bnbcache/clear cursor *group_cursor* mc *u_mc_t4*} {
  set ns [get_nets -quiet -hier -filter "NAME =~ $pat"]
  if {[llength $ns]} {catch {report_timing -through $ns -max_paths 2 -file $m.$id.rpt} msg; puts "$id [string range $msg 0 100]"}
 }
 close_design
}
puts REVIEW_DONE
