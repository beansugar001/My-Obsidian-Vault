
project_open q
create_timing_netlist
read_sdc
update_timing_netlist
report_timing -setup -npaths 5 -detail full_path -file critical_setup.rpt
report_timing -hold  -npaths 3 -detail full_path -file critical_hold.rpt
report_ucp -file unconstrained.rpt
delete_timing_netlist
project_close
