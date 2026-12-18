set TAG_W [lindex $argv 0]
set HAT_N [lindex $argv 1]
set MC_N [lindex $argv 2]
set RUNNAME [lindex $argv 3]
set SEED [lindex $argv 4]
if {$SEED eq ""} { set SEED 1 }
open_project sehtag.xpr
set_property generic "TAG_WIDTH=$TAG_W HAT_ENTRIES=$HAT_N METACACHE_ENTRIES=$MC_N" [current_fileset]
set_property STEPS.PLACE_DESIGN.ARGS.DIRECTIVE Explore [get_runs impl_1]
set_property STEPS.PHYS_OPT_DESIGN.IS_ENABLED true [get_runs impl_1]
set_property SEED $SEED [get_runs impl_1]
reset_run synth_1
launch_runs impl_1 -to_step route_design -jobs 8
wait_on_run impl_1
open_run impl_1
file mkdir results/$RUNNAME/seed_$SEED
set OUT results/$RUNNAME/seed_$SEED
report_utilization -hierarchical -file $OUT/util_hier.rpt
report_timing_summary -max_paths 20 -file $OUT/timing.rpt
report_power -file $OUT/power.rpt
report_drc -file $OUT/drc.rpt
close_project
