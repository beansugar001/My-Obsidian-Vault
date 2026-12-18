import os,subprocess as sp,zipfile,shutil
from pathlib import Path as P
d=P('hwtest/regression');d.mkdir(exist_ok=True)
with zipfile.ZipFile(next(P('hwtest/VI').glob('Table*.zip'))) as z:z.extractall(d)
with zipfile.ZipFile(next(P('IV9final').glob('RETURN*.zip'))) as z:
 for p in z.namelist():
  if p.endswith(('.hex','measure.v','active.v')):z.extract(p,d)
os.chdir(d)
os.environ['PATH']=r'D:\project\tools\iverilog-msys2-v12\ucrt64\bin;'+os.environ['PATH']
with open('result.txt','w') as out:
 for base in [True,False]:
  f='base' if base else 'rtl';i='BASE' if base else 'SEHTAG'
  args=['iverilog','-g2012','-I'+f,*(['-DBASE_MODE'] if base else []),*['-D'+x for x in P('config.txt').read_text().split()],'-s','tb_table_iv_full20','-o','sim',*P(i+'_CORE.lst').read_text().split(),f+'/rib.v','active.v' if base else 'measure.v']
  with open(i+'.compile.log','w') as l:sp.run(args,stdout=l,stderr=sp.STDOUT,check=True)
  for k in (['BASELWhit','BASESWmiss','BASE_pair_0_0'] if base else ['SEHTAGLWhit','SEHTAGSWmiss','serial_freepool_0','serial_pair_0']):
   if k=='BASE_pair_0_0':k='BASE_pair_0'
   log=P(k+'.log')
   with log.open('w') as l:sp.run(['vvp','-n','sim','+BENCH='+k,'+ROM='+k+'.hex','+CFG='+i],stdout=l,stderr=sp.STDOUT,check=True)
   line=next(x for x in log.read_text().splitlines() if x.startswith('T4F20_RESULT'))
   q=dict(x.split('=') for x in line.split(',')[1:])
   assert [int(q[x]) for x in ('pass','xz','faults','n_ops')]==[1,0,0,8 if 'freepool' in k else 19]
   if not base and 'pair' not in k and 'freepool' not in k:assert int(q['mc_hits' if 'hit' in k else 'mc_misses'])==19
   print(k,'PASS',q['net_cyc'],file=out,flush=True)

