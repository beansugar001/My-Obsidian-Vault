from pathlib import Path as P
import sys,os,json,hashlib,subprocess
job=sys.argv[1]
a=P(P(job).read_text().strip())
os.chdir(a)
e=a/'engine';sys.path.insert(0,str(e))
sys.argv=['dispatch.py','audit','icarus' if job=='tested8i' else 'xsim']
__file__=str(e/'dispatch.py')
exec((e/'dispatch.py').read_text(encoding='utf8').split('try:main()')[0])
for k,h in json.loads((a/'seal.json').read_text()).items():check(sha(a/k)==h,k)
if job=='tested8i':
 action='resume'
 sig=json.loads((work/'audit/BASE/BASELWhit_C_01.json').read_text())[0][0]
 check(sig[:2]==[sys.version,sha(a/'seal.json')],sig[:2])
 for tool,h in zip(sig[2::3],sig[3::3]):check(sha(tool)==h,tool)
 execute('audit',37,12,1,sig)
else:
 for m in ('F1','F8','BASE'):
  base=m=='BASE'
  d=work/m if job=='access8' else work/'selftest'/m
  os.chdir(d)
  if job=='access8' and m=='F1':design(m,True)
  for i in ([0,6,10,12] if job=='access8' else [8]):
   kind='C' if i==8 else 'solo'
   k=compile_c(base,i,100000,1000,kind)
   check(sha(k+'.hex')==sha(a/'ROM_100k'/(k+'.hex')),k)
   log=P(('large_' if i==8 else 'long_')+k+'.log')
   if log.exists() and 'TB empty_tb=' not in log.read_text(errors='replace'):log.rename(log.name+'.interrupted'+stamp)
   if not log.exists():sim(m,k,log,True)
   q=parse(log,m,i,100000,1000,kind)
   print(m,k,q['net'],q['stalls'],flush=True)
pack('AUDIT_ONLY')
