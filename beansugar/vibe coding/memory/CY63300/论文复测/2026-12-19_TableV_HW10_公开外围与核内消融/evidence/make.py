from pathlib import Path as P
import os,shutil,re,subprocess as sp
os.chdir(P(__file__).parent)
pub=P(r'D:\project\RISCV-63300\三方测试\Repo_Fanglongrui\rtl')
for name in ('expand','cut'):
 d=P(name)
 if not d.exists():shutil.copytree('original',d)
 if name=='expand':
  u=d/'extra';u.mkdir(exist_ok=True)
  for x in [*(pub/'debug').glob('*.v'),*(pub/'utils').glob('full*.v'),pub/'utils/gen_buf.v',pub/'perips/plm.v',pub/'perips/rom.v',pub/'perips/ram.v']:shutil.copy(x,u)
  s=(d/'author/tinyriscv_soc_top.v.txt').read_text()
  s=s.replace('module tinyriscv_soc_top','module soc_top').replace('output reg over,','output wire fault_o,').replace('output reg succ,','output wire [3:0] fault_code_o, output wire [31:0] fault_pc_o,')
  s=s[:s.index('    always @')]+s[s.index('    tinyriscv u_tinyriscv'):]
  s=s.replace('u_tinyriscv(','u_tinyriscv(.fault_o(fault_o),.fault_code_o(fault_code_o),.fault_pc_o(fault_pc_o),')
  (d/'soc/full.v').write_text(s)
  for m in ['BASE','SEHTAG']:
   k=m+'_SOC.lst'
   files=[x for x in (P('original')/k).read_text().split() if not x.endswith('/ram.v')]+[x.relative_to(d).as_posix() for x in u.glob('*.v')]
   (d/k).write_text('\n'.join(files)+'\n')
 else:
  k='rtl/tinyriscv.v';s=(P('original')/k).read_text()
  for mod in ['bnbcache','fnld','fnst','ldptr']:
   block=re.search(r'\b'+mod+r'\s+u_'+mod+r'\s*\((.*?)\);',s,re.S)
   ports=re.findall(r'\.(\w+)\s*\(\s*(\w+)\s*\)',block[1])
   outs=[y for x,y in ports if x.endswith('_o')]
   assert outs
   s=s[:block.start()]+'\n'.join("assign "+y+" = 0;" for y in outs)+s[block.end():]
  (d/k).write_text(s)
 for m in (['BASE_SOC','SEHTAG_SOC'] if name=='expand' else ['SEHTAG_CORE']):
  files=(d/(m+'.lst')).read_text().split()
  cmd=[r'D:\project\tools\iverilog-msys2-v12\ucrt64\bin\iverilog.exe','-g2012','-s','soc_top' if name=='expand' else 'tinyriscv','-I','base' if m.startswith('BASE') else 'rtl',*['-D'+v for v in (d/'config.txt').read_text().split()],'-o',m+'.vvp',*files]
  with (d/(m+'.check')).open('wb') as f:r=sp.run(cmd,cwd=d,stdout=f,stderr=f)
  print(m,r.returncode)

