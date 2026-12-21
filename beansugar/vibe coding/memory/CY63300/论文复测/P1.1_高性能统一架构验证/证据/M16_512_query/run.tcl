log_wave /tb_table_x_fullcpu/clk /tb_table_x_fullcpu/ticks /tb_table_x_fullcpu/pc /tb_table_x_fullcpu/mark /tb_table_x_fullcpu/s2_we /tb_table_x_fullcpu/fault* /tb_table_x_fullcpu/dut/hat_* /tb_table_x_fullcpu/dut/mc_* /tb_table_x_fullcpu/dut/finish_op /tb_table_x_fullcpu/dut/u_hat/u_hat_par/quarantine*
log_wave /tb_table_x_fullcpu/dut/start /tb_table_x_fullcpu/dut/freeze /tb_table_x_fullcpu/dut/sec_stall_cnt /tb_table_x_fullcpu/dut/u_hat/u_hat_par/state
run 28 us
if {[current_time] ne ""} {catch {close_wave_database}}
run all
quit
