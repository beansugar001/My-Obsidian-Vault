run 120ns
open_saif activity.saif
log_saif [get_objects -r /tb_xsim_saif/dut/*]
run all
close_saif
quit
