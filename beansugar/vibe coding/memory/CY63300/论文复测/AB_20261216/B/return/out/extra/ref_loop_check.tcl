set_param general.maxThreads 4
open_checkpoint C:/Users/learner/Desktop/CY_B/out/ref/routed.dcp
report_clocks -file C:/cy_tools/ref_clocks.rpt
report_exceptions -file C:/cy_tools/ref_exceptions.rpt
report_timing -to [get_pins {u_id_ex/reg2_rdata_ff/qout_reg[7]/D}] -delay_type max -max_paths 5 -input_pins -file C:/cy_tools/ref_path_to_reg2.rpt
report_timing -from [get_pins {u_hat/entries_reg/CLKARDCLK}] -delay_type max -max_paths 5 -input_pins -file C:/cy_tools/ref_path_from_hat.rpt
puts REF_CHECK_DONE
exit
