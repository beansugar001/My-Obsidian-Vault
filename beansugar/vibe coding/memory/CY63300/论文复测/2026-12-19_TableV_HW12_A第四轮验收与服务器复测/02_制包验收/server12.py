from pathlib import Path as P
import shutil,hashlib,zipfile,re,json
r=P('HW12build/TV12');e=r/'engine'
jobs=["ref.BASE_CORE","full.BASE_SOC","ref.SEHTAG_CORE","full.SEHTAG_SOC","bram.SEHTAG_SOC","both.SEHTAG_SOC","both.SEHTAG_CORE","shadow.SEHTAG_CORE","shadow.SEHTAG_SOC","no_debug.BASE_SOC","ram64.BASE_SOC"]
def write(p,s):p.write_bytes(s.encode('utf8'))
s=P('V11recheck/TV11/engine/main.py').read_text(encoding='utf8')
s=re.sub(r'(?m)^jobs=.*$',"jobs="+repr(jobs),s)
s=s.replace('HW11.1','HW12').replace('HW11 ','HW12 ').replace("'VERSION 2022.2' in vers","re.search(r'(?m)^VERSION (2022\\.2|2025\\.1)\\s*$',vers)").replace('Vivado 2022.2 / part','Vivado 2022.2 or 2025.1 / part').replace("Slice LUTs[*]","Slice LUTs[*]?")
s=s.replace("for src in ['full','compact','cut','no_debug','ram64']:","""for unit in ['serial','sync','hat']:
  d=W/('unit_'+unit+'_'+stamp());d.mkdir()
  extra=['-I',str(E/'bram/rtl'),str(E/'bram/rtl/mcu_memory_security.v')] if unit=='hat' else []
  call(d,['iverilog','-g2012','-s','check_hat' if unit=='hat' else 'diff','-o','test.vvp']+extra+[str(E/(unit+'.sv'))],'compile.log')
  need(('BRAM_HAT_OK' if unit=='hat' else 'SHADOW_OK') in call(d,['vvp','-n','test.vvp'],'test.log'),unit)
 for j in jobs:
  if j.endswith('CORE'):
   d=W/('elab_'+j+'_'+stamp());id=prepare(d,j)
   call(d,['iverilog','-g2005','-tnull','-s','tinyriscv','-I','base' if 'BASE' in id else 'rtl']+['-D'+t for t in read(d/'config.txt').split()]+read(d/(id+'.lst')).split(),'elab.log')
 history={}
 for src in ['full','shadow','bram','both','no_debug','ram64']:""")
s=s.replace("for m in (['SEHTAG'] if src in ['compact','cut'] else ['BASE','SEHTAG']):","for m in ['BASE','SEHTAG']:\n   if src+'.'+m+'_SOC' not in jobs:continue")
s=s[:s.index("   if src=='compact':")]+"""   bus=[line for line in s.splitlines() if line.startswith('BUS ')]
   need(bus,'no bus trace')
   if src in ['shadow','both','no_debug','ram64']:
    base='bram' if src=='both' else 'full'
    need(bus==history[base,m],'bus mismatch '+j)
   history[src,m]=bus
   if src=='both':
    for file in (E/'regression').iterdir():shutil.copy(file,d/file.name)
    fs=[f for f in read(d/'SEHTAG_CORE.lst').split() if f not in ['rtl/rib.v','rtl/ram.v']]
    call(d,['iverilog','-g2012','-I','rtl','-s','tb_reg_vcd','-o','reg.vvp']+['-D'+t for t in read(d/'config.txt').split()]+['reg.v','ram.v','rib.v']+fs,'compile_reg.log')
    for name,expected in [('hat_sehtag','0x00022920'),('mc_sehtag','0x00001040'),('crc32','0xcbf43926'),('aes128','0x3925841d')]:
     log=call(d,['vvp','-n','reg.vvp','+ROM='+name+'.hex','+VER=both','+WL='+name,'+HALF_NS=10','+MAXCYC=300000'],name+'.log')
     need('REG_SUMMARY' in log and 'pass=1 res='+expected in log and 'faults=0 xz=0' in log,'regression '+name)
"""+s[s.index("   if src=='ram64':"):]
s=s[:s.index("  w=csv.writer(f);w.writerow(['from'")]+"""  w=csv.writer(f);w.writerow(['from','to','delta_LUT','delta_FF','delta_Latch','delta_BRAM','delta_LUTRAM'])
  for a,b in [('ref.SEHTAG_CORE','shadow.SEHTAG_CORE'),('ref.SEHTAG_CORE','both.SEHTAG_CORE'),('full.SEHTAG_SOC','shadow.SEHTAG_SOC'),('full.SEHTAG_SOC','bram.SEHTAG_SOC'),('bram.SEHTAG_SOC','both.SEHTAG_SOC'),('full.SEHTAG_SOC','both.SEHTAG_SOC'),('no_debug.BASE_SOC','full.BASE_SOC'),('full.BASE_SOC','ram64.BASE_SOC'),('ref.BASE_CORE','ref.SEHTAG_CORE'),('full.BASE_SOC','full.SEHTAG_SOC')]:
   if a in vals and b in vals:w.writerow([a,b]+[y-x for x,y in zip(vals[a],vals[b])])
"""+s[s.index(" return len(vals)"):]
s=s.replace(" != j.startswith('cut.')","").replace("    need((d/'synth.dcp')","    if j.startswith(('bram.','both.')):need(parse(d)[3]>=1,'review BRAM mapping')\n    need((d/'synth.dcp')")
s=s.replace("  need(shutil.disk_usage(R).free>5*1024**3,'disk <5GiB')","  need(shutil.disk_usage(R).free>5*1024**3,'disk <5GiB')")
s=s.replace(" print(z)"," print(z)").replace('  s=read','  s=read')
write(e/'main.py',s)
reg=e/'regression';reg.mkdir(exist_ok=True)
for n in ['reg.v','ram.v','rib.v','hat_sehtag.hex','mc_sehtag.hex','crc32.hex','aes128.hex']:
 shutil.copy(P('A12local/G01')/n,reg/n)
for d in ['bram','both']:
 for n in ['hat_core_param.v','combined.v']:
  p=e/d/'rtl'/n
  if p.is_file():p.unlink()
write(e/'jobs.txt','\n'.join(jobs)+'\n')

