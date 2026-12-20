import shutil,pathlib,time,subprocess
P=pathlib.Path
shutil.copytree('expand','nodbg')
p=P('nodbg/soc/full.v')
s=p.read_text().split('    uart_debug u_uart_debug(')[0]
p.write_text(s+"""assign m2_addr_i=0,m2_data_i=0,m2_req_i=0,m2_we_i=0;
assign m3_addr_i=0,m3_data_i=0,m3_req_i=0,m3_we_i=0;
assign jtag_reg_addr_o=0,jtag_reg_data_o=0,jtag_reg_we_o=0,jtag_halt_req_o=0,jtag_reset_req_o=0,jtag_TDO=0;
endmodule
""")
for job in ['nodbg:BASE_SOC','nodbg:SEHTAG_SOC','lean:SEHTAG_SOC']:
 if job.startswith('lean'):
  shutil.copytree('expand','lean')
  shutil.copy('cut/rtl/tinyriscv.v','lean/rtl/tinyriscv.v')
 subprocess.run(['python','batch.py',job])
