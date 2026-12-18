open_vcd allocation.vcd
log_vcd [get_objects {/d3/clk /d3/rst /d3/dut/start /d3/dut/hat_enable /d3/dut/finish_op /d3/dut/freeze /d3/dut/hat_valid /d3/dut/sec_stall_cnt /d3/dut/u_hat/u_hat_par/state /d3/dut/u_hat/u_hat_par/free_index /d3/dut/u_hat/u_hat_par/pool_idx_comb /d3/dut/u_hat/u_hat_par/pool_found_comb /d3/dut/mc_hit /d3/dut/mc_stall /d3/dut/src_has_oid /d3/dut/snap /d3/dut/src_oid /d3/dut/u_hat/u_hat_par/fcount8 /d3/dut/u_hat/u_hat_par/fpop8 /d3/dut/u_hat/u_hat_par/fpush8 /d3/dut/u_hat/u_hat_par/fskip8}]
run 30 us
close_vcd
run all
quit
