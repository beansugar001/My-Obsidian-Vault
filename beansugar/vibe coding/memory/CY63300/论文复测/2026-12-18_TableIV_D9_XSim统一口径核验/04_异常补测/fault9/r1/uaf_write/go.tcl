open_vcd first.vcd
log_vcd [get_objects {/d3/clk /d3/dut/ie_inst_addr_o /d3/dut/fault_now /d3/fault_o /d3/fault_code_o /d3/dut/trap_take /d3/dut/freeze /d3/m0_req /d3/s2_we /d3/dut/final_reg_waddr /d3/dut/sec_stall_cnt}]
run 10 us
close_vcd
run all
quit
