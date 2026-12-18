import zipfile,shutil,os,sys,tempfile,json,hashlib
from pathlib import Path as P
a=P("TIV_D5").resolve()
z=zipfile.ZipFile("TIV_D4.zip")
for f in z.namelist():
 p=a/P(f).relative_to("TIV_D4")
 if 'ROM_100k' not in f and 'control/' not in f and not f.endswith('seal.json'):
  p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(z.read(f))
(a/'control').mkdir(exist_ok=True)
shutil.copy('TIV_D4.zip',a/'control')
e=a/'engine'
def read(f):return (e/f).read_text(encoding='utf8')
def write(f,s):(e/f).write_text(s,encoding='utf8')
s=read('tb.v').replace('integer heap_ops',P('obs5.v').read_text()+'\ninteger heap_ops').replace(' prev=dut.d3_addr;',P('mon5.v').read_text()+'\n prev=dut.d3_addr;')
names='req acc slot pool done free first used near freefull before atpool all ftotal fsum fvalid firstsum reusesum firstsvc reusesvc src32ok src32other access accesswait'.split()
s=s.replace(' $display("ATTR',' if(request5!=0 || taken5!=0)$fatal(1,"incomplete event");\n $display("WIN '+' '.join(t+'5=%0d' for t in names)+'",'+','.join(t+'5' for t in names)+');\n $display("ATTR')
write('tb.v',s)
s=read('build.py').replace("7:'SWmiss'","7:'SWmiss',8:'warmPair',9:'near245',10:'LWpaper',11:'LDpaper',12:'SWpaper'").replace('(1,3,7)','(1,3,7,10,11,12)')
write('build.py',s)
s=read('variant.py').replace('def variant(i,kind):','def variant(i,kind):\n j={8:4,9:4,10:1,11:3,12:7}.get(i,i)\n s=original(j,kind)\n if i==j:return s\n s=s.replace("switch(BENCH_SCENARIO)","switch("+str(j)+")")\n if j==4:\n  setup="""for(unsigned h=0;h<HELD;h++){uintptr_t keep=sehtag_halloc_const(32,15);if(!keep)return;}\n    for(unsigned h=0;h<WARMUP;h++){uintptr_t x=sehtag_halloc_const(32,15);if(!x)return;sehtag_hfree(x);}\n    """\n  pos=s.index("uint64_t base",s.index("static void bench_alloc_free_pair"))\n  return s[:pos]+setup.replace("HELD","245" if i==9 else "0")+s[pos:]\n # keep the next object at index zero after exactly WARMUP accesses\n if i==10:s=s.replace("WARMUP * (MC_ENTRIES + 1u)", "WARMUP").replace("obj[i % (MC_ENTRIES + 1u)]","obj[(i+9-WARMUP%9)%9]",1)\n if i==11:s=s.replace("WARMUP * n","WARMUP").replace("sehtag_ldmeta(obj[i % n])","sehtag_ldmeta(obj[(i+9-WARMUP%9)%9])",1)\n if i==12:s=s.replace("i<WARMUP*n;i++) *(volatile unsigned*)obj[i%n]=i;","i<WARMUP;i++) *(volatile unsigned*)obj[(i+9-WARMUP%9)%9]=i;").replace("WARMUP*n-1-(WARMUP*n-1-i)%n","WARMUP-9+i")\n return s\ndef original(i,kind):')
write('variant.py',s)
if P('drv5.py').exists():exec(P('drv5.py').read_text(encoding='utf8'))
if P('docs5.py').exists():exec(P('docs5.py').read_text(encoding='utf8'))
if len(sys.argv)>1:
 sys.path.insert(0,str(e))
 from build import *
 t=P(tempfile.mkdtemp())/'tmp';shutil.copytree(e,t);os.chdir(t);print(t,flush=True)
 if sys.argv[1]=='test':
  design('SEHTAG')
  for i in (8,9,10,11,12):
   k=compile_c(False,i,19,10)
   run(['vvp','-n','SEHTAG.sim','+ROM='+k+'.hex','+LIMIT=200000'],k+'.log')
   print(P(k+'.log').read_text()[-690:],flush=True)
 else:
  r=a/'ROM_100k';r.mkdir(exist_ok=True)
  for base in (True,False):
   for i in cases:
    if base and i in (2,3,11):continue
    for v in ('C','solo','ctrl'):
     k=compile_c(base,i,100000,1000,v)
     if i<8:assert P(k+'.hex').read_bytes()==z.read('TIV_D4/ROM_100k/'+k+'.hex')
     for p in t.glob(k+'.*'):shutil.copy(p,r)
  (a/'seal.json').write_text(json.dumps({p.relative_to(a).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in a.rglob('*') if p.is_file() and p.name!='seal.json'}))
  with zipfile.ZipFile(a.with_suffix('.zip'),'w',8) as out:
   for p in a.rglob('*'):
    if p.is_file():out.write(p,p.relative_to(a.parent))

