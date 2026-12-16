from pathlib import Path as P
import csv,hashlib,io,json,os,platform,subprocess as sp,sys,traceback,zipfile,time,statistics
from concurrent.futures import ThreadPoolExecutor
from cases import *
os.chdir(P(__file__).resolve().parent)
if not __debug__:raise RuntimeError("Do not use -O")
sha=lambda b:hashlib.sha256(b).hexdigest()
def dump(rows):
 f=io.StringIO();w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows);return f.getvalue().encode()
hit={(int(r['cap']),int(r['WS'])):float(r['B_paper']) for r in csv.DictReader(open('hit.csv'))}
lat={int(r['n']):float(r['paper']) for r in csv.DictReader(open('latency.csv')) if r['scenario']=='B'}
def jobs(role,smoke):
 if smoke:return [(8,4,16,'pairs'),(8,3,16,'s63301'),(4,4,16,'s63302'),(16,4,16,'round')]
 return [(n,p,w,k) for n in (4,8,16) for p in (3,4) for w in ([4,8,16,32] if role=='A' else [16]) for k in make(w)]
def name(j):return '_'.join(map(str,j))
def check(role,j,data):
 n,p,w,k=j;a=seq(w,k);h,e=model(n,p,a);hits=sum(h[warm:]);pct=100*hits/N
 lines=data.decode('ascii').splitlines()
 assert not any('FATAL' in l or 'TIMEOUT' in l or 'ERROR:' in l for l in lines)
 row=dict(cap=n,policy=p,ws=w,order=k,trace=sha(bytes(a)),hits=hits,miss=N-hits,pct=pct,paper_B=hit[n,w],diff_pp=pct-hit[n,w])
 if role=='A':
  cyc=0
  for i,x in enumerate(a):
   idx,m,ev,t,b,g,mask=map(int,lines[i].split(','))
   assert (idx,m,ev,mask,g)==(x,h[i],*e[i],1) and b>t,(j,i,lines[i])
   if i>=warm:cyc+=b-t
  assert lines[len(a)]==f'OK,{sum(h)},{len(a)-sum(h)}'
  row.update(module_cyc=cyc/N)
 else:
  net,emp=cpu(n,p,k,h[warm:],lines)
  row.update(net=net,empty=emp,cpu_cyc=net/N,paper_cycles=lat[n],delta_cyc=net/N-lat[n])
 return row
def manifest():
 raw=P('inputs.sha256').read_bytes()
 for l in raw.decode().splitlines():
  h,f=l.split('  ');assert sha(P(f).read_bytes())==h,f
 return sha(raw)
def main(role,smoke,workers):
 assert role in ('A','B') and 1<=workers<=16
 key=role+('_smoke' if smoke else '_full')
 root=P('work')/key;root.mkdir(parents=True,exist_ok=True)
 tasks=jobs(role,smoke);cmds={};rows=[];failed=[]
 info=dict(role=role,smoke=smoke,workers=workers,os=platform.system(),arch=platform.machine(),python=platform.python_version(),inputs=manifest(),start_utc=time.time())
 def run(cmd,file,seconds=600):
  cmds[file.name]=cmd
  with file.open('wb') as f:sp.run(cmd,stdout=f,stderr=sp.STDOUT,check=True,timeout=seconds)
 def one(j):
  n,p,w,k=j;fn=root/(name(j)+'.log');cmd=['vvp',str(root/f'{n}_{p}.vvp')]
  try:
   if role=='A':
    inp=root/(name(j)+'.txt');a=seq(w,k)
    inp.write_text(f'{w} {len(a)}\n'+' '.join(map(str,a)),encoding='ascii')
    cmd+=['+file='+inp.as_posix()]
   else:cmd+=[f'+ROM=cpu/{k}.hex','+BENCH='+k,f'+CFG=c{n}_{p}']
   run(cmd,fn)
   return check(role,j,fn.read_bytes()),None
  except Exception:return None,name(j)+'\n'+traceback.format_exc()
 try:
  for tool in ('iverilog','vvp'):run([tool,'-V'],root/(tool+'.version'))
  for n,p in sorted(set(j[:2] for j in tasks)):
   cmd=['iverilog','-g2012','-I','rtl',f'-DCAP={n}',f'-DPOL={p}','-o',str(root/f'{n}_{p}.vvp')]
   if role=='A':cmd+='-s tb rtl/hat_core_param.v rtl/combined.v rtl/metacache_t4.v tb.v'.split()
   else:cmd+='-DHAT_ALLOC_MODE=3 -DHAT_MATCH_MODE=2 -DHAT_MATCH_WIDTH=16 -s tb_table_iv_cpu cpu_tb.v'.split()+[f.as_posix() for f in sorted(P('rtl').glob('*.v')) if f.name!='defines.v']
   run(cmd,root/f'{n}_{p}.compile')
  with ThreadPoolExecutor(workers) as pool:
   for i,(row,error) in enumerate(pool.map(one,tasks),1):
    if row:rows.append(row)
    else:failed.append(error)
    print(key,i,'/',len(tasks),'errors',len(failed),flush=True)
 except Exception:failed.append(traceback.format_exc())
 info.update(end_utc=time.time(),expected=len(tasks),passed=len(rows),failures=len(failed))
 out=P('return_'+key+'.zip')
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED,compresslevel=3) as z:
  hashes=[]
  def add(n,b):z.writestr(n,b);hashes.append(sha(b)+'  '+n)
  for f in sorted(cmds):
   if (root/f).exists():add(f,(root/f).read_bytes())
  add('info.json',json.dumps(info,indent=2).encode());add('commands.json',json.dumps(cmds,indent=1).encode())
  add('errors.txt','\n'.join(failed).encode())
  if rows:add('results.csv',dump(rows))
  z.writestr('SHA256.txt','\n'.join(hashes))
 print(out,info,flush=True)
 if failed:print(failed[0]);sys.exit(1)
if __name__=='__main__':
 if len(sys.argv)<3 or sys.argv[2] not in ('smoke','full'):sys.exit('python run.py A|B smoke|full [workers]')
 main(sys.argv[1],sys.argv[2]=='smoke',int(sys.argv[3]) if len(sys.argv)>3 else 2)
