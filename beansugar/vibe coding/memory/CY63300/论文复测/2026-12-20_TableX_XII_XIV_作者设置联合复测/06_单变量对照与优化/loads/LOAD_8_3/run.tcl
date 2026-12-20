log_wave /tb_table_x_fullcpu/loads /tb_table_x_fullcpu/hits /tb_table_x_fullcpu/misses
run 9 us
catch {close_wave_database}
run all
quit
