from pathlib import Path as P
import shutil,re,subprocess,os
os.chdir(P(__file__).parent)
for src,dst in [('fixexpand','clean'),('fixlean','cleancut')]:
 d=P(dst)
 if not d.exists():shutil.copytree(src,d)
 for folder in ['base','rtl']:
  p=d/folder/'rib.v';s=(P(src)/folder/'rib.v').read_text()
  s=re.sub(r"initial begin\s*s6_clear_o = 1'b0;\s*s6_ptr_id_o = `ZeroWord;\s*end","",s)
  s=s.replace('m0_data_o = `ZeroWord;',"""s6_we_o = 0; s6_addr_o = 0; s6_data_o = 0;
        s6_clear_o = 0; s6_ptr_id_o = 0;
        m0_data_o = `ZeroWord;""",1)
  p.write_text(s)
s=P('strict.py').read_text().replace("tag=m+'_SOC_strict'","tag=m+'_SOC_s6'").replace("name=='fixlean'","name=='cleancut'").replace('mask=mask|',"""if(x.s6_we_o===1 && !(x.m0_req_i && x.m0_we_i && x.m0_addr_i[31:28]==7))$fatal(1,"unexpected PLM write");
mask=mask|""")
P('s6.py').write_text(s)
subprocess.run(['python','s6.py','clean','cleancut','fixexpand'])

