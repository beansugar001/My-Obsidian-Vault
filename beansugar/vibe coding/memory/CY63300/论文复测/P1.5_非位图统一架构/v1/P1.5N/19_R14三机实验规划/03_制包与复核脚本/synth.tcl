# OOC synthesis only. Use common core ports and constraint for all four configurations.
set root [file normalize [lindex $argv 0]]
set part [lindex $argv 1]
set variant [lindex $argv 2]
set folder [file join $root engine rtl]
set defs [list BASE_MODE=1]
if {$variant in {BF DUAL}} { lappend defs R6_POP=1 }
if {$variant in {IDX DUAL}} { lappend defs R13_IDX4=1 }
if {$variant eq "LX"} { lappend defs R14_LX=1 }
create_project -in_memory -part $part
set_property include_dirs [list $folder] [current_fileset]
set_property verilog_define $defs [current_fileset]
foreach path [lsort [glob -directory $folder *.v]] {
    if {[file tail $path] ne "defines.v"} {
        read_verilog $path
    }
}
set fp [open common.xdc w]
puts $fp {create_clock -name core_clock -period 10.000 [get_ports clk]}
close $fp
read_xdc common.xdc
synth_design -top tinyriscv -part $part -mode out_of_context -flatten_hierarchy rebuilt -verilog_define $defs -include_dirs [list $folder]
report_utilization -file util.rpt
report_utilization -hierarchical -file hierarchy.rpt
report_timing_summary -file estimated_timing.rpt
puts "R14_SYNTH_OK $variant $part"
exit
