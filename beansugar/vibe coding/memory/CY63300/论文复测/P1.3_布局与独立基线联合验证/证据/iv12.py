from pathlib import Path as P
import sys,os,shutil,traceback,re
root=P(__file__).resolve().parent
sys.path.insert(0,str(root/'engine'))
from build import design,compile_c,sim
for name,w in [('BASE',1),('BM32',0),('M32',32)]:
 if shutil.disk_usage('C:/').free<400000000 or shutil.disk_usage(root).free<5e9:break
 dst=root/('IV_'+name)
 if dst.exists():continue
 shutil.copytree(root/'engine',dst);os.chdir(dst)
 mode='BASE' if name=='BASE' else 'SEHTAG'
 print(name,flush=True)
 try:
  cfg=P('config.txt');cfg.write_text(cfg.read_text().replace('ALLOC_MODE=0','ALLOC_MODE='+str(3 if not w else int(w>1))).replace('PARALLEL_WIDTH=8','PARALLEL_WIDTH='+str(w or 32)))
  cfg.write_text(cfg.read_text().replace('HAT_MATCH_MODE=0',f'HAT_MATCH_MODE=1 HAT_MATCH_WIDTH={w or 32}'))
  t=P('tb.v')
  h='dut.u_hat.u_hat_par.'
  t.write_text(t.read_text().replace(h+'hat_table['+h+'search_index][57:26]==addr5',h+'pm_free_alloc_hit').replace('find5=c;slotid5='+h+'search_index','find5=c;slotid5='+h+'pm_free_alloc_idx'))
  design(mode,True)
  for i,l in [(4,'pair'),(9,'near245'),(8,'warmPair')]+([(0,'LWhit'),(10,'LWpaper'),(6,'SWhit'),(12,'SWpaper')]+([] if name=='BASE' else [(2,'LDhit'),(11,'LDmiss')])):
   print(l,flush=True)
   try:
    k=compile_c(name=='BASE',i,1024,1000)
    log=l+'.log'
    sim(mode,k,log,True)
    t=P(log).read_text(errors='replace')
    assert 'D3 n=1024' in t and 'ok=1 faults=0' in t and 'FATAL' not in t and 'ERROR:' not in t
    P('decode.csv').rename(l+'_id.csv')
    if P('event.csv').exists():P('event.csv').rename(l+'.csv')
    if P(mode+'.wdb').exists():P(mode+'.wdb').rename(l+'.wdb')
    P(l+'.ok').write_text('simulation finished; separate audit required')
   except Exception:traceback.print_exc()
 except Exception:traceback.print_exc()

