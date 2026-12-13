from run import *
out=Path(sys.argv[1]).resolve()
r=out/'r6';p=out/'span';p.mkdir(exist_ok=True)
# Variant: 4 words per block. Use different low address bits, never alter allocation addresses.
src=(r/'guard.sv').read_text().replace('ram[0:31]','ram[0:127]').replace('j<32','j<128').replace('ram[addr[12:8]]','ram[{addr[12:8],addr[3:2]}]')
put(p/'guard.sv',src)
put(p/'guard.diff',''.join(difflib.unified_diff((r/'guard.sv').read_text().splitlines(True),src.splitlines(True))))
src=(r/'func/bench.sv').read_text().replace('addr=32\'h20000000+256*idx;',"""addr=32'h20000000+256*idx+(op>=3?4*wd[1:0]:0);""").replace('g.ram[addr[12:8]]','g.ram[{addr[12:8],addr[3:2]}]').replace('g.ram[k]','g.ram[4*k]').replace('if(n==150)','if(n==500)').replace('req=0;@(posedge','''$write("MEM,%0d",n);
 for(k=0;k<128;k=k+1)$write(",%0d",g.ram[k]);
 $display(""); req=0;@(posedge''')
put(p/'bench.sv',src)
ops=[];expected=[];order=[]
for perm in (list(range(9)),list(range(8,-1,-1)),[1,0,2,3,4,5,6,7,8]):
 ram=[0]*128
 def step(op,idx=0,offset=0,old=0,ec=0):
  wd=0x12000000+4*len(ops)+offset;v=4*idx+offset
  ops.append(f'{op} {idx} {old} 16 {wd:x}')
  if op==4 and not ec:ram[v]=wd
  expected.append((ec,ram[:],ram[v] if op==3 and not ec else 0))
 step(0)
 for j in perm:step(1,perm.index(j))
 for j in range(9):
  for off in range(4):step(4,j,off);step(3,j,off)
 for j in range(8):step(2,perm.index(j))
 for j in range(8):
  for off in range(4):step(4,perm.index(j),off,1,9);step(3,perm.index(j),off,1,9)
 step(2,perm.index(8))
 k=perm.index(0)
 for off in range(4):step(4,k,off,1,9)
 step(1,k,old=1)
 for off in range(4):step(4,k,off);step(4,k,off,1,12);step(3,k,off,1,12);step(3,k,off)
 order.append((perm,len(ops)))
put(p/'ops.txt','\n'.join(ops)+'\n')
simulate(p,[r/hat,r/handler,r/system,'guard.sv','bench.sv'],'tb_table_x_latency_sys')
lines=(p/'raw.log').read_text().splitlines()
rows=[dict(zip(fields,map(int,s.split(',')[1:]))) for s in lines if s.startswith('ROW,')]
mem=[list(map(int,s.split(',')[2:])) for s in lines if s.startswith('MEM,')]
assert len(rows)==len(mem)==len(ops)
for i,(ec,ram,val) in enumerate(expected):
 o=rows[i];op=o['op']
 assert o['n']==i+1 and mem[i]==ram and o['valid']==1 and o['ec']==ec and o['ex']==bool(ec)
 if op>=3:assert o['comm']==int(not ec) and o['we']==int(op==4 and not ec) and o['ret']==val
 if op==1:assert o['ret']==a(o['idx'])
start=0;summary=[]
for perm,end in order:
 group=rows[start:end];start=end
 times=[o['end']-o['start']+1 for o in group if o['op'] in (1,2)][9:]
 assert len(times)==10
 summary.append(dict(allocation_labels=perm,times=times,rows=len(group),refused=sum(o['ex'] for o in group),wrong_memory=0))
js(p/'span.json',summary);print(summary)
