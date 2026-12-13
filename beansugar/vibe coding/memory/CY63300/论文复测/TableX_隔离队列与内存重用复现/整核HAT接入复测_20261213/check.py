from pathlib import Path
import csv,statistics,math,json,collections,os,sys,hashlib
os.chdir(Path(__file__).parent)
A,B=map(Path,sys.argv[1:3])
def save(name,rows):
 with (A/name).open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def wave(f):
 v={};ids={};t=0;edges={}
 for s in f.read_text().splitlines():
  if s.startswith('$var'):
   l=s.split();ids.setdefault(l[3],l[4])
  elif s.startswith('#'):
   if t>=40000 and t%10000 in [0,5000]:edges[(t-40000)//10000+1,t%10000]=v.copy()
   t=int(s[1:])
  elif s and s[0] in '01xzb':
   val,k=s[1:].split() if s.startswith('b') else (s[0],s[1:])
   v[ids[k]]=None if 'x' in val or 'z' in val else int(val,2)
 return edges
def hx(x):return int(x,16)
timing=[];mem=[];stats=[];verified=0
for kind in ['wrapper','direct']:
 for mode in ['main','wave','read','write','reverse','swap','size64']:
  p=A/kind/mode
  for name in ['rom.hex','raw.log','events.csv']+([] if mode=='main' else ['cpu.vcd']):
   a,b=[(folder/kind/mode/name).read_bytes() for folder in (A,B)]
   if name.endswith('vcd'):a,b=[s.split(b'$end',1)[1] for s in (a,b)]
   assert a==b,(p,name)
  signal=wave(p/'cpu.vcd') if mode!='main' else None
  events={int(pc):(label,int(i)) for pc,label,i in list(csv.reader((p/'events.csv').open()))[1:]}
  rom=[hx(k) for k in (p/'rom.hex').read_text().split()]
  rep=0
  def fresh():return collections.defaultdict(lambda:collections.defaultdict(list))
  raw=fresh()
  for line in (p/'raw.log').read_text().splitlines():
   row=line.split(',');key=row[0]
   if key in ['START','ISSUE','HAT','END','RET','MEM']:
    assert int(row[1])==rep
    raw[int(row[3])][key].append(row)
   if key!='HALT':continue
   assert int(row[1])==rep and hx(row[3])==8 and hx(row[4])==511 and hx(row[5])==123
   assert list(raw)==list(events),(p,rep)
   ram={};q=[];bitmap=0
   for pc,(label,obj) in events.items():
    u=raw[pc];ins=rom[pc//4];address=0x20000000+256*obj
    if 'MEM' in u:
     assert len(u)==len(u['MEM'])==1
     m=u['MEM'][0];clock=int(m[2]);addr=hx(m[5]);off=addr-address
     assert hx(m[4])==ins and off in [0,4,8,12]
     wr=ins%128==35;err={'GEN':12,'U1':9,'U8':9}.get(label,0)
     assert (wr==(mode=='write')) if err else True
     assert hx(m[20])==err and int(m[19])==bool(err)
     if err:assert hx(m[21])==pc
     if addr in ram:assert hx(m[16])==ram[addr]
     if err:
      assert m[10:14]==['1','0','0','0'] and hx(m[18])==0
      assert list(map(hx,m[6:10]))==([1,2,0,1] if err==12 else [1,1,1,0])
      if not wr:assert hx(m[17])==hx(m[23])==404
      else:assert hx(m[14])==303
     else:
      assert m[10:14]==['0','1',str(int(wr)),str(int(not wr))]
      if wr:
       expected={'write':101,'newW':202,'resumeW':303}[label]
       assert hx(m[14])==expected
       ram[addr]=expected
      else:assert hx(m[15])==hx(m[18])==hx(m[23])==ram[addr]
     assert hx(m[22])==ram[addr]
     pre=signal[clock,0];post=signal[clock,5000]
     assert pre['ex_pc']==pc and pre['req']==int(m[11]) and pre['we']==int(m[12]) and pre['wb']==int(m[13])
     assert post['fault']==bool(err) and post['ec']==err
     if err:assert pre['target']==post['target']==ram[addr] and pre['write_en']==0 and pre['mismatch']==(err==12)
     verified+=1
     mem.append(dict(kind=kind,mode=mode,label=label,obj=obj,pc=pc,clock=clock,op='sw' if wr else 'lw',addr=hex(addr),snap=hx(m[6]),gen=hx(m[7]),before=m[16],after=m[22],req=m[11],we=m[12],wb=m[13],err=err))
     continue
    assert set(u)=={'START','ISSUE','HAT','END','RET'} and all(len(u[k])==1 for k in ['START','ISSUE','END','RET'])
    st,issue,h,end,ret=[u[k][0] for k in ['START','ISSUE','HAT','END','RET']]
    free=label in ['A','B','double','refree']
    assert hx(st[4])==hx(end[4])==ins and int(issue[4])==(2 if free else 1)
    assert list(map(hx,issue[5:]))==([address,0,0] if free else [0,64 if mode=='size64' else 16,1])
    s,i,j,k=map(lambda x:int(x[2]),[st,issue,h,end])
    assert int(ret[2])==k and s<=i<=j<k
    if label=='double':
     assert all(z[4:7]==['0','1','8'] for z in u['HAT']) and ret[4:6]==['1','8']
    else:
     assert len(u['HAT'])==1 and h[4:6]==['1','0'] and ret[4:6]==['0','0']
     if free:
      if len(q)==8:bitmap &= ~(1<<q.pop(0))
      q.append(obj)
     else:
      assert not bitmap&(1<<obj)
      bitmap|=1<<obj
      assert hx(end[6])==(ins>>7)&31 and hx(end[7])==hx(ret[6])==address
      assert hx(end[8])==hx(ret[7])==(1 if label=='init' else 2)
    assert int(end[5])==int(not free) and hx(end[9])==len(q) and hx(end[10])==bitmap
    if signal:
     assert signal[s,0]['start']==1 and signal[i,0]['en']==1
     assert signal[j,5000]['hv' if label!='double' else 'err']==1
     assert signal[k-1,5000]['done']==1 and signal[k,0]['finish_op']==1 and signal[k,0]['wb']==(not free)
     assert sum(signal[z,0]['en'] for z in range(s,k+1))==1
     verified+=1
    timing.append(dict(kind=kind,mode=mode,trial=rep,label=label,obj=obj,pc=pc,start=s,issue=i,hat_done=j,done=k-1,retire=k,HAT=j-i+1,EX=k-s,WB=k-s+1,bitmap=hex(bitmap),depth=len(q)))
   raw=fresh();rep+=1
  assert rep==(1000 if mode=='main' else 1)
 for stage,paper in zip('ABC',[(9.6,10,11),(11.2,12,13),(8.4,9,10)]):
  z=[t for t in timing if t['kind']==kind and t['label']==stage and t['mode']=='main']
  for field in ['HAT','EX','WB']:
   y=sorted(t[field] for t in z);n=len(y);avg=statistics.mean(y);tail=y[math.ceil(.99*n)-1]
   assert n==(8000 if stage=='A' else 1000)
   stats.append(dict(kind=kind,boundary=field,stage=stage,n=n,mean=avg,p99=tail,max=max(y),delta=round(avg-paper[0],4),relative=round((avg/paper[0]-1)*100,4),delta99=tail-paper[1],deltamax=max(y)-paper[2],hist=dict(collections.Counter(y))))
save('timing.csv',timing);save('access.csv',mem);save('stats.csv',stats)
print('two runs agree, waveform events',verified,'access',len(mem),'operations',len(timing))
print(collections.Counter((x['kind'],x['mode'],x['err']) for x in mem))
for x in stats:print(x['kind'],x['boundary'],x['stage'],x['mean'],x['p99'],x['max'])

