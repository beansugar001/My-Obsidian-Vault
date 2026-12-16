set_param general.maxThreads 4
open_checkpoint C:/Users/learner/Desktop/CY_B/out/candidate/routed.dcp
report_timing -from [get_pins {u_hat/entries_reg/CLKARDCLK}] -delay_type max -max_paths 3 -input_pins -file C:/cy_tools/candidate_path_from_hat.rpt
report_timing -to [get_pins {u_id_ex/reg2_rdata_ff/qout_reg[7]/D}] -delay_type max -max_paths 3 -input_pins -file C:/cy_tools/candidate_path_to_reg2.rpt
puts CAND_CHECK_DONE
exit
