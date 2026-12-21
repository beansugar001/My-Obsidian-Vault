open_vcd SEHTAGLDMetahit_C.vcd
log_vcd [get_objects {/d3/clk /d3/rst /d3/dut/freeze /d3/dut/sec_stall_cnt /d3/dut/trap_take /d3/dut/trap_flush_rem /d3/dut/finish_op /d3/dut/mc_stall /d3/dut/mc_hit /d3/dut/hat_valid /d3/dut/start}]
run all
close_vcd
quit
