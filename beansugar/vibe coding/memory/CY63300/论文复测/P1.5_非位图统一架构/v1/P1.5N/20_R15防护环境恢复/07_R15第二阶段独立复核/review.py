from pathlib import Path
import hashlib,zipfile,json,csv,collections
w=Path(r'D:\sim\R15\r15_2_20261225_201000')
q=Path(r'D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\P1.5_非位图统一架构\v1\P1.5N\20_R15防护环境恢复\runs\r15_2_20261225_201000')
import os
os.chdir(q)
z=zipfile.ZipFile(next(q.parent.glob('RETURN_R15_2_FUNC_COV_20261225_201000.zip')))
def sha(b):return hashlib.sha256(b).hexdigest()
def h(f):return sha(f.read_bytes())
runs=json.loads(Path('evidence/run_summary.json').read_text())['runs']
from collections import Counter
import re
manifest=dict(line.split('  ',1)[::-1] for line in Path('SHA256SUMS.txt').read_text('utf-8-sig').splitlines())
print('hash',len(manifest),'bad',[n for n,v in manifest.items() if h(Path(n))!=v])
print('zip',len(set(z.namelist())),z.testzip(),[n for n in z.namelist() if not (q.parent/n).is_file() or sha(z.read(n))!=h(q.parent/n)])
print('work differences',[n for n in manifest if n.startswith(('rtl_frozen/','tb/','fw/','evidence/','verify_r15','build_and_run')) and (not (w/n.replace('rtl_frozen/','rtl/').replace('evidence/','runs/')).exists() or h(w/n.replace('rtl_frozen/','rtl/').replace('evidence/','runs/'))!=manifest[n])][:10])
print('matrix',Counter(r['group'] for r in csv.DictReader(next(q.glob('02*csv')).open(encoding='utf-8-sig'))))
def wave(f):
 state={}
 names={}
 for line in f.read_text().splitlines():
  if line.startswith('$var'):
   fields=line.split()
   names[fields[3]]=fields[4]
  elif line.startswith('#'):
   if state.get('clk')=='0' :yield state.copy()
  elif line.startswith('b'):
   data,key=line[1:].split()
   state[names[key]]=int(data,2) if data.isdigit() else None
  elif line[:1] in ('0','1','x','z'):
   state[names[line[1:]]]=line[0]
for k,v in runs.items():
 d=Path('evidence')/k
 rows=list(csv.DictReader((d/'tx.csv').open()))
 ram=(d/'ram_dump.hex').read_text().split()
 log=(d/'step3_xsim.log').read_text()
 assert v['rc']==0 and '$finish' in log and 'R15_FW_DONE' in log and 'ERROR:' not in log
 assert h(w/'runs'/k/'prog.hex')==h(Path('fw/out')/k/(k+'.hex'))
 assert ram[15361:15363]==['cafebabe','00000000']
 print(k,'rc',v['rc'],'RAM',ram[15360:15364],'window',re.search('win_cyc=.*',log).group())
 if 'base' in k:continue
 data=list(wave(d/'wave.vcd'))
 start=next(i for i,r in enumerate(data) if r['ex_saf']=='1')
 stop=next(i for i,r in enumerate(data) if r['m0_addr']==0x2000f004 and r['m0_wdata']==0xcafebabe and r['m0_we']=='1')
 window=data[start:stop+1]
 assert data[stop+1]['ex_saf']==data[stop+1]['ex_lck']=='1'
 assert len(window)+1==int(re.search('win_cyc=([0-9]+)',log)[1])
 print('through mailbox observed',len(window)+1,'freeze bus requests',sum(x['ex_mcstl']=='1' and x['m0_req']=='1' for x in window))
 print('non LS faults',[(x['pc'],x['regill'],x['hfail'],x['herr']) for x in rows if x['fnow']=='1' and x['is_ls']=='0'])
 print('RAM[15]',ram[15],'alloc signal rows including holds',sum(x['alloc']=='1' for x in rows))
 assert all(x['ex_saf']==x['ex_lck']=='1' for x in window)
 ls=[r for r in window if r['ex_inst']&127 in (3,35)]
 fin=[r for r in ls if r['ex_mcstl']=='0']
 tx=[r for r in rows if r['saf']=='1' and r['frz']=='0' and int(r['inst'],16)&127 in (3,35)]
 assert [(r['ex_pc'],r['ex_inst'],r['ex_addr'],r['ex_rej']) for r in fin]==[(int(r['pc'],16),int(r['inst'],16),int(r['addr'],16),r['rej']) for r in tx]
 deny=[r for r in fin if r['ex_rej']=='1']
 assert all(r['m0_req']==r['m0_we']=='0' and r['ex_trap']=='1' and (r['ex_fwe']=='0' or r['ex_fwad']==30) for r in deny)
 print('window through done store',len(window),'ls',len(fin),'stall',len(ls)-len(fin),'denied',len(deny),'trap',sum(r['ex_trap']=='1' for r in window),'fault',sum(r['ex_fnow']=='1' for r in window),'codes',Counter(r['ex_reas'] for r in deny))
 print('accepted bus req',Counter(r['m0_req'] for r in fin if r['ex_rej']=='0'),'RAM[16]',ram[16])
 print('reject addresses',[(hex(r['ex_addr']),r['ex_reas']) for r in deny])
import tempfile, subprocess, sys, shutil
with tempfile.TemporaryDirectory() as tmp:
 temp=Path(tmp)
 for k in runs:
  d=temp/'runs'/k
  d.mkdir(parents=True)
  for n in ['mailbox.txt','ram_dump.hex','tx.csv']:shutil.copyfile(q/'evidence'/k/n,d/n)
 def test():
  a=subprocess.run([sys.executable,'-B',str(q/'verify_r15.py'),'--root',str(temp)],capture_output=True,cwd=temp)
  print('verifier rc',a.returncode,a.stdout.decode()[:230],a.stderr.decode()[:120])
  print(json.loads((temp/'runs/verify_report.json').read_text())['core_sehtag']['regions']['STACK'])
 test()
 path=temp/'runs/core_sehtag/tx.csv'
 lines=path.read_text().splitlines()
 for i,row in enumerate(csv.DictReader(lines),1):
  if row['addr'].startswith('2000d') and row['is_ls']=='1' and row['saf']=='1' and row['rej']=='0' and row['frz']=='0':
   print('omit from temporary tx only',row['cyc'],row['pc'],row['addr'])
   path.write_text('\n'.join(lines[:i]+lines[i+1:])+'\n')
   test()
   break

