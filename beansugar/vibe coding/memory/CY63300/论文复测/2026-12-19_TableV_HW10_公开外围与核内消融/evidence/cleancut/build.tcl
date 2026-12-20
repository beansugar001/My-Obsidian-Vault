set_param general.maxThreads 4
lassign $argv id task
set part xc7z020clg400-1
proc loadtxt {p} {set f [open $p];set s [string trim [read $f]];close $f;return $s}
if {![llength [get_parts -quiet $part]]} {error PART}
puts "VERSION [version -short]"
if {$task eq "probe"} {puts "DEVICE_OK";exit}
create_project -in_memory -part $part
set dir [expr {[string match BASE* $id]?"base":"rtl"}]
set top [expr {[string match *SOC $id]?"soc_top":"tinyriscv"}]
set defs [loadtxt config.txt]
set_property include_dirs [list [file normalize $dir]] [current_fileset]
set_property verilog_define $defs [current_fileset]
foreach f [loadtxt $id.lst] {read_verilog $f}
set args [list -top $top -part $part -mode out_of_context -verilog_define $defs -include_dirs [list [file normalize $dir]]]
if {$task eq "elab"} {synth_design -rtl {*}$args} else {
read_xdc core.xdc
synth_design {*}$args
set black [get_cells -quiet -hier -filter {IS_BLACKBOX == 1}]
puts "BLACKBOX_COUNT [llength $black]"
if {[llength $black]} {error "black box $black"}
report_utilization -file synth.rpt
report_utilization -hierarchical -file synth_h.rpt
if {$task eq "route"} {
write_checkpoint synth.dcp
opt_design
place_design -directive AltSpreadLogic_high
write_checkpoint placed.dcp
report_design_analysis -congestion -file congestion.rpt
phys_opt_design -directive AggressiveFanoutOpt
report_high_fanout_nets -max_nets 100 -file fanout.rpt
write_checkpoint phys.dcp
route_design -directive Explore
report_route_status -file route.rpt
report_utilization -file routed.rpt
report_utilization -hierarchical -file hierarchy.rpt
report_timing_summary -report_unconstrained -file timing.rpt
report_timing -max_paths 10 -file paths.rpt
check_timing -verbose -file check.rpt
report_drc -file drc.rpt
report_power -file vectorless.rpt
write_checkpoint core.dcp
}}
puts "SUCCESS $id $task"
