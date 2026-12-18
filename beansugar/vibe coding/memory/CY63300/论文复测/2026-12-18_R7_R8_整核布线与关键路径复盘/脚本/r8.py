from pathlib import Path as P
import shutil
r=P('R8');shutil.copytree('V7',r,ignore=shutil.ignore_patterns('retry_route','handoff','dist','evidence','*.md','__pycache__','rtl_compare.txt'))
p=r/'rtl/hat_core_param.v';s=p.read_text()
a=s.index('    generate for(qj=0;');b=s.index('      end else begin',a)
s=s[:a]+"""    // 16 independent local drivers, 16 slots each. Identity in both models.
    genvar bank,bitno;
    wire [16:0] bank_addr [0:(HAT_ENTRIES+15)/16-1];
    generate for(bank=0;bank<(HAT_ENTRIES+15)/16;bank=bank+1) begin : query_bank
      for(bitno=0;bitno<17;bitno=bitno+1) begin : copy
`ifdef CY_XILINX_BANK
        (* DONT_TOUCH="TRUE" *) LUT1 #(.INIT(2'h2)) drv(.I0(ptr_query_addr_i[bitno]),.O(bank_addr[bank][bitno]));
`else
        assign bank_addr[bank][bitno]=ptr_query_addr_i[bitno];
`endif
      end
    end endgenerate
"""+s[a:b].replace('ptr_query_addr_i[16:0]', 'bank_addr[qj/16]')+s[b:]
p.write_text(s)
p=r/'build.tcl';s=p.read_text().replace('set defs [loadtxt config.txt]','set defs [concat [loadtxt config.txt] CY_XILINX_BANK]').replace('route_design -directive Quick','''phys_opt_design -directive AggressiveFanoutOpt
report_high_fanout_nets -max_nets 100 -file fanout.rpt
puts "BANK_DRIVERS [llength [get_cells -hier -filter {NAME =~ *query_bank*drv*}]]"
write_checkpoint phys.dcp
route_design -directive Explore''')
p.write_text(s)
for src,dest in [('retryroute5v6new.py','run8.py'),('diff6a.py','compare8.py'),('testiv6.py','iv8.py')]:
 s=P(src).read_text().replace('V5','V7').replace('V6','R8') if 'retry' not in src else P(src).read_text().replace('V7','R8').replace('7200','14400')
 P(dest).write_text(s)
