set_param general.maxThreads 4
open_checkpoint ../routed.dcp
create_clock -name clk -period 20.000 [get_ports clk]
report_timing_summary -delay_type min_max -file timing50.rpt
read_saif -strip_path tb_xsim_saif/dut activity.saif
report_power -file power50.rpt
puts TEAM_DONE
exit
