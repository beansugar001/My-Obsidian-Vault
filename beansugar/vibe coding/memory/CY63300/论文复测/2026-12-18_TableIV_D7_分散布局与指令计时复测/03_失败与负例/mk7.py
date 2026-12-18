import os,shutil,sys,csv,hashlib,random
from pathlib import Path as P
a=P('TIV_D7').resolve()
shutil.copytree('TIV_D6',a,ignore=shutil.ignore_patterns('control','__pycache__','ROM_100k'),dirs_exist_ok=True)
(a/'control').mkdir(exist_ok=True)
shutil.copy('TIV_D6.zip',a/'control')
e=a/'engine'
def edit(file,*pairs):
 p=e/file;s=p.read_text(encoding='utf8')
 for x,y in pairs:
  assert x in s,x
  s=s.replace(x,y)
 p.write_text(s,encoding='utf8')
ix=random.Random(20261218).sample(range(254),9)
print(ix)
edit('variant.py',(' if i==13:', ''' if i==14:
  s=variant(9,kind)
  start=s.index("for(unsigned h=0;h<245")
  end=s.index("for(unsigned h=0;h<WARMUP",start)
  return s[:start]+"""volatile uintptr_t keep7[254];
    for(unsigned h=0;h<254;h++){keep7[h]=sehtag_halloc_const(32,15);if(!keep7[h])return;}
    '''+''.join('sehtag_hfree(keep7[%d]);'%i for i in ix)+'''
    """+s[end:]
 if i==13:'''),(" if i==0:\n  swap('i < ITERATIONS; ++i) sink += q[0];','i < ITERATIONS; ++i) (void)q[0];')\n  return s",""),("if i==1:old=",'''if i==0:old='for (uint32_t i = 0; i < ITERATIONS; ++i) sink += q[0];'
 elif i==1:old='''),("if i==1 else (","if i in (0,1) else ("),('range(b))\n tail=', 'range(9))\n tail='),('def ins(j):return op%', 'def ins(j):return op%'),('str(j+1)','str(j%b+1)'),("tail='' if b==1 else ","tail="),("str(b)","'9'"),(''''"r"(obj[%d])'%j''','''('"r"(q)' if i==0 else '"r"(obj[%d])'%j)'''))
edit('build.py',("'SEHTAG','W8'","'SEHTAG','W4','W8'"),("13:'live253'","13:'live253',14:'scatter'"),("if m=='W8':","if m=='W4':cfg[cfg.index('HAT_PARALLEL_WIDTH=8')]='HAT_PARALLEL_WIDTH=4'\n if m in ('W4','W8'):"),('i in (1,3,7,10,11,12)','i not in (4,8,9,13,14)'))
edit('tb.v',('integer req5=', '''integer pred7=0,width7=1;
initial begin
 if(\x60HAT_ALLOC_MODE==1)width7=\x60HAT_PARALLEL_WIDTH;
end
integer req5='''),('req5=req5+1;', '''if(eligible5-accept5!=1+slotid5/width7)$fatal(1,"search duration");
    pred7=pred7+1+slotid5/width7;
    req5=req5+1;'''),('$display("D6 ba=', '$display("D6 pred7=%0d ba='),('",ba,bf,bn','",pred7,ba,bf,bn'),('if(access5<=4)$display("M5 tick=%0d allow=%0d pc=%h",taken5,c,dut.ie_inst_addr_o);','if(access5<=12)$display("M5 tick=%0d allow=%0d pc=%h wait_cycles=%0d",taken5,c,dut.ie_inst_addr_o,c-taken5);'))
edit('dispatch.py',('IV_D6','IV_D7'),('IV_D5.zip','IV_D6.zip'),('not D6','not D7'),("t['source']='D6'","t['source']='D7'"),('13:4','14:4,13:4'),('orig==9','orig in (9,14)'),('4,8,9,13','4,8,9,13,14'),('(8,9)','(8,9,14)'),('(4,8,9)','(4,8,9,14)'),("m=='W8' and i not","m in ('W4','W8') and i not"),("('SEHTAG','W8')","('SEHTAG','W4','W8')"),("'warmPair','near245'","'warmPair','near245','scatter'"),("'scatter','pair'","'pair'"),('72*R','93*R'),('check(q[\'memops\']','check(q["pred7"]==q["slot5"],q)\n  check(q[\'memops\']'),('245*64 if orig in (9,14)',str(ix[-1])+'*64 if orig==14 else 245*64 if orig==9'),(' save(root/\'table_IV.csv\',table)', ''' for j,t in enumerate(table):
  idx=j//3
  if idx<4:
   t.update(BASE='unpaired',SEHTAG='event only',Extra='unpaired',**{'Sec. stalls':'see event_wait'})
   for key in ('BASE','Extra','SEHTAG','Sec. stalls'):t['pct_'+key]='NA'
  if idx in (4,9):t['status']='history only; no new measurement'
  if idx in (7,8):t['status']='LW/SW arithmetic mean; see separate rows; matched is marginal only'
 save(root/'table_IV.csv',table)
 report7(root,entries,n,R)
'''),('def main():',P('report7.txt').read_text(encoding='utf8')+'\ndef main():'),("'.sim','.wdb'","'.sim','.wdb'"))
d=a/'docs'
(d/'W4.f').write_text((d/'W8.f').read_text().replace('WIDTH=8','WIDTH=4'))
os.chdir(e)
sys.path.insert(0,str(e))
from build import *
out=a/'ROM_100k';out.mkdir(exist_ok=True)
for p in ['bench.c','link.ld','start.S','port.h']:shutil.copy(p,out)
shutil.copytree(e/'reference',out/'reference',dirs_exist_ok=True)
os.chdir(out)
rows=[]
for m in modes:
 for i,name in cases.items():
  if m=='BASE' and i in (2,3,11) or m in ('W4','W8') and i not in (4,8,9,14,13):continue
  for kind in (['C'] if i==13 else ['C','ctrl','solo']):
   k=compile_c(m=='BASE',i,1 if i==13 else 100000,0 if i==13 else 1000,kind)
   if i!=13:rows.append([m,name,kind,k+'.hex',0 if i==4 else 9000 if i in (1,3,7) else 1000,100000,20,hashlib.sha256(P(k+'.hex').read_bytes()).hexdigest()])
print(len(rows))
with (a/'manifest.csv').open('w',newline='') as f:csv.writer(f).writerows([['mode','scenario','kind','hex','warm','targets','rounds','sha256']]+rows)

