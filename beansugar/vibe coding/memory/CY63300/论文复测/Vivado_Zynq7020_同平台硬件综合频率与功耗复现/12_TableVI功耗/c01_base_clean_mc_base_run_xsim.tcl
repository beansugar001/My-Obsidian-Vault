run 120ns
open_saif "c01_base_clean_mc_base.saif"
log_saif [get_objects -r /tb_xsim_saif/dut/*]
run all
close_saif
quit
